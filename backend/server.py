"""Solar Local Dashboard backend.

Aggregates data from Shelly Pro 3EM, Ahoy DTU (Hoymiles HM1500),
Trucki2Shelly Gateway and Victron MPPT (VenusOS). Provides live values,
history, daily totals, device control and integration (MQTT/InfluxDB).
"""

from fastapi import FastAPI
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from pydantic import BaseModel
from typing import Any, AsyncIterator, Dict, List, Optional
from contextlib import asynccontextmanager

from mqtt_client import (
    _mqtt_data,
    _mqtt_state,
    _mqtt_setup,
    _mqtt_disconnect,
    mqtt_starting,
)
from collectors import collect_live

# Optional integrations - imported lazily inside functions where possible
try:
    from influxdb_client import InfluxDBClient, Point
    from influxdb_client.client.write_api import SYNCHRONOUS
except Exception:  # pragma: no cover
    InfluxDBClient = None

from mocks import (
    _sun_curve,
    mock_shelly,
    mock_ahoy,
    mock_trucki,
    mock_victron,
)
from sun import DEFAULT_LAT, DEFAULT_LON
from influx_points import (
    _instant_ratios,
    _build_influx_points,
    build_energy_day_point,
)
from energy_balance import extended_day_balance
from energy_days import ensure_days, safe_first_day, utc_today
from device_utilization import stored_days
from verlauf import load_day_rows, local_today
from alarms import evaluate_alarms, merge_thresholds

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # startup
    await get_config()
    # einmalig (Marker in `migrations`): Akku-Rechner 6 × 51,2 V (1S6P) → 25,6-V-Module = 2S3P (Nutzerangabe 06.12.2026)
    if not await db.migrations.find_one({"_id": "battery_calc_2s3p"}):
        await db.config.update_one(
            {"_id": "main", "display.battery_calc.v": 51.2, "display.battery_calc.count": 6},
            {"$set": {"display.battery_calc.v": 25.6}},
        )
        await db.migrations.update_one({"_id": "battery_calc_2s3p"}, {"$set": {"at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
    # einmalig: alter Standard 30 Tage → 21 Tage (Nutzerwunsch 30.11.2026); bewusst gesetzte Werte bleiben
    await db.config.update_one(
        {"_id": "main", "retention.days": 30, "retention.default_v": {"$exists": False}},
        {"$set": {"retention.days": 21, "retention.default_v": 21}},
    )
    # Index für schnelle History-Abfragen & Retention-Deletes
    try:
        await db.snapshots.create_index("ts")
    except Exception as e:
        logger.warning("snapshot index create failed: %s", e)
    try:
        await db.alarm_events.create_index("ts")
    except Exception as e:
        logger.warning("alarm_events index create failed: %s", e)
    try:
        await db.smartshunt_snapshots.create_index("ts")
        await db.smartshunt_alarm_events.create_index("ts")
        await db.smartshunt_snapshots.create_index("expire_at", expireAfterSeconds=0)
        await db.smartshunt_alarm_events.create_index("expire_at", expireAfterSeconds=0)
    except Exception as e:
        logger.warning("smartshunt index create failed: %s", e)
    try:
        closed = await _close_open_alarm_events()
        if closed:
            logger.info("alarm history: %d offene Alarme beim Neustart abgeschlossen", closed)
    except Exception as e:
        logger.warning("alarm history close on restart failed: %s", e)
    global _poll_task, _keepalive_task, _retention_task
    _poll_task = asyncio.create_task(poller_loop())
    _keepalive_task = asyncio.create_task(victron_keepalive_loop())
    _retention_task = asyncio.create_task(retention_loop())  # noqa: F821 (late-bound below)
    await restart_integrations()
    logger.info("Solar dashboard started")
    yield
    # shutdown
    if _poll_task:
        _poll_task.cancel()
    if _keepalive_task:
        _keepalive_task.cancel()
    if _retention_task:
        _retention_task.cancel()
    _mqtt_disconnect()
    _influx_disconnect()
    client.close()


app = FastAPI(title="Solar Local Dashboard", lifespan=lifespan)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("solar")


# ---------- Config Models ----------

DEFAULT_CONFIG: Dict[str, Any] = {
    "demo_mode": True,
    "devices": {
        "shelly": {"ip": "192.168.0.100", "enabled": True},
        "ahoy": {"ip": "192.168.0.101", "enabled": True, "inverter_id": 0},
        "trucki": {"ip": "192.168.0.102", "enabled": True},
        "victron": {"ip": "192.168.0.111", "enabled": True},
    },
    "mqtt": {
        "enabled": False,
        "host": "192.168.0.201",
        "port": 1883,
        "username": "mqttvenus",
        "password": "mqttpw",
        "topic_prefix": "solar",
    },
    "victron_mqtt": {
        "enabled": True,
        "vrm_id": "b827eb79321c",
        "instances": [288, 289],
    },
    "influx": {
        "enabled": False,
        "url": "http://192.168.0.203:8086",
        "token": "",
        "org": "Solar Lokal",
        "bucket": "solar",
    },
    "retention": {
        "enabled": True,
        "days": 21,
        "default_v": 21,
    },
    "alarms": {
        "enabled": True,
        "grid_voltage": {"under": 207.0, "over": 253.0, "under_crit": 195.0, "over_crit": 265.0},
        "phase_current": {"over": 25.0, "over_crit": 32.0},
        "battery_voltage": {"under": 48.0, "over": 56.0, "under_crit": 46.4, "over_crit": 57.6},
        "battery_soc": {"under": 15.0, "under_crit": 8.0},
    },
    "grafana_url": "http://192.168.0.202:3000",
    "location": {"lat": DEFAULT_LAT, "lon": DEFAULT_LON, "name": "Deutschland (Mitte)"},
    "favorites": [],
    "display": {
        "usable_kwh": 9.6,
        "labels": {
            "solar": "Hoymiles + 2× MPPT",
            "battery": "6× Power Queen 100 Ah",
            "house": "AC-Lastbilanz",
            "grid": "Shelly Pro 3EM (L1/L2/L3)",
        },
    },
}


async def get_config() -> Dict[str, Any]:
    doc = await db.config.find_one({"_id": "main"})
    if not doc:
        await db.config.insert_one({"_id": "main", **DEFAULT_CONFIG})
        return dict(DEFAULT_CONFIG)
    doc.pop("_id", None)
    # merge missing keys (robust: iteriere über DEFAULT_CONFIG, damit eine
    # Drift zwischen Config-Keys nie einen KeyError/Startup-Crash auslöst).
    cfg = {**DEFAULT_CONFIG, **doc}
    for k, default_val in DEFAULT_CONFIG.items():
        if isinstance(default_val, dict):
            cfg[k] = {**default_val, **(doc.get(k) or {})}
    return cfg


async def save_config(cfg: Dict[str, Any]) -> None:
    await db.config.update_one({"_id": "main"}, {"$set": cfg}, upsert=True)


# ---------- API Models ----------

class ConfigUpdate(BaseModel):
    demo_mode: Optional[bool] = None
    devices: Optional[Dict[str, Any]] = None
    mqtt: Optional[Dict[str, Any]] = None
    influx: Optional[Dict[str, Any]] = None
    victron_mqtt: Optional[Dict[str, Any]] = None
    retention: Optional[Dict[str, Any]] = None
    alarms: Optional[Dict[str, Any]] = None
    grafana_url: Optional[str] = None
    location: Optional[Dict[str, Any]] = None
    favorites: Optional[List[str]] = None
    display: Optional[Dict[str, Any]] = None


class HoymilesControl(BaseModel):
    action: str  # limit | start | stop | power_on | power_off | restart
    value: Optional[int] = None


class TruckiControl(BaseModel):
    action: str  # limit | zepc_on | zepc_off | restart
    value: Optional[int] = None


# ---------- Background poller ----------

_poller_state = {"running": False, "last_write": None, "count": 0}
_retention_state: Dict[str, Any] = {"last_run": None, "last_deleted": 0, "total_deleted": 0, "last_error": None}
_influx_state: Dict[str, Any] = {"connected": False, "last_error": None, "writes": 0, "client": None, "write_api": None}
_poll_task: Optional[asyncio.Task] = None
_keepalive_task: Optional[asyncio.Task] = None
_retention_task: Optional[asyncio.Task] = None

# Aktuell aktive Alarme (id -> alarm) für Zustandswechsel-Erkennung (raised/resolved)
_active_alarms: Dict[str, Any] = {}
_smartshunt_active_alerts: Dict[str, Any] = {}
_smartshunt_last_snapshot_ts: Optional[str] = None
_phase2_last_received_at: Optional[str] = None


async def _log_alarm_transitions(active_list: list, demo: bool) -> None:
    """Vergleicht die aktuell aktiven Alarme mit dem letzten Stand und
    protokolliert neue (raised) bzw. behobene (resolved) Alarme mit Zeitstempel
    in der MongoDB-Collection ``alarm_events``."""
    global _active_alarms
    current = {a["id"]: a for a in (active_list or [])}
    now = datetime.now(timezone.utc).isoformat()
    mode = "demo" if demo else "live"
    events = []

    def _evt(a: Dict[str, Any], kind: str) -> Dict[str, Any]:
        return {
            "id": str(uuid.uuid4()),
            "ts": now,
            "event": kind,
            "code": a.get("code"),
            "device": a.get("device"),
            "device_label": a.get("device_label"),
            "severity": a.get("severity"),
            "message": a.get("message"),
            "mode": mode,
        }

    for aid, a in current.items():
        if aid not in _active_alarms:
            events.append(_evt(a, "raised"))
    for aid, a in _active_alarms.items():
        if aid not in current:
            events.append(_evt(a, "resolved"))

    _active_alarms = current
    if events:
        try:
            await db.alarm_events.insert_many(events)
        except Exception as e:
            logger.warning("alarm_events insert failed: %s", e)


_LAST_EVENT_PIPELINE = [{"$sort": {"ts": -1}}, {"$group": {"_id": {"device": "$device", "code": "$code"}, "last": {"$first": "$$ROOT"}}}, {"$match": {"last.event": "raised"}}]


async def _close_open_alarm_events() -> int:
    """Nach Neustart: zuletzt noch offene Alarme als „resolved" (reason=restart) abschließen; sind sie weiter aktiv, werden sie neu ausgelöst."""
    now = datetime.now(timezone.utc).isoformat()
    events = [{
        "id": str(uuid.uuid4()), "ts": now, "event": "resolved", "reason": "restart",
        **{k: g["last"].get(k) for k in ("code", "device", "device_label", "severity", "message", "mode")},
    } async for g in db.alarm_events.aggregate(_LAST_EVENT_PIPELINE)]
    if events:
        await db.alarm_events.insert_many(events)
    shunt = [{
        "ts": now, "event": "resolved", "reason": "restart",
        **{k: v for k, v in g["last"].items() if k not in ("_id", "ts", "event")},
    } async for g in db.smartshunt_alarm_events.aggregate(_LAST_EVENT_PIPELINE)]
    if shunt:
        await db.smartshunt_alarm_events.insert_many(shunt)
    return len(events) + len(shunt)


async def _persist_smartshunt(state: Dict[str, Any], retention_days: Optional[int]) -> None:
    """Persistiert nur SmartShunt-Werte; Trucki/SUN und Haupt-Snapshots bleiben getrennt."""
    global _smartshunt_active_alerts, _smartshunt_last_snapshot_ts
    now = datetime.now(timezone.utc).isoformat()
    latest = {**state, "stored_at": now}
    await db.smartshunt_latest.update_one({"_id": "current"}, {"$set": latest}, upsert=True)

    source_ts = state.get("last_update")
    if state.get("status") == "current" and source_ts and source_ts != _smartshunt_last_snapshot_ts:
        snapshot = {
            "ts": source_ts,
            "status": state.get("status"),
            "voltage_v": state.get("voltage_v"),
            "current_a": state.get("current_a"),
            "power_w": state.get("power_w"),
            "soc_pct": state.get("soc_pct"),
            "time_to_go_s": state.get("time_to_go_s"),
            "demo": bool(state.get("demo")),
        }
        if retention_days and retention_days > 0:
            snapshot["expire_at"] = datetime.now(timezone.utc) + timedelta(days=retention_days)
        await db.smartshunt_snapshots.insert_one(snapshot)
        _smartshunt_last_snapshot_ts = source_ts

    current = {a["code"]: a for a in (state.get("alerts") or [])}
    events = []
    for code, alert in current.items():
        if code not in _smartshunt_active_alerts:
            events.append({"ts": now, "event": "raised", **alert, "demo": bool(state.get("demo"))})
    for code, alert in _smartshunt_active_alerts.items():
        if code not in current:
            events.append({"ts": now, "event": "resolved", **alert, "demo": bool(state.get("demo"))})
    _smartshunt_active_alerts = current
    if events:
        if retention_days and retention_days > 0:
            expiry = datetime.now(timezone.utc) + timedelta(days=retention_days)
            for event in events:
                event["expire_at"] = expiry
        await db.smartshunt_alarm_events.insert_many(events)


def _pv_source_fields(data: Dict[str, Any]) -> Dict[str, Optional[float]]:
    """PV-Leistung je Quelle für Tageserträge je Gerät (Hoymiles AC, MPPT 1/2 DC)."""
    ahoy = data.get("ahoy") or {}
    mppts = (data.get("victron") or {}).get("mppts") or []
    power = lambda value: float(value) if isinstance(value, (int, float)) else None
    return {
        "pv_hoymiles_w": power(ahoy.get("total_power")) if ahoy.get("online", True) else None,
        "pv_mppt1_w": power(mppts[0].get("pv_power")) if len(mppts) > 0 else None,
        "pv_mppt2_w": power(mppts[1].get("pv_power")) if len(mppts) > 1 else None,
    }


ENERGY_DAY_INTERVAL_S = 300
_energy_day_state: Dict[str, Any] = {"day": None, "last_write": 0.0, "backfilled": False, "writes": 0}


async def _write_energy_days(cfg: Dict[str, Any], demo: bool) -> None:
    """Schreibt die Tagesbilanz (heute laufend, Vortag abgeschlossen) als InfluxDB-Measurement energy_day."""
    write_api = _influx_state.get("write_api")
    if demo or write_api is None:
        return
    today = local_today()
    now = asyncio.get_event_loop().time()
    previous = _energy_day_state["day"]
    days = []
    if not _energy_day_state["backfilled"] or (previous is not None and previous != today):
        days.append(today - timedelta(days=1))
    if days or now - _energy_day_state["last_write"] >= ENERGY_DAY_INTERVAL_S:
        days.append(today)
    if not days:
        return
    capacity = (cfg.get("display") or {}).get("usable_kwh")
    try:
        points = []
        for day in days:
            balance = extended_day_balance(await load_day_rows(db, day, live_only=True), capacity)
            point = build_energy_day_point(day, balance, complete=day < today)
            if point is not None:
                points.append(point)
        if points:
            write_api.write(bucket=_influx_state["bucket"], record=points)
            _energy_day_state["writes"] += len(points)
        _energy_day_state.update({"day": today, "last_write": now, "backfilled": True})
    except Exception as e:
        _influx_state["last_error"] = f"energy_day: {e}"


async def poller_loop() -> None:
    global _phase2_last_received_at
    _poller_state["running"] = True
    while True:
        try:
            cfg = await get_config()
            data = await collect_live(cfg)
            # Alarme auswerten und an data hängen (für InfluxDB-Zeitreihe)
            _ac = cfg.get("alarms") or {}
            if _ac.get("enabled", True) is False:
                data["alarms"] = []
            else:
                data["alarms"] = evaluate_alarms(
                    data,
                    mqtt_connected=bool(_mqtt_state.get("connected")),
                    mqtt_enabled=bool((cfg.get("mqtt") or {}).get("enabled")),
                    thresholds=merge_thresholds(_ac),
                    starting=mqtt_starting(),
                )
            # Alarm-Zustandswechsel (raised/resolved) protokollieren
            await _log_alarm_transitions(data["alarms"], demo=bool(data.get("demo_mode")))
            snap = {
                "ts": data["timestamp"],
                "pv_power": data["summary"]["pv_power"],
                "grid_power": data["summary"]["grid_power"],
                "battery_power": data["summary"]["battery_power"],
                "battery_charge_w": data["summary"]["battery_charge_w"],
                "battery_discharge_w": data["summary"]["battery_discharge_w"],
                "house_power": data["summary"]["house_power"],
                "battery_soc": data["summary"]["battery_soc"],
                "demo": bool(data.get("demo_mode")),
            }
            phase2 = data.get("phase2") or {}
            battery_dc = phase2.get("battery_dc") or {}
            inverter_ac = phase2.get("inverter_ac") or {}
            phase2_summary = phase2.get("summary") or {}
            received_at = battery_dc.get("last_update")
            new_dc_measurement = battery_dc.get("status") == "current" and bool(received_at) and received_at != _phase2_last_received_at
            snap.update({
                "phase2_source": "smartshunt",
                "smartshunt_status": battery_dc.get("status"),
                "smartshunt_received_at": battery_dc.get("last_update"),
                "smartshunt_dc_power_w": battery_dc.get("power_w") if new_dc_measurement else None,
                "smartshunt_voltage_v": battery_dc.get("voltage_v") if new_dc_measurement else None,
                "smartshunt_current_a": battery_dc.get("current_a") if new_dc_measurement else None,
                "smartshunt_soc_pct": battery_dc.get("soc_pct") if new_dc_measurement else None,
                "trucki_ac_output_w": inverter_ac.get("output_w"),
                "trucki_ac_setpoint_w": inverter_ac.get("setpoint_w"),
                "trucki_max_w": inverter_ac.get("max_power_w"),
                "pv_ac_power_w": phase2_summary.get("pv_ac_power"),
                "pv_dc_power_w": phase2_summary.get("pv_dc_power"),
                "house_ac_power_w": phase2_summary.get("house_power"),
                **_pv_source_fields(data),
            })
            await db.snapshots.insert_one(snap)
            if new_dc_measurement:
                _phase2_last_received_at = received_at
            ret_cfg = cfg.get("retention") or {}
            retention_days = int(ret_cfg.get("days", 21)) if ret_cfg.get("enabled", True) else None
            await _persist_smartshunt(data.get("smartshunt") or {}, retention_days)
            _poller_state["last_write"] = snap["ts"]
            _poller_state["count"] += 1
            # InfluxDB optional write (reicher Punkte-Satz pro Gerät)
            if _influx_state["write_api"] is not None:
                try:
                    points = _build_influx_points(data)
                    _influx_state["write_api"].write(bucket=_influx_state["bucket"], record=points)
                    _influx_state["writes"] += 1
                except Exception as e:
                    _influx_state["last_error"] = str(e)
                await _write_energy_days(cfg, bool(data.get("demo_mode")))
        except Exception as e:
            logger.exception("poller error: %s", e)
        await asyncio.sleep(15)


# ---------- Influx setup ----------

def _influx_disconnect() -> None:
    try:
        wa = _influx_state.get("write_api")
        cl = _influx_state.get("client")
        if wa:
            wa.close()
        if cl:
            cl.close()
    except Exception:
        pass
    _influx_state["write_api"] = None
    _influx_state["client"] = None
    _influx_state["connected"] = False


def _influx_setup(cfg_influx: Dict[str, Any]) -> None:
    _influx_disconnect()
    if InfluxDBClient is None or not cfg_influx.get("enabled"):
        return
    try:
        cl = InfluxDBClient(url=cfg_influx["url"], token=cfg_influx["token"], org=cfg_influx.get("org"))
        # ping check
        ready = cl.ready()
        wa = cl.write_api(write_options=SYNCHRONOUS)
        _influx_state["client"] = cl
        _influx_state["write_api"] = wa
        _influx_state["bucket"] = cfg_influx.get("bucket")
        _influx_state["connected"] = bool(ready)
        _influx_state["last_error"] = None
    except Exception as e:
        _influx_state["last_error"] = str(e)
        _influx_state["connected"] = False


async def restart_integrations() -> None:
    cfg = await get_config()
    _mqtt_setup(cfg.get("mqtt", {}), cfg.get("victron_mqtt", {}))
    _influx_setup(cfg.get("influx", {}))


async def victron_keepalive_loop() -> None:
    """VenusOS only publishes data while it receives periodic keep-alive messages."""
    while True:
        try:
            cfg = await get_config()
            vmq = cfg.get("victron_mqtt") or {}
            cl = _mqtt_state.get("client")
            if vmq.get("enabled") and vmq.get("vrm_id") and cl and _mqtt_state.get("connected"):
                try:
                    cl.publish(f"R/{vmq['vrm_id']}/keepalive", "", qos=0)
                except Exception as e:
                    logger.debug(f"keepalive publish error: {e}")
        except Exception:
            pass
        await asyncio.sleep(30)


# ---------- Retention (auto cleanup of old snapshots) ----------

async def _cleanup_snapshots_once(days: int) -> int:
    """Delete snapshots older than `days`. Returns number of deleted docs."""
    if days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    # Snapshots werden als ISO-String gespeichert (siehe poller_loop).
    # ISO 8601 ist lexikographisch sortierbar -> $lt String-Vergleich ist korrekt.
    result = await db.snapshots.delete_many({"ts": {"$lt": cutoff.isoformat()}})
    return int(result.deleted_count or 0)


async def _cleanup_alarm_events_once(days: int) -> int:
    """Delete alarm_events older than `days`. Returns number of deleted docs."""
    if days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.alarm_events.delete_many({"ts": {"$lt": cutoff.isoformat()}})
    return int(result.deleted_count or 0)


async def retention_loop() -> None:
    """Hourly background task that thins out old snapshot data."""
    # Kurz warten, damit Startup nicht sofort I/O feuert
    await asyncio.sleep(60)
    while True:
        try:
            cfg = await get_config()
            ret = cfg.get("retention") or {}
            if ret.get("enabled", True):
                days = int(ret.get("days", 21))
                # vor dem Löschen: abgeschlossene Tage dauerhaft als Tageswerte sichern
                await ensure_days(db, safe_first_day(cfg, utc_today() - timedelta(days=days)), utc_today() - timedelta(days=1))
                today = local_today()
                first = today - timedelta(days=max(0, days))
                if days > 0:
                    # Der Stichtag kann durch frühere Läufe bereits angeschnitten sein.
                    await stored_days(db, first, today - timedelta(days=1), first + timedelta(days=1), today)
                deleted = await _cleanup_snapshots_once(days)
                deleted_ev = await _cleanup_alarm_events_once(days)
                _retention_state["last_deleted"] = deleted
                _retention_state["total_deleted"] += deleted + deleted_ev
                _retention_state["last_error"] = None
                if deleted or deleted_ev:
                    logger.info("retention: %d Snapshots + %d Alarm-Events (>%dd) gelöscht", deleted, deleted_ev, days)
            _retention_state["last_run"] = datetime.now(timezone.utc).isoformat()
        except Exception as e:
            _retention_state["last_error"] = str(e)
            logger.exception("retention error: %s", e)
        await asyncio.sleep(3600)  # stündlich prüfen


# ---------- App lifecycle ----------

from routes import api_router  # noqa: E402  (späte Bindung gegen Zirkularimport)

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

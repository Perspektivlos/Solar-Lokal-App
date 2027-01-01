"""Device fetchers and live-data aggregator – extracted from server.py.

Pure collection logic, no app/DB dependencies.  ``collect_live`` receives the
config dict so that this module never imports from ``server`` (avoids circular
imports).
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx

from mqtt_client import (
    fetch_shelly_from_mqtt,
    fetch_ahoy_from_mqtt,
    fetch_trucki_from_mqtt,
    trucki_from_raw,
    trucki_raw_from_jsonlive,
    fetch_victron_from_mqtt,
    fetch_smartshunt_from_mqtt,
)
from mocks import mock_shelly, mock_ahoy, mock_trucki, mock_victron, mock_smartshunt
from smartshunt import SMARTSHUNT_INSTANCE, unavailable_smartshunt
from phase2 import build_phase2_model
from sun import sun_times, sun_intensity, DEFAULT_LAT, DEFAULT_LON
from night_quiet import ahoy_night_state

logger = logging.getLogger("solar")


# ---------- HTTP helper ----------

async def _http_get(url: str, timeout: float = 1.0) -> Optional[Dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.get(url)
            if r.status_code == 200:
                return r.json()
    except Exception as e:
        logger.debug(f"GET {url} failed: {e}")
    return None


# ---------- Real device fetchers (best effort, short timeout) ----------

async def fetch_shelly(ip: str) -> Optional[Dict[str, Any]]:
    data = await _http_get(f"http://{ip}/rpc/EM.GetStatus?id=0")
    if not data:
        return None
    phases = []
    for i in range(3):
        key = f"{chr(ord('a')+i)}"
        phases.append({
            "phase": f"L{i+1}",
            "power": data.get(f"{key}_act_power", 0),
            "voltage": data.get(f"{key}_voltage", 0),
            "current": data.get(f"{key}_current", 0),
            "pf": data.get(f"{key}_pf", 0),
        })
    return {
        "online": True,
        "total_power": data.get("total_act_power", sum(p["power"] for p in phases)
                                if all(data.get(f"{ch}_act_power") is not None for ch in "abc") else None),
        "phases": phases,
    }


async def fetch_ahoy(ip: str, inverter_id: int = 0) -> Optional[Dict[str, Any]]:
    live = await _http_get(f"http://{ip}/api/live")
    inv = await _http_get(f"http://{ip}/api/inverter/id/{inverter_id}")
    if not (live or inv):
        return None
    channels = []
    total = 0.0
    if inv and "ch" in inv:
        for idx, ch in enumerate(inv.get("ch", [])[1:], start=1):
            p = ch[2] if len(ch) > 2 else None
            total += p or 0
            channels.append({
                "ch": idx,
                "power": p,
                "voltage": ch[0] if len(ch) > 0 else 0,
                "current": ch[1] if len(ch) > 1 else 0,
                "yield_day": ch[3] if len(ch) > 3 else 0,
            })
    return {
        "online": True,
        "total_power": total if channels and all(ch["power"] is not None for ch in channels) else None,
        "max_power_w": (inv or {}).get("max_power_w") or (inv or {}).get("max_power"),
        "limit_percent": (inv or {}).get("power_limit_read", 100),
        "channels": channels,
    }


async def fetch_trucki(ip: str) -> Optional[Dict[str, Any]]:
    """HTTP-Fallback: `/jsonlive` des T2SG (gleiche Felder wie MQTT), sonst Legacy-`/status`."""
    live = trucki_raw_from_jsonlive(await _http_get(f"http://{ip}/jsonlive"))
    if live:
        try:
            result = trucki_from_raw(live)
        except (TypeError, ValueError) as e:
            logger.debug(f"jsonlive parse failed: {e}")
        else:
            result.pop("_via_mqtt", None)
            result["_via_http"] = True
            return result
    data = await _http_get(f"http://{ip}/status")
    if not data:
        return None
    return {
        "online": True,
        "soc": data.get("soc", 0),
        "battery_voltage": data.get("battery_voltage", 0),
        "battery_power": data.get("battery_power", 0),
        "ac_display_w": data.get("ac_display_w", data.get("ac_display")),
        "target_w": data.get("target_w", data.get("target")),
        "min_power_w": data.get("min_power_w", data.get("min_power")),
        "max_power_w": data.get("max_power_w", data.get("max_power")),
        "ac_setpoint_w": data.get("ac_setpoint_w", data.get("ac_setpoint")),
        "ac_output": bool(data.get("ac_output", False)),
        "zepc": bool(data.get("zepc", False)),
        "day_energy_kwh": data.get("day_energy_kwh", data.get("day_energy")),
        "total_energy_kwh": data.get("total_energy_kwh", data.get("total_energy")),
        "temperature": data.get("temperature", data.get("temp")),
    }


async def fetch_victron(ip: str) -> Optional[Dict[str, Any]]:
    data = await _http_get(f"http://{ip}/api/v1/system")
    if not data:
        return None
    return {"online": True, "mppts": data.get("mppts", []), "total_power": data.get("pv_power")}


# ---------- Live-data aggregator ----------

async def collect_live(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Collect live data from all devices.  *cfg* is the full config dict
    (previously obtained via ``get_config()``).
    """
    demo = cfg.get("demo_mode", True)
    mqtt_enabled = bool((cfg.get("mqtt") or {}).get("enabled"))

    # Realistische Sonnenzeiten aus Standort (für Demo-Intensität + Payload).
    loc = cfg.get("location") or {}
    lat = loc.get("lat", DEFAULT_LAT)
    lon = loc.get("lon", DEFAULT_LON)
    now_dt = datetime.now(timezone.utc)
    st = sun_times(lat, lon, now_dt)
    sunrise_dt, sunset_dt = st if st else (None, None)
    intensity = sun_intensity(now_dt, sunrise_dt, sunset_dt)
    _iso = lambda d: d.isoformat() if d else None
    sun_payload = {
        "sunrise": _iso(sunrise_dt),
        "sunset": _iso(sunset_dt),
    }

    async def get_dev(mqtt_fn, http_factory, mock_fn, enabled):
        if not enabled:
            return {"online": False}
        if demo:
            return mock_fn()
        # 1. Prefer MQTT
        if mqtt_enabled:
            try:
                d = mqtt_fn()
                if d is not None:
                    return d
            except Exception as e:
                logger.debug(f"mqtt fetch error: {e}")
        # 2. HTTP fallback
        d = await http_factory()
        if d is None:
            return {"online": False, "_fallback": True, "error": "unreachable"}
        return d

    devs = cfg.get("devices")
    if not isinstance(devs, dict):
        devs = {}

    def dcfg(name):
        v = devs.get(name)
        return v if isinstance(v, dict) else {}

    shelly, ahoy, trucki, victron = await asyncio.gather(
        get_dev(
            fetch_shelly_from_mqtt,
            lambda: fetch_shelly(dcfg("shelly").get("ip", "")),
            lambda: mock_shelly(intensity),
            dcfg("shelly").get("enabled", False),
        ),
        get_dev(
            fetch_ahoy_from_mqtt,
            lambda: fetch_ahoy(dcfg("ahoy").get("ip", ""), dcfg("ahoy").get("inverter_id", 0)),
            lambda: mock_ahoy(intensity, now_dt, lat, lon),
            dcfg("ahoy").get("enabled", False),
        ),
        get_dev(
            fetch_trucki_from_mqtt,
            lambda: fetch_trucki(dcfg("trucki").get("ip", "")),
            lambda: mock_trucki(intensity, now_dt, lat, lon),
            dcfg("trucki").get("enabled", False),
        ),
        get_dev(
            lambda: fetch_victron_from_mqtt(cfg.get("victron_mqtt") or {}),
            lambda: fetch_victron(dcfg("victron").get("ip", "")),
            lambda: mock_victron(intensity, now_dt, lat, lon),
            dcfg("victron").get("enabled", False),
        ),
    )

    # Nachtruhe AhoyDTU: nachts antwortet die DTU nicht → offline anzeigen, aber ohne Alarm.
    ahoy_night = ahoy_night_state(cfg, now_dt)
    if ahoy_night["active"] and ahoy.get("online") is False:
        ahoy["night_quiet"] = True

    smartshunt_instance = SMARTSHUNT_INSTANCE
    if demo:
        smartshunt = mock_smartshunt(now_dt)
    elif not mqtt_enabled:
        smartshunt = unavailable_smartshunt("Lokale MQTT-Verbindung ist deaktiviert", smartshunt_instance)
    else:
        smartshunt = fetch_smartshunt_from_mqtt(smartshunt_instance)

    # DC-gekoppeltes System (vom Nutzer bestätigt):
    #  - Victron-MPPTs laden den Akku (DC), speisen NICHT direkt ins Haus.
    #  - Hoymiles HM1500 speist AC direkt ins Haus/Netz.
    #  - Trucki/SUN-Wechselrichter entlädt den Akku ins AC-Netz.
    #  - Shelly Pro 3EM misst am Netzanschluss (+Bezug / −Einspeisung).
    pv_ac_power = ahoy.get("total_power") if ahoy.get("online") else None
    pv_dc_power = victron.get("total_power") if victron.get("online") else None
    pv_power = (pv_ac_power or 0) + (pv_dc_power or 0)
    grid_power = shelly.get("total_power") if shelly.get("online") else None

    ac_display = trucki.get("ac_display_w") if trucki.get("online") is True else None
    try:
        battery_discharge_w = max(0.0, float(ac_display)) if ac_display is not None else 0.0
    except (TypeError, ValueError):
        battery_discharge_w = 0.0
    battery_charge_w = max(0.0, pv_dc_power or 0)
    battery_net = battery_charge_w - battery_discharge_w

    house_power = (pv_ac_power or 0) + battery_discharge_w + (grid_power or 0)
    house_power = max(0.0, house_power)

    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "demo_mode": demo,
        "sun": {
            "sunrise": sunrise_dt.isoformat() if sunrise_dt else None,
            "sunset": sunset_dt.isoformat() if sunset_dt else None,
            **sun_payload,
        },
        "shelly": shelly,
        "ahoy": ahoy,
        "ahoy_night": ahoy_night,
        "trucki": trucki,
        "victron": victron,
        "smartshunt": smartshunt,
        "summary": {
            "pv_power": round(pv_power, 1),
            "pv_ac_power": round(pv_ac_power, 1) if pv_ac_power is not None else None,
            "pv_dc_power": round(pv_dc_power, 1) if pv_dc_power is not None else None,
            "grid_power": round(grid_power, 1) if grid_power is not None else None,
            "battery_power": round(battery_net, 1),
            "battery_charge_w": round(battery_charge_w, 1),
            "battery_discharge_w": round(battery_discharge_w, 1),
            "house_power": round(max(0, house_power), 1),
            "battery_soc": trucki.get("soc", 0),
        },
    }
    result["phase2"] = build_phase2_model(result)
    result["legacy_summary"] = result["summary"]
    result["summary"] = result["phase2"]["summary"]
    return result

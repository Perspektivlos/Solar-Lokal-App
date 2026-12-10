"""InfluxDB-Punkte nach Bereich (PV-AC, PV-DC, Batterie-DC, Wechselrichter-AC, Netz, Haus, Tagesbilanz).

Einheitliche Namen: Felder tragen ihre Einheit als Suffix (_w, _v, _a, _pct, _kwh, _c, _s),
jeder Punkt hat die Tags ``source`` (Gerät) und ``domain`` (ac|dc|mixed).
Im Demo-Modus werden keine Punkte erzeugt.
"""
import math
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from mqtt_client import MQTT_STALE_S as STALE_AFTER_S

try:
    from influxdb_client import Point, WritePrecision
except Exception:  # pragma: no cover
    Point = None
    WritePrecision = None

from energy_balance import PV_PEAK_W
from verlauf import local_day_bounds

# Vertrag mit deploy/proxmox/grafana/*.json (Test prüft, dass Dashboards nur diese Felder abfragen).
INFLUX_SCHEMA: Dict[str, Dict[str, Any]] = {
    "pv_ac": {"tags": ["source", "domain"], "fields": ["online", "power_w", "limit_pct", "peak_w"]},
    "pv_ac_module": {"tags": ["source", "domain", "channel"], "fields": ["power_w", "voltage_v", "current_a", "yield_day_kwh"]},
    "pv_dc": {"tags": ["source", "domain", "mppt", "instance"], "fields": ["online", "power_w", "pv_voltage_v", "battery_voltage_v", "yield_today_kwh", "peak_w", "state"]},
    "battery_dc": {"tags": ["source", "domain", "instance", "status"], "fields": ["available", "voltage_v", "current_a", "power_w", "charge_w", "discharge_w", "soc_pct", "time_to_go_s", "consumed_ah"], "optional_fields": True},
    "battery_dc_counters": {"tags": ["source", "domain", "instance"], "fields": [], "optional_fields": True},
    "inverter_ac": {"tags": ["source", "domain"], "fields": ["online", "output_w", "ac_setpoint_w", "target_w", "min_power_w", "max_power_w", "zepc", "ac_output", "temperature_c", "vbat_v", "day_energy_kwh", "total_energy_kwh"]},
    "grid": {"tags": ["source", "domain", "phase"], "fields": ["online", "power_w", "import_w", "export_w", "voltage_v", "current_a", "pf"]},
    "house": {"tags": ["source", "domain"], "fields": ["power_w"]},
    "system": {"tags": ["source", "domain"], "fields": ["pv_total_w", "autarky_pct", "self_consumption_pct"]},
    "system_alarms": {"tags": ["source", "domain"], "fields": ["total", "critical", "warning", "level"]},
    "energy_day": {"tags": ["source", "domain"], "fields": [
        "pv_kwh", "pv_hoymiles_kwh", "pv_mppt1_kwh", "pv_mppt2_kwh", "house_kwh", "grid_import_kwh",
        "grid_export_kwh", "self_consumption_kwh", "autarky_pct", "self_consumption_pct",
        "battery_dc_charge_kwh", "battery_dc_discharge_kwh", "inverter_ac_output_kwh", "conversion_diff_kwh",
        "battery_full_cycles", "battery_capacity_kwh", "specific_yield_kwh_kwp", "pv_peak_kwp",
        "measured_hours", "complete",
    ]},
}


def _num(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _flag(value: Any) -> int:
    return 1 if value else 0


def _online(device: Dict[str, Any]) -> int:
    """1 = Gerät meldet sich online und der MQTT-Stand ist jünger als STALE_AFTER_S (HTTP-Abruf ohne `_ts` gilt als aktuell)."""
    if device.get("online") is False:
        return 0
    ts = device.get("_ts")
    if not ts:
        return 1
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(str(ts))).total_seconds()
    except ValueError:
        return 1
    return _flag(age <= STALE_AFTER_S)


def _point(measurement: str, source: str, domain: str, fields: Dict[str, Any], tags: Optional[Dict[str, Any]] = None) -> Optional["Point"]:
    clean = {}
    for key, value in fields.items():
        if isinstance(value, str):
            clean[key] = value
        elif _num(value) is not None:
            clean[key] = float(value)
    if not clean:
        return None
    point = Point(measurement).tag("source", source).tag("domain", domain)
    for key, value in (tags or {}).items():
        point = point.tag(key, str(value))
    for key, value in clean.items():
        point = point.field(key, value)
    return point


def _instant_ratios(summary: Dict[str, Any]) -> tuple:
    """Momentane Autarkie & Eigenverbrauch in % aus der Live-Summary."""
    hp = _num(summary.get("house_power")) or 0.0
    gp = _num(summary.get("grid_power")) or 0.0
    pv = _num(summary.get("pv_power")) or 0.0
    grid_imp = max(0.0, gp)
    grid_exp = max(0.0, -gp)
    autarky = (hp - grid_imp) / hp * 100.0 if hp > 0 else 0.0
    self_cons = (pv - grid_exp) / pv * 100.0 if pv > 0 else 0.0
    return (max(0.0, min(100.0, autarky)), max(0.0, min(100.0, self_cons)))


def _pts_pv_ac(ahoy: Dict[str, Any]) -> List["Point"]:
    if ahoy.get("total_power") is None:
        return []
    pts = [_point("pv_ac", "hoymiles", "ac", {
        "online": _online(ahoy), "power_w": ahoy.get("total_power"), "limit_pct": ahoy.get("limit_percent"),
        "peak_w": ahoy.get("max_power_w") or PV_PEAK_W["hoymiles"],
    })]
    pts += [_point("pv_ac_module", "hoymiles", "dc", {
        "power_w": ch.get("power"), "voltage_v": ch.get("voltage"),
        "current_a": ch.get("current"), "yield_day_kwh": ch.get("yield_day"),
    }, {"channel": ch.get("ch", "?")}) for ch in (ahoy.get("channels") or [])]
    return pts


def _pts_pv_dc(victron: Dict[str, Any]) -> List["Point"]:
    pts = []
    for index, mppt in enumerate(victron.get("mppts") or []):
        name = f"mppt{index + 1}"
        online = _online({"online": victron.get("online"), **mppt})
        fields = {"online": online, "peak_w": PV_PEAK_W.get(name)}
        if online:
            fields.update({
                "power_w": mppt.get("pv_power"), "pv_voltage_v": mppt.get("pv_voltage"),
                "battery_voltage_v": mppt.get("battery_voltage"), "yield_today_kwh": mppt.get("yield_today"),
            })
            if mppt.get("state") is not None:
                fields["state"] = str(mppt["state"])
        pts.append(_point("pv_dc", "victron", "dc", fields, {"mppt": name, "instance": mppt.get("id", "?")}))
    return pts


def _pts_battery_dc(smartshunt: Dict[str, Any], battery: Dict[str, Any]) -> List["Point"]:
    if not smartshunt or not smartshunt.get("enabled"):
        return []
    status = str(battery.get("status") or smartshunt.get("status") or "unavailable")
    tags = {"instance": smartshunt.get("instance", 290)}
    current = status == "current"
    fields: Dict[str, Any] = {"available": _flag(current)}
    if current:
        fields.update({key: battery.get(key) for key in ("voltage_v", "current_a", "power_w", "charge_w", "discharge_w", "soc_pct", "time_to_go_s", "consumed_ah")})
        fields.update(battery.get("optional") or {})
    pts = [_point("battery_dc", "smartshunt", "dc", fields, {**tags, "status": status})]
    if current and smartshunt.get("device_history"):
        pts.append(_point("battery_dc_counters", "smartshunt", "dc", dict(smartshunt["device_history"]), tags))
    return pts


def _pt_inverter_ac(trucki: Dict[str, Any], inverter: Dict[str, Any]) -> Optional["Point"]:
    online = trucki.get("online") is True
    fields: Dict[str, Any] = {"online": _flag(online)}
    if online:
        fields.update({
            "output_w": inverter.get("output_w"), "ac_setpoint_w": trucki.get("ac_setpoint_w"),
            "target_w": trucki.get("target_w"), "min_power_w": trucki.get("min_power_w"),
            "max_power_w": trucki.get("max_power_w"), "zepc": _flag(trucki.get("zepc")),
            "ac_output": _flag(trucki.get("ac_output")), "temperature_c": trucki.get("temperature"),
            "vbat_v": trucki.get("battery_voltage"), "day_energy_kwh": trucki.get("day_energy_kwh"),
            "total_energy_kwh": trucki.get("total_energy_kwh"),
        })
    return _point("inverter_ac", "trucki", "ac", fields)


def _pts_grid(shelly: Dict[str, Any]) -> List["Point"]:
    pts = [_point("grid", "shelly", "ac", {
        "power_w": ph.get("power"), "voltage_v": ph.get("voltage"), "current_a": ph.get("current"), "pf": ph.get("pf"),
    }, {"phase": ph.get("phase", "?")}) for ph in (shelly.get("phases") or [])]
    total = _num(shelly.get("total_power"))
    if total is not None:
        pts.append(_point("grid", "shelly", "ac", {
            "online": _online(shelly), "power_w": total, "import_w": round(max(0.0, total), 1), "export_w": round(max(0.0, -total), 1),
        }, {"phase": "total"}))
    return pts


def _pt_alarms(data: Dict[str, Any]) -> Optional["Point"]:
    alarms = data.get("alarms")
    if alarms is None:
        return None
    crit = sum(1 for a in alarms if a.get("severity") == "critical")
    warn = sum(1 for a in alarms if a.get("severity") == "warning")
    return _point("system_alarms", "app", "mixed", {
        "total": len(alarms), "critical": crit, "warning": warn, "level": 2 if crit else (1 if warn else 0),
    })


def _build_influx_points(data: Dict[str, Any]) -> list:
    """Live-Punkte je Bereich aus einer collect_live()-Payload; Demo-Modus schreibt nichts."""
    if data.get("demo_mode"):
        return []
    summary = data.get("summary") or {}
    phase2 = data.get("phase2") or {}
    autarky, self_cons = _instant_ratios(summary)
    pts: list = []
    pts += _pts_pv_ac(data.get("ahoy") or {})
    pts += _pts_pv_dc(data.get("victron") or {})
    pts += _pts_battery_dc(data.get("smartshunt") or {}, phase2.get("battery_dc") or {})
    pts.append(_pt_inverter_ac(data.get("trucki") or {}, phase2.get("inverter_ac") or {}))
    pts += _pts_grid(data.get("shelly") or {})
    pts.append(_point("house", "app", "ac", {"power_w": summary.get("house_power")}))
    pts.append(_point("system", "app", "mixed", {
        "pv_total_w": summary.get("pv_power"), "autarky_pct": round(autarky, 1), "self_consumption_pct": round(self_cons, 1),
    }))
    pts.append(_pt_alarms(data))
    return [p for p in pts if p is not None]


def build_energy_day_point(day: date, balance: Dict[str, Any], complete: bool) -> Optional["Point"]:
    """Fest gespeicherte Tagesbilanz; Zeitstempel = 00:00 Ortszeit des Tages."""
    if not balance.get("measurement_available"):
        return None
    dc_ok = balance.get("battery_dc_measurement_available")
    ac_ok = balance.get("inverter_ac_measurement_available")
    fields = {
        "pv_kwh": balance.get("pv_kwh"), "house_kwh": balance.get("consumption_kwh"),
        "grid_import_kwh": balance.get("grid_import_kwh"), "grid_export_kwh": balance.get("grid_export_kwh"),
        "self_consumption_kwh": balance.get("self_consumption_kwh"),
        "autarky_pct": balance.get("autarky_pct"), "self_consumption_pct": balance.get("self_consumption_pct"),
        "pv_hoymiles_kwh": balance.get("pv_hoymiles_kwh"), "pv_mppt1_kwh": balance.get("pv_mppt1_kwh"),
        "pv_mppt2_kwh": balance.get("pv_mppt2_kwh"),
        "battery_dc_charge_kwh": balance.get("battery_dc_charge_kwh") if dc_ok else None,
        "battery_dc_discharge_kwh": balance.get("battery_dc_discharge_kwh") if dc_ok else None,
        "inverter_ac_output_kwh": balance.get("inverter_ac_output_kwh") if ac_ok else None,
        "conversion_diff_kwh": balance.get("conversion_diff_kwh"),
        "battery_full_cycles": balance.get("battery_full_cycles"),
        "battery_capacity_kwh": balance.get("battery_capacity_kwh"),
        "specific_yield_kwh_kwp": balance.get("specific_yield_kwh_kwp"), "pv_peak_kwp": balance.get("pv_peak_kwp"),
        "measured_hours": round((balance.get("measured_duration_s") or 0) / 3600.0, 2),
        "complete": _flag(complete),
    }
    point = _point("energy_day", "app", "mixed", fields)
    return point.time(local_day_bounds(day)[0], WritePrecision.S) if point is not None else None

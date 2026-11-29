"""Tagesenergie aus Snapshots (Trapezintegration) – gemeinsam für App, Verlauf und InfluxDB."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from phase2 import summarize_phase2_points

MAX_ENERGY_GAP_SECONDS = 600

# Hinterlegte PV-Nennleistungen (gespiegelt aus frontend/src/lib/mppt.js).
PV_PEAK_W = {"hoymiles": 1500.0, "mppt1": 1700.0, "mppt2": 1780.0}
PV_PEAK_KWP = sum(PV_PEAK_W.values()) / 1000.0
PV_SOURCE_FIELDS = {"hoymiles": "pv_hoymiles_w", "mppt1": "pv_mppt1_w", "mppt2": "pv_mppt2_w"}


def _safe_power(row: Dict[str, Any], key: str) -> float:
    try:
        return float(row.get(key, 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def _charge_w(row: Dict[str, Any]) -> float:
    value = row.get("battery_charge_w")
    return max(0.0, float(value)) if value is not None else max(0.0, _safe_power(row, "battery_power"))


def _discharge_w(row: Dict[str, Any]) -> float:
    value = row.get("battery_discharge_w")
    return max(0.0, float(value)) if value is not None else max(0.0, -_safe_power(row, "battery_power"))


def _flow_components(row: Dict[str, Any]) -> Dict[str, float]:
    pv = max(0.0, _safe_power(row, "pv_power"))
    if row.get("phase2_source") == "smartshunt":
        charge = max(0.0, _safe_power(row, "pv_dc_power_w"))
        discharge = max(0.0, _safe_power(row, "trucki_ac_output_w"))
    else:
        charge = _charge_w(row)
        discharge = _discharge_w(row)
    pv_ac = max(0.0, pv - charge)
    grid = _safe_power(row, "grid_power")
    grid_export = max(0.0, -grid)
    local_ac = pv_ac + discharge
    export_share = min(1.0, grid_export / local_ac) if local_ac > 0 else 0.0
    pv_export = pv_ac * export_share
    battery_export = discharge * export_share
    return {
        "pv": pv,
        "house": max(0.0, _safe_power(row, "house_power")),
        "grid_import": max(0.0, grid),
        "grid_export": grid_export,
        "charge": charge,
        "discharge": discharge,
        "pv_direct": max(0.0, pv_ac - pv_export),
        "battery_to_house": max(0.0, discharge - battery_export),
        "pv_export": pv_export,
        "battery_export": battery_export,
    }


def _summarize_energy_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    names = ("pv", "house", "grid_import", "grid_export", "charge", "discharge",
             "pv_direct", "battery_to_house", "pv_export", "battery_export")
    totals = {name: 0.0 for name in names}
    measured_seconds = 0.0
    for previous, current in zip(rows, rows[1:]):
        try:
            start = datetime.fromisoformat(previous["ts"])
            end = datetime.fromisoformat(current["ts"])
        except (KeyError, TypeError, ValueError):
            continue
        seconds = (end - start).total_seconds()
        if seconds <= 0 or seconds > MAX_ENERGY_GAP_SECONDS:
            continue
        measured_seconds += seconds
        a, b = _flow_components(previous), _flow_components(current)
        hours = seconds / 3600.0
        for name in names:
            totals[name] += (a[name] + b[name]) / 2.0 * hours

    def kwh(name: str) -> float:
        return totals[name] / 1000.0

    pv = kwh("pv")
    house = kwh("house")
    grid_import = kwh("grid_import")
    grid_export = kwh("grid_export")
    charge = kwh("charge")
    discharge = kwh("discharge")
    pv_direct = kwh("pv_direct")
    battery_to_house = kwh("battery_to_house")
    pv_export = kwh("pv_export")
    battery_export = kwh("battery_export")
    self_consumption = max(0.0, min(pv, pv_direct + charge))
    autarky = ((house - grid_import) / house * 100) if house > 0 else 0.0
    self_percent = (self_consumption / pv * 100) if pv > 0 else 0.0
    ratio = (discharge / charge * 100) if charge > 0.05 else 0.0
    clamp = lambda value: max(0.0, min(100.0, value))
    duration_h = measured_seconds / 3600.0
    has_phase2 = any(row.get("phase2_source") == "smartshunt" for row in rows)
    phase2_points = [{
        "ts": row.get("ts"), "status": row.get("smartshunt_status") or "unavailable",
        "battery_source_ts": row.get("smartshunt_received_at"),
        "battery_dc_power_w": row.get("smartshunt_dc_power_w"),
        "inverter_ac_power_w": row.get("trucki_ac_output_w"),
        "pv_ac_power_w": row.get("pv_ac_power_w"), "pv_dc_power_w": row.get("pv_dc_power_w"),
        "house_ac_power_w": row.get("house_ac_power_w"), "grid_power_w": row.get("grid_power"),
    } for row in rows]
    phase2_totals = summarize_phase2_points(phase2_points) if has_phase2 else {
        "battery_dc_charge_kwh": 0.0, "battery_dc_discharge_kwh": 0.0,
        "inverter_ac_output_kwh": 0.0, "pv_ac_kwh": 0.0, "mppt_dc_kwh": 0.0,
        "house_ac_kwh": 0.0, "grid_import_kwh": 0.0, "grid_export_kwh": 0.0,
        "measurement_available": False, "measured_duration_s": 0.0,
        "battery_dc_measurement_available": False, "battery_dc_measured_duration_s": 0.0,
        "inverter_ac_measurement_available": False, "pv_ac_measurement_available": False,
        "mppt_dc_measurement_available": False, "house_ac_measurement_available": False,
        "grid_measurement_available": False, "sample_count": len(rows),
        "source_note": "Für diesen Zeitraum liegen keine SmartShunt-Phase-2-Felder vor",
    }
    phase2_totals["phase2_grid_import_kwh"] = phase2_totals.pop("grid_import_kwh", 0.0)
    phase2_totals["phase2_grid_export_kwh"] = phase2_totals.pop("grid_export_kwh", 0.0)
    return {
        "pv_kwh": round(pv, 3),
        "consumption_kwh": round(house, 3),
        "grid_import_kwh": round(grid_import, 3),
        "grid_export_kwh": round(grid_export, 3),
        "self_consumption_kwh": round(self_consumption, 3),
        "autarky_pct": round(clamp(autarky), 1),
        "self_consumption_pct": round(clamp(self_percent), 1),
        "avg_pv_w": round(totals["pv"] / duration_h, 1) if duration_h > 0 else 0,
        "avg_house_w": round(totals["house"] / duration_h, 1) if duration_h > 0 else 0,
        "battery_charge_kwh": round(charge, 3),
        "battery_discharge_kwh": round(discharge, 3),
        "pv_direct_kwh": round(pv_direct, 3),
        "battery_to_house_kwh": round(battery_to_house, 3),
        "pv_export_kwh": round(pv_export, 3),
        "battery_export_kwh": round(battery_export, 3),
        "battery_discharge_charge_pct": round(clamp(ratio), 1),
        "round_trip_pct": round(clamp(ratio), 1),
        "phase2_measurement_available": phase2_totals.get("measurement_available", False),
        **phase2_totals,
        "measurement_available": measured_seconds > 0,
        "sample_count": len(rows),
        "measured_duration_s": round(measured_seconds, 1),
    }


def _number(value: Any) -> Optional[float]:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _integrate_sources(rows: List[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    """kWh je PV-Quelle; nur Paare mit beiden Messwerten, Lücken > 600 s zählen nicht."""
    totals = {name: 0.0 for name in PV_SOURCE_FIELDS}
    seconds_by = {name: 0.0 for name in PV_SOURCE_FIELDS}
    for previous, current in zip(rows, rows[1:]):
        try:
            seconds = (datetime.fromisoformat(current["ts"]) - datetime.fromisoformat(previous["ts"])).total_seconds()
        except (KeyError, TypeError, ValueError):
            continue
        if seconds <= 0 or seconds > MAX_ENERGY_GAP_SECONDS:
            continue
        for name, field in PV_SOURCE_FIELDS.items():
            a, b = _number(previous.get(field)), _number(current.get(field))
            if a is None or b is None:
                continue
            totals[name] += (max(0.0, a) + max(0.0, b)) / 2.0 * seconds / 3600.0 / 1000.0
            seconds_by[name] += seconds
    return {name: (round(totals[name], 3) if seconds_by[name] > 0 else None) for name in PV_SOURCE_FIELDS}


def extended_day_balance(rows: List[Dict[str, Any]], capacity_kwh: Optional[float]) -> Dict[str, Any]:
    """App-Tagesbilanz plus PV je Quelle, Wandlungsdifferenz, Vollzyklen und spezifischer Ertrag."""
    base = _summarize_energy_rows(rows)
    sources = _integrate_sources(rows)
    dc_ok = bool(base.get("battery_dc_measurement_available"))
    ac_ok = bool(base.get("inverter_ac_measurement_available"))
    dc_discharge = base.get("battery_dc_discharge_kwh") if dc_ok else None
    capacity = _number(capacity_kwh)
    specific = {
        name: (round(value / (PV_PEAK_W[name] / 1000.0), 3) if value is not None else None)
        for name, value in sources.items()
    }
    return {
        **base,
        "self_consumption_pct": base["self_consumption_pct"] if base.get("pv_kwh") else None,
        "pv_hoymiles_kwh": sources["hoymiles"],
        "pv_mppt1_kwh": sources["mppt1"],
        "pv_mppt2_kwh": sources["mppt2"],
        "pv_sources_measurement_available": any(value is not None for value in sources.values()),
        "conversion_diff_kwh": round(dc_discharge - base["inverter_ac_output_kwh"], 3) if dc_ok and ac_ok else None,
        "battery_capacity_kwh": capacity,
        "battery_full_cycles": round(dc_discharge / capacity, 3) if dc_discharge is not None and capacity and capacity > 0 else None,
        "pv_peak_kwp": round(PV_PEAK_KWP, 3),
        "specific_yield_kwh_kwp": round(base["pv_kwh"] / PV_PEAK_KWP, 3) if base["measurement_available"] else None,
        "specific_yield_hoymiles": specific["hoymiles"],
        "specific_yield_mppt1": specific["mppt1"],
        "specific_yield_mppt2": specific["mppt2"],
    }

"""Dauerhafte Tageswerte (kWh je UTC-Tag) in `energy_days`; bleiben nach dem Löschen der Messpunkte erhalten."""
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from energy_balance import _summarize_energy_rows
from verlauf import load_day_rows, samples_per_day, local_today

PROJECTION = {"_id": 0, "ts": 1, "pv_power": 1, "house_power": 1, "grid_power": 1,
              "battery_power": 1, "battery_charge_w": 1, "battery_discharge_w": 1,
              "phase2_source": 1, "pv_ac_power_w": 1, "pv_dc_power_w": 1,
              "trucki_ac_output_w": 1, "smartshunt_dc_power_w": 1,
              "smartshunt_status": 1, "smartshunt_received_at": 1, "house_ac_power_w": 1}
MAX_DAY_ROWS = 20000
VALUES = ("pv_kwh", "self_kwh", "import_kwh", "export_kwh")


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def safe_first_day(cfg: Dict[str, Any], first: date) -> date:
    """Nur Tage nachtragen, die von der Aufbewahrung noch nicht angeschnitten sind."""
    ret = cfg.get("retention") or {}
    days = int(ret.get("days", 21) or 0)
    if not ret.get("enabled", True) or days <= 0:
        return first
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    return max(first, cutoff.date() + timedelta(days=1))


async def summarize_day(db, day: date) -> Optional[Dict[str, Any]]:
    """Tageswerte eines UTC-Tags aus den Snapshots; None ohne Messdauer."""
    query = {"ts": {"$gte": day.isoformat(), "$lt": (day + timedelta(days=1)).isoformat()}}
    rows = await db.snapshots.find(query, PROJECTION).sort("ts", 1).to_list(MAX_DAY_ROWS)
    return _day_values(day, rows)


def _day_values(day, rows):
    summary = _summarize_energy_rows(rows)
    if not summary["measurement_available"]:
        return None
    return {
        "period": day.isoformat(),
        "pv_kwh": round(summary["pv_kwh"], 3),
        "self_kwh": round(summary["self_consumption_kwh"], 3),
        "import_kwh": round(summary["grid_import_kwh"], 3),
        "export_kwh": round(summary["grid_export_kwh"], 3),
    }


async def berlin_days(db, cfg, limit: int) -> List[Dict[str, Any]]:
    """Local chart archive. UTC aggregates cannot reconstruct Berlin midnights."""
    today = local_today()
    first = today - timedelta(days=limit - 1)
    safe = safe_first_day(cfg, first)
    query = {"_id": {"$gte": first.isoformat(), "$lt": today.isoformat()}}
    saved = {d["_id"]: d async for d in db.energy_days_berlin.find(query)}
    counts = await samples_per_day(db, safe, today, PROJECTION)
    for day, (count, revision) in sorted(counts.items()):
        key = day.isoformat()
        cached = saved.get(key, {})
        if day < safe or count < cached.get("samples", 0) or cached.get("revision") == revision:
            continue
        rows = await load_day_rows(db, day, fields=tuple(k for k in PROJECTION if k != "_id"))
        values = _day_values(day, rows)
        if values:
            saved[key] = values
            if day < today:
                await db.energy_days_berlin.update_one(
                    {"_id": key}, {"$set": {**values, "samples": len(rows), "revision": revision}}, upsert=True
                )
        elif cached.get("revision") and len(rows) == count:
            await db.energy_days_berlin.delete_one({"_id": key, "revision": cached["revision"]})
            saved.pop(key, None)
    return [saved[key] for key in sorted(saved)]


async def ensure_days(db, first: date, last: date) -> int:
    """Abgeschlossene Tage mit Messpunkten, aber ohne gespeicherte Tageswerte mit Messdauer, nachtragen."""
    if first > last:
        return 0
    pipeline = [
        {"$match": {"ts": {"$gte": first.isoformat(), "$lt": (last + timedelta(days=1)).isoformat()}}},
        {"$group": {"_id": {"$substrBytes": ["$ts", 0, 10]}}},
    ]
    with_data = {group["_id"] async for group in db.snapshots.aggregate(pipeline)}
    if not with_data:
        return 0
    # nur Tage mit echten Messwerten gelten als erledigt; Marker ohne Messdauer (`measured: False`) werden neu
    # berechnet, sobald für den Tag (wieder) Messpunkte vorliegen, z. B. nach einem späteren Import
    stored = {doc["_id"] async for doc in db.energy_days.find({"_id": {"$in": sorted(with_data)}, "measured": True}, {"_id": 1})}
    missing = sorted(with_data - stored)
    for key in missing:
        doc = await summarize_day(db, date.fromisoformat(key))
        values = {**doc, "measured": True} if doc else {"period": key, "measured": False}
        values["stored_at"] = datetime.now(timezone.utc).isoformat()
        await db.energy_days.update_one({"_id": key}, {"$set": values}, upsert=True)
    return len(missing)


async def load_days(db, first: date, last: date) -> List[Dict[str, Any]]:
    query = {"_id": {"$gte": first.isoformat(), "$lte": last.isoformat()}, "measured": True}
    cursor = db.energy_days.find(query, {"_id": 0, "period": 1, **{k: 1 for k in VALUES}}).sort("_id", 1)
    return await cursor.to_list(2000)


def to_buckets(days: List[Dict[str, Any]], period: str) -> List[Dict[str, Any]]:
    """Tageswerte als Tages- oder Monatsbalken (Monat = Summe der Tage)."""
    if period == "day":
        return [{"period": d["period"], **{k: round(d[k], 2) for k in VALUES}} for d in days]
    months: Dict[str, Dict[str, float]] = {}
    for d in days:
        month = months.setdefault(d["period"][:7], {k: 0.0 for k in VALUES})
        for k in VALUES:
            month[k] += d[k]
    return [{"period": key, **{k: round(v, 2) for k, v in vals.items()}} for key, vals in sorted(months.items())]

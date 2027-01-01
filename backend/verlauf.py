"""Kalendertage (Europe/Berlin) für Verlauf, Vergleich, Druck und InfluxDB-Tagesbilanz."""
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("Europe/Berlin")
BUCKET_MINUTES = 5
MAX_DAY_ROWS = 30000
CURVE_FIELDS = ("pv", "house", "grid", "battery", "soc", "sun_ac")


def local_today(now: Optional[datetime] = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(LOCAL_TZ).date()


def parse_day(value: str) -> date:
    return date.fromisoformat(value)


def local_day_bounds(day: date) -> tuple:
    """UTC-Grenzen 00:00–24:00 Ortszeit; Zeitumstellungstage haben 23 bzw. 25 Stunden."""
    start = datetime.combine(day, time(0), LOCAL_TZ).astimezone(timezone.utc)
    end = datetime.combine(day + timedelta(days=1), time(0), LOCAL_TZ).astimezone(timezone.utc)
    return start, end


def map_battery_fields(row: Dict[str, Any]) -> Dict[str, Any]:
    """Batterie nur aus SmartShunt; alte Snapshots ohne Phase-2-Quelle bleiben nicht verfügbar."""
    row["legacy_battery_power"] = row.get("battery_power")
    if row.get("phase2_source") == "smartshunt":
        row["battery_power"] = row.get("smartshunt_dc_power_w")
        row["battery_soc"] = row.get("smartshunt_soc_pct")
        row["battery_voltage_v"] = row.get("smartshunt_voltage_v")
        row["battery_current_a"] = row.get("smartshunt_current_a")
        row["battery_source"] = "smartshunt"
    else:
        row["battery_power"] = None
        row["battery_soc"] = None
        row["battery_source"] = "unavailable"
    return row


def _value(row: Dict[str, Any], key: str) -> Optional[float]:
    try:
        return float(row[key]) if row.get(key) is not None else None
    except (TypeError, ValueError):
        return None


def day_buckets(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """5-Minuten-Mittel je Uhrzeit-Slot (0–287); fehlende Werte bleiben None statt 0."""
    slots: Dict[int, Dict[str, List[float]]] = {}
    for raw in rows:
        try:
            local = datetime.fromisoformat(raw["ts"]).astimezone(LOCAL_TZ)
        except (KeyError, TypeError, ValueError):
            continue
        row = map_battery_fields(dict(raw))
        values = {
            "pv": _value(row, "pv_power"), "house": _value(row, "house_power"),
            "grid": _value(row, "grid_power"), "battery": _value(row, "battery_power"),
            "soc": _value(row, "battery_soc"), "sun_ac": _value(row, "trucki_ac_output_w"),
        }
        slot = slots.setdefault((local.hour * 60 + local.minute) // BUCKET_MINUTES, {f: [] for f in CURVE_FIELDS})
        for field, value in values.items():
            if value is not None:
                slot[field].append(value)
    out = []
    for index in sorted(slots):
        slot = slots[index]
        out.append({
            "slot": index, "tod": index * BUCKET_MINUTES,
            **{f: (round(sum(v) / len(v), 1) if v else None) for f, v in slot.items()},
        })
    return out


async def load_day_rows(db, day: date, live_only: bool = False, fields: Optional[tuple] = None) -> List[Dict[str, Any]]:
    start, end = local_day_bounds(day)
    query: Dict[str, Any] = {"ts": {"$gte": start.isoformat(), "$lt": end.isoformat()}}
    if live_only:
        query["demo"] = False
    projection: Dict[str, int] = {"_id": 0, **{f: 1 for f in fields}} if fields else {"_id": 0}
    cursor = db.snapshots.find(query, projection).sort("ts", 1).limit(MAX_DAY_ROWS)
    return await cursor.to_list(MAX_DAY_ROWS)


async def samples_per_day(db, first: date, last: date, fields=("pv_power",)) -> Dict[date, tuple[int, str]]:
    """Messpunkte je Ortstag mit einer Abfrage: Gruppen je UTC-Stunde, Berlin-Versatz ist immer ganzstündig."""
    start, _ = local_day_bounds(first)
    _, end = local_day_bounds(last)
    # Include the timestamp so moving a reading also invalidates the integral.
    # Decimal sums preserve all 64 bits, independent of MongoDB scan order.
    content = {field: "$" + field for field in ("ts", *fields) if field != "_id"}
    pipeline = [
        {"$match": {"ts": {"$gte": start.isoformat(), "$lt": end.isoformat()}}},
        {"$group": {"_id": {"$substrBytes": ["$ts", 0, 13]}, "n": {"$sum": 1},
                    "revision": {"$sum": {"$toDecimal": {"$toHashedIndexKey": content}}}}},
    ]
    totals = {}
    async for group in db.snapshots.aggregate(pipeline):
        day = datetime.fromisoformat(f"{group['_id']}:00:00+00:00").astimezone(LOCAL_TZ).date()
        count, revision = totals.get(day, (0, 0))
        totals[day] = count + group["n"], revision + int(group["revision"].to_decimal())
    return {day: (n, str(rev)) for day, (n, rev) in totals.items()}


def best_days_by_month(days: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Ertragsstärkster Tag je Monat (höchster PV-Ertrag > 0; bei Gleichstand der frühere Tag)."""
    best: Dict[str, Dict[str, Any]] = {}
    for item in days:
        value = item.get("pv_kwh")
        if value is None or value <= 0:
            continue
        month = item["date"][:7]
        if month not in best or value > best[month]["pv_kwh"]:
            best[month] = {"date": item["date"], "pv_kwh": value}
    return best

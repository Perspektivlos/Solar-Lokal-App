"""Geräte-Auslastung je Ortstag und Monat mit Hinweisen zu Über-/Unterauslastung."""
from datetime import date, datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, HTTPException

from device_utilization import DEVICES, FIELDS, day_hints, month_summary, stored_days, summarize_devices
from energy_days import safe_first_day
from server import db, get_config
from verlauf import LOCAL_TZ, load_day_rows, local_today

router = APIRouter(prefix="/devices", tags=["device-utilization"])
META = [{k: d[k] for k in ("key", "label", "kind", "nominal_w", "nominal_label")} for d in DEVICES]


def _month_bounds(value: str) -> Tuple[date, date]:
    year, month = (int(part) for part in value.split("-")[:2])
    first = date(year, month, 1)
    following = date(year + month // 12, month % 12 + 1, 1)
    return first, following - timedelta(days=1)


async def _first_day() -> Optional[str]:
    stored = await db.device_days.find_one({"measured": True}, {"_id": 1}, sort=[("_id", 1)])
    snap = await db.snapshots.find_one({}, {"_id": 0, "ts": 1}, sort=[("ts", 1)])
    candidates = [stored["_id"]] if stored else []
    if snap and snap.get("ts"):
        candidates.append(datetime.fromisoformat(snap["ts"]).astimezone(LOCAL_TZ).date().isoformat())
    return min(candidates) if candidates else None


async def _day_devices(cfg: Dict[str, Any], day: date, today: date) -> Optional[Dict[str, Any]]:
    if day == today:
        return summarize_devices(await load_day_rows(db, today, fields=FIELDS))
    days = await stored_days(db, day, day, safe_first_day(cfg, day), today)
    return days[0]["devices"] if days else None


@router.get("/utilization")
async def device_utilization(day: Optional[str] = None, month: Optional[str] = None) -> Dict[str, Any]:
    today = local_today()
    try:
        selected = date.fromisoformat(day) if day else today
        first, last = _month_bounds(month or selected.isoformat())
    except ValueError:
        raise HTTPException(status_code=400, detail="Ungültiges Datum (Tag JJJJ-MM-TT, Monat JJJJ-MM)")
    if selected > today or first > today:
        raise HTTPException(status_code=400, detail="Datum liegt in der Zukunft")
    cfg = await get_config()
    devices = await _day_devices(cfg, selected, today)
    measured = bool(devices) and any(v.get("measured") for v in devices.values())
    days = await stored_days(db, first, min(last, today - timedelta(days=1)), safe_first_day(cfg, first), today)
    if first <= today <= last:
        current = devices if selected == today else await _day_devices(cfg, today, today)
        if any(v.get("measured") for v in current.values()):
            days.append({"date": today.isoformat(), "devices": current})
    daily = [{"date": d["date"], "devices": {k: {f: v.get(f) for f in ("kwh", "full_load_h", "peak_pct")} for k, v in d["devices"].items()}} for d in days]
    return {
        "devices": META,
        "today": today.isoformat(),
        "first_day": await _first_day(),
        "day": {"date": selected.isoformat(), "measured": measured, "devices": devices or {}, "hints": day_hints(devices) if measured else []},
        "month": {"month": first.isoformat()[:7], **month_summary(days), "daily": daily},
    }

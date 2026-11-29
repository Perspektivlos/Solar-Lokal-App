"""Verlauf-Vorschau: verfügbare Kalendertage und Tagesdaten (Kurven + Bilanz) je Ortstag."""
from datetime import date, timedelta
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, HTTPException

from energy_balance import _summarize_energy_rows, extended_day_balance
from server import db, get_config
from verlauf import BUCKET_MINUTES, LOCAL_TZ, best_days_by_month, day_buckets, load_day_rows, local_day_bounds, local_today, parse_day

router = APIRouter(prefix="/verlauf", tags=["verlauf-preview"])

# PV-Ertrag abgeschlossener Tage; ungültig, sobald sich die Zahl der Messpunkte ändert.
_pv_day_cache: Dict[str, Tuple[int, Optional[float]]] = {}


async def _day_pv_kwh(day: date, samples: int, today: date) -> Optional[float]:
    key = day.isoformat()
    cached = _pv_day_cache.get(key)
    if day < today and cached and cached[0] == samples:
        return cached[1]
    balance = _summarize_energy_rows(await load_day_rows(db, day))
    value = balance["pv_kwh"] if balance.get("measurement_available") else None
    _pv_day_cache[key] = (samples, value)
    return value


@router.get("/days")
async def verlauf_days(days: int = 0) -> Dict[str, Any]:
    cfg = await get_config()
    retention = cfg.get("retention") or {}
    span = int(days) if days > 0 else int(retention.get("days", 30) or 30)
    span = max(1, min(span, 400))
    today = local_today()
    available = []
    for offset in range(span + 1):
        day = today - timedelta(days=offset)
        start, end = local_day_bounds(day)
        count = await db.snapshots.count_documents({"ts": {"$gte": start.isoformat(), "$lt": end.isoformat()}})
        if count:
            available.append({"date": day.isoformat(), "samples": count, "pv_kwh": await _day_pv_kwh(day, count, today)})
    available.reverse()
    return {
        "tz": str(LOCAL_TZ), "today": today.isoformat(),
        "oldest_checked": (today - timedelta(days=span)).isoformat(),
        "days": available,
        "best_by_month": best_days_by_month(available),
    }


@router.get("/day")
async def verlauf_day(date: str) -> Dict[str, Any]:
    try:
        day = parse_day(date)
    except ValueError:
        raise HTTPException(400, "date muss im Format JJJJ-MM-TT angegeben werden")
    today = local_today()
    if day > today:
        raise HTTPException(400, "Zukünftige Tage haben keine Messwerte")
    cfg = await get_config()
    rows = await load_day_rows(db, day)
    start, end = local_day_bounds(day)
    capacity = (cfg.get("display") or {}).get("usable_kwh")
    return {
        "date": day.isoformat(), "tz": str(LOCAL_TZ), "is_today": day == today,
        "start": start.isoformat(), "end": end.isoformat(),
        "hours": round((end - start).total_seconds() / 3600.0, 1),
        "bucket_minutes": BUCKET_MINUTES,
        "sample_count": len(rows),
        "first_ts": rows[0]["ts"] if rows else None,
        "last_ts": rows[-1]["ts"] if rows else None,
        "demo_rows": sum(1 for row in rows if row.get("demo")),
        "demo_mode": bool(cfg.get("demo_mode")),
        "buckets": day_buckets(rows),
        "balance": extended_day_balance(rows, capacity),
    }

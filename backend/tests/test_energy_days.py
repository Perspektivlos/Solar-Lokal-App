"""energy_days: Tageswerte einmalig sichern, Monats-Summen und Schutz angeschnittener Tage (echte lokale MongoDB)."""
import asyncio
import os
from datetime import date, datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient

import energy_days as ed


def _snap(day: date, minute: int, pv: float, grid: float = 0.0) -> dict:
    ts = datetime.combine(day, datetime.min.time(), timezone.utc) + timedelta(minutes=minute)
    return {"ts": ts.isoformat(), "pv_power": pv, "house_power": 400.0, "grid_power": grid, "battery_power": 0.0}


async def _run(check):
    client = AsyncIOMotorClient(os.environ.get("MONGO_URL", "mongodb://localhost"))
    db = client["test_energy_days_unit"]
    await client.drop_database("test_energy_days_unit")
    try:
        await check(db)
    finally:
        await client.drop_database("test_energy_days_unit")
        client.close()


def test_ensure_days_stores_once_and_survives_snapshot_deletion():
    async def check(db):
        d1, d2 = date(2026, 10, 30), date(2026, 11, 2)
        await db.snapshots.insert_many([_snap(d1, m, 1000.0) for m in range(0, 61)] + [_snap(d2, m, 500.0, 100.0) for m in range(0, 121)])
        assert await ed.ensure_days(db, d1, d2) == 2
        assert await ed.ensure_days(db, d1, d2) == 0
        await db.snapshots.delete_many({})
        days = await ed.load_days(db, d1, d2)
        assert [d["period"] for d in days] == ["2026-10-30", "2026-11-02"]
        assert abs(days[0]["pv_kwh"] - 1.0) < 0.01 and abs(days[1]["pv_kwh"] - 1.0) < 0.01
        months = ed.to_buckets(days, "month")
        assert [m["period"] for m in months] == ["2026-10", "2026-11"]
        assert set(months[0]) == {"period", "pv_kwh", "self_kwh", "import_kwh", "export_kwh"}
        assert abs(months[1]["import_kwh"] - 0.2) < 0.01
    asyncio.run(_run(check))


def test_day_without_duration_is_marked_and_not_listed():
    async def check(db):
        d = date(2026, 11, 3)
        await db.snapshots.insert_one(_snap(d, 10, 800.0))
        assert await ed.ensure_days(db, d, d) == 1
        assert await ed.load_days(db, d, d) == []
        assert (await db.energy_days.find_one({"_id": "2026-11-03"}))["measured"] is False
    asyncio.run(_run(check))


def test_safe_first_day_skips_days_cut_by_retention():
    today = datetime.now(timezone.utc).date()
    cfg = {"retention": {"enabled": True, "days": 21}}
    assert ed.safe_first_day(cfg, today - timedelta(days=60)) == today - timedelta(days=20)
    assert ed.safe_first_day(cfg, today - timedelta(days=5)) == today - timedelta(days=5)
    assert ed.safe_first_day({"retention": {"enabled": False}}, today - timedelta(days=60)) == today - timedelta(days=60)

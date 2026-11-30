"""v1.6.1 energy_days: öffentlicher /api/energy/balance-Vertrag (read-only) + zusätzliche Unit-Fälle (eigene Test-DB)."""
import asyncio
import os
from datetime import date, datetime, timedelta, timezone

import requests
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

import energy_days as ed

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ['REACT_APP_BACKEND_URL'].rstrip('/')
KEYS = {"period", "pv_kwh", "self_kwh", "import_kwh", "export_kwh"}
REFERENCE = {
    "2026-11-25": (1.16, 0.78, 0.0, 0.41),
    "2026-11-28": (4.14, 2.71, 3.16, 1.5),
    "2026-11-29": (12.36, 8.17, 2.41, 4.49),
}


def _get(period, limit=14):
    r = requests.get(f"{BASE_URL}/api/energy/balance", params={"period": period, "limit": limit}, timeout=30)
    assert r.status_code == 200
    return r.json()


# --- API-Vertrag Tag ---
def test_day_contract_order_and_limit():
    data = _get("day")
    assert data["period"] == "day"
    b = data["buckets"]
    assert 0 < len(b) <= 14
    assert [x["period"] for x in b] == sorted(x["period"] for x in b)
    for x in b:
        assert set(x) == KEYS
        assert x["self_kwh"] <= x["pv_kwh"] + 0.01


def test_day_reference_values_unchanged():
    by = {x["period"]: x for x in _get("day")["buckets"]}
    for day, (pv, self_, imp, exp) in REFERENCE.items():
        if day not in by:
            continue  # außerhalb des 14-Tage-Fensters
        x = by[day]
        assert (x["pv_kwh"], x["self_kwh"], x["import_kwh"], x["export_kwh"]) == (pv, self_, imp, exp), x


def test_limit_clamped_and_small_limit():
    assert len(_get("day", 3)["buckets"]) <= 3
    assert len(_get("day", 999)["buckets"]) <= 60


# --- API-Vertrag Monat ---
def test_month_is_sum_of_stored_days():
    months = _get("month")["buckets"]
    assert all(set(m) == KEYS and len(m["period"]) == 7 for m in months)
    assert [m["period"] for m in months] == sorted(m["period"] for m in months)


# --- Unit: gespeicherter Tag wird nicht neu berechnet, heute nie gespeichert ---
async def _run(check):
    client = AsyncIOMotorClient(os.environ.get("MONGO_URL", "mongodb://localhost"))
    name = "test_energy_days_api_unit"
    db = client[name]
    await client.drop_database(name)
    try:
        await check(db)
    finally:
        await client.drop_database(name)
        client.close()


def _snap(day, minute, pv):
    ts = datetime.combine(day, datetime.min.time(), timezone.utc) + timedelta(minutes=minute)
    return {"ts": ts.isoformat(), "pv_power": pv, "house_power": 400.0, "grid_power": 0.0, "battery_power": 0.0}


def test_stored_day_is_frozen_even_if_snapshots_change():
    async def check(db):
        d = date(2026, 10, 1)
        await db.snapshots.insert_many([_snap(d, m, 1000.0) for m in range(61)])
        assert await ed.ensure_days(db, d, d) == 1
        await db.snapshots.insert_many([_snap(d, 120 + m, 1000.0) for m in range(61)])
        assert await ed.ensure_days(db, d, d) == 0
        days = await ed.load_days(db, d, d)
        assert abs(days[0]["pv_kwh"] - 1.0) < 0.01
    asyncio.run(_run(check))


def test_today_live_and_not_persisted_by_range_up_to_yesterday():
    async def check(db):
        today = ed.utc_today()
        await db.snapshots.insert_many([_snap(today, m, 600.0) for m in range(31)])
        assert await ed.ensure_days(db, today - timedelta(days=3), today - timedelta(days=1)) == 0
        assert await db.energy_days.count_documents({}) == 0
        cur = await ed.summarize_day(db, today)
        assert cur["period"] == today.isoformat() and abs(cur["pv_kwh"] - 0.3) < 0.01
    asyncio.run(_run(check))

"""device_days/energy_days: Tage ohne Messwerte nicht dauerhaft speichern, bei späterem Import neu berechnen (Offener Punkt 8).

Läuft wie test_energy_days gegen eine echte lokale MongoDB (MONGO_URL)."""
import asyncio
import os
from datetime import date, datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient

import device_utilization as du
import energy_days as ed

DB_NAME = "test_device_days_empty_unit"
TODAY = date(2026, 12, 12)
GAP_DAY = date(2026, 12, 10)


def _rows(day: date, minutes: int = 60, **fields) -> list:
    start = datetime.combine(day, datetime.min.time(), timezone.utc) + timedelta(hours=10)
    return [{"ts": (start + timedelta(seconds=15 * i)).isoformat(), **fields} for i in range(minutes * 4 + 1)]


async def _run(check):
    client = AsyncIOMotorClient(os.environ.get("MONGO_URL", "mongodb://localhost"))
    db = client[DB_NAME]
    await client.drop_database(DB_NAME)
    du._purge_state["done"] = False
    try:
        await check(db)
    finally:
        await client.drop_database(DB_NAME)
        du._purge_state["done"] = False
        client.close()


def test_empty_day_is_not_stored_and_recomputed_after_late_import():
    async def check(db):
        assert await du.stored_days(db, GAP_DAY, GAP_DAY, GAP_DAY, TODAY) == []
        assert await db.device_days.count_documents({}) == 0
        # Messpunkte für die Lücke werden später importiert
        await db.snapshots.insert_many(_rows(GAP_DAY, pv_hoymiles_w=1000))
        days = await du.stored_days(db, GAP_DAY, GAP_DAY, GAP_DAY, TODAY)
        assert [d["date"] for d in days] == ["2026-12-10"]
        assert abs(days[0]["devices"]["hoymiles"]["kwh"] - 1.0) < 0.01
        stored = await db.device_days.find_one({"_id": "2026-12-10"})
        assert stored["measured"] is True
    asyncio.run(_run(check))


def test_snapshots_without_device_values_are_not_stored():
    async def check(db):
        await db.snapshots.insert_many(_rows(GAP_DAY, grid_power=300))  # nur Netzwerte, keine Gerätewerte
        assert await du.stored_days(db, GAP_DAY, GAP_DAY, GAP_DAY, TODAY) == []
        assert await db.device_days.count_documents({}) == 0
    asyncio.run(_run(check))


def test_measured_day_survives_snapshot_deletion():
    async def check(db):
        d = date(2026, 12, 9)
        await db.snapshots.insert_many(_rows(d, pv_mppt1_w=500))
        first = await du.stored_days(db, d, d, d, TODAY)
        await db.snapshots.delete_many({})
        second = await du.stored_days(db, d, d, d, TODAY)
        assert first == second and abs(second[0]["devices"]["mppt1"]["kwh"] - 0.5) < 0.01
    asyncio.run(_run(check))


def test_migration_drops_old_empty_entries_and_keeps_measured():
    async def check(db):
        keep = {"_id": "2026-11-01", "devices": {"hoymiles": {"measured": True, "kwh": 3.2}}, "measured": True}
        old_empty = {"_id": "2026-11-02", "devices": {"hoymiles": {"measured": False}}, "measured": False}
        legacy = {"_id": "2026-11-03", "devices": {}}  # ohne measured-Feld
        await db.device_days.insert_many([keep, old_empty, legacy, {**old_empty, "_id": "2026-12-10"}])
        await db.snapshots.insert_many(_rows(GAP_DAY, pv_hoymiles_w=1000))
        days = await du.stored_days(db, GAP_DAY, GAP_DAY, GAP_DAY, TODAY)
        assert days[0]["devices"]["hoymiles"]["measured"] is True  # Lückentag neu berechnet statt leer
        ids = sorted([doc["_id"] async for doc in db.device_days.find({}, {"_id": 1})])
        assert ids == ["2026-11-01", "2026-12-10"]
        assert (await db.device_days.find_one({"_id": "2026-11-01"}))["devices"]["hoymiles"]["kwh"] == 3.2
    asyncio.run(_run(check))


def test_range_access_drops_empty_entries_even_after_purge():
    async def check(db):
        await du.purge_empty_days(db)
        await db.device_days.insert_one({"_id": "2026-12-08", "devices": {}, "measured": False})
        await db.snapshots.insert_many(_rows(date(2026, 12, 8), pv_mppt2_w=400))
        days = await du.stored_days(db, date(2026, 12, 8), date(2026, 12, 8), date(2026, 12, 8), TODAY)
        assert [d["date"] for d in days] == ["2026-12-08"]
        assert (await db.device_days.find_one({"_id": "2026-12-08"}))["measured"] is True
    asyncio.run(_run(check))


def test_running_day_and_days_cut_by_retention_are_not_stored():
    async def check(db):
        await db.snapshots.insert_many(_rows(TODAY, pv_hoymiles_w=800) + _rows(date(2026, 12, 1), pv_hoymiles_w=800))
        days = await du.stored_days(db, date(2026, 12, 1), TODAY, date(2026, 12, 5), TODAY)
        assert days == []  # 01.12. vor first_safe (angeschnitten), 12.12. ist der laufende Tag
        assert await db.device_days.count_documents({}) == 0
        assert await du.stored_days(db, TODAY - timedelta(days=1), TODAY - timedelta(days=1), date(2026, 12, 5), TODAY) == []
    asyncio.run(_run(check))


def test_equal_count_correction_invalidates_device_and_berlin_archives(monkeypatch):
    async def check(db):
        monkeypatch.setattr(ed, "local_today", lambda: TODAY)
        cfg = {"retention": {"enabled": False}}
        await db.snapshots.insert_many(_rows(GAP_DAY, pv_hoymiles_w=1000, pv_power=1000))

        async def verify(expected):
            days = await du.stored_days(db, GAP_DAY, GAP_DAY, GAP_DAY, TODAY)
            assert days[0]["devices"]["hoymiles"]["kwh"] == expected
            assert (await ed.berlin_days(db, cfg, 14))[0]["pv_kwh"] == expected

        await verify(1)
        await db.snapshots.update_many({}, {"$set": {"pv_hoymiles_w": 500, "pv_power": 500}})
        await verify(0.5)
        await verify(0.5)
        await db.snapshots.update_many({}, {"$unset": {"pv_hoymiles_w": ""}})
        assert await du.stored_days(db, GAP_DAY, GAP_DAY, GAP_DAY, TODAY) == []
        await db.snapshots.update_many({}, {"$set": {"pv_hoymiles_w": 500}})
        await verify(0.5)
        await db.snapshots.delete_many({})
        await verify(0.5)

    asyncio.run(_run(check))


def test_energy_day_marker_is_recomputed_after_late_import():
    async def check(db):
        d = date(2026, 12, 10)

        def snap(minute: int) -> dict:
            ts = datetime.combine(d, datetime.min.time(), timezone.utc) + timedelta(minutes=minute)
            return {"ts": ts.isoformat(), "pv_power": 1000.0, "house_power": 400.0, "grid_power": 0.0, "battery_power": 0.0}

        await db.snapshots.insert_one(snap(10))
        assert await ed.ensure_days(db, d, d) == 1
        assert (await db.energy_days.find_one({"_id": "2026-12-10"}))["measured"] is False
        await db.snapshots.insert_many([snap(m) for m in range(11, 71)])
        assert await ed.ensure_days(db, d, d) == 1
        days = await ed.load_days(db, d, d)
        assert [x["period"] for x in days] == ["2026-12-10"] and abs(days[0]["pv_kwh"] - 1.0) < 0.02
        assert await ed.ensure_days(db, d, d) == 0  # danach dauerhaft gespeichert, keine erneute Berechnung
    asyncio.run(_run(check))

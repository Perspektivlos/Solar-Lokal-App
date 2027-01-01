import asyncio
from bson.decimal128 import Decimal128
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import device_utilization as du
import energy_days
from energy_balance import extended_day_balance
from verlauf import local_day_bounds
import server  # Register routes in application order.
import routes
import mqtt_client as mqtt


def test_berlin_bars_match_verlauf_on_both_dst_days(monkeypatch):
    class Archive:
        async def find(self, query):
            for item in ():
                yield item

        update_one = AsyncMock()

    db = SimpleNamespace(energy_days_berlin=Archive())
    for day, hours in [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)]:
        start, end = local_day_bounds(day)
        rows = [{"ts": (start + timedelta(minutes=i)).isoformat(), "pv_power": 1000,
                 "house_power": 800, "grid_power": -200}
                for i in range(hours * 60)]
        assert datetime.fromisoformat(rows[-1]["ts"]) == end - timedelta(minutes=1)
        monkeypatch.setattr(energy_days, "local_today", lambda: day + timedelta(days=1))
        monkeypatch.setattr(energy_days, "samples_per_day", AsyncMock(return_value={day: (len(rows), "1")}))
        monkeypatch.setattr(energy_days, "load_day_rows", AsyncMock(return_value=rows))
        days = asyncio.run(energy_days.berlin_days(db, {"retention": {"enabled": False}}, 14))
        assert days[0]["pv_kwh"] == extended_day_balance(rows, None)["pv_kwh"]
        assert days[0]["pv_kwh"] == round(hours - 1 / 60, 3)


def test_status_update_does_not_refresh_old_power(monkeypatch):
    now = datetime.now(timezone.utc)
    old = (now - timedelta(days=1)).isoformat()
    monkeypatch.setitem(mqtt._mqtt_data, "ahoy", {"raw": {}})
    monkeypatch.setitem(mqtt._mqtt_data, "trucki", {"raw": {}})
    mqtt._handle_ahoy_topic("venus/pv/ahoydtu/HM1500/total", b'{"P_AC":320}', old)
    mqtt._handle_ahoy_topic("venus/pv/ahoydtu/HM1500/available", b"2", now.isoformat())
    assert mqtt.fetch_ahoy_from_mqtt()["total_power"] is None
    mqtt._handle_ahoy_topic("venus/pv/ahoydtu/HM1500/ch0", b'{"P_AC":0}', now.isoformat())
    assert mqtt.fetch_ahoy_from_mqtt()["total_power"] == 0
    mqtt._handle_trucki_topic("trucki", "ACDISPLAY", b"320", old)
    mqtt._handle_trucki_topic("trucki", "ACSETPOINT", b"100", now.isoformat())
    assert mqtt.fetch_trucki_from_mqtt()["ac_display_w"] is None


def test_victron_status_cannot_refresh_an_old_power_reading(monkeypatch):
    now = datetime.now(timezone.utc)
    old = (now - timedelta(hours=1)).isoformat()
    monkeypatch.setitem(mqtt._mqtt_data, "victron", {"instances": {}, "system": {}})
    cfg = {"enabled": True, "instances": [288]}
    topic = "N/test/solarcharger/288/"
    mqtt._handle_victron_topic(topic + "Yield/Power", b"320", old)
    mqtt._handle_victron_topic("N/test/system/0/Dc/Pv/Power", b"320", old)
    mqtt._handle_victron_topic(topic + "State", b"3", now.isoformat())
    assert mqtt.fetch_victron_from_mqtt(cfg)["total_power"] is None
    mqtt._handle_victron_topic(topic + "Yield/Power", b"0", now.isoformat())
    reading = mqtt.fetch_victron_from_mqtt(cfg)
    assert reading["total_power"] == 0
    assert reading["power_ts"] == now.isoformat()


def test_missing_shelly_total_needs_all_phases(monkeypatch):
    monkeypatch.setitem(mqtt._mqtt_data, "shelly", {"online": True})
    topic = "venus/grid/shellypro/status/em:0"
    now = datetime.now(timezone.utc).isoformat()
    mqtt._handle_shelly_topic(topic, b'{"a_act_power":10}', now)
    assert mqtt.fetch_shelly_from_mqtt()["total_power"] is None
    mqtt._handle_shelly_topic(topic, b'{"total_act_power":0}', now)
    assert mqtt.fetch_shelly_from_mqtt()["total_power"] == 0


def test_empty_roadmap_stays_empty(monkeypatch):
    collection = SimpleNamespace(find_one=AsyncMock(return_value={"items": []}), update_one=AsyncMock())
    monkeypatch.setattr(routes, "db", SimpleNamespace(roadmap=collection))
    assert asyncio.run(routes.roadmap_get()) == {"items": []}


def test_roadmap_preserves_edits_with_similar_titles():
    a = {"id": "a", "title": "Meine Idee"}
    b = {**a, "id": "b"}
    shipped = {d["id"]: d for d in routes.DEFAULT_ROADMAP}
    assert len(shipped) == len(routes.DEFAULT_ROADMAP)
    assert routes.merge_roadmap([a, dict(a), b], shipped) == [a, b]


def test_late_import_replaces_day_without_doubling_month(monkeypatch):
    day = date(2026, 10, 25)
    start = datetime(2026, 10, 24, 22, tzinfo=timezone.utc)
    rows = []
    archive = {}

    class Days:
        async def find(self, query):
            for doc in archive.values():
                yield doc

        async def update_one(self, query, update, upsert):
            archive[query["_id"]] = update["$set"]

    class Snapshots:
        async def aggregate(self, pipeline):
            assert pipeline[0]["$match"]["ts"]["$gte"] == start.isoformat()
            yield {"_id": "2026-10-24T22", "n": len(rows), "revision": Decimal128(str(len(rows)))}

    db = SimpleNamespace(device_days=Days(), snapshots=Snapshots())
    monkeypatch.setattr(du, "purge_empty_days", AsyncMock())
    monkeypatch.setattr(du, "load_day_rows", AsyncMock(return_value=rows))

    def read():
        return asyncio.run(du.stored_days(db, day, day, day, day + timedelta(days=1)))

    def sample(i):
        return {"ts": (start + timedelta(minutes=i)).isoformat(), "pv_hoymiles_w": 1000}

    rows.extend(sample(i) for i in range(6))
    assert read()[0]["devices"]["hoymiles"]["kwh"] == 0.083
    rows.extend(sample(i) for i in range(6, 11))
    days = read()
    assert days[0]["devices"]["hoymiles"]["kwh"] == 0.167
    rows[:] = sorted(rows * 2, key=lambda row: row["ts"])
    assert du.month_summary(read()) == du.month_summary(days)
    rows.clear()
    assert read() == days

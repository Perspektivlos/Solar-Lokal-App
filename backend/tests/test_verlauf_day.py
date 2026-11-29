"""Kalendertage Europe/Berlin, Tageskurven, erweiterte Tagesbilanz und energy_day-Schreiblogik."""
import asyncio
from datetime import date, datetime, timedelta, timezone

import energy_balance as eb
import server
import verlauf


def _rows(start: datetime, count: int, step_s: int = 15, **fields):
    return [{"ts": (start + timedelta(seconds=i * step_s)).isoformat(), **fields} for i in range(count)]


def test_local_day_bounds_handle_dst() -> None:
    normal = verlauf.local_day_bounds(date(2026, 11, 28))
    assert normal[0].isoformat() == "2026-11-27T23:00:00+00:00" and (normal[1] - normal[0]).total_seconds() == 86400
    spring = verlauf.local_day_bounds(date(2026, 3, 29))
    autumn = verlauf.local_day_bounds(date(2026, 10, 25))
    assert (spring[1] - spring[0]).total_seconds() == 23 * 3600
    assert (autumn[1] - autumn[0]).total_seconds() == 25 * 3600


def test_local_today_uses_berlin_date() -> None:
    assert verlauf.local_today(datetime(2026, 11, 28, 23, 30, tzinfo=timezone.utc)) == date(2026, 11, 29)


def test_day_buckets_use_wall_clock_slots_and_keep_missing_values() -> None:
    start = datetime(2026, 11, 28, 6, 0, tzinfo=timezone.utc)  # 07:00 Ortszeit
    rows = _rows(start, 25, pv_power=1000.0, house_power=400.0, grid_power=-100.0, trucki_ac_output_w=None)
    rows[0].update({"phase2_source": "smartshunt", "smartshunt_dc_power_w": -200.0, "smartshunt_soc_pct": 80.0})
    buckets = verlauf.day_buckets(rows)
    assert buckets[0]["slot"] == 84 and buckets[0]["tod"] == 420
    assert buckets[0]["pv"] == 1000.0 and buckets[0]["battery"] == -200.0
    assert buckets[0]["sun_ac"] is None  # kein SUN-Ersatzwert
    assert buckets[1]["battery"] is None  # alte/duplizierte Snapshots ohne SmartShunt bleiben leer


def test_extended_balance_sources_diff_cycles_specific_yield() -> None:
    start = datetime(2026, 11, 28, 10, 0, tzinfo=timezone.utc)
    rows = _rows(start, 241, pv_power=1500.0, pv_hoymiles_w=500.0, pv_mppt1_w=500.0, pv_mppt2_w=500.0,
                 house_power=600.0, grid_power=0.0, phase2_source="smartshunt", smartshunt_status="current",
                 smartshunt_dc_power_w=-1000.0, trucki_ac_output_w=900.0, pv_dc_power_w=1000.0)
    for row in rows:
        row["smartshunt_received_at"] = row["ts"]
    balance = eb.extended_day_balance(rows, 9.6)
    assert balance["pv_kwh"] == 1.5 and balance["pv_hoymiles_kwh"] == 0.5 and balance["pv_mppt2_kwh"] == 0.5
    assert balance["battery_dc_discharge_kwh"] == 1.0 and balance["inverter_ac_output_kwh"] == 0.9
    assert balance["conversion_diff_kwh"] == 0.1
    assert balance["battery_full_cycles"] == round(1.0 / 9.6, 3)
    assert balance["specific_yield_kwh_kwp"] == round(1.5 / 4.98, 3)
    assert balance["specific_yield_mppt1"] == round(0.5 / 1.7, 3)


def test_extended_balance_without_sources_or_dc_stays_unavailable() -> None:
    rows = _rows(datetime(2026, 11, 28, 10, 0, tzinfo=timezone.utc), 10, pv_power=100.0, house_power=100.0, grid_power=0.0)
    balance = eb.extended_day_balance(rows, 9.6)
    assert balance["pv_hoymiles_kwh"] is None and balance["pv_sources_measurement_available"] is False
    assert balance["conversion_diff_kwh"] is None and balance["battery_full_cycles"] is None


def test_peaks_match_frontend_constants() -> None:
    assert eb.PV_PEAK_W == {"hoymiles": 1500.0, "mppt1": 4 * 425.0, "mppt2": 4 * 445.0}


def test_pv_source_fields_from_live_payload() -> None:
    data = {"ahoy": {"online": True, "total_power": 640.0}, "victron": {"mppts": [{"pv_power": 300}, {"pv_power": 280.5}]}}
    assert server._pv_source_fields(data) == {"pv_hoymiles_w": 640.0, "pv_mppt1_w": 300.0, "pv_mppt2_w": 280.5}
    assert server._pv_source_fields({}) == {"pv_hoymiles_w": None, "pv_mppt1_w": None, "pv_mppt2_w": None}


class _FakeWrite:
    def __init__(self):
        self.records = []

    def write(self, bucket, record):
        self.records.extend(record)


def test_energy_day_writer_backfills_yesterday_and_skips_demo(monkeypatch) -> None:
    fake = _FakeWrite()
    loaded = []

    async def fake_rows(db, day, live_only=False):
        loaded.append((day, live_only))
        start = verlauf.local_day_bounds(day)[0] + timedelta(hours=10)
        return _rows(start, 5, pv_power=1000.0, house_power=500.0, grid_power=0.0)

    monkeypatch.setitem(server._influx_state, "write_api", fake)
    monkeypatch.setitem(server._influx_state, "bucket", "solar")
    monkeypatch.setattr(server, "load_day_rows", fake_rows)
    monkeypatch.setattr(server, "_energy_day_state", {"day": None, "last_write": 0.0, "backfilled": False, "writes": 0})
    asyncio.run(server._write_energy_days({"display": {"usable_kwh": 9.6}}, demo=True))
    assert fake.records == [] and loaded == []
    asyncio.run(server._write_energy_days({"display": {"usable_kwh": 9.6}}, demo=False))
    today = verlauf.local_today()
    assert loaded == [(today - timedelta(days=1), True), (today, True)]
    lines = [p.to_line_protocol() for p in fake.records]
    assert "complete=1" in lines[0] and "complete=0" in lines[1]
    asyncio.run(server._write_energy_days({"display": {"usable_kwh": 9.6}}, demo=False))
    assert len(loaded) == 2  # Intervall von 5 Minuten noch nicht abgelaufen


def test_best_days_by_month_picks_highest_pv_and_skips_empty() -> None:
    days = [
        {"date": "2026-10-30", "pv_kwh": 1.2}, {"date": "2026-10-31", "pv_kwh": None},
        {"date": "2026-11-01", "pv_kwh": 9.1}, {"date": "2026-11-02", "pv_kwh": 9.1},
        {"date": "2026-11-03", "pv_kwh": 0.0}, {"date": "2026-11-04", "pv_kwh": 4.0},
    ]
    best = verlauf.best_days_by_month(days)
    assert best == {"2026-10": {"date": "2026-10-30", "pv_kwh": 1.2}, "2026-11": {"date": "2026-11-01", "pv_kwh": 9.1}}
    assert verlauf.best_days_by_month([{"date": "2026-12-01", "pv_kwh": 0.0}]) == {}

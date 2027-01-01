from datetime import date, timedelta

from day_review import day_review
from verlauf import local_day_bounds


def test_peak_is_a_raw_import_not_export_and_soc_uses_only_valid_shunt():
    day = date(2026, 12, 31)
    start, _ = local_day_bounds(day)
    rows = [
        {"ts": start.isoformat(), "grid_power": -3000, "battery_soc": 1},
        {"ts": (start + timedelta(minutes=5)).isoformat(), "grid_power": 721,
         "phase2_source": "smartshunt", "smartshunt_soc_pct": 75},
        {"ts": (start + timedelta(minutes=10)).isoformat(), "grid_power": 50,
         "phase2_source": "smartshunt", "smartshunt_status": "stale", "smartshunt_soc_pct": 2},
        {"ts": (start + timedelta(minutes=15)).isoformat(), "grid_power": 0,
         "phase2_source": "smartshunt", "smartshunt_soc_pct": 64},
    ]
    review = day_review(rows, day, now=start + timedelta(minutes=16))
    assert review["peak"] == {"watts": 721, "ts": rows[1]["ts"]}
    assert review["battery"]["first"]["pct"] == 75
    assert review["battery"]["minimum"]["pct"] == review["battery"]["last"]["pct"] == 64
    assert review["gap"] is None


def test_dst_gap_is_elapsed_time_and_missing_grid_is_not_zero():
    for day, hours in [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)]:
        start, end = local_day_bounds(day)
        review = day_review([], day, now=end)
        assert review["offset_change"] and review["gap"]["seconds"] == hours * 3600
        assert not review["grid_seen"] and review["peak"] is None
        rows = [{"ts": start.isoformat(), "grid_power": 0}]
        review = day_review(rows, day, now=start + timedelta(minutes=10))
        assert review["grid_seen"] and not review["peak"] and review["gap"] is None
        assert review["battery"] is None

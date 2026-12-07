"""Auslastung je Gerät: Tageskennzahlen, Hinweise (Grenze, Unter-/Kein Ertrag, schwacher Tag) und Monatssumme."""
from datetime import datetime, timedelta, timezone

from device_utilization import LIMIT_HINT_MIN, day_hints, month_summary, summarize_devices

T0 = datetime(2026, 7, 1, 10, tzinfo=timezone.utc)


def rows(minutes: int, **fields):
    return [{"ts": (T0 + timedelta(seconds=15 * i)).isoformat(), **fields} for i in range(minutes * 4 + 1)]


def test_energy_peak_full_load_and_limit_minutes() -> None:
    d = summarize_devices(rows(60, pv_hoymiles_w=1480, pv_mppt1_w=850, trucki_ac_output_w=400, trucki_max_w=800))
    h = d["hoymiles"]
    assert h["measured"] and abs(h["kwh"] - 1.48) < 0.01 and h["peak_pct"] == 98.7
    assert abs(h["full_load_h"] - 0.99) < 0.01 and h["limit_min"] == 60.0
    assert d["mppt1"]["limit_min"] == 0.0 and d["mppt1"]["peak_pct"] == 50.0
    assert d["sun"]["nominal_w"] == 800 and d["sun"]["peak_pct"] == 50.0
    assert d["mppt2"] == {"measured": False}


def test_gaps_over_600s_do_not_count() -> None:
    data = rows(10, pv_mppt1_w=1000)
    data[-1]["ts"] = (T0 + timedelta(hours=5)).isoformat()
    assert abs(summarize_devices(data)["mppt1"]["kwh"] - 1000 * (10 * 60 - 15) / 3600 / 1000) < 0.001


def test_implausible_trucki_limit_is_ignored() -> None:
    d = summarize_devices(rows(30, trucki_ac_output_w=250, trucki_max_w=80))
    assert d["sun"]["limit_w"] is None and d["sun"]["peak_pct"] is None and d["sun"]["limit_min"] is None
    assert [h for h in day_hints(d) if h["code"] == "limit_unknown"]


def _day(hoy, m1, m2):
    return {"hoymiles": {"measured": True, "kwh": hoy, "limit_min": 0}, "mppt1": {"measured": True, "kwh": m1, "limit_min": 0},
            "mppt2": {"measured": True, "kwh": m2, "limit_min": 0}}


def test_under_and_no_yield_hints() -> None:
    codes = {(h["device"], h["code"]) for h in day_hints(_day(6.0, 6.8, 2.0))}
    assert ("mppt2", "under_yield") in codes and ("mppt1", "under_yield") not in codes
    assert ("mppt2", "no_yield") in {(h["device"], h["code"]) for h in day_hints(_day(6.0, 6.8, 0.0))}


def test_low_light_day_skips_comparison() -> None:
    hints = day_hints(_day(0.5, 0.2, 0.0))
    assert [h["code"] for h in hints] == ["low_light"]


def test_limit_hint_threshold() -> None:
    d = _day(6.0, 6.8, 7.0)
    d["hoymiles"].update(limit_min=LIMIT_HINT_MIN - 1, nominal_w=1500)
    assert not [h for h in day_hints(d) if h["code"] == "limit"]
    d["hoymiles"]["limit_min"] = 42
    hint = next(h for h in day_hints(d) if h["code"] == "limit")
    assert hint["severity"] == "warning" and "42 min" in hint["message"] and "Abregelung" in hint["message"]


def test_month_summary_sums_and_groups_hints() -> None:
    a = summarize_devices(rows(240, pv_hoymiles_w=1490, pv_mppt1_w=900, pv_mppt2_w=300))
    b = summarize_devices(rows(240, pv_hoymiles_w=1000, pv_mppt1_w=900, pv_mppt2_w=900))
    m = month_summary([{"date": "2026-07-01", "devices": a}, {"date": "2026-07-02", "devices": b}])
    assert m["days_measured"] == 2 and m["devices"]["hoymiles"]["days"] == 2
    assert abs(m["devices"]["hoymiles"]["kwh"] - 9.96) < 0.01 and m["devices"]["hoymiles"]["limit_days"] == 1
    assert m["devices"]["sun"] == {"measured": False, "days": 0}
    by = {(h["device"], h["code"]): h for h in m["hints"]}
    assert by[("hoymiles", "limit")]["days"] == ["2026-07-01"] and "an 1 von 2 Tagen" in by[("hoymiles", "limit")]["message"]
    assert ("mppt2", "under_yield") in by

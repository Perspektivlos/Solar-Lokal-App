# Public-URL API tests for Verlauf-Tageswahl Phase 1 (/api/verlauf/days, /api/verlauf/day) + regression of existing APIs
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
S = requests.Session()


def _get(path, **params):
    return S.get(f"{BASE_URL}/api{path}", params=params, timeout=60)


# --- /api/verlauf/days ---
class TestDays:
    def test_days_structure(self):
        r = _get("/verlauf/days")
        assert r.status_code == 200
        d = r.json()
        assert d["tz"] == "Europe/Berlin"
        assert d["today"] and d["oldest_checked"]
        dates = [x["date"] for x in d["days"]]
        assert dates == sorted(dates)
        assert all(isinstance(x["samples"], int) and x["samples"] > 0 for x in d["days"])
        assert "2026-11-21" not in dates
        assert "2026-11-28" in dates

    def test_days_param(self):
        r = _get("/verlauf/days", days=3)
        assert r.status_code == 200
        d = r.json()
        assert len(d["days"]) <= 4
        assert all(x["date"] >= d["oldest_checked"] for x in d["days"])

    @pytest.mark.parametrize("n", [0, -5, 9999])
    def test_days_param_bounds(self, n):
        r = _get("/verlauf/days", days=n)
        assert r.status_code == 200

    def test_days_param_invalid(self):
        assert _get("/verlauf/days", days="abc").status_code == 422


# --- /api/verlauf/day ---
class TestDay:
    def test_day_full(self):
        r = _get("/verlauf/day", date="2026-11-28")
        assert r.status_code == 200
        d = r.json()
        for k in ["date", "tz", "is_today", "start", "end", "hours", "bucket_minutes", "sample_count",
                  "first_ts", "last_ts", "demo_rows", "demo_mode", "buckets", "balance"]:
            assert k in d, k
        assert d["date"] == "2026-11-28" and d["is_today"] is False
        assert d["bucket_minutes"] == 5 and d["hours"] == 24.0
        assert d["start"].startswith("2026-11-27T23:00:00") and d["end"].startswith("2026-11-28T23:00:00")
        assert d["sample_count"] > 0 and d["demo_mode"] is True
        b0 = d["buckets"][0]
        for k in ["slot", "tod", "pv", "house", "grid", "battery", "soc", "sun_ac"]:
            assert k in b0
        slots = [b["slot"] for b in d["buckets"]]
        assert slots == sorted(slots) and all(0 <= s < 288 for s in slots)
        assert all(b["tod"] == b["slot"] * 5 for b in d["buckets"])
        bal = d["balance"]
        for k in ["pv_kwh", "consumption_kwh", "grid_import_kwh", "grid_export_kwh", "self_consumption_kwh",
                  "autarky_pct", "self_consumption_pct", "battery_dc_charge_kwh", "battery_dc_discharge_kwh",
                  "inverter_ac_output_kwh", "conversion_diff_kwh", "battery_full_cycles",
                  "specific_yield_kwh_kwp", "pv_peak_kwp", "measured_duration_s", "measurement_available"]:
            assert k in bal, k
        assert bal["pv_peak_kwp"] == 4.98
        assert bal["measurement_available"] is True
        if bal["pv_kwh"] is not None:
            assert abs(bal["specific_yield_kwh_kwp"] - bal["pv_kwh"] / 4.98) < 0.02

    def test_today(self):
        days = _get("/verlauf/days").json()
        r = _get("/verlauf/day", date=days["today"])
        assert r.status_code == 200 and r.json()["is_today"] is True

    @pytest.mark.parametrize("bad", ["2026-13-45", "abc", "2026-11-2", ""])
    def test_bad_date(self, bad):
        r = _get("/verlauf/day", date=bad)
        assert r.status_code == 400, (bad, r.status_code, r.text[:200])

    def test_missing_date(self):
        assert _get("/verlauf/day").status_code == 422

    def test_future(self):
        r = _get("/verlauf/day", date="2027-01-01")
        assert r.status_code == 400

    def test_empty_day(self):
        r = _get("/verlauf/day", date="2026-11-21")
        assert r.status_code == 200
        d = r.json()
        assert d["sample_count"] == 0 and d["buckets"] == [] and d["first_ts"] is None
        assert d["balance"]["measurement_available"] is False

    def test_dst_day(self):
        r = _get("/verlauf/day", date="2026-10-25")
        assert r.status_code == 200
        assert r.json()["hours"] == 25.0


# --- regression existing APIs ---
class TestRegression:
    @pytest.mark.parametrize("path,params", [("/today", {}), ("/today", {"day_offset": 1}),
                                             ("/history", {"range": "24h"}), ("/live", {}), ("/config", {})])
    def test_existing(self, path, params):
        r = _get(path, **params)
        assert r.status_code == 200
        assert isinstance(r.json(), dict)

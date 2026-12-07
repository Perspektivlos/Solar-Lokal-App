# Iteration 58: public-URL API checks for device utilization + diagnostics age fields
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
KEYS = ["hoymiles", "mppt1", "mppt2", "sun"]


@pytest.fixture(scope="module")
def util():
    r = requests.get(f"{BASE_URL}/api/devices/utilization", timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


# Utilization: structure
class TestUtilization:
    def test_structure(self, util):
        assert [d["key"] for d in util["devices"]] == KEYS
        assert util["day"]["date"] == util["today"]
        assert util["month"]["month"] == util["today"][:7]
        assert set(util["day"]["devices"].keys()) == set(KEYS)
        for k in ("devices", "hints", "days_measured", "daily"):
            assert k in util["month"]
        assert isinstance(util["first_day"], str)

    def test_today_low_light_hint(self, util):
        codes = [h["code"] for h in util["day"]["hints"]]
        print("today hints:", util["day"]["hints"])
        print("today devices:", util["day"]["devices"])

    def test_november(self):
        r = requests.get(f"{BASE_URL}/api/devices/utilization", params={"day": "2026-11-15", "month": "2026-11"}, timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["month"]["month"] == "2026-11"
        assert d["month"]["days_measured"] > 0
        assert len(d["month"]["daily"]) == d["month"]["days_measured"]
        for h in d["month"]["hints"]:
            assert "message" in h and h["severity"] in ("info", "warning", "critical")
        print("nov hints:", [h["message"] for h in d["month"]["hints"]])
        print("nov devices:", d["month"]["devices"])
        print("day 11-15:", d["day"]["measured"], d["day"]["hints"])

    def test_persisted_idempotent(self):
        a = requests.get(f"{BASE_URL}/api/devices/utilization", params={"month": "2026-11"}, timeout=90).json()
        b = requests.get(f"{BASE_URL}/api/devices/utilization", params={"month": "2026-11"}, timeout=90).json()
        assert a["month"]["devices"] == b["month"]["devices"]

    @pytest.mark.parametrize("params", [{"day": "2026-13-01"}, {"day": "abc"}, {"month": "2026-13"},
                                        {"month": "xx"}, {"month": "2026"}, {"day": "2026-02-30"}])
    def test_invalid(self, params):
        r = requests.get(f"{BASE_URL}/api/devices/utilization", params=params, timeout=30)
        assert r.status_code == 400, (params, r.status_code, r.text)

    @pytest.mark.parametrize("params", [{"day": "2030-01-01"}, {"month": "2030-01"}])
    def test_future(self, params):
        r = requests.get(f"{BASE_URL}/api/devices/utilization", params=params, timeout=30)
        assert r.status_code == 400

    def test_before_first_day(self):
        r = requests.get(f"{BASE_URL}/api/devices/utilization", params={"day": "2020-01-01", "month": "2020-01"}, timeout=60)
        print("old day:", r.status_code, r.text[:300])
        assert r.status_code == 200
        assert r.json()["day"]["measured"] is False


# Diagnostics raw: age fields
class TestDiagRaw:
    def test_raw(self):
        r = requests.get(f"{BASE_URL}/api/diagnostics/raw", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d.get("stale_after_s") == 120
        print("raw keys:", list(d.keys()))
        for k, v in d.items():
            if isinstance(v, dict):
                print(k, "_age_s" in v, v.get("_age_s"))


# Alarm history reachable
def test_alarm_history():
    r = requests.get(f"{BASE_URL}/api/alarms/history", timeout=30)
    assert r.status_code == 200

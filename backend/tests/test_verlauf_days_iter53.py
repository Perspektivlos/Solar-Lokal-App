# Iteration 53: /api/verlauf/days ohne N+1 (Aggregation), Retention 21 Tage, Diagnose-Verlauf
import os
from datetime import date, timedelta

import pytest
import requests
from pymongo import MongoClient

from verlauf import local_day_bounds

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
LIVE_DB = "test_database"  # Lokale App-DB laut /app/backend/.env


@pytest.fixture(scope="module")
def mdb():
    client = MongoClient("mongodb://localhost:27017")
    yield client[LIVE_DB]
    client.close()


def _get(path, **params):
    r = requests.get(f"{BASE_URL}/api{path}", params=params, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


# Tagesliste: Struktur, Sortierung, Zeitraum
@pytest.mark.parametrize("days", [None, 3, 10, 400])
def test_days_structure(days):
    data = _get("/verlauf/days", **({"days": days} if days else {}))
    today = date.fromisoformat(data["today"])
    span = 21 if days is None else min(days, 400)
    assert data["oldest_checked"] == (today - timedelta(days=span)).isoformat()
    assert data["tz"] == "Europe/Berlin"
    dates = [d["date"] for d in data["days"]]
    assert dates == sorted(dates)
    assert len(set(dates)) == len(dates)
    for d in data["days"]:
        assert d["samples"] > 0
        assert d["date"] >= data["oldest_checked"]
        assert d["date"] <= data["today"]
    # best_by_month
    expected = {}
    for d in data["days"]:
        v = d["pv_kwh"]
        if v is None or v <= 0:
            continue
        m = d["date"][:7]
        if m not in expected or v > expected[m]["pv_kwh"]:
            expected[m] = {"date": d["date"], "pv_kwh": v}
    assert data["best_by_month"] == expected


# samples je Ortstag == count_documents je local_day_bounds
def test_samples_match_count_documents(mdb):
    data = _get("/verlauf/days", days=400)
    today = data["today"]
    by_date = {d["date"]: d["samples"] for d in data["days"]}
    start = date.fromisoformat(data["oldest_checked"])
    end = date.fromisoformat(today)
    cur = start
    mismatches = []
    while cur <= end:
        s, e = local_day_bounds(cur)
        n = mdb.snapshots.count_documents({"ts": {"$gte": s.isoformat(), "$lt": e.isoformat()}})
        got = by_date.get(cur.isoformat(), 0)
        tol = 10 if cur.isoformat() == today else 0
        if abs(n - got) > tol:
            mismatches.append((cur.isoformat(), n, got))
        cur += timedelta(days=1)
    assert not mismatches, mismatches


# pv_kwh je Tag == balance.pv_kwh aus /verlauf/day
def test_pv_kwh_matches_day_balance():
    data = _get("/verlauf/days", days=400)
    assert data["days"], "keine Tage vorhanden"
    for d in data["days"]:
        if d["date"] == data["today"]:
            continue
        day = _get("/verlauf/day", date=d["date"])
        bal = day["balance"]
        exp = bal["pv_kwh"] if bal.get("measurement_available") else None
        if exp is None:
            assert d["pv_kwh"] is None, d
        else:
            assert d["pv_kwh"] == pytest.approx(exp, abs=1e-3), (d, exp)
        assert day["sample_count"] == d["samples"]


def test_known_days_values():
    data = {d["date"]: d for d in _get("/verlauf/days", days=400)["days"]}
    if "2026-11-28" in data:
        assert data["2026-11-28"]["pv_kwh"] == pytest.approx(4.141, abs=0.01)
    if "2026-11-29" in data:
        assert data["2026-11-29"]["pv_kwh"] == pytest.approx(12.364, abs=0.01)


# Konfiguration: Retention 21 Tage + Marker
def test_config_retention_default():
    ret = _get("/config")["retention"]
    assert ret == {"enabled": True, "days": 21, "default_v": 21}


def test_config_put_retention_keeps_marker_and_reset():
    try:
        r = requests.put(f"{BASE_URL}/api/config", json={"retention": {"days": 14}}, timeout=30)
        assert r.status_code == 200
        assert r.json()["retention"] == {"enabled": True, "days": 14, "default_v": 21}
        assert _get("/config")["retention"]["days"] == 14
        assert _get("/verlauf/days")["oldest_checked"] == (
            date.fromisoformat(_get("/verlauf/days")["today"]) - timedelta(days=14)).isoformat()
    finally:
        requests.put(f"{BASE_URL}/api/config", json={"retention": {"days": 21}}, timeout=30)
    assert _get("/config")["retention"]["days"] == 21


# Diagnose: Lauf + Verlauf
def test_diagnostics_run_and_history():
    r = requests.post(f"{BASE_URL}/api/diagnostics/run", timeout=60)
    assert r.status_code == 200, r.text
    data = r.json()
    checks = data.get("tests") or []
    assert data["summary"]["total"] == 11
    assert len(checks) == 11, data
    names = [c.get("name") or c.get("label") for c in checks]
    assert any("DB-Retention" in (n or "") for n in names), names
    hist = _get("/diagnostics/history")
    runs = hist if isinstance(hist, list) else (hist.get("runs") or hist.get("items") or [])
    assert len(runs) >= 1

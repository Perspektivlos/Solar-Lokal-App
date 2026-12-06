# Iteration 55: Grafana Geräte-Dashboards (Generator, Struktur, Flux-Statikprüfung) + Import-Skript gegen Mock-Grafana
import base64
import json
import os
import re
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from influx_points import INFLUX_SCHEMA

GRAFANA = Path(__file__).resolve().parents[2] / "deploy" / "proxmox" / "grafana"
DEVICE_KEYS = ["shelly", "hoymiles", "victron", "smartshunt", "trucki"]
FILES = {
    "solar-influxdb-dashboard.json": "solar-lokal",
    "solar-devices-dashboard.json": "solar-geraete",
    **{f"solar-device-{k}-dashboard.json": f"solar-geraet-{k}" for k in DEVICE_KEYS},
}
DEVICE_FILES = [f"solar-device-{k}-dashboard.json" for k in DEVICE_KEYS] + ["solar-devices-dashboard.json"]


def load(name):
    return json.loads((GRAFANA / name).read_text(encoding="utf-8"))


def all_queries(dash):
    return [t["query"] for p in dash["panels"] for t in p.get("targets", [])]


# ---------- Generator: 7 Dateien, deterministisch ----------
def test_generator_writes_exactly_seven_files_deterministic(tmp_path):
    # Generator-Kopie in tmp_path ausführen: kein In-place-Überschreiben der Repo-Dateien
    # (vorher Race mit parallelen Läufen/Lesern während write_text → einmalig wackelig).
    (tmp_path / "generate_dashboards.py").write_bytes((GRAFANA / "generate_dashboards.py").read_bytes())
    out = subprocess.run([sys.executable, "generate_dashboards.py"], cwd=tmp_path, capture_output=True, text=True, check=True)
    assert out.stdout.count("geschrieben:") == 7
    assert sorted(p.name for p in tmp_path.glob("*.json")) == sorted(FILES)
    assert sorted(p.name for p in GRAFANA.glob("*.json")) == sorted(FILES)
    for n in FILES:
        assert (tmp_path / n).read_bytes() == (GRAFANA / n).read_bytes(), f"{n} nicht deterministisch / Repo-Datei veraltet"


@pytest.mark.parametrize("name,uid", FILES.items())
def test_uid_schema_inputs_requires(name, uid):
    d = load(name)
    assert d["uid"] == uid and d["schemaVersion"] == 39 and d["id"] is None
    assert d["__inputs"][0]["name"] == "DS_INFLUXDB" and d["__inputs"][0]["pluginId"] == "influxdb"
    used = {p["type"] for p in d["panels"] if p["type"] != "row"}
    req = {r["id"] for r in d["__requires"] if r["type"] == "panel"}
    assert used == req, f"__requires {req} != used {used}"


@pytest.mark.parametrize("name", list(FILES))
def test_grid_no_overlap_unique_ids_datasource(name):
    d = load(name)
    ids = [p["id"] for p in d["panels"]]
    assert len(ids) == len(set(ids))
    cells = {}
    for p in d["panels"]:
        g = p["gridPos"]
        assert g["x"] >= 0 and g["x"] + g["w"] <= 24, (p["title"], g)
        for x in range(g["x"], g["x"] + g["w"]):
            for y in range(g["y"], g["y"] + g["h"]):
                assert (x, y) not in cells, f"Überlappung {p['title']} / {cells[(x, y)]}"
                cells[(x, y)] = p["title"]
    # alle datasource-Verweise rekursiv
    def walk(o):
        if isinstance(o, dict):
            if "datasource" in o:
                assert o["datasource"] == {"type": "influxdb", "uid": "${DS_INFLUXDB}"}, o["datasource"]
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(d["panels"])


@pytest.mark.parametrize("name", DEVICE_FILES)
def test_device_links_and_tags(name):
    d = load(name)
    assert {"solar-geraet", "detail"} <= set(d["tags"])
    sel, ov = d["links"]
    assert sel["title"] == "Gerät wählen" and sel["type"] == "dashboards" and sel["tags"] == ["solar-geraet"]
    assert sel["asDropdown"] is True and sel["keepTime"] is True
    assert ov["title"] == "Übersicht" and ov["tags"] == ["langzeit"]


def test_tag_resolution_selection_and_overview_links():
    tags = {n: set(load(n)["tags"]) for n in FILES}
    assert [n for n, t in tags.items() if "langzeit" in t] == ["solar-influxdb-dashboard.json"]
    assert sorted(n for n, t in tags.items() if "solar-geraet" in t) == sorted(DEVICE_FILES)
    ov_link = load("solar-influxdb-dashboard.json")["links"][0]
    assert ov_link["tags"] == ["detail"]
    assert sorted(n for n, t in tags.items() if "detail" in t) == sorted(DEVICE_FILES)


def test_overview_unchanged_vs_previous_commit():
    prev = subprocess.run(["git", "show", "463bbe9:deploy/proxmox/grafana/solar-influxdb-dashboard.json"],
                          cwd=GRAFANA, capture_output=True, text=True)
    if prev.returncode != 0:
        pytest.skip("Vorgänger-Commit nicht verfügbar")
    assert json.loads(prev.stdout) == load("solar-influxdb-dashboard.json")


# ---------- Inhalt ----------
STATUS_EXPECT = [("A", "Shelly", "grid", "online", 'r.phase == "total"', "max"),
                 ("B", "Hoymiles", "pv_ac", "online", None, "max"),
                 ("C", "Victron", "pv_dc", "online", None, "max"),
                 ("D", "SmartShunt", "battery_dc", "available", None, "max"),
                 ("E", "Trucki", "inverter_ac", "online", None, "max")]


def test_combined_status_row_first():
    d = load("solar-devices-dashboard.json")
    assert d["panels"][0]["type"] == "row" and d["panels"][0]["title"] == "Status · online / offline"
    tl = d["panels"][1]
    assert tl["type"] == "state-timeline" and [t["refId"] for t in tl["targets"]] == list("ABCDE")
    names = {o["matcher"]["options"]: o["properties"][0]["value"] for o in tl["fieldConfig"]["overrides"]}
    for (ref, label, meas, field, extra, fn), t in zip(STATUS_EXPECT, tl["targets"]):
        q = t["query"]
        assert label in names[ref]
        assert f'r._measurement == "{meas}"' in q and f'r._field == "{field}"' in q and f"fn: {fn}" in q
        assert "createEmpty: true" in q
        if extra:
            assert extra in q
    opts = tl["fieldConfig"]["defaults"]["mappings"][0]["options"]
    assert opts["1"]["text"] == "online" and opts["0"]["text"] == "offline"
    assert opts["1"]["color"].upper() == "#34D399" and opts["0"]["color"].upper() == "#F87171"
    rows = [p["title"] for p in d["panels"] if p["type"] == "row"]
    assert rows[0].startswith("Status") and rows[-1].startswith("Autarkie")
    assert [r.split()[0] for r in rows[1:6]] == ["Shelly", "Hoymiles", "Victron", "SmartShunt", "Trucki2Shelly"]


def _strip(p):
    q = {k: v for k, v in p.items() if k not in ("id",)}
    q["gridPos"] = {k: v for k, v in p["gridPos"].items() if k != "y"}
    return json.dumps(q, sort_keys=True)


@pytest.mark.parametrize("idx,key", list(enumerate(DEVICE_KEYS)))
def test_single_device_equals_section(idx, key):
    combined = load("solar-devices-dashboard.json")["panels"]
    single = load(f"solar-device-{key}-dashboard.json")["panels"]
    rows = [i for i, p in enumerate(combined) if p["type"] == "row"]
    section = combined[rows[idx + 1]:rows[idx + 2]]
    assert single[0]["title"].startswith("Status")
    st = single[1]
    assert st["type"] == "state-timeline" and len(st["targets"]) == 1
    assert st["targets"][0]["query"] == combined[1]["targets"][idx]["query"]
    assert [_strip(p) for p in single[2:]] == [_strip(p) for p in section]


def test_content_keywords():
    d = load("solar-devices-dashboard.json")
    titles = " | ".join(p["title"] for p in d["panels"])
    for kw in ["Leistung pro Phase", "Spannung pro Phase", "Strom pro Phase", "Leistungsfaktor", "Bezug & Einspeisung",
               "Leistung pro Kanal", "Spannung pro Kanal", "Strom pro Kanal", "Gesamtleistung AC", "Leistungslimit",
               "Tagesertrag je Kanal", "Auslastung", "PV-Leistung pro MPPT", "PV-Spannung pro MPPT", "Ladephase",
               "Batteriespannung je MPPT", "Auslastung je MPPT", "Tagesertrag je MPPT", "Spannung & Strom", "Laden & Entladen",
               "SoC", "Restlaufzeit", "Entnommene Ah", "Daten verfügbar", "Sollwert gegen Istwert", "Status", "VBAT",
               "Temperatur", "Tagesenergie", "Gesamtenergie", "Autarkie & Eigenverbrauch"]:
        assert kw in titles, kw
    by = {p["title"]: p for p in d["panels"]}
    ladephase = by["Ladephase je MPPT"]
    texts = {v["text"] for v in ladephase["fieldConfig"]["defaults"]["mappings"][0]["options"].values()}
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from mqtt_client import _VICTRON_STATE_NAMES
    assert set(_VICTRON_STATE_NAMES.values()) <= texts
    ss = by["Spannung & Strom"]
    assert any(o["matcher"]["options"] == "B" and {"id": "custom.axisPlacement", "value": "right"} in o["properties"]
               and {"id": "unit", "value": "amp"} in o["properties"] for o in ss["fieldConfig"]["overrides"])
    tr = by["Sollwert gegen Istwert (W)"]
    dashed = [o["matcher"]["options"] for o in tr["fieldConfig"]["overrides"] if any(pp["id"] == "custom.lineStyle" for pp in o["properties"])]
    assert dashed == ["D", "E"]
    trs = by["Status"]
    assert [t["refId"] for t in trs["targets"]] == ["A", "B", "C"]
    assert "peak_w" in by["Auslastung (%)"]["targets"][0]["query"]


# ---------- Flux statisch ----------
ALLOWED_PIPES = {"range", "filter", "aggregateWindow", "group", "sort", "pivot", "map", "keep", "last", "count", "max",
                 "mean", "sum", "limit", "drop", "difference"}


def _balanced(q):
    s = re.sub(r'"(?:[^"\\]|\\.)*"', '""', q)
    assert s.count('"') % 2 == 0
    stack, pairs = [], {")": "(", "]": "[", "}": "{"}
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            assert stack and stack[-1] == pairs[ch], q
            stack.pop()
    assert not stack, q


@pytest.mark.parametrize("name", list(FILES))
def test_flux_static(name):
    for q in all_queries(load(name)):
        assert q.count('"') % 2 == 0
        _balanced(q)
        for fn in re.findall(r"\|>\s*(\w+)\(", q):
            assert fn in ALLOWED_PIPES, f"{fn} in {q}"
        meas = re.findall(r'r\._measurement == "(\w+)"', q)
        assert len(meas) == 1 and meas[0] in INFLUX_SCHEMA
        for f in re.findall(r'r\._field == "(\w+)"', q):
            assert f in INFLUX_SCHEMA[meas[0]]["fields"], (meas[0], f)
        for m in re.findall(r"map\(fn: \(r\) => \(\{(.*)\}\)\)", q):
            assert re.match(r"(r with |\w+: )", m.strip()), m
        if meas[0] == "pv_dc" and 'r._field == "state"' in q:
            assert "fn: last" in q or "|> last()" in q
            assert "fn: mean" not in q and "fn: sum" not in q
        # Tags in Filtern müssen im Schema stehen
        for tag in re.findall(r"r\.(\w+) [!=]= \"", q):
            if tag not in ("_measurement", "_field"):
                assert tag in INFLUX_SCHEMA[meas[0]]["tags"], (meas[0], tag)
        for tag in re.findall(r'keep\(columns: \[([^\]]*)\]', q):
            for col in re.findall(r'"(\w+)"', tag):
                if not col.startswith("_") and meas[0] != "energy_day":
                    assert col in INFLUX_SCHEMA[meas[0]]["tags"], (meas[0], col)


# ---------- Import-Skript gegen Mock-Grafana ----------
class Mock:
    def __init__(self, datasources, import_status=200):
        self.calls, self.datasources, self.import_status = [], datasources, import_status
        mock = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, obj):
                b = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                mock.calls.append(("GET", self.path, dict(self.headers), None))
                self._send(200, mock.datasources) if self.path == "/api/datasources" else self._send(404, {"message": "nf"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                mock.calls.append(("POST", self.path, dict(self.headers), body))
                if mock.import_status != 200:
                    return self._send(mock.import_status, {"message": "Unauthorized"})
                self._send(200, {"importedUrl": f"/d/{body['dashboard']['uid']}"})

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()


def run_import(env):
    base = {k: v for k, v in os.environ.items() if not k.startswith("GRAFANA_")}
    return subprocess.run([sys.executable, "import_dashboards.py"], cwd=GRAFANA, env={**base, **env},
                          capture_output=True, text=True, timeout=60)


DS_OK = [{"uid": "influxdb-solar", "name": "InfluxDB Solar", "type": "influxdb"},
         {"uid": "other", "name": "Other Influx", "type": "influxdb"}, {"uid": "pg", "name": "solar pg", "type": "postgres"}]


def test_import_no_env_shows_help():
    r = run_import({})
    assert r.returncode != 0 and "GRAFANA_URL" in r.stderr and "GRAFANA_TOKEN" in r.stderr


def test_import_token_autoselect_seven_posts():
    m = Mock(DS_OK)
    try:
        r = run_import({"GRAFANA_URL": m.url + "/", "GRAFANA_TOKEN": "glsa_test"})
    finally:
        m.close()
    assert r.returncode == 0, r.stderr
    assert "Datenquelle: influxdb-solar" in r.stdout
    posts = [c for c in m.calls if c[0] == "POST"]
    assert len(posts) == 7 and all(c[1] == "/api/dashboards/import" for c in posts)
    assert sorted(c[3]["dashboard"]["uid"] for c in posts) == sorted(FILES.values())
    for _, _, headers, body in posts:
        assert headers["Authorization"] == "Bearer glsa_test"
        assert body["overwrite"] is True and "folderUid" not in body
        assert body["inputs"] == [{"name": "DS_INFLUXDB", "type": "datasource", "pluginId": "influxdb", "value": "influxdb-solar"}]
    assert r.stdout.count("importiert:") == 7


def test_import_multiple_matches_aborts():
    m = Mock([{"uid": "a", "name": "Solar A", "type": "influxdb"}, {"uid": "b", "name": "solar B", "type": "influxdb"}])
    try:
        r = run_import({"GRAFANA_URL": m.url, "GRAFANA_TOKEN": "t"})
    finally:
        m.close()
    assert r.returncode != 0 and "GRAFANA_DS_UID" in r.stderr and "Traceback" not in r.stderr
    assert not [c for c in m.calls if c[0] == "POST"]


def test_import_no_influx_datasource():
    m = Mock([{"uid": "pg", "name": "solar", "type": "postgres"}])
    try:
        r = run_import({"GRAFANA_URL": m.url, "GRAFANA_TOKEN": "t"})
    finally:
        m.close()
    assert r.returncode != 0 and "Keine InfluxDB-Datenquelle" in r.stderr


def test_import_ds_uid_skips_lookup_basic_auth_folder():
    m = Mock(DS_OK)
    try:
        r = run_import({"GRAFANA_URL": m.url, "GRAFANA_USER": "admin", "GRAFANA_PASSWORD": "pw:x",
                        "GRAFANA_DS_UID": "my-ds", "GRAFANA_FOLDER_UID": "fold1"})
    finally:
        m.close()
    assert r.returncode == 0, r.stderr
    assert not [c for c in m.calls if c[0] == "GET"]
    posts = [c for c in m.calls if c[0] == "POST"]
    assert len(posts) == 7
    exp = "Basic " + base64.b64encode(b"admin:pw:x").decode()
    for _, _, headers, body in posts:
        assert headers["Authorization"] == exp and body["folderUid"] == "fold1" and body["inputs"][0]["value"] == "my-ds"


def test_import_http_error_german_message():
    m = Mock(DS_OK, import_status=401)
    try:
        r = run_import({"GRAFANA_URL": m.url, "GRAFANA_TOKEN": "bad"})
    finally:
        m.close()
    assert r.returncode != 0 and "Grafana meldet 401" in r.stderr and "Traceback" not in r.stderr


def test_import_unreachable_german_message():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    r = run_import({"GRAFANA_URL": f"http://127.0.0.1:{port}", "GRAFANA_TOKEN": "t"})
    assert r.returncode != 0 and "Grafana nicht erreichbar" in r.stderr and "Traceback" not in r.stderr


def test_import_user_without_password_clean_message():
    r = run_import({"GRAFANA_URL": "http://127.0.0.1:9", "GRAFANA_USER": "admin"})
    assert r.returncode != 0
    assert "Traceback" not in r.stderr, "GRAFANA_USER ohne GRAFANA_PASSWORD -> KeyError-Traceback statt Hinweis"

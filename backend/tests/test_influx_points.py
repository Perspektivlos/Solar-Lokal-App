"""InfluxDB-Punkte nach Bereich, Demo-Sperre, Tagesbilanz und Vertrag mit den Grafana-Dashboards."""
import json
import re
from datetime import date
from pathlib import Path

import influx_points as ip
import server

GRAFANA = Path(__file__).resolve().parents[2] / "deploy" / "proxmox" / "grafana"


def _sample_payload() -> dict:
    return {
        "timestamp": "2026-06-07T10:00:00+00:00",
        "summary": {"pv_power": 2000.0, "grid_power": -500.0, "battery_power": -204.0, "house_power": 1200.0, "battery_soc": 78.6},
        "shelly": {"online": True, "total_power": -500.0, "phases": [
            {"phase": "L1", "power": -200.0, "voltage": 230.0, "current": 0.9, "pf": 0.95},
            {"phase": "L2", "power": -150.0, "voltage": 231.0, "current": 0.7, "pf": 0.93},
            {"phase": "L3", "power": -150.0, "voltage": 229.0, "current": 0.6, "pf": 0.92}]},
        "ahoy": {"online": True, "total_power": 1400.0, "limit_percent": 100, "max_power_w": 1500, "channels": [
            {"ch": 1, "power": 350.0, "voltage": 34.0, "current": 10.0, "yield_day": 0.9},
            {"ch": 2, "power": 350.0, "voltage": 34.0, "current": 10.0, "yield_day": 0.9}]},
        "victron": {"online": True, "total_power": 600.0, "mppts": [
            {"id": 288, "pv_power": 300.0, "pv_voltage": 95.0, "battery_voltage": 52.4, "yield_today": 1.2, "state": "Bulk"},
            {"id": 289, "pv_power": 300.0, "pv_voltage": 96.0, "battery_voltage": 52.4, "yield_today": 1.1, "state": "Bulk"}]},
        "trucki": {"online": True, "soc": 75.0, "battery_voltage": 52.5, "battery_power": -300.0, "zepc": True, "ac_output": True,
                   "temperature": 32.5, "ac_setpoint_w": 320.0, "ac_display_w": 305.0, "target_w": 15.0, "min_power_w": 0.0,
                   "max_power_w": 800.0, "day_energy_kwh": 2.3, "total_energy_kwh": 410.0},
        "smartshunt": {"enabled": True, "online": True, "instance": 290, "status": "current",
                       "device_history": {"charge_cycles": 238, "charged_energy_kwh": 1894.7}},
        "phase2": {
            "battery_dc": {"status": "current", "voltage_v": 52.3, "current_a": -3.9, "power_w": -204.0, "charge_w": 0.0,
                           "discharge_w": 204.0, "soc_pct": 78.6, "time_to_go_s": 175140, "consumed_ah": -65.5,
                           "optional": {"temperature_c": 24.0}},
            "inverter_ac": {"online": True, "output_w": 305.0},
        },
    }


def _by_name(points, name):
    return [p for p in points if p._name == name]


def test_builds_all_domain_measurements() -> None:
    names = [p._name for p in server._build_influx_points(_sample_payload())]
    for name in ("pv_ac", "pv_dc", "battery_dc", "battery_dc_counters", "inverter_ac", "grid", "house", "system"):
        assert name in names, name
    assert names.count("pv_ac_module") == 2
    assert names.count("pv_dc") == 2
    assert names.count("grid") == 4  # L1–L3 + total


def test_every_point_has_source_and_domain_and_no_mode_tag() -> None:
    for point in server._build_influx_points(_sample_payload()):
        assert point._tags.get("source") and point._tags.get("domain") in {"ac", "dc", "mixed"}
        assert "mode" not in point._tags


def test_demo_mode_writes_nothing() -> None:
    payload = _sample_payload()
    payload["demo_mode"] = True
    assert server._build_influx_points(payload) == []


def test_units_and_sources() -> None:
    pts = server._build_influx_points(_sample_payload())
    total = next(p for p in _by_name(pts, "grid") if p._tags["phase"] == "total")
    assert total._fields == {"online": 1.0, "power_w": -500.0, "import_w": 0.0, "export_w": 500.0}
    mppt = _by_name(pts, "pv_dc")
    assert [p._tags["mppt"] for p in mppt] == ["mppt1", "mppt2"]
    assert mppt[0]._fields["peak_w"] == 1700.0 and mppt[0]._fields["state"] == "Bulk"
    battery = _by_name(pts, "battery_dc")[0]
    assert battery._tags["source"] == "smartshunt" and battery._tags["instance"] == "290"
    assert battery._fields["power_w"] == -204.0 and battery._fields["temperature_c"] == 24.0 and battery._fields["available"] == 1.0
    inverter = _by_name(pts, "inverter_ac")[0]
    assert inverter._fields["output_w"] == 305.0 and inverter._fields["vbat_v"] == 52.5


def test_offline_trucki_has_no_ac_values() -> None:
    payload = _sample_payload()
    payload["trucki"]["online"] = False
    payload["phase2"]["inverter_ac"] = {"online": False, "output_w": None}
    inverter = _by_name(server._build_influx_points(payload), "inverter_ac")[0]
    assert inverter._fields == {"online": 0.0}


def test_stale_smartshunt_writes_only_availability() -> None:
    payload = _sample_payload()
    payload["phase2"]["battery_dc"] = {"status": "stale", "power_w": -204.0, "soc_pct": 78.6}
    pts = server._build_influx_points(payload)
    battery = _by_name(pts, "battery_dc")[0]
    assert battery._fields == {"available": 0.0} and battery._tags["status"] == "stale"
    assert not _by_name(pts, "battery_dc_counters")


def test_instant_ratios() -> None:
    autarky, self_cons = server._instant_ratios({"house_power": 1200.0, "grid_power": -500.0, "pv_power": 2000.0})
    assert autarky == 100.0 and round(self_cons, 1) == 75.0
    autarky, _ = server._instant_ratios({"house_power": 1000.0, "grid_power": 400.0, "pv_power": 600.0})
    assert round(autarky, 1) == 60.0


def test_alarm_levels() -> None:
    payload = _sample_payload()
    payload["alarms"] = [{"severity": "critical"}, {"severity": "warning"}, {"severity": "warning"}]
    alarm = _by_name(server._build_influx_points(payload), "system_alarms")[0]
    assert alarm._fields == {"total": 3.0, "critical": 1.0, "warning": 2.0, "level": 2.0}


def test_energy_day_point_time_is_local_midnight_and_skips_missing_domains() -> None:
    balance = {"measurement_available": True, "pv_kwh": 12.3, "consumption_kwh": 8.0, "grid_import_kwh": 2.0,
               "grid_export_kwh": 1.0, "battery_dc_measurement_available": False, "battery_dc_discharge_kwh": 0.0,
               "inverter_ac_measurement_available": True, "inverter_ac_output_kwh": 1.5, "measured_duration_s": 7200}
    point = ip.build_energy_day_point(date(2026, 7, 1), balance, complete=True)
    line = point.to_line_protocol()
    assert line.startswith("energy_day,domain=mixed,source=app ")
    assert "battery_dc_discharge_kwh" not in line and "inverter_ac_output_kwh=1.5" in line
    assert "complete=1" in line and "measured_hours=2" in line
    assert line.endswith(" 1782856800")  # 2026-07-01 00:00 Europe/Berlin (UTC+2)
    assert ip.build_energy_day_point(date(2026, 7, 1), {"measurement_available": False}, True) is None


DASHBOARD_FILES = ["solar-device-hoymiles-dashboard.json", "solar-device-shelly-dashboard.json", "solar-device-smartshunt-dashboard.json",
                   "solar-device-trucki-dashboard.json", "solar-device-victron-dashboard.json",
                   "solar-devices-dashboard.json", "solar-influxdb-dashboard.json"]


def _load(name):
    return json.loads((GRAFANA / name).read_text(encoding="utf-8"))


def _dashboard_refs():
    refs = []
    for name in DASHBOARD_FILES:
        dash = _load(name)
        for panel in dash["panels"]:
            for target in panel.get("targets", []):
                query = target["query"]
                measurements = re.findall(r'r\._measurement == "([^"]+)"', query)
                fields = re.findall(r'r\._field == "([^"]+)"', query)
                refs.append((name, panel["title"], measurements, fields))
    return refs


def test_grafana_folder_is_single_source() -> None:
    root = GRAFANA.parents[1]
    assert not (root / "grafana").exists()
    assert sorted(p.name for p in GRAFANA.glob("*.json")) == DASHBOARD_FILES


def test_dashboards_have_no_overlaps_and_unique_uids() -> None:
    uids = set()
    for name in DASHBOARD_FILES:
        dash = _load(name)
        assert dash["uid"] not in uids, name
        uids.add(dash["uid"])
        cells = set()
        for panel in dash["panels"]:
            g = panel["gridPos"]
            assert g["x"] + g["w"] <= 24, (name, panel["title"])
            for cell in ((x, y) for x in range(g["x"], g["x"] + g["w"]) for y in range(g["y"], g["y"] + g["h"])):
                assert cell not in cells, (name, panel["title"], cell)
                cells.add(cell)
        assert len({p["id"] for p in dash["panels"]}) == len(dash["panels"]), name


def test_device_dashboards_share_selection_menu() -> None:
    combined = _load("solar-devices-dashboard.json")
    combined_titles = {p["title"] for p in combined["panels"] if p["type"] == "row"}
    for name in DASHBOARD_FILES[:5] + ["solar-devices-dashboard.json"]:
        dash = _load(name)
        assert "solar-geraet" in dash["tags"] and "detail" in dash["tags"], name
        menu = [link for link in dash["links"] if link["title"] == "Gerät wählen"]
        assert menu and menu[0]["asDropdown"] and menu[0]["tags"] == ["solar-geraet"], name
        rows = [p["title"] for p in dash["panels"] if p["type"] == "row"]
        assert rows[0] == "Status · online / offline", name
        assert set(rows) <= combined_titles, name
    assert any(p["type"] == "state-timeline" and len(p["targets"]) == 5 for p in combined["panels"])
    assert _load("solar-device-victron-dashboard.json")["uid"] == "solar-geraet-victron"


def test_dashboards_only_query_schema_fields() -> None:
    refs = _dashboard_refs()
    assert len(refs) > 40
    for name, title, measurements, fields in refs:
        assert measurements, (name, title)
        for measurement in measurements:
            assert measurement in ip.INFLUX_SCHEMA, (name, title, measurement)
            schema = ip.INFLUX_SCHEMA[measurement]
            for field in fields:
                assert field in schema["fields"] or schema.get("optional_fields"), (name, title, measurement, field)


def test_builder_output_matches_schema() -> None:
    for point in server._build_influx_points(_sample_payload()):
        schema = ip.INFLUX_SCHEMA[point._name]
        assert set(point._tags) <= set(schema["tags"]), point._name
        if not schema.get("optional_fields"):
            assert set(point._fields) <= set(schema["fields"]), point._name


def test_online_flag_marks_offline_and_stale_devices() -> None:
    from datetime import datetime, timedelta, timezone
    fresh = datetime.now(timezone.utc).isoformat()
    stale = (datetime.now(timezone.utc) - timedelta(seconds=ip.STALE_AFTER_S + 30)).isoformat()
    assert ip._online({"online": True, "_ts": fresh}) == 1
    assert ip._online({"online": True, "_ts": stale}) == 0
    assert ip._online({"online": False}) == 0
    assert ip._online({"online": True}) == 1
    payload = _sample_payload()
    payload["ahoy"]["online"] = False
    payload["shelly"]["_ts"] = stale
    pts = server._build_influx_points(payload)
    assert _by_name(pts, "pv_ac")[0]._fields["online"] == 0.0
    total = [p for p in _by_name(pts, "grid") if p._tags.get("phase") == "total"][0]
    assert total._fields["online"] == 0.0
    assert all(p._fields["online"] == 1.0 for p in _by_name(pts, "pv_dc"))

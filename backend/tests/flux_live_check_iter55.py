"""Hilfsskript (kein pytest): schreibt synthetische Punkte über influx_points in ein lokales influxd und führt alle Dashboard-Queries aus.
Aufruf: INFLUX_URL=http://127.0.0.1:8086 INFLUX_TOKEN=... PYTHONPATH=. python tests/flux_live_check_iter55.py
"""
import copy
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from influxdb_client import InfluxDBClient, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

import influx_points as ip
from tests.test_influx_points import _sample_payload

GRAFANA = Path(__file__).resolve().parents[2] / "deploy" / "proxmox" / "grafana"
URL, TOKEN, ORG = os.environ["INFLUX_URL"], os.environ["INFLUX_TOKEN"], "Solar Lokal"

client = InfluxDBClient(url=URL, token=TOKEN, org=ORG, timeout=60000)
if "--write" in sys.argv:
    w = client.write_api(write_options=SYNCHRONOUS)
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    pts = []
    for i in range(360):
        t = now - timedelta(minutes=360 - i)
        d = copy.deepcopy(_sample_payload())
        d["victron"]["mppts"][0]["state"] = ["Bulk", "Absorption", "Float"][(i // 60) % 3]
        d["ahoy"]["total_power"] = 700 + i
        if 100 <= i < 140:  # Trucki offline
            d["trucki"]["online"] = False
        if 200 <= i < 230:  # SmartShunt veraltet
            d["smartshunt"]["status"] = "stale"
            d["phase2"]["battery_dc"]["status"] = "stale"
        if 250 <= i < 280:  # Shelly ohne Daten
            d["shelly"] = {}
        for p in ip._build_influx_points(d):
            pts.append(p.time(t, WritePrecision.S))
    for k in range(400):
        day = date.today() - timedelta(days=k)
        pt = ip.build_energy_day_point(day, {"measurement_available": True, "pv_kwh": 10 + k % 7, "consumption_kwh": 8.0,
                                             "grid_import_kwh": 2.0, "grid_export_kwh": 3.0, "self_consumption_kwh": 6.0,
                                             "autarky_pct": 75.0, "self_consumption_pct": 60.0, "pv_hoymiles_kwh": 4.0,
                                             "pv_mppt1_kwh": 3.0, "pv_mppt2_kwh": 3.0, "battery_dc_measurement_available": True,
                                             "inverter_ac_measurement_available": True, "battery_dc_charge_kwh": 2.0,
                                             "battery_dc_discharge_kwh": 1.5, "inverter_ac_output_kwh": 1.4,
                                             "conversion_diff_kwh": 0.1, "battery_full_cycles": 0.3, "measured_duration_s": 86400}, k > 0)
        if pt is not None:
            pts.append(pt)
    w.write(bucket="solar", record=pts)
    print("geschrieben:", len(pts))

q_api = client.query_api()
bad = 0
for f in sorted(GRAFANA.glob("solar-*-dashboard.json")):
    dash = json.loads(f.read_text(encoding="utf-8"))
    for p in dash["panels"]:
        for t in p.get("targets", []):
            q = t["query"].replace("v.timeRangeStart", "-6h").replace("v.timeRangeStop", "now()").replace("v.windowPeriod", "10m")
            if "energy_day" in q:
                q = q.replace("start: -6h", "start: -400d")
            try:
                tables = q_api.query(q, org=ORG)
                rows = [r.values for tb in tables for r in tb.records]
                vals = [r.get("_value") for r in rows][:40]
                sample = vals if any(v is not None for v in vals) else (rows[0] if rows else None)
                print(f"OK  {f.name[:28]:28} | {p['title'][:38]:38} | {t['refId']} | tables={len(tables)} rows={len(rows)} | {str(sample)[:200]}")
            except Exception as e:  # noqa: BLE001
                bad += 1
                print(f"ERR {f.name} | {p['title']} | {t['refId']} | {str(e)[:400]}")
print("FEHLER:", bad)

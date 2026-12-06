#!/usr/bin/env python3
"""Importiert alle Solar-Dashboards dieses Ordners in einem Schritt über die Grafana-HTTP-API.

Vorhandene Dashboards mit gleicher UID werden ersetzt. Die InfluxDB-Datenquelle wird automatisch gesucht
(UID `influxdb-solar` oder Name mit „solar"), alternativ per GRAFANA_DS_UID vorgeben.

Aufruf (Service-Account-Token, Rolle Editor):
    GRAFANA_URL=http://192.168.0.202:3000 GRAFANA_TOKEN=glsa_... python3 import_dashboards.py
oder mit Benutzer/Passwort:
    GRAFANA_URL=http://192.168.0.202:3000 GRAFANA_USER=admin GRAFANA_PASSWORD=... python3 import_dashboards.py
Optional: GRAFANA_DS_UID, GRAFANA_FOLDER_UID (Zielordner; sonst „General").
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent


def request(method, path, body=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if os.environ.get("GRAFANA_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GRAFANA_TOKEN"]
    else:
        cred = f'{os.environ["GRAFANA_USER"]}:{os.environ["GRAFANA_PASSWORD"]}'
        headers["Authorization"] = "Basic " + base64.b64encode(cred.encode()).decode()
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(os.environ["GRAFANA_URL"].rstrip("/") + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read() or b"null")


def datasource_uid():
    if os.environ.get("GRAFANA_DS_UID"):
        return os.environ["GRAFANA_DS_UID"]
    influx = [d for d in request("GET", "/api/datasources") if d.get("type") == "influxdb"]
    preferred = [d for d in influx if d.get("uid") == "influxdb-solar" or "solar" in d.get("name", "").lower()]
    pick = preferred or influx
    if not pick:
        sys.exit("Keine InfluxDB-Datenquelle in Grafana gefunden – bitte zuerst Schritt 3 der Anleitung ausführen.")
    if len(pick) > 1:
        sys.exit("Mehrere passende InfluxDB-Datenquellen – bitte GRAFANA_DS_UID setzen: " + ", ".join(f'{d["name"]}={d["uid"]}' for d in pick))
    return pick[0]["uid"]


def main():
    has_login = os.environ.get("GRAFANA_USER") and os.environ.get("GRAFANA_PASSWORD")
    if not os.environ.get("GRAFANA_URL") or not (os.environ.get("GRAFANA_TOKEN") or has_login):
        sys.exit(__doc__ + "\nFehlt: GRAFANA_URL und GRAFANA_TOKEN – oder GRAFANA_USER zusammen mit GRAFANA_PASSWORD.")
    try:
        ds = datasource_uid()
        print("Datenquelle:", ds)
        for path in sorted(HERE.glob("solar-*-dashboard.json")):
            body = {"dashboard": json.loads(path.read_text(encoding="utf-8")), "overwrite": True,
                    "inputs": [{"name": "DS_INFLUXDB", "type": "datasource", "pluginId": "influxdb", "value": ds}]}
            if os.environ.get("GRAFANA_FOLDER_UID"):
                body["folderUid"] = os.environ["GRAFANA_FOLDER_UID"]
            result = request("POST", "/api/dashboards/import", body)
            print(f"importiert: {path.name} → {result.get('importedUrl', '')}")
    except urllib.error.HTTPError as err:
        sys.exit(f"Grafana meldet {err.code}: {err.read().decode(errors='replace')[:300]}")
    except urllib.error.URLError as err:
        sys.exit(f"Grafana nicht erreichbar ({os.environ['GRAFANA_URL']}): {err.reason}")


if __name__ == "__main__":
    main()

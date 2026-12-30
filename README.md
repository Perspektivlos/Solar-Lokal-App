# Solar-Lokal-App

![Version](https://img.shields.io/badge/Version-1.7.1-22d3ee)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/Frontend-React%2019-61DAFB?logo=react&logoColor=black)
![Proxmox](https://img.shields.io/badge/Deploy-Proxmox%20LXC-E57000?logo=proxmox&logoColor=white)
![Lizenz](https://img.shields.io/badge/Lizenz-Alle%20Rechte%20vorbehalten-lightgrey)

## Kurzbeschreibung & Vorschau

Die Solar-Lokal-App ist eine cloudfreie Steuerzentrale für PV, Batteriespeicher und Netzbezug im Heimnetz. Sie zeigt den Energiefluss live und steuert Nulleinspeisung und Wechselrichter. Verläufe wertest du mit InfluxDB und Grafana aus. Selbsttest und Geräte-Erkennung helfen bei der Fehlersuche.
Die App ist für den ressourcensparenden Betrieb auf Mini-PCs (z. B. via Proxmox LXC) optimiert und bietet eine moderne Steuerzentrale – maßgeschneidert für Hoymiles (über AhoyDTU), Victron SmartSolar & Smartshunt (über Venus OS) und Trucki2Shelly mit Lumentree-SUN-Inverter.

<div align="center">
  <img width="720" alt="Dashboard der Solar-Lokal-App im Demo-Modus" src="docs/images/dashboard.png" />
  <br />
  <sub>Dashboard v1.7.1 im Demo-Modus mit simulierten Werten</sub>
</div>

## Inhaltsverzeichnis

- [Geräte & Parsing-Logik](#geräte--parsing-logik)
- [Features](#features)
- [Voraussetzungen & Installation](#voraussetzungen--installation)
- [Nutzung & Beispiele](#nutzung--beispiele)
- [Projektstruktur & Architektur](#projektstruktur--architektur)

## Geräte & Parsing-Logik

| Gerät | Gelesene Werte und Parsing |
| --- | --- |
| **Shelly Pro 3EM** | Netzzähler: Leistung, Spannung, Strom und Leistungsfaktor je Phase. MQTT, Fallback `/rpc/EM.GetStatus`. |
| **Hoymiles HM-1500 + AhoyDTU** | PV-AC, DC-Werte je Kanal (`ch1`–`ch4`), Limit aus `ack_pwr_limit`. |
| **Trucki2Shelly + Lumentree SUN-2000G2-H** | AC-Ausgang nur aus `ACDISPLAY`; `ACSETPOINT` ist ein Sollwert. Präfix `trucki/`, `Trucki/` oder `TRUCKI/`. |
| **Victron SmartSolar MPPT 150/35 (2×)** | DC-Ladung über Venus OS: `N/<Portal-ID>/solarcharger/<Instanz>/...` |
| **Victron SmartShunt** | Batteriewerte, nur lesend: `N/<Portal-ID>/battery/290/#`. Positiv = Laden. |
| **Speicher** | 6× Power Queen LiFePO4 in 2S3P: 51,2 V, 300 Ah, 15,36 kWh |

**Regeln**

- `Hausverbrauch = Hoymiles + SUN-AC + Netz` (Einspeisung negativ). Die MPPT-Ladung zählt nicht mit.
- Fehlende Messwerte bleiben Lücken, es gibt keine Schätzwerte als Ersatz.
- Ohne MQTT-Nachricht seit 120 s versucht die App HTTP, sonst gilt das Gerät als offline. Der SmartShunt hat eigene Grenzen: veraltet ab 90 s, nicht verfügbar ab 180 s.
- Nachts entfällt der Ausfallalarm der AhoyDTU (30 min vor Sonnenuntergang bis 60 min nach Sonnenaufgang).
- Ist im Trucki „Readonly“ aktiv, werden Steuerbefehle nicht ausgeführt.

## Features

- Live-Dashboard mit animiertem, DC-gekoppeltem Energiefluss im Dark-Glassmorphism-Stil
- Steuerung von Hoymiles-Limit, Trucki-Sollwert und Nulleinspeisung
- Messwert Bilanzen, Tagesverlauf mit Vergleich und A4-Druck
- Auslastung je Gerät
- Alarme mit Historie
- Diagnose-Zentrale (Self-Tests & Raw Data), Geräte-Erkennung und Firmware-Vergleich
- Export nach InfluxDB mit sieben Grafana-Dashboards
- Demo-Modus um alle Funktionen Ausprobieren ohne Hardware
- Akku-Rechner  Module (V × Ah × Anzahl) × nutzbarer Anteil = die nutzbare Kapazität


## Voraussetzungen & Installation

| Zweck | Benötigt |
| --- | --- |
| Betrieb | Proxmox VE (LXC mit Ubuntu 24.04, 2 vCPU, 1–2 GB RAM, 8 GB Disk), Mosquitto |
| Entwicklung | Git, Python 3.11+, Node.js 20, Yarn 1.22 |
| Optional | InfluxDB 2.7, Grafana |

> **Sicherheit:** Die API hat keine Anmeldung. Nur im vertrauenswürdigen Heimnetz betreiben.

### Proxmox VE Schnell-Installation (Schritt für Schritt)

   App Ordner im Container ist in `/opt/solar-dashboard` (Dienst `solar-backend`)

1.  **Repository klonen & Code vorbereiten**:
    Klonen Sie das Repository auf Ihrem lokalen Rechner und packen Sie die relevanten Verzeichnisse:

    ```bash
    tar czf solar-dashboard.tar.gz --exclude='node_modules' --exclude='__pycache__' --exclude='.venv' --exclude='build' --exclude='.git' backend frontend deploy
    scp solar-dashboard.tar.gz root@<DEIN_PROXMOX_IP>:/root/
    ```

2.  **LXC-Container erstellen (auf dem Proxmox-Host)**:
    Legen Sie die Skripte `pve-create-lxc.sh` und `install.sh` im Proxmox-Host unter `/tmp` ab und führen Sie sie aus:

    ```bash
    CT_ID=220 CT_IP="192.168.0.210/24" CT_GW="192.168.0.1" bash pve-create-lxc.sh
    ```

    Das Skript erstellt einen Ubuntu-24.04-basierten LXC-Container, installiert MongoDB, Python 3, Node.js, Yarn, Nginx und konfiguriert die Systemd-Dienste.

3.  **Code übertragen und App bauen**:

    ```bash
    pct push 220 /root/solar-dashboard.tar.gz /opt/solar-dashboard.tar.gz
    pct exec 220 -- bash -lc 'cd /opt && mkdir -p solar-dashboard && tar xzf solar-dashboard.tar.gz -C solar-dashboard && rm solar-dashboard.tar.gz'
    pct exec 220 -- bash -lc '/opt/solar-dashboard/deploy/proxmox/build-app.sh'
    ```
    Die App ist danach im lokalen Netzwerk unter `http://192.168.0.210/` erreichbar. Ohne `CT_IP` verwenden die Skripte DHCP; der Befehl in Schritt 2 setzt die Adresse fest (`CT_IP` und `CT_GW` an dein Netz anpassen). Update und häufige Probleme: [Proxmox-Anleitung](deploy/proxmox/README.md).

### Lokale Entwicklung

```bash
git clone https://github.com/Perspektivlos/Solar-Lokal-App.git
cd Solar-Lokal-App
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
printf 'MONGO_URL=mongodb://localhost:27017\nDB_NAME=solar_dashboard\n' > backend/.env
python run_local.py              # Backend ohne MongoDB, Port 8001
```

Zweites Terminal:

```bash
cd frontend
echo "REACT_APP_BACKEND_URL=http://127.0.0.1:8001" > .env
yarn install
yarn start
```

Unter Windows die beiden `.env`-Dateien im Editor anlegen (UTF-8). Details: [LOCAL_DEV.md](LOCAL_DEV.md)

## Nutzung & Beispiele

### Erste Schritte

1. Unter **Geräte** den Demo-Modus ausschalten und die IP-Adressen prüfen.
2. Unter **Integrationen** MQTT und die Victron-Portal-ID eintragen.
3. Unter **Diagnose** den Selbsttest starten.

### API und MQTT

```bash
curl http://192.168.0.210/api/live
curl -X POST http://192.168.0.210/api/diagnostics/run
mosquitto_sub -h 192.168.0.201 -u <benutzer> -P '<passwort>' -v -t 'trucki/#' -W 30
```

### Konfiguration

Auszug für `PUT /api/config` (Nachtruhe der AhoyDTU):

```json
{"alarms": {"ahoy_night": {"enabled": true, "mode": "sun", "before_sunset_min": 30, "after_sunrise_min": 60}}}
```

### InfluxDB & Grafana

```bash
cd /root/Solar-Lokal-App
INFLUX_ORG="Solar Lokal" bash deploy/proxmox/pve-create-influxdb-lxc.sh

read -rsp "Grafana-Token: " GRAFANA_TOKEN; echo
export GRAFANA_TOKEN
GRAFANA_URL=http://192.168.0.202:3000 python3 deploy/proxmox/grafana/import_dashboards.py
```

Vor dem Import InfluxDB in Grafana als Datenquelle anlegen und in der App unter **Integrationen** URL und Token eintragen. Anleitung: [InfluxDB & Grafana](deploy/proxmox/grafana/INFLUXDB-GRAFANA-SETUP.md)

## Projektstruktur & Architektur

Geräte senden per MQTT an Mosquitto. Das FastAPI-Backend speichert in MongoDB und optional in InfluxDB. Nginx liefert das React-Dashboard aus.

```text
Solar-Lokal-App/
├── backend/          FastAPI, MQTT, Alarme, Influx-Export
│   └── tests/        Backend-Tests (pytest)
├── frontend/src/     React-19-Dashboard
├── tests/            Browser-Tests (Playwright)
├── deploy/proxmox/   LXC-Skripte, Grafana, Betriebsanleitung
├── memory/           PRD, Roadmap, Changelog
└── run_local.py      Lokaler Start ohne MongoDB
```

---

Copyright (c) 2026 T. Hauck / THCoding, alle Rechte vorbehalten. Siehe [COPYRIGHT.md](COPYRIGHT.md).

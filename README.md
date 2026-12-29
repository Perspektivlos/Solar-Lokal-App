# Solar-Lokal-App

![Version](https://img.shields.io/badge/Version-1.7.1-22d3ee)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/Frontend-React%2019-61DAFB?logo=react&logoColor=black)
![MQTT](https://img.shields.io/badge/MQTT-first-660066?logo=mqtt&logoColor=white)
![Proxmox](https://img.shields.io/badge/Deploy-Proxmox%20LXC-E57000?logo=proxmox&logoColor=white)
![Lizenz](https://img.shields.io/badge/Lizenz-Alle%20Rechte%20vorbehalten-lightgrey)

## Beschreibung & Vorschau

Die **Solar-Lokal-App** ist eine lokale Steuerzentrale für Energiemanagement, Nulleinspeisung und Hardware-Diagnose. Sie führt PV, Batteriespeicher, Wechselrichter und Netzzähler in einem Dashboard im Dark-Glassmorphism-Stil zusammen. Sie läuft **ohne Cloud** im eigenen Heimnetz, zum Beispiel als LXC-Container unter Proxmox VE.

| Säule | Inhalt |
| --- | --- |
| **Visualisieren** | Live-Dashboard, animierter Energiefluss, Geräte-Karten |
| **Steuern** | Nulleinspeisung, Hoymiles-Begrenzung, Trucki/SUN-Regelung |
| **Analysieren** | Verlauf, Energiebilanz, InfluxDB und Grafana |
| **Diagnostizieren** | Geräte-Erkennung, Firmware-Vergleich, Selbsttest |

<div align="center">
  <img width="428" height="447" alt="Vorschau des Dashboards (ältere Ansicht)" src="https://github.com/user-attachments/assets/cb13afc1-8cc3-4a2b-8972-1b870d9c063c" />
  <br />
  <sub>Dashboard-Vorschau (ältere Ansicht)</sub>
</div>

## Inhaltsverzeichnis

- [Beschreibung & Vorschau](#beschreibung--vorschau)
- [Geräte & Logik](#geräte--logik)
- [Features](#features)
- [Voraussetzungen & Installation](#voraussetzungen--installation)
- [Nutzung & Beispiele](#nutzung--beispiele)
- [Projektstruktur & Architektur](#projektstruktur--architektur)
- [Troubleshooting & Wartung](#troubleshooting--wartung)
- [Rechtliches & Mitwirkung](#rechtliches--mitwirkung)

## Geräte & Logik

### Unterstützte Geräte

| Gerät | Aufgabe | Schnittstelle |
| --- | --- | --- |
| Shelly Pro 3EM | 3-phasiger Netzzähler | MQTT, Fallback REST (`/rpc/EM.GetStatus`) |
| Hoymiles HM-1500 + AhoyDTU | PV auf der AC-Seite, kanalgenau | MQTT, Fallback HTTP |
| Trucki2Shelly + Lumentree SUN-2000G2-H | AC-Ausgang aus der Batterie, Nulleinspeisung (ZEPC) | MQTT, Fallback HTTP |
| Victron SmartSolar MPPT 150/35 (2×) | DC-Ladung der Batterie | Venus OS über MQTT |
| Victron SmartShunt IP65 | Batterie-/DC-Messquelle | Venus OS über MQTT (nur lesend) |
| 6× Power Queen LiFePO4 25,6 V / 100 Ah | Speicher 2S3P: 51,2 V, 300 Ah, 15,36 kWh | über SmartShunt |

### Energiemodell (DC-Kopplung)

Die MPPT-Regler laden die Batterie auf der DC-Seite. Hoymiles und SUN speisen auf der AC-Seite ins Hausnetz. Der Shelly misst den Austausch am Netzanschluss.

```text
Hausverbrauch = PV-AC (Hoymiles) + AC-Ausgang (SUN) + Netz (Shelly, Bezug positiv / Einspeisung negativ)
```

- Die DC-Ladeleistung der MPPTs zählt **nicht** zur Hauslast, damit nichts doppelt gerechnet wird.
- Der SmartShunt liefert DC-/Batteriewerte, Trucki/SUN den AC-Ausgang und die Steuerung.
- Fehlende Messwerte bleiben Lücken (`–`). Die App ersetzt sie nicht durch Schätzwerte aus einer anderen Quelle.

### Parsing-Logik

#### Veraltete Werte

Kommt von Shelly, AhoyDTU, Trucki oder Victron länger als 120 s keine MQTT-Nachricht (`MQTT_STALE_S` in `backend/mqtt_client.py`), gilt der Stand als veraltet. Die App versucht dann HTTP und meldet das Gerät sonst offline mit dem Alarm „nicht erreichbar“.

#### Shelly Pro 3EM

Wirkleistung, Spannung, Strom und Leistungsfaktor je Phase (L1–L3).

#### Hoymiles / AhoyDTU

- DC-Leistung, Spannung und Strom je Modulkanal (`HM1500/ch1` bis `ch4`), nicht nur der Summenkanal 0.
- Das Leistungslimit wird aus `ack_pwr_limit` zurückgelesen.

#### Trucki2Shelly

- **Topic-Präfix:** Die App abonniert `trucki/`, `Trucki/` und `TRUCKI/` (`TRUCKI_TOPIC_VARIANTS`) und sendet Steuerbefehle (`ACSETPOINTOVR`, `ZEPCOVR`, `REBOOTOVR`, `MAXPOWEROVR`, `MINPOWEROVR`, `TARGETOVR`) in der empfangenen Schreibweise.
- **Readonly:** Ist im Trucki unter MQTT „Readonly“ aktiv, kommen Messwerte an, Steuerbefehle werden aber nicht ausgeführt.
- **AC-Ausgang:** Nur `ACDISPLAY` gilt als gemessener Ausgang. `ACSETPOINT` ist ein Sollwert. Fehlt `ACDISPLAY` oder ist Trucki offline, ist der AC-Ausgang nicht verfügbar.
- **Ladezustand-Schätzung:** Aus der Batteriespannung (16S-LiFePO4-Kurve), korrigiert um den Spannungsabfall unter Last.

#### Victron (Venus OS)

- MPPT-Werte je Instanz aus `N/<Portal-ID>/solarcharger/<Instanz>/...`.
- SmartShunt fest aus `N/<Portal-ID>/battery/290/#`. Positiver Strom bedeutet Laden, negativer Entladen.
- SmartShunt-Daten gelten bis 90 s als aktuell, bis 180 s als veraltet, danach als nicht verfügbar. Gerätezähler werden direkt übernommen.

#### Nachtruhe AhoyDTU

Die DTU der Anlage antwortet nachts nicht. Von 30 min vor Sonnenuntergang bis 60 min nach Sonnenaufgang bleibt sie sichtbar offline (`ahoy.night_quiet: true`), aber ohne den Alarm „nicht erreichbar“ und ohne den Hinweis „Wechselrichter sendet keine Daten“. Andere Geräte und Schwellwert-Alarme sind nicht betroffen. Die Einstellung steht unter [Konfiguration](#konfigurationsbeispiel).

## Features

### Hauptfunktionen

- **Live-Dashboard** mit Geräte-Karten und Kennzahlen
- **Steuerung** von Hoymiles-Limit, Trucki-Sollwert und Nulleinspeisung
- **Tagesbilanz** mit Lade-/Entladeenergie, PV-Direktverbrauch, Netzbezug und Exportanteilen (das Verhältnis Entladung/Ladung ist kein Round-Trip-Wirkungsgrad)
- **Verlauf** je Kalendertag mit Vergleich, Spitzentag des Monats und A4-Druckansicht
- **Auslastung je Gerät** nach Tag und Monat: Ertrag, Spitze, Volllaststunden und Hinweise
- **Akku-Rechner** für die nutzbare Kapazität
- **Alarm-Historie** mit Zeitstempeln in MongoDB; 60 s Start-Schonfrist gegen Fehlalarme
- **Diagnose** mit Selbsttest, Rohdaten-Tabellen samt Alter der Werte und SmartShunt-Prüflauf
- **Geräte-Erkennung** und Firmware-Vergleich
- **Demo-Modus** zum Ausprobieren ohne Hardware (beim ersten Start aktiv, schreibt nichts in InfluxDB)

### UI-Highlights

- Animierter SVG-Energiefluss: Tempo, Dichte und Richtung folgen den Watt-Werten
- DSEG7-Ziffern für Live-Leistung, Peak und Auslastung bzw. Ladezustand
- Dark Glassmorphism mit Neon-Akzenten, für Desktop und Handy
- Einstellungen für MQTT, InfluxDB und Victron-Instanzen; Verbindungen starten nur neu, wenn sich verbindungsrelevante Werte ändern

## Voraussetzungen & Installation

### Voraussetzungen

| Zweck | Benötigt |
| --- | --- |
| Betrieb | Proxmox VE, LXC mit Ubuntu 24.04 (2 vCPU, 1 GB RAM, für den Build 2 GB empfohlen, 8 GB Disk) |
| Telemetrie | Mosquitto-Broker mit Authentifizierung (Port 1883) |
| Entwicklung | Git, Python 3.11+, Node.js 20, Yarn 1.22 |
| Optional | InfluxDB 2.7, Grafana |

MongoDB, Python, Node.js und Nginx installiert das Proxmox-Skript im Container selbst.

> **Sicherheit:** Die API hat keine Anmeldung und kann Geräte steuern. Die App nur im vertrauenswürdigen Heimnetz betreiben und nicht ins Internet freigeben.

### Installation auf Proxmox VE

Alle Befehle auf dem Proxmox-Host als `root` ausführen.

1. Repository holen:

   ```bash
   apt-get install -y git
   git clone https://github.com/Perspektivlos/Solar-Lokal-App.git /root/Solar-Lokal-App
   cd /root/Solar-Lokal-App/deploy/proxmox
   ```

2. Container erstellen. Ein eigenes Passwort setzen, sonst gilt der unsichere Standard des Skripts:

   ```bash
   read -rsp "Container-Passwort: " CT_PASSWORD; echo
   export CT_PASSWORD
   CT_ID=220 CT_IP="192.168.0.210/24" CT_GW="192.168.0.1" bash pve-create-lxc.sh
   ```

   Das Skript gibt das Passwort am Ende im Terminal aus. Existiert die Container-ID bereits, fragt es, ob der Container **gelöscht** werden soll.

3. Code in den Container klonen und bauen:

   ```bash
   pct exec 220 -- git clone https://github.com/Perspektivlos/Solar-Lokal-App.git /opt/solar-dashboard
   pct exec 220 -- bash /opt/solar-dashboard/deploy/proxmox/build-app.sh
   ```

4. `http://192.168.0.210/` öffnen, unter **Geräte** den Demo-Modus ausschalten und die IP-Adressen prüfen.
5. Unter **Integrationen** MQTT (Broker, Benutzer, Passwort) und die Victron-Portal-ID samt Instanzen eintragen.

Ohne Git-Zugriff im Container: Upload als Archiv nach [`deploy/proxmox/README.md`](deploy/proxmox/README.md).

### Lokale Entwicklung

Das Backend läuft lokal mit einer In-Memory-Datenbank, MongoDB ist nicht nötig.

```bash
git clone https://github.com/Perspektivlos/Solar-Lokal-App.git
cd Solar-Lokal-App
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

`backend/.env` anlegen:

```ini
MONGO_URL=mongodb://localhost:27017
DB_NAME=solar_dashboard
```

Backend starten (`http://127.0.0.1:8001/api/`):

```bash
python run_local.py
```

In `frontend/.env` eintragen:

```ini
REACT_APP_BACKEND_URL=http://127.0.0.1:8001
```

Dann in einem zweiten Terminal:

```bash
cd frontend
yarn install
yarn start          # Entwicklungsserver
yarn build          # Produktions-Build
```

Weitere Varianten (VS Code, echte MongoDB): [`LOCAL_DEV.md`](LOCAL_DEV.md).

## Nutzung & Beispiele

### Langzeit-Analyse mit InfluxDB & Grafana

Die Verlaufsseite zeigt Live-Zeitfenster und einzelne Kalendertage. Woche, Monat, Jahr und Vorjahresvergleich laufen über Grafana (Flux).

#### Einrichtung

1. InfluxDB als eigenen LXC anlegen (auf dem Proxmox-Host):

   ```bash
   cd /root/Solar-Lokal-App/deploy/proxmox
   INFLUX_ORG="Solar Lokal" bash pve-create-influxdb-lxc.sh
   ```

2. In der App unter **Integrationen** URL, Token, Organisation `Solar Lokal` und Bucket `solar` eintragen.
3. Die sieben Dashboards importieren:

   ```bash
   cd /root/Solar-Lokal-App
   read -rsp "Grafana-Token: " GRAFANA_TOKEN; echo
   export GRAFANA_TOKEN
   GRAFANA_URL=http://192.168.0.202:3000 python3 deploy/proxmox/grafana/import_dashboards.py
   ```

Details: [`INFLUXDB-GRAFANA-SETUP.md`](deploy/proxmox/grafana/INFLUXDB-GRAFANA-SETUP.md)

#### Dashboards

| Dashboard | Inhalt |
| --- | --- |
| Übersicht & Langzeit | Tages- bis Jahreswerte, Autarkie, Eigenverbrauch, spezifischer Ertrag, Vollzyklen |
| Geräte-Detail | alle Geräte mit Online/Offline-Zeitleiste |
| Fünf Einzel-Dashboards | Shelly, Hoymiles, Victron, SmartShunt, Trucki/SUN |

#### Messstruktur

Definiert in `backend/influx_points.py` (`INFLUX_SCHEMA`). Jeder Punkt trägt die Tags `source` und `domain` (`ac`/`dc`/`mixed`).

| Measurement | Inhalt |
| --- | --- |
| `pv_ac`, `pv_ac_module` | Hoymiles AC, Kanäle CH1–CH4 |
| `pv_dc` | Victron MPPT je Instanz |
| `battery_dc`, `battery_dc_counters` | SmartShunt-Werte und Gerätezähler |
| `inverter_ac` | Trucki/SUN AC |
| `grid`, `house` | Netz je Phase und gesamt, Hauslast |
| `system`, `system_alarms` | Autarkie/Eigenverbrauch, Alarme |
| `energy_day` | Tagesbilanz je Kalendertag |

### CLI- und API-Beispiele

```bash
# Live-Werte und Status der Integrationen
curl http://192.168.0.210/api/live
curl http://192.168.0.210/api/integrations/status

# Selbsttest starten
curl -X POST http://192.168.0.210/api/diagnostics/run

# Auslastung je Gerät
curl http://192.168.0.210/api/devices/utilization

# MQTT-Werte mitlesen (-W 30 beendet nach 30 s)
mosquitto_sub -h 192.168.0.201 -u <benutzer> -P '<passwort>' -v -t 'trucki/#' -W 30
```

### Konfigurationsbeispiel

Nachtruhe der AhoyDTU über `PUT /api/config`:

```json
{
  "alarms": {
    "ahoy_night": {
      "enabled": true,
      "mode": "sun",
      "before_sunset_min": 30,
      "after_sunrise_min": 60,
      "start": "21:00",
      "end": "07:00",
      "timezone": "Europe/Berlin"
    }
  }
}
```

`mode: "sun"` rechnet mit dem Sonnenstand am eingestellten Standort, `mode: "fixed"` mit `start`–`end`. `enabled: false` schaltet die Nachtruhe ab. Standardwerte: `DEFAULT_AHOY_NIGHT` in `backend/night_quiet.py`.

### SmartShunt-Prüflauf

Im Diagnose-Tab der Vorschau `/smartshunt-preview` startet **„Echte Daten prüfen“** einen einmaligen Nur-Lese-Test mit der Venus-OS-Portal-ID (`demo_mode=false`). Er sendet keine `W/`-Steuerbefehle. Die Hardwareabnahme erfolgte am 05.11.2026.

## Projektstruktur & Architektur

```mermaid
flowchart LR
  G[Shelly, AhoyDTU, Trucki, Venus OS] -->|MQTT| B[Mosquitto]
  B --> A[FastAPI-Backend]
  G -.->|HTTP-Fallback| A
  A --> M[(MongoDB)]
  A --> I[(InfluxDB)] --> F[Grafana]
  N[Nginx + React] -->|/api| A
```

```text
Solar-Lokal-App/
├── backend/            FastAPI: Routen, MQTT, Collector, Alarme, Influx-Export
│   └── tests/          Backend-Tests (pytest)
├── frontend/src/       React-Dashboard (pages/, components/, lib/)
├── tests/              Browser-Prüfskripte (Playwright)
├── deploy/proxmox/     LXC-Skripte und Grafana-Dashboards
├── memory/             PRD, Roadmap, Changelog, Erkenntnisse
├── plan/               Planung
├── run_local.py        Lokaler Start ohne MongoDB
└── LOCAL_DEV.md        Anleitung für die Entwicklung
```

### Tests

```bash
# Backend (Bash)
cd backend
MONGO_URL=mongodb://localhost DB_NAME=test PYTHONPATH=. python -m pytest tests/
```

Ein Teil der Tests prüft eine laufende Instanz und braucht zusätzlich `REACT_APP_BACKEND_URL` oder eine echte MongoDB. Diese Tests nicht gegen die Produktivanlage ausführen.

```bash
# Browser-Prüfungen gegen die laufende App (Desktop 1920 px, Handy 390 px)
pip install playwright python-dotenv
python -m playwright install --with-deps chromium
python tests/run_ui_regressions.py
python tests/run_ui_regressions.py day_balance_ui_regression
```

## Troubleshooting & Wartung

### Mögliche Fehler

| Problem | Ursache / Prüfung | Lösung |
| --- | --- | --- |
| `mongod` startet nicht | `journalctl -u mongod -n 50`; oft fehlt der CPU die AVX-Unterstützung | Container auf einen Host mit AVX-fähiger CPU umziehen |
| Frontend-Build bricht ab (`Killed`) | zu wenig RAM | `pct set 220 --memory 2048`, neu bauen, danach wieder 1024 |
| 502 Bad Gateway | Backend läuft nicht | `journalctl -u solar-backend -n 50`, `systemctl restart solar-backend` |
| Python-Modul fehlt | Abhängigkeiten unvollständig | `/opt/solar-dashboard/backend/.venv/bin/pip install -r /opt/solar-dashboard/backend/requirements.txt` |
| MQTT verbindet nicht | `last_error` unter Integrationen | Zugangsdaten, ACL, Firewall und `listener` in Mosquitto prüfen |
| Gerät offline trotz Netz | seit über 120 s keine MQTT-Nachricht | Topic mit `mosquitto_sub` mitlesen, IP für den HTTP-Fallback prüfen |
| Trucki reagiert nicht auf Befehle | „Readonly“ aktiv | im Trucki unter MQTT bewusst ausschalten |

### Logs

```bash
pct enter 220
systemctl status solar-backend
journalctl -u solar-backend -f
tail -f /var/log/nginx/access.log
```

### Update

1. Sicherung auf dem Proxmox-Host:

   ```bash
   vzdump 220 --storage local --compress zstd
   ```

2. Code aktualisieren und neu bauen (bei Installation per Git):

   ```bash
   pct exec 220 -- git -c safe.directory=/opt/solar-dashboard -C /opt/solar-dashboard pull --ff-only
   pct exec 220 -- bash /opt/solar-dashboard/deploy/proxmox/build-app.sh
   ```

3. `/api/live` und `/api/integrations/status` prüfen.

Wurde per Archiv installiert, das neue Archiv wie in [`deploy/proxmox/README.md`](deploy/proxmox/README.md) übertragen. `backend/.env` bleibt dabei erhalten.

### Zurücksetzen

Die Sicherung in der Proxmox-Oberfläche unter **CT 220 → Backup → Restore** einspielen. Das überschreibt den Container samt Daten seit der Sicherung.

## Rechtliches & Mitwirkung

### Mitwirkung

- Änderungen als eigener Branch mit Pull Request gegen `main`.
- Größere Änderungen zuerst planen und bestätigen, dann in einer getrennten Vorschau (`/vorschau`) umsetzen und erst nach Freigabe übernehmen.
- Nach der Abnahme App-Texte, Anleitungen und Roadmap aktualisieren.
- Offene Aufgaben: [`memory/ROADMAP.md`](memory/ROADMAP.md)
- Fehler und Vorschläge: [GitHub Issues](https://github.com/Perspektivlos/Solar-Lokal-App/issues)

### Rechtliches

Copyright (c) 2026 T. Hauck (GitHub: [Perspektivlos](https://github.com/Perspektivlos)), Organisation **THCoding**. Alle Rechte vorbehalten.

Der Quellcode ist öffentlich einsehbar, aber nicht zur freien Wiederverwendung lizenziert. Details stehen in [`COPYRIGHT.md`](COPYRIGHT.md), Kontakt über [THCentral.de](https://THCentral.de).

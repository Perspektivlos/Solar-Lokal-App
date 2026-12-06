# Solar Local Dashboard – Product Requirements

## Original Problem Statement
Modernes Dashboard für Solarenergie im lokalen Netzwerk. Funktions-Einstellungen/Tests und Geräte steuern/verwalten.
Geräte: ShellyPro 3EM, Hoymiles HM1500 (AhoyDTU), Trucki2Shelly Gateway, 2× Victron Smartsolar MPPT (VenusOS Large).
Lokaler Mosquitto MQTT Broker & InfluxDB Daten-Integration.

## Core Requirements
- Live-Dashboard mit animiertem Energiefluss-Diagramm
- Mock/Demo mode als Default für Cloud-Entwicklung
- Dark Glassmorphism / Sci-Fi Steuerzentrale mit Neon-Akzenten
- Control-Seite für Hoymiles und Trucki
- Diagnostics-Tab mit Self-Test
- **48h PV Forecast ENTFERNT** – nicht implementieren

## Tech Stack
- **Frontend**: React, TailwindCSS, Recharts, Shadcn/UI, `solar-ui.jsx` (zentrale Glassmorphism-Komponenten)
- **Backend**: FastAPI (Lifespan), MongoDB, Mosquitto MQTT, InfluxDB 2.x
- **Architektur**: DC-gekoppeltes Solar-System

## Code Architecture (Stand: 27.08.2026)
```
/app/backend/
├── server.py          (271 Zeilen) – App lifecycle, Poller, InfluxDB, Config
├── routes.py          (396 Zeilen) – Alle API-Endpunkte via APIRouter
├── collectors.py      (203 Zeilen) – Device-Fetcher & collect_live Aggregator
├── mqtt_client.py     – MQTT-Logik
├── mocks.py           – Demo-Modus-Generatoren
├── influx_points.py   – InfluxDB-Payload-Builder
└── tests/             – 57 passing pytest-Tests

/app/frontend/src/
├── components/solar-ui.jsx  – GlassCard, SectionHeader, Badge etc.
├── components/              – KpiStrip, GridHouseCard, TruckiCard, VictronCard, EnergyFlow
├── pages/                   – Dashboard, Control, History, Diagnose
└── lib/api.js               – Axios API Client
```

## DB Schema
- `config`: `{"_id": "main", "demo_mode": bool, "devices": {}, "mqtt": {}, "victron_mqtt": {}, "influx": {}, "retention": {"enabled": bool, "days": int}, "alarms": {"enabled": bool, "grid_voltage": {...}, "phase_current": {...}, "battery_voltage": {...}, "battery_soc": {...}}}`
- `snapshots`: Zeitreihen-Dokumente vom Poller (15s-Intervall); Index auf `ts`; stündliche Retention löscht alles älter als `retention.days` (Default 21 Tage; bestehender Wert 30 wird beim Start einmalig auf 21 gesetzt, Marker `retention.default_v`)

## API Endpoints
- `GET /api/live` – Live-Daten aller Geräte
- `GET/PUT /api/config` – Konfiguration lesen/schreiben
- `GET /api/history?range=1h|6h|12h|24h` – Verlaufsdaten
- `GET /api/today` – Tageszusammenfassung
- `POST /api/control/hoymiles` – Hoymiles steuern
- `POST /api/control/trucki` – Trucki steuern
- `POST /api/diagnostics/run` – Selbsttest
- `GET /api/diagnostics/raw` – Rohdaten
- `GET /api/integrations/status` – MQTT/InfluxDB/Poller Status
- `GET /api/alarms` – Status-/Alarm-Zusammenfassung (level/count/critical/warning/alarms)
- `GET /api/live` enthält zusätzlich Feld `alarms` (Liste aktiver Alarme)


## Bekannte False Positives / bewusste Design-Entscheidungen (NICHT „fixen")
- **React Hook Dependencies (Code Quality Report)**: Alle gemeldeten `useEffect`/`useCallback`-„missing deps" sind bewusste Mount-only-Poller mit `[]` (Intervalle). Der Report listet zudem lokale Variablen (`id`, `n`, `alive`, `d`) als Deps – technisch unmöglich. Hinzufügen würde Poller bei jedem Render neu starten (Endlosschleifen). → NICHT ändern.
- **Zirkulärer Import routes.py ↔ server.py**: Bewusst via späte Bindung am Dateiende gelöst (`server.py`, `# noqa` + Kommentar), Standard-FastAPI-Muster, keine Runtime-Fehler. → NICHT umbauen.
- **„High Complexity / Long Functions"**: Rein kosmetisch; Refactoring einer getesteten, laufenden App bringt keinen funktionalen Nutzen, nur Regressionsrisiko. → Bewusst belassen.
- **`is`-Vergleiche (Python)**: Alle geprüft. `is None`/`is not None` sind PEP8-konform. `routes.py:370-372` nutzen `r["ok"] is True/False/None` bewusst als **Tri-State** (bestanden/fehlgeschlagen/übersprungen). Umbau auf Truthiness (`not r["ok"]`) würde `None`-Skips fälschlich als Fail zählen → **echter Bug**. → NICHT ändern.
- **Verschachtelte Ternaries (React)**: Kosmetische Lesbarkeit, kein Bug. → Belassen.
- Entscheidung vom Nutzer bestätigt am 28.08.2026 und erneut am 30.08.2026 (Option a: nichts ändern, nur dokumentieren).


## Stand 30.11.2026
- Verlauf Phase 1 fest in `/verlauf` (Tageswahl, Vergleich, Spitzentag, Druck), Altcode entfernt, Prüfskripte grün.
- Handy-Feinschliff Verlauf umgesetzt (Kopfzeile, Diagramme, Bilanz-Karten im Vergleich, skalierte Druckansicht); `useIsMobile` in `hooks/use-mobile.js`.
- v1.6.1: Demo-Badge in der Kopfzeile, Fußleiste neu angeordnet, Uhr rechts im Dashboard; Tageswerte dauerhaft in `energy_days`.
- 30.11.2026: Nutzer bestätigt – beide Grafana-Dashboard-Importe (solar-influxdb-dashboard, solar-devices-dashboard) funktionieren einwandfrei.
- Grafana Phase 2 umgesetzt: 7 Dashboards (Übersicht, Geräte-Detail, 5 Einzelgeräte) mit Online-Zeitleiste und Menü „Gerät wählen"; Import per `import_dashboards.py`.
- Nächste Phasen nur nach Freigabe: Phase 3 Push-Alarme / PDF-Exporte; aus Phase 2 noch offen: SmartShunt-Protokoll-Export, Handbücher, Akku-Rechner.

## Stand 06.12.2026
- PR #86 (`fork-061226`) in `main`: Grafana Phase 2 (7 Dashboards), Trucki-MQTT in jeder Schreibweise (`TRUCKI_TOPIC_VARIANTS`, `trucki_prefix()`), 60-s-Start-Schonfrist (`STARTUP_GRACE_S`, `mqtt_starting()`), Online-Flag in InfluxDB.
- Backend-Module heute: server, routes, collectors, mqtt_client, mocks, influx_points, alarms, discovery, energy_balance, energy_days, phase2(+_routes), smartshunt(+_probe, _routes), sun, verlauf(+_routes), local_inmemory. Der Architekturblock oben (27.08.2026) ist historisch.
- Abnahme an der Anlage offen: Trucki-Fix, 5 Geräte-Dashboards.

## Weitere Dokumente
- `CHANGELOG.md`: umgesetzte Arbeit mit Datum (fortlaufend)
- `ROADMAP.md`: priorisierter Backlog P0/P1/P2
- `LEARNINGS.md`, `test_credentials.md`


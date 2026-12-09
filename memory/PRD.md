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
- v1.6.2 (06.12.2026): Trucki-MQTT jede Schreibweise + Typenschild aus MQTT, Startschonfrist 60 s, Ausfallerkennung (MQTT > 2 min → offline + Alarm), Akku-Rechner 2S3P, Stand = Build-Datum. Als Nächstes: Phase 3 (Auswahl durch Nutzer).
- v1.7.0 (07.12.2026): Phase 3 gestartet – Zuverlässigkeit (Schonfrist-Cooldown, CallbackAPI v2, Alarme nach Neustart schließen, SmartShunt-Restlaufzeit nur beim Entladen) + Auslastung je Gerät Tag/Monat mit Hinweisen (/geraete); Diagnose-Altershinweis; Vorschau-Übersicht /vorschau.
- Nutzerentscheidung 07.12.2026: KEINE Energiekosten, vorerst KEINE Handy-Benachrichtigung.
- Nächste Phasen nur nach Freigabe; aus Phase 2 noch offen: SmartShunt-Protokoll-Export, Handbücher.

- v1.7.1 (09.12.2026): Monatsdiagramm alle Tage, „Keine Messwerte an diesem Tag“, Hinweis-Verlauf je Gerät, Roadmap-Abgleich bei Updates (`merge_roadmap`), Anleitung + Projektbericht auf Stand gebracht.
- **Doku-Pflicht vor jedem Abschluss:** Checkliste in `LEARNINGS.md` („PFLICHT – Doku-Abschluss“) – Roadmap, Version, Anleitung, Projektbericht, Memory.

## Nächster Einstieg (Pause 07.12.2026, Nutzer: „morgen weiter“)
- Letzter Stand: v1.7.0 komplett, testing_agent iteration_58 = Backend 100 %, Frontend 100 % (Demo-Modus, echte Anlage noch nicht mit v1.7.0 geprüft).
- Ordnerstruktur 07.12.: `components/phase2` → `components/dcac`; Vorschauseiten in `pages/preview/`; alte Testberichte in `test_reports/archive/` (aktiv: iteration_56 + 58).
- Offene, vom Nutzer noch NICHT entschiedene Kleinigkeiten (zuerst fragen):
  1. ~~Monatsdiagramm ganzer Monat~~ erledigt 09.12.2026
  2. ~~„Keine Messwerte an diesem Tag“~~ erledigt 09.12.2026
  3. `device_days` speichert measured=False dauerhaft → bei späterem Datenimport kein Neuberechnen.
- Zurückgestellt für die Zukunft (Nutzer 09.12.2026): Grafana-Link je Gerätekarte; Auslastung je Gerät nach InfluxDB/Grafana.
- Echte Anlage beobachten: Hoymiles nachts > 2 min ohne MQTT → evtl. Nacht-Alarm; Trucki MAXPOWER-Einheit (gemeldet 50–80) → SUN-Auslastung ggf. „nicht bewertbar“.

## Weitere Dokumente
- `CHANGELOG.md`: umgesetzte Arbeit mit Datum (fortlaufend)
- `ROADMAP.md`: priorisierter Backlog P0/P1/P2
- `LEARNINGS.md`, `test_credentials.md`


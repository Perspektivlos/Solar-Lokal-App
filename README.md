# Solar-Lokal-App

Die **Solar-Lokal-App** ist eine lokale Steuerzentrale für **autarkes Energiemanagement, Nulleinspeisung & Hardware-Diagnose** – maßgeschneidert für Hoymiles (über AhoyDTU), Victron SmartSolar (über Venus OS), Trucki2Shelly mit Lumentree-SUN-Inverter und einen 48 V-LiFePO4-Speicher.

Die App ruht auf vier ausgewogenen Säulen:

- **Visualisieren** – Live-Dashboard mit animiertem Energiefluss, vier Geräte-Karten und Kennzahlen.
- **Steuern** – Nulleinspeisung, Hoymiles-Begrenzung und Trucki/SUN-Regelung.
- **Analysieren** – InfluxDB-Zeitreihen, Grafana-Dashboards sowie Verlauf & Energiebilanz.
- **Diagnostizieren** – Geräte-Erkennung, Firmware-Vergleich und Selbsttest.

Die App arbeitet komplett **cloudfrei**, ist für den ressourcensparenden Betrieb auf Mini-PCs (z. B. via Proxmox LXC) optimiert und bietet eine moderne Steuerzentrale im **Dark Glassmorphism Sci-Fi-Stil** mit Neon-Akzenten.

<div align="center">
  <img width="428" height="447" alt="Vorschau Dashboard" src="https://github.com/user-attachments/assets/cb13afc1-8cc3-4a2b-8972-1b870d9c063c" />
</div>

---

## 1. Systemarchitektur & Physik (DC-Kopplung)

Die App basiert auf einem physikalisch präzisen Modell eines **DC-gekoppelten Systems**. Im Gegensatz zu reinen AC-Systemen fließen die Energieströme hier auf unterschiedlichen Ebenen zusammen:

1. **Victron SmartSolar MPPTs**: Laden die Batterie direkt auf der **DC-Seite** (Gleichstrom).
2. **Hoymiles HM1500 (über AhoyDTU)**: Wandelt PV-Energie direkt in **AC-Wechselstrom** für das Hausnetz um.
3. **Trucki2Shelly Gateway + Lader/Inverter (SUN)**: Entlädt die Batterie kontrolliert auf die **AC-Seite** (Wechselstrom) ins Hausnetz bzw. regelt die Nulleinspeisung.
4. **Shelly Pro 3EM**: Misst den tatsächlichen Stromaustausch am Netzanschlusspunkt (3-phasig).

### Das Energie- und Verbrauchmodell (Formel)

Um Fehlberechnungen und die Doppelzählung von Ladeleistungen zu vermeiden, ermittelt das Backend die tatsächliche Hauslast (**House Consumption**) nach folgender, physikalisch korrekter Formel:

$$\text{Hausverbrauch} = \text{PV\_AC (Hoymiles)} + \text{Batterie-Entladung (SUN)} + \text{Netzbezug/Einspeisung (Shelly)}$$

*Hinweis:* Die DC-Ladeleistung der Victron MPPTs lädt direkt die Batterie und wird **nicht** direkt als Hauslast gezählt. Das Laden und Entladen der Batterie wird im animierten Energiefluss-Diagramm getrennt und überschneidungsfrei visualisiert:

- **Laden (MPPT/DC)**: Eine diagonale Energiefluss-Linie führt direkt von den Solarpanels (PV) zur Batterie.
- **Entladen (SUN/AC)**: Der Fluss läuft von der Batterie zurück ins Hausnetz.

---

## 2. Unterstützte Geräte & Parsing-Logik

Das Backend fragt die Geräte im lokalen Netzwerk via MQTT (über einen zentralen Mosquitto-Broker) und REST-APIs ab.
**Veraltete Werte:** Kommt von Shelly, AhoyDTU, Trucki oder Victron länger als 120 s keine MQTT-Nachricht (`MQTT_STALE_S` in `backend/mqtt_client.py`), gilt der MQTT-Stand als veraltet. Die App versucht dann HTTP und meldet das Gerät sonst offline mit Alarm „nicht erreichbar“, statt alte Werte weiter anzuzeigen.
**Nachtruhe AhoyDTU:** Die DTU der Anlage antwortet nachts nicht. Von 30 min vor Sonnenuntergang bis 60 min nach Sonnenaufgang (Ortszeit Europe/Berlin, Sonnenstand aus dem eingestellten Standort) bleibt sie offline sichtbar (`ahoy.night_quiet: true`), der Alarm „Hoymiles / Ahoy DTU nicht erreichbar“ und der Hinweis „Wechselrichter sendet keine Daten“ entfallen aber. Tagsüber wird weiter alarmiert; alle anderen Geräte und Schwellwert-Alarme sind nicht betroffen. `/api/live` liefert den Zustand unter `ahoy_night` (`active`, `start`, `end`). Einstellung über `PUT /api/config`:
```json
{"alarms": {"ahoy_night": {"enabled": true, "mode": "sun", "before_sunset_min": 30, "after_sunrise_min": 60,
                           "start": "21:00", "end": "07:00", "timezone": "Europe/Berlin"}}}
```
`mode: "fixed"` nutzt stattdessen die festen Uhrzeiten `start`–`end` (auch über Mitternacht); `enabled: false` schaltet die Nachtruhe ab. Fehlende Felder bekommen die Standardwerte (`DEFAULT_AHOY_NIGHT` in `backend/night_quiet.py`); ohne Eintrag gilt die Nachtruhe mit diesen Standardwerten.

*   **Shelly Pro 3EM (Netzzähler)**:
    *   3-Phasen-Energiemessung (L1, L2, L3) für Wirkleistung, Spannung, Stromstärke und Leistungsfaktor (PF).
    *   Schnittstelle: MQTT oder direkte REST-Abfrage (`/rpc/EM.GetStatus`) mit Fallback.
*   **Hoymiles HM1500 + AhoyDTU**:
    *   **Kanalgenaues Parsing**: Die App parst die JSON-Payloads je Solarmodul-Kanal (`HM1500/ch1` bis `HM1500/ch4`) für DC-Leistung, Spannung und Stromstärke, anstatt nur den aggregierten Kanal 0 anzuzeigen.
    *   Wirkleistungslimit-Rücklesung direkt aus dem Topic `ack_pwr_limit`.
*   **Trucki2Shelly Gateway**:
    *   **Topic-Präfix in jeder Schreibweise**: Die Anlage sendet unter `trucki/…` (Kleinschreibung, Stand 12/2026), ältere Firmware unter `Trucki/…` oder `TRUCKI/…`. Weil MQTT Groß- und Kleinschreibung unterscheidet, abonniert die App alle drei Varianten (`TRUCKI_TOPIC_VARIANTS` in `backend/mqtt_client.py`) und merkt sich die empfangene Schreibweise. Steuerbefehle (`<präfix>/ACSETPOINTOVR`, `ZEPCOVR`, `REBOOTOVR`, `MAXPOWEROVR`, `MINPOWEROVR`, `TARGETOVR`) gehen über `trucki_prefix()` in genau dieser Schreibweise raus.
    *   **Readonly beachten**: Ist im Trucki unter MQTT „Readonly" aktiv, kommen Messwerte an, Steuerbefehle (Sollwert, ZEPC, Neustart) werden aber nicht ausgeführt.
    *   **AC-Ausgang**: Wird ausschließlich aus `TRUCKI/ACDISPLAY` als tatsächlicher Wechselrichter-Ausgang übernommen. `TRUCKI/ACSETPOINT` bleibt ein Sollwert und wird nicht als gemessener AC-Ausgang ausgegeben. Fehlt `ACDISPLAY` oder ist Trucki offline, erscheint der AC-Ausgang als nicht verfügbar; SmartShunt-DC- oder alte Trucki-Batteriewerte werden nicht als Ersatz verwendet.
    *   **Lastkompensation**: Dynamische Schätzung des Ladezustands (SoC) aus der Batteriespannung ($16\text{S } \text{LiFePO}_4$ Kurve), korrigiert um den Spannungsabfall unter Last (Batteriestromstärke).
*   **Victron SmartSolar MPPTs (VenusOS Large)**:
    *   Direktes Abgreifen der DC-Ertragsdaten pro MPPT-Instanz via MQTT-Bridge-Topics (`N/<vrm_id>/solarcharger/<instance>/...`).

---

## 3. Hauptfunktionen & UI-Highlights

*   **Live-Dashboard mit animiertem Fluss**:
    *   Ein interaktives SVG-Flussdiagramm verbindet Solarmodule, Wechselrichter, Batterie, Haus und Stromnetz.
    *   Runde, aufleuchtende Photonen laufen auf schmalen farbigen Führungskanälen. Geschwindigkeit, Dichte und Richtung passen sich den realen Watt-Leistungen an.
    *   DSEG7-Zahlen mit klaren Mono-Einheiten zeigen Live-Leistung, Peak/Nennwert und Auslastung beziehungsweise SoC direkt am Gerät.
*   **Tagesbilanz für Batterie und Energiequellen**:
    *   Zeigt messwertintegrierte Lade-/Entladeenergie, PV-Direktverbrauch, Netzbezug und getrennte PV-/Akku-Exportanteile.
    *   Das Tagesverhältnis Entladung/Ladung ist ausdrücklich **kein Round-Trip-Wirkungsgrad**, weil Entladung aus Energie vorheriger Tage stammen kann.
*   **Start-Schonfrist (60 s)**:
    *   Nach dem Start oder einer MQTT-Neuverbindung unterdrückt die App 60 Sekunden lang Verbindungsalarme (`STARTUP_GRACE_S`, `mqtt_starting()`), weil SmartShunt-Identitäts-Topics verzögert eintreffen. Der SmartShunt zeigt in dieser Zeit „Start: warte auf SmartShunt-Daten"; Spannungs- und SoC-Alarme bleiben aktiv.
    *   Bei häufigen Neuverbindungen beginnt die Schonfrist höchstens alle 10 Minuten neu (`RECONNECT_GRACE_COOLDOWN_S = 600`), damit Verbindungsalarme nicht dauerhaft ausbleiben.
*   **Alarm-Historie**:
    *   Auslösen und Beheben werden mit Zeitstempel in MongoDB (`alarm_events`) protokolliert. Beim Start schließt die App noch offene Alarme mit dem Grund `restart` ab; sind sie weiter aktiv, werden sie neu ausgelöst.
*   **Auslastung je Gerät** (Seite Geräte):
    *   Tages- und Monatsansicht je Gerät mit Ertrag, Spitze, Spitzen-Auslastung und Volllaststunden, dazu Hinweise (z. B. schwacher Ertrag) und ein Hinweis-Verlauf je Monat. Ein Klick auf einen Tag öffnet die Tagesansicht. API: `GET /api/devices/utilization`. Die Tageswerte bleiben nach dem Löschen der Messpunkte erhalten.
*   **Akku-Rechner** (Seite Geräte):
    *   Module (V × Ah × Anzahl) × nutzbarer Anteil ergibt die nutzbare Kapazität, Standard 2S3P mit 6 × 25,6 V / 100 Ah.
*   **Diagnose-Zentrale (Self-Tests & Raw Data)**:
    *   **Automatisierter Selbsttest**: Prüft auf Knopfdruck die Erreichbarkeit und Integrität des Backends, der MongoDB-Datenbank, des Hintergrund-Pollers, des MQTT-Brokers sowie aller 4 Energiekomponenten.
    *   **Rohdaten-Tabellen**: Direkte Einsicht in die zuletzt empfangenen JSON-Payloads und MQTT-Rohdaten aller Hardwaregeräte zur schnellen Fehlerdiagnose. Jede Tabelle zeigt das Alter der Werte und markiert veraltete Daten.
*   **Vorschauseiten**:
    *   Aufbewahrte Entwürfe ohne Menüeintrag sind unter `/vorschau` gesammelt (u. a. `/kpi-preview`, `/scadavis-preview`, `/smartshunt-preview`, `/smartshunt-phase2`); der Code liegt in `frontend/src/pages/preview/`, die DC/AC-Bausteine in `frontend/src/components/dcac/`.
*   **Integrationen & Konfiguration**:
    *   Einstellungs-UI für MQTT-Broker (Server, Port, User, Passwort), InfluxDB-Verbindung und Victron-MPPT-Instanzen.
    *   **Intelligenter Neustart**: Das Backend startet Integrationsprozesse bei Einstellungsänderungen nur dann neu, wenn verbindungsrelevante Keys geändert wurden (z. B. IP-Adressen). Kleinere UI-Anpassungen unterbrechen den Datenfluss nicht.

---

## 4. Langzeit-Analyse mit InfluxDB & Grafana

Die Verlaufsseite zeigt neben den Live-Zeitfenstern einzelne Kalendertage mit Vergleich, Spitzentag des Monats und A4-Druckansicht.
Woche, Monat, Jahr und Vorjahresvergleich laufen ausschließlich über Grafana (InfluxDB 2.x, Flux).

### Messstruktur nach Bereich (`backend/influx_points.py`, `INFLUX_SCHEMA`)
Jeder Punkt hat die Tags `source` und `domain` (`ac`/`dc`/`mixed`); Felder tragen die Einheit im Namen.
-   `pv_ac` (Hoymiles AC), `pv_ac_module` (CH1–CH4), `pv_dc` (Victron MPPT je Instanz)
-   Online-Flag `online` (1/0) in `grid` (total), `pv_ac`, `pv_dc` und `inverter_ac`: 0 bei Offline-Meldung oder wenn der MQTT-Stand älter als 120 s ist
-   `battery_dc` (nur SmartShunt 290: V/A/W/SoC/Restlaufzeit), `battery_dc_counters` (native Gerätezähler)
-   `inverter_ac` (nur Trucki/SUN AC; offline = Lücke, kein Ersatz aus DC)
-   `grid` (Shelly je Phase und gesamt), `house`, `system` (Autarkie/Eigenverbrauch momentan), `system_alarms`
-   `energy_day`: Tagesbilanz je Kalendertag (00:00 Ortszeit), alle 5 min für heute, Vortag abschließend mit `complete = 1`

Der **Demo-Modus schreibt nichts** in InfluxDB. Ältere Measurements bleiben im Bucket erhalten, werden aber nicht mehr abgefragt.

### Sieben Grafana-Dashboards (`deploy/proxmox/grafana/`)
1.  **Übersicht & Langzeit (`solar-influxdb-dashboard.json`)**: Live-Kacheln (24 h), Tageswerte, Wochen-, Monats- und Jahressummen, Autarkie/Eigenverbrauch, spezifischer Ertrag, Batterie DC & SUN AC, Vollzyklen, Jahr gegen Vorjahr, stärkste/schwächste Tage.
2.  **Geräte-Detail (`solar-devices-dashboard.json`)**: alle Geräte mit Online/Offline-Zeitleiste oben.
3.  **Ein Dashboard je Gerät** (`solar-device-<gerät>-dashboard.json`, UID `solar-geraet-<gerät>`): Shelly (Strom/PF je Phase, Bezug/Einspeisung), Hoymiles (Spannung/Strom/Tagesertrag je Kanal, Auslastung), Victron (Ladephase, Batteriespannung, Auslastung, Tagesertrag je MPPT), SmartShunt (V/A, Laden/Entladen, SoC, Restlaufzeit, entnommene Ah) und Trucki/SUN (Soll gegen Ist mit min/max, Status, Tages-/Gesamtenergie).

Über das Menü **„Gerät wählen ▾"** wechselt man zwischen den Geräte-Dashboards, der Zeitraum bleibt erhalten. Alle Dashboards werden aus `generate_dashboards.py` erzeugt und lassen sich mit `import_dashboards.py` auf einmal importieren:

```bash
GRAFANA_URL=http://192.168.0.202:3000 GRAFANA_TOKEN=… python3 deploy/proxmox/grafana/import_dashboards.py
```

Einrichtung: [`deploy/proxmox/grafana/INFLUXDB-GRAFANA-SETUP.md`](deploy/proxmox/grafana/INFLUXDB-GRAFANA-SETUP.md).

---

## 5. Installation & Deployment auf Proxmox VE

Das Projekt liefert automatisierte Skripte im Verzeichnis `deploy/proxmox/`, um die Anwendung sicher und isoliert als LXC-Container unter Proxmox bereitzustellen.

### Ressourcen-Empfehlungen für den LXC-Container:
-   **CPU**: 2 vCPUs (reicht vollkommen aus).
-   **RAM**: 1 GB (2 GB empfohlen für den initialen Build-Prozess).
-   **Speicher**: 8 GB (der Speicherbedarf für MongoDB-Snapshots beträgt bei einem 15s-Intervall nur ca. 50 MB pro Monat).

### Schnell-Installation (Schritt für Schritt)

1.  **Repository klonen & Code vorbereiten**:
    Klonen Sie das Repository auf Ihrem lokalen Rechner und packen Sie die relevanten Verzeichnisse:
    ```bash
    tar czf solar-dashboard.tar.gz --exclude='node_modules' --exclude='__pycache__' --exclude='.venv' --exclude='build' --exclude='.git' backend frontend deploy
    scp solar-dashboard.tar.gz root@<DEIN_PROXMOX_IP>:/root/
    ```

2.  **LXC-Container erstellen (auf dem Proxmox-Host)**:
    Legen Sie die Skripte `pve-create-lxc.sh` und `install.sh` im Proxmox-Host unter `/tmp` ab und führen Sie sie aus:
    ```bash
    bash pve-create-lxc.sh
    ```
    Das Skript erstellt einen Debian-basierten LXC-Container, installiert MongoDB, Python 3, Node.js, Yarn, Nginx und konfiguriert die Systemd-Dienste.

3.  **Code übertragen und App bauen**:
    ```bash
    pct push 220 /root/solar-dashboard.tar.gz /opt/solar-dashboard.tar.gz
    pct exec 220 -- bash -lc 'cd /opt && mkdir -p solar-dashboard && tar xzf solar-dashboard.tar.gz -C solar-dashboard && rm solar-dashboard.tar.gz'
    pct exec 220 -- bash -lc '/opt/solar-dashboard/deploy/proxmox/build-app.sh'
    ```
    Die App ist nun im lokalen Netzwerk unter der konfigurierten Container-IP erreichbar. Die Skripte verwenden standardmäßig CT 220 mit DHCP (`CT_ID`/`CT_IP` änderbar). Die Produktivinstanz läuft als **CT 220** unter `http://192.168.0.210/` (Dienst `solar-backend`, Code in `/opt/solar-dashboard`).

### InfluxDB & Grafana Setup
-   Führen Sie das Skript `pve-create-influxdb-lxc.sh` auf dem Proxmox-Host aus, um InfluxDB 2.7 in einem separaten LXC-Container mit dem Bucket `solar` zu installieren. Die Anlage und die App-Voreinstellung nutzen die Organisation **`Solar Lokal`**; der Skript-Standard ist `home`, deshalb beim Anlegen `INFLUX_ORG="Solar Lokal"` setzen.
-   Importieren Sie die sieben Dashboards aus `deploy/proxmox/grafana/` in Ihr bestehendes Grafana (von Hand oder per `import_dashboards.py`). Detaillierte Schritte finden Sie im Setup-Guide: **[`INFLUXDB-GRAFANA-SETUP.md`](deploy/proxmox/grafana/INFLUXDB-GRAFANA-SETUP.md)**.

---

## 6. Entwicklung & Lokales Testen

### Backend (FastAPI + Pytest)
1.  Python-Abhängigkeiten im `backend`-Verzeichnis installieren:
    ```bash
    cd backend
    pip install -r requirements.txt
    ```
2.  Tests ausführen (erfordert gesetzte Dummy-Umgebungsvariablen für MongoDB-Importe):
    ```bash
    MONGO_URL=mongodb://localhost DB_NAME=test PYTHONPATH=. python -m pytest tests/
    ```
    Ohne MongoDB startet das Backend lokal per `python run_local.py` mit In-Memory-Datenbank, siehe [`LOCAL_DEV.md`](LOCAL_DEV.md).
3.  Browser-Prüfskripte (`tests/*.py`, alle mit `async run(page)`) gesammelt gegen die laufende App ausführen:
    ```bash
    pip install playwright python-dotenv && python -m playwright install --with-deps chromium
    python tests/run_ui_regressions.py            # alle Skripte, Ergebnis PASS/FAIL je Skript
    python tests/run_ui_regressions.py day_balance_ui_regression   # einzelnes Skript
    ```
    Die Skripte prüfen Desktop (1920 px) und Handy (390 px); sie schreiben keine Dateien und keine Anlagenwerte.

### Frontend (React 19 + Tailwind)
1.  Abhängigkeiten installieren:
    ```bash
    cd frontend
    yarn install
    ```
2.  Entwicklungsserver starten (CRA/craco):
    ```bash
    yarn start
    ```
3.  Produktions-Build manuell erstellen:
    ```bash
    yarn build
    ```

---

## 7. Troubleshooting & Wartung

*   **MongoDB startet nicht (`mongod` status failed)**:
    Ältere CPUs unterstützen eventuell kein AVX. Prüfen Sie die Logs mit `journalctl -u mongod -n 50`. Weichen Sie im LXC ggf. auf eine ältere MongoDB-Version aus (z. B. `mongodb-org=7.0.5`) oder migrieren Sie den Container auf einen moderneren CPU-Kern.
*   **Yarn Build bricht mit Out-of-Memory (OOM) ab**:
    Erhöhen Sie den RAM des LXC-Containers während des Builds temporär auf 2 GB:
    ```bash
    pct set 220 --memory 2048
    ```
    Das Skript `build-app.sh` limitiert die Node-Speichernutzung automatisch via `NODE_OPTIONS=--max-old-space-size=2048` und startet das Backend vor dem Frontend-Build, damit die API auch bei Build-Verzögerungen erreichbar bleibt.
*   **Service-Logs einsehen**:
    ```bash
    # Backend-Dienst live verfolgen
    journalctl -u solar-backend -f
    ```

---

## 8. Arbeitsweise & Zukunftsplanung

### Preview-Prinzip
1. Größere Änderungen werden zuerst geplant und ausdrücklich bestätigt.
2. Neue Funktionen und Optimierungen entstehen in einer getrennten Vorschau; die bestehende Hauptansicht bleibt bis zur Abnahme unverändert.
3. Erst nach Prüfung und Freigabe wird die Vorschau übernommen.
4. Abschließend werden App-Texte, Informationen, Anleitungen, technische Details, Roadmap und Beschreibungen auf den ausgelieferten Stand gebracht.
5. Neue Planungen werden als eigener datierter Abschnitt ergänzt und überschreiben keine früheren Planungsstände.

### Geplante Zukunftsaufgaben
- Hersteller-Handbücher für Hoymiles/AhoyDTU, Victron SmartSolar/Venus OS/SmartShunt, Shelly Pro 3EM und Trucki/SUN passend zu den Gerätebereichen hinterlegen.
- Alle sieben Grafana-Dashboards sind importiert (06.12.2026); Shelly-, Hoymiles-, Victron- und SmartShunt-Dashboard noch einzeln ansehen.
- Trucki-Steuerbefehle testen, sobald im Trucki „Readonly“ bewusst ausgeschaltet ist; Payload für `REBOOTOVR` gegen das Handbuch prüfen.
- Hoymiles/AhoyDTU nachts: Nachtruhe ohne Alarm umgesetzt (siehe Abschnitt 2, `alarms.ahoy_night`); an der Anlage eine Nacht und einen Morgen beobachten und die Puffer bei Bedarf anpassen.
- `device_days` speichert Tage ohne Messwerte dauerhaft; bei späterem Datenimport werden sie nicht neu berechnet.
- Zurückgestellt: Grafana-Link je Gerätekarte, Auslastung je Gerät auch in InfluxDB/Grafana.
- Bestätigte potenzielle Verbesserungen fortlaufend priorisieren, per Preview umsetzen und nach Freigabe dokumentieren.

---

## 9. SmartShunt-IP65-Vorschau

Die Phase-1-Ansicht liegt getrennt unter **`/smartshunt-preview`**. Sie verändert weder Dashboard/Hauptnavigation noch die Trucki/SUN-Regelung.

- Quelle: lokales Venus OS MQTT, fest `N/<Portal-ID>/battery/290/#`; kein VRM-Cloudzugriff.
- Betriebsart: ausschließlich lesen; keine SmartShunt-Steuerbefehle und keine akustischen Alarme.
- API: `GET /api/smartshunt/preview` und `GET /api/smartshunt/history?range=1h|3h|6h|12h|24h`.
- Verifikation: Produktname SmartShunt + Instanz 290 + USB/VE.Direct + `Connected=1`.
- Datenzustände: aktuell bis 90 s, veraltet bis 180 s, danach beziehungsweise bei falscher Identität/Trennung nicht verfügbar.
- Vorzeichen: positiv = Laden, negativ = Entladen.
- Gerätehistorie: SmartShunt-Zähler werden direkt übernommen; sie werden nicht aus Live-Messpunkten neu berechnet.
- Zusatzsensoren: Mittelpunkt, Temperatur und Starterspannung erscheinen nur, wenn Venus OS reale Werte liefert.
- Lokale Hardwareprüfung: Im Diagnose-Tab startet **„Echte Daten prüfen“** einen einmaligen Read-only-Test. Er abonniert nur `N/<Portal-ID>/battery/290/#`, fordert `R/<Portal-ID>/keepalive` an und sendet niemals `W/`-Steuerbefehle.
- Abnahmebedingung: Produkt, Instanz 290, USB/VE.Direct, `Connected=1`, Spannung, Strom, echte `Dc/0/Power`, SoC und mindestens ein nativer Gerätezähler müssen vollständig empfangen werden. Erst dann zeigt das Protokoll **ABNAHMEBEREIT**.

**Hardwareabnahme 05.11.2026:** Der lokale Prüflauf wurde mit `N/b827eb79321c/battery/290/`, SmartShunt IP65 300A, Instanz 290, USB/VE.Direct, `Connected=1`, aktuellen Pflichtmesswerten und 13 nativen Gerätezählern erfolgreich nachgewiesen. Der Lauf bestätigte außerdem, dass keine `W/`-Steuerbefehle gesendet wurden. Phase 1 ist damit hardwareseitig freigegeben; eine Übernahme in Hauptseiten erfolgt erst als eigene Phase 2.

**Phase-2-Kernvorschau:** Unter **`/smartshunt-phase2`** stehen Dashboard, Energiefluss, Geräte, Diagnose und Verlauf mit strikt getrennten SmartShunt-DC- und Trucki/SUN-AC-Werten bereit. Zeitverläufe und Tagesbilanz führen DC-Ladung/-Entladung und AC-Ausgang getrennt; fehlende Messdomänen erscheinen als nicht verfügbar. Die kanonischen Hauptseiten bleiben bis zur zweiten ausdrücklichen Abnahme unverändert. PDF-/JSON-Direktexport ohne Archiv folgt später innerhalb Phase 2.

**Kanonischer Offline-Vertrag 28.11.2026:** Ein lokaler Screenshot mit absichtlich abgeschaltetem Trucki/SUN bestätigte aktuelle SmartShunt-DC-Werte bei gleichzeitig nicht verfügbarem SUN-AC-Ausgang. Die Nachprüfung deckte eine noch aktive, nur aus SmartShunt-Entladung abgeleitete DC→SUN-Flussanimation sowie zwei Anzeigen veralteter Trucki-Rohwerte auf. Diese Pfade sind entfernt: Offline-/fehlende AC-Daten bleiben `–`, alle zugehörigen SUN-Flüsse sind inaktiv und SmartShunt bleibt unabhängig als DC-Batteriequelle sichtbar.

Im Demo-Modus sind SmartShunt-Telemetrie und -Verlauf **MOCKED**. Für den lokalen Hardwaretest `demo_mode=false`, den vorhandenen MQTT-Zugang und die korrekte Venus-OS-Portal-ID verwenden. Die Hauptseiten übernehmen SmartShunt erst nach ausdrücklicher Freigabe der Vorschau.

---

## 10. Rechtliches & Mitwirkung

**Solar-Lokal-App**

Copyright (c) 2026 T. Hauck (GitHub: [Perspektivlos](https://github.com/Perspektivlos)), Organisation: **THCoding**.

Der Quellcode ist öffentlich einsehbar, aber nicht zur freien Wiederverwendung lizenziert. Details entnehmen Sie bitte `COPYRIGHT.md` oder kontaktieren Sie uns über [THCentral.de](https://THCentral.de).

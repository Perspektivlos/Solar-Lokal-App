# Changelog – Solar Local Dashboard

## Completed Work

### Kernfunktionen (Feature-Set)
- [x] Live-Dashboard mit animiertem EnergyFlow-Diagramm
- [x] 6-KPI-Strip mit 15-Min-Sparklines + Hover-Tooltip (Min/Ø/Max)
- [x] Geräte-Karten: Trucki, Victron/MPPT-Vergleich, Hoymiles/Ahoy, Shelly 3-Phasen, Batterie-Netto, Round-Trip, Phasen-Schieflast
- [x] Rubrik-Sektionen mit Geräte-Weblink (↗) + aufklappbaren, live-gefüllten Detail-Panels (IntroCard-Struktur je Rubrik)
- [x] Control-Seite (Hoymiles + Trucki), Diagnostics-Self-Test, History (Recharts)
- [x] Demo/Mock-Modus als Default; MQTT/InfluxDB-Integration

### Architektur & Qualität
- [x] Backend modularisiert: server/routes/collectors/mqtt_client/mocks/influx_points; Lifespan-Migration; 57/57 Pytest-Tests
- [x] Type-Hints in routes.py & server.py (additiv, 30.08.2026)
- [x] Forecast vollständig entfernt (FE+BE, per Grep verifiziert)
- [x] Security Audit dokumentiert; Risiken vom Nutzer bewusst akzeptiert (LAN-only)
- [x] Deploy (Proxmox): build-app.sh mit Vollständigkeits-Check (10 Kern-Dateien) + selbstheilender craco.config-Fallback

### Design (aktueller Stand)
- [x] Sci-Fi Dark Glassmorphism; Palette Schwarz/Mitternachtsblau/Mattgrau/Silber + Weiß/Blau
- [x] Kacheln als erhöhte Navy-Fläche, klar abgehoben vom fast-schwarzen Hintergrund (#04060c); Card-Lift-Hover, Akzent-Glow oben, Sparkline-Flächenfüllung
- [x] 3-Font-System: **Chakra Petch** (Labels) · **IBM Plex Sans** (Body) · **JetBrains Mono** (Zahlen)
- [x] Erweiterte Tailwind-Spacing-Scale + luftigeres Layout; Auto-Versionierung im Footer (package.json → v1.3.0 + Build-Datum)

### Behobene Bugs
- [x] Runtime: „TRAIL_WINDOW_MS / buildTrail is not defined" → Helfer in Komponenten-Scope (verifiziert testing_agent, iteration_12)
- [x] PR-Review-Triage: defensive .get()-Zugriffe, try/finally im Config-Test, History-Fehlerstatus (role=alert), NavLink aria-label, README-tar & .gitignore
- [x] tailwind.config: doppelter `colors`-Key gemerged (silver/midnight-Utilities aktiv)

### Deployment-Readiness (01.09.2026 – PASS)
- [x] .gitignore: `.env`-Ausschlüsse entfernt (für K8s-Deployment nötig)
- [x] MongoDB-Queries begrenzt: `/history` `.limit(10000)`, `/today` `.limit(20000)`, `/diagnostics` `estimated_document_count()`
- [x] deployment_agent-Check: PASS – keine Blocker, alle Endpoints HTTP 200

### DB-Retention (03.09.2026)
- [x] Config-Key `retention: {enabled, days}` (Default 30 Tage) in DEFAULT_CONFIG + ConfigUpdate
- [x] Stündlicher Hintergrund-Task `retention_loop` in Lifespan; löscht Snapshots älter als N Tage
- [x] Index `db.snapshots.ts` beim Startup automatisch angelegt (schnellere Queries & Deletes)
- [x] Diagnostics zeigt DB-Retention-Status (Tage, letzter Lauf, total gelöscht)
- [x] Pytest `tests/test_retention.py` (3 Tests, 60/60 pass)

### Lokaler Start ohne MongoDB (07.06.2026)
- [x] `backend/local_inmemory.py` patcht MongoDB-Client via `mongomock-motor` (In-Memory) vor Import von `server.py`
- [x] `run_local.py` startet standardmäßig In-Memory (`USE_REAL_DB=1` für echte MongoDB); `.vscode/launch.json` mit 2 Configs
- [x] App-Code unverändert; nur lokaler Dev/Test-Start betroffen

### Grafana-Link + Energiefluss-Animation (07.06.2026)
- [x] Verlauf-Seite: Button „Grafana" öffnet `http://192.168.0.202:3000` (SCADA-Stil)
- [x] EnergyFlow: fließende Partikel, watt-abhängiges Tempo (`flowDurSec`), mitfließender Richtungspfeil
- [x] Roadmap-Dialog: Klick auf Footer-Version öffnet Roadmap (`RoadmapDialog.jsx`)

### Phase A – Status-Alarme (07.06.2026)
- [x] Backend `alarms.py`: feste Schwellwerte (Über-/Unterspannung, Überstrom, Akku-SoC/Spannung), Verbindungs-Alarme (Gerät nicht erreichbar, MQTT weg, Ahoy online aber Wechselrichter ohne Daten); Demo unterdrückt Verbindungs-Alarme
- [x] `/api/live` enthält `alarms`; neuer `/api/alarms` (level/count/critical/warning)
- [x] Frontend: globales `StatusBanner` (Dashboard), `SystemStatusLight` (Header, alle Seiten), Alarm-Badges an Sektions-Headern
- [x] Pytest `tests/test_alarms.py` (12 Tests) – gesamt 72/72 pass

### Phase B – Geräte-Settings auslesen & vorbelegen (07.06.2026)
- [x] Steuerungs-Seite lädt `/api/live` beim Mount + Button „Werte vom Gerät laden" (`btn-reload-device`)
- [x] Slider werden aus Geräte-Werten vorbelegt: Hoymiles `limit_percent`; Trucki `ac_setpoint_w/target_w/min_power_w/max_power_w`
- [x] Pro Slider: „Aktuell am Gerät: X" + „Übernehmen"-Pill + „synchron"-Anzeige (`*-current`, `*-adopt`)
- [x] Trucki-Status-Pills (AC-Output/ZEPC/AC aktuell/SoC); read-only Victron-MPPT-Panel (`control-victron`)

### Alarm-Schwellwerte konfigurierbar (07.06.2026)
- [x] `config.alarms` (enabled + 4 Schwellwert-Gruppen) in DEFAULT_CONFIG + ConfigUpdate
- [x] `alarms.merge_thresholds()` merged Config über Defaults; `/api/live` & `/api/alarms` respektieren `alarms.enabled`
- [x] Settings-UI `AlarmSettings.jsx` auf Geräte-Seite (numerische Inputs, Master-Toggle, Standard/Speichern)
- [x] Pytest: gesamt 15 Alarm-Tests (merge + config-driven); Frontend E2E via testing_agent iteration_13 (9/9 PASS, 100%)

### Alarm-Historie + Grafana Auto-Provisioning (08.06.2026)
- [x] Backend protokolliert Alarm-Zustandswechsel (raised/resolved) mit Zeitstempel in MongoDB-Collection `alarm_events` (`_log_alarm_transitions` im Poller); Index `alarm_events.ts`; Retention bereinigt auch alarm_events
- [x] Neuer Endpoint `GET /api/alarms/history?limit=` (neueste zuerst)
- [x] Frontend `AlarmHistory.jsx`: volle Liste auf Diagnose, kompakt auf Verlauf (raised=„Ausgelöst", resolved=„Behoben")
- [x] Grafana Auto-Provisioning: `deploy/grafana/provisioning/` (Datasource `influxdb-solar` + Dashboard-Provider + provisioniertes Dashboard) + `docker-compose.yml` (ENV-gesteuert, `GF_SECURITY_ALLOW_EMBEDDING=true`)
- [x] Pytest `tests/test_alarm_history.py` (5 Tests) – gesamt 85/85 pass

### Grafana-Dashboards kombiniert & überarbeitet (09.06.2026)
- [x] Manuelle + provisionierte Variante aus EINER Quelle; neue Reihe „Netzbilanz & PV-Steuerung" (Netz Bezug/Einspeisung, Autarkie/Eigenverbrauch-Verlauf, Hoymiles-Limit, Victron-Akkuspannung je MPPT); 16 Panels/6 Reihen; README aktualisiert

### Grafana-Embed + Energiebilanz (08.06.2026)
- [x] Verlauf-Seite: einklappbares **Grafana-iframe-Panel** (`grafana-embed`), nutzt konfigurierbare `grafana_url` (Embedding im Compose aktiviert)
- [x] Neuer Endpoint `GET /api/energy/balance?period=day|month&limit=` (kWh aus Snapshots aggregiert; PV/Bezug/Einspeisung/Eigenverbrauch)
- [x] Frontend `EnergyBalance.jsx`: kWh-Balkendiagramm mit Tag/Monat-Umschaltung auf der Verlauf-Seite
- [x] Pytest `tests/test_energy_balance.py` (3 Tests) – gesamt 88/88 pass


## Neuer Umsetzungsabschnitt – SCADA-DSEG7-Leistungsfluss (30.10.2026)

### Auftrag
- Die Animation des bestehenden `EnergyFlow` in eine klarere **SCADA-Dark + DSEG7-Optik** überführen, ohne Datenlogik, Topologie, Gerätefarben oder Steuerung zu ändern.

### Umsetzung
- Runde Photonen wurden durch kantige, entlang der Flussrichtung rotierende **LED-/7-Segment-Balken** ersetzt (`flow-segments-*`). Segmentanzahl und Laufzeit bleiben watt- und tempoabhängig; Netz-Einspeisung läuft weiterhin rückwärts.
- Leitungen besitzen jetzt einen dunklen Instrumentenkanal, eine dezente Metall-Innenbahn und eine segmentierte Farblaufspur. Der SVG-Untergrund kombiniert tiefdunklen SCADA-Verlauf, 40er-Raster und feine horizontale Scanlines.
- Knoten-Leistung, Auslastung/SoC, Batterie-Ring, Hover-Watt-Pills und Inspector-Werte nutzen `DSEG7-Classic` mit `JetBrains Mono` als Fallback. Testids ergänzt: `energy-flow-panel`, `flow-segments-*`, `flow-pill-*-value`, `flow-inspector-value-*`.
- Reduced Motion und „Fluss aus" entfernen weiterhin sämtliche SMIL- und CSS-Bewegungen. Auto/Kompakt/Detail, Tempo, Persistenz, Hover-Inspector und Live-Polling bleiben unverändert.
- Extremfall +2.500 W / 100 % SoC durch reservierte DSEG-Zahlenspalten behoben; kein Überlappen in Kompakt oder Detail.

### Verifikation
- Testing-Agent iteration_35: 73/74 Prüfungen bestanden; einzig gefundener Maximalwert-Überstand anschließend korrigiert.
- Retest: Segmentbewegung gemessen, Gegenrichtung/Toggle/DSEG bestätigt, +2.500 W und 100 % in Detail/Kompakt ohne Überschneidung, neue Testids vorhanden, 390 px ohne Seiten-Overflow.
- Production Build und 9/9 Gerätekennzahlen-Helfertests erfolgreich. Hardwarewerte bleiben im Demo-Modus simuliert.

## Neuer Umsetzungsabschnitt – Lichtbalken & runde Photonen (30.10.2026)

### Auftrag
- Leitungen im Energiefluss als durchgehenden Lichtstrahl/Lichtbalken darstellen und die Photonen wieder rund sowie sichtbar aufleuchtend ausführen.

### Umsetzung
- Aktive Flüsse bestehen aus dunklem Leitungsbett, farbigem Halo, solidem Lichtkern und feinem weißem Zentrum; keine gestrichelte Segmentstrecke mehr.
- Bewegte Elemente sind wieder runde Photonen: farbiger Kern mit heller Kontur plus größerer Halo. Radius und Opazität pulsieren, während die Photonen watt- und tempoabhängig entlang des Pfades laufen.
- Netzrichtung, Watt-Dichte, Tempo, Fluss-Toggle, Reduced Motion, DSEG7-Telemetrie, SCADA-Hintergrund und alle Gerätekennzahlen bleiben erhalten.
- Reduced Motion zeigt weiterhin den statischen Lichtbalken, entfernt aber Photon-/Beam-Animationen vollständig.

### Verifikation
- Testing-Agent iteration_36: **78/78 Frontend-Prüfungen bestanden** – solide Lichtbalken, zwei Kreis-Layer je Photon, Aufleuchten, Bewegung/Gegenrichtung, Watt-Skalierung, Tempo, Persistenz, Reduced Motion und DSEG7.
- 29/29 Gerätekennzahlen, Live-Polling und +2.500 W/100%-Randfall bestanden; keine Runtime-Fehler, Integrationsfehler, Knotenkollisionen oder Seiten-Overflows bei 1920×800 und 390×844.
- Production Build erfolgreich. Hardwarewerte bleiben im Demo-Modus simuliert; Randfälle wurden ausschließlich browserseitig gemockt.

## Neuer Umsetzungsabschnitt – Lichtbalken als Photon-Hintergrund (30.10.2026)

### Auftrag
- Die Lichtbalken sollen visuell nur noch als Hintergrundlicht für die bewegten Photonen dienen.

### Umsetzung
- Der breite Farbschein wurde diffuser und breiter, gleichzeitig deutlich transparenter abgestimmt.
- Der solide Farbkern wurde von 4–5 auf 3–4 SVG-Einheiten reduziert; sein Puls liegt nur noch zwischen 24 und 42 % Deckkraft.
- Der weiße Mittelpunkt ist schmaler und ruhiger. Die runden Photonkerne bleiben hell und erreichen sichtbar höhere Deckkraft als der Strahl.
- Hover verstärkt den Hintergrund weiterhin moderat, ohne die Photonen zu überstrahlen.

### Verifikation
- Gemessene Deckkraft im Live-Zustand: Hintergrundbalken ca. 0,34, Photonenkern ca. 0,84; Photon bleibt damit klar dominant.
- Bewegung, Dichte, Richtung und runde Halo-Animation unverändert aktiv.
- Desktop 1920×800 und Mobil 390×844 visuell geprüft; kein Seiten-Overflow. Production Build erfolgreich.

## Neuer Umsetzungsabschnitt – Schmaler Photon-Führungskanal (30.10.2026)

### Auftrag
- Den bisherigen Lichtbalken auf einen einfachen, schmalen Kanal reduzieren, auf dem die runden Photonen laufen.

### Umsetzung
- Breiter Leistungshalo und pulsierender Beam wurden entfernt.
- Aktive Leitung besteht nur noch aus einem 5,5-Einheiten dunklen Unterkanal, einer 2,1-Einheiten farbigen Führungslinie und einer feinen 0,35-Einheiten Lichtkante.
- Beim Hover wächst die Farblinie kontrolliert auf maximal 2,6 Einheiten; Photonengröße, Leuchten, Dichte, Geschwindigkeit und Richtung bleiben unverändert.
- Neuer eindeutiger Selektor `flow-channel-*`; Reduced Motion lässt den statischen Kanal sichtbar und entfernt nur die bewegten Photonen.

### Verifikation
- Alle fünf aktiven Kanäle im Detailmodus mit 2,1 SVG-Einheiten gemessen; keine frühere `flow-light-beam`-Klasse mehr vorhanden.
- Photonbewegung erneut gemessen, Reduced Motion geprüft, Desktop/Mobil visuell bestätigt und 390 px ohne Seiten-Overflow.
- Production Build erfolgreich; wiederverwendbarer EnergyFlow-Regressionstest auf den schmalen Kanal aktualisiert.

## Neuer Umsetzungsabschnitt – Doppelte Akku-Anzeige entfernt (30.10.2026)

### Auftrag
- Die doppelte SoC-Zahl am Batterie-Knoten des Energieflusses entfernen.

### Umsetzung
- Die kleine numerische SoC-Anzeige im runden Akku-Emblem wurde durch ein eindeutiges Batteriesymbol ersetzt.
- Der große Prozentwert rechts bleibt als einzige numerische SoC-Anzeige bestehen und behält die vereinbarte W-&-%-Hierarchie.
- Der äußere Ring darf den Ladezustand weiterhin rein visuell andeuten; es gibt keine zweite Zahl mehr.
- Neuer semantischer Selektor `flow-battery-emblem` ersetzt den früheren Zahlenring-Selektor.

### Verifikation
- Detail-, Kompakt- und mobile Auto-Ansicht geprüft: exakt eine numerische SoC-Anzeige je Batterie-Knoten.
- Batteriesymbol enthält keinen Text, Prozentwert bleibt sichtbar; 390 px ohne Seiten-Overflow.
- Production Build erfolgreich.

## Neuer Umsetzungsabschnitt – Energiefluss-Kachel ans App-Design angepasst (30.10.2026)

### Auftrag
- Die äußere Energiefluss-Kachel an das etablierte Design der übrigen Geräte- und Detailkarten angleichen.

### Umsetzung
- Frühere helle `glass-strong`-Hülle durch denselben tiefdunklen 150°-Kartenverlauf wie `GlassCard` ersetzt (`#0d1626` → `#070c18`).
- Radius, Innenkante, Randtransparenz und Schatten entsprechen nun dem gemeinsamen App-Kartensystem.
- Cyanfarbene 3-px-Akzentoberkante mit Verlauf und Glow ergänzt.
- Titelbereich verwendet jetzt dieselbe 26×26-px-Iconbox, Typohierarchie, Header-Trennlinie und responsive Innenabstände wie die anderen App-Karten.
- Bestehende Flusssteuerung, schmale Kanäle, Photonen, DSEG-Werte und Inspector bleiben unverändert.

### Verifikation
- Berechnete Hintergrundverläufe und 12-px-Radius von Energiefluss- und Solar-Gerätekarte stimmen exakt überein.
- Auto/Detail und Tempo-Schalter weiter funktionsfähig; Desktop 1920×800 und Mobil 390×844 visuell geprüft.
- Kein Seiten-Overflow; Production Build erfolgreich.

## Neuer Umsetzungsabschnitt – Klare Watt- und Hover-Einheiten (30.10.2026)

### Auftrag
- Das missverständliche DSEG-Symbol anstelle des Buchstabens „W" korrigieren und die Hover-Angaben einfacher sowie klarer gestalten.

### Umsetzung
- DSEG7 bleibt ausschließlich für numerische Knotenwerte erhalten.
- Einheiten `W` und `%` werden in jedem Energiefluss-Knoten separat mit `JetBrains Mono`, normalem Zeichenabstand und ruhiger Gewichtung gerendert.
- Hover-Watt-Pills trennen Zahl und Einheit ebenfalls; der Zahlenwert bleibt DSEG7, das `W` ist klares Mono.
- Inspector-Werte verwenden vollständig `JetBrains Mono`, da zusammengesetzte Angaben wie `800 W · 43 %` in einer Segmentanzeige schlechter lesbar sind. Dieser Abschnitt ersetzt damit nur für den Hover-Inspector die frühere DSEG-Festlegung.
- Eindeutige Unit-Testids ergänzt: `flow-*-unit`, `flow-*-percent-unit`, `flow-pill-*-unit`.

### Verifikation
- Berechnete Schriftfamilie für Knoten-W, Prozentzeichen, Hover-W und Inspector: `JetBrains Mono`; keine DSEG-Vererbung auf Einheiten.
- Detail- und mobile Auto-Ansicht inklusive Hover-Pill geprüft; klare `W`-Darstellung und kein Seiten-Overflow.
- Production Build erfolgreich; EnergyFlow-Regressionstest an die klare Inspector-Typografie angepasst.

## Neuer Umsetzungsabschnitt – Tagesbilanz fachlich und technisch validiert (01.11.2026)

### Auftrag
- Prüfen, ob sämtliche Berechnungen der Tages-kWh-Bilanz korrekt sind und fehlerfrei vom Backend an die Oberfläche übertragen werden.

### Festgestellte und behobene Fehler
- Die PV-Karte verwendete erneut Live-YDay-Gerätezähler statt des messwertintegrierten `today.pv_kwh`.
- Hausverbrauch wurde im Frontend aus Teilwerten neu abgeleitet statt das gemessene `consumption_kwh` zu verwenden.
- Gesamter Netzexport wurde pauschal der PV zugerechnet; gesamte Akkuentladung pauschal dem Haus. Das war bei parallelem PV-/Akkubetrieb fachlich falsch.
- „Round-Trip Wirkungsgrad" war nur das Verhältnis Tagesentladung/Tagesladung und damit kein echter Zykluswirkungsgrad.
- Historische Tagesbalken ordneten zeitlich getrennten Nacht-Akku-Export der Tages-PV zu und verwendeten ein festes 15-s-Raster statt realer Zeitabstände.
- Leere oder unvollständige Tage wurden als echte Nullwerte interpretiert; ein API-Ausfall konnte zuvor einen alten Wert stehen lassen.

### Umsetzung
- Gemeinsame Backend-Berechnung `_summarize_energy_rows`: trapezförmige Integration anhand realer Zeitstempel; nicht-positive Intervalle und Lücken über 600 s werden übersprungen.
- Neue explizite API-Felder: `pv_direct_kwh`, `battery_to_house_kwh`, `pv_export_kwh`, `battery_export_kwh`, `battery_discharge_charge_pct`.
- AC-Export wird pro Messzeitpunkt bei gleichzeitigem PV- und Akkubetrieb proportional zur momentanen AC-Leistung aufgeteilt. Diese notwendige Zuordnung ist in der Oberfläche transparent benannt, da der gemeinsame AC-Bus keine physische Quellenmarkierung liefert.
- Bilanzidentitäten: `PV = Direkt + Ladung + PV-Export`; `Haus = PV direkt + Akku zum Haus + Netzbezug`; `Export = PV-Export + Akku-Export`; `Entladung = Akku zum Haus + Akku-Export`.
- `round_trip_pct` bleibt als kompatibler Alias; die Oberfläche bezeichnet den Wert korrekt als „Entlade-/Ladeverhältnis".
- `/api/energy/balance` gruppiert nun erst nach zeitgewichteter Einzelmessungs-Integration und zeigt „PV lokal genutzt" statt der früher missverständlichen Eigenverbrauchszuordnung.
- Verfügbarkeitsmetadaten `measurement_available`, `sample_count`, `measured_duration_s`; fehlende Messungen erscheinen als „–"/„Gestern: –". Bei `/today`-Fehlern werden keine veralteten Tageswerte weiter angezeigt.
- Recharts-Container erhalten stabile `initialDimension`-Werte; dadurch keine `width(-1)/height(-1)`-Initialwarnungen mehr.

### Verifikation
- Testing-Agent iteration_37 deckte historische Quellenzuordnung und fehlende Messverfügbarkeit auf; beide anschließend korrigiert.
- Final: **31/31 Backend-Bilanztests** bestanden, einschließlich reiner PV-/Akku-/Netzfälle, proportionalem Parallelbetrieb, Lücken und Offset 0/1.
- Reale API-Residuen aller fünf Bilanzgleichungen unter 0,002 kWh; neun sichtbare Kenn-/Detailwerte stimmen gerundet exakt mit `/api/today` überein.
- Browser: 20/20 Gestern-Werte bei fehlendem Vortag „Gestern: –", API-Ausfall ohne stale Wert, keine Recharts-Dimensionswarnung, 1920×800/390×844 ohne Overflow.
- Production Build erfolgreich. Hardwarewerte bleiben im Demo-Modus simuliert.

## Neuer Umsetzungsabschnitt – Stabile und korrekte Geräte-Tageserträge (02.11.2026)

### Auftrag
- Prüfen, warum Ertragswerte auf den Geräte-/GlassCards ständig wechseln, und sicherstellen, dass korrekte kumulierte Tageswerte ermittelt und dargestellt werden.

### Ursache
- Die bisherigen Demo-Felder `Ahoy channels[].yield_day`, `Victron mppts[].yield_today` und `Trucki day_energy_kwh` wurden unmittelbar aus der aktuellen Sonnenintensität und teilweise aus Zufallswerten gebildet.
- Dadurch konnten vermeintliche Tageszähler bei jedem 3-s-Poll schwanken und nach dem Sonnenhöchststand sogar wieder sinken.
- `Trucki total_energy_kwh` war an den schwankenden SoC gekoppelt und damit ebenfalls nicht monoton.

### Umsetzung
- Ahoy und Victron verwenden nun ein deterministisches 5-Minuten-Zeitintegral der Sonnenintensität seit Sonnenaufgang. Die Werte steigen tagsüber ausschließlich an, bleiben nach Sonnenuntergang konstant und setzen am UTC-Tageswechsel zurück.
- Trucki `day_energy_kwh` integriert den simulierten SUN-2000-Ausgang in 10-Minuten-Schritten; `total_energy_kwh` basiert auf einem monotonen Langzeitmodell statt auf SoC.
- Alle Mock-Integrale verwenden jetzt denselben `now_dt` und die tatsächlich konfigurierte Anlagenposition `lat/lon` aus `collect_live`.
- NOAA-Tagesgrenze in `sun.event_times` korrigiert: Ein fester UTC-Mittagsanker verhindert den früheren Sprung auf den Folgetag etwa 69 Sekunden vor Mitternacht.
- Der echte Trucki-HTTP-Adapter reicht `target`, Min/Max, AC-Sollwert, Tages-/Gesamtenergie und Temperatur vollständig durch.
- Bei Ausfall echter Geräte und deaktiviertem Demo-Modus werden keine erfundenen Mock-Erträge mehr geliefert; das Gerät meldet ehrlich `online: false`/`unreachable`.
- UI-Einheiten präzisiert: Ahoy-Spalte `YDay kWh`, Trucki-Gesamtwert mit `kWh`; eindeutige Testids für Ahoy-, Victron- und Trucki-Ertragswerte.
- FlowSummary und DayBalance bleiben unverändert auf den messwertintegrierten `/api/today`-Werten; Geräte-YDay-Zähler sind separate kumulative Quellen.

### Verifikation
- Testing-Agent iteration_38 fand Tagesgrenzen-, Standort- und HTTP-Durchreichungsfehler; alle drei anschließend behoben.
- Final **40/40 Backend-Datenchecks bestanden**: Morgen/Mittag/Abend/Nacht monoton, gleicher Timestamp deterministisch, 23:58:50–23:59:59 konstant, Reset um 00:00, Standortreaktion und echte Collector-Felder korrekt.
- Nicht-Demo-Geräteausfall liefert keine synthetischen Ertragswerte mehr.
- Browserpoll über 4,2 s: alle sechs sichtbaren Ahoy-/Victron-/Trucki-Ertragswerte gleichbleibend oder steigend; Einheiten korrekt.
- Desktop 1920×800 und Mobil 390×844 ohne Overflow; Production Build erfolgreich. Hardwarewerte bleiben im expliziten Demo-Modus simuliert.

## Neuer Planungsabschnitt – Zukunftsaufgaben & verbindliche Arbeitsweise (05.11.2026)

### Neue Zukunftsaufgaben
- **P1 – InfluxDB & Grafana:** Datenmodell, Measurements, Felder, Einheiten, Retention und Provisionierung neu abstimmen; vorhandene Dashboard-Vorlagen gegen reale Daten prüfen und vollständig funktionsfertig für Grafana bereitstellen.
- **P2 – Hersteller-Handbücher:** Offizielle Handbücher für Hoymiles/AhoyDTU, Victron SmartSolar/Venus OS, Shelly Pro 3EM und Trucki2Shelly/SUN passend zu den jeweiligen Gerätebereichen hinzufügen.
- **Fortlaufend – Potenzielle Verbesserungen:** Bestätigte Verbesserungsvorschläge priorisieren, einzeln planen und systematisch abarbeiten.

### Verbindliches Preview-Prinzip
1. Neue Funktionen und Optimierungen werden nach bestätigtem Plan zunächst in einer getrennten Vorschau umgesetzt.
2. Die bestehende Hauptansicht bleibt bis zur ausdrücklichen Nutzerabnahme unverändert.
3. Die Vorschau wird technisch und visuell auf Desktop/Mobil geprüft und dem Nutzer zur Freigabe vorgelegt.
4. Erst nach Freigabe wird sie gezielt übernommen; alte Vorschaupfade werden anschließend weitergeleitet oder entfernt.
5. Bugfixes an einer bereits freigegebenen Ansicht werden direkt dort umgesetzt, wenn der Nutzer sie ausdrücklich anfordert; neue angrenzende Funktionen bleiben Preview-pflichtig.

### Dokumentationspflicht nach Übernahme
- Betroffene sichtbare Texte und Datenbeschreibungen aktualisieren.
- Anleitung, technische Details, Roadmap und Projektbericht auf den ausgelieferten Stand bringen.
- Veraltete Aussagen korrigieren, ohne frühere Planungsabschnitte zu löschen.
- Jede neue Planung als eigenen datierten Abschnitt anhängen; Planungsdateien nicht vollständig überschreiben.

### Sichtbare Umsetzung dieser Vereinbarung
- In-App-Roadmap um `manufacturer-manuals`, `influx-grafana-alignment` und `potential-improvements` ergänzt und persistent gespeichert.
- Anleitung enthält den neuen Abschnitt „Arbeitsweise & Preview-Prinzip".
- Projektbericht listet „Preview vor Übernahme" und „Dokumentation abschließend pflegen" als verbindliche Arbeitsschritte.
- README beschreibt Preview-Prozess, Zukunftsaufgaben und den realistischen aktuellen Status der InfluxDB-/Grafana-Grundlage.

## Neuer Umsetzungsabschnitt – SmartShunt IP65 300A · Phase-1-Vorschau (05.11.2026)

### Auftrag und feste Grenzen
- Victron SmartShunt IP65 300A lokal und ausschließlich lesend über Venus OS/MQTT anbinden.
- Phase 1 verwendet fest die verifizierte VRM-Instanz **290** und Topic-Basis `N/<Portal-ID>/battery/290/#`.
- Keine VRM-Cloud, keine SmartShunt-Schreibbefehle, keine akustischen Alarme und keine Änderung der Trucki/SUN-Steuerung.
- Die freigegebenen Hauptseiten und die Hauptnavigation bleiben unverändert. Die gesamte neue Oberfläche liegt isoliert unter `/smartshunt-preview`.

### Backend und Datenqualität
- Neues Modul `backend/smartshunt.py` normalisiert Produktidentität, Livewerte, optionale Sensoren, Gerätealarme und native SmartShunt-Historienzähler.
- `mqtt_client.py` speichert `battery/290` getrennt von den Victron-MPPT-Instanzen. Nur numerisch gültige Telemetrie aktualisiert den Messzeitstempel; Null-/Fehlwerte und Identitäts-/History-Nachrichten können alte Messwerte nicht wieder als aktuell markieren.
- Pro Messfeld werden Zeitstempel geführt. Nicht verfügbare, getrennte oder falsch identifizierte Geräte maskieren Live- und Zusatzsensorwerte, während native Gerätezähler getrennt erhalten bleiben.
- Vollständige Verifikation verlangt Produktname SmartShunt, Instanz 290, USB/VE.Direct-Verbindung und `Connected=1`.
- Statusgrenzen: `current` bis einschließlich 90 s, `stale` über 90 bis einschließlich 180 s, `unavailable` über 180 s sowie bei `Connected=0`, falscher Identität oder fehlender gültiger Telemetrie.
- Vorzeichen: positive Leistung/Strom = Laden, negative Leistung/Strom = Entladen. Keine stille Vermischung mit Trucki/SUN.
- Der 15-s-Poller speichert SmartShunt-Livepunkte separat in `smartshunt_snapshots`, den letzten normalisierten Stand in `smartshunt_latest` und visuelle Zustands-/Gerätealarme in `smartshunt_alarm_events`.
- Demo- und Live-Verläufe/Ereignisse sind getrennt. Neue Snapshot-/Event-Dokumente erhalten ein TTL-Ablaufdatum entsprechend der bestehenden Retention-Konfiguration; MongoDB-`_id` wird nie an die API ausgegeben.

### API und Vorschauoberfläche
- `GET /api/smartshunt/preview`: aktueller Zustand, feste Topic-Basis, Identität, Diagnosechecks, Rohfelder, optionale Sensoren, native Gerätezähler und Alarmereignisse.
- `GET /api/smartshunt/history?range=1h|3h|6h|12h|24h`: separater SmartShunt-Messverlauf für Spannung, Strom, Leistung und SoC.
- `/smartshunt-preview` besitzt vier stabile Ansichten: **Übersicht**, **Gerät**, **Diagnose** und **Verlauf**.
- Übersicht zeigt Spannung, Strom, Leistung, SoC, Restlaufzeit, verbrauchte Ah, Richtung, Datenalter und die sichtbare Quellen-Trennung SmartShunt ↔ Trucki/SUN.
- Gerät zeigt verifizierte Identität, nur tatsächlich vorhandene Zusatzsensoren und direkt übernommene Gerätezähler.
- Diagnose zeigt lokale Topic-/Brokerinformationen, Identitäts- und Freshness-Prüfungen, empfangene Rohfelder sowie ausschließlich visuelle Alarmereignisse.
- Verlauf zeigt Leistung/Strom und Spannung/SoC in zwei getrennten Diagrammen mit fünf Zeitbereichen, Aktualisierung und belastbarem Fehlerzustand.

### Verifikation und aktueller Freigabestatus
- Testing-Agent iteration_39 deckte vier reale Randfälle auf: Identity-only-Freshness, Nullwert-Reaktivierung, Offline-Zusatzsensoren und `Connected=0` trotz Verifiziert-Badge. Alle vier wurden korrigiert.
- Retest Backend: **36/36** SmartShunt-, MQTT- und Config-Prüfungen bestanden.
- Retest Frontend: **67/67** Browserprüfungen bestanden, einschließlich vier Tabs, fünf Zeitbereiche, Auto-/Manuell-Refresh, Fehlerwiederherstellung, Offline-/Stale-Simulation, nativen Zählern, unveränderter Trucki-Demo-Steuerung und Hauptseiten-Regression.
- Finale Gesamtregression: **203/203 Backendtests bestanden**. Veraltete Tests wurden auf die bereits freigegebene zeitgewichtete Flussintegration und das korrekte rollende 1-h-Verlaufsfenster ausgerichtet; Produktberechnungen der Hauptseiten wurden dabei nicht verändert.
- Desktop 1920×800 und Mobil 390×844 ohne horizontalen Seitenüberstand, doppelte Test-IDs oder abgeschnittene Bedienelemente. Production Build erfolgreich.
- **Wichtig:** Die physische Venus-OS-/SmartShunt-Hardware war in der Preview-Umgebung nicht erreichbar. Telemetrie und Verlauf sind dort eindeutig **DEMO/MOCKED**; die FastAPI-/MongoDB-/Frontend-Flüsse sind real.
- Phase 1 bleibt bis zur ausdrücklichen Nutzerabnahme eine Vorschau. Phase 2 darf erst danach SmartShunt-Werte in Dashboard, Energiefluss, Geräte, Diagnose, Verlauf, InfluxDB oder Grafana übernehmen.

### Nächste Phasen
- **P0 Nutzerprüfung:** Vorschau mit echter lokaler Venus-OS-Anlage gegen Produktname, `Connected`, USB/VE.Direct und `battery/290` validieren.
- **P1 nach Freigabe:** SmartShunt als maßgebliche Batteriequelle in Hauptansichten übernehmen; Trucki/SUN weiterhin ausschließlich als AC-Regelquelle behandeln; InfluxDB-/Grafana-Felder ergänzen.
- **P2:** Mehrinstanz-Erkennung, Langzeitauswertung, Diagnose-/Berichtsverknüpfung und offizielles SmartShunt-Handbuch.

## Neuer Umsetzungsabschnitt – Lokaler SmartShunt-Hardwareprüflauf (05.11.2026)

### Anlass und gewählter Prüfweg
- Der konfigurierte MQTT-Broker liegt in einem privaten LAN und war aus der Cloud-Preview per TCP/1883 nicht erreichbar. Die reale Hardware konnte deshalb dort nicht seriös abgenommen werden.
- Der Nutzer wählte ausdrücklich den Prüfweg **„Lokalen Prüfknopf einbauen“**.
- Im Diagnose-Tab der isolierten SmartShunt-Vorschau steht nun „Echte Daten prüfen“. Der Lauf wird vom Backend ausgeführt, auf dem die lokale App tatsächlich läuft, und benötigt keine Browser-Direktverbindung zum Broker.

### Sicherheits- und Abnahmekriterien
- `POST /api/smartshunt/probe` öffnet eine kurzlebige MQTT-Verbindung mit der bereits gespeicherten lokalen Brokerkonfiguration.
- Abonniert wird ausschließlich `N/<Portal-ID>/battery/290/#`. Als einziger Publish ist der lesende Venus-OS-Request `R/<Portal-ID>/keepalive` zulässig. `W/`-Topics und Geräte-/Regelbefehle werden nie gesendet.
- Der Prüfbericht gilt nur als bestanden, wenn Broker und MQTT verbunden sind und echte gültige Rohfelder für Produktname, Instanz 290, USB/VE.Direct, `Connected=1`, Spannung, Strom, Leistung und SoC sowie mindestens ein nativer Gerätezähler empfangen wurden.
- Eine aus Spannung × Strom abgeleitete Ersatzleistung reicht für die Abnahme ausdrücklich nicht; `Dc/0/Power` muss gültig vom Gerät empfangen werden.
- Fehlende Konfiguration, paralleler Prüflauf, TCP-Timeout, MQTT-/Anmeldefehler und unvollständige Telemetrie liefern ein strukturiertes Nicht-bestanden-Protokoll mit sichtbarer Ursache und bestätigtem Schreibschutz statt HTTP 500.
- Brokerhost, Benutzername und Passwort werden weder im Ergebnis noch in sichtbaren Fehlermeldungen ausgegeben.

### Oberfläche und Verifikation
- Das lokale Protokoll zeigt Prüfzeit, Laufzeit, Nachrichten-/Feldanzahl, Gesamturteil und jeden Einzelcheck. Bei Erfolg erscheint **ABNAHMEBEREIT**, nicht automatisch „abgenommen“; die ausdrückliche Nutzerfreigabe bleibt erforderlich.
- Testing-Agent iteration_40 fand drei Fehler: errechnete Ersatzleistung konnte fälschlich bestehen, MQTT-Connect-Ausnahmen erzeugten HTTP 500 und frühe Fehler hatten keine sichtbaren Checks. Alle drei wurden korrigiert.
- Retest: **58/58** gezielte Probe-, SmartShunt-, MQTT- und API-Prüfungen bestanden; Production Build erfolgreich.
- Reale Cloud-Ausführung liefert erwartungsgemäß ein sichtbares `MQTT-Broker nicht erreichbar (TimeoutError)` und bestätigt gleichzeitig „Keine W/-Steuerbefehle“.
- Desktop 1920×800 und Mobil 390×844 ohne horizontalen Seitenüberstand. Hauptseiten und Trucki/SUN bleiben unverändert.
- **Offen:** Für die physische Abnahme muss der Prüfknopf in der lokal installierten App im gleichen erreichbaren Netz wie Mosquitto/Venus OS ausgeführt werden. Erst ein vollständiges **ABNAHMEBEREIT**-Protokoll kann anschließend ausdrücklich freigegeben werden.

## Neuer Abnahmeabschnitt – SmartShunt Phase 1 hardwareseitig freigegeben (05.11.2026)

### Abnahmenachweis
- Nachweis: Nutzerscreenshot `Screenshot 2026-11-05 211652.png` aus der lokal installierten SmartShunt-Vorschau.
- Gesamturteil des lokalen Prüflaufs: **Hardwareprüfung bestanden** und **ABNAHMEBEREIT**.
- MQTT-Broker per TCP erreichbar und MQTT-Verbindung hergestellt.
- Exakte Topic-Basis `N/b827eb79321c/battery/290/` wurde empfangen.
- Prüflauf: **56 Nachrichten / 54 Felder**; fortlaufender MQTT-Empfang zeigte anschließend **67 Felder** und Datenalter **0 s**. Die unterschiedlichen Feldzahlen stammen aus Prüfmoment versus fortlaufendem Cache und sind kein Widerspruch.
- Produktname **SmartShunt IP65 300A**, VRM-Instanz **290**, Verbindung **USB / VE.Direct** und `Connected=1` bestätigt.
- Pflichtmesswerte Spannung, Strom, echte Geräteleistung und SoC vollständig; sichtbarer Rohwert `Dc/0/Voltage = 52,25 V`.
- **13 native Gerätezähler** direkt übernommen.
- Schreibschutz bestätigt: nur `N/` gelesen und `R/keepalive` angefordert; keine `W/`-Steuerbefehle.
- Die sichtbare `History/MinimumStarterVoltage` ist kein Abnahmehindernis, weil `Settings/HasStarterVoltage=0` gemeldet wird und Starterspannung gemäß Phase-1-Regel nicht als verfügbarer Zusatzsensor verwendet wird.

### Ausdrückliche Entscheidung
- **SmartShunt Phase 1 ist technisch, funktional und hardwareseitig abgenommen.**
- P0 „lokale Live-Prüfung“ ist abgeschlossen.
- Die bisher freigegebenen Hauptseiten und Trucki/SUN-Regelung bleiben weiterhin unverändert.
- Phase 2 darf nun separat geplant werden: SmartShunt als maßgebliche Batteriequelle in Dashboard, Energiefluss, Geräte, Diagnose und Verlauf übernehmen sowie InfluxDB/Grafana ergänzen. Die Umsetzung beginnt nicht automatisch mit dieser Abnahme.

## Neuer Planungsabschnitt – SmartShunt Phase 2 · Hauptintegration mit erneutem Preview-Gate (05.11.2026)

### Status und Nutzerentscheidungen
- **Nur geplant, noch nicht umgesetzt.** Dieser Abschnitt wartet auf ausdrückliche Planfreigabe.
- Ziel: SmartShunt wird maßgebliche Quelle für Batterie-Spannung, -Strom, -Leistung, SoC, Restlaufzeit, optionale Sensoren, Gerätealarme und native Historienzähler.
- Trucki/SUN bleibt alleinige Quelle für AC-Ausgang, Soll-/Ist-Leistung, Limits, ZEPC/Nulleinspeisung und Steuerung.
- Protokollexport wird als späteres Arbeitspaket innerhalb von Phase 2 umgesetzt: **PDF und JSON**, direkt aus dem bestandenen Prüfergebnis, **ohne MongoDB-Archiv**.
- Das globale Preview-Prinzip gilt erneut: Die freigegebenen Hauptseiten bleiben während Entwicklung und Prüfung unverändert. Erst eine zweite ausdrückliche Abnahme schaltet die kanonischen Seiten um.

### Verbindliches Quellen- und Einheitenmodell
- Neue eindeutige Felder vermeiden die bisherige Mehrdeutigkeit von `battery_power`:
  - `battery_dc_power_w`, `battery_voltage_v`, `battery_current_a`, `battery_soc_pct`, `battery_time_to_go_s`: SmartShunt, DC-seitig.
  - `battery_data_status`, `battery_data_age_s`, `battery_source="smartshunt"`: Herkunft und Qualität.
  - `inverter_ac_power_w`, `inverter_ac_setpoint_w`, `inverter_ac_limit_w`: Trucki/SUN, AC-seitig.
- Vorzeichen SmartShunt: positiv = Laden, negativ = Entladen. Trucki/SUN-AC-Ausgang bleibt separat und wird nicht als SmartShunt-Batterieleistung ausgegeben.
- Hausleistung bleibt eine AC-Bilanz: Hoymiles-AC + Trucki/SUN-AC-Ausgang + Shelly-Netzleistung. SmartShunt-DC-Leistung darf die Hausleistung nicht direkt verändern.
- MPPT-DC-Erzeugung, SmartShunt-DC-Speicherumsatz und Trucki/SUN-AC-Ausgang werden nicht stillschweigend zu einer scheinbar verlustfreien Gleichung vermischt.
- Alte API-Felder bleiben bis zur finalen Umschaltung kompatibel. Neue Preview-Komponenten verwenden ausschließlich die eindeutigen Phase-2-Felder.

### Datenqualitäts- und Fallback-Regeln
- `current` (≤ 90 s): SmartShunt-Werte werden normal verwendet und gespeichert.
- `stale` (> 90 bis 180 s): letzte Werte sichtbar mit Datenalter/Amberstatus; keine erneute Energieintegration desselben alten Messpunkts.
- `unavailable` (> 180 s, `Connected=0`, falsche Identität oder kein gültiger Pflichtwert): Batterie-V/A/W/SoC werden als `–` angezeigt.
- Es gibt **keinen stillen Rückfall** auf Trucki-Spannung, Trucki-SoC oder daraus errechneten Batteriestrom.
- Trucki/SUN-Steuerung und AC-Telemetrie bleiben auch bei ausgefallenem SmartShunt vollständig bedien- und sichtbar.
- Demo- und Live-Daten bleiben in MongoDB, InfluxDB und APIs klar getrennt.

### Arbeitspaket 2A – Backend-Shadow-Datenmodell
- `collect_live()` liefert zusätzlich zur bestehenden Summary ein eindeutiges Batterie-/Inverter-Modell; die produktive Summary bleibt bis zur Abnahme unverändert.
- Haupt-Snapshots erhalten additive SmartShunt-Felder und getrennte Trucki/SUN-AC-Felder. Vorhandene historische Snapshots werden nicht rückwirkend umgedeutet.
- Poller speichert nur neue `current`-SmartShunt-Messpunkte; Stale-Werte werden nicht mehrfach integriert.
- History-/Today-Endpunkte erhalten einen expliziten Preview-Modus beziehungsweise additive Phase-2-Felder; bestehende Aufrufer behalten ihre aktuelle Semantik.
- Pydantic-Antwortmodelle verhindern ObjectId- und Schema-Leaks.

### Arbeitspaket 2B – Phase-2-Vorschau der fünf Zielbereiche
- Eigener, nicht in der Hauptnavigation verlinkter Preview-Arbeitsbereich unter `/smartshunt-phase2` mit Ansichten **Dashboard**, **Energiefluss**, **Geräte**, **Diagnose** und **Verlauf**.
- Gemeinsame Komponenten werden über einen klaren Quellenmodus wiederverwendet; keine kopierten, später auseinanderlaufenden Hauptseiten.
- **Dashboard:** Batterie-KPI, verfügbare kWh, Details und Warnzustände stammen vom SmartShunt. Texte „SoC-Schätzung“ und Trucki als Batteriequelle entfallen in der Vorschau.
- **Energiefluss:** Batterie-Knoten zeigt SmartShunt DC-Leistung/SoC/Spannung. SUN-2000-Knoten zeigt separat Trucki AC-Ausgang, Sollwert, Limit und ZEPC. Inspector benennt jede Quelle und Einheit.
- **Geräte:** eigener SmartShunt-Geräteblock mit verifizierter Identität, Instanz 290, Status, V/A/W/SoC, Zusatzsensoren und nativen Gerätezählern; Trucki-Block wird klar als AC-Regelgateway bezeichnet und bleibt steuerungsseitig unverändert.
- **Diagnose:** SmartShunt-Identität, Datenalter, aktive Gerätealarme, Rohfelder und lokaler Hardwareprüflauf werden in die reguläre Diagnoseansicht übernommen; weiterhin nur visuelle Hinweise, kein Alarmton.
- **Verlauf:** SmartShunt-Leistung/Strom sowie Spannung/SoC werden mit Datenlücken und Statusgrenzen gezeigt. Trucki-AC-Ausgang bleibt als getrennte Vergleichskurve verfügbar und wird nicht als Batterie-DC-Kurve bezeichnet.

### Arbeitspaket 2C – Tagesbilanz und Historiensemantik
- Neue historische Felder unterscheiden mindestens:
  - SmartShunt DC-Ladung/-Entladung in kWh,
  - Trucki/SUN AC-Ausgang in kWh,
  - MPPT-DC-Erzeugung in kWh,
  - Haus-/Netzwerte auf AC-Seite.
- Tagesbilanz benennt AC- und DC-Werte sichtbar. Sie behauptet keine verlustfreie Gleichheit zwischen SmartShunt-Entladung und SUN-2000-AC-Ausgang.
- Bestehende PV-, Haus-, Netz-, Autarkie- und Eigenverbrauchswerte bleiben erhalten, soweit ihre AC-/PV-Quellen unverändert sind.
- Frühere Zeiträume ohne SmartShunt-Felder erscheinen als „nicht verfügbar“ und nicht als echte Nullwerte.
- Eine spätere DC→AC-Wirkungsgradkennzahl darf nur bei zeitlich überlappenden, aktuellen SmartShunt- und Trucki-Messungen berechnet und muss ausdrücklich als Vergleich gekennzeichnet werden.

### Arbeitspaket 2D – Alarme, InfluxDB und Grafana
- Batterie-Unter-/Überspannung und SoC-Schwellen wechseln von Trucki-Schätzung auf SmartShunt; Trucki behält nur eigene Erreichbarkeits-/AC-/Regelungsdiagnosen.
- Native SmartShunt-Alarmflags werden mit Quelle, Schweregrad und Datenstatus in die bestehende visuelle Alarmhistorie übernommen.
- Neues InfluxDB-Measurement `smartshunt` mit Instanz-, Modus- und Statuskennzeichnung; V/A/W/SoC/Restlaufzeit und nur tatsächlich verfügbare Zusatzsensoren/Gerätezähler werden geschrieben.
- Trucki-Measurement bleibt AC-/Regelungsquelle. Alte Felder werden erst entfernt, wenn alle Grafana-Abfragen migriert und geprüft sind.
- Grafana erhält getrennte SmartShunt-DC- und Trucki/SUN-AC-Panels; die vollständige allgemeine Grafana-Neuabstimmung bleibt ein eigener Roadmap-Punkt.

### Arbeitspaket 2E – PDF-/JSON-Hardwareprotokoll, später in Phase 2
- Erscheint nur nach bestandenem lokalen Prüfbericht und exportiert exakt den aktuell im Browser vorliegenden Nachweis.
- JSON: datierter Download mit Probe-ID, Topic-Basis, Identität, Checks, Feld-/Nachrichtenanzahl, Pflichtwerten, nativen Zählern und Schreibschutzstatus.
- PDF: druckoptimierte Protokollansicht über das bestehende Print/PDF-Prinzip; kein externer PDF-Dienst und keine neue Cloud-Abhängigkeit.
- Kein zusätzliches Archiv, keine automatische MongoDB-Speicherung und keine nachträgliche Liste vergangener Nachweise.

### Test- und Abnahmeplan
- Backendtests für Quellenpriorität, Vorzeichen, Statusgrenzen, fehlende Werte, keine Trucki-Fallbacks und unveränderte AC-Hausbilanz.
- Historientests für Null-/Stale-Ausschluss, Demo-/Live-Trennung, alte Snapshots ohne SmartShunt und getrennte DC-/AC-kWh.
- Alarm-/Influx-Vertragstests für SmartShunt-Felder, optionale Werte und unveränderte Trucki-Steuerung.
- Frontendtests aller fünf Preview-Ansichten bei 1920×800 und 390×844, einschließlich Offline/Stale/falscher Identität und langer Rohwerte.
- Regression der kanonischen Hauptseiten während der Preview-Phase: Werte, Navigation und Trucki/SUN-Steuerung bleiben unverändert.
- Zweiter lokaler Hardwaretest gegen `N/b827eb79321c/battery/290/#` nach Fertigstellung.
- Erst nach Screenshot/Prüfprotokoll und ausdrücklicher Phase-2-Abnahme werden die kanonischen Routen auf das neue Quellenmodell umgeschaltet; Dokumentation, Roadmap und Beschreibungen werden danach abschließend aktualisiert.

## Neuer Umsetzungsabschnitt – SmartShunt Phase-2-Kernvorschau (05.11.2026)

### Umgesetzter Stand
- Neuer isolierter Arbeitsbereich `/smartshunt-phase2` mit fünf Ansichten: Dashboard, Energiefluss, Geräte, Diagnose und Verlauf. Keine Verlinkung in der kanonischen Hauptnavigation.
- Additives Backend-Shadow-Modell in `backend/phase2.py`: SmartShunt liefert ausschließlich Batterie-DC V/A/W/SoC/Restlaufzeit; Trucki/SUN liefert ausschließlich AC-Ausgang, Sollwerte, Grenzen und ZEPC.
- Die bestehende AC-Hausbilanz bleibt unverändert. SmartShunt-DC wird nicht direkt in die Hausleistung eingerechnet.
- Kein stiller Trucki-Fallback bei stale/unavailable SmartShunt; fehlende Batterieinformationen erscheinen als `–`.
- Haupt-Snapshots führen getrennte SmartShunt-Quellzeit, DC-Werte und Trucki-AC-Werte. Identische SmartShunt-Quellmessungen werden nicht erneut als Energie integriert.
- Separate Phase-2-APIs: `/api/smartshunt-phase2/live`, `/history` und `/today`, jeweils mit Pydantic-Antwortmodellen.
- Verlauf und Tagesbilanz trennen SmartShunt-DC-Ladung/-Entladung, SUN-AC-Ausgang, PV AC, MPPT DC, Haus AC und Netz. Lücken über 600 s sowie fehlende Messdomänen werden nicht zu Nullwerten umgedeutet.
- SmartShunt-Schwellenalarme verwenden die bestehende verschachtelte `alarms`-Konfiguration; native Gerätealarme bleiben erhalten. Hauptalarmfluss bleibt bis zur Abnahme unverändert.
- Influx-Builder erzeugt ein separates `smartshunt`-Measurement mit Instanz/Status, V/A/W/SoC, optionalen Sensoren und nativen Gerätezählern. Trucki bleibt eigenes AC-/Regelungs-Measurement.

### Oberflächenstatus
- Dashboard zeigt SmartShunt DC, Trucki/SUN AC, PV und Haus mit festen Quellenkennzeichnungen.
- Energiefluss verwendet den bestehenden SCADA-Baustein im opt-in Phase-2-Modus; kanonische Sun-2000-/Akku-Texte bleiben im Standardmodus unverändert.
- Geräteansicht zeigt vollständige SmartShunt-Identität/Zähler plus separaten Trucki-AC-Regelgateway-Block.
- Diagnose enthält Quellen-Audit, SmartShunt-Alarme, Rohfelder und den lokalen Read-only-Hardwareprüflauf.
- Verlauf zeigt SmartShunt DC × SUN AC sowie Spannung × SoC, fünf Bereiche und acht getrennte Tageswerte. Fehler löschen/markieren Altwerte, statt sie unbemerkt weiter anzuzeigen.

### Nacharbeit aus Testing-Agent iteration_41
- Behoben: falscher Alarm-Konfigurationspfad, Nullwertintegration, Tagesintegration nach Chart-Ausdünnung und Mehrfachintegration identischer Quellmessungen.
- Behoben: unavailable-Inspector zeigte 0 W, Zeitlücken wurden durchverbunden, fehlende Tagesmessungen erschienen als 0 kWh und API-Fehler ließen Altwerte unmarkiert stehen.
- Behoben: Phase-1-Diagnoseausfall blockiert nicht mehr alle Phase-2-Ansichten; verspätete Bereichsantworten können aktuelle History-Auswahl nicht überschreiben.
- Kanonische EnergyFlow-Beschriftungen wurden für den Nicht-Phase-2-Modus wieder exakt auf den freigegebenen Stand begrenzt.

### Verifikation und Freigabestatus
- Retained Phase-2-/SmartShunt-/Influx-/DayBalance-Tests: **60/60 bestanden**.
- Vollständige Backend-Regression: **249/249 bestanden**; Frontend Production Build erfolgreich.
- Desktop 1920×800 und Mobil 390×844 ohne horizontalen Overflow; fünf Preview-Ansichten, Unterrouten und Auto-Refresh geprüft.
- Cloud-Preview-Telemetrie/-Historie ist weiterhin **DEMO/MOCKED**. Die lokale Phase-1-Hardwareabnahme bleibt der reale Gerätenachweis; ein erneuter lokaler Test folgt vor kanonischer Umschaltung.
- **Noch offen:** zweite Nutzerabnahme der Phase-2-Vorschau, danach Umschaltung der kanonischen Seiten. PDF-/JSON-Direktexport ohne Archiv bleibt das spätere Arbeitspaket 2E.

## Neuer Abnahmeabschnitt – Phase 2 lokal nachgewiesen und kanonisch übernommen (06.11.2026)
- Lokaler Phase-2-Nachweis bestanden: SmartShunt Instanz 290 `current`, Hardwareprüfung **ABNAHMEBEREIT**, keine `W/`-Befehle, 80 Prüfnachrichten und 67 empfangene Felder; Trucki/SUN war laut Nutzer absichtlich offline und wurde korrekt als getrennte AC-Quelle behandelt.
- Lokaler Influx-Nachweis bestanden: Measurement `smartshunt`, Tags `instance=290`, `mode=live`, `status=current`; Pflichtfelder Strom −3,9 A, Leistung −203,2 W, SoC 93,6 % und Spannung 52,09 V sichtbar.
- Kanonische `/api/live`-Summary, Dashboard, Energiefluss, Geräte, Diagnose, Verlauf und Batteriealarme verwenden SmartShunt DC. Trucki/SUN bleibt AC-Ausgangs-/Regelquelle; Hausleistung nutzt `ac_display_w` und nicht SmartShunt-DC.
- Historische alte Snapshots ohne Phase-2-Quelle erscheinen für Batterie als nicht verfügbar. SmartShunt-Quellzeitachse, Poll-Duplikate, Stale-/Ausfallbarrieren und AC/DC-Tagesdomänen bleiben getrennt.
- Geräte- und Diagnosefehler besitzen sichtbare Lade-/Fehler-/Retry-Zustände. Phase-1-Diagnoseausfall blockiert den lokalen Prüfknopf nicht.
- Mobile Hauptnavigation wurde auf ein width-adaptives 6er-Raster umgestellt; kein horizontaler Seitenüberstand bei 390×844.
- Testing-Agent iteration_48: **257/257 sichere Backendtests**, **87/87 Browserprüfungen** und Production Build bestanden. 22 produktionsähnlich mutierende Legacyfälle wurden bewusst nicht ausgeführt.
- **Phase 2 ist softwareseitig, lokal hardwareseitig und Influx-seitig abgenommen; die kanonische Umschaltung ist abgeschlossen.**
- Offen bleibt Arbeitspaket 2E: direkter PDF-/JSON-Export des bestandenen Hardwareprotokolls ohne Archiv.

## Neuer Validierungsabschnitt – kanonischer Offline-SUN-Vertrag (28.11.2026)
- Reale lokale Beobachtung per Nutzer-Screenshot: SmartShunt Instanz 290 blieb `current` und zeigte −94 W, 91,8 % SoC, 52,36 V und −1,88 A. Trucki2Shelly/SUN war absichtlich offline; AC-Ausgang, Sollwert, ZEPC und AC-Output erschienen als nicht verfügbar. Haus- und Netzbezug lagen konsistent bei 584 W.
- Der Screenshot bestätigte, dass SmartShunt weiterhin alleinige Batterie-DC-Quelle blieb und weder Trucki-Spannung noch Trucki-SoC als Batterie-Fallback erschienen.
- Die visuelle Nachprüfung fand dennoch einen Restfehler: Die SmartShunt→SUN-Verbindung wurde bei SmartShunt-Entladung animiert, obwohl der SUN-AC-Knoten offline war. Die Vertragsprüfung fand zusätzlich einen stillen AC-Ersatzwert aus `trucki.battery_power`, wenn `ac_display_w` fehlte.
- Korrigierter Quellenvertrag: `inverter_ac_power_w` stammt ausschließlich aus einem bei online Trucki vorhandenen `ac_display_w`. Offline, fehlende oder ungültige AC-Istwerte bleiben `None`/`–`; `battery_power`, SmartShunt-DC und `ACSETPOINT` sind keine AC-Istwert-Fallbacks.
- Energiefluss: Batterie→SUN und SUN→Haus sind nur aktiv, wenn ein aktueller autoritativer SUN-AC-Istwert größer als 20 W vorliegt. Eine unabhängige SmartShunt-Entladung hält den SmartShunt-Knoten aktiv, erzeugt aber keinen angenommenen SUN-Fluss.
- Offline-Rohwertschutz: Trucki-AC-Karte und SUN-Inspector verwerfen bei `online=false` auch noch vorhandene Rohwerte für Ausgang, Soll/Ist, Limit, ZEPC und AC-Output.
- Testing-Agent iteration_49 bestätigte vor der letzten UI-Nacharbeit **43/43 Backendtests** und den Production Build; 49/53 Browsergruppen bestanden und identifizierten die zwei Offline-Rohwertanzeigen.
- Abschließende Selbstverifikation nach der Nacharbeit: **43/43 Backendtests**, Production Build und **30/30 Flussmodi** über fünf AC-Zustände in Desktop 1920×800 und Mobil 390×844 bestanden; Karten, Inspector, Overflow und doppelte `data-testid` wurden zusätzlich geprüft.
- Der persistente Roadmap-Stand umfasst nun **37 Einträge**; `smartshunt-offline-contract` ist als erledigt vom 28.11.2026 dokumentiert.
- Die Cloud-/Browser-Gegenprüfung verwendet **MOCKED/DEMO**-Telemetrie. Der eingereichte Screenshot ist der reale lokale Vorher-Nachweis; ein erneuter lokaler Screenshot nach Übernahme des Fixes bleibt die letzte physische Sichtkontrolle.

## Korrektur – Trucki2Shelly-MQTT-Präfix `TRUCKI/` (28.11.2026)
- Befund: Code nutzte hart codiert `Trucki/` (Subscribe, Dispatch, OVR-Steuertopics); laut T2SG-Handbuch und Anlage (Gerätename `trucki`) sind die Topics immer großgeschrieben: `TRUCKI/#`. MQTT ist case-sensitive – an der echten Anlage wären keine Trucki-Werte empfangen und Steuerbefehle ins Leere gesendet worden.
- Umsetzung: Konstante `TRUCKI_TOPIC_PREFIX = "TRUCKI"` in `backend/mqtt_client.py`; Subscribe, `_dispatch_mqtt_message` und `_handle_trucki_topic` nutzen sie. `/api/control/trucki` (`backend/routes.py`) veröffentlicht alle OVR-Topics (`ACSETPOINTOVR`, `ZEPCOVR`, `REBOOTOVR`, `MAXPOWEROVR`, `MINPOWEROVR`, `TARGETOVR`) über dieselbe Konstante.
- Hilfetexte in Steuerung und Integrationen zeigen `TRUCKI/…`; README und `.github/solar-lokal-energy-invariants.md` halten die Schreibweise als Invariante fest.
- Tests: Dispatch auf `TRUCKI/VBAT`; neu: `Trucki/`/`trucki/` werden nicht geroutet, Subscribe nutzt `TRUCKI/#`, Steuerung enthält keine hart codierten Topics und publiziert alle sieben Aktionen auf `TRUCKI/…` (FakeClient, kein Broker). Gesamtlauf: **273 passed** (Live-API-Test `test_solar_dashboard.py` abgewählt).
- Unverändert: API-Vertrag, Energieberechnung, Offline-Vertrag, Legacy-HTTP-Fallback und Demo-Modus. Reale Anlagenprüfung (Empfang `TRUCKI/#`, OVR-Wirkung) bleibt lokale Sichtkontrolle.

## Neuer Umsetzungsabschnitt – Verlauf · Tageswahl und Influx/Grafana Phase 1 (29.11.2026)
- **Vorschau `/verlauf-tageswahl`** (im Layout, nicht im Menü; `/verlauf` unverändert): Live-Modus wie bisher oder Kalendertag 00:00–24:00 Europe/Berlin (DST 23/25 h). Monatskalender (Tage ohne Messwerte/Zukunft ausgegraut), Vortag/Folgetag/Heute, Vergleich Vortag/Vorwoche/frei mit gestrichelten Kurven, Tagesbilanz mit Δ kWh/% bzw. %-Pkt., Multilinie/4 Kanäle, URL-Parameter `?tag=&vergleich=`.
- **Druckansicht `/verlauf-druck`**: helle A4-Seite (2 Seiten: Diagramme, Bilanz), DEMO-DATEN-Banner bei Demo-Zeilen, Hinweis ohne `?tag`.
- **Backend**: `energy_balance.py` (aus `routes.py` ausgelagert + `extended_day_balance`: PV je Quelle, Wandlungsdifferenz nur Anzeige, Vollzyklen, spez. Ertrag 4,98 kWp; Eigenverbrauch % = null ohne PV), `verlauf.py`, `verlauf_routes.py` (`GET /api/verlauf/days`, `GET /api/verlauf/day?date=`). Snapshots enthalten zusätzlich PV je Quelle.
- **InfluxDB neu nach Bereich** (`influx_points.py`, `INFLUX_SCHEMA`): `pv_ac`, `pv_ac_module`, `pv_dc`, `battery_dc`, `battery_dc_counters`, `inverter_ac`, `grid`, `house`, `system`, `system_alarms`, `energy_day` (heute alle 5 min, Vortag `complete=1`). Demo-Modus schreibt nichts. Alte Measurements bleiben im Bucket, werden nicht mehr abgefragt.
- **Grafana**: `deploy/grafana/` gelöscht; `deploy/proxmox/grafana/generate_dashboards.py` erzeugt `solar-influxdb-dashboard.json` (Übersicht & Langzeit: Live, Tag, Woche, Monat, Jahr, Vorjahr, Rangliste) und `solar-devices-dashboard.json`. Alle 46 Flux-Abfragen gegen lokale InfluxDB 2.7.11 ausgeführt; Wochen Mo 00:00, Monate 1. 00:00 Ortszeit.
- Doku: README §4, PROJEKT.md, INFLUXDB-GRAFANA-SETUP.md, Docs-Seite, Integrationen-Hilfetext, Report-Einträge, Roadmap (`verlauf-tageswahl`, `influx-grafana-alignment` = wip).
- Tests: 306 Backend-Tests grün; Testagent iteration_50: Backend 21/21, Frontend 100 %. Offen (minor): `/verlauf/days` zählt je Tag einzeln, Minuszeichen-Darstellung uneinheitlich, Datumsköpfe zweizeilig, Druckseite auf Handy breiter als Bildschirm.
- Abnahme durch Nutzer offen; Test an echter Grafana/Anlage offen.

## Ergänzung – Spitzentag im Kalender (29.11.2026)
- `GET /api/verlauf/days` liefert je Tag zusätzlich `pv_kwh` (gleiche Berechnung wie die Tagesbilanz; abgeschlossene Tage im Speicher zwischengespeichert, ungültig bei geänderter Messpunktzahl) und `best_by_month` (`verlauf.best_days_by_month`: höchster PV-Ertrag > 0, bei Gleichstand der frühere Tag).
- Kalender (Tageswahl und Vergleich) markiert den ertragsstärksten Tag je Monat amberfarben mit Stern, zeigt „Spitzentag TT.MM. · X kWh PV“ unter dem Monatsnamen; Statuszeile ergänzt „★ ertragsstärkster Tag im Monat“ (heute: „bisher“).
- Geprüft: Unit-Test (9 passed in test_verlauf_day.py), curl (0,5 s erste Abfrage, 0,1 s danach), Screenshot. Kein Testagent-Lauf.

## Übernahme – Tageswahl fest in `/verlauf` (29.11.2026, vom Nutzer abgenommen)
- `pages/History.jsx` enthält jetzt Live-Zeitfenster + Kalendertag, Vergleich, Spitzentag, Tagesbilanz, Grafana-Hinweis und Druck-Link; Sonnen-Tagesverlauf auf Wunsch entfernt. Titel „Energie-Analyse · Zeitverlauf & Tageswahl“, kein „Vorschau“-Badge; Test-IDs vp-titlebar/vp-title/vp-live-badge/grafana-link/vp-view-*/vp-range-* beibehalten; gespeicherte Auswahl weiter über `vp-view`/`vp-range`.
- Live-Takt wie zuvor: Live-Werte & heute alle 5 s, Verlauf & gestern alle 60 s.
- `/verlauf-tageswahl` leitet samt `?tag`/`?vergleich` auf `/verlauf` weiter (`ToHistory` in App.js); `pages/VerlaufTageswahl.jsx` und `components/verlauf/TitleBar.jsx` gelöscht; Druck-Zurück-Link → `/verlauf`.
- Roadmap `verlauf-tageswahl` = done (DB + Defaults), APP_LAST_UPDATED 2026-11-29, Doku/README/PROJEKT angepasst; `tests/verlauf_preview_ui_regression.py`: sun-timeline jetzt „nicht vorhanden“.
- Testagent iteration_51: 68/69 eigene Prüfungen (1 Rundungsfehler im Test), keine Seitenfehler. Offen: zwei ältere Regressionsskripte prüfen bereits früher entfernte Elemente (vp-battery-chart, vp-bal-battery-row-ladung-kumuliert-value); BatteryHistory.jsx ungenutzt; Bilanz-Beschriftungen auf 390 px mehrzeilig.

## Aufräumen, Prüfskripte und Handy-Feinschliff (30.11.2026)
- **Prüfskripte**: neuer Sammel-Runner `tests/run_ui_regressions.py` (alle `async run(page)`-Skripte, Startseite je Skript, PASS/FAIL). Veraltete Erwartungen an den aktuellen, abgenommenen Stand angepasst: SUN-Knoten = Trucki/SUN AC + Auslastung, Batteriekarte = SmartShunt-SoC, Tagesbilanz-Batterie = SmartShunt DC + SUN AC, Batteriequelle „SmartShunt-SoC", YDay-Hilfetext, Legende „PV lokal genutzt", kein separater Batterie-Chart, kein Sonnen-Tagesverlauf; tageszeitunabhängig (nachts PV 0), Dashboard-Mocks setzen `phase2.summary`, robuste Response-Erfassung nach Reload, Startpfad-Fehler (`//smartshunt-phase2`) behoben. `phase2_edge_canonical_review.py` in `phase2_ui_acceptance.py` aufgegangen. Skripte schreiben keine Screenshots/JSON mehr.
- **Echte App-Fehler aus den Skripten behoben**: doppelte Test-IDs in der Alarm-Historie (`alarm-event-<art>-<id>`); Energiefluss zeigt bei offline SUN nie einen AC-Wert, auch wenn 0 geliefert wird.
- **Gelöscht (ungenutzt, alle Fundstellen geprüft)**: AlarmBadge, EnergyBalance, KpiStrip, RoadmapDialog, RoundTripCard, SunTimeline, verlauf/BatteryHistory; `weekday`, `SYSTEM_PV_PEAK_W`, ungenutzte Exporte intern gemacht; CSS `kpi-cell`, `neon-green`, `neon-red`, `neon-text-orange`; Dashboard-Trail `pv`; Backend-Live-Felder `civil_*`, `astro_*`, `golden_*` (nur vom Sonnen-Tagesverlauf genutzt); Texte (Dashboard-Intro, Animations-Hinweis, motion-Kommentar); Testartefakte in `test_reports/` (13 MB → 0,4 MB, `iteration_*.json` + `archive/` bleiben), `.screenshots/`, `frontend/README.md` (CRA-Vorlage), Wurzel-`yarn.lock`, `.ruff_cache`, ungenutzte `backend/.venv` (583 MB). Bewusst behalten: shadcn-Bausteine `components/ui/` + `hooks/use-toast.js` (Werkzeugkasten), `round_trip_pct` (API-Vertrag).
- **Handy**: Tagesbilanz-Tabelle mit schmaleren Zahlenspalten < 640 px und kurzen Datumsköpfen („Sa., 28.11.") – Beschriftungen einzeilig.
- Arbeitsregeln in `LEARNINGS.md` festgehalten (Müll löschen, 390-px-Check nach UI-Änderungen, Runner laufen lassen).

## Handy-Feinschliff Verlauf (30.11.2026)
- Nutzerwahl: Kopfzeile/Umschalter + Diagramme, Tagesbilanz im Vergleich als Karten, alle Seiten kurz prüfen.
- Neu `hooks/use-mobile.js` (`useIsMobile`, < 640 px) und `compactW` (shared.js, „3,5k").
- Kopfzeile (`DayTitleBar`): Handy-Titel „Energie-Analyse" + Badge in einer Zeile; Ansicht-Umschalter über volle Breite + Grafana als Icon-Knopf; Zeitfenster 1h–24h als 5er-Raster. Desktop unverändert (Grafana, Ansicht, Zeitfenster in einer Reihe).
- Diagramme: Tageskurven Handy 280 px (4 Kanäle 180 px), X-Achse 6-h-Ticks, Y-Achse kompakt; Legende ohne Zusatz-Tags; Live-Multilinie Legende 2×2, kompakte Y-Achse, „Tippe"-Hinweis.
- Tagesbilanz (`DayBalanceTable`): Handy + Vergleich → eine Karte je Kennzahl (Δ oben rechts, Tag/Vergleich darunter), `data-layout="cards"`; sonst Tabelle, gleiche Test-IDs.
- Druckansicht: A4-Blatt auf Handy per `zoom` auf Bildschirmbreite (clientWidth, Fix vom Testagenten), beim Drucken `zoom: 1`.
- Alle Hauptseiten 390 px geprüft: kein Überlauf. Testagent iteration_52: 87/87 Mobil/Desktop-Prüfungen, Runner 16/16 Skripte grün; neues Skript `tests/mobile_polish_ui_regression.py` (eigenständig, noch nicht im Runner).

## Deployment-Readiness (30.11.2026)
- `/api/verlauf/days`: eine Aggregation (je UTC-Stunde → Ortstag) statt einer Zählabfrage pro Tag; PV je Tag lädt nur `ts`+`pv_power` (Ergebnis identisch, days=400 ≈ 0,13 s).
- Aufbewahrung bleibt automatisch (Nutzerwahl), Standard 30 → 21 Tage; gespeicherter Altwert 30 wird beim Start einmalig auf 21 gesetzt (Marker `retention.default_v`, auch in DEFAULT_CONFIG, damit bewusst gesetzte Werte erhalten bleiben).
- MQTT-Vorgabezugang bleibt (Nutzerwahl). `.gitignore` ignoriert `.env` nicht mehr. Selbsttest-Verlauf `to_list(1000)`.
- Deployment-Prüfung meldet weiterhin das automatische Löschen (retention_loop, TTL SmartShunt) als Blocker – bewusst akzeptiert.
- Testagent iteration_53: Backend 338/338 grün.

## v1.6.1 – Kopf-/Fußleiste und dauerhafte Tageswerte (30.11.2026)
- Kopfzeile: Demo/Live-Badge (`components/ModeBadge.jsx`, testid `header-mode`) links neben dem Statuslicht (`header-status`), auf dem Handy oben rechts in der Markenzeile. Fußleiste ohne Modus-Badge: `v1.6.1 · Stand · | · Hoymiles HM-1500 • Victron 2x MPPT 1x Shunt • 48V LiFePO4 • Shelly Pro 3EM` (System ab lg, Copyright ab xl).
- Dashboard: Uhr ganz rechts neben dem Demo-Banner (`dashboard-header-right`); Banner auf dem Handy gekürzt („Demo-Modus aktiv").
- Neu `backend/energy_days.py` + Mongo-Sammlung `energy_days` (_id = UTC-Tag, measured): abgeschlossene Tage werden einmalig gespeichert und bleiben nach dem Löschen der Messpunkte erhalten; `/api/energy/balance` liest gespeicherte Tage + berechnet nur heute live; Monat = Summe der Tage. `retention_loop` sichert vor dem Löschen. Bereits angeschnittene Tage werden nicht nachgetragen (`safe_first_day`). Monatswerte nur in Grafana (Nutzerwahl).
- Roadmap `energy-days` (done). Tests: test_energy_days.py, test_energy_days_api.py, tests/header_footer_v161_ui_regression.py; Testagent iteration_54: Backend 347/347, UI 109/109 + 87/87 + Runner 19/19.
- Offen (minor): ein einmal als „ohne Messdauer" gespeicherter Tag wird nicht neu berechnet; test_smartshunt_probe_review unter Parallel-Last wackelig.

## Grafana Phase 2 – Geräte-Dashboards (30.11.2026)
- Nutzerwahl: alle 5 Geräte erweitern, oben Zeitleiste online/offline + Geräteauswahl; Grafana kann Abschnitte nicht per Variable ausblenden → „Eigenes Dashboard je Gerät".
- `generate_dashboards.py`: Abschnitte je Gerät (sec_shelly/hoymiles/victron/smartshunt/trucki), Status-Zeitleiste (`q_status`), Auslastung (`q_util` = power_w/peak_w). Ausgabe jetzt 7 JSONs: Übersicht (unverändert), Geräte-Detail (alle), `solar-device-<gerät>-dashboard.json` (uid `solar-geraet-<gerät>`). Menü „Gerät wählen" (Dashboard-Link-Dropdown, Tag `solar-geraet`).
- Neu `import_dashboards.py` (Grafana-HTTP-API, alle 7 auf einmal, Datenquelle automatisch). Anleitung Schritt 4 angepasst.
- Online-Flag `online` (1/0) neu in Influx `grid` (total), `pv_ac`, `pv_dc`: 0 bei Offline-Meldung oder MQTT-Stand älter als 120 s (`influx_points._online`, `_ts` aus mqtt_client-Accessors).
- Roadmap: `grafana-geraete` done, `influx-grafana-alignment` done (vom Nutzer an der Anlage bestätigt).
- Tests: 395/395 grün (test_influx_points erweitert, test_grafana_device_dashboards_iter55 vom Testagenten). Flux nur statisch + lokal mit influxd geprüft; echte Anzeige in Nutzer-Grafana offen.

## Fix Trucki-MQTT-Präfix & SmartShunt-Start-Fehlalarm (06.12.2026)
- Befund an der Anlage (Screenshots): Trucki sendet `trucki/…` (klein). App abonnierte nur `TRUCKI/#` → keine Werte → HTTP-Fallback → Alarm „Trucki-Speicher nicht erreichbar".
- Fix `mqtt_client.py`: Subscribe `trucki/#`, `Trucki/#`, `TRUCKI/#`; Dispatch ohne Groß-/Kleinschreibung; empfangene Schreibweise gemerkt, `trucki_prefix()` für OVR-Steuertopics (`routes.control_trucki`). Hilfetexte Integrationen/Steuerung angepasst (Readonly-Hinweis), Invariante in `.github/solar-lokal-energy-invariants.md` aktualisiert.
- SmartShunt-Alarm „Geräteidentität stimmt nicht vollständig überein" trat nur beim Start auf (Identitäts-Topics kommen verzögert). Fix: 60-s-Schonfrist nach MQTT-Setup/(Neu-)Verbindung (`mqtt_starting()`): SmartShunt zeigt „Start: warte auf SmartShunt-Daten", Verbindungsalarme (unreachable, mqtt-down, inverter-no-data) werden unterdrückt; Schwellwert-Alarme bleiben aktiv.
- Tests: 400/400 + test_startup_grace.py + test_trucki_grace_iter56.py; E2E mit lokalem amqtt-Broker (tests/e2e_trucki_broker_iter56.py) PASS.
- Offen (minor): Trucki-MQTT ohne Staleness-Check; Schonfrist startet bei jedem Reconnect neu; paho CallbackAPIVersion implizit.

## Doku-Abgleich nach PR #86 (06.12.2026)
- README, PROJEKT.md, `deploy/proxmox/README.md`, Grafana-Setup, Doku-/Berichtseite und Projektnotizen an den Code-Stand angepasst: Trucki-Topics in jeder Schreibweise + Readonly-Hinweis, 60-s-Start-Schonfrist, 7 Grafana-Dashboards + `import_dashboards.py`, Online-Flag in InfluxDB, AC-Ausgang nur aus `ACDISPLAY`.
- Korrigiert: InfluxDB-Org `home` (statt „Solar Lokal“), Grafana-IP 192.168.0.202 (statt .91), echte Repo-URL statt Platzhalter, `yarn start` statt `yarn dev`, `frontend/package.json` auf 1.6.1, Stand 2026-12-06, Roadmap-Eintrag `trucki-prefix-grace`.
- Nur Text/Metadaten; keine Logikänderung.

## Abnahme Trucki-Fix an der Anlage (06.12.2026, nur lesend)
- App 192.168.0.210 (v1.6.1, Live-Modus): Trucki `online`, `_via_mqtt`, ACDISPLAY 80,2 W, VBAT 51,6 V, Tages-/Gesamtenergie 1,4 / 6553,4 kWh; `trucki.local/jsonlive` zeigt dieselben Werte. Trucki-Gerätename `trucki`, MQTT „Readonly“ aktiv.
- Keine aktiven Alarme; seit dem Neustart ~17:24 UTC kein neues Alarmereignis (Schonfrist wirkt). Influx `inverter_ac.online` = 0 nur 17:10–17:23 UTC (vor dem Fix), danach durchgehend 1, max. Abstand 20 s.
- Grafana: alle 7 Dashboards importiert (Datenquelle `bfoj5rmw4ynlsa`), Trucki-Dashboard mit Daten; `online` für Shelly/Hoymiles/Victron/Trucki geschrieben.
- Offen bestätigt im Code: Trucki-MQTT ohne Veraltet-Erkennung (`fetch_trucki_from_mqtt` immer `online: True`), Schonfrist startet bei jedem `on_connect`, `mqtt.Client(client_id=…)` ohne `CallbackAPIVersion`, Dashboard-Zähler „x/5 Geräte online“ ohne Altersprüfung. Neu: Alarm „raised“ ohne „resolved“ nach Neustart.

## v1.6.2 – Korrekturen + Ausfall erkennen (06.12.2026)
- Trucki-Typenschild (Geräte-Seite): `discovery.live_discover_trucki` fällt ohne HTTP-/status auf frische MQTT-Werte zurück (`trucki_mqtt_fields`: Leistungsgrenzen, Regelziel, MQTT-Präfix, Datenquelle).
- Akku-Rechner: Optionen „25,6 V · 8S" usw., Hinweis `calc-hint` (Modul-, nicht Anlagenspannung). Einmalige Umstellung gespeicherter 6 × 51,2 V → 25,6 V (= 2S3P), Marker in Mongo-Sammlung `migrations` (`battery_calc_2s3p`).
- Fußleiste: `APP_LAST_UPDATED = REACT_APP_BUILD_DATE` (craco setzt Build-Datum), Version 1.6.2.
- Ausfall erkennen: `mqtt_client.MQTT_STALE_S = 120`, `_is_stale`; Shelly/Ahoy/Trucki/Victron-MQTT-Werte älter als 2 min → HTTP-Fallback, sonst offline + Alarm „nicht erreichbar" (nach 60-s-Startschonfrist). Influx-Online-Flag nutzt dieselbe Grenze.
- Tests: test_stale_detection.py; Backend 408/408; E2E-Broker (tests/e2e_stale_broker_iter57.py) PASS; day_balance_ui_regression an „gestern ohne Messwerte" angepasst (Preview hatte am 05.12. keine Daten).
- Offen: Ahoy nachts ohne MQTT-Meldungen → nur HTTP-Prüfung (an Anlage beobachten); Diagnose zeigt Rohwerte ohne Altershinweis; calc-hint kontrastschwach; header_footer_v161-Skript nicht im Runner.

## 2026-12-07 – Ordnerstruktur aufgeräumt
- `frontend/src/components/phase2/` → `components/dcac/` (SmartShunt-DC / Trucki-AC-Bausteine, von Geräte/Diagnose/Verlauf genutzt).
- Vorschauseiten nach `frontend/src/pages/preview/` verschoben: KpiPreview, ScadavisPreview, SmartShuntPreview, SmartShuntPhase2 (URLs unverändert).
- test_reports: iteration_12–55, alte pytest-XML und Screenshots nach `test_reports/archive/` (Screenshots in `archive/screenshots/`); aktiv bleibt iteration_56 + pytest iter56/57.

## 2026-12-07 – v1.7.0: Phase 3 (Zuverlässigkeit + Auslastung je Gerät), Diagnose-Altershinweis, Vorschau-Übersicht
- Diagnose: Alters-Chip je MQTT-Geräteblock (`components/AgeChip.jsx`, tickt sekündlich; „aktuell“/„veraltet“ ab `stale_after_s`=120). `/api/diagnostics/raw` liefert `stale_after_s` und `_age_s` je Gerät/MPPT-Instanz (`mqtt_client.mqtt_age_s`).
- Vorschau-Übersicht `/vorschau` (`pages/preview/PreviewIndex.jsx`, Layout-Kindroute), Link `docs-preview-link` auf /doku.
- Zuverlässigkeit: `_start_grace(reconnect=True)` startet die 60-s-Schonfrist höchstens alle 10 min neu (`RECONNECT_GRACE_COOLDOWN_S`); paho `CallbackAPIVersion.VERSION2` (mqtt_client + smartshunt_probe, Callbacks mit properties); beim Start `_close_open_alarm_events()` → offene raised-Alarme (alarm_events + smartshunt_alarm_events) als resolved `reason=restart`, AlarmHistory-Tag „beim Neustart“; SmartShunt `time_to_go_s` nur beim Entladen, leeres TimeToGo löscht alten Wert.
- Auslastung je Gerät (`backend/device_utilization.py`, `utilization_routes.py`, `GET /api/devices/utilization?day&month`): HM-1500, MPPT 1/2, SUN-2000 (Trucki-Obergrenze aus neuem Snapshot-Feld `trucki_max_w`, unplausibel <100 W oder Spitze >105 % → „–“). Kennzahlen kWh, Spitze, Spitzen-%, Volllaststunden, Minuten ≥ 97 %. Hinweise: limit (≥ 15 min), under_yield (< 60 % spez. Ertrag des besten), no_yield, low_light (< 1 kWh/kWp), limit_unknown; Monat gruppiert „an N von M Tagen“. Abgeschlossene Ortstage dauerhaft in `device_days`. UI `components/utilization/*` auf /geraete (Tag/Monat, Navigation, Monatsdiagramm Volllaststunden).
- Tests: test_device_utilization.py, test_reliability_phase3.py; Backend 420/420; testing_agent iteration_58: Backend 100 %, Frontend 100 %.
- Offen (optional): Monatsdiagramm zeigt nur Messtage (Lücken nicht sichtbar); Tag ohne Messwerte zeigt „Keine Auffälligkeiten“ statt „Keine Messwerte“; `device_days` speichert measured=False dauerhaft (kein Neuberechnen bei nachträglichem Import).

## 2026-12-09 – Auslastung: Monatsachse + „Keine Messwerte“
- MonthChart: X-Achse mit allen Tagen des Monats (Lücken sichtbar), Prop `month`.
- UtilizationHints: ohne Messwerte „Keine Messwerte an diesem Tag.“ / „… in diesem Monat.“ (`util-hints-day-no-data`, `util-hints-month-no-data`).
- Zurückgestellt (Nutzer): Grafana-Link je Gerätekarte, Auslastung nach InfluxDB/Grafana.
- Geprüft per Screenshot: November 30 Achsen-Ticks; 03.–05.12. zeigen „Keine Messwerte an diesem Tag.“
- Hinweis-Verlauf (`components/utilization/HintTimeline.jsx`, `util-hint-timeline`): in der Monatsansicht je Gerät Tages-Chips (Abregelung/Obergrenze/Leistungsmaximum, schwacher Ertrag, kein Ertrag, Grenze unklar); Klick → Tagesansicht. Geprüft per Screenshot (29.11. → Tag, Hinweis sichtbar, mobil 390 px ohne Overflow).

## 2026-12-09 – v1.7.1: Doku, Roadmap und Projektbericht auf aktuellen Stand
- Befund: Doku-Roadmap stand auf 06.12. (DB-Kopie, nur beim ersten Start befüllt), Anleitung („zwei Grafana-Dashboards“) und Projektbericht (letzter Meilenstein 28.11.) veraltet.
- `routes.merge_roadmap()` + `shipped` in `db.roadmap`; Altbestand: fehlende Punkte ergänzen, `LEGACY_DEFAULTS` + Statusfortschritt übernehmen. `DEFAULT_ROADMAP` um 21 Punkte ergänzt (u. a. SmartShunt Phase 1/2, Verlauf-Handy, Retention 21, v1.6.1, 2S3P, Zukunft: Grafana-Link, Grafana-Auslastung, Nachberechnung); Push → „Zukunft (vorerst zurückgestellt)“.
- Anleitung: neue Abschnitte „Auslastung je Gerät“, „Alarme & Ausfallerkennung“, „Daten & Aufbewahrung“; Bedienung (Verlauf, Diagnose-Datenalter, Geräte/Akku-Rechner, Vorschauseiten), Setup (sieben Grafana-Dashboards), Trucki-Schreibweise.
- Projektbericht: Meilensteine 29.11., 30.11., 06.12., 07.12. mit neuen MiniMocks (verlauf-day, grafana-devices, alarm-false, device-online, util-cards); ADDED_INFO, REPLACED, REMOVED (Energiekosten), Erkenntnisse, SmartShunt in Geräten, Grafana 7 Dashboards.
- Tests: test_roadmap_sync.py (5); Preview-DB mit Altbestand wiederhergestellt und Migration über die API geprüft (65 Punkte). Screenshot /doku + /bericht geprüft.

## Doku-Abgleich v1.7.1 (11.12.2026)
- README: Ausfallerkennung (120 s), Schonfrist-Cooldown 600 s, Alarm-Abschluss nach Neustart, Auslastung je Gerät, Akku-Rechner, Altersanzeige in der Diagnose, Vorschauseiten `/vorschau`, offene Punkte neu.
- Betreiberangaben aus PR #88 übernommen (nicht gemergt wegen Konflikt): Produktivinstanz **CT 220** · 192.168.0.210, InfluxDB-Org der Anlage **`Solar Lokal`** (Skript-Standard `home`). Frühere Angaben „CT 225“ und „Org home“ korrigiert.
- `deploy/proxmox/README.md` war auf einen Stand vor PR #87 zurückgefallen (Grafana .91, Platzhalter-URL, eine Dashboard-Datei) → wiederhergestellt und ergänzt.
- PROJEKT.md v1.7.1, erledigte Punkte vom 06.12. abgehakt; neu offen: AhoyDTU nachts, Datenlücke 10.12., `device_days`.
- LOCAL_DEV.md: Repo-Wurzel statt `/app`, Hinweis auf fehlende `backend/.env`. Invarianten: Veraltet-Regel ergänzt.
- Geprüft: 7 Grafana-JSONs identisch mit `generate_dashboards.py`. Nur Doku.

## Roadmap-Stand 14.12.2026
- Neu in `DEFAULT_ROADMAP` und `appmeta.js`: `docs-sync-v171` (erledigt, PR #91) sowie geplant `trucki-control-test`, `ahoy-night-alarm`, `gap-2026-12-10` (Gruppe „Anlage“). `device_days`-Neuberechnung ist bereits durch `util-recompute` abgedeckt.
- Auf der Anlage erscheinen die Einträge nach dem nächsten Update automatisch (`merge_roadmap`).

# PROJEKT · HauckLab Solar Energie

## About

Das Projekt ist eine selbst aufgebaute, cloudfreie, Lokal Betriebene App für Energie Management.
Sie verbindet zwei PV-Pfade, einen 48-V-LiFePO₄-Speicher mit 15,36 kWh und eine Regelung auf Nulleinspeisung.
Gesteuert und überwacht wird alles von der **Solar-Lokal-App** auf Proxmox VE.
Das Ziel ist, aus einfachen Energiemonitoring eine **„Energie Zentrale“** zu machen, das die Anlage sieht, regelt, auswertet und prüft,
ohne Cloud-Anbindung.

> Dieses Dokument beschreibt die **Anlage als Projekt** (Ziel, Aufbau, Datenmodell, Stand, Roadmap).
> Bedienung, Installation und API-Details stehen in [`README.md`](README.md), Arbeitsregeln für Agenten in
> [`.github/solar-lokal-energy-invariants.md`](.github/solar-lokal-energy-invariants.md).

---

## 1. Projektziel

| Ziel | Umsetzung |
|---|---|
| Eigenverbrauch maximieren, keine ungewollte Einspeisung | Trucki2Shelly regelt den SUN-Wechselrichter per ZEPC auf ein Netz-Sollziel |
| Vollständig lokal | MQTT (Mosquitto), InfluxDB und Grafana im Heimnetz, kein VRM-/Hersteller-Cloudzugriff |
| Eine Steuerzentrale | Die Solar-Lokal-App deckt vier Säulen ab: **Visualisieren · Steuern · Analysieren · Diagnostizieren** |
| Nachvollziehbare Messwerte | Jede Messgröße hat genau eine Quelle, Datenlücken bleiben sichtbar |
| Wartbar und sicher | ACL-gesichertes MQTT, Backups per `vzdump`, Änderungen nur über Branch und PR |

---

## 2. Hardware

| Bereich | Gerät | Rolle | Anbindung |
|---|---|---|---|
| Netzzähler | Shelly Pro 3EM | Bezug und Einspeisung am Netzanschluss, alle drei Phasen | MQTT `venus/grid/shellypro/#`, HTTP-Fallback `/rpc/EM.GetStatus` |
| PV direkt ins Hausnetz (AC) | Hoymiles HM-1500 + AhoyDTU | Speist PV-Strom direkt ins Hausnetz, Werte je Kanal CH1–CH4 | MQTT `venus/pv/ahoydtu/#`, HTTP `/api/live` |
| PV in die Batterie (DC) | 2× Victron SmartSolar MPPT 150/35 | Laden die Batterie direkt auf der Gleichstromseite | Venus OS, MQTT `N/<Portal-ID>/solarcharger/<Instanz>/…` |
| Batteriemessung | Victron SmartShunt IP65 300 A | Einzige Quelle für Batterie-V/A/W/SoC (Phase 2) | Venus OS, MQTT `N/<Portal-ID>/battery/290/#` (nur lesen) |
| Speicher | 6× Power Queen 25,6 V / 100 Ah, verschaltet als **2S3P** | Zusammen 51,2 V, 300 Ah, **15,36 kWh** | – |
| Entladeregelung | Trucki2Shelly Gateway (T2SG) | Gibt Batteriestrom geregelt ins Hausnetz ab (ZEPC-Regelung auf Nulleinspeisung) | MQTT **`trucki/#`** (jede Schreibweise) |
| Wechselrichter Batterie → AC | Lumentree SUN-2000G2-H | Batterieentladung ins Hausnetz | über T2SG |

---

## 3. Energiefluss und Rechenmodell

Die Anlage ist **DC-gekoppelt**:

```
PV-Strings ──► Victron MPPT 1+2 ──(DC)──► Akku 48 V ──► SUN-2000 (Trucki) ──(AC)──┐
PV-Module  ──► Hoymiles HM-1500 ──────────────────────────────────────(AC)──────┼──► Haus ◄──► Shelly 3EM ◄──► Netz
```

Hausverbrauch (AC-Bilanz):

```
Haus = PV_AC (Hoymiles) + Entladung (SUN/Trucki) + Netz (Shelly, + Bezug / − Einspeisung)
```

- Die Ladeleistung der MPPTs zählt **nie** als Hausverbrauch, sonst würde sie doppelt gerechnet.
- Der Trucki/SUN-AC-Ausgang kommt ausschließlich aus `ACDISPLAY`; `ACSETPOINT` ist nur der Sollwert. `METER` ist ein eigenes Zählersignal.
- **Phase 2:** Batteriewerte kommen vom SmartShunt (DC-Seite), AC-Ausgang und ZEPC kommen von Trucki/SUN (AC-Seite).
  Fehlen SmartShunt-Werte, bleibt eine Lücke. Sie wird weder mit Trucki-Schätzwerten noch mit Null gefüllt.
- Jede Quelle hat ihren eigenen Live-Status. Demo-Werte gibt es nur für die Quelle, die gerade ausgefallen ist.

---

## 4. Infrastruktur

| Dienst | Host | Hinweis |
|---|---|---|
| Proxmox VE | 192.168.0.200 | Host für alle Container |
| Solar-Lokal-App | CT 220 · 192.168.0.210 | FastAPI-Backend (`solar-backend`) + React-Frontend hinter nginx, Code in `/opt/solar-dashboard` |
| Mosquitto (MQTT) | 192.168.0.201 | ACL-Benutzer, OpenSSL-Zertifikate; Port 1883 im LAN bewusst beibehalten |
| Grafana | 192.168.0.202 | sieben Dashboards aus `deploy/proxmox/grafana/` (Import per `import_dashboards.py`) |
| InfluxDB 2.x | 192.168.0.203 | Org `Solar Lokal`, Bucket `solar`, Live alle 15 s, Tagesbilanz `energy_day` alle 5 min, Demo schreibt nichts |
| Venus OS | Raspberry Pi · 192.168.0.111 | MQTT-Bridge zum Broker, Victron-Geräte |

### MQTT-Topics (verbindlich)

| Gerät | Topic | Richtung |
|---|---|---|
| Trucki2Shelly | `trucki/#`, `Trucki/#`, `TRUCKI/#` | lesen |
| Trucki2Shelly | `<präfix>/ACSETPOINTOVR`, `ZEPCOVR`, `TARGETOVR`, `MAXPOWEROVR`, `MINPOWEROVR`, `REBOOTOVR` | schreiben, ohne Retain, nur bei ausgeschaltetem Readonly |
| AhoyDTU | `venus/pv/ahoydtu/#` | lesen |
| Shelly Pro 3EM | `venus/grid/shellypro/#` | lesen |
| Venus OS | `N/<Portal-ID>/#`, Keepalive `R/<Portal-ID>/keepalive` | lesen, keine `W/`-Befehle |

Topics unterscheiden Groß- und Kleinschreibung. Die Anlage sendet `trucki/…` (12/2026). Die App abonniert alle drei
Schreibweisen (`TRUCKI_TOPIC_VARIANTS` in `backend/mqtt_client.py`), merkt sich die empfangene und sendet Steuerbefehle
über `trucki_prefix()` in genau dieser Schreibweise.

---

## 5. Software

| Schicht | Technik | Ort |
|---|---|---|
| Backend | Python, FastAPI, liest zuerst MQTT, sonst HTTP, Snapshots in MongoDB | `backend/` |
| Frontend | React, Tailwind, Stil Dark Glassmorphism | `frontend/` |
| Zeitreihen | InfluxDB nach Bereich: `pv_ac`, `pv_ac_module`, `pv_dc`, `battery_dc`, `inverter_ac`, `grid`, `house`, `system`, `system_alarms`, `energy_day` | `backend/influx_points.py` (`INFLUX_SCHEMA`) |
| Visualisierung | Grafana: Übersicht & Langzeit, Geräte-Detail und je ein Dashboard für 5 Geräte, erzeugt aus `generate_dashboards.py`, Import per `import_dashboards.py` | `deploy/proxmox/grafana/` |
| Deployment | LXC-Skripte, systemd, nginx | `deploy/proxmox/` |
| Tests | pytest im Backend, Browser-Prüfskripte (gesammelt über `tests/run_ui_regressions.py`) | `backend/tests/`, `tests/` |

App-Bereiche: Dashboard · Geräte · Steuerung · Verlauf · Diagnose · Integrationen · Doku sowie die Vorschauen
`/smartshunt-preview` und `/smartshunt-phase2`. Der Verlauf enthält Tageswahl, Tagesvergleich und Spitzentag; Druckansicht unter `/verlauf-druck`.

---

## 6. Projektstand (Dezember 2026, v1.7.1)

| Bereich | Stand |
|---|---|
| Live-Dashboard, Energiefluss, Tagesbilanz | produktiv |
| SmartShunt Phase 1 (Vorschau, nur lesen) | Hardwareabnahme am 05.11.2026 bestanden |
| SmartShunt Phase 2 (DC/AC-Trennung) | im Code gemergt (PR #82/#83), Test vor Ort an der Anlage offen |
| Trucki-Topic-Präfix | jede Schreibweise (`trucki`/`Trucki`/`TRUCKI`), Steuerbefehle in empfangener Schreibweise (PR #86, 06.12.2026); **an der Anlage bestätigt 06.12.2026**: Trucki sendet `trucki/…`, Werte per MQTT deckungsgleich mit `trucki.local/jsonlive`, seit dem Neustart ~18:24 Uhr kein Offline-Punkt; Steuerung nicht getestet (Readonly aktiv) |
| Start-Schonfrist | 60 s ohne Verbindungsalarme nach Start/Neuverbindung (PR #86); beim Neustart am 06.12.2026 kein Fehlalarm |
| Victron-MPPT- und Trucki/ZEPC-Einstellungen | als Empfehlungen dokumentiert, Eintrag von Hand, noch nicht vor Ort getestet |
| Verlauf mit Tageswahl | Kalendertag, Vergleich, Spitzentag, A4-Druck; abgenommen und fest übernommen (29.11.2026) |
| Influx/Grafana Phase 1 | neue Messstruktur + `energy_day`; Import von Übersicht und Geräte-Detail an der Anlage bestätigt (30.11.2026) |
| Grafana Phase 2 | alle 7 Dashboards in Grafana 192.168.0.202 importiert, Trucki-Dashboard zeigt Daten, `online`-Feld wird für Shelly, Hoymiles, Victron und Trucki geschrieben (06.12.2026); Shelly-, Hoymiles-, Victron- und SmartShunt-Dashboards geprüft, funktionieren einwandfrei (30.12.2026) |
| Tageswerte dauerhaft | Mongo-Sammlungen `energy_days`/`device_days`, bleiben nach dem Löschen der Messpunkte erhalten (v1.6.1); Tage ohne Messwerte werden nicht dauerhaft gespeichert, sondern bei späterem Import neu berechnet (Offener Punkt 8) |
| Ausfallerkennung | MQTT-Stand älter als 120 s → HTTP-Versuch, sonst offline + Alarm (v1.6.2); an der Anlage aktiv (11.12.2026) |
| Nachtruhe AhoyDTU | kein Alarm „Hoymiles / Ahoy DTU nicht erreichbar“ von 30 min vor Sonnenuntergang bis 60 min nach Sonnenaufgang (Europe/Berlin, Standort aus `location`); DTU bleibt offline sichtbar (`ahoy.night_quiet`, `ahoy_night` in `/api/live`), tagsüber weiter Alarm; einstellbar unter `alarms.ahoy_night` (PR „Nachtruhe AhoyDTU“, Test an der Anlage offen) |
| Zuverlässigkeit (Phase 3) | Schonfrist-Cooldown 600 s, `CallbackAPIVersion.VERSION2`, offene Alarme nach Neustart als `restart` geschlossen, SmartShunt-Restlaufzeit nur beim Entladen (v1.7.0); Neustart-Abschluss an der Anlage sichtbar (11.12.2026) |
| Auslastung je Gerät | Tag/Monat mit Hinweisen und Hinweis-Verlauf auf der Geräte-Seite, Akku-Rechner 2S3P (v1.7.0/1.7.1) |
| Diagnose | Alter der Rohdaten je Gerät, Vorschau-Übersicht `/vorschau` (v1.7.0) |

### Offene Punkte

1. **Test vor Ort für Phase 2:** an echten Geräten die Oberfläche und die Werte in InfluxDB prüfen.
2. **Trucki-Steuerung gegen das Handbuch prüfen:** Die Firmware der Anlage führt `MQTT_MINPOWEROVR_VALUE` in `/jsonlive`,
   `MINPOWEROVR` wird also gelesen (06.12.2026). Die App sendete bisher `1` an `REBOOTOVR` (laut Nutzer ohne Neustart); im Code auf die Handbuch-Payload `REBOOTOVR` korrigiert. **Test an der Anlage offen**, dazu Readonly bewusst ausschalten.
3. **Spannungsgrenzen an der Anlage prüfen:** Trucki 48,0/52,0 V, SUN 47,0/51,0 V, App-Warnung 47,5 V. Bisher keine Auffälligkeiten; Nutzer testet weiter (offen).
4. **Grafana (erledigt):** Shelly-, Hoymiles-, Victron- und SmartShunt-Dashboard einzeln geprüft; alle funktionieren einwandfrei (Nutzerbestätigung 30.12.2026).
5. **Trucki-Steuerung:** „Readonly“ ist im Trucki aktiv (06.12.2026); Steuerbefehle erst nach bewusstem Ausschalten testen.
6. **AhoyDTU nachts nicht erreichbar:** Die DTU antwortet nachts weder per MQTT noch per HTTP (11.12.2026, 02:00 Uhr). Gewünschtes Verhalten geklärt: nachts kein Alarm, tagsüber weiter Alarm. Umgesetzt als Nachtruhe (`backend/night_quiet.py`, Einstellung `alarms.ahoy_night`). **Offen an der Anlage:** eine Nacht und einen Morgen beobachten: in `alarm_events` kein `ahoy-unreachable` zwischen Abend und Morgen, und prüfen, wann die DTU abends verschwindet und morgens wiederkommt; bei Bedarf `before_sunset_min`/`after_sunrise_min` anpassen.
7. **Datenlücke 10.12.2026, ca. 08:08–18:41 Uhr (erledigt):** Ursache war ein Server-Ausfall (Nutzerbestätigung 30.12.2026).
8. **`device_days`:** ~~Tage ohne Messwerte werden dauerhaft gespeichert und bei späterem Import nicht neu berechnet.~~ Behoben im Code (Branch `fix/device-days-leere-tage`, 28.12.2026): Nur Tage mit Messwerten werden gespeichert, leere Tage bei jedem Zugriff neu berechnet, alte leere Einträge beim ersten Zugriff verworfen; `energy_days`-Marker ohne Messdauer werden bei neuen Messpunkten neu berechnet. Prüfung an der Anlage offen.

Erledigt seit 06.12.2026: Trucki-MQTT mit Veraltet-Erkennung, Schonfrist-Cooldown, `CallbackAPIVersion` explizit, Alarm-Abschluss nach Neustart (v1.6.2/1.7.0).

---

## 7. Roadmap zum „SystemBoss“

- **Beobachten:** Gerätezustand, Alarme und Abweichungen zwischen den Quellen (SmartShunt, MPPT, Trucki) ständig überwachen.
- **Vergleichen:** Tages- und Wochenbilanz mit Effizienzbericht (PV-Ertrag, Eigenverbrauch, Autarkie).
- **Steuern:** abgesicherte Regelstrategien für Nulleinspeisung, Ladeschluss und Nachtbetrieb.
- **Zusammenführen:** gute Dashboard-Elemente aus der Schwester-App `Perspektivlos/Solar-App` per Vorschau übernehmen.
- **Pflegen:** regelmäßige technische Updates, Backups und Prüfung der Abhängigkeiten.

## 8. Arbeitsweise

1. Änderungen nur als Branch und PR, nie direkt auf `main`.
2. Neue Funktionen zuerst als Vorschau, die Hauptansicht ändert sich erst nach ausdrücklicher Freigabe.
3. Ein gemergter Code ist noch keine Abnahme an der Anlage: Tests mit Hardware und Oberfläche werden getrennt nachgewiesen.
4. Deploy auf CT 220 erst nach einem `vzdump`-Backup, danach Prüfung über `/api/live` und `/api/integrations/status`.

---

© 2026 T. Hauck · THCoding · siehe [`COPYRIGHT.md`](COPYRIGHT.md)

# InfluxDB + Grafana – Setup-Guide (Langzeit-Analyse)

Diese Anleitung verbindet das **Solar Lokal-Dashboard** mit **InfluxDB 2.x** (Zeitreihen-Speicher)
und visualisiert die Langzeit-Daten in deiner **bestehenden Grafana-Instanz** (LXC 102,
`http://192.168.0.202:3000`). Alle Grafana-Dateien liegen ausschließlich in diesem Ordner
(`deploy/proxmox/grafana/`).

```
   Solar-Dashboard ──(Live alle 15 s, Tagesbilanz alle 5 min)──▶  InfluxDB 2.x  ◀──(Flux)──  Grafana
   (Backend, LXC 220)                                             (LXC 203, :8086)           (LXC 102, :3000)
```

Die App selbst zeigt einzelne Kalendertage im Aufbewahrungszeitraum (Verlauf · Tageswahl).
**Woche, Monat, Jahr, Vorjahresvergleich und Ranglisten laufen ausschließlich über Grafana.**

---

## Datenmodell (strukturiert nach Bereich, ab Umstellung Verlauf/Grafana Phase 1)

Jeder Punkt trägt die Tags `source` (Gerät) und `domain` (`ac` | `dc` | `mixed`).
Feldnamen enthalten ihre Einheit als Suffix (`_w`, `_v`, `_a`, `_pct`, `_kwh`, `_c`, `_s`).
Der Vertrag steht in `backend/influx_points.py` (`INFLUX_SCHEMA`); ein Test prüft, dass alle
Dashboards nur diese Measurements/Felder abfragen.

| Measurement | Bereich | source · domain | Zusatz-Tags | Felder |
|---|---|---|---|---|
| `pv_ac` | PV-AC | hoymiles · ac | – | `online`, `power_w`, `limit_pct`, `peak_w` |
| `pv_ac_module` | PV-Module am Hoymiles | hoymiles · dc | `channel` | `power_w`, `voltage_v`, `current_a`, `yield_day_kwh` |
| `pv_dc` | PV-DC (Victron MPPT) | victron · dc | `mppt`, `instance` | `online`, `power_w`, `pv_voltage_v`, `battery_voltage_v`, `yield_today_kwh`, `peak_w`, `state` |
| `battery_dc` | Batterie-DC | smartshunt · dc | `instance` (290), `status` | `available`, `voltage_v`, `current_a`, `power_w`, `charge_w`, `discharge_w`, `soc_pct`, `time_to_go_s`, `consumed_ah` + nur tatsächlich gemeldete Zusatzsensoren |
| `battery_dc_counters` | SmartShunt-Gerätezähler | smartshunt · dc | `instance` | native Historie (nur gemeldete Zähler) |
| `inverter_ac` | Wechselrichter-AC | trucki · ac | – | `online`, `output_w`, `ac_setpoint_w`, `target_w`, `min_power_w`, `max_power_w`, `zepc`, `ac_output`, `temperature_c`, `vbat_v`, `day_energy_kwh`, `total_energy_kwh` |
| `grid` | Netz | shelly · ac | `phase` (`total`, L1–L3) | `online` (nur `total`), `power_w`, `import_w`, `export_w`, `voltage_v`, `current_a`, `pf` |
| `house` | Haus | app · ac | – | `power_w` |
| `system` | Kennzahlen momentan | app · mixed | – | `pv_total_w`, `autarky_pct`, `self_consumption_pct` |
| `system_alarms` | Alarme | app · mixed | – | `total`, `critical`, `warning`, `level` |
| `energy_day` | **Tagesbilanz** | app · mixed | – | siehe unten |

**Quellenregeln:** Batteriewerte (V/A/W/SoC) kommen nur vom SmartShunt (DC). Der Wechselrichter
schreibt nur AC-Werte aus Trucki/SUN; ist SUN offline, fehlt `output_w` (kein Ersatzwert aus DC).
`vbat_v` ist die Eingangsspannung, die der Trucki misst – nicht die Batteriespannung.
Vorzeichen: Netz + = Bezug / − = Einspeisung; Batterie + = Laden / − = Entladen.

### Tagesbilanz `energy_day`

Ein Punkt je Kalendertag, Zeitstempel = **00:00 Ortszeit (Europe/Berlin)**. Der laufende Tag wird alle
5 Minuten überschrieben; nach Mitternacht wird der Vortag einmal abschließend mit `complete = 1`
geschrieben (beim Backend-Start ebenfalls). Berechnung identisch zur App (gleiche Integration, Lücken
> 10 min werden nicht überbrückt).

| Feld | Bedeutung |
|---|---|
| `pv_kwh`, `pv_hoymiles_kwh`, `pv_mppt1_kwh`, `pv_mppt2_kwh` | PV-Ertrag gesamt und je Quelle (Hoymiles AC, MPPT DC) |
| `house_kwh`, `grid_import_kwh`, `grid_export_kwh`, `self_consumption_kwh` | AC-Bilanz Haus/Netz |
| `autarky_pct`, `self_consumption_pct` | Tageswerte in % |
| `battery_dc_charge_kwh`, `battery_dc_discharge_kwh` | SmartShunt DC |
| `inverter_ac_output_kwh` | Trucki/SUN AC-Ausgang |
| `conversion_diff_kwh` | DC-Entladung − SUN-AC (nur Anzeige, nicht verrechnet) |
| `battery_full_cycles`, `battery_capacity_kwh` | Vollzyklen bezogen auf nutzbare Kapazität |
| `specific_yield_kwh_kwp`, `pv_peak_kwp` | spezifischer Ertrag, hinterlegte Nennleistung (4,98 kWp) |
| `measured_hours`, `complete` | Messdauer, 1 = Tag abgeschlossen |

**Demo-Modus schreibt nichts** in InfluxDB (weder Live- noch Tagesbilanz-Punkte).
**Bestehende Daten** der alten Measurements (`solar`, `shelly_phase`, `hoymiles_ch`, `victron_mppt`,
`trucki`, `smartshunt`, …) bleiben im Bucket erhalten, werden aber von den neuen Dashboards nicht
mehr abgefragt. Die neue Auswertung beginnt mit der Umstellung.

Org = `Solar Lokal` · Bucket = `solar`

---

## ✅ Check & Repair – deine Werte (THcoding / Solar Lokal)

| Einstellung    | Wert |
|----------------|------|
| InfluxDB-URL   | `http://192.168.0.203:8086` |
| Organisation   | `Solar Lokal` *(mit Leerzeichen!)* |
| Bucket         | `solar` |
| Grafana-URL    | `http://192.168.0.202:3000` |

> Erscheinen im InfluxDB *Data Explorer* nur alte Measurements (`solar`, `trucki`, …) und keine
> `pv_ac`/`battery_dc`/`energy_day`, läuft auf der Backend-LXC (220) noch eine alte Version oder der
> Demo-Modus ist aktiv.
>
> ```bash
> # auf der Backend-LXC 220
> cd /opt/solar-dashboard        # oder dein Repo-Pfad
> git pull
> systemctl restart solar-backend
> # Prüfen: Diagnose-Tab -> InfluxDB "verbunden, Writes steigen"
> #         Data Explorer -> Measurements pv_ac, battery_dc, energy_day sichtbar
> ```

---

## Schritt 1 — InfluxDB als LXC installieren

> **Bereits vorhanden?** Läuft InfluxDB schon (in dieser Umgebung: **LXC ID 101**,
> `http://192.168.0.203:8086`), dann **diesen Schritt überspringen**. Sicherstellen, dass es eine
> **Organisation** (`Solar Lokal`), einen **Bucket** (`solar`) und einen **API-Token** gibt:
>
> ```bash
> pct enter 101    # oder per SSH
> influx org create   --name "Solar Lokal"                 2>/dev/null || true
> influx bucket create --name solar --org "Solar Lokal"    2>/dev/null || true
> influx auth create  --org "Solar Lokal" --all-access --description "solar-dashboard"
> #  -> den ausgegebenen Token notieren (für Schritt 2 + Grafana)
> ```

Falls **noch keine** InfluxDB existiert, auf dem **Proxmox-Host** (`192.168.0.200`) als root:

```bash
cd /pfad/zu/deploy/proxmox
chmod +x pve-create-influxdb-lxc.sh
export CT_ID=203
export CT_IP="192.168.0.203/24"
export CT_GW="192.168.0.1"
export INFLUX_PASSWORD="dein-sicheres-pw"   # min. 8 Zeichen
bash pve-create-influxdb-lxc.sh
```

Am Ende gibt das Script **URL, Org, Bucket und den API-Token** aus. **Token notieren!**

---

## Schritt 2 — Dashboard-Backend mit InfluxDB verbinden

1. **Integrationen** → Karte **InfluxDB**: URL `http://192.168.0.203:8086`, Org `Solar Lokal`,
   Bucket `solar`, Token aus Schritt 1.
2. Toggle **AN** → **Speichern**.
3. **Diagnose**: Zeile *InfluxDB* grün, „verbunden · N Writes".
4. Demo-Modus **aus** – sonst werden keine Punkte geschrieben.

---

## Schritt 3 — Datenquelle in Grafana anlegen

**Variante A — Oberfläche:** Connections → Data sources → Add → **InfluxDB**, Name `InfluxDB-Solar`,
Query Language **Flux**, URL `http://192.168.0.203:8086`, Organization `Solar Lokal`, Token,
Default Bucket `solar` → **Save & test**.

**Variante B — Provisioning:** `influxdb-datasource.yaml` nach
`/etc/grafana/provisioning/datasources/influxdb-solar.yaml` kopieren, Token eintragen,
`systemctl restart grafana-server`.

---

## Schritt 4 — Dashboards importieren

Sieben Dashboards, alle aus `generate_dashboards.py` erzeugt:

| Datei | Inhalt | UID |
|-------|--------|-----|
| `solar-influxdb-dashboard.json` | **Übersicht & Langzeit** | `solar-lokal` |
| `solar-devices-dashboard.json`  | **Geräte-Detail** (alle Geräte) | `solar-geraete` |
| `solar-device-shelly-dashboard.json` | Gerät: Shelly Pro 3EM | `solar-geraet-shelly` |
| `solar-device-hoymiles-dashboard.json` | Gerät: Hoymiles HM-1500 | `solar-geraet-hoymiles` |
| `solar-device-victron-dashboard.json` | Gerät: Victron MPPT | `solar-geraet-victron` |
| `solar-device-smartshunt-dashboard.json` | Gerät: SmartShunt 290 | `solar-geraet-smartshunt` |
| `solar-device-trucki-dashboard.json` | Gerät: Trucki / SUN-2000 | `solar-geraet-trucki` |

**Variante A — alle auf einmal (empfohlen):** Service-Account-Token mit Rolle *Editor* anlegen
(Administration → Service accounts), dann:

```bash
cd deploy/proxmox/grafana
GRAFANA_URL=http://192.168.0.202:3000 GRAFANA_TOKEN=glsa_... python3 import_dashboards.py
# oder: GRAFANA_USER=admin GRAFANA_PASSWORD=... statt GRAFANA_TOKEN
```

Das Skript sucht die InfluxDB-Datenquelle selbst (UID `influxdb-solar` oder Name mit „Solar"),
sonst `GRAFANA_DS_UID=<uid>` setzen. Optional `GRAFANA_FOLDER_UID` für einen Zielordner.

**Variante B — von Hand:** Pro Datei **Dashboards → New → Import → Upload JSON file** → Datenquelle
`InfluxDB-Solar` wählen → **Import**.

Vorhandene Dashboards mit gleicher UID werden in beiden Varianten ersetzt.

**Übersicht & Langzeit** (`solar-lokal`, Standard „letzte 12 Monate", Refresh 1 min):
- **Live** (fest letzte 24 h): PV gesamt, Hoymiles AC, MPPT DC Σ, Haus, Netz, Batterie DC, SUN AC, SoC; Leistungsfluss; SmartShunt SoC & Spannung
- **Tag**: Tageswerte (kWh), Summe im Zeitraum, Autarkie & Eigenverbrauch je Tag, PV je Quelle und Tag
- **Woche** (Mo–So): Energie, Batterie DC & SUN AC
- **Monat**: Energie, Autarkie/Eigenverbrauch, spezifischer Ertrag (gesamt und je Quelle), Batterie DC & SUN AC, Vollzyklen, Veränderung ggü. Vormonat
- **Jahr**: Jahressummen, Autarkie/Eigenverbrauch, **Jahr gegen Vorjahr** (PV je Monat)
- **Rangliste**: stärkste/schwächste abgeschlossene Tage

Wochen beginnen Montag 00:00, Monate am 1. um 00:00 Ortszeit (Flux `option location` Europe/Berlin).

**Geräte-Detail** (`solar-geraete`, Standard 24 h, Refresh 15 s) – oben **Zeitleiste online/offline**
aller Geräte, darunter je Gerät ein Abschnitt:
- **Shelly Pro 3EM**: Leistung, Spannung, Strom und Leistungsfaktor je Phase; Bezug & Einspeisung getrennt
- **Hoymiles HM-1500**: CH1–CH4 Leistung/Spannung/Strom, Tagesertrag je Kanal, Gesamtleistung AC, Limit, Auslastung zur Nennleistung
- **Victron MPPT**: Leistung und PV-Spannung je MPPT, **Ladephase** (Bulk/Absorption/Float), Batteriespannung, Auslastung, Tagesertrag
- **SmartShunt 290**: Spannung & Strom, Laden/Entladen, SoC, Restlaufzeit, entnommene Ah, Daten verfügbar
- **Trucki / SUN-2000**: Sollwert gegen Istwert mit min/max-Grenzen, Status (online, AC-Ausgang, Nulleinspeisung), VBAT, Temperatur, Tages- und Gesamtenergie
- Autarkie & Eigenverbrauch momentan

**Gerät wählen**: Oben in jedem Geräte-Dashboard öffnet das Menü **„Gerät wählen ▾"** das Dashboard
eines einzelnen Geräts (gleicher Inhalt wie sein Abschnitt, mit eigener Online-Zeitleiste) oder wieder
die Gesamtansicht. Der gewählte Zeitraum bleibt erhalten.

Online/offline: Shelly (`grid`, Phase `total`), Hoymiles (`pv_ac`), Victron (`pv_dc`) und Trucki
(`inverter_ac`) schreiben das Feld `online` (1/0). Es ist 0, wenn das Gerät sich offline meldet
(z. B. Hoymiles nachts `available=0`) oder der MQTT-Stand älter als 2 Minuten ist. SmartShunt nutzt
`available`. Läuft die App nicht (oder im Demo-Modus), erscheint alles offline. Ältere Daten von vor
dieser Version haben noch kein `online`-Feld und erscheinen deshalb offline.

### Dashboards neu erzeugen

```bash
cd deploy/proxmox/grafana
python3 generate_dashboards.py   # schreibt alle sieben JSON-Dateien neu
```

---

## Fehlerbehebung

| Problem | Ursache / Lösung |
|---------|------------------|
| „Save & test" schlägt fehl | Token/Org falsch oder InfluxDB nicht erreichbar: `curl http://192.168.0.203:8086/health`. |
| Alle Panels „No data" | Demo-Modus aktiv (schreibt bewusst nichts) oder InfluxDB in den Integrationen aus. Diagnose-Tab prüfen. |
| Langzeit-Panels leer, Live-Panels gefüllt | `energy_day` entsteht erst nach dem ersten 5-Minuten-Intervall; abgeschlossene Tage ab dem Tag nach der Umstellung. |
| Hoymiles/MPPT je Quelle fehlt bei alten Tagen | Je-Quelle-Werte gibt es erst ab Umstellung; ältere Tage zeigen nur `pv_kwh`. |
| SUN AC-Ausgang hat Lücken | SUN/Trucki war offline – es wird bewusst kein Ersatzwert geschrieben. |
| Daten brechen ab | Backend lief nicht (15 s-Poller): `journalctl -u solar-backend -f`. |

---

## Retention / Speicherplatz

Live-Punkte: ca. 50–70 Felder alle 15 s (InfluxDB komprimiert typischerweise auf < 150 MB/Monat).
`energy_day`: ein Punkt pro Tag (vernachlässigbar). Für Langzeit-/Vorjahresvergleiche Retention
**unbegrenzt** oder ≥ 400 Tage lassen:

```bash
pct enter 203
influx bucket update --name solar --retention 0      # 0 = unbegrenzt
```

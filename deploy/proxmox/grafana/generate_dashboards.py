#!/usr/bin/env python3
"""Erzeugt beide Grafana-Dashboards (Flux, InfluxDB 2.x) aus einer Quelle.

Aufruf:  python3 generate_dashboards.py
Schreibt solar-influxdb-dashboard.json (Übersicht & Langzeit), solar-devices-dashboard.json
(Geräte-Detail, alle Geräte) und je Gerät solar-device-<gerät>-dashboard.json in diesen Ordner.
Measurements/Felder entsprechen backend/influx_points.py (INFLUX_SCHEMA).
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
DS = {"type": "influxdb", "uid": "${DS_INFLUXDB}"}
BUCKET = "solar"
# Hinterlegte PV-Nennleistungen in kWp (gespiegelt aus backend/energy_balance.py).
PEAK_KWP = {"hoymiles": 1.5, "mppt1": 1.7, "mppt2": 1.78}
TZ = 'import "timezone"\noption location = timezone.location(name: "Europe/Berlin")\n'
COLOR = {
    "pv": "#F59E0B", "pv_ac": "#FBBF24", "mppt1": "#F97316", "mppt2": "#FDBA74", "house": "#F43F5E",
    "grid": "#818CF8", "export": "#10B981", "battery": "#22D3EE", "sun": "#A78BFA", "soc": "#A3E635",
    "diff": "#94A3B8", "self": "#06B6D4",
}
ENERGY_LABELS = {
    "pv_kwh": ("PV-Ertrag gesamt", COLOR["pv"]), "house_kwh": ("Hausverbrauch (AC)", COLOR["house"]),
    "grid_import_kwh": ("Netzbezug (AC)", COLOR["grid"]), "grid_export_kwh": ("Einspeisung (AC)", COLOR["export"]),
    "pv_hoymiles_kwh": ("Hoymiles (AC)", COLOR["pv_ac"]), "pv_mppt1_kwh": ("MPPT 1 (DC)", COLOR["mppt1"]),
    "pv_mppt2_kwh": ("MPPT 2 (DC)", COLOR["mppt2"]),
    "battery_dc_charge_kwh": ("SmartShunt DC-Laden", COLOR["battery"]),
    "battery_dc_discharge_kwh": ("SmartShunt DC-Entladen", "#0E7490"),
    "inverter_ac_output_kwh": ("Trucki/SUN AC-Ausgang", COLOR["sun"]),
    "conversion_diff_kwh": ("Wandlungsdifferenz DC−AC (nur Anzeige)", COLOR["diff"]),
    "battery_full_cycles": ("Batterie-Vollzyklen", COLOR["battery"]),
    "specific_yield_kwh_kwp": ("Spez. Ertrag gesamt", COLOR["pv"]),
    "autarky_pct": ("Autarkie", COLOR["export"]), "self_consumption_pct": ("Eigenverbrauch", COLOR["self"]),
}

_ids = iter(range(1, 1000))


def flux_range(fixed_start=None):
    return f"range(start: {fixed_start})" if fixed_start else "range(start: v.timeRangeStart, stop: v.timeRangeStop)"


def field_filter(measurement, fields, extra=""):
    if isinstance(fields, str):
        fields = [fields]
    cond = " or ".join(f'r._field == "{f}"' for f in fields)
    return f'filter(fn: (r) => r._measurement == "{measurement}" and ({cond}){extra})'


def q_live(measurement, field, extra="", keep_tag=None, fn="mean", last=False):
    lines = [f'from(bucket: "{BUCKET}")', f"  |> {flux_range()}", f"  |> {field_filter(measurement, field, extra)}"]
    lines.append("  |> last()" if last else f"  |> aggregateWindow(every: v.windowPeriod, fn: {fn}, createEmpty: false)")
    if keep_tag:
        lines.append(f'  |> keep(columns: ["_time", "_value", "{keep_tag}"])')
    return "\n".join(lines)


def q_mppt_sum(last=False):
    return "\n".join([
        f'from(bucket: "{BUCKET}")', f"  |> {flux_range()}", f"  |> {field_filter('pv_dc', 'power_w')}",
        "  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)",
        "  |> group()", "  |> aggregateWindow(every: v.windowPeriod, fn: sum, createEmpty: false)",
        *(["  |> last()"] if last else []),
    ])


def q_energy(fields, every=None, fixed_start=None, extra_pipes=()):
    """energy_day-Felder als eine Tabelle (Zeit + je Feld eine Spalte); every=None -> je Tag."""
    lines = [TZ + f'from(bucket: "{BUCKET}")', f"  |> {flux_range(fixed_start)}",
             f"  |> {field_filter('energy_day', fields)}", '  |> group(columns: ["_field"])']
    if every:
        lines.append(f'  |> aggregateWindow(every: {every}, fn: sum, createEmpty: false, timeSrc: "_start"{", offset: 4d" if every == "1w" else ""})')
    lines += ["  |> group()", '  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")',
              '  |> sort(columns: ["_time"])', *extra_pipes]
    return "\n".join(lines)


def q_ratios(every):
    pick = 'if exists r.{a} and exists r.{b} and r.{b} > 0.0 then {expr} else 0.0'
    autarky = pick.format(a="grid_import_kwh", b="house_kwh", expr="(r.house_kwh - r.grid_import_kwh) / r.house_kwh * 100.0")
    self_use = pick.format(a="self_consumption_kwh", b="pv_kwh", expr="r.self_consumption_kwh / r.pv_kwh * 100.0")
    return q_energy(["house_kwh", "grid_import_kwh", "pv_kwh", "self_consumption_kwh"], every, extra_pipes=[
        f"  |> map(fn: (r) => ({{_time: r._time, autarky_pct: {autarky}, self_consumption_pct: {self_use}}}))",
    ])


def q_specific(every):
    def per(name, field):
        return f"{name}: if exists r.{field} then r.{field} / {PEAK_KWP[name.split('_')[-1]]} else 0.0"
    total = "specific_yield_kwh_kwp: if exists r.pv_kwh then r.pv_kwh / " + f"{sum(PEAK_KWP.values()):.2f}" + " else 0.0"
    return q_energy(["pv_kwh", "pv_hoymiles_kwh", "pv_mppt1_kwh", "pv_mppt2_kwh"], every, extra_pipes=[
        "  |> map(fn: (r) => ({_time: r._time, " + ", ".join([
            total, per("yield_hoymiles", "pv_hoymiles_kwh"), per("yield_mppt1", "pv_mppt1_kwh"), per("yield_mppt2", "pv_mppt2_kwh"),
        ]) + "}))",
    ])


def q_ranking(desc):
    return q_energy(["pv_kwh", "house_kwh", "autarky_pct", "complete"], extra_pipes=[
        "  |> filter(fn: (r) => exists r.complete and r.complete == 1.0 and exists r.pv_kwh)",
        f'  |> sort(columns: ["pv_kwh"], desc: {"true" if desc else "false"})', "  |> limit(n: 5)",
        '  |> keep(columns: ["_time", "pv_kwh", "house_kwh", "autarky_pct"])',
    ])


def q_year_compare():
    return "\n".join([
        'import "timezone"\nimport "date"\noption location = timezone.location(name: "Europe/Berlin")',
        "start = date.sub(d: 1y, from: date.truncate(t: now(), unit: 1y))",
        f'from(bucket: "{BUCKET}")', "  |> range(start: start)", f"  |> {field_filter('energy_day', 'pv_kwh')}",
        "  |> group()", '  |> aggregateWindow(every: 1mo, fn: sum, createEmpty: false, timeSrc: "_start")',
        '  |> map(fn: (r) => ({Monat: if date.month(t: r._time) < 10 then "0" + string(v: date.month(t: r._time)) else string(v: date.month(t: r._time)), Jahr: string(v: date.year(t: r._time)), _value: r._value}))',
        '  |> pivot(rowKey: ["Monat"], columnKey: ["Jahr"], valueColumn: "_value")',
        "  |> group()", '  |> sort(columns: ["Monat"])',
    ])


def q_sums(fields):
    return "\n".join([
        f'from(bucket: "{BUCKET}")', f"  |> {flux_range()}", f"  |> {field_filter('energy_day', fields)}",
        '  |> group(columns: ["_field", "_stop"])', "  |> sum()", "  |> group()",
        '  |> pivot(rowKey: ["_stop"], columnKey: ["_field"], valueColumn: "_value")', '  |> drop(columns: ["_start", "_stop"])',
    ])


def target(query, ref="A"):
    return {"datasource": DS, "query": query, "refId": ref}


def overrides_by_name(names):
    out = []
    for name in names:
        label, color = ENERGY_LABELS.get(name, (name, None))
        props = [{"id": "displayName", "value": label}]
        if color:
            props.append({"id": "color", "value": {"mode": "fixed", "fixedColor": color}})
        out.append({"matcher": {"id": "byName", "options": name}, "properties": props})
    return out


def overrides_by_ref(spec):
    return [{"matcher": {"id": "byFrameRefID", "options": ref}, "properties": [
        {"id": "displayName", "value": label}, {"id": "color", "value": {"mode": "fixed", "fixedColor": color}}]}
        for ref, label, color in spec]


def panel(ptype, title, pos, targets, unit=None, description="", overrides=None, options=None, defaults=None, time_from=None):
    base_defaults = {"unit": unit or "short", "mappings": [], "color": {"mode": "palette-classic"}}
    base_defaults.update(defaults or {})
    p = {
        "id": next(_ids), "type": ptype, "title": title, "description": description,
        "datasource": DS, "gridPos": dict(zip(("x", "y", "w", "h"), pos)),
        "fieldConfig": {"defaults": base_defaults, "overrides": overrides or []},
        "options": options or {}, "targets": targets, "pluginVersion": "10.0.0", "transparent": True,
    }
    if time_from:
        p["timeFrom"] = time_from
    return p


def row(title, y):
    return {"id": next(_ids), "type": "row", "title": title, "collapsed": False, "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}, "panels": []}


STAT_OPTS = {"colorMode": "value", "graphMode": "area", "justifyMode": "auto", "orientation": "auto",
             "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "textMode": "auto"}
GAUGE_OPTS = {"orientation": "auto", "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
              "showThresholdLabels": False, "showThresholdMarkers": True}
TS_OPTS = {"legend": {"calcs": ["mean", "max", "lastNotNull"], "displayMode": "table", "placement": "bottom", "showLegend": True},
           "tooltip": {"mode": "multi", "sort": "none"}}
TS_LINE = {"custom": {"drawStyle": "line", "lineInterpolation": "smooth", "lineWidth": 2, "fillOpacity": 10,
                      "gradientMode": "opacity", "showPoints": "never", "spanNulls": False}}
BAR_OPTS = {"orientation": "vertical", "groupWidth": 0.75, "barWidth": 0.9, "showValue": "never", "stacking": "none",
            "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
            "tooltip": {"mode": "multi", "sort": "none"}, "xTickLabelRotation": -45, "xTickLabelSpacing": 0}
TABLE_OPTS = {"showHeader": True, "cellHeight": "sm", "footer": {"show": False, "reducer": ["sum"], "fields": ""}}


def stat(title, pos, query, unit, color, description, time_from="24h", decimals=0):
    return panel("stat", title, pos, [target(query)], unit, description, options=STAT_OPTS,
                 defaults={"decimals": decimals, "color": {"mode": "fixed", "fixedColor": color}}, time_from=time_from)


def bars(title, pos, query, fields, unit, description, stacking="none"):
    return panel("barchart", title, pos, [target(query)], unit, description, overrides_by_name(fields),
                 options={**BAR_OPTS, "stacking": stacking, "xField": "_time"}, defaults={"decimals": 2})


def overview_dashboard():
    p = []
    y = 0
    p.append(row("Live · aktuelle Leistung (letzte 24 h)", y)); y += 1
    live_stats = [
        ("PV gesamt", q_live("system", "pv_total_w", last=True), COLOR["pv"], "Hoymiles AC + Victron MPPT DC · Quelle: App-Summe"),
        ("Hoymiles AC", q_live("pv_ac", "power_w", last=True), COLOR["pv_ac"], "AC · Quelle: Hoymiles HM-1500 / AhoyDTU"),
        ("MPPT DC Σ", q_mppt_sum(last=True), COLOR["mppt1"], "DC · Quelle: Victron SmartSolar MPPT 1 + 2"),
        ("Hausverbrauch", q_live("house", "power_w", last=True), COLOR["house"], "AC-Bilanz · Quelle: App (Hoymiles AC + SUN AC + Netz)"),
        ("Netz (+Bezug / −Einsp.)", q_live("grid", "power_w", ' and r.phase == "total"', last=True), COLOR["grid"], "AC · Quelle: Shelly Pro 3EM"),
        ("Batterie DC", q_live("battery_dc", "power_w", last=True), COLOR["battery"], "DC · Quelle: SmartShunt 290 (+ Laden / − Entladen)"),
        ("SUN AC-Ausgang", q_live("inverter_ac", "output_w", last=True), COLOR["sun"], "AC · Quelle: Trucki/SUN-2000 (nur gemessener Istwert)"),
    ]
    for i, (title, query, color, desc) in enumerate(live_stats):
        p.append(stat(title, (i * 3, y, 3, 4), query, "watt", color, desc))
    p.append(panel("gauge", "Batterie-SoC", (21, y, 3, 4), [target(q_live("battery_dc", "soc_pct", last=True))], "percent",
                   "DC · Quelle: SmartShunt 290", options=GAUGE_OPTS, time_from="24h", defaults={
                       "min": 0, "max": 100, "decimals": 0, "color": {"mode": "thresholds"},
                       "thresholds": {"mode": "absolute", "steps": [{"color": "#F87171", "value": None}, {"color": "#FB923C", "value": 20}, {"color": "#FACC15", "value": 50}, {"color": COLOR["battery"], "value": 80}]}}))
    y += 4
    flow = [("A", "PV AC (Hoymiles)", COLOR["pv_ac"]), ("B", "PV DC (MPPT Σ)", COLOR["mppt1"]), ("C", "Haus (AC)", COLOR["house"]),
            ("D", "Netz (AC)", COLOR["grid"]), ("E", "Batterie DC (SmartShunt)", COLOR["battery"]), ("F", "SUN AC-Ausgang", COLOR["sun"])]
    p.append(panel("timeseries", "Leistungsfluss (W)", (0, y, 16, 9), [
        target(q_live("pv_ac", "power_w"), "A"), target(q_mppt_sum(), "B"), target(q_live("house", "power_w"), "C"),
        target(q_live("grid", "power_w", ' and r.phase == "total"'), "D"), target(q_live("battery_dc", "power_w"), "E"),
        target(q_live("inverter_ac", "output_w"), "F")], "watt",
        "AC- und DC-Werte getrennt beschriftet; Batterie DC und SUN AC werden nicht verrechnet.",
        overrides_by_ref(flow), TS_OPTS, TS_LINE, time_from="24h"))
    p.append(panel("timeseries", "SmartShunt: SoC & Spannung", (16, y, 8, 9), [
        target(q_live("battery_dc", "soc_pct"), "A"), target(q_live("battery_dc", "voltage_v"), "B")], "percent",
        "DC · Quelle: SmartShunt 290", overrides_by_ref([("A", "SoC", COLOR["soc"]), ("B", "Spannung", COLOR["battery"])]) + [
            {"matcher": {"id": "byFrameRefID", "options": "B"}, "properties": [{"id": "unit", "value": "volt"}, {"id": "custom.axisPlacement", "value": "right"}]}],
        TS_OPTS, TS_LINE, time_from="24h"))
    y += 9

    main = ["pv_kwh", "house_kwh", "grid_import_kwh", "grid_export_kwh"]
    dcac = ["battery_dc_charge_kwh", "battery_dc_discharge_kwh", "inverter_ac_output_kwh", "conversion_diff_kwh"]
    sources = ["pv_hoymiles_kwh", "pv_mppt1_kwh", "pv_mppt2_kwh"]
    p.append(row("Tag · Tagesbilanzen im gewählten Zeitraum (Measurement energy_day)", y)); y += 1
    p.append(bars("Tageswerte (kWh)", (0, y, 16, 9), q_energy(main), main, "kwatth",
                  "Je Tag 00:00–24:00 Europe/Berlin, identisch mit der Tagesbilanz der App."))
    p.append(panel("stat", "Summe im Zeitraum (kWh)", (16, y, 8, 9), [target(q_sums(main + dcac[:3]))], "kwatth",
                   "Summen der Tagesbilanzen; DC (SmartShunt) und AC (SUN) getrennt.", overrides_by_name(main + dcac[:3]),
                   {**STAT_OPTS, "graphMode": "none", "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}},
                   {"decimals": 1}))
    y += 9
    p.append(panel("timeseries", "Autarkie & Eigenverbrauch je Tag (%)", (0, y, 12, 8),
                   [target(q_energy(["autarky_pct", "self_consumption_pct"]))], "percent",
                   "Autarkie = (Haus − Netzbezug) / Haus · Eigenverbrauch = lokal genutzter PV-Anteil",
                   overrides_by_name(["autarky_pct", "self_consumption_pct"]), TS_OPTS,
                   {**TS_LINE, "min": 0, "max": 100}))
    p.append(bars("PV-Ertrag je Quelle und Tag (kWh)", (12, y, 12, 8), q_energy(sources), sources, "kwatth",
                  "Hoymiles = AC, MPPT 1/2 = DC; Werte ab Umstellung je Quelle gespeichert.", "normal"))
    y += 8

    p.append(row("Woche", y)); y += 1
    p.append(bars("Wochensummen Energie (kWh)", (0, y, 12, 8), q_energy(main, "1w"), main, "kwatth", "Woche Mo–So, Europe/Berlin."))
    p.append(bars("Wochensummen Batterie DC & SUN AC (kWh)", (12, y, 12, 8), q_energy(dcac, "1w"), dcac, "kwatth",
                  "SmartShunt DC und Trucki/SUN AC getrennt; die Wandlungsdifferenz wird nur angezeigt, nie verrechnet."))
    y += 8

    p.append(row("Monat", y)); y += 1
    p.append(bars("Monatssummen Energie (kWh)", (0, y, 12, 8), q_energy(main, "1mo"), main, "kwatth", "Monat-für-Monat-Vergleich."))
    p.append(bars("Autarkie & Eigenverbrauch je Monat (%)", (12, y, 12, 8), q_ratios("1mo"), ["autarky_pct", "self_consumption_pct"],
                  "percent", "Aus Monatssummen berechnet, nicht als Mittel der Tagesprozente."))
    y += 8
    spec = ["specific_yield_kwh_kwp", "yield_hoymiles", "yield_mppt1", "yield_mppt2"]
    spec_over = overrides_by_name(["specific_yield_kwh_kwp"]) + [
        {"matcher": {"id": "byName", "options": n}, "properties": [{"id": "displayName", "value": lbl}, {"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
        for n, lbl, c in [("yield_hoymiles", "Hoymiles (1,5 kWp)", COLOR["pv_ac"]), ("yield_mppt1", "MPPT 1 (1,7 kWp)", COLOR["mppt1"]), ("yield_mppt2", "MPPT 2 (1,78 kWp)", COLOR["mppt2"])]]
    p.append(panel("barchart", "Spezifischer Ertrag je Monat (kWh/kWp)", (0, y, 12, 8), [target(q_specific("1mo"))], "short",
                   "PV-Ertrag geteilt durch die hinterlegte Nennleistung (gesamt 4,98 kWp).", spec_over,
                   {**BAR_OPTS, "xField": "_time"}, {"decimals": 1}))
    p.append(bars("Batterie DC & SUN AC je Monat (kWh)", (12, y, 12, 8), q_energy(dcac, "1mo"), dcac, "kwatth",
                  "Wandlungsdifferenz = SmartShunt-DC-Entladung − SUN-AC-Ausgang (nur Anzeige)."))
    y += 8
    p.append(bars("Batterie-Vollzyklen je Monat", (0, y, 12, 8), q_energy(["battery_full_cycles"], "1mo"), ["battery_full_cycles"], "short",
                  "Entladene SmartShunt-Energie / hinterlegte nutzbare Akkukapazität."))
    p.append(bars("PV-Ertrag: Veränderung ggü. Vormonat (kWh)", (12, y, 12, 8),
                  q_energy(["pv_kwh"], "1mo", extra_pipes=['  |> difference(columns: ["pv_kwh"])']), ["pv_kwh"], "kwatth",
                  "Positiv = mehr Ertrag als im Vormonat."))
    y += 8

    p.append(row("Jahr", y)); y += 1
    p.append(bars("Jahressummen Energie (kWh)", (0, y, 12, 8), q_energy(main + ["pv_hoymiles_kwh", "pv_mppt1_kwh", "pv_mppt2_kwh"], "1y"),
                  main + sources, "kwatth", "Kalenderjahre, Europe/Berlin."))
    p.append(bars("Autarkie & Eigenverbrauch je Jahr (%)", (12, y, 12, 8), q_ratios("1y"), ["autarky_pct", "self_consumption_pct"],
                  "percent", "Aus Jahressummen berechnet."))
    y += 8
    p.append(panel("barchart", "Jahr gegen Vorjahr · PV-Ertrag je Monat (kWh)", (0, y, 24, 8), [target(q_year_compare())], "kwatth",
                   "Feste Spanne: Vorjahr und laufendes Jahr, unabhängig vom Zeitfilter.", [],
                   {**BAR_OPTS, "xField": "Monat", "xTickLabelRotation": 0}, {"decimals": 1}))
    y += 8

    p.append(row("Rangliste · abgeschlossene Tage im Zeitraum", y)); y += 1
    rank_over = [{"matcher": {"id": "byName", "options": n}, "properties": [{"id": "displayName", "value": lbl}, {"id": "unit", "value": u}, {"id": "decimals", "value": d}]}
                 for n, lbl, u, d in [("_time", "Tag", "time:DD.MM.YYYY", 0), ("pv_kwh", "PV-Ertrag", "kwatth", 2),
                                      ("house_kwh", "Hausverbrauch", "kwatth", 2), ("autarky_pct", "Autarkie", "percent", 1)]]
    p.append(panel("table", "Stärkste Tage (PV)", (0, y, 12, 7), [target(q_ranking(True))], None, "Top 5 nach PV-Ertrag.", rank_over, TABLE_OPTS))
    p.append(panel("table", "Schwächste Tage (PV)", (12, y, 12, 7), [target(q_ranking(False))], None, "Flop 5 nach PV-Ertrag.", rank_over, TABLE_OPTS))
    return dashboard("Solar Lokal – Übersicht & Langzeit", "solar-lokal", ["solar", "energie", "langzeit"], p,
                     {"from": "now-1y", "to": "now"}, "1m", [{"title": "Geräte-Detail", "type": "dashboards", "tags": ["detail"], "asDropdown": True, "icon": "apps"}])


# ---------- Geräte-Detail: je Gerät ein Abschnitt; kombiniert (alle) und je Gerät als eigenes Dashboard ----------
TOTAL = ' and r.phase == "total"'
NOT_TOTAL = ' and r.phase != "total"'
ONLINE_MAP = [{"type": "value", "options": {
    "1": {"text": "online", "color": "#34D399", "index": 0}, "0": {"text": "offline", "color": "#F87171", "index": 1}}}]
ONOFF_MAP = [{"type": "value", "options": {
    "1": {"text": "an", "color": "#34D399", "index": 0}, "0": {"text": "aus", "color": "#475569", "index": 1}}}]
MPPT_STATE_MAP = [{"type": "value", "options": {name: {"text": name, "color": color, "index": i} for i, (name, color) in enumerate([
    ("Bulk", "#F59E0B"), ("Absorption", "#FACC15"), ("Float", "#34D399"), ("Storage", "#22D3EE"), ("Equalize", "#A78BFA"),
    ("Auto-equalize", "#A78BFA"), ("Ext. control", "#818CF8"), ("Wakeup", "#94A3B8"), ("Low Power", "#64748B"),
    ("Off", "#475569"), ("Fault", "#F87171")])}}]
TIMELINE_OPTS = {"showValue": "never", "mergeValues": True, "alignValue": "left", "rowHeight": 0.8,
                 "legend": {"showLegend": False, "displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "single", "sort": "none"}}
TIMELINE_DEFAULTS = {"custom": {"fillOpacity": 75, "lineWidth": 0}, "color": {"mode": "thresholds"},
                     "thresholds": {"mode": "absolute", "steps": [{"color": "#F87171", "value": None}, {"color": "#34D399", "value": 1}]}}
BARGAUGE_OPTS = {"orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True, "valueMode": "color",
                 "namePlacement": "auto", "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}}
DEVICE_LINKS = [
    {"title": "Gerät wählen", "type": "dashboards", "tags": ["solar-geraet"], "asDropdown": True, "icon": "apps", "keepTime": True, "includeVars": False},
    {"title": "Übersicht", "type": "dashboards", "tags": ["langzeit"], "asDropdown": True, "icon": "external link", "keepTime": False, "includeVars": False},
]


def q_status(measurement, field, extra="", flag=False):
    """1 = online bzw. Daten im Zeitfenster, 0 = offline/keine Daten (Flag-Feld oder reine Datenpräsenz)."""
    fn, test = ("max", "r._value > 0.0") if flag else ("count", "r._value > 0")
    return "\n".join([
        f'from(bucket: "{BUCKET}")', f"  |> {flux_range()}", f"  |> {field_filter(measurement, field, extra)}",
        "  |> group()", '  |> sort(columns: ["_time"])',
        f"  |> aggregateWindow(every: v.windowPeriod, fn: {fn}, createEmpty: true)",
        f"  |> map(fn: (r) => ({{_time: r._time, _value: if exists r._value and {test} then 1 else 0}}))",
    ])


def q_util(measurement, tag=None, last=False):
    """Auslastung in % = Leistung / hinterlegte Nennleistung (peak_w), optional je Tag (z. B. mppt)."""
    group_cols = f'"{tag}"' if tag else ""
    keep_cols = '"_time", "_value"' + (f', "{tag}"' if tag else "")
    lines = [
        f'from(bucket: "{BUCKET}")', f"  |> {flux_range()}", f"  |> {field_filter(measurement, ['power_w', 'peak_w'])}",
        "  |> aggregateWindow(every: v.windowPeriod, fn: mean, createEmpty: false)",
        f"  |> group(columns: [{group_cols}])",
        '  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")', '  |> sort(columns: ["_time"])',
        "  |> map(fn: (r) => ({r with _value: if exists r.power_w and exists r.peak_w and r.peak_w > 0.0 then r.power_w / r.peak_w * 100.0 else 0.0}))",
        f"  |> keep(columns: [{keep_cols}])",
    ]
    return "\n".join(lines + (["  |> last()"] if last else []))


def label_name(tag):
    return {"displayName": "${__field.labels." + tag + "}"}


def ts(title, pos, targets, unit, description, overrides=None, extra=None):
    return panel("timeseries", title, pos, targets, unit, description, overrides, TS_OPTS, {**TS_LINE, **(extra or {})})


def gauge(title, pos, query, description, color):
    return panel("gauge", title, pos, [target(query)], "percent", description, options=GAUGE_OPTS,
                 defaults={"min": 0, "max": 100, "decimals": 0, "color": {"mode": "fixed", "fixedColor": color}})


def bargauge(title, pos, query, unit, description, color, extra=None):
    return panel("bargauge", title, pos, [target(query)], unit, description, options=BARGAUGE_OPTS,
                 defaults={"decimals": 2, "min": 0, "color": {"mode": "fixed", "fixedColor": color}, **(extra or {})})


def timeline(title, pos, targets, description, mappings, names=(), extra=None, overrides=()):
    over = [{"matcher": {"id": "byFrameRefID", "options": ref}, "properties": [{"id": "displayName", "value": label}]} for ref, label in names]
    return panel("state-timeline", title, pos, targets, None, description, over + list(overrides), TIMELINE_OPTS,
                 {**TIMELINE_DEFAULTS, "mappings": mappings, **(extra or {})})


def sec_shelly(y):
    p, src, ph = [row("Shelly Pro 3EM · Netz (AC)", y)], "AC · Quelle: Shelly Pro 3EM", label_name("phase")
    y += 1
    p.append(ts("Leistung pro Phase (W)", (0, y, 12, 8), [target(q_live("grid", "power_w", NOT_TOTAL, "phase"))], "watt", src, extra=ph))
    p.append(ts("Spannung pro Phase (V)", (12, y, 12, 8), [target(q_live("grid", "voltage_v", NOT_TOTAL, "phase"))], "volt", src, extra=ph))
    y += 8
    p.append(ts("Strom pro Phase (A)", (0, y, 8, 8), [target(q_live("grid", "current_a", NOT_TOTAL, "phase"))], "amp", src, extra={**ph, "decimals": 2}))
    p.append(ts("Leistungsfaktor pro Phase", (8, y, 8, 8), [target(q_live("grid", "pf", NOT_TOTAL, "phase"))], "none",
                "cos φ · 1 = reine Wirkleistung · Quelle: Shelly Pro 3EM", extra={**ph, "decimals": 2, "min": -1, "max": 1}))
    p.append(ts("Bezug & Einspeisung (W)", (16, y, 8, 8), [target(q_live("grid", "import_w", TOTAL), "A"), target(q_live("grid", "export_w", TOTAL), "B")],
                "watt", "AC · Summe aller Phasen, nach Richtung getrennt", overrides_by_ref([("A", "Netzbezug", COLOR["grid"]), ("B", "Einspeisung", COLOR["export"])])))
    return p, y + 8


def sec_hoymiles(y):
    p, src, ch = [row("Hoymiles HM-1500 (AhoyDTU)", y)], "DC-Moduleingänge · Quelle: AhoyDTU", {"displayName": "CH${__field.labels.channel}"}
    y += 1
    p.append(ts("Leistung pro Kanal CH1–CH4 (W)", (0, y, 12, 8), [target(q_live("pv_ac_module", "power_w", keep_tag="channel"))], "watt", src, extra=ch))
    p.append(ts("Gesamtleistung AC (W)", (12, y, 8, 8), [target(q_live("pv_ac", "power_w"))], "watt", "AC · Quelle: Hoymiles HM-1500",
                overrides_by_ref([("A", "Hoymiles AC", COLOR["pv_ac"])])))
    p.append(gauge("Leistungslimit (%)", (20, y, 4, 8), q_live("pv_ac", "limit_pct", last=True), "Quelle: AhoyDTU", COLOR["pv_ac"]))
    y += 8
    p.append(ts("Spannung pro Kanal (V)", (0, y, 8, 8), [target(q_live("pv_ac_module", "voltage_v", keep_tag="channel"))], "volt", src, extra=ch))
    p.append(ts("Strom pro Kanal (A)", (8, y, 8, 8), [target(q_live("pv_ac_module", "current_a", keep_tag="channel"))], "amp", src, extra={**ch, "decimals": 2}))
    p.append(bargauge("Tagesertrag je Kanal (kWh)", (16, y, 4, 8), q_live("pv_ac_module", "yield_day_kwh", keep_tag="channel", last=True), "kwatth",
                      "Quelle: AhoyDTU (YieldDay je Kanal)", COLOR["pv_ac"], ch))
    p.append(gauge("Auslastung (%)", (20, y, 4, 8), q_util("pv_ac", last=True), "AC-Leistung / Nennleistung 1.500 W", COLOR["pv_ac"]))
    return p, y + 8


def sec_victron(y):
    p, src, mp = [row("Victron SmartSolar MPPT (DC)", y)], "DC · Quelle: Victron MPPT", label_name("mppt")
    y += 1
    p.append(ts("PV-Leistung pro MPPT (W)", (0, y, 12, 8), [target(q_live("pv_dc", "power_w", keep_tag="mppt"))], "watt", src, extra=mp))
    p.append(ts("PV-Spannung pro MPPT (V)", (12, y, 12, 8), [target(q_live("pv_dc", "pv_voltage_v", keep_tag="mppt"))], "volt", src, extra=mp))
    y += 8
    p.append(timeline("Ladephase je MPPT", (0, y, 24, 5), [target(q_live("pv_dc", "state", keep_tag="mppt", fn="last"))],
                      "Bulk → Absorption → Float · Quelle: Victron MPPT (State)", MPPT_STATE_MAP, extra=mp))
    y += 5
    p.append(ts("Batteriespannung je MPPT (V)", (0, y, 10, 8), [target(q_live("pv_dc", "battery_voltage_v", keep_tag="mppt"))], "volt",
                "DC · am Laderegler gemessen; maßgeblich für die Batterie bleibt der SmartShunt", extra={**mp, "decimals": 2}))
    p.append(ts("Auslastung je MPPT (%)", (10, y, 8, 8), [target(q_util("pv_dc", "mppt"))], "percent",
                "PV-Leistung / Nennleistung (MPPT 1: 1.700 W · MPPT 2: 1.780 W)", extra={**mp, "min": 0, "max": 100}))
    p.append(bargauge("Tagesertrag je MPPT (kWh)", (18, y, 6, 8), q_live("pv_dc", "yield_today_kwh", keep_tag="mppt", last=True), "kwatth",
                      "Quelle: Victron MPPT (Yield today)", COLOR["mppt1"], mp))
    return p, y + 8


def sec_smartshunt(y):
    p, src = [row("SmartShunt 290 · Batterie (DC)", y)], "DC · Quelle: SmartShunt 290"
    y += 1
    amp_right = {"matcher": {"id": "byFrameRefID", "options": "B"}, "properties": [{"id": "unit", "value": "amp"}, {"id": "custom.axisPlacement", "value": "right"}]}
    p.append(ts("Spannung & Strom", (0, y, 12, 8), [target(q_live("battery_dc", "voltage_v"), "A"), target(q_live("battery_dc", "current_a"), "B")], "volt",
                f"{src} · Strom rechts (+ Laden / − Entladen)", overrides_by_ref([("A", "Spannung", COLOR["battery"]), ("B", "Strom", COLOR["soc"])]) + [amp_right],
                extra={"decimals": 2}))
    p.append(ts("Laden & Entladen (W)", (12, y, 12, 8), [target(q_live("battery_dc", "charge_w"), "A"), target(q_live("battery_dc", "discharge_w"), "B")], "watt",
                src, overrides_by_ref([("A", "Laden", COLOR["battery"]), ("B", "Entladen", "#0E7490")])))
    y += 8
    p.append(gauge("SoC (%)", (0, y, 6, 6), q_live("battery_dc", "soc_pct", last=True), src, COLOR["battery"]))
    p.append(stat("Restlaufzeit", (6, y, 6, 6), q_live("battery_dc", "time_to_go_s", last=True), "s", COLOR["battery"],
                  "Bei aktueller Entladung · leer beim Laden · Quelle: SmartShunt (TimeToGo)", None))
    p.append(stat("Entnommene Ah", (12, y, 6, 6), q_live("battery_dc", "consumed_ah", last=True), "amph", "#0E7490",
                  "Seit der letzten Vollladung · Quelle: SmartShunt (ConsumedAmphours)", None, decimals=1))
    p.append(timeline("Daten verfügbar", (18, y, 6, 6), [target(q_status("battery_dc", "available", flag=True))],
                      "online = aktuelle SmartShunt-Werte · offline = veraltet oder nicht erreichbar", ONLINE_MAP, names=[("A", "SmartShunt")]))
    return p, y + 6


def sec_trucki(y):
    p, src = [row("Trucki2Shelly / SUN-2000 (AC)", y)], "AC · Quelle: Trucki/SUN-2000"
    y += 1

    def dashed(ref):
        return {"matcher": {"id": "byFrameRefID", "options": ref}, "properties": [
            {"id": "custom.lineStyle", "value": {"fill": "dash", "dash": [6, 4]}}, {"id": "custom.fillOpacity", "value": 0}]}

    p.append(ts("Sollwert gegen Istwert (W)", (0, y, 16, 8), [
        target(q_live("inverter_ac", "output_w"), "A"), target(q_live("inverter_ac", "ac_setpoint_w"), "B"), target(q_live("inverter_ac", "target_w"), "C"),
        target(q_live("inverter_ac", "min_power_w"), "D"), target(q_live("inverter_ac", "max_power_w"), "E")], "watt",
        f"{src} · Ist = gemessener AC-Ausgang · Sollwert = an den SUN gesendet · Ziel = Regelziel · gestrichelt = eingestellte Grenzen · fehlt bei offline",
        overrides_by_ref([("A", "Ist (AC-Ausgang)", COLOR["sun"]), ("B", "Sollwert", "#E879F9"), ("C", "Ziel", "#F0ABFC"),
                          ("D", "Grenze min", "#64748B"), ("E", "Grenze max", "#94A3B8")]) + [dashed("D"), dashed("E")]))
    online_map = {"matcher": {"id": "byFrameRefID", "options": "A"}, "properties": [{"id": "mappings", "value": ONLINE_MAP}]}
    p.append(timeline("Status", (16, y, 8, 8), [target(q_status("inverter_ac", "online", flag=True), "A"),
                                                target(q_status("inverter_ac", "ac_output", flag=True), "B"),
                                                target(q_status("inverter_ac", "zepc", flag=True), "C")],
                      "Online = Trucki erreichbar · AC-Ausgang = SUN speist ein · Nulleinspeisung = Regelung aktiv (ZEPC)", ONOFF_MAP,
                      names=[("A", "Online"), ("B", "AC-Ausgang"), ("C", "Nulleinspeisung")], overrides=[online_map]))
    y += 8
    p.append(ts("Trucki-Eingangsspannung VBAT (V)", (0, y, 8, 6), [target(q_live("inverter_ac", "vbat_v"))], "volt",
                "Trucki-eigene Messung, nicht maßgeblich für die Batterie (maßgeblich: SmartShunt).", overrides_by_ref([("A", "VBAT (Trucki)", COLOR["sun"])])))
    p.append(stat("Temperatur (°C)", (8, y, 4, 6), q_live("inverter_ac", "temperature_c"), "celsius", COLOR["sun"], "Quelle: Trucki2Shelly", None))
    p.append(stat("Tagesenergie (kWh)", (12, y, 6, 6), q_live("inverter_ac", "day_energy_kwh", last=True), "kwatth", COLOR["sun"],
                  "AC-Energie heute · Quelle: Trucki/SUN-2000", None, decimals=2))
    p.append(stat("Gesamtenergie (kWh)", (18, y, 6, 6), q_live("inverter_ac", "total_energy_kwh", last=True), "kwatth", COLOR["sun"],
                  "Zählerstand seit Inbetriebnahme · Quelle: Trucki/SUN-2000", None, decimals=1))
    return p, y + 6


# Schlüssel = Tag `source` in InfluxDB; Status-Abfrage je Gerät für die Zeitleiste online/offline
DEVICES = [
    ("shelly", "Shelly Pro 3EM", sec_shelly, q_status("grid", "online", TOTAL, flag=True)),
    ("hoymiles", "Hoymiles HM-1500", sec_hoymiles, q_status("pv_ac", "online", flag=True)),
    ("victron", "Victron MPPT", sec_victron, q_status("pv_dc", "online", flag=True)),
    ("smartshunt", "SmartShunt 290", sec_smartshunt, q_status("battery_dc", "available", flag=True)),
    ("trucki", "Trucki / SUN-2000", sec_trucki, q_status("inverter_ac", "online", flag=True)),
]


def sec_status(y, devices):
    p = [row("Status · online / offline", y)]
    y += 1
    h = 7 if len(devices) > 1 else 3
    refs = [chr(65 + i) for i in range(len(devices))]
    p.append(timeline("Geräte online / offline", (0, y, 24, h), [target(d[3], ref) for ref, d in zip(refs, devices)],
                      "online = Gerät meldet sich und liefert frische Werte (MQTT-Stand jünger als 2 min) · SmartShunt: aktuelle Werte · "
                      "Trucki: erreichbar. Läuft die App nicht (oder im Demo-Modus), erscheint alles offline.", ONLINE_MAP,
                      names=[(ref, d[1]) for ref, d in zip(refs, devices)]))
    return p, y + h


def devices_dashboard():
    p, y = sec_status(0, DEVICES)
    for device in DEVICES:
        part, y = device[2](y)
        p += part
    p.append(row("Autarkie & Eigenverbrauch (momentan)", y)); y += 1
    p.append(ts("Autarkie & Eigenverbrauch Verlauf (%)", (0, y, 24, 8), [
        target(q_live("system", "autarky_pct"), "A"), target(q_live("system", "self_consumption_pct"), "B")], "percent",
        "Momentanwerte · Quelle: App", overrides_by_ref([("A", "Autarkie", COLOR["export"]), ("B", "Eigenverbrauch", COLOR["self"])]),
        extra={"min": 0, "max": 100}))
    return dashboard("Solar Lokal – Geräte-Detail", "solar-geraete", ["solar", "geräte", "detail", "solar-geraet"], p,
                     {"from": "now-24h", "to": "now"}, "15s", DEVICE_LINKS)


def device_dashboard(device):
    key, label, build, _ = device
    p, y = sec_status(0, [device])
    part, _ = build(y)
    return dashboard(f"Solar Lokal – Gerät: {label}", f"solar-geraet-{key}", ["solar", "detail", "solar-geraet", key], p + part,
                     {"from": "now-24h", "to": "now"}, "15s", DEVICE_LINKS)


def dashboard(title, uid, tags, panels, time, refresh, links):
    plugins = sorted({p["type"] for p in panels if p["type"] != "row"})
    return {
        "__inputs": [{"name": "DS_INFLUXDB", "label": "InfluxDB (Solar)", "description": "InfluxDB-2-Datenquelle (Flux). Org=Solar Lokal, Bucket=solar.",
                      "type": "datasource", "pluginId": "influxdb", "pluginName": "InfluxDB"}],
        "__requires": [{"type": "datasource", "id": "influxdb", "name": "InfluxDB", "version": "1.0.0"},
                       {"type": "grafana", "id": "grafana", "name": "Grafana", "version": "10.0.0"}] +
                      [{"type": "panel", "id": t, "name": t, "version": ""} for t in plugins],
        "annotations": {"list": []}, "editable": True, "fiscalYearStartMonth": 0, "graphTooltip": 1, "id": None,
        "links": links, "liveNow": False, "refresh": refresh, "schemaVersion": 39, "style": "dark", "tags": tags,
        "templating": {"list": []}, "time": time, "timepicker": {}, "timezone": "browser", "title": title,
        "uid": uid, "version": 3, "weekStart": "monday", "panels": panels,
    }


OUTPUTS = [("solar-influxdb-dashboard.json", overview_dashboard), ("solar-devices-dashboard.json", devices_dashboard)] + [
    (f"solar-device-{d[0]}-dashboard.json", lambda d=d: device_dashboard(d)) for d in DEVICES]

if __name__ == "__main__":
    for name, build in OUTPUTS:
        (HERE / name).write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("geschrieben:", name)

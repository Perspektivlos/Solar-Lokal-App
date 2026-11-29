#!/usr/bin/env python3
"""Erzeugt beide Grafana-Dashboards (Flux, InfluxDB 2.x) aus einer Quelle.

Aufruf:  python3 generate_dashboards.py
Schreibt solar-influxdb-dashboard.json (Übersicht & Langzeit) und
solar-devices-dashboard.json (Geräte-Detail) in diesen Ordner.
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
        '  |> group(columns: ["_field"])', "  |> sum()", "  |> group()",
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


def stat(title, pos, query, unit, color, description, time_from="24h"):
    return panel("stat", title, pos, [target(query)], unit, description, options=STAT_OPTS,
                 defaults={"decimals": 0, "color": {"mode": "fixed", "fixedColor": color}}, time_from=time_from)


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


def devices_dashboard():
    p = []
    y = 0

    def by_label(tag):
        return {"displayName": "${__field.labels." + tag + "}"}

    p.append(row("Shelly Pro 3EM · Netz (AC)", y)); y += 1
    p.append(panel("timeseries", "Leistung pro Phase (W)", (0, y, 12, 8), [target(q_live("grid", "power_w", ' and r.phase != "total"', "phase"))],
                   "watt", "AC · Quelle: Shelly Pro 3EM", None, TS_OPTS, {**TS_LINE, **by_label("phase")}))
    p.append(panel("timeseries", "Spannung pro Phase (V)", (12, y, 12, 8), [target(q_live("grid", "voltage_v", ' and r.phase != "total"', "phase"))],
                   "volt", "AC · Quelle: Shelly Pro 3EM", None, TS_OPTS, {**TS_LINE, **by_label("phase")}))
    y += 8
    p.append(row("Hoymiles HM-1500 (AhoyDTU)", y)); y += 1
    p.append(panel("timeseries", "Leistung pro Kanal CH1–CH4 (W)", (0, y, 12, 8), [target(q_live("pv_ac_module", "power_w", keep_tag="channel"))],
                   "watt", "DC-Moduleingänge · Quelle: AhoyDTU", None, TS_OPTS, {**TS_LINE, "displayName": "CH${__field.labels.channel}"}))
    p.append(panel("timeseries", "Gesamtleistung AC (W)", (12, y, 8, 8), [target(q_live("pv_ac", "power_w"))], "watt",
                   "AC · Quelle: Hoymiles HM-1500", overrides_by_ref([("A", "Hoymiles AC", COLOR["pv_ac"])]), TS_OPTS, TS_LINE))
    p.append(panel("gauge", "Leistungslimit (%)", (20, y, 4, 8), [target(q_live("pv_ac", "limit_pct", last=True))], "percent",
                   "Quelle: AhoyDTU", options=GAUGE_OPTS, defaults={"min": 0, "max": 100, "decimals": 0, "color": {"mode": "fixed", "fixedColor": COLOR["pv_ac"]}}))
    y += 8
    p.append(row("Victron SmartSolar MPPT (DC)", y)); y += 1
    p.append(panel("timeseries", "PV-Leistung pro MPPT (W)", (0, y, 12, 8), [target(q_live("pv_dc", "power_w", keep_tag="mppt"))],
                   "watt", "DC · Quelle: Victron MPPT", None, TS_OPTS, {**TS_LINE, **by_label("mppt")}))
    p.append(panel("timeseries", "PV-Spannung pro MPPT (V)", (12, y, 12, 8), [target(q_live("pv_dc", "pv_voltage_v", keep_tag="mppt"))],
                   "volt", "DC · Quelle: Victron MPPT", None, TS_OPTS, {**TS_LINE, **by_label("mppt")}))
    y += 8
    p.append(row("Trucki2Shelly / SUN-2000 (AC) · Batterie-SoC aus SmartShunt", y)); y += 1
    p.append(panel("timeseries", "Trucki-Eingangsspannung VBAT (V)", (0, y, 8, 8), [target(q_live("inverter_ac", "vbat_v"))], "volt",
                   "Trucki-eigene Messung, nicht maßgeblich für die Batterie (maßgeblich: SmartShunt).",
                   overrides_by_ref([("A", "VBAT (Trucki)", COLOR["sun"])]), TS_OPTS, TS_LINE))
    p.append(panel("timeseries", "SUN AC-Ausgang (W)", (8, y, 8, 8), [target(q_live("inverter_ac", "output_w"))], "watt",
                   "AC · Quelle: Trucki/SUN-2000; fehlt bei offline (keine Ersatzwerte).",
                   overrides_by_ref([("A", "SUN AC-Ausgang", COLOR["sun"])]), TS_OPTS, TS_LINE))
    p.append(panel("gauge", "Batterie-SoC (SmartShunt)", (16, y, 4, 8), [target(q_live("battery_dc", "soc_pct", last=True))], "percent",
                   "DC · Quelle: SmartShunt 290", options=GAUGE_OPTS, defaults={"min": 0, "max": 100, "decimals": 0, "color": {"mode": "fixed", "fixedColor": COLOR["battery"]}}))
    p.append(stat("Trucki-Temperatur (°C)", (20, y, 4, 8), q_live("inverter_ac", "temperature_c"), "celsius", COLOR["sun"], "Quelle: Trucki2Shelly", None))
    y += 8
    p.append(row("Autarkie & Eigenverbrauch (momentan)", y)); y += 1
    p.append(panel("timeseries", "Autarkie & Eigenverbrauch Verlauf (%)", (0, y, 24, 8), [
        target(q_live("system", "autarky_pct"), "A"), target(q_live("system", "self_consumption_pct"), "B")], "percent",
        "Momentanwerte · Quelle: App", overrides_by_ref([("A", "Autarkie", COLOR["export"]), ("B", "Eigenverbrauch", COLOR["self"])]),
        TS_OPTS, {**TS_LINE, "min": 0, "max": 100}))
    return dashboard("Solar Lokal – Geräte-Detail", "solar-geraete", ["solar", "geräte", "detail"], p,
                     {"from": "now-24h", "to": "now"}, "15s", [{"title": "Übersicht", "type": "dashboards", "tags": ["solar"], "asDropdown": True, "icon": "external link"}])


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


if __name__ == "__main__":
    for name, build in (("solar-influxdb-dashboard.json", overview_dashboard), ("solar-devices-dashboard.json", devices_dashboard)):
        (HERE / name).write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("geschrieben:", name)

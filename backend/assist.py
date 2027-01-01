"""Lokale Auswertung ohne Netzwerk- oder Gerätezugriff."""
from collections import defaultdict, Counter
from datetime import datetime
from math import isfinite
from statistics import median
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
SOURCES = {**{f"pv_mppt{i}_w": f"MPPT {i}" for i in (1, 2)},
           **{f"hm_ch{i}_w": f"Hoymiles DC {i}" for i in range(1, 5)}}


def number(x):
    return x if type(x) in (float, int) and isfinite(x) else None


def extra_fields(data):
    t = data.get("trucki") or {}
    a = data.get("ahoy") or {}
    s = data.get("shelly") or {}
    return {
        "grid_valid": bool(s.get("online") and number(s.get("total_power")) is not None),
        "sun_ready": bool(t.get("online") and t.get("ac_output") and t.get("manual_mode_verified")),
        "sun_min": number(t.get("min_power_w")),
        "sun_target": number(t.get("target_w")),
        **{f"hm_ch{c['ch']}_w": number(c.get("measured_dc_w"))
           for c in a.get("channels") or [] if a.get("online") and c.get("ch") in range(1, 5)},
    }


def age(row, now):
    try:
        return (now - datetime.fromisoformat(row["ts"])).total_seconds()
    except (ValueError, KeyError, TypeError):
        return None


def evaluate(row, now):
    reasons = []
    seconds = age(row, now)
    if seconds is None or not 0 <= seconds <= 120:
        reasons.append("Messzeit fehlt, liegt in der Zukunft oder ist älter als 120 s")
    if row.get("demo") is not False:
        reasons.append("Keine bestätigten Anlagendaten")
    if row.get("sun_ready") is not True:
        reasons.append("SUN-Ausgang, manueller Betrieb oder Parameter unbestätigt")
    if row.get("smartshunt_status") != "current":
        reasons.append("SmartShunt nicht aktuell")
    ac, grid, target, lo, hi = (number(row.get(k)) for k in (
        "trucki_ac_output_w", "grid_power", "sun_target", "sun_min", "trucki_max_w"))
    if grid is None or not row.get("grid_valid"):
        reasons.append("Netzmessung fehlt")
    if ac is None or ac < 0:
        reasons.append("ACDISPLAY fehlt oder ungültig")
    if None in (target, lo, hi) or not 0 <= lo < hi or hi < 100:
        reasons.append("Ziel oder Leistungsgrenzen ungültig")
    elif ac is not None and ac > hi:
        reasons.append("ACDISPLAY über Leistungsgrenze")
    notes = ["Hoymiles-Messwert fehlt"] if number(row.get("pv_hoymiles_w")) is None else []
    delta = grid - target if grid is not None and target is not None and row.get("grid_valid") else None
    proposal = None
    if not reasons:
        proposal = max(lo, min(hi, ac + delta))
        if proposal != ac + delta:
            notes.append("Auf Gerätegrenze begrenzt")
    return dict(rule="SUN v1", ts=row.get("ts"), delta_w=delta, output_w=ac,
                target_w=proposal, blocked=reasons, notes=notes)


def hourly(rows):
    buckets = defaultdict(list)
    for r in rows:
        if r.get("demo") is not False:
            continue
        hour = datetime.fromisoformat(r["ts"]).astimezone(BERLIN).hour
        for key in SOURCES:
            x = number(r.get(key))
            if x is not None and x >= 0:
                buckets[key, hour].append(x)
    return {k: median(v) for k, v in buckets.items() if len(v) >= 3}


def compare(today, previous):
    result = []
    for key, name in SOURCES.items():
        pairs = []
        for h in range(24):
            value = today.get((key, h))
            refs = [day[key, h] for day in previous if (key, h) in day]
            if value is not None and len(refs) >= 3 and median(refs) > 0:
                pairs.append((value, median(refs)))
        result.append(dict(name=name, hours=len(pairs), change_pct=round(
            100 * (sum(v for v, _ in pairs) / sum(b for _, b in pairs) - 1), 1) if pairs else None))
    return result


def windows(rows, watts, minutes, locked):
    """Only contiguous measured export with verified inactive ZEPC."""
    if locked:
        return []
    result = []
    start = end = None
    for row in [*rows, None]:
        stamp = datetime.fromisoformat(row["ts"]) if row else None
        valid = (row and row.get("demo") is False and row.get("sun_ready") is True
                 and row.get("grid_valid") is True and number(row.get("grid_power")) is not None
                 and row["grid_power"] <= -watts)
        if start and (not valid or not 0 < (stamp-end).total_seconds() <= 45):
            if (end-start).total_seconds() >= minutes*60:
                result.append({"start":start.isoformat(), "end":end.isoformat()})
            start = end = None
        if valid:
            start = start or stamp
            end = stamp
    return result


def replay(rows):
    blocked = Counter()
    examples = {}
    valid = 0
    for row in rows:
        decision = evaluate(row, datetime.fromisoformat(row["ts"]))
        blocked.update(decision["blocked"])
        valid += int(not decision["blocked"])
        delta = 0 if decision["blocked"] else decision["target_w"] - decision["output_w"]
        trigger = "gesperrt" if decision["blocked"] else (
            "erhöhen" if delta > 0 else "senken" if delta < 0 else "halten")
        examples.setdefault(trigger, decision)
    return dict(total=len(rows), valid=valid, reasons=blocked, examples=examples)

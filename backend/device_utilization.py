"""Auslastung je Gerät pro Ortstag/Monat aus Snapshots (dauerhaft in `device_days`) plus Hinweise zu Über-/Unterauslastung."""
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from energy_balance import MAX_ENERGY_GAP_SECONDS, PV_PEAK_W
from verlauf import load_day_rows, samples_per_day

LIMIT_SHARE = 0.97        # ab 97 % der Grenze gilt ein Gerät als „an der Grenze"
LIMIT_HINT_MIN = 15       # Hinweis ab 15 min an der Grenze je Tag
LOW_LIGHT_KWH_KWP = 1.0   # darunter kein PV-Vergleich (bewölkt/Winter)
UNDER_SHARE = 0.6         # < 60 % des besten spezifischen Ertrags → Hinweis
NO_YIELD_KWH = 0.02
SUN_MIN_LIMIT_W = 100     # kleinere Trucki-Obergrenzen gelten als nicht in Watt gemeldet

DEVICES: List[Dict[str, Any]] = [
    {"key": "hoymiles", "label": "Hoymiles HM-1500", "field": "pv_hoymiles_w", "kind": "inverter", "nominal_w": PV_PEAK_W["hoymiles"], "nominal_label": "Nennleistung"},
    {"key": "mppt1", "label": "Victron MPPT 1", "field": "pv_mppt1_w", "kind": "mppt", "nominal_w": PV_PEAK_W["mppt1"], "nominal_label": "Modulleistung"},
    {"key": "mppt2", "label": "Victron MPPT 2", "field": "pv_mppt2_w", "kind": "mppt", "nominal_w": PV_PEAK_W["mppt2"], "nominal_label": "Modulleistung"},
    {"key": "sun", "label": "SUN-2000 (Trucki)", "field": "trucki_ac_output_w", "kind": "sun", "nominal_w": None, "nominal_label": "Obergrenze (Trucki)"},
]
LABELS = {d["key"]: d["label"] for d in DEVICES}
PV_KEYS = ("hoymiles", "mppt1", "mppt2")
FIELDS = ("ts", "pv_hoymiles_w", "pv_mppt1_w", "pv_mppt2_w", "trucki_ac_output_w", "trucki_max_w")


def _num(value: Any) -> Optional[float]:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _de(value: float, digits: int = 0) -> str:
    text = f"{value:,.{digits}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def _duration(minutes: float) -> str:
    minutes = int(round(minutes))
    return f"{minutes // 60} h {minutes % 60:02d} min" if minutes >= 60 else f"{minutes} min"


def _sun_limit(rows: List[Dict[str, Any]], peak: Optional[float]) -> Dict[str, Any]:
    """Wirksame Trucki-Obergrenze; unplausibel, wenn die gemessene Spitze sie deutlich übersteigt."""
    reported = max((v for v in (_num(r.get("trucki_max_w")) for r in rows) if v and v > 0), default=None)
    valid = reported is not None and reported >= SUN_MIN_LIMIT_W and (peak is None or peak <= reported * 1.05)
    return {"limit_w": reported if valid else None, "reported_limit_w": reported}


def summarize_devices(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """kWh, Spitze, Spitzenauslastung, Volllaststunden und Minuten an der Grenze je Gerät (Trapez, Lücken > 600 s zählen nicht)."""
    out: Dict[str, Dict[str, Any]] = {}
    for dev in DEVICES:
        field = dev["field"]
        values = [v for v in (_num(r.get(field)) for r in rows) if v is not None]
        peak = max((max(0.0, v) for v in values), default=None)
        extra = _sun_limit(rows, peak) if dev["kind"] == "sun" else {}
        nominal = extra["limit_w"] if dev["kind"] == "sun" else dev["nominal_w"]
        wh = seconds = limit_s = 0.0
        for previous, current in zip(rows, rows[1:]):
            try:
                step = (datetime.fromisoformat(current["ts"]) - datetime.fromisoformat(previous["ts"])).total_seconds()
            except (KeyError, TypeError, ValueError):
                continue
            a, b = _num(previous.get(field)), _num(current.get(field))
            if step <= 0 or step > MAX_ENERGY_GAP_SECONDS or a is None or b is None:
                continue
            a, b = max(0.0, a), max(0.0, b)
            wh += (a + b) / 2.0 * step / 3600.0
            seconds += step
            if nominal and min(a, b) >= LIMIT_SHARE * nominal:
                limit_s += step
        if seconds <= 0:
            out[dev["key"]] = {"measured": False, **extra}
            continue
        kwh = wh / 1000.0
        out[dev["key"]] = {
            "measured": True,
            "kwh": round(kwh, 3),
            "peak_w": round(peak, 1) if peak is not None else None,
            "nominal_w": nominal,
            "peak_pct": round(peak / nominal * 100, 1) if nominal and peak is not None else None,
            "full_load_h": round(kwh / (nominal / 1000.0), 2) if nominal else None,
            "limit_min": round(limit_s / 60.0, 1) if nominal else None,
            "measured_h": round(seconds / 3600.0, 2),
            **extra,
        }
    return out


def _limit_hint(dev: Dict[str, Any], d: Dict[str, Any]) -> Dict[str, Any]:
    span, limit = _duration(d["limit_min"]), _de(d["nominal_w"])
    text = {
        "inverter": f"lief {span} an der Nennleistung (≥ 97 % von {limit} W) – die Module liefern mehr, als der Wechselrichter umsetzt (Abregelung).",
        "mppt": f"lag {span} bei ≥ 97 % der Modulleistung ({limit} Wp) – der String arbeitet am Leistungsmaximum.",
        "sun": f"lief {span} an der eingestellten Obergrenze ({limit} W) – der Bedarf war höher; Obergrenze im Trucki prüfen.",
    }[dev["kind"]]
    severity = "info" if dev["kind"] == "mppt" else "warning"
    return {"device": dev["key"], "code": "limit", "severity": severity, "message": f"{dev['label']} {text}", "value": d["limit_min"]}


def day_hints(devices: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    hints: List[Dict[str, Any]] = []
    for dev in DEVICES:
        d = devices.get(dev["key"]) or {}
        if d.get("measured") and (d.get("limit_min") or 0) >= LIMIT_HINT_MIN:
            hints.append(_limit_hint(dev, d))
    sun = devices.get("sun") or {}
    if sun.get("measured") and sun.get("reported_limit_w") and not sun.get("limit_w"):
        hints.append({"device": "sun", "code": "limit_unknown", "severity": "info", "value": sun["reported_limit_w"],
                      "message": f"{LABELS['sun']}: gemeldete Obergrenze {_de(sun['reported_limit_w'])} W passt nicht zur gemessenen Spitze {_de(sun.get('peak_w') or 0)} W – Auslastung nicht bewertbar."})
    specific = {key: devices[key]["kwh"] / (PV_PEAK_W[key] / 1000.0) for key in PV_KEYS if (devices.get(key) or {}).get("measured")}
    if len(specific) < 2:
        return hints
    best_key = max(specific, key=specific.get)
    best = specific[best_key]
    if best < LOW_LIGHT_KWH_KWP:
        hints.append({"device": "pv", "code": "low_light", "severity": "info", "value": round(best, 2),
                      "message": f"Ertragsschwacher Tag (bestes Gerät {_de(best, 2)} kWh/kWp) – kein Ertragsvergleich der PV-Geräte."})
        return hints
    for key, value in specific.items():
        if key == best_key:
            continue
        if devices[key]["kwh"] < NO_YIELD_KWH:
            hints.append({"device": key, "code": "no_yield", "severity": "critical", "value": 0,
                          "message": f"{LABELS[key]} lieferte keinen Ertrag, obwohl {LABELS[best_key]} {_de(best, 2)} kWh/kWp erreichte – Gerät, Sicherung und Verkabelung prüfen."})
        elif value < UNDER_SHARE * best:
            share = value / best * 100
            hints.append({"device": key, "code": "under_yield", "severity": "warning", "value": round(share, 1),
                          "message": f"{LABELS[key]} lieferte nur {_de(share)} % des spezifischen Ertrags von {LABELS[best_key]} ({_de(value, 2)} statt {_de(best, 2)} kWh/kWp) – Verschattung, Verschmutzung oder Störung prüfen."})
    return hints


_MONTH_TEXT = {
    "limit": "an der Leistungsgrenze",
    "under_yield": "mit unterdurchschnittlichem Ertrag",
    "no_yield": "ohne Ertrag",
    "limit_unknown": "mit nicht bewertbarer Obergrenze",
}
_RANK = {"info": 0, "warning": 1, "critical": 2}


def month_summary(days: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Monatssumme je Gerät aus Tageswerten; Hinweise = Tage je Hinweisart."""
    devices: Dict[str, Dict[str, Any]] = {}
    for dev in DEVICES:
        rows = [d["devices"][dev["key"]] for d in days if (d["devices"].get(dev["key"]) or {}).get("measured")]
        if not rows:
            devices[dev["key"]] = {"measured": False, "days": 0}
            continue
        loads = [r["full_load_h"] for r in rows if r.get("full_load_h") is not None]
        limits = [r["limit_min"] for r in rows if r.get("limit_min") is not None]
        best = max(rows, key=lambda r: r.get("peak_pct") or -1)
        devices[dev["key"]] = {
            "measured": True,
            "days": len(rows),
            "kwh": round(sum(r["kwh"] for r in rows), 3),
            "peak_w": max((r["peak_w"] for r in rows if r.get("peak_w") is not None), default=None),
            "nominal_w": best.get("nominal_w"),
            "peak_pct": best.get("peak_pct"),
            "full_load_h": round(sum(loads), 2) if loads else None,
            "full_load_h_avg": round(sum(loads) / len(loads), 2) if loads else None,
            "limit_min": round(sum(limits), 1) if limits else None,
            "limit_days": sum(1 for m in limits if m >= LIMIT_HINT_MIN),
        }
    grouped: Dict[tuple, Dict[str, Any]] = {}
    low_light = 0
    for d in days:
        for hint in day_hints(d["devices"]):
            if hint["code"] == "low_light":
                low_light += 1
                continue
            g = grouped.setdefault((hint["device"], hint["code"]), {"device": hint["device"], "code": hint["code"], "severity": hint["severity"], "days": []})
            g["days"].append(d["date"])
            if _RANK[hint["severity"]] > _RANK[g["severity"]]:
                g["severity"] = hint["severity"]
    # Bezug je Hinweis = Tage, an denen das Gerät (bzw. ≥ 2 PV-Geräte für den Vergleich) Messwerte hatte
    pv_days = sum(1 for d in days if sum(1 for k in PV_KEYS if (d["devices"].get(k) or {}).get("measured")) >= 2)
    days_by = {key: v["days"] for key, v in devices.items()}
    hints = []
    for (key, code), g in grouped.items():
        message = f"{LABELS.get(key, key)}: an {len(g['days'])} von {days_by.get(key, pv_days)} Tagen {_MONTH_TEXT[code]}"
        if code == "limit" and devices.get(key, {}).get("limit_min"):
            message += f" (gesamt {_duration(devices[key]['limit_min'])})"
        hints.append({**g, "message": message + "."})
    if low_light:
        hints.append({"device": "pv", "code": "low_light", "severity": "info", "days": [],
                      "message": f"{low_light} von {pv_days} Tagen ertragsschwach – dort kein Ertragsvergleich der PV-Geräte."})
    hints.sort(key=lambda h: -_RANK[h["severity"]])
    return {"devices": devices, "hints": hints, "days_measured": len(days)}


_purge_state = {"done": False}


async def purge_empty_days(db) -> int:
    """Einmalige Migration: früher gespeicherte Tage ohne Messwerte (`measured` ≠ True) aus `device_days` entfernen.

    Tage mit echten Messwerten bleiben unangetastet; leere Tage werden beim nächsten Zugriff neu berechnet,
    solange ihre Messpunkte noch vorhanden sind (sonst bleiben sie leer, wie zuvor)."""
    if _purge_state["done"]:
        return 0
    result = await db.device_days.delete_many({"measured": {"$ne": True}})
    _purge_state["done"] = True
    return result.deleted_count


async def stored_days(db, first: date, last: date, first_safe: date, today: date) -> List[Dict[str, Any]]:
    """Abgeschlossene Ortstage aus `device_days`; fehlende (mit Messpunkten, nicht von der Aufbewahrung angeschnitten) berechnen.

    Dauerhaft gespeichert werden nur Tage mit Messwerten. Tage ohne Messwerte werden nicht abgelegt und bei jedem
    Zugriff neu berechnet, damit später importierte oder nachgelieferte Messpunkte (z. B. nach einer Datenlücke)
    berücksichtigt werden. Der laufende Tag (`today`) wird nie gespeichert."""
    await purge_empty_days(db)
    if first > last:
        return []
    query = {"_id": {"$gte": first.isoformat(), "$lte": last.isoformat()}}
    docs: Dict[str, Dict[str, Any]] = {}
    empty: List[str] = []
    async for doc in db.device_days.find(query):
        if doc.get("measured") is True:
            docs[doc["_id"]] = doc
        else:
            empty.append(doc["_id"])
    if empty:  # Altbestand ohne Messwerte (vor dem Fix gespeichert) verwerfen
        await db.device_days.delete_many({"_id": {"$in": empty}, "measured": {"$ne": True}})
    day = max(first, first_safe)
    end = min(last, today - timedelta(days=1))
    counts = await samples_per_day(db, day, end, FIELDS) if day <= end else {}
    while day <= end:
        key = day.isoformat()
        # Rebuild from source after late inserts. Retention must never shrink an archive.
        count, revision = counts.get(day, (0, None))
        cached = docs.get(key, {})
        if count and count >= cached.get("samples", 0) and revision != cached.get("revision"):
            rows = await load_day_rows(db, day, fields=FIELDS)
            devices = summarize_devices(rows)
            if any(v.get("measured") for v in devices.values()):
                doc = {"_id": key, "devices": devices, "samples": len(rows), "revision": revision, "measured": True, "stored_at": datetime.now(timezone.utc).isoformat()}
                await db.device_days.update_one({"_id": key}, {"$set": doc}, upsert=True)
                docs[key] = doc
            elif cached.get("revision") and len(rows) == count:
                # A correction can retract the last valid measurement.
                await db.device_days.delete_one({"_id": key, "revision": cached["revision"]})
                docs.pop(key, None)
        day += timedelta(days=1)
    return [{"date": k, "devices": v["devices"]} for k, v in sorted(docs.items())]

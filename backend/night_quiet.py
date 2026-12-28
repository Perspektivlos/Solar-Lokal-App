"""Nachtruhe für die AhoyDTU (reine Funktionen, keine App/DB-Abhängigkeit).

Die AhoyDTU der Anlage antwortet nachts weder per MQTT noch per HTTP. Seit der
Ausfallerkennung (v1.6.2) entstand dadurch jede Nacht der Alarm „Hoymiles / Ahoy
DTU nicht erreichbar“. Innerhalb des Nachtfensters bleibt die DTU als offline
(„Nachtruhe“) sichtbar, der Verbindungsalarm wird aber unterdrückt. Tagsüber wird
weiter alarmiert.

Konfiguration: ``config.alarms.ahoy_night`` (fehlende Felder → Standardwerte)::

    enabled            True     Nachtruhe aktiv
    mode               "sun"    "sun" = Sonnenuntergang → Sonnenaufgang (Standort aus config.location)
                                "fixed" = feste Uhrzeiten start → end
    before_sunset_min  30       Nachtruhe beginnt so viele Minuten VOR Sonnenuntergang
    after_sunrise_min  60       Nachtruhe endet so viele Minuten NACH Sonnenaufgang
    start / end        "21:00" / "07:00"  nur mode="fixed" (und Fallback bei Polartag/-nacht)
    timezone           "Europe/Berlin"
"""
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sun import sun_times, DEFAULT_LAT, DEFAULT_LON

DEFAULT_AHOY_NIGHT: Dict[str, Any] = {
    "enabled": True,
    "mode": "sun",
    "before_sunset_min": 30,
    "after_sunrise_min": 60,
    "start": "21:00",
    "end": "07:00",
    "timezone": "Europe/Berlin",
}

_MAX_OFFSET_MIN = 240  # Schutz vor Tippfehlern: höchstens 4 h vor/nach Sonnenstand


def ahoy_night_config(cfg: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Nachtruhe-Einstellungen aus der Gesamt-Config, ergänzt um Standardwerte."""
    alarms = (cfg or {}).get("alarms") or {}
    raw = alarms.get("ahoy_night")
    out = dict(DEFAULT_AHOY_NIGHT)
    if isinstance(raw, dict):
        out.update({k: v for k, v in raw.items() if k in DEFAULT_AHOY_NIGHT and v is not None})
    return out


def _tz(name: Any) -> ZoneInfo:
    try:
        return ZoneInfo(str(name))
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(DEFAULT_AHOY_NIGHT["timezone"])


def _offset_min(value: Any, default: int) -> int:
    try:
        v = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(-_MAX_OFFSET_MIN, min(_MAX_OFFSET_MIN, v))


def _hhmm(value: Any, default: str) -> time:
    for text in (value, default):
        try:
            hh, mm = str(text).strip().split(":")
            return time(int(hh), int(mm))
        except (TypeError, ValueError):
            continue
    return time(0, 0)


def _sun_bounds(day: date, tz: ZoneInfo, lat: float, lon: float, before: int, after: int) -> Optional[Tuple[datetime, datetime]]:
    """(Ende der Nachtruhe morgens, Beginn der Nachtruhe abends) für einen Ortstag."""
    st = sun_times(lat, lon, datetime.combine(day, time(12, 0), tzinfo=tz))
    if not st:
        return None
    sunrise, sunset = st
    return sunrise + timedelta(minutes=after), sunset - timedelta(minutes=before)


def _fixed_bounds(day: date, tz: ZoneInfo, start: time, end: time) -> Tuple[datetime, datetime]:
    return datetime.combine(day, end, tzinfo=tz), datetime.combine(day, start, tzinfo=tz)


def _window(now_local: datetime, bounds) -> Tuple[bool, datetime, datetime]:
    """Bestimmt aus Tagesgrenzen (morgens Ende, abends Beginn), ob *now* in der Nacht liegt.

    Rückgabe: (aktiv, Beginn, Ende) des laufenden bzw. nächsten Nachtfensters.
    """
    today = now_local.date()
    end_today, start_today = bounds(today)
    if end_today >= start_today:  # Tag kürzer als die Puffer → ganzer Tag Nachtruhe
        return True, datetime.combine(today, time(0, 0), tzinfo=now_local.tzinfo), datetime.combine(today + timedelta(days=1), time(0, 0), tzinfo=now_local.tzinfo)
    if now_local < end_today:
        return True, bounds(today - timedelta(days=1))[1], end_today
    if now_local >= start_today:
        return True, start_today, bounds(today + timedelta(days=1))[0]
    return False, start_today, bounds(today + timedelta(days=1))[0]


def ahoy_night_state(cfg: Optional[Dict[str, Any]], now: Optional[datetime] = None) -> Dict[str, Any]:
    """Zustand der AhoyDTU-Nachtruhe zum Zeitpunkt *now* (Standard: jetzt).

    ``active`` sagt, ob der Verbindungsalarm der DTU gerade unterdrückt wird;
    ``start``/``end`` beschreiben das laufende (aktiv) bzw. nächste Nachtfenster
    in Ortszeit (ISO-8601).
    """
    nc = ahoy_night_config(cfg)
    tz = _tz(nc.get("timezone"))
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now_local = now.astimezone(tz)
    if nc.get("enabled") is False:
        return {"enabled": False, "active": False, "mode": nc.get("mode"), "start": None, "end": None, "timezone": str(tz)}

    start_t = _hhmm(nc.get("start"), DEFAULT_AHOY_NIGHT["start"])
    end_t = _hhmm(nc.get("end"), DEFAULT_AHOY_NIGHT["end"])
    fixed = lambda d: _fixed_bounds(d, tz, start_t, end_t)  # noqa: E731
    mode = "fixed" if nc.get("mode") == "fixed" else "sun"

    if mode == "sun":
        loc = (cfg or {}).get("location") or {}
        try:
            lat = float(loc.get("lat", DEFAULT_LAT))
            lon = float(loc.get("lon", DEFAULT_LON))
        except (TypeError, ValueError):
            lat, lon = DEFAULT_LAT, DEFAULT_LON
        before = _offset_min(nc.get("before_sunset_min"), DEFAULT_AHOY_NIGHT["before_sunset_min"])
        after = _offset_min(nc.get("after_sunrise_min"), DEFAULT_AHOY_NIGHT["after_sunrise_min"])

        def bounds(d: date) -> Tuple[datetime, datetime]:
            # Polartag/-nacht: feste Uhrzeiten als Ersatz
            return _sun_bounds(d, tz, lat, lon, before, after) or fixed(d)
    else:
        bounds = fixed

    if mode == "fixed" and start_t == end_t:
        active, start, end = False, None, None  # leeres Fenster
    elif mode == "fixed" and start_t < end_t:
        # Fenster innerhalb eines Tages (z. B. 00:30–05:00)
        day = now_local.date()
        start = datetime.combine(day, start_t, tzinfo=tz)
        end = datetime.combine(day, end_t, tzinfo=tz)
        active = start <= now_local < end
        if now_local >= end:
            start, end = start + timedelta(days=1), end + timedelta(days=1)
    else:
        active, start, end = _window(now_local, bounds)
    iso = lambda d: d.astimezone(tz).isoformat(timespec="minutes") if d else None  # noqa: E731
    return {"enabled": True, "active": active, "mode": mode, "start": iso(start), "end": iso(end), "timezone": str(tz)}

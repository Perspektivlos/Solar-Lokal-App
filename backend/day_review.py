"""Hinweise aus chronologischen Rohwerten, unabhängig von den 5-Minuten-Mittelwerten."""
from datetime import datetime, timezone
from math import isfinite

from energy_balance import MAX_ENERGY_GAP_SECONDS
from verlauf import LOCAL_TZ, local_day_bounds


def _number(value):
    try:
        n = float(value)
        return n if isfinite(n) else None
    except (ValueError, TypeError):
        return None


def day_review(rows, day, now=None):
    start, end = local_day_bounds(day)
    stop = min(end, now or datetime.now(timezone.utc))
    previous = start
    peak = minimum = first = last = gap = None
    grid_seen = False

    def check_gap(ts):
        nonlocal gap
        seconds = (ts - previous).total_seconds()
        if seconds > MAX_ENERGY_GAP_SECONDS and (not gap or seconds > gap["seconds"]):
            gap = {"start": previous.isoformat(), "end": ts.isoformat(), "seconds": seconds}

    for row in rows:
        ts = datetime.fromisoformat(row["ts"]).astimezone(timezone.utc)
        if ts < start or ts >= end or ts > stop:
            continue
        check_gap(ts)
        previous = ts
        grid = _number(row.get("grid_power"))
        if grid is not None:
            grid_seen = True
            if grid > 0 and (not peak or grid > peak["watts"]):
                peak = {"ts": row["ts"], "watts": grid}
        if row.get("phase2_source") == "smartshunt" and row.get("smartshunt_status") not in ("stale", "unavailable"):
            soc = _number(row.get("smartshunt_soc_pct"))
            if soc is not None and 0 <= soc <= 100:
                last = {"ts": row["ts"], "pct": soc}
                first = first or last
                if not minimum or soc < minimum["pct"]:
                    minimum = last
    check_gap(stop)
    return {
        "grid_seen": grid_seen, "peak": peak, "gap": gap,
        "battery": {"first": first, "minimum": minimum, "last": last} if first else None,
        "gap_limit_s": MAX_ENERGY_GAP_SECONDS,
        "offset_change": start.astimezone(LOCAL_TZ).utcoffset() != end.astimezone(LOCAL_TZ).utcoffset(),
    }

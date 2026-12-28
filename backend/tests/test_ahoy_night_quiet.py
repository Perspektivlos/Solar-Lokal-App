"""Nachtruhe AhoyDTU: nachts kein Alarm „Hoymiles / Ahoy DTU nicht erreichbar“, tagsüber weiter Alarm."""
import asyncio
import importlib
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import collectors
import mqtt_client as mc
from alarms import evaluate_alarms
from night_quiet import DEFAULT_AHOY_NIGHT, ahoy_night_config, ahoy_night_state
from sun import sun_times

BERLIN = ZoneInfo("Europe/Berlin")
LOC = {"lat": 51.1657, "lon": 10.4515}


def _local(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=BERLIN)


def _cfg(**night):
    return {"location": dict(LOC), "alarms": {"ahoy_night": night} if night else {}}


def _sun(day):
    return sun_times(LOC["lat"], LOC["lon"], datetime.combine(day, datetime.min.time().replace(hour=12), tzinfo=BERLIN))


# ---------- Nachtfenster ----------

def test_default_is_sun_mode_with_buffers() -> None:
    nc = ahoy_night_config({})
    assert nc == DEFAULT_AHOY_NIGHT
    assert nc["enabled"] is True and nc["mode"] == "sun" and nc["timezone"] == "Europe/Berlin"
    assert nc["before_sunset_min"] == 30 and nc["after_sunrise_min"] == 60


def test_winter_night_and_day() -> None:
    assert ahoy_night_state(_cfg(), _local(2026, 12, 11, 2)).get("active") is True   # 02:00 wie am 11.12.2026
    assert ahoy_night_state(_cfg(), _local(2026, 12, 11, 12)).get("active") is False  # Mittag: Alarm bleibt aktiv
    assert ahoy_night_state(_cfg(), _local(2026, 12, 11, 22)).get("active") is True


def test_window_edges_follow_sunset_and_sunrise() -> None:
    day = _local(2026, 12, 28, 12).date()
    sunrise, sunset = _sun(day)
    start, end = sunset - timedelta(minutes=30), sunrise + timedelta(minutes=60)
    assert ahoy_night_state(_cfg(), start - timedelta(minutes=1))["active"] is False
    assert ahoy_night_state(_cfg(), start + timedelta(minutes=1))["active"] is True
    assert ahoy_night_state(_cfg(), end - timedelta(minutes=1))["active"] is True
    assert ahoy_night_state(_cfg(), end + timedelta(minutes=1))["active"] is False
    st = ahoy_night_state(_cfg(), start + timedelta(minutes=1))
    assert st["start"].endswith("+01:00") and datetime.fromisoformat(st["end"]) > datetime.fromisoformat(st["start"])


def test_summer_time_uses_cest() -> None:
    night = ahoy_night_state(_cfg(), _local(2026, 6, 21, 3))
    assert night["active"] is True and night["end"].endswith("+02:00")
    assert ahoy_night_state(_cfg(), _local(2026, 6, 21, 13))["active"] is False


def test_custom_offsets() -> None:
    day = _local(2026, 12, 28, 12).date()
    sunrise, _ = _sun(day)
    cfg = _cfg(after_sunrise_min=0, before_sunset_min=0)
    assert ahoy_night_state(cfg, sunrise + timedelta(minutes=5))["active"] is False
    assert ahoy_night_state(_cfg(), sunrise + timedelta(minutes=5))["active"] is True


def test_fixed_window_over_midnight() -> None:
    cfg = _cfg(mode="fixed", start="22:00", end="06:30")
    assert ahoy_night_state(cfg, _local(2026, 12, 28, 21, 59))["active"] is False
    assert ahoy_night_state(cfg, _local(2026, 12, 28, 22, 0))["active"] is True
    assert ahoy_night_state(cfg, _local(2026, 12, 29, 6, 29))["active"] is True
    assert ahoy_night_state(cfg, _local(2026, 12, 29, 6, 30))["active"] is False
    st = ahoy_night_state(cfg, _local(2026, 12, 29, 3))
    assert st["start"] == "2026-12-28T22:00+01:00" and st["end"] == "2026-12-29T06:30+01:00"


def test_fixed_window_within_day_and_empty_window() -> None:
    cfg = _cfg(mode="fixed", start="01:00", end="05:00")
    assert ahoy_night_state(cfg, _local(2026, 12, 28, 3))["active"] is True
    assert ahoy_night_state(cfg, _local(2026, 12, 28, 6))["active"] is False
    assert ahoy_night_state(_cfg(mode="fixed", start="07:00", end="07:00"), _local(2026, 12, 28, 3))["active"] is False


def test_disabled_and_invalid_values() -> None:
    assert ahoy_night_state(_cfg(enabled=False), _local(2026, 12, 28, 2))["active"] is False
    bad = _cfg(before_sunset_min="x", after_sunrise_min=None, timezone="Mars/Olympus", start="abc")
    st = ahoy_night_state(bad, _local(2026, 12, 28, 2))
    assert st["active"] is True and st["timezone"] == "Europe/Berlin"
    assert ahoy_night_state(_cfg(mode="fixed", start="25:99", end="??"), _local(2026, 12, 28, 23))["active"] is True


def test_polar_night_falls_back_to_fixed_times() -> None:
    cfg = {"location": {"lat": 78.2, "lon": 15.6}, "alarms": {}}
    assert ahoy_night_state(cfg, _local(2026, 12, 21, 12))["active"] is False
    assert ahoy_night_state(cfg, _local(2026, 12, 21, 23))["active"] is True


# ---------- Alarm-Engine ----------

def _live(night_active: bool, ahoy=None, **others):
    live = {
        "demo_mode": False,
        "ahoy": ahoy if ahoy is not None else {"online": False, "_fallback": True, "error": "unreachable"},
        "ahoy_night": {"active": night_active},
    }
    live.update(others)
    return live


def _codes(items):
    return {(a["device"], a["code"]) for a in items}


def test_ahoy_unreachable_suppressed_at_night_only() -> None:
    assert ("ahoy", "unreachable") not in _codes(evaluate_alarms(_live(True), mqtt_connected=True, mqtt_enabled=True))
    day = evaluate_alarms(_live(False), mqtt_connected=True, mqtt_enabled=True)
    assert ("ahoy", "unreachable") in _codes(day)
    assert next(a for a in day if a["device"] == "ahoy")["message"].startswith("Hoymiles / Ahoy DTU nicht erreichbar")


def test_night_quiet_keeps_other_device_alarms() -> None:
    live = _live(True, trucki={"online": False, "_fallback": True}, shelly={"online": False, "_fallback": True})
    codes = _codes(evaluate_alarms(live, mqtt_connected=False, mqtt_enabled=True))
    assert ("trucki", "unreachable") in codes and ("shelly", "unreachable") in codes
    assert ("system", "mqtt-down") in codes and ("ahoy", "unreachable") not in codes


def test_inverter_no_data_only_during_day() -> None:
    dtu_up = {"online": True, "channels": []}
    assert ("ahoy", "inverter-no-data") not in _codes(evaluate_alarms(_live(True, ahoy=dtu_up)))
    assert ("ahoy", "inverter-no-data") in _codes(evaluate_alarms(_live(False, ahoy=dtu_up)))


def test_device_flag_alone_also_suppresses() -> None:
    live = {"demo_mode": False, "ahoy": {"online": False, "_fallback": True, "night_quiet": True}}
    assert evaluate_alarms(live) == []


# ---------- collect_live: Nacht → offline/Nachtruhe ohne Alarm, Tag → Alarm, Morgen → kein Fehlalarm ----------

def _fixed_now(monkeypatch, when: datetime) -> None:
    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return when.astimezone(tz) if tz else when.replace(tzinfo=None)

    monkeypatch.setattr(collectors, "datetime", _Clock)


def _collect(monkeypatch, when: datetime, http_result=None):
    stale = (datetime.now(timezone.utc) - timedelta(seconds=mc.MQTT_STALE_S + 60)).isoformat()
    monkeypatch.setitem(mc._mqtt_data, "ahoy", {"raw": {"HM1500/available": 1}, "_ts": stale})

    async def http(*_a, **_k):
        return http_result

    monkeypatch.setattr(collectors, "fetch_ahoy", http)
    _fixed_now(monkeypatch, when)
    cfg = {"demo_mode": False, "mqtt": {"enabled": True}, "victron_mqtt": {"enabled": False},
           "location": dict(LOC), "devices": {"ahoy": {"enabled": True, "ip": "192.168.0.101"}}}
    live = asyncio.run(collectors.collect_live(cfg))
    return live, evaluate_alarms(live, mqtt_connected=True, mqtt_enabled=True)


def test_collect_live_night_offline_without_alarm(monkeypatch) -> None:
    live, alarms = _collect(monkeypatch, _local(2026, 12, 11, 2))
    assert live["ahoy"]["online"] is False and live["ahoy"]["night_quiet"] is True
    assert live["ahoy_night"]["active"] is True
    assert not any(a["device"] == "ahoy" for a in alarms)


def test_collect_live_day_still_alarms(monkeypatch) -> None:
    live, alarms = _collect(monkeypatch, _local(2026, 12, 11, 12))
    assert live["ahoy"]["online"] is False and "night_quiet" not in live["ahoy"]
    assert any(a["device"] == "ahoy" and a["code"] == "unreachable" for a in alarms)


def test_collect_live_morning_return_no_false_alarm(monkeypatch) -> None:
    sunrise, _ = _sun(_local(2026, 12, 11, 12).date())
    back = {"online": True, "total_power": 3.0, "channels": [{"ch": 1, "power": 3.0}]}
    live, alarms = _collect(monkeypatch, sunrise + timedelta(minutes=10), http_result=back)
    assert live["ahoy"]["online"] is True and "night_quiet" not in live["ahoy"]
    assert not any(a["device"] == "ahoy" for a in alarms)
    # DTU wach, Wechselrichter noch ohne Werte kurz nach Sonnenaufgang → ebenfalls kein Hinweis
    live, alarms = _collect(monkeypatch, sunrise + timedelta(minutes=10), http_result={"online": True, "channels": []})
    assert not any(a["device"] == "ahoy" for a in alarms)


def test_stored_config_without_night_settings_uses_defaults() -> None:
    server = importlib.import_module("server")
    cfg = {**server.DEFAULT_CONFIG, "alarms": {"enabled": True}}
    assert ahoy_night_config(cfg) == DEFAULT_AHOY_NIGHT
    cfg["alarms"]["ahoy_night"] = {"mode": "fixed"}  # Teilangabe per PUT /api/config
    assert ahoy_night_config(cfg) == {**DEFAULT_AHOY_NIGHT, "mode": "fixed"}

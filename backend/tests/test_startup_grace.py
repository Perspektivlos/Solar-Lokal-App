"""Start-Schonfrist: kurz nach MQTT-Start keine Verbindungs-/SmartShunt-Fehlalarme, danach wieder normal."""
from datetime import datetime, timedelta, timezone

import mqtt_client as mc
from alarms import evaluate_alarms
from smartshunt import build_smartshunt_state

UNREACHABLE = {"trucki": {"online": False, "_fallback": True}, "demo_mode": False}


def test_unreachable_alarm_suppressed_only_while_starting() -> None:
    assert not [a for a in evaluate_alarms(UNREACHABLE, mqtt_connected=True, mqtt_enabled=True, starting=True) if a["code"] == "unreachable"]
    assert [a for a in evaluate_alarms(UNREACHABLE, mqtt_connected=True, mqtt_enabled=True) if a["code"] == "unreachable"]


def test_mqtt_down_not_reported_while_starting() -> None:
    codes = {a["code"] for a in evaluate_alarms({"demo_mode": False}, mqtt_connected=False, mqtt_enabled=True, starting=True)}
    assert "mqtt-down" not in codes


def test_smartshunt_identity_missing_at_start_raises_no_alert() -> None:
    state = build_smartshunt_state({}, mqtt_connected=True, starting=True)
    assert state["status"] == "unavailable" and state["status_reason"].startswith("Start: warte auf SmartShunt-Daten")
    assert not [a for a in state["alerts"] if a["code"] == "data_unavailable"]
    later = build_smartshunt_state({}, mqtt_connected=True)
    assert later["status_reason"] == "Geräteidentität stimmt nicht vollständig überein"
    assert [a for a in later["alerts"] if a["code"] == "data_unavailable"]


def test_mqtt_starting_window(monkeypatch) -> None:
    monkeypatch.setitem(mc._mqtt_state, "grace_from", datetime.now(timezone.utc))
    assert mc.mqtt_starting() is True
    monkeypatch.setitem(mc._mqtt_state, "grace_from", datetime.now(timezone.utc) - timedelta(seconds=mc.STARTUP_GRACE_S + 1))
    assert mc.mqtt_starting() is False
    monkeypatch.setitem(mc._mqtt_state, "grace_from", None)
    assert mc.mqtt_starting() is False

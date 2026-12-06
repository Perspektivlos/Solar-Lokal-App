# iter56: Startup-Grace + Dispatch-Edgecases (unabhängige Nachprüfung)
from datetime import datetime, timedelta, timezone

import mqtt_client as mc
from alarms import evaluate_alarms
from smartshunt import build_smartshunt_state


def _reset():
    mc._mqtt_data["trucki"]["raw"].clear()
    mc._mqtt_data["trucki"].pop("prefix", None)


def test_dispatch_edge_topics_ignored():
    _reset()
    for t in ("truckix/VBAT", "xtrucki/VBAT", "trucki", "trucki/", "/trucki/VBAT"):
        mc._dispatch_mqtt_message(t, b"50")
    assert mc._mqtt_data["trucki"]["raw"] == {}
    assert mc.trucki_prefix() == "trucki"


def test_dispatch_mixed_case_and_nested():
    _reset()
    mc._dispatch_mqtt_message("Trucki/VBAT", b"51.7")
    assert mc._mqtt_data["trucki"]["raw"]["VBAT"] == 51.7
    assert mc.trucki_prefix() == "Trucki"


def test_grace_window_expires():
    mc._start_grace()
    assert mc.mqtt_starting() is True
    mc._mqtt_state["grace_from"] = datetime.now(timezone.utc) - timedelta(seconds=mc.STARTUP_GRACE_S + 1)
    assert mc.mqtt_starting() is False


def test_smartshunt_starting_no_alert_then_alert():
    s = build_smartshunt_state({}, mqtt_connected=True, starting=True)
    assert s["status"] == "unavailable"
    assert s["status_reason"].startswith("Start: warte auf SmartShunt-Daten")
    assert not any(a["code"] == "data_unavailable" for a in s["alerts"])
    s2 = build_smartshunt_state({}, mqtt_connected=True, starting=False)
    assert any(a["code"] == "data_unavailable" for a in s2["alerts"])
    assert s2["status_reason"] == "Geräteidentität stimmt nicht vollständig überein"


def test_alarms_starting_suppresses_connection_keeps_threshold():
    live = {"demo_mode": False,
            "trucki": {"online": False, "_fallback": True},
            "ahoy": {"online": True, "channels": []},
            "smartshunt": {"voltage_v": 40.0, "soc_pct": 3, "alerts": []}}
    a = evaluate_alarms(live, mqtt_connected=False, mqtt_enabled=True, starting=True)
    codes = {x["code"] for x in a}
    assert not codes & {"unreachable", "mqtt-down", "inverter-no-data"}
    assert "soc-low" in codes and any("batt" in c for c in codes)
    b = evaluate_alarms(live, mqtt_connected=False, mqtt_enabled=True, starting=False)
    codes_b = {x["code"] for x in b}
    assert {"unreachable", "mqtt-down", "inverter-no-data"} <= codes_b

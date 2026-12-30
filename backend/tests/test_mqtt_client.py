"""Unit tests for the extracted mqtt_client module (pure parsing & SoC logic)."""

import importlib

mc = importlib.import_module("mqtt_client")


def _reset_store() -> None:
    mc._mqtt_data["shelly"] = {"phases": [], "total_power": 0.0, "online": False, "_ts": None}
    mc._mqtt_data["trucki"] = {"raw": {}, "_ts": None}
    mc._mqtt_data["ahoy"] = {"raw": {}, "_ts": None}


def test_parse_payload_json_value_unwrap() -> None:
    assert mc._parse_mqtt_payload(b'{"value": 42.5}') == 42.5


def test_parse_payload_plain_numbers() -> None:
    assert mc._parse_mqtt_payload(b"53.2") == 53.2
    assert mc._parse_mqtt_payload(b"7") == 7
    assert mc._parse_mqtt_payload(b"ON") == "ON"
    assert mc._parse_mqtt_payload(b"") is None


def test_trucki_soc_curve_bounds() -> None:
    assert mc._trucki_soc_from_voltage(47.0) == 0.0
    assert mc._trucki_soc_from_voltage(55.0) == 100.0
    mid = mc._trucki_soc_from_voltage(52.64)
    assert 49.0 <= mid <= 51.0  # ~50% anchor


def test_trucki_soc_load_compensation_raises_estimate() -> None:
    idle = mc._trucki_soc_from_voltage(52.0, discharge_w=0.0)
    loaded = mc._trucki_soc_from_voltage(52.0, discharge_w=500.0)
    assert loaded >= idle  # voltage sag is compensated upward


def test_dispatch_routes_trucki_and_shelly() -> None:
    _reset_store()
    mc._dispatch_mqtt_message("TRUCKI/VBAT", b"52.8")
    assert mc._mqtt_data["trucki"]["raw"]["VBAT"] == 52.8
    assert mc._mqtt_data["trucki"]["_ts"] is not None

    shelly_payload = b'{"a_act_power": 100, "b_act_power": 50, "c_act_power": 25, "total_act_power": 175}'
    mc._dispatch_mqtt_message("venus/grid/shellypro/status/em:0", shelly_payload)
    snap = mc.fetch_shelly_from_mqtt()
    assert snap is not None
    assert snap["total_power"] == 175.0
    assert len(snap["phases"]) == 3
    assert snap["_via_mqtt"] is True


def test_fetch_trucki_from_mqtt_discharging() -> None:
    _reset_store()
    # battery_power must come from ACDISPLAY (inverter output), NOT METER (grid).
    mc._mqtt_data["trucki"]["raw"] = {
        "VBAT": 52.5, "METER": 300.0, "ACDISPLAY": 420.0,
        "STATE": "ON", "ZEPC": "(ENABLED) 1",
    }
    res = mc.fetch_trucki_from_mqtt()
    assert res is not None
    assert res["ac_output"] is True
    assert res["zepc"] is True
    assert res["battery_power"] == -420.0  # discharging => negative, from ACDISPLAY
    assert res["grid_meter_w"] == 300.0    # METER kept separately, != battery


def test_fetch_trucki_battery_independent_of_grid_meter() -> None:
    _reset_store()
    # Regression: Netz (METER) and Akku (ACDISPLAY) must differ.
    mc._mqtt_data["trucki"]["raw"] = {
        "VBAT": 52.5, "METER": 0.0, "ACDISPLAY": 380.0, "STATE": "ON",
    }
    res = mc.fetch_trucki_from_mqtt()
    assert res["battery_power"] == -380.0
    assert res["grid_meter_w"] == 0.0


def test_fetch_trucki_acsetpoint_fallback() -> None:
    _reset_store()
    # No ACDISPLAY -> fall back to ACSETPOINT.
    mc._mqtt_data["trucki"]["raw"] = {"VBAT": 52.5, "ACSETPOINT": 250.0, "STATE": "ON"}
    res = mc.fetch_trucki_from_mqtt()
    assert res["battery_power"] == -250.0
    assert res["ac_display_w"] is None


def test_fetch_ahoy_parses_json_channel_objects() -> None:
    _reset_store()
    # AhoyDTU publiziert je Kanal ein JSON-Objekt unter HM1500/chN (nicht flach).
    mc._mqtt_data["ahoy"]["raw"] = {
        "HM1500/total": {"P_AC": 656.1, "YieldDay": 946, "P_DC": 690.7},
        "HM1500/ch0": {"P_AC": 656.1, "U_AC": 228.1, "YieldDay": 946},
        "HM1500/ch1": {"U_DC": 38.2, "I_DC": 5.4, "P_DC": 206.6, "YieldDay": 303},
        "HM1500/ch2": {"U_DC": 38.2, "I_DC": 0.03, "P_DC": 1, "YieldDay": 6},
        "HM1500/ch3": {"U_DC": 41.2, "I_DC": 6.8, "P_DC": 280, "YieldDay": 332},
        "HM1500/ch4": {"U_DC": 41.2, "I_DC": 4.93, "P_DC": 203.1, "YieldDay": 305},
        "HM1500/available": 2,
        "HM1500/ack_pwr_limit": 60.0,
    }
    res = mc.fetch_ahoy_from_mqtt()
    assert res is not None
    assert res["online"] is True
    assert res["total_power"] == 656.1
    assert res["limit_percent"] == 60          # aus ack_pwr_limit, nicht Default 100
    assert len(res["channels"]) == 4
    assert res["channels"][0]["power"] == 206.6   # CH1 P_DC (vorher 0!)
    assert res["channels"][2]["power"] == 280.0   # CH3 P_DC
    assert res["channels"][0]["voltage"] == 38.2
    assert res["channels"][0]["yield_day"] == 0.303  # Wh -> kWh


def test_fetch_ahoy_ac_falls_back_to_ch0() -> None:
    _reset_store()
    mc._mqtt_data["ahoy"]["raw"] = {
        "HM1500/ch0": {"P_AC": 542.8, "YieldDay": 899},
        "HM1500/available": 1,
    }
    res = mc.fetch_ahoy_from_mqtt()
    assert res["total_power"] == 542.8
    assert res["limit_percent"] == 100  # kein Limit-Topic -> Default



def test_trucki_prefix_default_matches_installation() -> None:
    assert mc.TRUCKI_TOPIC_PREFIX == "trucki"
    assert set(mc.TRUCKI_TOPIC_VARIANTS) == {"trucki", "Trucki", "TRUCKI"}


def test_dispatch_accepts_any_trucki_casing_and_remembers_prefix() -> None:
    _reset_store()
    assert mc.trucki_prefix() == "trucki"
    mc._dispatch_mqtt_message("trucki/ACDISPLAY", b"80.1")
    assert mc._mqtt_data["trucki"]["raw"]["ACDISPLAY"] == 80.1 and mc.trucki_prefix() == "trucki"
    mc._dispatch_mqtt_message("Trucki/VBAT", b"51.7")
    mc._dispatch_mqtt_message("TRUCKI/STATE", b"ON")
    assert mc._mqtt_data["trucki"]["raw"]["VBAT"] == 51.7 and mc._mqtt_data["trucki"]["raw"]["STATE"] == "ON"
    assert mc.trucki_prefix() == "TRUCKI"
    for topic in ("truckix/VBAT", "trucki", "xtrucki/VBAT"):
        mc._dispatch_mqtt_message(topic, b"1")
    assert set(mc._mqtt_data["trucki"]["raw"]) == {"ACDISPLAY", "VBAT", "STATE"}


def test_trucki_payload_from_lowercase_topics_is_online() -> None:
    _reset_store()
    for sub, value in (("VBAT", b"51.7"), ("ACDISPLAY", b"80.2"), ("ACSETPOINT", b"80"), ("STATE", b"ON"), ("ZEPC", b"1"), ("TEMPERATURE", b"29")):
        mc._dispatch_mqtt_message(f"trucki/{sub}", value)
    res = mc.fetch_trucki_from_mqtt()
    assert res is not None and res["online"] is True and res["battery_voltage"] == 51.7


def test_subscribe_uses_uppercase_trucki_prefix(monkeypatch) -> None:
    subscribed = []

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def username_pw_set(self, *args, **kwargs):
            pass

        def subscribe(self, topic, *args, **kwargs):
            subscribed.append(topic)

        def publish(self, *args, **kwargs):
            pass

        def connect_async(self, *args, **kwargs):
            pass

        def loop_start(self):
            pass

    monkeypatch.setattr(mc.mqtt, "Client", FakeClient)
    monkeypatch.setattr(mc, "_mqtt_disconnect", lambda: None)
    for key in ("client", "connected", "last_error", "vrm_id"):
        monkeypatch.setitem(mc._mqtt_state, key, None)
    mc._mqtt_setup({"enabled": True, "host": "TEST_isolated", "port": 1883, "topic_prefix": ""}, {})
    client = mc._mqtt_state["client"]
    client.on_connect(client, None, {}, 0)
    assert {"trucki/#", "Trucki/#", "TRUCKI/#"} <= set(subscribed)
    assert mc.mqtt_starting() is True


def test_control_trucki_has_no_hardcoded_topics() -> None:
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "routes.py").read_text(encoding="utf-8")
    assert not re.search(r"[\"']trucki/(#|\w*OVR)", src, re.IGNORECASE)
    assert "trucki_prefix()" in src


def test_control_trucki_publishes_ovr_topics_with_prefix(monkeypatch) -> None:
    import asyncio

    import server  # noqa: F401  isort: skip
    import routes  # isort: skip

    published = []

    class FakePub:
        def publish(self, topic, payload, qos=0, retain=False):
            published.append((topic, payload, retain))
            return type("Info", (), {"mid": len(published)})()

    async def fake_config():
        return {"demo_mode": False, "devices": {"trucki": {"ip": "TEST_isolated"}}}

    monkeypatch.setattr(routes, "get_config", fake_config)
    monkeypatch.setitem(routes._mqtt_state, "client", FakePub())
    monkeypatch.setitem(routes._mqtt_state, "connected", True)
    import mqtt_client
    monkeypatch.setitem(mqtt_client._mqtt_data["trucki"], "prefix", "trucki")
    cases = [("limit", 300, "ACSETPOINTOVR", "300"), ("zepc_on", None, "ZEPCOVR", "1"),
             ("zepc_off", None, "ZEPCOVR", "0"), ("restart", None, "REBOOTOVR", "REBOOTOVR"),
             ("max", 800, "MAXPOWEROVR", "800"), ("min", 50, "MINPOWEROVR", "50"),
             ("target", 10, "TARGETOVR", "10")]
    for action, value, suffix, payload in cases:
        res = asyncio.run(routes.control_trucki(routes.TruckiControl(action=action, value=value)))
        assert res["via"] == "mqtt"
        assert res["response"]["topic"] == f"trucki/{suffix}"
        assert res["response"]["payload"] == payload
    assert published == [
        (f"trucki/{suffix}", payload, False) for _, _, suffix, payload in cases
    ]

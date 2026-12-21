"""Trucki: konfigurierbarer MQTT-Präfix und HTTP-Fallback über /jsonlive."""
import asyncio

import collectors
import mqtt_client as mc

JSONLIVE = {
    "MQTT_ACSETPOINTOVR_VALUE": "",
    "MQTT_ACSETPOINT_VALUE": 105,
    "MQTT_ACDISPLAY_VALUE": 124.9,
    "MQTT_VBAT_VALUE": 54.8,
    "MQTT_METER_VALUE": "-40.41",
    "MQTT_MINPOWER_VALUE": "0",
    "MQTT_MAXPOWER_VALUE": "1000",
    "MQTT_TARGET_VALUE": "-3",
    "MQTT_STATE_VALUE": "ON",
}


def _reset(monkeypatch, custom=None):
    monkeypatch.setitem(mc._mqtt_data, "trucki", {"raw": {}, "_ts": None})
    monkeypatch.setattr(mc, "_trucki_custom_prefix", custom)


def test_normalize_trucki_prefix() -> None:
    assert mc.normalize_trucki_prefix(" T2SGEA4F42 ") == "T2SGEA4F42"
    assert mc.normalize_trucki_prefix("T2SG/") == "T2SG"
    for bad in ("", None, "#", "a/b", "a+b", "$SYS"):
        assert mc.normalize_trucki_prefix(bad) is None


def test_custom_prefix_is_dispatched_case_sensitive(monkeypatch) -> None:
    _reset(monkeypatch, custom="T2SG")
    mc._dispatch_mqtt_message("T2SG/ACDISPLAY", b"80.2")
    assert mc._mqtt_data["trucki"]["raw"]["ACDISPLAY"] == 80.2
    assert mc.trucki_prefix() == "T2SG"
    _reset(monkeypatch, custom="T2SG")
    mc._dispatch_mqtt_message("t2sg/ACDISPLAY", b"1")  # anderes Casing ≠ konfigurierter Name
    assert mc._mqtt_data["trucki"]["raw"] == {}


def test_default_variants_still_work_without_custom_prefix(monkeypatch) -> None:
    for head in ("trucki", "Trucki", "TRUCKI"):
        _reset(monkeypatch)
        mc._dispatch_mqtt_message(f"{head}/ACDISPLAY", b"50")
        assert mc._mqtt_data["trucki"]["raw"]["ACDISPLAY"] == 50
        assert mc.trucki_prefix() == head


def test_jsonlive_translation_drops_empty_override_values() -> None:
    raw = mc.trucki_raw_from_jsonlive(JSONLIVE)
    assert raw["ACDISPLAY"] == 124.9 and "ACSETPOINTOVR" not in raw
    assert mc.trucki_raw_from_jsonlive(None) == {}


def test_fetch_trucki_uses_jsonlive(monkeypatch) -> None:
    calls = []

    async def fake_get(url, timeout=1.0):
        calls.append(url)
        return JSONLIVE if url.endswith("/jsonlive") else None

    monkeypatch.setattr(collectors, "_http_get", fake_get)
    res = asyncio.run(collectors.fetch_trucki("192.168.0.102"))
    assert res["online"] is True and res["ac_display_w"] == 124.9
    assert res["max_power_w"] == 1000.0 and res["ac_output"] is True
    assert "_via_mqtt" not in res and res["_via_http"] is True
    assert calls == ["http://192.168.0.102/jsonlive"]


def test_fetch_trucki_falls_back_to_status_then_none(monkeypatch) -> None:
    async def only_status(url, timeout=1.0):
        return {"ac_display_w": 10, "soc": 50} if url.endswith("/status") else None

    monkeypatch.setattr(collectors, "_http_get", only_status)
    assert asyncio.run(collectors.fetch_trucki("x"))["ac_display_w"] == 10

    async def nothing(url, timeout=1.0):
        return None

    monkeypatch.setattr(collectors, "_http_get", nothing)
    assert asyncio.run(collectors.fetch_trucki("x")) is None

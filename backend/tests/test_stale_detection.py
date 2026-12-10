"""Ausfall erkennen: veraltete MQTT-Werte (> MQTT_STALE_S) → HTTP-Fallback, sonst offline + Alarm; Trucki-Typenschild per MQTT."""
import asyncio
from datetime import datetime, timedelta, timezone

import collectors
import discovery
import influx_points
import mqtt_client as mc
from alarms import evaluate_alarms


def _iso(seconds_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()


TRUCKI_RAW = {"VBAT": 51.6, "ACDISPLAY": 80.1, "ACSETPOINT": 80.0, "STATE": "ON", "MINPOWER": 50.0, "MAXPOWER": 80.0, "TARGET": -10.0}


def test_mqtt_accessors_return_none_when_stale(monkeypatch) -> None:
    stale, fresh = _iso(mc.MQTT_STALE_S + 30), _iso(5)
    monkeypatch.setitem(mc._mqtt_data, "trucki", {"raw": dict(TRUCKI_RAW), "_ts": stale, "prefix": "trucki"})
    assert mc.fetch_trucki_from_mqtt() is None
    monkeypatch.setitem(mc._mqtt_data["trucki"], "_ts", fresh)
    assert mc.fetch_trucki_from_mqtt()["online"] is True
    phases = [{"phase": "L1", "power": 100.0, "voltage": 230.0, "current": 0.5, "pf": 1.0}]
    monkeypatch.setitem(mc._mqtt_data, "shelly", {"phases": phases, "total_power": 100.0, "online": True, "_ts": stale})
    assert mc.fetch_shelly_from_mqtt() is None
    monkeypatch.setitem(mc._mqtt_data, "ahoy", {"raw": {"HM1500/available": 1}, "_ts": stale})
    assert mc.fetch_ahoy_from_mqtt() is None
    monkeypatch.setitem(mc._mqtt_data, "victron", {"instances": {288: {"Yield/Power": 300, "_ts": stale}}, "system": {}, "batteries": {}})
    assert mc.fetch_victron_from_mqtt({"enabled": True, "instances": [288]}) is None
    monkeypatch.setitem(mc._mqtt_data["victron"]["instances"][288], "_ts", fresh)
    assert mc.fetch_victron_from_mqtt({"enabled": True, "instances": [288]})["total_power"] == 300.0


def test_stale_trucki_without_http_is_offline_and_alarms(monkeypatch) -> None:
    monkeypatch.setitem(mc._mqtt_data, "trucki", {"raw": dict(TRUCKI_RAW), "_ts": _iso(mc.MQTT_STALE_S + 60), "prefix": "trucki"})

    async def no_http(*_args, **_kwargs):
        return None

    monkeypatch.setattr(collectors, "fetch_trucki", no_http)
    cfg = {"demo_mode": False, "mqtt": {"enabled": True}, "victron_mqtt": {"enabled": False},
           "devices": {"trucki": {"enabled": True, "ip": "192.168.0.102"}}}
    live = asyncio.run(collectors.collect_live(cfg))
    assert live["trucki"]["online"] is False and live["trucki"]["_fallback"] is True
    alarms = evaluate_alarms(live, mqtt_connected=True, mqtt_enabled=True)
    assert any(a["device"] == "trucki" and a["code"] == "unreachable" for a in alarms)


def test_victron_influx_marks_only_the_stale_mppt_offline(monkeypatch) -> None:
    monkeypatch.setitem(mc._mqtt_data, "victron", {"instances": {
        288: {"Yield/Power": 300, "_ts": _iso(5)},
        289: {"Yield/Power": 400, "_ts": _iso(mc.MQTT_STALE_S + 30)},
    }, "system": {}, "batteries": {}})
    victron = mc.fetch_victron_from_mqtt({"enabled": True, "instances": [288, 289]})
    fresh, stale = influx_points._pts_pv_dc(victron)
    assert fresh._fields["online"] == 1 and fresh._fields["power_w"] == 300
    assert stale._fields["online"] == 0 and "power_w" not in stale._fields


def test_trucki_typenschild_falls_back_to_mqtt(monkeypatch) -> None:
    monkeypatch.setitem(mc._mqtt_data, "trucki", {"raw": dict(TRUCKI_RAW), "_ts": _iso(3), "prefix": "trucki"})

    async def no_http(_url):
        return None

    monkeypatch.setattr(discovery, "_http_get_json", no_http)
    res = asyncio.run(discovery.discover_device({"demo_mode": False, "devices": {"trucki": {"ip": "192.168.0.102"}}}, "trucki"))
    assert res["status"] == "ok", res
    fields = {f["label"]: f["value"] for f in res["fields"]}
    assert fields["Leistungsgrenzen"] == "50 – 80 W" and fields["Regelziel"] == "-10 W"
    assert fields["MQTT-Präfix"] == "trucki/…" and fields["Datenquelle"] == "MQTT"
    monkeypatch.setitem(mc._mqtt_data["trucki"], "_ts", _iso(mc.MQTT_STALE_S + 30))
    res = asyncio.run(discovery.discover_device({"demo_mode": False, "devices": {"trucki": {"ip": "192.168.0.102"}}}, "trucki"))
    assert res["status"] == "error"

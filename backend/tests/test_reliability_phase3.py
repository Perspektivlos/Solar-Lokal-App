"""Phase 3 Zuverlässigkeit: Schonfrist bei Neuverbindungen, CallbackAPI v2, TimeToGo beim Laden, Alarme nach Neustart."""
import asyncio
from datetime import datetime, timedelta, timezone

import mqtt_client as mc
from smartshunt import build_smartshunt_state, ingest_smartshunt_value

IDENTITY = {"ProductName": "SmartShunt IP65 300A", "DeviceInstance": 290, "Connected": 1, "Mgmt/Connection": "VE.Direct"}


def test_reconnect_does_not_restart_grace_within_cooldown(monkeypatch) -> None:
    old = datetime.now(timezone.utc) - timedelta(seconds=mc.STARTUP_GRACE_S + 5)
    monkeypatch.setitem(mc._mqtt_state, "grace_from", old)
    mc._start_grace(reconnect=True)
    assert mc._mqtt_state["grace_from"] == old and mc.mqtt_starting() is False


def test_reconnect_after_cooldown_and_initial_start_restart_grace(monkeypatch) -> None:
    monkeypatch.setitem(mc._mqtt_state, "grace_from", datetime.now(timezone.utc) - timedelta(seconds=mc.RECONNECT_GRACE_COOLDOWN_S + 1))
    mc._start_grace(reconnect=True)
    assert mc.mqtt_starting() is True
    monkeypatch.setitem(mc._mqtt_state, "grace_from", datetime.now(timezone.utc) - timedelta(seconds=mc.STARTUP_GRACE_S + 5))
    mc._start_grace()
    assert mc.mqtt_starting() is True


def test_client_uses_callback_api_v2(monkeypatch) -> None:
    seen = {}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            seen.update(kwargs)

        def connect_async(self, *a, **k):
            pass

        def loop_start(self):
            pass

    monkeypatch.setattr(mc.mqtt, "Client", FakeClient)
    monkeypatch.setattr(mc, "_mqtt_disconnect", lambda: None)
    mc._mqtt_setup({"enabled": True, "host": "TEST_isolated", "topic_prefix": ""}, {})
    assert seen["callback_api_version"] == mc.mqtt.CallbackAPIVersion.VERSION2
    client = mc._mqtt_state["client"]
    client.on_disconnect(client, None, None, 0, None)
    assert mc._mqtt_state["connected"] is False


def _shunt(power: float, ttg) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    raw = dict(IDENTITY)
    for path, value in (("Dc/0/Voltage", 52.4), ("Dc/0/Power", power), ("Soc", 70), ("TimeToGo", 36000)):
        ingest_smartshunt_value(raw, path, value, now)
    ingest_smartshunt_value(raw, "TimeToGo", ttg, now)
    return raw


def test_time_to_go_empty_while_charging() -> None:
    assert build_smartshunt_state(_shunt(-300, 18000))["time_to_go_s"] == 18000
    charging = _shunt(400, None)
    assert "TimeToGo" not in charging
    assert build_smartshunt_state(charging)["time_to_go_s"] is None
    assert build_smartshunt_state(_shunt(400, 18000))["time_to_go_s"] is None


class _Coll:
    def __init__(self, docs):
        self.docs = list(docs)

    def aggregate(self, pipeline):
        latest = {}
        for doc in sorted(self.docs, key=lambda d: d["ts"]):
            latest[(doc.get("device"), doc.get("code"))] = doc
        open_docs = [{"last": d} for d in latest.values() if d["event"] == "raised"]

        async def gen():
            for item in open_docs:
                yield item
        return gen()

    async def insert_many(self, docs):
        self.docs.extend(docs)


def test_open_alarms_closed_on_restart(monkeypatch) -> None:
    import server
    alarms = _Coll([
        {"ts": "2026-12-01T10:00:00+00:00", "event": "raised", "device": "trucki", "code": "unreachable", "message": "weg", "mode": "live"},
        {"ts": "2026-12-01T10:00:00+00:00", "event": "raised", "device": "shelly", "code": "volt-L1", "message": "U", "mode": "live"},
        {"ts": "2026-12-01T10:05:00+00:00", "event": "resolved", "device": "shelly", "code": "volt-L1", "message": "U", "mode": "live"},
    ])
    shunt = _Coll([{"ts": "2026-12-01T10:00:00+00:00", "event": "raised", "code": "low_soc", "label": "Niedrig", "severity": "warning"}])

    class FakeDb:
        alarm_events = alarms
        smartshunt_alarm_events = shunt

    monkeypatch.setattr(server, "db", FakeDb())
    assert asyncio.run(server._close_open_alarm_events()) == 2
    added = alarms.docs[-1]
    assert added["event"] == "resolved" and added["reason"] == "restart" and added["device"] == "trucki" and added["message"] == "weg"
    assert shunt.docs[-1]["event"] == "resolved" and shunt.docs[-1]["code"] == "low_soc"
    assert asyncio.run(server._close_open_alarm_events()) == 0

import asyncio
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
import server
import assist_routes as routes
from assist import evaluate, hourly, compare, extra_fields

NOW = datetime.now(timezone.utc)
ROW = dict(ts=NOW.isoformat(), demo=False, grid_valid=True, sun_ready=True, grid_power=200,
           sun_min=0, trucki_max_w=500, sun_target=20, smartshunt_status="current",
           trucki_ac_output_w=400, trucki_ac_setpoint_w=123)


def test_rules():
    assert evaluate(ROW, NOW)["target_w"] == 500
    assert evaluate(dict(ROW, grid_power=-900), NOW)["target_w"] == 0
    assert evaluate(ROW, NOW+timedelta(seconds=121))["blocked"]
    for field in ("grid_valid", "sun_ready", "trucki_ac_output_w", "trucki_max_w",
                  "sun_min", "smartshunt_status", "demo", "grid_power"):
        assert evaluate(dict(ROW, **{field: None}), NOW)["target_w"] is None


def test_comparison():
    assert extra_fields({"ahoy":{"online": True, "channels":[{"ch":1, "power":0}]}})["hm_ch1_w"] is None
    h = hourly([dict(ROW, pv_mppt1_w=100, hm_ch1_w=0)]*3)
    ref = hourly([dict(ROW, pv_mppt1_w=200, hm_ch1_w=100)]*3)
    assert compare(h, [ref]*2)[0]["change_pct"] is None
    assert compare(h, [ref]*3)[0]["change_pct"] == -50
    assert compare(h, [ref]*3)[2]["change_pct"] == -100
    assert not hourly([dict(ROW, demo=True, pv_mppt1_w=100)]*4)


def test_replay(monkeypatch):
    from paho.mqtt.client import Client
    sent = Mock(side_effect=AssertionError)
    monkeypatch.setattr(Client, "publish", sent)
    monkeypatch.setattr(httpx.AsyncClient, "send", sent)
    monkeypatch.setattr(httpx.Client, "send", sent)
    monkeypatch.setattr(routes, "load_day_rows", AsyncMock(return_value=[ROW, dict(ROW, sun_ready=False)]))
    result = asyncio.run(routes.history(NOW.date()))["simulation"]
    assert result["total"] == 2 and result["valid"] == 1
    assert result["examples"]["erhöhen"] == evaluate(ROW, NOW)
    sent.assert_not_called()


def test_local_switch(monkeypatch):
    state = {}
    async def replace(query, doc, upsert):
        state.update(doc)
    async def find(*args):
        return state.copy()
    monkeypatch.setattr(routes, "db", SimpleNamespace(assist=SimpleNamespace(find_one=find, replace_one=replace),
                        snapshots=SimpleNamespace(find_one=AsyncMock(return_value=ROW))))
    monkeypatch.setattr(routes, "get_config", AsyncMock(return_value={"demo_mode": False}))
    monkeypatch.setattr(routes, "latest", AsyncMock(return_value=ROW))
    calls = []
    started, release = asyncio.Event(), asyncio.Event()

    async def handler(req):
        calls.append(req.url.path)
        if req.url.path == "/api/tags":
            return httpx.Response(200, json={"models":[{"name":"local:latest"}]})
        assert b"password" not in req.content and b"tools" not in req.content
        started.set()
        await release.wait()
        return httpx.Response(200, json={"message":{"content":"Test"}})

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(handler), **kw))

    async def run():
        before = await routes.rule()
        with pytest.raises(routes.HTTPException):
            await routes.save(routes.Settings(host="8.8.8.8"))
        cfg = routes.Settings(host="192.168.1.2", enabled=True, model="local")
        async def enable():
            doc = await routes.save(cfg)
            q = routes.Question(revision=doc["revision"], ts=ROW["ts"])
            assert (await routes.check(q))["available"]
            return q
        q = await enable()
        pending = asyncio.create_task(routes.explain(q))
        await asyncio.wait_for(started.wait(), 2)
        await routes.save(cfg.model_copy(update={"enabled":False}))
        assert not (await routes.settings())["enabled"]
        release.set()
        for task in (pending, routes.check(q), routes.explain(q)):
            with pytest.raises(routes.HTTPException) as err:
                await task
            assert err.value.status_code == 409
        assert calls == ["/api/tags", "/api/chat"]
        assert "Hoymiles" in (await routes.explain(await enable()))["answer"]
        assert before == await routes.rule()
        async def offline(req):
            raise httpx.ConnectError("offline")
        monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(offline), **kw))
        with pytest.raises(routes.HTTPException) as err:
            await routes.check(routes.Question(revision=state["revision"]))
        assert err.value.status_code == 503
        await routes.save(cfg.model_copy(update={"enabled":False}))
        assert before == await routes.rule()
    asyncio.run(run())


def test_health(monkeypatch, tmp_path):
    monkeypatch.setattr(routes, "db", SimpleNamespace(command=AsyncMock(return_value={})))
    monkeypatch.setattr(routes, "latest", AsyncMock(return_value=ROW))
    marker = tmp_path / "success"
    monkeypatch.setenv("SOLAR_BACKUP_SUCCESS_FILE", str(marker))
    assert asyncio.run(routes.health())["backup"] is None
    marker.touch()
    health = asyncio.run(routes.health())
    assert health["backup"] and health["database"] and health["age_s"] is not None


def test_channel_freshness(monkeypatch):
    import mqtt_client as mqtt
    stamp = datetime.now(timezone.utc).isoformat()
    monkeypatch.setitem(mqtt._mqtt_data, "ahoy", {
        "_ts": stamp, "raw": {"HM1500/available": 1, "HM1500/ch1": {"P_DC": 0},
                             "HM1500/ch2": {"P_DC": 80}},
        "power_ts": {"HM1500/ch1": stamp, "HM1500/ch2": "2000-01-01T00:00:00+00:00"}})
    fields = extra_fields({"ahoy": mqtt.fetch_ahoy_from_mqtt()})
    assert fields["hm_ch1_w"] == 0
    assert fields["hm_ch2_w"] is None and fields["hm_ch3_w"] is None

import asyncio
import json
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
import server
import routes
import approval as a
from assist import windows

KEY = "test"*8
SPEC = dict(min=0,max=800,interface="Trucki")
ROW = dict(demo=False, grid_valid=True, sun_ready=True, grid_power=120,
           sun_min=0, trucki_max_w=800, sun_target=20, smartshunt_status="current",
           trucki_ac_output_w=300)
READ = dict(old=300, actual=300, stamp="", power_ts="")


def test_commissioning(monkeypatch):
    cfg = deepcopy(server.DEFAULT_CONFIG)
    cfg["mqtt"]["enabled"] = True
    spec = dict(SPEC,host=cfg["devices"]["trucki"]["ip"],broker=cfg["mqtt"]["host"],
                port=cfg["mqtt"]["port"],firmware="test",writable=True,exclusive=True,
                rollback=True,feedback=True)
    monkeypatch.setattr(a.mqtt,"trucki_prefix",lambda:"Trucki")
    monkeypatch.delenv("SOLAR_APPROVALS",raising=False)
    assert a.commissioning("trucki",cfg) is None
    monkeypatch.setenv("SOLAR_APPROVALS",json.dumps({"trucki":spec}))
    assert a.commissioning("trucki",cfg) == spec
    assert a.commissioning("ahoy",cfg) is None
    for k in ("writable","exclusive","rollback","feedback","firmware","interface","broker","host"):
        monkeypatch.setenv("SOLAR_APPROVALS",json.dumps({"trucki":dict(spec,**{k:False})}))
        assert a.commissioning("trucki",cfg) is None


def test_load_windows():
    start = a.now()
    rows = [dict(ROW, ts=(start+timedelta(seconds=i*15)).isoformat(), grid_power=-500) for i in range(5)]
    assert len(windows(rows,500,1,False)) == 1
    assert not windows(rows,500,1,True)
    assert not windows(rows,500,2,False)
    assert not windows(rows,501,1,False)
    rows[2]["sun_ready"] = False
    assert not windows(rows,500,1,False)
    assert not windows([rows[0],rows[-1]],500,1,False)


def test_profiles():
    row = dict(ROW, ts=a.now().isoformat())
    def proposal(profile, device="trucki", last=None):
        return a.proposal(device,profile,row,READ,SPEC,last)
    assert proposal("Normalbetrieb")["target"] == 400
    assert proposal("Reserve")["target"] == 0
    assert proposal("Wartung")["blocked"]
    assert proposal("Rücknahme")["blocked"]
    assert proposal("Rücknahme",last=dict(identity=SPEC,old=0,target=300))["target"] == 0
    row["grid_power"] = -400
    assert proposal("Normalbetrieb","ahoy")["target"] == 0
    row["grid_valid"] = False
    assert proposal("Normalbetrieb")["blocked"]


class Store:
    def __init__(self):
        self.doc = {"_id":"trucki"}
    async def find_one(self, query):
        return deepcopy(self.doc)
    async def update_one(self, query, change, **kwargs):
        self.doc.update(change.get("$set",{}))
        for key in change.get("$unset",{}):
            self.doc.pop(key,None)
        return SimpleNamespace(matched_count=1)
    async def find_one_and_update(self, query, change):
        if all(self.doc.get("pending",{}).get(k.split(".")[1]) == v for k,v in query.items()):
            old = deepcopy(self.doc)
            self.doc.pop("pending")
            return old


def test_single_use(monkeypatch):
    store = Store()
    row = dict(ROW,ts=a.now().isoformat())
    monkeypatch.setattr(a,"db",SimpleNamespace(approvals=store))
    monkeypatch.setenv("SOLAR_OPERATOR_KEY",KEY)
    monkeypatch.setattr(a,"get_config",AsyncMock(return_value={"demo_mode":False}))
    monkeypatch.setattr(a,"commissioning",lambda *args:SPEC)
    monkeypatch.setattr(a,"reading",lambda *args:READ)
    monkeypatch.setattr(a,"inputs",lambda:row)
    monkeypatch.setitem(a.mqtt._mqtt_state,"connected",True)
    dispatch = AsyncMock(return_value=("MQTT","offen"))
    monkeypatch.setattr(a,"dispatch",dispatch)
    async def run():
        body = a.Selection(device="trucki",profile="Normalbetrieb")
        with pytest.raises(a.HTTPException):
            await a.prepare(body,KEY)
        with pytest.raises(a.HTTPException):
            await a.mode(a.Mode(device="trucki",send=True),"")
        await a.mode(a.Mode(device="trucki",send=True),KEY)
        for scenario in ("cancel","restart","changed","expired","offline","mode"):
            token = (await a.prepare(body,KEY))["token"]
            if scenario=="cancel":
                await a.discard(token,KEY)
            elif scenario=="restart":
                store.doc["pending"]["boot"]="old"
            elif scenario=="expired":
                store.doc["pending"]["created"]-=31
            elif scenario=="changed":
                row["grid_power"]+=1
            elif scenario=="offline":
                a.mqtt._mqtt_state["connected"]=False
            else:
                await a.mode(a.Mode(device="trucki",send=False),KEY)
            with pytest.raises(a.HTTPException):
                await a.confirm(token,KEY)
            a.mqtt._mqtt_state["connected"]=True
            await a.mode(a.Mode(device="trucki",send=True),KEY)
        dispatch.assert_not_called()
        token = (await a.prepare(body,KEY))["token"]
        await asyncio.gather(a.confirm(token,KEY),a.confirm(token,KEY),return_exceptions=True)
        dispatch.assert_awaited_once_with("trucki",SPEC,401)
        assert store.doc["last"]["old"] == 300
    asyncio.run(run())


def test_zero_and_missing(monkeypatch):
    monkeypatch.setattr(routes,"get_config",AsyncMock(return_value={"devices":{"ahoy":{"ip":"localhost"}}}))
    post = AsyncMock(return_value=SimpleNamespace(status_code=200,headers={},text="ok"))
    monkeypatch.setattr(routes.httpx.AsyncClient,"post",post)
    with pytest.raises(a.HTTPException):
        asyncio.run(routes.control_hoymiles(server.HoymilesControl(action="limit")))
    post.assert_not_called()
    asyncio.run(routes.control_hoymiles(server.HoymilesControl(action="limit",value=0)))
    assert post.await_args.kwargs["json"]["val"] == 0
    asyncio.run(a.dispatch("ahoy",dict(host="localhost",interface=0),0))
    assert post.await_args.kwargs["json"]["val"] == 0
    publish = Mock(return_value=SimpleNamespace(rc=0))
    monkeypatch.setitem(a.mqtt._mqtt_state,"client",SimpleNamespace(publish=publish))
    asyncio.run(a.dispatch("trucki",SPEC,0))
    publish.assert_called_once_with("Trucki/ACSETPOINTOVR","0",qos=0,retain=False)

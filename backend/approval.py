"""Single-use local approvals. No background execution or retries."""
import asyncio
import json
import os
import secrets
from datetime import datetime, timezone
from typing import Literal

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict

import mqtt_client as mqtt
from assist import evaluate, number
from server import db, get_config

router = APIRouter(prefix="/assist")
Device = Literal["trucki", "ahoy"]
Profile = Literal["Normalbetrieb", "Reserve", "Wartung", "Rücknahme"]
BOOT = secrets.token_hex(16)
LOCK = asyncio.Lock()


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device: Device
    profile: Profile


class Mode(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device: Device
    send: bool


def now():
    return datetime.now(timezone.utc)


def authorize(key):
    expected = os.getenv("SOLAR_OPERATOR_KEY", "")
    if len(expected) < 24 or not secrets.compare_digest(expected.encode(), (key or "").encode()):
        raise HTTPException(403, "Bedienerschlüssel fehlt oder ungültig")


def commissioning(device, cfg):
    try:
        spec = json.loads(os.getenv("SOLAR_APPROVALS", "{}"))[device]
        dev = cfg["devices"][device]
        broker = cfg["mqtt"]
        if (dev["enabled"] is True and broker["enabled"] is True
                and spec["host"] == dev["ip"] and spec["broker"] == broker["host"]
                and spec["port"] == broker["port"] and isinstance(spec["firmware"], str)
                and spec["firmware"].strip()
                and spec["interface"] == (mqtt.trucki_prefix() if device == "trucki" else dev["inverter_id"])
                and all(spec[k] is True for k in ("writable", "rollback", "exclusive", "feedback"))
                and type(spec["min"]) is int and type(spec["max"]) is int
                and 0 <= spec["min"] < spec["max"]
                and (device != "ahoy" or (type(spec["interface"]) is int and spec["max"] <= 1500))):
            return spec
    except (ValueError, KeyError, TypeError):
        pass
    return None


def fresh(ts):
    seconds = mqtt.mqtt_age_s(ts)
    return seconds is not None and 0 <= seconds <= 30


def reading(device, spec):
    if device == "trucki":
        raw = mqtt._mqtt_data["trucki"]
        stamp = raw.get("rule_ts", {}).get("ACSETPOINT")
        value = number(raw["raw"].get("ACSETPOINT"))
        source = mqtt.fetch_trucki_from_mqtt() or {}
        ac = source.get("ac_display_w")
    else:
        raw = mqtt._mqtt_data["ahoy"]
        stamp = raw.get("power_ts", {}).get("HM1500/ack_pwr_limit")
        pct = number(raw["raw"].get("HM1500/ack_pwr_limit"))
        value = pct * 15 if pct is not None and 0 <= pct <= 100 else None
        source = mqtt.fetch_ahoy_from_mqtt() or {}
        ac = source.get("total_power")
    valid = source.get("online") and fresh(stamp) and value is not None and value == int(value)
    if device == "ahoy" and spec and source.get("max_power_w") not in (None, 1500):
        valid = False
    return dict(old=int(value) if valid else None, stamp=stamp,
                actual=number(ac) if fresh(source.get("power_ts")) else None, power_ts=source.get("power_ts"))


def inputs():
    t = mqtt.fetch_trucki_from_mqtt() or {}
    s = mqtt.fetch_shelly_from_mqtt() or {}
    a = mqtt.fetch_ahoy_from_mqtt() or {}
    shunt = mqtt.fetch_smartshunt_from_mqtt()
    return dict(ts=s.get("_ts"), demo=False, grid_valid=bool(s.get("online") and fresh(s.get("_ts"))),
                grid_power=s.get("total_power"), smartshunt_status=shunt.get("status"),
                sun_ready=bool(t.get("manual_mode_verified") and t.get("ac_output") and fresh(t.get("power_ts"))),
                sun_min=t.get("min_power_w"), trucki_max_w=t.get("max_power_w"),
                trucki_ac_output_w=t.get("ac_display_w"), sun_target=t.get("target_w"),
                pv_hoymiles_w=a.get("total_power"))


def proposal(device, profile, row, read, spec, last):
    rule = evaluate(row, now())
    reasons = rule["blocked"].copy()
    old, actual = read["old"], read["actual"]
    target = None
    if old is None or actual is None:
        reasons.append("Aktueller Sollwert oder AC-Messung fehlt")
    if profile == "Wartung":
        reasons.append("Wartung sperrt Änderungen")
    if not reasons:
        if profile == "Rücknahme":
            if not last or last["target"] != old or last.get("identity") != spec:
                reasons.append("Kein passender bestätigter Ausgangswert")
            else:
                target = last["old"]
        elif device == "trucki":
            target = round(rule["target_w"]) if profile == "Normalbetrieb" else round(row["sun_min"])
        elif profile == "Reserve":
            reasons.append("Reserve reduziert nur die Speicherentladung")
        else:
            target = min(old, max(0, round(actual + rule["delta_w"])))
        if target == old:
            reasons.append("Keine Änderung erforderlich")
    if not spec:
        reasons.append("Geräteprüfung oder Schreibrecht fehlt")
    elif old is not None and target is not None:
        lo, hi = spec["min"], spec["max"]
        if device == "trucki":
            lo, hi = max(lo, row["sun_min"]), min(hi, row["trucki_max_w"])
        if not (lo <= old <= hi and lo <= target <= hi):
            reasons.append("Ziel oder Rücknahme außerhalb der Freigabe")
    return dict(device=device, profile=profile, old=old, target=target, blocked=reasons,
                reason={"Reserve":"Speicherentladung auf Minimum begrenzen", "Wartung":"Keine Eingriffe",
                        "Rücknahme":"Vorherigen Sollwert wiederherstellen"}.get(profile,
                        f"Netzabweichung {rule['delta_w']} W" if rule["delta_w"] is not None else "Netzwert fehlt"),
                effect=("Keine Änderung" if target is None or target == old else
                        "AC-Leistung begrenzen, Netzbezug kann steigen" if target < old else
                        "Mehr AC-Leistung möglich, Netzbezug kann sinken"))


async def context(device):
    cfg = await get_config()
    state = await db.approvals.find_one({"_id":device}) or {}
    spec = commissioning(device, cfg)
    if cfg.get("demo_mode") is not False or not mqtt._mqtt_state.get("connected"):
        spec = None
    return cfg, state, spec


def plan(device, profile, state, spec):
    row = inputs()
    read = reading(device, spec)
    item = proposal(device, profile, row, read, spec, state.get("last"))
    last = state.get("last")
    if last and last.get("identity") == spec and (
        (read["stamp"] or "") <= last["at"] or (read["power_ts"] or "") <= last["at"]
    ):
        item["blocked"].append("Neue Rückmeldung und AC-Messung abwarten")
    if state.get("enabled_for") != spec or not spec:
        item["blocked"].append("Nur Empfehlungen")
    return dict(item=item, identity=spec, grid=row["grid_power"], ac=read["actual"],
                minimum=row["sun_min"], maximum=row["trucki_max_w"], net_target=row["sun_target"])


@router.get("/devices")
async def devices():
    result = []
    for device in ("trucki", "ahoy"):
        cfg, state, spec = await context(device)
        last = state.get("last")
        read = reading(device, spec)
        report = None
        if last:
            same = spec and last["identity"] == spec
            report = dict(sent=last["sent"], response=last["response"], at=last["at"],
                          target=last["target"], before=last["actual"],
                          feedback=read["old"] if same and (read["stamp"] or "") > last["at"] else None,
                          after=read["actual"] if same and (read["power_ts"] or "") > last["at"] else None)
        result.append(dict(device=device, firmware=(spec or {}).get("firmware"),
                           enabled=bool(spec and state.get("enabled_for") == spec),
                           ready=bool(spec), report=report,
                           profiles=[plan(device, profile, state, spec)["item"]
                                     for profile in ("Normalbetrieb", "Reserve", "Wartung", "Rücknahme")]))
    return {"devices":result, "instances":cfg["victron_mqtt"]["instances"]}


@router.put("/mode")
async def mode(body: Mode, x_operator_key: str = Header("")):
    authorize(x_operator_key)
    async with LOCK:
        _, _, spec = await context(body.device)
        if body.send and not spec:
            raise HTTPException(409, "Gerät nicht freigegeben")
        await db.approvals.update_one({"_id":body.device}, {"$set":{"enabled_for":spec if body.send else None},
                                                          "$unset":{"pending":""}}, upsert=True)
    return {"ok":True}


@router.post("/prepare")
async def prepare(body: Selection, x_operator_key: str = Header("")):
    authorize(x_operator_key)
    async with LOCK:
        _, state, spec = await context(body.device)
        checked = plan(body.device, body.profile, state, spec)
        if checked["item"]["blocked"]:
            raise HTTPException(409, "Vorschlag gesperrt. Stand aktualisieren.")
        token = secrets.token_hex(24)
        pending = dict(token=token, boot=BOOT, checked=checked, created=now().timestamp())
        result = await db.approvals.update_one({"_id":body.device,"enabled_for":spec},
                                               {"$set":{"pending":pending}})
        if not result.matched_count:
            raise HTTPException(409, "Freigabe geändert")
        return {"token":token, "item":checked["item"]}


async def dispatch(device, spec, value):
    if device == "trucki":
        info = mqtt._mqtt_state["client"].publish(spec["interface"] + "/ACSETPOINTOVR",
                                                  str(value), qos=0, retain=False)
        return ("An MQTT übergeben" if info.rc == 0 else "MQTT abgelehnt", "Keine Gerätequittung")
    async with httpx.AsyncClient(timeout=3, trust_env=False, follow_redirects=False) as client:
        response = await client.post(f"http://{spec['host']}/api/ctrl", json={
            "id":spec["interface"], "cmd":"limit_nonpersistent_absolute", "val":value})
        return "HTTP gesendet", f"HTTP {response.status_code} · Rücklesung prüfen"


@router.delete("/pending/{token}")
async def discard(token: str, x_operator_key: str = Header("")):
    authorize(x_operator_key)
    await db.approvals.update_one({"pending.token":token}, {"$unset":{"pending":""}})
    return {"ok":True}


@router.post("/confirm/{token}")
async def confirm(token: str, x_operator_key: str = Header("")):
    authorize(x_operator_key)
    async with LOCK:
        state = await db.approvals.find_one_and_update({"pending.token":token, "pending.boot":BOOT},
                                                       {"$unset":{"pending":""}})
        if not state:
            raise HTTPException(409, "Bestätigung verbraucht oder abgelaufen")
        device, pending = state["_id"], state["pending"]
        _, current, spec = await context(device)
        item = pending["checked"]["item"]
        checked = plan(device, item["profile"], current, spec)
        if (not 0 <= now().timestamp() - pending["created"] <= 30 or checked != pending["checked"]
                or checked["item"]["blocked"]):
            raise HTTPException(409, "Stand geändert. Neu berechnen und erneut bestätigen.")
        last = dict(at=now().isoformat(), target=item["target"], old=item["old"], identity=spec,
                    actual=checked["ac"], sent="Versand unklar", response="Keine Antwort")
        saved = await db.approvals.update_one({"_id":device, "enabled_for":spec}, {"$set":{"last":last}})
        if not saved.matched_count:
            raise HTTPException(409, "Freigabe aufgehoben")
        _, final_state, final_spec = await context(device)
        if (final_spec != spec or final_state.get("enabled_for") != spec
                or not 0 <= now().timestamp() - pending["created"] <= 30
                or plan(device, item["profile"], current, spec) != checked):
            await db.approvals.update_one({"_id":device, "last.at":last["at"]},
                                          {"$set":{"last":current.get("last")}})
            raise HTTPException(409, "Messung geändert. Bitte erneut prüfen.")
        try:
            sent, response = await dispatch(device, spec, item["target"])
        except (httpx.HTTPError, OSError, AttributeError, ValueError):
            sent, response = "Versand unklar", "Verbindung prüfen, kein automatischer Neuversand"
        await db.approvals.update_one({"_id":device,"last.at":last["at"]},
                                      {"$set":{"last.sent":sent,"last.response":response}})
        return {"sent":sent, "response":response}

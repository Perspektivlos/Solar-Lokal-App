import asyncio
import os
import shutil
from datetime import date, datetime, timedelta, timezone
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from server import db, get_config
from assist import SOURCES, age, compare, evaluate, hourly, replay, windows
from verlauf import load_day_rows

router = APIRouter(prefix="/assist")
LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12")))


class Settings(BaseModel):
    enabled: bool = False
    host: str = ""
    port: int = Field(11434, ge=1, le=65535)
    model: str = Field("", max_length=128, pattern=r"^[a-zA-Z0-9._:/-]*$")
    revision: str = ""


class Question(BaseModel):
    revision: str
    ts: str | None = None
    question: str = Field("", max_length=400)


@router.get("/settings")
async def settings():
    return await db.assist.find_one({"_id": "ollama"}, {"_id": 0}) or Settings().model_dump()


@router.put("/settings")
async def save(body: Settings):
    if body.enabled or body.host:
        try:
            ip = IPv4Address(body.host)
            if not any(ip in net and ip not in (net.network_address, net.broadcast_address) for net in LAN):
                raise ValueError
        except ValueError:
            raise HTTPException(422, "Private IPv4-Adresse erforderlich")
    if body.enabled and not body.model:
        raise HTTPException(422, "Modell fehlt")
    doc = {**body.model_dump(), "revision": uuid4().hex}
    await db.assist.replace_one({"_id": "ollama"}, doc, upsert=True)
    return doc


async def latest():
    demo = bool((await get_config()).get("demo_mode", True))
    return await db.snapshots.find_one({"demo": demo}, {"_id": 0}, sort=[("ts", -1)]) or {}


@router.get("/rule")
async def rule():
    return evaluate(await latest(), datetime.now(timezone.utc))


async def guard(revision):
    cfg = await settings()
    if not cfg["enabled"] or revision != cfg["revision"]:
        raise HTTPException(409, "KI ausgeschaltet oder Konfiguration geändert")
    return cfg


async def ollama(revision, messages=None):
    cfg = await guard(revision)
    url = f"http://{cfg['host']}:{cfg['port']}/api/"
    try:
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as client:
            if messages is None:
                response = await client.get(url + "tags", timeout=4)
                names = [m["name"] for m in response.raise_for_status().json()["models"]]
                result = {"available": any(n in (cfg["model"], cfg["model"] + ":latest") for n in names)}
            else:
                response = await client.post(url + "chat", timeout=45, json={
                    "model": cfg["model"], "messages": messages, "stream": False})
                answer = response.raise_for_status().json()["message"]["content"]
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError
                result = {"answer": answer[:4000]}
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise HTTPException(503, "Nicht erreichbar")
    await guard(revision)
    return result


@router.post("/check")
async def check(body: Question):
    return await ollama(body.revision)


@router.post("/explain")
async def explain(body: Question):
    if body.ts:
        demo = bool((await get_config()).get("demo_mode", True))
        snapshot = await db.snapshots.find_one({"ts": body.ts, "demo": demo}, {"_id": 0})
        decision = evaluate(snapshot or {}, datetime.now(timezone.utc))
    else:
        decision = await rule()
    if body.ts != decision["ts"]:
        raise HTTPException(409, "Messung geändert. Regel aktualisieren.")
    messages = [
        {"role": "system", "content": "Erkläre kurz auf Deutsch die SUN-Regel. Ziel = AC-Ist + Netzabweichung, "
         "begrenzt auf Gerätebereich. Nenne Datenlücken und Sperren. Keine neuen Zielwerte oder Befehle. "
         + str(decision)},
        {"role": "user", "content": body.question or "Was bedeutet das Ergebnis?"}]
    result = await ollama(body.revision, messages)
    return {"answer": " · ".join([*decision["notes"], result["answer"]])}


@router.get("/history/{day}")
async def history(day: date, watts: int = 500, minutes: int = 15, locked: bool = False):
    if not (1 <= watts <= 50000 and 1 <= minutes <= 1440):
        raise HTTPException(422, "Leistung oder Mindestlaufzeit ungültig")
    rows = await load_day_rows(db, day, live_only=True, fields=(
        "ts", "demo", *SOURCES, "sun_ready", "sun_min", "sun_target", "grid_valid",
        "grid_power", "trucki_ac_output_w", "trucki_max_w", "smartshunt_status", "pv_hoymiles_w"))
    refs = []
    for i in range(1, 8):
        refs.append(hourly(await load_day_rows(db, day - timedelta(days=i), live_only=True,
                                               fields=("ts", "demo", *SOURCES))))
    return {"sources": compare(hourly(rows), refs), "simulation": replay(rows),
            "windows": windows(rows, watts, minutes, locked)}


@router.get("/health")
async def health():
    result = dict(free_gib=None, backup=None, database=False, age_s=None)
    try:
        result["free_gib"] = round(shutil.disk_usage(Path(__file__).parent).free / 2**30, 2)
    except OSError:
        pass
    marker = os.getenv("SOLAR_BACKUP_SUCCESS_FILE")
    if marker:
        try:
            stamp = datetime.fromtimestamp(Path(marker).stat().st_mtime, timezone.utc)
            if Path(marker).is_file() and stamp <= datetime.now(timezone.utc):
                result["backup"] = stamp.isoformat()
        except (OSError, ValueError, OverflowError):
            pass
    try:
        async with asyncio.timeout(4):
            await db.command("ping")
            result["database"] = True
            seconds = age(await latest(), datetime.now(timezone.utc))
            if seconds is not None and seconds >= 0:
                result["age_s"] = int(seconds)
    except Exception:
        pass
    return result

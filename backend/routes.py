"""API-Routen (FastAPI APIRouter) – ausgelagert aus server.py."""
import asyncio
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from server import (
    get_config,
    save_config,
    restart_integrations,
    db,
    ConfigUpdate,
    HoymilesControl,
    TruckiControl,
    _mqtt_state,
    _mqtt_data,
    _influx_state,
    _poller_state,
    _retention_state,
    _cleanup_snapshots_once,
)
from collectors import collect_live
from mqtt_client import MQTT_STALE_S, mqtt_age_s, mqtt_starting, trucki_prefix
from alarms import evaluate_alarms, summarize_alarms, merge_thresholds
from discovery import discover_device, DEVICE_LABELS, annotate_changes
from smartshunt import SMARTSHUNT_INSTANCE, build_smartshunt_state
from smartshunt_routes import router as smartshunt_router
from phase2_routes import router as phase2_router
from energy_balance import _summarize_energy_rows
from energy_days import berlin_days, ensure_days, load_days, safe_first_day, summarize_day, to_buckets, utc_today
from verlauf import MAX_DAY_ROWS, local_day_bounds, local_today, map_battery_fields
from verlauf_routes import router as verlauf_router
from utilization_routes import router as utilization_router

api_router = APIRouter(prefix="/api")
api_router.include_router(smartshunt_router)
api_router.include_router(phase2_router)
api_router.include_router(verlauf_router)
from assist_routes import router as assist_router
from approval import router as approval_router
api_router.include_router(approval_router)
api_router.include_router(assist_router)
api_router.include_router(utilization_router)


# ---------- Endpoints ----------

@api_router.get("/")
async def root() -> Dict[str, Any]:
    return {"service": "solar-local-dashboard", "status": "ok"}


def _alarm_state(cfg: Dict[str, Any]):
    mqtt_enabled = bool((cfg.get("mqtt") or {}).get("enabled"))
    mqtt_connected = bool(_mqtt_state.get("connected"))
    return mqtt_enabled, mqtt_connected


def _eval_alarms(cfg: Dict[str, Any], data: Dict[str, Any]):
    ac = cfg.get("alarms") or {}
    if ac.get("enabled", True) is False:
        return []
    mqtt_enabled, mqtt_connected = _alarm_state(cfg)
    thresholds = merge_thresholds(ac)
    return evaluate_alarms(data, mqtt_connected=mqtt_connected, mqtt_enabled=mqtt_enabled, thresholds=thresholds, starting=mqtt_starting())


# ---------- Energiebilanz (kWh je Tag/Monat aus Snapshots) ----------


@api_router.get("/energy/balance")
async def energy_balance(period: str = "day", limit: int = 14, local_days: bool = False) -> Dict[str, Any]:
    period = "month" if period == "month" else "day"
    limit = max(1, min(int(limit), 60))
    if local_days and period == "day":
        days = await berlin_days(db, await get_config(), limit)
        return {"period": period, "tz": "Europe/Berlin", "buckets": to_buckets(days, period)}
    today = utc_today()
    yesterday = today - timedelta(days=1)
    first = today - timedelta(days=limit if period == "day" else limit * 31)
    # abgeschlossene Tage kommen aus `energy_days`, nur der laufende Tag aus den Messpunkten
    await ensure_days(db, safe_first_day(await get_config(), first), yesterday)
    days = await load_days(db, first, yesterday)
    current = await summarize_day(db, today)
    if current:
        days.append(current)
    return {"period": period, "buckets": to_buckets(days, period)[-limit:]}


@api_router.get("/live")
async def live() -> Dict[str, Any]:
    cfg = await get_config()
    data = await collect_live(cfg)
    data["alarms"] = _eval_alarms(cfg, data)
    return data


@api_router.get("/alarms/history")
async def alarms_history(limit: int = 50) -> Dict[str, Any]:
    limit = max(1, min(int(limit), 200))
    cur = db.alarm_events.find({}, {"_id": 0}).sort("ts", -1).limit(limit)
    rows = await cur.to_list(limit)
    return {"events": rows, "count": len(rows)}


@api_router.get("/alarms")
async def alarms() -> Dict[str, Any]:
    cfg = await get_config()
    data = await collect_live(cfg)
    items = _eval_alarms(cfg, data)
    summary = summarize_alarms(items)
    summary["timestamp"] = data.get("timestamp")
    return summary


@api_router.get("/config")
async def cfg_get() -> Dict[str, Any]:
    return await get_config()


@api_router.put("/config")
async def cfg_put(update: ConfigUpdate) -> Dict[str, Any]:
    current = await get_config()
    payload = update.model_dump(exclude_none=True)
    for key, val in payload.items():
        if isinstance(val, dict) and isinstance(current.get(key), dict):
            current[key] = {**current[key], **val}
        else:
            current[key] = val
    await save_config(current)
    # Restart integrations only when connection-relevant keys changed.
    integration_keys = {"demo_mode", "devices", "mqtt", "victron_mqtt", "influx"}
    if integration_keys & set(payload.keys()):
        await restart_integrations()
    return current


# ---------- Roadmap (editierbar, lokal persistiert) ----------

# Startinhalt: vollständiger tatsächlicher Projektstand. Wird beim ersten Abruf
# in db.roadmap gespeichert; danach zählt ausschließlich der gespeicherte Stand.
DEFAULT_ROADMAP = [
    {"id": "live-dashboard", "status": "done", "date": "2026-06", "title": "Live-Dashboard mit animiertem Energiefluss"},
    {"id": "scada-design", "status": "done", "date": "2026-06", "title": "SCADA-Control-Room-Design (DSEG7-LCD, Sora, Neon-Akzente)"},
    {"id": "device-control", "status": "done", "date": "2026-06", "title": "Geräte-Steuerung: Hoymiles-Limit & Trucki/SUN"},
    {"id": "alarms", "status": "done", "date": "2026-06", "title": "Status-Alarme + konfigurierbare Schwellwerte"},
    {"id": "diagnose", "status": "done", "date": "2026-06", "title": "Diagnose / Geräte-Selbsttest"},
    {"id": "discovery", "status": "done", "date": "2026-06", "title": "Geräte-Erkennung + Firmware-Vergleich"},
    {"id": "integrations", "status": "done", "date": "2026-06", "title": "Integrationen: Mosquitto MQTT & InfluxDB"},
    {"id": "local-start", "status": "done", "date": "2026-06", "title": "Lokaler Start ohne MongoDB + DB-Retention"},
    {"id": "grafana", "status": "done", "date": "2026-10", "title": "Grafana Auto-Provisioning (Datasource + 42-Panel-Dashboard)"},
    {"id": "scadavis", "status": "done", "date": "2026-10-07", "title": "SCADAvis-Synoptik-Vorschau + Grafana-Panel"},
    {"id": "suntimeline", "status": "done", "date": "2026-10-07", "title": "Sonnen-Tagesverlauf (Balken & Bogen umschaltbar)"},
    {"id": "favorites", "status": "done", "date": "2026-10-07", "title": "Favoriten aufs Dashboard pinnen (inkl. MPPT-Strings & Phasen)"},
    {"id": "favorites-dnd", "status": "done", "date": "2026-10-07", "title": "Favoriten per Drag-&-Drop sortieren"},
    {"id": "device-cards", "status": "done", "date": "2026-10-29", "title": "Vier große Geräte-KPI-Karten"},
    {"id": "flow-rework", "status": "done", "date": "2026-10-29", "title": "Energiefluss: Kompakt (5) / Detail (6) / Auto"},
    {"id": "flow-controls", "status": "done", "date": "2026-10-29", "title": "Fluss an/aus + Tempo-Regler (1x / 1.5x / 2x)"},
    {"id": "flow-mobile", "status": "done", "date": "2026-10-29", "title": "Hochkant-Energiefluss auf Mobilgeräten"},
    {"id": "display-settings", "status": "done", "date": "2026-10-29", "title": "Einstellungen: Akkukapazität & Karten-Beschriftungen"},
    {"id": "docs-footer", "status": "done", "date": "2026-10-29", "title": "Versions-Fußleiste, In-App-Roadmap & Anleitung"},
    {"id": "roadmap-edit", "status": "done", "date": "2026-10-29", "title": "Roadmap bearbeiten & „Was ist neu?\"-Fenster"},
    {"id": "report-page", "status": "done", "date": "2026-10-29", "title": "Projektbericht mit Zeitachse & Vorher/Nachher-Vorschau"},
    {"id": "changelog-auto", "status": "done", "date": "2026-10-29", "title": "Bericht-Änderungsliste automatisch aus der Roadmap"},
    {"id": "report-print", "status": "done", "date": "2026-10-29", "title": "Projektbericht drucken / als PDF (hell & dunkel)"},
    {"id": "flow-scada-dseg7", "status": "done", "date": "2026-10-30", "title": "Energiefluss im SCADA-Stil: DSEG7-Leistungswerte, Lichtbalken und runde Photonen"},
    {"id": "day-balance", "status": "done", "date": "2026-11-01", "title": "Tagesbilanz fachlich geprüft: PV, Batterie, Netz und Haus per Trapez-Integration"},
    {"id": "device-yields", "status": "done", "date": "2026-11-02", "title": "Stabile und korrekte Tageserträge je PV-Gerät"},
    {"id": "smartshunt-phase1", "status": "done", "date": "2026-11-05", "title": "SmartShunt IP65 300A Phase 1: Vorschau und lokaler Hardwareprüflauf freigegeben"},
    {"id": "smartshunt-phase2", "status": "done", "date": "2026-11-06", "title": "SmartShunt Phase 2 kanonisch übernommen (DC-Batteriequelle, Trucki/SUN nur AC)"},
    {"id": "smartshunt-influx", "status": "done", "date": "2026-11-06", "title": "SmartShunt Live-Felder in InfluxDB verifiziert"},
    {"id": "smartshunt-offline-contract", "status": "done", "date": "2026-11-28", "title": "Trucki/SUN offline ohne Batterie-Fallback oder Restfluss"},
    {"id": "sparklines", "status": "planned", "date": "Phase 2", "title": "Mini-Sparklines (15-Min-Trend) in den Geräte-Karten"},
    {"id": "roadmap-extra", "status": "planned", "date": "Phase 2", "title": "Roadmap: Notizen, Links, Tags & Filter je Punkt"},
    {"id": "threshold-alarms", "status": "planned", "date": "Phase 3", "title": "Schwellwert-Farbalarme je Karte / Kachel"},
    {"id": "alarm-push", "status": "planned", "date": "Zukunft", "title": "Push-Benachrichtigung bei kritischen Alarmen (vorerst zurückgestellt)"},
    {"id": "docs-pdf", "status": "planned", "date": "Phase 3", "title": "Anleitung / Roadmap als Druck- / PDF-Ansicht exportieren"},
    {"id": "more-device-texts", "status": "planned", "date": "Phase 3", "title": "Weitere Gerätetexte in den Einstellungen editierbar"},
    {"id": "synoptic-svg", "status": "planned", "date": "Phase 3", "title": "Eigenes Synoptik-SVG final ins Grafana-Panel einhängen"},
    {"id": "manufacturer-manuals", "status": "planned", "date": "Zukunft", "title": "Hersteller-Handbücher für alle Geräte in der App hinterlegen"},
    {"id": "smartshunt-protocol-export", "status": "planned", "date": "Zukunft", "title": "SmartShunt-Hardwareprotokoll direkt als PDF und JSON exportieren"},
    {"id": "grafana-device-link", "status": "planned", "date": "Zukunft", "title": "Knopf je Gerätekarte, der das passende Grafana-Dashboard öffnet"},
    {"id": "grafana-utilization", "status": "planned", "date": "Zukunft", "title": "Tagesauslastung je Gerät nach InfluxDB schreiben und in Grafana über Monate zeigen"},
    {"id": "util-recompute", "status": "planned", "date": "Verbesserung", "title": "Gespeicherte Auslastungstage neu berechnen, wenn Messwerte nachträglich eingespielt werden"},
    {"id": "verlauf-tageswahl", "status": "done", "date": "2026-11-29", "title": "Verlauf: Tageswahl, Tagesvergleich, Spitzentag und A4-Druckansicht"},
    {"id": "verlauf-mobile", "status": "done", "date": "2026-11-30", "title": "Verlauf fürs Handy: Kopfzeile, Diagramme, Bilanz als Kennzahlen-Karten, skalierte Druckansicht"},
    {"id": "retention-21", "status": "done", "date": "2026-11-30", "title": "Automatische Aufbewahrung auf 21 Tage verkürzt (Messwerte, Alarme, SmartShunt-Daten)"},
    {"id": "header-footer-161", "status": "done", "date": "2026-11-30", "title": "v1.6.1: Demo-Hinweis in der Kopfzeile, Uhr rechts im Dashboard, Fußleiste neu angeordnet"},
    {"id": "energy-days", "status": "done", "date": "2026-11-30", "title": "Tageswerte dauerhaft gespeichert (bleiben nach dem Löschen der Messpunkte)"},
    {"id": "grafana-geraete", "status": "done", "date": "2026-11-30", "title": "Grafana Phase 2: Geräte-Detail je Gerät mit Online-Zeitleiste und Menü „Gerät wählen“"},
    {"id": "influx-grafana-alignment", "status": "done", "date": "2026-11-30", "title": "InfluxDB-Messstruktur nach Bereich, Tagesbilanz und Grafana-Dashboards (an der Anlage bestätigt)"},
    {"id": "trucki-mqtt-casing", "status": "done", "date": "2026-12-06", "title": "Trucki per MQTT in jeder Schreibweise (trucki/Trucki/TRUCKI), Typenschild aus MQTT, 60-s-Startschonfrist gegen Fehlalarme"},
    {"id": "stale-detection", "status": "done", "date": "2026-12-06", "title": "Geräteausfall erkennen: MQTT-Werte älter als 2 min → HTTP-Prüfung, sonst offline + Alarm"},
    {"id": "battery-calc-2s3p", "status": "done", "date": "2026-12-06", "title": "Akku-Rechner mit Modulspannung je Modul (z. B. 6× 25,6 V → 2S3P); Stand in der Fußleiste = Build-Datum"},
    {"id": "mqtt-grace-reconnect", "status": "done", "date": "2026-12-07", "title": "MQTT-Schonfrist begrenzt: Neuverbindungen starten sie höchstens alle 10 min neu – Verbindungsalarme bleiben nicht dauerhaft aus"},
    {"id": "mqtt-callback-api", "status": "done", "date": "2026-12-07", "title": "MQTT-Bibliothek: Verbindungs-Callbacks ausdrücklich auf CallbackAPIVersion 2 umgestellt"},
    {"id": "alarm-restart-close", "status": "done", "date": "2026-12-07", "title": "Alarm-Historie: beim Neustart offene Alarme werden als „behoben (Neustart)“ abgeschlossen"},
    {"id": "smartshunt-ttg-charging", "status": "done", "date": "2026-12-07", "title": "SmartShunt-Restlaufzeit nur beim Entladen, beim Laden leer statt alter Wert"},
    {"id": "diagnose-mqtt-age", "status": "done", "date": "2026-12-07", "title": "Diagnose: Alter der letzten MQTT-Werte je Gerät (aktuell/veraltet)"},
    {"id": "device-utilization", "status": "done", "date": "2026-12-07", "title": "Auslastung je Gerät pro Tag/Monat mit Hinweisen zu Abregelung, Unter- und Nullertrag"},
    {"id": "util-hint-timeline", "status": "done", "date": "2026-12-09", "title": "Hinweis-Verlauf je Gerät im Monat: Tage mit Abregelung/schwachem Ertrag, Klick öffnet den Tag"},
    {"id": "preview-index", "status": "done", "date": "2026-12-07", "title": "Übersichtsseite aller Vorschauseiten (/vorschau)"},
    {"id": "folder-cleanup", "status": "done", "date": "2026-12-07", "title": "Aufgeräumt: Bausteine in components/dcac, Vorschauseiten gebündelt, alte Testberichte archiviert"},
    {"id": "util-month-axis", "status": "done", "date": "2026-12-09", "title": "Auslastung: Monatsdiagramm mit allen Tagen, „Keine Messwerte an diesem Tag“"},
    {"id": "roadmap-sync", "status": "done", "date": "2026-12-09", "title": "Roadmap ergänzt sich bei Updates automatisch; eigene Änderungen und Löschungen bleiben erhalten"},
    {"id": "docs-refresh-1209", "status": "done", "date": "2026-12-09", "title": "Anleitung und Projektbericht auf den Stand v1.7.0 gebracht"},
    {"id": "docs-sync-v171", "status": "done", "date": "2026-12-14", "title": "Doku an v1.7.1 angeglichen: CT 220, InfluxDB-Org „Solar Lokal“, Proxmox-Anleitung wiederhergestellt"},
    {"id": "trucki-control-test", "status": "planned", "date": "Anlage", "title": "Trucki-Steuerbefehle an der Anlage testen (Readonly aus) und REBOOTOVR-Payload prüfen"},
    {"id": "ahoy-night-alarm", "status": "planned", "date": "Anlage", "title": "AhoyDTU nachts nicht erreichbar: nächtlichen Alarm „nicht erreichbar“ klären, ggf. Nachtmodus"},
    {"id": "gap-2026-12-10", "status": "planned", "date": "Anlage", "title": "Datenlücke 10.12.2026 (ca. 08:08–18:41 Uhr, keine Influx-Werte) per Logs klären"},
    {"id": "potential-improvements", "status": "planned", "date": "Fortlaufend", "title": "Bestätigte potenzielle Verbesserungen priorisiert abarbeiten"},
]


class RoadmapUpdate(BaseModel):
    items: List[Dict[str, Any]]


# Frühere Fassungen geänderter Punkte: im Altbestand (ohne `shipped`) gelten sie als unverändert übernommen.
LEGACY_DEFAULTS = {
    "mqtt-grace-reconnect": {"id": "mqtt-grace-reconnect", "status": "planned", "date": "Verbesserung", "title": "MQTT-Schonfrist begrenzen: bei häufigen Neuverbindungen (öfter als 1×/Minute) dürfen Verbindungsalarme nicht dauerhaft ausbleiben"},
    "mqtt-callback-api": {"id": "mqtt-callback-api", "status": "planned", "date": "Verbesserung", "title": "MQTT-Bibliothek: veraltete Einstellung beim Verbindungsaufbau (CallbackAPIVersion) ausdrücklich setzen"},
    "alarm-push": {"id": "alarm-push", "status": "planned", "date": "Phase 3", "title": "Push-Benachrichtigung bei kritischen Alarmen"},
    "smartshunt-phase2": {"id": "smartshunt-phase2", "status": "done", "date": "2026-11", "title": "SmartShunt Phase 2 kanonisch übernehmen"},
    "smartshunt-influx": {"id": "smartshunt-influx", "status": "done", "date": "2026-11", "title": "SmartShunt Live-Felder in InfluxDB verifizieren"},
    "smartshunt-protocol-export": {"id": "smartshunt-protocol-export", "status": "planned", "date": "2026-11", "title": "SmartShunt-Hardwareprotokoll direkt als PDF und JSON exportieren"},
}


def merge_roadmap(items: List[Dict[str, Any]], shipped: Optional[Dict[str, Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """Standard-Einträge eines Updates einpflegen: neue ergänzen, unveränderte nachziehen;
    vom Nutzer bearbeitete oder gelöschte Einträge bleiben. Ohne `shipped` (Altbestand):
    fehlende ergänzen, frühere Standardfassungen und Statusfortschritte auf „erledigt“ übernehmen."""
    # Collapse identical copies only. Never discard divergent user edits.
    merged = []
    for item in items:
        if item not in merged:
            merged.append(dict(item))
    index = {i.get("id"): n for n, i in enumerate(merged)}
    for default in DEFAULT_ROADMAP:
        n = index.get(default["id"])
        if n is None:
            if shipped is None or default["id"] not in shipped:
                merged.append(dict(default))
            continue
        current = merged[n]
        if current == default:
            continue
        if shipped is not None and current == shipped.get(default["id"]):
            merged[n] = dict(default)
        elif shipped is None and (current == LEGACY_DEFAULTS.get(default["id"]) or (default["status"] == "done" and current.get("status") != "done")):
            merged[n] = dict(default)
    return merged


@api_router.get("/roadmap")
async def roadmap_get() -> Dict[str, Any]:
    doc = await db.roadmap.find_one({"_id": "main"})
    shipped_now = {d["id"]: d for d in DEFAULT_ROADMAP}
    if not doc or "items" not in doc:
        await db.roadmap.update_one({"_id": "main"}, {"$set": {"items": DEFAULT_ROADMAP, "shipped": shipped_now}}, upsert=True)
        return {"items": DEFAULT_ROADMAP}
    # An empty legacy list can be an intentional deletion of every item.
    previous = doc.get("shipped")
    if previous is None and not doc["items"]:
        previous = shipped_now
    items = merge_roadmap(doc["items"], previous)
    if items != doc["items"] or doc.get("shipped") != shipped_now:
        await db.roadmap.update_one({"_id": "main"}, {"$set": {"items": items, "shipped": shipped_now}})
    return {"items": items}


@api_router.put("/roadmap")
async def roadmap_put(update: RoadmapUpdate) -> Dict[str, Any]:
    items = [
        {
            "id": str(it.get("id") or ""),
            "title": str(it.get("title") or "").strip(),
            "status": it.get("status") if it.get("status") in ("done", "wip", "planned") else "planned",
            "date": str(it.get("date") or ""),
        }
        for it in update.items
        if str(it.get("title") or "").strip()
    ]
    await db.roadmap.update_one({"_id": "main"}, {"$set": {"items": items, "shipped": {d["id"]: d for d in DEFAULT_ROADMAP}}}, upsert=True)
    return {"items": items}


# ---------- Geräte-Erkennung / Anlagendokumentation ----------

async def _save_device_info(result: Dict[str, Any]) -> Dict[str, Any]:
    """Persistiert das Erkennungs-Ergebnis als Doku. Bei Fehlern bleiben die
    zuletzt erfolgreich erkannten Kenndaten erhalten (Plan: auch offline sichtbar)."""
    key = result["device"]
    existing = await db.device_info.find_one({"_id": key}) or {}
    if result["status"] == "error":
        doc = {
            "device": key,
            "device_label": result["device_label"],
            "status": "error",
            "error": result.get("error"),
            "ip": result.get("ip"),
            "last_attempt_at": result["detected_at"],
            "fields": existing.get("fields", []),
            "firmware": existing.get("firmware"),
            "detected_at": existing.get("detected_at"),
            "changed_count": 0,
            "prev_detected_at": existing.get("prev_detected_at"),
        }
    else:
        prev_fields = {f["label"]: f["value"] for f in (existing.get("fields") or [])}
        changed = annotate_changes(result["fields"], prev_fields)
        doc = {
            "device": key,
            "device_label": result["device_label"],
            "status": result["status"],
            "error": None,
            "fields": result["fields"],
            "firmware": result.get("firmware"),
            "ip": result.get("ip"),
            "detected_at": result["detected_at"],
            "last_attempt_at": result["detected_at"],
            "changed_count": changed,
            "prev_detected_at": existing.get("detected_at"),
        }
    await db.device_info.update_one({"_id": key}, {"$set": doc}, upsert=True)
    return doc


@api_router.get("/devices/info")
async def devices_info() -> Dict[str, Any]:
    cur = db.device_info.find({}, {"_id": 0})
    rows = await cur.to_list(50)
    return {"devices": rows}


@api_router.post("/devices/discover-all")
async def devices_discover_all() -> Dict[str, Any]:
    cfg = await get_config()
    keys = list(DEVICE_LABELS.keys())
    results = await asyncio.gather(*[discover_device(cfg, k) for k in keys])
    docs = [await _save_device_info(r) for r in results]
    return {"devices": docs}


@api_router.post("/devices/{key}/discover")
async def devices_discover(key: str) -> Dict[str, Any]:
    if key not in DEVICE_LABELS:
        raise HTTPException(404, f"Unbekanntes Gerät: {key}")
    cfg = await get_config()
    result = await discover_device(cfg, key)
    return await _save_device_info(result)


@api_router.get("/history")
async def history(range: str = "1h") -> Dict[str, Any]:
    minutes = {"1h": 60, "3h": 180, "6h": 360, "12h": 720, "24h": 1440}.get(range, 60)
    since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    cur = db.snapshots.find({"ts": {"$gte": since.isoformat()}}, {"_id": 0}).sort("ts", -1).limit(10000)
    rows = (await cur.to_list(10000))[::-1]  # neueste behalten, dann chronologisch
    for row in rows:
        map_battery_fields(row)
    # downsample if too many points
    if len(rows) > 600:
        step = max(1, len(rows) // 600)
        rows = rows[::step]
    return {"range": range, "points": rows}


@api_router.get("/today")
async def today(day_offset: int = 0) -> Dict[str, Any]:
    """Trapez-integration for one Berlin calendar day; day_offset=1 returns yesterday."""
    day_offset = max(0, min(int(day_offset), 3650))
    now = datetime.now(timezone.utc)
    day_start, day_end = local_day_bounds(local_today(now) - timedelta(days=day_offset))
    day_end = min(now, day_end)
    cur = db.snapshots.find(
        {"ts": {"$gte": day_start.isoformat(), "$lt": day_end.isoformat()}},
        {"_id": 0},
    ).sort("ts", 1).limit(MAX_DAY_ROWS)
    rows = await cur.to_list(MAX_DAY_ROWS)
    return _summarize_energy_rows(rows)


@api_router.post("/control/hoymiles")
async def control_hoymiles(cmd: HoymilesControl) -> Dict[str, Any]:
    if cmd.action == "limit" and (cmd.value is None or not 0 <= cmd.value <= 1500):
        raise HTTPException(422, "HM1500 benötigt ein Limit in W (0–1500)")
    cfg = await get_config()
    if cfg.get("demo_mode"):
        return {"ok": True, "demo": True, "response": {"action": cmd.action, "value": cmd.value, "result": "Simuliert"}}
    ip = cfg["devices"]["ahoy"]["ip"]
    inv = cfg["devices"]["ahoy"].get("inverter_id", 0)
    cmd_map = {
        "limit": {"cmd": "limit_nonpersistent_absolute", "val": cmd.value},
        "start": {"cmd": "power", "val": 1},
        "stop": {"cmd": "power", "val": 0},
        "power_on": {"cmd": "power", "val": 1},
        "power_off": {"cmd": "power", "val": 0},
        "restart": {"cmd": "restart", "val": 0},
    }
    if cmd.action not in cmd_map:
        raise HTTPException(400, f"Unknown action {cmd.action}")
    payload = {"id": inv, **cmd_map[cmd.action]}
    try:
        async with httpx.AsyncClient(timeout=3.0) as c:
            r = await c.post(f"http://{ip}/api/ctrl", json=payload)
            return {"ok": r.status_code == 200, "response": r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text}
    except Exception as e:
        raise HTTPException(502, f"Ahoy DTU unreachable: {e}")


@api_router.post("/control/trucki")
async def control_trucki(cmd: TruckiControl) -> Dict[str, Any]:
    cfg = await get_config()
    if cfg.get("demo_mode"):
        return {"ok": True, "demo": True, "response": {"action": cmd.action, "value": cmd.value, "result": "Simuliert"}}

    # Neue Trucki-Firmware: Steuerung via MQTT-OVR-Topics statt HTTP
    p = trucki_prefix()
    topic_map = {
        "limit":    (f"{p}/ACSETPOINTOVR", str(int(cmd.value or 0))),
        "zepc_on":  (f"{p}/ZEPCOVR",       "1"),
        "zepc_off": (f"{p}/ZEPCOVR",       "0"),
        "restart":  (f"{p}/REBOOTOVR",     "REBOOTOVR"),
        "max":      (f"{p}/MAXPOWEROVR",   str(int(cmd.value or 0))),
        "min":      (f"{p}/MINPOWEROVR",   str(int(cmd.value or 0))),
        "target":   (f"{p}/TARGETOVR",     str(int(cmd.value or 0))),
    }
    if cmd.action == "limit" and cmd.value is None:
        raise HTTPException(400, "value (W) erforderlich für limit")
    if cmd.action not in topic_map:
        raise HTTPException(400, f"Unknown action {cmd.action}")

    mqtt_cl = _mqtt_state.get("client")
    if mqtt_cl and _mqtt_state.get("connected"):
        topic, payload = topic_map[cmd.action]
        try:
            info = mqtt_cl.publish(topic, payload, qos=0, retain=False)
            return {"ok": True, "via": "mqtt", "response": {"topic": topic, "payload": payload, "mid": info.mid}}
        except Exception as e:
            raise HTTPException(502, f"MQTT publish failed: {e}")

    # Fallback: alte HTTP-Firmware (Legacy)
    ip = cfg["devices"]["trucki"]["ip"]
    if cmd.action == "limit":
        url = f"http://{ip}/Limit?L={int(cmd.value)}"
    elif cmd.action in ("zepc_on", "zepc_off"):
        url = f"http://{ip}/{cmd.action.replace('_', '/')}"
    elif cmd.action == "restart":
        url = f"http://{ip}/restart"
    else:
        raise HTTPException(400, f"Action {cmd.action} requires MQTT (not connected)")
    try:
        async with httpx.AsyncClient(timeout=3.0) as c:
            r = await c.get(url)
            return {"ok": r.status_code == 200, "via": "http", "response": r.text}
    except Exception as e:
        raise HTTPException(502, f"Trucki unreachable: {e}")


@api_router.get("/integrations/status")
async def integrations_status() -> Dict[str, Any]:
    inst_summary: Dict[str, Any] = {}
    for inst, st in _mqtt_data["victron"]["instances"].items():
        inst_summary[str(inst)] = {
            "fields": len([k for k in st.keys() if not k.startswith("_")]),
            "last_msg": st.get("_ts"),
            "pv_power": st.get("Yield/Power"),
            "pv_voltage": st.get("Pv/V"),
            "battery_voltage": st.get("Dc/0/Voltage"),
            "state": st.get("State"),
        }
    return {
        "mqtt": {"connected": _mqtt_state["connected"], "last_error": _mqtt_state["last_error"], "messages": _mqtt_state["messages"]},
        "influx": {"connected": _influx_state["connected"], "last_error": _influx_state["last_error"], "writes": _influx_state["writes"]},
        "poller": {"running": _poller_state["running"], "last_write": _poller_state["last_write"], "count": _poller_state["count"]},
        "device_mqtt": {
            "ahoy_last": _mqtt_data["ahoy"]["_ts"],
            "shelly_last": _mqtt_data["shelly"]["_ts"],
            "trucki_last": _mqtt_data["trucki"]["_ts"],
            "victron_last": _mqtt_data["victron"]["_ts"],
            "trucki_keys": list((_mqtt_data["trucki"]["raw"] or {}).keys()),
        },
        "victron_mqtt": {
            "last_msg": _mqtt_data["victron"]["_ts"],
            "system_pv_power": _mqtt_data["victron"]["system"].get("Dc/Pv/Power"),
            "instances": inst_summary,
            "smartshunt": {
                "instance": SMARTSHUNT_INSTANCE,
                "last_msg": (_mqtt_data["victron"].get("batteries") or {}).get(SMARTSHUNT_INSTANCE, {}).get("_ts"),
                "fields": len([k for k in ((_mqtt_data["victron"].get("batteries") or {}).get(SMARTSHUNT_INSTANCE, {})).keys() if not k.startswith("_")]),
            },
        },
    }


# ---------- Diagnostics / Self-Test ----------

@api_router.post("/diagnostics/run")
async def diagnostics_run() -> Dict[str, Any]:
    """Runs a series of health checks against backend, MongoDB, MQTT,
    InfluxDB and each configured device. Returns one result per check."""
    cfg = await get_config()
    started = time.time()
    results: List[Dict[str, Any]] = []

    def add(name: str, ok: Optional[bool], detail: str, ms: Optional[int] = None) -> None:
        results.append({"name": name, "ok": ok, "detail": detail, "ms": ms})

    # 1. Backend itself
    add("Backend API", True, "läuft", 0)

    # 2. MongoDB
    t = time.time()
    try:
        await db.command("ping")
        snap_count = await db.snapshots.estimated_document_count()
        add("MongoDB", True, f"Ping OK · {snap_count} Snapshots gespeichert", int((time.time() - t) * 1000))
    except Exception as e:
        add("MongoDB", False, f"{type(e).__name__}: {e}", int((time.time() - t) * 1000))

    # 3. Poller
    add("Snapshot-Poller", bool(_poller_state.get("running")),
        f"{_poller_state.get('count', 0)} Snapshots · letzter Schreibvorgang: {_poller_state.get('last_write') or '–'}")

    # 4. MQTT
    mq_cfg = cfg.get("mqtt") or {}
    if not mq_cfg.get("enabled"):
        add("MQTT", None, "deaktiviert in Config")
    else:
        ok = bool(_mqtt_state.get("connected"))
        detail = (f"verbunden mit {mq_cfg.get('host')}:{mq_cfg.get('port')} · "
                  f"{_mqtt_state.get('messages', 0)} Nachrichten") if ok else \
                 f"{mq_cfg.get('host')}:{mq_cfg.get('port')} – {_mqtt_state.get('last_error') or 'nicht verbunden'}"
        add("MQTT (Mosquitto)", ok, detail)

    # 5. InfluxDB
    inf_cfg = cfg.get("influx") or {}
    if not inf_cfg.get("enabled"):
        add("InfluxDB", None, "deaktiviert in Config")
    else:
        ok = bool(_influx_state.get("connected"))
        detail = (f"verbunden · {_influx_state.get('writes', 0)} Writes") if ok else \
                 f"{inf_cfg.get('url')} – {_influx_state.get('last_error') or 'nicht verbunden'}"
        add("InfluxDB", ok, detail)

    # 5b. Retention
    ret_cfg = cfg.get("retention") or {}
    if not ret_cfg.get("enabled", True):
        add("DB-Retention", None, "deaktiviert in Config")
    else:
        days = int(ret_cfg.get("days", 30))
        last_run = _retention_state.get("last_run") or "–"
        total = _retention_state.get("total_deleted", 0)
        err = _retention_state.get("last_error")
        detail = f"behält {days} Tage · letzter Lauf: {last_run} · gelöscht gesamt: {total}"
        add("DB-Retention", err is None, detail if not err else f"{detail} · Fehler: {err}")

    # 6. Devices — check MQTT freshness first, else HTTP ping
    fresh_window_s = 90  # data younger than this counts as live
    now_dt = datetime.now(timezone.utc)
    demo = bool(cfg.get("demo_mode"))

    def is_fresh(ts: Optional[str]) -> bool:
        if not ts:
            return False
        try:
            return (now_dt - datetime.fromisoformat(ts)).total_seconds() < fresh_window_s
        except Exception:
            return False

    async def ping_http(label: str, ip: str, paths: List[str], key: str, mqtt_ts: Optional[str], extra: str = "", data_path: Optional[str] = None):
        if not cfg["devices"][key]["enabled"]:
            add(label, None, "deaktiviert in Config")
            return
        if demo:
            add(label, None, f"Demo-Modus aktiv · Mock-Werte für {ip}")
            return
        if is_fresh(mqtt_ts):
            add(label, True, f"MQTT-Daten frisch · zuletzt {mqtt_ts}{extra}")
            return
        # try HTTP
        last_err = ""
        for p in paths:
            url = f"http://{ip}{p}"
            t0 = time.time()
            try:
                async with httpx.AsyncClient(timeout=1.5) as c:
                    r = await c.get(url)
                    ms = int((time.time() - t0) * 1000)
                    if data_path and p != data_path:
                        # Weboberfläche erreichbar ≠ Messwerte vorhanden → nur Datenpfad zählt als „erkannt“
                        last_err = f"Weboberfläche antwortet (HTTP {r.status_code}), aber {data_path} liefert keine Daten"
                        if r.status_code >= 500:
                            last_err = f"HTTP {r.status_code} bei {p}"
                        continue
                    if r.status_code < 500 and (not data_path or r.status_code == 200):
                        add(label, True, f"HTTP {r.status_code} · {ip}{p}{extra}", ms)
                        return
                    last_err = f"HTTP {r.status_code} bei {p}"
            except Exception as e:
                last_err = f"{type(e).__name__}: {str(e)[:60]}"
        add(label, False, f"{ip} nicht erreichbar – {last_err}{extra}")

    devs = cfg.get("devices")
    if not isinstance(devs, dict):
        devs = {}

    def _d(name: str) -> Dict[str, Any]:
        v = devs.get(name)
        return v if isinstance(v, dict) else {}

    await asyncio.gather(
        ping_http("Shelly Pro 3EM", _d("shelly").get("ip", ""), ["/rpc/EM.GetStatus?id=0", "/"], "shelly", _mqtt_data["shelly"]["_ts"]),
        ping_http("Ahoy DTU (Hoymiles)", _d("ahoy").get("ip", ""), ["/api/system", "/"], "ahoy", _mqtt_data["ahoy"]["_ts"]),
        ping_http("Trucki2Shelly", _d("trucki").get("ip", ""), ["/jsonlive", "/"], "trucki", _mqtt_data["trucki"]["_ts"],
                  extra=" · keine frischen MQTT-Messwerte (Gerätename/Präfix prüfen)" if not is_fresh(_mqtt_data["trucki"]["_ts"]) and (cfg.get("mqtt") or {}).get("enabled") else "",
                  data_path="/jsonlive"),
        ping_http("Victron VenusOS", _d("victron").get("ip", ""), ["/api/v1/system", "/"], "victron", _mqtt_data["victron"]["_ts"]),
    )
    if demo:
        add("SmartShunt IP65 300A", None, "Demo-Modus aktiv · Instanz 290 simuliert")
    else:
        battery_raw = (_mqtt_data["victron"].get("batteries") or {}).get(SMARTSHUNT_INSTANCE, {})
        smart_state = build_smartshunt_state(battery_raw, mqtt_connected=bool(_mqtt_state.get("connected")))
        identity = smart_state.get("identity") or {}
        add(
            "SmartShunt IP65 300A",
            smart_state.get("status") == "current" and bool(identity.get("valid")),
            f"Instanz 290 · {smart_state.get('status')} · {identity.get('connection') or 'keine Verbindung'} · Alter {smart_state.get('age_seconds') if smart_state.get('age_seconds') is not None else '–'} s",
        )

    # Summary
    n_pass = sum(1 for r in results if r["ok"] is True)
    n_fail = sum(1 for r in results if r["ok"] is False)
    n_skip = sum(1 for r in results if r["ok"] is None)
    run = {
        "timestamp": now_dt.isoformat(),
        "duration_ms": int((time.time() - started) * 1000),
        "summary": {"pass": n_pass, "fail": n_fail, "skip": n_skip, "total": len(results)},
        "tests": results,
    }
    # Verlauf: nur manuelle Läufe, die letzten SELFTEST_KEEP behalten
    await db.selftest_runs.insert_one(dict(run))
    old = await db.selftest_runs.find({}, {"_id": 1}).sort("timestamp", -1).skip(SELFTEST_KEEP).to_list(1000)
    if old:
        await db.selftest_runs.delete_many({"_id": {"$in": [o["_id"] for o in old]}})
    return run


SELFTEST_KEEP = 50


@api_router.get("/diagnostics/history")
async def diagnostics_history() -> Dict[str, Any]:
    """Letzte Selbst-Test-Läufe + je Prüfung: letzter Status, zuletzt OK, zuletzt ausgefallen."""
    runs = await db.selftest_runs.find({}, {"_id": 0}).sort("timestamp", -1).to_list(SELFTEST_KEEP)
    checks: Dict[str, Dict[str, Any]] = {}
    for r in runs:  # neueste zuerst
        for t in r.get("tests", []):
            c = checks.setdefault(t["name"], {"name": t["name"], "last_status": t.get("ok"), "last_ok": None,
                                              "last_fail": None, "last_fail_detail": None, "fails": 0, "runs": 0})
            c["runs"] += 1
            if t.get("ok") is True and not c["last_ok"]:
                c["last_ok"] = r["timestamp"]
            if t.get("ok") is False:
                c["fails"] += 1
                if not c["last_fail"]:
                    c["last_fail"] = r["timestamp"]
                    c["last_fail_detail"] = t.get("detail")
    return {
        "runs": [{"timestamp": r["timestamp"], "duration_ms": r.get("duration_ms"), "summary": r.get("summary")} for r in runs],
        "checks": list(checks.values()),
        "keep": SELFTEST_KEEP,
    }


@api_router.get("/diagnostics/raw")
async def diagnostics_raw() -> Dict[str, Any]:
    """Returns all raw MQTT-collected state for the deep-inspection view (inkl. Alter je Gerät)."""
    age = mqtt_age_s
    return {
        "stale_after_s": MQTT_STALE_S,
        "ahoy": {"_ts": _mqtt_data["ahoy"]["_ts"], "_age_s": age(_mqtt_data["ahoy"]["_ts"]), "raw": _mqtt_data["ahoy"]["raw"]},
        "shelly": {
            "_ts": _mqtt_data["shelly"]["_ts"],
            "_age_s": age(_mqtt_data["shelly"]["_ts"]),
            "online": _mqtt_data["shelly"]["online"],
            "total_power": _mqtt_data["shelly"]["total_power"],
            "phases": _mqtt_data["shelly"]["phases"],
        },
        "trucki": {
            "_ts": _mqtt_data["trucki"]["_ts"],
            "_age_s": age(_mqtt_data["trucki"]["_ts"]),
            "raw": {k: v for k, v in _mqtt_data["trucki"]["raw"].items() if "OVR" not in k},
            "settings": {k: v for k, v in _mqtt_data["trucki"]["raw"].items() if "OVR" in k},
        },
        "victron": {
            "_ts": _mqtt_data["victron"]["_ts"],
            "_age_s": age(_mqtt_data["victron"]["_ts"]),
            "system": _mqtt_data["victron"]["system"],
            "grid": _mqtt_data["victron"]["grid"],
            "instances": {str(k): {**v, "_age_s": age(v.get("_ts"))} for k, v in _mqtt_data["victron"]["instances"].items()},
            "batteries": {str(k): v for k, v in (_mqtt_data["victron"].get("batteries") or {}).items()},
        },
    }

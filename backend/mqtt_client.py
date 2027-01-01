"""MQTT subscriber & parsing for the Solar Local Dashboard.

Self-contained module that owns the live MQTT data store (`_mqtt_data`),
connection state (`_mqtt_state`), the per-device topic handlers and the
`fetch_*_from_mqtt` accessors consumed by the aggregator in `server.py`.

The two dicts `_mqtt_data` and `_mqtt_state` are mutated in place (never
reassigned), so importers can bind them by reference and read live values.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from smartshunt import SMARTSHUNT_INSTANCE, build_smartshunt_state, ingest_smartshunt_value

try:
    import paho.mqtt.client as mqtt
except Exception:  # pragma: no cover
    mqtt = None

logger = logging.getLogger("solar.mqtt")

# T2SG sendet je nach Firmware „trucki/…" (Anlage 12/2026), „Trucki/…" oder „TRUCKI/…"; MQTT ist
# case-sensitive → alle Varianten abonnieren, Präfix ohne Groß-/Kleinschreibung erkennen.
TRUCKI_TOPIC_PREFIX = "trucki"
TRUCKI_TOPIC_VARIANTS = ("trucki", "Trucki", "TRUCKI")
# Der Präfix ist der frei einstellbare Gerätename des Sticks (Werkseinstellung z. B. „T2SG“,
# case-sensitive). Optional per Config `mqtt.trucki_prefix` zusätzlich zu den Varianten abonnieren.
_trucki_custom_prefix: Optional[str] = None


def normalize_trucki_prefix(value: Any) -> Optional[str]:
    """Gerätename als Topic-Präfix; leer/ungültig (Wildcards, „/“) → None."""
    name = str(value or "").strip().strip("/")
    if not name or any(ch in name for ch in "#+/ ") or name.startswith("$"):
        return None
    return name
# Nach (Neu-)Verbindung kurz warten, bis alle Geräte ihre Werte gesendet haben (keine Start-Fehlalarme)
STARTUP_GRACE_S = 60
# Neuverbindungen starten die Schonfrist höchstens alle 10 min neu (instabiler Broker → Alarme kommen durch)
RECONNECT_GRACE_COOLDOWN_S = 600
# Ältere MQTT-Werte gelten als veraltet → Live-Abfrage fällt auf HTTP zurück, sonst offline + Alarm
MQTT_STALE_S = 120


# ---------- Live data store ----------

_mqtt_data: Dict[str, Any] = {
    "ahoy":   {"raw": {}, "_ts": None},
    "shelly": {"phases": [], "total_power": 0.0, "online": False, "_ts": None},
    "trucki": {"raw": {}, "_ts": None},
    "victron": {
        "instances": {},   # {288: {"Pv/V":..., "Yield/Power":..., "_ts": iso}}
        "batteries": {},   # {290: SmartShunt Rohpfade + Zeitstempel}
        "system": {},      # battery_voltage, grid_power per phase, consumption, etc.
        "grid": {},        # Ac/Power, Ac/Lx/Power, ...
        "_ts": None,
    },
    "last_msg": None,
}

_mqtt_state: Dict[str, Any] = {"connected": False, "last_error": None, "messages": 0, "client": None}

_VICTRON_STATE_NAMES = {
    0: "Off", 1: "Low Power", 2: "Fault", 3: "Bulk",
    4: "Absorption", 5: "Float", 6: "Storage", 7: "Equalize",
    245: "Wakeup", 247: "Auto-equalize", 252: "Ext. control",
}


def _parse_mqtt_payload(payload: bytes) -> Any:
    text = payload.decode("utf-8", errors="ignore").strip()
    if not text:
        return None
    # Try JSON first (Victron + Shelly + Ahoy 'total' use JSON)
    try:
        obj = json.loads(text)
        if isinstance(obj, dict) and "value" in obj and len(obj) <= 2:
            return obj["value"]
        return obj
    except Exception:
        pass
    # Plain numeric (Trucki)
    try:
        if "." in text:
            return float(text)
        return int(text)
    except ValueError:
        return text


# ---------- Per-device topic handlers ----------

def _handle_victron_topic(topic: str, payload: bytes, now_iso: str) -> None:
    parts = topic.split("/")
    if len(parts) < 5:
        return
    service = parts[2]
    inst_raw = parts[3]
    path = "/".join(parts[4:])
    value = _parse_mqtt_payload(payload)
    _mqtt_data["victron"]["_ts"] = now_iso
    if service == "solarcharger":
        try:
            inst = int(inst_raw)
        except ValueError:
            return
        st = _mqtt_data["victron"]["instances"].setdefault(inst, {})
        st[path] = value
        if path == "Yield/Power":
            st["power_ts"] = now_iso
        st["_ts"] = now_iso
    elif service == "system" and inst_raw == "0":
        _mqtt_data["victron"]["system"][path] = value
        if path == "Dc/Pv/Power":
            _mqtt_data["victron"]["system_power_ts"] = now_iso
    elif service == "grid":
        _mqtt_data["victron"]["grid"][path] = value
    elif service == "battery":
        try:
            inst = int(inst_raw)
        except ValueError:
            return
        st = _mqtt_data["victron"]["batteries"].setdefault(inst, {})
        ingest_smartshunt_value(st, path, value, now_iso)


def _handle_shelly_topic(topic: str, payload: bytes, now_iso: str) -> None:
    sub = topic[len("venus/grid/shellypro/"):]
    if sub == "status/em:0":
        try:
            obj = json.loads(payload.decode("utf-8", errors="ignore"))
        except Exception as e:
            logger.debug(f"shelly mqtt parse: {e}")
            return
        phases = []
        for i, ch in enumerate(["a", "b", "c"]):
            phases.append({
                "phase": f"L{i+1}",
                "power": float(obj.get(f"{ch}_act_power", 0) or 0),
                "voltage": float(obj.get(f"{ch}_voltage", 0) or 0),
                "current": float(obj.get(f"{ch}_current", 0) or 0),
                "pf": float(obj.get(f"{ch}_pf", 0) or 0),
            })
        _mqtt_data["shelly"]["phases"] = phases
        total = obj.get("total_act_power")
        if total is None and all(obj.get(f"{ch}_act_power") is not None for ch in "abc"):
            total = sum(p["power"] for p in phases)
        _mqtt_data["shelly"]["total_power"] = float(total) if total is not None else None
        _mqtt_data["shelly"]["_ts"] = now_iso
    elif sub == "online":
        _mqtt_data["shelly"]["online"] = (
            payload.decode("utf-8", errors="ignore").strip().lower() == "true"
        )


def _handle_ahoy_topic(topic: str, payload: bytes, now_iso: str) -> None:
    sub = topic[len("venus/pv/ahoydtu/"):]
    _mqtt_data["ahoy"]["raw"][sub] = _parse_mqtt_payload(payload)
    if sub in ("HM1500/total", "total", "HM1500/ack_pwr_limit") or sub.startswith("HM1500/ch"):
        _mqtt_data["ahoy"].setdefault("power_ts", {})[sub] = now_iso
    _mqtt_data["ahoy"]["_ts"] = now_iso


def _handle_trucki_topic(prefix: str, sub: str, payload: bytes, now_iso: str) -> None:
    _mqtt_data["trucki"]["raw"][sub] = _parse_mqtt_payload(payload)
    if sub in ("STATE", "ZEPC", "MINPOWER", "MAXPOWER", "TARGET", "ACSETPOINT"):
        _mqtt_data["trucki"].setdefault("rule_ts", {})[sub] = now_iso
    if sub == "ACDISPLAY":
        _mqtt_data["trucki"]["ac_display_ts"] = now_iso
    _mqtt_data["trucki"]["prefix"] = prefix
    _mqtt_data["trucki"]["_ts"] = now_iso


def trucki_prefix() -> str:
    """Präfix in der Schreibweise, in der der Trucki sendet (für OVR-Steuertopics)."""
    return _mqtt_data["trucki"].get("prefix") or _trucki_custom_prefix or TRUCKI_TOPIC_PREFIX


def _start_grace(reconnect: bool = False) -> None:
    now = datetime.now(timezone.utc)
    since = _mqtt_state.get("grace_from")
    if reconnect and since and (now - since).total_seconds() < RECONNECT_GRACE_COOLDOWN_S:
        return
    _mqtt_state["grace_from"] = now


def mqtt_starting() -> bool:
    """True in den ersten STARTUP_GRACE_S Sekunden nach Start oder Neuverbindung des MQTT-Clients."""
    since = _mqtt_state.get("grace_from")
    return bool(since) and (datetime.now(timezone.utc) - since).total_seconds() < STARTUP_GRACE_S


def _is_stale(ts_iso: Optional[str]) -> bool:
    """MQTT-Stand älter als MQTT_STALE_S; ohne Zeitstempel (nie per Dispatch gesetzt) nicht veraltet."""
    if not ts_iso:
        return False
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(str(ts_iso))).total_seconds()
    except ValueError:
        return False
    return age > MQTT_STALE_S


def mqtt_age_s(ts_iso: Optional[str]) -> Optional[float]:
    """Alter des letzten MQTT-Werts in Sekunden (None ohne Zeitstempel)."""
    try:
        return round((datetime.now(timezone.utc) - datetime.fromisoformat(str(ts_iso))).total_seconds(), 1) if ts_iso else None
    except ValueError:
        return None


def _dispatch_mqtt_message(topic: str, payload: bytes) -> None:
    """Route an MQTT message to the right device-specific handler."""
    now_iso = datetime.now(timezone.utc).isoformat()
    _mqtt_data["last_msg"] = now_iso

    if topic.startswith("N/"):
        _handle_victron_topic(topic, payload, now_iso)
    elif topic.startswith("venus/grid/shellypro/"):
        _handle_shelly_topic(topic, payload, now_iso)
    elif topic.startswith("venus/pv/ahoydtu/"):
        _handle_ahoy_topic(topic, payload, now_iso)
    else:
        head, _, sub = topic.partition("/")
        if sub and (head.lower() == TRUCKI_TOPIC_PREFIX or (_trucki_custom_prefix and head == _trucki_custom_prefix)):
            _handle_trucki_topic(head, sub, payload, now_iso)


# ---------- Live accessors (consumed by the aggregator) ----------

def fetch_shelly_from_mqtt() -> Optional[Dict[str, Any]]:
    s = _mqtt_data["shelly"]
    if not s.get("phases") or _is_stale(s.get("_ts")):
        return None
    return {
        "online": s.get("online", True),
        "_ts": s.get("_ts"),
        "total_power": round(s["total_power"], 1) if s["total_power"] is not None else None,
        "phases": [
            {"phase": p["phase"],
             "power": round(p["power"], 1),
             "voltage": round(p["voltage"], 1),
             "current": round(p["current"], 3),
             "pf": round(p["pf"], 2)}
            for p in s["phases"]
        ],
        "_via_mqtt": True,
    }


def fetch_ahoy_from_mqtt() -> Optional[Dict[str, Any]]:
    raw = _mqtt_data["ahoy"]["raw"]
    if not raw or _is_stale(_mqtt_data["ahoy"].get("_ts")):
        return None

    # AhoyDTU veröffentlicht je Topic ein JSON-Objekt:
    #   HM1500/total -> {"P_AC", "P_DC", "YieldDay", "YieldTotal", "MaxPower"}
    #   HM1500/ch0   -> AC-Summary {"U_AC","I_AC","P_AC","F_AC","PF_AC","Temp",
    #                               "YieldDay","YieldTotal","P_DC","Efficiency",...}
    #   HM1500/ch1..4-> DC pro Eingang {"U_DC","I_DC","P_DC","YieldDay",
    #                                   "YieldTotal","Irradiation","MaxPower"}
    #   HM1500/available (int), HM1500/ack_pwr_limit (Leistungslimit in %)
    def _obj(key: str) -> Dict[str, Any]:
        v = raw.get(key)
        return v if isinstance(v, dict) else {}

    total = _obj("HM1500/total") or _obj("total")
    ch0 = _obj("HM1500/ch0")
    p_ac = None
    power_ts = None
    stamps = _mqtt_data["ahoy"].get("power_ts", {})
    for key in ("HM1500/total", "total", "HM1500/ch0"):
        value = _obj(key).get("P_AC")
        if value not in (None, "") and not _is_stale(stamps.get(key, _mqtt_data["ahoy"]["_ts"])):
            power_ts = stamps.get(key)
            p_ac = float(value)
            break
    yield_day_wh = float(total.get("YieldDay", ch0.get("YieldDay", 0)) or 0)  # Wh
    max_power_w = float(total.get("MaxPower", 0) or 0)
    available = int(raw.get("HM1500/available", 0) or 0)
    # Leistungslimit: ack_pwr_limit (vom WR bestätigt), Fallback power_limit_read
    limit = raw.get("HM1500/ack_pwr_limit", raw.get("HM1500/power_limit_read", 100))

    # HM1500 hat 4 DC-Eingänge → CH1–CH4 aus den JSON-Objekten HM1500/ch1..4.
    channels = []
    for ch in range(1, 5):
        c = _obj(f"HM1500/ch{ch}")
        channels.append({
            "ch": ch,
            "measured_dc_w": (float(c["P_DC"]) if c.get("P_DC") not in (None, "")
                              and stamps.get(f"HM1500/ch{ch}")
                              and not _is_stale(stamps[f"HM1500/ch{ch}"]) else None),
            "power": round(float(c.get("P_DC", 0) or 0), 1),
            "voltage": round(float(c.get("U_DC", 0) or 0), 1),
            "current": round(float(c.get("I_DC", 0) or 0), 2),
            "yield_day": round(float(c.get("YieldDay", 0) or 0) / 1000.0, 3),
        })
    return {
        "online": available > 0,
        "_ts": _mqtt_data["ahoy"].get("_ts"),
        "power_ts": power_ts,
        "total_power": round(p_ac, 1) if p_ac is not None else None,
        "max_power_w": round(max_power_w, 1) if max_power_w > 0 else None,
        "limit_percent": round(float(limit)) if limit not in (None, "") else None,
        "yield_day_kwh": round(yield_day_wh / 1000.0, 3),
        "channels": channels,
        "_via_mqtt": True,
    }


def _trucki_soc_from_voltage(vbat: float, discharge_w: float = 0.0) -> float:
    """LiFePO4 16S piecewise SoC-from-voltage with load compensation.

    Calibrated against typical 16S LiFePO4 discharge curve. Flat middle region
    (40-90%) gets finer resolution where most cycling happens.

    Load compensation: when discharging (discharge_w > 0), the voltage sags due
    to internal resistance (~100 mΩ for 16S LiFePO4). We back-compute the rest
    voltage assuming I = P/V, ΔV = I × R.
    """
    if vbat <= 0:
        return 0.0
    # Load compensation
    v_rest = vbat
    if discharge_w > 50 and vbat > 30:
        current_a = discharge_w / vbat
        r_internal = 0.10  # 100 mΩ typical for 16S LiFePO4 pack with BMS
        v_rest = vbat + current_a * r_internal
    # (voltage, soc) anchor points - resting voltage
    curve = [
        (48.0,   0.0),
        (50.4,   5.0),
        (51.2,  10.0),
        (52.0,  20.0),
        (52.32, 30.0),
        (52.48, 40.0),
        (52.64, 50.0),
        (52.80, 60.0),
        (52.96, 70.0),
        (53.20, 80.0),
        (53.60, 90.0),
        (54.00, 95.0),
        (54.40, 100.0),
    ]
    if v_rest <= curve[0][0]:
        return 0.0
    if v_rest >= curve[-1][0]:
        return 100.0
    for i in range(len(curve) - 1):
        v1, s1 = curve[i]
        v2, s2 = curve[i + 1]
        if v1 <= v_rest <= v2:
            frac = (v_rest - v1) / (v2 - v1) if v2 > v1 else 0
            return s1 + frac * (s2 - s1)
    return 0.0


def trucki_raw_from_jsonlive(data: Any) -> Dict[str, Any]:
    """`/jsonlive` des T2SG (`MQTT_<TOPIC>_VALUE`) in das Topic-Schema der MQTT-Rohdaten übersetzen."""
    raw: Dict[str, Any] = {}
    if not isinstance(data, dict):
        return raw
    for key, value in data.items():
        if key.startswith("MQTT_") and key.endswith("_VALUE") and value not in (None, ""):
            raw[key[len("MQTT_"):-len("_VALUE")]] = value
    return raw


def fetch_trucki_from_mqtt() -> Optional[Dict[str, Any]]:
    raw = _mqtt_data["trucki"]["raw"]
    if not raw or _is_stale(_mqtt_data["trucki"].get("_ts")):
        return None
    display_ts = _mqtt_data["trucki"].get("ac_display_ts")
    if display_ts and _is_stale(display_ts):
        raw = {**raw, "ACDISPLAY": None}
    stamps = _mqtt_data["trucki"].get("rule_ts", {})
    fresh = all(stamps.get(k) and not _is_stale(stamps[k])
                for k in ("STATE", "ZEPC", "MINPOWER", "MAXPOWER", "TARGET"))
    result = trucki_from_raw(raw)
    return {**result, "power_ts": display_ts,
            "manual_mode_verified": bool(display_ts and fresh and result["manual_mode_verified"])}


def trucki_from_raw(raw: Dict[str, Any]) -> Dict[str, Any]:
    # Only consider live values, filter overrides (settings)
    live = {k: v for k, v in raw.items() if "OVR" not in k}
    vbat = float(live.get("VBAT", 0) or 0)
    meter = float(live.get("METER", 0) or 0)
    state_on = str(live.get("STATE", "")).upper() == "ON"
    # ACDISPLAY = tatsächliche AC-Ausgangsleistung des Wechselrichters (Akku-
    # Entladung). Fallback: ACSETPOINT (Sollwert). METER ist der Netz-/Zähler-
    # Messwert (Feedback-Signal) und entspricht dem Shelly-Wert – darf NICHT
    # als Akku-Leistung verwendet werden, sonst zeigen Netz/Akku denselben Wert.
    ac_display_raw = live.get("ACDISPLAY")
    try:
        ac_display_w = float(ac_display_raw) if ac_display_raw not in (None, "") else None
    except (TypeError, ValueError):
        ac_display_w = None
    inverter_out_w = ac_display_w if ac_display_w is not None else float(live.get("ACSETPOINT", 0) or 0)
    # SoC-Last-Kompensation nutzt die echte WR-Ausgangsleistung beim Entladen.
    discharge_w = inverter_out_w if state_on else 0.0
    # ZEPC kann sein: "1", "(ENABLED) 1", "(DISABLED) 0", "ON", "0", "1"
    zepc_raw = str(live.get("ZEPC", "0")).upper()
    zepc_on = ("ENABLED" in zepc_raw) or zepc_raw.strip() in ("1", "ON", "TRUE")
    # Temperatur: TEMPERATURE (Standard-Topic) oder TEMP (neuere Firmware)
    temp = float(live.get("TEMPERATURE", live.get("TEMP", 0)) or 0)
    return {
        "online": True,
        "soc": round(_trucki_soc_from_voltage(vbat, discharge_w), 1),
        "battery_voltage": round(vbat, 2),
        # Akku-Leistung = WR-Ausgang (Entladen → negativ). 0 wenn AC aus.
        "battery_power": -round(inverter_out_w, 1) if state_on else 0.0,
        "grid_meter_w": round(meter, 1),
        "ac_output": state_on,
        "zepc": zepc_on,
        "manual_mode_verified": (zepc_raw.strip() in ("0", "OFF", "FALSE", "(DISABLED) 0")
                                 and "ZEPC" in live and all(live.get(k) not in (None, "")
                                 for k in ("MINPOWER", "MAXPOWER", "TARGET"))),
        "target_w": float(live.get("TARGET", 0) or 0),
        "min_power_w": float(live.get("MINPOWER", 0) or 0),
        "max_power_w": float(live.get("MAXPOWER", live.get("POWERLIMIT", 0)) or 0),
        "ac_setpoint_w": float(live.get("ACSETPOINT", 0) or 0),
        "ac_display_w": ac_display_w,
        "day_energy_kwh": float(live.get("DAYENERGY", 0) or 0),
        "total_energy_kwh": float(live.get("TOTALENERGY", 0) or 0),
        "temperature": temp,
        "_via_mqtt": True,
    }


def fetch_victron_from_mqtt(cfg_victron: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not cfg_victron.get("enabled"):
        return None
    instances = cfg_victron.get("instances", []) or []
    mppts = []
    total = 0.0
    any_data = False
    for inst in instances:
        st = _mqtt_data["victron"]["instances"].get(int(inst), {})
        if not st or _is_stale(st.get("_ts")):
            mppts.append({
                "id": int(inst), "name": f"MPPT 150/35 [{inst}]",
                "pv_power": None, "pv_voltage": 0, "battery_voltage": 0,
                "yield_today": 0, "state": "–",
            })
            continue
        any_data = True
        stamp = st.get("power_ts", st.get("_ts"))
        power = st.get("Yield/Power")
        p = float(power) if power is not None and not _is_stale(stamp) else None
        total += p or 0
        state_code = st.get("State")
        try:
            state_name = _VICTRON_STATE_NAMES.get(int(state_code), str(state_code)) if state_code is not None else "–"
        except Exception:
            state_name = str(state_code or "–")
        mppts.append({
            "id": int(inst),
            "name": f"MPPT 150/35 [{inst}]",
            "pv_power": round(p, 1) if p is not None else None,
            "power_ts": stamp,
            "pv_voltage": round(float(st.get("Pv/V", 0) or 0), 1),
            "battery_voltage": round(float(st.get("Dc/0/Voltage", 0) or 0), 2),
            "yield_today": round(float(st.get("History/Daily/0/Yield", 0) or 0), 3),
            "state": state_name,
            "_ts": st.get("_ts"),
        })
    if not any_data:
        return None
    sys_pv = _mqtt_data["victron"]["system"].get("Dc/Pv/Power")
    stamp = _mqtt_data["victron"].get("system_power_ts")
    if sys_pv is None or _is_stale(stamp):
        complete = all(m["pv_power"] is not None for m in mppts)
        sys_pv = total if complete else None
        stamp = min((m["power_ts"] for m in mppts), default=None) if complete else None
    return {
        "online": True,
        "_via_mqtt": True,
        "mppts": mppts,
        "total_power": round(float(sys_pv), 1) if sys_pv is not None else None,
        "power_ts": stamp,
    }


def fetch_smartshunt_from_mqtt(instance: int = SMARTSHUNT_INSTANCE) -> Dict[str, Any]:
    raw = _mqtt_data["victron"]["batteries"].get(int(instance), {})
    return build_smartshunt_state(
        raw,
        instance=int(instance),
        mqtt_connected=bool(_mqtt_state.get("connected")),
        starting=mqtt_starting(),
    )


# ---------- Connection lifecycle ----------

def _mqtt_disconnect() -> None:
    cl = _mqtt_state.get("client")
    if cl:
        try:
            cl.loop_stop()
            cl.disconnect()
        except Exception:
            pass
    _mqtt_state["client"] = None
    _mqtt_state["connected"] = False


def _mqtt_setup(cfg_mqtt: Dict[str, Any], cfg_victron: Dict[str, Any]) -> None:
    global _trucki_custom_prefix
    _mqtt_disconnect()
    _trucki_custom_prefix = normalize_trucki_prefix((cfg_mqtt or {}).get("trucki_prefix"))
    if mqtt is None or not cfg_mqtt.get("enabled"):
        return
    _start_grace()
    cl = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2, client_id="solar-dashboard")
    if cfg_mqtt.get("username"):
        cl.username_pw_set(cfg_mqtt["username"], cfg_mqtt.get("password", ""))

    vrm_id = (cfg_victron or {}).get("vrm_id") or ""
    victron_enabled = bool((cfg_victron or {}).get("enabled") and vrm_id)

    def on_connect(client_, userdata, flags, rc, properties=None):
        if rc == 0:
            _mqtt_state["connected"] = True
            _mqtt_state["last_error"] = None
            # Generic prefix (user-defined extra topics)
            prefix = cfg_mqtt.get("topic_prefix", "solar")
            if prefix:
                client_.subscribe(f"{prefix}/#")
            # Device topics seen in user's network
            client_.subscribe("venus/pv/ahoydtu/#")
            client_.subscribe("venus/grid/shellypro/#")
            for variant in dict.fromkeys((*TRUCKI_TOPIC_VARIANTS, *([_trucki_custom_prefix] if _trucki_custom_prefix else []))):
                client_.subscribe(f"{variant}/#")
            _start_grace(reconnect=True)
            if victron_enabled:
                client_.subscribe(f"N/{vrm_id}/#")
                client_.subscribe(f"N/{vrm_id}/battery/{SMARTSHUNT_INSTANCE}/#")
                try:
                    client_.publish(f"R/{vrm_id}/keepalive", "", qos=0)
                except Exception:
                    pass
        else:
            _mqtt_state["connected"] = False
            _mqtt_state["last_error"] = f"rc={rc}"

    def on_message(client_, userdata, msg):
        _mqtt_state["messages"] += 1
        try:
            _dispatch_mqtt_message(msg.topic, msg.payload)
        except Exception as e:
            logger.debug(f"dispatch error topic={msg.topic}: {e}")

    def on_disconnect(client_, userdata, flags=None, rc=None, properties=None):
        _mqtt_state["connected"] = False

    cl.on_connect = on_connect
    cl.on_message = on_message
    cl.on_disconnect = on_disconnect
    try:
        cl.connect_async(cfg_mqtt.get("host", "127.0.0.1"), int(cfg_mqtt.get("port", 1883)), keepalive=30)
        cl.loop_start()
        _mqtt_state["client"] = cl
        _mqtt_state["vrm_id"] = vrm_id if victron_enabled else None
    except Exception as e:
        _mqtt_state["last_error"] = str(e)

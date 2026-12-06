# E2E (manuell, braucht lokalen Broker auf 127.0.0.1:18830): Ausfall erkennen – Trucki publiziert, dann Stopp → veraltet → None/offline/Alarm
# Aufruf: STALE_S=<sek> (Default 5; 120 = echter Wert) python tests/e2e_stale_broker_iter57.py
import asyncio
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import paho.mqtt.client as paho

import collectors
import discovery
import mqtt_client as mc
from alarms import evaluate_alarms

HOST, PORT = "127.0.0.1", 18830
STALE_S = int(os.environ.get("STALE_S", "5"))


def main():
    ok = True
    mc.MQTT_STALE_S = STALE_S  # _is_stale liest den Modulwert zur Laufzeit
    mc._mqtt_data["trucki"]["raw"].clear()
    mc._mqtt_setup({"enabled": True, "host": HOST, "port": PORT, "topic_prefix": "solar"}, {"enabled": False})
    for _ in range(50):
        if mc._mqtt_state.get("connected"):
            break
        time.sleep(0.1)
    print("connected:", mc._mqtt_state.get("connected"))
    pub = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="trucki-sim")
    pub.connect(HOST, PORT)
    pub.loop_start()
    time.sleep(0.3)
    vals = {"VBAT": "51.6", "ACDISPLAY": "80.1", "ACSETPOINT": "80", "STATE": "ON", "MINPOWER": "50",
            "MAXPOWER": "80", "TARGET": "-10", "METER": "1004.38", "ZEPC": "1", "TEMPERATURE": "29"}
    for _ in range(3):
        for k, v in vals.items():
            pub.publish(f"trucki/{k}", v)
        time.sleep(1)
    t = mc.fetch_trucki_from_mqtt()
    print("fresh fetch online:", t and t["online"], "vbat", t and t["battery_voltage"])
    ok = ok and bool(t) and t["online"] is True and t["battery_voltage"] == 51.6

    cfg = {"demo_mode": False, "mqtt": {"enabled": True}, "victron_mqtt": {"enabled": False},
           "devices": {"trucki": {"enabled": True, "ip": "192.0.2.1"}}}
    res = asyncio.run(discovery.discover_device(cfg, "trucki"))
    fields = {f["label"]: f["value"] for f in res["fields"]}
    print("discover fresh:", res["status"], fields)
    ok = ok and res["status"] == "ok" and fields.get("Leistungsgrenzen") == "50 – 80 W" and fields.get("Regelziel") == "-10 W" \
        and fields.get("MQTT-Präfix") == "trucki/…" and fields.get("Datenquelle") == "MQTT"

    for k, v in vals.items():
        pub.publish(f"trucki/{k}", v)
    time.sleep(0.5)
    # Publishing stoppen
    pub.loop_stop(); pub.disconnect()
    t0 = time.time()
    time.sleep(STALE_S - 2)
    print(f"t+{time.time()-t0:.0f}s (vor Grenze) fetch:", mc.fetch_trucki_from_mqtt() is not None)
    ok = ok and mc.fetch_trucki_from_mqtt() is not None
    time.sleep(4)
    stale = mc.fetch_trucki_from_mqtt()
    print(f"t+{time.time()-t0:.0f}s (nach Grenze) fetch:", stale)
    ok = ok and stale is None

    res = asyncio.run(discovery.discover_device(cfg, "trucki"))
    print("discover stale:", res["status"], res["error"])
    ok = ok and res["status"] == "error" and "nicht erreichbar" in (res["error"] or "")

    live = asyncio.run(collectors.collect_live(cfg))
    print("collect_live trucki:", live["trucki"])
    ok = ok and live["trucki"].get("online") is False and live["trucki"].get("_fallback") is True
    # Schonfrist aktiv (frisch verbunden) → kein Alarm? Danach Schonfrist abgelaufen → Alarm
    starting = mc.mqtt_starting()
    a1 = evaluate_alarms(live, mqtt_connected=True, mqtt_enabled=True, starting=starting)
    print("starting:", starting, "alarms:", [(a["device"], a["code"]) for a in a1])
    if starting:
        ok = ok and not any(a["code"] == "unreachable" for a in a1)
    mc._mqtt_state["grace_from"] = datetime.now(timezone.utc) - timedelta(seconds=120)
    a2 = evaluate_alarms(live, mqtt_connected=True, mqtt_enabled=True, starting=mc.mqtt_starting())
    print("after grace alarms:", [(a["device"], a["code"], a["severity"]) for a in a2])
    ok = ok and any(a["device"] == "trucki" and a["code"] == "unreachable" and a["severity"] == "critical" for a in a2)
    # Demo-Modus: kein unreachable
    a3 = evaluate_alarms({**live, "demo_mode": True}, mqtt_connected=True, mqtt_enabled=True)
    ok = ok and not any(a["code"] == "unreachable" for a in a3)

    # Werte kommen zurück → wieder online
    pub = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="trucki-sim2")
    pub.connect(HOST, PORT); pub.loop_start(); time.sleep(0.3)
    pub.publish("trucki/VBAT", "51.8"); time.sleep(1)
    back = mc.fetch_trucki_from_mqtt()
    print("recovered:", back and back["online"], back and back["battery_voltage"])
    ok = ok and bool(back) and back["battery_voltage"] == 51.8
    pub.loop_stop(); pub.disconnect(); mc._mqtt_disconnect()
    print("E2E RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

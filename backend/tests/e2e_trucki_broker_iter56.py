# E2E (manuell, braucht lokalen Broker auf 127.0.0.1:18830): Trucki-Kleinschreibung über echten MQTT-Broker
import sys
import time
import paho.mqtt.client as paho

import mqtt_client as mc

HOST, PORT = "127.0.0.1", 18830


def main():
    mc._mqtt_data["trucki"]["raw"].clear()
    mc._mqtt_data["trucki"].pop("prefix", None)
    mc._mqtt_setup({"enabled": True, "host": HOST, "port": PORT, "topic_prefix": "solar"}, {"enabled": False})
    for _ in range(50):
        if mc._mqtt_state.get("connected"):
            break
        time.sleep(0.1)
    print("connected:", mc._mqtt_state.get("connected"), "starting:", mc.mqtt_starting())
    time.sleep(0.5)

    pub = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="trucki-sim")
    received_ovr = []
    pub.on_message = lambda c, u, m: received_ovr.append((m.topic, m.payload.decode(), m.retain))
    pub.connect(HOST, PORT)
    pub.loop_start()
    pub.subscribe("trucki/+")
    time.sleep(0.3)
    msgs = {"VBAT": "51.7", "ACDISPLAY": "80.1", "ACSETPOINT": "80", "STATE": "ON",
            "ZEPC": "(ENABLED) 1", "TEMPERATURE": "29", "TOTALENERGY": "6553.4", "DAYENERGY": "1.3"}
    for k, v in msgs.items():
        pub.publish(f"trucki/{k}", v)
    pub.publish("truckix/VBAT", "99")
    pub.publish("xtrucki/VBAT", "98")
    time.sleep(1.5)
    raw = dict(mc._mqtt_data["trucki"]["raw"])
    print("raw:", raw)
    print("prefix:", mc.trucki_prefix())
    t = mc.fetch_trucki_from_mqtt()
    print("fetch:", t)
    ok = (t and t["online"] and t["battery_voltage"] == 51.7 and t["battery_power"] == -80.1
          and t["zepc"] is True and t["temperature"] == 29 and mc.trucki_prefix() == "trucki"
          and raw.get("VBAT") not in (99, 98, "99", "98"))

    # Steuerung: OVR in Kleinschreibung über den App-Client
    cl = mc._mqtt_state["client"]
    p = mc.trucki_prefix()
    cl.publish(f"{p}/ACSETPOINTOVR", "70", qos=0, retain=False)
    time.sleep(1.0)
    print("ovr received by trucki-sim:", [r for r in received_ovr if "OVR" in r[0]])
    ok = ok and any(r[0] == "trucki/ACSETPOINTOVR" and r[1] == "70" and r[2] is False for r in received_ovr)
    # OVR darf Live-Werte nicht verfälschen
    ok = ok and mc.fetch_trucki_from_mqtt()["ac_setpoint_w"] == 80

    # Großschreibung umschalten
    pub.publish("TRUCKI/VBAT", "52.1")
    time.sleep(1.0)
    print("prefix after TRUCKI:", mc.trucki_prefix(), "vbat", mc.fetch_trucki_from_mqtt()["battery_voltage"])
    ok = ok and mc.trucki_prefix() == "TRUCKI"

    pub.loop_stop(); pub.disconnect(); mc._mqtt_disconnect()
    print("E2E RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

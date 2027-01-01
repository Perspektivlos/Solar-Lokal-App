import { useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { useLocation, Link } from "react-router-dom";
import { api } from "../lib/api";
import { APP_VERSION } from "../lib/appmeta";

export const passes = [
  ["ahoy","Hoymiles HM1500","PV-Pfad A · Vier DC-Eingänge → Wechselrichter → Hausnetz. AhoyDTU meldet AC-Leistung und die einzelnen DC-Kanäle über MQTT.","Bei Tageslicht die Verfügbarkeit und die vier Eingänge vergleichen. Ein fehlender Messwert bleibt offen.","Temporäres Limit über Ahoy HTTP","Ein, Aus und Neustart nur direkt"],
  ["mppt1","Victron MPPT 1","PV-Pfad B · Erster Solarladeregler → DC-Sammelschiene. Venus OS meldet Yield/Power über MQTT.","Ersten Eingang und Zuordnung der Instanz separat prüfen."],
  ["mppt2","Victron MPPT 2","PV-Pfad B · Zweiter Solarladeregler → DC-Sammelschiene. Venus OS meldet Yield/Power über MQTT.","Zweiten Eingang unabhängig vom ersten prüfen. Fehlende Daten nicht durch den ersten Regler ersetzen."],
  ["battery","48-V-Speicher","DC-Sammelschiene ↔ LiFePO4-Speicher. SmartShunt misst den Batteriestrom. Der SUN liefert die AC-Ausgangsleistung.","Ladezustand und Stromrichtung am SmartShunt prüfen. DC- und AC-Werte bleiben getrennt."],
  ["shunt","Victron SmartShunt","Batterie → SmartShunt → Venus OS → MQTT, Batterieinstanz 290. Strom, Spannung, Leistung und Ladezustand.","Letzten Empfang und Telemetrie prüfen. Bei veralteten Werten bleibt die Freigabe gesperrt."],
  ["trucki","SUN und Trucki","Speicher → SUN → Hausnetz. Trucki übermittelt ACDISPLAY als Istwert und ACSETPOINT als Sollwert.","Bei Abweichungen zwischen Soll und Ist zuerst ZEPC und Messalter prüfen.","AC-Limit über MQTT","ZEPC, Grenzwerte, Netzziel und Neustart nur direkt"],
  ["shelly","Shelly Pro 3EM","Netzanschluss → drei Phasen → Shelly → MQTT oder HTTP. Positiv bedeutet Netzbezug, negativ Einspeisung.","Phasenwerte, Summe und Vorzeichen abgleichen. Eine fehlende Phase ist keine Null."],
  ["server","Solar-Server","Messquellen → MQTT oder HTTP → Solar-Backend → MongoDB → Oberfläche. Optional gehen Zeitreihen an InfluxDB.","Unter Diagnose Datenbank, Messalter, freien Speicher und Sicherungsstand prüfen."],
  ["ollama","Lokaler KI-Rechner","Solar-Backend → Ollama im Heimnetz. Die App sendet Regelkontext und Rückfrage. Das Modell hat keinen Schaltzugriff.","Bei Ausfall Modellnamen und Status unter Integrationen prüfen. Die lokale Regel bleibt verfügbar."]
];

export function passURL(origin,id) {
  return new URL("/doku#pass-"+id, new URL(origin).origin).href;
}

function Feedback({entry}) {
  const report = entry?.report;
  const mode = !entry ? "Unbekannt" : entry.enabled ? "Nach Bestätigung senden" : "Nur Empfehlungen";
  return <div>
    <p>Wirksamer Modus · {mode} · {entry?.ready ? "lokale Prüfung hinterlegt" : "Versand gesperrt"}</p>
    <p>Letzter Versandversuch · {report ? new Date(report.at).toLocaleString("de-DE") : "nicht dokumentiert"}</p>
    {report && <p>Ziel {report.target} W · Rücklesung {report.feedback == null ? "offen" : report.feedback+" W"} · AC danach {report.after == null ? "offen" : report.after+" W"}</p>}
  </div>;
}

export default function Handbook({config}) {
  const [data,set] = useState(null);
  const {hash} = useLocation();
  useEffect(()=>{
    let active=true;
    api.get("/assist/devices").then(r=>{if(active)set(r.data);}).catch(()=>{});
    return ()=>{active=false;};
  },[]);
  useEffect(()=>{
    if (!hash.startsWith("#pass-")) return;
    const target = document.getElementById(hash.slice(1));
    target?.focus({preventScroll:true});
    target?.scrollIntoView?.({block:"start"});
  },[hash,data]);
  const instances = data?.instances || config?.victron_mqtt?.instances || [];
  return <section className="space-y-4 text-sm leading-relaxed" aria-label="Anlagenhandbuch">
    <h2 className="text-xl font-semibold">Anlagenhandbuch · v{APP_VERSION}</h2>
    <p>Stand {new Date().toLocaleDateString("de-DE")} · {config?.demo_mode == null ? "Betriebsart unbekannt" : config.demo_mode ? "Demobetrieb" : "Live-Konfiguration"}. Datenwege nach Softwarestand. Leitungsführung, Firmware und Zuordnungen mit dem Bestandsplan vor Ort abgleichen.</p>
    <nav className="flex flex-wrap gap-2 print:hidden" aria-label="Gerätepässe">
      {passes.map(([id,name])=><Link className="rounded border border-white/20 px-3 py-2 text-cyan-200" key={id} to={"#pass-"+id}>{name}</Link>)}
    </nav>
    <p>QR-Codes öffnen diesen Gerätepass im selben Netz. Für den Ausdruck die App über eine vom Mobilgerät erreichbare Adresse öffnen. Eine Adresse mit localhost verweist auf das scannende Gerät.</p>
    {passes.map(([id,name,path,check,action,manual])=>{
      const instance = id==="mppt1" ? 0 : id==="mppt2" ? 1 : null;
      const entry = data?.devices?.find(d=>d.device===id);
      return <article id={"pass-"+id} key={id} tabIndex={-1} className="scroll-mt-24 rounded-xl border border-white/15 p-4 flex flex-wrap gap-4 focus:outline-cyan-400">
        <div className="flex-1 min-w-[min(100%,14rem)] space-y-2">
          <h3 className="text-base font-semibold text-cyan-200">{name}{instance != null && " · Instanz "+(Number.isInteger(instances[instance]) ? instances[instance] : "ungeprüft")}</h3>
          <p>{path}</p><p>{check}</p>
          {action ? <><b>{action}</b><Feedback entry={entry}/><p>{manual} · keine Assistenzfreigabe oder bestätigte Rückmeldung.</p></> :
            <p>Kein Assistenz-Schreibzugriff · keine Befehlsrückmeldung.</p>}
          <Link className="underline print:hidden" to={action ? "/steuerung" : id==="ollama" ? "/integrationen" : "/geraete"}>{action ? "Steuerung" : id==="ollama" ? "Integrationen" : "Gerätedaten"}</Link>
        </div>
        <a href={"#pass-"+id} aria-label={"QR-Link "+name}>
          <QRCodeSVG value={passURL(window.location.origin,id)} size={124} marginSize={4} level="M" title={name}/>
          <span className="block text-xs">/doku#pass-{id}</span>
        </a>
      </article>;
    })}
    <article className="rounded-xl border border-white/15 p-4 space-y-3">
      <h3 className="font-semibold">Wartung, Sicherung und Wiederanlauf</h3>
      <p>Vor Änderungen Betriebsart und aktuelle Grenzwerte dokumentieren, Assistenz auf „Nur Empfehlungen“ setzen und offene Vorschläge verwerfen. Direktbefehle bleiben separat bedienbar.</p>
      <p>Regelmäßig MQTT-Verbindung, Messalter, Speicherplatz und Zeitbasis in Diagnose prüfen. Nach Änderungen Firmwarestand und Zuordnung der Geräte erneut abgleichen.</p>
      <p>Vor Updates MongoDB einschließlich Konfiguration, Messreihen und Roadmap konsistent sichern. InfluxDB bei Nutzung separat sichern. Dienstkonfiguration und Schlüssel geschützt getrennt aufbewahren. Sicherung auf einem anderen Datenträger ablegen.</p>
      <p>Erst nach erfolgreicher Sicherung die Statusdatei aus SOLAR_BACKUP_SUCCESS_FILE aktualisieren. Ihr Zeitstempel belegt keinen erfolgreichen Wiederherstellungstest.</p>
      <p>Wiederherstellung zuerst isoliert ohne Geräteverbindung und Schreibfreigaben testen. Datenbank und Broker starten, dann Backend und Oberfläche. Geräteliste, letzten vollständigen Tag und Stichproben mit der Quelle vergleichen. Gespeicherte Sendemodi vor dem Wiederanschluss zurücksetzen.</p>
      <p>Erst nach Prüfung frischer Werte und der Reglerzustände einzeln freigeben. Bei unklarer Rückmeldung den realen Gerätestand prüfen. Ein Datenbank-Restore setzt keine Gerätewerte zurück.</p>
    </article>
  </section>;
}

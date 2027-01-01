import { useState, useEffect, useRef } from "react";
import { api } from "../lib/api";

const names = {trucki:"Trucki / SUN",ahoy:"Hoymiles HM1500"};
const watts = value => value == null ? "unbekannt" : value+" W";
const btn = "rounded-lg border border-cyan-300/30 bg-cyan-400/10 px-3 py-2 text-cyan-100 disabled:opacity-40";

function Change({item}) {
  return <div className="space-y-1">
    <strong className="text-white">{names[item.device]} · {item.profile}</strong>
    <p>Limit {watts(item.old)} → {watts(item.target)}</p>
    <p>{item.reason} · {item.effect}</p>
    {item.blocked.length > 0 && <p className="text-amber-200">{item.blocked.join(" · ")}</p>}
  </div>;
}

export default function Approvals() {
  const [data,set] = useState(null);
  const [pending,review] = useState(null);
  const [message,show] = useState("");
  const [busy,wait] = useState(false);
  const key = useRef(null);
  const running = useRef(false);
  async function load() {
    try { set((await api.get("/assist/devices")).data); }
    catch { set(null); show("Geräteprüfung nicht verfügbar"); }
  }
  useEffect(() => {load();},[]);
  async function act(path,body,remove=false) {
    if (running.current) return;
    running.current = true;
    wait(true); show("");
    const config = {headers:{"X-Operator-Key":key.current.value}};
    review(null);
    try {
      const url = "/assist/"+path;
      const r = remove ? await api.delete(url,config) : path === "mode" ?
        await api.put(url,body,config) : await api.post(url,body,config);
      if (path === "prepare") review(r.data);
      else {
        show(remove ? "Vorschlag verworfen" : r.data.sent || "Modus gespeichert");
        if (key.current) key.current.value = "";
      }
    } catch (e) {
      const detail = e.response?.data?.detail;
      show(typeof detail === "string" ? detail : "Status unklar. Rückmeldung prüfen.");
    } finally {
      await load();
      running.current = false;
      wait(false);
    }
  }
  return <section className="glass space-y-4 p-5 text-sm text-slate-300">
    <div className="flex flex-wrap justify-between gap-2">
      <h2 className="text-lg font-semibold text-white">Assistenz · Einzelbestätigung</h2>
      <button className={btn} disabled={busy || !!pending} onClick={load}>Rückmeldung aktualisieren</button>
    </div>
    <p>Die Modi gelten für die Assistenz. Die manuellen Direktbefehle weiter unten sind unabhängig davon.</p>
    <label className="block">Bedienerschlüssel für Freigaben
      <input type="password" autoComplete="off" ref={key} className="ml-2 max-w-full rounded bg-black/30 p-2"/>
    </label>
    {message && <p role="status">{message}</p>}
    {pending && <div className="space-y-3 rounded-xl border border-amber-400/60 p-4" role="group" aria-label="Einzelbestätigung">
      <Change item={pending.item}/>
      <p>Nur dieser Wert wird einmalig gesendet. Die Prüfung gilt 30 Sekunden.</p>
      <div className="flex gap-3">
        <button className={btn} onClick={()=>act("pending/"+pending.token,null,true)}>Verwerfen</button>
        <button className={btn} onClick={()=>act("confirm/"+pending.token,{})}>Einmalig bestätigen und senden</button>
      </div>
    </div>}
    {data?.devices.map(d => <article key={d.device} className="space-y-3 border-t border-white/10 pt-4">
      <h3 className="text-white">{names[d.device]} · {d.device === "trucki" ? "MQTT" : "Ahoy HTTP"} · Firmware {d.firmware || "ungeprüft"}</h3>
      <label>Limit · Modus <select className="rounded bg-slate-900 p-2" disabled={busy || !!pending || !d.ready}
        value={d.enabled ? "send":"read"} onChange={e=>act("mode",{device:d.device,send:e.target.value==="send"})}>
        <option value="read">Nur Empfehlungen</option><option value="send">Nach Bestätigung senden</option>
      </select></label>
      {!d.ready && <p>Versand gesperrt · lokale Freigabe und MQTT-Verbindung prüfen.</p>}
      <div className="grid gap-3 md:grid-cols-2">{d.profiles.map(item => <div key={item.profile} className="space-y-3 rounded-xl bg-black/20 p-3">
        <Change item={item}/>
        {!item.blocked.length && <button className={btn} disabled={busy || !!pending}
          onClick={()=>act("prepare",{device:d.device,profile:item.profile})}>Vorschlag prüfen</button>}
      </div>)}</div>
      {d.report && <div className="rounded-lg border border-white/10 p-3">
        <p>Versand · {new Date(d.report.at).toLocaleString("de-DE")} · {d.report.sent} · Ziel {watts(d.report.target)}</p>
        <p>Antwort · {d.report.response} · Zurückgelesenes Limit {watts(d.report.feedback)}</p>
        <p>AC-Messung · vorher {watts(d.report.before)} · danach {watts(d.report.after)}</p>
      </div>}
    </article>)}
    <p>Nur Messwerte · SmartShunt, Shelly {data?.instances.map(i => <span key={i}> · Venus OS MPPT {i} (Schreiben ungeprüft)</span>)}</p>
  </section>;
}

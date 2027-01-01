import React, { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";

const field = "rounded border border-white/20 bg-black/30 px-3 py-2 w-full";
const button = "rounded bg-cyan-400/15 px-3 py-2 text-cyan-200 disabled:opacity-50";
const eventKey = "solar-assist-revision";
const watts = x => x == null ? "–" : x + " W";
const time = ts => ts ? new Date(ts).toLocaleString("de-DE", {timeZone:"Europe/Berlin"}) : "Unbekannt";

function Panel({title,children}) {
  return <section className="rounded-xl border border-white/10 bg-white/[0.03] p-4 text-sm text-slate-300 space-y-3">
    <h3 className="text-base font-semibold text-white">{title}</h3>{children}
  </section>;
}

export function LocalAI() {
  const [cfg,set] = useState(null);
  const [status,show] = useState("Laden …");
  const [saving,busy] = useState(false);
  const [error,warn] = useState("");
  const seq = useRef(0);

  async function display(data) {
    set(data);
    const id = ++seq.current;
    if (!data.enabled) return show("Aus");
    show("Prüfe …");
    try {
      const res = await api.post("/assist/check",{revision:data.revision});
      if (id === seq.current) show(res.data.available ? "Verbunden" : "Verbunden · Modell fehlt");
    } catch { if (id === seq.current) show("Nicht erreichbar"); }
  }

  useEffect(() => {
    function reload(e) {
      if (e && e.key !== eventKey) return;
      const id = ++seq.current;
      api.get("/assist/settings").then(r => {
        if (id === seq.current) display(r.data);
      }).catch(() => show("Einstellungen nicht verfügbar"));
    }
    reload();
    window.addEventListener("storage",reload);
    return () => { seq.current++; window.removeEventListener("storage",reload); };
  },[]);

  async function save(enabled) {
    seq.current++;
    busy(true);
    warn("");
    try {
      const {data} = await api.put("/assist/settings",{...cfg,enabled});
      display(data);
      localStorage.setItem(eventKey,data.revision);
    } catch {
      show("Status unbestätigt");
      warn("Speichern fehlgeschlagen. Private IPv4-Adresse, Port und Modell prüfen.");
    }
    finally { busy(false); }
  }
  return <Panel title="Lokale KI · Ollama">
    <div className="flex items-center gap-3">
      {cfg && <button className={button} role="switch" aria-checked={cfg.enabled} disabled={saving}
        onClick={() => save(!cfg.enabled)}>{cfg.enabled ? "Ausschalten" : "Einschalten"}</button>}
      <span role="status">{status}</span>
    </div>
    <p>Nur die Solar-App verbindet sich mit Ollama. Der Dienst bleibt unverändert. Regeln laufen auch ohne KI.</p>
    {cfg && <div className="grid gap-3 sm:grid-cols-3">
      {Object.entries({host:"Server · private IPv4",port:"Port",model:"Installiertes Modell"}).map(([k,label]) =>
        <label key={k}>{label}<input className={field} disabled={saving || cfg.enabled} value={cfg[k]}
          onChange={e => set({...cfg,[k]:e.target.value})}/></label>)}
    </div>}
    {cfg && <button disabled={saving} className={button} onClick={() => save(cfg.enabled)}>
      {cfg.enabled ? "Verbindung erneut prüfen" : "Lokal speichern"}</button>}
    {error && <p role="alert">{error}</p>}
  </Panel>;
}

export function RulePanel() {
  const [rule,set] = useState(null);
  const [cfg,configure] = useState(null);
  const [question,ask] = useState("");
  const [answer,show] = useState("");
  const seq = useRef(0);
  useEffect(() => {
    if (!rule?.ts || rule.blocked.length) return;
    const timer = setTimeout(() => {
      seq.current++;
      show("Messstand abgelaufen. Bitte aktualisieren.");
      set(null);
    }, Math.max(0, Date.parse(rule.ts) + 120000 - Date.now()));
    return () => clearTimeout(timer);
  },[rule]);
  function refresh(e) {
    if (e && e.key !== eventKey) return;
    const id = ++seq.current;
    show(""); configure(null); set(null);
    api.get("/assist/rule").then(r => {if (id === seq.current) set(r.data);})
      .catch(() => {if (id === seq.current) show("Regel nicht verfügbar");});
    api.get("/assist/settings").then(r => {if (id === seq.current) configure(r.data);}).catch(() => {});
  }
  useEffect(() => {
    refresh();
    window.addEventListener("storage",refresh);
    return () => {seq.current++; window.removeEventListener("storage",refresh);};
  },[]);
  async function explain() {
    const id = ++seq.current;
    show("Erklärung wird erstellt …");
    try {
      const res = await api.post("/assist/explain",{question,ts:rule.ts,revision:cfg.revision},{timeout:50000});
      const current = await api.get("/assist/settings");
      if (id === seq.current) show(current.data.enabled && current.data.revision === cfg.revision ? res.data.answer : "");
    } catch (e) {
      if (id === seq.current) show(e.response?.status === 409 ? "Stand geändert. Bitte aktualisieren." : "KI nicht erreichbar. Die Regel bleibt verfügbar.");
    }
  }
  return <Panel title="SUN · Regelvorschau ohne Schaltbefehl">
    {rule && <>
      <p>{rule.rule} · Stand {time(rule.ts)} · AC-Ist {watts(rule.output_w)} + Netzabweichung {watts(rule.delta_w)}</p>
      <p className="text-amber-200">{rule.blocked.length ? "Gesperrt · " + rule.blocked.join(" · ") : "Berechnetes Ziel " + watts(rule.target_w)}</p>
      <p>{rule.notes.join(" · ")}</p>
    </>}
    <button className={button} onClick={() => refresh()}>Stand aktualisieren</button>
    {cfg?.enabled && rule && <div className="flex gap-2">
      <input className={field} aria-label="Rückfrage" placeholder="Rückfrage zur Regel · keine Zugangsdaten eingeben" maxLength={400}
        value={question} onChange={e => ask(e.target.value)}/>
      <button className={button} onClick={explain}>Erklären</button>
    </div>}
    {answer && <p role="status" className="whitespace-pre-wrap">{answer}</p>}
  </Panel>;
}

export function SystemCheck({alarms}) {
  const [health,set] = useState({});
  useEffect(() => {
    function load() {api.get("/assist/health").then(r => set(r.data)).catch(() => set({}));}
    load();
    const timer = setInterval(load,60000);
    return () => clearInterval(timer);
  },[]);
  const offline = alarms.filter(a => a.code === "unreachable");
  return <Panel title="Systemcheck">
    <p>Datenbank · {health.database == null ? "Unbekannt" : health.database ? "Erreichbar" : "Nicht erreichbar"} · Letzte Messung · {health.age_s == null ? "Unbekannt" : health.age_s + " s alt"}</p>
    <p>App-Laufwerk frei · {health.free_gib == null ? "Unbekannt" : health.free_gib + " GiB"} · Letzte bestätigte Sicherung · {time(health.backup)}</p>
    {alarms.some(a => a.code === "mqtt-down") && offline.length > 0 &&
      <p className="text-amber-200">MQTT ausgefallen · Gleichzeitig unerreichbar · {offline.map(a => a.device_label || a.device).join(", ")}. Broker zuerst prüfen.</p>}
  </Panel>;
}

export function HistoryAssist({day}) {
  const [params,change] = useState({watts:500,minutes:15,locked:false});
  const [data,set] = useState(null);
  const [status,show] = useState("");
  async function run() {
    show("Berechne …"); set(null);
    try { set((await api.get("/assist/history/"+day,{timeout:60000,params})).data); show(""); }
    catch { show("Auswertung nicht verfügbar"); }
  }
  const sim = data?.simulation;
  return <Panel title="Quellenvergleich und SUN-Simulation · nur reale Messungen">
    <fieldset disabled={status === "Berechne …"} className="flex flex-wrap items-end gap-3">
      <legend>Verbraucher simulieren · keine Schaltfreigabe</legend>
      {Object.entries({watts:"Leistung (W)",minutes:"Mindestlaufzeit (min)"}).map(([k,label]) =>
        <label key={k}>{label}<input type="number" min="1" className={field} value={params[k]}
          onChange={e=>{set(null);change({...params,[k]:e.target.value});}}/></label>)}
      <label><input type="checkbox" checked={params.locked}
        onChange={e=>{set(null);change({...params,locked:e.target.checked});}}/> Manuell gesperrt</label>
    </fieldset>
    <button className={button} disabled={status === "Berechne …"} onClick={run}>Tag ohne Gerätezugriff abspielen</button> {status}
    {data && <>
      <p>Überschussfenster · {params.locked ? "Manuell gesperrt" : data.windows.length || "Keine passenden Messreihen"}</p>
      {data.windows.map(w => <p key={w.start}>{time(w.start)} – {time(w.end)}</p>)}
      <p>Nur durchgehende Einspeisung bei bestätigtem manuellem SUN-Betrieb. Für den tatsächlichen Verbrauch des einzelnen Geräts ist ein Zwischenzähler nötig.</p>
      <p>Leistung gegenüber derselben Berliner Stunde an mindestens drei der sieben Vortage. Wetter, Verschattung und Ausrichtung können Unterschiede erklären.</p>
      <div className="grid gap-2 sm:grid-cols-2">{data.sources.map(s => <div key={s.name}>{s.name} · {s.change_pct == null ? "Zu wenig Vergleichsdaten" : s.change_pct + " % über " + s.hours + " Vergleichsstunden"}</div>)}</div>
      <p>SUN v1 · {sim.valid} von {sim.total} Messpunkten auswertbar · keine Befehle</p>
      {Object.entries(sim.reasons).map(([why,n]) => <div key={why}>{n} × {why}</div>)}
      {Object.entries(sim.examples).map(([action,d]) => <div key={action}>{time(d.ts)} · {action} · Netzabweichung {watts(d.delta_w)} · Ziel {watts(d.target_w)} {d.blocked.join(", ")}</div>)}
    </>}
  </Panel>;
}

import { useLayoutEffect, useRef } from "react";
import { X } from "lucide-react";

export const sources = {
  hoymiles: ["AhoyDTU · Hoymiles AC", "Prüfe bei Tageslicht die Verbindung zur AhoyDTU und den AC-Wert. Nachts kann der Wechselrichter inaktiv sein."],
  grid: ["Shelly Pro 3EM", "Vergleiche die Summe der drei Phasen mit der Gesamtleistung. Plus bedeutet Netzbezug, Minus Einspeisung."],
  battery: ["SmartShunt · Batterie DC", "Prüfe in der Diagnose den SmartShunt und den Zeitpunkt der letzten Batteriemessung."],
  sun2000: ["Trucki · SUN AC", "Prüfe in der Diagnose ACDISPLAY. ACSETPOINT ist die Vorgabe und bestätigt keine gemessene Leistung."],
  victron: ["Victron · MPPT DC", "Vergleiche die Regler einzeln. Die DC-Leistung lädt den Speicher und fließt nicht direkt ins Haus."],
};

function Reading({ id, reading, demo, timestamp }) {
  const [device, watts] = reading;
  const [label, help] = sources[id];
  const stale = device?.stale || device?.status === "stale";
  const status = stale ? "Veraltet" : device?.online === false ? "Offline" :
    watts == null ? "Messwert fehlt" : demo ? "Simuliert" : "Messwert vorhanden";
  const mqtt = device?._via_mqtt || id === "battery";
  const via = demo ? "Demo" : mqtt ? "MQTT" : device?.online ? "HTTP" : "–";
  const stamp = id === "grid" ? device?._ts : device?.power_ts;
  const age = (Date.parse(timestamp) - Date.parse(stamp)) / 1000;
  const ageText = !demo && Number.isFinite(age) && age >= 0 ? Math.floor(age) + " s" : "unbekannt";
  return (
    <section className="rounded-lg border border-white/10 bg-white/[0.035] p-3 text-sm">
      <div className="flex flex-wrap justify-between gap-1 font-medium">
        <span>{label}</span><span className="text-cyan-300">{via}</span>
      </div>
      <p className="mt-1 text-slate-300">{status}{!demo && " · Messalter beim Abruf " + ageText}</p>
      <details className="mt-2 text-slate-300">
        <summary className="cursor-pointer py-1 text-cyan-200">Prüfhilfe</summary>
        <p className="mt-1 leading-relaxed">{help}</p>
      </details>
    </section>
  );
}

export default function FlowDetails({ id, detail, readings, timestamp, demo, onClose }) {
  const dialog = useRef(null);
  useLayoutEffect(() => {
    const el = dialog.current;
    const trigger = document.activeElement;
    el.showModal();
    return () => {
      el.close();
      if (trigger?.isConnected) trigger.focus({ preventScroll: true });
    };
  }, []);
  const ids = id === "pv" ? ["hoymiles", "victron"] :
    id === "house" ? ["grid", "hoymiles", "sun2000"] : [id];
  return (
    <dialog ref={dialog} onCancel={event => { event.preventDefault(); onClose(); }} aria-labelledby="flow-title" data-testid="flow-details"
      className="m-auto max-h-[85dvh] w-[min(26rem,92vw)] overflow-y-auto rounded-xl border border-slate-600 bg-slate-950 p-0 text-slate-100 shadow-2xl backdrop:bg-black/70">
      <header className="sticky top-0 flex items-center justify-between border-b border-white/10 bg-slate-950 px-4 py-2">
        <h2 id="flow-title" className="font-semibold">{detail.title} · Messwerte</h2>
        <button type="button" className="rounded-lg p-3 hover:bg-white/10" aria-label="Messwerte schließen" onClick={onClose}><X size={20} /></button>
      </header>
      <div className="space-y-3 p-4">
        {ids.map(key => <Reading key={key} id={key} reading={readings[key]} demo={demo} timestamp={timestamp} />)}
        <dl className="divide-y divide-white/10 text-sm">
          {detail.rows.map(({ l, v }, i) => <div key={i} className="flex flex-wrap justify-between gap-2 py-2">
            <dt className="text-slate-400">{l}</dt><dd className="font-mono">{v}</dd>
          </div>)}
        </dl>
      </div>
    </dialog>
  );
}

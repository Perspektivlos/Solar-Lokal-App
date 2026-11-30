/* Helle A4-Druckansicht eines Kalendertags (optional mit Vergleichstag) für Browserdruck / PDF. */
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, ReferenceLine } from "recharts";
import { ArrowLeft, Printer } from "lucide-react";
import { APP_NAME, APP_VERSION } from "../lib/appmeta";
import { hhmm } from "../components/verlauf/shared";
import DayBalanceTable from "../components/verlauf-day/DayBalanceTable";
import { useVerlaufDay } from "../components/verlauf-day/useVerlaufDay";
import { TOD_TICKS, fmtDayLong, fmtDay, mergeDays, todLabel } from "../components/verlauf-day/dayutils";

const INK = { PV: "#D97706", Haus: "#E11D48", Netz: "#4F46E5", Akku: "#0891B2", SUN: "#7C3AED", SoC: "#65A30D" };
const TICK = { fontSize: 9, fill: "#475569", fontFamily: "JetBrains Mono" };
const CHARTS = [
  { id: "ac", title: "Leistung AC · PV, Haus, Netz", keys: ["PV", "Haus", "Netz"], unit: "W" },
  { id: "dc", title: "Batterie DC (SmartShunt 290) · SUN-AC (Trucki/SUN)", keys: ["Akku", "SUN"], unit: "W" },
  { id: "soc", title: "Ladezustand (SmartShunt)", keys: ["SoC"], unit: "%" },
];
const LEGEND = { PV: "PV", Haus: "Haus", Netz: "Netz (+Bezug/−Einspeisung)", Akku: "Akku DC (+Laden/−Entladen)", SUN: "SUN AC", SoC: "SoC" };

function PrintChart({ chart, rows, compare }) {
  return (
    <section className="break-inside-avoid" data-testid={`vd-print-chart-${chart.id}`}>
      <div className="flex items-baseline justify-between gap-2 mb-1">
        <h3 className="text-[11px] font-bold text-slate-900">{chart.title}</h3>
        <div className="flex flex-wrap gap-x-3 font-mono text-[8.5px] text-slate-600">
          {chart.keys.map((k) => <span key={k}><span className="inline-block w-3 h-[2px] align-middle mr-1" style={{ background: INK[k] }} />{LEGEND[k]}</span>)}
          {compare && <span>gestrichelt = {fmtDay(compare)}</span>}
        </div>
      </div>
      <LineChart width={690} height={chart.id === "soc" ? 120 : 170} data={rows} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid stroke="#e2e8f0" vertical={false} />
        <XAxis type="number" dataKey="tod" domain={[0, 1440]} ticks={TOD_TICKS} tickFormatter={todLabel} tick={TICK} axisLine={{ stroke: "#cbd5e1" }} tickLine={false} />
        <YAxis tick={TICK} axisLine={false} tickLine={false} width={56} tickFormatter={(v) => `${v.toLocaleString("de-DE")}\u00a0${chart.unit}`} domain={chart.unit === "%" ? [0, 100] : ["auto", "auto"]} />
        <ReferenceLine y={0} stroke="#94a3b8" />
        {chart.keys.map((k) => <Line key={k} dataKey={k} stroke={INK[k]} strokeWidth={1.4} dot={false} isAnimationActive={false} />)}
        {compare && chart.keys.map((k) => <Line key={`${k}_cmp`} dataKey={`${k}_cmp`} stroke={INK[k]} strokeOpacity={0.6} strokeDasharray="4 3" strokeWidth={1.1} dot={false} isAnimationActive={false} />)}
      </LineChart>
    </section>
  );
}

const sourceLine = (d) => (d?.sample_count ? `${d.sample_count.toLocaleString("de-DE")} Messpunkte · ${hhmm(d.first_ts)}–${hhmm(d.last_ts)} Uhr · Tageslänge ${d.hours} h` : "keine Messwerte gespeichert");

// Handy: A4-Blatt (≈794 px) auf Bildschirmbreite verkleinern; beim Drucken greift zoom: 1 aus index.css
function useFitZoom(width = 794) {
  const [zoom, setZoom] = useState(1);
  useEffect(() => {
    // clientWidth statt innerWidth: auf echten Handys wächst innerWidth mit überbreitem Inhalt (Layout-Viewport)
    const fit = () => setZoom(Math.min(1, (document.documentElement.clientWidth - 16) / width));
    fit();
    window.addEventListener("resize", fit);
    return () => window.removeEventListener("resize", fit);
  }, [width]);
  return zoom;
}

export default function VerlaufDruck() {
  const [params] = useSearchParams();
  const date = params.get("tag");
  const compareDate = params.get("vergleich");
  const day = useVerlaufDay(date);
  const cmp = useVerlaufDay(compareDate);
  const compare = cmp.data?.sample_count ? cmp.data : null;
  const rows = useMemo(() => mergeDays(day.data, compare), [day.data, compare]);
  const demo = (day.data?.demo_rows || 0) > 0 || (compare?.demo_rows || 0) > 0;
  const zoom = useFitZoom();

  useEffect(() => {
    const pageStyle = document.createElement("style");
    pageStyle.textContent = "@page { size: A4 portrait; margin: 0; }";
    document.head.appendChild(pageStyle);
    document.documentElement.classList.add("verlauf-print");
    document.title = `Tagesbericht ${date || ""} · ${APP_NAME}`;
    return () => { pageStyle.remove(); document.documentElement.classList.remove("verlauf-print"); };
  }, [date]);

  if (!/^\d{4}-\d{2}-\d{2}$/.test(date || "")) {
    return (
      <div className="min-h-screen grid place-items-center bg-slate-100 px-4 text-center" data-testid="verlauf-druck-page">
        <div className="space-y-3" data-testid="vd-print-no-day">
          <p className="text-[14px] text-slate-700">Kein Kalendertag gewählt. Bitte auf der Verlaufsseite einen Tag auswählen.</p>
          <Link to="/verlauf" className="inline-flex items-center gap-1.5 text-[12px] text-slate-600 hover:text-slate-900" data-testid="vd-print-back"><ArrowLeft size={14} /> Zum Verlauf</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-100 py-3 sm:py-6 print:min-h-0 print:bg-white print:py-0" data-testid="verlauf-druck-page">
      <div className="print-hide mx-auto mb-3 sm:mb-4 flex items-center justify-between gap-3 px-3 sm:px-4" style={{ maxWidth: "210mm" }}>
        <Link to={`/verlauf?tag=${date || ""}${compareDate ? `&vergleich=${compareDate}` : ""}`} className="inline-flex items-center gap-1.5 text-[12px] text-slate-600 hover:text-slate-900" data-testid="vd-print-back"><ArrowLeft size={14} /> Zum Verlauf</Link>
        <button type="button" onClick={() => window.print()} disabled={!day.data} data-testid="vd-print-button"
          className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-2 text-[12px] text-white hover:bg-slate-700 disabled:opacity-40 transition-colors"><Printer size={14} /> Drucken / als PDF speichern</button>
      </div>
      <article className="verlauf-a4 mx-auto bg-white text-slate-900 shadow-sm print:shadow-none" style={{ width: "210mm", minHeight: "297mm", padding: "12mm", zoom }} data-zoom={zoom.toFixed(2)} data-testid="vd-print-sheet">
        <header className="flex items-start justify-between gap-4 border-b-2 border-slate-900 pb-2">
          <div>
            <div className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-500">{APP_NAME} · v{APP_VERSION}</div>
            <h1 className="text-[18px] font-bold leading-tight" data-testid="vd-print-title">Tagesbericht Energie · {fmtDayLong(date)}</h1>
            {compareDate && <div className="text-[11px] text-slate-600" data-testid="vd-print-compare">Vergleich mit {fmtDayLong(compareDate)}{!compare && !cmp.loading ? " (keine Messwerte)" : ""}</div>}
          </div>
          <div className="text-right font-mono text-[8.5px] text-slate-500 leading-relaxed">
            <div>Ortszeit Europe/Berlin · 5-min-Mittel</div>
            <div>erstellt {new Date().toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" })}</div>
          </div>
        </header>
        {demo && <div className="mt-2 rounded border border-amber-500 bg-amber-50 px-2 py-1 text-[10px] font-bold text-amber-800" data-testid="vd-print-demo">DEMO-DATEN – simulierte Werte, keine Anlagenmessung</div>}
        <div className="mt-2 font-mono text-[9px] text-slate-600" data-testid="vd-print-source">
          Tag: {day.loading && !day.data ? "lade…" : sourceLine(day.data)}{compareDate && <> · Vergleich: {cmp.loading && !cmp.data ? "lade…" : sourceLine(cmp.data)}</>}
        </div>
        {day.error && <div className="mt-2 text-[11px] text-rose-700" data-testid="vd-print-error">{day.error}</div>}
        <div className="mt-3 space-y-3">
          {CHARTS.map((c) => <PrintChart key={c.id} chart={c} rows={rows} compare={compare ? compareDate : null} />)}
        </div>
        <div className="mt-3 break-inside-avoid"><DayBalanceTable day={day.data} compare={compare} variant="print" /></div>
        <footer className="mt-3 border-t border-slate-300 pt-1.5 font-mono text-[8px] text-slate-500">
          Quellen: PV/Haus/Netz AC-Bilanz (Hoymiles, Victron MPPT, Shelly Pro 3EM) · Batterie nur SmartShunt 290 (DC) · Wechselrichter nur Trucki/SUN-2000 (AC) · keine Ersatzwerte, Datenlücken bleiben leer.
        </footer>
      </article>
    </div>
  );
}

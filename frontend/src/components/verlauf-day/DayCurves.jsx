/* Tageskurven: Multilinie (ausblendbare Kurven) oder vier getrennte Kanäle, jeweils mit Vergleichstag. */
import { useState } from "react";
import { TrendingUp } from "lucide-react";
import { CARD } from "../verlauf/shared";
import DayChart, { DayEmpty } from "./DayChart";
import { SERIES, fmtDay } from "./dayutils";
import { useIsMobile } from "../../hooks/use-mobile";

const byKey = Object.fromEntries(SERIES.map((s) => [s.key, s]));
const CHANNELS = [
  { id: "pv", title: "PV-Erzeugung", note: "Hoymiles AC + MPPT DC", series: [byKey.PV] },
  { id: "haus", title: "Hausverbrauch", note: "AC · Shelly-Bilanz", series: [byKey.Haus] },
  { id: "akku", title: "Batterie DC & SUN AC", note: "SmartShunt 290 (DC) · Trucki/SUN (AC) · SoC rechts", series: [byKey.Akku, byKey.SUN], soc: true },
  { id: "netz", title: "Netz", note: "AC · Bezug positiv, Einspeisung negativ", series: [byKey.Netz] },
];

function Head({ day, compare, children }) {
  return (
    <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-3 pb-4 border-b border-white/[0.06]">
      <div>
        <div className="flex items-center gap-2 font-bold uppercase tracking-[0.04em] text-[12.5px] sm:text-[13px] text-white" data-testid="vd-curves-title">
          <TrendingUp size={15} className="text-cyan-300 shrink-0" /> Tagesverlauf · {fmtDay(day)}{compare ? ` gegen ${fmtDay(compare)}` : ""}
        </div>
        <div className="text-[11px] text-white/45 mt-0.5">5-Minuten-Mittel · Ortszeit Europe/Berlin{compare ? " · gestrichelt = Vergleichstag" : ""} · Lücken bleiben Lücken</div>
      </div>
      {children}
    </div>
  );
}

export function DayMulti({ rows, day, compare, loading }) {
  const [hidden, setHidden] = useState({});
  const height = useIsMobile() ? 280 : 360;
  const visible = SERIES.filter((s) => !hidden[s.key]);
  return (
    <div className={`${CARD} p-4 sm:p-6`} data-testid="vd-multi">
      <Head day={day} compare={compare}>
        <div className="flex flex-wrap gap-1.5 sm:gap-2" data-testid="vd-legend">
          {SERIES.map((s) => (
            <button key={s.key} type="button" onClick={() => setHidden((h) => ({ ...h, [s.key]: !h[s.key] }))} aria-pressed={!hidden[s.key]} data-testid={`vd-legend-${s.field}`}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 sm:py-1 rounded-md border font-mono text-[11px] transition-opacity ${hidden[s.key] ? "opacity-35" : "opacity-100"}`}
              style={{ color: s.color, borderColor: `${s.color}55`, background: `${s.color}14` }}>
              <span className="w-2 h-2 rounded-full" style={{ background: s.color }} />{s.label}<span className="hidden sm:inline text-white/40">{s.tag}</span>
            </button>
          ))}
        </div>
      </Head>
      <div className="pt-4">
        {rows.length ? <DayChart rows={rows} series={visible} compare={!!compare} height={height} testid="vd-multi-chart" /> : <DayEmpty loading={loading} height={height} />}
      </div>
    </div>
  );
}

export function DayFour({ rows, day, compare, loading }) {
  const height = useIsMobile() ? 180 : 210;
  return (
    <div className="space-y-4" data-testid="vd-four">
      <div className={`${CARD} p-4 sm:p-6`}><Head day={day} compare={compare} /></div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 sm:gap-4">
        {CHANNELS.map((c) => (
          <div key={c.id} className={`${CARD} p-3 sm:p-4`} data-testid={`vd-channel-${c.id}`}>
            <div className="font-bold text-[12.5px] text-white">{c.title}</div>
            <div className="font-mono text-[10px] text-white/40 mb-2">{c.note}</div>
            {rows.length ? <DayChart rows={rows} series={c.series} compare={!!compare} soc={c.soc} height={height} /> : <DayEmpty loading={loading} height={height} />}
          </div>
        ))}
      </div>
    </div>
  );
}

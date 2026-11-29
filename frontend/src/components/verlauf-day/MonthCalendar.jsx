/* Monatskalender (Mo–So): Tage ohne Messwerte/Zukunft ausgegraut, ertragsstärkster Tag des Monats markiert. */
import { useState } from "react";
import { ChevronLeft, ChevronRight, Star } from "lucide-react";
import { formatNum } from "../solar-ui";

const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const monthOf = (iso) => iso.slice(0, 7);
const shiftMonth = (ym, n) => {
  const [y, m] = ym.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1 + n, 1)).toISOString().slice(0, 7);
};
const NAV = "grid place-items-center w-7 h-7 rounded-md text-white/60 hover:bg-white/10 disabled:opacity-25 transition-colors";

function dayClass({ selected, usable, best }) {
  if (selected) return "bg-cyan-400/25 text-cyan-100 border border-cyan-300/60";
  if (best) return "bg-amber-400/10 text-amber-100 border border-amber-400/60 hover:bg-amber-400/20";
  if (usable) return "text-white/85 hover:bg-white/10 border border-transparent";
  return "text-white/20 line-through decoration-white/15 cursor-not-allowed border border-transparent";
}

function BestLine({ best, testid }) {
  return (
    <div className="mb-2 flex items-center justify-center gap-1.5 font-mono text-[10px]" data-testid={`${testid}-best`}>
      {best
        ? <><Star size={10} className="text-amber-300 fill-amber-300" /><span className="text-amber-200">Spitzentag {best.date.slice(8)}.{best.date.slice(5, 7)}. · {formatNum(best.pv_kwh, 2)} kWh PV</span></>
        : <span className="text-white/35">kein PV-Ertrag erfasst</span>}
    </div>
  );
}

export default function MonthCalendar({ value, today, available, oldest, best = {}, onPick, testid }) {
  const [month, setMonth] = useState(monthOf(value || today));
  const [y, m] = month.split("-").map(Number);
  const first = new Date(Date.UTC(y, m - 1, 1));
  const days = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const lead = (first.getUTCDay() + 6) % 7;
  const cells = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`)];
  const top = best[month];
  return (
    <div className="w-[264px]" data-testid={testid}>
      <div className="flex items-center justify-between mb-1">
        <button type="button" disabled={oldest && month <= monthOf(oldest)} onClick={() => setMonth(shiftMonth(month, -1))} aria-label="Vormonat" data-testid={`${testid}-prev`} className={NAV}><ChevronLeft size={15} /></button>
        <span className="font-mono text-[12px] text-white" data-testid={`${testid}-month`}>{first.toLocaleDateString("de-DE", { month: "long", year: "numeric", timeZone: "UTC" })}</span>
        <button type="button" disabled={month >= monthOf(today)} onClick={() => setMonth(shiftMonth(month, 1))} aria-label="Folgemonat" data-testid={`${testid}-next`} className={NAV}><ChevronRight size={15} /></button>
      </div>
      <BestLine best={top} testid={testid} />
      <div className="grid grid-cols-7 gap-1 text-center">
        {WEEKDAYS.map((d) => <span key={d} className="font-mono text-[9.5px] uppercase text-white/35 py-1">{d}</span>)}
        {cells.map((iso, i) => {
          if (!iso) return <span key={`e${i}`} />;
          const usable = available.has(iso) && iso <= today;
          const isBest = top?.date === iso;
          const title = !usable ? (iso > today ? "Zukunft" : "keine Daten") : isBest ? `Ertragsstärkster Tag im Monat · ${formatNum(top.pv_kwh, 2)} kWh PV${iso === today ? " (bisher)" : ""}` : "Messwerte vorhanden";
          return (
            <button key={iso} type="button" disabled={!usable} onClick={() => onPick(iso)} title={title} data-best={isBest ? "true" : undefined} data-testid={`${testid}-day-${iso}`}
              className={`relative h-8 rounded-md font-mono text-[11.5px] transition-colors ${dayClass({ selected: iso === value, usable, best: isBest })} ${iso === today && iso !== value ? "ring-1 ring-white/25" : ""}`}>
              {Number(iso.slice(8))}
              {isBest && <Star size={8} className="absolute top-0.5 right-0.5 text-amber-300 fill-amber-300" data-testid={`${testid}-best-marker`} />}
            </button>
          );
        })}
      </div>
      <div className="mt-2 pt-2 border-t border-white/[0.08] flex items-center justify-between gap-2 font-mono text-[9.5px] text-white/40">
        <span><span className="text-white/20 line-through">12</span> keine Daten · <Star size={8} className="inline -mt-0.5 text-amber-300 fill-amber-300" /> Spitzentag</span>
        <span>ab {oldest ? oldest.split("-").reverse().join(".") : "–"}</span>
      </div>
    </div>
  );
}

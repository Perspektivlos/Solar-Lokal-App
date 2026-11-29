/* Monatskalender (Mo–So): Tage ohne gespeicherte Messwerte und Zukunft sind ausgegraut. */
import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const monthOf = (iso) => iso.slice(0, 7);
const shiftMonth = (ym, n) => {
  const [y, m] = ym.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1 + n, 1)).toISOString().slice(0, 7);
};

export default function MonthCalendar({ value, today, available, oldest, onPick, testid }) {
  const [month, setMonth] = useState(monthOf(value || today));
  const [y, m] = month.split("-").map(Number);
  const first = new Date(Date.UTC(y, m - 1, 1));
  const days = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const lead = (first.getUTCDay() + 6) % 7;
  const cells = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`)];
  const canPrev = !oldest || month > monthOf(oldest);
  const canNext = month < monthOf(today);
  return (
    <div className="w-[264px]" data-testid={testid}>
      <div className="flex items-center justify-between mb-2">
        <button type="button" disabled={!canPrev} onClick={() => setMonth(shiftMonth(month, -1))} aria-label="Vormonat" data-testid={`${testid}-prev`}
          className="grid place-items-center w-7 h-7 rounded-md text-white/60 hover:bg-white/10 disabled:opacity-25 transition-colors"><ChevronLeft size={15} /></button>
        <span className="font-mono text-[12px] text-white" data-testid={`${testid}-month`}>{first.toLocaleDateString("de-DE", { month: "long", year: "numeric", timeZone: "UTC" })}</span>
        <button type="button" disabled={!canNext} onClick={() => setMonth(shiftMonth(month, 1))} aria-label="Folgemonat" data-testid={`${testid}-next`}
          className="grid place-items-center w-7 h-7 rounded-md text-white/60 hover:bg-white/10 disabled:opacity-25 transition-colors"><ChevronRight size={15} /></button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center">
        {WEEKDAYS.map((d) => <span key={d} className="font-mono text-[9.5px] uppercase text-white/35 py-1">{d}</span>)}
        {cells.map((iso, i) => {
          if (!iso) return <span key={`e${i}`} />;
          const has = available.has(iso);
          const future = iso > today;
          const selected = iso === value;
          return (
            <button key={iso} type="button" disabled={!has || future} onClick={() => onPick(iso)} data-testid={`${testid}-day-${iso}`}
              title={future ? "Zukunft" : has ? "Messwerte vorhanden" : "keine Daten"}
              className={`h-8 rounded-md font-mono text-[11.5px] transition-colors ${selected ? "bg-cyan-400/25 text-cyan-100 border border-cyan-300/60" : has && !future ? "text-white/85 hover:bg-white/10 border border-transparent" : "text-white/20 line-through decoration-white/15 cursor-not-allowed border border-transparent"} ${iso === today && !selected ? "ring-1 ring-white/25" : ""}`}>
              {Number(iso.slice(8))}
            </button>
          );
        })}
      </div>
      <div className="mt-2 pt-2 border-t border-white/[0.08] flex items-center justify-between font-mono text-[9.5px] text-white/40">
        <span><span className="text-white/20 line-through">12</span> = keine Daten</span>
        <span>Aufbewahrung ab {oldest ? oldest.split("-").reverse().join(".") : "–"}</span>
      </div>
    </div>
  );
}

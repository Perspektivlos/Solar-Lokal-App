/* Tageswahl: Vortag/Folgetag, Kalender, Vergleich (Vortag, Vorwoche, frei) und Druckansicht. */
import { useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, GitCompare, Printer, X } from "lucide-react";
import { Popover, PopoverContent, PopoverTrigger } from "../ui/popover";
import MonthCalendar from "./MonthCalendar";
import { addDays, fmtDay } from "./dayutils";

const GROUP = "inline-flex items-center gap-1 rounded-xl border border-white/[0.08] bg-[#0b0f17] p-1";
const BTN = "inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[12px] border transition-colors disabled:opacity-30 disabled:cursor-not-allowed";
const OFF = `${BTN} border-transparent text-white/60 hover:text-white hover:bg-white/[0.05]`;
const ON = `${BTN} border-cyan-400/30 bg-cyan-500/15 text-cyan-100`;

function CalendarButton({ value, days, onPick, label, testid, disabled }) {
  const [open, setOpen] = useState(false);
  const available = new Set((days?.days || []).map((d) => d.date));
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button type="button" disabled={disabled || !days?.today} className={value ? ON : OFF} data-testid={`${testid}-trigger`}>
          <CalendarDays size={13} /> <span className="font-mono">{label}</span>
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-auto p-3 bg-[#0b0f17] border-white/10 text-white">
        <MonthCalendar value={value} today={days?.today} available={available} oldest={days?.oldest_checked} best={days?.best_by_month || {}}
          onPick={(iso) => { setOpen(false); onPick(iso); }} testid={testid} />
      </PopoverContent>
    </Popover>
  );
}

export default function DayToolbar({ days, date, compare, onDate, onCompare, printHref }) {
  const today = days?.today;
  const step = (n) => onDate(addDays(date || today, n));
  const quick = [{ id: "vortag", label: "Vortag", iso: date && addDays(date, -1) }, { id: "vorwoche", label: "Vorwoche", iso: date && addDays(date, -7) }];
  return (
    <div className="flex flex-col xl:flex-row xl:items-center gap-3" data-testid="vd-toolbar">
      <div className={`${GROUP} flex-wrap`} role="group" aria-label="Kalendertag">
        <button type="button" className={OFF} onClick={() => step(-1)} disabled={!today} data-testid="vd-prev-day"><ChevronLeft size={13} /> Vortag</button>
        <CalendarButton value={date} days={days} onPick={onDate} label={date ? fmtDay(date) : "Tag wählen"} testid="vd-calendar" />
        <button type="button" className={OFF} onClick={() => step(1)} disabled={!date || date >= today} data-testid="vd-next-day">Folgetag <ChevronRight size={13} /></button>
        <button type="button" className={date === today ? ON : OFF} onClick={() => onDate(today)} disabled={!today} data-testid="vd-today">Heute</button>
      </div>
      <div className={`${GROUP} flex-wrap`} role="group" aria-label="Vergleich">
        <span className="inline-flex items-center gap-1.5 px-2 font-mono text-[10.5px] uppercase tracking-[0.1em] text-white/40"><GitCompare size={12} /> Vergleich</span>
        {quick.map((q) => (
          <button key={q.id} type="button" disabled={!date} className={compare && compare === q.iso ? ON : OFF} onClick={() => onCompare(q.iso)} data-testid={`vd-compare-${q.id}`}>{q.label}</button>
        ))}
        <CalendarButton value={compare} days={days} onPick={onCompare} disabled={!date} label={compare ? fmtDay(compare) : "Tag wählen"} testid="vd-compare-calendar" />
        {compare && <button type="button" className={OFF} onClick={() => onCompare(null)} aria-label="Vergleich beenden" data-testid="vd-compare-off"><X size={13} /></button>}
      </div>
      <a href={date ? printHref : undefined} target="_blank" rel="noopener noreferrer" aria-disabled={!date} data-testid="vd-print-link"
        className={`xl:ml-auto inline-flex items-center gap-1.5 self-start px-3 py-2 rounded-lg border font-mono text-[11px] uppercase tracking-[0.12em] transition-colors ${date ? "border-white/15 text-white/80 hover:bg-white/[0.06]" : "border-white/[0.06] text-white/25 pointer-events-none"}`}>
        <Printer size={13} /> Druckansicht
      </a>
    </div>
  );
}

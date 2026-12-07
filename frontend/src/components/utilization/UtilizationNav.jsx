import { ChevronLeft, ChevronRight } from "lucide-react";

const BTN = "inline-flex items-center justify-center h-8 px-2 rounded-md border border-white/12 text-white/70 hover:text-white hover:bg-white/5 disabled:opacity-30 disabled:pointer-events-none transition-colors";

export const UtilizationNav = ({ mode, onMode, label, onPrev, onNext, onToday, prevDisabled, nextDisabled, isCurrent }) => (
  <div className="flex flex-wrap items-center gap-2">
    <div className="inline-flex rounded-md overflow-hidden border border-white/12" role="group" data-testid="util-mode">
      {[["day", "Tag"], ["month", "Monat"]].map(([v, l]) => (
        <button key={v} type="button" onClick={() => onMode(v)} aria-pressed={mode === v} data-testid={`util-mode-${v}`}
          className={`px-3 h-8 font-mono text-[11px] uppercase tracking-[0.12em] transition-colors ${mode === v ? "bg-amber-400/20 text-amber-200" : "text-white/55 hover:text-white hover:bg-white/5"}`}>
          {l}
        </button>
      ))}
    </div>
    <button type="button" className={BTN} onClick={onPrev} disabled={prevDisabled} aria-label="Zurück" data-testid="util-prev"><ChevronLeft size={15} /></button>
    <span className="font-mono text-xs text-white/85 min-w-[9.5rem] text-center" data-testid="util-period-label">{label}</span>
    <button type="button" className={BTN} onClick={onNext} disabled={nextDisabled} aria-label="Weiter" data-testid="util-next"><ChevronRight size={15} /></button>
    {!isCurrent && (
      <button type="button" className={`${BTN} font-mono text-[10px] uppercase tracking-[0.12em]`} onClick={onToday} data-testid="util-today">
        {mode === "day" ? "Heute" : "Aktuell"}
      </button>
    )}
  </div>
);

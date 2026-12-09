import { ACCENT } from "./format";

const LIMIT = { hoymiles: "Abregelung", sun: "Obergrenze" };
const SHORT = { under_yield: "schwacher Ertrag", no_yield: "kein Ertrag", limit_unknown: "Grenze unklar" };
const DOT = { critical: "bg-red-400", warning: "bg-amber-400", info: "bg-cyan-400" };

const label = (code, device) => (code === "limit" ? LIMIT[device] || "Leistungsmaximum" : SHORT[code] || code);
const short = (iso) => `${iso.slice(8)}.${iso.slice(5, 7)}.`;

// Je Gerät die Tage mit Hinweisen; Klick öffnet die Tagesansicht.
export const HintTimeline = ({ hints, meta, onDay }) => {
  const rows = meta
    .map((m) => ({
      ...m,
      entries: hints.filter((h) => h.device === m.key)
        .flatMap((h) => h.days.map((date) => ({ date, code: h.code, severity: h.severity })))
        .sort((a, b) => a.date.localeCompare(b.date)),
    }))
    .filter((r) => r.entries.length);
  if (!rows.length) return null;
  return (
    <div className="space-y-2.5" data-testid="util-hint-timeline">
      <div className="font-mono text-[10px] uppercase tracking-[0.22em] text-white/55">Hinweis-Verlauf · Tag anklicken</div>
      {rows.map((r) => (
        <div key={r.key} className="flex flex-col sm:flex-row sm:items-start gap-2" data-testid={`util-timeline-${r.key}`}>
          <div className="sm:w-44 shrink-0 flex items-center gap-2 text-sm text-white/80 sm:pt-1">
            <span className="w-2 h-2 rounded-sm" style={{ background: ACCENT[r.key] }} />{r.label}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {r.entries.map((e) => (
              <button key={`${e.date}-${e.code}`} type="button" onClick={() => onDay(e.date)}
                data-testid={`util-timeline-day-${r.key}-${e.date}-${e.code}`}
                className="inline-flex items-center gap-1.5 rounded-md border border-white/12 px-2 py-1 font-mono text-[10px] text-white/75 hover:text-white hover:bg-white/5 hover:border-white/25 active:scale-[0.97] transition-[color,background-color,border-color,transform]">
                <span className={`w-1.5 h-1.5 rounded-full ${DOT[e.severity] || DOT.info}`} />
                {short(e.date)} · {label(e.code, r.key)}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
};

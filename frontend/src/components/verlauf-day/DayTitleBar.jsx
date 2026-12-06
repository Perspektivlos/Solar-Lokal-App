/* Titelleiste der Verlaufsseite: Modus-Badge (Live / Tag / Vergleich), Grafana, Ansicht und Zeitfenster. */
import { Activity, Layers, BarChart3, ExternalLink } from "lucide-react";
import { RANGES } from "../verlauf/shared";

const VIEWS = [
  { id: "multi", label: "Multilinie", icon: Layers },
  { id: "four", label: "4 Kanäle", icon: BarChart3 },
];
const FRAME = "items-center gap-1 rounded-xl border border-white/[0.08] bg-[#0b0f17] p-1";
const BADGE = {
  live: ["Live Synchron", "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"],
  day: ["Kalendertag", "border-cyan-400/30 bg-cyan-400/10 text-cyan-200"],
  compare: ["Tagesvergleich", "border-violet-400/30 bg-violet-400/10 text-violet-200"],
};

export default function DayTitleBar({ mode, view, onView, range, onRange, grafanaUrl }) {
  const [label, cls] = BADGE[mode];
  return (
    <div className="flex flex-col lg:flex-row lg:items-center gap-3 lg:gap-6" data-testid="vp-titlebar">
      <div className="flex items-center gap-x-3 gap-y-2 flex-wrap min-w-0 lg:flex-1">
        <div className="flex items-center gap-2.5 sm:gap-3 min-w-0">
          <span className="grid place-items-center w-8 h-8 sm:w-9 sm:h-9 rounded-lg border border-cyan-400/30 bg-cyan-400/10 shrink-0"><Activity size={16} className="text-cyan-300" /></span>
          <h1 className="text-base sm:text-xl font-bold tracking-tight text-white leading-tight" data-testid="vp-title">
            Energie-Analyse<span className="hidden sm:inline"> · Zeitverlauf &amp; Tageswahl</span>
          </h1>
        </div>
        <span className={`px-2 py-0.5 rounded-md border font-mono text-[11px] ${cls}`} data-testid="vp-live-badge">{label}</span>
      </div>
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:gap-3" data-testid="vp-controls">
        <div className="flex items-stretch gap-2 sm:contents">
          <div className={`flex flex-1 sm:inline-flex sm:flex-none ${FRAME}`} role="group" aria-label="Ansicht" data-testid="vp-view-toggle">
            {VIEWS.map((v) => (
              <button key={v.id} type="button" onClick={() => onView(v.id)} aria-pressed={view === v.id} data-testid={`vp-view-${v.id}`}
                className={`flex-1 sm:flex-none inline-flex items-center justify-center gap-1.5 px-3 py-2 sm:py-1.5 rounded-lg text-[12px] transition-colors ${view === v.id ? "bg-cyan-500/15 text-cyan-200 border border-cyan-400/30" : "text-white/50 border border-transparent hover:text-white/85"}`}>
                <v.icon size={13} /> {v.label}
              </button>
            ))}
          </div>
          {grafanaUrl && (
            <a href={grafanaUrl} target="_blank" rel="noopener noreferrer" title={`Grafana öffnen · ${grafanaUrl}`} aria-label="Grafana öffnen" data-testid="grafana-link"
              className="sm:order-first inline-flex items-center justify-center gap-1.5 px-3.5 sm:px-3 py-2 rounded-xl sm:rounded-lg border border-cyan-400/25 bg-cyan-400/[0.07] font-mono text-[11px] uppercase tracking-[0.12em] text-cyan-200 hover:bg-cyan-400/15 transition-colors">
              <BarChart3 size={14} /> <span className="hidden sm:inline">Grafana</span> <ExternalLink size={11} className="opacity-60" />
            </a>
          )}
        </div>
        <div className={`grid grid-cols-5 sm:inline-flex ${FRAME}`} role="group" aria-label="Live-Zeitfenster" data-testid="vp-range-toggle">
          {RANGES.map((r) => (
            <button key={r} type="button" onClick={() => onRange(r)} aria-pressed={mode === "live" && range === r} data-testid={`vp-range-${r}`}
              className={`px-2.5 py-2 sm:py-1.5 rounded-lg font-mono text-[12px] text-center transition-colors ${mode === "live" && range === r ? "bg-white/10 text-white font-semibold" : "text-white/50 hover:text-white/85"}`}>
              {r}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

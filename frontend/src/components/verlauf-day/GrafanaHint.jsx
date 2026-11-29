/* Hinweis: Woche, Monat, Jahr und Vorjahresvergleich laufen ausschließlich über Grafana (InfluxDB). */
import { BarChart3, ExternalLink } from "lucide-react";
import { CARD } from "../verlauf/shared";

export default function GrafanaHint({ grafanaUrl }) {
  return (
    <div className={`${CARD} p-4 sm:p-5 flex flex-col md:flex-row md:items-center gap-3`} data-testid="vd-grafana-hint">
      <span className="grid place-items-center w-9 h-9 rounded-lg border border-white/10 bg-white/[0.03] shrink-0"><BarChart3 size={16} className="text-white/60" /></span>
      <div className="min-w-0 flex-1">
        <div className="font-bold text-[13px] text-white">Langzeitauswertung in Grafana</div>
        <div className="text-[12px] text-white/50 mt-0.5">
          Woche, Monat, Jahr, Vorjahresvergleich und stärkste/schwächste Tage kommen aus der Tagesbilanz in InfluxDB
          (Messung <span className="font-mono text-white/70">energy_day</span>). Die App zeigt einzelne Kalendertage im Aufbewahrungszeitraum.
        </div>
      </div>
      {grafanaUrl && (
        <a href={grafanaUrl} target="_blank" rel="noopener noreferrer" data-testid="vd-grafana-hint-link"
          className="inline-flex items-center gap-1.5 self-start md:self-auto px-3 py-2 rounded-lg border border-cyan-400/25 bg-cyan-400/[0.07] font-mono text-[11px] uppercase tracking-[0.12em] text-cyan-200 hover:bg-cyan-400/15 transition-colors">
          Grafana öffnen <ExternalLink size={11} className="opacity-60" />
        </a>
      )}
    </div>
  );
}

import { AlertOctagon, CheckCircle2, Info, TriangleAlert } from "lucide-react";

const STYLE = {
  critical: ["text-red-300", "border-l-red-400", AlertOctagon],
  warning: ["text-amber-300", "border-l-amber-400", TriangleAlert],
  info: ["text-cyan-300", "border-l-cyan-400/70", Info],
};

export const UtilizationHints = ({ hints, testid, measured, emptyText }) => (
  <div className="space-y-2" data-testid={testid}>
    <div className="font-mono text-[10px] uppercase tracking-[0.22em] text-white/55">Hinweise</div>
    {!measured ? (
      <div className="font-mono text-xs text-white/45 italic" data-testid={`${testid}-no-data`}>{emptyText}</div>
    ) : hints.length === 0 ? (
      <div className="flex items-center gap-2 text-sm text-emerald-300/90" data-testid={`${testid}-none`}>
        <CheckCircle2 size={14} /> Keine Auffälligkeiten.
      </div>
    ) : hints.map((h, i) => {
      const [txt, border, Icon] = STYLE[h.severity] || STYLE.info;
      return (
        <div key={`${h.device}-${h.code}-${i}`} className={`flex items-start gap-2 border-l-2 ${border} bg-white/[0.02] px-3 py-2 text-sm text-white/80`}
          data-testid={`util-hint-${h.device}-${h.code}`}>
          <Icon size={14} className={`${txt} mt-0.5 shrink-0`} />
          <span>{h.message}</span>
        </div>
      );
    })}
  </div>
);

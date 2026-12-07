import { ACCENT, de, duration } from "./format";

const Row = ({ k, v, testid }) => (
  <div className="flex justify-between gap-3">
    <dt className="text-white/45">{k}</dt>
    <dd className="text-white/85 text-right" data-testid={testid}>{v}</dd>
  </div>
);

export const UtilizationCard = ({ meta, v, month }) => {
  const accent = ACCENT[meta.key];
  const pct = v.peak_pct;
  const atLimit = pct !== null && pct !== undefined && pct >= 97;
  const id = meta.key;
  return (
    <div className="rounded-md border border-white/10 bg-white/[0.02] p-4 transition-colors hover:bg-white/[0.04]" style={{ borderTop: `2px solid ${accent}` }} data-testid={`util-card-${id}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-sm font-medium text-white truncate">{meta.label}</div>
          <div className="font-mono text-[10px] text-white/45 mt-0.5" data-testid={`util-nominal-${id}`}>{meta.nominal_label}: {v.nominal_w ? `${de(v.nominal_w)} W` : "–"}</div>
        </div>
        {month && v.measured && <span className="font-mono text-[10px] text-white/45 shrink-0" data-testid={`util-days-${id}`}>{v.days} Tage</span>}
      </div>
      {!v.measured ? (
        <div className="font-mono text-xs text-white/40 italic mt-5" data-testid={`util-empty-${id}`}>Keine Messwerte</div>
      ) : (
        <>
          <div className="mt-3 flex items-baseline gap-1.5">
            <span className="font-mono text-2xl text-white" data-testid={`util-kwh-${id}`}>{de(v.kwh, 2)}</span>
            <span className="font-mono text-xs text-white/50">kWh</span>
          </div>
          <div className="mt-3">
            <div className="flex justify-between font-mono text-[10px] uppercase tracking-[0.14em] text-white/50">
              <span>Spitzen-Auslastung</span>
              <span className={atLimit ? "text-amber-300" : "text-white/80"} data-testid={`util-pct-${id}`}>{pct !== null && pct !== undefined ? `${de(pct)} %` : "–"}</span>
            </div>
            <div className="mt-1 h-1.5 rounded-full bg-white/10 overflow-hidden">
              <div className="h-full rounded-full transition-[width] duration-500" style={{ width: `${Math.min(100, pct || 0)}%`, background: atLimit ? "#F59E0B" : accent }} />
            </div>
          </div>
          <dl className="mt-3 space-y-1 font-mono text-[11px]">
            <Row k="Spitze" v={v.peak_w === null || v.peak_w === undefined ? "–" : `${de(v.peak_w)} W`} testid={`util-peak-${id}`} />
            <Row k={month ? "Volllaststd. (Ø/Tag)" : "Volllaststunden"} testid={`util-flh-${id}`}
              v={v.full_load_h === null || v.full_load_h === undefined ? "–" : month ? `${de(v.full_load_h, 1)} h (${de(v.full_load_h_avg, 1)} h)` : `${de(v.full_load_h, 1)} h`} />
            <Row k="An der Grenze" testid={`util-limit-${id}`}
              v={month && v.limit_days ? `${duration(v.limit_min)} · ${v.limit_days} Tage` : duration(v.limit_min)} />
          </dl>
        </>
      )}
    </div>
  );
};

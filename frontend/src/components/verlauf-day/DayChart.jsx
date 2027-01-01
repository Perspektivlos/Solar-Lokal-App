/* Tageskurven für Kalendertag + Vergleichstag (gestrichelt); x = Uhrzeit 00:00–24:00 Ortszeit. */
import { LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer, ReferenceLine } from "recharts";
import { formatNum } from "../solar-ui";
import { TICK, GRID_STROKE, compactW } from "../verlauf/shared";
import { SERIES, SOC, TOD_TICKS, todLabel } from "./dayutils";
import { useIsMobile } from "../../hooks/use-mobile";

const ALL = [...SERIES, SOC];
const MOBILE_TICKS = [0, 360, 720, 1080, 1440];
const labelOf = (dataKey) => {
  const base = ALL.find((s) => dataKey.startsWith(s.key));
  return `${base?.label || dataKey}${dataKey.endsWith("_cmp") ? " · Vgl." : ""}`;
};

function DayTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-white/15 bg-[#0b0f17]/95 px-3 py-2 font-mono text-[11px] shadow-xl" data-testid="vd-tooltip">
      <div className="text-white/50 mb-1">{todLabel(label)} Uhr</div>
      {payload.filter((p) => p.value != null).map((p) => (
        <div key={p.dataKey} className="flex items-center gap-2">
          <span className="w-2 h-2 rounded-full" style={{ background: p.color, opacity: p.dataKey.endsWith("_cmp") ? 0.55 : 1 }} />
          <span className="text-white/60 w-20">{labelOf(p.dataKey)}</span>
          <span className="text-white">{formatNum(p.value, 0)} {p.dataKey.startsWith("SoC") ? "%" : "W"}</span>
        </div>
      ))}
    </div>
  );
}

export function DayEmpty({ loading, height = 320 }) {
  return (
    <div className="grid place-items-center font-mono text-sm text-white/45 text-center px-4" style={{ height }} data-testid="vd-chart-empty">
      {loading ? "Lade Tagesdaten…" : "Für diesen Tag sind keine Messwerte gespeichert."}
    </div>
  );
}

export default function DayChart({ rows, series, compare, height = 320, soc = false, testid, range }) {
  const mobile = useIsMobile();
  return (
    <div style={{ height }} data-testid={testid}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: soc || mobile ? 4 : 12, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={GRID_STROKE} vertical={false} />
          <XAxis type="number" dataKey="tod" domain={range || [0, 1440]} ticks={range ? [range[0], Math.floor((range[0]+range[1])/2), range[1]] : mobile ? MOBILE_TICKS : TOD_TICKS} tickFormatter={v => v === 1440 ? "24:00" : todLabel(v)} tick={TICK} axisLine={false} tickLine={false} />
          <YAxis yAxisId="w" tick={TICK} axisLine={false} tickLine={false} width={mobile ? 36 : 64}
            tickFormatter={(v) => (mobile ? compactW(v) : `${formatNum(v, 0)}\u00a0W`)} />
          {soc && <YAxis yAxisId="soc" orientation="right" domain={[0, 100]} tick={TICK} axisLine={false} tickLine={false} width={mobile ? 32 : 44} tickFormatter={(v) => `${v}${mobile ? "" : "\u00a0"}%`} />}
          <ReferenceLine yAxisId="w" y={0} stroke="rgba(255,255,255,0.18)" />
          <Tooltip content={<DayTooltip />} cursor={{ stroke: "rgba(255,255,255,0.25)" }} wrapperStyle={{ zIndex: 20, outline: "none" }} />
          {series.map((s) => [
            <Line key={s.key} yAxisId="w" type="monotone" dataKey={s.key} stroke={s.color} strokeWidth={mobile ? 1.5 : 1.8} dot={false} isAnimationActive={false} />,
            compare && <Line key={`${s.key}_cmp`} yAxisId="w" type="monotone" dataKey={`${s.key}_cmp`} stroke={s.color} strokeOpacity={0.55} strokeDasharray="4 3" strokeWidth={1.4} dot={false} isAnimationActive={false} />,
          ])}
          {soc && <Line yAxisId="soc" type="monotone" dataKey="SoC" stroke={SOC.color} strokeWidth={1.4} dot={false} isAnimationActive={false} />}
          {soc && compare && <Line yAxisId="soc" type="monotone" dataKey="SoC_cmp" stroke={SOC.color} strokeOpacity={0.5} strokeDasharray="4 3" strokeWidth={1.2} dot={false} isAnimationActive={false} />}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

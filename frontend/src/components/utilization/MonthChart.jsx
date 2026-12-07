import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ACCENT, de } from "./format";

const TICK = { fill: "rgba(255,255,255,0.45)", fontSize: 10, fontFamily: "JetBrains Mono, monospace" };

export const MonthChart = ({ daily, meta }) => {
  if (!daily.length) return null;
  const rows = daily.map((d) => ({ day: d.date.slice(8), ...Object.fromEntries(meta.map((m) => [m.key, d.devices[m.key]?.full_load_h ?? null])) }));
  const label = (key) => meta.find((m) => m.key === key)?.label || key;
  return (
    <div data-testid="util-month-chart">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-mono text-[10px] uppercase tracking-[0.22em] text-white/55">Volllaststunden je Tag</div>
        <div className="flex flex-wrap gap-3">
          {meta.map((m) => (
            <span key={m.key} className="inline-flex items-center gap-1.5 font-mono text-[10px] text-white/55">
              <span className="w-2 h-2 rounded-sm" style={{ background: ACCENT[m.key] }} />{m.label}
            </span>
          ))}
        </div>
      </div>
      <div className="h-48 mt-2">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
            <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
            <XAxis dataKey="day" tick={TICK} tickLine={false} axisLine={{ stroke: "rgba(255,255,255,0.12)" }} />
            <YAxis tick={TICK} tickLine={false} axisLine={false} width={48} tickFormatter={(v) => `${de(v, 1)} h`} />
            <Tooltip cursor={{ fill: "rgba(255,255,255,0.04)" }} allowEscapeViewBox={{ x: false, y: false }} wrapperStyle={{ pointerEvents: "none" }}
              contentStyle={{ background: "#0b1220", border: "1px solid rgba(255,255,255,0.12)", fontSize: 12 }}
              formatter={(v, n) => [`${de(v, 1)} h`, label(n)]} labelFormatter={(l) => `Tag ${l}.`} />
            {meta.map((m) => <Bar key={m.key} dataKey={m.key} fill={ACCENT[m.key]} radius={[2, 2, 0, 0]} maxBarSize={10} />)}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

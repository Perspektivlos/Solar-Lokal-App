import { useCallback, useEffect, useState } from "react";
import { Gauge } from "lucide-react";
import { getDeviceUtilization } from "../../lib/api";
import { dayLabel, monthLabel, shiftDay, shiftMonth } from "./format";
import { UtilizationNav } from "./UtilizationNav";
import { UtilizationCard } from "./UtilizationCard";
import { UtilizationHints } from "./UtilizationHints";
import { MonthChart } from "./MonthChart";
import { HintTimeline } from "./HintTimeline";

export const DeviceUtilization = () => {
  const [mode, setMode] = useState("day");
  const [sel, setSel] = useState({});
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try { setData(await getDeviceUtilization(sel.day, sel.month)); setError(""); }
    catch { setError("Auslastung konnte nicht geladen werden."); }
  }, [sel]);
  useEffect(() => { load(); const t = setInterval(load, 60000); return () => clearInterval(t); }, [load]);

  const day = data?.day.date;
  const month = data?.month.month;
  const today = data?.today;
  const first = data?.first_day;
  const isDay = mode === "day";
  const go = (delta) => {
    if (isDay) { const d = shiftDay(day, delta); setSel({ day: d, month: d.slice(0, 7) }); }
    else setSel({ day, month: shiftMonth(month, delta) });
  };
  const isCurrent = isDay ? day === today : month === today?.slice(0, 7);
  const values = isDay ? data?.day.devices : data?.month.devices;

  return (
    <section className="glass p-4 sm:p-5 space-y-4" style={{ borderLeft: "3px solid #F59E0B", boxShadow: "0 0 24px -16px #F59E0Baa" }} data-testid="device-utilization">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-white font-semibold"><Gauge size={16} className="text-amber-300" /> Auslastung je Gerät</div>
          <div className="font-mono text-[11px] text-white/50 mt-1 max-w-2xl">
            Spitze im Verhältnis zur Nenn- bzw. Modulleistung, Volllaststunden (Ertrag ÷ Nennleistung) und Zeit an der Leistungsgrenze (≥ 97 %).
          </div>
        </div>
        {data && (
          <UtilizationNav mode={mode} onMode={setMode} label={isDay ? dayLabel(day) : monthLabel(month)}
            onPrev={() => go(-1)} onNext={() => go(1)} onToday={() => setSel({})} isCurrent={isCurrent}
            prevDisabled={!!first && (isDay ? day <= first : month <= first.slice(0, 7))}
            nextDisabled={isCurrent} />
        )}
      </div>
      {error && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 border-l-2 border-l-red-400 bg-red-400/[0.04] px-3 py-2 text-sm text-red-200" data-testid="util-error">
          {error}
          <button type="button" onClick={load} className="btn-neo px-3 py-1.5 font-mono text-[10px] uppercase" data-testid="util-retry">Erneut laden</button>
        </div>
      )}
      {!data && !error && <div className="font-mono text-xs text-white/40" data-testid="util-loading">Auslastung wird berechnet…</div>}
      {data && (
        <>
          {!isDay && <div className="font-mono text-[11px] text-white/45" data-testid="util-month-days">{data.month.days_measured} Tage mit Messwerten</div>}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3" data-testid={`util-cards-${mode}`}>
            {data.devices.map((m) => <UtilizationCard key={m.key} meta={m} v={values[m.key] || {}} month={!isDay} />)}
          </div>
          {!isDay && <MonthChart daily={data.month.daily} meta={data.devices} month={month} />}
          <UtilizationHints hints={isDay ? data.day.hints : data.month.hints} testid={`util-hints-${mode}`}
            measured={isDay ? data.day.measured : data.month.days_measured > 0}
            emptyText={isDay ? "Keine Messwerte an diesem Tag." : "Keine Messwerte in diesem Monat."} />
          {!isDay && <HintTimeline hints={data.month.hints} meta={data.devices} onDay={(d) => { setMode("day"); setSel({ day: d, month: d.slice(0, 7) }); }} />}
        </>
      )}
    </section>
  );
};

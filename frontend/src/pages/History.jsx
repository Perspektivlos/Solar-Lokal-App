/* Energie-Analyse: Live-Zeitfenster oder Kalendertag mit Vergleich, Spitzentag, Tagesbilanz und Druckansicht. */
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Info } from "lucide-react";
import { getConfig, getHistory, getLive, getToday } from "../lib/api";
import IntroCard from "../components/IntroCard";
import MultiLine from "../components/verlauf/MultiLine";
import FourChannels from "../components/verlauf/FourChannels";
import DayBalance from "../components/verlauf/DayBalance";
import { Phase2History } from "../components/dcac/Phase2History";
import { RANGES, bucketize, hhmm } from "../components/verlauf/shared";
import DayTitleBar from "../components/verlauf-day/DayTitleBar";
import DayToolbar from "../components/verlauf-day/DayToolbar";
import { HistoryAssist } from "../components/Assist";
import DayReview from "../components/verlauf-day/DayReview";
import { DayMulti, DayFour } from "../components/verlauf-day/DayCurves";
import DayBalanceTable from "../components/verlauf-day/DayBalanceTable";
import GrafanaHint from "../components/verlauf-day/GrafanaHint";
import { useVerlaufDay, useVerlaufDays } from "../components/verlauf-day/useVerlaufDay";
import { fmtDay, mergeDays } from "../components/verlauf-day/dayutils";

const INTRO_SECTIONS = [
  { label: "Zweck & Funktion", body: "Analysiert PV, Haus und Netz auf AC-Seite sowie SmartShunt-Batterie (DC) und Trucki/SUN (AC) getrennt. Datenlücken bleiben sichtbar und werden nicht aufgefüllt." },
  { label: "Ansichten", body: "Multilinie bündelt alle Leistungswerte, vier Kanäle trennt sie in eigene Diagramme. Live-Zeitfenster 1h–24h; die Auswahl bleibt auf diesem Gerät gespeichert." },
  { label: "Kalendertag", body: "Vortag, Folgetag oder Kalender wählen einen Tag 00:00–24:00 Ortszeit. Tage ohne Messwerte sind ausgegraut, der ertragsstärkste Tag des Monats ist mit Stern markiert." },
  { label: "Vergleich", body: "Vortag, Vorwoche oder frei gewählter Tag als gestrichelte Kurve; die Tagesbilanz zeigt Differenzen in kWh und Prozent." },
  { label: "Druck & Langzeit", body: "Druckansicht als helle A4-Seite für Browserdruck/PDF. Woche, Monat und Jahr laufen über Grafana." },
];
const stored = (key, valid, fallback) => { const v = localStorage.getItem(key); return valid(v) ? v : fallback; };
const ISO = /^\d{4}-\d{2}-\d{2}$/;

// Takt wie bisher: Live-Werte & heute alle 5 s, Verlauf & gestern alle 60 s.
function useLiveRange(range, active) {
  const [state, setState] = useState({ data: [], loading: true, live: null, today: null, yesterday: null });
  useEffect(() => {
    if (!active) return undefined;
    let alive = true;
    const set = (patch) => { if (alive) setState((s) => ({ ...s, ...patch })); };
    const fast = () => {
      getLive().then((v) => set({ live: v?.phase2 ? { ...v, summary: v.phase2.summary } : v })).catch(() => {});
      getToday().then((v) => set({ today: v })).catch(() => set({ today: null }));
    };
    const slow = () => {
      getHistory(range).then((v) => set({ data: bucketize(v.points || [], range) })).catch(() => set({ data: [] })).finally(() => set({ loading: false }));
      getToday(1).then((v) => set({ yesterday: v })).catch(() => set({ yesterday: null }));
    };
    set({ loading: true });
    fast();
    slow();
    const timers = [setInterval(fast, 5000), setInterval(slow, 60000)];
    return () => { alive = false; timers.forEach(clearInterval); };
  }, [range, active]);
  return state;
}

function DayStatus({ label, day, loading, error, best, testid }) {
  if (loading && !day) return <div className="font-mono text-[11px] text-white/40" data-testid={testid}>{label}: lade…</div>;
  if (error) return <div className="font-mono text-[11px] text-rose-300" data-testid={testid}>{label}: {error}</div>;
  if (!day) return null;
  if (!day.sample_count) {
    return (
      <div className="flex items-start gap-2 rounded-xl border border-amber-400/25 bg-amber-400/[0.06] px-3 py-2 text-[12px] text-amber-100" data-testid={testid}>
        <Info size={14} className="mt-0.5 shrink-0" /> {label} {fmtDay(day.date)}: keine Messwerte gespeichert (außerhalb der Aufbewahrung, Backend aus oder vor Messbeginn).
      </div>
    );
  }
  return (
    <div className="font-mono text-[11px] text-white/45" data-testid={testid}>
      {label} {fmtDay(day.date)} · {day.sample_count.toLocaleString("de-DE")} Messpunkte · {hhmm(day.first_ts)}–{hhmm(day.last_ts)} Uhr · Tageslänge {day.hours} h
      {day.is_today && " · läuft noch"}{day.demo_rows > 0 && <span className="text-amber-300"> · Demo-Daten</span>}
      {best?.date === day.date && <span className="text-amber-200" data-testid={`${testid}-best`}> · ★ ertragsstärkster Tag im Monat{day.is_today ? " (bisher)" : ""}</span>}
    </div>
  );
}

export default function History() {
  const [params, setParams] = useSearchParams();
  const date = ISO.test(params.get("tag") || "") ? params.get("tag") : null;
  const compareDate = date && ISO.test(params.get("vergleich") || "") ? params.get("vergleich") : null;
  const [view, setView] = useState(() => stored("vp-view", (v) => v === "multi" || v === "four", "multi"));
  const [range, setRange] = useState(() => stored("vp-range", (v) => RANGES.includes(v), "24h"));
  const [grafanaUrl, setGrafanaUrl] = useState("");
  const days = useVerlaufDays();
  const day = useVerlaufDay(date);
  const cmp = useVerlaufDay(compareDate);
  const live = useLiveRange(range, !date);
  const rows = useMemo(() => mergeDays(day.data, cmp.data), [day.data, cmp.data]);

  useEffect(() => { getConfig().then((c) => setGrafanaUrl(c?.grafana_url || "")).catch(() => {}); }, []);
  const update = (patch) => {
    const next = new URLSearchParams(params);
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    if (!next.get("tag")) next.delete("vergleich");
    setParams(next, { replace: true });
  };
  const pickView = (v) => { setView(v); localStorage.setItem("vp-view", v); };
  const pickRange = (r) => { setRange(r); localStorage.setItem("vp-range", r); update({ tag: null }); };
  const mode = !date ? "live" : compareDate ? "compare" : "day";
  const printHref = `/verlauf-druck?tag=${date || ""}${compareDate ? `&vergleich=${compareDate}` : ""}`;
  const compareProps = cmp.data?.sample_count ? cmp.data : null;
  const bestOf = (iso) => days?.best_by_month?.[iso.slice(0, 7)];

  return (
    <div className="space-y-6 page-reveal" data-testid="history-page">
      <IntroCard title="Verlauf" subtitle="Live-Zeitfenster, Kalendertag mit Vergleich, Tagesbilanz und Druckansicht aus den lokalen Messdaten" sections={INTRO_SECTIONS} accent="#22D3EE" testid="intro-history" />
      <DayTitleBar mode={mode} view={view} onView={pickView} range={range} onRange={pickRange} grafanaUrl={grafanaUrl} />
      <DayToolbar days={days} date={date} compare={compareDate} onDate={(iso) => update({ tag: iso, vergleich: iso === compareDate ? null : compareDate })}
        onCompare={(iso) => update({ vergleich: iso === date ? null : iso })} printHref={printHref} />
      {date ? (
        <>
          <div className="space-y-1.5" data-testid="vd-status">
            <DayStatus label="Tag" day={day.data} loading={day.loading} error={day.error} best={bestOf(date)} testid="vd-status-day" />
            {compareDate && <DayStatus label="Vergleich" day={cmp.data} loading={cmp.loading} error={cmp.error} best={bestOf(compareDate)} testid="vd-status-compare" />}
          </div>
          <DayReview day={day.data} key={date} />
          <HistoryAssist day={date} key={"assist-"+date} />
          {view === "multi"
            ? <DayMulti rows={rows} day={date} compare={compareProps && compareDate} loading={day.loading} />
            : <DayFour rows={rows} day={date} compare={compareProps && compareDate} loading={day.loading} />}
          <DayBalanceTable day={day.data} compare={compareProps} />
          <GrafanaHint grafanaUrl={grafanaUrl} />
        </>
      ) : (
        <>
          {view === "multi"
            ? <MultiLine data={live.data} range={range} live={live.live} loading={live.loading} />
            : <FourChannels data={live.data} live={live.live} loading={live.loading} />}
          {view === "multi" && <Phase2History />}
          <DayBalance today={live.today} yesterday={live.yesterday} />
        </>
      )}
    </div>
  );
}

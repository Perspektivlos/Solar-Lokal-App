import { useState } from "react";
import { formatNum } from "../solar-ui";
import DayChart from "./DayChart";
import { mergeDays, SERIES } from "./dayutils";

const clock = new Intl.DateTimeFormat("de-DE", { timeZone: "Europe/Berlin", hour: "2-digit", minute: "2-digit" });
const time = ts => clock.format(new Date(ts));
const minute = ts => {
  const [h, m] = time(ts).split(":").map(Number);
  return h * 60 + m;
};

export default function DayReview({ day }) {
  const [selected, setSelected] = useState(null);
  if (!day?.review || !day.sample_count) return null;
  const { peak, battery, gap, grid_seen, gap_limit_s, offset_change } = day.review;
  const cards = [
    { title: "Bezugsspitze", start: peak?.ts, keys: ["Netz"],
      value: peak ? `${formatNum(peak.watts, 1)} W · ${time(peak.ts)}` : grid_seen ? "Kein Bezug gemessen" : "Netzmessung fehlt" },
    { title: "Akku · Start → Ende", start: battery?.minimum.ts, keys: ["Akku"], soc: true,
      value: battery ? `${formatNum(battery.first.pct, 1)} → ${formatNum(battery.last.pct, 1)} %` : "SmartShunt-Daten fehlen",
      note: battery && `Tiefstand ${formatNum(battery.minimum.pct, 1)} % um ${time(battery.minimum.ts)}` },
    { title: "Längste Datenlücke", start: gap?.start, end: gap?.end, keys: ["Netz", "PV"],
      value: gap ? `${formatNum(gap.seconds / 60, 1)} min` : `Keine über ${gap_limit_s / 60} min`,
      note: gap && `${time(gap.start)} bis ${gap.end === day.end ? "24:00" : time(gap.end)} Uhr` },
  ];
  const active = cards[selected];
  const from = active?.start && minute(active.start);
  const to = active?.end ? (active.end === day.end ? 1440 : minute(active.end)) : from;
  const range = active?.start && [Math.max(0, Math.min(from, to) - 30), Math.min(1440, Math.max(from, to) + 30)];
  return (
    <section className="glass rounded-xl p-4" aria-label="Tagesrückblick">
      <h2 className="font-semibold text-white">Tagesrückblick {day.is_today && "· bisher"}</h2>
      <div className="mt-3 grid gap-2 md:grid-cols-3">
        {cards.map(({ title, start, value, note }, i) => (
          <button type="button" key={title} disabled={!start} aria-expanded={selected === i}
            className={`rounded-lg border p-3 text-left ${selected === i ? "border-cyan-300 bg-cyan-400/10" : "border-white/10 bg-white/[0.03]"}`}
            onClick={() => setSelected(selected === i ? null : i)}>
            <span className="block text-xs text-slate-300">{title}</span>
            <strong className="block py-1 text-lg text-white">{value}</strong>
            {note && <span className="block text-sm text-slate-300">{note}</span>}
            {start && <span className="text-xs text-cyan-200">{selected === i ? "Schließen" : "Zeitraum anzeigen"}</span>}
          </button>
        ))}
      </div>
      {range && <div className="mt-4">
        <p className="mb-3 text-sm text-slate-300">{active.title} · {active.keys.join(" / ")}{active.soc && " / Ladezustand"} · 5-Minuten-Mittel
          {offset_change && " · Zeitumstellung, doppelte Ortszeiten werden zusammengefasst"}</p>
        <DayChart rows={mergeDays(day).filter(row => row.tod >= range[0] && row.tod <= range[1])}
          series={SERIES.filter(s => active.keys.includes(s.key))} soc={active.soc} height={220} range={range} testid="review-window" />
      </div>}
    </section>
  );
}

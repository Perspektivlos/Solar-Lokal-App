/* Tagesbilanz eines Kalendertags (optional gegen Vergleichstag): AC-Bilanz, SmartShunt DC, Trucki/SUN AC getrennt. */
import { formatNum } from "../solar-ui";
import { compareValues, finite, fmtDayShort } from "./dayutils";

const BALANCE_GROUPS = [
  { id: "ac", title: "Erzeugung & Verbrauch", note: "AC-Bilanz · PV, Haus, Netz", avail: "measurement_available", items: [
    { key: "pv_kwh", label: "PV-Ertrag gesamt", unit: "kWh" },
    { key: "pv_hoymiles_kwh", label: "davon Hoymiles (AC)", unit: "kWh", avail: "pv_sources_measurement_available", sub: true },
    { key: "pv_mppt1_kwh", label: "davon MPPT 1 (DC)", unit: "kWh", avail: "pv_sources_measurement_available", sub: true },
    { key: "pv_mppt2_kwh", label: "davon MPPT 2 (DC)", unit: "kWh", avail: "pv_sources_measurement_available", sub: true },
    { key: "consumption_kwh", label: "Hausverbrauch", unit: "kWh" },
    { key: "grid_import_kwh", label: "Netzbezug", unit: "kWh" },
    { key: "grid_export_kwh", label: "Einspeisung", unit: "kWh" },
    { key: "self_consumption_kwh", label: "PV lokal genutzt", unit: "kWh" },
    { key: "autarky_pct", label: "Autarkie", unit: "%", digits: 1 },
    { key: "self_consumption_pct", label: "Eigenverbrauch", unit: "%", digits: 1 },
  ] },
  { id: "dc", title: "Batterie", note: "DC · SmartShunt 290", avail: "battery_dc_measurement_available", items: [
    { key: "battery_dc_charge_kwh", label: "DC-Laden", unit: "kWh" },
    { key: "battery_dc_discharge_kwh", label: "DC-Entladen", unit: "kWh" },
    { key: "battery_full_cycles", label: "Vollzyklen", unit: "Zyklen" },
  ] },
  { id: "inv", title: "Wechselrichter", note: "AC · Trucki/SUN-2000", avail: "inverter_ac_measurement_available", items: [
    { key: "inverter_ac_output_kwh", label: "AC-Ausgang", unit: "kWh" },
    { key: "conversion_diff_kwh", label: "Wandlungsdifferenz DC − AC", unit: "kWh", avail: "battery_dc_measurement_available", hint: "nur Anzeige, nicht verrechnet", noPct: true },
  ] },
  { id: "kpi", title: "Kennzahlen", note: "spezifischer Ertrag je kWp", avail: "measurement_available", items: [
    { key: "specific_yield_kwh_kwp", label: "Spezifischer Ertrag", unit: "kWh/kWp" },
    { key: "measured_duration_s", label: "Messdauer", unit: "h", digits: 1, scale: 1 / 3600 },
  ] },
];

function balanceValue(balance, group, item) {
  if (!balance || !balance[group.avail] || (item.avail && !balance[item.avail])) return null;
  const v = balance[item.key];
  return finite(v) ? Number(v) * (item.scale || 1) : null;
}

const sign = (v, digits) => `${v > 0 ? "+" : v < 0 ? "−" : "±"}${formatNum(Math.abs(v), digits)}`;
const THEME = {
  screen: { wrap: "rounded-2xl border border-white/[0.08] bg-[#0b0f17] p-4 sm:p-6", head: "text-white", muted: "text-white/40", row: "border-white/[0.05]", value: "text-white", cmp: "text-white/55", group: "text-cyan-200/80" },
  print: { wrap: "border border-slate-300 rounded-md p-3", head: "text-slate-900", muted: "text-slate-500", row: "border-slate-200", value: "text-slate-900", cmp: "text-slate-600", group: "text-slate-700" },
};

export default function DayBalanceTable({ day, compare, variant = "screen" }) {
  const t = THEME[variant];
  // Handy: schmalere Zahlenspalten, damit Beschriftungen einzeilig bleiben
  const cols = compare ? "grid-cols-[minmax(0,1fr)_52px_52px_58px] sm:grid-cols-[minmax(0,1fr)_68px_68px_72px]" : "grid-cols-[minmax(0,1fr)_64px] sm:grid-cols-[minmax(0,1fr)_84px]";
  return (
    <div className={t.wrap} data-testid={`vd-balance-${variant}`}>
      <div className={`flex items-baseline justify-between gap-2 pb-2 border-b ${t.row}`}>
        <div className={`font-bold text-[13px] ${t.head}`}>Tagesbilanz</div>
        <div className={`font-mono text-[10px] ${t.muted}`}>Datenlücken werden nicht aufgefüllt</div>
      </div>
      <div className={`grid ${cols} gap-x-1.5 sm:gap-x-2 py-1.5 font-mono text-[9.5px] uppercase tracking-[0.08em] ${t.muted} border-b ${t.row}`}>
        <span>Kennzahl</span><span className="text-right" data-testid="vd-balance-col-a">{fmtDayShort(day?.date)}</span>
        {compare && <><span className="text-right" data-testid="vd-balance-col-b">{fmtDayShort(compare.date)}</span><span className="text-right">Δ</span></>}
      </div>
      {BALANCE_GROUPS.map((g) => (
        <div key={g.id} className="pt-2" data-testid={`vd-balance-group-${g.id}`}>
          <div className={`font-mono text-[10px] uppercase tracking-[0.1em] ${t.group}`}>{g.title} <span className={t.muted}>· {g.note}</span></div>
          {g.items.map((item) => {
            const digits = item.digits ?? 2;
            const a = balanceValue(day?.balance, g, item);
            const b = compare ? balanceValue(compare.balance, g, item) : null;
            const d = compare ? compareValues(a, b) : null;
            return (
              <div key={item.key} className={`grid ${cols} gap-x-1.5 sm:gap-x-2 py-1 border-b ${t.row} text-[11px] sm:text-[12px]`} data-testid={`vd-balance-row-${item.key}`}>
                <span className={`min-w-0 ${item.sub ? `pl-2 sm:pl-3 ${t.muted}` : t.value}`}>{item.label} <span className={`font-mono text-[9.5px] ${t.muted}`}>{item.unit}</span>
                  {item.hint && <span className={`block font-mono text-[9px] ${t.muted}`}>{item.hint}</span>}</span>
                <span className={`text-right font-mono tabular-nums ${t.value}`} data-testid={`vd-balance-a-${item.key}`}>{formatNum(a, digits)}</span>
                {compare && <span className={`text-right font-mono tabular-nums ${t.cmp}`} data-testid={`vd-balance-b-${item.key}`}>{formatNum(b, digits)}</span>}
                {compare && (
                  <span className={`text-right font-mono tabular-nums leading-tight ${t.value}`} data-testid={`vd-balance-d-${item.key}`}>
                    {d ? sign(d.diff, digits) : "–"}{d && item.unit === "%" && <span className={`block text-[9.5px] ${t.muted}`}>%-Pkt.</span>}
                    {d && item.unit !== "%" && !item.noPct && d.pct !== null && <span className={`block text-[9.5px] ${t.muted}`}>{sign(d.pct, 0)} %</span>}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}

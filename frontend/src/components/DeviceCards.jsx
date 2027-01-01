/* Vier große Geräte-KPI-Karten (SCADA-Control-Room-Look) – ersetzen die
 * bisherige 6-Kachel-LCD-Leiste. Werte kommen aus dem Live-/Today-Payload.
 * Karten: Solar PV · SmartShunt Batterie DC · Hausverbrauch · Stromnetz. */
import { measuredPower } from "../lib/measuredPower";
import { Sun, BatteryCharging, Home, Cable } from "lucide-react";
import { COLOR, formatNum } from "./solar-ui";
import { HOYMILES_NOMINAL_W, VICTRON_PEAK_W, mpptPeakW, utilizationPercent } from "../lib/mppt";

const HOUSE_ACCENT = "#38bdf8";

const DEFAULT_LABELS = {
  solar: "Hoymiles + 2× MPPT",
  battery: "SmartShunt IP65 300A · DC",
  house: "AC-Lastbilanz",
  grid: "Shelly Pro 3EM (L1/L2/L3)",
};

function Badge({ label, color }) {
  return (
    <span
      className="font-mono text-[9px] uppercase tracking-[0.16em] font-semibold px-2 py-0.5 rounded-full border shrink-0"
      style={{ color, borderColor: `${color}66`, background: `${color}1a` }}
    >
      {label}
    </span>
  );
}

function SubRow({ label, value, sub, color, testid }) {
  return (
    <div className="flex items-center justify-between gap-2 py-1.5 border-t border-white/[0.06]" data-testid={testid}>
      <span className="font-mono text-[11px] text-white/55 truncate">{label}</span>
      <span className="font-mono text-[12px] whitespace-nowrap" style={{ color: color || "rgba(255,255,255,0.9)" }}>
        {value}
        {sub && <span className="text-white/35 text-[10px] ml-1">{sub}</span>}
      </span>
    </div>
  );
}

const known = (value) => value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
const signedPower = (value) => {
  if (!known(value)) return "–";
  const n = Number(value);
  return `${n > 0 ? "+" : n < 0 ? "−" : ""}${formatNum(Math.abs(n), 0)}`;
};

function DeviceMetricRow({ label, power, percent, peak, color, direction, signed = false, testid }) {
  const powerText = signed ? signedPower(power) : (known(power) ? formatNum(power, 0) : "–");
  const percentText = known(percent) ? formatNum(percent, 0) : "–";
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 py-1.5 border-t border-white/[0.06]" data-testid={testid}>
      <div className="min-w-0">
        <div className="font-mono text-[11px] text-white/60 truncate">{label}</div>
        <div className="font-mono text-[9px] text-white/35 mt-0.5" data-testid={`${testid}-peak`}>
          Nenn/Peak {known(peak) ? `${formatNum(peak, 0)} W` : "–"}{direction ? ` · ${direction}` : ""}
        </div>
      </div>
      <div className="flex items-baseline gap-2 font-mono whitespace-nowrap">
        <span className="text-[14px] font-semibold" style={{ color }} data-testid={`${testid}-power`}>{powerText}<span className="text-[10px] text-white/35 ml-1">W</span></span>
        <span className="text-[14px] font-semibold text-white/90" data-testid={`${testid}-percent`}>{percentText}{known(percent) && <span className="text-[10px] text-white/35 ml-1">%</span>}</span>
      </div>
    </div>
  );
}

function DeviceCard({ accent, icon: Icon, title, desc, badge, bigValue, bigUnit, bigPercent, percentLabel, peakW, peakLabel = "Nenn/Peak", bigNote, rows, testid }) {
  const hasComparison = bigPercent !== undefined || peakW !== undefined;
  return (
    <div
      className="relative rounded-xl overflow-hidden h-full flex flex-col card-lift"
      data-testid={testid}
      style={{
        background: "linear-gradient(150deg, #0d1626 0%, #070c18 100%)",
        border: `1px solid ${accent}3a`,
        boxShadow: `inset 0 1px 0 rgba(226,232,240,0.05), 0 18px 44px -26px #000, 0 0 26px -14px ${accent}`,
      }}
    >
      <span className="absolute top-0 left-0 right-0 h-[3px] pointer-events-none"
        style={{ background: `linear-gradient(90deg, ${accent}, transparent 85%)`, boxShadow: `0 0 12px ${accent}` }} />
      <div className="flex items-start justify-between gap-2 px-4 pt-3.5 pb-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="grid place-items-center rounded-md shrink-0" style={{ width: 30, height: 30, background: `${accent}1f`, border: `1px solid ${accent}55` }}>
            <Icon size={16} color={accent} />
          </span>
          <div className="min-w-0">
            <div className="font-sans text-[12px] font-bold uppercase tracking-[0.16em] text-white/85 truncate">{title}</div>
            <div className="font-mono text-[9.5px] uppercase tracking-[0.1em] text-white/40 truncate">{desc}</div>
          </div>
        </div>
        {badge && <Badge label={badge.label} color={badge.color} />}
      </div>
      <div className="px-4 pb-1">
        <div className={`grid ${hasComparison ? "grid-cols-2" : "grid-cols-1"} gap-3`}>
          <div className="min-w-0">
            <div className="font-mono text-[9px] uppercase tracking-[0.14em] text-white/40">Leistung</div>
            <div className="flex items-baseline gap-1.5">
              <span className="font-dseg text-[2.1rem] leading-none" style={{ color: accent, textShadow: `0 0 12px ${accent}88` }} data-testid={`${testid}-value`}>{bigValue}</span>
              <span className="font-mono text-xs text-white/40" data-testid={`${testid}-unit`}>{bigUnit}</span>
            </div>
          </div>
          {hasComparison && (
            <div className="min-w-0 border-l border-white/[0.07] pl-3">
              <div className="font-mono text-[9px] uppercase tracking-[0.14em] text-white/40" data-testid={`${testid}-percent-label`}>{percentLabel || "Auslastung"}</div>
              <div className="flex items-baseline gap-1.5">
                <span className="font-dseg text-[2.1rem] leading-none text-white" data-testid={`${testid}-percent`}>{known(bigPercent) ? formatNum(bigPercent, 0) : "–"}</span>
                {known(bigPercent) && <span className="font-mono text-xs text-white/40">%</span>}
              </div>
            </div>
          )}
        </div>
        <div className="font-mono text-[10px] text-white/45 mt-1.5 flex flex-wrap justify-between gap-x-3 gap-y-1">
          {known(peakW) && <span data-testid={`${testid}-peak`}>{peakLabel} {formatNum(peakW, 0)} W</span>}
          <span data-testid={`${testid}-note`}>{bigNote}</span>
        </div>
      </div>
      <div className="px-4 pb-3 mt-1.5">
        {rows.map((r, i) => (
          r.metric ? <DeviceMetricRow key={i} {...r} /> : <SubRow key={i} {...r} />
        ))}
      </div>
    </div>
  );
}

export default function DeviceCards({ live, today, display }) {
  const { shelly, ahoy, trucki, victron, smartshunt, summary } = live;
  const labels = { ...DEFAULT_LABELS, ...(display?.labels || {}) };
  const mppts = victron?.mppts || [];
  const phases = shelly?.phases || [];
  const grid = measuredPower(shelly);
  const battery = summary?.battery_power;
  const importing = grid >= 0;
  const hoymilesPeak = known(ahoy?.max_power_w) && Number(ahoy.max_power_w) > 0 ? Number(ahoy.max_power_w) : HOYMILES_NOMINAL_W;
  const solarPeak = hoymilesPeak + VICTRON_PEAK_W;
  const batterySoc = known(smartshunt?.soc_pct) ? Math.max(0, Math.min(100, Number(smartshunt.soc_pct))) : null;

  const pvActive = (summary?.pv_power ?? 0) > 5;
  const battState = !known(battery) ? "Nicht verfügbar" : battery > 20 ? "Laden" : battery < -20 ? "Entladung" : "Leerlauf";

  const cards = [
    {
      testid: "device-card-solar", accent: COLOR.pv, icon: Sun, title: "Solar PV", desc: labels.solar,
      badge: { label: pvActive ? "Aktiv" : "Inaktiv", color: pvActive ? COLOR.pv : "#64748b" },
      bigValue: formatNum(summary?.pv_power, 0), bigUnit: "W", bigPercent: utilizationPercent(summary?.pv_power, solarPeak), peakW: solarPeak, bigNote: `Tagesertrag ${formatNum(today?.pv_kwh, 2)} kWh`,
      rows: [
        { metric: true, testid: "device-metric-hoymiles", label: "Hoymiles HM-1500", power: measuredPower(ahoy), percent: utilizationPercent(measuredPower(ahoy), hoymilesPeak), peak: hoymilesPeak, color: COLOR.pv },
        { metric: true, testid: "device-metric-mppt-1", label: `${mppts[0]?.name || "Victron MPPT #1"} (DC)`, power: mppts[0]?.pv_power, percent: utilizationPercent(mppts[0]?.pv_power, mpptPeakW(0)), peak: mpptPeakW(0), color: COLOR.victron },
        { metric: true, testid: "device-metric-mppt-2", label: `${mppts[1]?.name || "Victron MPPT #2"} (DC)`, power: mppts[1]?.pv_power, percent: utilizationPercent(mppts[1]?.pv_power, mpptPeakW(1)), peak: mpptPeakW(1), color: COLOR.victron },
      ],
    },
    {
      testid: "device-card-battery", accent: COLOR.battery, icon: BatteryCharging, title: "SmartShunt · Batterie DC", desc: labels.battery,
      badge: { label: known(batterySoc) ? `${formatNum(batterySoc, 0)} % SoC` : "Nicht verfügbar", color: COLOR.battery },
      bigValue: signedPower(battery), bigUnit: "W", bigPercent: batterySoc, percentLabel: "SoC", bigNote: `${battState} · ${smartshunt?.status || "unavailable"}`,
      rows: [
        { label: "SmartShunt Spannung / Strom", value: `${formatNum(smartshunt?.voltage_v, 2)} V / ${formatNum(smartshunt?.current_a, 2)} A`, color: COLOR.battery },
        { label: "Trucki/SUN AC-Ausgang", value: `${formatNum(summary?.inverter_ac_power_w, 0)} W`, sub: `Lim ${formatNum(trucki?.max_power_w, 0)} W`, color: "#8B5CF6" },
        { label: "SmartShunt-Zyklen", value: `${formatNum(smartshunt?.device_history?.charge_cycles, 0)}`, sub: "nativ" },
      ],
    },
    {
      testid: "device-card-house", accent: HOUSE_ACCENT, icon: Home, title: "Hausverbrauch", desc: labels.house,
      badge: { label: "Live", color: HOUSE_ACCENT },
      bigValue: formatNum(summary?.house_power, 0), bigUnit: "W", bigNote: `Tagesbedarf ${formatNum(today?.consumption_kwh, 2)} kWh`,
      rows: [
        { label: "Hoymiles (direkt)", value: `${formatNum(measuredPower(ahoy), 0)} W`, color: COLOR.pv },
        { label: "Sun-2000 AC-Ausgang", value: `${formatNum(summary?.inverter_ac_power_w, 0)} W`, color: "#8B5CF6" },
        { label: "Netz (Shelly 3EM)", value: `${signedPower(grid)} W`, sub: grid == null ? "–" : importing ? "Bezug" : "Einsp.", color: importing ? COLOR.grid_imp : COLOR.grid_exp },
      ],
    },
    {
      testid: "device-card-grid", accent: importing ? COLOR.grid_imp : COLOR.grid_exp, icon: Cable, title: "Stromnetz", desc: labels.grid,
      badge: { label: grid == null ? "Keine Daten" : importing ? "Bezug" : "Einspeisung", color: importing ? COLOR.grid_imp : COLOR.grid_exp },
      bigValue: signedPower(grid), bigUnit: "W", bigPercent: null, percentLabel: "Bezugsanteil", peakW: null, bigNote: `Bezug ${formatNum(today?.grid_import_kwh, 2)} · Export ${formatNum(today?.grid_export_kwh, 2)} kWh`,
      rows: phases.map((p) => ({
        metric: true,
        testid: `device-metric-grid-${p.phase}`,
        label: `${p.phase} (${formatNum(p.voltage, 1)} V)`,
        power: p.power,
        percent: null,
        peak: null,
        signed: true,
        direction: p.power >= 0 ? "Bezug" : "Einspeisung",
        color: p.power >= 0 ? COLOR.grid_imp : COLOR.grid_exp,
      })),
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4" data-testid="device-cards">
      {cards.map((c) => <DeviceCard key={c.testid} {...c} />)}
    </div>
  );
}

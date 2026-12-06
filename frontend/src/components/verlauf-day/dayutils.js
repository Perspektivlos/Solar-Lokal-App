/* Hilfen der Tageswahl: Kalenderdaten (JJJJ-MM-TT, Europe/Berlin), Uhrzeit-Slots und Vergleich. */
export const addDays = (iso, n) => {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
};

const asDate = (iso) => new Date(`${iso}T12:00:00Z`);
export const fmtDay = (iso) => (iso ? asDate(iso).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC" }) : "–");
export const fmtDayShort = (iso) => (iso ? asDate(iso).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit", timeZone: "UTC" }) : "–");
export const fmtDayLong = (iso) => (iso ? asDate(iso).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }) : "–");

export const todLabel = (min) => `${String(Math.floor(min / 60) % 24).padStart(2, "0")}:${String(Math.round(min % 60)).padStart(2, "0")}`;
export const TOD_TICKS = [0, 180, 360, 540, 720, 900, 1080, 1260, 1440];

export const finite = (v) => v !== null && v !== undefined && v !== "" && Number.isFinite(Number(v));

export function compareValues(a, b) {
  if (!finite(a) || !finite(b)) return null;
  const diff = Number(a) - Number(b);
  return { diff, pct: Number(b) !== 0 ? (diff / Math.abs(Number(b))) * 100 : null };
}

// Kurvenfelder je Slot; Vergleichstag erhält das Suffix _cmp.
export const SERIES = [
  { key: "PV", field: "pv", label: "PV", color: "#F59E0B", tag: "AC+DC" },
  { key: "Haus", field: "house", label: "Haus", color: "#F43F5E", tag: "AC" },
  { key: "Akku", field: "battery", label: "Akku DC", color: "#22D3EE", tag: "DC · SmartShunt" },
  { key: "SUN", field: "sun_ac", label: "SUN AC", color: "#A78BFA", tag: "AC · Trucki/SUN" },
  { key: "Netz", field: "grid", label: "Netz", color: "#818CF8", tag: "AC · Shelly" },
];
export const SOC = { key: "SoC", field: "soc", label: "SoC", color: "#A3E635" };

export function mergeDays(day, compare) {
  const rows = new Map();
  const put = (buckets, suffix) => (buckets || []).forEach((b) => {
    const row = rows.get(b.tod) || { tod: b.tod };
    [...SERIES, SOC].forEach((s) => { row[`${s.key}${suffix}`] = b[s.field]; });
    rows.set(b.tod, row);
  });
  put(day?.buckets, "");
  put(compare?.buckets, "_cmp");
  const sorted = [...rows.values()].sort((a, b) => a.tod - b.tod);
  // Lücken > 10 min nicht überbrücken
  const out = [];
  sorted.forEach((row, i) => {
    if (i > 0 && row.tod - sorted[i - 1].tod > 10) out.push({ tod: sorted[i - 1].tod + 5 });
    out.push(row);
  });
  return out;
}

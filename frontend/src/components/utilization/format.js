export const ACCENT = { hoymiles: "#FACC15", mppt1: "#34D399", mppt2: "#2DD4BF", sun: "#06B6D4" };

export const de = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(Number(v))
  ? "–"
  : Number(v).toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d }));

export const duration = (min) => {
  if (min === null || min === undefined) return "–";
  const m = Math.round(min);
  return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min` : `${m} min`;
};

const pad = (n) => String(n).padStart(2, "0");

export const shiftDay = (iso, delta) => {
  const [y, m, d] = iso.split("-").map(Number);
  const t = new Date(y, m - 1, d + delta);
  return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`;
};

export const shiftMonth = (ym, delta) => {
  const [y, m] = ym.split("-").map(Number);
  const t = new Date(y, m - 1 + delta, 1);
  return `${t.getFullYear()}-${pad(t.getMonth() + 1)}`;
};

export const dayLabel = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" });
export const monthLabel = (ym) => new Date(`${ym}-15T12:00:00`).toLocaleDateString("de-DE", { month: "long", year: "numeric" });

import { useEffect, useState } from "react";

const fmtAge = (s) => {
  if (s < 60) return `${Math.round(s)} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`;
  return `${Math.floor(s / 86400)} T`;
};

// Alter des letzten MQTT-Werts; tickt sekündlich ab dem Abrufzeitpunkt weiter.
export const AgeChip = ({ age, staleAfter, fetchedAt, testid }) => {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  if (age === null || age === undefined) return null;
  const current = age + Math.max(0, (now - (fetchedAt || now)) / 1000);
  const stale = current > staleAfter;
  return (
    <span data-testid={testid} data-stale={stale ? "true" : "false"}
      title={stale ? `Seit über ${Math.round(staleAfter / 60)} min keine neuen MQTT-Werte – Gerät wird per HTTP geprüft, sonst als offline gemeldet` : "Letzter MQTT-Wert ist aktuell"}
      className={`px-1.5 py-0.5 rounded font-mono text-[10px] whitespace-nowrap ${stale ? "text-amber-300 bg-amber-400/10" : "text-emerald-300 bg-emerald-400/10"}`}>
      {stale ? "veraltet" : "aktuell"} · vor {fmtAge(current)}
    </span>
  );
};

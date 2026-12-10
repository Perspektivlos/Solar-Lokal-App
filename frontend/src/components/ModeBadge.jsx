/* Modus-Badge (Demo/Live) im Header, links neben dem System-Statuslicht. */
import { useEffect, useState } from "react";
import { DEMO_MODE_SAVED, getConfig } from "../lib/api";

export default function ModeBadge() {
  const [demo, setDemo] = useState(null);

  useEffect(() => {
    let alive = true;
    let modeSaved = false;
    const onModeSaved = ({ detail }) => {
      modeSaved = true;
      setDemo(detail);
    };
    window.addEventListener(DEMO_MODE_SAVED, onModeSaved);
    getConfig().then((c) => { if (alive && !modeSaved) setDemo(!!c?.demo_mode); }).catch(() => {});
    return () => {
      alive = false;
      window.removeEventListener(DEMO_MODE_SAVED, onModeSaved);
    };
  }, []);

  if (demo === null) return null;
  const color = demo ? "#FACC15" : "#34D399";
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 font-mono text-[10px] font-semibold uppercase tracking-[0.16em]"
      data-testid="header-mode"
      data-mode={demo ? "demo" : "live"}
      title={demo ? "Demo-Modus · Werte werden simuliert" : "Live-Modus · echte Messwerte"}
      style={{ color, borderColor: `${color}55`, background: `${color}1a` }}
    >
      <span className="w-1.5 h-1.5 rounded-full dot-pulse" style={{ background: color }} />
      {demo ? "Demo" : "Live"}
    </span>
  );
}

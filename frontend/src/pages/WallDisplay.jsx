import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Moon, Sun } from "lucide-react";
import { getConfig, getLive } from "../lib/api";
import { favItem } from "../components/FavoritesStrip";

const defaults = ["ahoy", "victron", "trucki", "shelly"];

export default function WallDisplay() {
  const [night, setNight] = useState(() => localStorage.getItem("solar-wall-night") === "1");
  const [favorites, setFavorites] = useState(defaults);
  const [live, setLive] = useState(null);
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    let active = true;
    let timer;
    let nextConfig = 0;
    async function poll() {
      if (Date.now() >= nextConfig) {
        nextConfig = Date.now() + 60000;
        getConfig().then(cfg => {
          if (active) setFavorites(cfg?.favorites?.length ? cfg.favorites : defaults);
        }).catch(() => { nextConfig = 0; });
      }
      const timeout = setTimeout(() => { if (active) setOffline(true); }, 8000);
      try {
        const data = await getLive();
        if (!data?.summary) throw new Error("Missing telemetry");
        if (active) {
          setLive({ ...data, summary: data.phase2?.summary || data.summary });
          setOffline(false);
        }
      } catch {
        if (active) setOffline(true);
      } finally {
        clearTimeout(timeout);
        if (active) timer = setTimeout(poll, 3000);
      }
    }
    poll();
    return () => { active = false; clearTimeout(timer); };
  }, []);

  const stamp = live?.timestamp && new Date(live.timestamp).toLocaleTimeString("de-DE", { timeZone: "Europe/Berlin" });
  return (
    <main className={`min-h-screen p-4 sm:p-8 ${night ? "bg-black text-amber-200/80" : "bg-slate-950 text-white"}`}>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/" className="py-2 text-sm">← Dashboard</Link>
        <h1 className="text-xl font-semibold">Wanddisplay</h1>
        <button type="button" className="flex items-center gap-2 rounded-xl border border-current px-4 py-3"
          aria-pressed={night} onClick={() => {
            localStorage.setItem("solar-wall-night", night ? "0" : "1");
            setNight(!night);
          }}>
          {night ? <Sun size={18} /> : <Moon size={18} />} Nachtansicht
        </button>
      </header>
      {offline ? (
        <div role="alert" className="mt-8 rounded-xl border-2 border-red-400 bg-red-950 p-6 text-3xl font-semibold text-red-100">
          Verbindung unterbrochen{stamp && <p className="mt-2 text-lg">Letzter Abruf um {stamp} Uhr</p>}
        </div>
      ) : !live ? <p role="status">Verbindung wird hergestellt …</p> : (
        <>
          <p className="my-5 font-mono">{live.demo_mode ? "DEMO · Simulierte Werte" : "Live"} · {stamp} Uhr · Nur Anzeige</p>
          {live.alarms?.length > 0 && <p role="alert" className="mb-5 text-xl text-amber-400">{live.alarms.length} {live.alarms.length === 1 ? "aktive Meldung" : "aktive Meldungen"} · {live.alarms[0].message}</p>}
          <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-3">
            {favorites.map(key => {
              const item = favItem(key, live);
              const device = key.startsWith("phase:") ? live.shelly : key.startsWith("mppt:") ? live.victron :
                key === "trucki" ? live.smartshunt : live[key];
              const missing = !item || device?.online === false || device?.status === "stale" ||
                device?.status === "unavailable" || device?.stale || item.value === "–";
              return (
                <article key={key} className="min-w-0 rounded-2xl border border-current/20 bg-white/[0.03] p-5 sm:p-8">
                  <h2 className="text-xl font-medium">{item?.label || key}</h2>
                  <p className="my-6 break-words font-mono text-[clamp(2rem,6vw,7rem)] leading-none"
                    style={{ color: night ? undefined : item?.color }}>
                    {missing ? "–" : item.value} <span className="text-[0.5em]">{item?.unit}</span>
                  </p>
                  <p className="text-lg">{missing ? (device?.online === false ? "Gerät offline" : "Kein aktueller Messwert") : item.sub}</p>
                </article>
              );
            })}
          </div>
        </>
      )}
    </main>
  );
}

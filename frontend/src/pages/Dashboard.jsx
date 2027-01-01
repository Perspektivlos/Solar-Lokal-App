import { useEffect, useRef, useState } from "react";
import { getLive, getToday, getHistory, getConfig, putConfig } from "../lib/api";
import { measuredPower } from "../lib/measuredPower";
import { Link } from "react-router-dom";
import EnergyFlow from "../components/EnergyFlow";
import IntroCard from "../components/IntroCard";
import PhaseBalance from "../components/PhaseBalance";
import MpptCompare from "../components/MpptCompare";
import DeviceCards from "../components/DeviceCards";
import FlowSummary from "../components/FlowSummary";
import { FavoritesStrip } from "../components/FavoritesStrip";
import GridHouseCard from "../components/GridHouseCard";
import TruckiCard from "../components/TruckiCard";
import VictronCard from "../components/VictronCard";
import { COLOR, formatNum, relativeTime, GlassCard, SourceBadge, Badge, Delta, MetricBig, Stat, SectionHeader } from "../components/solar-ui";
import { Cable, AlertTriangle, Activity, Sun, BatteryCharging, Star } from "lucide-react";
import { HOYMILES_NOMINAL_W, utilizationPercent } from "../lib/mppt";

const INTRO_SECTIONS = [
  {
    label: "Zweck & Funktion",
    body: "Zentraler Live-Überblick mit SmartShunt als DC-Batteriequelle und Trucki/SUN als getrennter AC-Regelquelle. Zeigt Energiefluss, 3-Phasen-Verteilung, Akku-SoC und Tageswerte.",
  },
  {
    label: "Datenquellen",
    body: "Im Demo-Modus werden Mock-Werte erzeugt. Live: MQTT-Stream wird bevorzugt; falls keine Nachrichten in 90s, fällt das Backend auf direkten HTTP-Aufruf (Shelly /rpc, Ahoy /api, Trucki /status) zurück.",
  },
  {
    label: "Aktualisierung",
    body: "Frontend pollt /api/live + /api/today alle 3 Sekunden. Die Sparkline-Trendlinien (Batterie, Netz, Haus) zeigen ein gleitendes 15-Minuten-Fenster (beim Laden aus der History vorbefüllt). Tageswerte aus Trapez-Integration seit Mitternacht (Europe/Berlin).",
  },
  {
    label: "Layout-Gruppen",
    body: "Oben: Favoriten-Leiste, Gerätekarten, Energiefluss und Tageszusammenfassung. Danach thematische Sektionen: Batterie · Victron · PV & Netz · Shelly.",
  },
  {
    label: "Bekannte Einschränkungen",
    body: "SmartShunt-DC und Trucki/SUN-AC werden nicht verlustfrei vermischt. House-Power bleibt eine AC-Bilanz und kann bei Mess-Latenz kurzzeitig abweichen.",
  },
  {
    label: "Mögliche Fehler",
    body: "‚Fehler beim Laden' → Backend nicht erreichbar (Service-Status prüfen). Permanenter ‚FALLBACK'-Badge → MQTT enabled aber kein Stream + Gerät via HTTP nicht erreichbar.",
  },
];

// Hinweis: Rubrik-Details werden dynamisch aus den Live-Werten gebaut (siehe Dashboard-Component).

function batteryStateKind(socDanger, power) {
  if (socDanger) return "KRITISCH";
  if (power > 20) return "LADEN";
  if (power < -20) return "ENTLADEN";
  return "NORMAL";
}

export default function Dashboard() {
  const [live, setLive] = useState(null);
  const [today, setToday] = useState(null);
  const [trail, setTrail] = useState({ grid: [], house: [], battery: [] });
  const trailRef = useRef([]);
  const [err, setErr] = useState(null);
  const [prevLive, setPrevLive] = useState(null);
  const liveRef = useRef(null);
  const [now, setNow] = useState(() => Date.now());
  const [devices, setDevices] = useState({});
  const [favorites, setFavorites] = useState([]);
  const [display, setDisplay] = useState(null);
  const toggleFavorite = (key) => {
    setFavorites((prev) => {
      const next = prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key];
      putConfig({ favorites: next }).catch(() => {});
      return next;
    });
  };
  const reorderFavorites = (next) => {
    setFavorites(next);
    putConfig({ favorites: next }).catch(() => {});
  };
  // Direktlink zur Geräte-Weboberfläche (LAN-IP), sofern konfiguriert.
  const devUrl = (name) => {
    const ip = devices?.[name]?.ip;
    return ip ? `http://${ip}` : undefined;
  };
  // Gleitendes 15-Minuten-Fenster für die Sparklines (im Komponenten-Scope,
  // damit der Wert in den Effect-Closures immer definiert ist).
  const TRAIL_WINDOW_MS = 15 * 60 * 1000;
  // Zeitreihen in Wertelisten je Kanal umwandeln (Komponenten-Scope).
  const buildTrail = (samples) => ({
    grid: samples.map((s) => s.grid),
    house: samples.map((s) => s.house),
    battery: samples.map((s) => s.battery),
  });

  useEffect(() => {
    const id = setInterval(() => setNow((n) => n + 1000), 1000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    let alive = true;
    getConfig()
      .then((c) => { if (alive) { setDevices(c?.devices || {}); setFavorites(c?.favorites || []); setDisplay(c?.display || null); } })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    let alive = true;
    let seeded = false;
    const tick = async () => {
      try {
        if (!seeded) {
          seeded = true;
          const h = await getHistory("1h");
          if (alive && h?.points) {
            const cutoff = Date.now() - TRAIL_WINDOW_MS;
            const samples = h.points
              .map((p) => ({ t: new Date(p.ts).getTime(), grid: p.grid_power, house: p.house_power, battery: p.battery_power }))
              .filter((s) => s.t >= cutoff);
            trailRef.current = samples;
            setTrail(buildTrail(samples));
          }
        }
        const [rawLive, t] = await Promise.all([getLive(), getToday()]);
        if (!alive) return;
        const l = rawLive?.phase2 ? { ...rawLive, summary: rawLive.phase2.summary } : rawLive;
        setPrevLive(liveRef.current);
        liveRef.current = l;
        setLive(l);
        setToday(t);
        const cutoff = Date.now() - TRAIL_WINDOW_MS;
        const samples = [
          ...trailRef.current,
          { t: Date.now(), grid: l.summary.grid_power, house: l.summary.house_power, battery: l.summary.battery_power },
        ].filter((s) => s.t >= cutoff);
        trailRef.current = samples;
        setTrail(buildTrail(samples));
        setErr(null);
      } catch (e) {
        if (alive) setErr(e.message);
      }
    };
    tick();
    const id = setInterval(tick, 3000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  if (err) {
    return (
      <div className="space-y-6">
        <IntroCard title="Dashboard" subtitle="Live-Überblick aller Anlagen in einem Blick" sections={INTRO_SECTIONS} accent="#FACC15" testid="intro-dashboard" />
        <div className="glass-strong p-6" style={{ borderLeft: "3px solid #F87171" }} data-testid="dashboard-error">
          <div className="flex items-center gap-2 text-red-300">
            <AlertTriangle size={18} />
            <span className="font-mono text-sm">Fehler beim Laden: {err}</span>
          </div>
        </div>
      </div>
    );
  }
  if (!live) {
    return (
      <div className="space-y-6">
        <IntroCard title="Dashboard" subtitle="Live-Überblick aller Anlagen in einem Blick" sections={INTRO_SECTIONS} accent="#FACC15" testid="intro-dashboard" />
        <div className="font-mono text-sm text-white/55 flex items-center gap-2" data-testid="dashboard-loading">
          <Activity size={14} className="animate-pulse" />
          Lade Live-Daten…
        </div>
      </div>
    );
  }

  const { shelly, ahoy, trucki, victron, smartshunt, summary, demo_mode, timestamp, sun } = live;
  const alarms = Array.isArray(live.alarms) ? live.alarms : [];
  const alarmsFor = (device) => alarms.filter((a) => a.device === device);
  const prev = prevLive;
  const socDanger = smartshunt?.soc_pct !== undefined && smartshunt.soc_pct < 15;
  const batteryKind = batteryStateKind(socDanger, summary.battery_power);

  // Rubrik-Details dynamisch aus Live-Werten (gleiche IntroCard-Struktur je Rubrik).
  const srcLabel = (d) => (d?._via_mqtt ? "MQTT-Live" : d?.online === false ? "Offline" : d?._fallback ? "HTTP-Fallback" : d?.online === true ? "HTTP-Live" : demo_mode ? "Demo/Mock" : "unbekannt");
  const mppts = victron?.mppts || [];
  const vPv = mppts.reduce((a, m) => a + (m.pv_power || 0), 0);
  const vYield = mppts.reduce((a, m) => a + (m.yield_today || 0), 0);
  const vLeader = mppts.reduce((a, m) => ((m.yield_today || 0) > (a?.yield_today || 0) ? m : a), mppts[0]);
  const phases = shelly?.phases || [];
  const maxPh = phases.reduce((a, p) => (Math.abs(p.power || 0) > Math.abs(a?.power || 0) ? p : a), phases[0]);
  const hoymilesPeak = Number(ahoy?.max_power_w) > 0 ? Number(ahoy.max_power_w) : HOYMILES_NOMINAL_W;
  const gridW = measuredPower(shelly);
  const hoymilesUtil = utilizationPercent(measuredPower(ahoy), hoymilesPeak);

  const batteryDetails = [
    { label: "Zweck & Funktion", body: `SmartShunt misst den LiFePO4-Speicher DC-seitig. Aktuell ${batteryKind === "LADEN" ? "lädt" : batteryKind === "ENTLADEN" ? "entlädt" : "im Leerlauf"} er mit ${formatNum(summary.battery_power == null ? null : Math.abs(summary.battery_power), 0)} W bei ${formatNum(smartshunt?.soc_pct, 0)} % SoC.` },
    { label: "Datenquellen", body: `Batterie: SmartShunt Instanz 290 (${smartshunt?.status || "unavailable"}). AC-Ausgang und Regelung: Trucki/SUN.${demo_mode ? " Demo-Modus: simulierte Werte." : ""}` },
    { label: "Aktualisierung", body: `Live alle 3 s. Spannung ${formatNum(smartshunt?.voltage_v, 2)} V und SoC stammen direkt aus dem SmartShunt.` },
    { label: "Layout-Gruppen", body: `SmartShunt DC: Laden ${formatNum(summary.battery_charge_w, 0)} W / Entladen ${formatNum(summary.battery_discharge_w, 0)} W. Trucki/SUN AC: Ausgang ${formatNum(summary.inverter_ac_power_w, 0)} W.` },
    { label: "Bekannte Einschränkungen", body: `DC-Batterieleistung und AC-Wechselrichterausgang enthalten reale Wandlungsverluste und werden getrennt ausgewiesen.${socDanger ? " ⚠ SoC unter 15 % — kritisch." : ""}` },
    { label: "Mögliche Fehler", body: `AC-Output ${trucki?.ac_output ? "EIN" : "AUS"}, ZEPC ${trucki?.zepc ? "EIN" : "AUS"}. Bei ‚FALLBACK'/‚OFFLINE'-Badge Trucki-IP & MQTT prüfen.` },
  ];
  const victronDetails = [
    { label: "Zweck & Funktion", body: `${mppts.length}× SmartSolar MPPT (VenusOS Large) laden den Speicher DC-seitig. Aktuell ${formatNum(vPv, 0)} W PV-Leistung, Yield heute gesamt ${formatNum(vYield, 2)} kWh.` },
    { label: "Datenquellen", body: `Quelle aktuell: ${srcLabel(victron)}. Victron-MQTT (VenusOS) mit periodischem Keepalive.${demo_mode ? " Demo-Modus: simulierte Werte." : ""}` },
    { label: "Aktualisierung", body: "Live alle 3 s; Ladezustände (Bulk/Absorption/Float) direkt aus VenusOS." },
    { label: "Layout-Gruppen", body: `Victron-Übersicht (P/U/VBatt/Yield je Regler) · MPPT-Vergleich${vLeader?.name ? ` — aktuell führt ${vLeader.name}` : ""}.` },
    { label: "Bekannte Einschränkungen", body: "Erträge je Regler hängen von Ausrichtung/Verschattung ab. Leistungssprünge bei Wolken sind normal; der kumulierte Tagesertrag darf dabei nicht sinken." },
    { label: "Mögliche Fehler", body: "Kein Update → VenusOS-MQTT prüfen. ‚FALLBACK'-Badge → HTTP-Erreichbarkeit des GX-Geräts prüfen." },
  ];
  const pvGridDetails = [
    { label: "Zweck & Funktion", body: `Hoymiles HM1500 Mikro-Wechselrichter via Ahoy DTU. Aktuell ${formatNum(measuredPower(ahoy), 0)} W AC über ${ahoy?.channels?.length || 0} Kanäle bei Limit ${formatNum(ahoy?.limit_percent, 0)} %. Netz: ${gridW == null ? "–" : gridW >= 0 ? "Bezug" : "Einspeisung"} ${formatNum(gridW == null ? null : Math.abs(gridW), 0)} W, Hausverbrauch ${formatNum(summary.house_power, 0)} W.` },
    { label: "Datenquellen", body: `Quelle aktuell: ${srcLabel(ahoy)}. MQTT bevorzugt, sonst HTTP /api; Netzwerte stammen vom Shelly.${demo_mode ? " Demo-Modus: simulierte Werte." : ""}` },
    { label: "Aktualisierung", body: demo_mode ? "Live alle 3 s. Demo-YDay-Werte sind deterministische, kumulative Tageszähler und fallen innerhalb eines Tages nicht. Die Dashboard-Kennzahl wird separat aus dem Messverlauf integriert." : "Live alle 3 s; Tageserträge je Kanal (YDay) seit Mitternacht kumuliert. Die Dashboard-Kennzahl wird unabhängig davon aus dem Messverlauf integriert." },
    { label: "Layout-Gruppen", body: "Hoymiles-Kanaltabelle (P/U/I/YDay + Limit) · Einspeisung & Hausverbrauch." },
    { label: "Bekannte Einschränkungen", body: "Hausverbrauch wird rechnerisch aus PV, Netz und Akku ermittelt — bei Mess-Latenz kurzzeitig ungenau." },
    { label: "Mögliche Fehler", body: "Kanäle 0 W trotz Sonne → Ahoy-DTU/Wechselrichter prüfen. ‚FALLBACK' → Ahoy-IP prüfen." },
  ];
  const shellyDetails = [
    { label: "Zweck & Funktion", body: `Shelly Pro 3EM misst alle 3 Phasen am Netzübergang. Σ aktuell ${formatNum(gridW == null ? null : Math.abs(gridW), 0)} W ${gridW == null ? "" : gridW >= 0 ? "Bezug" : "Einspeisung"}${maxPh?.phase ? `, höchste Last auf Phase ${maxPh.phase}` : ""}.` },
    { label: "Datenquellen", body: `Quelle aktuell: ${srcLabel(shelly)}. MQTT bevorzugt, sonst HTTP /rpc (EM.GetStatus).${demo_mode ? " Demo-Modus: simulierte Werte." : ""}` },
    { label: "Aktualisierung", body: "Live alle 3 s; positive Werte = Netzbezug, negative = Einspeisung." },
    { label: "Layout-Gruppen", body: "Phasen L1/L2/L3 (U/I/PF) + Σ Total · Phasen-Schieflast (Spread & Unbalance)." },
    { label: "Bekannte Einschränkungen", body: "Schieflast belastet einzelne Phasen unterschiedlich; ein PF < 0,9 deutet auf Blindlast hin." },
    { label: "Mögliche Fehler", body: "Σ weicht stark ab → Wandler-Richtung/Klemmung prüfen. ‚FALLBACK' → Shelly-IP prüfen." },
  ];

  return (
    <div className="space-y-8 page-reveal" data-testid="dashboard">
      <IntroCard title="Dashboard" subtitle="Live-Überblick aller Anlagen in einem Blick" sections={INTRO_SECTIONS} accent="#FACC15" testid="intro-dashboard" />

      {/* Header strip */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-3 text-white flex-wrap">
            <span className="w-1.5 h-7 rounded-sm" style={{ background: COLOR.pv, boxShadow: `0 0 10px ${COLOR.pv}aa` }} />
            Solar · Live
          </h1>
          <div className="font-mono text-[11px] text-white/60 mt-1.5 flex items-center gap-x-3 gap-y-1.5 flex-wrap" data-testid="dashboard-status-line">
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block w-1.5 h-1.5 rounded-full bg-emerald-400 dot-pulse" />
              Update: {relativeTime(timestamp, now)}
            </span>
            <span className="text-white/25">·</span>
            <span data-testid="status-devices">
              {[shelly, ahoy, trucki, victron, smartshunt].filter((d) => d?.online).length}/5 Geräte online
            </span>
          </div>
        </div>
        <div className="ml-auto flex items-center justify-end gap-3 flex-wrap" data-testid="dashboard-header-right">
          <Link to="/wanddisplay" className="rounded-lg border border-cyan-300/30 px-3 py-2 text-sm text-cyan-200 hover:bg-cyan-300/10">Wanddisplay</Link>
          {demo_mode && (
            <div className="border border-yellow-400/40 bg-yellow-400/10 text-yellow-300 px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.2em] rounded" data-testid="demo-banner">
              ⚠ Demo-Modus aktiv<span className="hidden sm:inline"> · Werte werden simuliert</span>
            </div>
          )}
          <span
            className="font-mono text-base sm:text-lg font-medium tracking-[0.18em] text-cyan-300 neon-text-cyan px-2.5 py-1 rounded-md border border-cyan-400/25 bg-cyan-400/[0.06]"
            data-testid="dashboard-clock"
            style={{ fontVariantNumeric: "tabular-nums" }}
          >
            {new Date(now).toLocaleTimeString("de-DE")}
          </span>
        </div>
      </div>

      {/* FAVORITEN · angepinnte Geräte-KPIs */}
      <FavoritesStrip favorites={favorites} live={live} onToggle={toggleFavorite} onReorder={reorderFavorites} />

      {/* ÜBERSICHT · Geräte-Karten + Energiefluss + Kennzahlen */}
      <div data-testid="row-overview" className="space-y-8">
        <DeviceCards live={live} today={today} display={display} />
        <EnergyFlow phase2 demo={demo_mode} summary={summary} smartshunt={smartshunt} trucki={trucki} devices={devices} shelly={shelly} ahoy={ahoy} victron={victron} timestamp={timestamp} sun={sun} />
        <FlowSummary live={live} today={today} usableKwh={display?.usable_kwh} />
      </div>

      {/* SEKTION · BATTERIE */}
      <div className="space-y-4">
        <SectionHeader label="Batterie · SmartShunt DC / SUN AC" color={COLOR.battery} icon={BatteryCharging} details={batteryDetails} alarms={[...alarmsFor("smartshunt"), ...alarmsFor("trucki")]} testid="section-battery" pinned={favorites.includes("trucki")} onPin={() => toggleFavorite("trucki")} />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6" data-testid="battery-row">
          <div className="lg:col-span-5">
            <TruckiCard trucki={trucki} acOnly />
          </div>

          <div className="lg:col-span-4">
            <GlassCard
              title={batteryKind === "LADEN" ? "Akku lädt (netto)" : batteryKind === "ENTLADEN" ? "Akku entlädt (netto)" : "Akku (netto)"}
              accent={COLOR.battery}
              icon={BatteryCharging}
              testid="live-battery"
              danger={socDanger}
              badge={<Badge kind={batteryKind} />}
            >
              <MetricBig
                label={batteryKind === "LADEN" ? "Ladeleistung netto" : batteryKind === "ENTLADEN" ? "Entladeleistung netto" : "Leistung netto"}
                value={formatNum(summary.battery_power == null ? null : Math.abs(summary.battery_power), 0)} unit="W"
                color="text-cyan-300 neon-text-cyan"
                sub={<Delta prev={prev?.summary?.battery_power} curr={summary.battery_power} />}
                sparkValues={trail.battery} sparkColor={COLOR.battery}
              />
              <div className="grid grid-cols-2 gap-2 mt-3" data-testid="battery-breakdown">
                <div className="glass-inset p-2" style={{ borderLeft: "3px solid #FACC15" }}>
                  <div className="font-sans text-[10px] font-semibold uppercase tracking-[0.14em] text-white/60">Laden · SmartShunt DC</div>
                  <div className="font-mono text-lg font-medium text-yellow-300 mt-0.5" data-testid="battery-charge">{formatNum(summary.battery_charge_w, 0)}<span className="text-xs text-white/40"> W</span></div>
                </div>
                <div className="glass-inset p-2" style={{ borderLeft: "3px solid #06B6D4" }}>
                  <div className="font-sans text-[10px] font-semibold uppercase tracking-[0.14em] text-white/60">Entladen · SmartShunt DC</div>
                  <div className="font-mono text-lg font-medium text-cyan-300 mt-0.5" data-testid="battery-discharge">{formatNum(summary.battery_discharge_w, 0)}<span className="text-xs text-white/40"> W</span></div>
                </div>
              </div>
            </GlassCard>
          </div>

          <div className="lg:col-span-3"><GlassCard title="SmartShunt · Zustand" accent={COLOR.battery} icon={BatteryCharging} testid="card-smartshunt-status" badge={<Badge kind={smartshunt?.status === "current" ? "NORMAL" : smartshunt?.status === "stale" ? "WARNUNG" : "KRITISCH"} label={smartshunt?.status || "unavailable"} />}><div className="grid grid-cols-2 gap-3"><Stat label="SoC" value={formatNum(smartshunt?.soc_pct,1)} unit="%" testid="smartshunt-main-soc"/><Stat label="Spannung" value={formatNum(smartshunt?.voltage_v,2)} unit="V" testid="smartshunt-main-voltage"/><Stat label="Strom" value={formatNum(smartshunt?.current_a,2)} unit="A" testid="smartshunt-main-current"/><Stat label="SUN AC" value={formatNum(summary.inverter_ac_power_w,0)} unit="W" testid="smartshunt-main-ac"/></div></GlassCard></div>
        </div>
      </div>

      {/* SEKTION · VICTRON */}
      <div className="space-y-4">
        <SectionHeader label="Victron" color={COLOR.victron} icon={Sun} href={devUrl("victron")} details={victronDetails} alarms={alarmsFor("victron")} testid="section-victron" pinned={favorites.includes("victron")} onPin={() => toggleFavorite("victron")} />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6" data-testid="mppt-row">
          <div className="lg:col-span-7">
            <VictronCard victron={victron} />
          </div>
          <div className="lg:col-span-5"><MpptCompare mppts={victron.mppts} favorites={favorites} onToggleFav={toggleFavorite} /></div>
        </div>
      </div>

      {/* SEKTION · PV & NETZ */}
      <div className="space-y-4">
        <SectionHeader label="PV & Netz" color={COLOR.pv} icon={Sun} href={devUrl("ahoy")} details={pvGridDetails} alarms={alarmsFor("ahoy")} testid="section-pv-grid" pinned={favorites.includes("ahoy")} onPin={() => toggleFavorite("ahoy")} />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6" data-testid="pv-grid-row">
          <div className="lg:col-span-7">
            <GlassCard title="Hoymiles HM1500 · Kanäle" accent={COLOR.pv} icon={Sun} badge={<SourceBadge data={ahoy} />} testid="card-ahoy">
              <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
                <div className="lg:col-span-1 grid grid-cols-1 gap-3">
                  <div className="grid grid-cols-2 gap-3 lg:grid-cols-1" data-testid="ahoy-power-percent">
                    <div data-testid="ahoy-power"><MetricBig label="Total AC" value={formatNum(measuredPower(ahoy), 0)} unit="W" color="text-yellow-300 neon-text-yellow" size="sm" /></div>
                    <div data-testid="ahoy-percent"><MetricBig label="Auslastung" value={hoymilesUtil == null ? "–" : formatNum(hoymilesUtil, 0)} unit={hoymilesUtil == null ? "" : "%"} color="text-white" size="sm" /></div>
                  </div>
                  <div className="font-mono text-[10px] text-white/45" data-testid="ahoy-peak">Nennleistung {formatNum(hoymilesPeak, 0)} W</div>
                  <Stat label="Limit" value={ahoy.limit_percent} unit="%" />
                </div>
                <div className="lg:col-span-3">
                  <table className="w-full font-mono text-xs">
                    <thead>
                      <tr className="border-b border-white/10 text-[10px] uppercase tracking-[0.2em] text-white/65">
                        <th className="text-left py-1">CH</th><th className="text-right py-1">P</th><th className="text-right py-1">U</th>
                        <th className="text-right py-1">I</th><th className="text-right py-1">YDay kWh</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ahoy.channels?.map((c) => (
                        <tr key={c.ch} className="border-b border-white/5 text-white/85" data-testid={`ahoy-ch-${c.ch}`}>
                          <td className="py-1.5">CH{c.ch}</td>
                          <td className="py-1.5 text-right text-yellow-300 text-sm">{formatNum(c.power, 0)} W</td>
                          <td className="py-1.5 text-right">{formatNum(c.voltage, 1)} V</td>
                          <td className="py-1.5 text-right">{formatNum(c.current, 2)} A</td>
                          <td className="py-1.5 text-right" data-testid={`ahoy-ch-${c.ch}-yield-day`}>{formatNum(c.yield_day, 2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </GlassCard>
          </div>
          <div className="lg:col-span-5"><GridHouseCard summary={summary} trail={trail} /></div>
        </div>
      </div>

      {/* SEKTION · SHELLY */}
      <div className="space-y-4">
        <SectionHeader label="Shelly" color={shelly.total_power >= 0 ? COLOR.grid_imp : COLOR.grid_exp} icon={Cable} href={devUrl("shelly")} details={shellyDetails} alarms={alarmsFor("shelly")} testid="section-shelly" pinned={favorites.includes("shelly")} onPin={() => toggleFavorite("shelly")} />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6" data-testid="shelly-row">
          <div className="lg:col-span-8">
            <GlassCard
              title="Shelly Pro 3EM · 3-Phasen-Energiemesser"
              accent={shelly.total_power >= 0 ? COLOR.grid_imp : COLOR.grid_exp}
              icon={Cable}
              badge={<SourceBadge data={shelly} />}
              testid="card-shelly"
            >
              <div className="grid grid-cols-1 lg:grid-cols-4 gap-3">
                {shelly.phases?.map((p) => {
                  const isImport = p.power >= 0;
                  return (
                    <div key={p.phase} className="glass-inset p-3" data-testid={`shelly-${p.phase}`}>
                      <div className="font-sans text-[11px] font-semibold uppercase tracking-[0.16em] text-white/70 flex items-center justify-between">
                        <span>Phase {p.phase}</span>
                        <span className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => toggleFavorite(`phase:${p.phase}`)}
                            title={favorites.includes(`phase:${p.phase}`) ? "Favorit entfernen" : "Phase anpinnen"}
                            aria-pressed={favorites.includes(`phase:${p.phase}`)}
                            data-testid={`shelly-${p.phase}-pin`}
                            className="transition-opacity"
                          >
                            <Star size={12}
                              style={{ color: favorites.includes(`phase:${p.phase}`) ? COLOR.pv : "rgba(255,255,255,0.35)" }}
                              fill={favorites.includes(`phase:${p.phase}`) ? COLOR.pv : "none"} />
                          </button>
                          <Cable size={12} className={isImport ? "text-red-300" : "text-emerald-300"} />
                        </span>
                      </div>
                      <div className={`font-mono text-2xl font-semibold tracking-tight mt-1.5 ${isImport ? "text-red-300 neon-text-red" : "text-emerald-300 neon-text-green"}`}>
                        <span className="opacity-70">{isImport ? "+" : "−"}</span>{formatNum(Math.abs(p.power), 1)}<span className="text-sm ml-1 text-white/45 font-normal">W</span>
                      </div>
                      <div className="grid grid-cols-3 gap-2 mt-3 font-mono text-[11px] text-white/80">
                        <div><span className="text-white/50">U</span><br/>{formatNum(p.voltage, 1)} V</div>
                        <div><span className="text-white/50">I</span><br/>{formatNum(p.current, 2)} A</div>
                        <div><span className="text-white/50">PF</span><br/>{p.pf}</div>
                      </div>
                    </div>
                  );
                })}
                <div className="glass-inset p-3" style={{ borderLeft: `3px solid ${shelly.total_power >= 0 ? COLOR.grid_imp : COLOR.grid_exp}` }}>
                  <div className="font-sans text-[11px] font-semibold uppercase tracking-[0.16em] text-white/70">Σ Total</div>
                  <div className="flex items-baseline justify-between gap-3 mt-1.5">
                    <div className={`font-mono text-2xl font-semibold tracking-tight ${shelly.total_power >= 0 ? "text-red-300 neon-text-red" : "text-emerald-300 neon-text-green"}`} data-testid="shelly-total-power">
                      <span className="opacity-70">{gridW == null ? "" : gridW >= 0 ? "+" : "−"}</span>{formatNum(gridW == null ? null : Math.abs(gridW), 1)}
                      <span className="text-sm ml-1 text-white/45 font-normal">W</span>
                    </div>
                    <div className="font-mono text-2xl font-semibold tracking-tight text-white" data-testid="shelly-total-percent">–</div>
                  </div>
                  <div className="font-mono text-[10px] text-white/55 mt-3">
                    {gridW == null ? "Keine Daten" : gridW >= 0 ? "Bezug aus dem Netz" : "Einspeisung ins Netz"}
                  </div>
                  <div className="font-mono text-[9px] text-white/35 mt-1" data-testid="shelly-total-peak">Nennleistung – · Bezugsanteil nicht verfügbar</div>
                </div>
              </div>
            </GlassCard>
          </div>
          <div className="lg:col-span-4"><PhaseBalance phases={shelly.phases} /></div>
        </div>
      </div>
    </div>
  );
}

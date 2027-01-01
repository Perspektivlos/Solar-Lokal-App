/* Doku & Roadmap – erreichbar über die Versionsnummer in der Fußleiste.
 * Roadmap ist editierbar (hinzufügen, umbenennen, löschen, Status/Abhaken,
 * Verschieben per Ziehen) und wird lokal (Backend) dauerhaft gespeichert.
 * Anleitung spiegelt aktuelle Werte (Kapazität, Labels, Modus, erkannte Geräte). */
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useOutletContext } from "react-router-dom";
import Handbook from "../components/Handbook";
import { ArrowLeft, Map, BookOpen, ChevronDown, Monitor, Cpu, Workflow, Server, CircleCheck, Clock, CircleDashed, Plus, Trash2, GripVertical, Pencil, Sparkles, FileText, FlaskConical, Bell, Database, Gauge } from "lucide-react";
import { getConfig, getDeviceInfo, getRoadmap, putRoadmap } from "../lib/api";
import { APP_NAME, APP_VERSION, APP_LAST_UPDATED, ROADMAP as FALLBACK_ROADMAP, ROADMAP_GROUPS } from "../lib/appmeta";
import { PrintButton } from "../components/ReportPrint";

const STATUS_ICON = { done: CircleCheck, wip: Clock, planned: CircleDashed };
const newId = () => `r${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

function RoadmapView({ items, editing, onChange }) {
  const [dragId, setDragId] = useState(null);
  const [overKey, setOverKey] = useState(null);

  const move = (dragItemId, targetStatus, beforeId) => {
    const arr = [...items];
    const di = arr.findIndex((i) => i.id === dragItemId);
    if (di < 0) return;
    const [it] = arr.splice(di, 1);
    it.status = targetStatus;
    if (beforeId && beforeId !== dragItemId) {
      const ti = arr.findIndex((i) => i.id === beforeId);
      arr.splice(ti < 0 ? arr.length : ti, 0, it);
    } else {
      let last = -1;
      arr.forEach((x, idx) => { if (x.status === targetStatus) last = idx; });
      arr.splice(last + 1, 0, it);
    }
    onChange(arr);
  };

  const rename = (id, title) => onChange(items.map((i) => (i.id === id ? { ...i, title } : i)));
  const setStatus = (id, status) => onChange(items.map((i) => (i.id === id ? { ...i, status } : i)));
  const remove = (id, title) => { if (window.confirm(`Punkt „${title}" löschen?`)) onChange(items.filter((i) => i.id !== id)); };
  const add = (status) => onChange([...items, { id: newId(), title: "Neuer Punkt", status, date: APP_LAST_UPDATED.slice(0, 7) }]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5" data-testid="roadmap-view">
      {ROADMAP_GROUPS.map((g) => {
        const colItems = items.filter((r) => r.status === g.key);
        const Icon = STATUS_ICON[g.key];
        return (
          <div key={g.key} data-testid={`roadmap-col-${g.key}`}
            onDragOver={(e) => { if (dragId) { e.preventDefault(); setOverKey(g.key); } }}
            onDrop={() => { if (dragId) { move(dragId, g.key, null); setDragId(null); setOverKey(null); } }}
            className="print-card rounded-xl p-4 transition-colors"
            style={{ background: "linear-gradient(150deg, #0c1526 0%, #070c18 100%)", border: `1px solid ${overKey === g.key && dragId ? g.color : `${g.color}33`}`, boxShadow: `0 0 22px -14px ${g.color}` }}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.18em]" style={{ color: g.color }}>
                <Icon size={14} /> {g.title}
              </div>
              <span className="font-mono text-[10px] text-white/40">{colItems.length}</span>
            </div>
            <ul className="space-y-2.5">
              {colItems.length === 0 && <li className="font-mono text-[11px] text-white/30">—</li>}
              {colItems.map((it) => (
                <li key={it.id} data-testid="roadmap-item"
                  draggable={editing}
                  onDragStart={() => editing && setDragId(it.id)}
                  onDragEnd={() => { setDragId(null); setOverKey(null); }}
                  onDragOver={(e) => { if (dragId) e.preventDefault(); }}
                  onDrop={(e) => { if (dragId) { e.stopPropagation(); move(dragId, g.key, it.id); setDragId(null); setOverKey(null); } }}
                  className={`flex items-start gap-2 ${editing ? "rounded-md p-1.5 -mx-1 cursor-grab active:cursor-grabbing hover:bg-white/[0.04]" : ""}`}
                  style={{ opacity: dragId === it.id ? 0.4 : 1, border: editing ? "1px solid rgba(255,255,255,0.06)" : "none" }}>
                  {editing && <GripVertical size={13} className="text-white/25 mt-1 shrink-0" />}
                  {!editing && <span className="mt-[6px] w-1.5 h-1.5 rounded-full shrink-0" style={{ background: g.color, boxShadow: `0 0 6px ${g.color}` }} />}
                  <div className="min-w-0 flex-1">
                    {editing ? (
                      <input value={it.title} onChange={(e) => rename(it.id, e.target.value)}
                        data-testid={`roadmap-title-${it.id}`}
                        className="glass-input w-full px-2 py-1 font-sans text-[13px] text-white/90" />
                    ) : (
                      <div className="text-[13px] text-white/85 leading-snug">{it.title}</div>
                    )}
                    <div className="flex items-center gap-2 mt-1">
                      <span className="font-mono text-[9.5px] uppercase tracking-[0.12em] text-white/35">{it.date}</span>
                      {editing && (
                        <>
                          <select value={it.status} onChange={(e) => setStatus(it.id, e.target.value)}
                            data-testid={`roadmap-status-${it.id}`}
                            className="glass-input px-1.5 py-0.5 font-mono text-[10px] text-white/70 bg-transparent">
                            <option value="done">Erledigt</option>
                            <option value="wip">In Arbeit</option>
                            <option value="planned">Geplant</option>
                          </select>
                          <button type="button" onClick={() => remove(it.id, it.title)} data-testid={`roadmap-delete-${it.id}`}
                            className="text-white/35 hover:text-red-400 transition-colors ml-auto" title="Löschen">
                            <Trash2 size={13} />
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
            {editing && (
              <button type="button" onClick={() => add(g.key)} data-testid={`roadmap-add-${g.key}`}
                className="mt-3 inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.12em] px-2.5 py-1.5 rounded border border-white/12 text-white/55 hover:text-white hover:bg-white/5 transition-colors">
                <Plus size={12} /> Punkt
              </button>
            )}
          </div>
        );
      })}
    </div>
  );
}

function Row({ k, v, accent }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1.5 border-t border-white/[0.06]">
      <span className="font-mono text-[11px] text-white/50">{k}</span>
      <span className="font-mono text-[12px] text-right" style={{ color: accent || "rgba(255,255,255,0.9)" }}>{v}</span>
    </div>
  );
}

function Section({ icon: Icon, title, accent, open, onToggle, children, testid }) {
  return (
    <div className="print-card rounded-xl overflow-hidden" data-testid={testid}
      style={{ background: "linear-gradient(150deg, #0c1526 0%, #070c18 100%)", border: `1px solid ${accent}2e` }}>
      <button type="button" onClick={onToggle} data-testid={`${testid}-toggle`}
        className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left hover:bg-white/[0.03] transition-colors">
        <span className="flex items-center gap-2.5">
          <span className="grid place-items-center rounded-md" style={{ width: 28, height: 28, background: `${accent}1f`, border: `1px solid ${accent}55` }}>
            <Icon size={15} color={accent} />
          </span>
          <span className="font-sans text-[13px] font-semibold uppercase tracking-[0.14em] text-white/85">{title}</span>
        </span>
        <ChevronDown size={16} className="text-white/45 transition-transform shrink-0" style={{ transform: open ? "rotate(180deg)" : "none" }} />
      </button>
      {open && <div className="px-4 pb-4 pt-1 text-[13px] text-white/75 leading-relaxed space-y-2">{children}</div>}
    </div>
  );
}

function GuideView({ config, devInfo, allOpen }) {
  const [open, setOpen] = useState({ app: true });
  const toggle = (k) => setOpen((o) => ({ ...o, [k]: !o[k] }));
  const isOpen = (k) => allOpen || !!open[k];
  const labels = config?.display?.labels || {};
  const usable = config?.display?.usable_kwh;
  const calc = config?.display?.battery_calc;
  const demo = config?.demo_mode;
  const dev = (key) => devInfo?.[key];
  const fw = (key) => {
    const f = dev(key)?.firmware;
    if (f && typeof f === "object") return f.current || f.latest || f.version || "–";
    return f || (dev(key)?.status === "demo" ? "Demo" : "–");
  };
  const det = (key) => { const d = dev(key); return d?.detected_at ? new Date(d.detected_at).toLocaleString("de-DE") : "noch nicht erkannt"; };

  return (
    <div className="space-y-4 max-w-3xl" data-testid="guide-view">
      <Section testid="guide-app" icon={Monitor} title="App-Bedienung" accent="#06B6D4" open={isOpen("app")} onToggle={() => toggle("app")}>
        <p><b className="text-white/90">Dashboard:</b> Oben vier System-Karten. SmartShunt liefert Batterie-DC und SoC; Trucki/SUN liefert getrennt den AC-Ausgang und die Regelwerte.</p>
        <p><b className="text-white/90">Energiefluss:</b> Ansicht <span className="text-cyan-300">Auto / Kompakt / Detail</span> (Kompakt = 5 Knoten, Detail = 6), <span className="text-cyan-300">Fluss an/aus</span> schaltet die Partikelanimation, <span className="text-cyan-300">Tempo 1× / 1.5× / 2×</span> regelt die Geschwindigkeit. Knoten anklicken zeigt Details.</p>
        <p><b className="text-white/90">Favoriten:</b> Geräte, MPPT-Strings oder Phasen über den Stern anpinnen – sie erscheinen oben und lassen sich per Ziehen sortieren.</p>
        <p><b className="text-white/90">Einstellungen (Geräte):</b> Demo/Live, IP-Adressen, Standort, nutzbare Akkukapazität und die Karten-Beschriftungen.</p>
        <p><b className="text-white/90">Steuerung:</b> Hoymiles-Begrenzung & Trucki/SUN.</p>
        <p><b className="text-white/90">Verlauf:</b> Kalendertag wählen, mit Vortag, Vorwoche oder freiem Tag vergleichen, Spitzentag des Monats ist markiert, A4-Druckansicht. Getrennte DC-/AC-Kurven und Tagesbilanz; auf dem Handy als Kennzahlen-Karten.</p>
        <p><b className="text-white/90">Diagnose:</b> Geräte-Selbsttest inklusive SmartShunt-Hardwaretest. Die MQTT-Rohdaten zeigen je Gerät das Alter des letzten Werts – grün „aktuell“, gelb „veraltet“ ab 2 Minuten.</p>
        <p><b className="text-white/90">Geräte:</b> Typenschilder aller Geräte (Trucki auch per MQTT), Akku-Rechner mit der Spannung <i>eines</i> Moduls (z. B. 6× 25,6 V → 2S3P · 51,2 V).</p>
        <p><b className="text-white/90">Vorschauseiten:</b> aufbewahrte Entwürfe ohne Menüeintrag – Übersicht über den Knopf „Vorschauseiten“ oben auf dieser Seite (<span className="text-cyan-300">/vorschau</span>).</p>
      </Section>

      <Section testid="guide-devices" icon={Cpu} title="Anlage & Geräte" accent="#34D399" open={isOpen("devices")} onToggle={() => toggle("devices")}>
        <div className="rounded-lg border border-white/8 p-3">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-yellow-300/80">Shelly Pro 3EM <span className="text-white/40">· {labels.grid || "Netzzähler"}</span></div>
          <p className="mt-1">3-phasiger Energiezähler am Netzanschlusspunkt (L1/L2/L3). Liefert Bezug/Einspeisung in Echtzeit.</p>
          <Row k="Firmware" v={fw("shelly")} /><Row k="Zuletzt erkannt" v={det("shelly")} />
        </div>
        <div className="rounded-lg border border-white/8 p-3">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-yellow-300/80">Hoymiles HM-1500 · AhoyDTU</div>
          <p className="mt-1">AC-Modulwechselrichter, speist PV-Energie direkt ins Hausnetz; Begrenzung (%) steuerbar über AhoyDTU.</p>
          <Row k="Firmware" v={fw("ahoy")} /><Row k="Zuletzt erkannt" v={det("ahoy")} />
        </div>
        <div className="rounded-lg border border-white/8 p-3">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-emerald-300/80">2× Victron SmartSolar MPPT · Venus OS</div>
          <p className="mt-1">Laderegler auf der DC-Seite (Strings 4× 425 Wp & 4× 445 Wp). Laden ausschließlich die Batterie.</p>
          <Row k="Firmware" v={fw("victron")} /><Row k="Zuletzt erkannt" v={det("victron")} />
        </div>
        <div className="rounded-lg border border-cyan-400/20 p-3">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-cyan-300">Victron SmartShunt IP65 300A · Instanz 290</div>
          <p className="mt-1">Maßgebliche, lokale Batteriequelle für Spannung, Strom, DC-Leistung, SoC, Restlaufzeit, Gerätealarme und native Historienzähler. Nur lesend über Venus OS MQTT.</p>
          <Row k="Topic" v="N/<Portal-ID>/battery/290/#" /><Row k="Schreibbefehle" v="keine W/-Topics" accent="#34D399" />
        </div>
        <div className="rounded-lg border border-white/8 p-3">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-cyan-300/80">Trucki2Shelly · Lumentree SUN</div>
          <p className="mt-1">RS485-Nulleinspeiser: entlädt die Batterie geregelt auf die AC-Seite und minimiert den Netzbezug. MQTT-Topics werden in jeder Schreibweise erkannt (trucki/Trucki/TRUCKI); Typenschild und Grenzwerte kommen per MQTT.</p>
          <Row k="Firmware" v={fw("trucki")} /><Row k="Zuletzt erkannt" v={det("trucki")} />
        </div>
        <div className="rounded-lg border border-white/8 p-3">
          <div className="font-mono text-[11px] uppercase tracking-[0.14em] text-cyan-300/80">48 V-LiFePO4-Speicher <span className="text-white/40">· {labels.battery || "Akku"}</span></div>
          <p className="mt-1">Zentraler Gleichstromspeicher. Nutzbare Kapazität (für die Kennzahl „Batterie Kapazität"):</p>
          {calc?.v > 0 && <Row k="Module" v={`${calc.count}× ${String(calc.v).replace(".", ",")} V · ${calc.ah} Ah · ${calc.pct} % nutzbar`} />}
          <Row k="Nutzbare Kapazität" v={`${usable ?? "9,6"} kWh`} accent="#06B6D4" />
        </div>
      </Section>

      <Section testid="guide-model" icon={Workflow} title="Energie- & Verkabelungsmodell" accent="#FACC15" open={isOpen("model")} onToggle={() => toggle("model")}>
        <p>Das System ist <b className="text-white/90">DC-gekoppelt</b>: SmartShunt misst den Speicher DC-seitig; Trucki/SUN bleibt alleinige AC-Regel- und Ausgangsquelle. DC- und AC-Leistung werden nicht verlustfrei gleichgesetzt.</p>
        <div className="rounded-lg border border-white/8 p-3 font-mono text-[12px] text-cyan-200">
          Hausverbrauch AC = Hoymiles-AC + SUN-2000-AC-Ausgang + Netzfluss (Shelly)
        </div>
        <p className="text-white/55 text-[12px]">Hinweis: Die DC-Ladeleistung der Victron-MPPT lädt nur den Akku und zählt <b>nicht</b> direkt als Hauslast – so werden Doppelzählungen vermieden.</p>
        <p className="text-white/55 text-[12px]"><b>Offline-Vertrag:</b> Ist Trucki/SUN offline oder fehlt der gemessene AC-Ausgang, zeigt die App `–` und deaktiviert die SUN-Flusslinien. SmartShunt-DC, Trucki-Batteriewerte und AC-Sollwerte werden niemals als Ersatz für einen fehlenden AC-Istwert verwendet.</p>
      </Section>

      <Section testid="guide-utilization" icon={Gauge} title="Auslastung je Gerät" accent="#F59E0B" open={isOpen("utilization")} onToggle={() => toggle("utilization")}>
        <p>Auf der Seite <b className="text-white/90">Geräte</b> für HM-1500, MPPT 1, MPPT 2 und SUN-2000 – umschaltbar <span className="text-cyan-300">Tag / Monat</span>, mit Pfeilen durch die Tage bzw. Monate.</p>
        <p><b className="text-white/90">Kennzahlen:</b> Ertrag (kWh), Spitze, Spitzen-Auslastung (Spitze ÷ Nenn- bzw. Modulleistung), Volllaststunden (Ertrag ÷ Nennleistung) und Zeit an der Leistungsgrenze (≥ 97 %). Beim SUN-2000 gilt die im Trucki eingestellte Obergrenze; ist sie unplausibel, steht „–“.</p>
        <p><b className="text-white/90">Hinweise:</b> Abregelung bzw. Obergrenze ab 15 min an der Grenze, schwacher Ertrag (unter 60 % des besten PV-Geräts je kWp), kein Ertrag. An ertragsschwachen Tagen (unter 1 kWh/kWp) wird nicht verglichen.</p>
        <p><b className="text-white/90">Monat:</b> Diagramm der Volllaststunden mit allen Tagen (Lücken = keine Messwerte) und Hinweis-Verlauf je Gerät – ein Klick auf einen Tag öffnet die Tagesansicht.</p>
      </Section>

      <Section testid="guide-alarms" icon={Bell} title="Alarme & Ausfallerkennung" accent="#F87171" open={isOpen("alarms")} onToggle={() => toggle("alarms")}>
        <p><b className="text-white/90">Ausfall:</b> Kommen von einem Gerät länger als 2 Minuten keine neuen MQTT-Werte, prüft die App es direkt per HTTP. Antwortet es nicht, gilt es als offline und der Alarm „nicht erreichbar“ wird ausgelöst; mit dem nächsten Wert ist es sofort wieder online.</p>
        <p><b className="text-white/90">Schonfrist:</b> Nach dem Start bzw. einer Neuverbindung zum Broker 60 Sekunden ohne Verbindungsalarme – höchstens alle 10 Minuten neu, damit ein unruhiger Broker Alarme nicht dauerhaft unterdrückt.</p>
        <p><b className="text-white/90">Neustart:</b> Beim Neustart noch offene Alarme werden in der Historie als „beim Neustart“ abgeschlossen; besteht der Fehler weiter, wird er neu ausgelöst.</p>
      </Section>

      <Section testid="guide-data" icon={Database} title="Daten & Aufbewahrung" accent="#A78BFA" open={isOpen("data")} onToggle={() => toggle("data")}>
        <p><b className="text-white/90">21 Tage:</b> Messwerte, Alarme und SmartShunt-Daten werden danach automatisch gelöscht.</p>
        <p><b className="text-white/90">Dauerhaft:</b> Tageswerte der Energiebilanz und die Auslastung je Gerät bleiben auch nach dem Löschen der Messwerte erhalten. Langzeitauswertungen (Woche, Monat, Jahr) laufen über InfluxDB und Grafana.</p>
        <p><b className="text-white/90">Roadmap:</b> wird lokal gespeichert. Neue Einträge aus Updates kommen automatisch dazu; eigene Änderungen und Löschungen bleiben erhalten.</p>
      </Section>

      <Section testid="guide-setup" icon={Server} title="Lokales Setup" accent="#8C92AC" open={isOpen("setup")} onToggle={() => toggle("setup")}>
        <p><b className="text-white/90">Mosquitto MQTT</b> liefert die Live-Werte (Victron/Venus OS, Shelly, AhoyDTU, Trucki). <b className="text-white/90">InfluxDB</b> speichert Zeitreihen, <b className="text-white/90">Grafana</b> visualisiert sie in sieben Dashboards: Übersicht &amp; Langzeit, Geräteübersicht sowie je ein Dashboard für Victron MPPT, SmartShunt/Batterie, Hoymiles HM-1500, Shelly Pro 3EM und Trucki/SUN-2000 – jeweils mit Online/Offline-Zeitleiste. Import per <span className="text-cyan-300">import_dashboards.py</span>; Woche, Monat und Jahr laufen nur dort. Einzelne Kalendertage mit Vergleich, Spitzentag und Druckansicht zeigt die Seite <b className="text-white/90">Verlauf</b>.</p>
        <Row k="Aktueller Modus" v={demo === undefined ? "–" : demo ? "Demo (simuliert)" : "Live (lokales Netz)"} accent={demo ? "#FACC15" : "#34D399"} />
        <p className="text-white/55 text-[12px]">Im <b>Demo-Modus</b> werden realistische Werte simuliert (kein Netzwerkzugriff). Für den Echtbetrieb in den Geräte-Einstellungen auf <b>Live</b> umschalten.</p>
      </Section>

      <Section testid="guide-workflow" icon={Workflow} title="Arbeitsweise & Preview-Prinzip" accent="#22D3EE" open={isOpen("workflow")} onToggle={() => toggle("workflow")}>
        <p><b className="text-white/90">Freigabe:</b> Größere Änderungen werden zuerst geplant und erst nach ausdrücklicher Zustimmung umgesetzt.</p>
        <p><b className="text-white/90">Preview:</b> Neue Funktionen und Optimierungen entstehen zunächst in einer getrennten Vorschau. Bestehende Hauptseiten bleiben bis zur Abnahme unverändert.</p>
        <p><b className="text-white/90">Übernahme:</b> Nach der Prüfung und Freigabe ersetzt die Vorschau gezielt die bisherige Ansicht; alte Vorschaupfade werden anschließend sauber weitergeleitet oder entfernt.</p>
        <p><b className="text-white/90">Dokumentation:</b> Zum Abschluss werden App-Texte, Informationen, Anleitungen, technische Details, Roadmap und Beschreibungen auf den neuen Stand gebracht.</p>
      </Section>
    </div>
  );
}

export default function Docs() {
  const outlet = useOutletContext();
  const {hash} = useLocation();
  const [tab, setTab] = useState(hash.startsWith("#pass-") ? "guide" : "roadmap");
  const [config, setConfig] = useState(null);
  const [devInfo, setDevInfo] = useState(null);
  const [items, setItems] = useState(FALLBACK_ROADMAP);
  const [editing, setEditing] = useState(false);
  const [printing, setPrinting] = useState(false);
  const saveTimer = useRef(null);
  useEffect(() => {
    if (hash.startsWith("#pass-")) setTab("guide");
  }, [hash]);
  useEffect(() => {
    const before = () => setPrinting(true);
    const after = () => setPrinting(false);
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);

  useEffect(() => {
    try { localStorage.setItem("solar.seenVersion", APP_VERSION); } catch { /* ignore */ }
    getRoadmap().then((d) => setItems(d?.items || FALLBACK_ROADMAP)).catch(() => {});
    getConfig().then(setConfig).catch(() => {});
    getDeviceInfo().then((d) => {
      const map = {};
      (d?.devices || []).forEach((x) => { map[x.device] = x; });
      setDevInfo(map);
    }).catch(() => {});
  }, []);

  const updateItems = (next) => {
    setItems(next);
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => { putRoadmap(next).catch(() => {}); }, 400);
  };

  const TABS = [
    { v: "roadmap", label: "Roadmap", icon: Map },
    { v: "guide", label: "Anleitung", icon: BookOpen },
  ];

  const printTitle = "hidden print:block font-mono text-[12px] uppercase tracking-[0.18em] text-cyan-300 mb-3 mt-6";

  return (
    <div className="report-print-root" data-testid="docs-page">
      <Link to="/" className="print:hidden inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.18em] text-cyan-300 hover:text-cyan-200 transition-colors" data-testid="docs-back">
        <ArrowLeft size={13} /> Zurück zum Dashboard
      </Link>
      <div className="flex items-end justify-between gap-4 flex-wrap mt-3 mb-5">
        <div>
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-white flex items-center gap-3">
            <span className="w-1.5 h-7 rounded-sm" style={{ background: "#06B6D4", boxShadow: "0 0 10px #06B6D4aa" }} />
            Doku & Roadmap
          </h1>
          <p className="text-white/55 text-sm mt-1.5">{APP_NAME} · v{APP_VERSION} · Stand {APP_LAST_UPDATED}</p>
        </div>
        <div className="flex items-center gap-2 flex-wrap print:hidden">
          <PrintButton prefix="docs-print" className="py-2"
            onBefore={() => { setEditing(false); setPrinting(true); }} onAfter={() => setPrinting(false)} />
          <Link to="/bericht" data-testid="docs-report-link"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md border border-cyan-400/30 bg-cyan-400/10 font-mono text-[11px] uppercase tracking-[0.12em] text-cyan-200 hover:bg-cyan-400/20 transition-colors">
            <FileText size={13} /> Projektbericht
          </Link>
          <Link to="/vorschau" data-testid="docs-preview-link"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md border border-white/12 font-mono text-[11px] uppercase tracking-[0.12em] text-white/60 hover:text-white hover:bg-white/5 transition-colors">
            <FlaskConical size={13} /> Vorschauseiten
          </Link>
          <button type="button" onClick={() => outlet?.openWhatsNew?.()} data-testid="docs-whatsnew"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md border border-white/12 font-mono text-[11px] uppercase tracking-[0.12em] text-white/60 hover:text-white hover:bg-white/5 transition-colors">
            <Sparkles size={13} /> Was ist neu?
          </button>
          <div className="inline-flex rounded-md overflow-hidden border border-white/12" data-testid="docs-tabs" role="group">
            {TABS.map((t) => {
              const Icon = t.icon;
              return (
                <button key={t.v} type="button" onClick={() => setTab(t.v)} aria-pressed={tab === t.v}
                  data-testid={`docs-tab-${t.v}`}
                  className={`inline-flex items-center gap-2 px-4 py-2 font-mono text-[11px] uppercase tracking-[0.12em] transition-colors ${tab === t.v ? "bg-cyan-400/20 text-cyan-200" : "text-white/55 hover:text-white hover:bg-white/5"}`}>
                  <Icon size={13} /> {t.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {!printing && tab === "roadmap" && (
        <>
          <h2 className={printTitle}>Roadmap</h2>
          <div className="flex items-center justify-between gap-3 mb-4 print:hidden">
            <span className="font-mono text-[11px] text-white/45">
              {editing ? "Bearbeiten: hinzufügen, umbenennen, Status wählen, ziehen zum Verschieben/Sortieren." : "Nur-Lese-Ansicht."}
            </span>
            <button type="button" onClick={() => setEditing((e) => !e)} aria-pressed={editing} data-testid="roadmap-edit-toggle"
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-md border font-mono text-[11px] uppercase tracking-[0.12em] transition-colors ${editing ? "border-cyan-400/40 bg-cyan-400/15 text-cyan-200" : "border-white/12 text-white/60 hover:text-white hover:bg-white/5"}`}>
              <Pencil size={13} /> {editing ? "Fertig" : "Bearbeiten"}
            </button>
          </div>
          <RoadmapView items={items} editing={editing} onChange={updateItems} />
        </>
      )}
      {(printing || tab === "guide") && (
        <>
          <h2 className={printTitle}>Anleitung</h2>
          <section className="glass p-5 space-y-3 mb-5 text-sm">
            <h3 className="text-lg font-semibold">Schnellstart · Vom Messwert zur Entscheidung</h3>
            <p>Öffne die <Link className="underline" to="/geraete">Gerätepässe</Link>, prüfe die Zuordnung und danach in der <Link className="underline" to="/diagnose">Diagnose</Link> den Broker und das Messalter.</p>
            <ul className="list-disc pl-5 space-y-1">
              <li>PV fehlt · Tagsüber Hoymiles über Ahoy und beide MPPT-Instanzen über Venus OS getrennt prüfen. Nachts kann der Wechselrichter ruhen.</li>
              <li>Netz fehlt · Shelly und die drei Phasen prüfen. Ohne Netzwert bleibt die Berechnung gesperrt.</li>
              <li>Batterie fehlt · SmartShunt, MQTT-Instanz und letzten Empfang prüfen. Der SUN-Sollwert ersetzt keine Batteriemessung.</li>
            </ul>
            <p>Beispiel mit gültigen Grenzen und inaktivem ZEPC · 300 W AC-Ist plus 120 W Netzbezug minus 20 W Netzziel ergeben 400 W. Unter <Link className="underline" to="/steuerung">Steuerung</Link> kannst du die Regel prüfen. Reserve begrenzt die Entladung, Wartung sperrt Vorschläge. Eine KI-Antwort erteilt keine Freigabe.</p>
            <p>Auf dem separaten Heimnetzrechner Ollama mit einem lokalen Modell installieren und den Zugriff auf das Solar-Backend beschränken. Unter <Link className="underline" to="/integrationen">Integrationen → Lokale KI · Ollama</Link> private IPv4-Adresse, Port und installierten Modellnamen speichern und einschalten. Bei Ausfall bleiben Regel und Einzelprüfung verfügbar. Ausschalten trennt nur die Solar-App.</p>
            <p>Rücknahme · Rückmeldung aktualisieren und zurückgelesenes Limit prüfen. Unter Rücknahme den vorherigen Wert vergleichen und separat bestätigen. Bei unbekannter Wirkung keine Wiederholung auslösen.</p>
          </section>
          <Handbook config={config}/>
          <GuideView config={printing ? {demo_mode:config?.demo_mode} : config} devInfo={printing ? null : devInfo} allOpen={printing} />
        </>
      )}
    </div>
  );
}

import { Link } from "react-router-dom";
import { ArrowUpRight, FlaskConical, FileText } from "lucide-react";

const PREVIEWS = [
  { path: "/smartshunt-phase2", title: "SmartShunt Phase 2 · Batterie-Quellenmodell", data: "Live / Demo", date: "05.11.2026",
    text: "Abgeschlossener Arbeitsbereich mit Dashboard, Energiefluss, Geräte, Diagnose und Verlauf. SmartShunt-DC und Trucki/SUN-AC strikt getrennt – diese Bausteine sind heute fest in der App." },
  { path: "/smartshunt-preview", title: "SmartShunt Phase 1 · Gerätevorschau", data: "Live / Demo", date: "11/2026",
    text: "Erste Ansicht des Victron SmartShunt (Instanz 290): Überblick, Gerät, Diagnose und Verlauf inklusive lokalem Hardwaretest." },
  { path: "/kpi-preview", title: "KPI-Ziffern · Schriftenvergleich", data: "Design, keine Live-Daten", date: "06.06.2026",
    text: "Umschalter für die Ziffern-Schrift (DSEG7, Orbitron, Share Tech Mono, JetBrains) und Vergleich der Grundschriften – Grundlage der 7-Segment-Anzeigen." },
  { path: "/scadavis-preview", title: "SCADAvis · Synoptik", data: "Design, keine Live-Daten", date: "07.10.2026",
    text: "Anlagenbild mit animiertem Energiefluss und Szenario Tag/Abend – Entscheidungsgrundlage für das Grafana-Synoptik-Panel." },
];

const OTHER = [
  { path: "/bericht", title: "Projektbericht", text: "Was wir erreicht haben: Changelog, Zeitachse, Arbeitsweise – auch als PDF druckbar." },
  { path: "/doku", title: "Doku & Roadmap", text: "Roadmap (bearbeitbar) und Anleitung; erreichbar über die Versionsnummer in der Fußleiste." },
];

const Card = ({ item, i }) => (
  <Link to={item.path} data-testid={`preview-link-${item.path.slice(1)}`}
    className="group glass p-5 flex flex-col gap-3 border-l-[3px] border-l-cyan-400/60 hover:border-l-cyan-300 hover:bg-white/[0.04] transition-colors page-reveal"
    style={{ animationDelay: `${i * 60}ms` }}>
    <div className="flex items-start justify-between gap-3">
      <div className="font-medium text-white">{item.title}</div>
      <ArrowUpRight size={16} className="text-white/40 group-hover:text-cyan-300 transition-colors shrink-0" />
    </div>
    <p className="text-sm text-white/65 leading-relaxed">{item.text}</p>
    <div className="mt-auto flex flex-wrap items-center gap-2 font-mono text-[10px] uppercase tracking-[0.12em]">
      <span className="text-cyan-300">{item.path}</span>
      {item.data && <span className="px-1.5 py-0.5 rounded bg-white/[0.06] text-white/55">{item.data}</span>}
      {item.date && <span className="text-white/40">seit {item.date}</span>}
    </div>
  </Link>
);

export default function PreviewIndex() {
  return (
    <div className="space-y-8 page-reveal" data-testid="preview-index-page">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight flex items-center gap-3 text-white">
          <FlaskConical size={22} className="text-cyan-300" /> Vorschauseiten
        </h1>
        <p className="text-sm text-white/60 mt-2 max-w-2xl">Aufbewahrte Entwürfe und Arbeitsbereiche, die nicht im Menü stehen. Sie verändern nichts an der Anlage.</p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4" data-testid="preview-list">
        {PREVIEWS.map((p, i) => <Card key={p.path} item={p} i={i} />)}
      </div>
      <div className="space-y-3">
        <h2 className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.22em] text-white/55"><FileText size={13} /> Weitere Seiten ohne Menüeintrag</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4" data-testid="preview-other-list">
          {OTHER.map((p, i) => <Card key={p.path} item={p} i={i + PREVIEWS.length} />)}
        </div>
      </div>
    </div>
  );
}

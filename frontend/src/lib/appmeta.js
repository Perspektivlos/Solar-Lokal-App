/* Zentrale Quelle für App-Version und Roadmap. EINZIGER Ort, der beim Ausliefern
 * neuer Funktionen gepflegt wird – Fußleiste und Doku/Roadmap-Ansicht lesen von hier.
 * Status je Punkt: "done" (Erledigt) · "wip" (In Arbeit) · "planned" (Geplant). */
export const APP_NAME = "HauckLab · Solar'Projekt";
export const APP_SYSTEM = ["Hoymiles HM-1500", "Victron 2x MPPT 1x Shunt", "48V LiFePO4", "Shelly Pro 3EM"];
export const APP_VERSION = "1.7.1";
// Stand = Build-Datum: craco.config.js setzt REACT_APP_BUILD_DATE bei jedem Build/Deploy (Fallback: letzter Pflegestand)
export const APP_LAST_UPDATED = process.env.REACT_APP_BUILD_DATE || "2026-12-06";

export const ROADMAP = [
  // --- Erledigt ---
  { status: "done", date: "2026-06", title: "Live-Dashboard mit animiertem Energiefluss" },
  { status: "done", date: "2026-06", title: "SCADA-Control-Room-Design (DSEG7-LCD, Sora, Neon-Akzente)" },
  { status: "done", date: "2026-06", title: "Geräte-Steuerung: Hoymiles-Limit & Trucki/SUN" },
  { status: "done", date: "2026-06", title: "Status-Alarme + konfigurierbare Schwellwerte" },
  { status: "done", date: "2026-06", title: "Diagnose / Geräte-Selbsttest" },
  { status: "done", date: "2026-06", title: "Geräte-Erkennung + Firmware-Vergleich" },
  { status: "done", date: "2026-06", title: "Integrationen: Mosquitto MQTT & InfluxDB" },
  { status: "done", date: "2026-06", title: "Lokaler Start ohne MongoDB + DB-Retention" },
  { status: "done", date: "2026-10", title: "Grafana Auto-Provisioning (Datasource + 42-Panel-Dashboard)" },
  { status: "done", date: "2026-10-07", title: "SCADAvis-Synoptik-Vorschau + Grafana-Panel" },
  { status: "done", date: "2026-10-07", title: "Sonnen-Tagesverlauf (Balken & Bogen umschaltbar)" },
  { status: "done", date: "2026-10-07", title: "Favoriten aufs Dashboard pinnen (inkl. MPPT-Strings & Phasen)" },
  { status: "done", date: "2026-10-07", title: "Favoriten per Drag-&-Drop sortieren" },
  { status: "done", date: "2026-10-29", title: "Vier große Geräte-KPI-Karten" },
  { status: "done", date: "2026-10-29", title: "Energiefluss: Kompakt (5) / Detail (6) / Auto" },
  { status: "done", date: "2026-10-29", title: "Fluss an/aus + Tempo-Regler (1× / 1.5× / 2×)" },
  { status: "done", date: "2026-10-29", title: "Hochkant-Energiefluss auf Mobilgeräten" },
  { status: "done", date: "2026-10-29", title: "Einstellungen: Akkukapazität & Karten-Beschriftungen" },
  { id: "smartshunt-offline-contract", status: "done", date: "2026-11-28", title: "Trucki/SUN offline ohne Batterie-Fallback oder Restfluss" },

  // --- In Arbeit ---
  { status: "wip", date: "2026-10-29", title: "Versions-Fußleiste, In-App-Roadmap & Anleitung" },

  // --- Geplant ---
  { status: "planned", date: "Phase 2", title: "Mini-Sparklines (15-Min-Trend) in den Geräte-Karten" },
  { status: "planned", date: "Phase 2", title: "Roadmap direkt in der App bearbeiten & speichern" },
  { status: "planned", date: "Phase 2", title: "„Was ist neu?\"-Hinweis beim Versionssprung" },
  { status: "planned", date: "Phase 3", title: "Schwellwert-Farbalarme je Karte / Kachel" },
  { status: "planned", date: "Phase 3", title: "Push-Benachrichtigung bei kritischen Alarmen" },
  { status: "planned", date: "Phase 3", title: "Erledigt-Historie aus der Versionshistorie ableiten" },
  { status: "planned", date: "Phase 3", title: "Anleitung als Druck- / PDF-Ansicht exportieren" },
  { status: "planned", date: "Phase 3", title: "Weitere Gerätetexte in den Einstellungen editierbar" },
  { status: "planned", date: "Phase 3", title: "Eigenes Synoptik-SVG final ins Grafana-Panel einhängen" },
  { id: "manufacturer-manuals", status: "planned", date: "Zukunft", title: "Hersteller-Handbücher für alle Geräte in der App hinterlegen" },
  { id: "verlauf-tageswahl", status: "done", date: "2026-11-29", title: "Verlauf: Tageswahl, Tagesvergleich, Spitzentag und A4-Druckansicht" },
  { id: "energy-days", status: "done", date: "2026-11-30", title: "Tageswerte dauerhaft gespeichert (bleiben nach dem Löschen der Messpunkte)" },
  { id: "grafana-geraete", status: "done", date: "2026-11-30", title: "Grafana Phase 2: Geräte-Detail je Gerät mit Online-Zeitleiste und Menü „Gerät wählen“" },
  { id: "influx-grafana-alignment", status: "done", date: "2026-11-30", title: "InfluxDB-Messstruktur nach Bereich, Tagesbilanz und Grafana-Dashboards (an der Anlage bestätigt)" },
  { id: "trucki-mqtt-casing", status: "done", date: "2026-12-06", title: "Trucki per MQTT in jeder Schreibweise (trucki/Trucki/TRUCKI), Typenschild aus MQTT, 60-s-Startschonfrist gegen Fehlalarme" },
  { id: "stale-detection", status: "done", date: "2026-12-06", title: "Geräteausfall erkennen: MQTT-Werte älter als 2 min → HTTP-Prüfung, sonst offline + Alarm" },
  { id: "mqtt-grace-reconnect", status: "done", date: "2026-12-07", title: "MQTT-Schonfrist begrenzt: Neuverbindungen starten sie höchstens alle 10 min neu – Verbindungsalarme bleiben nicht dauerhaft aus" },
  { id: "mqtt-callback-api", status: "done", date: "2026-12-07", title: "MQTT-Bibliothek: Verbindungs-Callbacks ausdrücklich auf CallbackAPIVersion 2 umgestellt" },
  { id: "alarm-restart-close", status: "done", date: "2026-12-07", title: "Alarm-Historie: beim Neustart offene Alarme werden als „behoben (Neustart)“ abgeschlossen" },
  { id: "smartshunt-ttg-charging", status: "done", date: "2026-12-07", title: "SmartShunt-Restlaufzeit nur beim Entladen, beim Laden leer statt alter Wert" },
  { id: "diagnose-mqtt-age", status: "done", date: "2026-12-07", title: "Diagnose: Alter der letzten MQTT-Werte je Gerät (aktuell/veraltet)" },
  { id: "device-utilization", status: "done", date: "2026-12-07", title: "Auslastung je Gerät pro Tag/Monat mit Hinweisen zu Abregelung, Unter- und Nullertrag" },
  { id: "util-hint-timeline", status: "done", date: "2026-12-09", title: "Hinweis-Verlauf je Gerät im Monat: Tage mit Abregelung/schwachem Ertrag, Klick öffnet den Tag" },
  { id: "preview-index", status: "done", date: "2026-12-07", title: "Übersichtsseite aller Vorschauseiten (/vorschau)" },
  { id: "docs-sync-v171", status: "done", date: "2026-12-14", title: "Doku an v1.7.1 angeglichen: CT 220, InfluxDB-Org „Solar Lokal“, Proxmox-Anleitung wiederhergestellt" },
  { id: "trucki-control-test", status: "planned", date: "Anlage", title: "Trucki-Steuerbefehle an der Anlage testen (Readonly aus) und REBOOTOVR-Payload prüfen" },
  { id: "ahoy-night-alarm", status: "planned", date: "Anlage", title: "AhoyDTU nachts nicht erreichbar: nächtlichen Alarm „nicht erreichbar“ klären, ggf. Nachtmodus" },
  { id: "gap-2026-12-10", status: "planned", date: "Anlage", title: "Datenlücke 10.12.2026 (ca. 08:08–18:41 Uhr, keine Influx-Werte) per Logs klären" },
  { id: "potential-improvements", status: "planned", date: "Fortlaufend", title: "Bestätigte potenzielle Verbesserungen priorisiert abarbeiten" },
];

export const ROADMAP_GROUPS = [
  { key: "done", title: "Erledigt", color: "#10B981" },
  { key: "wip", title: "In Arbeit", color: "#06B6D4" },
  { key: "planned", title: "Geplant", color: "#8C92AC" },
];

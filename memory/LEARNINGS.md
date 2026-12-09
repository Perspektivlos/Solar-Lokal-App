# Wissensspeicher – HauckLab · Solar'Projekt

Gesammelte Erkenntnisse für künftige Sessions (vom Nutzer ausdrücklich gewünscht: „Speichere dein Wissen für dich …").

## Nutzer & Zusammenarbeit
- **Arbeitsregeln (30.11.2026, Nutzer):**
  - Ungenutzte Reste (Dateien, Komponenten, Exporte, CSS-Klassen, Texte, Testartefakte) sind Müll und werden gelöscht. Vor dem Löschen alle Fundstellen prüfen (Imports, Texte in Doku/Intro-Karten, Tests, Backend-Felder, die nur dafür berechnet werden).
  - Nach jeder Änderung an der Oberfläche: Handy-Ansicht (390 px) nachschleifen – kein horizontales Scrollen, keine abgeschnittenen Einheiten, möglichst einzeilige Beschriftungen.
  - Nach UI-Änderungen `python tests/run_ui_regressions.py` laufen lassen (Playwright + Chromium in eigener venv, z. B. /root/pwenv; Browser via `PLAYWRIGHT_BROWSERS_PATH`); veraltete Erwartungen im Skript anpassen, echte Fehler in der App beheben. Skripte schreiben keine Artefakte.
  - Prüfskripte müssen tageszeitunabhängig sein (nachts PV = 0).
- **PFLICHT – Doku-Abschluss nach JEDER Änderung (Nutzer 09.12.2026: „lernen, speichern, anwenden“):** Vor `finish` immer alle fünf Stellen auf den ausgelieferten Stand bringen und prüfen:
  1. `backend/routes.py` → `DEFAULT_ROADMAP` (einzige Quelle; neue Punkte mit `id`, `status`, ISO-`date`). Geänderte Standardtexte: alte Fassung in `LEGACY_DEFAULTS` nur nötig für Altbestände ohne `shipped`. Nach dem Ändern `GET /api/roadmap` aufrufen und prüfen, dass die Punkte ankommen (Doku zeigt die gespeicherte Kopie!).
  2. `frontend/src/lib/appmeta.js` → `APP_VERSION` erhöhen (löst „Was ist neu?“ aus).
  3. Anleitung in `pages/Docs.jsx` (`GuideView`): Bedienung, Geräte, Alarme, Daten, Setup – Zahlen (Dashboards, Fristen, Tage) gegen den Code prüfen.
  4. Projektbericht `pages/Report.jsx`: `TIMELINE` (Meilenstein + `ids`), `ADDED_INFO`, `REPLACED`/`REMOVED`, `LEARNINGS`, `DEVICES`/`BUILDING_BLOCKS`; neue Vorschau-Grafiken in `components/MiniMock.jsx`.
  5. `/app/memory`: PRD (Stand + Nächster Einstieg), CHANGELOG, ROADMAP, ggf. LEARNINGS.
- **Roadmap-Abgleich (09.12.2026):** Die Roadmap wird lokal in `db.roadmap` gespeichert; früher nur beim ersten Start befüllt → Updates kamen nie an. Jetzt `merge_roadmap()` bei jedem `GET /api/roadmap`: neue Standardpunkte ergänzen, unveränderte (= gleich `shipped`) nachziehen, vom Nutzer bearbeitete/gelöschte behalten; `shipped` = zuletzt ausgelieferte Standardfassung.
- Sprache: ausschließlich Deutsch, kurz und klar; Nutzer arbeitet viel mit visuellen Edits (Kommentar an einem Element).
- Visuelle Edits oft mehrdeutig („verschiebe es …", „fehl platziert") → kurz per Rückfrage klären (2–3 Optionen), dann direkt umsetzen.
- Nutzer mag ausgewogene, symmetrische Layouts: gleiche Randabstände, nichts „in die Ecke gepresst", gleiche Abstände zwischen Reihen.
- Stilrichtung zuletzt: „schlicht und reduziert" – weniger Glow, mehr Luft, ruhige Typografie, Fokus auf das Wesentliche.
- Abgelehnt (NIE wieder vorschlagen): 48h-PV-Prognose, Watt-Labels auf Energiefluss-Linien, CSV-Export, **Alarm-Ton / akustische Alarm-Hinweise** (30.10.2026 ausdrücklich: „Kein Alarm-Ton Hinweis!").
- Kein Login (lokales Heimnetz). Demo-Modus Standard.

## Seitenaufbau (Stand 30.10.2026)
- Dashboard: Geräte-Karten → Energiefluss → Kennzahlen. (Tagesverlauf NICHT mehr hier.)
- Verlauf (Stand 30.11.2026): Live-Zeitfenster oder Kalendertag (Tageswahl, Vergleich, Spitzentag, Druck `/verlauf-druck`). Sonnen-Tagesverlauf auf Nutzerwunsch entfernt (Komponente gelöscht).
- Diagnose: Überblick → StatusBanner → Titel + Selbst-Test-Knopf → Geräte-Details-Leiste → Selbst-Test-Kachel → Rohdaten → Alarm-Historie.
- Doku (`/doku`): Roadmap (editierbar) + Anleitung + Link „Projektbericht".
- Bericht (`/bericht`, `/report-preview`): „Hinzugefügt" + Zeitachse automatisch aus Roadmap; Druck/PDF hell & dunkel.

- Geräte: Kartentexte + nutzbare Akku-kWh stehen in der jeweiligen Gerätekachel (keine eigene „Anlage & Anzeige"-Kachel mehr – vom Nutzer verworfen).
- Akku: „6× Power Queen 100 Ah", Spannung ~51,6 V (48-V-System). Nutzbare kWh in der App = 9,6 (Platzhalter!). Echte Kapazität hängt von der Modulspannung ab – beim Nutzer nachfragen, nicht raten.
- Selbst-Test-Verlauf speichert NUR manuelle Läufe (Nutzerwunsch, kein Hintergrund-Test), max. 50 Läufe.
- Verlauf: Die freigegebene Energie-Analyse ist unter `/verlauf` übernommen; `/verlauf-preview` leitet dorthin weiter. Kanalfarben: PV #F59E0B, Haus #F43F5E, Akku #22D3EE, Netz #818CF8, Einspeisung #10B981.
- Demo-Modus: Gerätezähler (`yield_day`/`yield_today`) sind deterministische kumulative Tageswerte; die Hauptbilanz `/api/today` bleibt eine separate zeitgewichtete Messintegration.

## Energiefluss-Geometrie (EnergyFlow.jsx, Landscape viewBox 1060×420, Knoten 205×82)
- Detail: Hoymiles (130,72) + Victron (365,72) nebeneinander oben links; Netz (160,315); Haus (530,250); Batterie (900,105); Sun-2000 (900,315).
- Kompakt: PV (130,72); restliche wie Detail.
- Mobil-Hochformat (viewBox 480×640): PV (118,75) / Batterie (362,75); Haus (240,320); Netz (118,565) / Sun-2000 (362,565).
- Kanten sind gerade Linien Mitte→Mitte (`edge()`): beim Umstellen prüfen, dass Linien keine anderen Knoten schneiden.

## Technische Stolpersteine
- Shell-Edits per python/heredoc in /app können gelegentlich blockiert sein → `search_replace`/`create_file` nutzen.
- Externe URL-Aufrufe aus Python (urllib) liefern 403 (Bot-Schutz) → für Daten-Pflege `http://localhost:8001/api/...` nutzen.
- Roadmap-PUT speichert nur id/title/status/date (kein completed_at).
- Print-CSS: Tailwind-Opazitätsklassen per escaped Selektor überschreiben (`.text-white\/50`); `print-color-adjust: exact` für dunkles PDF.
- Recharts-Tooltip-Wrapper tauchen in Overflow-Checks auf – kein echter Seiten-Overflow.
- SVG-`<text>` mit Pfeil + Ziffern direkt hintereinander („↑06:06") rendert in Chromium nur den Pfeil (Ziffern Breite 0) → Leerzeichen dazwischen oder HTML + lucide-Icons verwenden.
- Feine SVG-Texte (viewBox 600 breit) werden auf dem Handy winzig → lesbare Werte/Labels lieber als HTML mit %-Positionen (siehe `SunBar` in SunTimeline.jsx).

## Ideen für später
- Erledigt-Datum beim Abhaken automatisch setzen (Zeitachse wird genauer).
- Notizen/Beschreibung je Roadmap-Punkt → fließt in Bericht.
- Selbst-Test-Verlauf speichern.
- (Erledigt 30.10.: Doku/Anleitung druckbar, Akku-Rechner, System-Zeile in der Fußleiste.)

## Verbindliche Arbeitsweise & Zukunft (05.11.2026)
- Neue Planungen immer als neuen datierten Abschnitt ergänzen; frühere Planungen nie vollständig überschreiben.
- Nach bestätigter Planung werden neue Funktionen und Optimierungen zuerst nach dem **Preview-Prinzip** umgesetzt. Die Hauptansicht bleibt bis zur ausdrücklichen Nutzerfreigabe bestehen.
- Reihenfolge: Plan/Freigabe → getrennte Vorschau → Tests → Nutzerabnahme → gezielte Übernahme → Vorschaupfad bereinigen/weiterleiten.
- Nach jeder Übernahme die gesamte betroffene App-Dokumentation pflegen: sichtbare Texte, Informationen, Anleitungen, technische Details, Roadmap, Projektbericht und Beschreibungen.
- Zukunft P1: InfluxDB-Datenmodell und Grafana-Dashboards mit realen Feldern/Einheiten neu abstimmen und vollständig funktionsfertig testen.
- Zukunft P2: Hersteller-Handbücher passend zu den Gerätebereichen hinzufügen.
- Fortlaufend: bestätigte potenzielle Verbesserungen priorisiert und einzeln per Preview abarbeiten.

## Trucki-MQTT-Präfix (06.12.2026)
- Die echte Anlage sendet `trucki/…` in Kleinschreibung. Die frühere Annahme „laut Handbuch immer `TRUCKI/`" war falsch. Präfix daher nie fest auf eine Schreibweise festlegen: alle Varianten abonnieren und ohne Groß-/Kleinschreibung erkennen (`TRUCKI_TOPIC_VARIANTS`, `trucki_prefix()`).
- Trucki „Readonly" an → OVR-Steuerbefehle der App wirken nicht.

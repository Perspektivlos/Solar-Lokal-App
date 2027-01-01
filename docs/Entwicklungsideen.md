# Solar-Lokal-App · Entwicklungsideen

**Empfehlung für den Einstieg** — Auf dem Handy soll ein Tipp auf einen auffälligen Energiefluss drei Fragen beantworten. Woher kommt der Wert? Wie aktuell ist er? Was kann ich jetzt prüfen?

Die Reihenfolge ist ein Vorschlag. Die [bestehende Roadmap](../memory/ROADMAP.md) bleibt maßgeblich für bisherige Entscheidungen. Grundlage sind der [Anlagenaufbau](../PROJEKT.md), die [Mess- und Steuerregeln](../.github/solar-lokal-energy-invariants.md) und die [App-Anleitung](../frontend/src/pages/Docs.jsx). Die reale Installation wurde nicht geprüft.

## 1 · Zuerst umsetzen

| Nr. | Idee | Woran man den Nutzen erkennt |
|---|---|---|
| 01 | **Messwertdetails** auf Dashboard, Geräteseite und im Verlauf aus einer gemeinsamen Komponente anzeigen. Quelle, Einheit, Zeitstempel und Qualität aus dem Backend übernehmen. | Bei fehlendem SUN-Messwert steht „Messwert fehlt“. Gemessene 0 W bleiben 0 W. Der Sollwert erscheint separat. |
| 02 | **Interaktives Anlagenbild** mit zwei getrennten PV-Pfaden. Auf dem Handy die Pfade untereinander zeigen. Kleine Protonen mit Richtung für Daten. | Ein Tipp auf den SUN öffnet seine Messwertdetails. Bei Datenlücken pausiert das Proton. Symbole und Text bleiben ohne Farberkennung verständlich. |
| 03 | **Direkthilfe** aus der betroffenen Gerätekarte öffnen. Die vorhandene Anleitung um verlinkbare Abschnitte ergänzen. | „SUN offline“ führt direkt zur passenden Prüffolge. Zurück führt wieder zur ursprünglichen Karte. |
| 04 | **Nachimport automatisch nachrechnen**. Betroffene lokale Kalendertage für `device_days` ermitteln und neu aggregieren. | Derselbe Import zweimal ergibt identische Tages- und Monatswerte. Tests decken Tage mit 23 und 25 Stunden ab. |
| 05 | **Roadmap bereinigen**. Widersprüche zwischen aktuellen Entscheidungen und älteren offenen Kästchen kennzeichnen. | Energiekosten, Push und bereits beschriebene Auslastungsfunktionen erscheinen nicht versehentlich als neue Aufträge. |

**Erste Abnahme für 01–03** — Mit lokalen Testdaten nacheinander 320 W, einen fehlenden Messwert bei weiter vorhandenem Sollwert und gemessene 0 W darstellen. Auf 360 px Breite müssen Zahl, Pfeil, Diagnose und Hilfe jeweils zusammenpassen. Kein Test sendet Gerätebefehle.

## 2 · Fähigkeiten und Automatisierungen

| Nr. | Idee | Prüfkriterium |
|---|---|---|
| 06 | **Tagesrückblick** mit größter Bezugsspitze, Batterieverlauf und längster Datenlücke automatisch erstellen. | Jeder Hinweis öffnet den passenden Zeitraum im Verlauf. Unvollständige Tage sind gekennzeichnet. |
| 07 | **Ertragsabweichungen** je AhoyDTU-Kanal und MPPT gegen die eigene Historie zur gleichen Tageszeit prüfen. | Abschattung und unterschiedliche Ausrichtungen lassen sich je Kanal vermerken. Bei geringer Datenbasis entfällt die Bewertung. |
| 08 | **Störungen bündeln**. Gleichzeitige Ausfälle am selben Datenweg in der Alarmhistorie gruppieren. | Ein simulierter MQTT-Ausfall zeigt ein gemeinsames Ereignis mit betroffenen Geräten. Die Ursache bleibt bis zur Bestätigung als Vermutung markiert. |
| 09 | **Lokaler Systemcheck** für Datenalter, Speicherplatz, letzte erfolgreiche Sicherung und Datenbankzugriff. | Eine nicht verfügbare Backup-Auskunft erscheint als „unbekannt“. Die Prüfung löst keine Wiederherstellung aus. |
| 10 | **Ansicht für Wanddisplay** mit großen Zahlen, ruhigem Nachtmodus und frei wählbaren Gerätefavoriten. | Die Ansicht bleibt im Lesemodus und zeigt einen Verbindungsabbruch auch aus der Entfernung deutlich an. |

## 3 · Steuerung schrittweise erweitern

1. **Regelvorschau** — Einen aufgezeichneten Tag abspielen. Für jede vorgeschlagene Aktion Zeitpunkt, Auslöser, Sperrgrund und betroffene Messwerte anzeigen. Die Simulation hat keinen Zugriff auf den MQTT-Schreibweg. Historische Daten allein belegen keine erzielte Einsparung.
2. **Profile vergleichen** — „Normalbetrieb“, „Reserve erhalten“ und „Wartung“ als Entwürfe gegenüberstellen. Vor dem Anwenden die Unterschiede zur aktuellen Konfiguration zeigen. Grenzwerte nur aus geprüfter Anlagenkonfiguration übernehmen.
3. **Zeitlich begrenzte Eingriffe** — Vor einem realen Befehl aktuelle Gerätefreigabe, Schreibrechte, Datenalter und konkurrierende Regler prüfen. Bei unklarer Rücknahme nach einem Neustart den Eingriff sperren. Befehl, Rückmeldung und gemessene Wirkung getrennt protokollieren.
4. **Überschussverbraucher** — Optional einen geeigneten schaltbaren Verbraucher einbinden. Zuerst nur Einschaltfenster vorschlagen. Mindestlaufzeit, Hysterese, manuelle Sperre und Wechselwirkung mit der Nulleinspeisung in einer Simulation prüfen.

**Freigabegrenze** — Trucki ist laut Roadmap zuletzt im Lesemodus dokumentiert. Vor realer Steuerung den aktuellen Zustand vor Ort bestätigen. SmartShunt bleibt eine reine Messquelle. Bei fehlenden Pflichtwerten keine neuen automatischen Befehle senden. Geräteinterne Schutzfunktionen bleiben unabhängig.

## 4 · Ausstattung nach konkretem Bedarf

| Offene Frage | Option | Vor einer Anschaffung prüfen |
|---|---|---|
| Warum liefert ein PV-Pfad weniger? | Lokaler Einstrahlungs- und Modultemperatursensor | Reichen Kanalhistorie und dokumentierte Verschattung bereits aus? |
| Wie viel Energie nutzt ein einzelner Verbraucher? | Lokaler Zwischenzähler mit lesbarer Schnittstelle | Messbereich, Eignung für die Last und vorhandene Messpunkte prüfen lassen. |
| Warum fehlen nach Stromausfällen Daten? | USV mit lokal auslesbarem Status für Host und Netzwerk | Ereignisprotokolle auswerten und tatsächliche Leistungsaufnahme erfassen. |
| Welches Gerät gehört zu welcher Anzeige? | QR-Etiketten mit lokalen Links zum Gerätepass | Links ohne Zugangsdaten erzeugen und bei gesperrtem Zugriff testen. |

## 5 · App-Anleitung und Anlagenhandbuch

Die App erklärt die Bedienung. Das Anlagenhandbuch dokumentiert den tatsächlichen Aufbau. Beide verwenden dieselben Gerätebezeichnungen. Die Druckfassung enthält Versionsstand und Prüfdatum, sobald diese bekannt sind.

### Schnellstart für die bestehende App

1. **Dashboard** öffnen und zuerst auf Offline-Hinweise achten. Leistung in W beschreibt den Moment, Energie in kWh einen Zeitraum.
2. Unter **Geräte** die betroffene Quelle suchen. Für den Ladezustand den SmartShunt prüfen, für den Netzfluss den Shelly Pro 3EM.
3. Im **Verlauf** denselben Zeitraum für PV, Batterie und Netz vergleichen. Eine Datenlücke erlaubt keine Aussage über die tatsächliche Leistung.
4. Bei Auffälligkeiten **Diagnose** öffnen und Gerät, Uhrzeit und Meldung festhalten. Über die Versionsnummer in der Fußleiste die Anleitung öffnen.

### Geräteverzeichnis als Ausgangspunkt

| Bereich laut Projektbeschreibung | Im Handbuch ergänzen |
|---|---|
| PV direkt ins Haus über Hoymiles HM-1500 und AhoyDTU | Modulbelegung CH1–CH4, Ausrichtung, Verschattung |
| PV zum Akku über zwei Victron SmartSolar MPPT 150/35 | Stringzuordnung, Geräteinstanzen und Messpunkte |
| Sechs Power-Queen-Akkus in 2S3P, nominal 15,36 kWh, SmartShunt IP65 300 A | Geprüfter Bestandsplan, Batteriepositionen, Messgrenzen und Wartungsnachweise |
| Lumentree SUN-2000G2-H und Trucki2Shelly | Regelmodus, Schreibfreigaben, Rückmeldungen und Zuständigkeit der Regler |
| Shelly Pro 3EM am Netzanschluss | Phasenzuordnung und Vorzeichen anhand eines bekannten Bezugsfalls dokumentieren |
| Proxmox, Venus OS, Mosquitto, InfluxDB, Grafana und App | Datenwege, Dienstabhängigkeiten, Sicherungsorte und letzter geprüfter Wiederanlauf |

**Beispiel für die Direkthilfe „SUN zeigt keinen Wert“**

Prüfe zuerst, ob auch Shelly und SmartShunt veraltete Werte melden. Falls ja, beginne mit dem gemeinsamen Datenweg. Falls nur der SUN betroffen ist, prüfe in der Diagnose die letzte Trucki-Meldung und den Zeitpunkt von `ACDISPLAY`. Ein vorhandenes `ACSETPOINT` beschreibt die Vorgabe. Die tatsächliche AC-Leistung bleibt ohne Messung unbekannt.

**Noch vor Ort zu ergänzen** — Freigegebener Stromlaufplan, Schutz- und Trennstellen, Herstellerunterlagen, fachlich geprüfte Notfallanweisung und Wartungsprotokoll. Zugangsdaten gehören nicht in die Druckfassung.

## 6 · OpenAI Developers für die Entwicklung

Projektregeln über [AGENTS.md für Codex](https://learn.chatgpt.com/docs/agent-configuration/agents-md) zugänglich machen. Auf die vorhandenen Energieinvarianten verweisen und je Bereich die passenden Testbefehle hinterlegen. Als ersten Auftrag die drei SUN-Testfälle aus Abschnitt 1 mit synthetischen Daten prüfen lassen. Der lokale Anlagenbetrieb benötigt dafür keine OpenAI-Anbindung.

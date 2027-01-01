# Solar Lokal · Prüfbericht zum Entwicklungsstand v1.7.1

Die Nummern beziehen sich auf die [Roadmap](https://chatgpt.com/space/page_dafcf2e92ab4819198a644b8acc57ff1). Geprüft wurde der lokale Arbeitsstand. Es wurde kein Update auf die Anlage übertragen.

## Prüfumfang

| Aufgabe | Nachweis | Grenze der Prüfung |
| --- | --- | --- |
| 1.1 Messwerte | Frontend-Tests zu Leistung und Flussdetails, Backend-Tests zu MQTT-Alter, fehlenden Phasen und SUN-Istwert | Kein gleichzeitiger Vergleich mit Geräteanzeigen |
| 1.2 Tagesgrenzen | Berliner Zeitwechsel mit 23 und 25 Stunden im Regressionstest | Keine Langzeitmessung am Standort |
| 1.3 Import | Verspätete Werte und wiederholte Tagesberechnung ohne doppelte Monatssumme | Testdaten |
| 1.4 Roadmap | Eigene Änderungen, ähnliche Titel und leere Liste geprüft | Keine Nutzerdaten geändert |
| 2.1 Energiefluss | Komponentenprüfung von Messalter, Null und fehlender Leistung | Keine optische Abnahme an jeder Bildschirmgröße |
| 2.2 Alarmhilfe | Simulierter Ahoy-Alarm auf 360 px, Enter, Escape und Fokus zurück zum Auslöser | Chromium |
| 2.3 Wanddisplay | Nachtansicht gespeichert und unterbrochene Live-Verbindung im Browser angezeigt | Kein Langzeittest am Wandgerät |
| 3.1 Tagesauswertung | Tagesbericht und Verlauf mit Testdaten geprüft | Standortdaten fehlen |
| 3.2 Diagnose | Systemcheck, Sicherungsmarker und MQTT-Gruppe mit Einzelmeldungen geprüft | Kein Restore durchgeführt |
| 3.3 Quellenvergleich | Mindestzahl der Vergleichstage sowie fehlende, alte und echte Nullwerte geprüft | Neue Kanalhistorie muss erst anwachsen |
| 3.4 Regeln | Berechnung, Begrenzung, Messalter und Sperren im Test | Keine Prüfung der realen Grenzwerte |
| 3.5 Ollama | Simulierte Modellliste, Antwort, Ausfall, Abschalten während der Anfrage und erneutes Einschalten | Kein echter Modellserver |
| 4.1 Simulation | Gerätewege dokumentiert und historischer Durchlauf ohne HTTP- oder MQTT-Befehl getestet | Firmware und Zuordnung vor Ort offen |
| 4.2 Profile | Normalbetrieb, Reserve, Wartung, Verwerfen und bestätigte Serverwerte geprüft | Assistenz unterstützt derzeit nur zwei Limit-Aktionen |
| 4.3 Versand | Einzelverwendung, Moduswechsel, Messwertänderung, Ablauf, Neustart, Rücknahme und 0 W geprüft | Versand an simulierte Schnittstellen. Echte Rücklesung fehlt |
| 4.4 Zeitfenster | Mindestlaufzeit, Datenlücke, manuelle Sperre und manueller SUN-Betrieb geprüft | Verbraucher und Zwischenzähler vor Ort prüfen |
| 5.1–5.2 Anleitung | Schnellstart und neun Pässe in der App, getrennte MPPT-Instanzen und Status je unterstützter Aktion | Softwarezuordnungen sind kein geprüfter Schaltplan |
| 5.3 Druck | A4-Testausgabe mit sieben gefüllten Seiten, Versionsstand, Wartung, Wiederanlauf, neun Verweisen und Prüfung auf das Demo-Passwort | Seitenzahl hängt von Daten und Druckeinstellungen ab |
| 5.4 QR | Neun QR-Codes aus browsergerenderten Bildern dekodiert und Ziel sowie Fokus geprüft. Test mit Benutzerinfo, Suchparametern und Fragment | Kein physischer Scan aus einem Ausdruck im Heimnetz |

## Testumgebung

- 123 ausgewählte Backend-Tests bestanden. Lokaler FastAPI-Testserver im Demomodus mit deaktivierten Hintergrunddiensten und In-Memory-Datenbank. Für zwei ältere Energietests wurde die in Mongomock fehlende MongoDB-Operation `$substrBytes` ausschließlich im Testprozess für die ersten zehn Bytes eines ISO-Zeitstempels ergänzt.
- 15 Frontend-Tests in fünf Testsuiten bestanden. Produktionsbuild mit `npm run build` erfolgreich.
- Browserprüfung am lokalen Build mit Chromium und 360 × 800 CSS-Pixeln. Zusätzlich Steuerung, Diagnose, Integrationen und Tagesansicht für den 25.10.2026 mit Simulation geöffnet. Die QR-Codes der Testausgabe zeigen auf einen temporären Testserver. Für die Anlage den Ausdruck an der tatsächlichen Heimnetzadresse erzeugen.

## Vor der Live-Abnahme

1. Anhand der Bestandspläne PV-Pfade, MPPT-Instanzen, Shunt, Stromrichtung und Firmware dokumentieren. Soll- und Istwert je Gerät vergleichen.
2. Aktuelle Sicherung getrennt wiederherstellen und Datenstand kontrollieren. Assistenz vor dem Wiederanschluss auf „Nur Empfehlungen“ belassen.
3. Vom Mobilgerät im Heimnetz alle neun QR-Ziele aus dem neuen Ausdruck öffnen. KI im Heimnetz mit lokalem Modell ohne Internetverbindung prüfen.
4. Schreibrechte, zweite Regler und Rücknahme je Gerät nach [Assistenz-Anleitung](Assistenz.md) prüfen. Freigaben erst nach erfolgreicher Einzelprüfung hinterlegen. Die bestehenden Direktbefehle sind von der Assistenz unabhängig.

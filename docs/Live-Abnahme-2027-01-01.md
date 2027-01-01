# Technische Live-Abnahme · 1. Januar 2027

Prüffenster ab 06:30 Uhr Europe/Berlin. Die Solar-App unter http://192.168.0.210 meldete Live-Betrieb. Alle Anlagenabfragen erfolgten per GET. Keine Einstellungen, Grenzwerte, Schaltzustände oder Freigaben geändert. Keine Dienste neu gestartet.

**Ergebnis der Teilabnahme** · Datenerfassung läuft. Die Gesamtfreigabe bleibt offen. Der Server liefert eine ältere Oberfläche aus. Die aktive Trucki-Nulleinspeisung und die fehlenden Gerätefreigaben schließen einen Assistenzversand derzeit aus.

## 1 · Messwerte und Tagesgrenzen

Am 31.12.2026 lagen 4.933 Datensätze für den 24-Stunden-Tag vor, davon null Demozeilen. Alle 19 gemeinsamen kWh-Felder von Tages- und Verlaufs-API stimmten überein. Das prüft die Konsistenz der Berechnung. Die physikalische Vollständigkeit der Messreihe ist damit nicht belegt.

| Kennzahl | Dashboard und Verlauf |
| --- | ---: |
| PV gesamt | 3,238 kWh |
| MPPT DC | 3,238 kWh |
| PV AC | 0,000 kWh |
| Hausverbrauch | 8,862 kWh |
| Netzbezug | 7,942 kWh |
| Einspeisung | 0,000 kWh |
| SUN AC | 0,919 kWh |

Für 319 Messpunkte fehlte ein gültiger ACDISPLAY-Wert. Ein SmartShunt-Status war nicht aktuell. Den AC-Tageswert des Hoymiles mit einem bestätigten Tagesbetrieb abgleichen. Kein Import in die Live-Datenbank. Zeitwechsel und wiederholter Import sind im [Softwareprüfbericht](Abnahme-Phasen-1-5.md) abgedeckt.

## 2 · Auslieferung und Anzeige

Live wird main.cc78aae8.js ausgeliefert. Im Browser fehlten Einzelbestätigung, Ollama, Systemcheck und Gerätepässe. Das Wanddisplay blieb beim Aufruf leer. Beide Fassungen zeigen v1.7.1 an. Der lokale Prüfbuild main.e9a02ecd.js wurde ausschließlich in einem isolierten Browser mit den lesenden Live-API-Antworten verbunden. Dort erschienen beide gesperrten Modusfelder, Diagnose, Integrationen und Wanddisplay. Der simulierte Ausfall der Live-Abfrage war sichtbar. Der Test unterbrach keine Anlage.

Vor Freigabe den bestehenden Webstand sichern, die zugehörigen Frontend-Dateien kontrolliert bereitstellen und alle fünf Browserpfade ohne lokale Dateiersetzung erneut prüfen. SSH-Zugang zum App-Host wurde abgewiesen. Die Identität des Proxmox-Hosts konnte mit den lokal bekannten Hostschlüsseln nicht bestätigt werden.

## 3 · Analyse und Infrastruktur

MongoDB erreichbar, MQTT und InfluxDB verbunden. Poller-Zähler stieg von 5 auf 13. Stichproben des Messalters lagen bei 4 bis 12 Sekunden. 9,38 GiB frei auf dem App-Laufwerk. Keine aktiven Alarme bei der Abfrage. Kein bestätigter Sicherungszeitpunkt. Für die sechs Quellen gab es zur Prüfzeit noch keine vergleichbaren Stunden. Ollama war aus, Host und Modell leer. Keine KI-Verbindung angestoßen.

### Nachprüfung der KI-Verbindung ab 06:43 Uhr

Vom Prüfcomputer aus antwortete Ollama 0.40.25 unter 192.168.0.205:11434. Die Modellliste enthielt qwen3.8:27b (Q4_K_M, 17,74 GB). Der direkte Chat mit synthetischen Testdaten erreichte nach 120 Sekunden das Zeitlimit. Bei den Stichproben meldete /api/ps kein geladenes Modell. Die Ursache ist ungeklärt.

Mit der lokalen Backend-Implementierung, synthetischem Messpunkt und separater In-Memory-Konfiguration bestand die Modellprüfung. Die Erklärung lief nach 45,3 Sekunden in den Fehlerpfad (HTTP 503 der Solar-App). Die Regel blieb identisch. Nach Ausschalten in der Testkopie wurde die alte Anfrageversion mit HTTP 409 abgewiesen. Die Live-App blieb ausgeschaltet und unkonfiguriert. Für die Abnahme fehlen eine erfolgreiche Textantwort und der Nachweis vom Solar-Server selbst.

Der Betreiber hat noch keinen Speicherort für Sicherung und Bestandsplan festgelegt. Kein Wiederherstellungstest durchgeführt.

## 4 · Messgeräte und Steuerung

| Quelle | Live-Nachweis | Offene Abnahme |
| --- | --- | --- |
| Trucki/SUN | Direktstatus und Live-API meldeten 52 V, 28 °C, 100 W Sollwert und 100 W Maximum. ACDISPLAY lag bei Stichproben zwischen 100,5 und 100,8 W. ZEPC aktiv, Netzziel 5 W, Minimum 45 W. | Firmware, Schreibrechte und Regelkonflikt prüfen. Messabweichung vor Ort klären. Keine automatische Toleranz eingeführt. |
| Hoymiles/Ahoy | Nachtstatus, Gerät offline. Direkte Leseabfragen liefen ins Zeitlimit. | Erreichbarkeit, Firmware, AC-Leistung und die vier DC-Kanäle bei Tageslicht prüfen. Fehlender Wert ist kein bestätigter Nullwert. |
| Shelly Pro 3EM | Direktabfrage SPEM-003CEBEU, Firmware 2.2.2. Gespeicherte Erkennung vom 22.12.2026 meldete 2.1.1. Phasensumme im Live-Sample 269,2 W wie Gesamtwert. | Gespeicherten Stand nach autorisierter Geräteerkennung aktualisieren. |
| Victron 288 und 289 | Beide SmartSolar Charger MPPT 150/35, Firmware-Rohwert 372 je Gerät. Beide nachts 0 W. | Physische String-Zuordnung je Gerät und Tagesleistung prüfen. |
| SmartShunt 290 | SmartShunt IP65 300A, Firmware-Rohwert 1056. Aktuell, 52 V, −78 W, 46,5 % SoC bei erster Abfrage. | Abgleich mit Anzeige und Einbaurichtung. |

Beide Assistenzgeräte meldeten ready=false und enabled=false. Die Simulation des 31.12. sperrte alle 4.933 Fälle wegen fehlender historischer Prüffelder. Am 01.01. waren bei der Abfrage alle 1.362 Fälle gesperrt. Die historische Meldung „Netzmessung fehlt“ kann durch fehlende Qualitätsmerkmale entstehen und beweist keinen Zählerausfall. Aktives ZEPC bleibt unverändert. Kein Schreibtest, keine Rücknahme. Vor jedem einzelnen Befehl einschließlich einer Rücknahme ist die ausdrückliche Bestätigung des Betreibers erforderlich.

## 5 · Dokumentation und Wiederanlauf

Die [achtseitige Prüffassung](Solar-Anlagenhandbuch-Prueffassung.pdf) enthält Live-Status und neun QR-Verweise. Alle neun Codes wurden digital aus der lokalen Prüfansicht dekodiert und der Zielfokus geprüft. Die Links führen auf die Anlagenadresse. Erst nach Aktualisierung der Serveroberfläche können sie dort die einzelnen Pässe öffnen. Noch keine endgültigen Etiketten drucken.

Bestandsplan und Sicherungsdatei lagen nicht vor. Die Leitungszuordnung, eine isolierte Wiederherstellung ohne Gerätezugriff und ein tatsächlicher Scan im Heimnetz bleiben offen. Erst danach die erneute Abnahme dokumentieren.

# Einheitliche Gerätekennzahlen im Solar-Leitstand

Der Energiefluss erhält wieder direkt erkennbare Leistungs- und Peak-Informationen an den angeschlossenen Geräten.
Die Gerätekarten verwenden ein einheitliches Format aus aktueller Leistung in Watt und einer passenden Prozentkennzahl.

## Who it's for

Für Betreiber der lokalen Solaranlage, die auf einen Blick erkennen möchten, wie viel jedes Gerät aktuell leistet, welche Nenn- beziehungsweise Peak-Leistung hinterlegt ist und wie stark das Gerät relativ dazu ausgelastet ist.

## Core features and experience

- An jedem geeigneten Gerät im Energiefluss werden drei Werte angezeigt:
  - aktuelle Leistung in Watt,
  - hinterlegte Peak- oder Nennleistung in Watt,
  - daraus berechnete Auslastung in Prozent.
- Die Geräteinformationen erscheinen wieder unmittelbar am jeweiligen Gerät und nicht nur in separaten Detailbereichen.
- Alle passenden Gerätekarten übernehmen das kompakte, einheitliche Muster „W & %“:
  - Hoymiles und Victron: aktuelle Leistung und Anteil an der jeweiligen Peak-Leistung,
  - Akku beziehungsweise Trucki/SUN-2000: aktuelle Leistung und SoC,
  - Netz/Shelly: aktuelle Leistung und ein sinnvoller Richtungs- beziehungsweise Bezugsanteil, sofern die vorhandenen Messwerte eine belastbare Prozentangabe ermöglichen.
- Positive und negative Leistungsrichtungen bleiben fachlich lesbar, insbesondere Laden/Entladen und Bezug/Einspeisung.
- Fehlende oder nicht konfigurierte Peak-Werte werden als „–“ dargestellt; es werden keine Prozentwerte erfunden.
- Die vorhandenen Gerätefarben und die etablierte Leitstand-Sprache bleiben unverändert.

## User flow

1. Der Betreiber öffnet das Dashboard.
2. Im Energiefluss sieht er an jedem geeigneten Gerät Live-Leistung, Peak-Leistung und aktuelle Auslastung.
3. In den Gerätekarten findet er dieselben Informationen in einem einheitlichen „W & %“-Muster wieder.
4. Bei Akku und Netz wird die Prozentangabe an die fachlich passende Bedeutung angepasst, statt eine PV-Auslastung vorzutäuschen.
5. Ist ein Peak-Wert nicht verfügbar, bleibt die Live-Leistung sichtbar und die fehlende Vergleichsgröße wird eindeutig mit „–“ gekennzeichnet.

## UI/UX feel

- Dunkler SCADA-Leitstand mit den bestehenden Kanal-Farben und ohne neue Stilrichtung.
- Leistungswert und Prozentwert besitzen dieselbe visuelle Hierarchie wie bei Hoymiles.
- Peak-Werte werden kleiner und ruhiger dargestellt, damit die Live-Leistung dominant bleibt.
- Einheiten stehen direkt am Wert; lange Bezeichnungen umbrechen kontrolliert.
- Die zusätzlichen Informationen dürfen weder Gerätegrafik noch Energiefluss-Pfeile verdecken.
- Desktop und Mobilansicht bleiben ohne horizontales Scrollen oder abgeschnittene Werte nutzbar.

## Implementation phases

### Phase 1 — MVP, wird jetzt gebaut

- Peak-, Live-Leistungs- und Auslastungsinformationen an allen geeigneten Geräten im Energiefluss wiederherstellen.
- Gerätekarten auf das einheitliche „W & %“-Muster umstellen.
- Fachlich passende Prozentwerte für PV, Akku und Netz verwenden.
- Sichere Platzhalter für fehlende Peak- oder Vergleichswerte anzeigen.
- Bestehende Farben, Vorzeichen, Beschriftungen und responsive Darstellung bewahren.

### Phase 2 — spätere Erweiterung

- Peak- und Nennleistungen direkt in den Geräteeinstellungen bearbeitbar machen, sofern sie bislang nur aus Geräte- oder Integrationsdaten stammen.
- Abweichungen zwischen konfigurierter Nennleistung und gemeldeten Gerätedaten sichtbar machen.

### Phase 3 — spätere Erweiterung

- Tages- und Monatsauslastung je Gerät ergänzen.
- Auffällige Über- oder Unterauslastung als Diagnosehinweis in Verlauf und Selbsttest aufnehmen.

## Assumptions

- „Peak“ bezeichnet bei PV-Geräten die vorhandene konfigurierte oder vom Gerät gemeldete maximale Leistung.
- Die Auslastung eines PV-Geräts wird als aktuelle Leistung geteilt durch Peak-Leistung berechnet und auf einen verständlichen Prozentbereich begrenzt.
- Für Akku/Trucki ist der SoC die passende Prozentkennzahl; die aktuelle Lade- oder Entladeleistung bleibt in Watt sichtbar.
- Für Shelly/Netz wird nur dann eine Prozentkennzahl gezeigt, wenn dafür bereits eine fachlich belastbare Bezugsgröße existiert; andernfalls erscheint „–“.
- „Alle passenden Geräte“ umfasst Hoymiles, Victron-MPPTs, Akku/Trucki und Shelly/Netz, nicht reine Status- oder Wetterelemente.
- Die Änderung betrifft ausschließlich Darstellung und Ableitung vorhandener Gerätedaten; Steuerlogik, Grenzwerte und Hardwarekommunikation bleiben unverändert.
- Phase 1 ist der einzige Umfang, der nach Freigabe dieses Plans umgesetzt wird.

---

# Victron SmartShunt IP65 300A – lokale Integration per Venus OS

Der neue SmartShunt wird als maßgebliche, lokale Quelle für Batteriezustand und Batteriefluss in den Solar-Leitstand aufgenommen.
Die vollständige Integration wird zunächst als getrennte Vorschau für Dashboard, Geräte, Diagnose und Verlauf bereitgestellt; die freigegebenen Hauptseiten bleiben bis zur Abnahme unverändert.

## Who it's for

Für Betreiber der lokalen Solaranlage, die Spannung, Strom, Leistung, Ladezustand, Mittelpunktüberwachung, Alarmzustände und Langzeitwerte des 48-V-Speichers zuverlässig aus dem Victron SmartShunt ablesen und auswerten möchten.

## Core features and experience

- Rein lokale, schreibgeschützte Anbindung des per USB am Venus-OS-Gerät angeschlossenen **SmartShunt IP65 300A**.
- Fest verifizierte Geräteidentität über **VRM-Instanz 290**, Produktname, Verbindungsstatus und USB-/VE.Direct-Verbindung. Werte werden erst nach erfolgreicher Identitätsprüfung als gültig übernommen.
- Der SmartShunt wird maßgebliche Quelle für:
  - Batteriespannung in Volt,
  - Batteriestrom in Ampere,
  - Batterieleistung in Watt,
  - Ladezustand in Prozent,
  - Restlaufzeit, sofern gemeldet.
- Vorzeichen bleiben fachlich erhalten: **positiv = Laden**, **negativ = Entladen**.
- Trucki/SUN bleibt unverändert Quelle für Wechselrichter-Ausgang, AC-Sollwert, Nulleinspeisung und Regelung. SmartShunt- und Trucki-Werte werden nicht stillschweigend vermischt.
- Optionale SmartShunt-Werte erscheinen ausschließlich, wenn sie tatsächlich gemeldet und als verfügbar erkannt werden:
  - Mittelpunktspannung oberer und unterer Batteriebereich,
  - Mittelpunktabweichung,
  - Temperatur,
  - Starterspannung.
- Alarmstatus mit klarer Bedeutung: OK, Warnung oder Alarm.
- Unterstützte Alarmgruppen: Batteriespannung niedrig/hoch, niedriger SoC, Temperatur niedrig/hoch, Starterspannung niedrig/hoch und Mittelpunktabweichung.
- Historische SmartShunt-Zähler werden als vom Gerät gemeldete Werte übernommen, nicht aus Live-Samples nachgerechnet:
  - tiefste, letzte und durchschnittliche Entladung,
  - Ladezyklen und vollständige Entladungen,
  - gesamte bezogene Ah,
  - minimale und maximale Spannung,
  - Zeit seit vollständiger Ladung,
  - Synchronisierungen und Alarmzähler,
  - geladene und entladene Energie.
- Ein eigener Verlauf zeigt mindestens SoC, Spannung, Strom und Leistung. Optionale Mittelpunkt- oder Temperaturkurven erscheinen nur bei vorhandenen Daten.
- Datenqualität ist jederzeit sichtbar: aktuell, veraltet oder nicht verfügbar.
- Nach Verbindungsaufbau wird ein vollständiger Datenstand angefordert; danach hält eine zurückhaltende lokale Aktualisierung die Venus-Daten verfügbar.
- Bei Ausfall werden keine Trucki-Schätzwerte als SmartShunt-Messung ausgegeben. Der letzte Wert darf nur eindeutig als veraltet erscheinen.
- Keine Cloud-/VRM-Portal-Abhängigkeit, keine Schreibbefehle und keine Änderung der bestehenden Regelungslogik.

## User flow

1. Venus OS erkennt den SmartShunt als Batterie-Gerät mit Instanz 290.
2. Die App prüft Identität, Verbindung und Aktualität, bevor Batteriewerte freigegeben werden.
3. Der Betreiber öffnet die neue SmartShunt-Vorschau.
4. In der Vorschau wechselt er zwischen vier Bereichen:
   - **Dashboard:** Batterie-Leistung, Spannung, Strom, SoC, Richtung und Datenstatus im späteren Dashboard-Kontext.
   - **Geräte:** eigene SmartShunt-Gerätekarte mit Produkt, Verbindung, Firmware, Instanz und verfügbaren Sensorwerten.
   - **Diagnose:** Alarmstatus, Datenalter, Geräteidentität und die vom SmartShunt gemeldeten historischen Zähler.
   - **Verlauf:** Kurven für SoC, Spannung, Strom und Leistung sowie optionale Sensorverläufe.
5. Nicht angeschlossene oder nicht gemeldete Sensoren erscheinen nicht und erzeugen keine falschen Nullwerte.
6. Bei fehlenden Daten wechselt die Anzeige nachvollziehbar von aktuell zu veraltet und anschließend zu nicht verfügbar.
7. Nach visueller und fachlicher Freigabe werden die Vorschau-Bausteine in die bestehenden Hauptseiten übernommen.

## UI/UX feel

- Bestehender dunkler SCADA-Leitstand mit Batterie-Cyan als Hauptakzent; keine Nachbildung der VictronConnect-Oberfläche.
- Live-Leistung und SoC besitzen dieselbe klare Hierarchie wie die bestehenden Gerätekennzahlen.
- Spannung und Strom stehen direkt daneben, ohne Energiefluss oder Gerätesymbol zu überdecken.
- Laden und Entladen sind durch Vorzeichen, Richtungstext und Farbe eindeutig unterscheidbar.
- Datenquelle sichtbar als **SmartShunt · Instanz 290 · USB**.
- Aktuell/Veraltet/Nicht verfügbar wird kompakt, aber unübersehbar dargestellt.
- Optionale Werte werden vollständig ausgeblendet, statt leere Karten oder erfundene Nullen zu zeigen.
- Alarme verwenden die bestehende Leitstand-Sprache und Farblogik; es gibt keinen akustischen Alarm.
- Historische Zähler sind dicht, ruhig und gut scanbar; lange Bezeichnungen umbrechen kontrolliert.
- Seriennummern werden in der normalen Oberfläche verkürzt dargestellt; die vollständige Kennung bleibt ausschließlich in einer lokalen Detailansicht sichtbar.
- Desktop und Mobil bleiben ohne horizontales Scrollen, abgeschnittene Einheiten oder überlagerte Diagramme nutzbar.

## Implementation phases

### Phase 1 — MVP, wird jetzt gebaut

- Lokale Venus-OS-Anbindung für `battery/290` inklusive vollständiger Erstabfrage und regelmäßiger Aktualisierung.
- Prüfung von Produktname, Instanz, Verbindung und Datenalter.
- SmartShunt als maßgebliche Quelle für Batterie-Spannung, -Strom, -Leistung und SoC.
- Sichere Zustände für aktuell, veraltet und nicht verfügbar; kein stiller Rückfall auf Trucki-Schätzwerte.
- Speicherung und Bereitstellung der Live-Verläufe sowie der vom Gerät gemeldeten Historien- und Alarmwerte.
- Eine getrennte **SmartShunt-Vorschau** mit den Bereichen Dashboard, Geräte, Diagnose und Verlauf.
- Dynamische Darstellung optionaler Mittelpunkt-, Temperatur- und Starterspannungswerte.
- Bestehende Hauptseiten und bestehende Trucki/SUN-Regelung bleiben unverändert.

### Phase 2 — nach Freigabe der Vorschau

- Abgenommene SmartShunt-Bausteine in Dashboard, Energiefluss, Geräte, Diagnose und Verlauf übernehmen.
- Bisherige SoC-/Batteriespannungs-Schätzwerte dort eindeutig durch SmartShunt-Werte ersetzen.
- SmartShunt-Messfelder und Einheiten in die geplante InfluxDB-/Grafana-Neuabstimmung aufnehmen.
- Offizielles SmartShunt-Handbuch in den Geräte-Handbuchbereich aufnehmen.

### Phase 3 — spätere Erweiterung

- Mehrere Batterieinstanzen automatisch erkennen statt ausschließlich Instanz 290 zu verwenden.
- Datenqualität, Synchronisation und Kalibrierabweichungen langfristig auswerten.
- Alarmereignisse und auffällige Batteriezyklen in Diagnose und Projektbericht zusammenführen.
- Erweiterte Batterieauswertung mit Zyklen, Entladetiefe und Kapazitätstrend.
- Schreibende oder regelungsrelevante Nutzung nur nach einer separaten ausdrücklichen Freigabe.

## Assumptions

- Das USB-Kabel verbindet den SmartShunt mit dem vorhandenen Venus-OS-Gerät; die App greift nicht direkt auf einen seriellen USB-Port zu.
- Der SmartShunt ist auf Venus OS als Batterie-Service mit **VRM-Instanz 290** sichtbar.
- Die bestehende lokale Venus-/MQTT-Verbindung kennt bereits Host, Port und Portal-ID; es werden keine VRM-Cloud-Zugangsdaten benötigt.
- Die lokale Topic-Struktur entspricht `N/<Portal-ID>/battery/290/...`.
- Produktname, Instanz und Verbindungsstatus müssen zusammenpassen; andernfalls bleibt die Quelle nicht verfügbar.
- Der SmartShunt ist in VictronConnect korrekt auf Batteriekapazität, geladene Spannung, Ladeerkennung, Peukert-Wert und Ladeeffizienz eingestellt.
- SmartShunt-Strom und -Leistung verwenden die Victron-Konvention **positiv Laden / negativ Entladen**.
- Der Screenshot mit oberer/unterer Bereichsspannung deutet auf eine konfigurierte Mittelpunktmessung hin; angezeigt wird sie trotzdem nur, wenn die entsprechenden Venus-Werte tatsächlich eintreffen.
- Temperatur- und Starterspannungswerte werden nicht aus anderen Messungen abgeleitet.
- Historische SmartShunt-Zähler sind Gerätezähler und werden nicht zurückgesetzt oder neu berechnet.
- Der SmartShunt ist nur für Batteriemessung maßgeblich. Trucki/SUN bleibt alleinige Quelle für AC-Ausgang und Regelung.
- Veraltet beginnt nach 90 Sekunden ohne gültigen Wert; nicht verfügbar nach 180 Sekunden, bei `Connected=0` oder falscher Geräteidentität.
- Der erste vollständige Datenstand wird aktiv angefordert; weitere Aktualisierungen erfolgen zurückhaltend, damit Venus OS nicht unnötig belastet wird.
- Phase 1 verwendet das bestehende Preview-Prinzip und verändert keine freigegebene Hauptansicht.
- Es werden keine akustischen Alarmhinweise ergänzt.

---

# Verlauf mit Tageswahl, Langzeitauswertung in Grafana, Handbücher und Akku-Rechner (Planung vom 28.11.2026)

Der Verlauf bekommt eine freie Tageswahl, den Vergleich zweier Tage und eine druckfertige Tagesansicht. Die Langzeitauswertung über Monate und Jahre läuft ausschließlich in Grafana.
Grafana wird in einem einzigen Ordner zusammengeführt, mit neu geordneten Messwerten und ausführlichen Energiebilanzen. Danach folgen die Herstellerhandbücher, der Akku-Rechner und ein Hinweis, dass Alarme stumm sind.

## Who it's for

Für Betreiber der lokalen Solaranlage, die einzelne Tage genau nachvollziehen und vergleichen wollen, Tagesberichte ausdrucken oder als PDF ablegen möchten und in Grafana die Entwicklung über Monate und Jahre auswerten.

## Core features and experience

**Verlauf: Tageswahl, Vergleich und Druckansicht**
- Neben den bisherigen Zeitbereichen (1 h bis 24 h) lässt sich ein beliebiger vergangener Kalendertag wählen: über einen Kalender sowie über die Schaltflächen „Vortag“ und „Folgetag“.
- Tage ohne gespeicherte Messwerte sind im Kalender ausgegraut und als „keine Daten“ gekennzeichnet.
- Für den gewählten Tag gibt es Leistungskurven (Multilinie und vier Kanäle) und eine Tagesbilanz:
  - Erzeugung, Hausverbrauch, Netzbezug und Einspeisung,
  - SmartShunt-Laden und -Entladen auf der Gleichstromseite (DC),
  - Trucki/SUN-Ausgang auf der Wechselstromseite (AC).
- Vergleich: Einem zweiten Tag lassen sich die Kurven des ersten überlagern. Die Kennzahlen stehen nebeneinander, mit Differenz in kWh und %.
  - Schnellauswahl: Vortag, gleicher Wochentag der Vorwoche, frei wählbarer Tag.
- Druckansicht: eine helle, auf A4-Hochformat ausgelegte Tagesseite. Sie lässt sich über den Browser drucken oder mit „Als PDF speichern“ ablegen. Inhalt:
  - Anlagenname, Datum und Datenstand,
  - Bilanz-Tabelle und Kurven,
  - bei aktivem Vergleich beide Tage samt Differenzen.
- Batterie (DC) und Wechselrichter-Ausgang (AC) bleiben in Kurven, Bilanz und Druck getrennt gekennzeichnet. Datenlücken bleiben als Lücke sichtbar.
- Ein Hinweis mit Verweis führt aus dem Verlauf direkt zur Langzeitauswertung in Grafana.

**Grafana: ein Ordner, neu geordnete Messwerte, Langzeitbilanzen**
- Es gibt nur noch den Ordner `deploy/proxmox/grafana/`. Der zweite Ordner `deploy/grafana/` entfällt vollständig, einschließlich `solar-scada-dashboard.json` und der dortigen Zusatzdateien.
- Es bleiben genau zwei Dashboards, beide mit erweitertem Inhalt:
  - `solar-influxdb-dashboard.json`: Anlagenübersicht und Langzeitauswertung,
  - `solar-devices-dashboard.json`: Gerätedetails.
- Die Messwerte werden komplett neu geordnet: nach Bereich (PV-Wechselstrom, PV-Gleichstrom, Batterie-DC, Wechselrichter-AC, Netz, Haus, Tagesbilanz), mit einheitlichen Namen, Einheiten und Quellenangabe.
- Langzeitauswertung, nur Energie und ohne Geldbeträge, je Tag, Woche, Monat und Jahr:
  - PV-Ertrag gesamt und je Quelle (Hoymiles, MPPT 1, MPPT 2),
  - spezifischer Ertrag in kWh je kWp,
  - Hausverbrauch, Netzbezug und Einspeisung,
  - Autarkiegrad und Eigenverbrauchsquote,
  - SmartShunt-Laden und -Entladen (DC), Trucki/SUN-Ausgang (AC) und die daraus sichtbare Wandlungsdifferenz. Diese Differenz erscheint als eigener, klar beschrifteter Wert und wird nicht verrechnet.
  - Batterie-Vollzyklen (umgerechnet),
  - Monat-für-Monat-Vergleich, Jahr gegen Vorjahr sowie die stärksten und schwächsten Tage.
- Die Tages-, Monats- und Jahreswerte in Grafana stimmen mit der Tagesbilanz der App überein.
- Die Einrichtungsanleitung im Grafana-Ordner wird auf die neue Struktur aktualisiert.

**Phase 2: Handbücher, Akku-Rechner, Alarm-Hinweis**
- Die hochgeladenen Herstellerhandbücher und Zusatzanleitungen erscheinen beim jeweiligen Gerät auf der Geräte-Seite und gesammelt in der Doku. Sie lassen sich in der App öffnen und herunterladen.
- Akku-Rechner auf der Geräte-Seite. Er beantwortet:
  - wie lange der Akku bei einer eingegebenen Last reicht,
  - wie viele kWh zwischen zwei SoC-Grenzen nutzbar sind,
  - wie lange das Laden bei einer eingegebenen PV-Leistung dauert.
  
  Ausgangswert ist der aktuelle SmartShunt-SoC. Die Ergebnisse sind als Schätzung gekennzeichnet.
- In den Alarm- und Diagnoseeinstellungen steht sichtbar: „Alarme sind stumm – keine Töne“.

## User flow

1. Der Betreiber öffnet den Verlauf, zunächst in der neuen Vorschau, und wählt im Kalender einen Tag oder blättert mit „Vortag“ und „Folgetag“.
2. Er sieht Kurven und Tagesbilanz dieses Tages.
3. Er schaltet den Vergleich ein, wählt „Vortag“, „Vorwoche“ oder einen freien Tag und sieht beide Tage überlagert, mit Differenzen.
4. Über „Druckansicht“ öffnet er die A4-Tagesseite und druckt sie oder speichert sie als PDF.
5. Für Monate und Jahre folgt er dem Verweis zu Grafana. Dort öffnet er das Übersichts-Dashboard und stellt den Zeitraum auf Monat, Jahr oder einen eigenen Bereich.
6. Für einzelne Geräte wechselt er in Grafana zum Geräte-Dashboard.
7. Nach der Abnahme ersetzt die Verlauf-Vorschau die bisherige Verlauf-Seite.

## UI/UX feel

- Verlauf im bestehenden dunklen SCADA-Stil mit den bekannten Kanalfarben: PV gold, SmartShunt-DC cyan, SUN-AC violett, dazu die bestehenden Farben für Netz und Haus.
- Der Vergleichstag erscheint gedämpft beziehungsweise gestrichelt, damit der gewählte Tag dominant bleibt.
- Kalender, Vortag/Folgetag und Vergleich sitzen kompakt in der bestehenden Titelleiste. Mobil gibt es kein horizontales Scrollen.
- Druckansicht: hell, schwarz-weiß-tauglich und ohne Navigation oder Animation. Tabellen und Kurven brechen sauber auf A4 um.
- Grafana-Dashboards: dunkel, gleiche Farbzuordnung wie die App, klare Abschnitte (Live, Tag, Monat, Jahr, Vergleich). Jedes Panel nennt seine Quelle und ob es sich um DC oder AC handelt.

## Implementation phases

### Phase 1 – MVP, wird jetzt gebaut

- Verlauf-Vorschau mit Kalender-Tageswahl, Vortag/Folgetag, Tagesbilanz für beliebige Tage, Zwei-Tage-Vergleich mit Differenzen und A4-Druckansicht.
- Die freigegebene Verlauf-Seite bleibt bis zur Abnahme unverändert.
- Grafana auf einen Ordner zusammenführen: `deploy/grafana/` samt `solar-scada-dashboard.json` entfernen, nur `deploy/proxmox/grafana/` behalten.
- InfluxDB-Messwerte komplett neu ordnen, einschließlich fest gespeicherter Tagesbilanzen.
- `solar-influxdb-dashboard.json` auf die neue Struktur umstellen und um die vollständige Langzeitauswertung erweitern.
- `solar-devices-dashboard.json` auf die neue Struktur umstellen, mit gleichem Inhalt wie heute, damit es weiter funktioniert.
- Einrichtungsanleitung, README, App-Doku, Bericht und Roadmap fortschreiben.

### Phase 2 – danach

- Abgenommene Verlauf-Vorschau in die Hauptseite übernehmen.
- Herstellerhandbücher und Zusatzanleitungen einbinden, sobald sie hochgeladen sind.
- Akku-Rechner auf der Geräte-Seite.
- Hinweis „Alarme sind stumm – keine Töne“ in den Alarm- und Diagnoseeinstellungen.
- Geräte-Dashboard in Grafana ausführlich erweitern:
  - Hoymiles je Kanal,
  - MPPT-Spannung, -Strom und -Zustand,
  - SmartShunt-Zähler,
  - Trucki/SUN-Sollwerte, Grenzen und Nulleinspeisung,
  - Shelly je Phase mit Spannung, Strom und Leistungsfaktor,
  - Temperaturen und Gerätestatus.

### Phase 3 – später

- SmartShunt-Hardwareprotokoll als datiertes PDF/JSON herunterladen.
- Peak- und Nennleistung selbst eintragen, mit Anzeige der Abweichung zu den Gerätedaten.

## Assumptions

- **Phase 1 und Grafana:** Die Langzeitauswertung läuft nur in Grafana. Daher gehören die Zusammenführung des Grafana-Ordners, die Neuordnung der Messwerte und das Übersichts-Dashboard schon zu Phase 1. Die ausführliche Erweiterung des Geräte-Dashboards folgt in Phase 2.
- **Bestehende Daten:** Bisher gespeicherte InfluxDB-Daten bleiben erhalten und werden nicht gelöscht. Sie erscheinen aber nicht in den neuen Panels; die neue Auswertung beginnt mit dem Tag der Umstellung.
- **Docker-Variante:** Die Docker-Variante für Grafana und InfluxDB aus `deploy/grafana/` entfällt ersatzlos. Grafana und InfluxDB laufen weiter wie in der Proxmox-Anleitung beschrieben.
- **Demo-Modus:** Im Demo-Modus werden keine Werte in die neue InfluxDB-Struktur geschrieben. Die Langzeitauswertung enthält dadurch nur echte Anlagendaten.
- **Tageswahl:** Wählbar sind alle Tage, für die die App noch Messwerte gespeichert hat, gemäß der eingestellten Aufbewahrung. Ältere Tage sind nur noch in Grafana auswertbar.
- **„Tag“:** Ein Tag reicht von 00:00 bis 24:00 Uhr Ortszeit (Europe/Berlin), auch bei Zeitumstellung.
- **Druckansicht:** Das PDF entsteht über die Druckfunktion des Browsers; es gibt keinen eigenen PDF-Export auf dem Server. Im Demo-Modus trägt die Druckseite einen deutlichen Demo-Hinweis.
- **Spezifischer Ertrag:** kWh je kWp nutzt die bereits hinterlegten PV-Nennleistungen.
- **Batterie-Vollzyklen:** Ein Vollzyklus entspricht der entladenen SmartShunt-Energie geteilt durch die hinterlegte Akkukapazität.
- **Wandlungsdifferenz:** Die Differenz zwischen SmartShunt-DC-Entladung und SUN-AC-Ausgang wird nur angezeigt und nicht zur Korrektur anderer Werte genutzt.
- **Handbücher:** Ich lege die von dir hochgeladenen Dateien fest in der App ab. Sie werden lokal ausgeliefert, ohne Cloud. Ein Hochladen weiterer Handbücher durch Nutzer in der App gehört nicht zum Umfang.
- **Akku-Rechner:** Er nutzt die hinterlegte Akkukapazität und den aktuellen SmartShunt-SoC. Ist SmartShunt nicht verfügbar, rechnet er nur mit manuell eingegebenem SoC.
- **Abnahme Grafana:** Die Abnahme erfolgt durch den Import der beiden Dashboards in deiner lokalen Grafana-Installation. Die Cloud-Vorschau kann die lokale InfluxDB nicht erreichen und prüft nur Aufbau und Inhalt der Dateien.
- **Keine Töne:** Es gibt weiterhin keine akustischen Alarme.
- **Umfang:** Nach Freigabe dieses Plans wird nur Phase 1 umgesetzt.

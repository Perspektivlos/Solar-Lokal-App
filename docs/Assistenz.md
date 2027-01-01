# Lokale Assistenz und Simulation

## Diagnose

Der Systemcheck aktualisiert sich jede Minute. Bei einem Brokeralarm nennt er gleichzeitig ausgefallene Geräte. Die Einzelalarme bleiben erhalten. Gleichzeitigkeit allein beweist keine gemeinsame Ursache.

Die Speicheranzeige betrifft das Laufwerk des Backends. Läuft MongoDB separat, muss deren Speicher dort geprüft werden. Der Backup-Job kann nach jedem erfolgreichen Abschluss eine lokale Statusdatei aktualisieren. Im Backend verweist die Umgebungsvariable `SOLAR_BACKUP_SUCCESS_FILE` auf diese Datei. Die App liest ausschließlich den Änderungszeitpunkt. Ohne Nachweis bleibt der Stand unbekannt. Die Wiederherstellbarkeit erfordert einen eigenen Test.

## Verlauf

Einen Kalendertag wählen und **Tag ohne Gerätezugriff abspielen** anklicken. Je Quelle wird der Median der Leistung pro Berliner Stunde aus mindestens drei realen Messpunkten ermittelt. Für dieselbe Stunde müssen mindestens drei der sieben Vortage Daten liefern. Bezugsleistungen von null werden ausgelassen. Die Prozentzahl vergleicht die Summen der Stundenmediane über die gemeinsamen Stunden. Sie ist keine kWh-Bilanz. Am Herbstwechsel fallen beide 02-Uhr-Stunden in dieselbe Gruppe.

MPPT 1 und 2 folgen der konfigurierten Reihenfolge. Nach Umbau oder Umordnung erst sieben volle Tage abwarten. Die vier DC-Eingänge werden ab diesem Update bei frischen HM1500-MQTT-Werten gespeichert. Alte Daten werden nicht ergänzt.

| Beobachtete Lücke | Sinnvolle Ergänzung | Vorher prüfen |
| --- | --- | --- |
| Mehrere Eingänge liefern gleichzeitig weniger Leistung, lokale Einstrahlung fehlt | Einstrahlungssensor in Modulebene | Ausrichtung, Schatten, Begrenzung |
| Bei ähnlicher Einstrahlung sinkt die Leistung an warmen Tagen | Modulrückseitentemperatur erfassen | Zeitbezug und Montageort |
| Messung, Broker und Datenbank fallen zusammen aus | USV für Rechner und Netzwerktechnik prüfen | Stromausfall mit unabhängigen Ereignisprotokollen bestätigen und Last messen |

Diese Kriterien sind bedingt. Aus einer Datenlücke allein folgt kein Kaufbedarf.

## Steuerung und lokale KI

SUN v1 berechnet die gemessene AC-Leistung aus ACDISPLAY plus Netzbezug abzüglich des konfigurierten Trucki-Netzziels. Einspeisung ist negativ. Der Vorschlag bleibt zwischen MINPOWER und MAXPOWER. ACSETPOINT ersetzt nie eine fehlende Messung. Bei aktivem ZEPC, fehlender Messung, unbestätigten Parametern, fehlendem aktuellem SmartShunt, Demo oder über 120 Sekunden altem Stand bleibt der Vorschlag gesperrt. Die Simulation bewertet jeden Stand zum damaligen Zeitpunkt. Sie bildet keine Rückwirkung auf die Anlage nach.

Unter **Integrationen → Lokale KI · Ollama** private IPv4-Adresse des separaten Rechners, Port und installierten Modellnamen eingeben. Lokal speichern und einschalten. Zum Ändern zuerst ausschalten. Die Einstellung liegt separat in MongoDB. Beim Einschalten prüft das Backend die Modellliste. Bei Bedarf erneut prüfen. Nur die Solar-App wird getrennt, der Dienst bleibt aktiv.

Unter **Steuerung** den Stand aktualisieren und optional eine Frage zur angezeigten Messung eingeben. Das Backend sendet die Rückfrage und das Regelergebnis im Klartext per HTTP im vertrauenswürdigen Heimnetz. Keine Geheimnisse eingeben. Für rein lokalen Betrieb ein lokal installiertes Modell ohne Cloud-Weiterleitung verwenden. Die KI kann irren. Maßgeblich sind die separat angezeigten Regelwerte. Ausschalten verwirft ausstehende Antworten, eine bereits begonnene Berechnung auf dem Server kann weiterlaufen.

## Phase 4 – Stand der Schnittstellenprüfung

Die Assistenz startet gesperrt. Die Tabelle erfasst den Quellcode, die Firmware wurde an keinem Gerät ausgelesen. Die bestehenden Direktbefehle sind von der Assistenz unabhängig. Der Bedienerschlüssel schützt ausschließlich die Assistenz. Den Zugang zur gesamten App und den manuellen Routen separat absichern.

| Instanz | Lokale Schnittstelle und vorhandene Aktionen | Werte und noch zu bestätigende Rückmeldung |
| --- | --- | --- |
| Trucki/SUN | /api/control/trucki über MQTT, teilweise HTTP. Limit, ZEPC, Neustart, Minimum, Maximum, Ziel | W innerhalb bestätigter Gerätewerte, ZEPC ein/aus. Sollwert und ACDISPLAY getrennt prüfen |
| Hoymiles HM1500 | /api/control/hoymiles über AhoyDTU HTTP. Temporäres Limit, Start, Stopp, Neustart | 0 bis 1500 W, vor Ort weiter eingrenzen. 0 W bleibt 0 W. Fehlender Wert wird abgewiesen. ack_pwr_limit in Prozent von 1500 W und tatsächliche Leistung getrennt prüfen |
| Victron MPPT 1, Standard 288 | Venus OS MQTT, Lesepfad Yield/Power | Firmware, Schreibpfad, Wertebereich und Rücklesung offen |
| Victron MPPT 2, Standard 289 | Venus OS MQTT, eigener Lesepfad Yield/Power | Unabhängig von 288 prüfen, keine Freigabe übernehmen |
| SmartShunt und Shelly | Messquellen | Keine Assistenzbefehle vorgesehen |

Für jede weitere Instanz zuerst Gerätekennung, Firmware, lokale Schnittstelle, Befehl, Einheit, zulässigen Bereich, Rücklesung und Zeitlimit dokumentieren. Eine spätere Freigabe gilt einzeln pro Gerät und Aktion.

### Geräteprüfung und Freigabe

Für den Assistenzversand unterstützt die App ausschließlich das AC-Limit des SUN über MQTT und das temporäre HM1500-Limit über Ahoy HTTP. Beide benötigen MQTT-Messungen und manuell betriebenen SUN mit ausgeschaltetem ZEPC. Die MPPTs bleiben einzeln schreibgeschützt. Für das HM1500 ist die Zuordnung genau eines Wechselrichters zum Topic HM1500 und die prozentuale Rückmeldung vor Ort zu bestätigen. Bei mehrdeutiger Zuordnung keine Freigabe hinterlegen.

Im Backend wird die geprüfte Gerätezuordnung über die Umgebungsvariable `SOLAR_APPROVALS` als JSON-Objekt mit den optionalen Schlüsseln `trucki` und `ahoy` hinterlegt. Pro Schlüssel ist ein Objekt mit folgenden Feldern erforderlich.

| Feld | Vor Ort zu prüfen |
| --- | --- |
| host, broker, port | Geräte-IP, MQTT-Host und numerischer MQTT-Port wie in der App |
| interface | Exaktes MQTT-Präfix des Trucki oder numerische Wechselrichter-ID der Ahoy DTU |
| firmware | Geprüfter Firmwarestand als Text. Keine automatische Erkennung |
| min, max | Freigegebene ganzzahlige Grenzen in Watt |
| writable, rollback, exclusive, feedback | Jeweils nur nach Prüfung auf true setzen. Schreibrecht, wiederherstellbarer Sollwert, kein zweiter Regler, bestätigte Rücklesung mit korrekter Einheit |

Nach Firmwarewechsel oder Umbau Freigabe entfernen und erneut prüfen. Einen separaten zufälligen Bedienerschlüssel mit mindestens 24 Zeichen als `SOLAR_OPERATOR_KEY` hinterlegen. Keine Schlüssel in Gerätepass oder Druckfassung eintragen. Das Frontend sendet ihn nur bei Bedienaktionen. Für die Bedienung einen geschützten Zugang mit HTTPS verwenden. Die Freigabe ist eine lokale Betreiberbestätigung, keine laufende automatische Firmware- oder Rechteabfrage.

### Einzelentscheidung und Rücknahme

1. In Steuerung den Gerätemodus wählen. Normalbetrieb korrigiert die Netzabweichung beim SUN oder reduziert bei Überschuss das Hoymiles-Limit. Reserve schlägt nur für den SUN das gemeldete Minimum vor. Wartung erzeugt keine Änderung. Profile sind Vergleichsvarianten und setzen keine dauerhafte Sperre für Direktbefehle.
2. Vorschlag prüfen und mit dem neu berechneten Wert vergleichen. Innerhalb von 30 Sekunden einmalig bestätigen oder verwerfen. Ein Neustart verwirft offene Bestätigungen. Bei Messwertänderungen neu prüfen.
3. Rückmeldung aktualisieren. MQTT-Übergabe und HTTP-Status allein belegen keine Wirkung. Das zurückgelesene Limit und die spätere AC-Messung mit dem Ausgangszustand vergleichen. Änderungen der Einstrahlung oder Last können die AC-Leistung ebenfalls beeinflussen.
4. Für die Rücknahme muss der aktuelle Sollwert dem zuletzt gesendeten Ziel entsprechen. Vorigen Wert prüfen und als separaten Vorgang bestätigen. Bei unklarer Rückmeldung vor Ort prüfen. Es gibt keine automatische Wiederholung oder Rücknahme.

### Überschussfenster

Im Verlauf Leistung und Mindestlaufzeit des Verbrauchers einstellen. Die Simulation verlangt durchgehend ausreichende Einspeisung, bestätigten manuellen SUN-Betrieb und Messabstände bis 45 Sekunden. Manuelle Sperre unterdrückt alle Zeitfenster. Eine aktive Nulleinspeisung verdeckt mögliche Reserven. Ein Zwischenzähler ermöglicht es, den tatsächlichen Verbrauch des einzelnen Geräts von anderen Lasten zu unterscheiden. Es wird kein Zeitplan gespeichert.

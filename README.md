# Bambu Filament Manager für Home Assistant

Ich wollte bei meinem Bambu Lab P1S nicht nur sehen, welches Filament gerade im AMS liegt. Mich interessierte vor allem, wie viel von jeder Rolle noch übrig ist, auch wenn die Rolle gerade nicht im Drucker steckt.

Daraus ist diese kleine Filamentverwaltung für Home Assistant entstanden. Jede Rolle bekommt eine fortlaufende vierstellige Nummer, die als Aufkleber auf die Spule kommt. Material, Hersteller, Farbe, Startgewicht und Restgewicht werden dauerhaft in Home Assistant gespeichert. Zusätzlich wird festgelegt, welche Rolle gerade in welchem AMS-Slot liegt.

Nach einem erfolgreich abgeschlossenen Druck liest der Manager den von der Bambu-Lab-Integration gemeldeten Verbrauch der einzelnen AMS-Slots aus. Das verbrauchte Gewicht wird von der jeweils zugeordneten Rolle abgezogen.

Die Version `0.1.0` ist die erste öffentlich installierbare Fassung. Sie ist aus meiner eigenen P1S-Installation entstanden und sollte zunächst als Testversion betrachtet werden. Vor dem ersten Einsatz empfiehlt es sich, mit einem kleinen Druck zu prüfen, ob die Verbrauchsattribute der eigenen Bambu-Lab-Integration genauso benannt sind.

## Was die Integration kann

- beliebig viele Filamentrollen verwalten
- automatisch fortlaufende vierstellige Stickernummern vergeben
- Material, Hersteller, Farbbezeichnung und Anzeigefarbe frei eintragen
- Start- und Restgewicht speichern und nachträglich korrigieren
- Rollen einem AMS-Slot zuordnen oder wieder herausnehmen
- Verbrauch nach einem abgeschlossenen Druck automatisch abbuchen
- Rollen bearbeiten und löschen
- getrennte Dashboard-Ansichten für Bestand, AMS und Verwaltung anzeigen
- Gesamtbestand, Rollenanzahl und letzte Abbuchung als normale Home-Assistant-Sensoren bereitstellen

## Voraussetzungen

- Home Assistant ab Version 2024.7
- HACS für die bequeme Installation oder Zugriff auf das Home-Assistant-Konfigurationsverzeichnis
- die [Bambu-Lab-Integration für Home Assistant](https://github.com/greghesp/ha-bambulab)
- ein Druckstatus-Sensor
- ein Druckgewicht-Sensor, der den Verbrauch je AMS-Slot als Attribute liefert

Getestet wurde die Ausgangslösung mit einem Bambu Lab P1S und einem AMS. Andere Drucker können funktionieren, sind bisher aber nicht von mir geprüft worden.

## Installation über HACS

Das Repository ist noch nicht im Standardkatalog von HACS eingetragen. Es wird deshalb als benutzerdefiniertes Repository hinzugefügt.

1. HACS in Home Assistant öffnen.
2. Oben rechts das Menü öffnen und `Benutzerdefinierte Repositories` auswählen.
3. `https://github.com/alex1255/bambu-filament-manager` eintragen.
4. Als Typ `Integration` auswählen und das Repository hinzufügen.
5. `Bambu Filament Manager` in HACS öffnen und herunterladen.
6. Home Assistant neu starten.
7. Unter `Einstellungen` > `Geräte & Dienste` > `Integration hinzufügen` nach `Bambu Filament Manager` suchen.

## Manuelle Installation

Den Ordner

```text
custom_components/bambu_filament_manager
```

aus diesem Repository nach

```text
/config/custom_components/bambu_filament_manager
```

in Home Assistant kopieren. Danach Home Assistant neu starten und die Integration unter `Einstellungen` > `Geräte & Dienste` hinzufügen.

## Einrichtung

Beim Hinzufügen der Integration werden folgende Angaben abgefragt:

| Feld | Bedeutung |
| --- | --- |
| Name | frei wählbarer Name, zum Beispiel `P1S Filament` |
| Druckstatus-Sensor | Statussensor des Druckers |
| Druckgewicht-Sensor | Sensor mit Gesamtgewicht und AMS-Verbrauchsattributen |
| Status für abgeschlossenen Druck | normalerweise `finish` |
| Anzahl der AMS-Slots | bei einem normalen AMS `4` |
| Präfix der Gewichtsattribute | normalerweise `AMS 1 Tray ` |

Mit dem Standardpräfix erwartet die Integration im Druckgewicht-Sensor die Attribute `AMS 1 Tray 1`, `AMS 1 Tray 2`, `AMS 1 Tray 3` und `AMS 1 Tray 4`.

Die Angaben lassen sich später über `Einstellungen` > `Geräte & Dienste` beim Bambu Filament Manager ändern.

## Dashboard-Karte einrichten

Die Integration liefert die JavaScript-Datei für die Karte mit. Sie muss einmal als Dashboard-Ressource eingetragen werden:

1. `Einstellungen` > `Dashboards` öffnen.
2. Oben rechts `Ressourcen` auswählen.
3. Als URL `/bambu_filament_manager/bambu-filament-manager-card.js?v=0.1.0` eintragen.
4. Als Typ `JavaScript-Modul` auswählen.
5. Die Seite neu laden.

Danach kann die Karte über den manuellen Karteneditor eingefügt werden:

```yaml
type: custom:bambu-filament-manager-card
title: Filament Manager
view: all
```

Für ein übersichtlicheres Dashboard kann dieselbe Karte in drei getrennte Karten aufgeteilt werden:

```yaml
type: custom:bambu-filament-manager-card
title: Filamentbestand
view: inventory
```

```yaml
type: custom:bambu-filament-manager-card
title: AMS
view: slots
```

```yaml
type: custom:bambu-filament-manager-card
title: Rollen verwalten
view: manage
```

Wenn mehrere Instanzen der Integration eingerichtet sind, kann eine Karte fest einer Instanz zugeordnet werden:

```yaml
type: custom:bambu-filament-manager-card
title: P1S Filament
view: all
config_entry_id: 01ABCDEF1234567890
```

Ohne `config_entry_id` verwendet die Karte die erste eingerichtete Instanz. Bei mehreren Instanzen erscheint zusätzlich eine Auswahl in der Karte.

## Bedienung

Eine neue Rolle wird mit Material, Hersteller, Farbbezeichnung, Anzeigefarbe und Startgewicht angelegt. Material und Hersteller sind Freitextfelder. Bezeichnungen wie `PETG 2.0`, `White Bone` oder ein bisher unbekannter Hersteller können deshalb direkt eingetragen werden.

Beim Anlegen kann die Rolle sofort einem AMS-Slot zugeordnet werden. Das ist aber nicht zwingend. Die Rolle bleibt im Bestand, wenn sie später aus dem AMS genommen wird. Beim physischen Rollentausch muss die Zuordnung in Home Assistant ebenfalls angepasst werden.

Das Bearbeiten einer Rolle erfolgt unter `Rollen verwalten`. Dort können auch das Restgewicht korrigiert und eine leere Rolle gelöscht werden. Beim Löschen wird eine bestehende AMS-Zuordnung automatisch entfernt.

## So funktioniert die Abbuchung

Die Integration beobachtet den gewählten Druckstatus-Sensor. Wechselt dieser auf den eingestellten Abschlussstatus, werden die Gewichtsattribute des Druckgewicht-Sensors gelesen. Für jeden Slot mit einem gemeldeten Verbrauch wird geprüft, welche Rolle dort in Home Assistant eingetragen ist. Der Wert wird anschließend von dieser Rolle abgezogen.

Jeder Abschluss wird mit Zeit, Slot, Rolle und Grammzahl in einer kleinen internen Historie gespeichert. Derselbe Abschluss wird nicht zweimal verarbeitet.

Die Restmengen sind berechnete Werte und keine Messwerte einer Waage. Sie können vom tatsächlichen Gewicht abweichen. Die Genauigkeit hängt davon ab, welche Werte die Bambu-Lab-Integration nach dem Druck bereitstellt.

## Was die Integration nicht macht

- Sie erkennt einen physischen Rollenwechsel im AMS nicht zuverlässig von selbst.
- Sie ändert keine Filamentprofile im Drucker oder in Bambu Studio.
- Sie schreibt die Zuordnung nicht in das AMS zurück.
- Sie kann Drucke aus der Zeit vor ihrer Einrichtung nicht automatisch nachtragen.
- Sie kennt das Leergewicht einer Spule nicht und verwaltet ausschließlich das eingetragene Filamentgewicht.

## Bilder der Ausgangslösung

Die folgenden Bilder zeigen die private Home-Assistant-Lösung, aus der diese Integration entstanden ist. Die installierbare Karte verwendet dieselben Bereiche, arbeitet intern aber nicht mehr mit einer festen Zahl von Helfern.

### Filamentbestand

![Filamentbestand](docs/images/filament-inventory.png)

### Rollen anlegen und bearbeiten

![Rollen anlegen und bearbeiten](docs/images/roll-management.png)

### AMS-Zuordnung

![AMS-Zuordnung](docs/images/ams-assignment.png)

## Fehler suchen

Wenn nach einem Druck nichts abgebucht wird, sollten zuerst die folgenden Punkte geprüft werden:

1. Erreicht der gewählte Druckstatus-Sensor wirklich den Zustand `finish`?
2. Enthält der Druckgewicht-Sensor Attribute wie `AMS 1 Tray 1`?
3. Ist in der Karte jedem verwendeten Slot die richtige Rolle zugeordnet?
4. Wurde die Integration nach einer Änderung der Einstellungen neu geladen?

Für Fehlermeldungen und Verbesserungsvorschläge bitte ein [GitHub-Issue](https://github.com/alex1255/bambu-filament-manager/issues) anlegen. Hilfreich sind die Home-Assistant-Version, die Version der Bambu-Lab-Integration, das Druckermodell und die Attribute des Druckgewicht-Sensors. Seriennummern und Zugangsdaten sollten vorher entfernt werden.

## Lizenz

Das Projekt steht unter der MIT-Lizenz.

# ADR-012: Unlesbare Dateien bleiben im Index und werden gemeldet

**Status:** angenommen (Umsetzungsauftrag des Owners am 2026-12-01) · **Datum:** 2026-12-01 · **Bezug:** B-045, N4 (Plan 2026-11-30-partnerreview, Revision 2)

## Kontext
`build` liest jede Datei im Scope. Schlägt das Lesen fehl (`read_source` gibt `None` bei jedem `OSError`), steht die Datei nicht in der Menge der gesehenen Dateien und gilt am Ende als „entfernt“ (`gone = [p for p in known if p not in seen]`). Dasselbe geschieht mit allen Dateien eines Ordners, den `os.walk` nicht öffnen kann, denn `walk()` übergibt kein `onerror` und überspringt ihn still. Ein vorübergehender Fehler ist von einem Löschen nicht zu unterscheiden. Am 2026-12-01 auf einem Scratch-Korpus belegt: Datei mit Modus 000 während des Builds → Index von 3 auf 2 Dateien, Meldung „1 entfernt“; ein unlesbarer Ordner ebenso.

Im Dauerbetrieb sind solche Fehler gewöhnlich: eine von einem anderen Programm exklusiv geöffnete Datei, ein Cloud-Platzhalter, der offline nicht lesbar ist (OneDrive, Google Drive), ein kurzfristig fehlendes Recht. Ein nächtlicher Build trifft darauf und nimmt das Dokument bis zum nächsten erfolgreichen Build aus der Suche. Fehlt die kanonische Nachfolgerin einer abgelösten Datei, kippt damit der Antwortstatus.

## Entscheidung
1. `walk()` sammelt nicht lesbare Ordner, statt sie zu überspringen. `read_source()` meldet den Grund des Scheiterns: „zu groß“ oder „unlesbar“.
2. `build` entfernt nur Dateien, die sicher fehlen. Eine unlesbare Datei und die Dateien eines unlesbaren Ordners behalten ihren letzten Indexstand.
3. Die betroffenen Pfade stehen in der Ausgabe (Warnung auf stderr), in `build --json` (`unreadable`) und in `meta.unreadable`. `search` zeigt eine Warnung, solange diese Liste nicht leer ist.
4. `check` zählt Unlesbares als Drift (Rückgabe `True`) und nennt es im Text eigens, damit Automation es von „neu/geändert“ und „entfernt“ unterscheiden kann. Der Exit-Code von `check` folgt mit ADR-007.
5. Zu große Dateien bleiben ein Scope-Ausschluss: sie werden entfernt und vom Manifest gezählt.
6. Nach einem formatbedingten Vollneubau (ADR-006) gibt es keinen letzten Stand: Die Einträge fehlen dann im Index, `build` meldet es so („fehlen nach dem Vollneubau im Index“), und `search` gibt keinen entsprechenden Hinweis. Der nächste `build` liest sie erneut.

## Alternativen
- **Status quo (als entfernt gelten):** stiller Datenverlust im Suchindex, dazu eine falsche Meldung. Verworfen.
- **Build bei Lesefehler abbrechen:** ein gesperrtes Dokument legt den nächtlichen Build lahm, der Index bliebe insgesamt auf dem Vortag. Verworfen.
- **Unlesbares nicht als Drift werten:** die Suche könnte auf veraltetem Stand antworten, ohne dass ein Exit-Code es zeigt. Verworfen; die Unterscheidung steht in der JSON-Ausgabe.

## Folgen
- Ein Ergebnis kann den letzten bekannten Stand einer gerade unlesbaren Datei zeigen. Das ist sichtbar (Warnung in der Suche, `status`, `check`) und gegenüber dem Verlust der kleinere Schaden.
- `INDEX_FORMAT` bleibt unverändert: Die Regel ändert, welche Dateien im Index bleiben, nicht was `build` aus einer Datei erzeugt.
- Verbindlich: Löschen und Lesefehler sind getrennt zu melden. Kein Befehl gibt einen Fehler als Zustandsänderung aus.

---
name: pythonioencoding-maskiert-kodierungstests
description: Auf dem Entwicklungsrechner ist PYTHONIOENCODING=utf-8 und PYTHONUTF8=1 global gesetzt — Kodierungstests ohne UTF-8-Vorgabe sind nur mit `env -u PYTHONIOENCODING` echt
type: pitfall
---
Die Umgebung des Entwicklungsrechners setzt `PYTHONIOENCODING=utf-8` und `PYTHONUTF8=1`. Ein Testlauf mit `LC_ALL=C` allein sieht dann grün aus, obwohl Pipes unter Windows die Codepage des Systems nutzen: Die Variable überschreibt die Locale für Ein- und Ausgabe. Erst `env -u PYTHONIOENCODING PYTHONUTF8=0 PYTHONCOERCECLOCALE=0 LC_ALL=C python3 -m unittest test_wikitila` simuliert den Fall echt — am 2026-12-01 zeigte er 37 Fehler (Umlaute in `print`, Subprozess-Dekodierung, `validate_catalog.py` ohne UTF-8-Umschaltung), die mit gesetzter Variable unsichtbar waren.
**Warum:** Ein grüner Lauf, der den Fall gar nicht herstellt, ist schlimmer als ein roter: Er bestätigt eine Aussage, die niemand geprüft hat.
**Anwenden:** Das Kodierungs-Gate aus `AGENTS.md` Abschnitt 4 immer mit `env -u PYTHONIOENCODING` fahren; einen Einzeltest mit nicht-ASCII-Frage nicht in diesem Lauf starten (Argumente kommen unter ASCII-Locale auf Linux verstümmelt im Prozess an, Python-Verhalten, kein Fehler der CLI). Unter einer ASCII-Dateikodierung schlägt außerdem das Anlegen von Dateien mit Umlauten im Namen fehl: Testkorpora für diesen Lauf halten ihre Namen ASCII und legen die Umlaute in den Inhalt. Verwandte Einträge: [[read-text-normalisiert-crlf]], [[windows-python3-ist-store-stub]]

---
name: windows-python3-ist-store-stub
description: Unter Windows 11 ist `python3` ein Store-Stub, kein Python — Interpreter per echtem Aufruf wählen, nicht per command -v
type: pitfall
---
Unter Windows 11 (Python 3.14.7, Review 2026-11-30 in der Partnerinstallation) existiert `python3` als App-Execution-Alias des Microsoft Store: „Python was not found; run without arguments to install from the Microsoft Store“. `command -v python3` gelingt, `install.sh`, der Wrapper und jede Doku-Zeile mit `python3` scheitern. `python` oder `py -3` zeigen auf die echte Installation; `uv python install 3.14 --default --preview` stellte dort `python3` bereit.
**Warum:** Der Stub sieht für jede Existenzprüfung wie ein Interpreter aus.
**Anwenden:** Interpreter immer durch einen Aufruf wählen (Version und sqlite3/FTS5), nie nur durch `command -v`; in der Doku `python3` mit einem Plattform-Hinweis tragen (B-030). Nicht am eigenen Rechner verifiziert — hier läuft kein Windows, die Aussage stammt aus dem Review. Verwandte Einträge: [[partner-klon-lokale-fixes]], [[python3-im-path-ohne-sqlite]]

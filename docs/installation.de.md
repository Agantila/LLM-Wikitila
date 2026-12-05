# Installation (Deutsch)

## Voraussetzungen

| Komponente | Anforderung | Benötigt für |
|---|---|---|
| Python | ≥ 3.11 (Standardbibliothek) | Suche, Schreibprüfung (`verify`/`triage`/`preflight`) und `.md`/`.txt`/OOXML/ODF/CSV/TSV/RTF/Opt-in `.html` — immer |
| SQLite FTS5 | in Python ≥ 3.11 enthalten | Suche — immer |
| `pypdf` | `python3 -m pip install pypdf` (oder `pip install -e ".[pdf]"`, gepinnt in `requirements-optional.txt`) | `.pdf`-Textextraktion (optional, rein Python, BSD-Lizenz) |
| Ollama | installiert und laufend | Wissensgraph (optional) |
| `maternion/ling-3.0-tiny:8b` | `ollama pull maternion/ling-3.0-tiny:8b` | Wissensgraph (optional) |
| Graphify + networkx | `python3 -m pip install -r requirements-optional.txt` (gepinnt: `graphifyy==0.4.16`, `networkx==3.6.1`; PyPI-Name **graphifyy**, Import `graphify`) | Wissensgraph (optional) |
| `embeddinggemma:latest` + `numpy` | nur bei Embedding | Embedding (optional, Vorgabe: aus) |
| Python-Paket (optional) | `python3 -m pip install -e .` im Klon; vorbereitet, nicht auf PyPI veröffentlicht | Konsolen-Einstiege `llm-wikitila`, `llm-wikitila-graph`, `llm-wikitila-validate` |

Die Suche selbst braucht nur Python ≥ 3.11. Alles in `requirements-optional.txt` dient allein dem Wissensgraphen (`wikitila_graph.py`); die Versionen sind gepinnt, Dependabot schlägt Aktualisierungen vor.

## Schritt für Schritt

**Schritt 1 — Repo bereitstellen.** Dieses Verzeichnis klonen/kopieren. Der Ziel-Ordner (Projekt-/Second-Brain-Ordner) bleibt unverändert — LLM-Wikitila legt nur `.wikitila/` (Index) und `wikitila.toml` darin an. Wer die Konsolen-Einstiege `llm-wikitila`, `llm-wikitila-graph` und `llm-wikitila-validate` möchte, installiert das Paket im Klon (`python3 -m pip install -e .`, ohne Abhängigkeiten; es ist vorbereitet und nicht auf PyPI veröffentlicht).

**Schritt 2 — Einrichten (ein Befehl):**

```bash
./install.sh /pfad/zum/projekt-ordner
```

Der Installer ist idempotent: er wählt einen Interpreter (`PYTHON` → `python3` → `python` → `py -3`, jeder durch einen echten Aufruf geprüft auf Python ≥ 3.11 mit sqlite3/FTS5 — `command -v` allein genügt nicht, siehe [Windows](#windows)), legt `wikitila.toml` und ein **leeres** `authority_register.json` an (falls nicht vorhanden; Aufbau der Einträge in `authority_register.example.json`), baut den Index, führt den Index-/Quellstand-Abgleich aus und nennt am Ende den gewählten Interpreter (`Interpreter: python3 (/usr/bin/python3)`).

Anderer Interpreter: `PYTHON=/usr/bin/python3 ./install.sh …` oder `PYTHON="py -3" ./install.sh …` (gilt ebenso für den Wrapper `./wikitila`). Genügt der genannte Interpreter nicht (nicht gefunden, älter als 3.11, kein sqlite3/FTS5), bricht das Skript mit Exit 1 ab und nennt den Grund — es weicht nicht still auf einen anderen Interpreter aus. Ohne `PYTHON` prüft es `python3`, `python` und `py -3` und nennt bei Misserfolg alle geprüften Kandidaten mit Grund.

`init` ist der Befehl dahinter und genügt auch allein: `python3 wikitila.py --root /pfad/zum/projekt-ordner init` (unter Windows `py -3 wikitila.py … init` oder `wikitila.cmd --root … init`). `install.sh` ist seit 0.5.0 nur noch die Hülle, die den Interpreter wählt. `init` ist idempotent, legt einen fehlenden Ziel-Ordner an und endet mit Exit 0, auch wenn direkt nach dem Build Drift bleibt (gleichzeitiger Schreiber) — das sagt es dann.

**Schritt 3 — Ausschlüsse festlegen.** Im Ziel-Ordner `.graphifyignore` anlegen (gitignore-ähnliche Muster, z. B. `Archiv/`, `*Template_*.md`; Kommentare: ganze Zeilen mit `#` sowie Inline-Kommentare hinter ` #` — ein `#` ohne Leerzeichen davor bleibt Teil des Musters). Dieselbe Datei gilt für Suche und Graph.

**Schritt 4 — Suche testen:**

```bash
python3 wikitila.py --root /pfad/zum/projekt-ordner search "Ihre Frage" -k 5
```

**Schritt 5 — Authority-Register befüllen.** `authority_register.json` im Ziel-Ordner mit den maßgeblichen Quellen je wiederkehrendem Thema befüllen (Anleitung: `docs/authority-register.de.md`). Erst danach greifen `kanonisch`/`überholt durch`/`veraltet`.

**Schritt 6 — Optional: Wissensgraph bauen.** Erst nach Schritt 1–5; die Suche trägt auch ohne Graph.

```bash
python3 wikitila_graph.py run --model maternion/ling-3.0-tiny:8b --workers 2
python3 wikitila_graph.py build
python3 wikitila.py --root /pfad/zum/projekt-ordner build
```

Hinweis: Der erste Graph-Lauf dauert (rund 0,3 Dokumente je Sekunde, z. B. 1.250 Dokumente ≈ 68 Minuten) und ist fortsetzbar (Cache je Datei). Ohne Ollama geht auch ein OpenAI-kompatibles Backend (`--backend openai --url …`, nur mit `--allow-cloud`); Optionen, Datenschutz und Wiederholungen: [Betrieb und Pflege](operations.de.md#wissensgraph-backend-und-lauf). `run` endet mit **Exit 1**, wenn Dokumente scheiterten, und nennt die erste Ursache auf der Konsole (`FERTIG n ok, m fehlgeschlagen, … — erste Ursache: … — Details in graphify-out/wikitila_run.log`); ein erneuter `run` setzt fort und nimmt nur Dateien ohne Cache. `.md`/`.txt`, das Graphify als `paper` einstuft, wird mit extrahiert. `wikitila_graph.py build` zählt auf: `Dokumente: N erkannt (davon K als paper geführt), X im Cache, Y ohne Cache; Z Dokument-Knoten angelegt`. Der Graph ist **Navigation**, nicht Belegquelle.

**Graph-Cache nach einem Upgrade: `migrate-cache`.** Bis 0.4.1 schrieb der Graph unter Windows Backslash-Pfade, und die Entitäts-Knoten trugen den Typ `concept`; beides passt nicht mehr zum Index (Entitäts-Zuordnungen bleiben niedrig) und Graphify warnt bei jedem Build (`… has invalid file_type 'concept' …`). `source_file` steht jetzt immer POSIX-relativ im Graph, Entitäts-Knoten tragen `file_type: rationale`. Der Unterbefehl berichtet und ändert nichts:

```bash
python3 wikitila_graph.py migrate-cache [--root DIR]    # berichtet alte Caches (Backslash-Pfade, concept-Knoten)
python3 wikitila_graph.py migrate-cache --write          # schreibt sie um
python3 wikitila_graph.py build                          # danach den Graph neu bauen …
python3 wikitila.py --root . build                       # … und den Index
```

Der Cache-Schlüssel enthält die plattformeigene Pfadform: Nach einem Wechsel des Betriebssystems (z. B. Linux → Windows) extrahiert `run` erneut.

## Windows

Unter Windows 11 ist `python3` häufig nur der Alias des Microsoft Store: `python3` wird gefunden, gibt aber nur „Python was not found“ aus und startet kein Python. `install.sh` und der Wrapper `./wikitila` wählen den Interpreter deshalb selbst — `PYTHON` → `python3` → `python` → `py -3`, jeder Kandidat durch einen echten Aufruf geprüft (`install.sh`: Version ≥ 3.11 und sqlite3 mit FTS5; Wrapper: nur die Version, damit er schnell bleibt). Der Schlusstext von `install.sh` nennt den gewählten Interpreter. Findet sich keiner, enden beide mit Exit 1 und einer Meldung mit den nächsten Schritten.

**Weg 1 — Git Bash (Git für Windows).** Dieselben Befehle wie unter Linux/macOS; Pfade in der Form `C:/…`:

```bash
./install.sh "C:/pfad/zum/projekt-ordner"
./wikitila --root "C:/pfad/zum/projekt-ordner" search "Ihre Frage" -k 5
```

**Weg 2 — natives Python (cmd oder PowerShell).** Python von python.org bringt `python` und den Launcher `py` mit. `install.sh` (Bash) entfällt; alle Befehle dieser Doku funktionieren mit `python` oder `py -3` statt `python3` und `--root C:/…`. Zum Einrichten: `py -3 wikitila.py --root "C:/pfad/zum/projekt-ordner" init`.

**Weg 3 — `wikitila.cmd`.** Für cmd und PowerShell ohne Bash: `wikitila.cmd --root "C:/pfad/zum/projekt-ordner" status` wählt `py -3`, dann `python`; `PYTHON` überschreibt (darf Argumente enthalten, z. B. `PYTHON="py -3"`).

```bat
python wikitila.py --root "C:/pfad/zum/projekt-ordner" build
python wikitila.py --root "C:/pfad/zum/projekt-ordner" search "Ihre Frage" -k 5
```

**`uv` als Alternative.** Wer Python nicht per Installer bereitstellen will oder kann, holt es über [`uv`](https://docs.astral.sh/uv/):

```bash
uv python install 3.14
uv run --no-project --python 3.14 python wikitila.py --root "C:/pfad/zum/projekt-ordner" build
```

Den so bereitgestellten Interpreter kann man `install.sh` und dem Wrapper mit `PYTHON=` vorgeben (`uv python find 3.14` nennt den Pfad).

**Lange Pfade.** Ohne Gegenmaßnahme begrenzt Windows Pfade auf 260 Zeichen; tiefe Ordnerbäume scheitern dann schon beim Auschecken oder beim Lesen. Den Werkzeug-Klon kurz halten (z. B. `C:\tools\wikitila`) und für tiefe Vaults lange Pfade freischalten: in Windows über die Registrierung (`HKLM\SYSTEM\CurrentControlSet\Control\FileSystem`, `LongPathsEnabled = 1`) oder die Richtlinie „Win32-Lange Pfade aktivieren“, in Git mit `git config --system core.longpaths true`.

**Zeilenenden.** Das Repo legt Zeilenenden per `.gitattributes` auf LF fest, auch beim Auschecken unter Windows (`core.autocrlf`). `install.sh` und `./wikitila` laufen dadurch direkt unter Git Bash.

**Ausgabe.** Die Befehle schreiben immer UTF-8, auch in Pipes und umgeleiteten Dateien. Python nutzte in Pipes sonst die Codepage des Systems, und Zeichen wie `→` oder `≥` ließen den Aufruf abbrechen. Wer die Ausgabe in Windows PowerShell (5.1) weiterverarbeitet, stellt davor `[Console]::OutputEncoding = [Text.Encoding]::UTF8`, damit die Bytes als UTF-8 gelesen werden.

**Cloud-Platzhalter.** OneDrive („Files On-Demand“) und Google Drive im Streaming-Modus halten Dateien ohne lokalen Inhalt als Platzhalter; der erste `build` lädt beim Indexieren den ganzen Bestand herunter. Den Ordner vorher vollständig lokal verfügbar machen oder das einplanen, und `.wikitila/` von der Synchronisation ausschließen (siehe [Betrieb und Pflege](operations.de.md#cloud-laufwerke-und-netzwerkordner)).

## Verifikation

```bash
python3 wikitila.py --root . status             # Index-Stand
python3 wikitila.py --root . manifest           # Coverage-Report (Scope, Ausschlüsse)
python3 wikitila.py --root . check              # Index-/Quellstand-Abgleich (Exit 1 bei Drift)
python3 wikitila.py --root . doctor             # Gesundheitsprüfung: Index, Register, Graph, Scope, Cloud-Endpunkte (Exit 1 bei Befund)
python3 wikitila.py --root . verify --all       # Links, wörtliche Zitate und Zahlen gegen Originale prüfen
python3 wikitila.py --root . triage             # Offene menschliche Entscheidungsliste (Register & Prüf-Befunde)
python3 wikitila.py --root . coverage "Frage"   # Antwortabdeckung vorab (Coverage-Note)
bash tools/gates.sh                             # Alle sechs Qualitäts-Gates (Unit-Tests, ruff, Demo-Build/-Katalog/-Lint, LC_ALL=C)
```

## Fehlerbehebung

| Symptom | Ursache | Lösung |
|---|---|---|
| `check` endet mit Exit 1 | Index und Quellstand weichen ab (seit 0.5.0; vorher meldete `check` Drift nur im Text) | `build`, dann `check` wiederholen; Listen mit `check --json` |
| `FEHLER: … liegt nicht auf diesem Rechner … --allow-cloud` (wikitila_graph.py) | Cloud-Backend ohne Freigabe | nur freigeben, wenn der Kopf jedes Dokuments den Rechner verlassen darf (siehe Betrieb und Pflege) |
| Nach dem Upgrade auf 0.5.0 fehlen Dateien im Index | sie liegen in einem versteckten Ordner (seit 0.5.0 außerhalb des Scope) | gewollt? sonst `[corpus] include_hidden` oder den Ordner sichtbar anlegen |
| `python3` meldet nur „Python was not found“ (Windows) | `python3` ist der Alias des Microsoft Store, kein Python | `python` oder `py -3` verwenden; `install.sh` und `./wikitila` wählen selbst (Abschnitt [Windows](#windows)); Python von python.org oder über `uv` |
| `FEHLER: kein geeigneter Python-Interpreter gefunden …` (`install.sh`, `./wikitila`) | keiner der Kandidaten genügt (Version < 3.11, kein sqlite3/FTS5, nur Store-Stub) | Meldung nennt alle geprüften Kandidaten mit Grund; `PYTHON=/pfad/zu/python3.11+` setzen |
| `no such module: fts5` | Python ohne FTS5 | anderes Python ≥ 3.11, z. B. `PYTHON=/usr/bin/python3` |
| `build` findet 0 Dateien | `--root` falsch oder `.graphifyignore` schließt alles aus | Pfad und Ignore-Datei prüfen |
| Treffer aus gelöschten Dateien | Index veraltet | `build` ausführen |
| Graph-Lauf endet mit Exit 1 (`FERTIG n ok, m fehlgeschlagen, … — erste Ursache: …`) | Dokumente sind gescheitert (Ollama gestoppt, Modell fehlt, keine gültige JSON-Antwort) | erste Ursache lesen, `ollama list`, `run` erneut (setzt fort); Details in `graphify-out/wikitila_run.log` |
| Entitäts-Zuordnungen 0 | `graph.json` nicht neu gebaut | erst `wikitila_graph.py build`, dann `wikitila.py build` |
| Entitäts-Zuordnungen bleiben niedrig, Graphify warnt `… has invalid file_type 'concept' …` | alter Graph-Cache (Backslash-Pfade, `concept`-Knoten) | `python3 wikitila_graph.py migrate-cache --write`, dann `wikitila_graph.py build` und `wikitila.py build` |
| `FEHLER: Kein Index …` / `Index ist leer` (Exit-Code 2) | `build` noch nicht gelaufen oder Scope leer | `build` ausführen, `include_ext`/Ignore-Muster prüfen |
| `FEHLER: Konfiguration fehlerhaft` | `wikitila.toml` ist kein gültiges TOML | Zeile/Spalte aus der Meldung korrigieren |
| `Hinweis: Authority-Register …` | Register unlesbar oder Eintrag ungültig | JSON und Feldtypen prüfen (siehe docs/authority-register.de.md) |

Weitere Fälle (gesperrter Index, nicht lesbare Dateien, Graph-Hinweise in `status`, leere Frage): [Fehlerkatalog in Betrieb und Pflege](operations.de.md#fehlerkatalog).

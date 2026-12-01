# Betrieb und Pflege (Deutsch)

## Rhythmus

| Wann | Was | Dauer |
|---|---|---|
| nach jeder Arbeitssitzung mit neuen/geänderten Dateien | `python3 wikitila.py --root <ordner> build` (inkrementell) | Sekunden |
| monatlich | `python3 wikitila.py --root <ordner> manifest` — Coverage und Ausschlüsse prüfen | unter 1 Minute |
| vor belastbaren Antworten / in Hooks | `python3 wikitila.py --root <ordner> check` — Drift erkennen | unter 1 Minute |
| nach Arbeitssitzungen mit neuen Dateien | `python3 wikitila.py --root <ordner> lint --all` — Schreibseite: Frontmatter-Konvention (Verstöße nachziehen, Hinweise optional) | Sekunden |
| nach größeren Änderungen oder wöchentlich | Graph: `wikitila_graph.py run` (nur geänderte Dateien; endet mit Exit 1, wenn Dokumente scheiterten), dann `build`, dann `wikitila.py build` | Minuten |

Unter Windows heißt der Interpreter `python` oder `py -3` statt `python3` (siehe [Installation](installation.de.md#windows)); `./install.sh` und der Wrapper `./wikitila` wählen ihn selbst.

**Nach einem Upgrade von LLM-Wikitila** baut der erste `build` den Index einmal vollständig neu, wenn sich das Indexformat geändert hat (Meldung `Indexformat … → …: Vollneubau`, ADR-006). `status` und `check` melden ein veraltetes Format vorher. Ein Graph-Cache aus einer Version vor der Umstellung auf POSIX-Pfade und `rationale`-Knoten wird mit `wikitila_graph.py migrate-cache` berichtet und mit `--write` umgeschrieben (siehe [Installation](installation.de.md)). Wer Embedding nutzt, führt danach `embed` erneut aus.

**Exit-Codes:** 0 = ok · 1 = Prüfkriterium verletzt: `lint` hat Verstöße, `validate_catalog.py --gate` ist nicht bestanden, `wikitila_graph.py run` hat gescheiterte Dokumente · 2 = Bedien-, Konfigurations- oder Umgebungsfehler (Meldung `FEHLER: …`, kein Traceback), z. B. fehlender Index oder eine Frage ohne Suchbegriff; in `wikitila_graph.py` ebenso (fehlendes Graphify, Ollama nicht erreichbar, Ordner nicht gefunden) · 130 = abgebrochen (Strg-C). `check` bleibt bei Drift (auch bei nicht lesbaren Einträgen) bewusst 0 und meldet beides im Text.

Kein Dienst, kein Autostart nötig. Für Automation genügt ein Cron-Eintrag oder Git-Hook, der `build` aufruft; der Graph-Lauf gehört nicht in einen Hook (GPU, lange Laufzeit).

## Wie Agenten es nutzen

1. `python3 wikitila.py --root <ordner> search "<Frage>" -k 5 --json` liefert Datei, Überschrift, Passagen und Grund.
2. Nur die genannten Dateien öffnen — die Originalpassage ist das Zitat.
3. Zusammenhänge: `graphify path "A" "B"` und `graphify explain "X"` auf `graphify-out/graph.json` (nur wenn der Graph gebaut wurde).
4. Flags lesen: `überholt durch …` → neuere Datei lesen; `kanonisch` → maßgebliche Quelle; `veraltet`/`Gültigkeit nicht bestätigt` → fachliche Gültigkeit offen.
5. `Antwortstatus` lesen: `nicht_belegt` → keine belastbare Antwort; `widersprüchlich` → mehrere Werte mit Auflösung; `belegt_gueltigkeit_unbestaetigt` → Beleg da, Gültigkeit offen. Die Hinweise `Begriffe ohne Treffer …`, `Begriffe nicht im Top-1-Ergebnis …` und `Begriffe ohne ko-lokalen Beleg …` (`term_coverage`/`uncovered`) zeigen, wo der Agent selbst abstimmen muss. Vor der eigentlichen Suche kann `wikitila.py coverage "Frage"` die Abdeckung billig prüfen.
6. `warnings` lesen: Die Warnung `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` heißt, dass ein Teil des Index von unbekannter Frische ist (siehe [Unlesbare Dateien](#unlesbare-dateien)).

## Konflikt- und Freshness-Auflösung

**Freshness:** zeitabhängige Fakten (Preise, Rechtsstand, Kennzahlen) erhalten im Register `stale_after` + `verified_at`. Überschritten → Antwortstatus „belegt, aktuelle Gültigkeit nicht bestätigt“. Ein frischer Index beweist nur die Einlesung aktueller Dateien — nie die fachliche Gültigkeit.

**Konflikt:** beide Werte mit Quelle, Datum und Authority sichtbar machen; Auflösung über das Register (`supersedes`/`superseded_by` + `authority_confirmed` durch den Owner). Widersprüche werden nie still durch Mehrheit, Graph oder Modell aufgelöst.

**Aufgelöste Ablösung sichtbar machen.** `widersprüchlich` heißt „mehrere Werte gefunden, Auflösung sichtbar“ — nicht „die Quellen widersprechen sich unerklärt“. Der Status gilt auch, wenn eine abgelöste Datei im Ergebnis steht; das ist kein Fehler der Abnahme. Die Suche zeigt die Auflösung seit 0.4.2 in zwei Feldern:

| Feld | Bedeutung |
|---|---|
| `superseded_in_results` | Pfade der abgelösten Dateien, die im Ergebnis stehen |
| `resolved_by_authority` | `true`, wenn **jede** abgelöste Datei ihre Nachfolgerin ebenfalls im Ergebnis hat |

Im Text steht dazu eine Zeile `Auflösung: <alt> → <neu> (Nachfolgerin im Ergebnis)` oder `(Nachfolgerin nicht im Ergebnis)`. Bei `resolved_by_authority: true` nennt der Agent beide Werte mit Quellen und die Nachfolgerin als aktuellen Stand. Bei `false` fehlt die Nachfolgerin im Ergebnis: sie gezielt suchen (Pfad aus `superseded_by` oder dem Register) oder die Aussage offen lassen.

## Betriebsszenarien

### Ein-Index-Betrieb mit Bedarfs-Brücke

Ein großer Quellbestand (Archiv, Rohdaten, z. B. `raw/`) muss nicht dauerhaft indexiert sein. Das Muster: **ein** gepflegter Index für das Wiki; das Archiv bleibt unverändert und wird nur für die seltene Belegrecherche indexiert.

1. **Archiv aus dem Scope nehmen.** `.graphifyignore` im Ordner erhält eine Zeile wie `raw/`. Dieselbe Datei gilt für Suche und Graph.
2. **Index außerhalb des Archivs anlegen.** `WIKITILA_CONFIG` zeigt auf eine Config, deren `[index] db` außerhalb des Archivs liegt. `build` legt nur diese Datei an, `manifest` schreibt `source_manifest.json` daneben — das Archiv bleibt unverändert.

```bash
# einmalig: Config außerhalb des Archivs anlegen (Pfad beliebig, nur nicht im Archiv)
cat > /pfad/außerhalb/archiv.toml <<'EOF'
[index]
db = "/pfad/außerhalb/archiv-index/index.db"
EOF

# bei Bedarf: Archiv-Index bauen und durchsuchen
WIKITILA_CONFIG=/pfad/außerhalb/archiv.toml python3 wikitila.py --root /pfad/zum/archiv build
WIKITILA_CONFIG=/pfad/außerhalb/archiv.toml python3 wikitila.py --root /pfad/zum/archiv search "Begriff" -k 5
```

Dabei gilt: `WIKITILA_CONFIG` **ersetzt** die `wikitila.toml` des Ordners vollständig, alle übrigen Werte gelten aus den Vorgaben. `.graphifyignore` und `authority_register.json` werden weiter aus dem Ordner gelesen. Ein relativer `db` wäre relativ zu `--root`; `~` wird nicht aufgelöst — also einen absoluten Pfad oder `../…` angeben.

3. **Selten auffrischen.** Der Erstbau eines großen Archivs dauert Minuten bis Stunden und gehört nicht in einen nächtlichen Cron mit engem Zeitlimit. Archivindizes wöchentlich oder vor einer Recherche auffrischen, nicht im täglichen Rhythmus.
4. **Im Archiv ist ripgrep der Standardweg.** Für schnelles Nachschlagen genügt `rg -i "Suchbegriff" raw/`. Der Index lohnt sich, wenn Passagen mit Antwortstatus und Register-Auflösung gebraucht werden (Belegrecherche).

### Gleichzeitige Schreiber

`build` und `check` sind gegen gleichzeitige Schreiber **nicht atomar**: Schreibt eine andere Sitzung, ein Sync oder ein Hook zwischen `build` und `check` eine Datei, meldet `check` Drift, obwohl der Index eben gebaut wurde. Das ist korrektes Verhalten (der Index hängt hinterher), kein Fehler. **Drift direkt nach einem Build einmal wiederholen** (`build`, dann `check`), bevor der Befund gilt — in Cron-Launchern nicht beim ersten Drift neu bauen oder alarmieren.

Läuft ein anderer `build` noch, wartet der Aufruf bis zu 30 s auf die Indexdatei und meldet es dann mit einem eigenen Hinweis („ein anderer build läuft noch (30 s gewartet)“): warten, bis der andere Build endet, dann erneut.

### Cloud-Laufwerke und Netzwerkordner

- **`.wikitila/` von der Synchronisation ausschließen** (OneDrive, Dropbox, Google Drive, Syncthing). Der Index ändert sich bei jedem Build, ist auf anderen Geräten unbrauchbar und enthält Volltext — Dauer-Sync umsonst.
- **Nach Bedarf geladene Platzhalter laden beim Indexieren den ganzen Bestand herunter.** Bei OneDrive („Files On-Demand“) oder Google Drive im Streaming-Modus sind Dateien ohne lokalen Inhalt für den `build` trotzdem Dateien: Der erste Build holt sie alle — Traffic und Zeit bei großen Ordnern. Entweder den Ordner vorher vollständig lokal verfügbar machen („Immer auf diesem Gerät behalten“) oder das einplanen. Offline-Platzhalter scheitern beim Lesen und bleiben als letzter Indexstand im Index (siehe unten).
- **Netzwerkordner (SMB, NFS) bauen langsam**: Jede Datei wird gelesen und gehasht. Für den Dauerbetrieb einen lokalen Ordner indexieren oder größere Intervalle wählen.

## Unlesbare Dateien

Schlägt das Lesen einer Datei oder eines Ordners während `build` fehl — gesperrt von einem Programm, Cloud-Platzhalter offline, fehlende Rechte —, verschwindet sie **nicht** aus dem Index: Sie behält ihren letzten Indexstand (ADR-012). Ein Lesefehler wäre sonst von einer Löschung nicht zu unterscheiden; deshalb wird er gemeldet, statt geraten zu werden.

| Befehl | Was erscheint |
|---|---|
| `build` | Warnung auf stderr: `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) — letzter Indexstand bleibt im Index: …`; mit `--json` steht die Liste der Pfade im Schlüssel `unreadable` |
| `status` | `Hinweis: Beim letzten Build nicht lesbar (letzter Indexstand): …` |
| `check` | Zeile `Nicht lesbar: N …`; zählt als Drift, der Exit-Code bleibt 0 |
| `search` | Warnung `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` |
| `lint --all` | überspringt Unlesbare; im Text `, N nicht lesbar` (nur bei N > 0), im JSON die Zahl im Schlüssel `unreadable` |

Der betroffene Teil des Index ist von unbekannter Frische: Fundstellen daraus mit Vorsicht zitieren und am Original prüfen. **Lösung:** Datei entsperren, Platzhalter lokal verfügbar machen oder Rechte setzen, dann `build` — der Eintrag wird neu gelesen, und die Warnung verschwindet. Erst wenn die Datei wieder lesbar oder sicher fehlt, hebt der nächste `build` den Zustand auf.

**Kein letzter Stand nach einem Vollneubau:** Entleert ein Formatwechsel den ganzen Index (ADR-006), gibt es nichts zu behalten. Die Einträge fehlen dann im Index, die Warnung sagt `fehlen nach dem Vollneubau im Index`, und `search` gibt keinen entsprechenden Hinweis. Der nächste `build` liest sie erneut, sobald sie lesbar sind.

**Dauerhaft unlesbar:** Ein Ordner, der nie lesbar wird (z. B. ohne Rechte), hält `check` dauerhaft bei Drift. Ist das gewollt, ihn in `.graphifyignore` eintragen.

## Maschinenlesbare Ausgaben

Mit `--json` steht auf stdout **nur das JSON-Objekt**; Warnungen und Hinweise gehen weiter auf stderr (und stehen, wo genannt, zusätzlich im Objekt). Ausgaben nie per Textsuche auswerten — Schlüssel verwenden.

| Befehl | Schlüssel |
|---|---|
| `search --json` | `results` (je Treffer Datei, `heading`, `passages`, `score`, `why`), `answer_status`, `superseded_in_results`, `resolved_by_authority`, `unmatched_terms`, `top1_missing_terms`, `term_coverage`, `uncovered`, `uncovered_hint`, `trace`, `bm25_top`, `note`, `warnings`, `ms` |
| `build --json` | `format`, `version`, `full_rebuild` (wahr bei formatbedingtem Vollneubau), `files`, `changed`, `removed` (Liste), `unreadable` (Liste), `chunks`, `link_edges`, `entity_assignments`, `seconds` |
| `status --json` | `version`, `index_format`, `format_current`, `built`, `files`, `chunks`, `link_edges`, `entity_assignments`, `vectors`, `hints` (Liste der Hinweise, zusätzlich als Text), `graph` mit `present`, `documents`, `entity_edges`, `resolved_entity_edges`, `only_index`, `only_graph` (bei unlesbarer `graph.json` sind die Zahlen `null`) |
| `manifest --json` | das Manifest-Objekt, dasselbe das `manifest` als `.wikitila/source_manifest.json` schreibt |
| `lint --all --json` | `checked`, `ok`, `notes`, `violations`, `excluded`, `unreadable`, `files` (je Datei `path`, `errors`, `notes`) |
| `lint <datei> --json` | `path`, `errors`, `notes`; bei ausgenommenen Dateien zusätzlich `excluded: true` |

Noch nicht maschinenlesbar: `check` meldet Drift und nicht lesbare Einträge im Text (Exit-Code 0).

## Schreibseite: generierte Dateien und Workflow-Status

- **Erzeugte Dateien nie von Hand anpassen** (Auszüge, Teile, Scaffoldings aus einem Generator, z. B. ein Ordner `.wikitila-parts/`). Für sie gibt es zwei Wege: in `wikitila.toml` unter `[lint] exclude` ausnehmen (Muster auf Dateiname oder relativen Pfad, ohne Groß-/Kleinschreibung, z. B. `".wikitila-parts/*"`) oder vom Erzeuger eine `description` schreiben lassen, damit sie die Konvention erfüllen.
- **`status_values` ist konfigurierbar.** Die Vorgabe `draft`, `stable`, `deprecated`, `superseded` ist eine Empfehlung, kein Gesetz: Workflow-Status eines Projekts (offen, laufend, geparkt, wartet-auf-…) sind legitim — sie in `status_values` aufnehmen. Ein Status außerhalb der Liste ist ein Hinweis, kein Verstoß, und beeinflusst den Exit-Code nicht. `superseded` wertet der Index ab.
- **Ziel:** `lint --all` ohne Verstöße. Hinweise sind erlaubt.

## Fehlerkatalog

| Symptom | Ursache | Lösung |
|---|---|---|
| `no such module: fts5` / `kein sqlite3-Modul` | Python ohne SQLite/FTS5 (z. B. selbst gebautes pyenv) | anderes Python ≥ 3.11, z. B. `PYTHON=/usr/bin/python3` |
| `FEHLER: …` mit Exit 2 direkt beim Aufruf, die Frage ist leer oder nur Stoppwörter | `search`/`coverage` ohne Suchbegriff | Frage mit mindestens einem Suchbegriff stellen — ein Bedienfehler ist kein Antwortstatus |
| Meldung mit „ein anderer build läuft noch (30 s gewartet)“ | Indexdatei gesperrt: ein anderer `build` hält sie länger als 30 s | warten, bis der andere Build endet, dann erneut |
| `Konfiguration fehlerhaft: … erwartet …` | falscher Typ in `wikitila.toml` (z. B. `require = "title"` statt Liste) | Wert laut `config.example.toml` setzen |
| `Warnung: unbekannte Sektion/unbekannter Schlüssel` | Tippfehler in `wikitila.toml` | Schreibweise prüfen — der Wert wirkt sonst nicht |
| `SQLite: file is not a database` / `malformed` | Index beschädigt | `.wikitila/` löschen, `build` |
| `Register-Pfad nicht im Index` (status) | Tippfehler, Datei verschoben oder ignoriert | Pfad im Register korrigieren |
| `build` findet 0 Dateien | `--root` falsch / `.graphifyignore` schließt alles aus | Pfade prüfen |
| Treffer aus gelöschten Dateien | Index veraltet | `build` |
| `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) …` (build) | Datei oder Ordner ließ sich nicht lesen; letzter Indexstand bleibt | [Unlesbare Dateien](#unlesbare-dateien): entsperren, verfügbar machen, Rechte setzen, `build` |
| `Nicht lesbar: N …` (check) | dasselbe aus Sicht des Abgleichs | wie oben |
| `N Datei(en)/Ordner beim letzten Build nicht lesbar` (search) | dasselbe aus Sicht der Suche | Fundstellen daraus am Original prüfen; Ursache beheben, `build` |
| Fundstellen zeigen Passwörter | `mask_secrets` aus | `[privacy] mask_secrets = true` |
| Entitäts-Zuordnungen 0 | `graph.json` nicht neu gebaut | erst `wikitila_graph.py build`, dann `wikitila.py build` |
| Entitäts-Zuordnungen auffällig niedrig (im Verhältnis zu den Dokument-Knoten) | Graph-Pfade passen nicht zum Index (alter Cache) oder Scope weicht ab | `status` lesen (Graph-Hinweise), dann die folgenden zwei Zeilen |
| `Graph: N Dokument-Knoten mit Entitäts-Kanten passen zu keiner indexierten Datei (Pfadformat oder Scope?) — Beispiel: …` (status) | Der Graph kennt Dokumente, die der Index nicht führt: Alter Cache mit Backslash-Pfaden oder Scope-Abweichung | `wikitila_graph.py migrate-cache` (berichtet), bei Befund `--write`, dann `wikitila_graph.py build` und `wikitila.py build`; sonst Scope prüfen (`.graphifyignore`, versteckte Ordner) |
| `Graph und Index weichen ab: N indexierte Dateien ohne Dokument-Knoten im Graph (noch nicht extrahiert?), M Dokument-Knoten ohne Index-Datei (gelöscht, ignoriert oder versteckt?)` (status) | Graph und Index decken nicht denselben Bestand | noch nicht extrahierte Dateien: `wikitila_graph.py run`; sonst Scope angleichen |
| `FERTIG n ok, m fehlgeschlagen, … — erste Ursache: … — Details in graphify-out/wikitila_run.log` (Exit 1) | Graph-Lauf: Dokumente sind gescheitert (Ollama gestoppt, Modell fehlt, keine gültige JSON-Antwort) | erste Ursache auf der Konsole lesen, `ollama list`, Lauf neu starten (setzt fort) |
| Graphify: `… has invalid file_type 'concept' - must be one of ['code','document','image','paper','rationale']` | Graph-Cache aus der Zeit vor der Umstellung: Entitäts-Knoten tragen noch `file_type: concept` | `wikitila_graph.py migrate-cache --write`, dann `wikitila_graph.py build` und `wikitila.py build` |

## Sicherheit

- Der Index (`.wikitila/index.db`) enthält Volltext (unmaskiert) — wer ihn weitergibt, gibt Inhalte weiter. `.wikitila/` gehört in die `.gitignore` des Ziel-Ordners; `install.sh` trägt es dort ein, wenn der Ordner ein Git-Repo ist.
- Maskiert werden alle Textfelder der Ausgabe: Passagen, Überschriften, Titel, Entitäts-Labels in `why`.
- **Was `mask_secrets` abdeckt — und was nicht.** Maskiert werden heuristisch Schlüssel und Passwörter: Muster wie `sk-…`, `AKIA…`, GitHub- und Slack-Token, `passwort: …`, `token = …`, `api_key: …` sowie sehr lange alphanumerische Zeichenketten. **Nicht** maskiert werden E-Mail-Adressen, Telefonnummern und weitere personenbezogene Daten (Namen, Adressen, Kundenbezüge): Sie stehen als Volltext im Index und erscheinen unverändert in Passagen, Überschriften und Titeln. Wer solche Daten im Ordner hat, muss das bei der Weitergabe von Ausgaben bedenken — an Agenten, in Chats oder an Cloud-Modelle. Secrets und Kontaktdaten gehören nicht in Markdown.
- Symlinks, die aus dem Ordner herausführen (oder ins Leere zeigen), werden nicht indexiert und im Manifest als `symlink_outside_root` gezählt. Symlinks innerhalb des Ordners bleiben erlaubt.
- Dateien über 600.000 Bytes werden übersprungen (vor dem Lesen geprüft; `build`, `check` und `manifest` zählen gleich).
- Lesebefehle (`search`, `coverage`, `eval`, `embed`, `status`) legen keinen Index an, und ein nicht vorhandener `--root` wird nicht angelegt: Fehlt er oder ist er leer, endet der Aufruf mit Exit-Code 2 statt mit einem scheinbaren `nicht_belegt`. Eine Frage ohne Suchbegriff endet ebenfalls mit Exit 2.
- Fundstellen maskieren Schlüssel und Passwörter (`mask_secrets`, Vorgabe an); die Dateien selbst bleiben auffindbar.
- Alles läuft lokal, nichts geht an eine Cloud.

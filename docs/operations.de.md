# Betrieb und Pflege (Deutsch)

## Rhythmus

| Wann | Was | Dauer |
|---|---|---|
| nach jeder Arbeitssitzung mit neuen/geänderten Dateien | `python3 wikitila.py --root <ordner> build` (inkrementell) | Sekunden |
| vor belastbaren Antworten / in Hooks | `python3 wikitila.py --root <ordner> check` — Drift erkennen (Exit 1 bei Drift) | unter 1 Minute |
| nach Arbeitssitzungen mit neuen Dateien | `python3 wikitila.py --root <ordner> lint --all` — Schreibseite: Frontmatter-Konvention (Verstöße nachziehen, Hinweise optional) | Sekunden |
| monatlich | `python3 wikitila.py --root <ordner> manifest` (Coverage und Ausschlüsse) und `doctor` (Gesundheitsprüfung) | unter 1 Minute |
| nach größeren Änderungen oder wöchentlich | Graph: `wikitila_graph.py run` (nur geänderte Dateien; endet mit Exit 1, wenn Dokumente scheiterten), dann `build`, dann `wikitila.py build` | Minuten |

Unter Windows heißt der Interpreter `python` oder `py -3` statt `python3` (siehe [Installation](installation.de.md#windows)); `./install.sh` und der Wrapper `./wikitila` wählen ihn selbst, `wikitila.cmd` ist der Einstieg für cmd und PowerShell.

**Nach einem Upgrade von LLM-Wikitila** baut der erste `build` den Index einmal vollständig neu, wenn sich das Indexformat geändert hat (Meldung `Indexformat … → …: Vollneubau`, ADR-006). `status`, `check` und `doctor` melden ein veraltetes Format vorher. Ein Graph-Cache aus einer Version vor der Umstellung auf POSIX-Pfade und `rationale`-Knoten wird mit `wikitila_graph.py migrate-cache` berichtet und mit `--write` umgeschrieben (siehe [Installation](installation.de.md)). Wer Embedding nutzt, führt danach `embed` erneut aus. Nach dem Wechsel auf 0.5.0 zusätzlich: Im ersten `build`-Bericht die Zahl „entfernt“ prüfen — versteckte Ordner sind seither standardmäßig aus dem Scope (siehe unten).

**Nach dem Wechsel auf 0.7.0** baut der erste `build` ebenfalls vollständig neu (Indexformat 4 → 5: Beim Chunking entfällt nichts mehr). Dazu drei Dinge wissen: (1) Die Register-Alias-Regel ist ein Wort-Treffer (ADR-014) — ein Eintrag, der nur über `note` oder einen Teilstring in `scope` gefunden wurde, hebt seine kanonische Datei nicht mehr; wer das alte Verhalten vergleichen will, setzt `[authority] alias_match = "teilstring"`, und `doctor` sagt mit `REGISTER_NOTE_OHNE_WIRKUNG`, welche Wörter aus `note` vorher gewirkt hätten (siehe [Authority-Register](authority-register.de.md)). (2) `init` trägt jetzt auch `graphify-out/` in die `.gitignore` ein — Bestandsordner einmal `init` laufen lassen oder die Zeile von Hand ergänzen. (3) `check --json` und `status --json` haben den neuen Schlüssel `options_changed` (leer, solange die Index-Optionen mit dem letzten Build übereinstimmen).

**Exit-Codes:** 0 = ok · 1 = Prüfkriterium verletzt: `check` hat Drift (neu, geändert, entfernt, veraltetes Format, geänderte Index-Optionen oder nicht lesbar), `lint` hat Verstöße, `doctor` hat einen Befund, `validate_catalog.py --gate` ist nicht bestanden, `wikitila_graph.py run` hat gescheiterte Dokumente · 2 = Bedien-, Konfigurations- oder Umgebungsfehler (Meldung `FEHLER: …`, kein Traceback), z. B. fehlender Index, eine Frage ohne Suchbegriff oder ein Cloud-Backend ohne `--allow-cloud`; in `wikitila_graph.py` ebenso (fehlendes Graphify, Dienst nicht erreichbar, Ordner nicht gefunden) · 130 = abgebrochen (Strg-C).

**Änderung in 0.5.0:** `check` blieb bisher bei Drift bewusst bei Exit 0 und meldete ihn nur im Text. Jeder Aufrufer, der nur den Exit-Code kennt, hielt einen driftenden Index für gesund. Seit 0.5.0 gilt Exit 1 (ADR-007). Wer nur berichten will, hängt `|| true` an oder wertet `check --json` aus.

## Betriebsschleife (Automation)

Kein Dienst, kein Autostart nötig. Eine Schleife aus `build` und `check` genügt; der Graph-Lauf gehört nicht in einen Hook (GPU, lange Laufzeit). `init` und `build` warten bis zu 30 s auf eine gesperrte Indexdatei.

```bash
# Cron, systemd-Timer, Git-Hook: bauen, dann prüfen. Exit 0 = aktuell, 1 = Drift bleibt (gleichzeitiger Schreiber?).
python3 wikitila.py --root <ordner> build && python3 wikitila.py --root <ordner> check
```

```powershell
# Windows-Aufgabe im Taskplaner: bauen, dann den Drift per Exit-Code auswerten
py -3 wikitila.py --root "C:/pfad/zum/ordner" build; py -3 wikitila.py --root "C:/pfad/zum/ordner" check
if ($LASTEXITCODE -eq 1) { Write-Warning "Index und Quellstand weichen ab: build wiederholen" }
```

Bleibt nach dem eigenen `build` Drift, schreibt gerade eine andere Sitzung: `check` einmal wiederholen, bevor der Befund gilt (siehe [Gleichzeitige Schreiber](#gleichzeitige-schreiber)). Ein Vault mit zwei Ebenen (Wiki und Archiv) braucht kein eigenes Refresh-Skript: die Schleife je Ebene aufrufen; eine fehlende Ebene überspringt der Aufrufer einfach.

## Wie Agenten es nutzen

1. `python3 wikitila.py --root <ordner> search "<Frage>" -k 5 --json` liefert Datei, Überschrift, Passagen und Grund.
2. Nur die genannten Dateien öffnen — die Originalpassage ist das Zitat.
3. Zusammenhänge: `graphify path "A" "B"` und `graphify explain "X"` auf `graphify-out/graph.json` (nur wenn der Graph gebaut wurde). In `search` wirkt der Graph nur als Erweiterung vorhandener Text-Treffer — er ist kein Rückfall. Bei `nicht_belegt`: umformulieren (`unmatched_terms`, `coverage`) → `rg -i` → `graphify explain`/`path` für Kandidaten-Dateien → abstimmen; ein Graph-Ergebnis ist nie der Beleg, sondern die Passage in der geöffneten Datei.
4. Flags lesen: `überholt durch …` → neuere Datei lesen; `kanonisch` → maßgebliche Quelle; `veraltet`/`Gültigkeit nicht bestätigt` → fachliche Gültigkeit offen.
5. `Antwortstatus` lesen: `nicht_belegt` → keine belastbare Antwort; `widersprüchlich` → mehrere Werte mit Auflösung; `belegt_gueltigkeit_unbestaetigt` → Beleg da, Gültigkeit offen. Die Hinweise `Begriffe ohne Treffer …`, `Begriffe nicht im Top-1-Ergebnis …` und `Begriffe ohne ko-lokalen Beleg …` (`term_coverage`/`uncovered`) zeigen, wo der Agent selbst abstimmen muss. Vor der eigentlichen Suche kann `wikitila.py coverage "Frage"` die Abdeckung billig prüfen.
6. `warnings` lesen: Die Warnung `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` heißt, dass ein Teil des Index von unbekannter Frische ist (siehe [Unlesbare Dateien](#unlesbare-dateien)).
7. Im Zweifel `doctor` laufen lassen: Er sagt in einem Lauf, ob Index, Register, Graph und Scope in Ordnung sind, und nennt zu jedem Befund den nächsten Schritt.
8. Listenfragen („Welche X gibt es?“, „Wie viele Y?“) liefern als Top-1 oft eine Navigations- oder Index-Seite — das ist korrekt: Ihre Links sind der Beleg, die Antwort steht in den verlinkten Seiten. Eine Navigationsseite enthält keine Inhalte; `term_coverage` ist für sie strukturell nicht erreichbar und kein Ranking-Fehler.

## Konflikt- und Freshness-Auflösung

**Freshness:** zeitabhängige Fakten (Preise, Rechtsstand, Kennzahlen) erhalten im Register `stale_after` + `verified_at`. Überschritten → Antwortstatus „belegt, aktuelle Gültigkeit nicht bestätigt“. Ein frischer Index beweist nur die Einlesung aktueller Dateien — nie die fachliche Gültigkeit.

**Konflikt:** beide Werte mit Quelle, Datum und Authority sichtbar machen; Auflösung über das Register (`supersedes`/`superseded_by` + `authority_confirmed` durch den Owner). Widersprüche werden nie still durch Mehrheit, Graph oder Modell aufgelöst.

**Aufgelöste Ablösung sichtbar machen.** `widersprüchlich` heißt „mehrere Werte gefunden, Auflösung sichtbar“ — nicht „die Quellen widersprechen sich unerklärt“. Der Status gilt auch, wenn eine abgelöste Datei im Ergebnis steht; das ist kein Fehler der Abnahme. Die Suche zeigt die Auflösung in zwei Feldern:

| Feld | Bedeutung |
|---|---|
| `superseded_in_results` | Pfade der abgelösten Dateien, die im Ergebnis stehen |
| `resolved_by_authority` | `true`, wenn **jede** abgelöste Datei ihre Nachfolgerin ebenfalls im Ergebnis hat |

Im Text steht dazu eine Zeile `Auflösung: <alt> → <neu> (Nachfolgerin im Ergebnis)` oder `(Nachfolgerin nicht im Ergebnis)`. Bei `resolved_by_authority: true` nennt der Agent beide Werte mit Quellen und die Nachfolgerin als aktuellen Stand. Bei `false` fehlt die Nachfolgerin im Ergebnis: sie gezielt suchen (Pfad aus `superseded_by` oder dem Register) oder die Aussage offen lassen.

**Antwort-Tor-Regel (Opt-in, ADR-008).** Die Suche verbindet die Begriffe einer Frage mit ODER; dadurch gibt es zu fast jeder Frage einen Treffer, und der Status lautet `belegt`, sobald ein Treffer da ist — auch wenn die Frage der Vault nicht beantworten kann. In einer Partnerinstallation waren es 10 von 10 Negativ-Fällen. Mit der Regel wird eine Frage `nicht_belegt`, wenn ein Begriff im Index unbekannt ist, lang genug und die Term-Abdeckung zu niedrig:

```toml
[rank]
abstain_min_len = 7        # Vorgabe 0 = aus. Ein im Index unbekannter Begriff ab dieser Länge …
abstain_max_coverage = 0.5 # … zusammen mit term_coverage darunter ergibt nicht_belegt.
```

Die Ergebnisse bleiben sichtbar; `trace.gate` nennt den Begriff. Die Regel ist abgeschaltet, bis sie am eigenen Vault gemessen ist: Schwellen am Kalibrierungsteil des Katalogs wählen (`validate_catalog.py --split`, dann `--sweep-gate`) und am Holdout bestätigen — keine Fehl-Abstention bei positiv/authority. Sie fängt Fragen mit einem fremden Begriff, keine nahe am Thema („Safe Zones für Pinterest“: Begriff unbekannt, Abdeckung hoch). Dafür bleibt der Agent zuständig, mit `unmatched_terms`, `top1_missing_terms` und `term_coverage`.

## Betriebsszenarien

### Ein-Index-Betrieb mit Bedarfs-Brücke

Ein großer Quellbestand (Archiv, Rohdaten, z. B. `raw/`) muss nicht dauerhaft indexiert sein. Das Muster: **ein** gepflegter Index für das Wiki; das Archiv bleibt unverändert und wird nur für die seltene Belegrecherche indexiert.

1. **Archiv aus dem Scope nehmen.** `.graphifyignore` im Ordner erhält eine Zeile wie `raw/`. Dieselbe Datei gilt für Suche und Graph. Erlaubt sind Kommentare: ganze Zeilen mit `#` und Inline-Kommentare hinter ` #` (ein `#` ohne Leerzeichen davor bleibt Teil des Musters).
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

Läuft ein anderer `build` noch, wartet der Aufruf bis zu 30 s auf der Indexdatei und meldet es dann mit einem eigenen Hinweis („ein anderer build läuft noch (30 s gewartet)“): warten, bis der andere Build endet, dann erneut.

### Cloud-Laufwerke und Netzwerkordner

- **`.wikitila/` von der Synchronisation ausschließen** (OneDrive, Dropbox, Google Drive, Syncthing). Der Index ändert sich bei jedem Build, ist auf anderen Geräten unbrauchbar und enthält Volltext — Dauer-Sync umsonst.
- **Nach Bedarf geladene Platzhalter laden beim Indexieren den ganzen Bestand herunter.** Bei OneDrive („Files On-Demand“) oder Google Drive im Streaming-Modus sind Dateien ohne lokalen Inhalt für den `build` trotzdem Dateien: Der erste Build holt sie alle — Traffic und Zeit bei großen Ordnern. Entweder den Ordner vorher vollständig lokal verfügbar machen („Immer auf diesem Gerät behalten“) oder das einplanen. Offline-Platzhalter scheitern beim Lesen und bleiben als letzter Indexstand im Index (siehe unten).
- **Netzwerkordner (SMB, NFS) bauen langsam**: Jede Datei wird gelesen und gehasht. Für den Dauerbetrieb einen lokalen Ordner indexieren oder größere Intervalle wählen.

## Index-Optionen ändern

Vier Optionen bestimmen, was `build` aus einer **unveränderten** Datei macht: `[index] max_chunk_chars`, `[index] min_chunk_chars`, `[corpus] max_extracted_chars` und `[index] frontmatter_fields`. Ändert man eine davon, muss der ganze Bestand neu entstehen — der Hashvergleich allein merkt es nicht (ADR-015). Seit 0.7.0 speichert `build` diese Optionen im Index (`meta.processing`) und vergleicht beim Start:

| Befehl | Verhalten |
|---|---|
| `build` | `Index-Optionen geändert (index.max_chunk_chars: 450 → 120): Vollneubau` auf stderr, danach ist alles neu; der nächste Build ist wieder inkrementell |
| `check` | Drift (Exit 1), Zeile `Index-Optionen geändert (…) — build baut den Index vollständig neu`; `--json`: `options_changed: ["index.max_chunk_chars"]` |
| `status` | `Hinweis: Index-Optionen weichen ab (index.max_chunk_chars: 450 → 120) — build baut ihn vollständig neu`; `--json`: `options_changed` |
| `doctor` | Befund `INDEX_OPTIONEN` (Exit 1); `doctor --fix` baut neu |

Scope-Optionen (`include_ext`, `extra_ignore`, `include_hidden`, Größengrenzen) heilen sich weiter selbst: Eine Datei, die neu in den Scope rückt, hat keinen Hash-Eintrag; eine, die herausfällt, wird entfernt. Wer Optionen nur für eine Messung ändert (`WIKITILA_CONFIG` auf eine eigene Config mit eigenem `[index] db`), bekommt zwei Indizes, die sich nicht in die Quere kommen.

**Frontmatter-Felder durchsuchbar machen (Opt-in, ADR-017 „vorgeschlagen“).** `[index] frontmatter_fields = ["tags", "type"]` hängt die Werte dieser flachen Frontmatter-Zeilen an das durchsuchbare Titelfeld (BM25-Gewicht 6, wie `status` und `superseded_by`). Unbekannte Schlüssel werden ignoriert, Listen in Blöcken (`tags:` mit eingerückten `- `-Zeilen) bleiben außerhalb. Vorgabe ist leer; die Messung am eigenen Katalog (`validate_catalog.py`, einmal mit, einmal ohne) entscheidet, ob es an bleibt.

## Zahlen live abrufen

Bestands- und Graph-Zahlen (Dateien, Knoten, Kanten, Communities) altern bei jedem Lauf. Sie gehören nicht in Doku, `AGENTS.md` oder Sitzungsnotizen als fester Wert — dort steht der Abruf:

| Frage | Abruf |
|---|---|
| Wie viele Dateien, Abschnitte, Kanten, Vektoren? | `python3 wikitila.py --root <ordner> status`; `status --json` für die Schlüssel (`files`, `chunks`, `link_edges`, `entity_assignments`, `vectors`, `built`, `hints`, `graph`, `options_changed`) |
| Was ist im Scope, was ausgeschlossen? | `python3 wikitila.py --root <ordner> manifest --json` (dasselbe Objekt wie `.wikitila/source_manifest.json`) |
| Wie groß ist der Graph? | `python3 wikitila_graph.py --root <ordner> stats` bzw. `stats --json` (`present`, `nodes`, `links`, `communities`, `documents`, `entities`, `by_file_type`, `by_relation`); ohne `graph.json` liefert es Nullen und Exit 0 |
| Wie lief der letzte Graph-Lauf? | `graphify-out/GRAPH_REPORT.md` (Summary-Zeile) und `graphify-out/wikitila_run_summary.json` (`ok`, `fehlgeschlagen`, `roh_gesichert`, `docs_pro_s`, `fehler`) |
| Stimmen die Entitäten des Graphen mit den Dokumenten überein? | `python3 wikitila_graph.py --root <ordner> verify` (siehe [Wissensgraph](#wissensgraph-backend-und-lauf)) |

## Versteckte Einträge im Scope

Dateien und Ordner, deren Name mit einem Punkt beginnt (`.trash/`, `.obsidian/`, `.venv/`, `.github/`), sind seit 0.5.0 **standardmäßig außerhalb des Index** (ADR-011). Davor wurden sie indexiert: Eine gelöschte Obsidian-Notiz in `.trash/` erschien weiter in der Suche und antwortete als `belegt`. Graphify überspringt versteckte Einträge ohnehin — Index und Graph meinen seitdem denselben Bestand.

- `[corpus] include_hidden = []` in `wikitila.toml` nimmt einzelne Namen zurück, z. B. `[".wikitila-parts"]`. Der Name muss genau passen; eine Datei innerhalb eines freigegebenen Ordners braucht ihren eigenen Eintrag, wenn sie selbst versteckt ist. `.git` bleibt immer draußen.
- Erzeugtes Material (Auszüge aus PDFs, Teile langer Dokumente) gehört in einen **sichtbaren** Ordner: nur dort ist es auch im Graphen. Ein bestehender versteckter Ordner lässt sich übergangsweise mit `include_hidden` weiter indexieren.
- `manifest` zählt die ausgeschlossenen versteckten Einträge als `excluded_hidden` (Dateien nach Endung, Ordner als `(Ordner)`); ausdrücklich ignorierte Einträge zählen weiter als `excluded_ignore`. `doctor` gibt einen Hinweis, wenn versteckte Dateien mit indexierbarer Endung im Ordner liegen.

## Unlesbare Dateien

Schlägt das Lesen einer Datei oder eines Ordners während `build` fehl — gesperrt von einem Programm, Cloud-Platzhalter offline, fehlende Rechte —, verschwindet sie **nicht** aus dem Index: Sie behält ihren letzten Indexstand (ADR-012). Ein Lesefehler wäre sonst von einer Löschung nicht zu unterscheiden; deshalb wird er gemeldet, statt geraten zu werden.

| Befehl | Was erscheint |
|---|---|
| `build` | Warnung auf stderr: `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) — letzter Indexstand bleibt im Index: …`; mit `--json` steht die Liste der Pfade im Schlüssel `unreadable` |
| `status` | `Hinweis: Beim letzten Build nicht lesbar (letzter Indexstand): …` |
| `check` | Zeile `Nicht lesbar: N …`; zählt als Drift (Exit 1) |
| `search` | Warnung `N Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand` |
| `lint --all` | überspringt Unlesbare; im Text `, N nicht lesbar` (nur bei N > 0), im JSON die Zahl im Schlüssel `unreadable` |
| `doctor` | `Hinweis: Beim letzten Build nicht lesbar …` (Code `INDEX_UNLESBAR`) |

Der betroffene Teil des Index ist von unbekannter Frische: Fundstellen daraus mit Vorsicht zitieren und am Original prüfen. **Lösung:** Datei entsperren, Platzhalter lokal verfügbar machen oder Rechte setzen, dann `build` — der Eintrag wird neu gelesen, und die Warnung verschwindet. Erst wenn die Datei wieder lesbar oder sicher fehlt, hebt der nächste `build` den Zustand auf.

**Kein letzter Stand nach einem Vollneubau:** Entleert ein Formatwechsel den ganzen Index (ADR-006), gibt es nichts zu behalten. Die Einträge fehlen dann im Index, die Warnung sagt `fehlen nach dem Vollneubau im Index`, und `search` gibt keinen entsprechenden Hinweis. Der nächste `build` liest sie erneut, sobald sie lesbar sind.

**Dauerhaft unlesbar:** Ein Ordner, der nie lesbar wird (z. B. ohne Rechte), hält `check` dauerhaft bei Drift. Ist das gewollt, ihn in `.graphifyignore` eintragen.

## Einrichtung mit `init`

`init` richtet einen Ziel-Ordner ein und ist idempotent — beliebig oft wiederholbar:

```bash
python3 wikitila.py --root <ordner> init [--json]     # oder: ./install.sh <ordner> (wählt den Interpreter)
```

`init` legt `wikitila.toml` an (aus `config.example.toml`; fehlt die Vorlage, aus den Vorgaben) und ein leeres `authority_register.json`, trägt `.wikitila/` und `graphify-out/` in die `.gitignore` eines Git-Repos ein (jeweils genau einmal; Bestandsordner holen den zweiten Eintrag über einen erneuten Lauf), baut den Index, gleicht ab (`check`) und zeigt den Status. Fehlt der Ziel-Ordner, wird er angelegt — als einziger Befehl, der das tut. Bleibt nach dem eigenen Build Drift (gleichzeitiger Schreiber), ist das kein Fehler der Einrichtung: `init` endet mit Exit 0 und sagt es. Mit `--json` liefert es ein Objekt mit `config_neu`, `register_neu`, `gitignore_neu`, `build`, `check`, `status`, `drift` und `hinweis`.

**Indexdatei nur für den Eigentümer.** Sie enthält Volltext. `build` setzt ihren Modus auf POSIX-Systemen auf 0600 (nur Eigentümer lesbar), neue Dateien still, vorhandene mit einmaligem Hinweis. Unter Windows gibt es keinen Dateimodus; dort schützt die Zugriffssteuerung des Ordners.

## Gesundheitsprüfung mit `doctor`

`doctor` prüft in einem Lauf, ob alles zusammenpasst, und sagt zu jedem Befund den nächsten Schritt:

```bash
python3 wikitila.py --root <ordner> doctor [--deep] [--fix] [--lint] [--json]
```

- **Stufen:** `BEFUND` heißt handeln (Exit 1), `Hinweis` nur wissen (Exit 0).
- **`--deep`** ergänzt `PRAGMA integrity_check` (langsam auf großen Indizes). **`--fix`** baut einen fehlenden, veralteten, beschädigten oder mit anderen Index-Optionen gebauten Index sauber neu, bevor erneut geprüft wird. **`--lint`** prüft zusätzlich die Schreibseite (liest den Bestand).
- **`--json`** liefert `ok`, `python`, `sqlite` und `findings` mit `level`, `code`, `message`, `hint` je Befund (bei `--fix` zusätzlich `fix`). Die `code`-Werte sind stabil und für Automation gedacht.

| Code | Stufe | Bedeutung | Nächster Schritt |
|---|---|---|---|
| `ENV_KEIN_FTS5` | Befund | Dieses SQLite kann kein FTS5 | anderes Python, `PYTHON=` |
| `KONFIG_UNBEKANNT` | Hinweis | `wikitila.toml` enthält Unbekanntes, das ignoriert wird | Schreibweise prüfen |
| `SCOPE_VERSTECKT` | Hinweis | versteckte Dateien liegen außerhalb des Index | gewollt? sonst `include_hidden` oder sichtbarer Ordner |
| `SCOPE_INCLUDE_HIDDEN` | Hinweis | `include_hidden` ist aktiv; Graphify kennt diese Ordner nicht | wissen |
| `IGNORE_FEHLT` | Hinweis | keine Ignore-Datei im Ordner | Ausschlüsse festlegen |
| `CLOUD_ORDNER` | Hinweis | Ordner liegt in einem Cloud-Laufwerk | `.wikitila/` von der Synchronisation ausschließen |
| `CLOUD_ENDPOINT_KONFIGURIERT` | Hinweis | `[embedding]` oder `[decision]` zeigt auf einen externen Host (ADR-019) | Freigabe (`allow_cloud_endpoints`) und `[privacy] local_only` prüfen |
| `PFAD_LAENGE` | Hinweis | (nur Windows) Pfad des Ordners sehr lang | lange Pfade freischalten |
| `INDEX_FEHLT` | Befund | kein Index | `build` oder `doctor --fix` |
| `INDEX_LEER` | Befund | Index ohne Datei | `build`; Scope prüfen |
| `FORMAT_VERALTET` | Befund | Indexformat veraltet | `build` |
| `INDEX_OPTIONEN` | Befund | Index-Optionen weichen vom letzten Build ab (ADR-015) | `build` oder `doctor --fix` |
| `CHUNKS_INKONSISTENT` | Befund | Zuordnung der Abschnitte beschädigt | `doctor --fix` |
| `INDEX_BESCHAEDIGT` | Befund | SQLite meldet Schaden (mit `--deep`) | `doctor --fix` |
| `INDEX_UNLESBAR` | Hinweis | beim letzten Build nicht Lesbares | Ursache beheben, `build` |
| `INDEX_RECHTE` | Hinweis | Indexdatei für andere lesbar (POSIX) | `build` setzt 0600 |
| `REGISTER_PFAD_FEHLT` | Hinweis | Register-Pfad ohne Datei im Index | Pfad im Register korrigieren |
| `REGISTER_NOTE_OHNE_WIRKUNG` | Hinweis | `note` enthält Wörter, die seit 0.7.0 nicht mehr als Alias wirken (ADR-014) | soll eines wirken: `aliases` im Eintrag setzen |
| `GRAPH_PFADE`, `GRAPH_SCOPE` | Hinweis | Graph und Index weichen ab | `migrate-cache`, `run`, Scope angleichen |
| `GRAPH_UNLESBAR` | Befund | `graph.json` beschädigt | `wikitila_graph.py build` |
| `LINT_VERSTOSSE` | Hinweis | (nur `--lint`) Dateien verletzen den Schreib-Vertrag | `lint --all` |
| `OFFICE_PDF_EXTRA_FEHLT` | Hinweis | `.pdf`-Dateien im Scope, `pypdf` nicht installiert | `pip install pypdf` oder `.pdf` aus `include_ext` nehmen |
| `OFFICE_UNEXTRAHIERBAR` | Hinweis | Office-/PDF-Dateien verschlüsselt, beschädigt oder ohne Text (Scan-PDF) | Passwort entfernen, reparieren oder OCR |
| `OFFICE_LEGACY_VORHANDEN` | Hinweis | alte Binärformate (`.doc`/`.xls`/`.ppt`) im Ordner | in `.docx`/`.xlsx`/`.pptx` oder `.odt`/`.ods`/`.odp` speichern |

## Maschinenlesbare Ausgaben

Mit `--json` steht auf stdout **nur das JSON-Objekt**; Warnungen und Hinweise gehen weiter auf stderr (und stehen, wo genannt, zusätzlich im Objekt). Ausgaben nie per Textsuche auswerten — Schlüssel verwenden. `TestJsonContract` hält die Schlüsselmengen.

| Befehl | Schlüssel |
|---|---|
| `search --json` | `results` (je Treffer Datei, `heading`, `passages`, `score`, `why`), `answer_status`, `superseded_in_results`, `resolved_by_authority`, `unmatched_terms`, `top1_missing_terms`, `term_coverage`, `uncovered`, `uncovered_hint`, `trace`, `bm25_top`, `note`, `warnings`, `ms` |
| `build --json` | `format`, `version`, `full_rebuild` (wahr bei formatbedingtem Vollneubau), `files`, `changed`, `removed` (Liste), `unreadable` (Liste), `unextractable` (Liste `[{path, reason}]`), `chunks`, `link_edges`, `entity_assignments`, `seconds` |
| `check --json` | `drift`, `index_exists`, `format_outdated`, `options_changed` (Schlüssel der geänderten Index-Optionen, seit 0.7.0), `counts` (`scope`, `indexed`, `new_changed`, `removed`, `unreadable`), `new_changed`, `removed`, `unreadable`, `unextractable` (vollständige Listen) |
| `status --json` | `version`, `index_format`, `format_current`, `built`, `files`, `chunks`, `link_edges`, `entity_assignments`, `vectors`, `hints` (Liste der Hinweise, zusätzlich als Text), `graph` mit `present`, `documents`, `entity_edges`, `resolved_entity_edges`, `only_index`, `only_graph` (bei unlesbarer `graph.json` sind die Zahlen `null`), `options_changed` (seit 0.7.0) |
| `manifest --json` | das Manifest-Objekt, dasselbe das `manifest` als `.wikitila/source_manifest.json` schreibt; `totals.excluded_hidden` seit 0.5.0 |
| `init --json` | `ordner`, `config_neu`, `register_neu`, `gitignore_neu`, `build`, `check`, `status`, `drift`, `hinweis` |
| `doctor --json` | `ok`, `python`, `sqlite`, `findings` (je Befund `level`, `code`, `message`, `hint`), bei `--fix` zusätzlich `fix` |
| `lint --all --json` | `checked`, `ok`, `notes`, `violations`, `excluded`, `unreadable`, `files` (je Datei `path`, `errors`, `notes`) |
| `lint <datei> --json` | `path`, `errors`, `notes`; bei ausgenommenen Dateien zusätzlich `excluded: true` |
| `verify --all --json` | `checked`, `ok`, `violations`, `notes`, `excluded`, `unreadable`, `counts` (`broken_link`, `quote_not_found`, `number_mismatch`), `files` |
| `verify <datei> --json` | `path`, `violations`, `notes`, `counts`; bei ausgenommenen Dateien zusätzlich `excluded: true` |
| `triage --json` | `total`, `by_category`, `items` (`category`, `severity`, `path`, `id`, `detail`, `action`) |
| `preflight <datei> --json` | `path`, `status` (`ok`/`review`/`reject`), `lint`, `verify`, `similar_docs`, `authority_hits`, `potential_conflicts` |

## Belegprüfung, Menschen-Triage und Aufnahme-Gate (ADR-019)

- **`verify [datei | --all] [--strict-numbers] [--json]`:** Prüft Markdown-Dokumente deterministisch ohne Modell auf (1) tote interne Wikilinks und relative Markdown-Links (Codeblöcke und externe URLs ignoriert), (2) Blockzitate mit lokalem Quellenverweis zeichenweise gegen das Original (inkl. Office/PDF über `wikitila_extract.py`, Auslassungszeichen `...`/`[...]`/`…` unterstützt) und (3) Zahlen, Daten und Versionen in Zitat und Begleitsatz (`--strict-numbers` prüft zusätzlich DE/EN-Zahlwörter wie `fünf` vs. `five`/`5`). Exit 1 bei Verstoß. Drei Quellenverweis-Formen (ADR-021): `[[wikilink]]` und `[text](pfad)` sind lokale Belegverweise und werden immer geprüft; ein nacktes `Quelle:`/`Source:`-Token gilt nur als lokal, wenn es pfadförmig ist (enthält `/` oder `\` oder endet mit einer Endung aus `include_ext`) — ein unauflösbares bleibt ein Verstoß. Jedes andere unauflösbare Token (Datenbank- oder Herstellername wie `DailyMed`, ein `Quelle:` mitten im Satz) ist eine externe Referenz und wird als Hinweis `unattributed_quote` geführt, nie als Verstoß. Der Zitatvergleich toleriert gemischte Anführungszeichen (`„…"`, `"…“`).
- **`triage [--with-verify] [--json]`:** Bündelt ausschließlich echte offene Entscheidungen für den Menschen (abgelaufene `stale_after`, unbestätigte Register-Vorschläge `authority_confirmed != true`, Frontmatter↔Register-Konflikte, fehlende `superseded_by`-Nachfolger, `unreadable`/`unextractable`, optional `verify`-Verstöße). Exit 1 bei offenen Fällen, Exit 0 wenn leer.
- **`preflight <datei> [--strict-numbers] [--json]`:** Einheitlicher Prüfeingang vor Übernahme einer neuen oder geänderten Datei: vereint `lint` + `verify` + deterministische FTS5-Ähnlichkeitssuche (`similar_docs`) + Register-Konfliktprüfung (`authority_hits`, `potential_conflicts`). Status `"reject"` endet mit Exit 1, `"review"` und `"ok"` mit Exit 0.
- **Such-Freshness (`search --refresh`, `[index] warn_stale_hours`):** `search()` meldet veraltetes `INDEX_FORMAT` und geänderte Index-Optionen sofort in `warnings`; optional warnt `[index] warn_stale_hours > 0` bei altem Index. `search --refresh` baut vor der Suche inkrementell nach (hält stdout bei `--json` rein). Abgelaufenes `stale_after` auf Top-1 setzt `answer_status` verbindlich auf `belegt_gueltigkeit_unbestaetigt`.
- **Durchgängige Cloud-Grenze:** Alle externen Endpunkte (`wikitila_graph.py`, `[embedding]`, `[decision]`) verlangen ausdrückliche Freigabe (`--allow-cloud` / `[privacy] allow_cloud_endpoints = true`), maskieren Inhalte vor dem Versand (`ausgabe_maskierung`), überspringen `[privacy] local_only`-Dateien und Frontmatter `cloud: deny` / `privacy: local`, und protokollieren Cloud-Graph-Übertragungen ohne Dokumenttext in `graphify-out/wikitila_cloud_audit.jsonl`.
- **Provenienz-Profil & HTML-Snapshots (Opt-in):** Für archivierte Quellen stehen optionale flache Frontmatter-Felder (`source_url`, `source_sha256`, `captured_at`, `trust_tier`) bereit; lokal gespeicherte Web-Snapshots (`.html`/`.htm`) lassen sich über `[corpus] include_ext` als Opt-in per Stdlib-Extraktor (`html.parser`) indexieren.

## Wissensgraph: Backend und Lauf

`wikitila_graph.py` spricht standardmäßig Ollama (lokal, `think: false`, JSON-Schema). Ohne GPU oder mit schwachem Rechner lohnt ein OpenAI-kompatibles Backend (ADR-009):

```bash
# Cloud nur mit Freigabe: der Kopf jedes Dokuments geht an den Anbieter.
python3 wikitila_graph.py run --backend openai --url https://api.anbieter.de/v1 --model modell-name \\
    --extra-json '{"thinking": {"type": "disabled"}}' --allow-cloud --workers 4
python3 wikitila_graph.py run --dry-run --backend openai --url … --allow-cloud   # nur der Plan, kein Aufruf
```

| Option | Bedeutung |
|---|---|
| `--backend ollama\|openai` | Vorgabe `ollama`; `openai` ruft `/chat/completions` mit JSON-Modus |
| `--url` | Dienst (Vorgabe `OLLAMA_URL` bzw. `http://localhost:11434`); für `openai` Pflicht |
| `--api-key-env` | Name der Umgebungsvariable mit dem Schlüssel (Vorgabe `WIKITILA_API_KEY`); der Schlüssel selbst gehört nie auf die Kommandozeile |
| `--extra-json` | JSON-Objekt mit weiteren Anfragefeldern, z. B. um Reasoning abzuschalten |
| `--allow-cloud` | bestätigt ausdrücklich, dass Dokumentköpfe den Rechner verlassen |

- **Datenschutzsperre:** Ein Host außerhalb von localhost verlangt `--allow-cloud`, sonst Exit 2 — bevor ein Dokument den Rechner verlässt. Mit Cloud-Backend gilt Graphifys strenge Regel für sensible Dateinamen (token, secret, password, credential bleiben draußen). Der Inhalt wird nicht geprüft.
- **Reasoning-Modelle** verbrauchen das Token-Budget im Denkteil und liefern dann kein JSON. Mit `--extra-json` abschalten. Beobachtet in einer Partnerinstallation: ohne Umschaltung leere Antworten, mit `thinking: disabled` 0 Fehler bei 740 Dokumenten (ein Anbieter, ein Lauf). Seit 0.7.0 sagt die Fehlermeldung selbst, wenn das Token-Budget vermutlich ins Reasoning ging („leer; N completion_tokens, M Zeichen Reasoning — …“), und die Rohantwort liegt zur Diagnose in `graphify-out/wikitila_fehlgeschlagen.jsonl` (siehe unten).

| Anbieter-Art | Feld in `--extra-json` | Gilt für |
|---|---|---|
| Qwen-/vLLM-artige Server | `{"chat_template_kwargs": {"enable_thinking": false}}` | Ollama-fremde OpenAI-kompatible Server mit Qwen-Template |
| Qwen3 auf manchen Servern | `{"enable_thinking": false}` | Server, die den Schalter oberhalb annehmen |
| OpenAI-kompatible mit Reasoning-Stufen | `{"reasoning_effort": "minimal"}` (oder `"none"`, wo angeboten) | Modelle mit einstellbarer Denktiefe |
| Anthropic-kompatible Proxys | `{"thinking": {"type": "disabled"}}` | Proxy, der den Thinking-Block durchreicht |
| Ollama | `think: false` (setzt das Werkzeug selbst) | lokal, kein `--extra-json` nötig |

**Nicht verifiziert:** Diese Tabelle stammt aus Dokumentationswissen, nicht aus einem Lauf. Die Felder sind anbieterspezifisch; strenge APIs lehnen unbekannte Felder mit HTTP 400 ab. Vor einem großen Lauf mit `--limit 1` prüfen, ob das Feld angenommen wird und die Antwort JSON enthält.

- **Robustheit:** Bis zu drei Versuche je Dokument. Timeout, Verbindungsfehler, HTTP 429 und 5xx mit Wartezeit (2 s, 8 s); ungültiges JSON einmal mit Anweisung reparieren; andere HTTP-Fehler nicht wiederholen. Die Extraktion wird an das Schema angepasst (Listen kappen, Einträge ohne Namen verwerfen), statt ganz zu scheitern.
- **Nachweis:** `graphify-out/wikitila_run_summary.json` hält Backend, Modell, Zähler, Durchsatz und Fehler je Dokument (`art`: `kein_json`, `http_429`, `timeout`, `verbindung` …); seit 0.7.0 auch `roh_gesichert`. `--dry-run` nennt Dokumente, Aufrufe (ohne und mit `--window`) und eine geschätzte Dauer nach dem letzten Lauf.
- **Roh-Sicherung gescheiterter Antworten.** Endet ein Dokument endgültig mit `kein_json`, hängt `run` eine Zeile an `graphify-out/wikitila_fehlgeschlagen.jsonl`: `path`, `versuch`, `modell`, `art`, `zaehl` (Token-Zählwerte), `reasoning_zeichen` (Länge eines Denkteils, falls die Antwort einen trägt), `text_anfang` (höchstens 2 000 Zeichen, für höchstens 50 Antworten je Lauf), `zeit`. Die Datei wird im Sammel-Thread geschrieben, nicht in den Workern, und von Lauf zu Lauf fortgeschrieben — bei Bedarf löschen. Sie gehört wie der Cache zum lokalen Ordner und kann Dokumenttext enthalten (nicht committen; `init` trägt `graphify-out/` in die `.gitignore` ein).
- **Lange Dokumente fensterweise (`--window`, Opt-in).** Ohne Schalter extrahiert `run` nur den Kopf eines Dokuments (`MAX_CHARS`, plus die Überschriften des Rests) — ein langer Bericht verliert seinen hinteren Teil. Mit `--window` wird der vollständige Text an Leerzeilen in Fenster geteilt, je Fenster ein Aufruf (Kopfzeile `Titel: … (Fenster i von n)`), und die Ergebnisse zu **einem** Cache-Eintrag zusammengeführt (`summary` vom ersten Fenster mit Text, Entitäten nach Name und Typ, Relationen nach Quelle, Ziel und Relation dedupliziert, mit denselben Kappen wie ein Einzelaufruf). Scheitert ein Fenster endgültig, scheitert das Dokument ohne halben Eintrag; der Lauf ist über den Cache fortsetzbar. Einträge aus Fensterung tragen `"window": true`; mit `--window` gelten ältere Einträge ohne das Merkmal als offen und werden erneut extrahiert — der erste Lauf mit `--window` wiederholt also den ganzen Bestand. Das Verhalten eines echten Modells über Fenstergrenzen ist **nicht verifiziert**: erst nach einem Prüflauf (`--limit` an einer Handvoll langer Dokumente, dann `verify`) freigeben.
- **`stats` — Kennzahlen ohne Graphify.** `python3 wikitila_graph.py --root <ordner> stats [--json]` zählt `graph.json`: Knoten, Kanten, Communities, Dokumente, Entitäten, verteilt nach `file_type` und Relation. Fehlt `graph.json`: Nullen und Exit 0 (der Graph ist optional). Unlesbar: Meldung, Exit 2.
- **`verify` — Cache gegen die Dokumente (nur berichtend, Exit 0).** `python3 wikitila_graph.py --root <ordner> verify [--json] [--verbose]` liest jeden Cache-Eintrag und den **vollständigen** Quelltext, ohne Modell und ohne Graphify. Eine Entität ist `supported`, wenn jedes Wort ihres Namens mit Wortgrenze im Text steht, sonst `absent` (das Modell hat sie hineininterpretiert). Eine Relation zwischen zwei Entitäten ist `supported`, wenn beide vorhanden sind und je ein Vorkommen höchstens 300 Zeichen auseinander liegt, `unsupported`, wenn beide da, aber nie nahe beieinander stehen, und `absent`, wenn eine fehlt. Der Text nennt die Zählungen und die zehn häufigsten `absent`-Namen; `--json` liefert `dokumente`, `unlesbar`, `entitaeten` (`supported`, `absent`), `relationen` (`supported`, `unsupported`, `absent`) und `absent_beispiele`; `--verbose` listet alles je Dokument. Ein hoher `absent`-Anteil heißt: anderes Modell, kürzere Fenster oder der Bestand passt nicht zum Cache (alter Cache nach Umzug — `migrate-cache`).

## Schreibseite: generierte Dateien und Workflow-Status

- **Erzeugte Dateien nie von Hand anpassen** (Auszüge, Teile, Scaffoldings aus einem Generator). Für sie gibt es zwei Wege: in `wikitila.toml` unter `[lint] exclude` ausnehmen (Muster auf Dateiname oder relativen Pfad, ohne Groß-/Kleinschreibung) oder vom Erzeuger eine `description` schreiben lassen, damit sie die Konvention erfüllen. Ein versteckter Generator-Ordner (z. B. `.wikitila-parts/`) liegt seit 0.5.0 außerhalb des Index; soll er suchbar bleiben, über `include_hidden` oder — besser, weil dann auch im Graphen — sichtbar angelegt werden.
- **`status_values` ist konfigurierbar.** Die Vorgabe `draft`, `stable`, `deprecated`, `superseded` ist eine Empfehlung, kein Gesetz: Workflow-Status eines Projekts (offen, laufend, geparkt, wartet-auf-…) sind legitim — sie in `status_values` aufnehmen. Ein Status außerhalb der Liste ist ein Hinweis, kein Verstoß, und beeinflusst den Exit-Code nicht. `superseded` wertet der Index ab.
- **Ziel:** `lint --all` ohne Verstöße. Hinweise sind erlaubt.

## Fehlerkatalog

| Symptom | Ursache | Lösung |
|---|---|---|
| `no such module: fts5` / `kein sqlite3-Modul` | Python ohne SQLite/FTS5 (z. B. selbst gebautes pyenv) | anderes Python ≥ 3.11, z. B. `PYTHON=/usr/bin/python3` |
| `check` endet mit Exit 1 | Index und Quellstand weichen ab (seit 0.5.0) | `build`, dann `check` wiederholen; Listen mit `check --json` |
| `FEHLER: …` mit Exit 2 direkt beim Aufruf, die Frage ist leer oder nur Stoppwörter | `search`/`coverage` ohne Suchbegriff | Frage mit mindestens einem Suchbegriff stellen — ein Bedienfehler ist kein Antwortstatus |
| `FEHLER: … liegt nicht auf diesem Rechner … --allow-cloud` | Cloud-Backend ohne Freigabe | freigeben, wenn der Dokumentkopf den Rechner verlassen darf; sonst Ollama |
| Meldung mit „ein anderer build läuft noch (30 s gewartet)“ | Indexdatei gesperrt: ein anderer `build` hält sie länger als 30 s | warten, bis der andere Build endet, dann erneut |
| `Konfiguration fehlerhaft: … erwartet …` | falscher Typ in `wikitila.toml` (z. B. `require = "title"` statt Liste) | Wert laut `config.example.toml` setzen |
| `Warnung: unbekannte Sektion/unbekannter Schlüssel` | Tippfehler in `wikitila.toml` | Schreibweise prüfen — der Wert wirkt sonst nicht |
| `SQLite: file is not a database` / `malformed` | Index beschädigt | `doctor --fix` oder `.wikitila/` löschen und `build` |
| `Register-Pfad nicht im Index` (status, doctor) | Tippfehler, Datei verschoben oder ignoriert | Pfad im Register korrigieren |
| `build` findet 0 Dateien | `--root` falsch / `.graphifyignore` schließt alles aus | Pfade prüfen |
| Treffer aus gelöschten Dateien | Index veraltet | `build` |
| Nach dem Upgrade fehlen Dateien im Index, `build` meldet sie als „entfernt“ | Sie liegen in einem versteckten Ordner (seit 0.5.0 außerhalb des Scope) | gewollt? sonst `include_hidden` oder sichtbarer Ordner; `manifest` zeigt `excluded_hidden` |
| `Warnung: N Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) …` (build) | Datei oder Ordner ließ sich nicht lesen; letzter Indexstand bleibt | [Unlesbare Dateien](#unlesbare-dateien): entsperren, verfügbar machen, Rechte setzen, `build` |
| `Nicht lesbar: N …` (check) | dasselbe aus Sicht des Abgleichs | wie oben |
| `N Datei(en)/Ordner beim letzten Build nicht lesbar` (search) | dasselbe aus Sicht der Suche | Fundstellen daraus am Original prüfen; Ursache beheben, `build` |
| Fundstellen zeigen Passwörter | `mask_secrets` aus | `[privacy] mask_secrets = true` |
| `Index-Optionen geändert (index.max_chunk_chars: 450 → 120)` (build, check, status) | `[index]`- oder `[corpus]`-Option nach dem letzten Build geändert; der Bestand wäre unverändert weitergelaufen | `build` baut vollständig neu (einmalig); wer die Änderung nur messen will: eigene Config über `WIKITILA_CONFIG` mit eigenem `[index] db` |
| Fundstellen zeigen Telefonnummern oder E-Mail-Adressen | `mask_contacts` ist Vorgabe aus (Fehlalarmrisiko auf Nummern im Inhalt) | `[privacy] mask_contacts = true`, wenn der Ordner Kontaktdaten trägt und Ausgaben weitergegeben werden |
| Entitäts-Zuordnungen 0 | `graph.json` nicht neu gebaut | erst `wikitila_graph.py build`, dann `wikitila.py build` |
| Entitäts-Zuordnungen auffällig niedrig (im Verhältnis zu den Dokument-Knoten) | Graph-Pfade passen nicht zum Index (alter Cache) oder Scope weicht ab | `status` oder `doctor` lesen (Graph-Hinweise), dann die folgenden zwei Zeilen |
| `Graph: N Dokument-Knoten mit Entitäts-Kanten passen zu keiner indexierten Datei (Pfadformat oder Scope?) — Beispiel: …` (status) | Der Graph kennt Dokumente, die der Index nicht führt: Alter Cache mit Backslash-Pfaden oder Scope-Abweichung | `wikitila_graph.py migrate-cache` (berichtet), bei Befund `--write`, dann `wikitila_graph.py build` und `wikitila.py build`; sonst Scope prüfen (`.graphifyignore`, versteckte Ordner) |
| `Graph und Index weichen ab: N indexierte Dateien ohne Dokument-Knoten im Graph (noch nicht extrahiert?), M Dokument-Knoten ohne Index-Datei (gelöscht, ignoriert oder versteckt?)` (status) | Graph und Index decken nicht denselben Bestand | noch nicht extrahierte Dateien: `wikitila_graph.py run`; sonst Scope angleichen |
| `FERTIG n ok, m fehlgeschlagen, … — erste Ursache: … — Details in graphify-out/wikitila_run.log, Rohantworten in graphify-out/wikitila_fehlgeschlagen.jsonl` (Exit 1) | Graph-Lauf: Dokumente sind gescheitert (Dienst gestoppt, Modell fehlt, kein JSON, HTTP-Fehler) | erste Ursache und `art` in `wikitila_run_summary.json` lesen; bei `kein json … completion_tokens … Zeichen Reasoning` das Reasoning per `--extra-json` abschalten (Tabelle oben); Lauf neu starten (setzt fort) |
| `kein JSON in der Antwort (…)` bei vielen Dokumenten, `verify` meldet viele `absent` | Reasoning-Modell oder zu kleine Fenster | `--extra-json` je Anbieter (Tabelle oben), `--limit 1` probieren; bei `--window` größere Fenster oder anderes Modell |
| Graphify: `… has invalid file_type 'concept' - must be one of ['code','document','image','paper','rationale']` | Graph-Cache aus der Zeit vor der Umstellung: Entitäts-Knoten tragen noch `file_type: concept` | `wikitila_graph.py migrate-cache --write`, dann `wikitila_graph.py build` und `wikitila.py build` |

## Sicherheit

- Der Index (`.wikitila/index.db`) enthält Volltext (unmaskiert) — wer ihn weitergibt, gibt Inhalte weiter. `.wikitila/` gehört in die `.gitignore` des Ziel-Ordners; `init` trägt es dort ein, wenn der Ordner ein Git-Repo ist. Auf POSIX ist die Datei nur für den Eigentümer lesbar (Modus 0600).
- `graphify-out/` (Graph-Cache, `GRAPH_REPORT.md`, Laufprotokolle, `wikitila_run_summary.json`, gesicherte Rohantworten) enthält ebenfalls Dokumenttext: der Cache die Extrakte mit Zusammenfassungen, `wikitila_fehlgeschlagen.jsonl` den Anfang der Modellantwort. `init` trägt auch diesen Ordner in die `.gitignore` ein (seit 0.7.0); Bestandsordner einmal `init` laufen lassen. Von der Synchronisation ausschließen wie `.wikitila/`.
- Maskiert werden alle Textfelder der Ausgabe: Passagen, Überschriften, Titel, Entitäts-Labels in `why`.
- **Was `mask_secrets` abdeckt — und was nicht.** Maskiert werden heuristisch Schlüssel und Passwörter: Muster wie `sk-…`, `AKIA…`, GitHub- und Slack-Token, `passwort: …`, `token = …`, `api_key: …` sowie sehr lange alphanumerische Zeichenketten. **Nicht** maskiert werden Namen, Adressen und Kundenbezüge: Sie stehen als Volltext im Index und erscheinen unverändert in Passagen, Überschriften und Titeln. Wer solche Daten im Ordner hat, muss das bei der Weitergabe von Ausgaben bedenken — an Agenten, in Chats oder an Cloud-Modelle. Secrets und Kontaktdaten gehören nicht in Markdown.
- **Kontaktdaten auf Wunsch (`mask_contacts`, Opt-in, ADR-016).** `[privacy] mask_contacts = true` maskiert zusätzlich E-Mail-Adressen, Telefonnummern und IBANs in allen Textausgaben (`[maskiert]`, die Datei bleibt auffindbar, der Index unmaskiert). Die Regeln sind bewusst zurückhaltend, damit kein Beleg verschwindet: Telefon braucht 7 bis 15 Ziffern mit führender `0`, `+` oder `(`` und ein Trennzeichen (kein Datum, keine Preiskette wie `549/899/1.199`, kein Jahresbereich), IBAN braucht eine stimmige Prüfziffer. Telefonnummern ohne führende Null oder Plus (z. B. US-Nummern wie `555-0132`) und reine Ziffernfolgen ohne Trennzeichen werden **nicht** erkannt. Vorgabe ist aus, weil die Regeln Nummern im Inhalt treffen können; die Entscheidung gehört zum Ordner.
- Symlinks, die aus dem Ordner herausführen (oder ins Leere zeigen), werden nicht indexiert und im Manifest als `symlink_outside_root` gezählt. Symlinks innerhalb des Ordners bleiben erlaubt.
- Dateien über 600.000 Bytes werden übersprungen (vor dem Lesen geprüft; `build`, `check` und `manifest` zählen gleich). Versteckte Einträge sind standardmäßig aus dem Scope.
- Lesebefehle (`search`, `coverage`, `eval`, `embed`, `status`, `doctor`) legen keinen Index an, und ein nicht vorhandener `--root` wird nicht angelegt (Ausnahme: `init`): Fehlt er oder ist er leer, endet der Aufruf mit Exit-Code 2 statt mit einem scheinbaren `nicht_belegt`. Eine Frage ohne Suchbegriff endet ebenfalls mit Exit 2.
- Suche und Index laufen lokal, nichts geht an eine Cloud. Der Graph-Aufbau läuft lokal mit Ollama; ein Cloud-Backend nur mit `--allow-cloud` (siehe oben).

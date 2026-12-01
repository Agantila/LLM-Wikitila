# Plan: Produktionsreife nach dem Partner-Review — Windows, Graph, Antwortvertrag, Betrieb

**Datum:** 2026-11-30, Revision 2 am 2026-12-01 · **Backlog:** B-028 bis B-053 · **Status:** 🟡 (0.4.2 und 0.5.0 am 2026-12-01 im Branch umgesetzt; Release-Schnitt und erster Windows-CI-Lauf offen, Push durch den Owner) · **Branch:** `fix/produktionshaertung-0.4.2` (0.4.2 und 0.5.0, der Owner pusht selbst)

Revision 2 ergänzt Revision 1 um acht am Code geprüfte Befunde (N4 bis N8 und vier Entlastungen), das Lösungsdesign je Bereich bis zur Schnittstelle, die Qualitätssicherung, den Rollout und den Rückweg.

## 1. Ziel

Drei Reviews sind verarbeitet: der Bericht 2026-11-15 (umgesetzt in 0.2.0), der Bericht 2026-11-27 zur Schreibseite (umgesetzt bis auf B-021/B-022) und der Bericht 2026-11-30 aus einer Partnerinstallation ([review/report-2026-11-30-partnervault.md](../../review/report-2026-11-30-partnervault.md), 18 Befunde). Dieser Plan löst die Befunde so, dass LLM-Wikitila im Dauerbetrieb trägt: auf Linux und Windows, mit großen Beständen, vor Agenten, die sich auf Exit-Code und Antwortstatus verlassen.

| Danach gilt | Woran es messbar ist |
|---|---|
| Der erste Graph-Lauf funktioniert, auf jedem Betriebssystem | `run` mit Stubs speichert jedes Dokument; gescheiterte Dokumente → Exit 1 mit Ursache |
| Der Graph trägt unter Windows zur Suche bei | Zuordnungen aus einem Backslash-Graph gleich denen aus einem POSIX-Graph (Test) |
| Kein Build verliert ein Dokument durch einen Lesefehler | Unlesbare Datei bleibt im Index und wird gemeldet (Test) |
| Jeder Fehlzustand ist ein Signal | Exit-Code-Tabelle, `--json` für jeden Befehl, `doctor` |
| Fragen mit fremdem Begriff werden bei eingeschalteter Regel abgefangen, ohne einen Positiv-Fall zu verlieren | Sweep und Holdout: 0 Fehl-Abstentionen bei positiv/authority |
| Gelöschte und werkzeuginterne Dateien antworten nicht mehr | `.trash/` nicht im Index; Manifest-Kategorie `excluded_hidden` |
| Installation und Nutzung auf Windows ohne Vorwissen | Interpreter-Auswahl, `init`, Windows-Doku DE+EN, CI auf `windows-latest` |
| Die Prompts liefern, was der Partner-Vault selbst bauen musste | Setup- und Upgrade-Prompt DE+EN mit Abschlussbericht |

**Definition of Done für die produktive Umgebung**

1. Jeder Befehl endet mit einem definierten Exit-Code (0 · 1 · 2 · 130) und liefert mit `--json` nur JSON auf stdout.
2. Exit-Code 1 heißt überall dasselbe: Prüfkriterium verletzt.
3. Ein Absturz oder ein paralleler Build lässt den Index konsistent, ein Lesefehler entfernt kein Dokument (Dauertests).
4. Was einen Zustand verschlechtert, wird gemeldet. Es gibt kein stilles Scheitern.
5. CI grün auf Linux und Windows, Python 3.11 bis 3.14, dazu die statische Prüfung ohne Befund.
6. Demo-Katalog unverändert R@10 1,00 und `lint --all` ohne Verstoß; bei Vorgabe-Konfiguration unveränderte Antwortstatus.
7. Doku deutsch und englisch synchron, ohne verfestigte Zahlen.
8. Der Upgrade vom Altindex ist getestet; der Rollout läuft in Stufen mit Rückweg (Abschnitt 7).

## 2. Befunde und Verifikation am Stand 0.4.1

### Herkunft

- Fünf Dateien aus dem Review-Ordner des Owners. Vier sind bis auf die Zeilenenden gleich mit `review/`; nur der Bericht 2026-11-30 ist neu und liegt neutralisiert unter `review/report-2026-11-30-partnervault.md`.
- F5, F6, F7, F8 und F16 sind laut Bericht im Klon der Partnerinstallation behoben (Commits `2a29e62` und `599f3eb`, nicht gepusht). Diese Patches liegen dem Repo nicht vor; alles hier ist aus dem Bericht und am eigenen Code neu abgeleitet.
- Alle Befunde wurden am Code und, soweit möglich, auf Scratch-Korpora nachgeprüft (nie auf einem echten Vault). Stand: 0.4.1, alle vier Gates grün (82 Tests).

### Tabelle

Legende: ✅ bestätigt · ⚪ nicht im Repo oder hier nicht prüfbar · ❌ widerlegt. F = Befund des Berichts, N = eigener Befund.

| Befund | Ergebnis | Beleg |
|---|---|---|
| F1 `check` endet bei Drift mit Exit 0 | ✅ und **bewusste Entscheidung** (operations: „`check` bleibt bewusst Exit 0“) | `wikitila.py:1362`; Scratch: Exit 0 bei „Drift erkannt“ |
| F2 `refresh.py` ruft beide Ebenen fest auf | ⚪ Vault-Werkzeug, nicht im Repo | `git ls-files` ohne `refresh.py` |
| F3, F4 großer Quellbestand, gleichzeitige Schreiber | ⚪ Doku-Lücke; Zeitmessung nicht nachprüfbar | `docs/operations.*.md` ohne Abschnitt |
| F5 Backslash-Pfade im Graph → 55 statt 3.808 Zuordnungen | ✅ Leseseite reproduziert | Scratch: Backslash 0, `/` 4; sieben Stellen `wikitila_graph.py:159,160,199,200,205,259,264` |
| F6 10 von 10 Negativ-Fällen `belegt` | ✅ Mechanik bestätigt (OR-Abfrage), Zahlen nicht nachmessbar | `wikitila.py:514`; Demo-Korpus 2/2 |
| F7 `name 'save_cached' is not defined` | ✅ **Regression seit 0.4.0** | `git log -S"_run_pool"` → `f30afc8`; v0.2.0 und v0.3.0 ohne `_run_pool` |
| F8 `file_type: concept` ist ungültig | ✅ | `graphify/validate.py:4` |
| F9 nur Ollama | ✅ | `wikitila_graph.py:89-98` |
| F10 `python3` ist unter Windows der Store-Stub | ✅ Code-Seite; das Stub-Verhalten ist hier nicht prüfbar | `install.sh:13`, `wikitila:4`; kein Windows-Hinweis in Doku, README oder Skill |
| F11 `drop_parts` löscht still | ⚪ Vault-Werkzeug, nicht im Repo | — |
| F12 185 lint-Verstöße in `.wikitila-parts/` | ✅ folgt aus der Vorgabe | `wikitila.py:60-61` |
| F13 Graph überspringt Verstecktes, Index nicht | ✅ | `graphify/detect.py:373,393` |
| F14 `widersprüchlich` bei aufgelöster Ablösung | ✅ | Scratch: Kanonisch auf Rang 1, Abgelöst auf Rang 2 → `widersprüchlich` |
| F15 `mask_secrets` ohne Kontaktdaten | ✅ | `SECRET_RES`, `wikitila.py:69-74` |
| F16 33 Windows-Fehlalarme beim Aufräumen | ✅ Ursache im Code (nicht auf Windows ausgeführt): `tearDown` räumt das Verzeichnis, bevor `addCleanup` die Verbindung schließt | `test_wikitila.py:37-38,43` |
| F17 `.gitattributes` fehlt | ✅ | — |
| F18 Ziele am großen Vault verfehlt | ⚪ Zahlen nicht nachmessbar; das Gate scheitert an jedem verfehlten Fall | `validate_catalog.py:231-232` |
| N1 versteckte Ordner werden indexiert | ✅ `.trash/geloescht.md` im Index; die gelöschte Notiz antwortet als Top-1 mit `belegt` | `walk()`, `wikitila.py:249-261` |
| N2 Datei-I/O ohne Encoding | ✅ vier Stellen; die Ausgabe-Seite ist aus Pythons Verhalten abgeleitet | `wikitila_graph.py:137,172,295,297` |
| N3 „740 extrahiert, 655 Knoten, inhaltsgleiche Dateien“ | ❌ Cache-Schlüssel ist Inhalt **plus relativer Pfad**; Ursache offen | `graphify/cache.py:file_hash` |
| N4 unlesbare Datei oder Ordner während des Builds | ✅ wird aus dem Index **entfernt** und als „entfernt“ gemeldet, nicht von Löschung zu unterscheiden | Scratch: `chmod 000` → 3 → 2 Dateien, „1 entfernt“; `wikitila.py:253`, `:264-272`, `:427` |
| N5 leere oder nur Stoppwörter enthaltende Frage | ✅ `nicht_belegt` mit Exit 0: ein Bedienfehler als Antwortstatus | Scratch; `wikitila.py:505-514` |
| N6 Index-Datei für alle lokalen Nutzer lesbar | ✅ Modus 0644 bei üblicher umask, obwohl sie Volltext enthält | Scratch; `wikitila.py:327` |
| N7 Freitext `note` des Registers wirkt als Such-Alias, Abgleich per Teilstring | ✅ Doku nennt nur `scope`. „Was ist der Starter-Ram?“ hebt eine unverwandte kanonische Datei auf Rang 2 (Score 0,015, Label „kanonisch (Thema im Register)“), weil „ram“ in „Programm“ steht | Scratch; `wikitila.py:129`, `:756-757`; `docs/authority-register.de.md:10,21` |
| N8 keine statische Prüfung im Repo | ✅ Pyflakes-Regel `F821` meldet `wikitila_graph.py:216: Undefined name 'save_cached'`, dazu fünf weitere Funde | `uvx ruff check --select F` am 2026-12-01 |

**Geprüft ohne Befund:**

- Absturz mitten im ersten Build (`os._exit` nach 150 Dateien): Index leer, `quick_check` ok, kein Mischstand; der Neuaufbau ist vollständig. Es gibt eine Transaktion.
- Zwei Builds gleichzeitig auf 4.000 Dateien: beide Exit 0, der zweite ohne Änderung.
- Bedarfs-Brücke ohne Eingriff ins Archiv: `WIKITILA_CONFIG` auf eine Config mit `db` außerhalb des Archivs; das Archiv bleibt unverändert.
- `fts5vocab` ist im SQLite dieser Umgebung vorhanden.

### Sechs Muster hinter den Befunden

1. **Erfolg ohne Wirkung.** `check` endet mit 0, `build` baut einen leeren Graphen ohne Warnung, `run` scheitert vollständig mit Exit 0, der Graph kennt 186 Dateien weniger, `drop_parts` löscht still. *Regel:* Verschlechterung braucht Exit-Code, Feld oder Warnung.
2. **Optionale Komponenten sind ungetestet.** `wikitila_graph.py` hat keinen Test. Die Härtung vom 27.11. zerbrach dort den Happy Path und erschien mit 0.4.0 und 0.4.1. Eine Sekunde statische Prüfung hätte es gemeldet. *Regel:* Stubs für optionale Abhängigkeiten, Pyflakes-Regeln in der CI.
3. **Nur auf Linux geprüft.** Interpreter-Name, Pfadtrenner, offene Dateien, Zeilenenden, Encoding. *Regel:* CI auf Windows, ein Helfer für relative Pfade, I/O immer mit Encoding, Ausgabe UTF-8.
4. **Am eigenen Katalog gemessen und gewählt.** Torschwellen aus denselben 74 Fällen, Ziele überall gleich. Wie die Chunk-Summe aus 0.3.0. *Regel:* Kalibrierung und Holdout trennen, Ziele je Vault.
5. **Der Vault baut nach, was dem Produkt fehlt.** Linter, Refresh-Skript, PDF-Auszüge, Backend-Adapter, fünf Fixes im ungepushten Klon. *Regel:* Das Produkt nimmt die allgemeinen Bausteine auf; der Upgrade-Prompt sammelt lokale Änderungen ein.
6. **Doku und Code driften auseinander.** Alias (N7), „bewusst 0“ ohne Grund (F1), Testzahlen „79“ statt 82, kein Wort zu Windows. *Regel:* Jede Verhaltensaussage der Doku hat einen Test; die Doku trägt keine Zahl, die ohne sie altert.

Der Review-Metaprompt teilt diese Lücken: Er kennt Architektur, Performance und Sicherheit, aber weder Plattform noch Fremdinstallation noch Messdisziplin, und er trägt veraltete Zahlen. Mit diesen Linsen kam kein Review auf die drei High-Befunde.

## 3. Entscheidungen des Owners

Entscheidungen vom 2026-12-01. E1, E5, E6, E9, E13 und der Umfang von 0.5.0 hat der Owner auf Rückfrage getroffen; E2, E3, E4, E10 und E12 sind mit der Umsetzung von 0.4.2 umgesetzt. Offen bleiben E11 und E7.

| # | Frage | Empfehlung | Entscheidung | ADR |
|---|---|---|---|---|
| E11 | Patches der Partnerinstallation anfordern? | **Ja, zuerst.** Vergleichen, nicht blind übernehmen | ⏳ Die Patches liegen weiter nicht vor; B-034 und B-035 sind inzwischen eigenständig umgesetzt | — |
| E1 | Drift als Exit 1 (breaking) oder nur `--json`? | **Beides**, Exit 1 als neuer Default ab 0.5.0 | ✅ Exit 1 als Default, dazu `check --json`; im CHANGELOG unter „Geändert“ | ADR-007, angenommen |
| E5 | Antwort-Tor als Opt-in oder neuer Default? | **Opt-in, Vorgabe 0** | ✅ Opt-in, Vorgabe aus; Schwellen erst nach Holdout zur Vorgabe | ADR-008, angenommen |
| E6 | Graph-Backend für Cloud-Anbieter? | **Ja, mit Sperre** | ✅ `--backend openai` mit `--allow-cloud` für Nicht-localhost | ADR-009, angenommen |
| E9 | Versteckte Einträge standardmäßig aus dem Scope? | **Ja** | ✅ Standardmäßig aus, `[corpus] include_hidden`. Die Partnerinstallation trägt `.wikitila-parts` dort ein oder legt den Ordner sichtbar an | ADR-011, angenommen |
| E12 | Unlesbare Dateien im Index behalten statt entfernen? | **Ja** | ✅ Mit 0.4.2 umgesetzt | ADR-012, angenommen |
| E10 | Konventionen in `AGENTS.md` verankern? | **Ja** | ✅ Dokumentiert: Gates, Konventionen, Commits, Arbeit mit Sub-Agents | — |
| E4 | Pfadnormalisierung und `rationale` übernehmen? `INDEX_FORMAT` erhöhen? | **Übernehmen, ohne `INDEX_FORMAT`** | ✅ Mit 0.4.2 umgesetzt | ADR-010, angenommen |
| E8 | Ziele nach Vault-Größe staffeln? | **Ziele gehören zum Vault** | ✅ `validate_catalog.py --min-r10` und `--min-mrr` (AP 13) | ADR-008 |
| E2 | `refresh.py` ins Repo? | **Nein** | ✅ Doku zeigt die Schleife; mit Exit 1 genügt `check \|\| build` | — |
| E3 | „Ein-Index-Betrieb mit Bedarfs-Brücke“ dokumentieren? | **Ja** | ✅ In `operations`, DE+EN | — |
| E7 | `wikitila-prep` ins Repo? | **Ja, nach Entscheidung** (4.8) | ⏳ Offen; AP 19 nach 0.5.0 | folgt |
| E13 | `pyproject.toml` vorbereiten, später PyPI? | **Vorbereiten in 0.5.0** | ✅ Vorbereiten in 0.5.0, nicht veröffentlichen | — |

Zusätzlich entschieden:

- **Umfang von 0.5.0:** alle acht Pakete (AP 11 bis AP 18) in diesem Branch.
- **Indexdatei** nur für den Eigentümer lesbar (POSIX, Modus 0600), neue und bestehende Dateien (B-049).
- **Push:** Der Owner pusht selbst. Der Agent setzt lokal fort und pusht nicht.
- **Commits** ohne Co-Autor-Zeilen.

## 4. Lösungsdesign

### 4.1 Signale und Maschinenlesbarkeit (ADR-007, ADR-008)

**Exit-Codes, verbindlich für jeden Befehl:**

| Code | Bedeutung |
|---|---|
| 0 | ok, Prüfkriterium erfüllt |
| 1 | Prüfkriterium verletzt: Drift (`check`), Verstöße (`lint`), gescheiterte Dokumente (`wikitila_graph.py run`), Gate nicht bestanden, `doctor`-Befund |
| 2 | Bedien-, Konfigurations- oder Umgebungsfehler, Meldung `FEHLER: …` ohne Traceback: fehlender Index, leere Frage, Cloud-Backend ohne `--allow-cloud` |
| 130 | Abbruch durch Strg-C |

**JSON-Regel:** Mit `--json` steht auf stdout nur ein JSON-Objekt. Hinweise stehen darin als `warnings` (Suche) oder `hints` (`status`) und zusätzlich als Text auf stderr. Ein Vertragstest hält die Schlüsselmengen aller JSON-Ausgaben fest (Abschnitt 6).

**`check`:** Exit 1 bei Drift, `--json` mit `drift`, `index_exists`, `format_outdated`, `counts` und den vollständigen Listen `new_changed`, `removed`, `unreadable`. Nicht lesbare Dateien zählen als Drift: Der Index stimmt für sie nicht nachweislich mit dem Quellstand überein.

**`build --json`, `status --json`, `manifest --json`, `validate_catalog.py --json`:** dieselben Kennzahlen wie der Text, Maschinen lesbar.

**`doctor` (neu, 0.5.0):** eine Gesundheitsprüfung statt verstreuter Hinweise. Geprüft werden Python und SQLite/FTS5, Konfiguration, Index (vorhanden, Format, Konsistenz von `chunks` und `t`, Dateirechte), Register, Graph (zuordenbar, Abweichung zum Index), Scope (versteckte Einträge, Symlinks), Cloud-Ordner im Pfad und unter Windows die Pfadlängen. Jeder Befund trägt einen stabilen `code` (z. B. `GRAPH_PATHS_UNRESOLVED`, `CHUNKS_INCONSISTENT`), eine Meldung und einen Lösungshinweis. `--deep` ergänzt `PRAGMA integrity_check`, `--fix` erzwingt einen sauberen Vollneubau. Exit 1 bei Befunden, 0 bei bloßen Hinweisen.

### 4.2 Robuster Build (ADR-012)

- `walk()` sammelt nicht lesbare Ordner, statt sie zu überspringen; `read_source()` meldet den Grund „zu groß“ oder „unlesbar“.
- `build`: Eine Datei, die nicht gelesen werden kann, behält ihren letzten Indexstand. `removed` gibt es nur für sicher fehlende Dateien; zu große bleiben ein Scope-Ausschluss. Die Liste `unreadable` steht in Ausgabe und JSON, als Warnung auf stderr und in `meta.unreadable`.
- `search` ergänzt eine Warnung, solange `meta.unreadable` nicht leer ist: Der Agent erfährt, dass ein Teil des Index von unbekannter Frische ist.
- „Zu groß“ und „Löschen“ bleiben unterscheidbar: erstere zählt das Manifest, letztere der Build-Bericht.
- **Index-Konsistenz:** `status` und `doctor` prüfen, dass `chunks` und `t` zusammenpassen und jede Datei Abschnitte hat. Abweichung → Hinweis mit Lösungsweg (`doctor --fix`).
- **Gesperrter Index:** `database is locked` erhält eine eigene Meldung („ein anderer Build läuft noch, 30 s gewartet“).
- **Leere Frage:** `search` und `coverage` ohne Suchbegriff enden mit Exit 2 (ADR-003: ein Bedienfehler ist kein Antwortstatus).
- **Dateirechte:** Auf POSIX entsteht der Index mit Modus 0600; eine bestehende Datei mit weiteren Rechten wird angepasst.
- **Cloud-Laufwerke (Doku und `doctor`):** `.wikitila/` aus der Synchronisation ausschließen. Bei Bedarf geladene Platzhalter (OneDrive, Google Drive) laden beim Indexieren den ganzen Bestand herunter.
- **Ein-Index-Betrieb mit Bedarfs-Brücke (Doku):** Das Archiv per `.graphifyignore` aus dem Scope nehmen. Bei Bedarf einmalig bauen, ohne das Archiv zu verändern: `WIKITILA_CONFIG` zeigt auf eine Config mit `db` außerhalb des Archivs. Große Archivindizes seltener auffrischen (wöchentlich), Standardweg im Archiv ist ripgrep.

### 4.3 Antwortvertrag (ADR-008)

- **Tor-Regel, Opt-in:** `[rank] abstain_min_len = 0` (aus) und `abstain_max_coverage = 0,5`. Ist ein Begriff im Index unbekannt, lang genug und die Abdeckung zu niedrig, lautet der Status `nicht_belegt`; `trace.gate` nennt den Grund, die Ergebnisse bleiben sichtbar. Die Regel greift vor der Ablösungsprüfung.
- **Drei Regelvarianten im Sweep**, damit die Daten entscheiden:
  - R1 unbekannter Begriff mit Mindestlänge (Regel der Partnerinstallation).
  - R2 **unerklärter** fremder Begriff: Der Begriff zählt nur, wenn das Lexikon des Index weder einen Nachbarn (Levenshtein-Abstand 1 ab 5, 2 ab 8 Zeichen) noch eine Zerlegung in zwei bekannte Teile kennt (Komposita wie „Kakao“ + „röstung“). Ziel: weniger Fehl-Abstentionen bei umschreibenden Fragen, mehr abgefangene Negativ-Fälle.
  - R3 Anteil der bekannten Frage-Begriffe, die im Top-1-Ergebnis fehlen.
- **Messwerkzeuge:** `validate_catalog.py --sweep-gate` (je Zelle abgefangene Negativ-Fälle und Fehl-Abstentionen) und `--split` (Kalibrierung und Holdout, deterministisch, geschichtet nach `kind`).
- **Weg zur Vorgabe:** Schwellen und Variante am Kalibrierungsteil wählen, am Holdout bestätigen (0 Fehl-Abstentionen), dann neues ADR.
- **Auflösung sichtbar machen (F14):** `superseded_in_results` und `resolved_by_authority`; die Bedeutung von `widersprüchlich` bleibt.
- **Agentenvertrag:** `unmatched_terms`, `top1_missing_terms` und `term_coverage` sind auch bei `belegt` zu lesen. Das steht in Prompts, Skill und Doku.
- **Register-Alias (N7, ranking-ändernd, erst messen):** Alias sind `id`, `scope` und eine neue Liste `aliases`, nicht `note`; verglichen wird wortweise mit Präfix-Toleranz ab fünf gemeinsamen Zeichen. Messung am Demo-Katalog und am Owner-Katalog vor und nach der Änderung, dann ADR.

### 4.4 Messung der Qualität (F18)

- `validate_catalog.py --min-r10` (Vorgabe 1,00, bisheriges Verhalten) und `--min-mrr`: Gate gegen die Ziele des Vaults.
- `--explain` ordnet jeden verfehlten Fall ein: `nicht_im_index`, `vokabular` (kein Fragewort steht wörtlich in der Datei), `fenster` (im BM25-Ranking außerhalb der 60), `ranking` (im Fenster, aber zu weit hinten), `passage` (Datei gefunden, Beleg nicht in den ausgegebenen Abschnitten).
- **Ablauf für jede Ranking-Änderung:** erklären → Hebel wählen (Register, Überschriften, Synonyme, Komposita, Alias) → Kalibrierung → Holdout → ADR. Kandidaten: Alias-Korrektur (4.3), Komposita-Zerlegung als OR-Alternative, `tags`/`type` im Titelfeld (B-021).

### 4.5 Graph (ADR-009, ADR-010)

- **Format:** `source_file` immer POSIX-relativ (Helfer `rel_posix`, sieben Stellen); Entitäts-Knoten `file_type: rationale` plus `entity_type`; der Index liest alt und neu (`_is_entity`); `migrate-cache` berichtet standardmäßig und schreibt mit `--write`. Kein `INDEX_FORMAT`-Sprung.
- **Erstlauf:** `_run_pool` importiert `save_cached`; bei Fehlschlägen steht die erste Ursache auf der Konsole, `run` endet mit Exit 1.
- **Robustheit der Extraktion:** `parse_json` entfernt Code-Zäune und nimmt das äußerste Objekt; `normalize` prüft das Schema und kappt Listen, statt ganz zu scheitern. Bis zu drei Versuche mit Wartezeit (2 s, 8 s) bei Timeout, Verbindungsfehler, HTTP 429 und 5xx; kein Wiederholen bei anderen 4xx. Ein Reparaturversuch bei ungültigem JSON. Fehlerart je Dokument im Log.
- **Transparenz:** `--dry-run` nennt Dokumente, Backend, geschätzte Aufrufe und Dauer, ohne eine Anfrage zu senden. `graphify-out/wikitila_run_summary.json` hält Zähler, Durchsatz und Fehler fest.
- **Backend:** `--backend ollama|openai`, `--url`, `--model`, `--api-key-env` (Vorgabe `WIKITILA_API_KEY`), `--extra-json` für Anbieterschalter wie das Abschalten von Reasoning. Schlüssel nie als Argument, nie im Log. Bei einem Cloud-Backend gilt Graphifys strenge Filterregel für sensible Dateinamen.
- **Datenschutzsperre:** Ein Host außerhalb von localhost verlangt `--allow-cloud`, sonst Exit 2 mit der Meldung, welcher Dokumentkopf an welchen Host ginge.
- **Diagnose:** `status` meldet Dokument-Knoten mit Entitäts-Kanten ohne Index-Datei, die Abweichung zwischen Graph und Index und null Zuordnungen trotz brauchbarer Kanten. `wikitila_graph.py build` zählt erkannte, im Cache, ohne Cache, angelegte Dokument-Knoten und als `paper` geführte Markdown-Dateien; `run` extrahiert Letztere mit.
- **Grenze (Doku):** Der Cache-Schlüssel enthält die plattformeigene Pfadform. Nach einem Wechsel des Betriebssystems extrahiert `run` erneut.
- **Tests ohne Graphify:** Stubs für `graphify.*` und `chat`, kein Netz.

### 4.6 Ein Scope für Index und Graph (ADR-011)

Namen mit führendem `.` sind standardmäßig aus, Ordner wie Dateien. `[corpus] include_hidden = []` nimmt einzelne Namen zurück. `manifest` zählt sie als `excluded_hidden`. `lint --all` folgt demselben Scope. Der Setup-Prompt fragt nach versteckten Ordnern; erzeugtes Material gehört in einen sichtbaren Ordner.

### 4.7 Windows und Plattform (F10, F16, F17, N2)

- **Fixtures:** `TemporaryDirectory(ignore_cleanup_errors=True)` mit Verzeichnis-Aufräumen als erstes `addCleanup`; Subprozesse mit `encoding="utf-8"`; Symlink-Tests überspringen ohne Recht.
- **Encoding:** vier Datei-I/O-Stellen in `wikitila_graph.py`; `main()` stellt stdout und stderr auf UTF-8. Zuerst auf dem Windows-Runner nachstellen, dann ändern.
- **Zeilenenden:** `.gitattributes` mit `* text=auto eol=lf`, PNG `binary`.
- **Interpreter-Auswahl** in `install.sh`, `wikitila` und `wikitila.cmd`: `PYTHON` → `python3` → `python` → `py -3`, jeder durch echten Aufruf geprüft. Der Store-Stub besteht die Prüfung nicht.
- **`init` (neu, 0.5.0):** Die Installationslogik zieht von `install.sh` in einen Python-Unterbefehl (Config, leeres Register, `.gitignore`-Eintrag, Build, Abgleich, Status; idempotent, `--json`). Eine getestete Umsetzung für alle Plattformen statt zweier Skripte. `install.sh` bleibt dünner Hülle, `wikitila.cmd` ist der Einstieg für cmd und PowerShell.
- **CI:** Matrix `ubuntu-latest` und `windows-latest`, Python 3.11 bis 3.14; 3.15, sobald die Runner sie bieten. macOS optional.
- **Doku DE+EN:** Windows-Abschnitt in `installation` (git-bash oder natives Python, `--root C:/…`, `uv`, lange Pfade, Cloud-Platzhalter), Plattform-Hinweis in README und Skill statt Umbau aller Befehle.

### 4.8 Wissensbibliothek: Strukturen, Schreibseite, Prompts

| Baustein | Zweck | Wo er entsteht |
|---|---|---|
| Scope (`.graphifyignore`, `include_ext`, versteckte Einträge) | festlegen, was Wissen ist | Setup-Prompt Schritt 1 |
| Frontmatter-Profil `title`, `description`, `status`, `superseded_by` | suchtragende Metadaten | Schreib-Vertrag, `lint` |
| Authority-Register (`scope`, `canonical`, `supersedes`, `stale_after`, `aliases`) | maßgebliche Quellen, Ablösung, Freshness, Synonyme | Setup-Prompt Schritt 3 |
| Quellen-Brücke `wikitila-prep` | PDF, Office, Lange Dokumente → Auszüge mit `description` | 0.6.0 (E7) |
| Link-Graph und Entitäts-Graph | Navigation | `build`, `wikitila_graph.py` |
| Katalog (Kalibrierung, Holdout, Ziele je Vault) | Abnahme und Regressionsschutz | Setup-Prompt Schritt 6 |
| Eintrittsdateien (AGENTS.md, CLAUDE.md) | Konventionen in jeder Sitzung sichtbar | kopierfertiger Eintrittsblock DE+EN |
| Betriebsschleife (`build`, `check`, `lint`, `doctor`) | Aktualität und Gesundheit | `operations` |

- **`wikitila-prep`, Anforderungen (E7):** Auszüge tragen `title`, `description`, `type`, `source` und `source_sha`; Ablage in einem sichtbaren Ordner; nie still löschen (`--prune` berichtet, `--prune --write` löscht, Abbruch oberhalb einer Schwelle); idempotent per Quell-Hash; Pakete für PDF und Office nur hinter Schaltern; das Manifest führt Originale als „nach Typ ausgeschlossen“ und die erschlossenen Auszüge. ADR beim Start.
- **Lint:** Erzeugte Teile sind von sich aus konform. Bestehende generierte Ordner kommen in `exclude`; `status_values` ist konfigurierbar.
- **Setup-Prompt (§0, DE+EN):** versteckte Ordner und Bedarfs-Brücke (Schritt 1); Plattform und sauberer Werkzeug-Klon (2); `check` per Exit-Code, `doctor` (5); Katalog per `--split`, Signale bei `belegt` lesen (6); Backend-Frage mit Datenschutzhinweis, Nachweis über `status` (7); gleichzeitige Schreiber (Regeln).
- **Upgrade-Prompt (§0b):** lokale Änderungen am Werkzeug-Klon einsammeln (`git status`, `git log origin/main..HEAD`), zwei Kopien zu einer (Schritt 0); `migrate-cache`, Zahl „entfernt“ prüfen, `doctor` (1–2); Kalibrierung, Holdout, Ziele je Vault (5).
- **Abschlussbericht,** in beiden Prompts als verbindliches Muster: Werkzeug (Version, Plattform, `doctor`), Index (Dateien, Abschnitte, Drift, Lint), Graph (Backend, Zuordnungen, Hinweise), Abnahme (R@10, MRR, Passagen, Antwortstatus, Negativ) gegen die Ziele des Vaults, offene Punkte.

### 4.9 Qualitätssicherung

- **Statisch:** Pyflakes-Regeln (`F`) gepinnt in der CI über alle `.py`; die fünf heutigen Funde behoben. Optionale Abhängigkeiten in `requirements-optional.txt` (`graphifyy==0.4.16`, `networkx==3.6.1`), Dependabot auch für pip.
- **Dauertests für den Betrieb:** Absturz mitten im Build, parallele Builds, Index im Altformat (ohne `chunks`, ohne `meta.format`), `init` idempotent, Unlesbarkeit.
- **Vertragstest:** Schlüsselmengen von `search`, `build`, `status`, `check` und `doctor` im JSON; additive Änderungen aktualisieren ihn bewusst.
- **Perf-Skript** `tools/bench.py`: 100, 1.000 und 10.000 synthetische Dateien für Erstbuild, inkrementellen Build, `check`, Suche p50/p95. Werte gehören zur Release-Checkliste, nicht ins CI-Gate (Zeiten schwanken auf Runnern).
- **Review-Metaprompt (DE+EN):** Zahlen durch Verweis auf `pm/STATUS.md`; neue Phase F „Plattform, Fremdinstallation, Messdisziplin, Doku-Code-Drift“.

### 4.10 Veröffentlichung

- **Kein erzwungener Vollneubau** in 0.4.2 und 0.5.0: `INDEX_FORMAT` bleibt `"3"`. Ein Upgrade kostet nur den inkrementellen Build.
- **Release-Checkliste** (CONTRIBUTING, DE+EN): Version in `wikitila.py` und CHANGELOG, vier Gates, CI auf beiden Plattformen, Perf-Werte, Tag, Umstellung der Release-Worktrees, Nachmessung in den Vaults.
- **Signierte Tags (B-013):** Vaults laufen auf Tags; Signierung macht sie prüfbar. Braucht den Schlüssel des Owners.
- **`pyproject.toml` (E13):** Zero-Dependency-Paket mit Konsolen-Einstiegen, geprüft per `pip install -e .`; die Veröffentlichung auf PyPI ist ein eigener Beschluss.

## 5. Umsetzung nach Releases

### Schritt 0 — Patches der Partnerinstallation (E11)

- [ ] Commits `2a29e62` und `599f3eb` anfordern und gegen B-034, B-035, B-037 und B-028 halten. Kommen sie, ersetzen sie nach Review die gleichnamigen Schritte; die Tests hier bleiben Maßstab.

### Release 0.4.2 — Korrekturen und Härtung (keine Vertragsänderung)

Umgesetzt am 2026-12-01 im Branch `fix/produktionshaertung-0.4.2` (✅). Abweichungen und Gates: Abschnitt 9.

| AP | Inhalt | Backlog | Aufwand |
|---|---|---|---|
| 1 | ✅ Statische Prüfung in der CI, fünf Funde, `requirements-optional.txt` | B-046 | S |
| 2 | ✅ Graph-Erstlauf: Import, Ursache auf der Konsole, Exit 1; `TestGraph` mit Stubs | B-034 | S |
| 3 | ✅ Graph-Format: `rel_posix`, `rationale`, toleranter Leser, `migrate-cache` | B-035 | M |
| 4 | ✅ Graph-Diagnose in `status`, Zähler im Graph-Build, `paper`-Markdown | B-032 | M |
| 5 | ✅ Robuster Build: Unlesbares bleibt, Sperrmeldung, leere Frage. Die Konsistenzprüfung von `chunks` und `t` wechselt zu `doctor` (B-047) | B-045, B-048 | M |
| 6 | ✅ `--json` für `build`, `status` und `manifest`, Vertragstest | B-048 | S |
| 7 | ✅ Windows: Fixtures, Encoding, UTF-8-Ausgabe in allen drei Skripten, `.gitattributes`, CI-Matrix. Erster Lauf auf Windows nach dem Push | B-028, B-029 | M |
| 8 | ✅ Interpreter-Auswahl in `install.sh` und Wrapper | B-030 | S |
| 9 | ✅ Vertrag und Doku: Auflösungsfelder, Umfang von `mask_secrets`, Lint-Hinweise, Betrieb (Bedarfs-Brücke, gleichzeitige Schreiber, Cloud-Laufwerke), verfestigte Zahlen | B-038, B-039, B-040, B-033 | S |
| 10 | ✅ Dauertests (Absturz, parallel, Altindex) und `tools/bench.py`. Release-Schnitt 0.4.2 offen bis zur grünen Windows-CI | B-051 | M |

### Release 0.5.0 — Signale, Tor, Backend, Scope (Vertragsänderungen nach E1, E5, E6 und E9; entschieden am 2026-12-01)

| AP | Inhalt | Backlog | Aufwand |
|---|---|---|---|
| 11 | ✅ `check`: Exit 1 und `--json`; Exit-Code-Tabelle, Betriebsschleifen für Cron, systemd und Taskplaner | B-031 | S |
| 12 | ✅ Antwort-Tor Opt-in mit drei Regelvarianten, `--sweep-gate`, `--split` | B-037 | M |
| 13 | ✅ `validate_catalog.py`: `--min-r10`, `--min-mrr`, `--explain`, `--json` | B-041 | M |
| 14 | ✅ Graph-Backend mit Sperre, Robustheit der Extraktion, `--dry-run`, Zusammenfassungsdatei; SECURITY.md | B-036 | M |
| 15 | ✅ Scope: versteckte Einträge, `include_hidden`, Manifest-Kategorie | B-042 | S |
| 16 | ✅ `init`, `wikitila.cmd`, `doctor`, Index-Dateirechte | B-052, B-047, B-049 | M |
| 17 | ✅ Prompts, Skill, README, Metaprompt, Windows-Doku. `AGENTS.md` (E10) ist am 2026-12-01 dokumentiert (Gates, Konventionen, Dateien); Skill und README tragen die ersten Korrekturen | B-044 | M |
| 18 | ✅ Release-Checkliste, `pyproject.toml`, Release 0.5.0 | B-053 | S |

### Danach — Entscheidung und Messung

| AP | Inhalt | Backlog |
|---|---|---|
| 19 | `wikitila-prep` nach E7 gegen die Anforderungsliste (4.8), ADR beim Start | B-043 |
| 20 | Qualität am großen Vault: `--explain` am Owner-Katalog, Alias-Korrektur messen, Komposita- und `tags`-Hebel je nach Ursachenbild | B-041, B-050, B-010, B-015, B-021 |

**Reihenfolge innerhalb 0.4.2:** 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10. AP 1 kommt zuerst, weil es die Regression von gestern zeigt. Tatsächlich liefen die Spuren parallel: Graph und Infrastruktur (mit AP 1) neben dem ersten Kern-Paket, jedes mit eigenem Dateibesitz. AP 7 begann mit der Simulation auf Linux (`LC_ALL=C` ohne UTF-8-Vorgabe); der Lauf auf dem Windows-Runner folgt nach dem Push.

## 6. Tests

Alle in `test_wikitila.py` (eine Gate-Datei), synthetische Korpora, kein Netz.

| AP | Tests |
|---|---|
| 2 | `TestGraph`: `run` speichert jedes Dokument; scheiterndes `chat` → Zähler, Ursache, Exit 1 |
| 3 | Index: Backslash- und `concept`-Graph gibt dieselben Zuordnungen wie POSIX und `rationale`; `migrate-cache` berichtet ohne `--write`; unter Windows echte Pfade |
| 4 | `status` meldet nicht auflösbare Graph-Pfade, meldet nichts bei Passung |
| 5 | Unlesbare Datei und Ordner bleiben im Index, `unreadable` in Ausgabe und JSON, Warnung in der Suche; `chunks`/`t`-Abweichung → Hinweis; leere Frage → Exit 2; gesperrt → eigene Meldung |
| 6 | Vertragstest der Schlüsselmengen |
| 7 | Suite grün auf Windows; Symlink-Tests überspringen dort sauber |
| 10 | Absturz: alter Stand bleibt, Neuaufbau vollständig. Parallel: beide Exit 0. Altindex: wird vollständig neu gebaut |
| 11 | CLI: Drift → Exit 1 und `drift: true`; aktuell → Exit 0 |
| 12 | Vorgabe: Antwortstatus des Beispielkatalogs unverändert; Regel 7/0,5: Zimbabwe-Fall `nicht_belegt`, Positiv-Fälle unverändert; Sweep-Tabelle; Split deterministisch, Vereinigung gleich Katalog |
| 13 | Gate mit Unterschranke; `--explain` liefert die fünf Ursachenklassen |
| 14 | Backend `openai` gegen Stub: URL, Payload, Schlüssel nur aus der Umgebungsvariable; Nicht-localhost ohne `--allow-cloud` → Exit 2; ungültiges JSON → Reparaturversuch; 429 → Wiederholung mit Wartezeit |
| 15 | `.trash/x.md` nicht indexiert; mit `include_hidden` doch; `manifest` zählt `excluded_hidden` |
| 16 | `init` idempotent (Config einmal, Register leer, `.gitignore` einmal); `doctor`-Codes je Befund; Index-Modus 0600 (POSIX); Rauchtest auf beiden Plattformen |

## 7. Rollout

| Stufe | Wo | Wer | Prüfung |
|---|---|---|---|
| 1 | CI | Agent | grün auf beiden Plattformen, statische Prüfung ohne Befund |
| 2 | Snapshot einer Vault-Kopie | Agent oder Partner | `doctor`, `build`, `status`, Katalog `--json` vorher und nachher: Recall gleich oder besser, jede Statusänderung erklärt |
| 3 | Referenz-Vault des Owners (Linux, Release-Worktree) | Owner | Tag umstellen, `build`, `check` Exit 0, Katalogmessung, Vergleich mit Baseline, Eintrag in `pm/STATUS.md` |
| 4 | Partnerinstallation (Windows) | Owner oder Partner | nach Schritt 0: Zuordnungen deutlich über 55, `doctor` ohne Befund, Lint ohne Verstöße, Gate mit den Zielen des Vaults |
| 5 | Allgemein | — | Release-Notizen mit Migrationshinweisen |

Der Agent misst nie auf einem echten Vault (Regel aus `AGENTS.md`); Stufen 3 und 4 sind Owner-Messungen.

## 8. Risiken und Rückweg

- **E1 ist breaking.** Skripte mit `check` in einer `set -e`-Kette bleiben ab 0.5.0 bei Drift stehen. Rückweg: `git revert`, begrenzt auf `main()` und `cmd_check`.
- **E9 nimmt Bestände aus dem Index.** Wer absichtlich versteckte Ordner indexiert, sieht sie beim nächsten `build` unter „entfernt“; `include_hidden` stellt den Zustand wieder her.
- **Unlesbares bleibt als letzter Stand** und kann veraltet sein. Die Warnung in der Suche und die `unreadable`-Liste machen das sichtbar; `doctor --fix` ist der saubere Neuaufbau.
- **Schwellen des Antwort-Tors** sind ein Lauf eines Anbieters am Partner-Vault. Ohne Holdout keine Vorgabe (ADR-008). R2 hängt am Wortschatz (`fts5vocab`); fehlt er, läuft der Sweep mit R1 und R3.
- **Cloud-Backend** versendet Dokumentköpfe. Sperre und Doku sind Teil von AP 14.
- **Windows ist hier nicht ausgeführt.** F10, F16 und die Ausgabe-Kodierung stammen aus dem Bericht bzw. aus Pythons Verhalten; AP 7 beginnt mit dem Lauf auf dem Runner.
- **Cache-Migration** schreibt nur mit `--write`; ein erneuter `run` stellt den Cache wieder her.
- **Partner-Patches** können andere Vorgaben enthalten. Vergleichen, nicht mergen.
- **Alias-Korrektur** ändert das Ranking. Erst Demo-Katalog, dann Owner-Katalog, dann ADR.

## 9. Ergebnis (nach Abschluss)

**Umsetzung 0.5.0 am 2026-12-01, derselbe Branch, ohne Sub-Agents.** Das Nutzungslimit der Fünf-Stunden-Periode war erreicht; der steuernde Agent hat alle acht Pakete selbst umgesetzt, in der Reihenfolge Kern, Messwerkzeuge, Graph-Backend, Doku.

Gates am 2026-12-01 nach 0.5.0: 165 Tests grün (142 nach 0.4.2), auch im Lauf ohne UTF-8-Vorgabe; statische Prüfung ohne Befund; Demo-Katalog unverändert R@10 1,00 · MRR 1,000 · Gate bestanden; `init` und `install.sh` in fünf Rauchfällen bestanden, das Paket per `pip install -e .` in einer frischen Umgebung installierbar.

Abweichungen vom Plan (0.5.0):

- **AP 13 ohne die Owner-Messung:** `--explain` und die Ziele je Vault sind Werkzeuge; die Ursachenanalyse am eigenen Katalog (B-041) macht der Owner.
- **AP 12 mit drei Regelvarianten im Sweep.** R2 (unerklärter fremder Begriff über den Wortschatz) steht nur im Messwerkzeug, nicht im Suchpfad; Vorgabe wird nur R1. Der Wortschatz wird über eine temporäre `fts5vocab`-Tabelle gelesen, auch auf einer nur lesend geöffneten Indexdatei.
- **AP 16 ohne eigenen PowerShell-Installer:** `init` trägt die Logik in Python, `wikitila.cmd` ist der Einstieg. Die Datei ist auf keinem Windows gelaufen.
- **Manifest zählt versteckte Einträge hinter ignorierten:** Was ausdrücklich per Konfiguration ausgeschlossen war, zählt weiter als ignoriert und nicht als neu ausgeschlossen.
- **`validate_catalog.py --explain`** ordnet auch Fälle ein, die nicht auf Rang 1 liegen (die zwölf Fälle aus B-010 sind von dieser Art).
- **AP 18 ohne Release-Schnitt:** Version und Tag bleiben bei 0.4.1, der Changelog steht unter `[Unreleased]`.

**Umsetzung 0.4.2 am 2026-12-01, Branch `fix/produktionshaertung-0.4.2`, mit fünf Sub-Agents nach Dateibesitz.** Die Kern-Spur lief in drei Schritten nacheinander, Graph und Infrastruktur in eigenen Worktrees. Das dritte Kern-Paket übernahm der Orchestrierer selbst: Der Agent scheiterte am Nutzungslimit, bevor er angefangen hatte. Jeden Diff hat der Orchestrierer gelesen, die Gates selbst laufen lassen.

**Gates am 2026-12-01:** 129 Tests grün (82 davor), auch im Lauf ohne UTF-8-Vorgabe (vorher 37 Fehler); statische Prüfung ohne Befund (vorher sechs); Demo-Katalog unverändert R@10 1,00 · MRR 1,000 · Antwortstatus 5/7 · Gate bestanden; `lint --all` ohne Verstoß; Installer in fünf Fällen bestanden (normal zweimal, Store-Stub, alle Kandidaten scheitern, ungeeignetes `PYTHON`); `tools/bench.py`: Erstbuild für 100 · 1.000 · 10.000 Dateien 0,1 s · 0,2 s · 1,8 s, Suche p50 bei 10.000 Dateien 3 ms (Referenz 2026-11-15: 0,0 s · 0,2 s · 3,2 s und 3 ms).

**Abweichungen vom Plan:**

- **AP 5 ohne die Konsistenzprüfung** von `chunks` und `t`: Sie gehört zur Gesundheitsprüfung `doctor` (B-047, 0.5.0).
- **AP 7:** Die CI-Matrix enthält Windows; der erste Lauf steht erst nach dem Push aus. Die Korrektur der Fixtures ist aus der Simulation abgeleitet, nicht auf Windows beobachtet.
- **AP 10 ohne Release-Schnitt:** Version und Tag bleiben bei 0.4.1, der Changelog steht unter `[Unreleased]`, bis die CI auf Windows grün ist (Rollout, Stufe 1).
- **`wikitila_graph.py` beendet Bedienfehler mit Exit 2** (vorher 1): `run` bedeutet seit diesem Release mit Exit 1 „Dokumente gescheitert“; beides muss unterscheidbar bleiben.
- **Ein vorgegebenes `PYTHON`, das den Anforderungen nicht genügt, bricht ab**, statt auf einen anderen Interpreter auszuweichen (der erste Entwurf des Installers wich aus).
- **`validate_catalog.py` bekam die UTF-8-Umschaltung ebenfalls.** Sie fehlte im Entwurf und zeigte sich erst in der Simulation.
- **Die Graph-Tests liegen in `test_wikitila_graph.py`** (Klasse `TestGraph`) und werden von der Gate-Datei geladen.
- **ADR-010 und ADR-012 sind angenommen** (Umsetzungsauftrag des Owners). ADR-007 und ADR-008 bleiben vorgeschlagen, mit verzeichnetem Umsetzungsstand.

**Folgearbeiten:** Push durch den Owner und der erste Lauf der CI auf Windows; Release-Schnitt (0.5.0 enthält 0.4.2) nach grüner CI; E11 (Patches der Partnerinstallation anfordern und vergleichen); E7 (`wikitila-prep`, AP 19); Owner-Messung am eigenen Katalog mit `--explain` und `--sweep-gate` (B-041, B-050).

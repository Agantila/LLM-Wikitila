# Backlog

Priorität: P1 = als Nächstes · P2 = bald · P3 = bei Gelegenheit. Status: ✅ · 🟡 · ⏳ · ⚠️

## Offen

| ID | Prio | Status | Thema | Bezug |
|---|---|---|---|---|
| B-028 | P1 | 🟡 | Suite auf Windows grün: Fixtures (aufräumen erst nach dem Schließen der Verbindungen), Subprozess-Encoding, UTF-8-Ausgabe in allen drei Skripten und die CI-Matrix `windows-latest` sind umgesetzt. Offen: der erste Lauf auf dem Windows-Runner nach dem Push | Review 2026-11-30 (F16), Plan 2026-11-30-partnerreview |
| B-031 | P1 | ⏳ | `check`: Exit 1 bei Drift und `check --json`; Installer toleriert es (breaking, 0.5.0). Unlesbares gilt in `check` bereits als Drift | Review 2026-11-30 (F1), ADR-007 |
| B-037 | P1 | ⏳ | Antwort-Tor-Regel als Opt-in (`[rank] abstain_min_len`, `abstain_max_coverage`) mit drei Regelvarianten, `validate_catalog.py --sweep-gate` und `--split`; Vorgabe erst nach Holdout | Review 2026-11-30 (F6), ADR-008, B-016 |
| B-042 | P1 | ⏳ | Versteckte Einträge standardmäßig aus dem Scope (`[corpus] include_hidden`), Manifest-Kategorie `excluded_hidden`; gelöschte Obsidian-Notizen antworten heute als `belegt` | Plan 2026-11-30-partnerreview (N1, F13), ADR-011 |
| B-036 | P2 | ⏳ | Graph-Backend `ollama\|openai`, Schlüssel aus Umgebungsvariable, JSON mit Reparaturversuch, Datenschutzsperre `--allow-cloud`; SECURITY.md und Doku | Review 2026-11-30 (F9), ADR-009 |
| B-041 | P2 | ⏳ | Ziele je Vault: `validate_catalog.py --min-r10`/`--min-mrr`, `--explain` und `--json`; Ursachenanalyse der verfehlten Fälle (Owner-Messung) | Review 2026-11-30 (F18), B-010 |
| B-044 | P2 | 🟡 | `AGENTS.md`-Konventionen und Gates ✅ (2026-12-01), erste Korrekturen an Skill und README ✅. Offen: Setup-/Upgrade-Prompt (Windows, Exit-Code, Graph-Nachweis, Holdout, lokale Werkzeug-Änderungen) und der Review-Metaprompt (Phase F) | Plan 2026-11-30-partnerreview |
| B-047 | P2 | ⏳ | `doctor`: Python/SQLite, Konfiguration, Index-Konsistenz (`chunks` und `t`, aus B-045 hierher verschoben), Register, Graph, Scope, Dateirechte, Cloud-Ordner; `--json` mit stabilen Codes, `--deep`, `--fix` | Plan 2026-11-30-partnerreview |
| B-050 | P2 | ⏳ | Register-Alias: Freitext `note` und Teilstring-Treffer wirken als Alias, die Doku nennt nur `scope`. Alias auf `id`/`scope`/`aliases` mit Wort-Treffer — ranking-ändernd, erst am Owner-Katalog messen, dann ADR | Plan (N7), B-010 |
| B-052 | P2 | ⏳ | `init`: Installationslogik von `install.sh` in einen Python-Unterbefehl (idempotent, `--json`), dazu `wikitila.cmd` als Einstieg für cmd und PowerShell | Review 2026-11-30 (F10) |
| B-021 | P2 | 🟡 | Doku-Teil erledigt (indexierte Frontmatter-Felder in architecture.de/en, README, Prompts). Offen: Entscheidung tags/type indexieren (Messung, dann ADR) | Review 2026-11-27 (F3) |
| B-022 | P3 | 🟡 | Demo-Korpus lint-konform, ein description-Fall im Katalog, `lint --all` als CI-Gate ✅. Offen: Katalogfall nur über `status` erreichbar (Unit-Test deckt es ab) | Review 2026-11-27 (F5) |
| B-010 | P2 | 🟡 | Regression behoben (0.4.1: bester Chunk statt Summe): Referenz-Vault R@10 1,00, MRR 0,764 (vorher 0,682). Ziel MRR ≥ 0,80 offen — 12 Fälle auf Rang 2–9; Abdeckungs-Bonus und Chunk-Summe gemessen schlechter, nicht erneut versuchen | Plan 2026-11-27-b010-ranking |
| B-015 | P2 | 🟡 | Passagen-Präsenz 48 % (Top-1, volle Passagen) → höher: Authority-Wert-Chunks, Frontmatter-Status, kurze Abschnitte indexiert; Owner-Messung offen | Plan 2026-11-25 |
| B-016 | P2 | 🟡 | Semantische Abstention 7/8 FP → Coverage-Note (`term_coverage`/`uncovered`) umgesetzt; Antwort-Tor bleibt Signal-only (ADR-005). Verschärfung als Opt-in geplant (B-037, ADR-008), Owner-Messung offen | Plan 2026-11-25 |
| B-011 | P2 | ⏳ | Link-Graph inkrementell statt komplett neu bauen (Regex über alle Texte bei jedem Build) | Review Phase C |
| B-039 | P3 | 🟡 | Doku zum Umfang von `mask_secrets` ✅ (SECURITY.md und operations, DE+EN). Offen und optional: Schalter `mask_contacts` | Review 2026-11-30 (F15) |
| B-043 | P3 | ⏳ | `wikitila-prep` ins Repo (PDF-Auszüge in den `.md`-Scope): Entscheidung E7, Anforderungsliste im Plan, ADR beim Start | Review 2026-11-30 (F2, F11, F12) |
| B-049 | P3 | 🟡 | Hinweis auf Cloud-Synchronisation von `.wikitila/` in der Doku ✅. Offen: Index-Datei nur für den Eigentümer lesbar (POSIX, 0600) und der Hinweis in `doctor` | Plan (N6) |
| B-012 | P3 | ⏳ | BM25-Kosten bei sehr häufigen Termen (Query mit ca. 1.500 Treffern: 50 ms): ggf. `limit` vor dem Ranking oder Ausschluss häufiger Terme messen | Review Phase C |
| B-013 | P3 | ⏳ | Release-Signierung (signierte Tags) prüfen. Actions sind bereits auf Commit-SHA gepinnt und werden per Dependabot aktualisiert | F13 |
| B-053 | P3 | ⏳ | Release-Checkliste in CONTRIBUTING (DE+EN), `pyproject.toml` vorbereiten; PyPI-Veröffentlichung nach Entscheidung E13 | Plan (E13) |
| B-014 | P3 | ⏳ | Englische Übersetzung der PM-Dokumente, falls externe Beitragende dazukommen | — |

## Erledigt

| ID | Thema | Erledigt | Bezug |
|---|---|---|---|
| B-034 | `wikitila_graph.py run`: Erstlauf repariert (Regression aus 0.4.0), erste Ursache auf der Konsole, Exit 1 bei gescheiterten Dokumenten, Bedienfehler Exit 2 | 2026-12-01 | ADR-010, Plan 2026-11-30-partnerreview |
| B-035 | Graph-Format: `source_file` immer POSIX, Entitäts-Knoten `rationale`, toleranter Leser im Index, `migrate-cache`; kein `INDEX_FORMAT`-Sprung | 2026-12-01 | ADR-010 |
| B-032 | Graph-Diagnose: `status` meldet nicht auflösbare Graph-Pfade und Abweichungen zum Index (`graph` in `--json`); Zähler im Graph-Build; `paper`-Markdown wird extrahiert | 2026-12-01 | ADR-010 |
| B-045 | Unlesbare Dateien und Ordner bleiben mit letztem Stand im Index und werden gemeldet (`unreadable` in build/check/status, Warnung in der Suche) | 2026-12-01 | ADR-012 |
| B-046 | Statische Prüfung in der CI (ruff, Pyflakes-Regeln, gepinnt), sechs Funde behoben, `requirements-optional.txt`, Dependabot auch für pip | 2026-12-01 | Plan (N8) |
| B-029 | `.gitattributes` (LF), Datei-I/O mit Encoding, UTF-8-Ausgabe in `wikitila.py`, `wikitila_graph.py` und `validate_catalog.py`; Kodierungs-Gate in `AGENTS.md` | 2026-12-01 | Plan (N2) |
| B-030 | Interpreter-Auswahl in `install.sh` und Wrapper (je durch Aufruf geprüft, ungeeignetes `PYTHON` bricht ab), Windows-Abschnitt in der Doku, DE+EN | 2026-12-01 | Review 2026-11-30 (F10) |
| B-033 | Doku Betrieb: Ein-Index-Betrieb mit Bedarfs-Brücke, gleichzeitige Schreiber, Cloud-Laufwerke, unlesbare Dateien; verfestigte Zahlen ersetzt | 2026-12-01 | Review 2026-11-30 (F3, F4) |
| B-038 | `superseded_in_results` und `resolved_by_authority` in der Suche; Doku zur Bedeutung von `widersprüchlich` | 2026-12-01 | ADR-008 |
| B-040 | Doku Lint: generierte Ordner über `exclude` oder `description` erzeugen lassen; `status_values` konfigurierbar | 2026-12-01 | Review 2026-11-30 (F12) |
| B-048 | `--json` für `build`, `status`, `manifest` mit Vertragstest; leere Frage und gesperrter Index mit eigener Meldung (Exit 2) | 2026-12-01 | ADR-007 |
| B-051 | Dauertests für den Betrieb (Absturz mitten im Build, parallele Builds, Index im Altformat), UTF-8-Pipe-Test, `tools/bench.py` | 2026-12-01 | Plan 2026-11-30-partnerreview |
| B-027 | Messung im Referenz-Vault nach Release 0.4.0: Vollneubau ohne Messwert-Effekt (Index war faktisch aktuell), R@10 0,94 · MRR 0,682 · Passagen 42 % · Abstention-Signal 8/8 · Antwortstatus 27/44; vault-eigener OKF-Linter durch `lint --all` ersetzt | 2026-11-27 | Sitzung 2026-11-27-vault-einsatz-0.4.0 |
| B-023 | Indexformat-Version erzwingt Vollneubau nach Upgrade, `check`/`status` melden veraltetes Format | 2026-11-27 | ADR-006, Plan 2026-11-27-produktionsreife |
| B-024 | Konfigurationsprüfung (Typen, Unbekanntes), Fehlerpfade ohne Traceback (SQLite, Netz, numpy, Python-Version, Strg-C, Broken Pipe), `--root`/`-k`-Validierung, Verbindungen geschlossen | 2026-11-27 | Plan 2026-11-27-produktionsreife |
| B-025 | `validate_catalog.py --gate`, Antwortstatus-Ebene, Katalogprüfung; `eval` ohne Negativfälle; CI 3.14 + lint + Gate | 2026-11-27 | Plan 2026-11-27-produktionsreife |
| B-026 | Frontmatter-Randfälle (BOM, leer, Dateiende, Schlüssel mit Bindestrich), Installer mit leerem Register und `PYTHON`, Wrapper, `wikitila_graph.py`-Fehlerpfade | 2026-11-27 | Plan 2026-11-27-produktionsreife |
| B-019 | Schreib-Vertrag-Schritt in Setup-Prompt (§0 Schritt 4) und Upgrade-Prompt (§0b Schritt 4), DE+EN synchron | 2026-11-27 | Plan 2026-11-27, Review 2026-11-27 (F1/F4/F6) |
| B-020 | `wikitila.py lint` (Einzeldatei + --all + --json, `[lint]`-Konfiguration, zweistufig Verstoß/Hinweis, gleiche parse_doc-Sicht wie der Index, Exit 1 bei Verstößen) | 2026-11-27 | Plan 2026-11-27, Review 2026-11-27 (F2) |
| B-017 | Suchsicht: Query-`trace`, Register-Metadaten (`authority`/`verified_at`), `coverage`-Befehl | 2026-11-25 | Plan 2026-11-25, ADR-005 |
| B-018 | Kurze Abschnitte mit Überschrift werden indexiert (vorher < `min_chunk_chars` verworfen) | 2026-11-25 | Plan 2026-11-25 |
| B-100 | F1 Index-Pfad der Vorlage `.wikitila/`, `.gitignore`-Eintrag durch `install.sh` | 2026-11-15 | ADR-003 |
| B-101 | F2 Maskierung aller Ausgabefelder | 2026-11-15 | — |
| B-102 | F3/F4 Tabelle `chunks`, linearer Build, kandidatenbasierte Suche | 2026-11-15 | ADR-002 |
| B-103 | F5 Register-Validierung mit Warnungen | 2026-11-15 | — |
| B-104 | F6 Lesebefehle verlangen einen Index (Exit 2) | 2026-11-15 | ADR-003 |
| B-105 | F7/F8 Symlink-Policy, `manifest` robust | 2026-11-15 | ADR-004 |
| B-106 | F9 klare Fehler bei kaputtem TOML, Warnung bei kaputtem `graph.json` | 2026-11-15 | — |
| B-107 | F10 Größengrenze in Bytes vor dem Lesen | 2026-11-15 | — |
| B-108 | F11 Abwertung höchstens einmal | 2026-11-15 | — |
| B-109 | F12 `wikitila_graph.py --root`, `mkdir` | 2026-11-15 | — |
| B-110 | F13 PyPI-Name `graphifyy` gepinnt, MRR-Ziel offen dokumentiert, Demo-Korpus | 2026-11-15 | — |
| B-111 | PM-Struktur, Memory, CI, Repo-Vorlagen | 2026-11-15 | — |
| B-002 | Installation im Referenz-Vault von der alten Kopie (`.sbs/`) auf Release-Worktree `v0.2.0` umgestellt, `.wikitila/` gitignored, Werkzeug-Repo aus Vault-Index entfernt | 2026-11-15 | Entscheidung im Vault |
| B-001 | Öffentliches Repo `Agantila/LLM-Wikitila` angelegt, `main` und Tag `v0.2.0` gepusht, CI auf Python 3.11 bis 3.13 grün | 2026-11-16 | Sitzung 2026-11-16-veroeffentlichung-github |

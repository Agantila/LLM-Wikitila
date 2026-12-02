# AGENTS.md — Arbeitsanweisung für KI-Agenten

Gilt für jeden Agenten (Claude Code, Codex, Cursor, …), der **an diesem Repository entwickelt**.
Wer LLM-Wikitila in einem fremden Ordner **installieren oder betreiben** soll, liest [docs/agentic-setup.de.md](docs/agentic-setup.de.md) bzw. [docs/agentic-setup.en.md](docs/agentic-setup.en.md) und den Skill [skills/llm-wikitila/SKILL.md](skills/llm-wikitila/SKILL.md).

## 1. Projekt in einem Satz

Lokale, belegbare Suche plus Wissensgraph für Projekt-Ordner (Markdown, Text und Office-Standard-Dateitypen): SQLite FTS5/BM25, deterministischer inkrementeller Link-Graph, Authority-Register und ein modellfreier Antwortvertrag mit vier Status. Laufzeit nur Python-Standardbibliothek (≥ 3.11); `.pdf` optional über `pypdf`.

## 2. Sitzungsprotokoll (Pflicht)

**Start**
1. [pm/STATUS.md](pm/STATUS.md) lesen: aktueller Stand, offene Punkte, nächster Schritt.
2. [pm/memory/MEMORY.md](pm/memory/MEMORY.md) lesen: Index des Projektgedächtnisses. Relevante Einträge öffnen.
3. Zur Aufgabe passende Einträge in [pm/BACKLOG.md](pm/BACKLOG.md) und [pm/adr/INDEX.md](pm/adr/INDEX.md) suchen.
4. `python3 -m unittest test_wikitila` laufen lassen. Die Basis muss grün sein, bevor du etwas änderst.

**Arbeit**
5. Nicht-triviale Aufgabe (mehr als eine Datei oder Verhaltensänderung): zuerst einen Plan in `pm/plans/JJJJ-MM-TT-<thema>.md` nach [pm/plans/TEMPLATE.md](pm/plans/TEMPLATE.md) schreiben. Der Plan nennt Backlog-IDs, Schritte, Tests und das Abnahmekriterium.
6. Strukturelle Entscheidung (Datenmodell, Ausgabevertrag, Abhängigkeit, Sicherheitsverhalten): ADR in `pm/adr/` nach [pm/adr/TEMPLATE.md](pm/adr/TEMPLATE.md) anlegen und in `INDEX.md` eintragen. Für triviale Refactorings kein ADR.
7. Jede Verhaltensänderung bekommt einen Test in `test_wikitila.py` (synthetischer Korpus, kein Netz). Tests für `wikitila_graph.py` stehen mit Stubs in `test_wikitila_graph.py` und laufen über dieselbe Gate-Datei.

**Ende**
8. Gates grün (Abschnitt 4). `CHANGELOG.md` unter `[Unreleased]` ergänzen.
9. `pm/BACKLOG.md` (Status) und `pm/STATUS.md` (Stand, nächster Schritt) aktualisieren.
10. Sitzungsnotiz `pm/sessions/JJJJ-MM-TT-<thema>.md`: was getan, was offen, was die nächste Sitzung wissen muss.
11. Neue, nicht offensichtliche Erkenntnisse als Memory-Eintrag festhalten (Abschnitt 5).

## 3. Verbindliche Designentscheidungen (nicht ohne ADR ändern)

Begründung: [ADR-001](pm/adr/ADR-001-verbindliche-designentscheidungen.md) und [docs/architecture.de.md](docs/architecture.de.md).

- Kein Vector-Store-Dienst. Embedding ist optional und aus.
- Kein Modell im Laufzeitpfad (Decision-Modelle wurden gemessen schlechter).
- Scope = `.md`, `.txt` und Office-Standard-Dateitypen (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf` nur Standardbibliothek; `.pdf` optional über `pypdf`), konfigurierbar über `[corpus] include_ext` ([ADR-013](pm/adr/ADR-013-office-dateitypen-im-scope.md)). Alles andere (inkl. Legacy-Binärformate `.doc`/`.xls`/`.ppt`) führt das Source-Manifest als Ausschluss; deterministisch nicht extrahierbare Dateien (`unextractable`) werden getrennt von I/O-Fehlern (`unreadable`) gemeldet und erzeugen keinen Endlos-Drift in `check`.
- Authority-Register: Nur der Mensch setzt `authority_confirmed: true`.
- `score` ist ein RRF-Rangwert, keine Konfidenz. Vier Antwortstatus; „nicht_belegt“ heißt nicht „existiert nicht“.
- `mask_secrets` ist standardmäßig an und gilt für **alle** Textfelder der Ausgabe. Der Index enthält Volltext und bleibt lokal (`.wikitila/`).
- Laufzeitcode nur mit der Standardbibliothek. Optionale Pakete nur in `wikitila_graph.py` oder hinter Schaltern.
- Ein Lesefehler ist keine Löschung: Unlesbare Dateien und Ordner bleiben mit letztem Stand im Index und werden gemeldet ([ADR-012](pm/adr/ADR-012-unlesbares-bleibt-im-index.md)).
- Die Graph-Schnittstelle ist der POSIX-relative Pfad, Entitäts-Knoten tragen `file_type: rationale` ([ADR-010](pm/adr/ADR-010-graph-schnittstelle-posix-rationale.md)).
- Jeder Fehlzustand ist signalisiert: Exit-Code, JSON-Feld oder Warnung. `check` und `doctor` enden bei Befund mit Exit 1; mit `--json` steht auf stdout nur das Objekt ([ADR-007](pm/adr/ADR-007-check-exit-code-bei-drift.md)).
- Das Antwort-Tor bleibt bei Vorgabe signalbasiert (ADR-005). Die Regel (`[rank] abstain_min_len`) ist Opt-in; Schwellen werden zur Vorgabe nur nach Kalibrierung und Holdout ([ADR-008](pm/adr/ADR-008-antwort-tor-opt-in.md)).
- Der Graph-Aufbau läuft mit Ollama; ein Cloud-Backend nur mit `--allow-cloud`, Schlüssel nie auf der Kommandozeile ([ADR-009](pm/adr/ADR-009-graph-backend-openai-kompatibel.md)).
- Ein Scope für Index und Graph: Versteckte Einträge (Name mit führendem Punkt) sind standardmäßig aus, `include_hidden` ist die Ausnahme ([ADR-011](pm/adr/ADR-011-ein-scope-versteckte-eintraege.md)).
- Register-Alias ist ein Wort-Treffer über `id`, `scope` und `aliases`; `note` und Teilstrings wirken nie ([ADR-014](pm/adr/ADR-014-register-alias-wort-treffer.md)).
- Der Index merkt sich die Verarbeitungsoptionen (`VERARBEITUNGSOPTIONEN`, `meta.processing`); ein Wechsel erzwingt den Vollneubau und ist signalisiert (`options_changed`, `INDEX_OPTIONEN`) bis er geschah ([ADR-015](pm/adr/ADR-015-index-verarbeitungs-fingerabdruck.md)).
- Kontaktdaten maskiert nur `mask_contacts` (Opt-in, Vorgabe aus); `mask_secrets` bleibt Vorgabe an ([ADR-016](pm/adr/ADR-016-mask-contacts-opt-in.md)).
- Schreibseitige Belegprüfung (`verify`), Menschen-Triage (`triage`), Aufnahme-Gate (`preflight`), Freshness-Vertrag (`stale_after` → `belegt_gueltigkeit_unbestaetigt`, Format-/Options-Warnung in `search`, `search --refresh`) und durchgängige Cloud-Grenze (einheitliche `localhost`-Sperre, Pflicht-Maskierung vor Cloud-Versand, `local_only`/`cloud: deny`, `wikitila_cloud_audit.jsonl`) gelten verbindlich ([ADR-019](pm/adr/ADR-019-belegpruefung-freshness-und-cloud-grenze.md)).
- Deterministische, nur-lesende Bestandsaufnahme (`inspect`), Single-Source-Playbooks in `skills/llm-wikitila/references/` und ein einziger Universal-Bootstrap-Prompt für Greenfield, Second-Brain-Übergang und Upgrades gelten verbindlich ([ADR-020](pm/adr/ADR-020-universal-onboarding-and-upgrade.md)).

## 4. Gates (vor jedem Commit)

Ein Aufruf für alle sechs Gates: `tools/gates.sh` (wählt den Interpreter wie `install.sh`: `PYTHON` → `python3` → `python` → `py -3`, geprüft auf ≥ 3.11 und sqlite3/FTS5; `--ohne-ruff` überspringt die statische Prüfung ausdrücklich und meldet ⚠️). Die Einzelbefehle:

```bash
python3 -m unittest test_wikitila                     # alle grün (eine Gate-Datei, inkl. Graph-Tests mit Stubs)
ruff check --isolated --select F .                    # statische Prüfung ohne Befund (lokal ohne Installation: uvx ruff@0.17.6 check --isolated --select F .)
python3 wikitila.py --root examples/demo-corpus build
python3 validate_catalog.py --root examples/demo-corpus --catalog golden_catalog.example.jsonl --gate   # R@10 1.00, Exit 0
python3 wikitila.py --root examples/demo-corpus lint --all            # Demo-Korpus ohne Verstoß
env -u PYTHONIOENCODING PYTHONUTF8=0 PYTHONCOERCECLOCALE=0 LC_ALL=C python3 -m unittest test_wikitila   # Kodierung ohne UTF-8-Vorgabe (Windows-Codepage), grün
```

Auf Rechnern, deren `python3` älter als 3.11 ist oder kein sqlite3 hat, die Gates mit einem passenden Interpreter ausführen (z. B. `/usr/bin/python3`); unter Windows heißt der Interpreter `python` oder `py -3`. Maßgeblich ist die Zeile `Ran N tests … OK`.

Die CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) führt dieselben Gates als Matrix auf `ubuntu-latest` und `windows-latest` mit Python 3.11 bis 3.14 aus, dazu die statische Prüfung in einem eigenen Job und den Installer-Rauchtest (idempotent, Store-Stub).

**Nie auf einem echten Vault evaluieren oder testen.** Das verzerrt die Katalogwerte und kann private Inhalte in Ausgaben bringen. Härtungstests nur in temporären Ordnern.

## 5. Projektgedächtnis (Memory)

Ort: [pm/memory/](pm/memory/). Pro Datei steht genau ein Fakt, mit Frontmatter:

```markdown
---
name: <kebab-case-slug>
description: <eine Zeile, entscheidet über Relevanz beim Lesen>
type: decision | learning | pitfall | reference
---
<Fakt>. **Warum:** … **Anwenden:** …  Verwandte Einträge: [[anderer-slug]]
```

- Nach dem Anlegen eine Zeile in `MEMORY.md` ergänzen: `- [Titel](datei.md) — Kurzbeschreibung`.
- In Memory gehört, was **nicht** aus Code, Git-Log oder Doku ablesbar ist: Messergebnisse, Fallstricke, verworfene Wege.
- Vor dem Anlegen prüfen, ob es schon einen Eintrag gibt. Dann den bestehenden aktualisieren. Falsche Einträge löschen.
- Keine Secrets, keine Vault-Inhalte, keine personenbezogenen Daten.

## 6. Konventionen

- Sprache: **Englisch** ist die neue primäre Repository-Sprache ab 2026-12-02 (README, neue Doku, neue Diagramme, neue PM-Dokumente, Commits, Releases). Deutsch wird nur für bereits vorhandene deutsche Dateien (`README.de.md`, `docs/*.de.md`) synchron weitergepflegt; keine neuen rein deutschen Dokumente anlegen.
- Status-Symbole in PM-Dateien: ✅ erledigt · 🟡 in Arbeit · ⏳ offen · ⚠️ Risiko.
- Commits: `typ(bereich): kurz` (z. B. `fix(search): …`, `docs: …`, `pm: …`). Arbeit auf einem Branch, Merge per Pull Request. Committen und pushen nur auf ausdrücklichen Auftrag des Owners. Keine `Co-Authored-By`-Zeilen.
- Versionen nach SemVer. Die Version steht in `wikitila.py` (`__version__`) und in `CHANGELOG.md`.
- Fehler für Nutzer: `WikitilaError` mit verständlicher Meldung (Exit-Code 2), kein Traceback.
- Wer ändert, was `build` aus einer unveränderten Datei erzeugt (`parse_doc`, `chunk_text`, Felder in `files`/`t`), erhöht `INDEX_FORMAT` in `wikitila.py` ([ADR-006](pm/adr/ADR-006-indexformat-version.md)). Konfigurationsschlüssel, die dasselbe bestimmen, gehören in `VERARBEITUNGSOPTIONEN` ([ADR-015](pm/adr/ADR-015-index-verarbeitungs-fingerabdruck.md)) — sonst wirkten sie nur auf geänderte Dateien.
- Neue Konfigurationsschlüssel immer in `DEFAULTS` und `config.example.toml` eintragen — `check_cfg` prüft Typen gegen `DEFAULTS` und warnt bei Unbekanntem.
- Schwellen, Gewichte und Ziele nie am Katalog wählen, an dem sie gemessen werden: Kalibrierung und Holdout trennen (`validate_catalog.py --split`); Ranking-Änderungen am Owner-Katalog messen, nicht nur am Demo-Korpus.
- Relative Pfade in Index und Graph sind immer POSIX (`/`), auf jedem Betriebssystem: Schreibseite `rel_posix()` in `wikitila_graph.py`, Leseseite normalisiert mit `src_norm()`.
- Jeder Datei-Zugriff mit `encoding="utf-8"`; die CLI stellt stdout und stderr in `main()` auf UTF-8. Subprozesse in Tests mit `encoding="utf-8"`.
- Tests: Temp-Ordner über `neues_verzeichnis(self)` anlegen (räumt erst, nachdem Verbindungen geschlossen sind). Unlesbarkeit und Fehler durch Patchen von `read_source` und `walk` nachstellen, nicht per `chmod`. Was unter Windows nicht nachstellbar ist (Symlinks ohne Recht, `chmod 000`), überspringt mit begründetem `skipUnless` oder `skipIf`.
- Exit-Codes: 0 = ok · 1 = Prüfkriterium verletzt · 2 = Bedien- oder Umgebungsfehler · 130 = Abbruch. Mit `--json` steht auf stdout nur das Objekt; der Vertragstest `TestJsonContract` hält die Schlüsselmengen. Ein Befund nur im Text gilt als nicht signalisiert.
- Optionale Komponenten (`wikitila_graph.py`) werden mit Stubs getestet — kein Graphify, kein Ollama, kein Netz. `run`, `build` und `bench` nie zum Testen im Repo-Ordner starten (sie schreiben `graphify-out/`).
- Löschen und Lesefehler getrennt melden: `removed` nur für sicher fehlende Dateien, Unlesbares unter `unreadable`.
- Die Doku trägt keine festen Testzahlen oder Messstände; sie verweist auf die CI und `pm/STATUS.md`. Dasselbe gilt für Instruktionen, die ein Agent in einen Ziel-Ordner schreibt (`AGENTS.md`/`CLAUDE.md` dort): Bestands- und Messzahlen (Dateien, Knoten, Kanten, Katalogwerte) altern bei jedem Lauf — dort steht der Live-Abruf (`status`, `graphify-out/GRAPH_REPORT.md`), nicht die Zahl.

## 7. Wichtige Dateien

| Datei | Zweck |
|---|---|
| `wikitila.py` | inspect · init · build · search · coverage · status · manifest · check · doctor · eval · lint · verify · triage · preflight · embed |
| `wikitila_extract.py` | Stdlib-Textextraktion für Office (OOXML, ODF, CSV/TSV, RTF), optionales `.html`/`.htm` (Opt-in), optionales `.pdf` (`pypdf`), Sicherheitsgrenzen |
| `wikitila_verify.py` | Stdlib-Belegprüfung (`verify`: Links, Zitate, Zahlen), Menschen-Triage (`triage`) und Aufnahme-Gate (`preflight`) |
| `wikitila_graph.py` | optionale Graphify-Extraktion (Ollama oder OpenAI-kompatibel, `<document>`-Fencing), Graph-Aufbau (`--consolidate`), `migrate-cache` |
| `validate_catalog.py` | Messung auf fünf Ebenen, Ziele je Vault, `--explain`, `--sweep-gate`, `--split` |
| `test_wikitila.py` | Unit-Tests auf synthetischem Korpus (eine Gate-Datei) |
| `test_wikitila_extract.py` | Synthetische Office-/PDF-Tests für `wikitila_extract.py`, von `test_wikitila.py` geladen |
| `test_wikitila_graph.py` | Tests für `wikitila_graph.py` mit Stubs, von `test_wikitila.py` geladen |
| `tools/bench.py` | Perf-Messung auf synthetischen Korpora (100 · 1.000 · 10.000 Dateien, `--mixed` für Office), zur Release-Checkliste |
| `tools/gates.sh` | alle sechs Gates in einem Aufruf, Interpreterwahl wie `install.sh` |
| `install.sh`, `wikitila`, `wikitila.cmd` | Installer (Hülle um `init`) und Wrapper, wählen den Interpreter selbst (`PYTHON` → `python3` → `python` → `py -3`) |
| `pyproject.toml` | Python-Paket, vorbereitet und nicht veröffentlicht (Konsolen-Einstiege) |
| `requirements-optional.txt` | gepinnte optionale Abhängigkeiten des Graphen |
| `examples/demo-corpus/` | Mini-Ordner zum Beispielkatalog (CI) |
| `review/` | Review-Metaprompt und Berichte |
| `pm/` | Status, Backlog, Roadmap, Pläne, ADRs, Memory, Sitzungen |

## 8. Arbeit mit Sub-Agents

Der Owner lässt größere Pakete mit Sub-Agents umsetzen. Dann gilt:

**Wer steuert:** Spuren nach **Dateibesitz** aufteilen — keine Datei in zwei Spuren; die Kernspur (`wikitila.py`, `test_wikitila.py`, `validate_catalog.py`) ist immer nur einfach besetzt. Spuren ohne PM-Dateien arbeiten in eigenen Worktrees. Übernommen wird durch Kopieren ganzer Dateien, nachdem geprüft ist, dass der Hauptbaum sie nicht verändert hat. Jeder Auftrag ist in sich geschlossen: Dateirechte, Schnittstellen mit Typen und Texten, Gates, Format des Abschlussberichts. Jeden Diff selbst lesen und die Gates selbst laufen lassen, bevor etwas übernommen wird. Die Pflichten aus Abschnitt 2 (Plan, CHANGELOG, Backlog, Status, Sitzungsnotiz, Memory) bleiben beim steuernden Agenten.

**Wer als Sub-Agent arbeitet:** nur die im Auftrag genannten Dateien ändern, nichts committen, keine anderen Verzeichnisse anfassen. Der Abschlussbericht nennt: geänderte Dateien, jetzt geltendes Verhalten, neue Tests, Gate-Zeilen, Abweichungen vom Auftrag und was nicht verifiziert ist.

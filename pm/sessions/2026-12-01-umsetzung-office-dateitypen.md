# Sitzung 2026-12-01 — Umsetzung: Office-Standard-Dateitypen (ADR-013) + Auto-Ontology-Härtung (AO-1 bis AO-6)

**Anlass:** Owner-Freigabe („Starte die Implementierung“) für Plan `pm/plans/2026-12-01-office-dateitypen.md` (Revision 2) und ADR-013. Branch `fix/produktionshaertung-0.4.2`, nicht committet/gepusht (Owner gibt Commit/Push frei).

## Was getan wurde

- **AP 1 (`wikitila_extract.py`, `test_wikitila_extract.py`):** Eigenständiges Stdlib-Extraktionsmodul für OOXML (`.docx`, `.xlsx`, `.pptx`), OpenDocument (`.odt`, `.ods`, `.odp`), `.csv`/`.tsv` (Dialekt + CP1252-Fallback), `.rtf` (Unicode/CP1252) sowie optionales `.pdf` über `pypdf`. Sicherheitsgrenzen: ZIP-Bomben-Schutz (20 MB je Member, 50 MB gesamt, Header + Stream-Cap), `<!DOCTYPE`/`<!ENTITY`-Ablehnung, Calc-Wiederholungsgrenzen (`MAX_SHEET_COLS = 200`, `MAX_SHEET_CELLS = 50_000`), Verschlüsselungs- (OLE2/ODF/PDF) und Scan-PDF-Erkennung. AO-1 (`normalize_text`: NFC, Unicode-Bindestriche, Soft-Hyphen, PDF-Silbentrennung) und AO-5 (Tabellen-Kopf-Profilierung, selbsttragende Zeilen `Spalte: Wert`, `cut_at_boundary`). 9 synthetische Tests.
- **AP 2 (`wikitila.py`, `config.example.toml`, `test_wikitila.py`):** `INDEX_FORMAT = "4"`; erweitertes `include_ext` (case-insensitive), `"~$*"` in `extra_ignore`, getrennte Grenzen (`max_file_bytes`, `max_binary_bytes`, `max_extracted_chars`); Rohbyte-Hashing (`source_fingerprint`, entpackt unveränderte Office-/PDF-Dateien weder im `build` noch im `check`); inkrementeller Link-Graph (`link_refs` + `executemany` + `PRAGMA temp_store=MEMORY`, B-011 / AO-6); Trennung `unextractable` vs. `unreadable` (kein Endlos-Drift in `check`, additive JSON-Felder in `build`/`check`/`manifest`, `TestJsonContract` aktualisiert); `doctor`-Codes `OFFICE_PDF_EXTRA_FEHLT`, `OFFICE_UNEXTRAHIERBAR`, `OFFICE_LEGACY_VORHANDEN`; AO-1 in `tokens()`, AO-2 Opt-in `[rank] passage_widen = 0` + `cut_at_boundary` für Snippets. 5 umfassende Integrations-Testmethoden.
- **AP 3 (`wikitila_graph.py`, `test_wikitila_graph.py`, `pyproject.toml`, `requirements-optional.txt`, `.github/workflows/ci.yml`):** Einheitlicher Scope für Office-Dateien über `wikitila_extract.py`; AO-3 `<document>`-Prompt-Injection-Fencing (inkl. `</document>`-Escaping); AO-4 Opt-in `build --consolidate` (deterministische Entitäts-Konsolidierung nach Wortteilmenge & Typ, 0 Embeddings/LLM); `wikitila_extract` in `pyproject.toml` + `[project.optional-dependencies] pdf`, `pypdf==5.4.0` in `requirements-optional.txt`; Windows-CI-Rauchtest (`wikitila.cmd`) um eine synthetische `.docx` ergänzt.
- **AP 4 (`tools/bench.py`, Doku DE+EN, `AGENTS.md`, `SECURITY.md`, `SKILL.md`):** `--mixed`-Option im Benchmark; alle DE/EN-Doku-Paare (`README`, `architecture`, `installation`, `operations`, `agentic-setup`) sowie `SECURITY.md`, `SKILL.md` und `AGENTS.md` synchron nachgezogen.
- **AP 5 (Gates, Benchmark, PM):** Alle 6 Gates bestanden (180/180 Tests, `ruff` 0 Befunde, Demo-Katalog R@10 1,00 / MRR 1,000 / Gate bestanden, `lint --all` 0 Verstöße, `LC_ALL=C` grün); `tools/bench.py` (10.000 `.md`: Erstbuild 1,9 s, **inkr. 0,3 s**, `check` 0,3 s; 1.000 Mischkorpus: Erstbuild 0,3 s, inkr. 0,1 s, `check` 0,1 s); `CHANGELOG.md`, `ADR-013` (angenommen), `BACKLOG.md`, `ROADMAP.md`, `STATUS.md`, Plan-Abschluss aktualisiert.

## Was offen ist

- **Commit, Push & PR (Plan Abschnitt 8, Punkt A):** Auf Auftrag des Owners committen (ohne `Co-Authored-By`); der Owner pusht `fix/produktionshaertung-0.4.2` selbst, öffnet den PR und prüft den ersten `windows-latest`-CI-Lauf (inkl. `wikitila.cmd` + `.docx`).
- **Release-Schnitt `v0.5.0` (Punkt B):** Nach grüner CI auf Linux & Windows (`__version__`, Changelog-Abschnitt, Tag `v0.5.0`, Release-Worktree umstellen).
- **Owner-Messung am eigenen Katalog (Punkt C):** `--split`, `--explain`, `--sweep-gate`, `passage_widen` für B-015 messen.
- **Upgrade Partnerinstallation (Punkt D):** Vor erstem `build` `[corpus] include_hidden = [".wikitila-parts"]` eintragen, `migrate-cache --write`, Neubau, später Übergang auf direkte Office-Extraktion.

## Was die nächste Sitzung wissen muss

- **Arbeitsbaum ist uncommittet** (alle Änderungen für Office + AO-1..AO-6 liegen lokal bereit, alle 6 Gates grün).
- **`INDEX_FORMAT` ist jetzt `"4"`:** Beim ersten `build` nach dem Upgrade baut jeder bestehende Index einmalig vollständig neu auf (erwartet nach ADR-006).
- **Bestehende `wikitila.toml`-Dateien** tragen explizit `include_ext = [".md", ".txt"]` und behalten ihren Scope beim Upgrade, bis die Office-Endungen dort ergänzt werden.

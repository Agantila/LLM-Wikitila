# Sitzung 2026-12-01 — Architekturprüfung und Produktionsplan: Office-Standard-Dateitypen + Release-Vorbereitung

**Anlass:** Owner-Auftrag: Alle Office-Standard-Dateitypen in die Suche/Index-Funktionalität aufnehmen, optimalen Vorschlag erarbeiten und einen vollständigen Plan inkl. der vier offenen Punkte aus den Vor-Sitzungen (Push/Windows-CI, Release-Schnitt `v0.5.0`, Owner-Katalogmessung, Partnerinstallation `.wikitila-parts`) erstellen. Kein Code geändert; Plan und ADR-Entwurf liegen zur Freigabe vor.

## Was getan wurde

- **Codebasis geprüft** (Basis grün: 165/165 Tests): alle Stellen identifiziert, die `.md`/`.txt` annehmen (`MAX_FILE_BYTES`, `include_ext`, Groß-/Kleinschreibung in `walk`/`manifest`/`doctor`, `read_source`, Text-Hashing statt Rohbytes, Link-Graph-Regex, fehlende Unterscheidung `unreadable` vs. `unextractable`, `wikitila_graph.py`-Scope, `JSON_KEYS`-Vertrag).
- **Optimalen Architekturvorschlag entworfen (`pm/adr/ADR-013-office-dateitypen-im-scope.md`, Status: vorgeschlagen):**
  - Eigenständiges Stdlib-Modul `wikitila_extract.py` (wahrt ADR-001 Punkt 7 „Laufzeit nur Standardbibliothek“): `.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf` vollständig ohne Drittpakete; `.pdf` über optionales reines Python-Paket `pypdf` (BSD-3-Clause, MIT-kompatibel); Legacy-Binärformate (`.doc`/`.xls`/`.ppt`) transparent im Manifest und `doctor` ausgewiesen.
  - Strukturerhaltende Extraktion (`#`/`##`/`###`, selbsttragende Tabellenzeilen mit Spaltenköpfen, `Folie N: Titel` + Sprechernotizen, `Seite N`), Dokument-Metadaten (`core.xml`/`meta.xml`/PDF-Info), Sicherheits- und Robustheitsgrenzen (ZIP-Bombe, `<!DOCTYPE`/`<!ENTITY`, `number-columns-repeated`-Cap, Verschlüsselungs- und Scan-PDF-Erkennung, `"~$*"`-Ignorierregel, `max_binary_bytes` 25 MB / `max_extracted_chars` 600 KB).
  - Rohbyte-Hashing + `INDEX_FORMAT = "4"` (ADR-006), saubere Trennung `unreadable` (ADR-012, Drift) vs. `unextractable` (deterministisch mit Hash gespeichert, kein Endlos-Drift in `check`), einheitlicher Scope in `wikitila_graph.py` (ADR-011), `lint` bleibt `.md`-only.
- **Produktionsplan erstellt und als Revision 2 anhand von `NVIDIA/auto-ontology` geschärft (`pm/plans/2026-12-01-office-dateitypen.md`):**
  - Echter Quellcode von `NVIDIA/auto-ontology` geprüft (`retrieval/conversation/search.py`, `semantic_search.py`, `conversations/semantic/windows.py`, `consolidate.py`, `verify.py`, `kb_coverage.py`, `catalog/diff.py`, `pii_detection/rules.py`, `react/information.py`, `docs/architecture.md`, `docs/conversation-retrieval-plan.md`).
  - **Sechs 100 % Stdlib-kompatible Verbesserungen (AO-1 bis AO-6)** in Revision 2 aufgenommen: Unicode-Bindestrich-/NFC-Normalisierung + PDF-Silbentrennung (AO-1), Dokumentreihenfolge + Opt-in `passage_widen` für B-015 (AO-2), `<document>`-Prompt-Injection-Fencing im Graphen (AO-3), deterministische Entitäts-Konsolidierung `--consolidate` nach Wortteilmenge & Typ (AO-4), Tabellen-Kopf-Profilierung + Zeilengrenzen-Kappung `_cut` (AO-5), inkrementeller Link-Graph B-011 + SQLite-Batching ohne Windows-WAL-Falle (AO-6).
  - **Vier bewusste Nicht-Übernahmen dokumentiert** (Postgres/pgvector-Dienste, LLM-Aufrufe im Suchpfad, Embedding-Konsolidierung, LLM-PII-Tagging — Schutz von ADR-001). Folge-Ideen (`windows.py`-Fensterung für lange Dokumente + `verify.py`-Kanten-Audit) als B-061 im Backlog; `pii_detection/rules.py` bei B-039 vermerkt.
  - Sieben Owner-Entscheidungen (O1–O7) mit Empfehlung, fünf Arbeitspakete (AP 1–5) mit Sub-Agent-Spuren nach Dateibesitz, erweiterte Testmatrix, Risiken/Rückweg.
  - Abschnitt 8 integriert alle vier offenen Punkte der Vor-Sitzungen als fertige, ausführbare Checklisten: (A) Push/PR & Windows-CI inkl. `wikitila.cmd`, (B) Release-Schnitt `v0.5.0` nach `CONTRIBUTING.md`, (C) Owner-Katalogmessung (`--split`, `--explain`, `--sweep-gate`), (D) Upgrade-Anleitung für die Partnerinstallation (`include_hidden = [".wikitila-parts"]`, `migrate-cache`, späterer Übergang auf direkte Office-Extraktion).
- **PM nachgezogen:** `pm/adr/INDEX.md` (ADR-013), `pm/BACKLOG.md` (B-054 bis B-061, B-039 ergänzt), `pm/STATUS.md`.

## Was offen ist

- **Owner-Entscheidungen O1 bis O7** aus `pm/plans/2026-12-01-office-dateitypen.md` (Abschnitt 3) und Annahme von ADR-013.
- Nach Freigabe: Umsetzung von AP 1 bis AP 5 (in Spuren nach Dateibesitz) mit allen sechs Gates, danach Push/PR durch den Owner und Windows-CI-Verifikation.
- Alle vier Release-/Betriebspunkte aus Abschnitt 8 (Push & Windows-CI, Release-Schnitt `v0.5.0`, Owner-Katalogmessung, Partnerinstallation `.wikitila-parts`).

## Was die nächste Sitzung wissen muss

- **Noch kein Code geändert.** Alle 165 Tests sind unverändert grün; `CHANGELOG.md` wurde bewusst noch nicht verändert.
- **Reihenfolge nach Freigabe:** Erst AP 1 (`wikitila_extract.py` + `test_wikitila_extract.py`) mit festem Grund-Vokabular (`zu_gross`, `unlesbar`, `fehlendes_paket`, `verschluesselt`, `beschaedigt`, `leer_extrahierbar`), danach AP 2 (`wikitila.py`, `INDEX_FORMAT = "4"`, `TestJsonContract`) und AP 3 (`wikitila_graph.py`, `pyproject.toml`, `requirements-optional.txt`), schließlich AP 4 (Doku DE+EN, `tools/bench.py`) und AP 5 (Gates, PM, `CHANGELOG.md`).
- **Bestehende `wikitila.toml`-Dateien** in produktiven Vaults tragen explizit `include_ext = [".md", ".txt"]` und behalten ihren Scope beim Upgrade, bis der Betreiber ihn erweitert.
- **Keine echten Binärdateien ins Repo committen:** Alle Office-Fixtures für Tests werden synthetisch per `zipfile` in `test_wikitila_extract.py` erzeugt.

# Status

**Stand:** 2026-12-01 · **Version:** 0.4.1 (Tag `v0.4.1`); 0.4.2 und 0.5.0 im Branch `fix/produktionshaertung-0.4.2` umgesetzt, nicht gepusht · **Repo:** <https://github.com/Agantila/LLM-Wikitila>

**Einsatz:** Erster Produktiveinsatz im Referenz-Vault des Owners über einen Release-Worktree (siehe [Einsatz](#einsatz)); zweite Installation bei einem Partner (Windows, Ein-Index-Betrieb)

## Gates

| Gate | Wert |
|---|---|
| Unit-Tests | ✅ 180/180 (2026-12-01, lokal Python 3.14.10), inkl. Office-/PDF-Extraktor und Graph-Stubs, auch im Lauf ohne UTF-8-Vorgabe (`LC_ALL=C`, `PYTHONIOENCODING` entfernt) |
| Statische Prüfung | ✅ ruff, Pyflakes-Regeln, kein Befund (2026-12-01) |
| GitHub-CI | ⚠️ Matrix seit 2026-12-01 mit `ubuntu-latest` und `windows-latest` (Python 3.11 bis 3.14), `wikitila.cmd` inkl. `.docx`-Rauchtest und eigenem Job für die statische Prüfung; erster Lauf nach dem Push. Zuletzt grün: PR #4 auf Python 3.11 bis 3.14 (Linux) |
| Demo-Katalog (`examples/demo-corpus`) | ✅ R@10 1,00 · MRR 1,000 · Antwortstatus 5/7 (unverändert) · `--gate` bestanden · `lint --all` 0 Verstöße |
| Referenz-Vault (Messung 2026-11-27, v0.4.1, 1.549 Dateien) | R@10 1,00 ✅ · MRR 0,764 ⚠️ (Ziel 0,80) · Passagen Top-1 48 % · Abstention-Signal 8/8 · Antwortstatus 27/44 |
| Referenz-Vault (2026-11-27, v0.4.0, Chunk-Summe) | R@10 0,94 · MRR 0,682 · Passagen Top-1 42 % |
| Referenz-Vault (Owner-Messung 2026-11-15, v0.2.0, 1.459 Dateien) | R@10 1,00 · MRR 0,776 · Abstention-Signal 8/8 |
| Build 10.000 Dateien (synthetisch, `tools/bench.py`) | ✅ Erstbuild 1,9 s · inkrementell **0,3 s** (zuvor 1,9 s, B-011/AO-6) · `check` 0,3 s · Suche p50 3 ms · p95 4 ms (2026-12-01) |
| Build 1.000 Dateien Mischkorpus (60 % `.md`, 40 % Office, `tools/bench.py --mixed`) | ✅ Erstbuild 0,3 s · inkrementell 0,1 s · `check` 0,1 s · Suche p50 1 ms · p95 2 ms (2026-12-01) |

## Zuletzt erledigt

- **Office-Standard-Dateitypen + Qualitäts-/Performance-Härtung umgesetzt (2026-12-01, ADR-013 angenommen, B-054 bis B-060, B-011):** neues Stdlib-Modul `wikitila_extract.py` (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf` rein Standardbibliothek; `.pdf` optional über `pypdf`), ZIP-Bomben-/XML-/Tabellen-/Verschlüsselungs-/Scan-PDF-Schutz, case-insensitive `include_ext`, `"~$*"` in `extra_ignore`, getrennte Grenzen (`max_file_bytes`/`max_binary_bytes`/`max_extracted_chars`), `INDEX_FORMAT = "4"`, Rohbyte-Hashing + inkrementeller Link-Graph (`link_refs`, 10.000 Dateien inkr. 1,9 s → 0,3 s), Trennung `unextractable` vs. `unreadable` (kein Endlos-Drift in `check`), `doctor`-Codes (`OFFICE_PDF_EXTRA_FEHLT`, `OFFICE_UNEXTRAHIERBAR`, `OFFICE_LEGACY_VORHANDEN`), `NVIDIA/auto-ontology`-Härtungen (AO-1 Unicode-Bindestriche/NFC/Silbentrennung, AO-2 Opt-in `passage_widen`, AO-3 `<document>`-Prompt-Injection-Fencing, AO-4 Opt-in `wikitila_graph.py build --consolidate`, AO-5 Tabellen-Kopf-Profilierung + Zeilengrenzen-Kappung, AO-6 inkrementeller Link-Graph + Batching). Doku DE+EN, `pyproject.toml`, `requirements-optional.txt`, Windows-CI-Rauchtest mit `.docx`, `tools/bench.py --mixed`. 180/180 Tests grün, alle 6 Gates bestanden.

- **Release 0.5.0 im selben Branch umgesetzt (2026-12-01)** nach den acht Entscheidungen des Owners: `check` endet bei Drift mit Exit 1 und liefert JSON (ADR-007); versteckte Einträge sind standardmäßig außerhalb des Index, `include_hidden` nimmt Namen zurück (ADR-011); Antwort-Tor-Regel als Opt-in mit Sweep über drei Regelvarianten und Split in Kalibrierung und Holdout (ADR-008); Graph-Backend OpenAI-kompatibel nur mit `--allow-cloud` (ADR-009); dazu `init` (Installationslogik in Python, `install.sh` als Hülle, `wikitila.cmd`), `doctor` mit stabilen Codes und `--fix`, Indexdatei mit Modus 0600, Ziele je Vault und `--explain` in `validate_catalog.py`, `pyproject.toml` vorbereitet, Release-Checkliste. Prompts, Eintrittsblock, Doku und Review-Metaprompt (Phase F) in beiden Sprachen. 165 Tests grün.
- **Release 0.4.2 im Branch umgesetzt (2026-12-01)**, Plan [2026-11-30-partnerreview](plans/2026-11-30-partnerreview.md), Abschnitt 9: mit fünf Sub-Agents nach Dateibesitz. Erster Graph-Lauf repariert (Regression aus 0.4.0), POSIX-Pfade und `rationale`-Knoten mit `migrate-cache`, Graph-Diagnose in `status`, unlesbare Dateien bleiben im Index (ADR-012), leere Frage und gesperrter Index als Bedienfehler, JSON für `build`/`status`/`manifest` mit Vertragstest, Auflösungsfelder der Suche, statische Prüfung und Windows-Matrix in der CI, Interpreter-Auswahl im Installer, UTF-8-Ausgabe in allen drei Skripten, Dauertests und `tools/bench.py`. Doku DE+EN, `AGENTS.md` mit Gates und Konventionen. 129 Unit-Tests grün (82 davor), Demo-Katalog unverändert.
- Review 2026-11-30 aus einer Partnerinstallation verarbeitet und zum Produktionsplan erweitert (Revision 2): Bericht neutralisiert in `review/`, 18 Befunde plus acht eigene am Stand 0.4.1 verifiziert, Lösungsdesign je Bereich, Rollout und Rückweg. ADR-007 bis ADR-012 angelegt; 010 und 012 sind mit der Umsetzung angenommen.
- B-010 (Plan 2026-11-27-b010-ranking, Release 0.4.1): Dateiscore wieder aus dem besten Chunk — die Chunk-Summe aus 0.3.0 war am Vault gemessen die Ursache der Regression (MRR 0,682 → 0,764, R@10 0,94 → 1,00). Neuer Schlüssel `rank.chunks_per_file`.
- Produktionsreife (Plan 2026-11-27-produktionsreife, B-023 bis B-026, ADR-006): Indexformat-Version mit Vollneubau nach Upgrade, Konfigurationsprüfung, alle Fehlerpfade ohne Traceback, `validate_catalog.py --gate` mit Antwortstatus-Ebene, Frontmatter-Randfälle, Demo-Korpus lint-konform, Installer/Wrapper mit `PYTHON`, CI 3.11–3.14 mit lint und Gate.
- Schreibseite umgesetzt (Plan 2026-11-27, B-019/B-020): neuer Befehl `lint` (Einzeldatei, `--all`, `--json`, `[lint]`-Konfiguration, zweistufig Verstoß/Hinweis, gleiche `parse_doc`-Sicht wie der Index), Schreib-Vertrag-Schritt in Setup- und Upgrade-Prompt (DE+EN), Doku der indexierten Frontmatter-Felder (architecture/README/operations, DE+EN).
- Review Schreibseite (2026-11-27): Setup-/Upgrade-Prompt haben keinen Schreib-Vertrag — Schema-Drift im Referenz-Vault als Beleg, Backlog B-019 bis B-022 angelegt, siehe [review/report-2026-11-27-schreibseite.md](../review/report-2026-11-27-schreibseite.md).
- Suchsicht und Qualität umgesetzt (Plan 2026-11-25): `term_coverage`/`uncovered`/`trace` in der Suche, neuer `coverage`-Befehl, Register-Metadaten, Authority-Wert-Chunks, Frontmatter-Status indexiert, kurze Abschnitte indexiert (B-018), ADR-005 (Coverage-Note bleibt Signal).
- Repository veröffentlicht: `Agantila/LLM-Wikitila` ist öffentlich, `main` und Tag `v0.2.0` sind gepusht.
- Review 2026-11-15 umgesetzt (F1 bis F13), siehe [plans/2026-11-15-review-fixes.md](plans/2026-11-15-review-fixes.md).
- PM-Struktur, Memory, CI und Repo-Vorlagen angelegt.
- Produktiveinsatz umgestellt: alte Werkzeug-Kopie archiviert, der Referenz-Vault läuft aus einem Release-Worktree (B-002 erledigt).

## Offen / nächster Schritt

1. 🟡 **Push, Pull Request & Windows-CI (Plan Abschnitt 8, Punkt A):** Alle Änderungen für 0.4.2, 0.5.0 und Office-Standard-Dateitypen (ADR-013) sind lokal umgesetzt und alle 6 Gates sind grün (180/180 Tests). Offen: Commit auf Auftrag des Owners, Push durch den Owner, PR öffnen und ersten Lauf der CI auf `windows-latest` (inkl. `wikitila.cmd` + `.docx`-Rauchtest) prüfen.
2. ⏳ **Release-Schnitt `v0.5.0` (Plan Abschnitt 8, Punkt B):** Sobald die CI auf Linux und Windows grün ist: `__version__ = "0.5.0"`, `CHANGELOG.md`-Abschnitt, Tag `v0.5.0`, Release-Worktree umstellen. Version und Tag stehen noch auf 0.4.1; 0.5.0 enthält 0.4.2 + Office-Extraktion (`INDEX_FORMAT` 3 → 4).
3. ⏳ **Owner-Messung am eigenen Katalog (Plan Abschnitt 8, Punkt C; B-041, B-050, B-015):** Katalog per `--split` teilen, mit `--explain` die verfehlten/Rang-2–9-Fälle (inkl. der zwölf aus B-010) einordnen, `--sweep-gate` am Kalibrierungsteil, `passage_widen` für B-015 messen. Erst danach: Antwort-Tor-Vorgabe, Alias-Korrektur (N7).
4. ⏳ **Upgrade Partnerinstallation (Plan Abschnitt 8, Punkt D; Windows, `.wikitila-parts`):** Vor dem ersten `build` `[corpus] include_hidden = [".wikitila-parts"]` eintragen, sonst fallen die 186 Auszüge aus dem Index; `migrate-cache --write`, Graph- und Index-Neubau (`INDEX_FORMAT` 3 → 4), später Übergang auf direkte Office-Extraktion.
5. ⏳ **E11:** Die Patches der Partnerinstallation (Commits `2a29e62`, `599f3eb`) anfordern und mit der eigenen Umsetzung von B-034 und B-035 vergleichen.
6. ⏳ **E7:** `wikitila-prep` ins Repo (AP 19) — mit ADR-013 nur noch als optionale Sonderbrücke für Scan-PDFs (OCR) und Legacy-Formate (`.doc`/`.xls`/`.ppt`).
7. 🟡 **B-010:** Regression aus 0.3.0 mit 0.4.1 behoben: R@10 1,00, MRR 0,764. Bis zum Ziel 0,80 fehlen Verbesserungen für 12 Fälle auf Rang 2–9 (Plan 2026-11-27-b010-ranking); Ursachenanalyse über `validate_catalog.py --explain` (B-041).
8. 🟡 **B-015/B-016:** Passagen-Präsenz 48 % (Top-1, volle Passagen), Coverage-Note < 1,0 auf 7/8 Negativfällen, Antwortstatus 27/44 — Opt-in `passage_widen` ist messbereit; Abweichungen im Owner-Katalog prüfen.
9. ⏳ **B-013 / B-061:** Release-Signierung (signierte Tags) prüfen; nach 0.5.0 ggf. Graph-Fensterung (`windows.py`) und Offline-Kanten-Verifikation (`verify.py`).

## Einsatz

| Instanz | Werkzeug | Konfiguration | Stand |
|---|---|---|---|
| Referenz-Vault des Owners | Release-Worktree (`v0.4.1`), Aufruf über Wrapper-Skript (`/usr/bin/python3`), nächtlicher systemd-Build | `wikitila.toml` inkl. `[lint]` (ersetzt den vault-eigenen OKF-Linter), Register und privater Katalog im Vault | ✅ 2026-11-27 auf `v0.4.1`, Katalog R@10 1,00 · MRR 0,764, `lint --all` im Tagesreport |
| Partnerinstallation (Windows 11, Python 3.14.7) | Klon 0.4.1 mit fünf lokal behobenen, nicht gepushten Fixes; vault-eigener Launcher, Refresh-Skript und PDF-Auszüge | Ein-Index-Betrieb: `raw/` als Archiv ohne Index; Graph über ein OpenAI-kompatibles Backend | ⚠️ Stand 2026-11-30 laut Review: R@10 0,97/0,89 · MRR 0,65/0,62, 10/10 Negativ-Fälle `belegt`; siehe [review/report-2026-11-30-partnervault.md](../review/report-2026-11-30-partnervault.md) |

Release-Wechsel: `git -C <release-worktree> checkout vX.Y.Z`, dann im Vault `build`, `check`, `doctor` und die Katalogmessung (`validate_catalog.py --root <vault> --catalog <katalog>`). Nach einem Wechsel auf 0.5.0 zusätzlich: `status` auf Graph-Hinweise lesen und beim ersten `build` die Zahl „entfernt“ prüfen (versteckte Ordner sind seit 0.5.0 nicht mehr im Index).

## Risiken

- ⚠️ Die Windows-Seite von 0.4.2 und 0.5.0 ist aus der Simulation auf Linux abgeleitet (`LC_ALL=C` ohne UTF-8-Vorgabe) und noch auf keinem Windows gelaufen; der erste CI-Lauf auf `windows-latest` steht nach dem Push aus. `wikitila.cmd` ist ebenfalls ungetestet.
- ⚠️ 0.5.0 enthält zwei Vertragsänderungen: `check` endet bei Drift mit Exit 1, und versteckte Ordner fallen aus dem Index. Beides steht im Changelog; die Partnerinstallation muss `.wikitila-parts` in `include_hidden` eintragen oder den Ordner sichtbar anlegen.
- ⚠️ Der Release-Worktree verweist mit absolutem Pfad auf dieses Repo. Wer das Repo verschiebt, muss `git worktree repair` ausführen.

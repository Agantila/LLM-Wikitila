# Status

**Stand:** 2026-12-01 · **Version:** 0.4.1 (Tag `v0.4.1`); 0.4.2 im Branch `fix/produktionshaertung-0.4.2` umgesetzt · **Repo:** <https://github.com/Agantila/LLM-Wikitila>

**Einsatz:** Erster Produktiveinsatz im Referenz-Vault des Owners über einen Release-Worktree (siehe [Einsatz](#einsatz)); zweite Installation bei einem Partner (Windows, Ein-Index-Betrieb)

## Gates

| Gate | Wert |
|---|---|
| Unit-Tests | ✅ 129/129 (2026-12-01, lokal Python 3.14.10), auch im Lauf ohne UTF-8-Vorgabe (`LC_ALL=C`, `PYTHONIOENCODING` entfernt) |
| Statische Prüfung | ✅ ruff, Pyflakes-Regeln, kein Befund (2026-12-01; am 0.4.1-Stand sechs Funde) |
| GitHub-CI | ⚠️ Matrix seit 2026-12-01 mit `ubuntu-latest` und `windows-latest` (Python 3.11 bis 3.14) und eigenem Job für die statische Prüfung; erster Lauf nach dem Push. Zuletzt grün: PR #4 auf Python 3.11 bis 3.14 (Linux) |
| Demo-Katalog (`examples/demo-corpus`) | ✅ R@10 1,00 · MRR 1,000 · Antwortstatus 5/7 (unverändert) · `--gate` bestanden · `lint --all` 0 Verstöße |
| Referenz-Vault (Messung 2026-11-27, v0.4.1, 1.549 Dateien) | R@10 1,00 ✅ · MRR 0,764 ⚠️ (Ziel 0,80) · Passagen Top-1 48 % · Abstention-Signal 8/8 · Antwortstatus 27/44 |
| Referenz-Vault (2026-11-27, v0.4.0, Chunk-Summe) | R@10 0,94 · MRR 0,682 · Passagen Top-1 42 % |
| Referenz-Vault (Owner-Messung 2026-11-15, v0.2.0, 1.459 Dateien) | R@10 1,00 · MRR 0,776 · Abstention-Signal 8/8 |
| Build 10.000 Dateien (synthetisch, `tools/bench.py`) | ✅ 1,8 s (2026-12-01; 3,2 s am 2026-11-15, 65,5 s vor ADR-002) · Suche p50 3 ms |

## Zuletzt erledigt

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

1. 🟡 **Release 0.4.2:** Branch `fix/produktionshaertung-0.4.2` pushen und Pull Request öffnen; CI auf Linux und Windows. Bei Grün: Version auf 0.4.2, Abschnitt im Changelog, Tag, Release-Worktree umstellen, Nachmessung im Referenz-Vault (Rollout, Stufe 3 im Plan).
2. ⏳ **E11:** Die Patches der Partnerinstallation (Commits `2a29e62`, `599f3eb`) anfordern und mit der eigenen Umsetzung von B-034 und B-035 vergleichen.
3. ⏳ **Entscheidungen für 0.5.0:** E1 (`check` endet bei Drift mit Exit 1), E5 (Antwort-Tor als Opt-in), E6 (Graph-Backend mit Sperre), E9 (versteckte Einträge aus dem Scope), E13 (`pyproject.toml`), E7 (`wikitila-prep`). E10 und E12 sind umgesetzt.
4. ⏳ **0.5.0 — Signale und Scope:** B-031 (`check` per Exit-Code), B-037 (Antwort-Tor), B-036 (Graph-Backend), B-042 (Scope), B-041 (Ziele je Vault), B-052 (`init`), B-047 (`doctor`, mit der Konsistenzprüfung von `chunks` und `t`), B-049, B-044 (Prompts, Metaprompt), B-053.
5. 🟡 **B-010:** Regression aus 0.3.0 mit 0.4.1 behoben: R@10 1,00, MRR 0,764. Bis zum Ziel 0,80 fehlen Verbesserungen für 12 Fälle auf Rang 2–9 (Plan 2026-11-27-b010-ranking); Ursachenanalyse über `validate_catalog.py --explain` (B-041).
6. 🟡 **B-015/B-016:** Passagen-Präsenz 48 % (Top-1, volle Passagen), Coverage-Note < 1,0 auf 7/8 Negativfällen, Antwortstatus 27/44 — die Abweichungen der Antwortstatus-Ebene im Owner-Katalog prüfen (Katalogfehler wie im Beispielkatalog möglich, siehe Memory).
7. ⏳ **B-011:** Link-Graph inkrementell bauen (inkrementeller Build bei 10.000 Dateien: 1,9 s, dominiert vom kompletten Link-Neuaufbau).
8. ⏳ **B-013:** Release-Signierung (signierte Tags) prüfen. Actions sind bereits auf Commit-SHA gepinnt und werden per Dependabot aktualisiert.

## Einsatz

| Instanz | Werkzeug | Konfiguration | Stand |
|---|---|---|---|
| Referenz-Vault des Owners | Release-Worktree (`v0.4.1`), Aufruf über Wrapper-Skript (`/usr/bin/python3`), nächtlicher systemd-Build | `wikitila.toml` inkl. `[lint]` (ersetzt den vault-eigenen OKF-Linter), Register und privater Katalog im Vault | ✅ 2026-11-27 auf `v0.4.1`, Katalog R@10 1,00 · MRR 0,764, `lint --all` im Tagesreport |
| Partnerinstallation (Windows 11, Python 3.14.7) | Klon 0.4.1 mit fünf lokal behobenen, nicht gepushten Fixes; vault-eigener Launcher, Refresh-Skript und PDF-Auszüge | Ein-Index-Betrieb: `raw/` als Archiv ohne Index; Graph über ein OpenAI-kompatibles Backend | ⚠️ Stand 2026-11-30 laut Review: R@10 0,97/0,89 · MRR 0,65/0,62, 10/10 Negativ-Fälle `belegt`; siehe [review/report-2026-11-30-partnervault.md](../review/report-2026-11-30-partnervault.md) |

Release-Wechsel: `git -C <release-worktree> checkout vX.Y.Z`, dann im Vault `build`, `check` und die Katalogmessung (`validate_catalog.py --root <vault> --catalog <katalog>`). Nach einem Wechsel auf 0.4.2 zusätzlich: `status` auf Graph-Hinweise lesen und beim ersten `build` die Zahl „entfernt“ prüfen.

## Risiken

- ⚠️ Die Windows-Seite von 0.4.2 ist aus der Simulation auf Linux abgeleitet (`LC_ALL=C` ohne UTF-8-Vorgabe) und noch auf keinem Windows gelaufen; der erste CI-Lauf auf `windows-latest` steht nach dem Push aus.
- ⚠️ Der Release-Worktree verweist mit absolutem Pfad auf dieses Repo. Wer das Repo verschiebt, muss `git worktree repair` ausführen.

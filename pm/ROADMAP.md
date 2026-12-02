# Roadmap

| Version | Ziel | Backlog | Status |
|---|---|---|---|
| 0.1.0 | Erstveröffentlichung (lokal) | — | ✅ 2026-11-14 |
| 0.2.0 | Review-Härtung, Skalierung, PM/CI, Veröffentlichung auf GitHub | B-100 bis B-111, B-001 | ✅ 2026-11-16 |
| 0.3.0 | Suchsicht & Qualität: Coverage-Note, Trace, Passagen-Präsenz, MRR-Ranking | B-010, B-015, B-016, B-017, B-018, ADR-005 | ✅ 2026-11-25 (Owner-Messung B-010/B-015/B-016 mit 0.4.0, B-027) |
| 0.4.0 | Schreibseite (`lint`, Schreib-Vertrag) und Produktionsreife (Indexformat, Fehlerpfade, Katalog-Gate) | B-019, B-020, B-023 bis B-026, ADR-006 | ✅ 2026-11-27 |
| 0.4.1 | Ranking-Regression behoben (bester Chunk statt Summe) | B-010 (Teil) | ✅ 2026-11-27 |
| 0.4.2 | Graph, Windows, robuster Build: Erstlauf, POSIX-Pfade, `rationale`, Diagnose, Unlesbares bleibt im Index, statische Prüfung, CI auf Windows, Zeilenenden, Installer | B-028, B-029, B-030, B-032, B-033, B-034, B-035, B-038, B-039, B-040, B-045, B-046, B-048, B-051 | ✅ 2026-12-01 (enthalten in Release `v0.5.0`) |
| 0.5.0 | Signale, Scope & Office-Standardformate: `check` per Exit-Code, Antwort-Tor als Opt-in, Graph-Backend, einheitlicher Scope inkl. Office/PDF (ADR-013), inkrementeller Link-Graph (B-011), Ziele je Vault, `init`, `doctor`, Prompts | B-031, B-036, B-037, B-041, B-042, B-044, B-047, B-049, B-052 bis B-060, B-011; ADR-007 bis ADR-013 | ✅ 2026-12-01 (PR #5, Tag `v0.5.0`, CI Linux + Windows 9/9 grün) |
| 0.6.0 | Confirmed-Boost für bestätigte Register-Einträge (`[rank] confirmed_boost`): Ein Themen-Treffer im Register hebt die kanonische Datei auf RRF-Spitzenniveau (Commit `5b181f4`, 33 Zeilen). Die hier ursprünglich genannten Ziele (MRR ≥ 0,80 bestätigt, Alias-Korrektur, Graph-Fensterung, `wikitila-prep`) sind **nicht** enthalten; sie liegen im Plan für 0.7.0 | B-010 (Teil) | ⚠️ 2026-12-01 nur lokal: leichtgewichtiger Tag `v0.6.0`, nicht gepusht, kein GitHub-Release, CI nicht gelaufen; veröffentlicht ist `v0.5.0` (B-069) |
| 0.7.0 | Fix-Release für die offenen Punkte aus Backlog und Projektgedächtnis: Register-Alias mit Wort-Treffer (ADR-014), Index-Optionen wirken + `INDEX_FORMAT` 5 (ADR-015), Kodierungs-Gate in der CI und `tools/gates.sh`, Wächtertests, Graph (`stats`, Roh-Sicherung, `verify`, `--window`), `mask_contacts` (ADR-016), `frontmatter_fields` (ADR-017 als Messinstrument, Vorgabe nach Messung), Doku ohne feste Messwerte | B-022, B-039, B-050, B-062 bis B-068, B-070 erledigt; B-010, B-015, B-016, B-021, B-061, B-069, B-013 offen (Veröffentlichung, `--window`-Prüflauf); ADR-014 bis ADR-016 angenommen, ADR-017 vorgeschlagen | 🟡 2026-12-02 im Branch `fix/offene-punkte-0.7.0` umgesetzt, am Referenz-Vault gemessen und lokal committet (208/208 Tests, sechs Gates grün; noch nicht veröffentlicht); Plan [2026-12-01-offene-punkte-0.7.0](plans/2026-12-01-offene-punkte-0.7.0.md), Abschnitt 9 |

Nicht auf der Roadmap (verbindliche Entscheidungen, ADR-001): Vector-Store-Dienst, Modell im Laufzeitpfad.

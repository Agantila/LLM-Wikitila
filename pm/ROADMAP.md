# Roadmap

| Version | Ziel | Backlog | Status |
|---|---|---|---|
| 0.1.0 | Erstveröffentlichung (lokal) | — | ✅ 2026-11-14 |
| 0.2.0 | Review-Härtung, Skalierung, PM/CI, Veröffentlichung auf GitHub | B-100 bis B-111, B-001 | ✅ 2026-11-16 |
| 0.3.0 | Suchsicht & Qualität: Coverage-Note, Trace, Passagen-Präsenz, MRR-Ranking | B-010, B-015, B-016, B-017, B-018, ADR-005 | ✅ 2026-11-25 (Owner-Messung B-010/B-015/B-016 mit 0.4.0, B-027) |
| 0.4.0 | Schreibseite (`lint`, Schreib-Vertrag) und Produktionsreife (Indexformat, Fehlerpfade, Katalog-Gate) | B-019, B-020, B-023 bis B-026, ADR-006 | ✅ 2026-11-27 |
| 0.4.1 | Ranking-Regression behoben (bester Chunk statt Summe) | B-010 (Teil) | ✅ 2026-11-27 |
| 0.4.2 | Graph, Windows, robuster Build: Erstlauf, POSIX-Pfade, `rationale`, Diagnose, Unlesbares bleibt im Index, statische Prüfung, CI auf Windows, Zeilenenden, Installer | B-028, B-029, B-030, B-032, B-033, B-034, B-035, B-038, B-039, B-040, B-045, B-046, B-048, B-051 | 🟡 2026-12-01 im Branch `fix/produktionshaertung-0.4.2` umgesetzt; Release-Schnitt nach grüner CI auf Windows |
| 0.5.0 | Signale, Scope & Office-Standardformate: `check` per Exit-Code, Antwort-Tor als Opt-in, Graph-Backend, einheitlicher Scope inkl. Office/PDF (ADR-013), inkrementeller Link-Graph (B-011), Ziele je Vault, `init`, `doctor`, Prompts | B-031, B-036, B-037, B-041, B-042, B-044, B-047, B-049, B-052 bis B-060, B-011; ADR-007 bis ADR-013 | 🟡 2026-12-01 im Branch `fix/produktionshaertung-0.4.2` umgesetzt; Release-Schnitt nach Push durch den Owner und grüner CI |
| 0.6.0 | Qualität und Sonderbrücken: MRR ≥ 0,80 bestätigt, Alias-Korrektur nach Messung, Graph-Fensterung/Verifikation (B-061), `wikitila-prep` (OCR/Legacy) nach Entscheidung | B-010, B-012, B-027, B-043, B-050, B-061 | ⏳ |

Nicht auf der Roadmap (verbindliche Entscheidungen, ADR-001): Vector-Store-Dienst, Modell im Laufzeitpfad.

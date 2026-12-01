# Beitragen

Danke für dein Interesse. Kurzfassung (Details für Menschen und KI-Agenten in [AGENTS.md](AGENTS.md)):

1. Issue oder Backlog-Eintrag (`pm/BACKLOG.md`) als Ausgangspunkt. Bei größeren Änderungen zuerst einen Plan in `pm/plans/` schreiben.
2. Branch `typ/thema` anlegen, Änderung mit Test (`test_wikitila.py`, synthetischer Korpus, kein Netz; Graph-Tests mit Stubs in `test_wikitila_graph.py`).
3. Gates ausführen (alle sechs stehen in [AGENTS.md](AGENTS.md), Abschnitt 4; die Kurzfassung):
   ```bash
   python3 -m unittest test_wikitila
   ruff check --isolated --select F .
   python3 wikitila.py --root examples/demo-corpus build
   python3 validate_catalog.py --root examples/demo-corpus --catalog golden_catalog.example.jsonl --gate
   python3 wikitila.py --root examples/demo-corpus lint --all
   ```
4. Doku auf Deutsch **und** Englisch nachziehen, `CHANGELOG.md` unter `[Unreleased]` ergänzen.
5. Pull Request nach Vorlage.

Die verbindlichen Designentscheidungen ([ADR-001](pm/adr/ADR-001-verbindliche-designentscheidungen.md)): kein Vector-Store-Dienst, kein Modell im Laufzeitpfad, Laufzeit nur mit der Standardbibliothek. Wer daran etwas ändern will, legt ein neues ADR mit Messung vor.

## Release-Checkliste

Vor einem Schnitt (Version `X.Y.Z`):

1. Alle Gates grün (oben), dazu die CI auf `ubuntu-latest` und `windows-latest` für genau diesen Stand.
2. `python3 tools/bench.py` — Erstbuild, inkrementeller Build, `check`, Suche p50/p95 für 100 · 1.000 · 10.000 Dateien. Die Werte mit Datum im Release-Commit notieren (`pm/STATUS.md`).
3. Version in `wikitila.py` (`__version__`) erhöhen, in `CHANGELOG.md` den Abschnitt aus `[Unreleased]` bilden. Der Abschnitt nennt Migrationsschritte (z. B. geändertes `INDEX_FORMAT`, geänderter Scope, neuer Exit-Code).
4. Commit `release: X.Y.Z`, Tag `vX.Y.Z` (signiert, B-013), Push mit Tag — nur auf Auftrag des Owners.
5. Release-Worktrees der Vaults umstellen (`git -C <release-worktree> checkout vX.Y.Z`), dort `build`, `check`, `doctor` und die Katalogmessung; Ergebnis in `pm/STATUS.md`.
6. `pm/ROADMAP.md`, `pm/BACKLOG.md` und `pm/STATUS.md` nachziehen.

Niemals echte Vault-Inhalte, Indizes (`.wikitila/`) oder Secrets in Issues, Tests oder Commits.

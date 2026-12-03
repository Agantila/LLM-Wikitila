# Session 2026-12-03: Windows audit

**Trigger:** CI alert with red Windows jobs. It came from an old PR #13 run (commit 2c2a33e, CRLF in `inspect` frontmatter sampling), already fixed in 3c1d875; main was green.

**Done:** Audited the code for Windows pitfalls (CRLF, encoding, path separators, file locks, SQLite, symlinks). Encoding (`encoding="utf-8"` everywhere), CRLF (`read_text` universal newlines; the only binary reads normalise or only do substring checks), POSIX paths, Office lock files (`~$*`) and SQLite lock waiting were already covered. One real gap found and fixed: `os.walk` follows Windows junctions. All walks now skip them (`ist_junction()`), with tests in `TestWindowsJunction`.

**Open:** `wikitila_graph.py` uses Graphify's own file detection; whether it follows junctions was not checked. `verify` accepts a link whose target path passes through a junction (no content leaks, only the link counts as valid).

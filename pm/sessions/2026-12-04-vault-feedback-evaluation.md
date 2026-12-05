# Session 2026-12-04 — Vault handoff evaluation (verify false positives, coverage semantics)

## Done

- Evaluated the vault handoff `/media/ssd990/ARBEIT_2026/llm-wikitila-upstream-uebergabe.md` (produced after running the Universal Bootstrap Prompt, ADR-020) against `main` (`v0.7.1`; baseline 225 tests OK, 1 skipped).
- Reproduced all four actionable findings on synthetic mini-corpora in `/tmp` (no real vault):
  - **A (B-089):** `Quelle: DailyMed` (external name) → `quote_not_found`, exit 1. Root cause: `_extract_source_ref` Quelle branch returns `(None, raw)` for unresolved tokens (`wikitila_verify.py:164-170` → violation at `:347-349`).
  - **B (B-090):** mixed quotes `„…"` → `quote_not_found` despite identical wording. Root cause: matched-pair-only `_strip_outer_quotes` (`wikitila_verify.py:178-188`).
  - **5.1 (B-091):** `.graphifyignore` inline comment `copilot/  # …` never matches → silent scope leak (2 files indexed instead of 1 in repro).
  - **5.2 (B-092):** `kind=coverage` doc/code contradiction since initial commit `2082a46`; doc-conform catalog fails `--gate`. Additionally found: gate fails coverage-only catalogs on recall because `recall.n == 0` → R@k 0.00 (`validate_catalog.py:327-330`).
- Confirmed the rejected hypothesis C (passage re-sorting by term coverage) is correctly rejected — captured in memory `passage-reorder-term-coverage-rejected` and noted on B-015, so the patch is not re-tried.
- Wrote plan `pm/plans/2026-12-04-vault-feedback-verify-and-catalog.md` (AP 1–6, decision points E1–E6) and two ADR drafts: ADR-021 (verify reference forms + quote tolerance), ADR-022 (`kind=coverage` = index inclusion, docs aligned to code). INDEX.md updated (also added the missing ADR-018 row); BACKLOG B-089–B-093 opened.
- No product code changed — implementation waits for owner decisions E1–E6.

## Open / next session needs to know

- Owner decision needed on E1–E6 (recommendations in the plan; the handoff's simpler patches are the documented alternatives).
- Implementation branch `fix/vault-feedback-verify-and-catalog`; tests are specified in the plan (handoff tests adapted + path-shaped/trailing-punctuation + ignore-comment + coverage gate tests).
- Explicitly **no** `INDEX_FORMAT` bump and no `VERARBEITUNGSOPTIONEN` change: `normalize_text` stays untouched on purpose (ADR-006/015 dependency).
- After release: owner updates the vault handoff note with the fix status; reference vault re-runs `build` + `verify --all` (expect fewer false violations; ignore-comment fix may show intended `removed` counts).

## Implementation (2026-12-05)

- Owner approved E1–E6 (blanket "OK"); all six work packages implemented on branch `fix/vault-feedback-verify-and-catalog` and committed locally (no push — push/PR only on owner request).
- Changed files: `wikitila_verify.py` (helper `_looks_like_path`, three-form rule in `_extract_source_ref` with `cfg`, `_QUOTE_OPEN`/`_QUOTE_CLOSE` sets), `wikitila.py` (`load_ignore` inline comments), `validate_catalog.py` (n=0 gate fix), `test_wikitila.py` (+6 tests, two counter assertions 8 → 9), `examples/demo-corpus/doku/kanal_budgets.csv` (new), `golden_catalog.example.jsonl` (+1 coverage case), docs (`validation`, `installation`, `operations` DE+EN; `catalog-validation.md`; `config.example.toml`), `CHANGELOG.md` `[Unreleased]`, PM (BACKLOG, STATUS, ADR-021/022 accepted, INDEX, plan Result).
- Gates: **231 tests OK (skipped=1)**; all six gates green via `tools/gates.sh` (run after every code/doc change; only PM files changed afterwards). Handoff repro A/B rerun against the fix in `/tmp/wt-verify-fix`: A → no `quote_not_found`, hint `unattributed_quote`; B → "OK — besteht die Belegprüfung", exit 0. Temp dir removed afterwards.
- Deliberately unchanged: `__version__` (`0.7.1`), `INDEX_FORMAT`, `VERARBEITUNGSOPTIONEN` — release `0.7.2` is an owner step.
- Next session: owner follow-ups are the release decision (`0.7.2`, no format bump), the vault handoff-note status update, and the reference-vault `build` + `verify --all` rerun (intended `removed` counts possible where ignore files carried inline comments).

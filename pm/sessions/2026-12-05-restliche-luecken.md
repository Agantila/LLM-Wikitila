# Session 2026-12-05 — Second vault handoff: the remaining gaps

## Done

- Evaluated `/media/ssd990/ARBEIT_2026/llm-wikitila-feedback-restliche-luecken.md` (six findings on ranking floor, scope match, `passages[0]`, list questions, self-contamination, magic number) against the repo state on `main` (`v0.7.1`); baseline 231 tests OK.
- Reproduced on synthetic corpora in `/tmp` (`/tmp/repro_boost.py`, no real vault): finding 1 (floor displaces a better document at `confirmed_boost = 0.05`; default 0.0175 does not bind in the repro) and finding 2 (a single `scope` word lifts the canonical file with zero text hits). Finding 6 scale confirmed in code (`file_scores`: `1/(k + r + 1)` per list; rank 1 ≈ 0.0164 at `rrf_k = 60`).
- Closed the three non-structural findings: boost scale documented (`docs/authority-register.{de,en}.md`, `config.example.toml`), list-question/navigation semantics documented (`docs/operations.{de,en}.md`, `docs/validation.{de,en}.md`, `skills/llm-wikitila/references/catalog-validation.md`), self-contamination flagged by `validate_catalog.py` (report prints `ohne_signal` cases with "check corpus, then thresholds") plus documented rule and new test `test_ohne_signal_meldet_selbstverschleppung`.
- Rejected the handoff's `[scope] exclude_catalogs` proposal with reasons (`.jsonl` outside default scope, incident came from `.md` notes, ignore lists suffice); noted two handoff figures that differ from repo defaults (`filename_boost` 0.004 not 0.010; `abstain_max_coverage` 0.5, 0.34 is the sweep start).
- Wrote plan `pm/plans/2026-12-05-restliche-luecken.md` and two ADR drafts: ADR-023 (floor stays + scale + scope group-match only after measurement), ADR-024 (`passages[0]` selection: measurement first). BACKLOG B-094–B-099, INDEX, memory `boost-floor-displaces-above-rrf-top`, CHANGELOG `[Unreleased]`.
- Gates: 232 tests OK (skipped=1), all six gates green via `tools/gates.sh` after the final change.

## Open / next session needs to know

- **E1 (ADR-023):** owner decision — keep the floor (scale now documented), pursue the relative boost, or measure the scope group-match variant (`alias_gruppen` machinery exists) on the owner catalog. B-010's register utility 6/6 relies on the current word match, so the scope change must not land unmeasured.
- **E2 (ADR-024):** owner decision — measurement first (Belegquote, Deckungsgrad, Stabilität on the owner catalog), then the rule (heading-match signal vs. chunking change with `INDEX_FORMAT` bump vs. recommending `passage_widen`). Term-coverage reordering stays rejected (memory `passage-reorder-term-coverage-rejected`).
- No ranking code changed in this session; `__version__` unchanged (`0.7.1`), release `0.7.2` is an owner step; the owner updates the vault handoff notes after the next release.
- Process note: an edit temporarily swallowed the existing `test_ziele_gehoeren_zum_vault` into the new test method (suite still reported 231); detected via the unchanged count, repaired, suite now 232 with both tests separate.

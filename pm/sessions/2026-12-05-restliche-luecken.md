# Session 2026-12-05 — Second vault handoff: the remaining gaps

## Done

- Evaluated `/media/ssd990/ARBEIT_2026/llm-wikitila-feedback-restliche-luecken.md` (six findings on ranking floor, scope match, `passages[0]`, list questions, self-contamination, magic number) against the repo state on `main` (`v0.7.1`); baseline 231 tests OK.
- Reproduced on synthetic corpora in `/tmp` (`/tmp/repro_boost.py`, no real vault): finding 1 (floor displaces a better document at `confirmed_boost = 0.05`; default 0.0175 does not bind in the repro) and finding 2 (a single `scope` word lifts the canonical file with zero text hits). Finding 6 scale confirmed in code (`file_scores`: `1/(k + r + 1)` per list; rank 1 ≈ 0.0164 at `rrf_k = 60`).
- Closed the three non-structural findings: boost scale documented (`docs/authority-register.{de,en}.md`, `config.example.toml`), list-question/navigation semantics documented (`docs/operations.{de,en}.md`, `docs/validation.{de,en}.md`, `skills/llm-wikitila/references/catalog-validation.md`), self-contamination flagged by `validate_catalog.py` (report prints `ohne_signal` cases with "check corpus, then thresholds") plus documented rule and new test `test_ohne_signal_meldet_selbstverschleppung`.
- Rejected the handoff's `[scope] exclude_catalogs` proposal with reasons (`.jsonl` outside default scope, incident came from `.md` notes, ignore lists suffice); noted two handoff figures that differ from repo defaults (`filename_boost` 0.004 not 0.010; `abstain_max_coverage` 0.5, 0.34 is the sweep start).
- Wrote plan `pm/plans/2026-12-05-restliche-luecken.md` and two ADR drafts: ADR-023 (floor stays + scale + scope group-match only after measurement), ADR-024 (`passages[0]` selection: measurement first). BACKLOG B-094–B-099, INDEX, memory `boost-floor-displaces-above-rrf-top`, CHANGELOG `[Unreleased]`.
- Gates: 232 tests OK (skipped=1), all six gates green via `tools/gates.sh` after the final change.

## Owner decisions and the ADR-024 metrics (2026-12-05, later the same day)

- **E1 → ADR-023 accepted:** keep the floor mechanism; scale documented; ADR-014's scope word match stays binding; the `scope` group-match variant is documented but neither measured nor implemented (option for a later ADR with an owner-catalog measurement). B-094 and B-095 closed.
- **E2 → ADR-024 accepted:** measurement first. Implemented in `validate_catalog.py` for every positiv/authority case with a `passage` assertion: `passagen.top1_passage` (Belegquote — keyword in the full first passage), `top1_deckung` + `deckung_unter_1` (Deckungsgrad — share of question tokens in `passages[0]`), `knapp` (Stabilität — the two best BM25 chunks of the top-1 file closer than `KNAPP_SCHWELLE = 0.05`); the text report prints the three metrics and lists the near-tie cases. JSON top-level keys and gate criteria unchanged; new test `test_adr024_messgroessen_fuer_passages0` (demo catalog fields + synthetic near-tie corpus); docs `validation.{de,en}.md` and the skill reference updated.
- Gates after the metrics: 233 tests OK (skipped=1), all six gates green.

## Onboarding path carries the lessons (2026-12-05, same day, on request)

- Owner asked whether the agentic docs/prompts can be adapted to the handoff lessons. Plan `pm/plans/2026-12-05-agentic-docs-lehren.md`, ADR-025 accepted, B-112 done.
- Entry block (canonical `references/vault-entry-block.md` + `docs/agentic-setup.{en,de}.md` §8): four new lines — `passages[0]` as evidence (read on before abstaining; `context: true` = neighbor context), navigation Top-1 on list questions is correct, register lift without text hit, quote local sources as `[[wikilink]]`/`[text](path)`. Tag stays `v0.7.0+` (all lines hold for a 0.7.x tool).
- `docs/agentic-setup.{en,de}.md`: §3 (three new bullets), §4 (register hygiene + boost scale), §5 (three metrics, coverage semantics, contamination rule), §7 (reference form, ignore comments), prompt step 4 (one clause). Playbook: Phase 1 A.1/A.4, Phase 3 bullets. `SKILL.md`: steps 1/5 and four lessons.
- New drift guardian `test_onboarding_und_entry_block_lehren` (per-file token map). Gates green (234 tests).

## Open / next session needs to know

- **B-099:** the owner measures Belegquote/Deckungsgrad/Stabilität on the own catalog (calibration/holdout split), then the `passages[0]` selection rule is chosen: heading-match signal, chunking change (needs `INDEX_FORMAT` bump), or recommending `passage_widen`. Term-coverage reordering stays rejected (memory `passage-reorder-term-coverage-rejected`).
- **E1 closed:** no open work on the boost or the scope match; ADR-023 records the option for a later decision.
- No ranking code changed in this session; `__version__` unchanged (`0.7.1`), release `0.7.2` is an owner step; the owner updates the vault handoff notes after the next release.
- Process note: an edit temporarily swallowed the existing `test_ziele_gehoeren_zum_vault` into the new test method (suite still reported 231); detected via the unchanged count, repaired, suite now 233 with all tests separate.

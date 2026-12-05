# ADR-024: `passages[0]` selection — measurement first, then a rule

**Status:** accepted (2026-12-05, E2 — measurement first; metrics implemented in `validate_catalog.py`) · **Date:** 2026-12-05 · **Reference:** B-099, B-015, ADR-003, memory `passage-reorder-term-coverage-rejected`

## Context

`passages[0]` is the evidence an agent relies on (ADR-003). The second vault handoff measures on 29 positive cases: the full answer is in `passages[0]` in only ~45 % (13/29); it is fully present in *some* passage of the right file in 100 %; in 8/32 cases it sits in the **right document but a different section** — outside the chunks the search selected. The naive hypothesis (re-sort passages by query-term coverage) was implemented and measured **twice** with no effect (handoff: 14/32 unchanged, MRR 0.6277 → 0.6301; repo memory 2026-12-04: reordering rejected, passage-full got worse). Term coverage favors chunks with *many* query words, not chunks with *the answer*.

Current selection (`wikitila.py:1384-1436`): per ranked file, value chunks of the register entry first, else the best FTS chunks (`best_chunks`, BM25-weighted title 6/heading 3/body 1), else the first chunk of the file; `passages[0]` is the primary chunk. Opt-in `[rank] passage_widen` prepends neighboring chunks as `context: true` — at the reference vault it lifts full-answer presence from 55 % to 67 % (B-015) but can displace the evidence from `passages[0]` (documented warning in `config.example.toml` since 2026-12-04).

Forces: any selection rule needs a signal available to the tool at runtime; rules that switch between equal chunks deliver seemingly better numbers but unreliable evidence (Stabilität). And every rule competes with the existing opt-in (`passage_widen`) that already covers part of the gap.

## Decision (accepted — E2, 2026-12-05)

1. **Measurement first, then a rule.** `validate_catalog.py` now reports the three metrics for every positive/authority case with a `passage` assertion (JSON key `passagen`, text report section 2):
   - **Belegquote** — `top1_passage`: the `passage` keyword occurs in the **full first passage** (`passages[0]` heading + body), not only in the 260-character snippet (`top1_snippet`).
   - **Deckungsgrad** — `top1_deckung` (mean share of the question's tokens present as words in `passages[0]`, with the search's stem-prefix rule; substrings do not count — tightened in the review on 2026-12-05) plus `deckung_unter_1` (cases below 1.0).
   - **Stabilität** — `knapp`: cases where the two best BM25 chunks of the top-1 file differ by less than 5 % (`KNAPP_SCHWELLE`) — a different selection rule could switch `passages[0]` without any real relevance difference. The report lists them.
   The owner measures on the own catalog (calibration/holdout split per AGENTS.md §6); the rule is chosen afterwards.
2. **Candidate rules to compare after measurement:** (a) heading-match preference — prefer chunks whose heading carries query terms (a signal already in the index, no re-chunking); (b) a chunking change (smaller or section-aligned chunks — touches what `build` produces → mandatory `INDEX_FORMAT` bump per ADR-006); (c) keep selection and raise `passage_widen` visibility (docs/agent prompt recommend the opt-in for answer-critical vaults).
3. **No reordering by term coverage —** that variant is measured and rejected (handoff + repo memory).

## Alternatives

- **Implement the heading-match preference now:** rejected — unmeasured; repeats the rejected-reordering mistake of fixing on a synthetic case.
- **Defer entirely and rely on `passage_widen`:** keeps the gap (33 % at the reference vault) but avoids any ranking risk; listed as a fallback in E2.
- **Decision-model reranking of passages:** rejected a priori — no model in the runtime path (ADR-001), and decision models measured worse for ranking.

## Folgen

- The search path is unchanged; what changed is the measurement: three new fields inside `passagen` (JSON top-level keys and gate criteria untouched — `TestJsonContract`/`TestMessung050` hold the key sets).
- If (b) wins later: `INDEX_FORMAT` bump + full rebuild signal (ADR-006/ADR-015) and a migration note.
- Binding now: the three-metric requirement, the no-reordering constraint, and the rule candidates as the decision space for the follow-up decision after the owner measurement.

## Addendum 2026-12-05 (review)
Belegquote and Deckungsgrad measure the **evidence passage**: the first passage without `context: true` (`validate_catalog.beleg_passage`). With the default `passage_widen = 0` this is `passages[0]`; with widening, neighbour chunks precede the hit in document order and are not part of the selection being measured. Belegquote uses the same exact-substring rule as `top1_snippet`/`top1_voll` (it was case-insensitive before, so it could exceed `top1_voll`). Deckungsgrad counts whole words with the search's stem-prefix rule; substrings no longer count. The vault entry block states the same evidence rule for agents (ADR-025).

## Addendum 2026-12-05: owner measurement (B-099) and decision
Measured on the owner catalog (v0.7.3, vault settings, split seed 20261130: calibration 27 / holdout 6 cases with a `passage` assertion; read-only on the live index, chunking variants as temporary indexes, deleted afterwards).

| | calibration | holdout |
|---|---|---|
| Belegquote (evidence passage) | 9/27 | 1/6 |
| evidence in any returned passage | 15/27 | 3/6 |
| evidence anywhere in the top-1 file (upper bound) | 23/27 | 5/6 |
| Deckungsgrad | 0.46 | 0.49 |
| knapp | 8 | 2 |

- **Every knapp case misses** (8/8, 2/2), and in none of them is the evidence among the top three BM25 chunks of the file — it sits elsewhere in the file (7/8): a lexical gap, not a ranking tie. No reordering among matching chunks can fix it.
- Candidate (a) heading preference: calibration +2/−1, holdout −1 → **rejected**. Tie-break/swap on knapp cases: no effect → **rejected**.
- Candidate (c) `passage_widen = 1`: evidence in passages 15 → 18/27, holdout 3 → 4/6, no ranking cost → **recommended opt-in** for answer-critical vaults.
- Candidate (b) `max_chunk_chars`: 900 → Belegquote 12/27 (holdout 3/6), R@1 0.86 → 0.79; 1800 → 14/27 (holdout 4/6), R@1 0.83, MRR 0.914 → 0.896. A trade-off the owner may take per vault via the existing option; **default unchanged** until a larger holdout confirms it.
- **Decision:** no new selection rule in code. B-099 closed.
- **Defect found:** with `passage_widen`, up to three hit chunks appear in document order, so "first passage without `context: true`" (addendum above, `beleg_passage`, entry block of v0.7.2/v0.7.3) picked a secondary hit in 4/27 cases. Fixed in 0.7.4: the evidence passage is the one the hit's `heading` and `snippet` belong to; Belegquote is now invariant under widening (9/27 with and without).

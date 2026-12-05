# ADR-024: `passages[0]` selection — measurement first, then a rule

**Status:** proposed (awaiting owner decision E2, plan `pm/plans/2026-12-05-restliche-luecken.md`) · **Date:** 2026-12-05 · **Reference:** B-099, B-015, ADR-003, memory `passage-reorder-term-coverage-rejected`

## Context

`passages[0]` is the evidence an agent relies on (ADR-003). The second vault handoff measures on 29 positive cases: the full answer is in `passages[0]` in only ~45 % (13/29); it is fully present in *some* passage of the right file in 100 %; in 8/32 cases it sits in the **right document but a different section** — outside the chunks the search selected. The naive hypothesis (re-sort passages by query-term coverage) was implemented and measured **twice** with no effect (handoff: 14/32 unchanged, MRR 0.6277 → 0.6301; repo memory 2026-12-04: reordering rejected, passage-full got worse). Term coverage favors chunks with *many* query words, not chunks with *the answer*.

Current selection (`wikitila.py:1384-1436`): per ranked file, value chunks of the register entry first, else the best FTS chunks (`best_chunks`, BM25-weighted title 6/heading 3/body 1), else the first chunk of the file; `passages[0]` is the primary chunk. Opt-in `[rank] passage_widen` prepends neighboring chunks as `context: true` — at the reference vault it lifts full-answer presence from 55 % to 67 % (B-015) but can displace the evidence from `passages[0]` (documented warning in `config.example.toml` since 2026-12-04).

Forces: any selection rule needs a signal available to the tool at runtime; rules that switch between equal chunks deliver seemingly better numbers but unreliable evidence (Stabilität). And every rule competes with the existing opt-in (`passage_widen`) that already covers part of the gap.

## Decision (draft — E2 pending)

1. **Measurement first, then a rule.** Before any code change, capture on the owner catalog: **Belegquote** (share of positive cases with the full answer in `passages[0]`), **Deckungsgrad** (share of query terms in `passages[0]`), **Stabilität** (share of cases without tie-break flapping between equivalent chunks). `validate_catalog.py` already measures passage presence (`top1_snippet`/`top1_voll`/`topk_snippet`); the three new metrics extend that level.
2. **Candidate rules to compare after measurement:** (a) heading-match preference — prefer chunks whose heading carries query terms (a signal already in the index, no re-chunking); (b) a chunking change (smaller or section-aligned chunks — touches what `build` produces → mandatory `INDEX_FORMAT` bump per ADR-006); (c) keep selection and raise `passage_widen` visibility (docs/agent prompt recommend the opt-in for answer-critical vaults).
3. **No reordering by term coverage —** that variant is measured and rejected (handoff + repo memory).

## Alternatives

- **Implement the heading-match preference now:** rejected — unmeasured; repeats the rejected-reordering mistake of fixing on a synthetic case.
- **Defer entirely and rely on `passage_widen`:** keeps the gap (33 % at the reference vault) but avoids any ranking risk; listed as a fallback in E2.
- **Decision-model reranking of passages:** rejected a priori — no model in the runtime path (ADR-001), and decision models measured worse for ranking.

## Folgen

- Nothing changes in the search path with this ADR as proposed; the measurement lands first, the rule after.
- If (b) wins later: `INDEX_FORMAT` bump + full rebuild signal (ADR-006/ADR-015) and a migration note.
- Binding now: the no-reordering constraint and the three-metric requirement; the rule itself becomes binding with the follow-up decision after the owner measurement.

---
name: passage-reorder-term-coverage-rejected
description: Re-sorting a hit's passages by query-term coverage does not improve passages[0] — measured and rejected 2026-12-04; the real lever was file ranking
type: learning
---

Re-ordering the chunks of a search hit by query-term coverage (most query words first, so the "best" chunk leads `passages[0]`) is a **bad proxy and was measured to give no gain**: on the owner vault catalog (42 calibration + 12 holdout cases, 2026-12-04) the evidence-in-`passages[0]` rate stayed 14/32, MRR moved only 0.6277 → 0.6301, and full-passage presence got *worse* (17/35 → 15/35). Term coverage favors chunks with many query words, not the chunk that answers the question; in 8 of 32 cases the answer sits in a different section of the right file, where re-sorting cannot help because it only sorts within already-chosen chunks.

**Warum:** the actual cause of the ranking losses was the *file* ranking (the right file lost against files mentioning the same terms in prose, e.g. a log file), not the passage choice — the effective levers were `filename_boost` and `confirmed_boost`. This result is not derivable from code or git history; it prevents re-trying the same patch.

**Anwenden:** do not implement term-coverage re-sorting (the handoff patch from 2026-12-04 §6 stays rejected). If `passages[0]` reliability (ADR-003: passages[0] is *the* evidence) is ever raised again, it needs a genuine selection rule with a catalog measurement and an ADR — track under B-015. Verwandte Einträge: [[chunk-summe-verschlechtert-ranking]], [[schwellen-nur-mit-holdout-waehlen]]

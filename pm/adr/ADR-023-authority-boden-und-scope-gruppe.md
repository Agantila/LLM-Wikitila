# ADR-023: Authority floor stays a floor — documented scale; scope group-match only after measurement

**Status:** proposed (awaiting owner decision E1, plan `pm/plans/2026-12-05-restliche-luecken.md`) · **Date:** 2026-12-05 · **Reference:** B-094, B-095, B-098, B-010, ADR-014

## Context

The second vault handoff (2026-12-04, measured on pristine `v0.7.1`) targets the two levers with which the authority register moves a canonical file up the ranking (`wikitila.py:1343-1349`):

1. **The floor displaces better documents.** `sc[canon] = max(sc.get(canon, 0.0), floor)` sets a *bottom value*: when a register topic matches, the canonical file scores at least `floor` (`confirmed_boost`, default 0.0175; unconfirmed 0.015). Every other document below `floor` loses — regardless of fit. The handoff measures 11/35 displaced Top-1 cases at `confirmed_boost = 0.05`. Reproduced 2026-12-05 (synthetic): at `boost = 0.05` a document with 60 term mentions (score 0.0244) loses to the canonical one (text score 0.0189 → 0.05); at the default 0.0175 the floor does not bind in the same repro — the canonical text score already exceeds it. The mechanism is confirmed; the displacement scale depends on the configured value, and the handoff's own bootstrap shows no provably better value (spread within one value > difference between values).
2. **The scope word match is context-free.** ADR-014 rule 2 makes `id` and `scope` word *sets*: any single question token hitting one word lifts the canonical file — with or without a text hit. Reproduced 2026-12-05: `scope = "Thema-Haltbarkeit und Lagerung"`, question `Was ist die Haltbarkeit?` → canonical lifted with score 0.0175 and **zero text hits** (`why = ['kanonisch (Thema im Register)']`, trace `Alias: haltbarkeit`). The register entry fires on a substance name inside a free-text scope, whatever the question actually asks.

Both findings share one root: the register acts through **absolute score values on an implicit scale** (RRF contribution per rank: `1/(rrf_k + r + 1)`, `file_scores` `wikitila.py:1070`; rank 1 at `rrf_k = 60` ≈ 0.0164), and through **single-word matches against a free-text field**.

Forces against a quick fix, all measured by the handoff itself:

- **Variant additive** (`sc + floor`): worse on the real corpus (15/35 vs 16/35 Top-1, MRR 0.6241 vs 0.6380).
- **Variant floor-only-without-competition**: fixes the synthetic case, loses 2/6 register utility on the real corpus — the synthetic case was too narrow.
- **Bootstrap over 12 random 70 % subsets:** no boost value is provably better; the apparent optimum plateau (0.028–0.035) fails at the holdout.
- **Register utility starts exactly at the default:** 4/6 topic questions correct at 0.0, 6/6 from 0.0175 up; without the register it stays 4/6 at every value.

## Decision (draft — E1 pending)

1. **The floor mechanism stays binding.** No code change in this session: every measured alternative is worse or unproven, and the displacement incidents trace to configurations far above the RRF top (0.05 ≈ 3× 1/61), not to the default.
2. **The scale is documented** (implemented as AP 1 of the plan): `1/(rrf_k + Rang + 1)` per list, default 0.0175 ≈ the rank-1 contribution at `rrf_k = 60`, unconfirmed floor 0.015; values above the RRF top routinely displace documents whose text score sits between.
3. **Scope group-match is evaluated before any semantic change:** treat the non-stopword tokens of `scope` like an `aliases` entry — a hit requires **all** scope words in the question (the `alias_gruppen` machinery exists). This fixes the context-free trigger in the repro, but it shrinks register recall and must be measured on the owner catalog against the current rule (B-010's 6/6 utility relies on the word match). The change, if adopted, lands as `[authority] alias_scope_match = "gruppe"` (or similar), default `"wort"` — ADR-014 stays the binding semantics until then.

## Alternatives

- **Relative/multiplicative boost (`sc *= 1 + boost`)**: unmeasured hypothesis (the handoff says so itself). Deferred into B-094 with the group-match measurement; both get decided on owner-catalog numbers.
- **Immediate scope semantics change** (group-match or scope-as-restriction without measurement): rejected — repeats the exact mistake the handoff warns about (fix proven only on a synthetic case).
- **Remove the floor entirely**: rejected — register utility drops from 6/6 to 4/6 topic questions (handoff B.2).
- **`[scope] exclude_catalogs`-style new options for adjacent relief**: rejected — out of scope here; ignore lists already provide exclusion.

## Folgen

- Ranking and answer status do not change with this ADR as proposed; docs gain the scale and the displacement warning.
- The group-match variant, if measured better on the owner catalog, changes ADR-014 rule 2 for `scope` (word set → word group) and needs a migration note: vaults with single-word-scope reliance must move those words to `aliases`.
- Binding now: the scale documentation (docs + `config.example.toml`), the floor mechanism as-is, and the measurement plan (owner catalog, split into calibration/holdout per AGENTS.md §6).

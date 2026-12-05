# ADR-022: Catalog `kind=coverage` asserts index inclusion — documentation aligned to the code

**Status:** accepted (2026-12-04, E3; plan `pm/plans/2026-12-04-vault-feedback-verify-and-catalog.md`) · **Date:** 2026-12-04 · **Reference:** B-092, ADR-013, ADR-020

## Context

`validate_catalog.py` measures five levels; level 3 ("coverage") checks catalog cases of `kind=coverage`. Since the initial commit (`2082a46`) two contradictory contracts exist:

- **Code** (`validate_catalog.py:284-290`, module docstring line 9, report heading, gate text `:331-332`): every `expect` path of a coverage case is expected **in** the index; a missing one fails `--gate` ("coverage-Datei(en) nicht im Index").
- **Docs** (`docs/validation.de.md:22`, `docs/validation.en.md:22`, `skills/llm-wikitila/references/catalog-validation.md:28-29`): "`expect` points to a non-Markdown file — expected to be absent from the index (scope = Markdown) — the finding documents the exclusion."

A catalog written per the docs **always** fails the gate (reproduced 2026-12-04 on `v0.7.1`, synthetic corpus). The contradiction survived because the demo catalog contains zero coverage cases, so CI never exercises the level. Two forces make the doc side stale, not just different: ADR-013 put Office files in scope ("scope = Markdown" is false since 0.6.0), and the valuable post-ADR-013 question is "did my important `.xlsx` actually make it into the index?" — a guard against silent scope loss through ignore rules, hidden folders, type filters or size limits.

Evaluation surfaced an adjacent defect: with zero positiv/authority cases `recall.n == 0` yields R@k = 0.00, so `--gate` *additionally* fails coverage-only (or negative-only) catalogs on the recall criterion (`validate_catalog.py:327-330`).

## Decision

1. **Index inclusion is the binding semantics** for `kind=coverage`: `expect` names a file that must be present in the index (`select path from files`); absence fails the level and `--gate`. The three doc places are corrected to the code — not the other way round.
2. **Exclusion intent is served by `manifest`** (`.wikitila/source_manifest.json` lists exclusions by type, ignore, hidden, size): the docs point there for asserting and reviewing deliberate exclusions. No new catalog field.
3. **Gate fix:** the recall and MRR criteria apply only when the catalog contains at least one positiv/authority case (`recall.n > 0`).
4. **CI blind spot closed:** `golden_catalog.example.jsonl` gains one coverage case over a small `.csv` added to `examples/demo-corpus`, so the level runs in gate 4 of `tools/gates.sh`.

## Alternatives

- **Flip the code to exclusion semantics (docs stay):** rejected. It contradicts the day-one implementation, the module docstring, the report heading and the gate text; it is the less useful direction since ADR-013 (excluded files are already visible in the source manifest); and it would still need the n=0 gate fix.
- **Dual semantics via a new field (e.g. `coverage: "indexed" | "excluded"`):** deferred (YAGNI). It remains compatible later because inclusion stays the default reading of `expect`; no vault catalog needs migration now.
- **Leave the contradiction and let each vault interpret:** rejected — the acceptance gate is unusable for exactly the users who follow the documentation, and the skill reference would keep drifting from the docs it mirrors (ADR-020 single-source rule).

## Folgen

- Catalogs written per the documentation pass; the documented contract and the enforced contract are one.
- A vault catalog that already contains coverage cases with exclusion intent keeps failing the gate — unchanged behavior, now truthfully documented; the recommended assertion for exclusions is `manifest`.
- Coverage/negative-only catalogs can pass `--gate` (recall/MRR skipped at n=0); the other criteria (coverage presence, answer status, negative abstention signal) are unaffected.
- No change to index content, `INDEX_FORMAT`, JSON key sets, or the search path. Binding from the implementing release: inclusion semantics, the n=0 rule, and the demo-catalog coverage case.
- Docs: `docs/validation.{de,en}.md` and `skills/llm-wikitila/references/catalog-validation.md` state inclusion semantics and the `manifest` pointer; CHANGELOG notes the clarification.

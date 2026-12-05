# ADR-025: The onboarding path carries the vault lessons (entry block, playbook, prompt)

**Status:** accepted (2026-12-05, owner request) · **Date:** 2026-12-05 · **Reference:** B-112, ADR-020, ADR-021, ADR-022, ADR-023, ADR-024

## Context

ADR-020 built the onboarding path as the single source of truth for agents in target vaults: one concise Universal Bootstrap Prompt, `skills/llm-wikitila/references/onboarding-and-upgrade.md` as the three-mode playbook, `references/vault-entry-block.md` as the canonical vault contract, mirrored in `docs/agentic-setup.{en,de}.md`, guarded by `test_onboarding_und_entry_block_synchron`.

Two vault handoffs (2026-12-04) showed that the behavior knowledge agents need at runtime does not reach them through this path:

- A canonical file can be lifted by the register **without a text hit** (context-free `scope` word, ADR-023) — an agent that trusts `belegt` and `kanonisch` quotes the wrong file.
- `passages[0]` is the evidence (ADR-003); in ~45 % of the measured cases the full answer sits in another passage of the same file (ADR-024) — agents abstained or answered wrongly instead of reading on.
- On list questions a navigation Top-1 is correct (its links are the evidence); agents read the low `term_coverage` as a ranking failure.
- Bare `Quelle: <name>` references produced false `quote_not_found` violations on 0.7.1 (ADR-021) — agents learn to ignore exit codes instead of using the link forms.
- Negative-test keywords in indexed notes break lexical abstention; the catalog report now names such cases, but no prompt tells agents to read that hint before touching thresholds.

The lessons exist in the reference docs (`validation`, `operations`, `authority-register`), yet a freshly onboarded vault only receives the entry block and the playbook — ADR-020's own drift finding from 2026-12-02, repeated.

## Decision

1. **The vault entry block gains four short lines** (canonical source `references/vault-entry-block.md`, mirrored in `docs/agentic-setup.{en,de}.md` §8):
   - `passages[0]` is the evidence; if the answer is not in it, read the other passages of the same file before abstaining; `context: true` chunks are neighbor context (`passage_widen`).
   - List questions: a navigation/index Top-1 is correct — its links are the evidence; `term_coverage` is meaningless for navigation pages.
   - A canonical file may be lifted by the register without a text hit (`why: kanonisch (Thema im Register)`) — check that it actually answers the question.
   - Quote local sources as `[[wikilink]]` or `[text](path)`; a bare `Quelle: <name>` counts as an external reference (hint) unless it looks like a path.
2. **The playbook and `SKILL.md` carry the operational lessons:** register hygiene (`scope` is free text that triggers on single words — keep it precise, put trigger words into `aliases`), the boost scale (floor on `1/(rrf_k + rank + 1)`; values far above the RRF top displace better files — measure with `--explain` before raising), inline comments in `.graphifyignore`, the three `passages[0]` metrics in the acceptance step, `kind=coverage` = index inclusion, and the contamination hint (`ohne_signal` → check corpus, then thresholds).
3. **The bootstrap prompt stays ~20 lines** (ADR-020); it gains one clause in step 4 pointing to the report hints and the `passages[0]` metrics. All prompt details stay in the playbook.
4. **Drift guard:** `test_onboarding_und_entry_block_lehren` pins the new contract lines per file, next to the existing core-command guardian.
5. **Version claim:** every entry-block line holds for a `0.7.x` tool (the quote reference form is also the correct form on 0.7.1); the `0.7.2+` catalog metrics live in playbook/docs only. The block keeps its `v0.7.0+` tag.

## Alternatives

- **Reference docs only (no entry block, no playbook):** rejected — a freshly onboarded vault receives the block and playbook; that is exactly how the 2026-12-02 drift arose.
- **Move every lesson into the entry block:** rejected — the block is pasted into every vault's `AGENTS.md`; four short lines are the limit, everything else belongs in the playbook.
- **Enforce the lessons in code (new `doctor` findings, new gate criteria):** out of scope — abstention stays signal-based (ADR-005/008); a `doctor` check for an outdated entry block remains a possible follow-up.

## Folgen

- New and upgraded vaults get the read/write behavior that the two handoffs measured, without reading the reference docs.
- The entry block grows by four lines; vault owners who pasted an older block get the update through the upgrade path (`entry_block_status`, playbook Phase 1 A.5).
- Binding: the four block lines, the playbook/SKILL additions, the prompt clause, and the guardian test. No tool behavior changes.

## Addendum 2026-12-05: fallback ladder on `nicht_belegt`
Owner question: is the graph used as a fallback when search finds nothing? Code check: no — inside `search` the graph only expands the top text hits (`graph_top`, `graph_weight`; links and shared entities); with no text hit it adds nothing, and `nicht_belegt` triggers nothing. That is intended (ADR-001), but the instructions named no next step, and a vault's own rule pointed agents to `graphify query` first (measured R@10 0.25 as a file finder). The entry block therefore gains one fixed ladder: rephrase with corpus words (`unmatched_terms`, `coverage`) → `rg -i` → `graphify explain`/`path` for **candidate** files → abstain; the graph never counts as evidence. Mirrored in `docs/agentic-setup.{en,de}.md` (§3, §8), `docs/operations.{en,de}.md` and `SKILL.md`; pinned by `test_onboarding_und_entry_block_lehren`. The block keeps `v0.7.0+` (every command exists in 0.7.x). A tool-side graph hint on `nicht_belegt` is B-115 (needs ADR + measurement).

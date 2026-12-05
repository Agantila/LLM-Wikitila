# Plan: Agentic docs and prompts carry the vault lessons (ADR-021…024)

**Date:** 2026-12-05 · **Backlog:** B-112 · **Status:** 🟡 · **Branch:** `fix/restliche-luecken`

## Goal

Every new or upgraded vault receives the lessons from the two vault handoffs **through the onboarding path**, not only through the reference docs: the Universal Bootstrap Prompt, the canonical vault entry block, the onboarding playbook, `SKILL.md` and `docs/agentic-setup.{en,de}.md` state the same contract additions. Acceptance: the five files contain the new lessons, a drift guardian test pins them per file, all six gates stay green, the prompt stays within ADR-020's ~20 lines, and the entry block stays short enough to paste into a vault's `AGENTS.md`.

## Context

ADR-020 fixed the architecture: one concise bootstrap prompt, single-source playbooks under `skills/llm-wikitila/`, `references/vault-entry-block.md` as canonical vault contract, and a drift guardian (`test_onboarding_und_entry_block_synchron`). Since then four behavior decisions landed that agents in a target vault must know:

- **ADR-021:** local evidence is quoted as `[[wikilink]]` or `[text](path)`; a bare `Quelle: <name>` is an external reference (hint), a path-shaped unresolved token a violation.
- **ADR-022:** `kind=coverage` asserts index inclusion; deliberate exclusions are reviewed with `manifest`.
- **ADR-023:** the register lift is a floor on the RRF scale (`1/(rrf_k + rank + 1)`); a canonical file can be lifted **without a text hit** (context-free `scope` word), values far above the RRF top displace better files.
- **ADR-024:** `passages[0]` is the evidence; the catalog report now measures Belegquote, Deckungsgrad and Stabilität — the basis for the later selection rule.

Findings 3–5 of the second handoff are agent-behavior lessons as well: read the other passages of the file before abstaining, treat a navigation Top-1 on a list question as correct, and check the corpus before touching thresholds when a negative case returns `belegt`.

Dependencies honored: ADR-020 (single source, prompt length, guardian test), AGENTS.md §6 (docs DE+EN in sync, no fixed measurement numbers, English for new PM documents), ADR-005/008 (abstention stays signal-based — no new gate criterion in any prompt).

## Steps

- [x] 1. `skills/llm-wikitila/references/vault-entry-block.md` (canonical): three answer-contract lines (`passages[0]` as evidence incl. `context: true`; list questions/navigation Top-1; register lift without text hit) and one write-gate line (reference form for quotes).
- [x] 2. `docs/agentic-setup.en.md` / `.de.md`: mirror the entry block in §8; add the lessons to §3 (answer contract), §4 (register hygiene and boost scale), §5 (three metrics, coverage semantics, contamination rule), §7 (reference form, inline comments in `.graphifyignore`); one clause in prompt step 4 (report hints and `passages[0]` metrics).
- [x] 3. `skills/llm-wikitila/references/onboarding-and-upgrade.md`: Phase 1 A.1 (inline comments in the ignore list), A.4 (scope vs. aliases, boost scale), Phase 3 (three metrics, coverage semantics, contamination hint).
- [x] 4. `skills/llm-wikitila/SKILL.md`: workflow steps 1 and 5 plus lessons for the new behaviors.
- [x] 5. ADR-025 (contract addition), drift guardian `test_onboarding_und_entry_block_lehren` with a per-file token map.
- [x] 6. CHANGELOG `[Unreleased]`, BACKLOG B-112, ADR index, STATUS, session note, gates.

## Tests

- New guardian test pins the new contract lines per file (all five files): `passages[0]` everywhere, `[[wikilink]]` and navigation wording in the entry block and both docs, `top1_passage` in playbook, `SKILL.md` and both docs, `aliases` in the playbook.
- Existing `test_onboarding_und_entry_block_synchron` (core commands) and `test_doku_ohne_feste_messwerte` stay green — the new texts carry no fixed measurement values.

## Risks / rollback

- **R1:** the entry block grows with every lesson and gets too long for a vault `AGENTS.md` — bounded to four short lines; anything more stays in the playbook and docs.
- **R2:** version claim — every new entry-block line holds for a `0.7.x` tool (the quote reference form is also the correct form on 0.7.1, where the bare form yields false violations); only the catalog metrics are `0.7.2+`, and they live in the playbook/docs, not in the block. The block keeps its `v0.7.0+` tag.
- **R3:** German/English drift — both files are edited together and pinned by the guardian test.
- **Rollback:** documentation-only; revert the commit.

## Result (after completion)

Implemented 2026-12-05 on branch `fix/restliche-luecken`, local commit, no push.

- **Entry block (canonical + mirrors):** `skills/llm-wikitila/references/vault-entry-block.md` and `docs/agentic-setup.{en,de}.md` §8 carry the four new lines (DE and EN identical in content). The `v0.7.0+` tag stays — all four lines hold for a `0.7.x` tool.
- **Docs:** §3 answer contract (passages[0], list questions, register lift without text hit), §4 register hygiene and boost scale, §5 three metrics + coverage semantics + contamination rule, §7 quote reference form and `.graphifyignore` comments; prompt step 4 gained one clause (report hints and `passages[0]` metrics) — the prompt stays at its ADR-020 length.
- **Playbook/SKILL:** Phase 1 A.1 (ignore comments), A.4 (scope vs. aliases, boost scale), Phase 3 (metrics, coverage, contamination hint); `SKILL.md` workflow steps 1 and 5 plus four lessons.
- **Drift guard:** `test_onboarding_und_entry_block_lehren` pins the new lines per file; existing guardians stay green.
- **Gates:** all six green via `tools/gates.sh` (test count after this change: 234).
- **Deviations:** none. Not done on purpose: a `doctor` check for an outdated entry block (code change, separate item) and any fixed measurement numbers in the texts.

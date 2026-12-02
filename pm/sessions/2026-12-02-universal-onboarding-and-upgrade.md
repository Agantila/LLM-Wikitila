# Session Note: Universal Onboarding, Second-Brain Transition & Upgrade Architecture

**Date:** 2026-12-02 · **Branch:** `feat/universal-onboarding-and-upgrade` · **Plan:** [2026-12-02-universal-onboarding-and-upgrade](../plans/2026-12-02-universal-onboarding-and-upgrade.md) · **ADR:** [ADR-020](../adr/ADR-020-universal-onboarding-and-upgrade.md) (`accepted`)

## Done

1. **Architecture & Docs Update (merged earlier in session via PR #12, `ae3a1fd`):**
   - Created `diagrams/architecture-overview.{html,svg,png}` (`diagram-design` skill, 3 zones, 9 nodes, cloud boundary stop bar) and synchronized `README.md`, `README.de.md`, and `docs/{architecture,authority-register,benefits,installation}.{en,de}.md` for `v0.7.0`.
   - Recorded English as the primary repository language going forward (`AGENTS.md` §6 and persistent memory); German is maintained only for existing `README.de.md` and `docs/*.de.md` files.
2. **Universal Onboarding, Second-Brain Transition & Upgrade System (`B-085`–`B-088`, ADR-020, approved `E1–E5`):**
   - **WP 1 (`wikitila.py`):** Added strictly read-only `inspect_ordner()` and `cmd_inspect()` (`wikitila.py --root <dir> inspect [--sample-limit 500] [--json]`, exit `0`), classifying `greenfield` / `second_brain_migration` / `wikitila_upgrade`, detecting `.obsidian/`, `.sbs/`, `raw/`/`archive/`/`inbox/`, sensitive-folder candidates (`ask_owner` only), bounded 4 KB frontmatter samples, Wikitila upgrade signals (`INDEX_FORMAT`, `options_changed`, `register_note_unused_count`, `.gitignore` gaps, legacy graph cache, `entry_block_status`), and structured `recommended_actions`. All text fields pass through `ausgabe_maskierung(cfg)`.
   - **WP 2 (`wikitila.py`):** Added non-blocking `doctor` hint `ENTRY_BLOCK_VERALTET` (`level="hinweis"`, exit `0`) and updated `cmd_init` printed next steps to current `v0.7.0+` commands.
   - **WP 3 (`skills/llm-wikitila/`):** Created `references/onboarding-and-upgrade.md` (modular 3-mode playbook) and `references/vault-entry-block.md` (canonical `v0.7.0+` target-vault contract); updated `SKILL.md` to start with `inspect --json`.
   - **WP 4 (`docs/agentic-setup.{en,de}.md`, `README.{md,de.md}`, `test_wikitila.py`):** Consolidated `§0` and `§0b` into one concise ~20-line Universal Bootstrap Prompt, updated `§8` vault entry block, and added 6 new unit tests (`TestInspectAndOnboarding`, `JSON_KEYS["inspect"]`, masking test coverage, and drift guardian `test_onboarding_und_entry_block_synchron`).
   - Updated `CHANGELOG.md` (`[Unreleased]`), `pm/adr/INDEX.md`, `pm/BACKLOG.md`, `pm/STATUS.md`, and `AGENTS.md`.

## Verification

- `bash tools/gates.sh`: all six gates green (`Ran 222 tests OK`, `ruff` F clean, demo build/catalog `R@10 1.00 / MRR 1.000`, `lint --all` 4/4 compliant, `LC_ALL=C` `Ran 222 tests OK`).

## Open / Next Session

- Branch `feat/universal-onboarding-and-upgrade` is uncommitted and awaits the owner's `"go"` (or publish instruction) for commit + PR to `main`.
- The two untracked `0.8.0` draft files (`pm/adr/ADR-018-mehrsprachige-suche-und-stoppwoerter.md`, `pm/plans/2026-12-02-mehrsprachigkeit.md`) remain untouched and must not be committed with this branch.

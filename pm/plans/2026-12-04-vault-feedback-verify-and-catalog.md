# Plan: Vault feedback — verify false positives, ignore comments, catalog coverage

**Date:** 2026-12-04 · **Backlog:** B-089, B-090, B-091, B-092, B-093 (+ note on B-015) · **Status:** ✅ (owner approved E1–E6 on 2026-12-04; implemented 2026-12-05) · **Branch:** `fix/vault-feedback-verify-and-catalog`

## Goal

The write-side evidence chain (`verify` → `preflight` → `triage`) and the acceptance chain (`validate_catalog.py --gate`) emit only signals an agent can act on:

1. `verify` no longer reports `quote_not_found` for **external** source names (`Quelle: DailyMed`) or for character-faithful quotes with **mixed quote characters** (`„…"` / `"…“`) — the two false-positive classes measured in the reference vault (handoff `/media/ssd990/ARBEIT_2026/llm-wikitila-upstream-uebergabe.md`, findings A and B). Genuine local evidence references keep full checking power (regression test).
2. `.graphifyignore` honors inline comments — the silent scope leak (259 instead of 241 files indexed in the reference vault) is closed (finding 5.1).
3. `kind=coverage` has **one** documented, enforced semantics; a coverage-only catalog can pass `--gate` (finding 5.2 plus the n=0 gate edge found during evaluation).
4. The **rejected** passage-reordering hypothesis and the measurement lessons (handoff §6, §7) are captured where the next session finds them (memory, B-015, validation docs) — no code.

**Acceptance:** the three handoff tests (adapted to repo helpers) fail on unpatched `main` and pass on the branch; all six gates (`tools/gates.sh`) green; docs DE+EN and the skill reference tell the same semantics as the code.

## Context

Trigger: after running the Universal Bootstrap Prompt (`docs/agentic-setup.de.md`, ADR-020) the reference vault produced the handoff above. All findings verified against `main` (`v0.7.1`, 225 tests OK) on synthetic mini-corpora in `/tmp`, never on a real vault (AGENTS.md §4):

| # | Finding | Evidence in code | Reproduced 2026-12-04 |
|---|---|---|---|
| A | `_extract_source_ref` treats an unresolved bare `Quelle:`/`Source:` token as a local source: `_resolve_target` returns `(None, ign=False)` → `verify_file` reports `quote_not_found` ("Zitat-Quelle nicht gefunden: DailyMed"), exit 1 | `wikitila_verify.py:23` (`_QUELLE_RE`), `:164-170`, `:347-349` | ✅ exit 1, `counts.quote_not_found == 1` |
| B | `_strip_outer_quotes` knows only matched pairs; mixed forms `„…"` / `"…“` keep their quotes and the character-wise source match fails | `wikitila_verify.py:178-188` | ✅ exit 1, `quote_not_found` despite identical wording |
| 5.1 | `load_ignore` skips full-line `#` comments only; `copilot/  # comment` becomes a literal pattern that never matches → silent scope leak | `wikitila.py:387-395` | ✅ build indexes 2 files instead of 1 |
| 5.2 | `kind=coverage`: docs say the file is "expected as an exclusion" (`docs/validation.de.md:22`, `docs/validation.en.md:22`, `skills/llm-wikitila/references/catalog-validation.md:28-29`); code and gate expect it **in** the index (`validate_catalog.py:284-290`, `:331-332`). Contradiction exists since the initial commit `2082a46`; invisible because the demo catalog has zero coverage cases | — | ✅ doc-conform catalog fails `--gate` |
| 5.2+ | Gate edge found during evaluation: with zero positiv/authority cases `recall.n == 0` → R@k = 0.00 → `--gate` additionally fails on recall (`validate_catalog.py:327-330`) | — | ✅ same repro |

Dependencies honored (AGENTS.md §3):

- **ADR-019** defines the verify contract: quote blocks "mit Quellenverweis auf eine **lokale Datei**" are checked; it already concedes false-alarm risk and routes missing references to a *hint*. Findings A/B are code falling short of that contract — the fix aligns code to ADR-019, it does not redefine it. The three-way distinction of reference forms and the path-shaped heuristic are new contract detail → **ADR-021**.
- **ADR-013** put Office files in scope: "expected to be absent (scope = Markdown)" is stale twice over → **ADR-022** (which direction is binding).
- **No `INDEX_FORMAT` bump (ADR-006), no `VERARBEITUNGSOPTIONEN` change (ADR-015):** `parse_doc`, `chunk_text`, `EX.normalize_text` and all index fields are untouched. Fixing B inside `normalize_text` instead of verify was rejected for exactly this reason (would change what `build` produces → format 6, search-side effects).
- **TestJsonContract:** JSON key sets of `verify`/`preflight`/`triage` are unchanged; `notes` (already a contract key) carries the new hints.
- **Single-source docs (ADR-020):** the catalog schema is documented in three places (`docs/validation.{de,en}.md`, `skills/llm-wikitila/references/catalog-validation.md`) — all three are fixed together or they drift again.
- The handoff's proposed GitHub issues/PRs are unnecessary: the owner is upstream; the fix lands here directly. After release, the vault-side handoff note gets a status pointer (owner step, § steps).

## Decision points (owner)

- **E1 — ADR-021, reference rule:** unresolved bare `Quelle:` tokens become external hints, **except** path-shaped tokens (contain `/` or `\`, or end with a configured `include_ext` extension) which stay violations (typo-catching). Recommended. Alternative: the handoff's simpler patch (every unresolved bare token = external hint — loses typo-catching for `Quelle: quelle/falsch.md`).
- **E2 — quote-character tolerance:** opener/closer character sets (superset of the current pairs, covers all mixed forms, simpler than 6×6 pair enumeration). Recommended. Alternative: handoff's minimal patch (+3 pairs).
- **E3 — ADR-022, coverage direction:** index-inclusion is binding; fix the three doc places; gate skips recall/MRR when no positiv/authority case exists; demo catalog gains one coverage case (closes the CI blind spot). Recommended. Alternative: flip code to exclusion semantics (rejected — contradicts day-one code, docstring and gate text; less useful since ADR-013).
- **E4 — `.graphifyignore` inline comments:** honor ` #…` as a comment (whitespace + `#` starts it). Recommended — the strict-gitignore alternative keeps the silent scope leak.
- **E5 — passage reordering (handoff §6):** confirm **not** implementing; capture measurement in memory + B-015. Recommended (measured: no gain, passage-full got worse).
- **E6 — measurement lessons (handoff §7.1–7.5):** document in `docs/validation.{de,en}.md` + `catalog-validation.md` + `config.example.toml` comment for `passage_widen`. Recommended.

## Steps

- [x] **AP 1 (B-089, ADR-021, E1):** `wikitila_verify.py` `_extract_source_ref` — Quelle branch: strip trailing sentence punctuation (`.`, `:`) from the token; unresolved + path-shaped → violation as today; unresolved + not path-shaped → return `(None, None)` (quote becomes `unattributed_quote` hint). Path-shaped = contains `/` or `\`, or suffix in `[corpus] include_ext` (case-insensitive).
- [x] **AP 2 (B-090, ADR-021, E2):** `_strip_outer_quotes` — strip while first char ∈ opener set `„ " « ‚ ' “` and last char ∈ closer set `“ " » ‘ ' ”` (paired forms keep working; mixed forms now covered).
- [x] **AP 3 (B-091, E4):** `wikitila.py` `load_ignore` — cut inline comments (` #…`) after stripping; `#` without preceding whitespace stays literal. Document the comment syntax in `docs/installation.{de,en}.md` (Ausschlussliste) and `docs/operations.{de,en}.md`.
- [x] **AP 4 (B-092, ADR-022, E3):** fix `docs/validation.de.md:22`, `docs/validation.en.md:22`, `skills/llm-wikitila/references/catalog-validation.md:28-29` to inclusion semantics (exclusion checks point to `manifest` / `.wikitila/source_manifest.json`); `validate_catalog.py` gate: recall/MRR criteria only when `recall.n > 0`; add one coverage case to `golden_catalog.example.jsonl` (new small `.csv` in `examples/demo-corpus`, lint-neutral) so CI exercises the level.
- [x] **AP 5 (B-093, E5/E6):** memory entry for the rejected reordering (done with this plan); B-015 note; doc additions for the lessons: `antwortstatus.abweichungen` lists deviations only; the sweep grid starts at 0.34 — cleaner cells may lie below (run a finer custom sweep); false abstentions are usually missing terms, not thresholds; `passage_widen = n` prepends neighbor chunks as context (`context: true`) and can displace the evidence from `passages[0]` (ADR-003) — `config.example.toml` comment + `docs/architecture.{de,en}.md`/`docs/operations.{de,en}.md` where `passage_widen` is documented.
- [x] **AP 6:** CHANGELOG `[Unreleased]` (incl. migration note: vaults whose ignore files carry inline comments will see scope shrink as `removed` on the next `build` — intended correction), BACKLOG/STATUS/session note, all six gates, candidate patch release `0.7.2` (no format bump); owner step afterwards: update the vault handoff note with the fix status.

## Tests

New tests in `test_wikitila.py` (synthetic corpora via `make`/`neues_verzeichnis`/`cli_utf8`, no network):

1. `Quelle: DailyMed, "…"` + blockquote → no `quote_not_found`, exit 0, hint `unattributed_quote` (handoff test A).
2. Mixed quotes `„…"` and `"…“` against a word-identical source → no `quote_not_found`, exit 0 (handoff test B, both subTests).
3. Regression: local source, wrong quote → still `quote_not_found`, exit 1 (handoff regression test — checking power is preserved).
4. New: `Quelle: quelle/falsch.md` (path-shaped, missing) → still violation; `Quelle: quelle/artikel.md.` (trailing period) resolves and checks.
5. New: `.graphifyignore` with `copilot/  # comment` excludes `copilot/` from the build; full-line comments unchanged; `foo#bar` stays a literal pattern.
6. New: `kind=coverage` — indexed expected file passes `--gate`; missing expected file fails; coverage-only catalog passes (n=0 gate fix).
7. Demo catalog with the new coverage case keeps `--gate` green (gate 4 of `tools/gates.sh`).

## Risks / rollback

- **R1:** vaults relying on a violation for bare-name typos (`Quelle: artikel` without extension) get a hint instead — accepted by design: local evidence references should be `[[wikilink]]` or `[text](path)`; the bare `Quelle:` form is honored for path-shaped tokens only (stated in ADR-021 + operations docs).
- **R2:** honoring inline comments shrinks scopes where comments were written — intended, but signaled: CHANGELOG migration note + `removed` count visible on the next `build`/`check`.
- **R3:** opener/closer sets are a superset of the old pairs — over-stripping cannot create a false *pass* (only edge punctuation is removed, never interior content; the existing `"…"` pair already had this property).
- **R4:** none of the changes touches index content, ranking, the answer contract, or the cloud boundary — rollback is a plain branch revert; no index rebuild beyond the normal incremental `removed` handling.

## Result (after completion)

Implemented 2026-12-05 on branch `fix/vault-feedback-verify-and-catalog`, locally committed (not pushed — push/PR on owner request only).

- **Code:** `wikitila_verify.py` (new helper `_looks_like_path(raw, cfg)`; `_extract_source_ref` with `cfg` argument, trailing-punctuation strip, three-form rule; three call sites in `verify_file` pass `cfg`; `_strip_outer_quotes` via sets `_QUOTE_OPEN`/`_QUOTE_CLOSE`), `wikitila.py` (`load_ignore` cuts inline comments via `re.split(r"\s+#", line, maxsplit=1)[0].strip()`), `validate_catalog.py` (`gate_kriterien` scores recall/MRR only at `rec["n"] > 0`).
- **Demo/catalog:** new `examples/demo-corpus/doku/kanal_budgets.csv`; `golden_catalog.example.jsonl` +1 coverage case (inserted before the Pinterest line).
- **Tests:** six new tests (4 verify cases in `TestSecondBrainAuditADR019`, ignore-comment case in `TestRelease050`, coverage-gate case in `TestMessung050`); two counter assertions adjusted 8 → 9. Suite: **231 tests OK (skipped=1)**, all six gates green via `tools/gates.sh` (ruff 0.17.6 clean; demo build 6 files; demo catalog `--gate` passed with R@10 1.00 / MRR 1.000; `lint --all` 4/4 conform; `LC_ALL=C` encoding gate OK).
- **Handoff repro rerun against the fix** (synthetic, `/tmp/wt-verify-fix`, never a real vault): finding A → no `quote_not_found`, all `counts` zero, hint `unattributed_quote` present; finding B → "OK — besteht die Belegprüfung", exit 0.
- **Docs:** `docs/validation.{de,en}.md` (coverage semantics + four measurement lessons), `skills/llm-wikitila/references/catalog-validation.md` (same correction + "Measurement pitfalls"), `docs/installation.{de,en}.md` and `docs/operations.{de,en}.md` (ignore inline comments; operations additionally states the ADR-021 three-form contract), `config.example.toml` (`passage_widen` warning), `CHANGELOG.md` `[Unreleased]` (three Fixed bullets incl. the ignore migration note).
- **PM:** BACKLOG B-089–B-093 moved to done (2026-12-05); ADR-021/022 accepted (E1–E2 / E3); memory entry `passage-reorder-term-coverage-rejected` + MEMORY.md line; B-015 note (rejected reordering).
- **Deviations from this plan:** none material. The `--split` test stays unchanged (the one new coverage case remains in the calibration side by construction); two existing counter assertions moved 8 → 9 because the demo catalog grew by one case.
- **Not verified:** nothing within scope — all gates and both handoff repro cases rerun green after the change.
- **Owner follow-ups:** update the vault handoff note with the fix status; run `build` + `verify --all` in the reference vault (inline-comment scope shrink may appear as `removed` — intended); release decision for `0.7.2` (`__version__` deliberately unchanged; release/tag is an owner step).

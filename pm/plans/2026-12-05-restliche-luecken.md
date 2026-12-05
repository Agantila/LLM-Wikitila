# Plan: Second vault handoff — the remaining gaps (ranking floor, scope match, passages, list questions, self-contamination, magic number)

**Date:** 2026-12-05 · **Backlog:** B-094, B-095, B-096, B-097, B-098, B-099 · **Status:** 🟡 (AP 1–7 implemented; E1/E2 decided 2026-12-05; the `passages[0]` rule follows the owner measurement) · **Branch:** `fix/restliche-luecken`

## Goal

After the second handoff (`/media/ssd990/ARBEIT_2026/llm-wikitila-feedback-restliche-luecken.md`, measured against pristine `v0.7.1` = `0d39758`):

1. The three **non-structural** findings are closed in this session: the boost scale is documented (finding 6), the list-question behavior is documented as intended (finding 4), and self-contamination of negative tests gets a deterministic report hint plus the documented check-corpus-first rule (finding 5).
2. The three **structural** findings (1 floor displacement, 2 context-free scope word match, 3 `passages[0]` selection) are captured as **ADR drafts with a measurement plan** — no ranking change without an owner decision and a measurement on the owner catalog (AGENTS.md §6: thresholds never chosen on the catalog they are measured on).

**Acceptance:** reproduction evidence for findings 1/2/6 recorded below; the report hint is covered by a new test; all six gates (`tools/gates.sh`) green; docs DE+EN and the skill reference tell the same story; the JSON key set of `validate_catalog.py` is unchanged (`test_json_und_text_zeigen_dieselben_zahlen` untouched).

## Context

Every finding was verified against the repo state on `main` (`v0.7.1`) — never on a real vault, synthetic corpora in `/tmp` only (AGENTS.md §4):

| # | Finding | Evidence in code | Reproduced 2026-12-05 |
|---|---|---|---|
| 1 | `confirmed_boost` acts as a **fixed floor** (`sc[canon] = max(sc.get(canon,0), floor)`, `wikitila.py:1347-1348`): any document whose text score is below `floor` loses to the canonical one regardless of fit | code + repro `/tmp/repro_boost.py` | ✅ at `boost=0` notizen top-1 (0.02439 > 0.01893); at `0.0175` the floor does not bind here (canonical text score 0.01893 > floor); at `0.05` the floor binds and displaces the better document — exactly the handoff's mechanism. Their 11/35 displaced at 0.05 is a misconfiguration symptom; the default sits ~1/(rrf_k+1) |
| 2 | Scope word match is **context-free**: a single question token hitting one word of the free-text `scope` lifts the canonical file (`wikitila.py:1343`, alias set built at `:198`; ADR-014 rule 2) | repro: `scope="Thema-Haltbarkeit und Lagerung"` | ✅ `Was ist die Haltbarkeit?` → canonical lifted with score 0.0175 and `why=['kanonisch (Thema im Register)']` — **zero text hits**; trace: `(Alias: haltbarkeit)`. Same for `Lagerung`. Confirmed exactly |
| 3 | `passages[0]` carries the full answer in only ~45 % of their positive cases; the answer sits in a **different section** of the right file in 8/32 cases | `wikitila.py:1384-1436` (primary_cid = best FTS chunk / value chunk) | matches B-015 (reordering measured & rejected 2026-12-04, memory `passage-reorder-term-coverage-rejected`) — design question, ADR-024 |
| 4 | List questions (`Welche X gibt es?`) top a navigation page; `cov = 0.0` although R@10 = 1.000 | metric semantics: term_coverage needs content, navigation pages hold links | **not a defect** — docs note only (their own conclusion) |
| 5 | Self-contamination: negative-test keywords written into indexed notes (`log.md`) flip `nicht_belegt` to `belegt` | signature: `ohne_signal` (belegt + no signal + full term coverage), `validate_catalog.py:297-301` | ✅ demo catalog negative cases keep `ohne_signal = []` (Pinterest has a signal via `top1_missing_terms`) — gate behavior unchanged. Their proposed `[scope] exclude_catalogs` is **rejected**: `.jsonl` is outside the default `include_ext`, and their incident came from `.md` notes, which the option would not cover; ignore lists already exclude test directories |
| 6 | `confirmed_boost` is a magic number | scale: `1/(rrf_k+r+1)` per list (`file_scores`, `wikitila.py:1070`); rank-1 contribution at `rrf_k=60` = 1/61 ≈ 0.0164 | ✅ default 0.0175 ≈ RRF top, unconfirmed floor 0.015 (`:1347`). Discrepancy in their table: `filename_boost` default is **0.004**, not 0.010 (they measured a vault config). Docs anchor exists partly (`docs/authority-register.de.md:63` "RRF-Spitze") but lacks the formula and the displacement warning |

Dependencies honored (AGENTS.md §3):

- **ADR-014** deliberately made `id`/`scope` word sets and `aliases` word **groups** (all words must hit). Finding 2 questions exactly that rule → ADR-023, owner decision.
- **ADR-005/ADR-008:** the answer gate stays signal-based; the report hint for finding 5 is an interpretation aid, not a new gate criterion (`ohne_signal` already fails `--gate` today).
- **B-010/B-015/B-016:** floor calibration (0.0175 vs 0.03) stays open with B-010; finding 3 continues B-015; finding 5 sharpens B-016's negative-FP analysis.
- **No `INDEX_FORMAT` / `VERARBEITUNGSOPTIONEN` change:** docs and report text only; JSON key sets unchanged.
- **Docs carry no fixed measurements** (AGENTS.md §6): the scale doc states the formula `1/(rrf_k+1)` and the mechanism, not vault numbers.

## Decision points (owner)

- **E1 — ADR-023 direction (findings 1+2):** **decided 2026-12-05: (a) keep the floor, no variant measurement.** The scale is documented; the scope word match (ADR-014 rule 2) stays binding; the group-match variant stays a documented, unmeasured option. Rejected alternatives: (b) relative/multiplicative boost (unmeasured hypothesis, handoff admits), (c) immediate scope semantics change without measurement (B-010's 6/6 register utility relies on the word match).
- **E2 — ADR-024 direction (finding 3):** **decided 2026-12-05: (a) measurement first.** The three metrics (Belegquote, Deckungsgrad, Stabilität) are implemented in `validate_catalog.py`; the rule follows the owner measurement on the own catalog. Rejected alternatives: (b) implement a heading-match preference now (unmeasured — repeats the rejected reordering mistake), (c) defer entirely and rely on `passage_widen` (the gap stays at ~33 % at the reference vault).

## Steps

- [x] **AP 1 (B-098, finding 6, docs):** `docs/authority-register.de.md`/`.en.md` — extend the `confirmed_boost` paragraph: RRF formula `1/(rrf_k + Rang + 1)`, default ≈ RRF top at `rrf_k = 60`, unconfirmed floor 0.015, warning that values above the RRF top routinely displace documents whose text score sits between; `config.example.toml` comment carries the anchor.
- [x] **AP 2 (B-097, finding 4, docs):** `docs/validation.de.md`/`.en.md` — metric-limits note: `term_coverage`/`cov` is structurally unsatisfiable for navigation/list pages (links, no content); a navigation Top-1 on a list question is correct, its links are the evidence; do not gate list-carrier cases on `cov`. Same pointer in `skills/llm-wikitila/references/catalog-validation.md`; `docs/operations.de.md`/`.en.md` search-behavior note.
- [x] **AP 3 (B-096, finding 5):** `validate_catalog.py` prints the `ohne_signal` list with an interpretive hint (full term coverage + no signal + `belegt` = the keywords are in the corpus — check the corpus for self-contamination before touching thresholds); `docs/validation.de.md`/`.en.md` extend the existing contamination lesson with the check-corpus-first rule and the note that catalogs (`.jsonl`) are outside the default scope and ignore lists exclude test directories; `catalog-validation.md` mirrors it; new test in `TestMessung050` (contamination-shaped negative case → hint printed, gate fails as before).
- [x] **AP 4 (B-094/B-095, findings 1+2):** ADR-023 draft (status proposed) — mechanism, both reproduced defects, the rejected fix variants (handoff B.9: additive and floor-only-without-competition both measured worse), the design tension (lift without text hit vs. no displacement of better hits), alternatives and a measurement plan.
- [x] **AP 5 (B-099, finding 3):** ADR-024 draft (status proposed) — decision space (heading-match signal, chunking change, `passage_widen` default), the three required metrics, cross-reference to B-015 and the rejected reordering memory.
- [x] **AP 6:** BACKLOG B-094–B-099, `pm/adr/INDEX.md`, memory entry for the floor mechanism, CHANGELOG `[Unreleased]`, gates, STATUS, session note.
- [x] **AP 7 (B-099, ADR-024 accepted, E2):** `validate_catalog.py` reports Belegquote (`passagen.top1_passage`, full first passage), Deckungsgrad (`top1_deckung`, `deckung_unter_1`) and Stabilität (`knapp`, two best BM25 chunks of the top-1 file closer than `KNAPP_SCHWELLE = 0.05`) for every positive/authority case with a `passage` assertion; text report lists the near-tie cases; JSON top-level keys and gate criteria unchanged; new test `test_adr024_messgroessen_fuer_passages0` (demo catalog fields + synthetic near-tie case); docs `validation.{de,en}.md` and the skill reference describe the three metrics.

## Tests

New test in `test_wikitila.py` (`TestMessung050`), synthetic corpus, no network:

1. Negative case whose keywords are fully present in an indexed note (contamination-shaped) → report prints the `ohne_signal` list with the self-contamination hint; `--gate` still fails on the existing criterion; JSON key set unchanged (existing contract test untouched).
2. Control: demo catalog keeps `ohne_signal = []` and the report does not print the hint (gate 4 green).

## Risks / rollback

- **R1:** the report hint must not alter JSON keys or gate criteria — text-report only; the demo catalog assertion (`ohne_signal = []`) guards against accidental behavior change.
- **R2:** docs numbers rule — the scale doc uses the formula and defaults, no vault measurements.
- **R3:** ADR-023/024 land as **proposed**; no ranking behavior changes in this session — rollback is a plain revert.

## Result (after completion)

Implemented 2026-12-05 (AP 1–3 docs/report + ADR drafts AP 4–5) on branch `fix/restliche-luecken`, local commit, no push.

- **Reproduced (synthetic `/tmp/repro_boost.py`, never a real vault):** finding 1 — at `confirmed_boost = 0` the better document ranks first (0.02439 vs 0.01893); at the default 0.0175 the floor does not bind in this corpus (the canonical text score already exceeds it); at 0.05 the floor binds and displaces the better document (exactly the handoff's mechanism). Finding 2 — `Was ist die Haltbarkeit?` and `Lagerung wie lange?` lift the canonical file with **zero text hits** (`why=['kanonisch (Thema im Register)']`, trace `Alias: haltbarkeit` / `lagerung`); the topic question (`Wie ist das Thema stabil?`) correctly ranks the canonical file. Finding 6 — RRF scale confirmed in code (`file_scores`: `1/(k + r + 1)` per list).
- **Docs (AP 1, AP 2):** boost scale in `docs/authority-register.{de,en}.md` and `config.example.toml`; list-question/navigation semantics in `docs/operations.{de,en}.md`, `docs/validation.{de,en}.md` and `skills/llm-wikitila/references/catalog-validation.md`.
- **Code + test (AP 3):** `validate_catalog.py` prints the `ohne_signal` cases (no abstention signal, full term coverage, `belegt`) with the hint "check the corpus first, thresholds second"; JSON keys and gate criteria unchanged; new test `test_ohne_signal_meldet_selbstverschleppung` (plus control: the demo catalog prints no hint).
- **ADRs (AP 4, AP 5):** ADR-023 and ADR-024 — both **accepted on 2026-12-05** (E1: keep the floor, scope word match stays, no variant measurement; E2: measurement first). No ranking code changed.
- **ADR-024 metrics (AP 7):** `validate_catalog.py` now reports `passagen.top1_passage` (Belegquote), `top1_deckung` + `deckung_unter_1` (Deckungsgrad) and `knapp` (Stabilität, near-tie threshold 5 % relative BM25 distance of the top-1 file's two best chunks); text report lists the near-tie cases; new test `test_adr024_messgroessen_fuer_passages0` (demo catalog fields + synthetic near-tie corpus); docs `validation.{de,en}.md` and the skill reference describe the metrics.
- **Gates:** **232 tests OK (skipped=1)**; all six gates green via `tools/gates.sh` (run after the final change).
- **Deviations from this plan:** the handoff's tool-side proposal for finding 5 (`[scope] exclude_catalogs`) was rejected in evaluation — `.jsonl` is outside the default `include_ext`, the incident came from `.md` notes, and ignore lists already provide the exclusion; the report hint plus the documented rule address the actual failure mode. Two figures in the handoff differ from the repo defaults: `filename_boost` is 0.004 (not 0.010) and `abstain_max_coverage` is 0.5 (0.34 is only the sweep-grid start) — noted, nothing changed.
- **Not verified / open:** the three ADR-024 metrics are verified on the demo catalog and a synthetic near-tie corpus only — the owner measurement on the own catalog (calibration/holdout split per AGENTS.md §6) decides the `passages[0]` rule afterwards. Release `0.7.2` remains an owner step (`__version__` unchanged).

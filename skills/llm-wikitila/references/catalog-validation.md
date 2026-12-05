# Catalog validation with LLM-Wikitila

The unit of acceptance is the **evidence-backed statement**, not the found file. File recall
alone is not enough as proof of trust.

## Five levels, one measurement tool

`validate_catalog.py` measures an extended catalog on five levels:

1. **File recall** — is the expected file among the top-k?
2. **Passage presence** — does the top-1 result (full passages) carry the answer-bearing
   evidence (field `passage` = list of exact substrings)? For `passages[0]` (ADR-003) three
   metrics come with ADR-024: `top1_passage` (keyword in the full first passage, not only
   the snippet), `top1_deckung` (mean share of question terms occurring as words in `passages[0]`, stem prefix as in search) and `knapp`
   (cases whose two best BM25 chunks of the top-1 file differ by < 5 % — a rule could switch
   `passages[0]` without a real relevance difference).
3. **Coverage** — are the expected files actually indexed (guard against silent scope loss)?
4. **Negatives** — does the search give an abstention signal when knowledge is missing?
5. **Answer status** — does the search return the status expected in the field `answer`?

## Catalog schema (JSONL, one question per line)

```json
{"q":"…", "type":"stichwort|paraphrase|aktueller-stand",
 "kind":"positiv|authority|coverage|negativ",
 "expect":["relative/path.md"], "passage":["exact","substring"],
 "answer":"belegt|widerspruechlich|belegt_gueltigkeit_unbestaetigt|nicht_belegt"}
```

- `kind=authority`: the expected file is the **currently valid** source; `passage`
  carries the current value. Failure = freshness/supersession problem.
- `kind=coverage`: `expect` points to a file that must be **in** the index (e.g. an
  important Office file since ADR-013) — a missing one fails the gate (ADR-022).
  Deliberate exclusions are reviewed with `wikitila.py manifest`
  (`.wikitila/source_manifest.json` lists them by type, ignore, hidden and size).
- `kind=negativ`: `expect` empty, `answer=nicht_belegt`. With default configuration a
  non-empty top-1 hit is still reported as `belegt` (ADR-005): the signals
  `unmatched_terms`/`top1_missing_terms`/`term_coverage` are the basis for the agent's
  abstention.
- Every case needs at least one search term (empty or stop-word-only questions are a catalog error, exit 2).

## Invocation

```bash
cd <target-folder>
python3 <path>/validate_catalog.py --root . --catalog golden_catalog.jsonl [options]
```

| Option | Purpose |
|---|---|
| `--gate` | exit 1 when an acceptance criterion is violated (CI); `--json` then carries `gate` with `bestanden` and `verletzt` |
| `--min-r10 X` | lower bound for file recall@k (default 1.00: every case must hit) |
| `--min-mrr X` | lower bound for MRR (default: no check) |
| `--explain` | classify every missed case or case not on rank 1: `nicht_im_index`, `vokabular`, `fenster`, `ranking` — each class points to a different lever |
| `--json` | all values as one object |
| `--sweep-gate` | grid for the opt-in answer gate rule (ADR-008) on this catalog: caught negatives / false abstentions per cell, for three rule variants |
| `--split --out-dir DIR [--holdout 0.2] [--seed 20261130]` | split the catalog deterministically and stratified by kind into `*.kalibrierung.jsonl` and `*.holdout.jsonl` (needs no index) |

## Procedure: targets belong to the vault

1. Author the catalog (~50 cases), then `--split` it.
2. First measurement on the **calibration** part = the vault’s baseline. Record the targets and pass them to the gate (`--min-r10`, `--min-mrr`).
3. `--explain` on missed cases, follow up by class (scope, synonyms/register alias, headings, ranking).
4. Any ranking change: measure on calibration **and** holdout, never on the demo corpus alone.
5. Answer gate rule: `--sweep-gate` on calibration, confirm the chosen cell on holdout (0 false abstentions on positiv/authority), only then set `[rank] abstain_min_len` / `abstain_max_coverage`.

## Measurement pitfalls (learned on real vaults)

- `antwortstatus.abweichungen` (in `--json`) lists **deviations only** — expected
  negative cases (`nicht_belegt`) do not appear there. For abstention counts, read
  `answer_status` per case from `wikitila.py search … --json` and hold it against the catalog.
- The `--sweep-gate` coverage grid starts at 0.34; a cell without false abstentions may
  lie below it. If no clean cell shows up, run a finer custom sweep before loosening anything.
- False abstentions on positiv/authority are usually **missing terms** in the corpus
  (compounds), not a threshold problem: add the term at the canonical place, not a looser gate.
- `passage_widen` (opt-in) prepends neighbour chunks as context (`context: true`): the
  “evidence anywhere in the passages” share rises, while `passages[0]` — *the* evidence per
  ADR-003 — can become a context chunk. Evaluate both numbers, not only the aggregate. The evidence
  is the passage the hit's `heading`/`snippet` belong to — with widening up to three hit chunks appear
  in document order, so not necessarily the first without `context: true`; the ADR-024 metrics measure
  that passage, so they are comparable with and without widening.
- `term_coverage` is meaningless for navigation pages (links, no content): `cov = 0` on a
  list question is a metric property, not a ranking error. A navigation Top-1 is the right
  answer to “which pages exist for X?” — its links are the evidence.
- Negative-test keywords written into an indexed note become part of the corpus and break
  lexical abstention for those cases. Catalog files (`*.jsonl`) are outside the default
  scope already; keep test notes outside the scope or excluded via `.graphifyignore`.
  `validate_catalog.py` flags the contamination shape (“no abstention signal”, full term
  coverage) — check the corpus for the keyword first, thresholds second.

## Reference values (historical, owner vault, 50 cases)

| Level | Result |
|---|---|
| File recall (positive+authority, n=36) | R@10 1.00, MRR 0.785 |
| Passage presence (top-1, full passages) | 45% |
| Abstention signal (negatives) | 8/8 |

These values come from a time of one target for all vaults. Current measurements per vault: `pm/STATUS.md`.

## Rules when extending

- The catalog is the acceptance test and grows with new insights.
- Add new cases only with verified, exact paths and passage substrings; add them to the calibration part, keep the holdout untouched.
- File recall is not proof of answer quality — measure passages and status separately.

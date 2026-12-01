# Catalog validation with LLM-Wikitila

The unit of acceptance is the **evidence-backed statement**, not the found file. File recall
alone is not enough as proof of trust.

## Five levels, one measurement tool

`validate_catalog.py` measures an extended catalog on five levels:

1. **File recall** — is the expected file among the top-k?
2. **Passage presence** — does the top-1 result (full passages) carry the answer-bearing
   evidence (field `passage` = list of exact substrings)?
3. **Coverage** — are expected files indexed, are non-Markdown files listed as exclusions?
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
- `kind=coverage`: `expect` points to a non-Markdown file. It is expected to be absent
  from the index (scope = Markdown) — the finding documents the exclusion.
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

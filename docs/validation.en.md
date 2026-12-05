# Validation (English)

Acceptance runs on a **self-authored question catalog** (JSONL), measured with `validate_catalog.py` on five levels. A separate external golden set is not required — the catalog is the acceptance test and grows with new insights.

## Catalog schema (one question per line)

```json
{"q":"What is the current price?","type":"aktueller-stand","kind":"authority",
 "expect":["docs/prices_current.md"],"passage":["549"],"answer":"belegt"}
```

| Field | Meaning |
|---|---|
| `q` | the question |
| `type` | kind of question: `stichwort` · `paraphrase` · `aktueller-stand` · `frontmatter` (the answer is reachable only through `status`/`description`). A missing or empty field is allowed; any other value is a warning with the line number (`unbekannte_typen` in `--json`) — the case is measured but mislabelled |
| `kind` | `positiv` · `authority` · `coverage` · `negativ` |
| `expect` | expected answer files (paths relative to the folder) |
| `passage` | exact substrings that must appear in the returned passage |
| `answer` | expected status: `belegt` · `widersprüchlich` (ASCII `widerspruechlich` also accepted) · `belegt_gueltigkeit_unbestaetigt` · `nicht_belegt`. For `kind=authority` with a superseded version in the results, `widersprüchlich` is correct (both values, resolution visible) |

- `kind=authority`: `expect` is the **currently valid** source, `passage` carries the current value.
- `kind=coverage`: `expect` points to a file that must be **in** the index (e.g. an important Office file since ADR-013) — a missing one fails the gate (guard against silent scope loss through ignore rules, hidden folders, type filters or size limits). Deliberate exclusions are checked with `wikitila.py manifest` (`.wikitila/source_manifest.json` lists them by type, ignore, hidden and size).
- `kind=negativ`: `expect` empty, `answer=nicht_belegt`.

## Measurement

```bash
python3 validate_catalog.py --root . --catalog golden_catalog.jsonl [--gate]
```

Levels:

1. **File recall** — is an expected file among the top-k? (R@1/R@3/R@5/R@10, MRR, latency)
2. **Passage presence** — does the top-1 result (full passages) carry the answer-bearing evidence? For `passages[0]` — the evidence an agent relies on (ADR-003) — three metrics were added with ADR-024: **Belegquote** (`top1_passage`: a `passage` keyword occurs in the **full first passage**, not only in the 260-character snippet), **Deckungsgrad** (`top1_deckung`: mean share of the question's terms that occur as words in `passages[0]` — same stem-prefix rule as search, substrings do not count — plus `deckung_unter_1`) and **Stabilität** (`knapp`: cases where the two best BM25 chunks of the top-1 file differ by less than 5 % — a different selection rule could switch `passages[0]` without any real relevance difference). They measure the evidence passage — the passage the hit's `heading` and `snippet` belong to, i.e. `passages[0]` by default — with the same exact-substring rule as the other passage numbers (case counts), so `passage_widen` cannot distort the selection being measured. They are the basis for deciding a `passages[0]` selection rule on your own catalog; reordering by term coverage stays rejected.
3. **Coverage & negatives** — are the expected files indexed (guard against silent scope loss)? Does the search abstain when knowledge is missing (abstention signal)?
4. **Answer status** — does the search return the status expected in the `answer` field?

**`--gate` (CI, acceptance):** exit 1 if a positiv/authority case is not among the top-k, a coverage file is missing, a positiv/authority case returns a different answer status, or a negative case has **no** abstention signal. Negative cases still returning a hit is not a gate criterion: the answer gate remains a signal and the agent makes the abstention decision (ADR-005). A malformed catalog (not JSON, required field missing, unknown `kind`) exits with code 2 and the line number.

`wikitila.py eval golden.jsonl` measures file recall only and skips cases without `expect` (negative cases); use `validate_catalog.py` for all levels.

Additionally, `validate_catalog.py` measures the **coverage grade** (`term_coverage < 1.0`) for `kind=negativ`. The same grade is returned by search, and a cheap pre-flight checks it without ranking:

```bash
python3 wikitila.py --root . coverage "What safe zones apply to Pinterest ads?"
# -> Term coverage: 0.60 · Not co-located: pinterest
```

The grade is deterministic (co-location of query terms in the same chunk) and does not replace semantics — it makes the agent's abstention verifiable.

## Targets belong to the vault

So far the same held for every vault: every positiv/authority case must be among the top-k, otherwise the gate fails. On a large vault that is not tenable (partner installation: R@10 0.97 and 0.89, MRR 0.65 and 0.62) — there the gate was unusable. Since 0.5.0 the lower bound belongs to the vault:

```bash
python3 validate_catalog.py --root . --catalog golden_catalog.jsonl --gate --min-r10 0.95 --min-mrr 0.70
```

- `--min-r10 X` (default 1.00): file recall@k must reach X.
- `--min-mrr X` (default: no check): MRR must reach X.
- The way: the first measurement is the vault’s baseline. Record the targets (in the catalog folder or the vault’s documentation) and measure every change against the baseline, not against one fixed number for all vaults.
- `--json` returns all values as one object (with `--gate` also `gate` with `bestanden` and `verletzt`; plus `unbekannte_typen`, the list of cases with an unknown `type`), for trends and automation.

## Splitting the catalog: calibration and holdout

Thresholds and targets chosen on the same catalog they are measured on say nothing about the effect. That is how the thresholds in the partner installation came about: 4 of 10 negative cases caught, 0 false abstentions — an upper bound, not proof. Therefore split:

```bash
python3 validate_catalog.py --catalog golden_catalog.jsonl --split --out-dir catalog/ [--holdout 0.2] [--seed 20261130]
# -> catalog/golden_catalog.kalibrierung.jsonl and catalog/golden_catalog.holdout.jsonl
```

Deterministic (seed), stratified by `kind`: every kind with at least two cases is represented in the holdout, otherwise its single case stays in the calibration. Union and order are preserved, nothing is lost or duplicated. Choose on the calibration part, only confirm on the holdout — a holdout that has been turned on is no longer one.

## Explaining missed cases

`--explain` classifies every case that is missed or does not land on rank 1. A different lever per class:

| Class | Meaning | Lever |
|---|---|---|
| `nicht_im_index` | none of the expected files is indexed | scope, ignore file, path |
| `vokabular` | no section of the file matches the question: the literal terms are missing (which ones is shown) | synonyms, register alias, compounds, headings |
| `fenster` | the file matches the question, but none of its sections is among the best 60 | BM25 weights, window, chunking |
| `ranking` | inside the window, other files come first | register, file name, graph booster |

It also shows the BM25 rank of the file’s best section. Explain first, then choose a lever, then measure on calibration and holdout — never accept ranking changes on the demo corpus alone.

## Calibrating the answer gate

The answer gate rule (ADR-008) is opt-in. `--sweep-gate` measures a grid for three rule variants on a catalog and gives per cell how many negative cases are caught and how many positiv/authority cases are wrongly rejected:

```bash
python3 validate_catalog.py --root . --catalog golden_catalog.kalibrierung.jsonl --sweep-gate
```

- **R1** — the rule in the search path: unknown term from length L, coverage below C.
- **R2** — *unexplained* foreign term: the lexicon of the index (read temporarily via `fts5vocab`, the index file stays unchanged) knows neither a neighbour nor a split into two known parts. This separates „Börsenkurs“ (foreign) from a paraphrase like „Werbespruch“ instead of „Slogan“.
- **R3** — share of known terms missing from the top-1 result (from two known terms).

The sweep makes the same decision as the rule in the search path; a test holds both equal. Defaults become only cells without false abstention, and only after confirmation on the holdout. Until then the default stays off, and agents read `unmatched_terms` and `term_coverage`.

## Reference measurement and reproducibility

Fixed measurement values of a private vault (recall, MRR, latency, passage share, test count at the time) do not belong in this document: they hold only for the corpus, the catalog and the code of the moment and age with every run. The current state of the **tool chain** is in the CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml), demo corpus), the state of the **owner catalog** in `pm/STATUS.md`. What remains are the lessons from the measurements:

- **Targets belong to the vault.** The first measurement is the baseline; `--min-r10` and `--min-mrr` check it. A gate of "every case must hit" was unusable on a large vault.
- **Recall is not answer quality.** A high file hit rate went along with a low passage presence — that is why `validate_catalog.py` measures both separately.
- **MRR stayed below the self-set target.** It is the most sensitive value for ranking changes and the open item B-010 in the backlog (`pm/BACKLOG.md`); `--explain` says per case which lever helps.
- **`antwortstatus.abweichungen` lists deviations only.** Expected negative cases (`nicht_belegt`) do not appear there — for abstention counts, read `answer_status` per case from `search --json` and hold it against the catalog.
- **The sweep grid starts at 0.34 coverage.** A cell without false abstentions may lie below — run a finer custom sweep before loosening thresholds.
- **False abstentions are usually missing terms, not a threshold question.** In a real vault they disappeared after the missing compounds were added at the canonical place — without a threshold change.
- **`passage_widen` displaces the evidence from `passages[0]`.** Context chunks are prepended to the hit (`context: true`): "evidence anywhere" rises, while `passages[0]` — the evidence per ADR-003 — can become a context chunk. Read both numbers separately. Agents then cite the passage the hit's `heading` and `snippet` belong to — with widening, up to three hit chunks appear in document order, so it is not necessarily the first passage without `context: true` — and the ADR-024 metrics evaluate that same passage.
- **`term_coverage` is meaningless for navigation pages.** An index/navigation page holds links, not content — `cov = 0` on a list question is a property of the metric, not a ranking error. The navigation Top-1 is the right answer to "which pages exist for X?"; its links are the evidence. Do not judge catalog cases that expect a list by `cov`.
- **Reference values from a private vault cannot be re-measured from the repo.** The tool chain itself can be checked with the demo corpus (also runs in CI):

```bash
python3 wikitila.py --root examples/demo-corpus build
python3 validate_catalog.py --root examples/demo-corpus --catalog golden_catalog.example.jsonl --gate
python3 wikitila.py --root examples/demo-corpus lint --all      # demo corpus meets the write contract
```

The example catalog contains every kind of question and one negative case that still yields `belegt` with the default configuration (ADR-005: the gate stays signal-based). The keywords of the negative cases do not occur in the demo corpus — a test holds that.

## Measurement limits (honest)

- A self-authored catalog is biased by question selection and known content; it grows with new insights.
- Near-topic negatives ("safe zones for Pinterest") cannot be rejected lexically without semantics — their keywords often exist in the corpus themselves, and models measured worse. The signals `unmatched_terms`/`top1_missing_terms` give the agent the discriminator; the agent makes the abstention.
- File recall is **not** proof of answer quality — passage and status are measured separately.
- If you write negative-test keywords ("Pinterest", "Snapchat" …) into an indexed measurement doc, they are "present" in the corpus from then on, and lexical abstention can no longer detect them as missing. The test-case stock belongs outside the search scope or in an excluded folder: catalog files (`*.jsonl`) are already outside the default scope, and your own test notes are excluded via the ignore list (`.graphifyignore`, see [operations](operations.en.md)). **Rule of thumb:** if a negative case returns `belegt`, first check the corpus for the keyword (`validate_catalog.py` reports such cases under "no abstention signal" with full term coverage) and only then touch thresholds — check corpus → then thresholds.

# Authority Register (English)

The register answers **"which file is authoritative for this topic"** and **"is it still valid"**. File: `authority_register.json` in the target folder. Without a register entry there is no canonical effect — the search only returns BM25 relevance.

## Schema (per entry)

| Field | Meaning | Required |
|---|---|---|
| `id` | stable key; its words act as search aliases (ADR-014) | yes |
| `scope` | Topic/term covered by the entry; its words act as search aliases (ADR-014) | yes |
| `canonical` | authoritative file (path relative to the target folder) | yes |
| `authority` | `canonical` · `working` · `reference` | yes |
| `owner` | human responsible | yes |
| `verified_at` | last human confirmation (ISO date) | yes |
| `stale_after` | review date for time-dependent facts (`YYYY-MM-DD`); once expired on top-1, `search` enforces `answer_status = "belegt_gueltigkeit_unbestaetigt"` (ADR-019) | if time-dependent |
| `supersedes` | superseded files (list) | if any |
| `superseded_by` | successor (path) | if any |
| `status` | frontmatter `status` of the canonical file | informational |
| `authority_confirmed` | `true` = owner confirmed; `false` = proposal | yes |
| `value` | substrings of the canonical value (to find the answer-bearing passage); compact values like "549/899/1.199" are split into atoms | recommended on supersession |
| `aliases` | list of words or word groups that lift the canonical file when the question contains them (ADR-014): a word matches on its own, a word group only when complete | recommended |
| `note` | evidence, value, rationale — does **not** act as a search alias (ADR-014) | recommended |

## Example

```json
{
  "id": "product-prices",
  "scope": "Prices of the product line",
  "canonical": "docs/prices_current.md",
  "authority": "canonical",
  "owner": "Jane Doe",
  "verified_at": "2026-01-15",
  "stale_after": "2026-12-31",
  "supersedes": ["docs/prices_old.md"],
  "superseded_by": null,
  "status": "accepted",
  "authority_confirmed": true,
  "value": ["549"],
  "aliases": ["prices", "terms", "price list"],
  "note": "Currently 549 EUR; old version superseded."
}
```

**Effect:** Queries that hit `prices_old.md` are redirected to `prices_current.md` ("überholt durch"), the successor gets `kanonisch` and the passage containing `549`. When a query matches a register topic, the canonical file is surfaced — this resolves terminology mismatches ("search architecture" vs. a file named "search layer").

## Search aliases: word matches (ADR-014)

The canonical file is lifted when the question contains a **whole word** from `id`, `scope` or `aliases` of the entry — normalised like the search (lower case; hyphens and underscores separate words: `product-prices` yields `product` and `prices`). A word group in `aliases` ("Bai Jamjuree font") matches only when **all** its words occur in the question. The levers are `kanonisch (Thema im Register)` in `why` and `Register-Thema: <file> (Alias: <words>)` in `trace.authority`.

**What no longer takes effect since 0.7.0:** `note` (evidence and reasoning, not a search surface) and substrings — `proj` no longer matches "project", `cost` no longer matches "cost breakdown". Before, a word found only in `note`, or a hit inside a part of another word, lifted the canonical file **without any text hit**, and `nicht_belegt` turned into `belegt`. `doctor` reports with `REGISTER_NOTE_OHNE_WIRKUNG` which words from `note` used to take effect; if one should, it belongs in `aliases`.

Configuration in `wikitila.toml`:

```toml
[authority]
alias_fields = ["id", "scope", "aliases"]  # register fields with alias effect; note only explicitly
alias_match = "wort"                       # "teilstring" = behaviour before 0.7.0, for comparison runs and as a way back
```

**Moving from 0.6.0:** Ranking and answer status can change — questions that were `belegt` only through `note` or a substring are now correctly `nicht_belegt`. Measure on your own catalog before releasing (`validate_catalog.py`), with and without `alias_match = "teilstring"`: the difference is exactly the cases that used to count as evidenced without a text hit. `aliases` is new: maintain entries where a topic is searched with other words than those in `scope`.

**Confirmed entries lift more (`confirmed_boost`).** An entry with `authority_confirmed: true` lifts the canonical file to the level of the RRF top when the topic matches; unconfirmed ones (proposals) stay at the ordering floor value (0.015). The value (0.0175) is **not calibrated on a catalog**: check on your own catalog with `--explain` whether confirmed topics land on rank 1 before treating it as given.

**The boost scale.** The file score is the sum of RRF contributions `1/(rrf_k + rank + 1)` per result list; rank 1 at the default `rrf_k = 60` contributes `1/61 ≈ 0.0164`. The lift works as a **floor**: on a topic match the canonical file scores at least `confirmed_boost` — a value **above** the RRF top routinely displaces files whose text score sits between the RRF top and the boost (caution: a value like 0.05 is roughly three times the top). A value **below** the top only lifts files without any text hit. Before raising the value, check on your own catalog which Top-1 files it displaces (`--explain`), and choose the threshold with calibration/holdout ([validation](validation.en.md)).

## Validation on load

The register is validated on load. Unreadable JSON, a missing `entries` list, entries without `canonical`, a `stale_after` not in `YYYY-MM-DD`, a `supersedes` that is not a list, or an `aliases` that is neither text nor a list of texts produce a `Hinweis` in `search` (field `warnings`) and `status`. Invalid entries or fields are skipped; search continues. A silently ignored register no longer exists.

## Agent rules

1. Before any reliable answer on a register topic, read the entry and use the `canonical` file as the source.
2. Never present a superseded file as the current state.
3. `stale_after` exceeded or `status: proposed` without confirmation → `search` enforces `belegt_gueltigkeit_unbestaetigt` ("evidence found, current validity not confirmed"); never report as unconditionally valid.
4. `authority_confirmed: false` → proposal, no canonical effect.
5. Conflict found → name both values with sources and add a proposal to the register.

## Learning and update procedure

1. **Recognize:** a recurring, decision-relevant question with several sources or no canonical source; or a conflict/outdated state is noticed.
2. **Propose:** add an entry with `authority_confirmed: false` and a `note` with evidence.
3. **Confirm:** **only the human owner** sets `authority_confirmed: true`, fills `verified_at`, and decides `authority`, `canonical`, `supersedes`.
4. **Resolve:** also update the file frontmatter (`supersedes`/`superseded_by`).
5. **Review:** run `wikitila.py --root . triage` to list all expired `stale_after` dates, unconfirmed proposals, and open verification findings in one human decision queue; remove dead `canonical` paths.

# ADR-021: Verify treats external source names as hints, not violations — and quote-character tolerance

**Status:** accepted (2026-12-04, E1–E2; plan `pm/plans/2026-12-04-vault-feedback-verify-and-catalog.md`) · **Date:** 2026-12-04 · **Reference:** B-089, B-090, ADR-019

## Context

ADR-019 defines the verify contract: quote blocks "mit Quellenverweis auf eine **lokale Datei**" are checked character-wise against the original; quotes *without* a local reference get a hint (`unattributed_quote`), and the ADR already concedes false-alarm risk as the reason for that split. The first productive run of the write gate in the reference vault (2026-12-04, handoff findings A and B) showed two places where the code falls short of this contract, both reproduced on `v0.7.1` with synthetic corpora:

1. **External source names become violations.** `_extract_source_ref` (`wikitila_verify.py:164-170`) treats *any* bare `Quelle:`/`Source:` token as a local reference. A token that resolves to nothing (`Quelle: DailyMed`, or a mid-sentence `…derselben Quelle: Ölsäure 39–60 %…` — `_QUELLE_RE` also fires inside prose) is reported as `quote_not_found` ("Zitat-Quelle nicht gefunden"), exit 1. A database or manufacturer name is not a local file and, per ADR-019, should never have been treated as one.
2. **Mixed quote characters defeat the character-wise match.** `_strip_outer_quotes` (`wikitila_verify.py:178-188`) knows only matched pairs (`„…“`, `"…"`, `»…«`, `‚…‘`, `'…'`, `“…"`). Quotes copied from PDFs or web pages often arrive mixed (`„…"`, `"…“`); the unstripped characters then fail the source comparison even though the wording is identical → `quote_not_found`.

Impact: `preflight` rejects legitimate notes (`status: reject`, exit 1) or — worse — agents learn to ignore `verify` exit codes altogether. Both outcomes erode the evidence contract, which is the tool's core purpose.

## Decision

1. **Three reference forms, three behaviors.** In `_extract_source_ref`:
   - `[[wikilink]]` and `[text](path)` — local evidence references, resolved and checked as today (unresolvable targets keep producing `broken_link` / `quote_not_found`).
   - Bare `Quelle:`/`Source:` tokens that are **path-shaped** (contain `/` or `\`, or end with an extension from `[corpus] include_ext`, case-insensitive) — local intent; unresolved stays a violation (typo-catching). The captured token is stripped of trailing sentence punctuation (`.`, `:`) before resolution, so `Quelle: quelle/artikel.md.` at the end of a sentence still resolves.
   - Bare tokens that are **not path-shaped** and do not resolve — external reference (database, manufacturer, prose): the quote is treated as having no local source and gets the `unattributed_quote` **hint**, never a violation.
2. **Quote-character tolerance.** `_strip_outer_quotes` strips while the first character is in the opener set (`„ " « ‚ ' “`) and the last in the closer set (`“ " » ‘ ' ”`). This is a superset of the old pair list and covers all mixed forms without enumerating 6×6 pairs.

Local evidence references **should** be written as `[[wikilink]]` or `[text](path)`; the bare `Quelle: <pfad>` form is honored for path-shaped tokens only. This is now binding and is documented in `docs/operations.{de,en}.md`.

## Alternatives

- **Handoff patch, simple variant (finding A):** every unresolved bare token becomes an external hint. Rejected: a mistyped `Quelle: quelle/falsch.md` would silently degrade from violation to hint — exactly the broken-reference class the write gate exists to catch. The path-shaped heuristic keeps that power at the cost of one helper.
- **Normalize quote variants in `EX.normalize_text`:** rejected — `normalize_text` feeds the index; changing it changes what `build` produces (mandatory `INDEX_FORMAT` bump per AGENTS.md §6 / ADR-006, plus search-side effects). A verify-local fix has no such blast radius.
- **Whitelist of known external source names (config or constant):** rejected — unbounded list, permanent maintenance, and it misclassifies the mid-sentence prose case anyway.
- **Do nothing / document the false positives:** rejected — a gate that cries wolf on legitimate notes trains agents to ignore exit 1; that defeats ADR-019.

## Folgen

- `verify`/`preflight` exit codes become trustworthy again for vaults that cite external sources; false `quote_not_found` for mixed quotes disappears.
- Trade-off (accepted): a bare token *without* path shape that was meant as a local file (`Quelle: artikel` without extension) now yields a hint instead of a violation. Mitigation: the recommended reference forms are the unambiguous link syntaxes, and the hint remains visible (`unattributed_quote`).
- JSON key sets are unchanged (hints ride in the existing `notes` contract key) — `TestJsonContract` unaffected; no `INDEX_FORMAT` or `VERARBEITUNGSOPTIONEN` change.
- Binding from the implementing release: the three reference forms above, the path-shaped rule, trailing-punctuation stripping, and the opener/closer sets. Regression tests hold both directions (external names → hint; local wrong quotes → violation).
- Docs: `docs/operations.{de,en}.md` (verify section) state the three forms and the hint behavior; CHANGELOG notes the behavior change.

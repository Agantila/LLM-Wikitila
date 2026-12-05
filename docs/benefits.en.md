# Evidence-Backed Benefits (English)

Comparison of LLM-Wikitila with a **pure graph rack (GraphRAG)** and a **pure link search** — every benefit with a measurement from the AGANTILA vault (50-question catalog, state 2026-11-14, LLM-Wikitila 0.1.0; not reproducible from the repo, see [Validation](validation.en.md)).

## Baseline

| Approach | What it does | Measured |
|---|---|---|
| Graph rack / GraphRAG (`graphify query`) | Subgraph as context, neighborhoods, wiki summaries | R@10 **0.25** (MRR 0.067); older graph R@10 **0.00** |
| Pure link search | follows links only, no full-text ranking | in the stack only as a small boost (weight 0.05) |
| **LLM-Wikitila** | Full text + deterministic links + authority/freshness + evidence contract | R@10 **1.00**, MRR 0.785, p95 ~35 ms |

## Core benefits

1. **Significantly higher hit rate.** R@10 1.00 vs. 0.25 for the graph rack. The graph alone barely finds "which file answers this"; it is navigation, not a finder.
2. **Fast and deterministic.** ~20 ms, no service, GPU, or Docker; BM25 and the link graph are reproducible.
3. **Evidence instead of claims.** Every answer carries file, heading, and original passage. Graph summaries alone are not evidence — they can amplify errors.
4. **Validity instead of mere relevance.** GraphRAG knows relevance, not validity. The authority register decides which source is authoritative and still current (price 299/499/699 → 549/899/1.199 resolved automatically; expired `stale_after` dates enforce `belegt_gueltigkeit_unbestaetigt`).
5. **Controlled "not supported".** The answer gate reports missing knowledge (status + `unmatched_terms`/`top1_missing_terms`) instead of returning a plausible wrong answer.
6. **No vector store required.** An embedding only helped in an early measurement (up to +0.18 MRR); the final pipeline reaches R@10 1.00 without vectors. No service, no 80 MB vector database.
7. **No model in the runtime path.** Decision models worsened ranking (MRR 0.659/0.617 vs. 0.794) and answer gating (AUC 0.70/0.78 vs. 0.94). Models remain limited to the one-time graph build and an optional maintenance lint.
8. **Write-side evidence verification & intake gate (`v0.7.0`, ADR-019).** `verify` checks wikilinks/Markdown links, verbatim blockquotes against originals (including Office/PDF), and numbers/dates/versions purely in the Python standard library; `preflight` combines `lint`, `verify`, FTS5 similarity, and register conflicts into one intake check; `triage` queues open human decisions.
9. **Enforced local-first cloud boundary (`v0.7.0`, ADR-019).** All optional remote paths (`wikitila_graph.py`, `[embedding]`, `[decision]`) require explicit `--allow-cloud` or `[privacy] allow_cloud_endpoints`, mask secrets/contacts before sending, skip `local_only` / `cloud: deny` files, and write a metadata-only audit trail (`graphify-out/wikitila_cloud_audit.jsonl`).
10. **Verification without false alarms, measurable evidence passage (`v0.7.2`–`v0.7.3`, ADR-021, ADR-022, ADR-024, ADR-025).** `verify` treats bare external source names as hints instead of violations while still checking `[[wikilinks]]`, links and path-shaped refs strictly, and tolerates mixed quote characters from PDF/web copies; `kind=coverage` is checked as index inclusion; the catalog report measures Belegquote, Deckungsgrad and Stabilität of the evidence passage. Agents get one fallback ladder on `nicht_belegt` in which the graph yields candidates, never evidence.

## Limits (honest)

- The numbers come from a 50-question self-catalog with known content; they prove **search quality**, not every factual correctness.
- Near-topic abstention is a semantic task for the agent (the stack provides the signals).
- Authority effects only apply once the owner maintains the register.

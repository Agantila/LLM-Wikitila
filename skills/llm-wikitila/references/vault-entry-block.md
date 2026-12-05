# Vault Entry Block (`v0.7.0+`)

Copy this block into `AGENTS.md` or `CLAUDE.md` of the target project/second-brain folder (**only with the owner's approval**). It anchors the complete read, write, verification, privacy, and live-status contract for every future agent session.

```text
LLM-Wikitila — search, write, verification, and privacy contract in this folder
- Search: python3 wikitila.py --root . search "question" -k 5 --json   (under Windows: python or py -3)
  Before reliable answers: wikitila.py --root . check (exit 0 = current, exit 1 = build first; or search --refresh).
- Answer contract: back every statement with file, heading, and original passage.
  Status: belegt · widersprüchlich · belegt_gueltigkeit_unbestaetigt · nicht_belegt
  (nicht_belegt means "not reliably evidenced", never "does not exist").
  Do not trust belegt blindly: read unmatched_terms, top1_missing_terms, and term_coverage;
  if a term is missing or the passage does not answer the question, explain the abstention yourself.
  score is an RRF rank value, not a confidence.
  The evidence is the passage the hit's heading and snippet belong to (ADR-003): passages[0] by default;
  with passage_widen it can sit further down and is never a context: true chunk. If the answer is not
  in it, read the other passages of the same file before abstaining.
  List questions ("which X exist?"): a navigation/index Top-1 is correct — its links are the evidence;
  term_coverage is meaningless for navigation pages.
  A canonical file can be lifted by the register without a text hit (why: "kanonisch (Thema im Register)"):
  check that it actually answers the question.
  Fallback on nicht_belegt, in this order: rephrase with corpus words (unmatched_terms names the missing
  ones; wikitila.py --root . coverage "question" checks cheaply), then rg -i "term" for exact strings, then
  graphify explain "X" / graphify path "A" "B" for related files — the graph only yields candidates, the
  evidence is the passage in the opened file; otherwise abstain. The graph never counts as evidence.
- Write & intake gate: every new Markdown file starts with frontmatter (`title` and quoted `description`
  as flat lines; recommended `status`, `type`, `tags`). Before adopting a new or edited note, run:
  wikitila.py --root . preflight <file>   (checks lint + verify links/quotes/numbers + FTS5/register conflicts).
  Quote local sources as [[wikilink]] or [text](path); a bare `Quelle: <name>` counts as an external
  reference (hint) unless it looks like a path.
- Maintenance & human queue: periodically run wikitila.py --root . verify --all and
  wikitila.py --root . triage (expired stale_after, unconfirmed register proposals, conflicts, unreadable sources).
  Only the human owner sets authority_confirmed: true.
- Supersession: when a document is superseded, set `superseded_by` in frontmatter to its successor.
- Cloud & privacy boundary: mark sensitive files with `cloud: deny` in frontmatter or add folders to
  [privacy] local_only in wikitila.toml. Never pass --allow-cloud without explicit owner approval.
- Stock and graph figures (files, nodes, edges, communities, catalog scores) do not belong in this file —
  they age with every run. Retrieve live: wikitila.py --root . status and graphify-out/GRAPH_REPORT.md.
- Never: write negative-test keywords into indexed docs; write auto-generated answers back as
  new knowledge without human review; commit .wikitila/ or graphify-out/.
```

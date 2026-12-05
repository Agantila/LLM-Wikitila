# Changelog

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [SemVer](https://semver.org/lang/de/).

## [Unreleased]

## [0.7.4] — 2026-12-05

Fix release from the owner measurement of B-099 (PR #21, ADR-024 addendum). No `INDEX_FORMAT` bump — existing indexes stay valid. Vaults should refresh the entry block from `skills/llm-wikitila/references/vault-entry-block.md` (owner approval): the evidence-passage line changed.

### Fixed
- **Evidence passage under `passage_widen` (B-099 finding).** With widening, up to three hit chunks and their neighbors appear in document order, so the rule "first passage without `context: true`" (catalog metrics, vault entry block, docs since 0.7.2) could pick a secondary hit — 4 of 27 cases on the owner catalog. `validate_catalog.beleg_passage` now returns the passage the hit's `heading` and `snippet` belong to, and the entry block, `docs/agentic-setup.{en,de}.md`, `docs/validation.{en,de}.md`, `README.{md,de.md}`, `SKILL.md` and the skill reference state that rule. Belegquote is now invariant under widening (9/27 with and without on the owner catalog). Test covers a primary hit behind a secondary one.

### Measurement
- **B-099 closed: no new `passages[0]` selection rule (ADR-024 addendum).** Owner catalog, calibration/holdout: heading preference rejected, tie-break without effect — in every near-tie case the evidence lies outside the file's best BM25 chunks (a lexical gap). `passage_widen = 1` is the recommended opt-in for answer-critical vaults; larger chunks (`max_chunk_chars`) raise the Belegquote but cost ranking and stay a per-vault trade-off.

## [0.7.3] — 2026-12-05

Documentation release: fallback ladder on `nicht_belegt` (ADR-025 addendum, B-114; PR #18) and README/docs/diagram synced (PR #19). No code or behavior change, no `INDEX_FORMAT` bump — existing indexes stay valid. Vaults should refresh the entry block from `skills/llm-wikitila/references/vault-entry-block.md` (owner approval).

### Documentation
- **Fallback ladder on `nicht_belegt` (ADR-025 addendum, B-114).** Inside `search` the graph only expands the top text hits (links and shared entities); with no text hit it contributes nothing, so it is no fallback — and the instructions named no next step. The vault entry block, `docs/agentic-setup.{en,de}.md`, `docs/operations.{en,de}.md` and `SKILL.md` now give one order: rephrase with corpus words (`unmatched_terms`, `coverage`) → `rg -i` → `graphify explain`/`path` for candidate files → abstain; a graph result is never evidence. A tool-side graph hint is tracked as B-115.
- **README, docs and architecture diagram synced to 0.7.3.** `README.{md,de.md}` state which passage is the evidence and that the graph only boosts existing text hits (no fallback, never evidence); `docs/architecture.{en,de}.md` say the same in the component table; `docs/benefits.{en,de}.md` gain item 10 (verification without false alarms, measurable evidence passage, fallback ladder). `diagrams/architecture-overview.{html,svg,png}` (diagram-design skill): version v0.7.3, `inspect` in the ops node, graph edge relabelled `TEXT-HIT BOOST`, and one editorial callout — the graph boosts text hits only and names candidates, never evidence.

## [0.7.2] — 2026-12-05

Fix release from two reference-vault handovers and a pre-publish review (ADR-021 to ADR-025, B-089 to B-099, B-112; PR #16). No `INDEX_FORMAT` bump, no processing-option change — an existing index stays valid. **Migration note:** vaults whose `.graphifyignore` carries inline comments (` # …`) shrink to the intended scope on the next `build` (visible as `removed`).

### Fixed
- **Windows junctions no longer leak content from outside `--root` (ADR-004 addendum).** `os.walk` follows Windows junctions (`mklink /J`, creatable without admin rights) even with `followlinks=False`, so files from outside the folder could enter the index, and a junction pointing to a parent folder made the walk loop. `build`, `manifest`, `doctor`, `inspect` and the link lookup of `verify` now skip junctions like directory symlinks (`ist_junction()`; OneDrive placeholders stay in scope). Tests: `TestWindowsJunction` (stub on every OS, real junctions on Windows CI).
- **`verify` no longer flags external source names as missing local files (ADR-021, B-089/B-090).** A bare `Quelle:`/`Source:` token that resolves to nothing (a database or manufacturer name like `DailyMed`, or a mid-sentence `Quelle:`) is now treated as an external reference and reported as the hint `unattributed_quote` instead of the violation `quote_not_found` (which also made `preflight` reject legitimate notes). Local checking power is preserved: `[[wikilink]]`/`[text](path)` references are checked as before, a bare token that is path-shaped (contains `/` or `\`, or ends with an `include_ext` extension) stays a violation when unresolvable, and a trailing sentence period no longer breaks resolution. The quote comparison now also strips mixed quote characters (`„…"`, `"…“`), so character-faithful quotes copied from PDFs/web pages match their sources.
- **`.graphifyignore` honors inline comments (B-091).** `load_ignore` used a line like `copilot/  # comment` literally as a pattern that never matched — a silent scope leak. Comments are now supported: whole lines starting with `#` and inline comments after ` #` (a `#` without preceding whitespace stays part of the pattern). **Migration note:** vaults whose ignore files carry inline comments will see their scope shrink to the intended one on the next `build` (visible as `removed`). The graph follows the same rule: Graphify's own `.graphifyignore` reader only drops whole comment lines, so `detect_docs` now passes the patterns it loads through the same function (`ignore_muster`) — index and graph keep one scope (ADR-011). If a Graphify version lacks the internal reader, nothing changes.
- **`kind=coverage` documented as implemented: index inclusion (ADR-022, B-092).** Since the initial release the docs claimed the expected file is *absent* from the index, while the code and `--gate` always required it *present* — a doc-conform catalog could never pass. `docs/validation.{de,en}.md` and `skills/llm-wikitila/references/catalog-validation.md` now state the binding semantics (deliberate exclusions are reviewed via `manifest` / `.wikitila/source_manifest.json`); `--gate` no longer applies the recall/MRR criteria when a catalog has no positiv/authority cases; and `golden_catalog.example.jsonl` gained a coverage case (`doku/kanal_budgets.csv`) so CI exercises the level. The docs also carry the measurement lessons from the reference vault: `antwortstatus.abweichungen` lists deviations only, the sweep grid starts at 0.34, false abstentions are usually missing terms, and `passage_widen` can displace the evidence from `passages[0]`.
- **`validate_catalog.py` flags self-contaminated negative tests (B-096).** Negative cases whose keywords are fully present in the corpus (no abstention signal, full term coverage, yet `belegt`) were previously only collected in the JSON (`negativ.ohne_signal`) and invisible in the report. The report now prints them with the hint to check the corpus for the keywords first (test documentation indexed by mistake) and touch thresholds second; `docs/validation.{de,en}.md` and the skill reference carry the same rule plus the note that catalog files (`*.jsonl`) are outside the default scope and test notes can be excluded via `.graphifyignore`. No JSON key or gate criterion changes.

### Documentation
- **The onboarding path carries the vault lessons (ADR-025, B-112).** The canonical vault entry block (`skills/llm-wikitila/references/vault-entry-block.md`, mirrored in `docs/agentic-setup.{en,de}.md` §8) gained four short lines: `passages[0]` is the evidence — with `passage_widen` the first passage without `context: true` (read the other passages of the same file before abstaining), a navigation Top-1 on a list question is correct (its links are the evidence; `term_coverage` is meaningless there), a canonical file can be lifted by the register without a text hit (`why: kanonisch (Thema im Register)` — check that it answers), and local sources are quoted as `[[wikilink]]` or `[text](path)` (a bare `Quelle: <name>` is an external reference). The playbook and `SKILL.md` add register hygiene (`scope` vs. `aliases`, boost scale), inline comments in `.graphifyignore`, the three `passages[0]` metrics, `kind=coverage` semantics and the contamination hint; the bootstrap prompt points to the report hints in one clause. New drift guardian `test_onboarding_und_entry_block_lehren` pins the contract lines per file. The block keeps its `v0.7.0+` tag — every new line holds for a `0.7.x` tool.
- **Three `passages[0]` metrics in the catalog report (ADR-024 accepted, B-099).** For every positiv/authority case with a `passage` assertion `validate_catalog.py` now reports **Belegquote** (`passagen.top1_passage`: the keyword occurs in the full first passage, not only in the 260-character snippet), **Deckungsgrad** (`top1_deckung`: mean share of the question's terms that occur as whole words in the evidence passage — same stem-prefix rule as search, substrings do not count — plus `deckung_unter_1`) and **Stabilität** (`knapp`: cases whose two best BM25 chunks of the top-1 file differ by less than 5 % — a different selection rule could switch `passages[0]` without a real relevance difference; the report lists them). Both passage metrics evaluate the evidence passage — the first passage without `context: true` (`passages[0]` by default) — so `passage_widen` cannot distort them, and Belegquote uses the same exact-substring rule as the other passage numbers. JSON top-level keys and gate criteria are unchanged. These metrics are the basis for the later decision on a `passages[0]` selection rule; reordering by term coverage stays rejected. Described in `docs/validation.{de,en}.md` and `skills/llm-wikitila/references/catalog-validation.md`.
- **Boost scale documented (B-098, ADR-023 accepted).** `docs/authority-register.{de,en}.md` and `config.example.toml` now anchor `confirmed_boost` to the RRF scale (`1/(rrf_k + rank + 1)` per list; rank 1 at `rrf_k = 60` ≈ 0.0164): the lift is a floor, the default sits just above the RRF top, and values far above it routinely displace files with a higher text score. ADR-023 keeps the floor and ADR-014's scope word match binding (owner decision E1); the group-match variant for `scope` stays a documented, unmeasured option.
- **List questions documented (B-097).** `docs/operations.{de,en}.md` (how agents use it) and the validation docs now state that a navigation Top-1 on a list question is correct — its links are the evidence — and that `term_coverage` is structurally meaningless for navigation pages (a metric property, not a ranking error).

## [0.7.1] — 2026-12-02

Universal onboarding, Second-Brain transition & upgrade architecture ([ADR-020](pm/adr/ADR-020-universal-onboarding-and-upgrade.md), B-085–B-088), English-first documentation & README sync, and editorial architecture diagram (`diagrams/architecture-overview.{html,svg,png}`).

### Added
- **Deterministic read-only folder inspection (`wikitila.py inspect [--sample-limit 500] [--json]`, ADR-020, B-085).** Strictly read-only subcommand (never writes files, exit 0) that classifies any project folder into `greenfield`, `second_brain_migration`, or `wikitila_upgrade`, reports runtime/FTS5/`pypdf`/cloud-drive status, file inventory, Second-Brain signals (`.obsidian/`, `.sbs/`, `raw/`/`archive/`/`inbox/`, sensitive-folder candidates for `[privacy] local_only`, bounded 4 KB frontmatter sample with CRLF normalization), Wikitila upgrade state (`INDEX_FORMAT`, `options_changed`, `register_note_unused_count`, `.gitignore` gaps, legacy graph cache, `entry_block_status`), and structured `recommended_actions` (`required`/`ask_owner`/`optional`). All text output passes through `ausgabe_maskierung(cfg)`, locked in `TestJsonContract`.
- **Non-blocking `doctor` hint `ENTRY_BLOCK_VERALTET` (ADR-020, B-086).** Emitted at level `hinweis` (exit 0) when a target vault's `AGENTS.md`/`CLAUDE.md` references `wikitila.py` but lacks the `v0.7.0+` write/verification contract (`preflight`, `verify`, `triage`). Refreshed `cmd_init` next-step output accordingly.
- **Single-source onboarding & upgrade Skill playbooks (ADR-020, B-087).** Added `skills/llm-wikitila/references/onboarding-and-upgrade.md` (three-mode playbook) and `skills/llm-wikitila/references/vault-entry-block.md` (canonical `v0.7.0+` vault contract); updated `skills/llm-wikitila/SKILL.md` to start with `inspect --json`.
- **Unified Universal Bootstrap Prompt & drift guardian test (ADR-020, B-088).** Replaced the two separate 60-line setup and upgrade prompts in `docs/agentic-setup.{en,de}.md` with one concise ~20-line Universal Bootstrap Prompt covering greenfield setup, Second-Brain transitions, and Wikitila upgrades, synchronized the §8 vault entry block, updated `README.md`/`README.de.md`, and added `test_onboarding_und_entry_block_synchron` to prevent future doc/skill drift.
- **Architecture diagram & English-first documentation sync (PR #12).** Added `diagrams/architecture-overview.{html,svg,png}` showcasing the deterministic search/write gates and cloud privacy boundary, updated `README.{md,de.md}` and `docs/{architecture,authority-register,benefits,installation}.{en,de}.md` for `v0.7.0` / ADR-019, and adopted English as the primary repository language (`AGENTS.md` §6).

## [0.7.0] — 2026-12-02

Fix-Release für die offenen Punkte aus Backlog und Projektgedächtnis (Plan `pm/plans/2026-12-01-offene-punkte-0.7.0.md`, ADR-014 bis ADR-017) sowie Second-Brain-Architektur-Härtung (Plan `pm/plans/2026-12-02-second-brain-architektur-audit.md`, ADR-019, B-077 bis B-081, B-084). Enthält zudem `0.6.0` (`confirmed_boost`, bislang nur lokal getaggt).

### Korrigiert
- **Register-Alias ist ein Wort-Treffer (ADR-014).** Die kanonische Datei wird nur noch gehoben, wenn ein ganzes Wort der Frage in `id`, `scope` oder `aliases` des Eintrags steht (Wortgruppen aus `aliases` nur vollständig). Vorher wirkte auch `note` und jeder Teilstring eines Alias-Worts: `proj` traf „Projekt“, ein Wort nur aus der Notiz hob die kanonische Datei **ohne jeden Texttreffer** — und aus `nicht_belegt` wurde `belegt`. `doctor` meldet mit `REGISTER_NOTE_OHNE_WIRKUNG` (Hinweis), welche Wörter aus `note` vorher gewirkt hätten. Neues Feld `aliases` im Register, neue Schlüssel `[authority] alias_fields` (Vorgabe `["id", "scope", "aliases"]`) und `[authority] alias_match` (Vorgabe `"wort"`; `"teilstring"` ist das alte Verhalten und bleibt einen Release lang als Vergleichsbasis und Rückweg).
- **Geänderte Index-Optionen erreichen den ganzen Bestand (ADR-015).** `[index] max_chunk_chars`, `[index] min_chunk_chars`, `[corpus] max_extracted_chars` und `[index] frontmatter_fields` bestimmen, was `build` aus einer unveränderten Datei macht — der Hashvergleich merkte einen Wechsel nicht, der Bestand lief mit dem alten Stand weiter. Jetzt speichert `build` die Optionen im Index (`meta.processing`); ein Wechsel löst einen Vollneubau aus („Index-Optionen geändert (index.max_chunk_chars: 450 → 120): Vollneubau“), und bis dahin melden `check` (Drift, neuer Schlüssel `options_changed`), `status` (Hinweis, `options_changed`) und `doctor` (Befund `INDEX_OPTIONEN`, `--fix` baut neu).
- **Beim Chunking entfällt nichts.** Zu kurze Abschnitte — Einleitung ohne Überschrift, Überschrift ohne eigenen Text wie `# TikTok Specs` vor `## Safe Zones` — wurden verworfen und waren nirgends im Index. Sie stehen jetzt im Body des Nachbar-Abschnitts, dessen `heading` die eigene Überschrift bleibt; ein Rest am Ende hängt am letzten Chunk. Indexformat 4 → 5.
- **Freshness-Vertrag bei `stale_after` geschlossen (ADR-019, B-077).** Ein bestätigter Register-Eintrag (`authority_confirmed: true`) mit abgelaufenem `stale_after` setzt `answer_status` auf Top-1 nun verbindlich auf `belegt_gueltigkeit_unbestaetigt` (`trace.gate` nennt `stale_after`), wie in `docs/operations.*.md` zugesichert.
- **Kein stiller Drift in `search()` (ADR-019, B-077).** `search()` meldet veraltetes `INDEX_FORMAT`, geänderte Index-Optionen (`optionen_geaendert`) und optionales Index-Alter (`[index] warn_stale_hours`) direkt in `warnings`.
- **Durchgängige Cloud-Grenze & Inhaltsmaskierung vor Versand (ADR-019, B-078).** Alle externen Endpunkte (`wikitila_graph.py`, `[embedding]`, `[decision]`) prüfen auf `localhost` und verlangen ausdrückliche Freigabe (`--allow-cloud` / `[privacy] allow_cloud_endpoints = true`); vor jedem Cloud-Versand läuft der Inhalt zwingend durch `ausgabe_maskierung(cfg)`; Dateien unter `[privacy] local_only` oder mit Frontmatter `cloud: deny`/`privacy: local` bleiben lokal suchbar, verlassen aber nie den Rechner; Cloud-Graph-Läufe schreiben ein dokumenttextfreies Transfer-Protokoll nach `graphify-out/wikitila_cloud_audit.jsonl`; `doctor` meldet externe Endpunkte mit `CLOUD_ENDPOINT_KONFIGURIERT`.
- **`top1_missing_terms` gegen den unmaskierten Text.** Ein maskierter Begriff (Schlüssel, Passwort, Telefonnummer) wurde als „fehlt im Top-1-Ergebnis“ gemeldet, obwohl er darin steht. Zwei latente Maskierungsstellen (Decision-Kandidaten, Graph-Label) laufen jetzt über dieselbe zentrale Maskierung.
- **Bestandsordner: `graphify-out/` in der `.gitignore`.** `init` trägt jetzt auch den Graph-Ordner ein (idempotent); er enthält Cache, Laufprotokolle und seit 0.7.0 gesicherte Rohantworten mit Dokumenttext.

### Hinzugefügt
- **`wikitila.py search --refresh` (ADR-019, B-077).** Führt vor der Suche deterministisch den inkrementellen `build` aus (stdout bleibt bei `--json` reines JSON).
- **`wikitila.py verify [datei | --all] [--strict-numbers] [--json]` (`wikitila_verify.py`, ADR-019, B-079).** Modellfreie Stdlib-Belegprüfung für interne Wikilinks/Markdown-Links, zeichenweise Zitate gegen Originale (inkl. Office/PDF über `wikitila_extract.py`, Auslassungszeichen `...`/`[...]`/`…`) sowie Zahlen-, Datums- und Versions-Treue (`--strict-numbers` prüft zusätzlich DE/EN-Zahlwörter); Exit 1 bei Verstoß, neuer Konfigurationsblock `[verify]`.
- **`wikitila.py triage [--with-verify] [--json]` (ADR-019, B-080).** Gebündelte Menschen-Triage-Queue ausschließlich für echte offene Entscheidungen (`stale_authority`, `unconfirmed_authority`, `authority_conflict`, `source_health`, optional `evidence_violations`); Exit 1 bei offenen Fällen; dokumentiertes Provenienz-Profil (`source_url`, `source_sha256`, `captured_at`, `trust_tier`).
- **`wikitila.py preflight <datei> [--strict-numbers] [--json]` (ADR-019, B-081).** Einheitliches Aufnahme-Gate (`lint` + `verify` + FTS5-Ähnlichkeitssuche + Register-Wert-Konfliktprüfung); `"reject"` Exit 1, `"review"`/`"ok"` Exit 0.
- **Stdlib-HTML-Snapshot-Extraktor (`.html`/`.htm`, Opt-in, ADR-019, B-081).** `wikitila_extract.py` extrahiert über `html.parser` Titel, Meta-Description, Überschriften (`h1`–`h3`), Absätze und Tabellen (ohne `<script>`/`<style>`/`<nav>`/`<footer>`, Tiefenschutz `MAX_HTML_DEPTH`); aktivierbar über `[corpus] include_ext`.
- **`[privacy] mask_contacts` (Opt-in, ADR-016, Vorgabe `false`).** Maskiert E-Mail-Adressen, Telefonnummern und IBANs in allen Textausgaben — mit bewusst zurückhaltenden Regeln (Telefon braucht führende `0`/`+`/`(` und ein Trennzeichen, kein Datum, keine Preiskette; IBAN nur mit stimmiger Prüfziffer). Ein verpasster Treffer steht nur im Text, ein Fehlalarm würde echten Beleg verstecken.
- **`[index] frontmatter_fields` (Opt-in, ADR-017 „vorgeschlagen“, Vorgabe `[]`).** Weitere flache Frontmatter-Zeilen (`tags`, `type`) werden durchsuchbar — Messinstrument für die Entscheidung, ob solche Felder Vorgabe werden.
- **`wikitila_graph.py stats` und `verify`** (nur Standardbibliothek): Kennzahlen aus `graph.json` bzw. Prüfung jedes Dokument-Cache-Eintrags gegen den vollständigen Quelltext (Entitäten und Relationen `supported`/`unsupported`/`absent`, AST-Code-Caches und `stat-index.json` übersprungen, nur berichtend).
- **`wikitila_graph.py run --window`** (Opt-in): lange Dokumente fensterweise statt gekürzt extrahieren, ein Cache-Eintrag je Dokument (`"window": true`).
- **Roh-Sicherung und Reasoning-Diagnose im Graph-Lauf.** Endgültig gescheiterte Antworten landen in `graphify-out/wikitila_fehlgeschlagen.jsonl` (Zählwerte, Reasoning-Umfang, bis 2 000 Zeichen Text, höchstens 50 je Lauf); die `KeinJson`-Meldung nennt completion_tokens und Reasoning-Zeichen, wenn das Token-Budget vermutlich ins Denken ging; `wikitila_run_summary.json` zählt `roh_gesichert`.
- **`tools/gates.sh`**: alle sechs Gates in einem Aufruf (Interpreterwahl wie `install.sh`, `--ohne-ruff`, `--nur-interpreter`). Die CI führt das Kodierungs-Gate (ohne UTF-8-Vorgabe) jetzt als eigenen Schritt (Linux).
- **Wächtertests** für Regeln aus dem Projektgedächtnis: Negativ-Stichwörter nicht im Demo-Korpus, Maskierung über alle Befehle, Index-Fingerabdruck (ADR-006 mechanisch), `type` im Katalog geprüft (`unbekannte_typen` im `--json`), Katalogfall „superseded“ nur über das Frontmatter erreichbar, Interpreterwahl von `tools/gates.sh`.
- Achter Fall im Beispielkatalog (`type: frontmatter`, B-022) und Messspalte „häufigster Begriff“ in `tools/bench.py` (B-012).
- `doctor --fix` baut auch bei abweichenden Index-Optionen neu.

### Geändert
- `check --json` und `status --json` tragen den zusätzlichen Schlüssel `options_changed` (Liste, leer bei Übereinstimmung).
- `validate_catalog.py --json` trägt `unbekannte_typen`; ein `type` außerhalb von `stichwort · paraphrase · aktueller-stand · frontmatter` ist eine Warnung mit Zeile, kein Fehler.
- Doku ohne feste Messwerte: `docs/validation.*.md`, `docs/agentic-setup.*.md` §5 verweisen auf CI und `pm/STATUS.md`; README und `docs/benefits.*.md` nennen Datum und Version ihrer Messung; Eintrittsblock §8 verbietet Bestandszahlen und das Committen von `graphify-out/`. Neue Abschnitte „Index-Optionen ändern“, „Zahlen live abrufen“ und „Belegprüfung, Menschen-Triage und Aufnahme-Gate“ in `docs/operations.*.md`.

### Migration
- **Indexformat 4 → 5** (Partnerinstallationen von 0.4.x: 3 → 5): Der erste `build` baut vollständig neu („Indexformat 4 → 5: Vollneubau“); Embeddings danach mit `embed` neu erzeugen. Die Meldung „fehlen nach dem Vollneubau im Index“ für unlesbare Dateien ist erwartet.
- **Alias-Regel geändert:** Ranking und Antwortstatus können sich von 0.6.0 unterscheiden — Fragen, die nur über `note` oder einen Teilstring `belegt` waren, sind jetzt korrekt `nicht_belegt`. Vor dem Freigeben am eigenen Katalog mit und ohne `[authority] alias_match = "teilstring"` messen; `aliases` in Einträgen pflegen, deren Thema mit anderen Wörtern gesucht wird als in `scope` steht (`docs/authority-register.de.md`).
- **`stale_after` wirkt im Antwort-Tor (ADR-019):** Bestätigte Register-Einträge mit abgelaufenem `stale_after` liefern nun `belegt_gueltigkeit_unbestaetigt` statt `belegt` (`wikitila.py triage` listet alle fälligen Einträge gebündelt).
- **Cloud-Sperre für `[embedding]` und `[decision]` (ADR-019):** Wer externe (Nicht-localhost-)URLs nutzt, setzt `[privacy] allow_cloud_endpoints = true` oder `--allow-cloud`.
- **Neue Konfigurationsschlüssel:** `authority.alias_fields`, `authority.alias_match`, `index.frontmatter_fields`, `index.warn_stale_hours`, `privacy.mask_contacts`, `privacy.allow_cloud_endpoints`, `privacy.local_only`, `[verify]` — alle mit Vorgabewerten, keine Pflichtangabe; Bestandsordner bleiben ohne die Schlüssel gültig.
- **`graphify-out/` in `.gitignore`:** Bestandsordner einmal `init` ausführen (idempotent) oder die Zeile von Hand ergänzen.

## [0.6.0] — 2026-12-01

### Hinzugefügt
- **Confirmed-Boost für Register-Themen.** Einträge mit `authority_confirmed: true` heben ihre kanonische Datei bei Themen-Treffer (Frage-Token im Register-`alias`, gebildet aus `id` + `scope` + `note`) auf RRF-Spitzenniveau: neuer konfigurierbarer Schlüssel `[rank].confirmed_boost` (Default 0.0175). Vorschläge (`authority_confirmed: false`) bleiben beim einordnenden Bodenwert 0.015. Bisher hob der Themen-Treffer jede kanonische Datei nur auf 0.015, was thematisch verwandte Aggregate (Design-Systeme, Muster-Kataloge, Brand-Reports) als Rang 1 nicht verdrängte. Neuer Test `test_authority_confirmed_boost_beats_unconfirmed_scope`, Vorlagenabgleich in `config.example.toml` erweitert.

## [0.5.0] — 2026-12-01

Enthält die gesamte Produktionshärtung (0.4.2) nach dem Review aus einer Partnerinstallation, die Vertrags- und Betriebsverbesserungen (0.5.0) sowie direkte Unterstützung für Office-Standard-Dateitypen (ADR-013) und Qualitäts-/Performance-Härtung (B-011, AO-1 bis AO-6). Pläne: [pm/plans/2026-11-30-partnerreview.md](pm/plans/2026-11-30-partnerreview.md), [pm/plans/2026-12-01-office-dateitypen.md](pm/plans/2026-12-01-office-dateitypen.md), Review: [review/report-2026-11-30-partnervault.md](review/report-2026-11-30-partnervault.md). Darin die Vertragsänderungen für 0.5.0, am 2026-12-01 entschieden (ADR-007, 008, 009, 011 und 013). **Einmaliger Vollneubau beim ersten `build` nach dem Upgrade:** `INDEX_FORMAT` steigt von `"3"` auf `"4"` (Rohbyte-Hashing und Office-Extraktion, ADR-006).

### Behoben
- **Erster Graph-Lauf scheitert nicht mehr.** Seit 0.4.0 brach jeder erste `wikitila_graph.py run` ab (`save_cached` war nur in `cmd_run` importiert), endete mit Exit 0 und nannte die Ursache nur im Log. Scheitern Dokumente, endet `run` jetzt mit Exit 1 und nennt die erste Ursache auf der Konsole. (B-034)
- **Der Graph trägt unter Windows zur Suche bei.** `source_file` wird immer POSIX-relativ geschrieben und vom Index beim Lesen normalisiert; bisher standen dort Backslash-Pfade, zu denen keine indexierte Datei passte (55 statt 3.808 Zuordnungen). Entitäts-Knoten tragen `file_type: rationale` statt `concept`, einen Typ, den Graphify 0.4.16 nicht kennt. Der Index liest alte Caches weiterhin. (B-035, ADR-010)
- **Ein Lesefehler entfernt kein Dokument mehr aus dem Index.** Dateien und Ordner, die während `build` nicht lesbar sind (gesperrt, Cloud-Platzhalter offline, fehlende Rechte), behalten ihren letzten Indexstand; bisher galten sie als „entfernt“. `build` warnt, `status` zeigt einen Hinweis, `check` zählt sie als Drift, `search` warnt bei unbekannter Frische. (B-045, ADR-012)
- **Eine Frage ohne Suchbegriff ist ein Bedienfehler** (Exit 2) statt `nicht_belegt` mit Exit 0, in `search`, `coverage`, `eval` und im Katalog. (B-048)
- **Gesperrter Index** bekommt eine eigene Meldung („ein anderer build läuft noch (30 s gewartet)“). (B-048)
- `status` stürzt bei einer kaputten `graph.json` (Kante ohne verwertbare Enden) nicht mehr mit Traceback ab.
- Statische Funde behoben: unbenutzte Importe und Variablen in `validate_catalog.py`, `wikitila_graph.py` und `diagrams/generate_diagram.py`. (B-046)

### Geändert
- **Standard-Scope um Office-Dateitypen erweitert (ADR-013):** `DEFAULTS["corpus"]["include_ext"]` umfasst jetzt `[".md", ".txt", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".csv", ".tsv", ".rtf", ".pdf"]` (Erweiterungsvergleich groß-/kleinschreibungsunabhängig, z. B. `.DOCX`, `.PDF`). Bestehende `wikitila.toml`-Dateien behalten ihr dort gesetztes `include_ext` unverändert. `[corpus] extra_ignore` schließt zusätzlich MS-Office-Sperrdateien (`~$*`) aus. `INDEX_FORMAT` steigt auf `"4"` (Rohbyte-Hashing, einmaliger Vollneubau beim Upgrade). (B-054 bis B-058)
- **Inkrementeller Link-Graph und Rohbyte-Hashing (B-011):** Unveränderte Office-/PDF-Dateien werden bei `build` und `check` nicht mehr entpackt; bei unverändertem Dateibestand aktualisiert `build` nur noch die Link-Referenzen geänderter Dateien (`link_refs`). Inkrementeller Build bei 10.000 Dateien sinkt von 1,9 s auf 0,3 s. (B-011, B-057)
- **Unlesbares gilt in `check` als Drift** (Rückgabe `True`).
- **`check` endet bei Drift mit Exit 1** (0.5.0, ADR-007, breaking). Bisher endete `check` immer mit 0 und meldete Drift nur im Text; wer nur den Exit-Code kannte, hielt einen driftenden Index für gesund. Neu/geändert, entfernt, veraltetes Format und nicht lesbare Einträge zählen als Drift. Skripte, die 0 erwarten, hängen `|| true` an oder werten `check --json` aus. (B-031)
- **Versteckte Dateien und Ordner sind standardmäßig außerhalb des Index** (0.5.0, ADR-011). Namen mit führendem Punkt (`.trash/`, `.obsidian/`, `.venv/`) wurden bisher indexiert; eine gelöschte Obsidian-Notiz in `.trash/` antwortete weiter als `belegt`, und der Graph kannte sie nie. `[corpus] include_hidden` nimmt einzelne Namen zurück, `.git` bleibt immer draußen. Beim ersten `build` nach dem Upgrade verschwinden sie unter „entfernt“; `manifest` zählt sie als `excluded_hidden`. (B-042)
- **`install.sh` ist eine Hülle um `init`** (0.5.0): Die Installationslogik liegt in Python (`wikitila.py init`), für jede Plattform und getestet. (B-052)
- **Die Indexdatei ist auf POSIX-Systemen nur für den Eigentümer lesbar** (Modus 0600, 0.5.0): `build` setzt den Modus, neue Dateien still, vorhandene mit einmaligem Hinweis. Sie enthält Volltext. (B-049)
- **`install.sh` und der Wrapper `wikitila` wählen den Interpreter selbst:** `PYTHON` → `python3` → `python` → `py -3`, jeder Kandidat durch einen echten Aufruf geprüft. Unter Windows 11 ist `python3` oft nur der Alias des Microsoft Store. Ein vorgegebenes `PYTHON`, das den Anforderungen nicht genügt, bricht ab, statt still zu wechseln. `install.sh` nennt den gewählten Interpreter. (B-030)
- `wikitila_graph.py`: Bedien- und Umgebungsfehler enden mit Exit 2, Abbruch mit 130 (zuvor Exit 1, von gescheiterten Dokumenten nicht zu unterscheiden). `--root` wirkt auch hinter dem Unterbefehl.
- Der Graph extrahiert `.md`/`.txt` mit, die Graphify als `paper` einstuft (Paper-Signale wie `abstract` oder `doi:`).
- Zeilenenden repo-weit LF (`.gitattributes`), auch beim Auschecken unter Windows. (B-029)
- Die Textzeile von `build` zählt die Dateien im Index, einschließlich der behaltenen, nicht die gelesenen.

### Hinzugefügt
- **Direkte Office- und PDF-Extraktion (`wikitila_extract.py`, ADR-013):** `.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv` und `.rtf` werden strukturerhaltend allein mit der Python-Standardbibliothek extrahiert (Überschriften `#`/`##`/`###`, Tabellenblätter mit Spaltenübersicht und selbsttragenden Zeilen `Spalte: Wert`, `Folie N: Titel` + Sprechernotizen, Dokument-Metadaten); `.pdf` optional über `pypdf` (`Seite N`, gepinnt in `requirements-optional.txt` und `pyproject.toml [project.optional-dependencies]`). Getrennte Größen- und Sicherheitsgrenzen (`max_file_bytes`, `max_binary_bytes` 25 MB, `max_extracted_chars`, ZIP-Bomben-Schutz, `<!DOCTYPE`/`<!ENTITY`-Ablehnung, Verschlüsselungs- und Scan-PDF-Erkennung). `lint` nimmt Office-Dateien sauber aus (Exit 0). (B-054 bis B-058)
- **Signalisierung `unextractable` getrennt von `unreadable`:** Deterministisch nicht extrahierbare Dateien (`fehlendes_paket`, `verschluesselt`, `beschaedigt`, `leer_extrahierbar`) stehen in `build --json`, `check --json`, `status`, `manifest` (`unextractable_by_reason`) und `doctor` (`OFFICE_PDF_EXTRA_FEHLT`, `OFFICE_UNEXTRAHIERBAR`, `OFFICE_LEGACY_VORHANDEN`) und erzeugen keinen Endlos-Drift in `check`. (B-058)
- **Qualitäts- und Sicherheits-Härtung (aus `NVIDIA/auto-ontology`-Analyse):** Unicode-Bindestrich-/NFC-Normalisierung und PDF-Silbentrennung in Extraktion und `tokens()`; Passagen-Kappung an Zeilen-/Wortgrenzen; Opt-in `[rank] passage_widen` (Vorgabe 0) für überlappungsfreie Nachbar-Chunks in Dokumentreihenfolge (`"context": true`); `<document>`-Prompt-Injection-Fencing in `wikitila_graph.py`; Opt-in `wikitila_graph.py build --consolidate` für deterministische Entitäts-Konsolidierung nach Wortteilmenge und Typ; `tools/bench.py --mixed` für Mischkorpora. (B-057, B-059, B-060)
- **JSON-Ausgaben:** `build --json`, `status --json`, `manifest --json`; `lint --all --json` mit `unreadable`. Mit `--json` steht auf stdout nur das Objekt, Hinweise und Warnungen weiter auf stderr. Ein Vertragstest hält die Schlüsselmengen. (B-048)
- **Graph-Diagnose:** `status` meldet Dokument-Knoten mit Entitäts-Kanten, die zu keiner indexierten Datei passen, und die Abweichung zwischen Graph und Index; `status --json` trägt die Zahlen unter `graph`. `wikitila_graph.py build` zählt erkannte Dokumente, Cache-Treffer und angelegte Knoten. (B-032)
- **`wikitila_graph.py migrate-cache`:** berichtet alte Caches (Backslash-Pfade, `concept`-Knoten) und schreibt sie mit `--write` atomar um. (B-035)
- **Auflösung sichtbar machen:** `search` liefert `superseded_in_results` und `resolved_by_authority`; im Text steht je Ablösung eine Zeile `Auflösung: alt → neu`. Die Bedeutung von `widersprüchlich` ist unverändert. (B-038)
- **Ausgabe immer UTF-8:** Die CLI stellt stdout und stderr auf UTF-8. Unter Windows hing die Ausgabe in Pipes sonst von der Codepage des Systems ab. (B-029)
- **Graph-Tests mit Stubs** in `test_wikitila_graph.py`, ohne Graphify, Ollama und Netz, von der Gate-Datei `test_wikitila.py` geladen. (ADR-010)
- **Dauertests für den Betrieb:** Absturz mitten im Build, parallele Builds, Index im Altformat. (B-051)
- **`tools/bench.py`:** Perf-Messung auf synthetischen Korpora (100 · 1.000 · 10.000 Dateien) für die Release-Checkliste. (B-051)
- **Statische Prüfung in der CI** (ruff, Pyflakes-Regeln, gepinnt): Sie meldet undefinierte Namen und hätte die Regression aus 0.4.0 gefangen. Die CI läuft zusätzlich auf `windows-latest`, der Installer-Rauchtest prüft den Store-Stub-Fall. `requirements-optional.txt` pinnt die optionalen Abhängigkeiten, Dependabot deckt auch pip ab. (B-046, B-028)
- **`init`** (0.5.0, B-052): richtet einen Ziel-Ordner idempotent ein (Config, leeres Register, `.gitignore`-Eintrag, Build, Abgleich, Status), `--json` liefert ein Objekt. `wikitila.cmd` ist der Einstieg für cmd und PowerShell.
- **`doctor`** (0.5.0, B-047): Gesundheitsprüfung in einem Lauf mit stabilen Codes (Index fehlt, leer, veraltet, Zuordnung beschädigt, nicht lesbar, Rechte, Register-Pfade, Graph, Scope, Cloud-Ordner); `--deep`, `--fix` (sauberer Neuaufbau), `--lint`, `--json`. Exit 1 bei Befund.
- **`check --json`** (0.5.0): `drift`, `index_exists`, `format_outdated`, Zähler und die vollständigen Listen. (B-031)
- **Antwort-Tor-Regel als Opt-in** (0.5.0, ADR-008): `[rank] abstain_min_len` (Vorgabe 0 = aus) und `abstain_max_coverage` (0,5). Ist die Regel an, wird eine Frage `nicht_belegt`, wenn ein Begriff im Index unbekannt ist, lang genug und die Term-Abdeckung zu niedrig; die Ergebnisse bleiben sichtbar. Mit Vorgabe ändert sich kein Antwortstatus. Schwellen erst nach Messung an Kalibrierung und Holdout. (B-037)
- **Messwerkzeuge in `validate_catalog.py`** (0.5.0, B-041): `--min-r10` und `--min-mrr` (Ziele gehören zum Vault), `--explain` (ordnet verfehlte Fälle ein: nicht_im_index, vokabular, fenster, ranking), `--json`, `--sweep-gate` (Raster für drei Regelvarianten des Antwort-Tors) und `--split` (Kalibrierung und Holdout, deterministisch und geschichtet).
- **Graph-Backend: Ollama oder OpenAI-kompatibel** (0.5.0, ADR-009, B-036): `--backend openai --url … --model …`, Schlüssel aus einer Umgebungsvariable (`--api-key-env`), `--extra-json` für Anbieterschalter. Ein Host außerhalb von localhost verlangt `--allow-cloud`, sonst Exit 2, bevor ein Dokument den Rechner verlässt. Dazu `--dry-run`, bis zu drei Versuche je Dokument, einmalige Reparatur von ungültigem JSON und `graphify-out/wikitila_run_summary.json` mit Zählern und Fehlerarten.
- **`pyproject.toml`** (0.5.0, B-053): vorbereitet, nicht veröffentlicht; Konsolen-Einstiege `llm-wikitila`, `llm-wikitila-graph`, `llm-wikitila-validate` per `pip install -e .`. Release-Checkliste in CONTRIBUTING.
- Doku (0.5.0): Betriebsschleife für Shell und PowerShell, versteckte Einträge, `init`, `doctor` mit Codetabelle, Antwort-Tor-Regel, Graph-Backend mit Datenschutzsperre, Ziele je Vault, Kalibrierung und Holdout. Setup- und Upgrade-Prompt tragen Scope, Plattform, Exit-Code, `doctor`, Katalogteilung, Antwort-Tor und Abschlussbericht; kopierfertiger Eintrittsblock für den Vault. Der Review-Metaprompt hat eine Phase F für Plattform, Fremdinstallation und Messdisziplin.
- Doku: Betriebsszenarien (Ein-Index-Betrieb mit Bedarfs-Brücke, gleichzeitige Schreiber, Cloud-Laufwerke), unlesbare Dateien, maschinenlesbare Ausgaben, Windows in der Installation, `migrate-cache` und der Umfang von `mask_secrets`. Verfestigte Testzahlen sind durch Verweise auf CI und Status ersetzt. `AGENTS.md` nennt die statische Prüfung und das Kodierungs-Gate, hält die Konventionen für Pfade, Encoding, Tests, Exit-Codes, Stubs, Unlesbares und Commits ohne Co-Autor-Zeile fest und beschreibt die Arbeit mit Sub-Agents.
- Doku: Review-Bericht 2026-11-30 aus einer Partnerinstallation (neutralisiert), Produktionsplan und die ADRs 007 bis 012.

## [0.4.1] — 2026-11-27

Ranking-Regression behoben (B-010), Plan: [pm/plans/2026-11-27-b010-ranking.md](pm/plans/2026-11-27-b010-ranking.md).

### Behoben
- **Dateiscore aus dem besten Chunk statt aus der Summe von bis zu drei Chunks.** Die Aggregation aus 0.3.0 bevorzugte lange Dateien mit vielen schwachen Treffern. Referenz-Vault (36 Recall-Fälle): R@10 0,94 → 1,00, MRR 0,682 → 0,764, volle Passagen Top-1 42 % → 48 %. Die Passagen-Ausgabe (bis zu drei Belegstellen je Datei) ist unverändert. Kein Indexneubau nötig.

### Hinzugefügt
- `[rank] chunks_per_file` (Vorgabe 1): wie viele Chunk-Treffer je Datei in den Score eingehen — für Vergleichsmessungen.

## [0.4.0] — 2026-11-27

Schreibseite (B-019, B-020), Plan: [pm/plans/2026-11-27-lint-schreibvertrag.md](pm/plans/2026-11-27-lint-schreibvertrag.md), Review: [review/report-2026-11-27-schreibseite.md](review/report-2026-11-27-schreibseite.md).

### Hinzugefügt
- **Neuer Befehl `lint`:** prüft die Schreibseite (Frontmatter-Konvention). `lint <datei>` (Exit 1 bei Verstößen), `lint --all [--json]` als Soll-Ist-Report über den Scope. Zweistufig: Verstoß (kein Frontmatter, Pflichtfeld aus `require` fehlt/leer — gelesen mit derselben `parse_doc`-Logik wie der Build) vs. Hinweis (unquotierter Doppelpunkt, `status` außerhalb der konfigurierten Werte). Neue Konfigurationssektion `[lint]` (`require`, `status_values`, `exclude`, `since`) in `wikitila.toml`. Geprüft werden nur `.md`-Dateien; `exclude`-Muster gelten ohne Groß-/Kleinschreibung. `lint <datei>` nimmt auch absolute Pfade (Hooks), meldet ausgenommene Dateien mit Exit 0 und lehnt Pfade außerhalb des Ordners als Bedienfehler (Exit 2) ab.
- **Schreib-Vertrag-Schritt** in Setup-Prompt (§0 Schritt 4) und Upgrade-Prompt (§0b Schritt 4), deutsch und englisch: Frontmatter-Minimalprofil, Verankerung in den Eintrittsdateien des Zielordners (nur mit Owner-Freigabe), Prüfung per `lint`, Katalogfall aus Frontmatter.
- Doku: welche Frontmatter-Felder der Index liest (`title`, `description`, `status`, `superseded_by`, flach), in architecture.de/en; `lint` in README (DE/EN), operations (DE/EN) und der Produkt-Skill-Datei.

Produktionsreife (B-022 Teil, B-023 bis B-026), Plan: [pm/plans/2026-11-27-produktionsreife.md](pm/plans/2026-11-27-produktionsreife.md), ADR-006.

### Geändert
- **Indexformat-Version (ADR-006):** `build` speichert `INDEX_FORMAT` und baut bei abweichendem oder fehlendem Format vollständig neu. Bisher erreichten Änderungen an Parsing/Chunking nach einem Upgrade nur Dateien, die seitdem bearbeitet wurden. **Der erste `build` nach diesem Update baut einmal komplett neu**, Vektoren danach mit `embed` neu erzeugen. `check` meldet ein veraltetes Format als Drift, `status` als Hinweis.
- **Frontmatter:** erkannt werden jetzt auch Dateien mit BOM, ein leerer Block (`---`/`---`) und ein Block ohne Zeilenumbruch am Dateiende; Schlüssel dürfen Ziffern und Bindestriche enthalten (`created-at`). Build und `lint` nutzen dieselbe Erkennung.
- `[lint] status_values` enthält standardmäßig `superseded` (der Index wertet diesen Status ab).
- `eval` zählt nur Fälle mit `expect`; Negativfälle werden übersprungen und gezählt (vorher drückten sie den Recall). p95 nach Nearest-Rank wie in `validate_catalog.py`.
- `install.sh` legt ein leeres `authority_register.json` an statt der Beispiel-Einträge mit Demo-Pfaden; prüft sqlite3/FTS5; `PYTHON=…` wählt den Interpreter (ebenso im Wrapper `wikitila`).
- Demo-Korpus erfüllt den Schreib-Vertrag (`title`/`description`/`status`); Beispielkatalog: `answer` der Authority-Fälle auf `widersprüchlich` korrigiert (Vertrag: beide Werte mit Auflösung sichtbar), neuer Fall nur über `description` erreichbar (B-022).

### Hinzugefügt
- **Konfigurationsprüfung:** falsche Typen in `wikitila.toml` (z. B. `require = "title"`, negative Zahlen, `max_chunk_chars = 0`) enden mit `FEHLER` (Exit 2); unbekannte Sektionen/Schlüssel erzeugen eine Warnung. `WIKITILA_CONFIG` auf eine fehlende Datei ist ein Fehler.
- **`validate_catalog.py --gate`:** Exit 1 bei verfehltem Recall, fehlender coverage-Datei, falschem Antwortstatus (positiv/authority) oder Negativfall ohne Abstention-Signal. Neue Ebene „Antwortstatus“ wertet das bisher ungeprüfte Feld `answer` aus; fehlerhafte Kataloge enden mit Exit 2 und Zeilennummer.
- `status` meldet Register-Pfade, die nicht im Index stehen.
- CI: Python 3.14, `validate_catalog.py --gate`, `lint --all` auf dem Demo-Korpus, Installer-Idempotenz.

### Behoben
- Kein Traceback mehr bei: fehlendem/kaputtem Index, gesperrter Datenbank (jetzt 30 s Wartezeit), SQLite ohne FTS5, Python ohne sqlite3 oder < 3.11, `embed` ohne numpy oder ohne erreichbaren Dienst, kaputtem Golden Set, Strg-C (Exit 130), Ausgabe in `head` (Broken Pipe).
- Nicht vorhandener `--root` wird nicht mehr stillschweigend angelegt (Exit 2).
- `-k` muss ≥ 1 sein (vorher `-k 0`: Status „belegt“ ohne Ergebnis).
- Datenbankverbindungen werden in allen Lesebefehlen geschlossen (ResourceWarning).
- `validate_catalog.py`: Liste „Beleg fehlt“ war als Top-1 beschriftet, prüfte aber alle Top-k.
- `wikitila_graph.py`: verständliche Meldung ohne Graphify/networkx oder Ollama, Log-Datei wird geschlossen, fehlende Tokenzahlen brechen `bench` nicht mehr.

### Dokumentation
- Review-Bericht zur Schreibseite (`review/report-2026-11-27-schreibseite.md`): Setup- und Upgrade-Prompt hatten keinen Schreib-Vertrag; Schema-Drift im Referenz-Vault des Owners als Beleg.

## [0.3.0] — 2026-11-25

Suchsicht und Qualität (MRR, Passagen-Präsenz, Abstention), Plan: [pm/plans/2026-11-25-qualitaet-mrr-passage-abstention.md](pm/plans/2026-11-25-qualitaet-mrr-passage-abstention.md), ADR-005.

### Hinzugefügt
- **Suchsicht:** `search --json` liefert `term_coverage`/`uncovered` (deterministische Coverage-Note, Analog zu NVIDIA Auto Ontologys `check_answerable`) und einen Query-`trace` (aufgelöste Register-Regeln, Antwort-Tor-Begründung). Treffer tragen zusätzlich `authority`/`verified_at` aus dem Authority-Register.
- **Neuer Befehl `coverage`:** Pre-Flight ohne Ranking, der meldet, wie gut der Index eine Frage abdeckt (Ko-Lokation der Query-Begriffe im selben Chunk).
- `validate_catalog.py`: neue Zeile „Coverage-Note < 1,0“ für `kind=negativ`.

### Geändert
- Datei-Ranking aggregiert bis zu drei Chunks je Datei statt nur des besten Chunk-Rangs (MRR, B-010).
- Frontmatter-`status`/`superseded_by` werden in den durchsuchbaren Titel aufgenommen („verbindlich beschlossen?“ → `proposed` auffindbar).
- Chunks, die einen Authority-Register-Wert enthalten, werden bei allen Register-Einträgen bevorzugt; kompakte Werte („549/899/1.199“) werden in Atome zerlegt (Passagen-Präsenz).
- Tokenisierung behält mehrstellige Zahlen („1.199“, „10.794“); einzelne Ziffern entfallen. Häufige Verben (`gelten`, `gibt`, …) sind Stoppwörter.
- Kurze Abschnitte mit Überschrift und Inhalt werden indexiert statt verworfen (B-018; „## Schrift · Bai Jamjuree“ auffindbar).

### Behoben
- `install.sh` und `wikitila` sind im Repository als ausführbar markiert. Vorher scheiterte `./install.sh` nach einem frischen Klon mit „Permission denied“.

### Doku und Projektmanagement
- Repository veröffentlicht: `Agantila/LLM-Wikitila` ist öffentlich, `main` und Tag `v0.2.0` sind gepusht, CI auf Python 3.11 bis 3.13 grün.
- ADR-005: Coverage-Note ist ein Signal, kein Antwort-Tor-Kriterium.

## [0.2.0] — 2026-11-15

Umsetzung des Reviews [review/report-2026-11-15.md](review/report-2026-11-15.md), Plan: [pm/plans/2026-11-15-review-fixes.md](pm/plans/2026-11-15-review-fixes.md).

### Sicherheit
- **F1:** `config.example.toml` legt den Index unter `.wikitila/` statt `.sbs/` ab (wie dokumentiert). `install.sh` trägt `.wikitila/` in die `.gitignore` des Ziel-Ordners ein, wenn dieser ein Git-Repo ist.
- **F2:** `mask_secrets` maskiert alle Textfelder der Ausgabe (Überschrift, Titel, Entitäts-Labels in `why`, Decision-Kandidaten), nicht nur den Passagen-Text.
- **F7:** Symlinks, die aus dem Ordner herausführen oder ins Leere zeigen, werden nicht indexiert (ADR-004).

### Geändert
- **F3/F4:** Neue indexierte Tabelle `chunks(cid, path)` (ADR-002). Der Build ist nicht mehr quadratisch (10.000 Dateien: 65,5 s → 3,2 s), und die Suche lädt nur noch Kandidaten statt des ganzen Index (p50 32 ms → 3 ms bei 50.000 Abschnitten). Ältere Indizes werden beim Öffnen automatisch migriert.
- **F6:** `search`, `eval`, `embed` und `status` legen keinen Index an. Fehlt er oder ist er leer, endet der Aufruf mit Exit-Code 2 und einer Meldung statt mit einem scheinbaren `nicht_belegt` (ADR-003).
- **F10:** Die Größengrenze (600.000 Bytes) wird vor dem Lesen geprüft. `build`, `check` und `manifest` zählen einheitlich in Bytes.
- **F11:** Der Abwertungsfaktor für abgelöste Dateien wird höchstens einmal angewendet, auch wenn Frontmatter und Register beide ablösen.
- **F12:** `wikitila_graph.py` versteht `--root` und legt `graphify-out/` bei Bedarf an.
- `validate_catalog.py`: Das p95 wird über alle Fälle nach Nearest-Rank berechnet, zuvor passte der Index nicht zur Listenlänge.
- `--version`.

### Behoben
- **F5:** Ein unlesbares oder ungültiges Authority-Register wird nicht mehr still ignoriert, sondern erzeugt `warnings`. Falsche Feldtypen (`[]`, `stale_after` als Zahl, `supersedes` als String) führen nicht mehr zum Absturz.
- **F8:** `manifest` bricht bei defekten Symlinks nicht mehr ab (Felder `symlink_outside_root`, `unreadable`).
- **F9:** Kaputtes `wikitila.toml` erzeugt eine klare Fehlermeldung. Bei kaputtem `graph.json` gibt es eine Warnung, und der Build läuft ohne Entitäten weiter.
- Offene SQLite-Verbindungen und Sockets in Befehlen und Tests werden geschlossen (keine `ResourceWarning` mehr).

### Doku und Projektmanagement
- **F13:** Der PyPI-Name des Graph-Pakets ist korrigiert: `graphifyy` statt `graphify` (zuvor Verwechslungsgefahr), Versionen gepinnt. Dass MRR 0,785 unter dem Ziel 0,80 liegt, steht jetzt in der Doku. Neues Demo-Korpus macht den Beispielkatalog reproduzierbar.
- Neu: `AGENTS.md`, `CLAUDE.md`, `pm/` (Status, Backlog, Roadmap, Pläne, ADRs, Memory, Sitzungen), CI-Workflow, Dependabot, Issue- und PR-Vorlagen, `CONTRIBUTING.md`, `SECURITY.md`.
- Tests: von 18 auf 32.

## [0.1.0] — 2026-11-14

Erstveröffentlichung: Suche (FTS5/BM25, Link-Graph, Authority-Register, Antwortvertrag), lokale Graphify-Extraktion, Katalog-Validierung, Doku DE/EN.

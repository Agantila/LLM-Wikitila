# Agentische Installation und Betrieb (Deutsch)

Diese Datei ist die Arbeitsanleitung für **KI-Agenten** (Hermes, Claude, Cursor u. ä.), die LLM-Wikitila in einem Projekt einrichten, nutzen oder pflegen. (Englisch: [agentic-setup.en.md](agentic-setup.en.md). Kann bei Bedarf 1:1 als `AGENTS.md` im Repo aktiviert werden.)

## 0. Universal-Bootstrap-Prompt — Einrichtung, Second-Brain-Übergang & Updates

**Ein** kurzer Prompt deckt alle drei Szenarien ab — einen neuen Projekt-Ordner (`greenfield`), den Übergang von einem bestehenden Second Brain / Obsidian / PARA / Karpathy-Wiki / AIOS / Alt-`.sbs/`-Ordner (`second_brain_migration`) oder das Update einer bestehenden LLM-Wikitila-Installation (`wikitila_upgrade`). Den Block unverändert in Claude Code, Codex, Cursor, Hermes oder ein anderes Agent-Harness kopieren:

```text
Bringe diesen Ordner auf den aktuellen LLM-Wikitila-Stack (Neuaufbau, Second-Brain-Übergang oder Versions-Update).
Wahrheitsquelle: https://github.com/Agantila/LLM-Wikitila
Playbooks: skills/llm-wikitila/SKILL.md, skills/llm-wikitila/references/onboarding-and-upgrade.md
           und skills/llm-wikitila/references/vault-entry-block.md.

Arbeite exakt in dieser Reihenfolge und schreibe, überschreibe oder lösche NICHTS ohne Owner-Freigabe:
1. INSPECT (nur-lesend): Eine versionierte LLM-Wikitila-Kopie sicherstellen (unter Windows: python oder py -3),
   dann `wikitila.py --root . inspect --json` ausführen. Erkannten Modus (`greenfield`,
   `second_brain_migration` oder `wikitila_upgrade`), Inventar, Frontmatter-Sample, Upgrade-Drift
   und alle `recommended_actions` berichten.
2. MIT DEM OWNER KLÄREN: Alle `ask_owner`-Entscheidungen aus dem Playbook vor dem Schreiben klären — Scope,
   `.graphifyignore`, Trennung von `raw/`/`inbox/`/`archive/`, Mapping vorhandener Frontmatter-`status`-Werte
   in `[lint] status_values`, sensible Ordner für `[privacy] local_only` / `cloud: deny`,
   `authority_register.json`-Kandidaten (NUR der menschliche Owner setzt `authority_confirmed: true`),
   Umgang mit Alt-Artefakten (z. B. `.sbs/`, alte RAG-Skripte) und Freigabe für den v0.7.0+-Eintrittsblock
   in `AGENTS.md`/`CLAUDE.md`.
3. NICHT-DESTRUKTIV UMSETZEN: `init` (idempotent, ergänzt `.gitignore` um `.wikitila/` + `graphify-out/`),
   freigegebene `wikitila.toml`-Abweichungen setzen, `build`, `manifest`, `check`, `doctor`, `lint --all`,
   `verify --all` und `triage`. Optionaler Wissensgraph nur mit ausdrücklicher Owner-Freigabe (zuerst
   `--dry-run`; Cloud-Backends nur mit explizitem `--allow-cloud`).
4. ABNAHME & BERICHT: Mit geteiltem JSONL-Fragenkatalog prüfen (`validate_catalog.py --split`,
   Kalibrierung vs. Holdout; die Report-Hinweise lesen — `ohne_signal` heißt, dass die Negativ-Stichwörter
   im Korpus stehen — und die drei `passages[0]`-Messgrößen; nie Negativ-Teststichwörter in indexierte
   Doku schreiben; nie feste Bestands- oder Graph-Zahlen in `AGENTS.md`/`CLAUDE.md` schreiben).
   Abschlussbericht mit Beleg je Zeile liefern.
```

> **Migration von `.sbs/` oder Upgrade von `0.5.x`/`0.6.x`?** Der Universal-Bootstrap-Prompt oben ersetzt die getrennten Setup- und Upgrade-Prompts (ADR-020). Alle detaillierten Checklisten je Modus liegen an einer einzigen Stelle: [skills/llm-wikitila/references/onboarding-and-upgrade.md](../skills/llm-wikitila/references/onboarding-and-upgrade.md).

Tipp: `coverage "Frage"` prüft die Antwortabdeckung vorab ohne Ranking — nützlich, wenn ein Agent eine Frage als unbeantwortbar einstuft.

## 1. Installation durch einen Agenten

```bash
# Ziel-Ordner = der Projekt-/Second-Brain-Ordner des Kunden
./install.sh /pfad/zum/projekt-ordner        # idempotent, wählt den Interpreter; Hülle um `init`
python3 wikitila.py --root /pfad/zum/projekt-ordner init   # dasselbe ohne Bash (unter Windows: wikitila.cmd)
python3 wikitila.py --root /pfad/zum/projekt-ordner search "Testfrage" -k 5
```

Danach verpflichtend:

1. `authority_register.json` im Ziel-Ordner befüllen (Schema: `docs/authority-register.de.md`). Ohne Einträge keine `kanonisch`/`überholt durch`-Wirkung.
2. `.graphifyignore` im Ziel-Ordner prüfen/anlegen (Fremdcode, Kopien, `node_modules`, `*.js`).
3. `python3 wikitila.py --root . manifest` + `check` + `doctor` — Coverage, Drift (Exit-Code) und Gesundheit kontrollieren.

## 2. Nutzung

```bash
python3 wikitila.py --root <ordner> search "Frage" -k 5 --json   # Suche (rund 20 ms)
python3 wikitila.py --root <ordner> build                        # Index aktualisieren
python3 wikitila.py --root <ordner> manifest                     # Coverage-Report
python3 wikitila.py --root <ordner> check [--json]                # Index-/Quellstand-Abgleich; Exit 1 bei Drift
python3 wikitila.py --root <ordner> status                       # Index-Stand und Hinweise
python3 wikitila.py --root <ordner> doctor [--deep] [--fix]      # Gesundheitsprüfung; Exit 1 bei Befund
```

Antwortfelder: `results` (Datei, `heading`, `passages` = Originalpassagen, `score`, `why`), `answer_status`, `unmatched_terms`, `top1_missing_terms`, `term_coverage`/`uncovered` (Coverage-Note), `trace` (Register-Regeln + Antwort-Tor-Begründung), `bm25_top`. Flags je Treffer: `canonical`, `stale`, `unverified`, `superseded_by`, `authority`, `verified_at`. Vorab ohne Ranking: `wikitila.py --root <ordner> coverage "Frage"`. Seit 0.5.0 zeigen `superseded_in_results` und `resolved_by_authority`, ob eine abgelöste Datei im Ergebnis steht und ihre Nachfolgerin ebenfalls.

## 3. Antwortvertrag (verbindlich für Agenten)

- **Belegte Aussage als Einheit:** jede faktische Kernaussage mit Datei, Überschrift und Originalpassage; Zahlen, Daten, Namen und IDs exakt übernehmen. Beleg, Inferenz und Empfehlung trennen.
- **Vier Antwortstatus:** `belegt` · `widersprüchlich` (beide Werte mit Quellen und Auflösung nennen) · `belegt_gueltigkeit_unbestaetigt` · `nicht_belegt` („Im Repository nicht belastbar belegt“ — niemals „existiert nicht“).
- **Abstention:** `nicht_belegt` bei leerem Ergebnis — und bei leerer Frage gar nicht erst fragen (Exit 2, ein Bedienfehler ist kein Antwortstatus). Die Suche verbindet Begriffe mit ODER und findet fast immer etwas: `belegt` heißt „ein Treffer passt zu einem Begriff“, nicht „die Frage ist beantwortet“. Bei `unmatched_terms` (Begriff unbekannt im gesamten Index), `top1_missing_terms` (Begriff fehlt im Top-1-Ergebnis, z. B. „pinterest“) und niedriger `term_coverage` selbst abstimmen: die Passage belegt dann nicht die Frage. Ist im Vault die Antwort-Tor-Regel eingeschaltet (`[rank] abstain_min_len`), sagt `trace.gate`, welcher unbekannte Begriff zu `nicht_belegt` führte.
- **Flags:** `überholt durch …` → Nachfolger lesen; `kanonisch` → maßgebliche Quelle; `veraltet`/`Gültigkeit nicht bestätigt` → Gültigkeit offen lassen.
- **`passages[0]` ist der Beleg (ADR-003):** Steht die Antwort nicht in der ersten Passage, erst die weiteren Passagen derselben Datei lesen und dann abstimmen — die richtige Datei mit der Antwort in einem anderen Abschnitt ist der häufige Fall. Chunks mit `context: true` sind Nachbar-Kontext (`passage_widen`), keine Treffer — mit `passage_widen` stehen Nachbarn und bis zu drei Treffer-Abschnitte in Dokumentreihenfolge, der Beleg ist dann die Passage, zu der `heading` und `snippet` des Treffers gehören — nicht einfach die erste ohne `context: true`.
- **Listenfragen:** Bei „Welche X gibt es?“ ist eine Navigations- oder Indexseite auf Rang 1 korrekt — ihre Links sind der Beleg, die Antwort steht in den verlinkten Seiten. `term_coverage` ist für Navigationsseiten strukturell nicht erreichbar und kein Ranking-Fehler.
- **Register-Hebung ohne Texttreffer (ADR-023):** Eine kanonische Datei kann allein über das Register gehoben sein (`why` enthält `kanonisch (Thema im Register)`, `trace.authority` nennt den auslösenden Alias) — vor dem Zitieren prüfen, ob sie die Frage wirklich beantwortet.
- **Rückfall-Reihenfolge bei `nicht_belegt`:** (1) mit Wörtern aus dem Korpus umformulieren — `unmatched_terms` nennt die fehlenden, `coverage "Frage"` prüft billig; (2) `rg -i "Begriff"` für exakte Zeichenketten, auch in Dateitypen außerhalb des Index; (3) `graphify explain`/`graphify path` für verwandte Dateien. In `search` erweitert der Graph nur vorhandene Text-Treffer (Links und gemeinsame Entitäten der Top-Treffer); findet der Text nichts, trägt der Graph nichts bei — er ist deshalb ein eigener Schritt und liefert nur **Kandidaten**: Beleg ist die Passage in der geöffneten Datei. `graphify query` ist keine Dateisuche (R@10 0,25). (4) Sonst abstimmen.
- **`score` ist ein RRF-Rangwert** — niemals als Confidence oder Prozentzahl ausgeben.
- **Kein Zurückschreiben** automatisch erzeugter Antworten als neues Wissen, ohne menschliche Prüfung.

## 4. Authority-Register pflegen

- **Vorschlagen:** neuer Eintrag mit `authority_confirmed: false`, `note` mit Beleg (id, scope, canonical, owner).
- **Nur der menschliche Owner** setzt `authority_confirmed: true`, `verified_at`, `authority`, `supersedes`.
- Ablösung zusätzlich im Frontmatter der Dateien (`supersedes`/`superseded_by`) nachziehen.
- Monatlich `stale_after`-Termine prüfen.
- **Hygiene (ADR-014/ADR-023):** `id` und `scope` sind Wortmengen — jedes einzelne Fragewort hebt die kanonische Datei, mit oder ohne Texttreffer. `scope` kurz und präzise halten und gewollte Auslösewörter in `aliases` eintragen (ein Eintrag dort trifft nur, wenn alle seine Wörter in der Frage stehen). Die Hebung ist ein Boden auf der RRF-Skala (`1/(rrf_k + Rang + 1)`; Rang 1 ≈ 0,0164 bei `rrf_k = 60`) — `confirmed_boost` nicht weit über die Spitze heben, ohne vorher mit `--explain` zu prüfen, welche Top-1-Dateien dadurch verdrängt werden.

## 5. Validierung

- Fragenkatalog (JSONL, Schema: `docs/validation.de.md`) anlegen, mit `--split` in Kalibrierung und Holdout teilen und mit `python3 validate_catalog.py --root . --catalog <kalibrierung> --explain` messen (Datei-Recall, Passagen-Präsenz, Coverage/Negativ, Antwortstatus; verfehlte Fälle nach Klasse).
- Für `passages[0]` liefert der Report drei Messgrößen (ADR-024): **Belegquote** (`passagen.top1_passage`), **Deckungsgrad** (`top1_deckung`, `deckung_unter_1`) und **Stabilität** (`knapp` — Fälle mit knappem BM25-Abstand, die eine andere Regel umstellen könnte). Zusammen mit der Passagen-Präsenz lesen; sie sind die Grundlage für jede spätere Entscheidung über eine Auswahlregel.
- `kind=coverage` verlangt Index-Aufnahme (ADR-022): Die erwartete Datei muss im Index sein; gewollte Ausschlüsse prüft `manifest`.
- Liefert ein Negativfall `belegt`, zuerst den Korpus prüfen: Der Report nennt Fälle ohne Abstention-Signal bei voller Term-Deckung (`ohne_signal`) — das ist die Selbstverschleppungs-Signatur. Erst dann Schwellen ändern.
- Ziele gehören zum Vault: Die erste Messung ist die Baseline, `--gate --min-r10 X --min-mrr Y` prüft sie. Schwellen für das Antwort-Tor mit `--sweep-gate` nur am Kalibrierungsteil wählen und am Holdout bestätigen.
- Feste Messwerte gehören nicht in Doku oder Instruktionen: Sie altern bei jedem Lauf. Der aktuelle Stand der Werkzeugkette steht in der CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)), der des Owner-Katalogs in `pm/STATUS.md`; die Lehren aus den Messungen in `docs/validation.de.md`. MRR blieb in der Owner-Messung unter dem selbst gesetzten Ziel (Backlog B-010).
- Datei-Recall ist **kein** Nachweis für Antwortqualität.

## 6. Wissensgraph (optional)

```bash
python3 wikitila_graph.py run --model maternion/ling-3.0-tiny:8b --workers 2   # fortsetzbar
python3 wikitila_graph.py build
python3 wikitila.py --root <ordner> build
```

Der Graph ist **Navigation** (path/explain), nie Belegquelle. Erster Lauf dauert (≈0,3 Dokumente/s mit Ollama); vor dem Start Laufzeit nennen und klarstellen, dass die Suche ohne Graph trägt. `graph.json` wird beim Build überschrieben — vorher sichern. `run` endet mit Exit 1, wenn Dokumente scheiterten (Zähler und Fehlerarten in `graphify-out/wikitila_run_summary.json`).

Ohne Ollama geht ein OpenAI-kompatibles Backend — nur mit ausdrücklicher Freigabe des Owners:

```bash
python3 wikitila_graph.py run --backend openai --url https://api.anbieter.de/v1 --model <modell> \
    --extra-json '{"thinking": {"type": "disabled"}}' --allow-cloud
```

`--allow-cloud` bestätigt, dass der Kopf jedes Dokuments den Rechner verlässt; ohne den Schalter endet der Aufruf mit Exit 2. `--dry-run` zeigt den Plan (Backend, Dokumente, Aufrufe ohne und mit `--window`, geschätzte Dauer) ohne Aufruf. Reasoning-Modelle: Reasoning über `--extra-json` abschalten (Tabelle je Anbieter in [Betrieb und Pflege](operations.de.md#wissensgraph-backend-und-lauf); die Felder sind anbieterspezifisch, erst mit `--limit 1` prüfen). Nachweis danach: `status` zeigt Entitäts-Zuordnungen > 0 und keinen Graph-Hinweis; `wikitila_graph.py stats` nennt die Graph-Zahlen; `wikitila_graph.py verify` sagt, ob die Entitäten des Graphen in den Dokumenten stehen. Lange Dokumente (Berichte, Protokolle) verlieren ohne `--window` ihren hinteren Teil — der Schalter ist Opt-in und am eigenen Bestand zu prüfen.

## 7. Fallstricke

- Kein Vector Store für Korpora bis einige zehntausend Abschnitte (Embedding messbar unnötig).
- Decision-Modelle sind **keine** Ranker/Antwort-Tore (gemessen schlechter) — höchstens Pflege-Lint-Kandidaten.
- Negativ-Teststichwörter („Pinterest“, „Snapchat“ …) nie in indexierte Doku schreiben — danach sind sie im Korpus „vorhanden“ und die lexikalische Abstention erkennt sie nicht mehr. Test-Notizen und Kataloge gehören außerhalb des Suchbereichs (Katalog-Dateien `*.jsonl` liegen in der Vorgabe außerhalb des Scopes; den Rest schließt `.graphifyignore` aus).
- Lokale Quellen als `[[wikilink]]` oder `[text](path)` zitieren. Ein nacktes `Quelle: <Name>` ist eine externe Referenz (Hinweis `unattributed_quote`); ein pfadförmiges Token, das sich nicht auflöst, bleibt ein Verstoß (ADR-021).
- `.graphifyignore` versteht Kommentare: ganze Zeilen mit `#` am Anfang und Inline-Kommentare nach ` #` (ein `#` ohne vorheriges Leerzeichen bleibt Teil des Musters).
- Der Index enthält Volltext → `.wikitila/` bleibt in `.gitignore`. `graphify-out/` (Graph-Cache, Rohantworten mit Dokumenttext) ebenso — `init` trägt beide ein, Bestandsordner einmal `init` laufen lassen.
- Bestands- und Messzahlen (Dateien, Knoten, Kanten, Katalogwerte) nicht in `AGENTS.md`/`CLAUDE.md` des Ziel-Ordners oder in Sitzungsnotizen als fester Wert festhalten: Sie altern bei jedem Lauf. Instruktionen verweisen auf den Live-Abruf (`status`, `graphify-out/GRAPH_REPORT.md`).
- Eine geänderte Index-Option (`max_chunk_chars`, `min_chunk_chars`, `max_extracted_chars`, `frontmatter_fields`) wirkt erst mit dem nächsten `build`, der dann vollständig neu baut; `check`, `status` und `doctor` melden den Wechsel bis dahin (`options_changed`, `INDEX_OPTIONEN`).
- `check` endet seit 0.5.0 mit Exit 1 bei Drift (vorher 0 und nur Text) — Skripte, die 0 erwarten, anpassen.
- Versteckte Ordner sind seit 0.5.0 nicht im Index. Ein Generator-Ordner wie `.wikitila-parts/` fällt beim ersten `build` als „entfernt“ aus dem Index: ihn sichtbar anlegen oder in `[corpus] include_hidden` eintragen.
- Office-Dateien (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf`) werden direkt indexiert, `.pdf` nur mit `pip install pypdf`. Fehlt pypdf, bleiben PDFs als „nicht extrahierbar“ gemeldet, ohne den Build zu stören; `check` bleibt dann für sie ohne Drift, bis sich die Datei ändert oder pypdf installiert wird.

## 8. Eintrittsblock für den Vault (kopierfertig)

Diesen Block in `AGENTS.md` oder `CLAUDE.md` des Ziel-Ordners einfügen (nur mit Owner-Freigabe; kanonische Quelle: [skills/llm-wikitila/references/vault-entry-block.md](../skills/llm-wikitila/references/vault-entry-block.md)). Er hält für jede Sitzung fest, wie gesucht, geschrieben, geprüft und geschützt wird — ohne ihn sehen Agenten die Konventionen nicht, und ein Vault verliert wöchentlich Suchqualität.

```text
LLM-Wikitila — Such-, Schreib-, Prüf- und Datenschutzvertrag in diesem Ordner
- Suchen: python3 wikitila.py --root . search "Frage" -k 5 --json   (unter Windows: python oder py -3)
  Vor belastbaren Antworten: wikitila.py --root . check (Exit 0 = aktuell, Exit 1 = erst build; oder search --refresh).
- Antwortvertrag: Jede Aussage mit Datei, Überschrift und Originalpassage belegen.
  Status: belegt · widersprüchlich · belegt_gueltigkeit_unbestaetigt · nicht_belegt
  (nicht_belegt heißt „nicht belastbar belegt“, nie „existiert nicht“).
  belegt nicht blind vertrauen: unmatched_terms, top1_missing_terms und term_coverage lesen;
  fehlt ein Begriff oder passt die Passage nicht zur Frage, selbst Abstention erklären.
  score ist ein RRF-Rangwert, keine Confidence.
  Der Beleg ist die Passage, zu der heading und snippet des Treffers gehören (ADR-003): bei der Vorgabe
  passages[0]; mit passage_widen kann sie weiter hinten stehen und ist nie ein context: true-Chunk.
  Steht die Antwort nicht darin, erst die weiteren Passagen derselben Datei lesen, dann abstimmen.
  Listenfragen („Welche X gibt es?“): Ein Navigations-/Index-Top-1 ist korrekt — seine Links sind der
  Beleg; term_coverage ist für Navigationsseiten bedeutungslos.
  Eine kanonische Datei kann ohne Texttreffer vom Register gehoben sein (why: „kanonisch (Thema im Register)“):
  prüfen, ob sie die Frage wirklich beantwortet.
  Rückfall bei nicht_belegt, in dieser Reihenfolge: mit Wörtern aus dem Korpus umformulieren (unmatched_terms
  nennt die fehlenden; wikitila.py --root . coverage "Frage" prüft billig), dann rg -i "Begriff" für exakte
  Zeichenketten, dann graphify explain "X" / graphify path "A" "B" für verwandte Dateien — der Graph liefert
  nur Kandidaten, Beleg ist die Passage in der geöffneten Datei; sonst abstimmen. Der Graph ist nie der Beleg.
- Schreib- & Aufnahme-Gate: Jede neue Markdown-Datei beginnt mit Frontmatter (`title` und `description`
  in Anführungszeichen als flache Zeilen; empfohlen `status`, `type`, `tags`). Vor der Übernahme neuer
  oder geänderter Notizen ausführen:
  wikitila.py --root . preflight <datei>   (prüft lint + verify für Links/Zitate/Zahlen + FTS5-/Register-Konflikte).
  Lokale Quellen als [[wikilink]] oder [text](path) zitieren; ein nacktes `Quelle: <Name>` gilt als
  externe Referenz (Hinweis), außer es sieht wie ein Pfad aus.
- Pflege & Entscheidungsliste: Regelmäßig wikitila.py --root . verify --all und
  wikitila.py --root . triage ausführen (abgelaufene stale_after, unbestätigte Register-Vorschläge, Konflikte,
  unlesbare Quellen). Nur der menschliche Owner setzt authority_confirmed: true.
- Ablösung: Dokument ist überholt → im Frontmatter `superseded_by` auf die Nachfolgerin setzen.
- Cloud- & Datenschutzgrenze: Sensible Dateien im Frontmatter mit `cloud: deny` markieren oder Ordner in
  [privacy] local_only in wikitila.toml eintragen. Nie --allow-cloud ohne ausdrückliche Owner-Freigabe übergeben.
- Bestands- und Graph-Zahlen (Dateien, Knoten, Kanten, Communities, Katalogwerte) gehören nicht in diese Datei —
  sie altern bei jedem Lauf. Live: wikitila.py --root . status und graphify-out/GRAPH_REPORT.md.
- Nie: Negativ-Teststichwörter in indexierte Doku schreiben; automatisch erzeugte Antworten
  ungeprüft als neues Wissen zurückschreiben; .wikitila/ oder graphify-out/ committen.
```

# Agentische Installation und Betrieb (Deutsch)

Diese Datei ist die Arbeitsanleitung für **KI-Agenten** (Hermes, Claude, Cursor u. ä.), die LLM-Wikitila in einem Projekt einrichten, nutzen oder pflegen. (Englisch: [agentic-setup.en.md](agentic-setup.en.md). Kann bei Bedarf 1:1 als `AGENTS.md` im Repo aktiviert werden.)

## 0. Setup-Prompt — einfach in ein beliebiges Agent-Harness einfügen

Für die optimale Einrichtung reicht **ein** Prompt. Kopiere den Block unverändert in Claude Code, Codex, Cursor, Hermes oder ein anderes Agent-Harness. Der Agent klärt die offenen Fragen mit dir, bevor er etwas überschreibt — die Fragen sind zugleich die Anforderungs-Checkliste für ein optimales LLM-Wiki.

```text
Richte LLM-Wikitila in diesem Ordner optimal ein (lokale, belegte Suche über Markdown).
Wahrheitsquelle: https://github.com/Agantila/LLM-Wikitila (docs/ + skills/llm-wikitila/).
Antwortvertrag: belegt · widersprüchlich · belegt_gueltigkeit_unbestaetigt · nicht_belegt.

Arbeite in dieser Reihenfolge und FRAGE bei jedem offenen Punkt nach, bevor du schreibst:

1. ROOT & SCOPE
   - Welcher Ordner ist der kanonische Vault? (Vorgabe: aktueller Ordner.)
   - Welche Dateitypen? (Vorgabe: .md, .txt und die Office-Standardformate .docx/.xlsx/.pptx/.odt/.ods/.odp/.csv/.tsv/.rtf
     ohne Zusatzpakete, .pdf mit optionalem `pip install pypdf`; alte Binärformate .doc/.xls/.ppt zählen als Ausschluss im
     Manifest. Eine bestehende wikitila.toml behält ihr gesetztes include_ext, bis es dort erweitert wird.)
   - Was muss raus? → .graphifyignore anlegen/pflegen (node_modules, Fremdcode, Kopien, Archive).
   - Versteckte Ordner (Name mit Punkt: .trash, .obsidian, .wikitila-parts …) sind standardmäßig
     nicht im Index — gelöschte Notizen dürfen nicht antworten. Nur was die Suche wirklich braucht,
     in [corpus] include_hidden aufnehmen; erzeugtes Material (PDF-Auszüge, Teile) sichtbar ablegen.
   - Großer Quellbestand (Archiv, raw/)? → nicht dauerhaft indexieren: aus dem Scope nehmen und bei
     Bedarf mit einer Config außerhalb bauen (docs/operations: „Ein-Index-Betrieb mit Bedarfs-Brücke“).
   - Liegt der Ordner in einem Cloud-Laufwerk? → .wikitila/ von der Synchronisation ausschließen.

2. WERKZEUG
   - Plattform klären: Unter Windows heißt der Interpreter python oder py -3 (python3 ist oft nur
     der Store-Alias); Pfade in der Form C:/… .
   - git clone https://github.com/Agantila/LLM-Wikitila.git — eine Werkzeugkopie, auf einem Release
     (oder ./install.sh <ordner>; unter Windows wikitila.cmd bzw. python wikitila.py --root <ordner> init).
   - wikitila.toml nur bei echten Abweichungen von config.example.toml anlegen.

3. AUTHORITY (Herzstück)
   - Welche Dateien sind maßgeblich (Preise, Entscheidungen, Kennzahlen, Definitionen)?
   - Welche Quellen sind überholt, welche lösen was ab?
   - Welche Fakten sind zeitabhängig (stale_after / Review-Termin)?
   → authority_register.json befüllen. NUR der menschliche Owner setzt authority_confirmed: true.

4. SCHREIB-VERTRAG (Suchqualität entsteht beim Schreiben)
   - Frontmatter-Minimalprofil für neue Dateien: Pflicht `title` und `description`
     als flache Zeilen (`description` in Anführungszeichen — ein unquotierter
     Doppelpunkt bricht strikte YAML-Parser), empfohlen `type`, `status`, `tags`.
     Der Index liest aus dem Frontmatter nur title/description/status/superseded_by.
   - Die Konvention in den Eintrittsdateien des Ordners verankern
     (AGENTS.md/CLAUDE.md, nur mit Owner-Freigabe): Ohne diesen Verweis sehen
     Agenten die Pflicht nicht, und neue Dateien entstehen schemafrei.
   - Prüfung einrichten: wikitila.py preflight <datei> (bündelt lint + verify + Konflikt-Vorprüfung)
     bei jeder neuen Datei, wikitila.py lint --all und verify --all als wiederkehrende Soll-Ist-Reports
     sowie wikitila.py triage für offene menschliche Entscheidungen (abgelaufene stale_after,
     unbestätigte Register-Vorschläge, Authority-Konflikte). Pflichtfelder, Ausnahmen und Geltungsbeginn
     in wikitila.toml ([lint], [verify]); Workflow-Status des Projekts in status_values aufnehmen.

5. INDEX & PRÜFUNG
   - wikitila.py --root <ordner> build
   - wikitila.py --root <ordner> manifest   (Coverage: was ist ausgeschlossen und warum)
   - wikitila.py --root <ordner> check      (Exit 0 = aktuell, Exit 1 = Drift)
   - wikitila.py --root <ordner> doctor     (kein BEFUND; Hinweise lesen)
   - .wikitila/ in .gitignore aufnehmen.

6. ABNAHME
   - Fragenkatalog (JSONL, ~50 Fälle: positiv/authority/coverage/negativ) mit dem Owner anlegen.
   - Katalog teilen: python3 validate_catalog.py --catalog <katalog> --split --out-dir <ordner>
     (Kalibrierung zum Wählen, Holdout nur zum Bestätigen).
   - Messen: python3 validate_catalog.py --root . --catalog <kalibrierung> --explain
     Ziele gehören zum Vault: Die erste Messung ist die Baseline, das Gate prüft sie
     (--min-r10, --min-mrr). Verfehlte Fälle nach Klasse nachziehen
     (nicht_im_index, vokabular, fenster, ranking).
   - Antwortstatus bei belegt nicht blind vertrauen: Die Suche verbindet Begriffe mit ODER
     und findet fast immer etwas. unmatched_terms, top1_missing_terms und term_coverage lesen.
   - Antwort-Tor-Regel nur nach Messung: --sweep-gate am Kalibrierungsteil, am Holdout
     bestätigen, dann [rank] abstain_min_len / abstain_max_coverage setzen.

7. GRAPH (optional, nie als Belegquelle)
   - Nur auf ausdrückliche Freigabe; Dauer vorher nennen (≈0,3 Dokumente/s mit Ollama).
     wikitila_graph.py run --dry-run zeigt den Plan ohne Aufruf.
   - Backend: Ollama (lokal) oder OpenAI-kompatibel. Ein Cloud-Backend braucht die ausdrückliche
     Freigabe des Owners (--allow-cloud): Der Kopf jedes Dokuments verlässt den Rechner.
     Reasoning-Modelle: Reasoning über --extra-json abschalten.
   - wikitila_graph.py run --model <modell>, dann build, dann wikitila.py build.
   - Nachweis: status zeigt Entitäts-Zuordnungen > 0 und keinen Graph-Hinweis.

MELDE AM ENDE (Beleg je Zeile):
- Werkzeug: Version, Plattform, doctor (ok oder Befunde)
- Index: Dateien, Abschnitte, Drift (Exit-Code von check), lint --all (Verstöße/Hinweise)
- Graph (falls gebaut): Backend, Dokumente, Zuordnungen, Graph-Hinweise
- Abnahme: R@10, MRR, Passagen, Antwortstatus, Negativ — gegen die Ziele des Vaults
- Offene Punkte und Entscheidungen des Owners
Regeln: nie auf einem echten Vault evaluieren/testen; nie Negativ-Teststichwörter in indexierte Doku schreiben.
```

Tipp: `coverage "Frage"` prüft die Antwortabdeckung vorab ohne Ranking — nützlich, wenn ein Agent eine Frage als unbeantwortbar einstuft.

## 0b. Upgrade-Prompt — vorhandenes LLM-Wiki/Second Brain auf den Wikitila-Stack heben

Für eine **Migration** (alte Suchschicht `sbs_search.py`/`second_brain_stack`, `.sbs/`, `SBS_*`, oder ein bestehendes Second Brain ohne Beleg-Suche) kopiere diesen Block in ein beliebiges Agent-Harness:

```text
Hebe dieses vorhandene LLM-Wiki/Second Brain auf den LLM-Wikitila-Stack und prüfe die Integration.
Wahrheitsquelle: https://github.com/Agantila/LLM-Wikitila (docs/ + skills/llm-wikitila/).

SCHRITT 0 — BESTAND AUFNEHMEN (erst inventarisieren, nichts löschen):
- Alte Suchschicht vorhanden? (sbs_search.py, second_brain_stack, .sbs/, SBS_ROOT/SBS_NUM_*)
- Wo liegt der bestehende Index? (.sbs/index.db oder .wikitila/index.db)
- Gibt es graphify-out/graph.json? (nicht überschreiben, vorher sichern)
- Gibt es authority_register.json? Welche Einträge, welche authority_confirmed?
- Welche Doku verweist auf die alte Suchschicht (Befehle, Pfade, Env-Variablen)?
- Lokale Änderungen am Werkzeug-Klon? (git status, git log origin/main..HEAD)
  Ungepushte Fixes vor dem Ersetzen einsammeln und upstream melden — sonst gehen sie verloren.
  Zwei Werkzeugkopien? → eine, versioniert. Plattform: unter Windows python oder py -3.

SCHRITT 1 — MIGRIEREN:
- git clone https://github.com/Agantila/LLM-Wikitila.git  (oder ./install.sh <ordner>).
- Index-Ort .wikitila/index.db; .wikitila/ in .gitignore. Altes .sbs/ erst nach Rückfrage archivieren/löschen.
- wikitila.toml nur mit echten Abweichungen anlegen; SBS_* → WIKITILA_* ersetzen.
- graph.json bleibt unter graphify-out/ und wird beim Build nur eingelesen — vor jedem Build sichern.
- Graph vorhanden: wikitila_graph.py migrate-cache (berichtet alte Caches; --write schreibt um).

SCHRITT 2 — INDEX & VERIFIKATION:
- wikitila.py --root <ordner> build   (baut bei geändertem Indexformat vollständig neu; status zeigt es vorher)
  Im build-Bericht die Zahl „entfernt“ prüfen: Versteckte Ordner sind seit 0.5.0 nicht mehr im
  Index — bei Bedarf [corpus] include_hidden setzen oder den Ordner sichtbar anlegen.
  Der build-Bericht meldet außerdem PDFs ohne installiertes pypdf sowie verschlüsselte, beschädigte oder
  textlose Office-Dateien („nicht extrahierbar“) — pypdf nachinstallieren oder die Datei reparieren, dann build.
- wikitila.py --root <ordner> manifest
- wikitila.py --root <ordner> check    (Exit 0 = aktuell; Exit 1 = Drift → build wiederholen)
- wikitila.py --root <ordner> doctor   (kein BEFUND)
- Suchproben: 5–10 echte Fragen gegen bekannte Antworten; coverage "Frage" für Unbeantwortbares.

SCHRITT 3 — REFERENZEN NACHZIEHEN:
- Doku-Verweise auf die alte Suchschicht auf wikitila.py/--root/WIKITILA_* umstellen.
- MASTER.md/Übersicht, Setup- und Betriebsdoku, Skill-Dateien prüfen; tote Pfade ersetzen.
- AGENTS.md/CLAUDE.md nur mit Freigabe ändern.

SCHRITT 4 — SCHREIB-VERTRAG:
- Frontmatter-Minimalprofil wie im Setup-Prompt: Pflicht `title`/`description`
  als flache Zeilen, `description` in Anführungszeichen (Doppelpunkt-Falle).
  Der Index liest nur title/description/status/superseded_by.
- Die Konvention in AGENTS.md/CLAUDE.md verankern (mit Freigabe) — sonst sehen
  Agenten die Pflicht nicht und neue Dateien entstehen schemafrei.
- wikitila.py lint --all als Soll-Ist-Report über den Bestand ausführen;
  Verstöße priorisiert nachziehen (Pflichtfelder/Ausnahmen/Workflow-Status in wikitila.toml, [lint]).
- Abnahme-Katalog um einen Fall ergänzen, dessen Antwort nur über description
  oder status erreichbar ist.

SCHRITT 5 — ABNAHME:
- Fragenkatalog (JSONL, ~50 Fälle) übernehmen oder anlegen, dann teilen:
  validate_catalog.py --split --out-dir <ordner> (Kalibrierung und Holdout).
- python3 validate_catalog.py --root . --catalog <kalibrierung> --explain
  Ziele gehören zum Vault (erste Messung = Baseline, Gate mit --min-r10/--min-mrr).
- Antwort-Tor-Regel nur nach Messung (--sweep-gate am Kalibrierungsteil, am Holdout bestätigen).
- Verfehlte Fälle analysieren (Register, Scope, tote Pfade) und nachziehen.

MELDE AM ENDE: was migriert wurde, Werkzeug (Version, Plattform, doctor), Index-Stand, Drift,
Messwerte gegen die Ziele des Vaults, offene Punkte.
Regeln: nie auf einem echten Vault evaluieren/testen; alte Artefakte erst nach Freigabe löschen.
```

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
- **`score` ist ein RRF-Rangwert** — niemals als Confidence oder Prozentzahl ausgeben.
- **Kein Zurückschreiben** automatisch erzeugter Antworten als neues Wissen, ohne menschliche Prüfung.

## 4. Authority-Register pflegen

- **Vorschlagen:** neuer Eintrag mit `authority_confirmed: false`, `note` mit Beleg (id, scope, canonical, owner).
- **Nur der menschliche Owner** setzt `authority_confirmed: true`, `verified_at`, `authority`, `supersedes`.
- Ablösung zusätzlich im Frontmatter der Dateien (`supersedes`/`superseded_by`) nachziehen.
- Monatlich `stale_after`-Termine prüfen.

## 5. Validierung

- Fragenkatalog (JSONL, Schema: `docs/validation.de.md`) anlegen, mit `--split` in Kalibrierung und Holdout teilen und mit `python3 validate_catalog.py --root . --catalog <kalibrierung> --explain` messen (Datei-Recall, Passagen-Präsenz, Coverage/Negativ, Antwortstatus; verfehlte Fälle nach Klasse).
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
- Negativ-Teststichwörter („Pinterest“, „Snapchat“ …) nie in indexierte Doku schreiben — danach sind sie im Korpus „vorhanden“ und die lexikalische Abstention erkennt sie nicht mehr.
- Der Index enthält Volltext → `.wikitila/` bleibt in `.gitignore`. `graphify-out/` (Graph-Cache, Rohantworten mit Dokumenttext) ebenso — `init` trägt beide ein, Bestandsordner einmal `init` laufen lassen.
- Bestands- und Messzahlen (Dateien, Knoten, Kanten, Katalogwerte) nicht in `AGENTS.md`/`CLAUDE.md` des Ziel-Ordners oder in Sitzungsnotizen als fester Wert festhalten: Sie altern bei jedem Lauf. Instruktionen verweisen auf den Live-Abruf (`status`, `graphify-out/GRAPH_REPORT.md`).
- Eine geänderte Index-Option (`max_chunk_chars`, `min_chunk_chars`, `max_extracted_chars`, `frontmatter_fields`) wirkt erst mit dem nächsten `build`, der dann vollständig neu baut; `check`, `status` und `doctor` melden den Wechsel bis dahin (`options_changed`, `INDEX_OPTIONEN`).
- `check` endet seit 0.5.0 mit Exit 1 bei Drift (vorher 0 und nur Text) — Skripte, die 0 erwarten, anpassen.
- Versteckte Ordner sind seit 0.5.0 nicht im Index. Ein Generator-Ordner wie `.wikitila-parts/` fällt beim ersten `build` als „entfernt“ aus dem Index: ihn sichtbar anlegen oder in `[corpus] include_hidden` eintragen.
- Office-Dateien (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf`) werden direkt indexiert, `.pdf` nur mit `pip install pypdf`. Fehlt pypdf, bleiben PDFs als „nicht extrahierbar“ gemeldet, ohne den Build zu stören; `check` bleibt dann für sie ohne Drift, bis sich die Datei ändert oder pypdf installiert wird.

## 8. Eintrittsblock für den Vault (kopierfertig)

Diesen Block in `AGENTS.md` oder `CLAUDE.md` des Ziel-Ordners einfügen (nur mit Owner-Freigabe). Er hält für jede Sitzung fest, wie gesucht und wie geschrieben wird — ohne ihn sehen Agenten die Konventionen nicht, und ein Vault verliert wöchentlich Suchqualität.

```text
LLM-Wikitila — Suche und Schreibpflicht in diesem Ordner
- Suchen: python3 wikitila.py --root . search "Frage" -k 5 --json   (unter Windows: python oder py -3)
  Vor belastbaren Antworten: wikitila.py --root . check (Exit 0 = aktuell, Exit 1 = erst build).
- Antwortvertrag: Jede Aussage mit Datei, Überschrift und Originalpassage belegen.
  Status: belegt · widersprüchlich · belegt_gueltigkeit_unbestaetigt · nicht_belegt
  (nicht_belegt heißt „nicht belastbar belegt“, nie „existiert nicht“).
  belegt nicht blind vertrauen: unmatched_terms, top1_missing_terms und term_coverage lesen;
  fehlt ein Begriff oder passt die Passage nicht zur Frage, selbst Abstention erklären.
  score ist ein Rangwert, keine Confidence.
- Schreiben: Jede neue Markdown-Datei beginnt mit Frontmatter: title und description als flache
  Zeilen, description in Anführungszeichen (ein unquotierter Doppelpunkt bricht YAML); empfohlen
  status, type, tags. Nach dem Schreiben: wikitila.py --root . lint <datei>.
- Dokument ist überholt: im Frontmatter superseded_by auf die Nachfolgerin setzen.
- Bestands- und Graph-Zahlen (Dateien, Knoten, Kanten, Communities) gehören nicht in diese Datei —
  sie altern bei jedem Lauf. Live: wikitila.py --root . status und graphify-out/GRAPH_REPORT.md.
- Nie: Negativ-Teststichwörter in indexierte Doku schreiben; automatisch erzeugte Antworten
  ungeprüft als neues Wissen zurückschreiben; .wikitila/ oder graphify-out/ committen.
```

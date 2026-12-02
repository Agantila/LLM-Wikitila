# Plan: Offene Probleme aus Backlog und Projektgedächtnis — Fix-Release 0.7.0

**Datum:** 2026-12-01 (Sitzung geschlossen am 2026-12-02) · **Backlog:** B-050, B-062, B-063 bis B-070 (mit diesem Plan angelegt), B-010, B-012, B-015, B-016, B-021, B-022, B-039, B-061, B-013, B-043, B-014 · **Status:** 🟡 umgesetzt, am Referenz-Vault gemessen und lokal committet am 2026-12-02 (E1 bis E10 mit der Freigabe des Owners angenommen; noch nicht gepusht/veröffentlicht — Ergebnis und Abweichungen in Abschnitt 9) · **Branch:** `fix/offene-punkte-0.7.0`

Der Plan nimmt jeden Eintrag aus `pm/BACKLOG.md` (Offen) und aus `pm/memory/` zur Hand, prüft ihn am Code des Standes `5b181f4` (0.6.0) und führt ihn einem von vier Enden zu: **behoben mit Test**, **gemessen und geschlossen**, **als Entscheidung des Owners dokumentiert** oder **Regel ohne Handlungsbedarf** (Abschnitt 3). Alle Belege stammen von Scratch-Korpora in Temp-Ordnern und von Prototypen auf Kopien des Repos, nie von einem echten Vault.

---

## 1. Ziel und Abnahmekriterium

Nach 0.7.0 bleibt aus Backlog und Projektgedächtnis kein Problem ohne geprüften Stand. Der Schwerpunkt sind drei am Code belegte Fehler: Ein Register-Eintrag macht aus einer Frage **ohne jeden Texttreffer** ein `belegt` (B-050, V1/V2), konfigurierbare Index-Optionen sind ein **stilles No-op** (B-063, V4), und das Kodierungs-Gate aus `AGENTS.md` **läuft in der CI nicht** (B-064, V5). Dazu kommen die Reste aus dem Projektgedächtnis (kurze Abschnitte, Roh-Sicherung im Graphen, Gate-Werkzeug) und die PM-Lücke um den nur lokal gesetzten Tag `v0.6.0`.

### Abnahmekriterien (Definition of Done)

| Danach gilt | Woran es messbar ist |
|---|---|
| Ein Register-Eintrag hebt seine kanonische Datei nur bei **Wort-Treffer** in `id`, `scope`, `aliases`; `note` wirkt nicht | Test auf dem Beleg aus V1: Frage mit Wort nur aus `note` → `nicht_belegt`, 0 Treffer. „produkt“ trifft „Produktlinie“ nicht mehr |
| Negativfall „Zimbabwe“ des Beispielkatalogs antwortet `nicht_belegt` | `validate_catalog.py --gate`: Antwortstatus 6/7 (vor 5/7; übrig bleibt nur der Pinterest-Fall), nach dem neuen B-022-Fall 7/8; R@10 1,00 · MRR 1,000 unverändert |
| Geänderte Index-Optionen erreichen unveränderte Dateien | Test: `max_chunk_chars` 450 → 120, `build` → Vollneubau mit Meldung, Chunk-Zahl ändert sich; `check` meldet `options_changed` und Drift |
| Kein Text einer Datei geht beim Chunking verloren | Test: kurze Einleitung, Elternüberschrift, reine Kurzüberschrift erscheinen im Body des Nachbar-Chunks; `heading` bleibt die eigene Überschrift |
| Die CI führt alle sechs Gates aus | Schritt „Kodierung ohne UTF-8-Vorgabe“ auf `ubuntu-latest`; `tools/gates.sh` läuft sie lokal in einem Aufruf |
| Fehlgeschlagene Graph-Antworten liegen roh vor | `graphify-out/wikitila_fehlgeschlagen.jsonl` mit Textanfang und Zählwerten; Test mit Stub |
| Bestands- und Graph-Zahlen sind live abrufbar und nirgends als Zahl vorgeschrieben | `wikitila_graph.py stats --json` (Vertragstest); Eintrittsblock §8 trägt die Regel (DE+EN); keine „Referenzwerte (historisch)“ mehr in `docs/` |
| Backlog und Projektgedächtnis sind wahr | Jede offene ID hat einen Stand; drei veraltete Memory-Einträge sind korrigiert; `pm/STATUS.md` und Roadmap nennen 0.6.0 richtig |
| Alle sechs Gates grün | `tools/gates.sh`, außerdem Kodierungs-Gate einzeln (`env -u PYTHONIOENCODING …`) |

---

## 2. Verifikation am Code (Stand `5b181f4`, 2026-12-01)

Zeilennummern beziehen sich auf diesen Stand. Baseline vor der Arbeit: 181 Tests OK (`/usr/bin/python3 -m unittest test_wikitila`).

### 2.1 Befunde

| # | Befund | Beleg | Schwere |
|---|---|---|---|
| **V1** | **Register-Alias trifft über Teilstring und über den Freitext `note`; eine Frage ohne Texttreffer wird `belegt`** | `wikitila.py:143` baut `alias` aus `id + scope + note`; `:1070-1071` prüft `any(t in alias for t in qtoks)` (Teilstring); `:1074` setzt die kanonische Datei per `max(…, floor)` auch ohne Texttreffer. Scratch: Frage „Was sollen wir vor einem Release praufen“ — ohne Register `nicht_belegt`, 0 Treffer; mit Register (`note` enthält „praufen“) **`belegt`**, unpassende Datei auf Rang 1, `term_coverage` 0,0. „proj“ trifft „Projekt“ | Hoch |
| **V2** | **Der Negativfall „Zimbabwe“ ist nur deshalb `belegt`** | Variantenmessung (2.3): „produkt“ ist Teilstring von „Produktlinie“ (`scope`). Mit Wort-Treffer `nicht_belegt` — wie der Katalog erwartet. B-016 hat hier eine verursachende Wurzel | Hoch |
| **V3** | 0.6.0 (Confirmed-Boost) setzt auf V1 auf und ist ohne dokumentierte Katalogmessung | Commit `5b181f4`: 33 eingefügte, 3 entfernte Zeilen, ein Test auf künstlichem Korpus; `CHANGELOG` nennt den Alias „`id` + `scope` + `note`“; keine Sitzungsnotiz, kein Messwert in `pm/` | Mittel |
| **V4** | **Index-Optionen sind ein stilles No-op** | Scratch: `max_chunk_chars` 450 → 120, `build` meldet „0 neu/geändert“, 8 Abschnitte bleiben (längster 374), `check` „OK — kein Drift“, Exit 0. Erst nach Löschen der Indexdatei: 10 Abschnitte, längster 160. Ursache: `:691-693` überspringt unveränderte Hashes; die Optionen stehen nicht im Vergleich. Gleiche Klasse wie Memory `indexformat-hash-reicht-nicht` | Hoch |
| **V5** | **Kodierungs-Gate fehlt in der CI** | `.github/workflows/ci.yml` ohne `PYTHONIOENCODING`/`PYTHONUTF8`/`LC_ALL`; `AGENTS.md:60` behauptet „dieselben Gates“. Das Gate existiert nur als manueller Befehl | Mittel |
| **V6** | **`v0.6.0` ist leichtgewichtig, nur lokal, ohne PM-Nachtrag** | `git cat-file -t v0.6.0` → `commit` (`v0.5.0` → `tag`); Remote-Tags enden bei `v0.5.0`; `origin/main` = `ece6650`, lokal ein Commit vor; kein GitHub-Release; `pm/STATUS.md` nennt 0.5.0; die Roadmap-Zeile 0.6.0 beschreibt anderen Inhalt | Mittel |
| **V7** | Kurze Abschnitte ohne Überschrift und reine Kurzüberschriften entfallen weiterhin | `chunk_text` (`wikitila.py:402-425`): „Siehe Preise.“ vor der ersten Überschrift → 0 Chunks; „## Schrift · Bai Jamjuree“ (< 40 Zeichen) → 0 Chunks. Mit Überschrift und Inhalt bleiben sie seit B-018 — der Memory-Eintrag dazu ist veraltet | Mittel |
| **V8** | Fehlgeschlagene Graph-Antworten werden nicht roh gesichert; Reasoning beim OpenAI-Backend ohne Diagnose | `wikitila_graph.py:238-240` (80 Zeichen im Fehler), `:455-461` (200 Zeichen im Log); Payload `:215-217` ohne Reasoning-Schalter (bewusst `--extra-json` überlassen) | Mittel |
| **V9** | Inventur-Zahlen: Die Prompts leiten **nicht** dazu an, aber es gibt keine Regel und keine dokumentierte Live-Quelle | `docs/agentic-setup.*.md` §0, §0b, §8 ohne Treffer; `GRAPH_REPORT.md` in keiner Nutzerdoku; `status --json` kennt keine Knoten/Kanten/Communities; kein Zähl-Einzeiler dokumentiert | Niedrig |
| **V10** | Nutzerdoku trägt feste historische Messwerte entgegen `AGENTS.md` §6 | `docs/agentic-setup.de.md:208` („18/18 Tests … MRR 0,785“), `docs/validation.de.md:102-111` (Tabelle „Referenz-Messwerte“), `README.md:13-14` (Messwert-Tabelle) | Niedrig |
| **V11** | Katalogfeld `type` ist dokumentiert, wird aber nie geprüft — und ist bereits gedriftet | `docs/validation.de.md:15` nennt drei Werte; `golden_catalog.example.jsonl:7` nutzt `frontmatter`; `validate_catalog.py` liest `type` nicht | Niedrig |
| **V12** | Kein Test schützt das Demo-Korpus vor Negativ-Stichwörtern | grep heute 0 Treffer, aber ungeschützt (Memory `negativ-stichwoerter-nicht-indexieren`) | Niedrig |
| **V13** | B-012: kein Leistungsproblem | 10.000 Dateien, 50.000 Abschnitte (`tools/bench.py --keep`): Begriff mit 790 Treffern (1,6 %) p50 1,0 ms; Begriff in **allen** 50.000 Abschnitten p50 19,3 ms · p95 19,7 ms. Die 50 ms des Eintrags stammen aus einem älteren Stand | — |
| **V14** | Maskierung: keine Lücke in den Befehlsausgaben, zwei latente Stellen im Code | Sonde mit drei Secrets (Schlüssel, `password=`, E-Mail) in Titel, Beschreibung, erster Zeile, Überschrift, Body über 10 CLI-Aufrufe: 0 Treffer. Latent: `:1100` Decision-Kopf unmaskiert (nur mit `decision.enabled`), `:1518` Knoten-Label als Ersatztext in `status` | Niedrig |
| **V15** | `init` trägt `graphify-out/` nicht in die `.gitignore` des Ziel-Ordners ein | `wikitila.py:1955-1963` prüft nur `.wikitila/`. Der Cache enthält Dokument-Zusammenfassungen und Entitätsnamen; mit V8-Rohantworten auch Dokumenttext | Mittel |
| **V16** | Doku-Code-Drift aus 0.6.0 | `docs/authority-register.de.md` nennt nur `scope` als Alias; `confirmed_boost` steht in keiner Nutzerdoku; `config.example.toml:42,47` verweist auf eine nicht existierende „ADR-016“ (gemeint ist ADR-001) | Niedrig |

### 2.2 Befunde zu den Memory-Einträgen

Vollständig gelesen (23 Einträge). Drei sind **heute falsch** und werden mit diesem Plan korrigiert (Abschnitt 3.2): `kurze-abschnitte-werden-verworfen` (seit B-018 bleiben kurze Abschnitte mit Überschrift), `partner-klon-lokale-fixes` (B-028, B-034, B-035, B-037 sind erledigt; offen bleibt E11), `windows-python3-ist-store-stub` (seit PR #5 läuft die CI auf `windows-latest` grün).

### 2.3 Messungen und Prototypen (Scratch, 2026-12-01)

**Alias-Varianten am Demo-Korpus** (jeweils eigener Build):

| Variante | „Was kostet das Produkt in Zimbabwe?“ (erwartet `nicht_belegt`) | „Safe Zones … Pinterest“ | „Akzentfarbe der Marke“ (positiv) |
|---|---|---|---|
| 0 Ist-Zustand: `id+scope+note`, Teilstring | `belegt` ✗ | `belegt` ✗ | `belegt` ✓ Rang 1 (über Thema-Boost) |
| A Entwurf: `id+scope`, Wort-Treffer | `nicht_belegt` ✓ | `belegt` ✗ | `belegt` ✓ Rang 1 (über Text) |
| B `id+scope`, Teilstring | `belegt` ✗ | `belegt` ✗ | `belegt` ✓ Rang 1 |
| C `id+scope+note`, Wort-Treffer | `nicht_belegt` ✓ | `belegt` ✗ | `belegt` ✓ Rang 1 |

Der Teilstring ist die Ursache des Fehl-`belegt`; der Positivfall hält Rang 1 ohne den Boost. Der Pinterest-Fall bleibt B-016 (echter lexikalischer Treffer, Hebel ist die Opt-in-Regel aus ADR-008).

**Prototyp Wort-Treffer** (Kopie des Repos, zwei Stellen gepatcht): 179 von 181 Tests grün, Demo-Gate R@10 1,00 · MRR 1,000 · `GATE: bestanden`, Antwortstatus 5/7 → 6/7 (Zimbabwe stimmt, Pinterest weicht weiter ab). Die zwei Fehlschläge sind Tests, die das alte Verhalten als Erwartungswert tragen (`test_sweep_trifft_dieselbe_entscheidung_wie_die_regel`: `negativ_basis` 2 → 1; `test_antwort_tor_regel_ist_opt_in`: Zimbabwe-Baseline `belegt` → `nicht_belegt`). Sie werden bewusst angepasst (Abschnitt 6).

**Prototyp „nichts entfällt“ in `chunk_text`**: 179 von 181 Tests grün, Demo-Korpus unverändert (8 Abschnitte, R@10 1,00). Die zwei Fehlschläge (`test_search_finds_section_and_heading`, `test_passage_widen_opt_in_kontext_und_dokumentreihenfolge`) zeigen die Falle: Im Prototyp nahm `head` die erste Zeile des verbundenen Abschnitts, und die Passage hieß „TikTok Specs“ statt „Safe Zones“. Spezifikation in AP 2b: `head` bleibt die eigene Überschrift.

**Katalogfall für B-022**: „Welche Preisfassung ist superseded“ → `widersprüchlich`, `resolved_by_authority` wahr, Nachfolgerin auf Rang 1; „superseded“ steht in keiner Textzeile des Demo-Korpus, nur im Frontmatter (`status`).

**Struktur von `graph.json`** (echter Lauf von `wikitila_graph.py build` im Scratch-Ordner): `nodes` mit `community`, `file_type`, `source_file`; `links`; `.graphify_labels.json` mit einem Eintrag je Community; `GRAPH_REPORT.md` mit der Zeile „`N nodes · M edges · K communities detected`“.

---

## 3. Abdeckung: jeder offene Punkt und jeder Memory-Eintrag

### 3.1 Backlog „Offen“

| ID | Art | Wohin | Paket |
|---|---|---|---|
| B-050 | Code (Ranking, Antwortstatus) | behoben | AP 1, ADR-014 |
| B-016 | Code + Messung | Die Fälle aus Register-Teilstring (V2) sind mit B-050 behoben; der Rest (echter lexikalischer Treffer) bleibt bei der Opt-in-Regel (ADR-008) und der Owner-Messung | AP 1, §8.2 |
| B-010 | Messung | Owner-Messung am RC; `confirmed_boost` in die Kalibrierung aufnehmen | §8.2 |
| B-015 | Code + Messung | Rest aus V7 behoben; `passage_widen` bleibt Opt-in bis zur Messung | AP 2, §8.2 |
| B-021 | Entscheidung nach Messung | Messinstrument als Opt-in; ADR-017 bleibt „vorgeschlagen“ bis zur Messung | AP 6, E5 |
| B-022 | Demo-Korpus, Test | behoben | AP 3 |
| B-012 | Messung | gemessen und geschlossen (V13); Messspalte im Benchmark | AP 3 |
| B-039 | Code (Opt-in) | umgesetzt als Opt-in | AP 5, ADR-016, E7 |
| B-061 | Code (optionale Komponente) | umgesetzt als Opt-in bzw. nur berichtend | AP 4, E6 |
| B-062 | Doku + Live-Quelle | umgesetzt | AP 4 (`stats`), AP 7 |
| B-013 | Entscheidung | Signierung: Vorbereitung liegt bei, Entschluss beim Owner | AP 8, E8 |
| B-043 | Entscheidung | nicht in 0.7.0 (Quelltext liegt dem Repo nicht vor) | E9 |
| B-014 | Entscheidung | nicht in 0.7.0 | E10 |
| B-063 … B-070 | neu aus diesem Plan | siehe Backlog | AP 2, AP 3, AP 4, AP 7, AP 8 |

### 3.2 Projektgedächtnis (23 Einträge)

| Eintrag | Stand | Folge |
|---|---|---|
| `kurze-abschnitte-werden-verworfen` | **veraltet** | korrigiert; Rest (ohne Überschrift) → AP 2b |
| `partner-klon-lokale-fixes` | **veraltet** | korrigiert; offen bleibt E11 → §8.3 |
| `windows-python3-ist-store-stub` | **veraltet** („nicht verifiziert“) | korrigiert: CI `windows-latest` seit PR #5 |
| `python3-im-path-ohne-sqlite` | offenes Problem | `tools/gates.sh` → AP 3 |
| `pythonioencoding-maskiert-kodierungstests` | offenes Problem | CI-Schritt → AP 3 |
| `indexformat-hash-reicht-nicht` | Regel; neue Instanz V4 | Verarbeitungs-Fingerabdruck + Wächtertest → AP 2 |
| `reasoning-modelle-liefern-kein-json` | offenes Problem („roh sichern“) | AP 4 |
| `katalog-answer-feld-war-ungeprueft` | Regel; nächste Instanz V11 | `type` wird geprüft → AP 3 |
| `maskierung-an-der-ausgabe` | Regel, eingehalten (V14) | Wächtertest + zwei latente Stellen → AP 3 |
| `negativ-stichwoerter-nicht-indexieren` | Regel, eingehalten (V12) | Wächtertest → AP 3 |
| `synthetische-lastkorpora` | Referenz | Messwert zu B-012 nachgetragen; Werkzeug ist `tools/bench.py` |
| `statistik-zahlen-nicht-in-instruktionen` | neu, offenes Problem | AP 4, AP 7 |
| `fts5-unindexed-ist-kein-index` | eingehalten (0 Fundstellen) | — |
| `chunk-summe-verschlechtert-ranking` | Regel; zweite Instanz V2 | Eintrag ergänzt; bleibt für B-010 |
| `schwellen-nur-mit-holdout-waehlen` | Regel | Frage zu 0.6.0 (V3) → Abschnitt 4 |
| `nie-auf-echtem-vault-testen`, `read-text-normalisiert-crlf`, `graphify-pypi-name`, `graphify-interna-concept-und-versteckte`, `workspace-einsatz-release-worktree`, `gh-konto-kommandobezogen-wechseln`, `abnahme-misst-bestand-nicht-zufluss`, `sub-agenten-spuren-mit-dateibesitz` | Regel oder Referenz ohne Handlungsbedarf | — |

---

## 4. Entscheidungen des Owners (vor der Umsetzung)

| # | Frage | Empfehlung | Auswirkung |
|---|---|---|---|
| **E1** | **Release-Schnitt:** `v0.6.0` vorher veröffentlichen (annotierter Tag, GitHub-Release, PM-Nachtrag) und dann 0.7.0 — oder nur 0.7.0 und den lokalen Tag zurückziehen? | **0.6.0 veröffentlichen.** Das Referenz-Vault des Owners läuft auf 0.6.0 und misst darauf; die Partnerinstallation braucht eine nachvollziehbare Stufe. Der Tag ist nicht gepusht, ein annotierter Tag ersetzt ihn ohne Folgen | Zwei Release-Schritte statt einem; die Baseline „0.6.0“ bleibt zitierbar |
| **E2** | Das Altverhalten (Teilstring) als Opt-in behalten? | **Ja, für einen Release:** `[authority] alias_match = "teilstring"`. Es ist der exakte Rückweg und die Vergleichsbasis für die A/B-Messung in §8.2 | Ein zusätzlicher Schlüssel; wird in 0.8.0 gestrichen |
| **E3** | Darf ein Alias-Treffer eine kanonische Datei **ohne Texttreffer** auf Rang 1 heben (`belegt`)? | **Ja, unverändert.** Das ist der Zweck des Registers: die vom Owner bestätigte Zuordnung Thema → Datei. Der Trace nennt ab 0.7.0 den auslösenden Alias. Alternative: nur mit mindestens einem Texttreffer — würde legitime Fälle verlieren (Test `test_authority_register_scope_surfaces_canonical`) | Antwortstatus-Logik bleibt; Transparenz steigt |
| **E4** | Kurze Abschnitte in den Nachbar-Chunks mischen und `INDEX_FORMAT` 4 → 5 in 0.7.0? | **Ja.** Jeder Inhalt bleibt auffindbar; das Demo-Gate ist unverändert; die Wirkung am Vault misst der Owner am RC | Einmaliger Vollneubau |
| **E5** | `[index] frontmatter_fields` als Opt-in-Instrument für B-021? | **Ja als Instrument; ADR-017 erst nach der Messung.** Ohne das Instrument bleibt die Entscheidung „tags/type indexieren“ unmessbar | Opt-in, Vorgabe leer; ADR-017 „vorgeschlagen“ |
| **E6** | Graph in 0.7.0: `stats`, `verify`, `--window`? | **Alle drei.** `stats` und `verify` sind modellfrei und getestet. `--window` ist Opt-in und am echten Modell **nicht verifizierbar** (kein Ollama hier) — der Owner prüft es am RC mit `--limit 3` | Fensterung gilt erst nach diesem Prüflauf als freigegeben |
| **E7** | `[privacy] mask_contacts` (E-Mail, Telefon, IBAN) als Opt-in? | **Ja.** Die Regeln von `mask_secrets` sind präzise; Kontaktdaten haben Fehlalarmrisiko auf Bestellnummern und Daten. Opt-in je Vault, ADR-016 | Neuer Schlüssel, Vorgabe `false` |
| **E8** | Release-Signierung (B-013)? | **Signierte Tags per SSH-Signatur** mit einem eigenen Signaturschlüssel (nicht die Deploy-Schlüssel), CI-Schritt `git verify-tag`, Abschnitt „Release prüfen“ in `SECURITY.md`. Lokal ist kein Signaturschlüssel konfiguriert — den erzeugt nur der Owner | Aufwand beim Owner: ein Schlüssel, einmal `git config gpg.format ssh` |
| **E9** | `wikitila-prep` ins Repo (B-043)? | **Nicht in 0.7.0.** Der Quelltext liegt dem Repo nicht vor; vor einer Aufnahme: Lieferung durch den Owner, Prüfung am Code, Neutralisierung (öffentliches Repo), ADR zur Sonderbrücke | Bleibt P3 mit klarem Kriterium |
| **E10** | Englische PM-Doku (B-014) und feste Messwerte im `README`? | **PM-Doku: nein** (keine externen Beitragenden). **README: Messwerte datiert behalten** („Stand v0.6.0, 2026-12-01“) — das öffentliche Schaufenster braucht Zahlen; in `docs/` werden sie durch Verweise auf CI und Status ersetzt | `AGENTS.md` §6 bleibt für `docs/` streng, `README` trägt datierte Werte |

**Zwei Fragen ohne Entscheidung (bitte kurz beantworten):**

- **F1 — `confirmed_boost = 0.0175`:** Wurde der Wert am Owner-Katalog gemessen (Kalibrierung und Holdout)? Im Repo steht dazu nichts (V3). Falls nein, geht er in die RC-Messung (§8.2) und wird dort bestätigt oder korrigiert.
- **F2 — Bestandszahlen im Referenz-Vault:** Der Eintrag B-062 nennt „auf Verweise umgestellt“. Soll der Eintrittsblock aus §8 der Doku dort eingetragen werden, sobald er die Regel trägt (AP 7), oder hat der Vault eine eigene Fassung, die nur ergänzt wird?

---

## 5. Lösungsdesign (Spezifikation bis zur Schnittstelle)

Reihenfolge der Umsetzung: **AP 8a → AP 1 → AP 3 → AP 2 → AP 6 → AP 5 → AP 4 → AP 7 → AP 8b.** AP 3 (Wächter) kommt früh, weil es die folgende Arbeit schützt. Jedes Paket endet mit grünen Gates und einem eigenen Commit.

### AP 1 — Register-Alias: Wort-Treffer über `id`, `scope`, `aliases` (B-050, Teil von B-016) · ADR-014

**Dateien:** `wikitila.py`, `config.example.toml`, `authority_register.example.json`, `docs/authority-register.de.md`/`.en.md`, `docs/operations.*.md` (Konfigurationstabelle), `test_wikitila.py`.

**Konfiguration** (`DEFAULTS["authority"]`, `config.example.toml`):

```toml
[authority]
alias_fields = ["id", "scope", "aliases"]  # Registerfelder mit Alias-Wirkung; "note" nur auf ausdrücklichen Wunsch
alias_match  = "wort"                       # "wort" oder "teilstring" (Verhalten vor 0.7.0; nur für Vergleich und Rückweg)
```

`check_cfg`: `alias_match` ∉ {`wort`, `teilstring`} oder ein Feld in `alias_fields` ∉ {`id`, `scope`, `aliases`, `note`} → `WikitilaError` (Exit 2).

**Register:** neues optionales Feld `aliases` (Liste von Wörtern oder Wortgruppen). Einträge, die kein Text sind, werden übersprungen und gemeldet (wie `supersedes`).

**Trefferregel in `search`** (ersetzt `wikitila.py:1070-1071`):

| Quelle | Regel bei `alias_match = "wort"` |
|---|---|
| `id`, `scope` | Wortmenge: trifft, wenn **mindestens ein** Frage-Token in der Token-Menge der Felder steht |
| `aliases` | Wortgruppe: trifft, wenn **alle** Wörter eines Eintrags in der Frage stehen (Ein-Wort-Eintrag = Wort-Treffer) |
| alle | Token über `tokens()` — dieselbe Normalisierung wie die Suche (NFC, Bindestriche, Kleinschreibung, Stoppwörter). `alias_match = "teilstring"` wiederholt die bisherige Regel |

**Boost unverändert:** `confirmed` → `confirmed_boost` (0.0175, F1), sonst 0.015 (E3).

**Schnittstellen:**

- `why` bleibt wortgleich („kanonisch (Thema im Register)“). Neu ist der Trace: `trace.authority` trägt `Register-Thema: <Dateiname> (Alias: schrift)` mit den getroffenen Begriffen.
- `doctor`, neuer Code `REGISTER_NOTE_OHNE_WIRKUNG` (Stufe `hinweis`): Anzahl der Einträge, deren `note` Wörter enthält, die in keinem wirksamen Alias-Feld stehen (wenn `note` nicht in `alias_fields`); Beispiel: „3 Einträge: `note` wirkt nicht als Alias (z. B. „akzentfarbe“, „schrift“) — bei Bedarf in `aliases` aufnehmen“.
- Doku (DE+EN): Feldtabelle um `aliases`; Abschnitt „Wirkung“ nennt die Trefferregel, beide Schlüssel, die Migration („Wörter aus `note`, die treffen sollen, nach `aliases` verschieben“) und `confirmed_boost` (V16). `config.example.toml:42,47`: „ADR-016“ → „ADR-001“.

**Kein `INDEX_FORMAT`-Sprung:** Die Änderung wirkt zur Laufzeit der Suche.

### AP 2 — Index-Optionen wirken, nichts entfällt, `INDEX_FORMAT = "5"` (B-063, B-070) · ADR-015

**Dateien:** `wikitila.py`, `config.example.toml`, `test_wikitila.py`, Doku (architecture, operations; DE+EN).

**2a Verarbeitungs-Fingerabdruck.** `build` schreibt in `meta` den Schlüssel `processing` mit den Optionen, die bestimmen, was aus einer **unveränderten** Datei entsteht: `index.max_chunk_chars`, `index.min_chunk_chars`, `corpus.max_extracted_chars`, `index.frontmatter_fields` (AP 6). Beim Start von `build` gilt: unterscheidet sich ein Wert → Vollneubau über denselben Pfad wie der Formatsprung, Meldung auf stderr: „Index-Optionen geändert (index.max_chunk_chars: 450 → 120): Vollneubau“. Fehlt der Schlüssel (Index vor 0.7.0), deckt der Formatsprung den Neubau ab.

| Befehl | Neues Verhalten |
|---|---|
| `check` | weicht `processing` ab → Drift (`True`); `check --json` trägt additive `options_changed: ["index.max_chunk_chars"]` |
| `status` | Hinweis „Index-Optionen weichen ab (max_chunk_chars 120 ≠ 450 beim Build) — `build` baut vollständig neu“; `status --json` ebenfalls `options_changed` |
| `doctor` | Code `INDEX_OPTIONEN` (Stufe `fehler`, da ein `build` nötig ist) |
| `TestJsonContract` | `check` und `status` um `options_changed` ergänzt (bewusst, einmalig) |

Scope-Optionen (`include_ext`, `extra_ignore`, `include_hidden`, Größengrenzen) heilen sich weiter selbst: eine Datei, die neu in den Scope rückt, hat keinen Hash-Eintrag; eine, die herausfällt, wird entfernt.

**2b `chunk_text`: nichts entfällt.** Ein Abschnitt, der zu kurz ist, um allein zu stehen (`len < min_chunk_chars` und einzeilig, oder ohne Überschrift), wird nicht verworfen, sondern **vorangestellt**:

1. Solche Abschnitte sammeln sich in der Reihenfolge des Dokuments.
2. Der nächste alleinstehende Abschnitt bekommt sie **vor seinen Text** gestellt. Sein `head` bleibt seine **eigene Überschrift** (das ist der Unterschied zum ersten, gescheiterten Prototyp).
3. Am Ende übrig gebliebener Text hängt am letzten Chunk; gibt es keinen, entsteht ein Chunk mit leerem `head`.

Damit stehen eine kurze Einleitung, eine Elternüberschrift ohne eigenen Text (`# TikTok Specs` vor `## Safe Zones`) und eine reine Kurzüberschrift im Body des Nachbar-Chunks (BM25-Gewicht 1) und sind auffindbar. `heading` in der Ausgabe ändert sich für bestehende Inhalte nicht.

**2c `INDEX_FORMAT = "5"`** wegen 2b (ADR-006). Meldung wie bisher: „Indexformat 4 → 5: Vollneubau“.

**2d Kein eigener `doctor`-Code** für unbeabsichtigte Änderungen an der Indexausgabe: Der Wächtertest (AP 3c) meldet sie zur Entwicklungszeit, nicht erst im Vault.

### AP 3 — Gates und Wächter (B-064, B-065, B-066, B-022, B-012-Messspalte)

**Dateien:** `.github/workflows/ci.yml`, `tools/gates.sh` (neu), `tools/bench.py`, `validate_catalog.py`, `golden_catalog.example.jsonl`, `test_wikitila.py`, `AGENTS.md`, Doku.

**3a CI-Schritt** im Job `test`, nur Linux (unter Windows gilt ohnehin die Systemcodepage):

```yaml
      - name: Kodierung ohne UTF-8-Vorgabe (nur Linux)
        if: runner.os == 'Linux'
        run: env -u PYTHONIOENCODING PYTHONUTF8=0 PYTHONCOERCECLOCALE=0 LC_ALL=C python -W error::ResourceWarning -m unittest test_wikitila
```

**3b `tools/gates.sh`** — alle sechs Gates in einem Aufruf, Interpreter wie in `install.sh` gewählt (`PYTHON` → `python3` → `python` → `py -3`, geprüft auf ≥ 3.11 und sqlite3/FTS5). Eine Zeile je Gate mit ✅/❌ und der `Ran N tests … OK`-Zeile; Exit 1, wenn eines fehlschlägt. Statische Prüfung: `ruff` im PATH, sonst `uvx ruff@0.17.6`, sonst ❌ mit Hinweis (`--ohne-ruff` überspringt ausdrücklich und meldet ⚠️). Bash-Logik der Interpreterwahl wird aus `install.sh` übernommen, nicht geteilt — an der Hülle ändert dieses Paket nichts, sie ist in der CI über den Installer-Rauchtest auf beiden Plattformen gedeckt. `AGENTS.md` §4 nennt das Skript zuerst.

**3c Wächtertests** (alle synthetisch, in `test_wikitila.py`):

| Test | Hält fest |
|---|---|
| `test_negativstichwoerter_nicht_im_demo_korpus` | Die Kennwörter der Negativfälle (Frage-Token, die in keinem Positivfall vorkommen) stehen in keiner `.md`-Datei und in keinem Chunk des Demo-Korpus |
| `test_maskierung_alle_befehle` | Drei Secrets in Titel, Beschreibung, erster Zeile ohne Überschrift, Überschrift, Body: in `search`, `coverage`, `status`, `manifest`, `check`, `doctor`, `lint --all` (`--json` und Text) steht keines |
| `test_index_fingerabdruck` | SHA-256 über `(path, title, head, body)` aller Zeilen eines festen Synthetik-Korpus gegen eine Konstante. Abweichung meldet: „Indexausgabe geändert — `INDEX_FORMAT` erhöht (ADR-006) und die Konstante aktualisiert?“ |
| `test_katalog_typ_geprueft` | `type` außerhalb der dokumentierten Werte → Warnung mit Zeile; leer oder fehlend bleibt erlaubt |

**3d B-022:** achte Zeile im Beispielkatalog — `{"q":"Welche Preisfassung ist superseded?","type":"frontmatter","kind":"authority","expect":["doku/preise_alt.md","doku/preise_aktuell.md"],"answer":"widersprüchlich","note":"Antwort nur über status erreichbar (B-022)"}` — plus Test, dass das Kennwort (`superseded`) in keiner Textzeile des Demo-Korpus steht, damit eine Korpusänderung den Fall nicht still entwertet.

**3e `tools/bench.py`:** Spalte „Suche, häufigster Begriff“ (100 % Treffer) neben p50/p95; `validate_catalog.py` prüft `type` gegen `stichwort · paraphrase · aktueller-stand · frontmatter` (Warnung, kein Fehler) und zählt `unbekannte_typen` im `--json`; `docs/validation.*.md` ergänzt `frontmatter`.

**3f Latente Maskierungsstellen:** `:1100` Decision-Kopf durch `mk()`; `:1518` Label durch `mk()`. Pfade bleiben wie bisher unmaskiert (Lesbarkeit).

### AP 4 — Graph-Werkzeug (B-061, B-067, B-062-Live-Quelle)

**Dateien:** `wikitila_graph.py`, `test_wikitila_graph.py`, `wikitila.py` (`cmd_init`), `docs/operations.*.md`, `SECURITY.md`, `skills/llm-wikitila/SKILL.md`.

**4a `wikitila_graph.py stats [--json]`.** Liest `graphify-out/graph.json` und `.graphify_labels.json`, ohne Graphify-Import. Text: „Graph: 5 Knoten, 0 Kanten, 5 Communities (5 Dokumente, 0 Entitäten)“. JSON: `present`, `nodes`, `links`, `communities` (Anzahl der verschiedenen `community`-Werte), `documents`, `entities`, `by_file_type`, `by_relation`. Ohne `graph.json`: `present: false`, Nullen, Exit 0 (der Graph ist optional). Unlesbar: Meldung, Exit 2. Vertragstest in `test_wikitila_graph.py`.

**4b Roh-Sicherung und Reasoning-Diagnose** (Memory `reasoning-modelle-liefern-kein-json`):

- Scheitert ein Dokument endgültig an `KeinJson`, hängt `run` eine Zeile an `graphify-out/wikitila_fehlgeschlagen.jsonl` (UTF-8; geschrieben im Sammel-Thread, nicht in den Workern): `path`, `versuch`, `modell`, `zaehl` (Token-Zählwerte), `reasoning_zeichen` (Länge eines Reasoning-Teils, falls die Antwort einen trägt), `text_anfang` (maximal 2 000 Zeichen), `zeit`. Höchstens 50 Textsicherungen pro Lauf, danach nur Zähler.
- Die `FERTIG`-Zeile nennt die Datei: „… Details in graphify-out/wikitila_run.log, Rohantworten in graphify-out/wikitila_fehlgeschlagen.jsonl“.
- Diagnose in `KeinJson`: Leere Antwort bei `completion_tokens > 0` oder ein Reasoning-Teil in der Antwort → „leere Antwort bei N completion_tokens — das Token-Budget ging vermutlich ins Reasoning; bei OpenAI-kompatiblen Backends per `--extra-json` abschalten (operations: Reasoning)“.
- `docs/operations` (DE+EN): Tabelle bekannter Schalter je Anbieter (`thinking.type: disabled`, `reasoning_effort: none/minimal`, `enable_thinking: false`, `chat_template_kwargs.enable_thinking: false`), jede Zeile mit dem Hinweis „anbieterspezifisch, vor einem Lauf mit `--limit 1` prüfen; strenge APIs lehnen unbekannte Felder mit HTTP 400 ab“. **Nicht verifiziert:** Die Tabelle stammt aus Dokumentationswissen, nicht aus einem Lauf — der Partner oder der Owner prüft sie am eigenen Backend.
- **V15:** `cmd_init` trägt `graphify-out/` zusätzlich in die `.gitignore` ein (idempotent, gleiche Mechanik, Kommentar „LLM-Wikitila-Graph (Cache, Rohantworten, nie committen)“); `init --json` meldet `gitignore_neu` wie bisher. Eintrittsblock §8: „Nie: … `.wikitila/` oder `graphify-out/` committen“. `SECURITY.md` (DE/EN): Umfang des Ordners.
- Die Rohdatei enthält Dokumenttext. Sie liegt im selben Ordner wie der Cache und unterliegt derselben Regel: lokal, nicht committen. Bestehende Ordner übernehmen den `.gitignore`-Eintrag durch einen erneuten `init`-Lauf (idempotent) oder von Hand.

### AP 4c — Fensterung `run --window` (B-061, Opt-in)

- `windows(text, max_chars=MAX_CHARS) -> list[str]`: Blöcke (leere Zeile, bevorzugt an Überschriften) werden gepackt, bis die Grenze erreicht ist; ein einzelner Block über der Grenze wird an Satzgrenzen geteilt. Jedes Fenster beginnt mit „Titel: … (Fenster i von n)“.
- Je Fenster ein Aufruf; Zusammenführung zu **einem** Cache-Eintrag: `summary` vom ersten Fenster mit Text, Entitäten nach (`name`, `type`) dedupliziert, Relationen nach (`source`, `target`, Modell-Relation) dedupliziert.
- Scheitert ein Fenster endgültig, scheitert das Dokument (kein halber Eintrag; der Lauf ist über den Cache fortsetzbar).
- Cache-Einträge aus Fensterung tragen `"window": true`; `run --window` behandelt Einträge ohne Merkmal als offen und extrahiert sie erneut. Ohne `--window` bleibt alles beim Alten.
- `--dry-run` nennt die Zahl der Aufrufe mit und ohne Fensterung.
- **Nicht verifizierbar hier:** Das Verhalten eines echten Modells über Fenstergrenzen. Freigabe erst nach dem Prüflauf des Owners (E6).

### AP 4d — `wikitila_graph.py verify [--json] [--verbose]` (B-061, nur berichtend)

Modellfrei, deterministisch, Standardbibliothek. Je Dokument mit Cache-Eintrag wird der **vollständige** extrahierte Text gelesen (nicht nur der Kopf):

| Prüfung | Klasse |
|---|---|
| Entität: jedes Wort des Namens steht im Text (Wortgrenze, Groß-/Kleinschreibung egal, normalisiert) | sonst `absent` |
| Relation zwischen zwei Entitäten: beide vorhanden und mindestens ein Vorkommen je Name innerhalb von 300 Zeichen | `supported` |
| beide vorhanden, nie nahe beieinander | `unsupported` |
| eine fehlt | `absent` |

Ausgabe: Zählungen je Klasse, die zehn häufigsten `absent`-Namen; `--json` mit `dokumente`, `entitaeten`, `relationen`, `beispiele`. Exit 0 immer — es ist ein Bericht, kein Tor (wie `coverage`).

### AP 5 — `mask_contacts` als Opt-in (B-039) · ADR-016

**Dateien:** `wikitila.py`, `config.example.toml`, `docs/operations.*.md`, `SECURITY.md`, `test_wikitila.py`.

```toml
[privacy]
mask_contacts = false   # Opt-in (ADR-016): E-Mail, Telefon, IBAN in Fundstellen; Fehlalarmrisiko auf Nummern im Inhalt
```

| Regel | Kandidat | Prüfung (gegen Fehlalarme) |
|---|---|---|
| E-Mail | lokal@domain.tld | keine weitere |
| Telefon | Ziffernfolge mit `+ ( ) / -` und Leerzeichen | 7 bis 15 Ziffern; beginnt mit `+` oder `0` **oder** enthält ein Trennzeichen; kein Datum (`JJJJ-MM-TT`, `TT.MM.JJJJ`, `TT/MM/JJJJ`) |
| IBAN | zwei Großbuchstaben, zwei Ziffern, Blöcke | Länge 15 bis 34 und Prüfziffer (mod 97) stimmt |

Ersatz wie bisher `[maskiert]`. Wirkung: eine zentrale Funktion `ausgabe_maskierung(cfg)` liefert die Maskierung für alle Textausgaben (search, coverage, status-Hinweise, doctor, lint); `mk` in `search` und die beiden Stellen aus 3f nutzen sie. Der Index bleibt unmaskiert.

**Abnahme gegen Fehlalarme:** keine Treffer auf `2026-11-30`, `30.11.2026`, `11/30/2026`, `549/899/1.199`, `1080 × 1920`, `3.11.14`, `#00DBDA`, `20261130` (Bestellnummer), `10 Prozent`, `52,50 Euro`. Treffer auf `+49 30 123456-78`, `0176 1234567`, `(030) 123 4567`, `+1 (415) 555-0132`, `name@example.com`, `DE89 3704 0044 0532 0130 00`.

### AP 6 — Frontmatter-Felder als Opt-in (B-021) · ADR-017 „vorgeschlagen“

```toml
[index]
frontmatter_fields = []   # weitere flache Frontmatter-Zeilen, die durchsuchbar sind (z. B. ["tags", "type"]); Opt-in
```

Werte der genannten Schlüssel werden — wie bereits `status` und `superseded_by` — an das Titelfeld gehängt (BM25-Gewicht 6). Unbekannte Schlüssel werden ignoriert, `lint` bleibt `.md`-only, Listen in Blöcken bleiben außerhalb (dokumentiert, F3). Die Änderung des Wertes löst über 2a einen Vollneubau aus. `docs/architecture.*.md`: die indexierten Felder samt Opt-in.

### AP 7 — Doku: Inventar-Zahlen und feste Messwerte (B-062, B-068)

- **Eintrittsblock §8** (`docs/agentic-setup.*.md`): neue Zeile „Bestands- und Graph-Zahlen (Dateien, Knoten, Kanten, Communities) gehören nicht in diese Datei — sie altern bei jedem Lauf. Live: `wikitila.py --root . status` und `graphify-out/GRAPH_REPORT.md`.“
- **`docs/operations.*.md`:** neuer Abschnitt „Zahlen live abrufen“: `status`, `status --json` (Schlüssel), `manifest --json`, `graphify-out/GRAPH_REPORT.md` (Summary-Zeile), `wikitila_graph.py stats`, `wikitila_run_summary.json`.
- **Feste Messwerte raus aus `docs/`:** `agentic-setup` §5, `validation` („Referenz-Messwerte“) → Verweis auf CI und `pm/STATUS.md`; qualitative Lehren bleiben. `README`: Messwerte mit Datum und Version (E10).
- `AGENTS.md` §6: ein Satz zur Generalisierung auf Instruktionen des Ziel-Ordners. Review-Metaprompt Phase F: Prüfpunkt „Inventur-Zahlen in `AGENTS.md`/`CLAUDE.md` des Ziel-Ordners?“.
- `skills/llm-wikitila/SKILL.md`: `stats` und `verify`.

### AP 8 — PM-Nachtrag 0.6.0 und Release 0.7.0 (B-069, B-013)

**8a Nachtrag 0.6.0 (PM-Arbeit):** Mit diesem Plan bereits geschehen — ROADMAP-Zeile 0.6.0 nennt den Inhalt des Tags, `pm/STATUS.md` steht auf 0.6.0 mit dem Vermerk „nur lokal“, Backlog B-010 trägt den Hinweis auf `confirmed_boost`, die Rekonstruktion aus dem Commit steht in `pm/STATUS.md` („Zuletzt erledigt“) und in der Sitzungsnotiz zu diesem Plan. Nach E1 offen: annotierter Tag, GitHub-Release, Push von `main`.

**8b Release 0.7.0:** `__version__ = "0.7.0"`; `CHANGELOG.md` `[Unreleased]` → `0.7.0` mit Migrationsblock: `INDEX_FORMAT` 4 → 5 (Partner: 3 → 5), Alias-Regel geändert (Ranking, Antwortstatus), neue Schlüssel (`alias_fields`, `alias_match`, `frontmatter_fields`, `mask_contacts`), `check --json`/`status --json` um `options_changed`, `init` trägt `graphify-out/` ein. Anschließend `CONTRIBUTING.md` Release-Checkliste um „Tag signiert (E8)“ und „RC-Messung des Owners abgeschlossen (§8.2)“ ergänzen.

---

## 6. Tests

Alle über die eine Gate-Datei `python3 -m unittest test_wikitila`, synthetisch, ohne Netz, ohne Graphify (Stubs).

| Paket | Neue Tests | Geänderte Tests |
|---|---|---|
| **AP 1** | `test_alias_kein_teilstring_und_kein_notiztext` (Beleg V1: `note`-Wort ohne Texttreffer → `nicht_belegt`, 0 Treffer; „produkt“/„Produktlinie“); `test_alias_feld_und_wortgruppe` (`aliases: ["Marke", "Akzentfarbe"]` trifft, „Markenartikel“ nicht; Wortgruppe nur bei allen Wörtern); `test_alias_altverhalten_nur_opt_in` (`alias_match = "teilstring"` + `note` ergibt das Verhalten von 0.6.0); `test_check_cfg_alias_werte` (Exit 2); `test_doctor_hinweis_notiz_ohne_aliaswirkung`; `test_trace_zeigt_alias_begriffe` | `test_sweep_trifft_dieselbe_entscheidung_wie_die_regel` (`negativ_basis` 2 → 1, R1-Zellen neu abgeleitet), `test_antwort_tor_regel_ist_opt_in` (Zimbabwe-Baseline `nicht_belegt`) |
| **AP 2** | `test_index_optionen_aenderung_erzwingt_neubau` (V4 nachgestellt: Meldung, Chunk-Zahl, `check` → Drift und `options_changed`, `status`-Hinweis, `doctor` `INDEX_OPTIONEN`); `test_kurzer_text_ohne_ueberschrift_wandert_in_den_nachbarchunk` (Einleitung, Elternüberschrift, reine Kurzüberschrift, Endrest; `heading` bleibt „Safe Zones“/„Abschnitt 1“); `test_indexformat_5_erzwingt_vollneubau` | `TestJsonContract` (`check`, `status` + `options_changed`) |
| **AP 3** | `test_negativstichwoerter_nicht_im_demo_korpus`; `test_maskierung_alle_befehle`; `test_index_fingerabdruck`; `test_katalog_typ_geprueft`; `test_katalogfall_status_nur_ueber_frontmatter`; `test_gates_skript_waehlt_interpreter` (Store-Stub-Fall wie im Installer-Rauchtest) | `test_validate_catalog_gate` (8 Fälle, Antwortstatus 7/8) |
| **AP 4** | `test_stats_liest_graph_json` (mit und ohne Datei, unlesbar); `test_fehlgeschlagene_antwort_wird_roh_gesichert` (Stub liefert leeren Text bei `completion_tokens > 0` → Zeile mit Diagnose); `test_openai_payload_ohne_extra_json_ohne_reasoning_schalter` (hält den bewussten Verzicht fest); `test_fenster_teilt_an_ueberschriften`; `test_fenster_merge_zu_einem_cache_eintrag`; `test_fenster_ein_fenster_scheitert_dokument_scheitert`; `test_verify_klassifiziert_supported_unsupported_absent`; `test_init_traegt_graphify_out_in_gitignore` | Graph-Stub-Fixtures um das `window`-Merkmal |
| **AP 5** | `test_mask_contacts_opt_in_teilt_nicht_zur_vorgabe`; `test_mask_contacts_keine_fehlalarme` (Negativliste); `test_mask_contacts_trifft_kontaktdaten` (Positivliste, inkl. falscher IBAN-Prüfziffer) | `test_f2_secret_in_first_line_masked_everywhere` (um Kontakt-Secrets erweitert, nur mit Opt-in) |
| **AP 6** | `test_frontmatter_fields_opt_in` (ohne: unverändert; mit `["tags"]`: Frage nach einem Tag findet die Datei; Optionswechsel → Vollneubau) | `TestJsonContract` unverändert |
| **AP 7, 8** | `test_doku_ohne_feste_messwerte` (grep-artig: in `docs/` kein „Referenzwerte (historisch)“, kein „n/18 Tests“) | — |

---

## 7. Risiken und Rückweg

| Risiko | Gegenmaßnahme | Rückweg |
|---|---|---|
| **Ranking verschiebt sich durch die Alias-Regel** (kanonische Dateien, die bisher über Teilstring oder `note` oben lagen, verlieren den Boost) | RC-Messung des Owners am geteilten Katalog (§8.2); `doctor`-Hinweis nennt die Wörter aus `note`; `aliases` gezielt pflegen | `alias_match = "teilstring"`, `alias_fields = ["id", "scope", "note"]` — exaktes Verhalten von 0.6.0 |
| **Ranking verschiebt sich durch 2b** (mehr Text im ersten Chunk) | Demo-Gate unverändert (belegt); `--explain` am RC | `git checkout v0.6.0` + `build` (Format 4) |
| **Vollneubau 4 → 5 beim ersten `build`** | Erwartet und gemeldet; Dauer im Rahmen des letzten Sprungs (unter 2 s je 10.000 Dateien) | siehe oben; `embed` danach Vektoren neu erzeugen |
| **Fingerabdruck-Wächtertest schlägt bei jeder beabsichtigten Änderung an** | Fehlermeldung nennt den nächsten Schritt (`INDEX_FORMAT`, Konstante); Konstante ist eine Zeile | Konstante zurücksetzen |
| **`mask_contacts` maskiert doch etwas Falsches** | Opt-in, Vorgabe aus; Negativliste im Test; dasselbe `[maskiert]` wie `mask_secrets` | `mask_contacts = false` |
| **Fensterung:** Modellantwort über Fenstergrenzen schlechter, Kosten je langem Dokument multipliziert | Opt-in; `--dry-run` nennt die Aufrufzahl; Freigabe erst nach Prüflauf des Owners (E6) | `--window` weglassen; Einträge mit `window: true` bleiben gültig |
| **Rohantworten enthalten Dokumenttext** | nur bei endgültigem Scheitern, maximal 50 Textsicherungen, 2 000 Zeichen; `.gitignore`-Eintrag durch `init` (V15); `SECURITY.md` | Datei löschen; `run` ohne die Datei nicht blockiert |
| **`tools/gates.sh` unter Windows (Git Bash)** | POSIX-Logik wie `install.sh`; im Installer-Rauchtest der CI mitlaufen lassen | Einzelbefehle aus `AGENTS.md` §4 |
| **`type`-Prüfung warnt auf bestehenden Owner-Katalogen** | Warnung, kein Fehler, kein Gate-Kriterium | — |

---

## 8. Rollout in Stufen (der Agent misst nie auf dem echten Vault)

### 8.1 Stufen

1. **AP 8a** (PM-Nachtrag) sofort nach E1 — die Doku sagt die Wahrheit, bevor Code folgt.
2. **AP 1 und AP 3** auf dem Branch `fix/offene-punkte-0.7.0`; Gates nach jedem Paket.
3. **AP 2, 6, 5, 4, 7**; nach AP 4 steht der **Release-Kandidat** (`v0.7.0-rc1` als Branch-Ref, kein Tag).
4. **Owner-Messung am RC** (8.2) — Voraussetzung für den Tag.
5. **AP 8b:** Version, Changelog, PR, CI (Linux + Windows), Merge, signierter Tag (E8), GitHub-Release, Release-Worktree umstellen.
6. **Partnerinstallation** (8.3).

### 8.2 Messprotokoll für den Owner (Referenz-Vault)

Der RC bekommt eine **eigene Indexdatei**, damit der nächtliche Build auf 0.6.0 unberührt bleibt:

```bash
git -C <repo> worktree add ../LLM-Wikitila-rc fix/offene-punkte-0.7.0
cp <vault>/wikitila.toml /tmp/wikitila-rc.toml      # darin [index] db = ".wikitila/index-rc.db" setzen
export WIKITILA_CONFIG=/tmp/wikitila-rc.toml
RC=../LLM-Wikitila-rc
python3 $RC/wikitila.py --root <vault> build && python3 $RC/wikitila.py --root <vault> check && python3 $RC/wikitila.py --root <vault> doctor

# A) Altverhalten mit demselben RC (0.6.0-Regel): zweite Config = Kopie der RC-Config mit
#    alias_match = "teilstring" und alias_fields = ["id", "scope", "note"] → Vergleich über dieselbe Indexdatei
cp /tmp/wikitila-rc.toml /tmp/wikitila-alt.toml
WIKITILA_CONFIG=/tmp/wikitila-alt.toml python3 $RC/validate_catalog.py --root <vault> --catalog <kalibrierung> --explain --json > /tmp/rc_alt.json
# B) Neues Verhalten (Vorgabe)
WIKITILA_CONFIG=/tmp/wikitila-rc.toml python3 $RC/validate_catalog.py --root <vault> --catalog <kalibrierung> --explain --json > /tmp/rc_neu.json
# C) Holdout einmal, erst nach festgelegtem Stand
python3 $RC/validate_catalog.py --root <vault> --catalog <holdout> --min-r10 <baseline> --min-mrr <baseline>
```

**Vorschlag für die Abnahme des RC (der Owner setzt die Zahlen):** R@10 nicht unter der Baseline; MRR nicht unter Baseline minus 0,005 **nach** Pflege der `aliases`; Antwortstatus-Übereinstimmung nicht unter der Baseline; Zahl der Negativfälle mit `belegt` sinkt. Dazu: `--explain`-Klassen vergleichen (Hebel für B-010 und B-015), `passage_widen = 1` gegen `0` messen, `frontmatter_fields = ["tags", "type"]` gegen leer (Entscheidung über ADR-017), `confirmed_boost` bestätigen (F1), `--limit 3` für `--window` am eigenen Ollama (E6).

### 8.3 Partnerinstallation (Windows, Klon 0.4.1 mit fünf lokalen Fixes)

1. Vor jedem Wechsel die lokalen Commits sichern: `git format-patch origin/main..HEAD` (E11). Die fünf Fixes sind upstream in 0.4.2/0.5.0 enthalten (B-028, B-034, B-035, B-037); Vergleich und Bescheid an den Partner.
2. Auf den Release-Stand wechseln; vor dem ersten `build` `[corpus] include_hidden = [".wikitila-parts"]` setzen (ADR-011).
3. `migrate-cache --write`, `wikitila_graph.py build`, `wikitila.py build` (Format **3 → 5**: ein Vollneubau), `check`, `doctor`, `status`.
4. Register prüfen: `doctor` zeigt `REGISTER_NOTE_OHNE_WIRKUNG`; Wörter aus `note` nach `aliases` verschieben, wo sie treffen sollen. Danach Katalog messen (Ziele je Vault).
5. Graph-Lauf mit `--extra-json` für Reasoning (operations: Tabelle), `--dry-run` zuerst; bei `KeinJson` jetzt mit Rohantworten in `wikitila_fehlgeschlagen.jsonl`.

---

## 9. Ergebnis (nach Abschluss)

**Umgesetzt am 2026-12-02** nach der Freigabe des Owners („Tue was notwendig ist …“ auf die Entscheidungstabelle: E1 bis E10 gelten als angenommen, F1 und F2 nach den Empfehlungen), anschließend am Referenz-Vault gemessen und lokal auf `fix/offene-punkte-0.7.0` committet (Push, PR und Release-Kette warten auf Freigabe). 208/208 Tests, alle sechs Gates grün (`tools/gates.sh`), `__version__ = "0.7.0"`, CHANGELOG-Eintrag mit Migrationsblock.

| Paket | Stand | Nachweis |
|---|---|---|
| AP 1 Register-Alias (ADR-014 angenommen) | ✅ | `load_register` mit `alias_woerter`/`alias_gruppen`, `search` mit Wort-Treffer, `check_cfg` für `alias_fields`/`alias_match`, `doctor` `REGISTER_NOTE_OHNE_WIRKUNG`; `TestFix070` (6 Tests) |
| AP 2 Optionen + Chunking (ADR-015 angenommen) | ✅ | `VERARBEITUNGSOPTIONEN`, `meta.processing`, Vollneubau mit Meldung, `options_changed` in `check`/`status`, `INDEX_OPTIONEN` in `doctor --fix`; `chunk_text` mit Mitnahmeregel; `INDEX_FORMAT = "5"`; `TestJsonContract` erweitert |
| AP 3 Gates und Wächter | ✅ | CI-Schritt Kodierung (Linux), `tools/gates.sh`, `TestWaechter070` (7 Tests), achter Katalogfall, `type`-Prüfung mit `unbekannte_typen`, bench-Spalte, beide latenten Maskierungsstellen über `ausgabe_maskierung` |
| AP 4 Graph-Werkzeug | ✅ | Sub-Agent, Diff vollständig gelesen (724 Zeilen Code, 421 Zeilen Tests), `stats`, `verify`, `run --window`, Roh-Sicherung `wikitila_fehlgeschlagen.jsonl`, Reasoning-Diagnose; `init` trägt `graphify-out/` in die `.gitignore` ein (Test + CI-Rauchtest) |
| AP 5 `mask_contacts` (ADR-016 angenommen) | ✅ | `ist_telefon`/`ist_iban`/`mask_kontakte`/`ausgabe_maskierung`, Positiv- und Negativliste, Opt-in-Test |
| AP 6 `frontmatter_fields` (ADR-017 vorgeschlagen) | ✅ als Messinstrument | `extract_source` liefert `fm`, `cmd_build` hängt die Werte ans Titelfeld, `check_cfg` prüft die Feldnamen |
| AP 7 Doku | ✅ | architecture, operations („Index-Optionen ändern“, „Zahlen live abrufen“, Reasoning-Tabelle als nicht verifiziert), validation, authority-register, agentic-setup (§5 ohne Referenzwerte, §8 mit Zahlen- und `graphify-out/`-Regel), SECURITY, README/benefits mit Datum und Version, SKILL, Metaprompt Phase F, AGENTS.md §3/§4/§6 — jeweils DE+EN synchron |
| AP 8b Release-Vorbereitung | ✅ | CHANGELOG 0.7.0, CONTRIBUTING (RC-Messung, signierter Tag, `gates.sh`), ADR-014/015/016 angenommen, Backlog, Roadmap, Status, Sitzungsnotiz |

**Abweichungen vom Plan (alle bewusst):**

1. **Telefonregel schärfer als in AP 5 formuliert.** „Oder enthält ein Trennzeichen“ allein traf Jahresbereiche („2019 - 2024“) und Beträge („1000 - 5000 Euro“). Jetzt: führende `0`, `+` oder `(` **und** Trennzeichen (mit `+` auch ohne), Ketten aus drei oder mehr Zahlengruppen mit Schrägstrich abgelehnt, Datumsform `TT-MM-JJJJ` ergänzt. US-Nummern ohne führende Null (`555-0132`) und reine Ziffernfolgen ohne Trennzeichen werden nicht erkannt — dokumentiert in operations und ADR-016.
2. **Ein Wortlaut statt zweier.** Der `status`-Hinweis nutzt dieselbe Form wie `build` und `check`: „Index-Optionen weichen ab (index.max_chunk_chars: 450 → 120) — `build` baut ihn vollständig neu“ (Plan: „max_chunk_chars 120 ≠ 450 beim Build“). Die `doctor`-Stufe heißt wie im Code `befund`, nicht `fehler`.
3. **Ein Index ohne Fingerabdruck bei aktuellem Format gilt als abweichend** und wird vollständig neu gebaut (nicht nur über den Formatsprung abgedeckt): Der Zustand ist nicht einzuordnen, und ein Neubau ist der sichere Weg.
4. **Kurzabschnitte mit Überschrift und kurzem Inhalt** („## Ende“ + eine Zeile) sind jetzt ein eigener Chunk; vorher fielen sie am Endfilter weg. Folgt der Regel „nichts entfällt“, war im Plan nicht ausdrücklich genannt.
5. **`top1_missing_terms` prüft gegen den unmaskierten Text.** Der Maskierungswächter zeigte: Ein maskierter Begriff wurde als „fehlt im Top-1-Ergebnis“ gemeldet. Zusatz, nicht im Plan.
6. **`check_cfg` prüft die Namen in `frontmatter_fields`** (kein Doppelpunkt, kein Leerzeichen) — Zusatz gegen stille Wirkungslosigkeit.
7. **Negativ-Kennwörter als Tabelle im Test** (`NEGATIV_KENNWORTER`), nicht aus der Frage abgeleitet: Die Ableitung „Negativ-Token ohne Positiv-Token“ trifft auch Wörter, die der Demo-Korpus absichtlich teilt („safe zones“). Die Tabelle prüft zusätzlich, dass jedes Kennwort wirklich unmatched ist.
8. **`windows()` löst `MAX_CHARS` zur Laufzeit** und lässt keine Überschrift am Fensterende verwaist sein (Abweichung des Sub-Agents, übernommen).
9. **`test_doku_ohne_feste_messwerte`** prüft Formulierungen („Referenzwerte (historisch)“, „n/n Tests“) und die zwei Regelzeilen des Eintrittsblocks; Messwerte mit Datum und Version (README, benefits, Design-Entscheidungen) sind erlaubt.
10. **Fund der RC-Messung am realen Graph-Cache (behoben):** `wikitila_graph.py verify` (und `migrate-cache`) lasen alle `graphify-out/cache/*.json` einschließlich Graphifys AST-Code-Caches (`file_type: "code"`, kein `document`-Knoten) und `stat-index.json`, sodass `verify` 1.362 statt real 4 unlesbare Dateien meldete. Beide Befehle überspringen jetzt `stat-index.json`, und `verify` überspringt AST-Code-Caches (Regressionstest ergänzt; am realen Cache verifiziert: 1.504 Dokumente, 4 unlesbar).

**RC-Messung am Referenz-Vault (2026-12-02, isolierte Indizes in `/tmp`, Vault unverändert, 1.471 Dateien, 50 Fälle):**

- **Baseline 0.6.0 (`confirmed_boost = 0,03`):** R@1 0,81 · R@10 1,00 · MRR 0,889 · Passagen Top-1 voll 16/33 (48 %) · Status 29/44 · Negativ-FP 7/8 (Signal 8/8) · p50 4 ms / p95 23 ms.
- **0.7.0 mit alter Alias-Regel (nur Chunk-Mitnahmeregel):** R@1 0,83 · R@10 1,00 · MRR 0,903 · Passagen Top-1 voll 17/33 · Status 31/44.
- **0.7.0 Kandidat (neue Alias-Regel + Chunk-Mitnahmeregel):** R@1 **0,89** · R@10 **1,00** · MRR **0,931** · Passagen Top-1 voll **18/33 (55 %)** · Status **31/44** · Negativ-FP 7/8 (Signal 8/8, unverändert — ADR-005/B-016) · p50 4 ms / p95 27 ms · keine Regression (3 Fälle stiegen auf Rang 1; `explain`: Ranking 5 → 2, Fenster 2). Split-Validierung: Kalibrierung (n=29) R@1 0,862 / MRR 0,914, Holdout (n=7) **R@1 1,000 / MRR 1,000**.
- **Opt-ins am RC:** `passage_widen = 1` hebt volle Passagen Top-1 von 18/33 (55 %) auf **22/33 (67 %)** ohne Recall-Verlust; `frontmatter_fields = ["tags", "type"]` bringt keinen Recall-Gewinn und verschlechtert 1 Antwortstatus (31 → 30/44) → bleibt Opt-in mit Vorgabe `[]` (ADR-017). Split-Sweep zu `confirmed_boost` bestätigt 0,03 für den Referenz-Vault (0,0175 liegt bei MRR 0,796; 0,035 fällt am Holdout auf 0,857 ab). `options_changed`/`INDEX_OPTIONEN` sowie `wikitila_graph.py stats`/`verify` live am realen Bestand verifiziert.

**Nicht verifiziert / offen beim Owner:**

- Kein Lauf gegen ein echtes Modell: `run --window` über Fenstergrenzen und die Reasoning-Schalter-Tabelle je Anbieter stammen aus Dokumentationswissen und Stub-Tests (E6: Prüflauf am eigenen Ollama).
- `tools/gates.sh` lief nur unter Linux; der Interpreterwahl-Test läuft unter Git Bash erstmals in der CI des PRs.
- Die CI ist für den 0.7.0-Stand nicht gelaufen (Branch nicht gepusht).
- Formaler Status-Entscheid zu ADR-017 (als Opt-in annehmen oder streichen — Messung spricht klar gegen eine Vorgabe).
- `git verify-tag`-CI-Schritt und Signaturschlüssel (E8) sind Schritte des Owners beim Release.
- Vorhanden, nicht angefasst: `ResourceWarning`-Rauschen der `HTTPError`-Stubs in `test_wikitila_graph.py` beim Garbage-Collection (kosmetisch, nur mit `-W error::ResourceWarning` sichtbar, keine Auswirkung auf das Ergebnis).

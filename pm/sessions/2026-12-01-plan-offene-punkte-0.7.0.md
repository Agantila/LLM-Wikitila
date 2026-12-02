# Sitzung 2026-12-01 — Plan 0.7.0 für die offenen Punkte aus Backlog und Projektgedächtnis

**Anlass:** Auftrag des Owners: „Bitte das Backlog Memory lesen bezüglich Problemen, die ich dort vermerkt habe. Und einen Fix für eine neue Version mit Plan erstellen, um alle Probleme zu beheben, die noch im Memory sind.“ Im Arbeitsbaum lagen uncommittet: B-062 in Backlog und Memory-Index sowie der neue Memory-Eintrag `statistik-zahlen-nicht-in-instruktionen`. Die Sitzung lief über Mitternacht (geschlossen 2026-12-02). **Kein Code geändert, nichts committet**; alle Messungen auf Scratch-Korpora in `/tmp`.

## Was getan wurde

- **Sitzungsprotokoll:** Baseline 181 Tests OK mit `/usr/bin/python3` (3.14.10; in dieser Shell ist `python3` der System-Interpreter, nicht pyenv).
- **Jeden offenen Backlog-Eintrag (15 IDs) und jeden Memory-Eintrag (23) am Code geprüft** (Stand `5b181f4`). Zwei Such-Agenten haben breit gelesen (Prompts und Doku zu Inventar-Zahlen; Code-Stellen zu den Memory-Behauptungen); die entscheidenden Stellen habe ich selbst nachgelesen und gemessen. Ergebnis: 16 Befunde (Plan, Abschnitt 2.1), Abdeckungstabellen für Backlog und Memory (Abschnitt 3).
- **Die drei schwersten Befunde, alle auf Scratch-Korpora belegt:**
  1. **Register-Alias erzeugt `belegt` ohne Texttreffer** (B-050): `alias = id + scope + note`, Treffer per Teilstring. Eine Frage, deren Wort nur in `note` steht, ist ohne Register `nicht_belegt` mit 0 Treffern, mit Register `belegt` mit unpassender Datei auf Rang 1. Am Demo-Korpus ist der Negativfall „Zimbabwe“ nur deshalb `belegt` („produkt“ ⊂ „Produktlinie“). Vier Varianten gemessen: Der Teilstring ist die Ursache, `note` das Hygiene-Problem.
  2. **Index-Optionen sind ein stilles No-op** (B-063, neu): `max_chunk_chars` 450 → 120, `build` „0 neu/geändert“, Chunks unverändert, `check` „OK — kein Drift“, Exit 0. Gleiche Klasse wie der Memory-Eintrag `indexformat-hash-reicht-nicht`.
  3. **Kodierungs-Gate fehlt in der CI** (B-064, neu): `AGENTS.md` spricht von „dieselben Gates“, `ci.yml` kennt keinen Schritt ohne UTF-8-Vorgabe.
- **Weitere Befunde:** Kurze Abschnitte ohne Überschrift entfallen weiterhin (Rest von B-018); fehlgeschlagene Graph-Antworten werden nicht roh gesichert; `init` trägt `graphify-out/` nicht in die `.gitignore` ein; Nutzerdoku trägt feste historische Messwerte („18/18 Tests“) entgegen §6; Katalogfeld `type` ungeprüft und bereits gedriftet; kein Wächtertest für Negativ-Stichwörter; Doku-Code-Drift aus 0.6.0 (`confirmed_boost` fehlt in der Nutzerdoku, Register-Doku nennt nur `scope`, `config.example.toml` verweist auf eine nicht existierende ADR-016).
- **B-012 gemessen und geschlossen:** 10.000 Dateien, 50.000 Abschnitte: 1,6 % Treffer p50 1,0 ms; Begriff in allen Abschnitten p50 19,3 ms, p95 19,7 ms.
- **Maskierungs-Sonde:** drei Secrets über zehn CLI-Aufrufe, 0 Treffer. Zwei latente Stellen im Code (Decision-Kopf, Label-Ersatz in `status`).
- **Zwei Prototypen auf Kopien des Repos:** Wort-Treffer für das Alias (179 von 181 Tests; die zwei Fehlschläge tragen das alte Verhalten als Erwartungswert; Demo-Gate unverändert, Antwortstatus 5/7 → 6/7) und „nichts entfällt“ in `chunk_text` (179 von 181; zwei Tests scheitern, wenn `head` die erste Zeile des verbundenen Abschnitts nimmt — Spezifikation deshalb: `head` bleibt die eigene Überschrift).
- **Release-Zustand geklärt:** `v0.6.0` ist nur lokal gesetzt (leichtgewichtiger Tag, nicht gepusht, kein GitHub-Release; Remote-`main` steht einen Commit zurück; keine Sitzungsnotiz, keine dokumentierte Katalogmessung).
- **Geschrieben:** Plan [2026-12-01-offene-punkte-0.7.0](../plans/2026-12-01-offene-punkte-0.7.0.md) mit acht Arbeitspaketen, Tests, Risiken, Rollout und zehn Entscheidungen; ADR-014 bis ADR-017 als Entwürfe; Backlog B-063 bis B-070 neu, B-050 und B-069 auf P1, B-012 nach „Erledigt“; Roadmap (0.6.0-Zeile korrigiert, 0.7.0 ergänzt) und `pm/STATUS.md` nachgezogen.
- **Projektgedächtnis:** drei veraltete Einträge korrigiert (`kurze-abschnitte-werden-verworfen`, `partner-klon-lokale-fixes`, `windows-python3-ist-store-stub`), acht um die heutigen Belege ergänzt; Index angepasst.

## Gates (2026-12-02, Stand `5b181f4` plus PM-Dateien)

- Unit-Tests: `Ran 181 tests … OK`
- Statische Prüfung: `All checks passed!` (`uvx ruff@0.17.6 check --isolated --select F .`)
- Demo-Build: `Index: 5 Dateien (0 neu/geändert, 0 entfernt), 8 Abschnitte`
- Demo-Katalog: R@10 1,00 · MRR 1,000 · Antwortstatus 5/7 (beide Negativfälle `belegt`) · `GATE: bestanden`
- `lint --all`: 4 geprüft, 4 konform, 0 Verstöße
- Kodierung ohne UTF-8-Vorgabe (`env -u PYTHONIOENCODING PYTHONUTF8=0 PYTHONCOERCECLOCALE=0 LC_ALL=C`): `Ran 181 tests … OK`

## Eigene Fehler, erst beim Gegenlesen oder durch die Gates gefunden

- **Antwortstatus-Istwert falsch übernommen:** Ich hatte „6/7“ als Ist-Zustand von 0.6.0 in Plan, ADR-014, Status und einen Memory-Eintrag geschrieben — abgeleitet aus der Ausgabe des **Prototyps**, weil ein `tail` die Vergleichszeile abgeschnitten hatte. Der Ist-Wert ist **5/7** (beide Negativfälle `belegt`); mit Alias-Fix 6/7, mit B-022-Fall 7/8. An allen fünf Stellen berichtigt.
- **Zwei Tippfehler-Korrekturen in Plan und ADRs** nach dem ersten Schreiben (Testnamen, „Schwerstein“, „abrufufen“ und weitere).
- Hilfsskripte für die Variantenmessung brauchten zwei Anläufe (Quoting in einer Shell-Funktion, falsche Annahme über die Zahl der Codestellen) — nur Scratch, ohne Folge für das Repo.

## Was offen ist

- **Entscheidungen E1 bis E10 und die Fragen F1/F2** (Plan, Abschnitt 4). Danach Umsetzung ab AP 1 auf `fix/offene-punkte-0.7.0`. Commits und Push nur auf Auftrag.
- **Nicht verifiziert (in dieser Umgebung nicht möglich):** die Tabelle der Reasoning-Schalter je Anbieter (kein Backend hier); das Verhalten von `--window` am echten Modell; `tools/gates.sh` unter Windows (Git Bash); ob `v0.6.0` am Referenz-Vault gemessen wurde (F1).
- **Aus dem Such-Agenten, nur stichprobenartig von mir geprüft:** dass weder §0 noch §0b zu festen Statistik-Zeilen anleiten. Gelesen habe ich selbst §5 (Zeile 208) und §8 (Eintrittsblock); die vollständige Prüfung der Prompts stammt vom Agenten.
- **Arbeitsbaum:** alle PM-Änderungen dieser Sitzung sind uncommittet, zusammen mit den vorgefundenen B-062-Änderungen des Owners.

## Was die nächste Sitzung wissen muss

- **Ein kurzer Startbefehl nach der Empfehlungstabelle gilt als Annahme aller Empfehlungen** (E1 bis E10). E1 empfiehlt, 0.6.0 zuerst zu veröffentlichen (annotierter Tag, GitHub-Release) und dann 0.7.0.
- **Reihenfolge:** AP 8a (erledigt, siehe Plan) → AP 1 (Alias, ADR-014) → AP 3 (Gates und Wächter) → AP 2 (Verarbeitungsoptionen, `chunk_text`, `INDEX_FORMAT` 5) → AP 6 → AP 5 → AP 4 → AP 7 → AP 8b. Nach AP 4 steht der Release-Kandidat; der Owner misst am RC mit eigener Indexdatei (`WIKITILA_CONFIG`, Plan 8.2), bevor der Tag gesetzt wird.
- **Zwei Tests tragen das alte Alias-Verhalten als Erwartungswert** (`test_sweep_trifft_dieselbe_entscheidung_wie_die_regel`, `test_antwort_tor_regel_ist_opt_in`) und werden in AP 1 bewusst angepasst. In AP 2b muss `head` die eigene Überschrift bleiben, sonst brechen `test_search_finds_section_and_heading` und `test_passage_widen_opt_in_kontext_und_dokumentreihenfolge`.
- **Vor jedem Release-Schritt den Stand bei Git prüfen, nicht nur in `pm/STATUS.md`:** `git ls-remote --tags origin`, `git cat-file -t <tag>`, `git status -sb`. Der lokale Tag `v0.6.0` ist leichtgewichtig und wird erst nach E1 ersetzt.
- **Für den Betrieb bis 0.7.0:** In Vaults mit Register kann ein Teilstring-Treffer ein `belegt` ohne Texttreffer erzeugen; Negativfälle mit `belegt` zusätzlich an `term_coverage`, `unmatched_terms` und `trace.authority` prüfen (steht in `pm/STATUS.md` unter Risiken).

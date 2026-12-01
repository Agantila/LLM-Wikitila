# ADR-010: Graph-Schnittstelle — POSIX-Pfade, `rationale`-Knoten, lesbarer Leser, Diagnose

**Status:** angenommen (Umsetzungsauftrag des Owners am 2026-12-01) · **Datum:** 2026-11-30 · **Bezug:** B-032, B-034, B-035, F5, F7, F8, F13 (Review 2026-11-30), Plan 2026-11-30-partnerreview

## Kontext
Der Graph lief unter Windows praktisch leer, und nichts hat es gemeldet:

- **Pfade (F5):** `wikitila_graph.py` schreibt `source_file` als `str(p.relative_to(ROOT))`, unter Windows mit Backslash. Der Index vergleicht mit `/`-Pfaden und ordnet nichts zu: 55 statt 3.808 Entitäts-Zuordnungen. Am 2026-11-30 auf einem Scratch-Korpus belegt: Graph mit Backslash-Pfaden → 0 Zuordnungen, derselbe Graph mit `/` → 4.
- **Knotentyp (F8):** Entitäts-Knoten tragen `file_type: concept`. Graphify 0.4.16 kennt nur `code`, `document`, `paper`, `image`, `rationale` (`graphify/validate.py`), meldet also bei jedem Build eine „Extraction warning“ (im Partner-Vault 3.508 Zählungen). Der Index erkennt Entitäten genau über diesen ungültigen Wert.
- **Erstlauf (F7):** Seit 0.4.0 (Commit `f30afc8`, Aufspaltung von `cmd_run` in `_run_pool`) ist `save_cached` nur noch in `cmd_run` importiert; `_run_pool` bricht an `NameError` ab. Jeder Erstlauf scheitert vollständig, endet mit Exit 0 und nennt die Ursache nur im Log. Am 2026-11-30 mit Graphify-Stubs belegt: 0 Dokumente gespeichert, Log `name 'save_cached' is not defined`.
- **Abweichender Scope (F13):** Graphify überspringt alle versteckten Ordner und Dateien und führt Markdown, das wie ein umgewandeltes wissenschaftliches Paper aussieht (drei oder mehr Signale wie `abstract`, `doi:` oder nummerierte Quellenverweise), als `paper` statt `document` (`graphify/detect.py`); der Graph extrahiert nur `document`. Der Index kennt beide Ausschlüsse nicht. Im Partner-Vault lagen alle 186 Abweichungsdateien in einem versteckten Ordner. Die dortige Vermutung, inhaltsgleiche Dateien teilten sich einen Cache-Eintrag, stimmt für 0.4.16 nicht: Der Cache-Schlüssel ist Inhalt plus relativer Pfad (`graphify/cache.py:file_hash`). Warum 740 extrahierte Dokumente zu 655 Dokument-Knoten führten, ist offen.

## Entscheidung
1. **Pfade:** Der Graph schreibt `source_file` immer POSIX-relativ (ein Helfer `rel_posix`, sieben Stellen). Der Index normalisiert beim Lesen `\` zu `/`; alte Caches bleiben lesbar. `INDEX_FORMAT` bleibt unverändert, weil `ent` und `links` bei jedem `build` vollständig neu entstehen.
2. **Knotentyp:** Neue Entitäts-Knoten tragen `file_type: rationale` und weiterhin `entity_type`. Der Index erkennt Entitäten über `_is_entity()` (`concept` oder gesetztes `entity_type`). `wikitila_graph.py migrate-cache` schreibt vorhandene Caches um (Standard: nur berichten, `--write` wendet an).
3. **Erstlauf:** `_run_pool` importiert, was es benutzt. Bei Fehlschlägen steht die erste Ursache auf der Konsole, und `run` endet mit Exit 1, wenn Dokumente scheiterten.
4. **Diagnose statt Schweigen:** `status` liest `graph.json` und meldet (a) Dokument-Knoten mit Entitäts-Kanten, die zu keiner indexierten Datei passen (Hinweis auf Pfadformat oder Scope), (b) die Zahl der Abweichungen zwischen Graph-Dokumenten und Index-Dateien mit Beispielen. Die Zahlen stehen in `status --json` unter `graph` (Dokument-Knoten, Entitäts-Kanten, davon auflösbare, Abweichungen je Seite). Null Zuordnungen trotz auflösbarer Kanten sind kein eigener Hinweis: An der Grenze `entity_max_docs` ist das ein legitimer Zustand. `build` und `status` lesen den Graphen über denselben Helfer, damit beide gleich zählen. `wikitila_graph.py build` zählt gedruckt: erkannte, im Cache, ohne Cache, angelegte Dokument-Knoten, als `paper` geführte Markdown-Dateien. Markdown aus der `paper`-Menge extrahiert `run` mit.
5. **Tests ohne Graphify:** `wikitila_graph.py` wird mit Stubs für `graphify.*` und `chat` getestet (`test_wikitila_graph.py`, von der Gate-Datei geladen). Die Windows-Pfadform ist ein Unit-Test (Backslash-Eingabe); die CI-Matrix enthält Windows mit echten Pfaden.

## Alternativen
- **`INDEX_FORMAT` erhöhen, wie im Bericht vorgeschlagen:** erzwingt einen Vollneubau ohne Nutzen, denn die betroffenen Tabellen werden ohnehin bei jedem Build neu befüllt. Verworfen.
- **`concept` beibehalten:** tausende Warnungen pro Build, und eine strengere Graphify-Version könnte die Knoten verwerfen. Verworfen.
- **Nur Doku zu versteckten Ordnern:** behandelt die Wurzel nicht (siehe ADR-011). Verworfen.

## Folgen
- Das Cache-Format ändert sich. Wer einen alten Cache ohne Migration weiter nutzt, bekommt zwar keine Warnungen mehr aus dem Index (lesbarer Leser), aber weiterhin Graphify-Warnungen bis zur Umschreibung.
- Die Diagnose beantwortet beim nächsten Graph-Build die offene Frage aus F13 (740 gegenüber 655), statt sie zu vermuten.
- Verbindlich: Alles, was einen Zustand verschlechtert (gescheiterte Dokumente, fehlende Zuordnungen, abweichender Scope), hat einen Exit-Code, ein Feld oder eine Warnung. „Gebaut“ ohne Zahl ist kein Erfolg.

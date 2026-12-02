# ADR-015: Der Index merkt sich die Verarbeitungsoptionen und baut neu, wenn sie sich ändern

**Status:** angenommen (2026-12-02, mit der Freigabe des Plans durch den Owner; umgesetzt in 0.7.0) · **Datum:** 2026-12-01 · **Bezug:** B-063, ADR-006, Memory `indexformat-hash-reicht-nicht`

## Kontext
`build` überspringt jede Datei, deren Hash unverändert ist. ADR-006 löst das für geänderten **Code** (`parse_doc`, `chunk_text`, Felder): `INDEX_FORMAT` erzwingt bei einem Sprung den Vollneubau. Dasselbe Problem besteht für geänderte **Konfiguration**, und dort gibt es nichts Vergleichbares: `[index] max_chunk_chars` und `min_chunk_chars` bestimmen die Chunk-Grenzen, `[corpus] max_extracted_chars` bestimmt, wie viel Text aus Office- und PDF-Dateien entsteht — keine der drei Optionen steht im Vergleich, den `build` anstellt.

Am 2026-12-01 auf einem Scratch-Korpus belegt: `max_chunk_chars` von 450 auf 120 gesenkt, danach `build` — „0 neu/geändert“, die acht Abschnitte bleiben (längster 374 Zeichen), `check` meldet „OK — Index stimmt mit dem Quellstand überein“, Exit 0. Erst nach Löschen der Indexdatei entstehen zehn Abschnitte mit längstem 160. Die Einstellung ist ein stilles No-op, und nichts signalisiert es — entgegen der Regel aus ADR-007, dass jeder Fehlzustand signalisiert ist. Die Nutzerdoku erwähnt die Schlüssel nur in `config.example.toml`.

Die Lücke wird größer, sobald eine weitere Option den Indexinhalt steuert (ADR-017: `frontmatter_fields`).

## Entscheidung
1. `build` schreibt in `meta` unter `processing` die Werte aller **Verarbeitungsoptionen** — der Optionen, die bestimmen, was aus einer unveränderten Datei entsteht. Erster Bestand: `index.max_chunk_chars`, `index.min_chunk_chars`, `corpus.max_extracted_chars`, `index.frontmatter_fields`.
2. Weicht beim Start von `build` ein Wert von `meta.processing` ab, baut `build` vollständig neu — über denselben Pfad wie den Formatsprung — und meldet auf stderr: „Index-Optionen geändert (index.max_chunk_chars: 450 → 120): Vollneubau“.
3. `check` wertet die Abweichung als Drift und trägt sie in `check --json` unter `options_changed` (Liste der Schlüssel). `status` zeigt den Hinweis „Index-Optionen weichen ab … — `build` baut vollständig neu“ und trägt `options_changed` im JSON. `doctor` meldet `INDEX_OPTIONEN`.
4. Scope-Optionen (`include_ext`, `extra_ignore`, `include_hidden`, Größengrenzen) gehören **nicht** dazu: eine Datei, die neu in den Scope rückt, hat keinen Hash-Eintrag und wird gelesen; eine, die herausfällt, wird entfernt. Sie heilen sich selbst.
5. Konvention (`AGENTS.md` §6): Wer eine Option einführt, die beeinflusst, was `build` aus einer unveränderten Datei erzeugt, nimmt sie in die Verarbeitungsoptionen auf.

## Alternativen
- **Hash der gesamten `wikitila.toml` vergleichen:** baut auch nach Änderungen an `[rank]`, `[lint]` oder `[authority]` neu, die den Index nicht berühren. Unnötige Vollneubauten, beim nächtlichen Build eine böse Überraschung. Verworfen.
- **Optionen aus der Konfiguration entfernen:** nimmt eine berechtigte Freiheit (kleinere Fundstellen in bestimmten Ordnern). Verworfen.
- **In die Doku schreiben: „nach einer Änderung den Index löschen“:** verlässt sich auf Erinnerung — genau der Fallstrick, den der Memory-Eintrag festhält. Verworfen.
- **`INDEX_FORMAT` bei jeder Einführung einer solchen Option erhöhen:** trifft alle Installationen, auch die, die die Option nie ändern. Verworfen.

## Folgen
- Eine geänderte Verarbeitungsoption kostet einmalig einen Vollneubau und wird gemeldet. Das ist der ehrliche Preis; der bisherige Zustand war eine Einstellung ohne Wirkung.
- `check --json` und `status --json` erhalten das additive Feld `options_changed`; der Vertragstest `TestJsonContract` wird bewusst einmalig nachgezogen.
- Ein Index vor 0.7.0 kennt `meta.processing` nicht. Er baut wegen des Formatsprungs 4 → 5 ohnehin neu (ADR-006); danach ist der Schlüssel vorhanden.
- Verbindlich: Keine Option, die den Indexinhalt steuert, ohne Eintrag unter `processing`.

# ADR-017: Weitere Frontmatter-Felder werden nur auf Opt-in durchsuchbar (`frontmatter_fields`)

**Status:** vorgeschlagen — Annahme oder Ablehnung erst nach der Owner-Messung am eigenen Katalog (Plan `pm/plans/2026-12-01-offene-punkte-0.7.0.md`, Abschnitt 8.2, E5) · **Datum:** 2026-12-01 · **Bezug:** B-021, Review 2026-11-27 (F3), ADR-006, ADR-008

## Kontext
`build` macht vier Frontmatter-Felder durchsuchbar: `title`, `description`, `status` und `superseded_by` (Letztere beiden im Titelfeld, damit Fragen nach dem Gültigkeitsstand treffbar sind). `tags` und `type` haben **keine Suchwirkung** — obgleich der Eintrittsblock des Vaults sie empfiehlt und der Schreib-Vertrag sie nennt. Der Review vom 2026-11-27 (F3) hielt fest: Installationen, die auf Tags setzen, investieren in ein Feld ohne Wirkung. Die Doku-Lücke ist seitdem geschlossen (B-021, Doku-Teil); die Entscheidung selbst steht aus und war von Anfang an als „Messung, dann ADR“ angelegt.

Es ist ein Ranking-Hebel. Die Lehren aus ADR-008 und dem Memory (`chunk-summe-verschlechtert-ranking`, `schwellen-nur-mit-holdout-waehlen`) sind eindeutig: Ranking-Hebel werden nie an der Vorgabe und nie am Demo-Korpus eingeführt, sondern als Opt-in nach Kalibrierung und Holdout am Owner-Katalog. Ohne Instrument gibt es aber keine Messung.

## Entscheidung (Vorschlag)
1. Neuer Schlüssel `[index] frontmatter_fields`, Vorgabe `[]` (leer = unverändert).
2. Die Werte der genannten **flachen** Frontmatter-Zeilen werden an das Titelfeld gehängt — wie `status` und `superseded_by` — und teilen dessen BM25-Gewicht (6). Unbekannte Schlüssel werden ignoriert.
3. Die Option steht in den Verarbeitungsoptionen (ADR-015): Eine Änderung löst den Vollneubau aus, statt wirkungslos zu bleiben.
4. Listen in Blockform (`tags:` mit eingerückten Zeilen) bleiben außerhalb: `parse_doc` liest nur flache `key: value`-Zeilen. Eine Inline-Liste (`tags: [a, b]`) wird tokenisiert und findet beide Begriffe.
5. `lint` bleibt unverändert (keine neuen Pflichtfelder).

## Alternativen
- **Standardmäßig an:** eine ungemessene Ranking-Änderung für jede Installation; Tag-Treffer mit Titelgewicht könnten Passagen-Treffer verdrängen. Verworfen bis zur Messung.
- **Eigene Spalte mit eigenem Gewicht:** ändert das FTS5-Schema (Formatsprung) und nimmt eine Gewichtung vorweg, die noch niemand gemessen hat. Verworfen; nach der Messung erneut prüfbar.
- **Nicht indexieren:** die Investition in `tags`/`type` bleibt ohne Wirkung. Nicht beschlossen; die Messung entscheidet.

## Folgen
- Der Owner kann am Release-Kandidaten messen (`frontmatter_fields = ["tags", "type"]` gegen leer, geteilter Katalog, `--explain`). Erst danach wird dieses ADR angenommen oder abgelehnt.
- Bei Ablehnung bleibt der Schlüssel als Opt-in bestehen oder wird gestrichen — dann folgt der Eintrag hier.
- Bei Annahme: Doku der indexierten Felder (architecture, DE+EN) und ein Hinweis im Eintrittsblock, dass Tags Suchwirkung haben.

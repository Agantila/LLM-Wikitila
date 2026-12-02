# ADR-014: Register-Alias trifft nur bei Wort-Treffer in `id`, `scope` und `aliases`

**Status:** angenommen (2026-12-02, mit der Freigabe des Plans durch den Owner; umgesetzt in 0.7.0) · **Datum:** 2026-12-01 · **Bezug:** B-050, B-016, Plan 2026-11-30-partnerreview (N7)

## Kontext
Das Authority-Register wirkt auf zwei Wegen: als Ablösungskarte (`supersedes`) und als Karte Thema → kanonische Datei. Für den zweiten Weg baut `load_register` aus einem Eintrag einen Alias-Text (`wikitila.py:143`, Stand 0.6.0: `id` + `scope` + `note`), und `search` hebt die kanonische Datei, wenn **irgendein** Frage-Token ein **Teilstring** dieses Textes ist (`:1070-1071`). Die Hebung setzt den Score per `max(…, Bodenwert)` auch dann, wenn die Datei keinen Texttreffer hat; seit 0.6.0 liegt der Bodenwert für bestätigte Einträge auf RRF-Spitzenniveau (`confirmed_boost` 0.0175).

Am 2026-12-01 auf Scratch-Korpora belegt:

- Eine Frage, deren Wort nur im Freitext `note` steht („… vor einem Release **praufen**“), ist ohne Register `nicht_belegt` mit 0 Treffern — mit Register `belegt` mit einer unpassenden Datei auf Rang 1 bei `term_coverage` 0,0. „proj“ genügt als Teilstring von „Projekt“.
- Der Negativfall „Was kostet das Produkt in Zimbabwe?“ des Beispielkatalogs antwortet nur deshalb `belegt`, weil „produkt“ in „Produktlinie“ (`scope`) enthalten ist. Mit Wort-Treffer antwortet er `nicht_belegt`, wie der Katalog erwartet. Die Variante mit `note`, aber Wort-Treffer, hebt den Fall ebenfalls auf: Die Teilstring-Regel ist die Ursache, `note` ist das Hygiene-Problem.
- Die Nutzerdoku nennt nur `scope` als Alias (`docs/authority-register.de.md`); der Code nutzt drei Felder.

Das widerspricht dem Antwortvertrag: `belegt` heißt „Top-1 belegt“, und hier trägt weder Text noch ein vom Owner benannter Begriff die Einordnung. Es ist dieselbe Lehre wie bei der Chunk-Summe (Memory `chunk-summe-verschlechtert-ranking`): Ein Hebel, der nur am kleinen Demo-Korpus betrachtet wurde, erzeugt am großen Register Fehl-`belegt`.

## Entscheidung
1. **Alias-Quellen** sind `id`, `scope` und das neue optionale Feld `aliases` (Liste von Wörtern oder Wortgruppen). `note` ist Beleg, Wert und Begründung — es wirkt nie als Alias.
2. **Trefferregel** ist ein Wort-Treffer über `tokens()` (dieselbe Normalisierung wie die Suche: NFC, Bindestriche, Kleinschreibung, Stoppwörter). `id` und `scope` sind eine Wortmenge: mindestens ein Frage-Token trifft. Ein Eintrag in `aliases` ist eine Wortgruppe: er trifft, wenn alle seine Wörter in der Frage stehen.
3. Die Hebung bleibt, wie sie ist: bestätigte Einträge auf `confirmed_boost`, Vorschläge auf 0,015. Ein Alias-Treffer hebt die kanonische Datei auch ohne Texttreffer — das ist der Zweck des Registers (vom Owner bestätigte Zuordnung). `trace.authority` nennt ab 0.7.0 den auslösenden Alias.
4. Konfiguration in `[authority]`: `alias_fields = ["id", "scope", "aliases"]` und `alias_match = "wort"`. `"teilstring"` wiederholt das Verhalten vor 0.7.0 und ist nur Vergleichsbasis und Rückweg; es wird in 0.8.0 gestrichen.
5. `doctor` meldet unter `REGISTER_NOTE_OHNE_WIRKUNG` (Hinweis), wie viele Einträge Wörter in `note` tragen, die in keinem wirksamen Alias-Feld stehen.
6. Das Registerformat bleibt Version 1.0; `aliases` ist optional und additiv.

## Alternativen
- **Teilstring behalten:** belegt Fehl-`belegt` (Zimbabwe-Fall). Verworfen.
- **`note` als Alias behalten:** Freitext wirkt als Stichwort; im Scratch-Beleg wird eine unbelegte Frage zu `belegt`. Verworfen.
- **Präfix-Abgleich ab einer Mindestlänge statt exaktem Wort:** „stand“ trifft weiterhin „Standard“. Die Grenze wäre eine neue Schwelle ohne Messwert. Verworfen.
- **Hebung nur mit mindestens einem Texttreffer:** verliert legitimate Fälle (Test `test_authority_register_scope_surfaces_canonical`: Frage nach der „Such-Architektur“, Datei heißt anders). Verworfen; bleibt als Option für den Owner (E3).
- **Den Themen-Hebel ganz abschaffen:** gäbe den Zweck des Registers auf. Nicht erwogen.

## Folgen
- Ranking und Antwortstatus ändern sich. Am Demo-Korpus steigt die Übereinstimmung im Antwortstatus von 5/7 auf 6/7 (es bleibt der Pinterest-Fall, ein echter lexikalischer Treffer); zwei Tests tragen das alte Verhalten als Erwartungswert und werden bewusst angepasst.
- Am Referenz-Vault kann die Hebung kanonischer Dateien sinken, die bisher über Teilstring oder `note` oben lagen. Der Owner misst am Release-Kandidaten (Plan, Abschnitt 8.2) und pflegt `aliases`, wo ein Treffer gewollt ist.
- Kein `INDEX_FORMAT`-Sprung: Die Regel wirkt zur Laufzeit der Suche.
- Verbindlich: Freitext wirkt nie als Alias. Ein Alias ist, was der Owner im Register als Alias benennt hat.

# Validierung (Deutsch)

Die Abnahme läuft über einen **selbst angelegten Fragenkatalog** (JSONL), gemessen mit `validate_catalog.py` auf fünf Ebenen. Ein separates externes Golden Set ist nicht nötig — der Katalog ist die Abnahme und wächst bei neuen Erkenntnissen.

## Katalog-Schema (eine Frage je Zeile)

```json
{"q":"Wie hoch ist der aktuelle Preis?","type":"aktueller-stand","kind":"authority",
 "expect":["doku/preise_aktuell.md"],"passage":["549"],"answer":"belegt"}
```

| Feld | Bedeutung |
|---|---|
| `q` | die Frage |
| `type` | Art der Frage: `stichwort` · `paraphrase` · `aktueller-stand` · `frontmatter` (Antwort nur über `status`/`description` erreichbar). Fehlt das Feld oder ist es leer, gilt das als erlaubt; ein anderer Wert ist eine Warnung mit Zeile (`unbekannte_typen` im `--json`) — der Fall wird gemessen, ist aber falsch etikettiert |
| `kind` | `positiv` · `authority` · `coverage` · `negativ` |
| `expect` | erwartete Antwortdateien (Pfade relativ zum Ordner) |
| `passage` | exakte Teilstrings, die in der ausgelieferten Passage stehen müssen |
| `answer` | erwarteter Status: `belegt` · `widersprüchlich` (auch ASCII `widerspruechlich`) · `belegt_gueltigkeit_unbestaetigt` · `nicht_belegt`. Bei `kind=authority` mit abgelöster Fassung im Ergebnis ist `widersprüchlich` richtig (beide Werte, Auflösung sichtbar) |

- `kind=authority`: `expect` ist die **aktuell gültige** Quelle, `passage` trägt den aktuellen Wert.
- `kind=coverage`: `expect` zeigt auf eine Datei, die **im Index** sein muss (z. B. eine wichtige Office-Datei seit ADR-013) — fehlt sie, verletzt der Lauf das Gate (Schutz vor stillem Scope-Verlust durch Ignore-Regeln, versteckte Ordner, Typfilter oder Größengrenzen). Gewollte Ausschlüsse prüft `wikitila.py manifest` (`.wikitila/source_manifest.json` führt sie nach Typ, Ignore, versteckt und Größe).
- `kind=negativ`: `expect` leer, `answer=nicht_belegt`.

## Messung

```bash
python3 validate_catalog.py --root . --catalog golden_catalog.jsonl [--gate]
```

Ebenen:

1. **Datei-Recall** — steht eine erwartete Datei unter den Top-k? (R@1/R@3/R@5/R@10, MRR, Latenz)
2. **Passagen-Präsenz** — trägt das Top-1-Ergebnis (volle Passagen) den antworttragenden Beleg? Für `passages[0]` — den Beleg, auf den sich ein Agent verlässt (ADR-003) — kommen seit ADR-024 drei Messgrößen dazu: **Belegquote** (`top1_passage`: ein `passage`-Stichwort steht in der **vollen ersten Passage**, nicht nur im 260-Zeichen-Snippet), **Deckungsgrad** (`top1_deckung`: mittlerer Anteil der Frage-Begriffe, die in `passages[0]` als Wort vorkommen — Stamm-Präfix wie die Suche, Teilstrings zählen nicht —, dazu `deckung_unter_1`) und **Stabilität** (`knapp`: Fälle, in denen die beiden besten BM25-Abschnitte der Top-1-Datei weniger als 5 % auseinanderliegen — eine andere Auswahlregel könnte `passages[0]` ohne echten Relevanzunterschied umstellen). Gemessen wird die Beleg-Passage — die Passage, zu der `heading` und `snippet` des Treffers gehören, bei der Vorgabe also `passages[0]` —, exakt wie die übrigen Passagen-Werte (Groß-/Kleinschreibung zählt), damit `passage_widen` die Auswahl nicht verfälscht. Sie sind die Grundlage, um eine Auswahlregel für `passages[0]` am eigenen Katalog zu entscheiden; die Umsortierung nach Term-Deckung bleibt verworfen.
3. **Coverage & Negativ** — stehen erwartete Dateien im Index (Schutz vor stillem Scope-Verlust)? Wird bei fehlendem Wissen abgewiesen (Abstention-Signal)?
4. **Antwortstatus** — liefert die Suche den im Feld `answer` erwarteten Status?

**`--gate` (CI, Abnahme):** Exit 1, wenn ein positiv/authority-Fall nicht unter den Top-k steht, eine coverage-Datei fehlt, ein positiv/authority-Fall einen anderen Antwortstatus liefert oder ein Negativfall **ohne** Abstention-Signal bleibt. Dass Negativfälle trotzdem einen Treffer liefern, ist kein Gate-Kriterium: Das Antwort-Tor bleibt ein Signal, die Abstention trifft der Agent (ADR-005). Ein fehlerhafter Katalog (kein JSON, Pflichtfeld fehlt, unbekanntes `kind`) endet mit Exit 2 und Zeilennummer.

`wikitila.py eval golden.jsonl` misst nur den Datei-Recall und überspringt Fälle ohne `expect` (Negativfälle); für alle Ebenen `validate_catalog.py` nutzen.

Zusätzlich misst `validate_catalog.py` für `kind=negativ` die **Coverage-Note** (`term_coverage < 1,0`). Dieselbe Note liefert die Suche direkt mit, und ein billiger Pre-Flight prüft sie ohne Ranking:

```bash
python3 wikitila.py --root . coverage "Welche Safe Zones gelten für Pinterest?"
# -> Term-Abdeckung: 0.60 · Ohne ko-lokalen Beleg: pinterest
```

Die Note ist deterministisch (Ko-Lokation der Query-Begriffe im selben Chunk) und ersetzt keine Semantik — sie macht die Abstention des Agenten belegbar.

## Ziele gehören zum Vault

Bisher galt für jeden Vault: Jeder positiv/authority-Fall muss unter den Top-k stehen, sonst scheitert das Gate. Auf einem großen Vault ist das nicht haltbar (Partnerinstallation: R@10 0,97 und 0,89, MRR 0,65 und 0,62) — dort war das Gate unbrauchbar. Seit 0.5.0 gehört die Unterschranke zum Vault:

```bash
python3 validate_catalog.py --root . --catalog golden_catalog.jsonl --gate --min-r10 0.95 --min-mrr 0.70
```

- `--min-r10 X` (Vorgabe 1.00): Datei-Recall@k muss X erreichen.
- `--min-mrr X` (Vorgabe: keine Prüfung): MRR muss X erreichen.
- Der Weg: Die erste Messung ist die Baseline des Vaults. Ziele festhalten (im Katalog-Ordner oder in der Doku des Vaults) und bei jeder Änderung gegen die Baseline messen, nicht gegen eine feste Zahl für alle Vaults.
- `--json` liefert alle Werte als ein Objekt (mit `--gate` auch `gate` mit `bestanden` und `verletzt`; dazu `unbekannte_typen`, die Liste der Fälle mit unbekanntem `type`), für Verläufe und Automation.

## Katalog teilen: Kalibrierung und Holdout

Schwellen und Ziele, die am selben Katalog gewählt werden, an dem sie gemessen werden, sagen nichts über die Wirkung. So entstanden die Schwellen in der Partnerinstallation: 4 von 10 Negativ-Fällen abgefangen, 0 Fehl-Abstentionen — eine Obergrenze, kein Beleg. Deshalb teilen:

```bash
python3 validate_catalog.py --catalog golden_catalog.jsonl --split --out-dir katalog/ [--holdout 0.2] [--seed 20261130]
# -> katalog/golden_catalog.kalibrierung.jsonl und katalog/golden_catalog.holdout.jsonl
```

Deterministisch (Seed), geschichtet nach `kind`: Jede Art mit mindestens zwei Fällen ist im Holdout vertreten, sonst bleibt ihr einziger Fall in der Kalibrierung. Vereinigung und Reihenfolge bleiben erhalten, nichts geht verloren oder doppelt. Am Kalibrierungsteil wählen, am Holdout nur bestätigen — ein Holdout, an dem gedreht wurde, ist keiner mehr.

## Verfehlte Fälle erklären

`--explain` ordnet jeden Fall, der verfehlt wird oder nicht auf Rang 1 landet, in eine Klasse ein. Je Klasse ein anderer Hebel:

| Klasse | Bedeutung | Hebel |
|---|---|---|
| `nicht_im_index` | keine der erwarteten Dateien ist indexiert | Scope, Ignore-Datei, Pfad |
| `vokabular` | kein Abschnitt der Datei trifft die Frage: Die wörtlichen Begriffe fehlen (welche, steht dabei) | Synonym, Register-Alias, Komposita, Überschriften |
| `fenster` | die Datei trifft die Frage, aber keiner ihrer Abschnitte steht unter den besten 60 | BM25-Gewichte, Fenster, Chunking |
| `ranking` | im Fenster, andere Dateien stehen davor | Register, Dateiname, Graph-Booster |

Dazu steht da, auf welchem BM25-Platz der beste Abschnitt der Datei liegt. Erst erklären, dann einen Hebel wählen, dann an Kalibrierung und Holdout messen — Ranking-Änderungen nie nur am Demo-Korpus abnehmen.

## Antwort-Tor kalibrieren

Die Regel des Antwort-Tors (ADR-008) ist Opt-in. `--sweep-gate` misst auf einem Katalog ein Raster für drei Regelvarianten und nennt je Zelle, wie viele Negativ-Fälle abgefangen und wie viele positiv/authority-Fälle fälschlich abgewiesen werden:

```bash
python3 validate_catalog.py --root . --catalog golden_catalog.kalibrierung.jsonl --sweep-gate
```

- **R1** — die Regel im Suchpfad: unbekannter Begriff ab Länge L, Abdeckung unter C.
- **R2** — *unerklärter* fremder Begriff: Das Lexikon des Index (über `fts5vocab` temporär gelesen, die Indexdatei bleibt unverändert) kennt weder einen Nachbarn noch eine Zerlegung in zwei bekannte Teile. So trennt sich „Börsenkurs“ (fremd) von einer Umschreibung wie „Werbespruch“ statt „Slogan“.
- **R3** — Anteil der bekannten Begriffe, die im Top-1-Ergebnis fehlen (ab zwei bekannten).

Der Sweep trifft dieselbe Entscheidung wie die Regel im Suchpfad; ein Test hält beide gleich. Vorgabe werden nur Zellen ohne Fehl-Abstention, und nur nach Bestätigung am Holdout. Bis dahin bleibt der Default aus, und Agenten lesen `unmatched_terms` und `term_coverage`.

## Referenzmessung und Reproduzierbarkeit

Feste Messwerte eines privaten Vaults (Recall, MRR, Latenz, Passagen-Quote, Testzahl zum Messzeitpunkt) stehen nicht in dieser Doku: Sie gelten nur für den Korpus, den Katalog und den Code des Moments und altern bei jedem Lauf. Der aktuelle Stand der **Werkzeugkette** steht in der CI ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml), Demo-Korpus), der Stand des **Owner-Katalogs** in `pm/STATUS.md`. Was bleibt, sind die Lehren aus den Messungen:

- **Ziele gehören zum Vault.** Die erste Messung ist die Baseline; `--min-r10` und `--min-mrr` prüfen sie. Ein Gate „jeder Fall muss treffen“ war auf einem großen Vault unbrauchbar.
- **Recall ist nicht Antwortqualität.** Eine hohe Datei-Trefferquote ging mit einer niedrigen Passagen-Präsenz einher — deshalb misst `validate_catalog.py` beides getrennt.
- **MRR blieb unter dem selbst gesetzten Ziel.** Er ist der empfindlichste Wert für Ranking-Änderungen und der offene Punkt B-010 im Backlog (`pm/BACKLOG.md`); `--explain` sagt je Fall, welcher Hebel weiterhilft.
- **`antwortstatus.abweichungen` listet nur Abweichungen.** Erwartete Negativfälle (`nicht_belegt`) erscheinen dort nicht — für Abstentions-Messungen den `answer_status` je Fall aus `search --json` lesen und gegen den Katalog halten.
- **Das Sweep-Raster beginnt bei 0,34 Abdeckung.** Eine Zelle ohne Fehl-Abstention kann darunter liegen — erst einen feineren eigenen Sweep laufen lassen, bevor Schwellen gelockert werden.
- **Fehl-Abstentionen sind meist fehlende Begriffe, keine Schwellen-Frage.** In einem echten Vault lösten sie sich durch das Ergänzen der fehlenden Komposita an der kanonischen Stelle — ohne Schwellenänderung.
- **`passage_widen` verschiebt den Beleg aus `passages[0]`.** Die Kontext-Chunks stehen vor dem Treffer (`context: true`): „Beleg irgendwo“ steigt, während `passages[0]` — der Beleg (ADR-003) — ein Kontext-Chunk werden kann. Beide Werte getrennt lesen. Agenten zitieren dann die Passage, zu der `heading` und `snippet` des Treffers gehören — mit Erweiterung stehen bis zu drei Treffer-Abschnitte in Dokumentreihenfolge, es ist also nicht unbedingt die erste ohne `context: true` —, und die ADR-024-Messgrößen bewerten dieselbe Passage.
- **`term_coverage` ist für Navigationsseiten bedeutungslos.** Eine Index-/Navigationsseite enthält Links, keine Inhalte — `cov = 0` bei einer Listenfrage ist eine Eigenschaft der Metrik, kein Ranking-Fehler. Der Top-1-Navigationsseite ist die richtige Antwort auf „welche Seiten gibt es zu X?“; ihre Links sind der Beleg. Katalogfälle, die eine Liste erwarten, nicht über `cov` bewerten.
- **Referenzwerte aus einem privaten Vault sind aus dem Repo nicht nachmessbar.** Die Werkzeugkette selbst lässt sich mit dem Demo-Korpus prüfen (läuft auch in der CI):

```bash
python3 wikitila.py --root examples/demo-corpus build
python3 validate_catalog.py --root examples/demo-corpus --catalog golden_catalog.example.jsonl --gate
python3 wikitila.py --root examples/demo-corpus lint --all      # Demo-Korpus erfüllt den Schreib-Vertrag
```

Der Beispielkatalog enthält jede Frageart und einen Negativfall, der mit Vorgabekonfiguration trotzdem `belegt` liefert (ADR-005: das Tor bleibt signalbasiert). Die Kennwörter der Negativfälle stehen nicht im Demo-Korpus — ein Test hält das fest.

## Messgrenzen (ehrlich)

- Ein selbst angelegter Katalog enthält Verzerrungen durch Fragenwahl und bekannte Inhalte; er wird bei neuen Erkenntnissen erweitert.
- Nahe-am-Thema-Negative („Safe Zones für Pinterest“) sind ohne Semantik nicht lexikalisch abweisbar — ihre Stichwörter stehen oft selbst im Korpus, und Modelle wurden gemessen schlechter. Die Signale `unmatched_terms`/`top1_missing_terms` liefern dem Agenten die Diskriminanz; die Abstention trifft der Agent.
- Datei-Recall ist **kein** Nachweis für Antwortqualität — deshalb werden Passage und Status getrennt gemessen.
- Schreibst du Negativ-Teststichwörter („Pinterest“, „Snapchat“ …) in eine indexierte Messdoku, sind sie fortan im Korpus „vorhanden“ und die lexikalische Abstention erkennt sie nicht mehr als fehlend. Der Testfall-Bestand gehört außerhalb des Suchbereichs oder in einen ausgenommenen Ordner: Katalog-Dateien (`*.jsonl`) liegen schon in der Vorgabe außerhalb des Scopes, und eigene Test-Notizen schließt die Ausschlussliste aus (`.graphifyignore`, siehe [operations](operations.de.md)). **Faustregel:** Liefert ein Negativfall `belegt`, erst den Korpus auf das Stichwort prüfen (`validate_catalog.py` meldet solche Fälle unter „ohne Abstention-Signal“ mit voller Term-Deckung) und erst dann Schwellen ändern — Korpus prüfen → dann Schwellen.

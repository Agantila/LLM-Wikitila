# Authority-Register (Deutsch)

Das Register beantwortet **„welche Datei ist für dieses Thema maßgeblich“** und **„ist das noch gültig“**. Datei: `authority_register.json` im Ziel-Ordner. Ohne Register-Eintrag gibt es keine kanonische Wirkung — die Suche liefert dann nur BM25-Relevanz.

## Schema (je Eintrag)

| Feld | Bedeutung | Pflicht |
|---|---|---|
| `id` | stabiler Schlüssel; seine Wörter wirken als Such-Alias (ADR-014) | ja |
| `scope` | Thema/Begriff, den der Eintrag abdeckt; seine Wörter wirken als Such-Alias (ADR-014) | ja |
| `canonical` | maßgebliche Datei (Pfad relativ zum Ziel-Ordner) | ja |
| `authority` | `canonical` · `working` · `reference` | ja |
| `owner` | menschlicher Verantwortlicher | ja |
| `verified_at` | letzte menschliche Bestätigung (ISO-Datum) | ja |
| `stale_after` | Review-Termin bei zeitabhängigen Fakten (`JJJJ-MM-TT`); nach Ablauf auf Top-1 erzwingt `search` den Status `belegt_gueltigkeit_unbestaetigt` (ADR-019) | bei Zeitabhängigkeit |
| `supersedes` | abgelöste Dateien (Liste) | falls vorhanden |
| `superseded_by` | Nachfolger (Pfad) | falls vorhanden |
| `status` | Frontmatter-`status` der kanonischen Datei | informativ |
| `authority_confirmed` | `true` = Owner bestätigt; `false` = Vorschlag | ja |
| `value` | Teilstrings des kanonischen Werts (für die antworttragende Passage); kompakte Werte wie „549/899/1.199“ werden in Einzelwerte zerlegt | empfohlen bei Ablösung |
| `aliases` | Liste von Wörtern oder Wortgruppen, die die kanonische Datei heben, wenn die Frage sie enthält (ADR-014): ein Wort trifft für sich, eine Wortgruppe nur vollständig | empfohlen |
| `note` | Beleg, Wert, Begründung — wirkt **nicht** als Such-Alias (ADR-014) | empfohlen |

## Beispiel

```json
{
  "id": "preise-produktlinie",
  "scope": "Preise der Produktlinie",
  "canonical": "doku/preise_aktuell.md",
  "authority": "canonical",
  "owner": "Max Mustermann",
  "verified_at": "2026-01-15",
  "stale_after": "2026-12-31",
  "supersedes": ["doku/preise_alt.md"],
  "superseded_by": null,
  "status": "accepted",
  "authority_confirmed": true,
  "value": ["549"],
  "aliases": ["Preise", "Konditionen", "Preisliste"],
  "note": "Aktuell 549 EUR; alte Fassung abgelöst."
}
```

**Wirkung:** Fragen mit Treffern in `preise_alt.md` werden auf `preise_aktuell.md` umgelenkt („überholt durch“), der Nachfolger erhält `kanonisch` und die Passage mit `549`. Trifft eine Frage ein Register-Thema, wird die kanonische Datei hochgezogen — das löst Terminologie-Mismatches („Such-Architektur“ ↔ Datei „Such-Schicht“).

## Such-Alias: Wort-Treffer (ADR-014)

Die kanonische Datei wird gehoben, wenn die Frage ein **ganzes Wort** aus `id`, `scope` oder `aliases` des Eintrags enthält — normalisiert wie die Suche (Kleinbuchstaben, Bindestriche und Unterstriche trennen Wörter: `preise-produktlinie` ergibt `preise` und `produktlinie`). Eine Wortgruppe in `aliases` („Bai Jamjuree Schrift“) trifft nur, wenn **alle** ihre Wörter in der Frage stehen. Die Hebel sind `kanonisch (Thema im Register)` in `why` und `Register-Thema: <Datei> (Alias: <Wörter>)` in `trace.authority`.

**Was seit 0.7.0 nicht mehr wirkt:** `note` (Beleg und Begründung, keine Suchoberfläche) und Teilstrings — `proj` trifft nicht mehr „Projekt“, `kosten` nicht mehr „Kostenaufstellung“. Vorher hob ein Wort nur aus `note` oder ein Treffer in einem Teil eines anderen Wortes die kanonische Datei **ohne jeden Texttreffer**, und aus `nicht_belegt` wurde `belegt`. `doctor` sagt mit `REGISTER_NOTE_OHNE_WIRKUNG`, welche Wörter aus `note` vorher gewirkt hätten; soll eines wirken, gehört es in `aliases`.

Konfiguration in `wikitila.toml`:

```toml
[authority]
alias_fields = ["id", "scope", "aliases"]  # Registerfelder mit Alias-Wirkung; note nur ausdrücklich
alias_match = "wort"                       # "teilstring" = Verhalten vor 0.7.0, nur für Vergleichsmessung und Rückweg
```

**Übergang von 0.6.0:** Das Ranking und der Antwortstatus können sich ändern — Fragen, die nur über `note` oder einen Teilstring `belegt` waren, sind jetzt korrekt `nicht_belegt`. Vor dem Freigeben am eigenen Katalog messen (`validate_catalog.py`), und zwar mit und ohne `alias_match = "teilstring"`: Der Unterschied sind genau die Fälle, die vorher ohne Texttreffer als belegt galten. `aliases` ist neu: Einträge pflegen, wo ein Thema unter anderen Wörtern gesucht wird als in `scope` steht.

**Bestätigte Einträge heben stärker (`confirmed_boost`).** Ein Eintrag mit `authority_confirmed: true` hebt die kanonische Datei bei Themen-Treffer auf das Niveau der RRF-Spitze; unbestätigte (Vorschläge) bleiben beim einordnenden Bodenwert (0,015). Der Wert (0,0175) ist **nicht am Katalog kalibriert**: am eigenen Katalog mit `--explain` prüfen, ob bestätigte Themen auf Rang 1 landen, bevor er als gegeben gilt.

**Die Skala des Boosts.** Der Datei-Score setzt sich aus RRF-Beiträgen `1/(rrf_k + Rang + 1)` je Trefferliste zusammen; die erste Trefferposition bei der Vorgabe `rrf_k = 60` trägt `1/61 ≈ 0,0164` bei. Die Hebung wirkt als **Boden**: Bei einem Themen-Treffer liegt die kanonische Datei mindestens auf `confirmed_boost` — ein Wert **über** der RRF-Spitze verdrängt routiniert Dateien, deren Text-Score zwischen der RRF-Spitze und dem Boost liegt (Vorsicht: Werte wie 0,05 sind etwa das Dreifache der Spitze). Ein Wert **unter** der Spitze hebt nur Dateien ohne jeden Texttreffer. Vor dem Anheben des Werts am eigenen Katalog prüfen, welche Top-1-Dateien dadurch verdrängt werden (`--explain`), und die Schwelle mit Kalibrierung/Holdout wählen ([validation](validation.de.md)).

## Validierung beim Laden

Das Register wird beim Laden geprüft. Unlesbares JSON, eine fehlende `entries`-Liste, Einträge ohne `canonical`, ein `stale_after` außerhalb von `JJJJ-MM-TT`, ein `supersedes`, das keine Liste ist, oder `aliases`, das weder Text noch Liste von Texten ist, erzeugen einen `Hinweis` in `search` (Feld `warnings`) und `status`. Ungültige Einträge oder Felder werden übersprungen; die Suche läuft weiter. Ein stillschweigend ignoriertes Register gibt es nicht mehr.

## Agentenregeln

1. Vor jeder belastbaren Antwort zu einem Register-Thema den Eintrag lesen und die `canonical`-Datei als Quelle verwenden.
2. Abgelöste Dateien nie als aktuellen Stand ausgeben.
3. `stale_after` überschritten oder `status: proposed` ohne Bestätigung → `search` erzwingt `belegt_gueltigkeit_unbestaetigt` („belegt, aktuelle Gültigkeit nicht bestätigt“); nie als uneingeschränkt gültig ausgeben.
4. `authority_confirmed: false` → Vorschlag, keine kanonische Wirkung.
5. Widerspruch gefunden → beide Werte mit Quellen nennen und einen Vorschlag ins Register eintragen.

## Lern- und Update-Verfahren

1. **Erkennen:** wiederkehrende, entscheidungsrelevante Frage mit mehreren Quellen oder ohne kanonische Quelle; oder ein Widerspruch/überholter Stand fällt auf.
2. **Vorschlagen:** Eintrag mit `authority_confirmed: false` anlegen, `note` mit Beleg.
3. **Bestätigen:** **nur der menschliche Owner** setzt `authority_confirmed: true`, füllt `verified_at` und entscheidet über `authority`, `canonical`, `supersedes`.
4. **Auflösen:** Ablösung zusätzlich im Frontmatter der Dateien (`supersedes`/`superseded_by`) nachziehen.
5. **Review:** `wikitila.py --root . triage` bündelt alle abgelaufenen `stale_after`-Termine, unbestätigten Vorschläge und offenen Prüf-Befunde in einer menschlichen Entscheidungsliste; tote `canonical`-Pfade entfernen.

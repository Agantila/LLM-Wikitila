# Architektur (Deutsch)

LLM-Wikitila ist ein **lokaler, evidenzorientierter Hybrid**: deterministische Volltextsuche + Authority-/Freshness-Auflösung + optionaler Wissensgraph. Alle Komponenten laufen lokal, ohne Dienst und ohne Modell im Laufzeitpfad der Suche.

![LLM-Wikitila v0.7.3 Architektur — deterministischer Kern, Schreib-Belegprüfung und Cloud-Grenze](../diagrams/architecture-overview.png)

*Architektur-Übersicht: interaktives HTML [diagrams/architecture-overview.html](../diagrams/architecture-overview.html), Vektor-Export [diagrams/architecture-overview.svg](../diagrams/architecture-overview.svg).*

## Komponenten

| Baustein | Rolle | Technik |
|---|---|---|
| **Suchkern** | Volltext-Ranking | SQLite FTS5 / BM25, Wortstamm-Präfix, Unicode-/Bindestrich-Normalisierung, Gewichte Titel 6 · Überschrift 3 · Text 1; Zuordnung Abschnitt → Datei in der indexierten Tabelle `chunks` (ADR-002); beim Chunking entfällt nichts — Zu kurzes wandert in den Nachbar-Abschnitt (ADR-015) |
| **Office-Extraktion** | direkte Textextraktion (ADR-013, ADR-019) | `wikitila_extract.py`: `.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf` (plus Opt-in `.html`/`.htm`) nur Standardbibliothek; `.pdf` optional über `pypdf`; Rohbyte-Hashing |
| **Dateiname** | Identifier auffindbar (ADR-Nummern u. ä.) | Dateinamen-Stamm wird mitindexiert + kleiner Booster |
| **Link-Graph** | deterministische Verknüpfungen | Dateinamen (inkl. Office), Wikilinks, Markdown-Links, ADR-Nummern — inkrementell ohne LLM (B-011) |
| **Entitätsgraph** | kleiner Ranking-Booster | Graphify-Entitäten (Dokument → Entität), Gewicht 0,05 — erweitert nur die besten Text-Treffer (`graph_top`); ohne Text-Treffer trägt er nichts bei, er ist also kein Rückfall |
| **Authority-Register** | kanonische Quelle, Ablösung, Gültigkeit | `authority_register.json` (Owner-geführt) |
| **Antwort-Tor** | vier Antwortstatus + Abstention-Signale | modellfrei, deterministisch (inkl. abgelaufenes `stale_after` → `belegt_gueltigkeit_unbestaetigt`, ADR-019) |
| **Source-Manifest** | Coverage-Report | `manifest` → `.wikitila/source_manifest.json` |
| **Index-/Quellstand-Abgleich** | Drift erkennen | `check` (neu/geändert/entfernt, nicht lesbar; Exit 1 bei Drift) |
| **Schreibseite & Belegprüfung** | Frontmatter, Zitate, Links, Aufnahme-Gate | `lint` (Frontmatter), `verify` (Links, wörtliche Zitate, Zahlen/Daten/Versionen gegen Originale inkl. Office/PDF), `preflight` (Aufnahme-Vorprüfung inkl. FTS5-/Register-Konflikte), `triage` (offene menschliche Entscheidungen) — rein Standardbibliothek (`wikitila_verify.py`, ADR-019) |
| **Einrichtung** | Ziel-Ordner idempotent einrichten | `init`: Config, leeres Register, `.gitignore`-Einträge (`.wikitila/`, `graphify-out/`), Build, Abgleich, Status |
| **Gesundheitsprüfung** | Index, Register, Graph und Scope in einem Lauf | `doctor` mit stabilen Codes, `--deep`, `--fix`, `--lint` |
| **Wissensgraph** (optional) | Navigation, Querbezüge, Lint-Kandidaten | Graphify + kleines lokales Modell, ohne Thinking |

Aus dem Frontmatter liest der Index von Haus aus `title`, `description`, `status` und `superseded_by` — als flache `schluessel: wert`-Zeilen (keine Listen, keine Verschachtelung). Weitere Felder werden nur auf Wunsch durchsuchbar: `[index] frontmatter_fields = ["tags", "type"]` hängt ihre Werte an das Titelfeld (Opt-in, Vorgabe leer; ADR-017 „vorgeschlagen“ — die Messung am eigenen Katalog entscheidet, ob es Vorgabe wird). Ohne den Schalter bleiben `tags`, `type` und weitere Felder für die Suche wirkungslos (sie wirken z. B. in Obsidian). `lint` prüft genau die Lesesicht des Index: Pflichtfelder (`require`) werden mit derselben Parser-Logik gelesen wie beim Build, damit „lint-konform = index-optimal" gilt.

## Datenfluss

```
Projekt-Ordner (Markdown, unverändert, kanonisch)
   │  .graphifyignore (eine Ausschlussliste für Suche und Graph)
   ▼
wikitila_graph.py (optional)        wikitila.py build
   Ollama ohne Thinking                 Abschnitte → FTS5/BM25
   Dokument → Entitäten                 Link-Graph + Entitäts-Graph
   ▼                                    ▼
graphify-out/graph.json            .wikitila/index.db (eine SQLite-Datei)
   (Navigation: path, explain)         + authority_register.json (Owner)
   ▼                                    ▼
wikitila.py search "Frage"
   BM25 → Dateiname → Graph-Booster → Authority-Register → Antwort-Tor
   Ausgabe: Datei, Überschrift, Originalpassagen, Flags, answer_status

wikitila.py check · doctor · init
   check: Drift per Exit-Code und JSON · doctor: Befunde mit stabilem Code · init: idempotente Einrichtung
```

## Robustheit

- **Unlesbares bleibt im Index (ADR-012).** Schlägt das Lesen einer Datei oder eines Ordners während `build` fehl (gesperrt, Cloud-Platzhalter offline, fehlende Rechte), behält der Eintrag seinen letzten Indexstand, statt zu verschwinden; `removed` gibt es nur für sicher fehlende Dateien. Der Zustand wird gemeldet, nicht geraten: `build` warnt auf stderr, `status` zeigt einen Hinweis, `check` zählt ihn als Drift, `search` warnt, und maschinenlesbar steht er im Schlüssel `unreadable`.
- **Bedienfehler sind kein Antwortstatus.** Eine Frage ohne Suchbegriff (leer oder nur Stoppwörter) endet mit Exit 2 statt mit einem scheinbaren `nicht_belegt` (ADR-003). Ein gesperrter Index („ein anderer build läuft noch“) bekommt eine eigene Meldung.
- **Indexformat und Verarbeitungs-Fingerabdruck (ADR-006, ADR-015).** Was `build` aus einer unveränderten Datei macht, hängt am Code (`INDEX_FORMAT`, derzeit 5) und an vier Optionen (`index.max_chunk_chars`, `index.min_chunk_chars`, `corpus.max_extracted_chars`, `index.frontmatter_fields`). Der letzte Build speichert diese Optionen in `meta.processing`; ein Wechsel löst beim nächsten `build` einen Vollneubau aus („Index-Optionen geändert (index.max_chunk_chars: 450 → 120): Vollneubau“), und bis dahin melden `check` (Drift, `options_changed`), `status` (Hinweis, `options_changed`) und `doctor` (`INDEX_OPTIONEN`, `--fix` baut neu). Davor wirkte eine geänderte Option nur auf geänderte Dateien — der Bestand lief mit dem alten Stand weiter, ohne dass es jemand sah.
- **Beim Chunking entfällt nichts.** Ein Abschnitt, der zu kurz ist, um allein zu stehen (Einleitung ohne Überschrift, Überschrift ohne eigenen Text), wird in Dokumentreihenfolge vor den nächsten stehenden Abschnitt gestellt; dessen `heading` bleibt die eigene Überschrift. Ein Eltern-Titel wie `# TikTok Specs` vor `## Safe Zones` stand vorher nirgends im Index.
- **Register-Alias ist ein Wort-Treffer (ADR-014).** Die kanonische Datei wird gehoben, wenn ein Wort der Frage in `id`, `scope` oder `aliases` des Register-Eintrags steht (Wortgruppen aus `aliases` nur vollständig). `note` ist Beleg und Begründung und wirkt nie; die Teilstring-Regel vor 0.7.0 (`proj` traf „Projekt“) erzeugte `belegt` ohne Texttreffer und bleibt für einen Release als `[authority] alias_match = "teilstring"` erreichbar.
- **Maskierung an der Ausgabe.** Der Index enthält Volltext (lokal, Modus 0600); jede Textausgabe läuft durch `ausgabe_maskierung`: `mask_secrets` (Vorgabe an, ADR-001) für Schlüssel und Passwörter, `mask_contacts` (Opt-in, ADR-016) für E-Mail, Telefon und IBAN — die Regeln treffen bewusst zurückhaltend (Prüfziffer bei IBAN, kein Datum, keine Preiskette), ein verpasster Treffer steht nur im Text. Pfade und Dateinamen bleiben lesbar; die Dateien sind weiterhin auffindbar.
- Diese Änderungen erhöhen das Indexformat: Ein Upgrade von 0.6.0 auf 0.7.0 baut den Index einmal vollständig neu (Meldung „Indexformat 4 → 5: Vollneubau“); danach ist der Build wieder inkrementell (ADR-006).
- **Signale statt Text (ADR-007).** `check` endet bei Drift mit Exit 1 und liefert seine Listen als JSON; `doctor` endet bei Befunden mit Exit 1. Jeder Fehlzustand hat einen Exit-Code, ein JSON-Feld oder eine Warnung — ein Befund nur im Text gilt als nicht signalisiert.
- **Ein Scope für Index und Graph (ADR-011, ADR-013).** Versteckte Dateien und Ordner (Name mit führendem Punkt) sind standardmäßig außerhalb des Index; `[corpus] include_hidden` nimmt einzelne Namen zurück. Davor antwortete eine gelöschte Notiz in `.trash/` als `belegt`. Office-Dateien im Scope werden von `wikitila.py` und `wikitila_graph.py` über `wikitila_extract.py` gemeinsam gelesen; deterministisch nicht extrahierbare Dateien (`fehlendes_paket`, `verschluesselt`, `beschaedigt`, `leer_extrahierbar`) werden getrennt von I/O-Fehlern (`unreadable`) gemeldet und erzeugen keinen Endlos-Drift in `check`.
- **Indexdatei nur für den Eigentümer.** `build` setzt auf POSIX den Modus 0600; die Datei enthält Volltext.
- **Schutz gegen Prompt-Injection im Graph.** `wikitila_graph.py` umschließt Dokumentinhalte in `<document>`-Tags (mit Escaping innerer schließender Tags), damit fremde Office-/PDF-Inhalte als Quelldaten isoliert bleiben. Optional fasst `wikitila_graph.py build --consolidate` Mehrwort-Entitäten gleichen Typs deterministisch zusammen.

## Graph-Schnittstelle

`wikitila_graph.py` schreibt `graphify-out/graph.json`; `wikitila.py build` liest daraus die Dokument-Entitäts-Kanten. Die Schnittstelle zwischen beiden ist der relative Pfad:

- **`source_file` ist immer POSIX-relativ** (Schrägstrich, bezogen auf den Ordner), auf jedem Betriebssystem — unter Windows lauteten die Pfade bisher mit Backslash und passten zu keiner indexierten Datei. Der Index liest alte Caches trotzdem; `wikitila_graph.py migrate-cache` berichtet sie und schreibt sie mit `--write` um.
- **Entitäts-Knoten tragen `file_type: rationale`** statt `concept`, einen Typ, den Graphify nicht kennt. Der Index erkennt Entitäten in beiden Formen, alte Caches bleiben lesbar.
- **Diagnose:** `status` meldet Dokument-Knoten mit Entitäts-Kanten ohne Index-Datei (Pfadformat oder Scope?) und die Abweichung zwischen Graph und Index; `--json` trägt sie unter `graph` (`present`, `documents`, `entity_edges`, `resolved_entity_edges`, `only_index`, `only_graph`).
- **Backend wählbar (ADR-009):** `run` und `bench` sprechen Ollama (Vorgabe) oder ein OpenAI-kompatibles Chat-Completions-Backend. Ein Host außerhalb von localhost verlangt `--allow-cloud` (sonst Exit 2, bevor ein Dokument den Rechner verlässt); der Schlüssel kommt aus einer Umgebungsvariable. Bis zu drei Versuche je Dokument, ungültiges JSON wird einmal repariert; `graphify-out/wikitila_run_summary.json` hält Zähler und Fehlerarten.
- **Grenze:** Der Cache-Schlüssel enthält die plattformeigene Pfadform. Nach einem Wechsel des Betriebssystems extrahiert `run` erneut.
- **Werkzeuge ohne Modell (0.7.0):** `wikitila_graph.py stats` zählt `graph.json` (Knoten, Kanten, Communities, Dokumente, Entitäten); `verify` prüft jeden Cache-Eintrag gegen den vollständigen Quelltext — Entität: jedes Wort des Namens steht im Text; Relation: beide Namen innerhalb von 300 Zeichen — und klassifiziert `supported`/`unsupported`/`absent` (nur berichtend, Exit 0). `run --window` extrahiert lange Dokumente fensterweise statt gekürzt (Opt-in, ein Cache-Eintrag je Dokument mit `"window": true`). Endgültig gescheiterte Antworten werden in `graphify-out/wikitila_fehlgeschlagen.jsonl` gesichert (Zählwerte, Reasoning-Umfang, Textanfang) — die Datei kann Dokumenttext enthalten und gehört wie der Cache nicht ins Repo.

## Design-Entscheidungen (mit Messbeleg)

Die Belege stammen vom 2026-11-14/15 (LLM-Wikitila 0.1.0, privater Referenzkatalog mit 50 Fragen; aus dem Repo nicht nachmessbar). Sie begründen die Entscheidung, sie sind kein aktueller Messstand — der steht in der CI und in `pm/STATUS.md`.

1. **Kein Vector-Store-Dienst.** 26.000 Abschnitte als Vektoren sind 80 MB; Brute-Force braucht 25 ms. Ein Embedding brachte nur in einer frühen Messung mit großen Abschnitten bis +0,18 MRR; in der Endpipeline wurde es nicht gebraucht, um R@10 1,00 zu erreichen. Falls je nötig: Vektoren als Tabelle in derselben SQLite-Datei (optional, aus).
2. **Kein Modell im Laufzeitpfad.** Decision-Modelle (`laya:latest`, `tev1:0.8b`) verschlechterten Ranking (MRR 0,659/0,617 gegen 0,794) und Antwort-Tor (AUC 0,70/0,78 gegen 0,94). Modelle dienen nur dem Graph-Aufbau (einmalig) und optional einem Pflege-Lint.
3. **Authority ≠ Relevanz.** BM25, Linkzahl, Graphzentralität und Datum legen keine fachliche Geltung fest. Nur das Owner-geführte Register entscheidet `canonical`/Ablösung/Gültigkeit.
4. **RRF ≠ Confidence.** Der sichtbare `score` ist ein Rangwert (Reciprocal Rank Fusion), keine Wahrscheinlichkeit. Das Antwort-Tor nutzt `bm25_top` und Struktur-Signale, nie den RRF-Wert als Prozentzahl.
5. **„Nichts gefunden“ ≠ „nichts vorhanden“.** Fehlende Treffer erlauben keine Nichtexistenz-Aussage. Der Status ist `nicht_belegt`, nie „existiert nicht“.
6. **Belegte Aussage als Abnahmeeinheit.** Eine richtige Datei ohne antworttragende Passage ist kein Treffer. Deshalb werden bis zu drei Originalpassagen je Datei ausgeliefert.

## Antwortvertrag

| Status | Bedeutung |
|---|---|
| `belegt` | Datei, Überschrift und zitierte Originalpassage vorhanden |
| `widersprüchlich` | mehrere Werte gefunden; Auflösung sichtbar (`überholt durch`, `kanonisch`). Eine abgelöste Quelle im Ergebnis ist sichtbar und wird über `superseded_in_results`/`resolved_by_authority` ausgewiesen |
| `belegt_gueltigkeit_unbestaetigt` | Beleg vorhanden, fachliche Gültigkeit offen (`proposed`, nicht bestätigt) |
| `nicht_belegt` | keine belastbare Antwort im Repository |

Signale für den Agenten: `unmatched_terms` (Begriff fehlt im gesamten Korpus), `top1_missing_terms` (Begriff fehlt im Top-1-Ergebnis — geprüft gegen den unmaskierten Text, ein maskierter Begriff steht also nicht fälschlich darin), `term_coverage`/`uncovered` (Coverage-Note: welcher Begriff hat keinen ko-lokalen Beleg im selben Chunk — Analog zu Auto Ontologys `check_answerable`), `bm25_top` (roher Relevanzwert), `trace` (aufgelöste Register-Regeln und Begründung des Antwort-Tors) sowie `superseded_in_results`/`resolved_by_authority` (steht eine abgelöste Datei im Ergebnis, und hat jede ihre Nachfolgerin ebenfalls im Ergebnis — dann ist `widersprüchlich` eine sichtbar aufgelöste Ablösung, kein unerklärter Widerspruch). Nahe-am-Thema-Fragen („Safe Zones für Pinterest“) sind ohne Semantik nicht lexikalisch abweisbar — der Agent trifft die Abstention auf Basis dieser Signale; die Coverage-Note macht sie belegbar. Vorab prüft `wikitila.py coverage "Frage"` die Abdeckung ohne Ranking.

**Antwort-Tor-Regel (ADR-008, Opt-in).** Mit `[rank] abstain_min_len` (Vorgabe 0 = aus) wird eine Frage `nicht_belegt`, wenn ein Begriff im Index unbekannt ist, lang genug und die Term-Abdeckung unter `abstain_max_coverage` liegt. Die ODER-Abfrage der Suche liefert sonst zu fast jeder Frage einen Treffer und damit `belegt`. Schwellen gehören zum Vault: am Kalibrierungsteil des Katalogs wählen (`validate_catalog.py --split`, `--sweep-gate`), am Holdout bestätigen.

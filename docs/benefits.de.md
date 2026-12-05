# Belegte Vorteile (Deutsch)

Gegenüberstellung von LLM-Wikitila mit einem **reinen Graph-Rack (GraphRAG)** und einer **reinen Link-Suche** — jeder Vorteil mit Messwert aus dem AGANTILA-Vault (50-Fragen-Katalog, Stand 2026-11-14, LLM-Wikitila 0.1.0; aus dem Repo nicht nachmessbar, siehe [Validierung](validation.de.md)).

## Vergleichsbasis

| Ansatz | Was es macht | Gemessen |
|---|---|---|
| Graph-Rack / GraphRAG (`graphify query`) | Teilgraph als Kontext, Nachbarschaften, Wiki-Zusammenfassungen | R@10 **0,25** (MRR 0,067); älterer Graph R@10 **0,00** |
| Reine Link-Suche | folgt nur Verweisen, kein Volltext-Ranking | im Stack nur als kleiner Booster (Gewicht 0,05) |
| **LLM-Wikitila** | Volltext + deterministische Verknüpfungen + Authority/Freshness + Belegvertrag | R@10 **1,00**, MRR 0,785, p95 ~35 ms |

## Zentrale Vorteile

1. **Deutlich höhere Trefferquote.** R@10 1,00 gegenüber 0,25 beim Graph-Rack. Der Graph allein findet „welche Datei beantwortet das“ kaum; er ist Navigation, nicht Finder.
2. **Schnell und deterministisch.** ~20 ms, ohne Dienst, GPU oder Docker; BM25 und Link-Graph sind reproduzierbar.
3. **Beleg statt Behauptung.** Jede Antwort trägt Datei, Überschrift und Originalpassage. Graph-Zusammenfassungen allein sind kein Beleg — sie können Fehler verdichten.
4. **Gültigkeit statt nur Relevanz.** Graph-RAG kennt Relevanz, nicht Geltung. Das Authority-Register entscheidet, welche Quelle maßgeblich und noch aktuell ist (Preis 299/499/699 → 549/899/1.199 automatisch aufgelöst; abgelaufene `stale_after`-Termine erzwingen `belegt_gueltigkeit_unbestaetigt`).
5. **Kontrolliertes „nicht belegt“.** Das Antwort-Tor weist fehlendes Wissen aus (Status + `unmatched_terms`/`top1_missing_terms`), statt eine plausible Falschantwort zu liefern.
6. **Kein Vector Store nötig.** Ein Embedding brachte nur in einer frühen Messung bis +0,18 MRR; die Endpipeline erreicht R@10 1,00 ohne Vektoren. Kein Dienst, keine 80-MB-Vektordatenbank.
7. **Kein Modell im Laufzeitpfad.** Decision-Modelle verschlechterten Ranking (MRR 0,659/0,617 gegen 0,794) und Antwort-Tor (AUC 0,70/0,78 gegen 0,94). Modelle bleiben dem einmaligen Graph-Aufbau und einem optionalen Pflege-Lint vorbehalten.
8. **Schreibseitige Belegprüfung & Aufnahme-Gate (`v0.7.0`, ADR-019).** `verify` prüft Wikilinks/Markdown-Links, wörtliche Blockquotes gegen Originale (inkl. Office/PDF) sowie Zahlen/Daten/Versionen rein mit der Python-Standardbibliothek; `preflight` bündelt `lint`, `verify`, FTS5-Ähnlichkeit und Register-Konflikte in einem Gate; `triage` sammelt offene menschliche Entscheidungen.
9. **Durchgängige Local-First-Cloud-Grenze (`v0.7.0`, ADR-019).** Alle optionalen Remote-Pfade (`wikitila_graph.py`, `[embedding]`, `[decision]`) verlangen explizites `--allow-cloud` oder `[privacy] allow_cloud_endpoints`, maskieren Geheimnisse/Kontakte vor dem Versand, überspringen `local_only`-/`cloud: deny`-Dateien und führen ein metadatenreines Audit-Log (`graphify-out/wikitila_cloud_audit.jsonl`).
10. **Belegprüfung ohne Fehlalarme, messbare Beleg-Passage (`v0.7.2`–`v0.7.3`, ADR-021, ADR-022, ADR-024, ADR-025).** `verify` behandelt nackte externe Quellennamen als Hinweis statt Verstoß, prüft `[[Wikilinks]]`, Links und pfadförmige Verweise aber weiter streng und toleriert gemischte Anführungszeichen aus PDF-/Web-Kopien; `kind=coverage` prüft die Index-Aufnahme; der Katalogreport misst Belegquote, Deckungsgrad und Stabilität der Beleg-Passage. Agenten bekommen eine Rückfall-Reihenfolge bei `nicht_belegt`, in der der Graph Kandidaten liefert, nie Belege.

## Grenzen (ehrlich)

- Die Zahlen stammen aus einem 50-Fragen-Selbstkatalog mit bekannten Inhalten; sie belegen die **Suchqualität**, nicht jede fachliche Richtigkeit.
- Nahe-am-Thema-Abstention ist eine semantische Aufgabe des Agenten (Signale liefert der Stack).
- Authority-Aussagen wirken erst, wenn das Register vom Owner gepflegt wird.

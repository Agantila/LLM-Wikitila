# Sitzung 2026-12-01 — Plan zum Produktionsplan erweitert (Revision 2)

**Anlass:** Owner-Auftrag: „einen umfassenden Plan entwickeln, diese Probleme so gut es geht, qualitativ hochwertig für eine produktive Umgebung zu lösen“. Plan: `pm/plans/2026-11-30-partnerreview.md`, Revision 2. Kein Code geändert.

## Was getan wurde

- **Fünf weitere Lücken gesucht und belegt** (alle auf Scratch-Korpora, N4 bis N8 im Plan):
  - N4: Eine während des Builds unlesbare Datei — oder ein unlesbarer Ordner — wird aus dem Index entfernt und als „entfernt“ gemeldet. Im Dauerbetrieb (Datei gesperrt, Cloud-Platzhalter offline) verliert die Suche das Dokument bis zum nächsten erfolgreichen Build.
  - N5: Eine leere Frage oder eine nur aus Stoppwörtern bestehende antwortet `nicht_belegt` mit Exit 0.
  - N6: Die Index-Datei entsteht mit Modus 0644, obwohl sie Volltext enthält.
  - N7: Der Freitext `note` des Authority-Registers wirkt als Such-Alias, der Abgleich ist ein Teilstring-Vergleich. Die Doku nennt nur `scope`. Eine unverwandte kanonische Datei erscheint auf Rang 2 mit Label „kanonisch (Thema im Register)“. Ranking-relevant, erst messen (B-050).
  - N8: Es gibt keine statische Prüfung. `uvx ruff check --select F` meldet auf dem Stand 0.4.1 `wikitila_graph.py:216: Undefined name 'save_cached'` — die Regression aus 0.4.0 — und fünf weitere Funde.
- **Vier Verdachtsmomente entkräftet:** Ein Absturz mitten im Build lässt den Index konsistent (eine Transaktion), parallele Builds korrigieren sich selbst, die Bedarfs-Brücke geht per `WIKITILA_CONFIG` ohne Eingriff ins Archiv, und `fts5vocab` ist vorhanden.
- **Plan Revision 2 geschrieben:** Definition of Done für den Dauerbetrieb, Verifikationstabelle F1 bis F18 und N1 bis N8, sechs Muster, dreizehn Entscheidungen (E1–E13) mit Empfehlung, Lösungsdesign in zehn Bereichen bis zur Schnittstelle (Exit-Codes, JSON-Regel, robuster Build, drei Regelvarianten für das Antwort-Tor, Graph-Robustheit und Datenschutzsperre, `init`, `doctor`), 20 Arbeitspakete in drei Stufen, Tests je Paket, Rollout in fünf Stufen, Risiken und Rückweg.
- **PM nachgezogen:** ADR-012 (Unlesbares bleibt im Index) neu, ADR-007 und ADR-008 ergänzt, Backlog B-045 bis B-053, Roadmap (0.4.2, 0.5.0, 0.6.0), STATUS, CHANGELOG.

## Was offen ist

- **Entscheidungen E1–E13** des Owners, insbesondere E12 (Unlesbares bleibt im Index) neben E1, E5, E6, E9 und E10.
- **E11:** Die Patches der Partnerinstallation liegen nicht vor. Vor B-034 und B-035 anfordern.
- **E7 und E13:** `wikitila-prep` ins Repo; `pyproject.toml` vorbereiten, PyPI später.
- Die ADR-Entwürfe sind Vorschläge; erst nach Annahme umsetzen.

## Was die nächste Sitzung wissen muss

- **Nichts ist umgesetzt.** Der Plan ändert keinen Code; die Gates sind unverändert grün (82 Tests, Demo R@10 1,00, Gate Exit 0, lint 0 Verstöße).
- **Reihenfolge in 0.4.2:** AP 1 (statische Prüfung in der CI, fünf Funde beheben) kommt vor allem anderen, danach AP 2 (Graph-Erstlauf). AP 7 beginnt mit einem Lauf auf dem Windows-Runner, nicht mit Fixes.
- **Statisch prüfen ohne Installation:** `uvx ruff check --isolated --select F` (uvx ist vorhanden, ruff ist nicht installiert). Pyflakes-Regeln finden undefinierte Namen — genau die Klasse von Regression aus 0.4.0.
- **Graph-Tests laufen mit Stubs** für `graphify.*` und `chat`, in `test_wikitila.py`. Kein Ollama, kein Graphify, kein Netz. `wikitila_graph.py build` nie im Repo-Ordner starten (schreibt `graphify-out/`).
- **Das Ranking nicht ohne Messung anfassen:** N7 (Alias) ist ranking-ändernd. Demo-Katalog, dann Owner-Katalog, dann ADR.
- **Kein Windows hier.** F10, F16 und die Ausgabe-Kodierung sind nicht am eigenen Rechner geprüft.

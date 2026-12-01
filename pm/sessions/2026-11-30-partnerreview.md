# Sitzung 2026-11-30 — Review der Partnerinstallation verarbeitet (Windows, Graph, Antwortvertrag)

**Anlass:** Owner-Auftrag: fünf Review-Dateien aus einer Partnerinstallation verarbeiten, daraus maximal lernen und die Fixes für Windows, die Werkzeuge und die programmatischen Probleme als Plan beschreiben. Plan: `pm/plans/2026-11-30-partnerreview.md`. Kein Code geändert.

## Was getan wurde

- **Eingelesen:** Fünf Dateien. Vier sind bis auf Zeilenenden bytegleich mit `review/` (Metaprompt DE/EN, Berichte 2026-11-15 und 2026-11-27). Neu ist der Bericht 2026-11-30 (18 Befunde, 3 High); er liegt neutralisiert als `review/report-2026-11-30-partnervault.md` vor (Vault-Name und Personenbezug ersetzt).
- **Verifiziert:** Jeden Befund am Stand 0.4.1 am Code und auf Scratch-Korpora nachgeprüft (Tabelle im Plan). Graphify-Angaben am installierten Quelltext (0.4.16) belegt.
- **Drei eigene Befunde:** N1 versteckte Ordner werden indexiert (eine gelöschte Obsidian-Notiz in `.trash/` antwortet als Top-1 mit `belegt`; die Wurzel von F13). N2 Datei-I/O ohne Encoding in `wikitila_graph.py`, Ausgabe unter Windows vermutlich nicht UTF-8 (nicht verifiziert). N3 die Vermutung des Berichts zu „740 extrahiert, 655 Knoten“ ist widerlegt, der Cache-Schlüssel enthält den Pfad.
- **Korrekturen am Bericht:** F1 kehrt eine dokumentierte Entscheidung um („`check` bleibt bewusst Exit 0“), braucht also ein ADR. F7 ist eine Regression aus `f30afc8` (0.4.0), nicht ein Altbestand. Für F5/F8 ist kein `INDEX_FORMAT`-Sprung nötig, `ent` und `links` entstehen bei jedem Build neu.
- **ADR-007 bis ADR-011** angelegt, Status vorgeschlagen: `check` per Exit-Code, Antwort-Tor als Opt-in, Graph-Backend mit Datenschutzsperre, Graph-Schnittstelle, einheitlicher Scope.
- **Plan** mit den Entscheidungen E1–E11 (je Empfehlung), 16 Arbeitspaketen in drei Stufen (0.4.2 Patch, 0.5.0 Minor, danach), Tests je Paket, Risiken.
- **Backlog** B-028 bis B-044, **Roadmap** (0.4.2 und 0.5.0 neu, Qualität nach 0.6.0), **STATUS** (Stand, Einsatz-Tabelle mit Partnerinstallation, Gates 82/82), **CHANGELOG** `[Unreleased]`, fünf **Memory**-Einträge.

## Was offen ist

- **Entscheidungen E1–E11** des Owners, insbesondere E1 (Exit 1 als Default, breaking), E5 (Antwort-Tor nur als Opt-in), E9 (versteckte Einträge aus dem Scope) und E10 (Konventionen in `AGENTS.md`).
- **E11:** Die Patches der Partnerinstallation (Commits `2a29e62`, `599f3eb`, nicht gepusht) liegen nicht vor. Sie vor B-034/B-035 anfordern und vergleichen.
- **E7:** `wikitila-prep` ins Repo — der Code liegt im Vault, nicht im Repo; die Anforderungsliste steht im Plan (AP15).
- Die ADR-Entwürfe sind Vorschläge; erst nach Annahme umsetzen.

## Was die nächste Sitzung wissen muss

- **Nichts davon ist umgesetzt.** Der Plan ändert keinen Code; die Gates sind unverändert grün (82 Tests, Demo R@10 1,00, Gate Exit 0, lint 0 Verstöße).
- **Zuerst 0.4.2, AP1:** Seit 0.4.0 scheitert jeder erste `wikitila_graph.py run` vollständig (`save_cached` in `_run_pool` nicht importiert), mit Exit 0. Das betrifft auch das Referenz-Vault des Owners, falls dort ein Graph-Lauf ansteht.
- **Die Datei `wikitila_graph.py` hat keinen Test.** Die neuen Graph-Tests laufen mit Stubs für `graphify.*` und `chat`, in `test_wikitila.py` (eine Gate-Datei). Kein Ollama, kein Graphify, kein Netz; `wikitila_graph.py build` nie im Repo-Ordner starten (schreibt `graphify-out/`).
- **Kein Windows hier.** F10 (Store-Stub), F16 (33 Fehlalarme) und die Ausgabe-Encoding-Vermutung sind nicht am eigenen Rechner geprüft; AP4 beginnt deshalb mit einem Lauf auf dem Windows-Runner.
- **Doku trägt verfestigte Zahlen** („18/18 … aktuell 79/79“, „(79)“; tatsächlich 82) und kein Wort zu Windows. Beides ist in AP8/AP6/AP14.
- Lokal Gates mit `python3` (3.14.10) — dieser Rechner hat sqlite3; der Memory-Eintrag `python3-im-path-ohne-sqlite` betrifft den Owner-Rechner.

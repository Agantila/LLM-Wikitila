# Projektgedächtnis — Index

Eine Zeile pro Eintrag. Format und Regeln: `AGENTS.md` Abschnitt 5.

- [Nie auf dem echten Vault testen](nie-auf-echtem-vault-testen.md) — Evaluation und Härtung nur auf synthetischen Korpora
- [FTS5-UNINDEXED ist kein Index](fts5-unindexed-ist-kein-index.md) — `where path=?` auf `t` scannt alles, `chunks` verwenden
- [Graphify heißt auf PyPI graphifyy](graphify-pypi-name.md) — `pip install graphify` installiert ein fremdes Paket
- [read_text normalisiert CRLF](read-text-normalisiert-crlf.md) — Frontmatter in Windows-Dateien wird korrekt erkannt, kein Fix nötig
- [Negativ-Stichwörter nicht indexieren](negativ-stichwoerter-nicht-indexieren.md) — sie zerstören die lexikalische Abstention
- [Maskierung an der Ausgabe, nicht im Index](maskierung-an-der-ausgabe.md) — jedes neue Textfeld durch `ausgabe_maskierung(cfg)`; Wächtertest über alle Befehle seit 0.7.0
- [Synthetische Lastkorpora](synthetische-lastkorpora.md) — so wurden die Skalierungswerte gemessen; Werkzeug `tools/bench.py`; Nachmessung für häufige Terme 2026-12-01
- [Workspace-Einsatz über Release-Worktree](workspace-einsatz-release-worktree.md) — produktive Vaults laufen auf einem Tag, Entwicklung nur hier; Repo nie in indexierten Ordner legen
- [Kurze Abschnitte: nichts entfällt seit 0.7.0](kurze-abschnitte-werden-verworfen.md) — Mitnahmeregel statt Verwerfen; `head` bleibt die eigene Überschrift (B-070)
- [GitHub-Konto kommandobezogen wechseln](gh-konto-kommandobezogen-wechseln.md) — `GH_TOKEN` je Kommando statt `gh auth switch`, sonst pusht der Credential-Helper unter dem falschen Konto
- [Abnahme misst Bestand, nicht Zufluss](abnahme-misst-bestand-nicht-zufluss.md) — Schema-Drift entsteht trotz grüner Katalog-Abnahme, weil die Schreibseite nie geprüft wird
- [python3 im PATH ohne sqlite](python3-im-path-ohne-sqlite.md) — pyenv 3.10 ohne `_sqlite3`; Interpreter je Shell prüfen, Gates mit einem geeigneten Interpreter (`/usr/bin/python3`) laufen lassen
- [Indexformat: Hash reicht nicht](indexformat-hash-reicht-nicht.md) — Parser-Änderungen über `INDEX_FORMAT` (ADR-006), Konfigurationsoptionen über `VERARBEITUNGSOPTIONEN` (ADR-015, seit 0.7.0)
- [Katalog-Feld answer war ungeprüft](katalog-answer-feld-war-ungeprueft.md) — Authority-Fälle mit abgelöster Fassung sind `widersprüchlich`, nicht `belegt`; zweite Instanz `type` (B-066)
- [Chunk-Summe verschlechtert Ranking](chunk-summe-verschlechtert-ranking.md) — bester Chunk je Datei: MRR 0,764 statt 0,682; Abdeckungs-Bonus ebenfalls schlechter; zweite Instanz Register-Alias (B-050)
- [Passagen-Umsortierung nach Term-Deckung verworfen](passage-reorder-term-coverage-rejected.md) — gemessen 2026-12-04: kein Gewinn für `passages[0]`, Passagen-voll schlechter; echter Hebel ist das Datei-Ranking; Auswahlregel nur per ADR (B-015)
- [Boost-Boden verdrängt oberhalb der RRF-Spitze](boost-floor-displaces-above-rrf-top.md) — Skala `1/(rrf_k+Rang+1)`, Vorgabe bindet nur darunter, zwei Fix-Varianten am echten Korpus gemessen schlechter; Designfrage in ADR-023 (B-094/B-095)
- [Windows: python3 ist Store-Stub](windows-python3-ist-store-stub.md) — Interpreter per echtem Aufruf wählen, nicht per `command -v`; CI auf `windows-latest` bestätigt es seit PR #5
- [Graphify-Interna: concept, Verstecktes, Cache-Schlüssel](graphify-interna-concept-und-versteckte.md) — kein `file_type: concept`, alles Versteckte aus, Cache = Inhalt + Pfad
- [Reasoning-Modelle liefern kein JSON](reasoning-modelle-liefern-kein-json.md) — Thinking abschalten, sonst leere Antworten
- [Partner-Klon: lokale Fixes](partner-klon-lokale-fixes.md) — F5 bis F8 und F16 upstream seit 0.4.2/0.5.0 erledigt; vor dem Ersatz des Klons sichern und vergleichen (E11)
- [Schwellen nur mit Holdout wählen](schwellen-nur-mit-holdout-waehlen.md) — Kalibrierung und Holdout trennen, Ziele je Vault
- [PYTHONIOENCODING maskiert Kodierungstests](pythonioencoding-maskiert-kodierungstests.md) — Kodierungs-Gate nur mit `env -u PYTHONIOENCODING` echt; in der CI und in `tools/gates.sh` seit 0.7.0
- [Sub-Agents: Spuren mit Dateibesitz](sub-agenten-spuren-mit-dateibesitz.md) — getrennte Dateirechte, Worktrees, jeden Diff selbst lesen
- [Statistik-Zahlen nicht in Instruktionen](statistik-zahlen-nicht-in-instruktionen.md) — verweisbasiert lösen; Regel steht seit 0.7.0 im Eintrittsblock, AGENTS.md §6 und Metaprompt (B-062)
- [os.walk folgt Windows-Junctions](os-walk-folgt-windows-junctions.md) — jeder Walk prüft `ist_junction()`, sonst Inhalte von außerhalb des Ordners und Schleifen (ADR-004)
- [Graphify-Ignore: nur ganze Kommentarzeilen](graphify-ignore-nur-ganze-kommentarzeilen.md) — Scope-Regeln aus Wikitilas Walks erreichen Graphifys detect() nicht automatisch
- [Passagen: Wortlücke statt Gleichstand](passagen-wortluecke-statt-gleichstand.md) — B-099: Umsortieren hilft nicht, widen/Chunking schon (mit Recall-Gegenprobe)

# Session 2026-12-05 — Rückfall-Reihenfolge bei nicht_belegt

**Frage (Owner):** Wird die Graphify-Logik als Rückfall genutzt, wenn Wikitila nichts liefert?

## Befund
- Code (`search`, `wikitila.py`, Graph-Abschnitt): Der Graph erweitert nur die `graph_top` besten Text-Treffer um verlinkte Dateien und Dateien mit gemeinsamen Entitäten (`graph_weight × Score`). Ohne Text-Treffer trägt er nichts bei; `nicht_belegt` löst nichts aus; Frage-Wörter werden nie direkt mit Entitäts-Labels verglichen. Gewollt (ADR-001), `graphify query` als Dateisuche gemessen R@10 0,25.
- Anweisungen: Eintrittsblock nannte nach `nicht_belegt` keinen nächsten Schritt; die Vault-CLAUDE.md schickte Agenten bei Strukturfragen zuerst zu `/graphify query` (Widerspruch zu „wikitila zuerst“).

## Umgesetzt
- Eintrittsblock (+4 Zeilen), agentic-setup EN/DE §3/§8, operations EN/DE, SKILL.md: Reihenfolge umformulieren (`unmatched_terms`, `coverage`) → `rg -i` → `graphify explain`/`path` für Kandidaten → abstimmen; Graph nie Beleg. Wächtertest erweitert, ADR-025-Nachtrag, B-114.
- Vault (außerhalb des Repos): Vertragsabschnitt in AGENTS.md abgeglichen (mit `./wikitila`), CLAUDE.md-Workflow-Regel auf die Reihenfolge umgestellt.

## Offen
- B-115: Graph-Hinweise bei `nicht_belegt` im Werkzeug — erst messen, dann ADR.

---
name: graphify-ignore-nur-ganze-kommentarzeilen
description: Graphifys eigener .graphifyignore-Leser (0.4.16) verwirft nur ganze Kommentarzeilen — ein Index-Fix an load_ignore allein lässt den Graph-Scope abweichen
type: pitfall
---
Graphify liest `.graphifyignore` selbst (`graphify.detect._load_graphifyignore`, auch aus Elternordnern bis zur `.git`-Grenze) und verwirft nur Zeilen, die mit `#` beginnen. Eine Korrektur nur an `wikitila.load_ignore` (B-091) hätte `copilot/  # Notiz` im Index ausgeschlossen, im Graphen aber als nie treffendes Muster stehen lassen — der Graph extrahierte, was der Index ausschließt. Ebenso erreicht `ist_junction()` Graphifys `os.walk` nicht (B-113). **Warum:** Jede Scope-Regel, die nur in Wikitilas Walks steckt, gilt für die `.md`/`.txt`-Erkennung des Graphen nicht automatisch. **Anwenden:** Bei jeder Änderung an Ignore-, Versteckt- oder Walk-Regeln prüfen, ob `wikitila_graph.detect_docs` dieselbe Regel bekommt (Shim oder Filter gegen `W.walk`), und einen Stub-Test in `test_wikitila_graph.py` ergänzen. Verwandte Einträge: [[os-walk-folgt-windows-junctions]]

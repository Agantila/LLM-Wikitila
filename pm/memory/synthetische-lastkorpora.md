---
name: synthetische-lastkorpora
description: Skalierungswerte stammen aus Zufallskorpora mit 5 Abschnitten pro Datei; Werkzeug ist tools/bench.py; Nachmessung vom 2026-12-01 für häufige Terme
type: reference
---
Lastkorpus: N Dateien in 50 Ordnern, je 5 Abschnitte mit 60 Zufallswörtern aus 4.000 Wörtern plus einem Wikilink. Messwerte am 2026-11-15 (nach ADR-002): Build für 100, 1.000 und 10.000 Dateien 0,0 s, 0,2 s und 3,2 s; Query p50 bei 10.000 Dateien 3 ms. Werkzeug seit 0.5.0: `tools/bench.py` (Optionen `--n`, `--out`, `--keep`, `--mixed`; `--keep --out DIR` behält das Korpus zum Nachmessen, der Index fehlt dort und wird mit `build` erzeugt).
**Nachgemessen am 2026-12-01** (10.000 Dateien, 50.000 Abschnitte, Begriff in jedem Abschnitt steht zusätzlich in jeder Überschrift): Begriff mit 790 Treffern (1,6 %) p50 1,0 ms; Begriff in **allen** 50.000 Abschnitten p50 19,3 ms, p95 19,7 ms. Der frühere Wert „50 ms bei ca. 1.500 Treffern“ (B-012) stammte aus einem älteren Stand; B-012 ist damit geschlossen.
**Warum:** Echte Vault-Zahlen dürfen nicht im Repo erhoben werden ([[nie-auf-echtem-vault-testen]]).
**Anwenden:** Für Vorher-nachher-Vergleiche dieselbe Korpusform verwenden. Die Werte zeigen Größenordnungen, keine Vault-Latenz.

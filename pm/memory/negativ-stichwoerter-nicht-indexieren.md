---
name: negativ-stichwoerter-nicht-indexieren
description: Stichwörter aus Negativ-Testfällen nie in indexierte Dokumente schreiben
type: pitfall
---
Stehen Negativ-Stichwörter („Pinterest“, „Snapchat“, „Zimbabwe“) in einer indexierten Datei, gelten sie als „im Korpus vorhanden“, und `unmatched_terms` meldet sie nicht mehr.
**Warum:** Die Abstention ist rein lexikalisch (ADR-001, kein Modell im Laufzeitpfad).
**Anwenden:** Mess- und Review-Dokumente mit solchen Wörtern gehören nicht in den gemessenen Ordner. Im Demo-Korpus kommen die Negativ-Stichwörter des Beispielkatalogs nicht vor — seit 0.7.0 mechanisch: `test_negativstichwoerter_nicht_im_demo_korpus` (Tabelle `NEGATIV_KENNWORTER` in `TestWaechter070`). **Anwenden:** Ein neuer Negativfall im Beispielkatalog braucht dort seinen Eintrag; die Kennwörter bewusst als Tabelle statt aus der Frage abgeleitet, weil die Ableitung „Negativ-Token ohne Positiv-Token“ auch geteilte Wörter wie „safe zones“ träfe. Verwandt: [[nie-auf-echtem-vault-testen]]

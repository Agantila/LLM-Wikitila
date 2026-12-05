---
name: passagen-wortluecke-statt-gleichstand
description: Owner-Messung B-099 — verfehlte passages[0] sind eine Wortlücke außerhalb der BM25-Abschnitte, keine Auswahlfrage; Umsortieren hilft nicht
type: learning
---
Am Owner-Katalog (2026-12-05, v0.7.3) verfehlten alle Fälle mit knappem BM25-Abstand die Beleg-Passage, und der Beleg stand nie unter den drei BM25-besten Abschnitten der Top-1-Datei, sondern woanders in derselben Datei (7/8). Überschriften-Bevorzugung (+2/−1, Holdout −1) und Gleichstand-Tausch (0) sind deshalb wirkungslos; was hilft, ist mehr Text pro Treffer: `passage_widen = 1` (15 → 18/27 Beleg in den Passagen, ohne Ranking-Kosten) oder größere Abschnitte (`max_chunk_chars` 1800: Belegquote 9 → 14/27, aber R@1 0,86 → 0,83). **Warum:** „knapp“ ist ein Symptom dafür, dass die Frage-Wörter über die Datei verteilt sind und der antworttragende Abschnitt sie nicht enthält. **Anwenden:** Keine weitere Auswahlregel zwischen BM25-Abschnitten versuchen; Belegquote-Verbesserungen über Kontext (widen) oder Chunking messen, Chunking immer mit Recall-Gegenprobe und Holdout. Verwandte Einträge: [[passage-reorder-term-coverage-rejected]] [[schwellen-nur-mit-holdout-waehlen]]

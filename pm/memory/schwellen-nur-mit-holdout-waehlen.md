---
name: schwellen-nur-mit-holdout-waehlen
description: Schwellen und Abnahmeziele nie am Katalog wählen, an dem gemessen wird — Kalibrierung und Holdout trennen, Ziele je Vault
type: learning
---
Im Review 2026-11-30 wurden die Schwellen des Antwort-Tors (7 Zeichen, Coverage 0,5) an denselben 74 Fällen gewählt, an denen sie gemessen wurden: 4 von 10 Negativ-Fällen abgefangen, 0 Fehl-Abstentionen — eine Obergrenze, kein Beleg. Dieselben Abnahmeziele (R@10 ≥ 0,95, MRR ≥ 0,80) gelten für den 1.549-Dateien-Vault des Owners wie für den Partner-Vault mit R@10 0,97/0,89 und MRR 0,65/0,62; das Gate scheitert dort an jedem verfehlten Fall und ist deshalb nicht nutzbar.
**Warum:** Wer Schwelle und Messung derselben Stichprobe entnimmt, misst die Anpassung, nicht die Wirkung. Gleiche Lehre wie [[chunk-summe-verschlechtert-ranking]], dort fürs Ranking.
**Anwenden:** Katalog per `--split` teilen, am Kalibrierungsteil wählen, am Holdout bestätigen, erst dann Vorgabe (ADR-008). Ziele als Vault-Baseline mit Unterschranke führen, nicht als feste Zahl in Prompt und Doku (B-041). Verwandte Einträge: [[abnahme-misst-bestand-nicht-zufluss]]

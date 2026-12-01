---
name: reasoning-modelle-liefern-kein-json
description: Reasoning-Modelle verbrauchen das Token-Budget fürs Denken und liefern leere Antworten — Thinking abschalten, auch hinter OpenAI-kompatiblen Backends
type: learning
---
Beobachtet in der Partnerinstallation (Review 2026-11-30, F9; ein Anbieter, ein Lauf): Mit Standard-Reasoning lieferte ein Aufruf kein JSON (`Expecting value: line 1 column 1`); ein Testaufruf mit `max_tokens` 5 verbrauchte alle Tokens fürs Reasoning. Mit `thinking: {type: disabled}` 0 Fehler bei 740 Dokumenten, 1,57 Dokumente/s mit 4 Workern.
**Warum:** Das JSON-Schema (`format`) zwingt nicht zur Antwort, wenn das Budget im Denkteil endet. Ollama wird mit `think: false` gesteuert; andere Backends haben andere Schalter.
**Anwenden:** Bei jedem Backend außer Ollama das Reasoning ausdrücklich abschalten (ADR-009, B-036). Fehlgeschlagene Aufrufe roh sichern, bevor die Ursache behauptet wird — im Review ist sie nur aus dem Verhalten geschlossen. Verwandte Einträge: [[graphify-interna-concept-und-versteckte]]

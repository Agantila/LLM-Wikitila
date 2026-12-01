# ADR-009: Graph-Extraktion mit wählbarem Backend (Ollama oder OpenAI-kompatibel)

**Status:** angenommen (Entscheid des Owners am 2026-12-01) · **Datum:** 2026-11-30 · **Bezug:** B-036, F9 (Review 2026-11-30), Plan 2026-11-30-partnerreview

## Kontext
`wikitila_graph.py` ruft in `chat()` fest Ollama auf (`/api/chat`, JSON über `format`, `think: false`). Betreiber ohne GPU oder mit schwachem Rechner können den Graphen nicht bauen, obwohl die Schnittstelle klein ist: ein Chat-Aufruf, der JSON liefert. Die Partnerinstallation hat `chat()` per Monkeypatch auf ein OpenAI-kompatibles Backend umgestellt (DeepSeek Flash); der Adapter bricht bei jeder Änderung an `wikitila_graph.py`. Dort beobachtet: Mit Standard-Reasoning lieferte ein Aufruf kein JSON (`Expecting value: line 1 column 1`), ein Testaufruf mit `max_tokens` 5 verbrauchte die Tokens vollständig fürs Reasoning; mit abgeschaltetem Thinking 0 Fehler bei 740 Dokumenten, 1,57 Dokumente/s mit 4 Workern. Ein Anbieter, ein Lauf — andere Backends sind nicht belegt.

`wikitila_graph.py` ist kein Laufzeitpfad: ADR-001 (kein Modell im Laufzeitpfad, Standardbibliothek im Suchpfad) bleibt unberührt. Neu ist, dass Dokumentinhalte einen fremden Anbieter erreichen können — eine Aussage zum Datenschutz wird nötig.

## Entscheidung
1. `wikitila_graph.py run|bench` erhalten `--backend ollama|openai` (Vorgabe `ollama`), `--url`, `--model` und `--api-key-env` (Name der Umgebungsvariable, Vorgabe `WIKITILA_API_KEY`). Schlüssel werden nie als Argument, nie in die Config und nie ins Log geschrieben.
2. Das Backend `openai` spricht `/v1/chat/completions` (Chat-Protokoll) mit JSON-Modus und robuster JSON-Lesung: Code-Zaun entfernen, äußerstes Objekt nehmen, ein Reparaturversuch bei ungültigem JSON. Anbieter-spezifische Parameter zum Abschalten von Reasoning übergibt `--extra-json`; die Doku warnt vor Reasoning-Modellen.
3. **Datenschutzsperre:** Zeigt `--url` auf einen Rechner außerhalb von localhost, verlangt der Aufruf ausdrücklich `--allow-cloud`. Ohne den Schalter endet er mit Exit 2 und der Meldung, welcher Kopf jedes Dokuments (bis `WIKITILA_MAX_CHARS` Zeichen) an welchen Host ginge.
4. Weiter nur Standardbibliothek (`urllib`); die Datei bleibt die optionale Komponente außerhalb des Suchpfads.
5. `SECURITY.md` und die Doku (Installation, Betrieb, Setup-Prompt; DE und EN) sagen: „Alles läuft lokal“ gilt für Suche und Index; der Graph-Build läuft lokal mit Ollama und nur mit Freigabe gegen einen Cloud-Anbieter.

## Alternativen
- **Monkeypatch im Vault belassen:** bricht bei jeder Änderung des Werkzeugs, ist undokumentiert und unsichtbar für andere Installationen. Verworfen.
- **Anbieter-SDK einbinden:** führt eine Abhängigkeit ein und widerspricht der Vorgabe „Laufzeit nur Standardbibliothek“. Verworfen.
- **Nur Doku, kein Schalter:** hebt die Hürde nicht auf, dass Betreiber ohne Ollama gar keinen Graphen bekommen. Verworfen.
- **Cloud ohne Sperre freischalten:** ein Agent, der einem Prompt folgt, könnte Dokumente unbemerkt an einen fremden Host senden. Verworfen.

## Folgen
- Der Setup-Prompt fragt beim Graph-Schritt nach Backend und nennt die Folge für den Datenschutz, bevor ein Cloud-Anbieter genutzt wird.
- Tests fahren das Backend gegen einen lokalen Stub (kein Netz); die Sperre ist für Nicht-localhost-URLs ohne `--allow-cloud` getestet.
- Messwerte des Partners (1,57 Dokumente/s, 0 Fehler bei 740 Dokumenten) sind ein Lauf mit einem Anbieter; sie gehören als Beobachtung, nicht als Zusage, in die Doku.

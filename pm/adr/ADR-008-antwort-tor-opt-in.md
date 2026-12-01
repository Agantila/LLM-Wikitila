# ADR-008: Antwort-Tor-Regel als Opt-in, Schwellen nur mit Holdout

**Status:** angenommen (Entscheid des Owners am 2026-12-01) · **Datum:** 2026-11-30 · **Bezug:** B-037, B-038, F6, F14 (Review 2026-11-30), löst die Folgeoption aus ADR-005 aus

## Kontext
Die Suche verbindet die Frage-Begriffe mit OR. Daher existiert zu fast jeder Frage ein Ergebnis, und das Antwort-Tor vergibt `belegt`, sobald das Top-1-Ergebnis nicht abgelöst und als bestätigt gilt — unabhängig davon, ob das Ergebnis etwas mit der Frage zu tun hat. Gemessen: Partner-Vault 10 von 10 Negativ-Fällen `belegt` (Katalog v2 und Holdout v2, 64 positiv/authority), Referenz-Vault des Owners Abstention-Signal 8/8 bei ebenfalls `belegt`, Demo-Korpus 2/2. ADR-005 hat die Abstention bewusst dem Agenten überlassen und eine Verschärfung des Tors an ein neues ADR mit Messung gebunden.

Die Partnerinstallation hat eine Regel gemessen: `nicht_belegt`, wenn ein im Index unbekannter Begriff ab 7 Zeichen auf eine Term-Abdeckung unter 0,5 trifft — 4 von 10 Negativ-Fällen abgefangen, 0 Fehl-Abstentionen bei 64 Positiv-Fällen. Grenzen (im Bericht selbst genannt): Die Schwellen wurden an denselben Katalogen gewählt, an denen gemessen wurde; ein echter Holdout fehlt. Länge 5 fängt 5 von 10, löst im Demo-Korpus aber eine Fehl-Abstention aus (CI-Gate rot); ohne Coverage-Kriterium gibt es 6 Fehl-Abstentionen bei umschreibenden Fragen.

## Entscheidung
1. **Regel:** Ist ein Frage-Begriff im gesamten Index unbekannt (`unmatched_terms`), hat er mindestens `rank.abstain_min_len` Zeichen und liegt `term_coverage` unter `rank.abstain_max_coverage`, lautet `answer_status = nicht_belegt`. `trace.gate` nennt den Begriff und die Abdeckung. Die Ergebnisse werden unverändert zurückgegeben; der Agent kann weitersehen.
2. **Vorgabe aus:** `abstain_min_len = 0` schaltet die Regel ab. `abstain_max_coverage = 0,5` ist der einzige gemessene Wert und wird erst aktiv, wenn die Länge gesetzt ist. Beide Schlüssel stehen in `DEFAULTS` und `config.example.toml`.
3. **Messwerkzeug statt geglaubter Schwellen:** `validate_catalog.py --sweep-gate` misst auf einem Katalog ein Raster über Länge und Coverage für drei Regelvarianten und nennt je Zelle abgefangene Negativ-Fälle und Fehl-Abstentionen bei positiv/authority. R1: unbekannter Begriff mit Mindestlänge (Regel der Partnerinstallation). R2: *unerklärter* fremder Begriff, das Lexikon des Index kennt weder einen Nachbarn noch eine Zerlegung in bekannte Teile (Komposita). R3: Anteil der bekannten Frage-Begriffe, die im Top-1-Ergebnis fehlen. `validate_catalog.py --split` teilt einen Katalog deterministisch in Kalibrierung und Holdout.
4. **Weg zur Vorgabe:** Schwellen werden am Kalibrierungskatalog gewählt und am Holdout bestätigt (0 Fehl-Abstentionen bei positiv/authority). Erst dann setzt ein neues ADR die Vorgabe. Bis dahin bleibt der Default aus.
5. **Agentenvertrag unverändert stark:** Prompts und Doku sagen ausdrücklich, dass `unmatched_terms`, `top1_missing_terms` und `term_coverage` auch bei `belegt` zu lesen sind.
6. **Auflösung sichtbar machen (F14):** Die Ausgabe erhält `superseded_in_results` (Pfade) und `resolved_by_authority` (Wahr/Falsch: jede abgelöste Datei hat ihre Nachfolgerin im Ergebnis oder im Register). Die Bedeutung von `widersprüchlich` ändert sich nicht: Eine abgelöste Quelle ist im Ergebnis sichtbar.
7. **Eine Frage ohne Suchbegriff** (leer oder nur Stoppwörter) ist ein Bedienfehler und endet mit Exit 2. `nicht_belegt` bleibt Fragen mit Suchbegriff vorbehalten. Bis 0.4.1 antwortete eine leere Frage mit `nicht_belegt` und Exit 0, entgegen dem Grundsatz aus ADR-003, dass ein Bedienfehler kein Antwortstatus ist (am 2026-12-01 ergänzt).

## Alternativen
- **Schwellen der Partnerinstallation als Vorgabe ausliefern:** am eigenen Katalog gewählt, ohne Holdout, und 6 von 10 Negativ-Fällen passieren weiterhin. Widerspricht ADR-005 (Messung vor Verschärfung). Verworfen.
- **Unbekannter Begriff ohne Coverage-Kriterium:** fängt mehr Negativ-Fälle, erzeugt aber 6 Fehl-Abstentionen bei umschreibenden Fragen (Langwörter wie „Werbespruch“, die anders im Vault stehen). Verworfen.
- **Fünfter Status „teilweise belegt“:** ändert den Vier-Status-Vertrag (ADR-001). Verworfen.
- **Modellentscheidung im Tor:** widerspricht ADR-001, Decision-Modelle waren gemessen schlechter. Verworfen.

## Folgen
- Mit Vorgabe (Regel aus) ändert sich kein Antwortstatus bestehender Installationen. Der Ausgabevertrag gewinnt zwei optionale Felder und zwei Konfigurationsschlüssel; neue Felder laufen bei `mask_secrets` durch `mask()`.
- Ein Katalog, der mit eingeschalteter Regel gemessen wird, erwartet für abgefangene Negativ-Fälle `answer: nicht_belegt`. Das Gate bleibt: 0 Fehl-Abstentionen bei positiv/authority.
- ADR-005 bleibt in Kraft: `term_coverage` ist auch mit Regel ein Signal, keine Semantik. Die Regel fängt Fragen mit fremdem Begriff, keine nahe am Thema („Safe Zones für Pinterest“ im Demo-Korpus: Begriff unbekannt, Abdeckung 0,75). Für diese bleibt der Agent zuständig.
- Umsetzungsstand 2026-12-01: Punkt 6 (Auflösungsfelder, B-038) und Punkt 7 (leere Frage, B-048) sind umgesetzt. Die Regel mit ihren Schlüsseln und die Messwerkzeuge (Punkt 1 bis 5) stehen aus (B-037, Release 0.5.0); bis dahin bleibt der Default aus.

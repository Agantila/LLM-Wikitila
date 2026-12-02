# ADR-019: Schreibseitige Belegprüfung, Freshness-Vertrag, durchgängige Cloud-Grenze und Menschen-Triage

**Status:** angenommen (Entscheid des Owners am 2026-12-02: E1–E8 freigegeben; umgesetzt im Branch `fix/offene-punkte-0.7.0`, Plan `pm/plans/2026-12-02-second-brain-architektur-audit.md`) · **Datum:** 2026-12-02 · **Bezug:** B-077 bis B-084, ADR-001, ADR-006, ADR-007, ADR-008, ADR-009, ADR-012, ADR-013, ADR-015, ADR-016

## Kontext

In einer systematischen Architektur-Prüfung wurde LLM-Wikitila (Stand `0.7.0` im Branch `fix/offene-punkte-0.7.0`) gegen ein produktives Referenzmodell für hybride Second-Brain- / AI-Operating-System-Architekturen gespiegelt (vier Alltags-Risse: fehlende wörtliche Belege, blockierende bzw. zersplitterte Eingangswege, unbemerkter Such-/Katalog-Drift, unklare Cloud-Grenze; Abkehr vom manuellen „Prüfzentrum“; codegesteuerte Wissensaufnahme mit zeichenweiser Zitat- und Zahlenprüfung).

Die Prüfung am eigenen Quellcode bestätigte, dass LLM-Wikitila beim **deterministischen Suchkern** (ADR-001), bei **nicht-blockierender Fehlerbehandlung** (ADR-012/ADR-013) und bei der **lokalen Office-Extraktion** (`wikitila_extract.py`) bereits stärker ist als das Referenzmodell. Gleichzeitig legte die Code-Prüfung vier strukturelle Lücken und zwei konkrete Vertragsabweichungen im laufenden Stand offen:

1. **Vertragsbruch bei `stale_after` (`wikitila.py:1329-1330, 1377` vs. `docs/operations.de.md:52`):** `docs/operations.de.md` sichert zu, dass ein überschrittenes `stale_after` im Authority-Register den Antwortstatus `belegt_gueltigkeit_unbestaetigt` auslöst. Tatsächlich berechnet `search()` zwar `stale = True`, prüft im Antwort-Tor (`wikitila.py:1377`) aber ausschließlich `out[0].get("unverified")`. Ein bestätigter (`authority_confirmed: true`) Eintrag mit abgelaufenem `stale_after` liefert fälschlich `belegt`.
2. **Stiller Index-Drift in `search()` (`wikitila.py:1128-1140`):** `search()` meldet nur `meta.unreadable`, prüft aber weder `index_format(c) != INDEX_FORMAT` noch `optionen_geaendert(c, cfg)` noch das Index-Alter (`meta.built`). Ein Agent oder Nutzer, der ohne vorheriges `check`/`build` sucht, erhält ohne Warnung veraltete Treffer.
3. **Lückenhafte Cloud-Grenze (`wikitila_graph.py:661`, `wikitila.py:993-1055, 1480`):**
   - `wikitila_graph.py` erzwingt zwar `--allow-cloud` für Nicht-localhost-URLs (ADR-009) und filtert sensible Dateinamen (`_SENSITIVE_CLOUD_RE`), sendet Dokumenttexte aber **unmaskiert** (ohne `ausgabe_maskierung(cfg)`) an Cloud-Anbieter.
   - `embed_texts()`, `decide()` und `decide_systemone()` in `wikitila.py` prüfen nicht auf `localhost` und haben keine Cloud-Sperre; `_embed()` sendet Text zudem unmaskiert.
   - Es existiert weder eine dokument-/ordnerbezogene Vertraulichkeitssperre (`local_only` / `cloud: deny`) noch ein lokales Transfer-Protokoll für Cloud-Läufe.
4. **Keine schreibseitige Beleg- und Zitatprüfung (`wikitila.py:1898-2032`):** Auf der Leseseite liefert `search` Originalpassagen, aber `lint` prüft nur YAML-Frontmatter. Wörtliche Zitate in Wiki-Seiten, darin enthaltene Zahlen/Daten/Versionen sowie die Existenz interner Links werden nicht verifiziert; es fehlt zudem eine gebündelte Triage-Sicht auf echte offene Entscheidungen sowie ein deterministischer Aufnahme-Vorlauf (`preflight`) und ein Stdlib-Extraktor für lokal archivierte `.html`-Snapshots.

Alle Verbesserungen müssen ADR-001 wahren: Standardbibliothek im Kern, kein Modell im Such-Laufzeitpfad, kein Vector-Store-Dienst, `authority_confirmed: true` ausschließlich durch den Menschen.

## Entscheidung

ADR-001 bleibt unverändert verbindlich. Innerhalb dieser Grenzen werden fünf deterministische Mechanismen ergänzt und ADR-009 auf alle Netzwerkpfade ausgedehnt:

1. **Freshness-Vertrag schließen (`wikitila.py`):**
   - **Antwort-Tor:** Ist auf Top-1 `out[0].get("stale")` wahr, liefert das Antwort-Tor `belegt_gueltigkeit_unbestaetigt` (mit `trace.gate = "Top-1-Quelle veraltet (stale_after überschritten)"`), sofern kein höher priorisierter Zustand (`nicht_belegt`, `widersprüchlich`) greift.
   - **Such-Freshness:** `search()` prüft beim Öffnen `index_format(c) != INDEX_FORMAT` und `optionen_geaendert(c, cfg)` und ergänzt bei Abweichung eine explizite Warnung in `warnings`. Optional warnt `[index] warn_stale_hours` (Vorgabe `0` = aus; konfigurierbar) bei überschrittenem Alter von `meta.built`. Ein neues Flag `search --refresh` führt vor der Suche deterministisch den inkrementellen `build` aus.

2. **Durchgängige, inhaltsbewusste Cloud-Grenze (Erweiterung von ADR-009):**
   - **Einheitliche Host-Sperre:** Alle ausgehenden HTTP-Aufrufe in `wikitila.py` (`embed_texts`, `decide`, `decide_systemone`) und `wikitila_graph.py` (`Backend`) nutzen dieselbe `host_ist_lokal(url)`-Prüfung. Nicht-localhost-Ziele enden mit Exit 2, solange keine ausdrückliche Cloud-Freigabe vorliegt (`--allow-cloud` in `wikitila_graph.py`, `[privacy] allow_cloud_endpoints = false` als Vorgabe in `wikitila.toml` bzw. `--allow-cloud` bei `embed`).
   - **Inhaltsmaskierung vor Versand:** Vor jedem Versand an einen Nicht-localhost-Host läuft der Dokumenttext zwingend durch `ausgabe_maskierung(cfg)` (`mask_secrets` standardmäßig an, `mask_contacts` per Opt-in gemäß ADR-016).
   - **Dokument- und Ordner-Vertraulichkeit:** `[privacy] local_only = []` (Pfad-/Glob-Muster in `wikitila.toml`) sowie Frontmatter `cloud: deny` oder `privacy: local` schließen betroffene Dateien deterministisch von jedem Cloud-Versand aus (sie bleiben lokal voll suchbar).
   - **Lokales Cloud-Transfer-Protokoll:** Jeder Cloud-Lauf schreibt eine kompakte JSONL-Zeile je übertragenem Dokument nach `graphify-out/wikitila_cloud_audit.jsonl` (Zeitstempel, Host, Modell, Dateipfad, gesendete Zeichen, Maskierung aktiv, Anzahl `local_only`-Ausschlüsse — niemals Dokumenttext).

3. **Schreibseitige deterministische Beleg-, Zahlen- und Link-Prüfung (`wikitila.py verify`, Stdlib-only):**
   - Neuer Unterbefehl `wikitila.py verify [datei | --all] [--strict-numbers] [--json]` ohne Modell und ohne Netz:
     - **Link-Prüfung:** Prüft interne Wikilinks `[[...]]` und relative Markdown-Links `[...](...)` gegen den Dateibestand im Ordner; tote Links sind ein Befund.
     - **Zitatprüfung:** Erkennt Zitatblöcke mit Quellenverweis auf eine lokale Datei (Blockquote `>` gefolgt/eingeleitet von einem internen Link oder `Quelle: <pfad>`) und prüft den Zitattext deterministisch gegen den extrahierten Originaltext (auch für Office/PDF über `wikitila_extract.py`, normalisiert über `EX.normalize_text` + Whitespace-Kollaps; optional streng zeichenweise).
     - **Zahlen-, Datums- und Versions-Treueprüfung:** Extrahiert Zahlen, Beträge, Daten und Versionsnummern aus Zitat und zugehörigem Originalschnitt und meldet jede Abweichung als Fehler. Mit `--strict-numbers` (bzw. `[verify] strict_numbers = true`) gelten auch unterschiedliche Zahlendarstellungen (z. B. `5` vs. `fünf`/`five`) als Verstoß.
     - **Exit-Code & Vertrag:** Exit 1 bei Verstoß (ADR-007), Exit 0 bei fehlerfreiem Lauf; `--json` liefert ein stabiles Objekt, abgesichert in `TestJsonContract`.

4. **Gebündelte Menschen-Triage-Queue statt „Prüfzentrum“ (`wikitila.py triage`) und Provenienz-Profil:**
   - Neuer Unterbefehl `wikitila.py triage [--json]` bündelt ausschließlich echte offene Entscheidungen für den Menschen aus lokalem Bestand, Index und Register:
     1. abgelaufene Register-Einträge (`stale_after < heute`),
     2. unbestätigte Register-Vorschläge (`authority_confirmed: false`),
     3. unaufgelöste Ablösungen (`superseded_by` zeigt auf fehlende Datei oder widerspricht dem Register),
     4. dauerhaft unlesbare (`meta.unreadable`) oder nicht extrahierbare (`meta.unextractable`, ohne `fehlendes_paket`) Dateien,
     5. optional (`--with-verify`) gebrochene Zitate und tote Links.
   - Standard-Notizen erfordern keine manuelle Freigabe. Für nachvollziehbare Herkunft wird ein optionales, rein informatives Provenienz-Frontmatter-Profil (`source_url`, `source_sha256`, `captured_at`, `trust_tier`) dokumentiert; `authority_confirmed: true` bleibt exklusiv menschlich (ADR-001 #4).

5. **Single-Intake-Vorprüfung (`wikitila.py preflight`) und lokaler HTML-Extraktor (`wikitila_extract.py`):**
   - `wikitila_extract.py` erhält einen rein standardbibliothek-basierten Extraktor für `.html`/`.htm` (`html.parser`: entfernt Skripte/Styles/Navigation, erhält `<title>`, `<h1>`–`<h3>`, Absätze und Tabellen, mit denselben Größen- und Tiefengrenzen wie die übrigen Extraktoren). Die Aufnahme in `[corpus] include_ext` folgt der Entscheidung E5 des Owners.
   - `wikitila.py preflight <datei> [--json]` bündelt vor Übernahme einer neuen oder geänderten Datei in einem Aufruf: (a) `lint`, (b) `verify` (Links, Zitate, Zahlen) und (c) eine modellfreie Duplikat-/Konflikt-Vorprüfung über FTS5 (Top-5 ähnliche Dokumente im Bestand, betroffene Register-Einträge, Abweichungen zu hinterlegten Register-`value`-Werten).

6. **Optionale Graph-Zitatbelege (nachgelagert):**
   - `wikitila_graph.py` kann optional wörtliche Belegzitate je Relation anfordern und in `wikitila_graph.py verify` deterministisch gegen den Quelltext prüfen (hinter Opt-in, da kleine lokale Modelle das JSON-Budget sonst sprengen können).

## Alternativen

- **Cloud-Bewertungsdienst („Jeff“) im Such- oder Prüfpfad einführen:** Verworfen. Widerspricht ADR-001 #2 (kein Modell im Laufzeitpfad) und ist am eigenen Korpus bereits durch LAYA (`/v1/systemone`, identisches Muster strukturierter Bewertungsfragen) negativ gemessen worden (MRR 0,659/0,617 gegen 0,794; Abstention-AUC 0,70/0,78 gegen 0,94). Semantische Konfliktbewertung bleibt Aufgabe des aufrufenden Agenten oder eines explizit gestarteten Offline-Schritts.
- **Eingebaute tägliche Web-„Quellenwache“ (Crawler/HTTP-Fetcher) oder AIOS-Gesamtorchestrator:** Verworfen. LLM-Wikitila ist bewusst die lokale, netzfreie Such-, Prüf- und Wissensschicht, kein Web-Scraper und kein Workflow-Daemon. Externe Dienste/Agenten können Web-Snapshots als `.html`/`.md` ablegen und `preflight` + `build` über CLI/`--json` einbinden.
- **Manuelles „Prüfzentrum“ mit Freigabe jeder neuen Notiz:** Verworfen. Erzeugt genau den im Referenzbericht dokumentierten Rückstau und „Abnick“-Effekt. Standardfälle regeln deterministische Gates (`lint`, `verify`, `preflight`); der Mensch entscheidet über `triage` und `authority_register.json` nur echte Konflikte und Gültigkeitsfragen.
- **Automatischer stiller `build` bei jedem `search` als Vorgabe:** Verworfen als Default. Ein stiller Schreibvorgang im Lesebefehl verletzt das Prinzip der geringsten Überraschung, kann auf langsamen Netzlaufwerken oder bei gesperrtem Index blockieren und kollidiert mit schreibgeschützten Aufrufen. Stattdessen warnt `search()` immer sichtbar bei Format-/Options-Abweichung und bietet `--refresh` als ausdrücklichen Schalter.
- **Lokale OCR-/LLM-PDF-Extraktion direkt in den Kern ziehen:** Verworfen (bricht ADR-001 #7). Komplexe Scan-/Tabellen-PDFs bleiben außerhalb des Stdlib-Kerns über eine optionale Vorverarbeitungs-Brücke (`B-043` / `wikitila-prep`) oder externe Konverter adressierbar.

## Folgen

- **Positiv:**
  - Schließt zwei echte, am Code belegte Lücken (`stale_after` im Antwort-Tor; fehlende Cloud-Sperre/Maskierung bei Remote-Endpoints).
  - Hebt die Belegbarkeit von der Lese- auf die Schreibseite (zeichenweise Zitat-, Zahlen- und Link-Prüfung über alle unterstützten Dateiformate inkl. Office/PDF).
  - Reduziert menschlichen Pflegeaufwand gezielt auf echte Konflikte und Gültigkeitsfragen (`triage`), ohne ein schwergewichtiges „Prüfzentrum“.
  - Macht LLM-Wikitila über `preflight --json`, `verify --json`, `triage --json` und `search --refresh` nahtlos als deterministisches Wissens-Subsystem in jedem größeren AI Operating System nutzbar.
- **Negativ / Aufwand:**
  - Zusätzliche Unterbefehle (`verify`, `triage`, `preflight`) und Konfigurationsschlüssel (`[privacy] local_only`, `allow_cloud_endpoints`, `[index] warn_stale_hours`, `[verify] ...`) erfordern Dokumentation (DE + EN) und Vertragstests (`TestJsonContract`).
  - Strenge Zitatprüfung kann bei frei paraphrasierten Blockquotes Fehlalarme erzeugen — daher prüft `verify` nur Zitate, die ausdrücklich einen Quellenverweis tragen, und meldet fehlende Verweise getrennt als Hinweis.
- **Migration & Kompatibilität:**
  - `INDEX_FORMAT` bleibt für AP 1–4 unverändert (`"5"`); nur falls `.html` neue Parsing-Änderungen an Bestandsdateien erfordert, greift das Scope-Selbstheilen (`include_ext`) ohne Zwangs-Vollneubau für `.md`.
  - Der Bugfix für `stale_after` ändert `answer_status` nur bei bestätigten Register-Einträgen mit bereits abgelaufenem `stale_after` — bestehende Demo-Katalog-Fälle (gültiges `stale_after`) bleiben bei R@10 1,00 / MRR 1,000; am Owner-Katalog vor Freigabe gegenzuprüfen.
  - Vollständig kompatibel zur geplanten `0.8.0`-Mehrsprachigkeit (`ADR-018`, `pm/plans/2026-12-02-mehrsprachigkeit.md`): keine Überschneidung bei JSON-Schlüsseln, Konfigurationsnamen oder ADR-Nummern.

# Plan & Evaluation: Architektur-Prüfung gegen das hybride Second-Brain-/AIOS-Referenzmodell

**Datum:** 2026-12-02 · **Backlog:** B-077 bis B-084 (B-077 bis B-081 und B-084 erledigt; B-082 und B-083 als P3 offen in `pm/BACKLOG.md`; `ADR-019` angenommen in `pm/adr/INDEX.md`) · **Status:** ✅ (umgesetzt nach Freigabe E1–E8 am 2026-12-02; lokal committet auf `fix/offene-punkte-0.7.0`) · **Branch:** `fix/offene-punkte-0.7.0` (kompatibel zu `0.8.0` / `ADR-018`)

Dieses Dokument enthält (1) die vollständige, am Quellcode von LLM-Wikitila (Stand `0.7.0`, Branch `fix/offene-punkte-0.7.0`) verifizierte Prüfung gegen die Anforderungen der eingereichten YouTube-Zusammenfassung („Vom Second Brain zum hybriden AI Operating System“), (2) eine klare Einstufung je Anforderung in **Besser / Gleich / Schlechter / Nicht abgedeckt**, (3) alle dabei am eigenen Code gefundenen konkreten Schwachstellen und Bugs, (4) die Abgrenzung gegen ADR-001 sowie (5) den produktionsreifen Verbesserungsplan samt Schnittstellen, Testplan, Entscheidungstabelle, Rollout und Rückweg. Entwurf des zugehörigen Architekturentscheids: [ADR-019](../adr/ADR-019-belegpruefung-freshness-und-cloud-grenze.md).

> **Transparenz-Hinweis zur Vorlage:** Die eingereichte Zusammenfassung bricht in Schritt 5 der 8-Schritte-Wissensaufnahme mitten im Satz ab (*„… ob Inhalte bereits vorhanden sind oder eine Ergänzung bzw. einen Widerspruch darstellen.“*). Die Schritte 6 bis 8 sind im vorliegenden Auszug nicht enthalten und werden weder geraten noch bewertet. Reicht der Owner den fehlenden Teil nach, wird die Matrix gezielt ergänzt.

---

## 1. Kurzfassung der Gesamtbewertung

LLM-Wikitila und die im Video beschriebene Architektur teilen dasselbe Fundament — **„Code, wo es geht – KI nur dort, wo es wirklich eine KI braucht“** — setzen es aber an unterschiedlichen Stellen der Wertschöpfungskette um:

- **Wo LLM-Wikitila BESSER ist:**
  - **Such- und Retrieval-Kern:** Vollständig deterministisch, modellfrei, Stdlib-only, 1–4 ms Suchlatenz bei 10.000 Dateien, RRF-Ranking + inkrementeller Link-Graph + Authority-Register + modellfreier Vier-Status-Antwortvertrag. Kein Cloud-Dienst im Laufzeitpfad.
  - **Fehler- und Blockaderesistenz (Riss 2b):** Eine unlesbare oder beschädigte Datei blockiert keinen einzigen Befehl (`ADR-012` behält den letzten Indexstand, `ADR-013` trennt `unextractable` sauber von `unreadable` ohne Endlos-Drift, `wikitila_graph.py` isoliert Dokumentfehler pro Worker mit Cache-Fortsetzung).
  - **Lokale Office-Extraktion:** 10 moderne Office-/Austauschformate (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf`) rein mit Python-Stdlib, strukturerhaltend und gegen ZIP-Bomben/XXE gehärtet (`wikitila_extract.py`).
  - **Datenschutz an der Ausgabegrenze:** `mask_secrets` (Vorgabe an) und `mask_contacts` (Opt-in) schützen alle Textausgaben vor Weitergabe an externe Agenten; Indexdatei mit Modus `0600`.
- **Wo LLM-Wikitila GLEICH ist:**
  - **Hybrid-Trennung (Code / lokale KI / optionale Cloud-KI)** mit `--allow-cloud`-Schranke im Graph-Build.
  - **Drift-Erkennung (`check`):** Schneller Rohbyte-SHA-1-Abgleich mit Exit 1, JSON-Vertrag und Options-Fingerabdruck (ADR-007, ADR-015).
  - **Abkehr vom manuellen „Prüfzentrum“:** Mensch kuratiert nur maßgebliche Geltung (`authority_confirmed: true`), nicht jede Einzelnotiz.
- **Wo LLM-Wikitila SCHLECHTER ist (inkl. 2 echter Code-Lücken in 0.7.0):**
  - **Vertragsbruch bei `stale_after` (`SB-1`):** `docs/operations.de.md:52` verspricht `belegt_gueltigkeit_unbestaetigt` bei abgelaufenem `stale_after`, aber `wikitila.py:1377` prüft `out[0].get("stale")` im Antwort-Tor **nicht** — abgelaufene bestätigte Einträge melden fälschlich `belegt`.
  - **Stiller Drift in `search()` (`SB-2`):** `search()` prüft weder `INDEX_FORMAT` noch `options_changed` noch Index-Alter und hat kein `--refresh`; wer vor `search` kein `check`/`build` ruft, arbeitet unbemerkt auf veraltetem Stand.
  - **Lücken in der Cloud-Grenze (`SB-3`):** `wikitila_graph.py` sendet Dokumentinhalte bei `--allow-cloud` **unmaskiert** (filtert nur Dateinamen); `embed_texts()`, `decide()` und `decide_systemone()` in `wikitila.py` haben **gar keine** `localhost`-Prüfung oder Cloud-Sperre; es fehlt `local_only` für vertrauliche Dateien und ein Cloud-Transfer-Log.
  - **Komplexe PDFs (`SB-7`):** `pypdf` versagt bei Scan-PDFs (`leer_extrahierbar`) und mehrspaltigen Tabellen-PDFs; keine lokale OCR-/Layout-Brücke (`B-043` offen).
  - **Gebündelte Triage für echte Konflikte (`SB-5`):** Offene Entscheidungen für den Menschen (abgelaufene Fakten, unbestätigte Register-Vorschläge, unaufgelöste Ablösungen) sind über vier Befehle verstreut.
- **Was LLM-Wikitila GAR NICHT abdeckt:**
  - **Schreibseitige zeichenweise Zitatprüfung & Zahlen-/Datums-/Versions-Treue (Riss 1 / Schritt 4):** `lint` prüft nur Frontmatter, weder wörtliche Zitate noch Zahlenabweichungen noch tote Links (`SB-4`).
  - **Einheitlicher Eingangsweg / Single-Intake-Vorprüfung (Riss 2a / Schritt 1 & 5):** Kein einzelnes Prüf-Gate (`preflight`), das vor Übernahme in den Bestand Frontmatter, Zitate/Zahlen/Links und deterministische Duplikat-/Konflikt-Hinweise prüft, und kein `.html`-Snapshot-Extraktor (`SB-6`).
  - **Provenienz-/Vertrauensstufen-Profil für Standardfälle** (`trust_tier`, `source_url`, `source_sha256`, `captured_at`).
  - **Web-Abruf / tägliche „Quellenwache“ / Cloud-Judge „Jeff“ / übergeordnetes AIOS** — diese vier Punkte werden nach Prüfung gegen ADR-001 **bewusst nicht** in den Kern von LLM-Wikitila aufgenommen (siehe Abschnitt 4).

---

## 2. Vollständige Anforderungs-Prüfmatrix

Einstufung: **🟢 Besser** · **🟡 Gleich** · **🟠 Schlechter** · **🔴 Nicht abgedeckt** · **⚪ Auszug abgeschnitten**.

| # | Anforderung aus dem Video | Bewertung | Verifizierter Stand in LLM-Wikitila (0.7.0, Code-Beleg) | Einordnung gegen ADR-001 & Aktion |
|---|---|---|---|---|
| **A1** | **Leitprinzip „Code, wo es geht – KI nur wo nötig“** (Determinismus, Reproduzierbarkeit, 0 Laufzeitkosten) | **🟢 Besser** | Suchkern, Chunking, Link-Graph, Authority, Antwort-Tor, Lint, Check, Doctor, Office-Extraktion sind 100 % deterministischer Stdlib-Code (`wikitila.py`, `wikitila_extract.py`, `ADR-001 #2`). KI nur optional offline im Graph (`wikitila_graph.py`). | Kernstärke bewahren; auch neue Prüfungen (`verify`, `triage`, `preflight`) rein deterministisch bauen. |
| **A2** | **Hybrid-Trennung: Code / lokale KI / Cloud-KI** (klare Rollen statt „Alleskönner“-Agent) | **🟡 Gleich** *(🟢 Suche, 🟠 komplexe PDFs)* | Code: `wikitila.py` + `wikitila_extract.py`. Lokale KI: `wikitila_graph.py` (Ollama-Vorgabe) + opt-in `[embedding]`. Cloud-KI: opt-in `--backend openai --allow-cloud` (`ADR-009`). Schwäche: kein lokaler KI-/OCR-Pfad für komplexe PDF-Tabellen/Scans (`wikitila_extract.py:977-1016`). | Gut aufgestellt; für komplexe PDFs optionale lokale Schnittstelle (`B-043`) planen, nie als Pflicht im Kern. |
| **A3** | **Riss 1 — Wörtliche Belege statt bloßer Links („Link ist Hinweis, kein Beleg“)** | **🟡 Gleich** *(🟢 Leseseite, 🔴 Schreibseite)* | **Leseseite stark:** `search` liefert bis zu 3 Originalpassagen (`passages` mit `heading` + `body`) und hebt Register-Werte (`_chunks_with_values`, `wikitila.py:1058-1077, 1277-1340`). **Schreibseite schwach:** Keine Prüfung, ob Zitate in Wiki-Seiten im Original existieren; `lint` prüft nur Frontmatter (`wikitila.py:1898-1936`). | **Hoher Nutzen:** Deterministischen Belegprüfer (`verify`, AP 3) ergänzen. |
| **A4** | **Riss 2a — Einzelne unlesbare/kaputte Datei darf Prozess nicht lahmlegen** | **🟢 Besser** | `ADR-012` (`wikitila.py:368-375, 475-483, 830-874`): unlesbare Dateien/Ordner behalten letzten Indexstand, blockieren keinen Build/Check/Lint. `ADR-013` (`wikitila_extract.py:165-233`): ZIP-Bomben, XXE, verschlüsselte/kaputte Office/PDFs sauber als `unextractable` isoliert (kein Endlos-Drift). `wikitila_graph.py:668-724`: Worker isolieren Einzelfehler, Cache ist fortsetzbar. | Bereits vorbildlich gelöst. |
| **A5** | **Riss 2b — Einheitlicher Eingangsweg (Single-Intake) statt vieler unkontrollierter Wege** | **🔴 Nicht abgedeckt** | Wikitila indexiert passiv, was im Ordner liegt. Es gibt `lint` (nur Frontmatter) und einen Schreib-Vertrag in `docs/agentic-setup.de.md:42-53`, aber keinen einzelnen, maschinellen Aufnahme-Prüfschritt, der Lint + Zitat/Link-Check + Duplikat-/Konflikt-Vorprüfung bündelt. | **Übernehmen als CLI-Gate:** `wikitila.py preflight <datei>` (AP 5) als einheitlicher Prüfeingang für Agenten und Skripte. |
| **A6** | **Riss 3 — Kein veralteter Such-/Katalogstand (Drift vermeiden/erkennen)** | **🟠 Schlechter** *(Erkennung 🟡, Schutz bei `search` & `stale_after` 🟠)* | `check` erkennt Drift zuverlässig (0,3 s, Exit 1, `ADR-007`/`ADR-015`). **Aber am Code verifiziert:** (1) `search()` warnt nicht bei veraltetem `INDEX_FORMAT`, `options_changed` oder altem `meta.built` (`wikitila.py:1128-1140`); kein `--refresh`. (2) Abgelaufenes `stale_after` im Register setzt `answer_status` **nicht** auf `belegt_gueltigkeit_unbestaetigt` (`wikitila.py:1329, 1377` widerspricht `docs/operations.de.md:52`). | **P1-Fix (AP 1):** Bugfix `stale_after` im Antwort-Tor + Drift-/Format-Warnung in `search()` + `--refresh`. |
| **A7** | **Riss 4 — Klare, sichtbare, überprüfbare Cloud-Grenze** | **🟡 Gleich** *(🟢 Suchkern, 🟠 Cloud-Pfade im Detail)* | Suchkern 100 % lokal; `wikitila_graph.py` hat `--allow-cloud` + `--dry-run` (`ADR-009`). **Aber am Code verifiziert:** (1) `wikitila_graph.py:661` sendet Dokumenttexte bei `--allow-cloud` **unmaskiert**; (2) `embed_texts()`/`:993`, `decide()`/`:1020`, `decide_systemone()`/`:1039` haben **keine** `localhost`-Prüfung und keine Cloud-Sperre (`_embed` unmaskiert); (3) kein `local_only` pro Datei/Ordner, kein Cloud-Transfer-Log. | **P1-Härtung (AP 2):** Einheitliche Cloud-Sperre, Pflicht-Maskierung vor Versand, `local_only` + Audit-Log. |
| **A8** | **Prüfzentrum-Lehre: (1) Beleg vor KI-Urteil, (2) Regeln für Normalfall, (3) Mensch nur für echte Konflikte** | **🟡 Gleich** *(Prinzip 🟢, Triage & Vertrauensregeln 🟠)* | `authority_confirmed: true` exklusiv menschlich (`ADR-001 #4`); kein Einzelfall-Genehmigungsstau; `resolved_by_authority` macht aufgelöste Ablösungen sichtbar (`wikitila.py:1344-1346`). **Schwäche:** Keine gebündelte Warteschlange für echte offene Fälle und keine regelbasierten Vertrauensstufen (`trust_tier`) für Standardquellen. | **Verbessern (AP 4):** `wikitila.py triage` + optionales Provenienz-/Vertrauensstufen-Profil. |
| **A9** | **Schritt 1 (Code): Quelle abrufen, unverändertes Original + Weiterleitungen speichern, Herkunft/Vertrauensstufe setzen** | **🔴 Nicht abgedeckt** | Wikitila ruft keine URLs ab und archiviert keine Web-Downloads mit Redirect-Kette; es arbeitet auf vorhandenen lokalen Dateien (unverändert, kanonisch). Keine Provenienz-Felder (`source_url`, `source_sha256`, `captured_at`, `trust_tier`) im Standard-Schema. | Web-Fetcher **ablehnen** (außerhalb Scope); aber lokales Provenienz-Profil + `.html`-Snapshot-Support (AP 4/5) aufnehmen. |
| **A10** | **Schritt 2 (Code / lokale KI): Reintext-Extraktion (Websites per Code, komplexe PDFs per lokaler KI)** | **🟡 Gleich** *(🟢 Office, 🔴 HTML, 🟠 komplexe PDFs)* | `wikitila_extract.py` extrahiert 10 Office-/Textformate per Stdlib + `.pdf` per `pypdf` (mit De-Hyphenation, Tabellen-Kopf-Profilierung, Sicherheitsgrenzen). **Fehlt:** `.html`/`.htm`-Extraktor (Stdlib `html.parser` wäre trivial) und lokale OCR-/Layout-Brücke für Scan-/Tabellen-PDFs. | `.html`/`.htm`-Stdlib-Extraktor in AP 5 aufnehmen; komplexe PDFs über optionale lokale Brücke (`B-043`, AP 6) adressieren. |
| **A11** | **Schritt 3 (Cloud-KI): Kernaussagen-Extraktion mit Themenzuordnung und Zitatpflicht** | **🔴 Nicht abgedeckt** *(teilw. analog `wikitila_graph.py`)* | `wikitila_graph.py` extrahiert `summary`, `entities`, `relations` — aber **ohne** wörtliches Belegzitat (`quote`) und ohne Redaktions-Synthese in Wiki-Seiten (diese Aufgabe liegt im aufrufenden Agenten). | Redaktions-Pipeline bleibt beim Agenten; optionale `evidence_quote` im Graph-Schema (AP 6) stärkt `wikitila_graph.py verify`. |
| **A12** | **Schritt 4 (Code): Zeichenweise Zitatprüfung + strenge Zahlen-/Datums-/Versionsprüfung** | **🔴 Nicht abgedeckt** | `wikitila_graph.py verify` (`:1037-1194`) prüft nur Entitätsnamen-Wörter und 300-Zeichen-Abstand (berichtend, Exit 0). Für Wiki-Dokumente existiert keinerlei zeichenweise Zitatprüfung, keine Zahlen-/Datums-/Versions-Kontrolle und keine Tote-Link-Prüfung. | **Größter Hebel (AP 3):** Rein deterministischer `wikitila.py verify`-Befehl (Stdlib, auch gegen Office/PDF-Originale). |
| **A13** | **Schritt 5: Lokale Suche & Vernetzung + Cloud-Dienst „Jeff“ für Duplikat/Ergänzung/Widerspruch** | **🟡 Gleich** *(Suche/Vernetzung 🟢, Duplikat-Vorprüfung 🟠, „Jeff“ bewusst abgelehnt)* | Lokale Suche + Link-Graph + Entitätsgraph finden Zielseiten in ~3 ms. Es fehlt eine deterministische Duplikat-/Konflikt-Vorprüfung vor dem Schreiben. Ein Cloud-Bewertungsdienst wie „Jeff“ wurde in Wikitila als `LAYA /v1/systemone` (`wikitila.py:1039-1055`) erprobt und im Suchpfad **gemessen schlechter** befunden (`ADR-001 #2`). | Deterministische Vorprüfung in `preflight` (AP 5); kein Cloud-Judge im Kern (`ADR-001 #2`). |
| **A14** | **Übergeordnetes AIOS (Produktion, Ideen, Community, Auswertung, System) & tägliche „Quellenwache“** | **🔴 Nicht abgedeckt** *(bewusst außerhalb Scope)* | LLM-Wikitila ist bewusst die fokussierte lokale Such-, Wissensgraph- und Belegschicht mit stabiler CLI/`--json`-Schnittstelle — kein AIOS-Monolith und kein Web-Monitoring-Daemon. | **Bewusst nicht übernehmen** (Abschnitt 4); stattdessen saubere Einbettbarkeit in jedes AIOS per CLI/`--json` + Exit-Codes weiter stärken. |
| **A15** | **Schritte 6–8 der Wissensaufnahme** | **⚪ Nicht im Auszug** | Im eingereichten Text abgeschnitten (bricht in Schritt 5 ab). | Keine Bewertung auf Vermutungen; bei Nachlieferung ergänzen. |

---

## 3. Am Code verifizierte Schwachstellen & Bugs (Stand 0.7.0)

Alle Befunde wurden am 2026-12-02 direkt gegen `wikitila.py`, `wikitila_extract.py`, `wikitila_graph.py` und `test_wikitila.py` verifiziert:

| ID | Schwere | Befund | Exakter Code-Beleg | Auswirkung im Betrieb |
|---|---|---|---|---|
| **SB-1** | **Hoch (Bug)** | **`stale_after` im Authority-Register setzt `answer_status` nicht auf `belegt_gueltigkeit_unbestaetigt`** | `wikitila.py:1329-1330` berechnet `stale = … < today` und `unverified = … (not confirmed or status in proposed/draft)`. `wikitila.py:1377` prüft aber nur `elif out and out[0].get("unverified"):` — `stale` wird ignoriert! `docs/operations.de.md:52` verspricht explizit das Gegenteil. In `test_wikitila.py` existiert kein einziger Test für `stale` im Antwort-Tor. | Ein vom Owner bestätigter Preis- oder Rechtsstand-Eintrag mit abgelaufenem `stale_after` liefert weiter `answer_status: "belegt"`. Agenten, die auf `answer_status` vertrauen, zitieren abgelaufene Fakten als aktuell. |
| **SB-2** | **Hoch** | **`search()` warnt nicht bei veraltetem Indexformat, geänderten Index-Optionen oder altem Index** | `wikitila.py:1128-1140` prüft nur `unreadable_entries(c)` und Register-Warnungen; `index_format(c) != INDEX_FORMAT`, `optionen_geaendert(c, cfg)` und `meta.built` werden in `search()` ignoriert. Kein `search --refresh`. | Nach einem Tool-Upgrade oder Konfigurationswechsel (`max_chunk_chars`, `frontmatter_fields`) oder vergessenen `build`-Lauf antwortet `search` lautlos auf einem inkonsistenten bzw. veralteten Index. |
| **SB-3** | **Hoch (Datenschutz)** | **Cloud-Grenze ist nicht durchgängig und maskiert Inhalte vor Versand nicht** | (a) `wikitila_graph.py:661` sendet `fence_document(title, body)` bei `--allow-cloud` **ohne** `ausgabe_maskierung(cfg)` (nur Dateinamenfilter `_SENSITIVE_CLOUD_RE`, `:512, 528`). (b) `wikitila.py:993-1055` (`embed_texts`, `decide`, `decide_systemone`) hat **keine** `host_ist_lokal()`-Prüfung und keine `--allow-cloud`-Sperre; `_embed()` (`:1480`) sendet Volltext unmaskiert. (c) Kein `local_only`-Schutz auf Dokument-/Ordnerebene, kein lokales Cloud-Transfer-Log. | Ein versehentlich in einer Markdown-Notiz stehender API-Key (`sk-...`) oder eine IBAN verlässt bei Cloud-Graph-Build im Klartext den Rechner; eine Remote-URL in `[embedding]` oder `[decision]` sendet still Daten ohne Freigabe. |
| **SB-4** | **Hoch (Funktionslücke)** | **Keine schreibseitige Zitat-, Zahlen- und Link-Verifikation** | `wikitila.py:1898-2032` (`lint`) prüft ausschließlich YAML-Frontmatter. `_extract_link_targets` (`:723-743`) verwirft nicht auflösbare Linkziele still. Wörtliche Zitate in Wiki-Seiten sowie Zahlen, Daten und Versionen werden gegen keine Quelle geprüft. | Agenten-geschriebene Wiki-Seiten können tote Links, leicht abgewandelte „Zitate“ oder Zahlendreher enthalten — `lint --all` meldet dennoch 0 Verstöße. |
| **SB-5** | **Mittel** | **Keine gebündelte Menschen-Triage-Sicht & kein Provenienz-/Vertrauensstufen-Profil** | Offene menschliche Entscheidungen (abgelaufene `stale_after`, `authority_confirmed: false`, unaufgelöste `superseded_by`, `unreadable`, `unextractable`) verteilen sich über `status`, `doctor`, `lint` und direktes JSON-Lesen von `authority_register.json`. | Im Alltag werden abgelaufene Fakten oder offene Register-Vorschläge übersehen, oder der Nutzer muss mehrere Befehle kombinieren. |
| **SB-6** | **Mittel** | **Kein einheitliches Intake-Gate (`preflight`) und kein Stdlib-`.html`-Extraktor** | `wikitila_extract.py:1020-1031` deckt 10 Office-/Textformate + PDF ab, aber kein `.html`/`.htm` (gespeicherte Web-Quellen). Vor Aufnahme einer neuen Datei gibt es keinen gebündelten Prüflauf aus Lint + Belegprüfung + Duplikat-/Konflikt-Vorprüfung. | Agenten müssen mehrere Befehle zusammensetzen und erkennen bestehende überlappende/widersprechende Notizen vor dem Schreiben nicht systematisch. |
| **SB-7** | **Mittel** | **Komplexe PDFs (Mehrspalten, Tabellen, Scans) nur eingeschränkt extrahierbar** | `wikitila_extract.py:977-1016` nutzt `pypdf` (`extract_text()`): Scan-PDFs werden korrekt als `leer_extrahierbar` gemeldet, aber ohne lokale OCR-/Layout-Brücke (`B-043` offen) nicht durchsuchbar; komplexe Spalten-PDFs können Text zeilenübergreifend mischen. | Für PDF-lastige Wissensbasen bleibt ein qualitativer Abstand zu spezialisierten lokalen PDF-Konvertern. |
| **SB-8** | **Niedrig** | **Graph-Extraktion ohne wörtliche Belegzitate** | `wikitila_graph.py:40-56` (`SCHEMA`) verlangt `summary`, `entities`, `relations`, aber kein `quote`-Feld; `verify` (`:1037-1194`) prüft daher nur Wortpräsenz und 300-Zeichen-Abstand. | Halluzinierte Relationen zwischen zwei tatsächlich im Dokument vorkommenden Begriffen werden von `verify` als `supported` gewertet, solange die Wörter innerhalb von 300 Zeichen stehen. |

---

## 4. Was bewusst NICHT übernommen wird (ADR-001-Filter)

Wie bei der Prüfung fremder Vorlagen (`NVIDIA/auto-ontology`, `xnx3/translate`) werden Elemente aus dem Video, die den Kern von LLM-Wikitila verwässern oder ADR-001 verletzen, ausdrücklich abgelehnt:

| Baustein im Video | Entscheidung | Begründung (ADR-Bezug) |
|---|---|---|
| **Cloud-Bewertungsdienst „Jeff“ im Laufzeitpfad** | **Nicht übernehmen** | **ADR-001 #2:** Kein Modell im Laufzeitpfad. Dasselbe Muster strukturierter Bewertungsfragen (LAYA `/v1/systemone`, `noul`, `wikitila.py:1039-1055`) wurde am Golden Set gemessen schlechter (MRR 0,659/0,617 vs. 0,794; AUC 0,70/0,78 vs. 0,94). Semantische Konflikte bewertet bei Bedarf der aufrufende Agent auf Basis der deterministischen `preflight`-Kandidaten. |
| **Übergeordnetes AIOS (Produktion, Ideen, Community, Auswertung, System)** | **Nicht übernehmen** | Produktgrenze: LLM-Wikitila ist die fokussierte, portierbare Such-, Beleg- und Wissensgraph-Schicht für beliebige Projekt-Ordner. Sie lässt sich über CLI + `--json` + Exit-Codes in jedes AIOS integrieren, statt selbst ein AIOS zu werden. |
| **Tägliche Web-„Quellenwache“ (Crawler/HTTP-Monitoring externer Websites)** | **Nicht übernehmen** | **ADR-001 #7 & Sicherheit:** Keine Netz-Crawler-Logik, keine SSRF-Angriffsfläche, kein Hintergrund-Daemon im Kern. Externe Skripte/Agenten können Webseiten als `.html`/`.md` lokal sichern; LLM-Wikitila extrahiert und prüft diese lokal (`wikitila_extract.py`, `preflight`, `build`). |
| **Manuelles „Prüfzentrum“ für jede KI-Aussage** | **Nicht übernehmen** | Im Video selbst als gescheiterter Umweg belegt (Kosten + Hunderte offene Fälle + Abnick-Risiko). Stattdessen deterministische Gates (`lint`, `verify`, `preflight`) für den Normalfall und kompakte `triage` nur für echte Konflikte und abgelaufene Gültigkeit. |
| **Cloud-KI als Voraussetzung für Textextraktion oder Wissensaufnahme** | **Nicht übernehmen** | **ADR-001 #6 & #7, ADR-009:** Alles im Kern muss offline, kostenlos und rein mit Python-Stdlib funktionieren; Cloud bleibt stets strikt opt-in mit expliziter Freigabe und Inhaltsmaskierung. |

---

## 5. Lösungsdesign je Arbeitspaket (bis zur Schnittstelle)

### AP 1 — Freshness- & Drift-Vertrag schließen (`wikitila.py`) — B-077 *(P1)*

1. **Bugfix `stale_after` im Antwort-Tor (`wikitila.py:1370-1380`):**
   - Bestehende Priorität im Antwort-Tor:
     1. `not ranked` → `nicht_belegt`
     2. `fremd and cov["term_coverage"] < r["abstain_max_coverage"]` → `nicht_belegt` (ADR-008)
     3. `any(h.get("superseded_by") for h in out)` → `widersprüchlich`
     4. `out and out[0].get("unverified")` → `belegt_gueltigkeit_unbestaetigt` (`"Top-1-Gültigkeit nicht bestätigt"`)
     5. **NEU:** `out and out[0].get("stale")` → `belegt_gueltigkeit_unbestaetigt` (`"Top-1-Quelle veraltet (stale_after überschritten)"`)
     6. sonst → `belegt`
   - Rückwärtskompatibilität: Der JSON-Vertrag (`answer_status`, `stale`, `unverified`, `trace.gate`) bleibt strukturell unverändert; das Verhalten entspricht endlich exakt `docs/operations.de.md:52`.

2. **Index-Freshness-Warnungen in `search()` (`wikitila.py:1128-1145`):**
   - `search()` prüft beim Start (ohne Disk-Walk, reine SQLite-`meta`-Abfrage, < 0,1 ms):
     - `index_format(c) != INDEX_FORMAT` → Warnung in `warnings`: `"Indexformat <alt> ist veraltet (aktuell <neu>) — `wikitila.py build` ausführen"`.
     - `opt_diff := optionen_geaendert(c, cfg)` → Warnung in `warnings`: `"Index-Optionen seit dem letzten Build geändert (<schlüssel>) — `wikitila.py build` ausführen"`.
     - `[index] warn_stale_hours = 0` (neue Config-Option in `DEFAULTS["index"]` + `config.example.toml`; Vorgabe `0` = aus oder `168` = 7 Tage nach Entscheidung E2): Wenn `meta.built` älter als `warn_stale_hours` Stunden ist → Warnung in `warnings`: `"Index ist <N> Stunden alt (Stand <built>) — `wikitila.py check` oder `build` prüfen"`.
   - Kein neuer Pflichtschlüssel im `search --json`-Vertrag (Warnungen fließen sauber in das bestehende Feld `warnings`).

3. **Explizites `search --refresh` (`wikitila.py:1413, 2429`):**
   - `wikitila.py search "Frage" --refresh [--json]` ruft vor der Suche intern `cmd_build` (im stillen Modus bei `--json`, damit stdout reines Such-JSON bleibt; Hinweise auf stderr) auf.
   - Kein stilles Schreiben ohne Flag: Standard-`search` bleibt rein lesend (`require_index`, ADR-003).

---

### AP 2 — Durchgängige, inhaltsbewusste Cloud-Grenze (`wikitila.py`, `wikitila_graph.py`) — B-078 *(P1)*

1. **Einheitliche Host-Prüfung (`host_ist_lokal`):**
   - `host_ist_lokal(url: str) -> bool` (wie in `wikitila_graph.py:302-304`: `""`, `"localhost"`, `"127.0.0.1"`, `"::1"`) auch in `wikitila.py` für `embed_texts()`, `decide()` und `decide_systemone()` nutzen.
   - Neue Konfigurationsschlüssel in `DEFAULTS["privacy"]` (und `config.example.toml`):
     ```toml
     [privacy]
     mask_secrets = true
     mask_contacts = false
     allow_cloud_endpoints = false   # muss true sein (oder --allow-cloud), wenn embedding/decision auf einen Nicht-localhost-Host zeigt
     local_only = []                 # Pfad-/Glob-Muster (z. B. ["privat/*", "vertraege/geheim/**"]), die nie an eine Cloud gehen
     ```
   - Zeigt `embedding.url` oder `decision.url` auf einen Host außerhalb von `localhost` und ist `allow_cloud_endpoints` falsch (und kein `--allow-cloud` bei `embed`), bricht der Aufruf mit `WikitilaError` (Exit 2) ab, bevor ein Request gesendet wird.
   - `doctor` ergänzt einen Hinweis `CLOUD_ENDPOINT_KONFIGURIERT`, wenn `embedding.url` oder `decision.url` auf einen Nicht-localhost-Host zeigt.

2. **Zwingende Inhaltsmaskierung vor jedem Cloud-Versand:**
   - **`wikitila_graph.py`:** Wenn `not b.lokal` (Cloud-Backend mit `--allow-cloud`), lädt `cmd_run` / `cmd_bench` die Maskierungsfunktion aus `wikitila.py` (`ausgabe_maskierung(cfg)`) und wendet sie auf `title` und `body` (bzw. jedes Fenster) an, **bevor** `fence_document()` an den Cloud-Host gesendet wird. Lokales Ollama bleibt unverändert (kein Risiko, lokale Daten zu verlieren).
   - **`wikitila.py` (`_embed`):** Wenn `not host_ist_lokal(cfg["embedding"]["url"])`, läuft jeder Text vor `embed_texts()` durch `ausgabe_maskierung(cfg)`.

3. **Dokument- und Ordner-Vertraulichkeit (`local_only` + Frontmatter):**
   - Hilfsfunktion `ist_local_only(rel: str, raw_frontmatter: dict, cfg: dict) -> bool`:
     - `True`, wenn `rel` auf ein Muster in `[privacy] local_only` passt (gleiche Matching-Logik wie `ignored()`), **oder** wenn im YAML-Frontmatter `cloud: deny` bzw. `privacy: local` steht.
   - Wirkung:
     - Lokale Suche, `build`, `check`, `lint`, `manifest`, lokales Ollama: **unverändert voll enthalten** (Dokument bleibt lokal auffindbar).
     - Cloud-Läufe (`wikitila_graph.py run|bench` mit `not b.lokal`, sowie Remote-`embed`): Datei wird **übersprungen** und gezählt (`local_only_skipped`).

4. **Lokales Cloud-Transfer-Protokoll (`graphify-out/wikitila_cloud_audit.jsonl`):**
   - Bei jedem Cloud-Lauf (`not b.lokal`) schreibt `wikitila_graph.py` (im Sammel-Thread, analog `wikitila_fehlgeschlagen.jsonl`, bereits abgedeckt durch `graphify-out/` in `.gitignore`) je gesendetem Dokument eine Zeile:
     ```json
     {"zeit": "2026-12-02T12:00:00+00:00", "host": "api.anbieter.de", "modell": "...", "path": "doku/preise.md", "zeichen": 4120, "fenster": 1, "mask_secrets": true, "mask_contacts": false}
     ```
   - Enthält **niemals** Dokumentinhalt oder Schlüssel; `wikitila_run_summary.json` ergänzt `local_only_uebersprungen` und `maskierung_aktiv`.

---

### AP 3 — Schreibseitige deterministische Beleg-, Zahlen- und Link-Prüfung (`wikitila.py verify`) — B-079 *(P1/P2)*

Rein mit Python-Standardbibliothek — überträgt Schritt 4 aus dem Video auf alle Dateitypen im Wikitila-Scope (inkl. Office/PDF über `wikitila_extract.py`).

1. **CLI-Schnittstelle:**
   ```bash
   python3 wikitila.py --root <ordner> verify <datei> [--strict-numbers] [--json]
   python3 wikitila.py --root <ordner> verify --all   [--strict-numbers] [--json]
   ```
   - **Exit-Codes (ADR-007):** `0` = keine Verstöße (Hinweise erlaubt) · `1` = mindestens ein Verstoß (toter Link, nicht gefundenes Zitat oder Zahlen-/Datums-/Versions-Abweichung) · `2` = Bedienfehler.
   - **Konfiguration (`DEFAULTS["verify"]` + `config.example.toml`):**
     ```toml
     [verify]
     check_links = true          # interne Wikilinks und relative Markdown-Links auf Existenz prüfen
     check_quotes = true         # Blockzitate mit Quellenverweis gegen Originaldatei prüfen
     check_numbers = true        # Zahlen, Daten und Versionen im Zitat streng gegen Originalstelle prüfen
     strict_numbers = false      # true: auch Zahlwörter (fünf vs. 5 / five) als Abweichung werten
     min_quote_chars = 20        # kürzere Blockquotes (z. B. Hinweise/Callouts `> **Hinweis:**`) überspringen
     exclude = ["CHANGELOG.md", "README*.md", "*template*"]
     ```

2. **Prüfregeln (deterministisch, fehlalarmarm):**
   - **Regel 1 — Interne Links (`broken_link`):**
     - Prüft `[[Ziel]]` / `[[Ziel#Abschnitt|Anzeige]]` (Auflösung wie `_link_maps` über relativen Pfad oder Basename) und lokale Markdown-Links `[Text](rel/pfad.ext)` (ignoriert `http://`, `https://`, `mailto:`, `#anker`, Codeblöcke ```` ``` ```` und Inline-Code `` `...` ``).
     - Existiert das Ziel nicht auf Disk (oder liegt außerhalb `root` via Symlink-Ausbruch) → Verstoß `broken_link`.
   - **Regel 2 — Wörtliche Zitate (`quote_not_found`):**
     - Erkennt Markdown-Blockquotes (`> ...`, mehrzeilig zusammenhängend, ohne Obsidian-Callout-Kopf `> [!NOTE]` und ab `min_quote_chars`), die **unmittelbar** (in derselben Zeile, der Zeile davor oder der Zeile danach) einen internen Quellenverweis tragen:
       - Markdown-Link `[...](pfad.ext)`,
       - Wikilink `[[pfad]]`,
       - oder explizite Zeile `Quelle: pfad.ext` / `Source: pfad.ext`.
     - Lädt die Originaldatei über `extract_source()` — funktioniert also identisch für `.md`, `.txt`, `.docx`, `.xlsx`, `.pptx`, `.odt`, `.ods`, `.odp`, `.csv`, `.tsv`, `.rtf`, `.pdf` (und `.html` nach AP 5)!
     - Normalisiert Zitat und Originaltext über `EX.normalize_text()` + Whitespace-Kollaps (`re.sub(r"\s+", " ", s)`); entfernt optionale äußere Anführungszeichen (`„…“`, `"…"`, `»…«`) und unterstützt Auslassungszeichen `[...]` / `…` durch Segment-Prüfung (jedes Teilsegment muss in Reihenfolge im Original vorkommen, maximal 400 Zeichen Abstand).
     - Fehlt das Zitat im Original → Verstoß `quote_not_found`.
     - Blockquotes **ohne** Quellenverweis in Wiki-Dateien erzeugen **keinen** Verstoß (kein Fehlalarm bei stilistischen Zitaten/Hinweisen), sondern optional einen Hinweis `unattributed_quote`.
   - **Regel 3 — Zahlen-, Datums- und Versions-Treue (`number_mismatch`):**
     - Vergleicht in verifizierten Zitat-Absätzen (und im unmittelbar begleitenden Aussagesatz direkt vor einem Zitat, sofern aktiviert) alle extrahierten **numerischen Fakten**:
       - ISO-/DE-Daten (`2026-12-01`, `01.12.2026`),
       - SemVer / Versionen (`v0.7.0`, `3.11`),
       - Zahlen & Währungen (`549`, `1.199,50`, `25%`, `0,80`),
       - bei `strict_numbers = true`: zusätzlich DE/EN-Zahlwörter (`eins..zwanzig`, `one..twenty`, `hundert`/`hundred`, `tausend`/`thousand`) — genau das Beispiel `fünf` vs. `five` aus dem Video!
     - Jede Zahl/Version/Datumsangabe im Zitat bzw. Beleg-Kontext, die in der zugeordneten Originalpassage nicht vorkommt → Verstoß `number_mismatch`.

3. **JSON-Vertrag (`verify --json`, abgesichert in `TestJsonContract`):**
   ```json
   {
     "checked": 12,
     "ok": 10,
     "violations": 2,
     "notes": 1,
     "excluded": 2,
     "unreadable": 0,
     "counts": {"broken_link": 1, "quote_not_found": 1, "number_mismatch": 0},
     "files": [
       {
         "path": "wiki/preise.md",
         "violations": [{"code": "quote_not_found", "line": 14, "source": "doku/preise_aktuell.md", "detail": "..."}],
         "notes": []
       }
     ]
   }
   ```
   Alle Textfelder in `detail` laufen durch `ausgabe_maskierung(cfg)` (Wächtertest über alle Befehle!).

---

### AP 4 — Menschen-Triage-Queue (`wikitila.py triage`) & Provenienz-Profil — B-080 *(P2)*

Umsetzung der drei Prüfzentrum-Lehren: **kein** Freigabe-Stau für Standardfälle, sondern eine kleine, priorisierte Liste **echter offener menschlicher Entscheidungen**.

1. **CLI-Schnittstelle:**
   ```bash
   python3 wikitila.py --root <ordner> triage [--with-verify] [--json]
   ```
   - Sammelt deterministisch (ohne Modell, < 1 s) alle offenen Fälle in fünf festen Kategorien:
     1. `stale_authority`: Register-Einträge mit `stale_after < heute` (inkl. `id`, `canonical`, `stale_after`, `verified_at`).
     2. `unconfirmed_authority`: Register-Einträge mit `authority_confirmed != true` (offene Vorschläge).
     3. `authority_conflict`: Widersprüche zwischen Frontmatter und Register (z. B. Register führt `canonical` mit `status: accepted`, aber Frontmatter trägt `status: superseded` oder `superseded_by`; oder `superseded_by` zeigt auf eine nicht existierende Datei).
     4. `source_health`: dauerhaft `unreadable` (ADR-012) und `unextractable` (ADR-013 ohne `fehlendes_paket`).
     5. `evidence_violations` (nur mit `--with-verify`): Verstöße aus `verify --all`.
   - Ausgabe: klar gruppiert mit genau einem nächsten Schritt je Fall. `--json` liefert `{"total": N, "by_category": {...}, "items": [{"category", "severity", "path", "id", "detail", "action"}]}`. Exit-Code nach Entscheidung E6 (Vorschlag: `0` wenn leer, `1` wenn offene Fälle — konsistent zu `check`/`lint`/`doctor`).

2. **Provenienz- und Vertrauensstufen-Profil (Doku + `lint`-Kompatibilität):**
   - Optionale flache Frontmatter-Felder für übernommene/archivierte Quellen (kompatibel zu `parse_doc` und `ADR-017`):
     - `source_url`: Ursprungs-URL (falls extern)
     - `source_sha256`: Hash des unveränderten Originals
     - `captured_at`: Abrufdatum (`JJJJ-MM-TT`)
     - `trust_tier`: konfigurierbare Stufe (`primary_official` | `internal_canonical` | `working_draft` | `external_unverified`)
   - Im Authority-Register darf ein Eintrag optional `trust_tier` tragen (wird von `load_register()` durchgereicht und in `search --json` als Zusatzfeld `trust_tier` nur ausgewiesen, wenn gesetzt — oder rein informativ, ohne automatisches `authority_confirmed: true`).

---

### AP 5 — Single-Intake-Vorprüfung (`wikitila.py preflight`) & HTML-Snapshot-Extraktor (`wikitila_extract.py`) — B-081 *(P2)*

1. **Stdlib-Extraktor für `.html` / `.htm` (`wikitila_extract.py`):**
   - Nutzt ausschließlich `html.parser.HTMLParser` (Python-Standardbibliothek, 0 Abhängigkeiten).
   - Überspringt `<script>`, `<style>`, `<noscript>`, `<svg>`, `<template>`, `<nav>`, `<footer>`.
   - Extrahiert `<title>` → `ExtractedDoc.title`, `<meta name="description" content="...">` → `ExtractedDoc.description`.
   - Wandelt `<h1>`–`<h3>` in Markdown `#` / `##` / `###` um (damit `chunk_text` und FTS5-Gewichtung 6/3/1 exakt wie bei `.docx`/`.md` greifen), Absätze/Listen in Blöcke, `<table>` über `_format_table_sheet()` in selbsttragende Tabellenzeilen.
   - Sicherheitsgrenzen: `max_file_bytes` (600 KB wie Text), `MAX_HTML_DEPTH = 128`, `max_extracted_chars = 600_000`, UTF-8 mit CP1252-Fallback (`_decode_text_bytes`).
   - Aufnahme in `include_ext`: per Entscheidung E5 (entweder direkt in `DEFAULTS["corpus"]["include_ext"]` wie Office-Formate, oder als dokumentiertes Opt-in).

2. **Einheitliches Aufnahme-Gate `wikitila.py preflight <datei> [--json]`:**
   - Ein einziger Aufruf für Agenten, Hooks und AIOS-Pipelines, bevor eine neue oder geänderte Markdown-Notiz ins Wiki übernommen wird:
     1. **Schreib-Vertrag (`lint`):** Prüft Frontmatter-Pflichtfelder und Hinweise.
     2. **Beleg- und Link-Prüfung (`verify`):** Prüft interne Links, wörtliche Zitate und Zahlen/Daten/Versionen.
     3. **Deterministische Duplikat- und Konflikt-Vorprüfung (ohne Modell):**
        - Extrahiert signifikante Begriffe aus Titel + Überschriften + erstem Abschnitt der Kandidatendatei und fragt den bestehenden FTS5-Index ab (unter Ausschluss der Datei selbst).
        - Meldet Top-5 ähnliche Bestandsdateien (`similar_docs` mit `path`, `title`, `score`, `heading`).
        - Prüft gegen das Authority-Register (`authority_hits`): Trifft die neue Datei ein bereits kanonisch geregeltes Thema (`alias_woerter`/`alias_gruppen`)? Falls ja, meldet `preflight` die bestehende kanonische Datei, deren `value`-Werte und warnt, wenn die neue Datei andere Zahlenwerte im selben Kontext nennt (`potential_value_conflict`).
   - Ergebnisstatus im JSON:
     - `"reject"` (Exit 1): `lint`-Verstoß oder `verify`-Verstoß (gebrochenes Zitat, Zahlenfehler, toter Link).
     - `"review"` (Exit 0, Signal im JSON/Text): formal gültig, aber hoher Überlappungs-/Authority-Konflikt-Hinweis für Agent oder Mensch.
     - `"ok"` (Exit 0): formal gültig, beleggeprüft, kein Register-Konflikt.

---

### AP 6 — Optionale Graph-Zitatbelege, lokale PDF-Brücke & Doku/Skill (DE + EN) — B-082, B-083, B-084 *(P3)*

1. **Graph-Zitatbelege (`wikitila_graph.py`, Opt-in, B-082):**
   - Optionales Flag `run --with-quotes` erweitert `SCHEMA` für `relations` um ein kurzes Feld `quote` (max. 160 Zeichen, wörtlich aus dem Dokument).
   - `wikitila_graph.py verify` prüft vorhandene `quote`-Felder zeichenweise gegen `EX.normalize_text(body)` (Status `quote_verified` / `quote_mismatch`) statt nur 300-Zeichen-Abstand.
   - Bleibt Opt-in, bis am Owner-Ollama (`--limit 5`) gemessen ist, ob kleine 8B-Modelle das erweiterte JSON zuverlässig einhalten.

2. **Lokale PDF-Vorverarbeitungs-Schnittstelle für Scans & komplexe Tabellen (B-083, Verknüpfung zu B-043):**
   - Kein externes Paket im Kern (ADR-001 #7).
   - Dokumentiertes lokales Muster (und optionaler konfigurierbarer lokaler Extraktor-Befehl oder Anbindung an `wikitila-prep` nach Lieferung des Quelltexts durch den Owner), bei dem Scan-/Tabellen-PDFs lokal in begleitende Markdown-Auszüge mit Provenienz-Frontmatter (`original_path`, `source_sha256`, `extractor`) überführt werden.

3. **Doku, Prompts & Skill synchron (DE + EN, B-084):**
   - `docs/architecture.{de,en}.md`, `docs/operations.{de,en}.md`, `docs/authority-register.{de,en}.md`, `docs/agentic-setup.{de,en}.md`, `SECURITY.md`, `skills/llm-wikitila/SKILL.md`, `config.example.toml`.
   - Agenten-Anweisung im Setup-Prompt & Skill aktualisieren: vor dem Schreiben/Abschließen neuer Wiki-Notizen `preflight <datei>` nutzen; bei Cloud-Graph-Läufen `local_only` und `wikitila_cloud_audit.jsonl` prüfen; wöchentlich `triage` statt manueller Vollkontrolle.
   - Keine festen Test- oder Messzahlen in der Doku (`AGENTS.md §6`, `test_doku_ohne_feste_messwerte`).

---

## 6. Entscheidungstabelle für den Owner

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| **E1** | **Bugfix `stale_after` im Antwort-Tor (AP 1 / SB-1)** | (a) Sofort beheben: `out[0].get("stale")` setzt `answer_status = "belegt_gueltigkeit_unbestaetigt"` (entspricht `docs/operations.de.md:52`) · (b) Doku anpassen und `stale` nur als Flag belassen | **(a) Sofort beheben** — die Doku verspricht dieses Verhalten bereits; ein abgelaufener Preis-/Rechtsstand darf nicht als `belegt` durchgehen. Vor Release am Owner-Katalog gegenprüfen. |
| **E2** | **Index-Alter-Warnung in `search()` (`[index] warn_stale_hours`, AP 1 / SB-2)** | (a) Format- und Options-Warnung in `search()` immer an; zeitliche Alterswarnung als Opt-in (`warn_stale_hours = 0`) · (b) zeitliche Warnung standardmäßig nach 168 h (7 Tage) aktiv · (c) zusätzlich `search --refresh` anbieten | **(a) + (c):** Format-/Options-Drift in `search()` immer melden (0 Fehlalarme), zeitliche Warnung als Opt-in (`warn_stale_hours = 0`, weil ruhige Archive wochenlang unverändert bleiben dürfen), plus explizites `search --refresh`. |
| **E3** | **Durchgängige Cloud-Grenze & Pflicht-Maskierung (AP 2 / SB-3)** | (a) Einheitliche `localhost`-Sperre für `embed`/`decision`/`graph` + Pflicht-Maskierung vor jedem Cloud-Versand + `[privacy] local_only` + `wikitila_cloud_audit.jsonl` · (b) nur Maskierung in `wikitila_graph.py` ergänzen | **(a) Vollständig umsetzen** — schließt alle drei realen Datenschutzlücken konsistent zu ADR-009 und `SECURITY.md`, mit sehr geringem Code-Umfang. |
| **E4** | **Strenge der Zahlenprüfung in `wikitila.py verify` (AP 3 / SB-4)** | (a) Ziffern/Daten/Versionen standardmäßig streng (`check_numbers = true`), Zahlwort-Abgleich (`fünf` vs. `5`/`five`) als Opt-in `--strict-numbers` · (b) Zahlwort-Abgleich immer an · (c) nur Zitattext prüfen, keine gesonderte Zahlenprüfung | **(a) Ziffern/Daten/Versionen an, Zahlwörter als `--strict-numbers`** — fängt echte Zahlendreher ohne sprachbedingte Fehlalarme im Alltag; wer maximale Strenge wie im Video will, schaltet `--strict-numbers` an. |
| **E5** | **`.html`/`.htm`-Stdlib-Extraktor im Standard-Scope (AP 5 / SB-6)** | (a) In `wikitila_extract.py` aufnehmen und in `DEFAULTS["corpus"]["include_ext"]` aufnehmen (bestehende `wikitila.toml` bleibt unberührt, wie bei ADR-013) · (b) Extraktor einbauen, `.html`/`.htm` aber nur als Opt-in (manuell in `include_ext` eintragen) | **(b) Extraktor einbauen, `.html`/`.htm` als Opt-in** — Projektordner enthalten oft generierte HTML-Berichte/Coverage-Reports/Docs, die sonst unerwartet den Index fluten; wer Web-Snapshots archiviert, ergänzt `".html"` bewusst in `include_ext`. |
| **E6** | **Exit-Code von `wikitila.py triage` (AP 4 / SB-5)** | (a) Exit `1` bei offenen Fällen, Exit `0` wenn leer (konsistent zu `check`, `lint`, `doctor`, ADR-007) · (b) immer Exit `0` (rein berichtend wie `status`) | **(a) Exit 1 bei offenen Fällen** — passt zur verbindlichen Signal-Regel (ADR-007: jeder Handlungsbedarf hat Exit 1; Skripte, die nur berichten wollen, nutzen `|| true` oder `--json`). |
| **E7** | **Graph-Zitatbelege (`wikitila_graph.py run --with-quotes`, AP 6 / SB-8)** | (a) Als Opt-in nach AP 1–5 umsetzen und am Owner-Ollama mit `--limit 5` testen · (b) zurückstellen (P3), bis B-061 (`--window`) am echten Ollama gemessen ist | **(b) Zurückstellen bis B-061 gemessen ist** — erst den bestehenden `--window`-Lauf am echten Ollama verifizieren, bevor das Extraktions-JSON weiter vergrößert wird. |
| **E8** | **Umsetzungs-Zuschnitt & Reihenfolge (Release-Zuordnung)** | (a) **Stufe 1 (AP 1 + AP 2)** als kleines Härtungspaket direkt nach `0.7.0` (oder in `0.8.0` zusammen mit Mehrsprachigkeit); **Stufe 2 (AP 3 + AP 4 + AP 5)** als eigenes Paket `0.9.0` · (b) Alles zusammen als großes Release nach `0.8.0` | **(a) Zweistufig** — AP 1 (Bugfix `stale_after` + Such-Freshness) und AP 2 (Cloud-Grenze) sind klein, risikoarm und schließen echte Betriebs-/Datenschutzlücken sofort; AP 3–5 (`verify`, `triage`, `preflight`, `.html`) bilden danach ein sauberes, eigenständig testbares Feature-Release. |

---

## 7. Definition of Done & Testplan (synthetische Korpora, kein Netz)

Alle neuen Tests laufen über `neues_verzeichnis(self)` in `test_wikitila.py`, `test_wikitila_extract.py` und `test_wikitila_graph.py` ohne Netz und ohne echten Vault. Alle sechs Gates aus `AGENTS.md §4` (`tools/gates.sh`, inkl. `ruff`, Demo-Katalog `--gate`, `lint --all` und `LC_ALL=C`-Kodierungs-Gate) müssen grün sein.

| AP | Neue Tests | Abgedecktes Verhalten (Abnahmekriterium) |
|---|---|---|
| **AP 1** | `test_search_stale_confirmed_entry_sets_unbestaetigt` · `test_search_fresh_confirmed_entry_stays_belegt` · `test_search_warns_on_outdated_format_and_options` · `test_search_warn_stale_hours_opt_in` · `test_search_refresh_rebuilds_before_search_and_keeps_clean_json` | SB-1 & SB-2 behoben: abgelaufenes `stale_after` ergibt `belegt_gueltigkeit_unbestaetigt`; `search` warnt bei Format-/Options-Drift; `--refresh` liefert sofort neue Datei und reines JSON auf stdout |
| **AP 2** | `test_embed_blocks_remote_url_without_cloud_opt_in` · `test_decision_blocks_remote_url_without_cloud_opt_in` · `test_embed_masks_secrets_for_remote_endpoint` · `test_graph_cloud_masks_secrets_and_contacts_before_send` · `test_graph_cloud_skips_local_only_glob_and_frontmatter` · `test_graph_cloud_writes_audit_jsonl_without_body` · `test_doctor_notes_remote_endpoint` | SB-3 behoben: kein ungenehmigter Remote-Call; Secrets/Kontakte werden vor Cloud-Versand maskiert (Stub prüft empfangenen HTTP-Body); `local_only` und `cloud: deny` bleiben lokal suchbar, verlassen aber nie den Rechner; Audit-Log enthält Metadaten, keinen Dokumenttext |
| **AP 3** | `test_verify_detects_broken_wikilink_and_markdown_link` · `test_verify_ignores_links_in_code_blocks_and_external_urls` · `test_verify_quote_exact_match_md_and_docx` · `test_verify_quote_mismatch_exits_1` · `test_verify_quote_ellipsis_segments_in_order` · `test_verify_number_date_version_mismatch` · `test_verify_strict_numbers_word_vs_digit` · `test_verify_masks_secrets_in_json_output` | SB-4 behoben: zeichenweise Zitatprüfung (auch gegen `.docx`/Office-Original), Zahlen-/Datums-/Versions-Treue, `--strict-numbers` (`5` vs. `fünf`/`five`), tote Links, Exit 1 bei Verstoß, Maskierung greift auch in `verify` |
| **AP 4** | `test_triage_collects_stale_unconfirmed_conflicts_and_unreadable` · `test_triage_clean_vault_exits_0` · `test_triage_with_verify_includes_broken_quotes` · `test_triage_json_contract` | SB-5 behoben: alle offenen menschlichen Entscheidungen in einem Lauf, klare Kategorien, stabile JSON-Struktur |
| **AP 5** | `test_extract_html_headings_tables_and_strips_scripts` · `test_extract_html_depth_and_size_limits` · `test_preflight_rejects_lint_or_quote_violation` · `test_preflight_reports_similar_docs_and_authority_conflict` · `test_preflight_ok_clean_file` | SB-6 behoben: sicherer Stdlib-HTML-Extraktor; `preflight` bündelt Lint + Verify + BM25-/Authority-Konflikt-Vorprüfung in einem deterministischen Aufruf |
| **Vertrag** | `TestJsonContract` (erweitert um `verify --json`, `triage --json`, `preflight --json`), `test_maskierung_alle_befehle` (erweitert um neue Befehle), `test_doku_ohne_feste_messwerte`, `LC_ALL=C`-Gate | Keine gebrochenen JSON-Verträge; vollständige Maskierungs- und Kodierungssicherheit unter Linux und Windows |

---

## 8. Rollout, Abhängigkeiten & Rückweg

### Abhängigkeiten im Repository (Stand 2026-12-02)
1. **Uncommitteter Stand `0.7.0` (`fix/offene-punkte-0.7.0`):** Die Dateien `pm/BACKLOG.md`, `pm/STATUS.md`, `pm/adr/INDEX.md` und der `0.7.0`-Code im Arbeitsbaum wurden für dieses Audit bewusst **nicht** verändert. Erst nach dem Commit/Merge von `0.7.0` werden `B-077` bis `B-084` in `pm/BACKLOG.md` und `ADR-019` in `pm/adr/INDEX.md` nachgetragen.
2. **Parallel geplantes `0.8.0` (Mehrsprachigkeit, `ADR-018`):** Vollständig überschneidungsfrei. `verify --strict-numbers` profitiert künftig direkt von mehrsprachigen Zahlwort-Tabellen, hängt aber technisch nicht davon ab.

### Stufenweiser Rollout
- **Stufe 1 (Härtung, sofort nach `0.7.0`):** AP 1 (`stale_after` + Such-Freshness + `--refresh`) und AP 2 (durchgängige Cloud-Grenze + Pflicht-Maskierung + `local_only` + Audit-Log).
  - *Owner-Prüfung:* Nach Umsetzung am eigenen Referenz-Katalog prüfen, ob bestehende Einträge mit abgelaufenem `stale_after` nun erwartungsgemäß `belegt_gueltigkeit_unbestaetigt` liefern (ggf. `stale_after` aktualisieren).
- **Stufe 2 (Beleg- & Triage-Schicht):** AP 3 (`verify`), AP 4 (`triage` + Provenienz-Profil), AP 5 (`preflight` + `.html`-Extraktor).
  - *Demo-Korpus-Check:* `examples/demo-corpus` muss `verify --all` und `triage` mit Exit 0 bestehen (Gate-Ergänzung prüfen).
- **Stufe 3 (Nachgelagert, P3):** AP 6 (Graph-Zitatbelege nach B-061-Messung, lokale PDF-Brücke nach B-043-Lieferung).

### Risiken & Rückweg

| Risiko | Gegenmaßnahme / Rückweg |
|---|---|
| `stale_after`-Bugfix kippt bestehende Katalog-Fälle im Owner-Vault von `belegt` auf `belegt_gueltigkeit_unbestaetigt` | Gewolltes, dokumentiertes Verhalten (`docs/operations.de.md:52`). Owner prüft am RC-Worktree vor Release und aktualisiert ggf. `stale_after` im eigenen `authority_register.json`. |
| `verify` erzeugt Fehlalarme bei frei formatierten Blockquotes in Bestands-Vaults | Nur Blockquotes mit ausdrücklichem lokalem Quellenverweis werden als Verstoß gewertet; `[verify] exclude` und `min_quote_chars` konfigurierbar; `verify` ist ein eigener Befehl und blockiert weder `build` noch `search`. |
| Pflicht-Maskierung in `wikitila_graph.py --allow-cloud` versteckt einen technischen Bezeichner (40-Zeichen-Regel) als `[maskiert]` | Trifft nur Nicht-localhost-Cloud-Läufe; lokales Ollama bleibt unmaskiert. `mask_secrets` schützt ausdrücklich vor API-Key-Abfluss und ist bei Bedarf über `[privacy] mask_secrets = false` pro Ordner steuerbar. |
| Neue Befehle (`verify`, `triage`, `preflight`) vergrößern `wikitila.py` | Saubere, gekapselte Funktionen (oder eigenes Stdlib-Modul `wikitila_verify.py`, falls `wikitila.py` > 2.800 Zeilen überschreitet — im gleichen Muster wie `wikitila_extract.py`, keine Zusatzabhängigkeit). Rückweg: Jeder Befehl ist additiv; bestehende Befehle und JSON-Schlüssel bleiben stabil. |

---

## 9. Ergebnis (nach Abschluss)

**Umgesetzt am 2026-12-02** nach pauschaler Freigabe aller Empfehlungen E1 bis E8 durch den Owner („Empfehlungen freigegeben und bitte dokumentiert implementieren und auch diese Analyse“). Lokal committet auf `fix/offene-punkte-0.7.0`.

- **AP 1 (B-077, `wikitila.py`):** Bugfix `stale_after` im Antwort-Tor (`out[0].get("stale")` → `answer_status = "belegt_gueltigkeit_unbestaetigt"` mit `trace.gate` „Top-1-Quelle veraltet (stale_after überschritten)“); `search()` meldet veraltetes `INDEX_FORMAT`, `optionen_geaendert` und optionales `[index] warn_stale_hours` in `warnings`; `search --refresh` baut inkrementell nach (bei `--json` stdout-sauber).
- **AP 2 (B-078, `wikitila.py`, `wikitila_graph.py`):** Einheitliche `host_ist_lokal()`- und Cloud-Sperre (`pruefe_cloud_freigabe`) für `embed_texts`, `decide`, `decide_systemone` (`[privacy] allow_cloud_endpoints`, `embed --allow-cloud`); zwingende `ausgabe_maskierung(cfg)` vor jedem Cloud-Versand in `wikitila_graph.py` und `_embed()`; `[privacy] local_only` + Frontmatter `cloud: deny`/`privacy: local`; dokumenttextfreies Transfer-Protokoll `graphify-out/wikitila_cloud_audit.jsonl`; `doctor`-Hinweis `CLOUD_ENDPOINT_KONFIGURIERT`.
- **AP 3, AP 4, AP 5b (B-079, B-080, B-081, neues Stdlib-Modul `wikitila_verify.py`, `wikitila.py`, `pyproject.toml`):**
  - `verify [datei | --all] [--strict-numbers] [--json]`: tote Wikilinks/Markdown-Links (Codeblöcke & externe URLs ausgenommen), zeichenweise Zitatprüfung gegen Originale (inkl. Office/PDF über `wikitila_extract.py`, Auslassungszeichen `...`/`[...]`/`…`), Zahlen-/Datums-/Versions-Treue in Zitat und Begleitsatz, `--strict-numbers` für DE/EN-Zahlwörter (`fünf` vs. `five`/`5`), Exit 1 bei Verstoß.
  - `triage [--with-verify] [--json]`: bündelt `stale_authority`, `unconfirmed_authority`, `authority_conflict`, `source_health`, optional `evidence_violations`; Exit 1 bei offenen Fällen.
  - `preflight <datei> [--strict-numbers] [--json]`: bündelt `lint` + `verify` + FTS5-Ähnlichkeitssuche (`similar_docs`) + Register-Konfliktprüfung (`authority_hits`, `potential_conflicts`); `"reject"` Exit 1, `"review"`/`"ok"` Exit 0.
  - `wikitila_verify` wird in `wikitila.py` lazy importiert (damit Standalone-Kopien für `init`/`build`/`search` wie in `test_init_ohne_vorlagendatei` unverändert funktionieren) und ist in `pyproject.toml` (`py-modules`) eingetragen.
- **AP 5a (B-081, `wikitila_extract.py`):** Stdlib-Extraktor für `.html`/`.htm` (`html.parser`, Opt-in via `[corpus] include_ext` nach E5; entfernt `script`/`style`/`noscript`/`svg`/`template`/`nav`/`footer`, erhält Titel, Beschreibung, `h1`–`h3` und Tabellen mit `MAX_HTML_DEPTH = 128`).
- **AP 6 (B-084, Doku & PM):** `ADR-019` angenommen und in `pm/adr/INDEX.md` eingetragen; `config.example.toml`, `SECURITY.md`, `AGENTS.md`, `skills/llm-wikitila/SKILL.md`, `docs/architecture.{de,en}.md`, `docs/operations.{de,en}.md`, `docs/agentic-setup.{de,en}.md`, `CHANGELOG.md`, `pm/BACKLOG.md`, `pm/STATUS.md`, `pm/ROADMAP.md` und Sitzungsnotiz nachgezogen.
- **Abweichungen / Offene Folgearbeiten:**
  - E7 (`B-082`: Graph-Zitatbelege `run --with-quotes`) und `B-083` (lokale PDF-OCR-/Layout-Brücke) bleiben gemäß Beschluss E7 als P3 offen.
  - `INDEX_FORMAT` blieb unverändert (`"5"`), `test_index_fingerabdruck` unverändert grün.
  - Demo-Korpus `verify --all` und `triage` geprüft (beide Exit 0).
  - Unberührt blieben die zwei Entwurfsdateien für `0.8.0` (`ADR-018` und `pm/plans/2026-12-02-mehrsprachigkeit.md`).

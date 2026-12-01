# ADR-013: Office-Standard-Dateitypen direkt im Such- und Graph-Scope

**Status:** angenommen (Umsetzungsauftrag des Owners am 2026-12-01) · **Datum:** 2026-12-01 · **Bezug:** ADR-001 (Punkt 3 und 7), ADR-006, ADR-011, ADR-012, B-043, B-054 bis B-060, Plan `pm/plans/2026-12-01-office-dateitypen.md`

## Kontext

ADR-001 legt fest:

- Punkt 3: `Scope = .md/.txt`. Alle anderen Dateitypen führt das Source-Manifest als Ausschluss.
- Punkt 7: Laufzeitcode nur mit der Python-Standardbibliothek (≥ 3.11); optionale Pakete nur in `wikitila_graph.py` oder hinter Schaltern.

In realen Wissens- und Projektordnern liegen maßgebliche Fakten (Preise, Verträge, Kalkulationen, Präsentationen, Spezifikationen, Angebote) regelmäßig nicht nur in Markdown, sondern in Standard-Office-Formaten: OOXML (`.docx`, `.xlsx`, `.pptx`), OpenDocument (`.odt`, `.ods`, `.odp`), tabellarischem Austauschtext (`.csv`, `.tsv`), `.rtf` und `.pdf`.

Der bisherige Umweg über vorab erzeugte `.md`-Auszüge (Partnerinstallation `.wikitila-parts/`, Backlog B-043 `wikitila-prep`) hat vier strukturelle Nachteile:

1. **Doppelter Bestand und Synchronisationsfehler:** Änderungen an Originaldateien werden von `wikitila.py check` nicht erkannt, solange kein getrenntes Prep-Skript gelaufen ist; verwaiste Auszüge führten bereits zu stillem Datenverlust (Review 2026-11-30, F11).
2. **Indirekte Zitate und Register-Pfade:** Treffer verweisen auf generierte Auszugsdateien statt auf das kanonische Original (`Vertrag_2026.docx`), und das Authority-Register muss künstliche Pfade pflegen.
3. **Lint- und Scope-Reibung:** Generierte Auszüge erzeugten 185 nicht behebbare Lint-Verstöße (F12) und fielen als versteckter Ordner aus dem Graphen (F13).
4. **Unnötige Abhängigkeiten:** Alle modernen ISO-Standard-Office-Container (OOXML und OpenDocument) sind ZIP-Archive mit XML und lassen sich vollständig mit der Python-Standardbibliothek (`zipfile`, `xml.etree.ElementTree`, `csv`) strukturerhaltend lesen.

## Entscheidung

ADR-001 Punkt 3 wird erweitert; Punkt 7 bleibt unverändert gewahrt.

1. **Eigenes, standardbibliothek-basiertes Extraktionsmodul `wikitila_extract.py`:**
   - **Stufe 1 — Stdlib-nativ (keine externen Abhängigkeiten):**
     - Text/Markdown: `.md`, `.txt`
     - OOXML (Microsoft Office): `.docx`, `.xlsx`, `.pptx`
     - OpenDocument (LibreOffice / ODF): `.odt`, `.ods`, `.odp`
     - Strukturierte Office-Austauschformate: `.csv`, `.tsv`, `.rtf`
   - **Stufe 2 — Optionales Paket hinter Schalter/Erkennung:**
     - `.pdf` über das optionale, rein in Python geschriebene Paket **`pypdf`** (BSD-3-Clause, MIT-kompatibel, ohne C-Compiler; gepinnt in `requirements-optional.txt` und `pyproject.toml [project.optional-dependencies]`).
     - Fehlt `pypdf`, läuft LLM-Wikitila ohne Fehler für alle Stdlib-Formate weiter; `.pdf`-Dateien im Scope werden nicht still ignoriert, sondern deterministisch als `fehlendes_paket` gemeldet (`build`, `status`, `manifest`, `doctor`).
   - **Nicht direkt unterstützt (transparent ausgewiesen):**
     - Legacy-Binärformate (`.doc`, `.xls`, `.ppt` — OLE2 vor 2007) und Scan-PDFs ohne Text-Layer werden nicht still geraten. Legacy-Dateien bleiben in `manifest` unter `excluded_type_by_ext` (mit Hinweis in `doctor`/`manifest`); Scan-PDFs werden als `leer_extrahierbar` gemeldet.

2. **Strukturerhaltende Extraktion für hohe Such- und Zitierqualität:**
   - Extraktoren liefern ein einheitliches `ExtractedDoc(title, description, body)` im Markdown-Überschriftenformat (`#` / `##` / `###`), sodass `chunk_text`, FTS5-Gewichtung (`title` 6 · `head` 3 · `body` 1) und `mask_secrets` unverändert greifen.
   - Präzise Fundstellen-Überschriften (`heading`): Überschrift aus `.docx`/`.odt`, Tabellenblattname aus `.xlsx`/`.ods`, `Folie N: Titel` aus `.pptx`/`.odp`, `Seite N` aus `.pdf`.
   - Tabellenblätter (`.xlsx`/`.ods`/`.csv`/`.tsv`) beginnen mit einer kompakten Spalten-/Zeilen-Übersicht (`Spalten: … | Zeilen: N`) und formatieren jede Zeile selbsttragend mit Spaltenköpfen (`Spalte: Wert`), damit die Bedeutung bei 450-Zeichen-Chunks nicht verloren geht; Kappungen erfolgen an Zeilen-/Wortgrenzen.
   - Deterministische Text-Normalisierung (NFC, Unicode-Bindestriche `–`/`—`/`‑` → `-`, Soft-Hyphens `\u00ad`, PDF-Silbentrennung `-\n`) in Extraktion und `tokens()`.
   - Dokument-Metadaten (`docProps/core.xml`, `meta.xml`, PDF `/Title`/`/Subject`) speisen `title` und `description` im durchsuchbaren Titelfeld.

3. **Standard-Scope und Kompatibilität:**
   - `DEFAULTS["corpus"]["include_ext"]` wird erweitert um `[".md", ".txt", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".csv", ".tsv", ".rtf", ".pdf"]` (Erweiterungsvergleich ab sofort groß-/kleinschreibungsunabhängig, z. B. `.DOCX`, `.PDF`).
   - Bestehende Vaults mit eigener `wikitila.toml` behalten ihr dort gesetztes `include_ext` unverändert, bis der Betreiber die neuen Endungen übernimmt (kein ungewollter Scope-Sprung beim Upgrade).
   - `[corpus] extra_ignore` ergänzt `"~$*"` für temporäre Microsoft-Office-Sperrdateien (LibreOffice-`.~lock.*#` ist bereits durch ADR-011 ausgeschlossen).

4. **Getrennte Größen- und Sicherheitsgrenzen:**
   - Textdateien behalten `[corpus] max_file_bytes = 600_000` (kompatibel zu `MAX_FILE_BYTES`).
   - Binärcontainer (OOXML, ODF, PDF) erhalten `[corpus] max_binary_bytes = 26_214_400` (25 MB), da Office-Dateien mit Bildern/Folien routinemäßig mehrere MB groß sind.
   - `[corpus] max_extracted_chars = 600_000` begrenzt den extrahierten Text pro Dokument (Kappung wird vermerkt).
   - ZIP-Bomben-Schutz (Obergrenze für unkomprimierte XML-Größe je Member und gesamt, begrenztes Stream-Lesen), XML-Schutz (Ablehnung von `<!DOCTYPE`/`<!ENTITY` vor `ET.fromstring`) sowie Wiederholungsgrenzen für leere Tabellen-Spalten/-Zeilen in `.xlsx`/`.ods`.

5. **Rohbyte-Hashing und saubere Trennung `unreadable` vs. `unextractable`:**
   - `files.sha` wird aus den **Rohbytes** der Datei berechnet (streaming). Damit müssen unveränderte Office-/PDF-Dateien weder bei `check` noch beim inkrementellen `build` entpackt oder geparst werden; für den Link-Graph werden unveränderte Texte aus `t`/`chunks` gelesen.
   - **Trennung von I/O-Fehler und Extraktionszustand:**
     - `unreadable` (ADR-012): vorübergehender OS-/I/O-Fehler (Sperre, Offline-Platzhalter, fehlende Rechte) → letzter Indexstand bleibt, zählt als Drift (`check` Exit 1).
     - `unextractable` (neu): deterministischer Inhalts- oder Fähigkeitszustand (`fehlendes_paket`, `verschluesselt`, `beschaedigt`, `leer_extrahierbar`) → wird mit aktuellem Datei-Hash in `meta.unextractable` protokolliert und in `build`, `status`, `manifest` und `doctor` gemeldet, erzeugt aber **keine Endlos-Drift-Schleife** in `check`. Sobald sich der Datei-Hash ändert oder `pypdf` installiert wird, erkennt `check` Drift und `build` indexiert die Datei nach.

6. **Einheitlicher Scope für Graph und Schreibseite:**
   - `wikitila_graph.py` liest Text über `wikitila_extract.py` und folgt demselben Scope wie `wikitila.py` (ADR-011), sodass Office-Dateien sowohl im Index als auch im Wissensgraphen landen und `status`/`doctor` keine falsche Scope-Abweichung melden.
   - `lint` bleibt auf `LINT_EXT = (".md",)` beschränkt: Office-Dateien tragen kein YAML-Frontmatter und gelten bei `lint` als ausgenommen (Exit 0).
   - `INDEX_FORMAT` wird von `"3"` auf `"4"` erhöht (ADR-006), da sich Hash-Berechnung (Rohbytes) und Extraktionspipeline ändern.

## Alternativen

- **Alternative A: Nur externe Vorstufe (`wikitila-prep` / B-043) mit generierten `.md`-Dateien.**
  Verworfen als Hauptweg: doppelte Daten auf Platte, veraltete Auszüge bei vergessenem Vorlauf, falsche Zitatpfade, Orphan-Risiko (F11) und Lint-Konflikte (F12). `wikitila-prep` bleibt als optionale Sonderbrücke für Scan-PDFs (OCR) und Legacy-Binärformate (`.doc`/`.xls`/`.ppt`) weiterhin möglich.
- **Alternative B: Externe Pakete für alle Formate (`python-docx`, `openpyxl`, `python-pptx`, `odfpy`, `pymupdf`).**
  Verworfen: bricht ADR-001 Punkt 7 (großer Abhängigkeitsbaum, Installationsfehler unter Windows/Firmennetzen, AGPL-Lizenzkonflikt bei `pymupdf`/`PyMuPDF` gegenüber der MIT-Lizenz von LLM-Wikitila).
- **Alternative C: Selbstgebauter Stdlib-PDF-Parser.**
  Verworfen: scheitert an modernen PDF-1.5+-Objektstreams, ToUnicode-CMaps und CID-Fonts (besonders deutsche Umlaute) und würde stillen Buchstabensalat statt ehrlicher Fehler erzeugen.

## Folgen

- **Positiv:** Alle gängigen modernen Office-Formate (OOXML, ODF, CSV/TSV, RTF) funktionieren ohne jede Zusatzinstallation; PDFs sofort mit `pip install pypdf`. Direkte Zitate auf Originaldateien inkl. Überschrift, Tabellenblatt, Folie oder Seite. Authority-Register, `mask_secrets`, Link-Graph und Wissensgraph wirken durchgängig auf Office-Dateien.
- **Migration:** `INDEX_FORMAT` `"3"` → `"4"` löst beim ersten `build` nach dem Upgrade einen einmaligen Vollneubau aus (ADR-006). Bestehende `wikitila.toml` behalten ihr bisheriges `include_ext`, bis der Betreiber es erweitert.
- **JSON-Vertrag:** `build --json`, `status --json`, `manifest --json` und `check --json` erhalten klar definierte additive Felder für `unextractable` / `missing_extractor` (verankert in `TestJsonContract`).
- **Pflicht vor Abschluss:** synthetische Office-Fixtures (mit Stdlib erzeugt, keine eingecheckten Binärblöcke aus echten Dokumenten), Kodierungstest unter `LC_ALL=C`, Benchmark auf Mischkorpus, Demo-Katalog unverändert R@10 1,00.

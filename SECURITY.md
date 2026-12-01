# Sicherheit

## Melden

Sicherheitslücken bitte **nicht** als öffentliches Issue melden, sondern über [GitHub Security Advisories](../../security/advisories/new) („Report a vulnerability“) dieses Repositorys. Wir antworten in der Regel innerhalb von 7 Tagen.

## Sicherheitsmodell

- LLM-Wikitila läuft lokal. Netzwerkzugriffe gibt es nur bei eingeschaltetem Embedding oder Decision-Modell (aus in der Vorgabe) und beim optionalen Graph-Build. Der Graph-Build spricht standardmäßig Ollama auf localhost. Ein OpenAI-kompatibles Cloud-Backend (`wikitila_graph.py --backend openai --url …`) verlangt ausdrücklich `--allow-cloud`; ohne diesen Schalter endet der Aufruf mit Exit 2, bevor ein Dokument den Rechner verlässt. Mit Cloud-Backend geht der Kopf jedes Dokuments (bis `WIKITILA_MAX_CHARS`, Vorgabe 7000 Zeichen) an den Anbieter — nur für Ordner freigeben, deren Inhalte das dürfen. Der Schlüssel wird aus einer Umgebungsvariable gelesen (`--api-key-env`), nie von der Kommandozeile.
- **Der Index `.wikitila/index.db` enthält Volltext, unmaskiert.** Er darf nie committet oder weitergegeben werden. `init` (und `install.sh` als Hülle darum) trägt `.wikitila/` in Git-Ziel-Ordnern in die `.gitignore` ein. Auf POSIX-Systemen setzt `build` den Modus der Datei auf 0600 (nur Eigentümer lesbar).
- `mask_secrets` (Vorgabe an) maskiert Schlüssel und Passwörter in allen Textfeldern der Suchausgabe. Das ist eine Heuristik (Muster), keine Garantie, deshalb Secrets nicht in Markdown ablegen. **Nicht** maskiert werden E-Mail-Adressen, Telefonnummern und weitere personenbezogene Daten: Sie stehen als Volltext im Index und erscheinen unverändert in Passagen, Überschriften und Titeln — bei der Weitergabe von Ausgaben (an Agenten, in Chats, an Cloud-Modelle) bedenken.
- Indexiert werden nur Dateien innerhalb von `--root`. Symlinks nach außen werden übersprungen (ADR-004).
- **Office-Dateien werden als unvertrauenswürdige Container behandelt (ADR-013).** `wikitila_extract.py` öffnet nur die relevanten XML-Teile (nie Bilder, Makros oder eingebettete OLE-Objekte), begrenzt unkomprimierte XML-Größen (20 MB je Teil, 50 MB gesamt) per Header-Prüfung und begrenztem Stream-Lesen (ZIP-Bomben-Schutz), lehnt XML mit `<!DOCTYPE`/`<!ENTITY>` ab, deckelt Tabellendimensionen (200 Spalten, 50.000 Zellen) und weist verschlüsselte oder beschädigte Dateien ohne Absturz aus. Bei der Graph-Extraktion (`wikitila_graph.py`) werden Dokumentinhalte mit `<document>`-Fencing (inkl. Escaping innerer schließender Tags) gegen indirekte Prompt-Injection isoliert.
- Versteckte Dateien und Ordner (Name mit führendem Punkt) sind seit 0.5.0 standardmäßig außerhalb des Index (ADR-011); `[corpus] include_hidden` nimmt einzelne Namen zurück. Dateien mit Schlüsseln (`.pem`, `.key`, `id_rsa` …) bleiben vom lokalen Graph-Lauf ausgenommen; beim Cloud-Backend gilt Graphifys strengere Regel.
- Konfiguration (`wikitila.toml`, `authority_register.json`) gilt als vertrauenswürdige Eingabe des Owners. Fehlerhafte Dateien werden gemeldet, aber nicht als Angriffsfläche behandelt.

## Unterstützte Versionen

Sicherheitskorrekturen gibt es für die jeweils neueste Minor-Version.

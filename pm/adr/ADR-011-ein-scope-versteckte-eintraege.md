# ADR-011: Ein Scope für Index und Graph — versteckte Einträge standardmäßig aus

**Status:** angenommen (Entscheid des Owners am 2026-12-01) · **Datum:** 2026-11-30 · **Bezug:** B-042, F13 (Review 2026-11-30), Plan 2026-11-30-partnerreview

## Kontext
Der Index (`walk`) überspringt versteckte Ordner nur für `.git*` und zusätzlich `node_modules`; jeder andere versteckte Ordner wird indexiert. Graphify überspringt alle versteckten Ordner und Dateien. Dadurch entstehen zwei Schäden:

- **Gelöschte Notizen antworten als belegt.** Obsidian verschiebt gelöschte Dateien wahlweise nach `.trash/`. Am 2026-11-30 auf einem Scratch-Korpus belegt: `.trash/geloescht.md` und `.obsidian/plugin.md` werden indexiert; die Frage „Was kostet Marmelade?“ beantwortet die gelöschte Notiz als Top-1 mit `answer_status: belegt`. Dasselbe gilt für `.venv/`, `.github/` (Vorlagendateien), `.cache/` und vergleichbare Werkzeugordner, die Markdown und Text enthalten.
- **Index und Graph meinen unterschiedliche Bestände** (F13): Im Partner-Vault lagen alle 186 Abweichungsdateien im versteckten Ordner `.wikitila-parts/`; deren Entitäten fehlten im Graphen, und `lint --all` meldete dort 185 nicht behebbare Verstöße (F12), weil generierte Teile kein `description` tragen.

ADR-001 Punkt 3 legt den Scope nach Dateitypen fest (`.md`/`.txt`), nicht nach Ordnern. Diese Entscheidung ergänzt ihn um eine Ordnerregel.

## Entscheidung
1. Der Index lässt Einträge, deren Name mit `.` beginnt, standardmäßig aus — Ordner und Dateien. `.git*` und `node_modules` bleiben wie bisher ausgeschlossen.
2. Neu: `[corpus] include_hidden = []` (Liste von Namen). Steht ein versteckter Name darin, wird er wie ein sichtbarer behandelt. Damit lässt sich ein bestehender versteckter Ordner übergangsweise weiter indexieren.
3. `manifest` führt die ausgeschlossenen versteckten Einträge als eigene Kategorie (`excluded_hidden`), damit der Ausschluss sichtbar ist und nicht still bleibt.
4. `lint --all` folgt demselben Scope, da es `walk()` nutzt.
5. Der Setup-Prompt fragt nach versteckten Ordnern mit Inhalt. Erzeugtes Material (Auszüge aus PDFs, Teile langer Dokumente) gehört in einen sichtbaren Ordner, damit Index und Graph es gemeinsam sehen.
6. Die Regel ändert den Dateibestand, nicht das, was `build` aus einer unveränderten Datei erzeugt: `INDEX_FORMAT` bleibt unverändert. Beim nächsten `build` verschwinden die betroffenen Dateien als „entfernt“ aus dem Index.

## Alternativen
- **Nur Doku (`.trash/` in `.graphifyignore` eintragen):** wer es nicht tut, bekommt gelöschte Notizen als belegte Antwort; die Falle bleibt still. Verworfen als alleinige Maßnahme.
- **Standard: versteckte weiterhin indexieren, Ausschluss per Konfiguration:** kehrt die sichere Seite um; jede Installation müsste die Ausschlüsse kennen. Verworfen.
- **Versteckte nur aus dem Graphen nachziehen (Graph anpassen):** Graphifys Verhalten liegt außerhalb des Repos, und die Falle mit gelöschten Notizen bliebe. Verworfen.

## Folgen
- Bestehende Installationen, die absichtlich versteckte Ordner indexieren, verlieren diese beim nächsten Build aus dem Index, solange sie keinen Eintrag in `include_hidden` setzen. Der `build`-Bericht zeigt die Zahl unter „entfernt“; das Manifest zeigt die Kategorie. CHANGELOG unter „Geändert“.
- Die Partnerinstallation kann `.wikitila-parts/` übergangsweise in `include_hidden` aufnehmen oder den Ordner sichtbar anlegen; letzteres ist der saubere Zustand und Voraussetzung dafür, dass der Graph die Auszüge kennt.
- Verbindlich: Index und Graph folgen derselben Scope-Regel. Weicht eine Seite ab (zum Beispiel durch Graphifys `paper`-Heuristik), meldet `status` die Abweichung (ADR-010).

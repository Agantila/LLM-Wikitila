# ADR-007: `check` meldet Drift über Exit-Code und JSON

**Status:** angenommen (Entscheid des Owners am 2026-12-01) · **Datum:** 2026-11-30 · **Bezug:** B-031, F1 (Review 2026-11-30), Plan 2026-11-30-partnerreview

## Kontext
`cmd_check` liefert bei Drift `True` (neue, geänderte oder entfernte Dateien, veraltetes Indexformat), aber `main()` wertet den Rückgabewert nur für `lint` aus: `check` endet immer mit Exit 0 und meldet Drift nur im Text. Das war am 2026-11-27 bewusst so belassen worden (Plan 2026-11-27-lint-schreibvertrag: „`check` bleibt bewusst Exit 0“), dokumentiert ist nur die Absicht, den Exit-Code damals allein für `lint` einzuführen. In der Partnerinstallation musste deshalb das vault-eigene Refresh-Skript den Ausgabetext durchsuchen (`"Drift erkannt" in txt`, Review 2026-11-30 F1). Jeder Aufrufer, der nur den Exit-Code prüft (Cron, systemd, CI, Hooks, Agenten), hält einen driftenden Index für gesund, und die Suche antwortet mit veralteten Fundstellen, ohne dass es jemand merkt. Am 2026-11-30 auf einem Scratch-Korpus verifiziert: Datei geändert, `check` meldet „Drift erkannt“ und endet mit Exit 0.

## Entscheidung
1. `check` endet mit **Exit 1 bei Drift** und mit Exit 0, wenn Index und Quellstand überein stimmen. Bedienfehler bleiben Exit 2. Damit gilt dieselbe Regel wie für `lint` und `validate_catalog.py --gate`: 1 = Prüfkriterium verletzt.
2. Neu: `check --json` liefert `drift`, `format_outdated`, Zähler und die vollständigen Listen `new_changed` und `removed` (der Text zeigt weiterhin die ersten acht Pfade). Aufrufer lesen ein Feld statt einen Satz.
3. `install.sh` bleibt auch dann erfolgreich, wenn der Abgleich direkt nach seinem eigenen Build Exit 1 meldet, und gibt den Hinweis aus: Ein gleichzeitiger Schreiber erzeugt transienten Drift (F4), kein Installationsfehler.
4. Breaking: Der Wechsel steht im CHANGELOG unter „Geändert“; die Exit-Code-Tabelle in `docs/operations.*.md`, Setup- und Upgrade-Prompt und der Skill nennen die neue Bedeutung.

## Alternativen
- **Exit 0 beibehalten, Opt-in über `--strict`:** bricht keine Skripte, lässt die Falle aber für alle bestehen, die den Default nutzen — das sind nach Lage des Reviews die meisten Aufrufer. Verworfen.
- **Nur `--json`, Exit-Code unverändert:** löst es für Aufrufer, die JSON parsen; wer nur den Exit-Code kennt, bekommt weiterhin kein Signal. Verworfen.
- **Drift per Warnung auf stderr:** ist kein Signal für Automaten, die stderr nicht lesen. Verworfen.

## Folgen
- Skripte, die `check` in einer `set -e`-Kette aufrufen, bleiben ab jetzt bei Drift stehen. Das ist gewollt; wer nur berichten will, hängt `|| true` an oder wertet `--json` aus.
- Verbindlich: Jeder neue prüfende Befehl signalisiert sein Ergebnis über den Exit-Code (1 = Kriterium verletzt) und bietet `--json` an. Mit `--json` steht nur das Objekt auf stdout. Ein Befund, der nur im Text steht, gilt als nicht signalisiert (Muster „Erfolg ohne Wirkung“, Plan 2026-11-30-partnerreview).
- Die Regel gilt seit Revision 2 des Plans für jeden Befehl: 0 = ok, 1 = Prüfkriterium verletzt, 2 = Bedien- oder Umgebungsfehler, 130 = Abbruch. Auch `build`, `status`, `manifest` und `validate_catalog.py` liefern JSON.
- Umsetzungsstand 2026-12-01: `build`, `status` und `manifest` liefern `--json`, und `wikitila.py` wie `wikitila_graph.py` folgen der Exit-Code-Regel. `check` selbst bleibt bei Drift bei Exit 0, bis dieses ADR angenommen ist; Unlesbares zählt dort bereits als Drift (ADR-012).

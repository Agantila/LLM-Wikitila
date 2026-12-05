# ADR-004: Symlinks nur innerhalb des Ordners

**Status:** angenommen · **Datum:** 2026-11-15 · **Bezug:** F7, F8, B-105

## Kontext
`os.walk` folgt Verzeichnis-Symlinks nicht, liefert aber Datei-Symlinks, und `read_text` folgt ihnen. Eine Datei `link.md → ../anderswo/x.md` brachte so Inhalte von außerhalb von `--root` in Index und Ausgaben. Defekte Symlinks ließen `manifest` abbrechen.

## Entscheidung
Eine Datei wird nur indexiert, wenn sie kein Symlink ist oder ihr aufgelöstes Ziel existiert und unter `root` liegt (`inside_root()`). Das Manifest zählt die übrigen als `symlink_outside_root` und unlesbare Dateien als `unreadable`. Verzeichnis-Symlinks werden weiterhin nicht verfolgt.

## Alternativen
- Alle Symlinks ignorieren: würde legitime interne Verweise (z. B. Alias-Dateien) ausschließen.
- Symlinks folgen und das Ziel melden: widerspricht dem Scope „dieser Ordner“.

## Folgen
Wer bewusst externe Inhalte durchsuchbar machen will, kopiert sie in den Ordner oder setzt `--root` höher.

## Addendum 2026-12-03: Windows junctions
`os.walk` does not follow directory symlinks, but it does follow Windows junctions (`mklink /J`), because they are not symlinks. Any user can create them without admin rights. All of Wikitila's own walks (`walk`, `manifest`, `doctor`, `inspect`, and the link lookup in `wikitila_verify.py`) now skip junctions via `ist_junction()`, the same as directory symlinks. Only the mount-point reparse tag counts, so OneDrive placeholders stay in scope. Not covered (review 2026-12-05): the graph's `.md`/`.txt` discovery runs through Graphify's own `detect()` walk, which this repo does not control — open as B-113.

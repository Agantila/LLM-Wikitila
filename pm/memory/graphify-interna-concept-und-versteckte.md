---
name: graphify-interna-concept-und-versteckte
description: Graphifyy 0.4.16 kennt kein file_type concept, überspringt alles Versteckte, führt paper-artiges Markdown als paper und hasht den Cache nach Inhalt plus Pfad
type: reference
---
Graphifyy 0.4.16, Quelltext am 2026-11-30 gelesen (`graphify/validate.py`, `detect.py`, `cache.py`):
- `VALID_FILE_TYPES = {code, document, paper, image, rationale}`. `concept` erzeugt bei jedem Build eine „Extraction warning“ (Partner-Vault: 3.508 Zählungen); die Knoten werden trotzdem aufgenommen, es ist nur eine Warnung.
- `detect()` überspringt jeden Ordner und jede Datei, deren Name mit `.` beginnt, und stuft `.md`/`.txt` mit mindestens drei Paper-Signalen (`abstract`, `doi:`, `\d{4}\.\d{4,5}`, nummerierte Verweise …) als `paper` ein. `wikitila_graph.py run` extrahiert nur `document`.
- Cache-Schlüssel = SHA256(Inhalt ohne Frontmatter + relativer Pfad). Inhaltsgleiche Dateien an verschiedenen Pfaden teilen sich **keinen** Eintrag — das widerlegt die Vermutung „740 extrahiert, 655 Dokument-Knoten“ im Review 2026-11-30 (dort N3).
**Warum:** Diese Regeln liegen außerhalb des Repos und erklären drei Befunde (F8, F13, N3), die sonst wie Werkzeugfehler wirken.
**Anwenden:** Bei Abweichungen zwischen Graph und Index zuerst hier nachsehen; nach einem Graphify-Update diese Fakten neu prüfen. Verwandte Einträge: [[graphify-pypi-name]]

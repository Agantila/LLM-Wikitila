---
name: partner-klon-lokale-fixes
description: F5 bis F8 und F16 des Reviews 2026-11-30 waren nur im Partner-Klon behoben — upstream seit 0.4.2/0.5.0 erledigt; offen bleibt das Sichern und der Abgleich vor dem Ersatz des Klons (E11)
type: reference
---
Der Review 2026-11-30 (`review/report-2026-11-30-partnervault.md`) entstand in einer Partnerinstallation auf 0.4.1. F5 (POSIX-Pfade), F6 (Antwort-Tor), F7 (`save_cached`-Import), F8 (`rationale`) und F16 (Windows-Tests) waren dort lokal behoben (Commits `2a29e62`, `599f3eb`, nicht gepusht); die Patches liegen diesem Repo nicht vor. Upstream sind alle fünf seit dem 2026-12-01 eigenständig umgesetzt: B-034 (Erstlauf), B-035 (POSIX-Pfade, `rationale`), B-037 mit ADR-008 (Antwort-Tor als Opt-in), B-028 (Windows) — enthalten in 0.4.2 bzw. 0.5.0.
**Warum:** Ein Upgrade, der den Klon ersetzt, verliert alles Lokale — auch vault-eigene Teile außerhalb der fünf Fixes (Launcher, Refresh-Skript, PDF-Auszüge). Und die Vorgaben dort können abweichen: ihr „ADR-007“ ist das Antwort-Tor (hier ADR-008).
**Anwenden:** Vor dem Wechsel die lokalen Commits sichern (`git format-patch origin/main..HEAD`), gegen die Upstream-Umsetzung vergleichen und den Partner über Abweichungen informieren (E11; Plan 2026-12-01-offene-punkte-0.7.0, Abschnitt 8.3). Nichts blind übernehmen. Verwandte Einträge: [[windows-python3-ist-store-stub]]

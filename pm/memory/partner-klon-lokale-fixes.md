---
name: partner-klon-lokale-fixes
description: F5 bis F8 und F16 des Reviews 2026-11-30 sind nur im Klon der Partnerinstallation behoben (Commits 2a29e62, 599f3eb, nicht gepusht) — vor der Neuimplementierung anfordern
type: reference
---
Der Review 2026-11-30 (`review/report-2026-11-30-partnervault.md`) entstand in einer Partnerinstallation auf 0.4.1. F5 (POSIX-Pfade), F6 (Antwort-Tor), F7 (`save_cached`-Import), F8 (`rationale`) und F16 (Windows-Tests) sind dort lokal behoben: Commits `2a29e62` und `599f3eb` im Klon der Partnerinstallation, Stand 2026-11-30 nicht gepusht. Die Patches liegen diesem Repo nicht vor.
**Warum:** Ein Upgrade, der den Klon ersetzt, verliert die Fixes. Und die dortigen Vorgaben können von diesem Repo abweichen: ihr „ADR-007“ ist das Antwort-Tor (hier ADR-008), und ob ihr `check` bereits Exit 1 liefert, ist unbekannt.
**Anwenden:** Vor B-034, B-035, B-037 und B-028 die Patches beim Owner anfordern, vergleichen, nicht blind übernehmen (E11 im Plan 2026-11-30-partnerreview). Verwandte Einträge: [[windows-python3-ist-store-stub]]

---
name: os-walk-folgt-windows-junctions
description: os.walk folgt Windows-Verbindungspunkten (mklink /J) trotz followlinks=False; jeder Walk muss ist_junction() prüfen
type: pitfall
---
`os.walk(followlinks=False)` folgt nur Symlinks nicht. Windows-Verbindungspunkte (`mklink /J`) sind keine Symlinks (`is_symlink()` ist False) und werden betreten. Jeder Nutzer darf sie ohne Admin-Recht anlegen, anders als Verzeichnis-Symlinks. Folge ohne Prüfung: Inhalte von außerhalb von `--root` im Index (verletzt ADR-004), eine Junction auf einen Elternordner lässt den Walk kreisen.
**Warum:** Gefunden beim Windows-Audit 2026-12-03; `inside_root()` prüft nur Datei-Symlinks und hilft hier nicht.
**Anwenden:** Jeder neue `os.walk` filtert `dirs` zusätzlich mit `W.ist_junction(os.path.join(r, d))`. Nur das Mount-Point-Tag zählt; OneDrive-Platzhalter haben andere Reparse-Tags und bleiben im Scope. Echt getestet nur unter Windows (CI windows-latest, `TestWindowsJunction`). Verwandte Einträge: [[read-text-normalisiert-crlf]]

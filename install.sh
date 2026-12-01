#!/usr/bin/env bash
# LLM-Wikitila — Installer für einen Ziel-Ordner (idempotent, sicher mehrfach ausführbar)
#
#   ./install.sh [ziel-ordner]     ziel-ordner ist der Projekt-/Second-Brain-Ordner, Vorgabe: aktuelles Verzeichnis
#   PYTHON=/usr/bin/python3 ./install.sh …    anderer Interpreter (Python >= 3.11 mit sqlite3/FTS5); genügt er nicht, bricht der Installer ab
#   PYTHON="py -3" ./install.sh …             Interpreter mit Argument (Windows-Python-Launcher)
#
# Was er tut: einen geeigneten Python-Interpreter wählen, wikitila.toml und authority_register.json
# anlegen (falls nicht vorhanden), Suchindex bauen und den Index-/Quellstand-Abgleich ausführen.
set -euo pipefail

TARGET="${1:-.}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ---------- Interpreter-Auswahl ----------
# Reihenfolge: PYTHON (Override) → python3 → python → "py -3". Jeder Kandidat wird durch einen echten
# Aufruf geprüft, nicht per `command -v`: Unter Windows 11 ist `python3` oft nur der Alias des
# Microsoft Store — er wird gefunden, startet aber kein Python (Meldung "Python was not found", Exit 9009).
# Geeignet ist, wer Python >= 3.11 (tomllib) und sqlite3 mit FTS5 mitbringt.
PY=()            # gewählter Interpreter als Array, damit "py -3" mit Leerzeichen sauber bleibt
PY_LABEL=""      # derselbe Kandidat als Text für die Ausgabe
PY_WO=""         # Fundort des ersten Worts

py_problem() {
    # Gibt den Grund zurück, warum "$@" ungeeignet ist. Rückgabe 0 = Problem, 1 = geeignet.
    if ! command -v "$1" >/dev/null 2>&1; then
        echo "nicht gefunden"
        return 0
    fi
    if ! "$@" -c 'import sys; assert sys.version_info >= (3, 11)' >/dev/null 2>&1; then
        echo "kein Python >= 3.11 (zu alt oder nur ein Alias ohne Python, z. B. Microsoft Store)"
        return 0
    fi
    if ! "$@" -c 'import sqlite3; c = sqlite3.connect(":memory:"); c.execute("create virtual table t using fts5(x)")' >/dev/null 2>&1; then
        echo "kein sqlite3 mit FTS5"
        return 0
    fi
    return 1
}

finde_interpreter() {
    local c grund
    local -a cand berichte
    berichte=()
    for c in "${PYTHON:+$PYTHON}" python3 python "py -3"; do
        [ -n "$c" ] || continue
        # Override: heißt der ganze Text eine ausführbare Datei (Pfad mit Leerzeichen), bleibt er ein Wort;
        # sonst wird an Leerzeichen getrennt (z. B. "py -3").
        if [ -x "$c" ]; then cand=("$c"); else read -r -a cand <<<"$c"; fi
        if grund="$(py_problem "${cand[@]}")"; then
            if [ -n "${PYTHON:-}" ] && [ "$c" = "$PYTHON" ]; then
                # Ein ausdrücklich vorgegebener Interpreter muss genügen. Ein stiller Ersatz wäre ein anderer
                # Interpreter als der gemeinte (z. B. ein venv oder das System-Python ohne die gewünschten Pakete).
                echo "FEHLER: PYTHON=$PYTHON genügt nicht ($grund). Anderen Interpreter setzen oder PYTHON nicht vorgeben — dann werden python3, python und \"py -3\" geprüft." >&2
                return 1
            fi
            berichte+=("$c: $grund")
            continue
        fi
        PY=("${cand[@]}")
        PY_LABEL="$c"
        PY_WO="$(command -v "${cand[0]}" || true)"
        return 0
    done
    {
        echo "FEHLER: kein geeigneter Python-Interpreter gefunden (Python >= 3.11 mit sqlite3/FTS5)."
        echo "Geprüft wurden:"
        for b in ${berichte[@]+"${berichte[@]}"}; do echo "  - $b"; done
        echo "Abhilfe:"
        echo "  - Windows: 'python3' ist dort oft nur der Alias des Microsoft Store und startet kein Python."
        echo "    Python von python.org installieren und 'python' oder 'py -3' verwenden,"
        echo "    oder Python über uv bereitstellen (uv python install)."
        echo "  - Interpreter direkt vorgeben: PYTHON=/pfad/zu/python3.11+ ./install.sh …  (auch PYTHON=\"py -3\")"
    } >&2
    return 1
}

finde_interpreter

mkdir -p "$TARGET"
cd "$TARGET"

if [ ! -f wikitila.toml ]; then
    cp "$SCRIPT_DIR/config.example.toml" wikitila.toml
    echo "wikitila.toml angelegt (aus config.example.toml)"
fi
if [ ! -f authority_register.json ]; then
    # Leeres Register statt der Beispiel-Einträge: die zeigen auf Demo-Pfade, die es hier nicht gibt.
    cat > authority_register.json <<'JSON'
{
  "version": "1.0",
  "convention": "authority_confirmed=false heißt Vorschlag; nur der menschliche Owner setzt true und ändert authority/canonical/supersedes. Aufbau der Einträge: authority_register.example.json im LLM-Wikitila-Repo.",
  "entries": []
}
JSON
    echo "authority_register.json angelegt (leer — Aufbau siehe authority_register.example.json, docs/authority-register.de.md)"
fi

# Der Index enthält Volltext: in Git-Repos .wikitila/ in die .gitignore des Ziel-Ordners aufnehmen (ADR-003)
if [ -d .git ] && ! grep -qxF '.wikitila/' .gitignore 2>/dev/null; then
    printf '\n# LLM-Wikitila-Index (Volltext, nie committen)\n.wikitila/\n' >> .gitignore
    echo ".wikitila/ in .gitignore eingetragen"
fi

echo "== Index bauen =="
"${PY[@]}" "$SCRIPT_DIR/wikitila.py" --root . build
echo "== Index-/Quellstand-Abgleich =="
"${PY[@]}" "$SCRIPT_DIR/wikitila.py" --root . check
echo "== Status =="
"${PY[@]}" "$SCRIPT_DIR/wikitila.py" --root . status

cat <<EOF

LLM-Wikitila ist installiert. Nächste Schritte:
  1. authority_register.json befüllen (kanonische Quellen je Thema, siehe docs/authority-register.de.md)
  2. Suche testen:
       $PY_LABEL <pfad-zu-wikitila.py> --root . search "Ihre Frage" -k 5
  3. Schreibseite prüfen (Frontmatter-Konvention, siehe [lint] in wikitila.toml):
       $PY_LABEL <pfad-zu-wikitila.py> --root . lint --all
  4. Optional den Wissensgraphen bauen (benötigt Ollama + Graphify, siehe docs/installation.de.md)
  5. Validierung mit einem Fragenkatalog: docs/validation.de.md

Interpreter: $PY_LABEL ($PY_WO)
Der Wrapper ./wikitila wählt auf dieselbe Weise (PYTHON, dann python3, python, "py -3"); bei Bedarf: PYTHON="py -3" ./wikitila --root . status
EOF

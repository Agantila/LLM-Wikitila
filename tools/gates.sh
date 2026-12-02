#!/usr/bin/env bash
# LLM-Wikitila — alle sechs Gates aus AGENTS.md §4 in einem Aufruf (vor jedem Commit, wie die CI)
#
#   tools/gates.sh                       alle Gates
#   tools/gates.sh --ohne-ruff           statische Prüfung ausdrücklich überspringen (meldet ⚠️, kein ❌)
#   tools/gates.sh --nur-interpreter     nur den gewählten Interpreter nennen (kein Gate), Exit 0 oder 2
#   PYTHON=/pfad/python3 tools/gates.sh  Interpreter vorgeben; sonst python3 → python → py -3
#                                        (wie install.sh: jeder Kandidat wird aufgerufen und auf
#                                        Python >= 3.11 und sqlite3/FTS5 geprüft, nicht per `command -v`)
#
# Eine Zeile je Gate mit ✅/❌ und der `Ran N tests … OK`-Zeile der Testläufe. Exit 0 nur, wenn alle Gates
# grün sind, sonst 1 (Bedienfehler: 2). Die statische Prüfung nimmt `ruff` aus dem PATH, sonst
# `uvx ruff@0.17.6`; fehlt beides, ist das ein ❌ mit Hinweis.
#
# Die Testläufe laufen wie in der CI mit -W error::ResourceWarning: eine nicht geschlossene Datei oder
# Verbindung ist ein Fehler, kein Hinweis.
set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2
MODUS=""
for arg in "$@"; do
    case "$arg" in
        --ohne-ruff) OHNE_RUFF=1 ;;
        --nur-interpreter) MODUS="interpreter" ;;
        *) echo "FEHLER: unbekannte Option $arg (erlaubt: --ohne-ruff, --nur-interpreter)" >&2; exit 2 ;;
    esac
done
OHNE_RUFF="${OHNE_RUFF:-0}"

# ---------- Interpreter-Auswahl (dieselbe Bash-Logik wie install.sh; dort bewusst nicht geteilt: die Hülle
# des Installers bleibt unverändert und ist in der CI über den Rauchtest auf beiden Plattformen gedeckt) ----------
PY=()            # gewählter Interpreter als Array, damit "py -3" mit Leerzeichen sauber bleibt
PY_LABEL=""
PY_WO=""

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
        if [ -x "$c" ]; then cand=("$c"); else read -r -a cand <<<"$c"; fi
        if grund="$(py_problem "${cand[@]}")"; then
            if [ -n "${PYTHON:-}" ] && [ "$c" = "$PYTHON" ]; then
                # Ein ausdrücklich vorgegebener Interpreter muss genügen: ein stiller Ersatz wäre ein anderer
                # Interpreter als der gemeinte (z. B. ein venv oder das System-Python ohne die gewünschten Pakete).
                echo "FEHLER: PYTHON=$PYTHON genügt nicht ($grund). Anderen Interpreter setzen oder PYTHON nicht vorgeben." >&2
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
        echo "Abhilfe: PYTHON=/pfad/zu/python3.11+ tools/gates.sh … (auch PYTHON=\"py -3\")"
    } >&2
    return 1
}

if ! finde_interpreter; then
    exit 2
fi
if [ "$MODUS" = "interpreter" ]; then
    echo "Interpreter: $PY_LABEL${PY_WO:+ ($PY_WO)}"
    exit 0
fi

# ---------- Gates ----------
LOG="$(mktemp 2>/dev/null || echo "/tmp/wikitila-gates.$$")"
trap 'rm -f "$LOG"' EXIT
fails=0

ergebnis() {   # ergebnis EXITCODE NAME DETAIL — eine Zeile, ❌ zählt
    local rc="$1" name="$2" detail="${3:-}"
    if [ "$rc" -eq 0 ]; then
        printf '✅ %s%s\n' "$name" "${detail:+ — $detail}"
    else
        printf '❌ %s%s\n' "$name" "${detail:+ — $detail}"
        fails=$((fails + 1))
    fi
}

testzeile() {   # die `Ran N tests`- und die Ergebnis-Zeile eines unittest-Protokolls
    echo "$(grep -E '^Ran [0-9]+ tests' "$LOG" | tail -1) $(grep -E '^(OK|FAILED)' "$LOG" | tail -1)"
}

echo "Interpreter: $PY_LABEL${PY_WO:+ ($PY_WO)}"

# 1 Unit-Tests: eine Gate-Datei, inklusive Graph-Tests mit Stubs
"${PY[@]}" -W error::ResourceWarning -m unittest test_wikitila >"$LOG" 2>&1
ergebnis $? "1 Unit-Tests (eine Gate-Datei)" "$(testzeile)"
grep -E '^(FAIL|ERROR):' "$LOG" | head -20

# 2 Statische Prüfung ohne Befund (ruff, Regelset F, gepinnt wie in der CI)
if [ "$OHNE_RUFF" -eq 1 ]; then
    printf '⚠️ 2 Statische Prüfung — übersprungen (--ohne-ruff)\n'
elif command -v ruff >/dev/null 2>&1; then
    ruff check --isolated --select F . >"$LOG" 2>&1
    ergebnis $? "2 Statische Prüfung (ruff aus dem PATH, Regelset F)" "$(tail -1 "$LOG")"
elif command -v uvx >/dev/null 2>&1; then
    uvx ruff@0.17.6 check --isolated --select F . >"$LOG" 2>&1
    ergebnis $? "2 Statische Prüfung (uvx ruff@0.17.6, Regelset F)" "$(tail -1 "$LOG")"
else
    printf '❌ 2 Statische Prüfung — weder `ruff` noch `uvx` gefunden (pip install ruff==0.17.6 oder uv; --ohne-ruff überspringt ausdrücklich)\n'
    fails=$((fails + 1))
fi

# 3 Demo-Korpus bauen
"${PY[@]}" wikitila.py --root examples/demo-corpus build >"$LOG" 2>&1
ergebnis $? "3 Demo-Korpus bauen" "$(grep -E '^Index:' "$LOG" | tail -1)"

# 4 Demo-Katalog: R@10 1.00, Exit 0
"${PY[@]}" validate_catalog.py --root examples/demo-corpus --catalog golden_catalog.example.jsonl --gate >"$LOG" 2>&1
rc=$?
ergebnis $rc "4 Demo-Katalog (Gate)" "$(grep -E '^R@1 ' "$LOG" | tail -1)"
if [ $rc -ne 0 ]; then tail -n 25 "$LOG"; fi

# 5 Schreibseite des Demo-Korpus ohne Verstoß
"${PY[@]}" wikitila.py --root examples/demo-corpus lint --all >"$LOG" 2>&1
ergebnis $? "5 Demo-Korpus lint --all" "$(grep -E '^Lint:' "$LOG" | tail -1)"

# 6 Kodierung ohne UTF-8-Vorgabe (Windows-Codepage)
env -u PYTHONIOENCODING PYTHONUTF8=0 PYTHONCOERCECLOCALE=0 LC_ALL=C "${PY[@]}" -W error::ResourceWarning -m unittest test_wikitila >"$LOG" 2>&1
rc=$?
ergebnis $rc "6 Kodierung ohne UTF-8-Vorgabe" "$(testzeile)"
grep -E '^(FAIL|ERROR):' "$LOG" | head -20

if [ "$fails" -eq 0 ]; then
    echo "Alle Gates grün."
    exit 0
fi
echo "$fails Gate(s) nicht bestanden."
exit 1

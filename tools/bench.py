#!/usr/bin/env python3
"""Perf-Messung auf synthetischen Korpora — zur Release-Checkliste, nicht Teil der CI.

Misst je Korpusgröße (Wanduhr über den CLI-Aufruf): Erstbuild, inkrementeller Build ohne Änderung,
`check` und Suche p50/p95 (20 Fragen aus je drei Wörtern des Wortschatzes, `ms` aus `search --json`).

Korpus wie im Memory `synthetische-lastkorpora`: N Dateien in 50 Ordnern, je 5 Abschnitte mit 60
Zufallswörtern aus 4.000 Wörtern plus ein Wikilink. Deterministisch per Seed. Die Werte zeigen
Größenordnungen für Vorher-nachher-Vergleiche, keine Vault-Latenz.

Aufruf:
  python3 tools/bench.py [--n 100,1000,10000] [--out DIR] [--keep]
"""
from __future__ import annotations

import argparse, json, platform, random, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import wikitila as W   # pct() und __version__: dieselbe Perzentil-Definition wie bei den Messwerkzeugen

ORDNER, WOERTER, FRAGEN = 50, 4000, 20


def wortschatz(rng: random.Random) -> list[str]:
    """WOERTER dreisilbige Kunstwörter, alle verschieden."""
    seen, out = set(), []
    while len(out) < WOERTER:
        w = "".join(rng.choice("bcdfghjklmnpqrstvz") + rng.choice("aeiou") for _ in range(3))
        if w not in seen:
            seen.add(w); out.append(w)
    return out


def korpus(root: Path, n: int) -> None:
    """n Dateien in ORDNER Ordnern, je 5 Abschnitte mit 60 Wörtern und ein Wikilink auf eine andere Datei."""
    rng = random.Random(20261115)   # fester Seed: bei jedem Lauf derselbe Korpus
    ws = wortschatz(rng)
    for i in range(n):
        ordner = root / f"ordner_{i % ORDNER:02d}"
        ordner.mkdir(exist_ok=True)
        texte = "\n\n".join(f"## Teil {j}\n\n" + " ".join(rng.choice(ws) for _ in range(60)) for j in range(5))
        (ordner / f"datei_{i:06d}.md").write_text(f"# Datei {i}\n\n{texte}\n\nSiehe [[datei_{(i * 7 + 13) % n:06d}]].\n",
                                                 encoding="utf-8")


def cli(root: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(HERE.parent / "wikitila.py"), "--root", str(root), *args],
                          capture_output=True, encoding="utf-8", timeout=600)


def sekunden(root: Path, *args) -> float:
    """Wanduhr eines CLI-Aufrufs in Sekunden; ein scheiternder Aufruf beendet die Messung."""
    t0 = time.perf_counter()
    r = cli(root, *args)
    if r.returncode != 0:
        print(f"FEHLER: `{' '.join(args)}` endete mit Exit {r.returncode}: {r.stderr[:200]}", file=sys.stderr)
        sys.exit(2)
    return time.perf_counter() - t0


def messung(out: Path | None, n: int, keep: bool) -> dict:
    basis = Path(tempfile.mkdtemp(dir=out, prefix=f"wikitila-bench-{n}-"))
    try:
        root = basis / "korpus"
        root.mkdir()
        korpus(root, n)
        erg = {"n": n, "erst": sekunden(root, "build"), "inkr": sekunden(root, "build"),
               "check": sekunden(root, "check")}
        rng = random.Random(1)
        ws = wortschatz(random.Random(20261115))
        lat = []
        for _ in range(FRAGEN):
            r = cli(root, "search", " ".join(rng.choice(ws) for _ in range(3)), "--json")
            if r.returncode != 0:
                print(f"FEHLER: `search` endete mit Exit {r.returncode}: {r.stderr[:200]}", file=sys.stderr)
                sys.exit(2)
            lat.append(json.loads(r.stdout)["ms"])
        erg["p50"], erg["p95"] = W.pct(lat, 0.5), W.pct(lat, 0.95)
        return erg
    finally:
        if keep:
            print(f"Korpus bleibt unter {basis}", file=sys.stderr)
        else:
            shutil.rmtree(basis, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", default="100,1000,10000", help="Korpusgrößen, Komma-getrennt (Vorgabe 100,1000,10000)")
    ap.add_argument("--out", default=None, help="Vorhandener Ordner für die Korpora (Vorgabe: Temp-Ordner des Systems)")
    ap.add_argument("--keep", action="store_true", help="Korpora am Ende nicht löschen")
    a = ap.parse_args()
    try:
        groessen = [int(x) for x in a.n.split(",") if x.strip()]
    except ValueError:
        groessen = []
    if not groessen or any(n < 2 for n in groessen):   # ein Wikilink braucht eine zweite Datei
        ap.error("--n erwartet ganze Zahlen ab 2, Komma-getrennt (z. B. 100,1000,10000)")
    if a.out and not Path(a.out).is_dir():
        ap.error(f"--out ist kein vorhandener Ordner: {a.out}")
    print(f"Python {platform.python_version()} · {platform.system()} {platform.release()} · LLM-Wikitila {W.__version__}\n")
    print("| Dateien | Erstbuild | inkrementell | check | Suche p50 | Suche p95 |")
    print("|---:|---:|---:|---:|---:|---:|")
    for n in groessen:
        e = messung(Path(a.out) if a.out else None, n, a.keep)
        print(f"| {n} | {e['erst']:.1f} s | {e['inkr']:.1f} s | {e['check']:.1f} s | {e['p50']:.0f} ms | {e['p95']:.0f} ms |",
              flush=True)


if __name__ == "__main__":
    main()

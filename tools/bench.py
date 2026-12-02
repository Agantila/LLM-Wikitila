#!/usr/bin/env python3
"""Perf-Messung auf synthetischen Korpora — zur Release-Checkliste, nicht Teil der CI.

Misst je Korpusgröße (Wanduhr über den CLI-Aufruf): Erstbuild, inkrementeller Build ohne Änderung,
`check` und Suche p50/p95 (20 Fragen aus je drei Wörtern des Wortschatzes, `ms` aus `search --json`),
dazu dieselbe Latenz für den häufigsten Begriff des Korpus („Teil“, in jedem Abschnitt jeder
Markdown-Datei): der Worst Case für die BM25-Suche (B-012), reproduzierbar statt einmal gemessen.

Korpus wie im Memory `synthetische-lastkorpora`: N Dateien in 50 Ordnern, je 5 Abschnitte mit 60
Zufallswörtern aus 4.000 Wörtern plus ein Wikilink. Deterministisch per Seed. Die Werte zeigen
Größenordnungen für Vorher-nachher-Vergleiche, keine Vault-Latenz.

Aufruf:
  python3 tools/bench.py [--n 100,1000,10000] [--out DIR] [--keep]
"""
from __future__ import annotations

import argparse, json, platform, random, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import wikitila as W   # pct() und __version__: dieselbe Perzentil-Definition wie bei den Messwerkzeugen

ORDNER, WOERTER, FRAGEN = 50, 4000, 20
HAEUFIG = "Teil"   # Überschrift jedes Abschnitts jeder Markdown-Datei: trifft 100 % (Mischkorpus: alle .md)


def wortschatz(rng: random.Random) -> list[str]:
    """WOERTER dreisilbige Kunstwörter, alle verschieden."""
    seen, out = set(), []
    while len(out) < WOERTER:
        w = "".join(rng.choice("bcdfghjklmnpqrstvz") + rng.choice("aeiou") for _ in range(3))
        if w not in seen:
            seen.add(w); out.append(w)
    return out


def _mini_docx(path: Path, titel: str, text: str) -> None:
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{w}"><w:body>'
           f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{titel}</w:t></w:r></w:p>'
           f'<w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>')
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", xml.encode("utf-8"))


def _mini_xlsx(path: Path, rows: list[list[str]]) -> None:
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    row_xml = []
    for ri, row in enumerate(rows, 1):
        cells = "".join(
            f'<c r="{chr(ord("A") + ci)}{ri}" t="inlineStr"><is><t>{v}</t></is></c>'
            for ci, v in enumerate(row)
        )
        row_xml.append(f'<row r="{ri}">{cells}</row>')
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/workbook.xml", f'<workbook xmlns="{ns}" xmlns:r="{r_ns}"><sheets><sheet name="Daten" sheetId="1" r:id="rId1"/></sheets></workbook>')
        zf.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{rel_ns}"><Relationship Id="rId1" Type="sheet" Target="worksheets/sheet1.xml"/></Relationships>')
        zf.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}"><sheetData>{"".join(row_xml)}</sheetData></worksheet>')


def _mini_pptx(path: Path, titel: str, text: str) -> None:
    p_ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
    a_ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
    r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("ppt/presentation.xml", f'<p:presentation xmlns:p="{p_ns}" xmlns:r="{r_ns}"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>')
        zf.writestr("ppt/_rels/presentation.xml.rels", f'<Relationships xmlns="{rel_ns}"><Relationship Id="rId1" Type="slide" Target="slides/slide1.xml"/></Relationships>')
        zf.writestr("ppt/slides/slide1.xml",
                    f'<p:sld xmlns:p="{p_ns}" xmlns:a="{a_ns}"><p:cSld><p:spTree>'
                    f'<p:sp><p:nvSpPr><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>{titel}</a:t></a:r></a:p></p:txBody></p:sp>'
                    f'<p:sp><p:nvSpPr><p:nvPr/></p:nvSpPr><p:txBody><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>'
                    f'</p:spTree></p:cSld></p:sld>')


def korpus(root: Path, n: int, mixed: bool = False) -> None:
    """n Dateien in ORDNER Ordnern. Ohne mixed: nur .md; mit mixed: 60 % .md, 15 % .docx, 10 % .xlsx,
    10 % .pptx, 5 % .csv (ADR-013 Mischkorpus-Messung)."""
    rng = random.Random(20261115)   # fester Seed: bei jedem Lauf derselbe Korpus
    ws = wortschatz(rng)
    for i in range(n):
        ordner = root / f"ordner_{i % ORDNER:02d}"
        ordner.mkdir(exist_ok=True)
        mod = i % 20
        if mixed and mod >= 12:
            worte = " ".join(rng.choice(ws) for _ in range(80))
            if mod < 15:
                _mini_docx(ordner / f"datei_{i:06d}.docx", f"Dokument {i}", worte)
            elif mod < 17:
                _mini_xlsx(ordner / f"datei_{i:06d}.xlsx",
                           [["Begriff", "Beschreibung"], [rng.choice(ws), worte[:120]], [rng.choice(ws), worte[120:240]]])
            elif mod < 19:
                _mini_pptx(ordner / f"datei_{i:06d}.pptx", f"Folie {i}", worte)
            else:
                (ordner / f"datei_{i:06d}.csv").write_text(f"Schluessel;Text\n{rng.choice(ws)};{worte}\n", encoding="utf-8")
        else:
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


def messung(out: Path | None, n: int, keep: bool, mixed: bool = False) -> dict:
    basis = Path(tempfile.mkdtemp(dir=out, prefix=f"wikitila-bench-{n}-"))
    try:
        root = basis / "korpus"
        root.mkdir()
        korpus(root, n, mixed=mixed)
        erg = {"n": n, "erst": sekunden(root, "build"), "inkr": sekunden(root, "build"),
               "check": sekunden(root, "check")}
        rng = random.Random(1)
        ws = wortschatz(random.Random(20261115))
        lat = [suche(root, " ".join(rng.choice(ws) for _ in range(3))) for _ in range(FRAGEN)]
        erg["p50"], erg["p95"] = W.pct(lat, 0.5), W.pct(lat, 0.95)
        lat = [suche(root, HAEUFIG) for _ in range(FRAGEN)]
        erg["p50_haeufig"], erg["p95_haeufig"] = W.pct(lat, 0.5), W.pct(lat, 0.95)
        return erg
    finally:
        if keep:
            print(f"Korpus bleibt unter {basis}", file=sys.stderr)
        else:
            shutil.rmtree(basis, ignore_errors=True)


def suche(root: Path, frage: str) -> float:
    """`ms` aus `search --json`; ein scheiternder Aufruf beendet die Messung."""
    r = cli(root, "search", frage, "--json")
    if r.returncode != 0:
        print(f"FEHLER: `search {frage}` endete mit Exit {r.returncode}: {r.stderr[:200]}", file=sys.stderr)
        sys.exit(2)
    return json.loads(r.stdout)["ms"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", default="100,1000,10000", help="Korpusgrößen, Komma-getrennt (Vorgabe 100,1000,10000)")
    ap.add_argument("--out", default=None, help="Vorhandener Ordner für die Korpora (Vorgabe: Temp-Ordner des Systems)")
    ap.add_argument("--keep", action="store_true", help="Korpora am Ende nicht löschen")
    ap.add_argument("--mixed", action="store_true", help="Mischkorpus mit 40 %% Office-Dateien (.docx/.xlsx/.pptx/.csv)")
    a = ap.parse_args()
    try:
        groessen = [int(x) for x in a.n.split(",") if x.strip()]
    except ValueError:
        groessen = []
    if not groessen or any(n < 2 for n in groessen):   # ein Wikilink braucht eine zweite Datei
        ap.error("--n erwartet ganze Zahlen ab 2, Komma-getrennt (z. B. 100,1000,10000)")
    if a.out and not Path(a.out).is_dir():
        ap.error(f"--out ist kein vorhandener Ordner: {a.out}")
    art = "Mischkorpus (Markdown + Office)" if a.mixed else "Markdown"
    print(f"Python {platform.python_version()} · {platform.system()} {platform.release()} · LLM-Wikitila {W.__version__} · {art}\n")
    print("| Dateien | Erstbuild | inkrementell | check | Suche p50 | Suche p95 | häufigster Begriff p50 | häufigster Begriff p95 |")
    print("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for n in groessen:
        e = messung(Path(a.out) if a.out else None, n, a.keep, mixed=a.mixed)
        print(f"| {n} | {e['erst']:.1f} s | {e['inkr']:.1f} s | {e['check']:.1f} s | {e['p50']:.0f} ms | {e['p95']:.0f} ms | "
              f"{e['p50_haeufig']:.0f} ms | {e['p95_haeufig']:.0f} ms |", flush=True)


if __name__ == "__main__":
    main()

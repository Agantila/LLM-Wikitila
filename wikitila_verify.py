#!/usr/bin/env python3
"""Deterministische Beleg-, Zitat-, Zahlen- und Link-Prüfung, Menschen-Triage und Aufnahme-Vorprüfung (ADR-019).

Reine Python-Standardbibliothek — kein Modell, kein Netz.
Wird von `wikitila.py` über die Unterbefehle `verify`, `triage` und `preflight` aufgerufen.
"""
from __future__ import annotations

import contextlib
import json
import os
import posixpath
import re
import time
import urllib.parse
from pathlib import Path

import wikitila_extract as EX

_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "ftp://", "data:", "javascript:")
_WIKILINK_RE = re.compile(r"\[\[([^\]\n]+)\]\]")
_MDLINK_RE = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\n]+)\)")
_QUELLE_RE = re.compile(r"(?i)(?:^|\s)(?:quelle|source)\s*:\s*([^\s,;)]+)")
_ELLIPSIS_SPLIT_RE = re.compile(r"\s*(?:\[\.\.\.\]|\(…\)|\[\u2026\]|\.\.\.|\u2026)\s*")
_FACT_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b"
    r"|\b\d{1,2}\.\d{1,2}\.\d{2,4}\b"
    r"|\bv?\d+\.\d+(?:\.\d+)+\b"
    r"|\b\d+(?:[.,]\d+)*%?"
)
_NUM_WORDS = frozenset({
    "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn",
    "elf", "zwölf", "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn",
    "neunzehn", "zwanzig", "hundert", "tausend",
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
    "eighteen", "nineteen", "twenty", "hundred", "thousand",
})
_NUM_WORD_RE = re.compile(r"\b(" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")\b", re.I)
_CALLOUT_RE = re.compile(r"^\[![A-Za-z0-9_-]+\]")
_ATTR_PREFIX_RE = re.compile(r"^(?:[—–\-]+|quelle\s*:|source\s*:)", re.I)
_LEAD_LIST_NUM_RE = re.compile(r"^\s*\d+[.)]\s+")


def _strip_frontmatter_and_code(raw: str) -> list[str]:
    """Entfernt YAML-Frontmatter, Codeblöcke und Inline-Code, erhält aber exakte 1-basierte Zeilennummern."""
    text = raw.removeprefix("\ufeff")
    lines = text.splitlines()
    out = list(lines)
    idx = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                for k in range(0, j + 1):
                    out[k] = ""
                idx = j + 1
                break
    fence: str | None = None
    for i in range(idx, len(out)):
        s = out[i].lstrip()
        if fence is None:
            if s.startswith("```") or s.startswith("~~~"):
                fence = s[:3]
                out[i] = ""
            else:
                out[i] = re.sub(r"`[^`\n]+`", lambda m: " " * len(m.group(0)), out[i])
        else:
            out[i] = ""
            if s.startswith(fence):
                fence = None
    return out


def _build_file_lookup(W, root: Path, cfg: dict) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Alle nicht ignorierten, innerhalb von root liegenden Dateien für die Link-Auflösung."""
    pats = W.load_ignore(root, cfg)
    by_rel: dict[str, str] = {}
    by_base: dict[str, list[str]] = {}
    for r, dirs, files in os.walk(root):
        rr = os.path.relpath(r, root).replace(os.sep, "/")
        rr = "" if rr == "." else rr
        dirs[:] = [d for d in dirs if not d.startswith(".git") and d != "node_modules"
                   and W.versteckt_ok(d, cfg) and not W.ignored((rr + "/" + d).lstrip("/"), pats)
                   and not W.ist_junction(os.path.join(r, d))]
        for n in files:
            rel = (rr + "/" + n).lstrip("/")
            if W.versteckt_ok(n, cfg) and not W.ignored(rel, pats) and W.inside_root(root, rel):
                by_rel[rel.lower()] = rel
                by_base.setdefault(n.lower(), []).append(rel)
    return by_rel, by_base


def _clean_md_target(raw_target: str) -> str:
    t = raw_target.strip()
    if t.startswith("<") and ">" in t:
        t = t[1:t.index(">")].strip()
    else:
        # Optionaler Linktitel nach Leerzeichen: (pfad.md "Titel")
        m = re.match(r'^([^\s]+)\s+["\']', t)
        if m:
            t = m.group(1)
    t = t.split("#", 1)[0].split("?", 1)[0].strip()
    return urllib.parse.unquote(t)


def _resolve_target(W, root: Path, cur_rel: str, raw_target: str, *, is_wiki: bool,
                    by_rel: dict[str, str], by_base: dict[str, list[str]]) -> tuple[str | None, bool]:
    """Löst ein Linkziel auf. Rückgabe: (rel_posix | None, ignoriert).
    ignoriert=True für externe URLs und reine Seitenanker (#abschnitt)."""
    if is_wiki:
        t = raw_target.split("|", 1)[0].split("#", 1)[0].strip()
        if not t:
            return None, True
        low = t.lower().replace("\\", "/").lstrip("/")
        cands = [low] if "." in posixpath.basename(low) else [low, low + ".md"]
        cur_dir = posixpath.dirname(cur_rel)
        if cur_dir:
            cands = [posixpath.normpath(posixpath.join(cur_dir, c)) for c in cands] + cands
        for c in cands:
            if c in by_rel:
                return by_rel[c], False
            if not c.startswith("..") and (root / c).is_file() and W.inside_root(root, c):
                return c, False
        bn = posixpath.basename(low)
        for name in ([bn] if "." in bn else [bn, bn + ".md"]):
            hits = by_base.get(name, [])
            if hits:
                return sorted(hits)[0], False
        return None, False

    raw = raw_target.strip()
    if not raw or raw.startswith("#") or raw.lower().startswith(_EXTERNAL_PREFIXES):
        return None, True
    t = _clean_md_target(raw)
    if not t:
        return None, True
    t = t.replace("\\", "/")
    if t.startswith("/"):
        cand = posixpath.normpath(t.lstrip("/"))
    else:
        cur_dir = posixpath.dirname(cur_rel)
        cand = posixpath.normpath(posixpath.join(cur_dir, t)) if cur_dir else posixpath.normpath(t)
    if cand.startswith(".."):
        return None, False
    if cand.lower() in by_rel:
        return by_rel[cand.lower()], False
    p = root / cand
    if p.exists() and W.inside_root(root, cand):
        return cand, False
    return None, False


def _looks_like_path(raw: str, cfg: dict) -> bool:
    """Pfadförmiger Verweis (ADR-021): enthält einen Pfadtrenner oder endet mit einer
    Endung aus [corpus] include_ext — dann ist lokale Absicht anzunehmen."""
    if "/" in raw or "\\" in raw:
        return True
    if "." not in raw:
        return False
    suffix = raw.rsplit(".", 1)[-1].lower()
    exts = {str(e).lower().lstrip(".") for e in (cfg["corpus"]["include_ext"] or [])}
    return bool(suffix) and suffix in exts


def _extract_source_ref(W, root: Path, cur_rel: str, text: str,
                        by_rel: dict[str, str], by_base: dict[str, list[str]],
                        cfg: dict | None = None) -> tuple[str | None, str | None]:
    """Sucht einen lokalen Quellenverweis in text. Rückgabe: (aufgelöster_pfad | None, roher_verweis | None).
    ADR-021: Ein unauflösbarer, nicht pfadförmiger `Quelle:`-Verweis (Datenbank, Hersteller,
    Fließtext) ist eine externe Referenz und wird wie ein fehlender Verweis behandelt (Hinweis)."""
    for m in _MDLINK_RE.finditer(text):
        res, ign = _resolve_target(W, root, cur_rel, m.group(1), is_wiki=False, by_rel=by_rel, by_base=by_base)
        if not ign:
            return res, _clean_md_target(m.group(1))
    for m in _WIKILINK_RE.finditer(text):
        res, ign = _resolve_target(W, root, cur_rel, m.group(1), is_wiki=True, by_rel=by_rel, by_base=by_base)
        if not ign:
            return res, m.group(1).split("|", 1)[0].split("#", 1)[0].strip()
    qm = _QUELLE_RE.search(text)
    if qm:
        # Satzschluss-Zeichen am Tokenende abtrennen („Quelle: pfad/datei.md.“ mitten im Satz)
        raw = qm.group(1).strip("`'\"()[]").rstrip(".:")
        if raw and not raw.lower().startswith(_EXTERNAL_PREFIXES):
            res, ign = _resolve_target(W, root, cur_rel, raw, is_wiki=False, by_rel=by_rel, by_base=by_base)
            if not ign and (res is not None or (cfg is not None and _looks_like_path(raw, cfg))):
                return res, raw
    return None, None


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", EX.normalize_text(s)).strip()


_QUOTE_OPEN = "„\"»‚'“"
_QUOTE_CLOSE = "“\"«‘'”"


def _strip_outer_quotes(s: str) -> str:
    """Streift umschließende Anführungszeichen — auch gemischte Formen (ADR-021):
    aus PDF-/Web-Kopien kommen oft „...\" oder \"...“, die gepaarte Listen nicht erfassen."""
    s = s.strip()
    changed = True
    while changed and len(s) >= 2:
        changed = False
        if s[0] in _QUOTE_OPEN and s[-1] in _QUOTE_CLOSE:
            s = s[1:-1].strip()
            changed = True
    return s


def _extract_facts(text: str, *, strict_numbers: bool) -> list[str]:
    facts = [m.group(0) for m in _FACT_RE.finditer(text)]
    if strict_numbers:
        facts.extend(m.group(1).lower() for m in _NUM_WORD_RE.finditer(text))
    return list(dict.fromkeys(facts))


def _match_segments(quote: str, source_norm: str) -> tuple[bool, int, int]:
    """Prüft Zitat (inkl. optionaler Auslassungszeichen ... / [...] / …) zeichenweise in source_norm."""
    segs = [s.strip() for s in _ELLIPSIS_SPLIT_RE.split(quote) if s.strip()]
    if not segs:
        return True, 0, 0
    pos = source_norm.find(segs[0])
    if pos < 0:
        return False, -1, -1
    first_start = pos
    cur_end = pos + len(segs[0])
    for seg in segs[1:]:
        nxt = source_norm.find(seg, cur_end, cur_end + 500)
        if nxt < 0:
            return False, -1, -1
        cur_end = nxt + len(seg)
    return True, first_start, cur_end


def _number_skeleton_matches(quote: str, source_norm: str, *, strict_numbers: bool) -> bool:
    """True, wenn das Zitat exakt zur Quelle passt, sobald Zahlen/Daten/Versionen (oder Zahlwörter)
    durch Platzhalter ersetzt werden — dann liegt gezielt ein Zahlenfehler statt eines falschen Zitats vor."""
    tok_re = _FACT_RE if not strict_numbers else re.compile(f"(?:{_FACT_RE.pattern})|(?:{_NUM_WORD_RE.pattern})", re.I)
    if not tok_re.search(quote):
        return False
    parts = [re.escape(p) for p in tok_re.split(quote) if p is not None]
    # Nur sinnvoll, wenn neben den Zahlen noch aussagekräftiger Ankertext bleibt
    anchor_chars = sum(len(p) for p in tok_re.split(quote) if p and not p.isspace())
    if anchor_chars < 10:
        return False
    pat = r"\S+".join(parts)
    return re.search(pat, source_norm) is not None


def _collect_blockquotes(lines: list[str]) -> list[tuple[int, int, list[str]]]:
    """Sammelt zusammenhängende Markdown-Blockquotes als (start_line_1based, end_line_1based, inhalt_zeilen)."""
    out: list[tuple[int, int, list[str]]] = []
    i, n = 0, len(lines)
    while i < n:
        if lines[i].lstrip().startswith(">"):
            start = i
            q_lines = []
            while i < n and lines[i].lstrip().startswith(">"):
                s = lines[i].lstrip()[1:]
                if s.startswith(" "):
                    s = s[1:]
                q_lines.append(s)
                i += 1
            out.append((start + 1, i, q_lines))
        else:
            i += 1
    return out


def verify_file(W, root: Path, cfg: dict, rel: str, raw: str, *,
                strict_numbers: bool | None = None,
                by_rel: dict[str, str] | None = None,
                by_base: dict[str, list[str]] | None = None,
                src_cache: dict[str, str | None] | None = None) -> dict:
    """Prüft eine Markdown-Datei auf tote Links, wörtliche Zitate und Zahlen-/Datums-/Versions-Treue."""
    vcfg = cfg.get("verify") or W.DEFAULTS["verify"]
    check_links = bool(vcfg.get("check_links", True))
    check_quotes = bool(vcfg.get("check_quotes", True))
    check_numbers = bool(vcfg.get("check_numbers", True))
    strict = bool(vcfg.get("strict_numbers", False)) if strict_numbers is None else bool(strict_numbers)
    min_q = int(vcfg.get("min_quote_chars", 20))
    mk = W.ausgabe_maskierung(cfg)

    if by_rel is None or by_base is None:
        by_rel, by_base = _build_file_lookup(W, root, cfg)
    if src_cache is None:
        src_cache = {}

    lines = _strip_frontmatter_and_code(raw)
    violations: list[dict] = []
    notes: list[dict] = []
    counts = {"broken_link": 0, "quote_not_found": 0, "number_mismatch": 0}

    def add_v(code: str, line: int, source: str, detail: str) -> None:
        counts[code] = counts.get(code, 0) + 1
        violations.append({"code": code, "line": line, "source": source, "detail": mk(detail)})

    def add_n(code: str, line: int, detail: str) -> None:
        notes.append({"code": code, "line": line, "detail": mk(detail)})

    # 1. Interne Links prüfen
    if check_links:
        for lno, line in enumerate(lines, 1):
            for m in _WIKILINK_RE.finditer(line):
                res, ign = _resolve_target(W, root, rel, m.group(1), is_wiki=True, by_rel=by_rel, by_base=by_base)
                if not ign and res is None:
                    raw_t = m.group(1).split("|", 1)[0].strip()
                    add_v("broken_link", lno, raw_t, f"Wikilink-Ziel nicht gefunden: [[{raw_t}]]")
            for m in _MDLINK_RE.finditer(line):
                res, ign = _resolve_target(W, root, rel, m.group(1), is_wiki=False, by_rel=by_rel, by_base=by_base)
                if not ign and res is None:
                    raw_t = _clean_md_target(m.group(1))
                    add_v("broken_link", lno, raw_t, f"Lokales Linkziel nicht gefunden: {raw_t}")

    # 2. Zitate und Zahlen-/Datums-/Versions-Treue prüfen
    if check_quotes:
        def load_norm_source(srel: str) -> str | None:
            if srel not in src_cache:
                doc, _ = W.extract_source(root, srel, cfg)
                if doc is None:
                    src_cache[srel] = None
                else:
                    src_cache[srel] = _norm_ws((doc.get("title") or "") + "\n" + (doc.get("body") or ""))
            return src_cache[srel]

        for start_lno, end_lno, q_lines in _collect_blockquotes(lines):
            non_empty = [ln.strip() for ln in q_lines if ln.strip()]
            if not non_empty or _CALLOUT_RE.match(non_empty[0]):
                continue
            # Quellenverweis suchen: zuerst innerhalb (letzte Zeile), dann unmittelbar davor, dann danach
            src_rel: str | None = None
            src_raw: str | None = None
            quote_body_lines = list(non_empty)
            if _ATTR_PREFIX_RE.match(non_empty[-1]):
                sr, sw = _extract_source_ref(W, root, rel, non_empty[-1], by_rel, by_base, cfg)
                if sw is not None:
                    src_rel, src_raw = sr, sw
                    quote_body_lines = non_empty[:-1]
            prev_claim_line = ""
            # Zeile davor (max. 1 Leerzeile Abstand)
            for back in range(start_lno - 2, max(-1, start_lno - 4), -1):
                if 0 <= back < len(lines) and lines[back].strip():
                    cand = lines[back].strip()
                    if not cand.startswith(">") and not cand.startswith("#"):
                        prev_claim_line = cand
                    if src_raw is None:
                        sr, sw = _extract_source_ref(W, root, rel, cand, by_rel, by_base, cfg)
                        if sw is not None:
                            src_rel, src_raw = sr, sw
                    break
            # Zeile danach (max. 1 Leerzeile Abstand)
            if src_raw is None:
                for fwd in range(end_lno, min(len(lines), end_lno + 2)):
                    if lines[fwd].strip():
                        sr, sw = _extract_source_ref(W, root, rel, lines[fwd].strip(), by_rel, by_base, cfg)
                        if sw is not None:
                            src_rel, src_raw = sr, sw
                        break

            q_text = _strip_outer_quotes(_norm_ws(" ".join(quote_body_lines)))
            if len(q_text) < min_q:
                continue
            if src_raw is None:
                add_n("unattributed_quote", start_lno, "Blockzitat ohne lokalen Quellenverweis")
                continue
            if src_rel is None:
                add_v("quote_not_found", start_lno, src_raw, f"Zitat-Quelle nicht gefunden: {src_raw}")
                continue
            src_norm = load_norm_source(src_rel)
            if src_norm is None:
                add_v("quote_not_found", start_lno, src_rel, f"Zitat-Quelle nicht lesbar/extrahierbar: {src_rel}")
                continue

            matched, m_start, m_end = _match_segments(q_text, src_norm)
            if not matched:
                if check_numbers and _number_skeleton_matches(q_text, src_norm, strict_numbers=strict):
                    add_v("number_mismatch", start_lno, src_rel,
                          f"Zahl/Datum/Version im Zitat weicht von {src_rel} ab: {q_text[:100]}")
                else:
                    add_v("quote_not_found", start_lno, src_rel,
                          f"Zitat steht nicht wörtlich in {src_rel}: {q_text[:100]}")
            elif check_numbers and prev_claim_line:
                # Prüfe numerische Fakten in der unmittelbar einleitenden Behauptungszeile gegen die Fundstelle
                claim = _LEAD_LIST_NUM_RE.sub("", prev_claim_line)
                # Entferne Link-Pfade (enthalten oft Daten/Versionsnummern wie 2026_v1.md), prüfe nur Text
                claim_txt = _MDLINK_RE.sub(lambda m: m.group(0).split("](", 1)[0][1:], claim)
                claim_txt = _WIKILINK_RE.sub("", claim_txt)
                claim_facts = _extract_facts(claim_txt, strict_numbers=strict)
                if claim_facts:
                    window = src_norm[max(0, m_start - 120):min(len(src_norm), m_end + 120)]
                    win_low = window.lower()
                    missing_facts = []
                    for fact in claim_facts:
                        if fact in _NUM_WORDS:
                            if not re.search(rf"\b{re.escape(fact)}\b", win_low):
                                missing_facts.append(fact)
                        elif fact not in window:
                            missing_facts.append(fact)
                    if missing_facts:
                        add_v("number_mismatch", start_lno, src_rel,
                              f"Zahlen/Daten/Versionen im Begleitsatz fehlen in {src_rel}: {', '.join(missing_facts)}")

    return {"path": rel, "violations": violations, "notes": notes, "counts": counts}


def cmd_verify(W, root: Path, cfg: dict, a) -> bool:
    """Schreibseitige Beleg-, Zitat-, Zahlen- und Link-Prüfung (`verify <datei>` oder `verify --all`).
    Rückgabe: True bei mindestens einem Verstoß (Exit 1, ADR-007)."""
    vcfg = cfg.get("verify") or W.DEFAULTS["verify"]
    pats = [str(p) for p in (vcfg.get("exclude") or [])]
    strict = True if getattr(a, "strict_numbers", False) else None
    by_rel, by_base = _build_file_lookup(W, root, cfg)
    src_cache: dict[str, str | None] = {}

    if getattr(a, "all", False):
        files_out, ok, excluded = [], 0, 0
        unreadable: list[str] = []
        tot_counts = {"broken_link": 0, "quote_not_found": 0, "number_mismatch": 0}
        for rel in W.walk(root, cfg, unreadable):
            if not rel.lower().endswith(W.LINT_EXT):
                continue
            if W.lint_excluded(rel, pats):
                excluded += 1
                continue
            raw, why = W.read_source(root, rel)
            if raw is None:
                if why == "unlesbar":
                    unreadable.append(rel)
                continue
            e = verify_file(W, root, cfg, rel, raw, strict_numbers=strict,
                            by_rel=by_rel, by_base=by_base, src_cache=src_cache)
            for k, v in e["counts"].items():
                tot_counts[k] = tot_counts.get(k, 0) + v
            if e["violations"] or e["notes"]:
                files_out.append({"path": e["path"], "violations": e["violations"], "notes": e["notes"]})
            else:
                ok += 1
        n_viol = sum(1 for f in files_out if f["violations"])
        n_notes = sum(1 for f in files_out if not f["violations"] and f["notes"])
        n_unr = len(set(unreadable))
        if getattr(a, "json", False):
            print(json.dumps({
                "checked": ok + len(files_out), "ok": ok, "violations": n_viol, "notes": n_notes,
                "excluded": excluded, "unreadable": n_unr, "counts": tot_counts, "files": files_out,
            }, ensure_ascii=False, indent=1))
        else:
            print(f"Verify: {ok + len(files_out)} geprüft, {ok} ok, {n_notes} mit Hinweisen, "
                  f"{n_viol} mit Verstößen, {excluded} ausgenommen"
                  + (f", {n_unr} nicht lesbar" if n_unr else ""))
            for f in files_out:
                for v in f["violations"]:
                    print(f"  VERSTOSS {f['path']}:{v['line']} [{v['code']}]: {v['detail']}")
                if not f["violations"]:
                    for n in f["notes"][:2]:
                        print(f"  HINWEIS {f['path']}:{n['line']} [{n['code']}]: {n['detail']}")
        return n_viol > 0

    arg = getattr(a, "path", None)
    if not arg:
        raise W.WikitilaError("verify braucht eine Datei (`verify <datei>`) oder --all.")
    p = Path(arg) if Path(arg).is_absolute() else root / arg
    try:
        rel = p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise W.WikitilaError(f"Datei liegt außerhalb des Ordners ({root}): {arg}")
    if not (root / rel).is_file():
        raise W.WikitilaError(f"Datei nicht gefunden: {arg}")
    if not rel.lower().endswith(W.LINT_EXT) or W.lint_excluded(rel, pats):
        if getattr(a, "json", False):
            print(json.dumps({"path": rel, "excluded": True, "violations": [], "notes": [],
                              "counts": {"broken_link": 0, "quote_not_found": 0, "number_mismatch": 0}},
                             ensure_ascii=False, indent=1))
        else:
            print(f"AUSGENOMMEN — {rel} fällt nicht unter die Belegprüfung ([verify] exclude bzw. kein .md)")
        return False
    raw, why = W.read_source(root, rel)
    if raw is None:
        if why == "unlesbar":
            raise W.WikitilaError(f"Datei nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?): {rel}")
        raise W.WikitilaError(f"Datei unlesbar oder zu gross: {rel}")
    e = verify_file(W, root, cfg, rel, raw, strict_numbers=strict,
                    by_rel=by_rel, by_base=by_base, src_cache=src_cache)
    if getattr(a, "json", False):
        print(json.dumps(e, ensure_ascii=False, indent=1))
        return bool(e["violations"])
    for n in e["notes"]:
        print(f"  HINWEIS (Zeile {n['line']}, {n['code']}): {n['detail']}")
    if e["violations"]:
        for v in e["violations"]:
            print(f"  VERSTOSS (Zeile {v['line']}, {v['code']}): {v['detail']}")
        n = len(e["violations"])
        print(f"{rel}: {n} Verstoß" + ("" if n == 1 else "e"))
    else:
        print(f"OK — {rel} besteht die Belegprüfung" + (f" ({len(e['notes'])} Hinweis(e))" if e["notes"] else ""))
    return bool(e["violations"])


def cmd_triage(W, root: Path, cfg: dict, a) -> bool:
    """Gebündelte Menschen-Triage-Queue (ADR-019): sammelt ausschließlich echte offene Entscheidungen
    (abgelaufene stale_after, unbestätigte Register-Vorschläge, Authority-Konflikte, unlesbare/nicht-extrahierbare
    Quellen, optional verify-Verstöße). Rückgabe: True bei offenen Fällen (Exit 1)."""
    mk = W.ausgabe_maskierung(cfg)
    today = time.strftime("%Y-%m-%d")
    items: list[dict] = []

    def add(category: str, severity: str, path: str, item_id: str, detail: str, action: str) -> None:
        items.append({
            "category": category, "severity": severity, "path": path,
            "id": item_id, "detail": mk(detail), "action": mk(action),
        })

    with contextlib.closing(W.require_index(root, cfg)) as c:
        file_meta = {p: (st or "", sb or "") for p, st, sb in c.execute("select path, status, superseded_by from files")}
        unr = W.unreadable_entries(c)
        unex = W.unextractable_entries(c)

    reg = cfg.get("_authority") or {}
    entries = reg.get("entries") or []
    paths_set = set(file_meta)
    basenames = {os.path.basename(p) for p in paths_set}

    for e in entries:
        canon = e["canonical"]
        eid = e["id"]
        stale = e.get("stale_after")
        if isinstance(stale, str) and stale < today:
            add("stale_authority", "hoch", canon, eid,
                f"Register-Eintrag '{eid}' ist seit {stale} veraltet (verified_at: {e.get('verified_at') or '-'})",
                "Fakt am Original prüfen und verified_at / stale_after im authority_register.json aktualisieren")
        if not e.get("confirmed"):
            add("unconfirmed_authority", "mittel", canon, eid,
                f"Register-Eintrag '{eid}' ist unbestätigt (authority_confirmed != true)",
                "Kanonische Quelle prüfen und bei Gültigkeit authority_confirmed: true setzen")
        if canon not in paths_set:
            add("authority_conflict", "hoch", canon, eid,
                f"Kanonischer Pfad '{canon}' des Register-Eintrags '{eid}' fehlt im Index",
                "Pfad im authority_register.json korrigieren oder fehlende Datei wiederherstellen")
        else:
            fm_st, fm_sb = file_meta[canon]
            if (fm_st.lower() == "superseded" or fm_sb) and (e.get("status") or "").lower() not in ("superseded", "deprecated"):
                add("authority_conflict", "hoch", canon, eid,
                    f"Widerspruch Frontmatter vs. Register für '{eid}': Datei trägt status={fm_st!r}/superseded_by={fm_sb!r}, Register führt sie als kanonisch",
                    "Entweder Register auf neue kanonische Datei umstellen oder Frontmatter bereinigen")
        for old in e.get("supersedes") or []:
            if old not in paths_set:
                add("authority_conflict", "mittel", old, eid,
                    f"Abgelöste Datei '{old}' aus supersedes von '{eid}' fehlt im Index",
                    "Eintrag in supersedes bereinigen, falls die alte Datei bewusst gelöscht wurde")

    for p, (fm_st, fm_sb) in sorted(file_meta.items()):
        if fm_sb:
            norm_sb = W.src_norm(fm_sb)
            exists = (norm_sb in paths_set) if "/" in norm_sb else (norm_sb in basenames)
            if not exists:
                add("authority_conflict", "hoch", p, "",
                    f"Frontmatter superseded_by='{fm_sb}' zeigt auf keine indexierte Nachfolgerin",
                    "Nachfolger-Pfad korrigieren oder Ziel-Datei in den Scope aufnehmen")

    for p in unr:
        add("source_health", "mittel", p, "",
            f"Beim letzten Build nicht lesbar (letzter Indexstand): {p}",
            "Sperre/Rechte/Cloud-Platzhalter beheben und `wikitila.py build` ausführen")
    for p, info in sorted(unex.items()):
        reason = info.get("reason") or ""
        if reason == "fehlendes_paket":
            continue
        add("source_health", "mittel", p, "",
            f"Nicht extrahierbar ({reason}): {p}",
            "Passwortschutz entfernen, Datei reparieren oder Scan-PDF per OCR aufbereiten")

    if getattr(a, "with_verify", False):
        vcfg = cfg.get("verify") or W.DEFAULTS["verify"]
        pats = [str(p) for p in (vcfg.get("exclude") or [])]
        by_rel, by_base = _build_file_lookup(W, root, cfg)
        src_cache: dict[str, str | None] = {}
        for rel in W.walk(root, cfg):
            if not rel.lower().endswith(W.LINT_EXT) or W.lint_excluded(rel, pats):
                continue
            raw, _ = W.read_source(root, rel)
            if raw is None:
                continue
            res = verify_file(W, root, cfg, rel, raw, by_rel=by_rel, by_base=by_base, src_cache=src_cache)
            for v in res["violations"]:
                add("evidence_violations", "hoch", rel, v["code"],
                    f"Zeile {v['line']}: {v['detail']}",
                    f"Zitat/Link in {rel} am Original ({v['source']}) korrigieren")

    by_cat: dict[str, int] = {}
    for it in items:
        by_cat[it["category"]] = by_cat.get(it["category"], 0) + 1
    out = {"total": len(items), "by_category": dict(sorted(by_cat.items())), "items": items}
    if getattr(a, "json", False):
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return len(items) > 0
    if not items:
        print("Triage: 0 offene Fälle — keine menschliche Entscheidung nötig.")
        return False
    print(f"Triage: {len(items)} offene(r) Fall/Fälle (" + ", ".join(f"{k}: {v}" for k, v in sorted(by_cat.items())) + ")")
    for it in items:
        print(f"  [{it['severity'].upper()} | {it['category']}] {it['path']}: {it['detail']}")
        print(f"    → {it['action']}")
    return True


def cmd_preflight(W, root: Path, cfg: dict, a) -> bool:
    """Einheitliches Aufnahme-Gate vor Übernahme einer Datei (ADR-019): bündelt lint, verify sowie
    deterministische FTS5- und Authority-Konflikt-Vorprüfung. Exit 1 bei status='reject', sonst 0."""
    arg = getattr(a, "path", None)
    if not arg:
        raise W.WikitilaError("preflight braucht eine Datei (`preflight <datei>`).")
    p = Path(arg) if Path(arg).is_absolute() else root / arg
    try:
        rel = p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise W.WikitilaError(f"Datei liegt außerhalb des Ordners ({root}): {arg}")
    if not (root / rel).is_file():
        raise W.WikitilaError(f"Datei nicht gefunden: {arg}")
    raw, why = W.read_source(root, rel)
    if raw is None:
        if why == "unlesbar":
            raise W.WikitilaError(f"Datei nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?): {rel}")
        raise W.WikitilaError(f"Datei unlesbar oder zu gross: {rel}")

    mk = W.ausgabe_maskierung(cfg)
    l_errors, l_notes = W.lint_text(raw, cfg) if rel.lower().endswith(W.LINT_EXT) else ([], [])
    lint_res = {"errors": [mk(e) for e in l_errors], "notes": [mk(n) for n in l_notes]}

    strict = True if getattr(a, "strict_numbers", False) else None
    if rel.lower().endswith(W.LINT_EXT):
        v_full = verify_file(W, root, cfg, rel, raw, strict_numbers=strict)
        verify_res = {"violations": v_full["violations"], "notes": v_full["notes"], "counts": v_full["counts"]}
    else:
        verify_res = {"violations": [], "notes": [], "counts": {"broken_link": 0, "quote_not_found": 0, "number_mismatch": 0}}

    fm, body = W.parse_doc(raw)
    mt = re.search(r"^#\s+(.+)$", body, re.M)
    title = fm.get("title") or (mt.group(1).strip() if mt else Path(rel).stem)
    heads = re.findall(r"(?m)^#{1,3}\s+(.+)$", body)[:6]
    probe_text = " ".join([title, fm.get("description", ""), *heads, body[:400]])
    probe_tokens = list(dict.fromkeys(W.tokens(probe_text)))[:12]

    similar_docs: list[dict] = []
    db = root / cfg["index"]["db"]
    if probe_tokens and db.exists():
        try:
            with contextlib.closing(W.connect(root, cfg, create=False)) as c:
                if c.execute("select count(*) from files").fetchone()[0] > 0:
                    q_probe = " ".join(probe_tokens)
                    sr = W.search(c, cfg, q_probe, k=6)
                    for h in sr["results"]:
                        if h["path"] == rel:
                            continue
                        similar_docs.append({
                            "path": h["path"], "title": h["title"], "heading": h["heading"], "score": h["score"],
                        })
                        if len(similar_docs) >= 5:
                            break
        except W.WikitilaError:
            pass

    # Authority-Vorprüfung: berührt die Datei ein im Register geregeltes Thema?
    reg = cfg.get("_authority") or {}
    cand_toks = set(W.tokens(" ".join([title, fm.get("description", ""), *heads])))
    cand_nums = set(_FACT_RE.findall(body))
    authority_hits: list[dict] = []
    potential_conflicts: list[str] = []
    for canon, m in (reg.get("meta") or {}).items():
        if canon == rel:
            continue
        treffer = [t for t in cand_toks if t in (m.get("alias_woerter") or frozenset())]
        treffer += [" ".join(g) for g in (m.get("alias_gruppen") or []) if all(w in cand_toks for w in g)]
        if not treffer:
            continue
        vals = m.get("value") or []
        val_atoms = {a for v in vals for a in re.split(r"[\s/,;·|]+", v) if a}
        val_nums = {a for a in val_atoms if _FACT_RE.fullmatch(a)}
        val_conflict = bool(val_nums and cand_nums and not (val_nums & cand_nums))
        hit = {
            "id": m.get("id") or canon, "canonical": canon,
            "confirmed": bool(m.get("confirmed")), "values": [mk(v) for v in vals],
            "matched_aliases": sorted(dict.fromkeys(treffer)),
            "potential_value_conflict": val_conflict,
        }
        authority_hits.append(hit)
        if val_conflict:
            potential_conflicts.append(
                mk(f"Mögliche Wert-Abweichung zu kanonischer Quelle {canon} (Register-Werte: {', '.join(vals)})")
            )

    if lint_res["errors"] or verify_res["violations"]:
        status = "reject"
    elif potential_conflicts or authority_hits:
        status = "review"
    else:
        status = "ok"

    out = {
        "path": rel, "status": status, "lint": lint_res, "verify": verify_res,
        "similar_docs": similar_docs, "authority_hits": authority_hits,
        "potential_conflicts": potential_conflicts,
    }
    if getattr(a, "json", False):
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return status == "reject"
    print(f"Preflight: {rel} → {status.upper()}")
    if lint_res["errors"]:
        for e in lint_res["errors"]:
            print(f"  LINT VERSTOSS: {e}")
    if verify_res["violations"]:
        for v in verify_res["violations"]:
            print(f"  VERIFY VERSTOSS (Zeile {v['line']}, {v['code']}): {v['detail']}")
    for c_msg in potential_conflicts:
        print(f"  KONFLIKT-HINWEIS: {c_msg}")
    if authority_hits:
        print("  Berührte Register-Themen:", ", ".join(f"{h['id']} ({h['canonical']})" for h in authority_hits[:5]))
    if similar_docs:
        print("  Ähnliche Bestandsdateien:", ", ".join(d["path"] for d in similar_docs[:5]))
    return status == "reject"

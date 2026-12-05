#!/usr/bin/env python3
"""LLM-Wikitila: schlanke Suche über einen Markdown-Ordner.

Nur Standardbibliothek (numpy nur, wenn das optionale Embedding an ist).
Eine SQLite-Datei: FTS5 (BM25), Link-Graph, Entitäten aus Graphify, optionale Vektoren.

  wikitila.py build   [--root DIR] [--json]  Index aufbauen oder aktualisieren (inkrementell)
  wikitila.py search  "Frage" [-k 5] [--refresh] [--json]
  wikitila.py coverage "Frage" [--json]      Coverage-Note (Antwortabdeckung, ohne Ranking)
  wikitila.py eval    golden.jsonl [--variants]   Messung gegen ein Golden Set
  wikitila.py lint    [datei | --all] [--json]   Schreibseite prüfen (Frontmatter-Konvention)
  wikitila.py verify  [datei | --all] [--strict-numbers] [--json]  Links, Zitate und Zahlen gegen Originale prüfen
  wikitila.py triage  [--with-verify] [--json]   Offene menschliche Entscheidungen bündeln
  wikitila.py preflight <datei> [--strict-numbers] [--json]  Aufnahme-Gate (lint + verify + Konflikt-Vorprüfung)
  wikitila.py embed   [--allow-cloud]        optional: Vektoren mit einem Ollama-Modell
  wikitila.py status | manifest [--json] | check  Indexzustand, Source-Manifest, Index-/Quellstand-Abgleich
                                                (--json: auf stdout nur das JSON-Objekt, Warnungen auf stderr;
                                                check endet bei Drift mit Exit 1)
  wikitila.py init    [--root DIR] [--json]  Ziel-Ordner einrichten (idempotent): Config, Register, Index
  wikitila.py inspect [--root DIR] [--sample-limit 500] [--json]  Nur-lesende Bestandsaufnahme (greenfield/second_brain_migration/wikitila_upgrade)
  wikitila.py doctor  [--deep] [--fix] [--lint] [--json]  Gesundheitsprüfung (Exit 1 bei Befund)

Konfiguration: <root>/wikitila.toml (siehe config.example.toml).
"""
from __future__ import annotations

import argparse, contextlib, fnmatch, hashlib, io, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import wikitila_extract as EX

try:
    import sqlite3
except ImportError:  # Python ohne _sqlite3 (z. B. selbst gebautes pyenv) — main meldet das verständlich
    sqlite3 = None

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    tomllib = None

__version__ = "0.7.2"
MAX_FILE_BYTES = 600_000   # Vorgabe für Textdateien (Bytes); Binärcontainer über [corpus] max_binary_bytes
# Indexformat (ADR-006): erhöhen, sobald sich ändert, was build aus einer unveränderten Datei
# erzeugt (Parsing, Chunking, Felder, Hash). Ein abweichender Wert erzwingt beim nächsten build einen Vollneubau.
INDEX_FORMAT = "5"
# Optionen, die bestimmen, was build aus einer UNVERÄNDERTEN Datei erzeugt (ADR-015). Weicht ein Wert vom im Index
# gespeicherten Stand ab, baut build vollständig neu. Scope-Optionen gehören nicht dazu: Eine Datei, die neu in den
# Scope rückt, hat keinen Hash-Eintrag; eine, die herausfällt, wird entfernt.
VERARBEITUNGSOPTIONEN = (("index", "max_chunk_chars"), ("index", "min_chunk_chars"),
                         ("corpus", "max_extracted_chars"), ("index", "frontmatter_fields"))
FM_RE = re.compile(r"---[ \t]*\n(?:(.*?)\n)??---[ \t]*(?:\n|\Z)", re.S)   # Frontmatter-Block (auch leer, auch am Dateiende)
FM_KEY_RE = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_\-]*):\s*(.*)$")


class WikitilaError(Exception):
    """Bedienfehler mit verständlicher Meldung (main gibt sie ohne Traceback aus, Exit-Code 2)."""


DEFAULTS = {
    "corpus": {"include_ext": [".md", ".txt", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".csv", ".tsv", ".rtf", ".pdf"],
               "ignore_file": ".graphifyignore", "extra_ignore": [".wikitila/", "graphify-out/", "~$*"],
               "include_hidden": [],   # versteckte Einträge sind standardmäßig aus (ADR-011)
               "max_file_bytes": MAX_FILE_BYTES, "max_binary_bytes": 26_214_400, "max_extracted_chars": 600_000},
    "index": {"db": ".wikitila/index.db", "max_chunk_chars": 450, "min_chunk_chars": 40,
              # weitere flache Frontmatter-Zeilen, die durchsuchbar sind (ADR-017, Opt-in; z. B. ["tags", "type"])
              "frontmatter_fields": [],
              # Opt-in-Alterswarnung in search() (ADR-019): 0 = aus; > 0 warnt, wenn meta.built älter als N Stunden ist.
              "warn_stale_hours": 0},
    "rank": {"filename_boost": 0.004, "graph_weight": 0.05, "graph_top": 3, "rrf_k": 60, "confirmed_boost": 0.0175, "stem_prefix": True,
             "superseded_factor": 0.8, "chunks_per_file": 1,
             # Antwort-Tor-Regel (ADR-008), Opt-in: abstain_min_len 0 schaltet sie aus. Sonst: ein im Index
             # unbekannter Begriff ab dieser Länge plus Term-Abdeckung unter abstain_max_coverage ergibt nicht_belegt.
             "abstain_min_len": 0, "abstain_max_coverage": 0.5,
             # Kontext-Erweiterung (AO-2, Opt-in): 0 = aus; N = ±N angrenzende Chunks derselben Datei überlappungsfrei anfügen.
             "passage_widen": 0},
    "graph": {"use_links": True, "use_graphify": True, "graphify_json": "graphify-out/graph.json",
              "entity_max_docs": 40},
    "embedding": {"enabled": False, "model": "embeddinggemma:latest", "url": "http://localhost:11434"},
    "decision": {"enabled": False, "backend": "chat", "model": "", "url": "http://localhost:11434", "top_k": 8, "chars": 400,
                 "token_env": "LAYA_TOKEN"},
    "authority": {"enabled": True, "register": "",
                 # Registerfelder mit Alias-Wirkung und die Trefferregel (ADR-014). "teilstring" ist das Verhalten
                 # vor 0.7.0 und bleibt ein Release lang als Vergleichsbasis und Rückweg.
                 "alias_fields": ["id", "scope", "aliases"], "alias_match": "wort"},
    "privacy": {"mask_secrets": True,
                # Kontaktdaten (E-Mail, Telefon, IBAN) in Textausgaben maskieren — nur auf Opt-in (ADR-016):
                # die Regeln haben Fehlalarmrisiko auf Nummern im Inhalt.
                "mask_contacts": False,
                # Durchgängige Cloud-Grenze (ADR-019): Nicht-localhost-URLs in [embedding]/[decision] verlangen
                # ausdrückliche Freigabe; local_only schließt Dateien/Ordner hart von jedem Cloud-Versand aus.
                "allow_cloud_endpoints": False,
                "local_only": []},
    "lint": {"require": ["title", "description"],
             "status_values": ["draft", "stable", "deprecated", "superseded"],   # superseded wertet der Index ab
             "exclude": ["index.md", "log.md", "README.md", "CHANGELOG.md",
                         "CLAUDE.md", "AGENTS.md", "MASTER.md", "copy_*", "*template*"],
             "since": ""},
    "verify": {"check_links": True, "check_quotes": True, "check_numbers": True,
               "strict_numbers": False, "min_quote_chars": 20,
               "exclude": ["CHANGELOG.md", "README*.md", "*template*"]},
}

STOP = set("""der die das den dem des ein eine einen einem einer und oder ist sind wird werden wie was wer wo welche welcher
welches wir ich mit ohne für bei auf in im zu zum zur von vom aus nach vor über unter auch nicht nur noch dass damit muss
müssen soll sollen kann können hat haben wofür worauf wann warum nutzen nutzt aktuell gelten gilt gibt geben the and for with what how which""".split())

SECRET_RES = [
    re.compile(r"\b(sk|pk|rk)-[A-Za-z0-9_\-]{16,}"), re.compile(r"\bAKIA[0-9A-Z]{12,}"),
    re.compile(r"\b(ghp|gho|ghs|xox[bap])[_\-][A-Za-z0-9\-]{16,}"),
    re.compile(r"(?i)\b(passw\w*|token|secret|api[_\- ]?key|apikey)\b\s*[:=]\s*[`'\"]?[^\s`'\"]{8,}"),
    re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"),
]
# Registerfelder, die als Such-Alias wirken dürfen (ADR-014). `note` ist Beleg und Begründung und wirkt nur,
# wer es ausdrücklich in [authority] alias_fields einträgt.
ALIAS_QUELLEN = ("id", "scope", "aliases", "note")
ALIAS_REGELN = ("wort", "teilstring")


def merge(base: dict, over: dict) -> dict:
    out = {}
    for k, v in base.items():
        out[k] = {**v, **over.get(k, {})} if isinstance(v, dict) else over.get(k, v)
    return out


def load_register(root: Path, cfg: dict) -> dict:
    """Lädt das Authority-Register (JSON) und baut Ablösungs-/Freshness-Karten.

    Rückgabe: {"superseded_by": {alt -> neu}, "supersedes": {neu -> [alt]}, "meta": {pfad -> {…}}}.
    Leeres Register (Datei fehlt oder nicht aktiv) => leere Karten, die Suche läuft unverändert.
    """
    out = {"superseded_by": {}, "supersedes": {}, "meta": {}, "entries": [], "warnings": []}
    if not cfg.get("authority", {}).get("enabled", True):
        return out
    rel = str((cfg.get("authority", {}) or {}).get("register", "") or "").strip()
    candidates = [root / rel] if rel else []
    candidates.append(root / "authority_register.json")
    path = next((p for p in candidates if p.is_file()), None)
    if not path:
        return out
    warn = out["warnings"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        warn.append(f"Authority-Register unlesbar ({path.name}: {str(e)[:80]}) — Register wird ignoriert, "
                    "kanonisch/überholt-Markierungen fehlen")
        return out
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        warn.append(f"Authority-Register ungültig ({path.name}: erwartet Objekt mit Liste 'entries') — Register wird ignoriert")
        return out
    s = lambda v: v if isinstance(v, str) else ""
    felder = [f for f in ((cfg.get("authority") or {}).get("alias_fields") or DEFAULTS["authority"]["alias_fields"])
              if f in ALIAS_QUELLEN]
    for i, e in enumerate(entries):
        if not isinstance(e, dict) or not isinstance(e.get("canonical"), str) or not e["canonical"].strip():
            warn.append(f"Authority-Register: Eintrag {i} übersprungen (kein Objekt oder 'canonical' fehlt)")
            continue
        canon = e["canonical"].strip()
        name = e.get("id") or canon
        stale = e.get("stale_after")
        if stale is not None and not (isinstance(stale, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", stale)):
            warn.append(f"Authority-Register: '{name}' stale_after ungültig (erwartet JJJJ-MM-TT) — ignoriert")
            stale = None
        vals = e.get("value") or []
        vals = [vals] if isinstance(vals, str) else [v for v in vals if isinstance(v, str)] if isinstance(vals, list) else []
        # `aliases` (ADR-014): Liste von Wörtern oder Wortgruppen, die die kanonische Datei heben, wenn die Frage
        # sie enthält. Ein einzelner Text gilt als ein Eintrag.
        roh = e.get("aliases") or []
        if isinstance(roh, str):
            aliases = [roh.strip()] if roh.strip() else []
        elif isinstance(roh, list):
            aliases = [x.strip() for x in roh if isinstance(x, str) and x.strip()]
            if len(aliases) != len(roh):
                warn.append(f"Authority-Register: '{name}' aliases enthält Nicht-Texte — diese übersprungen")
        else:
            aliases = []
            warn.append(f"Authority-Register: '{name}' aliases ist keine Liste — ignoriert")
        texte = {"id": s(e.get("id")), "scope": s(e.get("scope")), "note": s(e.get("note"))}
        tier = s(e.get("trust_tier")).strip() or None
        meta_entry = {
            "id": name,
            "canonical": canon,
            "authority": e.get("authority"),
            "stale_after": stale,
            "status": e.get("status"),
            "verified_at": e.get("verified_at"),
            "confirmed": e.get("authority_confirmed") is True,
            "trust_tier": tier,
            "value": vals,
            # Alias-Lage je Trefferregel: `alias` ist der Text für die alte Teilstring-Regel, `alias_woerter`
            # die Wortmenge aus id/scope (und note, falls ausdrücklich eingeschaltet), `alias_gruppen`
            # die Wortgruppen aus `aliases` (treffen nur, wenn alle ihre Wörter in der Frage stehen).
            "alias": " ".join([texte[f] for f in felder if f != "aliases"] + (aliases if "aliases" in felder else [])).lower(),
            "alias_woerter": frozenset(tokens(" ".join(texte[f] for f in felder if f != "aliases"))),
            "alias_gruppen": [g for g in (tokens(x) for x in aliases) if g] if "aliases" in felder else [],
            "note": texte["note"],
        }
        out["meta"][canon] = meta_entry
        sup = e.get("supersedes") or []
        if not isinstance(sup, list):
            warn.append(f"Authority-Register: '{e.get('id') or canon}' supersedes ist keine Liste — ignoriert")
            sup = []
        valid_sup = []
        for old in sup:
            if isinstance(old, str) and old and old != canon:
                out["superseded_by"][old] = canon
                out["supersedes"].setdefault(canon, []).append(old)
                valid_sup.append(old)
        out["entries"].append({
            "id": name, "canonical": canon, "authority": e.get("authority"),
            "stale_after": stale, "status": e.get("status"), "verified_at": e.get("verified_at"),
            "confirmed": e.get("authority_confirmed") is True, "trust_tier": tier,
            "supersedes": valid_sup,
        })
    return out


def _typ_ok(default, v) -> bool:
    """Wert passt zum Typ des Defaults (bool ist kein int, ganze Zahl bleibt ganz, Listen enthalten Text)."""
    if isinstance(default, bool):
        return isinstance(v, bool)
    if isinstance(default, int):
        return isinstance(v, int) and not isinstance(v, bool) and v >= 0
    if isinstance(default, float):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0
    if isinstance(default, list):
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    if isinstance(default, str):
        return isinstance(v, str)
    return True


def check_cfg(over: dict, src: Path) -> None:
    """Prüft wikitila.toml gegen DEFAULTS: falsche Typen sind Bedienfehler, Unbekanntes nur eine Warnung."""
    typ = {bool: "true/false", int: "ganze Zahl ≥ 0", float: "Zahl ≥ 0", list: "Liste von Texten", str: "Text"}
    for sec, val in over.items():
        if sec not in DEFAULTS:
            print(f"Warnung: {src}: unbekannte Sektion [{sec}] wird ignoriert", file=sys.stderr)
            continue
        if not isinstance(val, dict):
            raise WikitilaError(f"Konfiguration fehlerhaft: {src}: [{sec}] muss eine Sektion sein, nicht {type(val).__name__}")
        for key, v in val.items():
            if key not in DEFAULTS[sec]:
                print(f"Warnung: {src}: unbekannter Schlüssel {sec}.{key} wird ignoriert", file=sys.stderr)
                continue
            d = DEFAULTS[sec][key]
            if not _typ_ok(d, v):
                raise WikitilaError(f"Konfiguration fehlerhaft: {src}: {sec}.{key} = {v!r} — erwartet "
                                    f"{typ.get(type(d), type(d).__name__)}")
    if over.get("rank", {}).get("chunks_per_file", 1) < 1:
        raise WikitilaError(f"Konfiguration fehlerhaft: {src}: rank.chunks_per_file muss ≥ 1 sein")
    if over.get("index", {}).get("max_chunk_chars", 1) < 1:
        raise WikitilaError(f"Konfiguration fehlerhaft: {src}: index.max_chunk_chars muss ≥ 1 sein")
    for k in ("max_file_bytes", "max_binary_bytes", "max_extracted_chars"):
        if over.get("corpus", {}).get(k, 1) < 1:
            raise WikitilaError(f"Konfiguration fehlerhaft: {src}: corpus.{k} muss ≥ 1 sein")
    av = over.get("authority", {})
    if av.get("alias_match", "wort") not in ALIAS_REGELN:
        raise WikitilaError(f"Konfiguration fehlerhaft: {src}: authority.alias_match = {av['alias_match']!r} — erwartet "
                            f"{' oder '.join(ALIAS_REGELN)}")
    falsch = [f for f in av.get("alias_fields", []) if f not in ALIAS_QUELLEN]
    if falsch:
        raise WikitilaError(f"Konfiguration fehlerhaft: {src}: authority.alias_fields kennt nur "
                            f"{', '.join(ALIAS_QUELLEN)} (nicht: {', '.join(falsch)})")
    falsch = [f for f in over.get("index", {}).get("frontmatter_fields", []) if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_\-]*", f)]
    if falsch:
        raise WikitilaError(f"Konfiguration fehlerhaft: {src}: index.frontmatter_fields erwartet Feldnamen "
                            f"ohne Doppelpunkt und Leerzeichen (nicht: {', '.join(falsch)})")


def load_cfg(root: Path) -> dict:
    env = os.environ.get("WIKITILA_CONFIG")
    p = Path(env) if env else root / "wikitila.toml"
    if env and not p.is_file():
        raise WikitilaError(f"WIKITILA_CONFIG zeigt auf keine Datei: {p}")
    over = {}
    if p.exists():
        if tomllib is None:
            print(f"Warnung: {p} wird ignoriert (Python < 3.11 hat kein tomllib)", file=sys.stderr)
        else:
            try:
                over = tomllib.loads(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
                raise WikitilaError(f"Konfiguration fehlerhaft: {p}: {e}")
            check_cfg(over, p)
    cfg = merge(DEFAULTS, over)
    cfg["_authority"] = load_register(root, cfg)
    return cfg


def mask(t: str) -> str:
    for r in SECRET_RES:
        t = r.sub("[maskiert]", t)
    return t


# Kontaktdaten (ADR-016, Opt-in): Muster liefern Kandidaten, die Prüfung trennt Telefon und IBAN von Nummern
# im Inhalt (Daten, Preise, Auflösungen, Bestellnummern). Ein Fehlalarm würde echten Beleg verstecken; ein
# verpasster Treffer steht nur im Text (Opt-in ist aus, solange niemand es einschaltet).
KONTAKT_RES = [
    re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w.-])"),   # E-Mail
    re.compile(r"(?<![\w-])\+?\(?\d[\d ()/-]{5,}\d\)?(?![\w-]|\.\d)"),   # Telefon: Kandidat, Prüfung in ist_telefon
    re.compile(r"\b[A-Za-z]{2}\d{2}(?: ?[A-Za-z0-9]{4}){2,7}(?: ?[A-Za-z0-9]{1,3})?\b"),   # IBAN: Kandidat, Prüfung in ist_iban
]
DATUM_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$|^\d{1,2}[./-]\d{1,2}[./-]\d{2,4}$")


def ist_telefon(k: str) -> bool:
    """7 bis 15 Ziffern; beginnt mit +, 0 oder ( und trägt ein Trennzeichen (mit + auch ohne). Kein Datum und keine
    Preiskette wie „549/899/1199“ (drei oder mehr Zahlengruppen mit Schrägstrich). Ohne führende 0 oder + bleibt
    eine Nummer unmaskiert (Jahresbereich „2019 - 2024“, US-Nummer „555-0132“): Fehlalarme wiegen schwerer."""
    k = k.strip()
    ziffern = re.sub(r"\D", "", k)
    if not 7 <= len(ziffern) <= 15 or DATUM_RE.match(k) or not k.startswith(("+", "0", "(")):
        return False
    if k.count("/") >= 2:
        return False
    return k.startswith("+") or bool(re.search(r"[ ()/-]", k))


def ist_iban(k: str) -> bool:
    """Länge 15 bis 34 und richtige Prüfziffer (mod 97): eine zufällige Buchstaben-Ziffern-Folge besteht das nicht."""
    z = re.sub(r"[^A-Za-z0-9]", "", k).upper()
    if not 15 <= len(z) <= 34 or not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", z):
        return False
    umgedreht = z[4:] + z[:4]
    return int("".join(str(int(ch, 36)) for ch in umgedreht)) % 97 == 1


def mask_kontakte(t: str) -> str:
    for i, r in enumerate(KONTAKT_RES):
        pruefung = (lambda _: True) if i == 0 else ist_telefon if i == 1 else ist_iban
        t = r.sub(lambda m: "[maskiert]" if pruefung(m.group(0)) else m.group(0), t)
    return t


def ausgabe_maskierung(cfg: dict):
    """Die Maskierung für alle Textausgaben eines Befehls: Geheimnisse nach [privacy] mask_secrets (Vorgabe an,
    ADR-001), Kontaktdaten nach mask_contacts (Opt-in, ADR-016) — beides unabhängig voneinander. Pfade und
    Dateinamen gehen bewusst nicht durch sie."""
    p = cfg.get("privacy") or DEFAULTS["privacy"]
    s, k = p.get("mask_secrets", True), p.get("mask_contacts")
    if s and k:
        return lambda x: mask_kontakte(mask(x))
    return mask if s else mask_kontakte if k else (lambda x: x)


def host_ist_lokal(url: str) -> bool:
    """localhost, 127.0.0.1, ::1 oder ohne Host. Alles andere verlässt den Rechner (ADR-009 / ADR-019)."""
    return (urllib.parse.urlparse(url).hostname or "").strip("[]").lower() in ("", "localhost", "127.0.0.1", "::1")


def pruefe_cloud_freigabe(url: str, cfg: dict, zweck: str, *, allow_cloud: bool = False) -> bool:
    """Prüft die Cloud-Grenze (ADR-019): lokal → False; extern ohne Freigabe → WikitilaError (Exit 2);
    extern mit Freigabe ([privacy] allow_cloud_endpoints = true oder --allow-cloud) → True."""
    if host_ist_lokal(url):
        return False
    p = cfg.get("privacy") or DEFAULTS["privacy"]
    if allow_cloud or p.get("allow_cloud_endpoints"):
        return True
    raise WikitilaError(
        f"{zweck}: {url} liegt nicht auf diesem Rechner. Mit einem Cloud-Endpunkt verlassen Dokumentinhalte den "
        "Rechner — ausdrücklich freigeben über [privacy] allow_cloud_endpoints = true oder --allow-cloud."
    )


def ist_local_only(rel: str, fm: dict | None, cfg: dict) -> bool:
    """True, wenn eine Datei lokal bleiben muss und nie an einen Cloud-Endpunkt gesendet werden darf (ADR-019):
    Muster aus [privacy] local_only oder Frontmatter cloud: deny / privacy: local."""
    p = cfg.get("privacy") or DEFAULTS["privacy"]
    pats = p.get("local_only") or []
    if pats and ignored(src_norm(rel), pats):
        return True
    if fm:
        if str(fm.get("cloud") or "").strip().lower() in ("deny", "false", "no", "never", "local"):
            return True
        if str(fm.get("privacy") or "").strip().lower() in ("local", "local_only", "private"):
            return True
    return False


# ---------- Ignore (gitignore-light) ----------
def ignore_muster(line: str) -> str:
    """Eine Zeile der Ignore-Datei als Muster, "" für Leer- und Kommentarzeilen (B-091).
    Kommentare: ganze Zeile mit '#' sowie Inline-Kommentar ab Leerzeichen/Tab + '#'.
    Ein '#' ohne Leerzeichen davor bleibt Teil des Musters (z. B. "notizen/#laufend.md").
    Dieselbe Regel gilt für den Graphen (`wikitila_graph.detect_docs`), damit ein Scope bleibt (ADR-011)."""
    line = re.split(r"\s+#", line, maxsplit=1)[0].strip()
    return "" if not line or line.startswith("#") else line


def load_ignore(root: Path, cfg: dict) -> list[str]:
    pats = list(cfg["corpus"]["extra_ignore"])
    f = root / cfg["corpus"]["ignore_file"]
    if f.exists():
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            if pat := ignore_muster(line):
                pats.append(pat)
    return pats


def ignored(rel: str, pats: list[str]) -> bool:
    parts = rel.split("/")
    for pat in pats:
        p = pat.strip()
        if p.startswith("**/"):
            p = p[3:]
        p = p.lstrip("/")
        d = p.endswith("/")
        p = p.rstrip("/")
        if "/" in p:
            if rel == p or rel.startswith(p + "/") or fnmatch.fnmatch(rel, p):
                return True
        else:
            names = parts if d else parts
            if any(fnmatch.fnmatch(x, p) for x in names):
                return True
    return False


def inside_root(root: Path, rel: str) -> bool:
    """False, wenn rel ein Symlink ist, der aus dem Ordner herausführt (oder ins Leere zeigt)."""
    p = root / rel
    if not p.is_symlink():
        return True
    try:
        p.resolve(strict=True).relative_to(root.resolve())
        return True
    except (OSError, ValueError, RuntimeError):
        return False


_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003   # Windows: Verbindungspunkt (Junction, `mklink /J`)


def ist_junction(path) -> bool:
    """True für einen Windows-Verbindungspunkt (`mklink /J`). os.walk folgt ihnen auch mit followlinks=False,
    weil sie keine Symlinks sind, und jeder Nutzer darf sie ohne Admin-Recht anlegen: Ohne diese Prüfung kämen
    Inhalte von außerhalb von --root in den Index (ADR-004), und eine Junction auf einen Elternordner ließe den
    Walk kreisen. Nur das Mount-Point-Tag zählt; OneDrive-Platzhalter (IO_REPARSE_TAG_CLOUD_*) bleiben im Scope.
    Auf POSIX immer False."""
    f = getattr(os.path, "isjunction", None)   # Python ≥ 3.12
    if f is not None:
        return f(path)
    try:
        return getattr(os.lstat(path), "st_reparse_tag", 0) == _IO_REPARSE_TAG_MOUNT_POINT
    except OSError:
        return False


def _on_walk_error(root: Path, unreadable: list | None):
    """onerror für os.walk (ADR-012): ein nicht lesbarer Ordner wird gemeldet, nicht übersprungen —
    POSIX-relativ mit trailing `/` (der Root selbst als `./`). Ohne Liste nur weiterlaufen, nie raise."""
    def err(e: OSError):
        if unreadable is not None and e.filename:
            rel = os.path.relpath(e.filename, root).replace(os.sep, "/")
            unreadable.append("./" if rel == "." else rel + "/")
    return err


def versteckt_ok(name: str, cfg: dict) -> bool:
    """Versteckte Einträge (Name mit führendem Punkt) sind seit ADR-011 standardmäßig aus dem Scope:
    Graphify überspringt sie ohnehin, und in `.trash/` liegen gelöschte Notizen, die sonst als `belegt`
    antworteten. `[corpus] include_hidden` nimmt einzelne Namen zurück; `.git*` bleibt immer draußen."""
    return not name.startswith(".") or name in cfg["corpus"].get("include_hidden", [])


def walk(root: Path, cfg: dict, unreadable: list | None = None):
    """Dateien im Scope (include_ext groß-/kleinschreibungsunabhängig, nicht ignoriert, nicht versteckt,
    nicht außerhalb des Ordners verlinkt). unreadable: erhält die Ordner, die os.walk nicht öffnen konnte."""
    pats = load_ignore(root, cfg)
    exts = tuple(e.lower() for e in cfg["corpus"]["include_ext"])
    for r, dirs, files in os.walk(root, onerror=_on_walk_error(root, unreadable)):
        rr = os.path.relpath(r, root).replace(os.sep, "/")
        rr = "" if rr == "." else rr
        dirs[:] = [d for d in dirs if not d.startswith(".git") and d != "node_modules" and versteckt_ok(d, cfg)
                   and not ignored((rr + "/" + d).lstrip("/"), pats) and not ist_junction(os.path.join(r, d))]
        for n in files:
            rel = (rr + "/" + n).lstrip("/")
            if versteckt_ok(n, cfg) and n.lower().endswith(exts) and not ignored(rel, pats) and inside_root(root, rel):
                yield rel


def _size_limit(rel: str, cfg: dict | None = None) -> int:
    """Größengrenze für rel: Binärcontainer nutzen max_binary_bytes, Textdateien max_file_bytes (bzw. MAX_FILE_BYTES)."""
    ext = Path(rel).suffix.lower()
    corpus = (cfg or {}).get("corpus") or {}
    if ext in EX.BINARY_EXTS:
        return int(corpus.get("max_binary_bytes", 26_214_400))
    cfg_lim = int(corpus.get("max_file_bytes", MAX_FILE_BYTES))
    return MAX_FILE_BYTES if cfg_lim == DEFAULTS["corpus"]["max_file_bytes"] else cfg_lim


def read_source(root: Path, rel: str) -> tuple[str | None, str | None]:
    """Liest eine Text-Quelldatei: (text, None) oder (None, Grund) mit Grund „zu_gross“ (Scope-Ausschluss,
    vor dem Lesen geprüft) oder „unlesbar“ (ADR-012: letzter Indexstand bleibt)."""
    p = root / rel
    try:
        if p.stat().st_size > MAX_FILE_BYTES:
            return None, "zu_gross"
        return p.read_text(encoding="utf-8", errors="ignore"), None
    except OSError:
        return None, "unlesbar"


_ORIG_READ_SOURCE = read_source


def source_fingerprint(root: Path, rel: str, cfg: dict) -> tuple[str | None, str | None]:
    """Rohbyte-SHA-1 ohne Entpacken (ADR-013): schnell für check und unveränderte Dateien im build.
    Wenn Tests `read_source` patchen, wird der Patch respektiert."""
    if read_source is not _ORIG_READ_SOURCE:
        raw, why = read_source(root, rel)
        if raw is None:
            return None, why
        return hashlib.sha1(raw.encode("utf-8", "ignore")).hexdigest(), None
    return EX.hash_file(root / rel, _size_limit(rel, cfg))


def extract_source(root: Path, rel: str, cfg: dict) -> tuple[dict | None, str | None]:
    """Liest und normalisiert eine Datei für build: liefert ({title, description, status, superseded_by, body,
    raw_text, fm}, None) oder (None, grund). Markdown/Text über parse_doc, Office/PDF über wikitila_extract;
    fm sind die flachen Frontmatter-Zeilen (Office: leer) für [index] frontmatter_fields (ADR-017)."""
    ext = Path(rel).suffix.lower()
    if ext not in EX._EXTRACTORS:
        if read_source is not _ORIG_READ_SOURCE:
            raw, why = read_source(root, rel)
        else:
            p = root / rel
            try:
                if p.stat().st_size > _size_limit(rel, cfg):
                    raw, why = None, "zu_gross"
                else:
                    raw, why = p.read_text(encoding="utf-8", errors="ignore"), None
            except OSError:
                raw, why = None, "unlesbar"
        if raw is None:
            return None, why
        fm, body = parse_doc(raw)
        mt = re.search(r"^#\s+(.+)$", body, re.M)
        base = fm.get("title") or (mt.group(1).strip() if mt else Path(rel).stem)
        return {"title": base, "description": fm.get("description", ""), "status": fm.get("status", ""),
                "superseded_by": fm.get("superseded_by", ""), "body": body, "raw_text": raw, "fm": fm}, None
    doc, why = EX.extract_file(
        root / rel,
        max_file_bytes=_size_limit("a.txt", cfg),
        max_binary_bytes=int(cfg["corpus"]["max_binary_bytes"]),
        max_extracted_chars=int(cfg["corpus"]["max_extracted_chars"]),
    )
    if doc is None:
        return None, why
    mt = re.search(r"^#\s+(.+)$", doc.body, re.M)
    base = doc.title or (mt.group(1).strip() if mt else Path(rel).stem)
    return {"title": base, "description": doc.description, "status": "", "superseded_by": "",
            "body": doc.body, "raw_text": doc.body, "fm": {}}, None


def retained(known: dict, seen: set, unreadable: list[str]) -> set:
    """Dateien, die nach dem Build im Index sind: gelesene plus behaltene (ADR-012). Eine unlesbare
    Datei und alles unter einem unlesbaren Ordner (Eintrag mit trailing `/`) behält den letzten
    Indexstand; nur sicher fehlende Dateien fehlen."""
    if "./" in unreadable:   # der Root selbst ist nicht lesbar: dann liegt alles Bekannte darunter
        return seen | set(known)
    files, dirs = set(unreadable), tuple(u for u in unreadable if u.endswith("/"))
    return seen | {p for p in known if p in files or p.startswith(dirs)}


# ---------- Dokumente ----------
def frontmatter(text: str):
    """(Match oder None, Text ohne BOM). Gemeinsame Sicht von build und lint auf den Frontmatter-Block."""
    if text.startswith("\ufeff"):
        text = text[1:]
    return (FM_RE.match(text) if text.startswith("---") else None), text


def parse_doc(text: str) -> tuple[dict, str]:
    fm = {}
    m, text = frontmatter(text)
    if m:
        for line in (m.group(1) or "").splitlines():
            mm = FM_KEY_RE.match(line)
            if mm:
                fm[mm.group(1).lower()] = mm.group(2).strip().strip("\"'")
        text = text[m.end():]
    return fm, text


def chunk_text(body: str, cap: int, mn: int) -> list[tuple[str, str]]:
    """Abschnitte nach Überschrift (bis ###), Paragraphen gebündelt bis cap Zeichen. Nichts entfällt (0.7.0):
    was zu kurz ist, um allein zu stehen — Einleitung ohne Überschrift, Überschrift ohne eigenen Text — wird
    in Dokumentreihenfolge vor den nächsten stehenden Abschnitt gestellt, dessen head die eigene Überschrift
    bleibt; was am Ende übrig ist, hängt am letzten Chunk (gibt es keinen: ein Chunk mit leerem head)."""
    out = []
    mitnahme: list[str] = []   # zu kurz zum Alleinstehen, in Dokumentreihenfolge
    for sec in re.split(r"(?m)^(?=#{1,3}\s)", body):
        sec = sec.strip()
        if not sec:
            continue
        if len(sec) < mn and ("\n" not in sec or not sec.startswith("#")):
            mitnahme.append(sec)
            continue
        head = sec.split("\n", 1)[0].lstrip("# ").strip()
        text = "\n\n".join([*mitnahme, sec]) if mitnahme else sec
        mitnahme = []
        cur = ""
        for para in re.split(r"\n\s*\n", text):
            while len(para) > cap * 1.5:  # sehr lange Absätze an Satzgrenzen teilen
                cut = max(para.rfind(". ", 0, cap), para.rfind("\n", 0, cap))
                cut = cut + 1 if cut > cap // 3 else cap
                piece, para = para[:cut], para[cut:].lstrip()
                if cur:
                    out.append((head, cur)); cur = ""
                out.append((head, piece))
            if len(cur) + len(para) > cap and cur:
                out.append((head, cur)); cur = ""
            cur += ("\n\n" if cur else "") + para
        if cur.strip():
            out.append((head, cur))
    rest = "\n\n".join(mitnahme)
    if rest:
        if out:
            out[-1] = (out[-1][0], out[-1][1] + "\n\n" + rest)   # Endrest hängt am letzten Chunk
        else:
            out.append(("", rest))
    return out


def connect(root: Path, cfg: dict, create: bool = True) -> sqlite3.Connection:
    """Öffnet den Index. create=False: Fehler statt leerer Index, wenn die Datei fehlt (Lesebefehle)."""
    db = root / cfg["index"]["db"]
    if not create and not db.exists():
        raise WikitilaError(f"Kein Index unter {db} — zuerst `wikitila.py --root {root} build` ausführen.")
    db.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(db, timeout=30)   # paralleler build/Hook: warten statt sofort „database is locked“
    try:
        _schema(c)
    except BaseException:
        c.close()
        raise
    return c


def _schema(c) -> None:
    c.executescript("""
    create table if not exists files(path text primary key, sha text, title text, status text, superseded_by text, summary text);
    create virtual table if not exists t using fts5(title, head, body, path unindexed, tokenize='unicode61 remove_diacritics 2');
    create table if not exists links(a text, b text);
    create index if not exists links_a on links(a);
    create table if not exists link_refs(src text, dst text);
    create index if not exists link_refs_src on link_refs(src);
    create index if not exists link_refs_dst on link_refs(dst);
    create table if not exists ent(doc text, entity text, label text, n integer);
    create index if not exists ent_doc on ent(doc); create index if not exists ent_e on ent(entity);
    create table if not exists emb(cid integer primary key, h text, vec blob);
    create table if not exists meta(k text primary key, v text);
    create table if not exists chunks(cid integer primary key, path text not null);
    create index if not exists chunks_path on chunks(path);
    """)
    # Migration (ADR-002): ältere Indizes ohne chunks-Tabelle einmalig nachziehen
    if c.execute("select v from meta where k='schema'").fetchone() is None:
        c.execute("delete from chunks")
        c.execute("insert into chunks(cid, path) select rowid, path from t")
        c.execute("insert or replace into meta values ('schema', '2')")
        c.commit()


def index_format(c) -> str | None:
    row = c.execute("select v from meta where k='format'").fetchone()
    return row[0] if row else None


def verarbeitungsoptionen(cfg: dict) -> dict:
    """Die Optionen, die bestimmen, was build aus einer unveränderten Datei macht (ADR-015)."""
    return {f"{a}.{b}": cfg[a][b] for a, b in VERARBEITUNGSOPTIONEN}


def gespeicherte_optionen(c) -> dict:
    """meta.processing des letzten Build (ADR-015); leer, wenn der Eintrag fehlt oder unlesbar ist."""
    row = c.execute("select v from meta where k='processing'").fetchone()
    try:
        v = json.loads(row[0]) if row else {}
    except ValueError:
        v = {}
    return v if isinstance(v, dict) else {}


def optionen_geaendert(c, cfg: dict) -> dict[str, str]:
    """Abweichungen der Index-Optionen zum letzten Build: {schlüssel: „alt → neu“}; leer, wenn der Index mit
    diesen Optionen gebaut wurde. Ein Index ohne Fingerabdruck bei aktuellem Format ist nicht einzuordnen und
    gilt komplett als abweichend; ältere Formate deckt der Formatsprung ab."""
    if index_format(c) != INDEX_FORMAT:
        return {}
    alt, neu = gespeicherte_optionen(c), verarbeitungsoptionen(cfg)
    text = lambda v: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return {k: f"{text(alt[k]) if k in alt else '–'} → {text(v)}" for k, v in neu.items() if alt.get(k) != v}


def unreadable_entries(c) -> list[str]:
    """meta.unreadable: die beim letzten Build nicht lesbaren Einträge (ADR-012); leer, wenn nichts gesetzt ist."""
    row = c.execute("select v from meta where k='unreadable'").fetchone()
    try:
        v = json.loads(row[0]) if row else []
    except ValueError:
        v = []
    return v if isinstance(v, list) else []


def unextractable_entries(c) -> dict[str, dict]:
    """meta.unextractable (ADR-013): {pfad: {"sha": ..., "reason": ...}} für deterministisch nicht
    extrahierbare Dateien (fehlendes_paket, verschluesselt, beschaedigt, leer_extrahierbar)."""
    row = c.execute("select v from meta where k='unextractable'").fetchone()
    try:
        v = json.loads(row[0]) if row else {}
    except ValueError:
        v = {}
    return v if isinstance(v, dict) else {}


def chunk_ids(c, path: str) -> list[int]:
    return [cid for (cid,) in c.execute("select cid from chunks where path=? order by cid", (path,))]


def delete_doc(c, path: str):
    ids = chunk_ids(c, path)
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        c.execute(f"delete from t where rowid in ({','.join('?' * len(part))})", part)
        c.execute(f"delete from emb where cid in ({','.join('?' * len(part))})", part)
    c.execute("delete from chunks where path=?", (path,))


def in_rows(c, sql: str, ids: list, extra: tuple = ()):
    """Führt sql mit einer IN-Liste in Portionen aus (SQLite-Parameterlimit). sql enthält {q} für die Platzhalter."""
    ids = list(ids)
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        yield from c.execute(sql.format(q=",".join("?" * len(part))), (*part, *extra))


# ---------- Graph (graphify-out/graph.json): die Leseseite von build und status ----------
def src_norm(s) -> str:
    """Pfad aus dem Graph in Vergleichsform: Backslash → `/` (wie wikitila_graph.src_norm). Alte Caches und
    Windows schreiben `ordner\\a.md`, der Index führt `ordner/a.md` — ohne Normalisierung kam nichts zusammen."""
    return str(s or "").replace("\\", "/")


def _is_entity(n: dict) -> bool:
    """Entitäts-Knoten im Graph: neu `file_type: rationale` mit `entity_type`, alt `file_type: concept` (ADR-010).
    Graphifys eigene rationale-Knoten aus dem AST tragen kein entity_type und zählen nicht."""
    return n.get("file_type") == "concept" or bool(n.get("entity_type"))


def _read_graph(root: Path, cfg: dict) -> tuple[dict | None, str | None]:
    """Liest graph.json für build und status: (Graph, None); (None, None) ohne Datei oder bei use_graphify=false;
    (None, Meldung) wenn unlesbar — an beiden Stellen derselbe Text, damit status sagt, was build gemeint hat."""
    gfile = root / cfg["graph"]["graphify_json"]
    if not cfg["graph"]["use_graphify"] or not gfile.exists():
        return None, None
    try:
        g = json.loads(gfile.read_text(encoding="utf-8"))
        if not isinstance(g, dict) or not isinstance(g.get("nodes"), list) \
                or not isinstance(g.get("links", g.get("edges", [])), list):
            raise ValueError("kein Graph: erwartet ein Objekt mit Listen nodes und links/edges")
    except (OSError, ValueError) as e:   # UnicodeDecodeError ist eine ValueError
        return None, f"{gfile} unlesbar ({str(e)[:80]}) — Index ohne Entitäten gebaut"
    return g, None


def _graph_parts(g: dict) -> tuple[dict, list]:
    """Knoten nach `id` und die Kanten (graphify schreibt `links`, der Extraktions-Cache `edges`). Knoten brauchen
    eine hashbare ID, Kanten zwei skalare Enden (Text oder Zahl): eine kaputte Datei darf keinen Traceback geben."""
    skalar = lambda x: isinstance(x, (str, int, float))
    edges = g.get("links", g.get("edges", []))
    return ({n["id"]: n for n in g["nodes"] if isinstance(n, dict) and skalar(n.get("id"))},
            [e for e in edges if isinstance(e, dict) and skalar(e.get("source")) and skalar(e.get("target"))])


def _doc_entity(na: dict | None, nb: dict | None) -> tuple[dict, dict] | None:
    """Enden einer Kante als (Dokument, Entität), sonst None. Graphify speichert ungerichtet, die Richtung kann
    vertauscht sein; ohne Dokument (zwei Entitäten) gibt es keine Zuordnung."""
    if not na or not nb or na is nb:
        return None
    if na.get("file_type") != "document" and nb.get("file_type") == "document":
        na, nb = nb, na
    return (na, nb) if na.get("file_type") == "document" and _is_entity(nb) else None


# ---------- Link-Graph (inkrementell, B-011 / AO-6) ----------
_REF_EXT_RE = re.compile(r"[\w\-]+\.(?:md|txt|docx|xlsx|pptx|odt|ods|odp|csv|tsv|rtf|pdf)\b", re.I)
_MD_LINK_RE = re.compile(r"\]\(([^)#\s]+\.(?:md|txt|docx|xlsx|pptx|odt|ods|odp|csv|tsv|rtf|pdf))", re.I)


def _link_maps(paths: set[str]) -> tuple[dict[str, list[str]], dict[int, str]]:
    """Basename-Karte (case-insensitive) und ADR-Nummer→Pfad-Karte für den Link-Graph."""
    base: dict[str, list[str]] = defaultdict(list)
    adr: dict[int, str] = {}
    for p in sorted(paths):
        bn = os.path.basename(p)
        base[bn.lower()].append(p)
        m = re.search(r"ADR-0?(\d+)", bn)
        if m and "/ADR/" in p:
            adr[int(m.group(1))] = p
    return base, adr


def _extract_link_targets(path: str, text: str, base: dict[str, list[str]], adr: dict[int, str]) -> set[str]:
    """Deterministische Link-Ziele einer Datei: Wikilinks, Markdown-Links, Dateinamen (inkl. Office), ADR-Nummern."""
    norm = EX.normalize_text(text)
    refs = set()
    for m in re.finditer(r"\[\[([^\]|#]+)", norm):
        x = os.path.basename(m.group(1).strip())
        refs.add((x if "." in x else x + ".md").lower())
    for m in _MD_LINK_RE.finditer(norm):
        refs.add(os.path.basename(m.group(1)).lower())
    for m in _REF_EXT_RE.finditer(norm):
        refs.add(m.group(0).lower())
    tg = set()
    for r in refs:
        cand = base.get(r, [])
        if 0 < len(cand) <= 2:
            tg.update(cand)
    for m in re.finditer(r"ADR-0?(\d+)", norm):
        if int(m.group(1)) in adr:
            tg.add(adr[int(m.group(1))])
    tg.discard(path)
    return tg


def _doc_text_from_db(c, path: str) -> str:
    """Liest den indexierten Text einer unveränderten Datei aus SQLite (spart erneutes Entpacken von Office/PDF)."""
    rows = c.execute("select t.body from chunks ch join t on t.rowid=ch.cid where ch.path=? order by ch.cid", (path,))
    return "\n".join(r[0] for r in rows)


def _update_links(c, cfg: dict, known_paths: set[str], present: set[str],
                  changed_texts: dict[str, str], gone: list[str], full_rebuild: bool) -> None:
    """Aktualisiert den Link-Graph inkrementell (B-011 / AO-6):
    - Keine Datei geändert/entfernt und Link-Graph bereits aktuell → 0 Arbeit.
    - Nur Inhalte bestehender Dateien geändert (Dateibestand unverändert) → nur link_refs der
      geänderten Dateien neu berechnen und symmetrische Kanten in SQL ableiten.
    - Neuer oder entfernter Dateipfad (Basename- oder ADR-Karte geändert) oder Vollneubau →
      Vollaufbau über changed_texts + SQLite-Chunks (ohne erneutes Entpacken unveränderter Binärdateien)."""
    if not cfg["graph"]["use_links"]:
        c.execute("delete from link_refs")
        c.execute("delete from links")
        return
    links_synced = c.execute("select v from meta where k='links_ready'").fetchone() is not None
    if not full_rebuild and links_synced and not changed_texts and not gone:
        return
    base, adr = _link_maps(present)
    same_set = (not full_rebuild) and links_synced and (present == known_paths) and not gone
    if same_set:
        for p in changed_texts:
            c.execute("delete from link_refs where src=?", (p,))
        new_refs = [(p, dst) for p, txt in changed_texts.items()
                    for dst in _extract_link_targets(p, txt, base, adr)]
        if new_refs:
            c.executemany("insert into link_refs values (?,?)", new_refs)
    else:
        c.execute("delete from link_refs")
        all_refs = []
        for p in present:
            txt = changed_texts.get(p)
            if txt is None:
                txt = _doc_text_from_db(c, p)
            for dst in _extract_link_targets(p, txt, base, adr):
                all_refs.append((p, dst))
        if all_refs:
            c.executemany("insert into link_refs values (?,?)", all_refs)
    c.execute("delete from links")
    c.execute("""
        insert into links(a, b)
        select distinct a, b from (
            select src as a, dst as b from link_refs
            union
            select dst as a, src as b from link_refs
        )
    """)
    c.execute("insert or replace into meta values ('links_ready', '1')")


# ---------- build ----------
def cmd_build(root: Path, cfg: dict, a=None):
    t0 = time.time()
    db = root / cfg["index"]["db"]
    neu = not db.exists()
    c = connect(root, cfg)
    c.execute("pragma temp_store = memory")
    hinweis_rechte = sichere_indexdatei(db, neu)
    if hinweis_rechte:
        print(f"Hinweis: {hinweis_rechte}", file=sys.stderr)
    known = {p: s for p, s in c.execute("select path, sha from files")}
    known_unex = unextractable_entries(c)
    fmt = index_format(c)
    opt_diff = optionen_geaendert(c, cfg)
    # ADR-006: Hash-Vergleich allein erkennt keine geänderte Verarbeitung — alles neu aufbauen.
    # Ein erster Build verwirft nichts und ist keiner; dasselbe gilt für geänderte Index-Optionen (ADR-015).
    full_rebuild = bool(known or known_unex) and (fmt != INDEX_FORMAT or bool(opt_diff))
    if fmt != INDEX_FORMAT or opt_diff:
        if full_rebuild:
            had_emb = c.execute("select count(*) from emb").fetchone()[0] > 0
            warum = (f"Indexformat {fmt or 'alt'} → {INDEX_FORMAT}" if fmt != INDEX_FORMAT
                     else "Index-Optionen geändert (" + ", ".join(f"{k}: {t}" for k, t in opt_diff.items()) + ")")
            print(f"{warum}: Vollneubau" + (" (Vektoren danach mit `embed` neu erzeugen)" if had_emb else ""),
                  file=sys.stderr)
        for tbl in ("t", "chunks", "files", "emb", "links", "link_refs", "ent"):
            c.execute(f"delete from {tbl}")
        c.execute("delete from meta where k in ('unextractable', 'links_ready')")
        known = {}
        known_unex = {}
    cap, mn = cfg["index"]["max_chunk_chars"], cfg["index"]["min_chunk_chars"]
    seen, changed, changed_texts = set(), 0, {}
    unreadable = []   # Ordner (von walk) und Dateien, die nicht gelesen werden konnten (ADR-012)
    unextractable: dict[str, dict] = {}   # deterministische Extraktionsgründe (ADR-013)
    for rel in walk(root, cfg, unreadable):
        sha, why = source_fingerprint(root, rel, cfg)
        if sha is None:
            if why == "unlesbar":
                unreadable.append(rel)
            continue   # zu groß: Scope-Ausschluss wie bisher
        if known.get(rel) == sha:
            seen.add(rel)
            continue
        prev_u = known_unex.get(rel)
        if prev_u and prev_u.get("sha") == sha:
            reason = prev_u.get("reason", "")
            if not (reason == "fehlendes_paket" and EX.extractor_verfuegbar(Path(rel).suffix)):
                unextractable[rel] = {"sha": sha, "reason": reason}
                continue
        doc, why = extract_source(root, rel, cfg)
        if doc is None:
            if why == "unlesbar":
                unreadable.append(rel)
            elif why in EX.UNEXTRACTABLE_REASONS:
                unextractable[rel] = {"sha": sha, "reason": why}
            continue
        seen.add(rel)
        changed += 1
        changed_texts[rel] = doc["raw_text"]
        base, desc, body = doc["title"], doc["description"], doc["body"]
        search_title = base + " " + Path(rel).stem   # Dateinamen-Stamm durchsuchbar (ADR-Nummern, Identifier)
        delete_doc(c, rel)
        # Frontmatter-Metadaten durchsuchbar machen: status (proposed/accepted/…) und
        # superseded_by tragen Antworten, die sonst nicht auffindbar wären („verbindlich beschlossen?“ -> „proposed“).
        fm_extra = " ".join(x for x in (doc["status"], doc["superseded_by"]) if x)
        # ADR-017: weitere flache Frontmatter-Zeilen (tags, type) nur auf Wunsch durchsuchbar — Opt-in, Vorgabe leer.
        fm_extra += "".join(" " + str(doc.get("fm", {}).get(f.lower(), "") or "") for f in cfg["index"]["frontmatter_fields"])
        title_field = " ".join(x for x in (search_title, desc, fm_extra) if x)
        chs = chunk_text(body, cap, mn) or [(base, base + (" " + body.strip() if body.strip() else ""))]  # Kurzdatei bleibt über den Titel auffindbar
        for head, ch in chs:
            cur = c.execute("insert into t(title, head, body, path) values (?,?,?,?)",
                            (title_field, head, ch, rel))
            c.execute("insert into chunks(cid, path) values (?,?)", (cur.lastrowid, rel))
        c.execute("insert or replace into files values (?,?,?,?,?,?)",
                  (rel, sha, base, doc["status"], doc["superseded_by"], desc))
    unreadable = sorted(set(unreadable))
    present = retained(known, seen, unreadable)   # Dateien im Index nach dem Build, auch die behaltenen
    gone = sorted(p for p in known if p not in present)
    for p in gone:
        delete_doc(c, p); c.execute("delete from files where path=?", (p,))
    # Link-Graph: deterministisch und inkrementell (B-011 / AO-6)
    _update_links(c, cfg, set(known), present, changed_texts, gone, full_rebuild)
    # Entitäten aus Graphify (Dokument → Entität), gelesen wie in status: alt (Backslash, concept) und neu
    c.execute("delete from ent")
    nent = 0
    g, gerr = _read_graph(root, cfg)
    if gerr:
        print(f"Warnung: {gerr}", file=sys.stderr)
    if g is not None:
        nodes, edges = _graph_parts(g)
        pairs = defaultdict(set)
        for e in edges:
            pair = _doc_entity(nodes.get(e.get("source")), nodes.get(e.get("target")))
            if not pair:
                continue
            doc, ent = pair
            src = src_norm(doc.get("source_file"))   # Backslash-Pfad aus altem Cache oder Windows: dasselbe Dokument
            if src in present:
                pairs[ent["id"]].add((src, ent.get("label", "")))
        mx = cfg["graph"]["entity_max_docs"]
        ent_rows = [(d, eid, lab, len(ds)) for eid, ds in pairs.items() if 2 <= len(ds) <= mx for d, lab in ds]
        if ent_rows:
            c.executemany("insert into ent values (?,?,?,?)", ent_rows)
            nent = len(ent_rows)
    c.execute("insert or replace into meta values ('built', ?)", (time.strftime("%Y-%m-%dT%H:%M:%S"),))
    c.execute("insert or replace into meta values ('format', ?)", (INDEX_FORMAT,))
    c.execute("insert or replace into meta values ('version', ?)", (__version__,))
    # ADR-015: Fingerabdruck der Index-Optionen, damit ein Wechsel unveränderte Dateien nicht überspringt.
    c.execute("insert or replace into meta values ('processing', ?)",
              (json.dumps(verarbeitungsoptionen(cfg), sort_keys=True, ensure_ascii=False),))
    # ADR-012: die nicht lesbaren Einträge überleben den Build, search/status melden sie, bis ein Build sie lesen kann.
    # Nach einem formatbedingten Vollneubau gibt es keinen letzten Stand: sie fehlen dann im Index.
    c.execute("delete from meta where k='unreadable'")
    if unreadable and not full_rebuild:
        c.execute("insert into meta values ('unreadable', ?)", (json.dumps(unreadable),))
    # ADR-013: deterministisch nicht extrahierbare Dateien (fehlendes_paket, verschluesselt, beschaedigt, leer_extrahierbar)
    c.execute("delete from meta where k='unextractable'")
    if unextractable:
        c.execute("insert into meta values ('unextractable', ?)", (json.dumps(unextractable, ensure_ascii=False),))
    c.commit()
    n_files = c.execute("select count(*) from files").fetchone()[0]
    n_chunks = c.execute("select count(*) from t").fetchone()[0]
    n_links = c.execute("select count(*) from links").fetchone()[0] // 2
    c.close()
    if unreadable:
        folge = "fehlen nach dem Vollneubau im Index" if full_rebuild else "letzter Indexstand bleibt im Index"
        print(f"Warnung: {len(unreadable)} Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) — "
              f"{folge}: {', '.join(unreadable[:5])}" + (", …" if len(unreadable) > 5 else ""), file=sys.stderr)
    unex_list = [{"path": p, "reason": v["reason"]} for p, v in sorted(unextractable.items())]
    if unex_list:
        pdf_miss = [x["path"] for x in unex_list if x["reason"] == "fehlendes_paket"]
        sonst = [x for x in unex_list if x["reason"] != "fehlendes_paket"]
        if pdf_miss:
            print(f"Warnung: {len(pdf_miss)} PDF-Datei(en) übersprungen — optionales Paket pypdf nicht installiert "
                  f"(`pip install pypdf`): {', '.join(pdf_miss[:5])}" + (", …" if len(pdf_miss) > 5 else ""),
                  file=sys.stderr)
        if sonst:
            bsp = [f"{x['path']} ({x['reason']})" for x in sonst[:5]]
            print(f"Warnung: {len(sonst)} Datei(en) nicht extrahierbar (verschlüsselt, beschädigt oder ohne Text): "
                  f"{', '.join(bsp)}" + (", …" if len(sonst) > 5 else ""), file=sys.stderr)
    if getattr(a, "json", False):
        print(json.dumps({"format": INDEX_FORMAT, "version": __version__, "full_rebuild": full_rebuild,
                          "files": n_files, "changed": changed, "removed": gone, "unreadable": unreadable,
                          "unextractable": unex_list,
                          "chunks": n_chunks, "link_edges": n_links, "entity_assignments": nent,
                          "seconds": round(time.time() - t0, 1)}, ensure_ascii=False, indent=1))
        return
    print(f"Index: {n_files} Dateien ({changed} neu/geändert, {len(gone)} entfernt), {n_chunks} Abschnitte, "
          f"{n_links} Link-Kanten, {nent} Entitäts-Zuordnungen, {time.time()-t0:.1f}s")


# ---------- Suche ----------
def tokens(q: str) -> list[str]:
    # AO-1: NFC + Unicode-Bindestriche normalisieren; Zahlen bleiben erhalten, einzelne Ziffern entfallen.
    q = EX.normalize_text(q).lower()
    return [t for t in re.findall(r"\w+", q) if t not in STOP and (len(t) > 2 or (len(t) == 2 and t.isdigit()))]


def fts_query(q: str, stem: bool) -> str | None:
    parts = []
    for t in tokens(q):
        parts.append(f'"{t[:-2]}"*' if stem and len(t) >= 7 else f'"{t}"')
    return " OR ".join(parts) or None


def bm25_fenster(c, q: str, stem: bool, n: int = 60) -> list[tuple[int, float]]:
    """Die n besten Abschnitte nach BM25 (Titel 6, Überschrift 3, Text 1): dasselbe Fenster, aus dem die
    Suche ihre Kandidaten nimmt. Messwerkzeuge nutzen es, um einen verfehlten Fall einzuordnen."""
    fq = fts_query(q, stem)
    if not fq:
        return []
    return c.execute("select rowid, bm25(t, 6.0, 3.0, 1.0) from t where t match ? "
                     "order by bm25(t, 6.0, 3.0, 1.0) limit ?", (fq, n)).fetchall()


def file_scores(lists: list[list[int]], cpath: dict, k: int, per_file: int = 1) -> dict:
    """RRF-Dateiscore aus den besten `per_file` Chunk-Rängen je Liste.

    Vorgabe 1 (bester Chunk). Gemessen 2026-11-27 am Referenz-Vault (36 Recall-Fälle):
    1 Chunk MRR 0,764 / R@10 1,00, 3 Chunks (0.3.0) MRR 0,682 / R@10 0,94 — Summieren
    bevorzugt lange Dateien mit vielen schwachen Treffern vor der präzisen kurzen Datei.
    """
    sc = defaultdict(float)
    per_file = max(1, per_file)
    for lst in lists:
        ranks: dict[str, list[int]] = defaultdict(list)
        for r, cid in enumerate(lst):
            p = cpath[cid]
            if len(ranks[p]) < per_file:
                ranks[p].append(r)
        for p, rs in ranks.items():
            sc[p] += sum(1 / (k + r + 1) for r in rs)
    return sc


def embed_texts(cfg, texts: list[str], *, allow_cloud: bool = False) -> list[list[float]]:
    e = cfg["embedding"]
    is_cloud = pruefe_cloud_freigabe(e["url"], cfg, "Embedding", allow_cloud=allow_cloud)
    payload_texts = [ausgabe_maskierung(cfg)(t) for t in texts] if is_cloud else texts
    req = urllib.request.Request(e["url"].rstrip("/") + "/api/embed",
                                 json.dumps({"model": e["model"], "input": payload_texts}).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            vecs = json.load(resp)["embeddings"]
    except (OSError, ValueError, KeyError, TypeError) as ex:   # URLError/HTTPError/Timeout sind OSError
        raise WikitilaError(f"Embedding-Dienst {e['url']} (Modell {e['model']}) nicht nutzbar: {str(ex)[:120]}")
    if not isinstance(vecs, list) or len(vecs) != len(texts):
        raise WikitilaError(f"Embedding-Dienst {e['url']} lieferte {len(vecs) if isinstance(vecs, list) else 0} "
                            f"statt {len(texts)} Vektoren")
    return vecs


def dense_list(c, cfg, q: str, n=60) -> list[int]:
    import numpy as np
    rows = c.execute("select cid, vec from emb").fetchall()
    if not rows:
        return []
    ids = [r[0] for r in rows]
    M = np.frombuffer(b"".join(r[1] for r in rows), dtype="float32").reshape(len(rows), -1)
    v = np.array(embed_texts(cfg, [q])[0], dtype="float32"); v /= (np.linalg.norm(v) or 1.0)
    return [ids[i] for i in np.argsort(-(M @ v))[:n]]


def decide(cfg, q: str, cands: list[tuple[str, str]]) -> list[float]:
    d = cfg["decision"]
    is_cloud = pruefe_cloud_freigabe(d["url"], cfg, "Decision-Modell")
    mk = ausgabe_maskierung(cfg) if is_cloud else (lambda x: x)
    q_send = mk(q)
    lines = "\n".join(f"[{i}] {mk(h)}: {mk(s)[:d['chars']]}" for i, (h, s) in enumerate(cands))
    schema = {"type": "object", "properties": {"scores": {"type": "array", "items": {"type": "object",
              "properties": {"index": {"type": "integer"}, "score": {"type": "number"}}, "required": ["index", "score"]}}},
              "required": ["scores"]}
    payload = {"model": d["model"], "stream": False, "think": False, "format": schema, "options": {"temperature": 0},
               "messages": [{"role": "system", "content": "You are a relevance judge for a search system. Return one score "
                             "between 0.0 and 1.0 per numbered passage, judged only from the passage content."},
                            {"role": "user", "content": f"Query: {q_send}\n\nPassages:\n{lines}"}]}
    req = urllib.request.Request(d["url"].rstrip("/") + "/api/chat", json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(json.load(resp)["message"]["content"])
    out = [0.0] * len(cands)
    for s in res["scores"]:
        if 0 <= s["index"] < len(cands):
            out[s["index"]] = max(0.0, min(1.0, float(s["score"])))
    return out


def decide_systemone(cfg, q: str, cands: list[tuple[str, str]]) -> list[float]:
    """LAYA-Vertrag (docs: laya-serve): POST /v1/systemone, Frage vom Typ noul je Fundstelle."""
    d = cfg["decision"]
    is_cloud = pruefe_cloud_freigabe(d["url"], cfg, "Decision-Modell")
    mk = ausgabe_maskierung(cfg) if is_cloud else (lambda x: x)
    q_send = mk(q)
    headers = {"Content-Type": "application/json"}
    tok = os.environ.get(d["token_env"], "")
    if tok:
        headers["Authorization"] = "Bearer " + tok
    out = []
    for head, text in cands:
        body = {"state": {"question": q_send, "passage": f"{mk(head)}: {mk(text)[:d['chars']]}"},
                "questions": {"relevant": {"type": "noul", "instructions": "Does the passage contain the answer to the question? Answer true only if the passage itself states the answer."}}}
        if d["model"]:
            body["model"] = d["model"]  # Ollama (/v1/systemone) verlangt das Modell, laya-serve nicht
        req = urllib.request.Request(d["url"].rstrip("/") + "/v1/systemone", json.dumps(body).encode(), headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            res = json.load(resp)
        out.append(max(0.0, min(1.0, float(res["answers"]["relevant"]["noul"]))))
    return out


def _chunks_with_values(c, path: str, vals: list[str]) -> list[int]:
    """Chunks einer Datei, die Register-Werte enthalten (unmaskierter Body).

    Register-Werte sind oft Daten (Preise, Kennzahlen) und keine Query-Token — BM25
    hebt solche Chunks nicht hervor. Kompakt notierte Werte („549/899/1.199“) werden
    in Atome zerlegt und einzeln gesucht, damit ein Chunk mit „549 EUR“ gefunden wird.
    Rückgabe absteigend nach Anzahl getroffener Atome (bester Beleg zuerst).
    """
    if not vals:
        return []
    atoms = {a for v in vals for a in re.split(r"[\s/,;·|]+", v) if a}
    if not atoms:
        return []
    hits = []
    for cid, bd in in_rows(c, "select rowid, body from t where rowid in ({q})", chunk_ids(c, path)):
        n = sum(1 for a in atoms if a in bd)
        if n:
            hits.append((n, cid))
    hits.sort(key=lambda x: -x[0])
    return [cid for _, cid in hits]


def coverage_grade(c, cfg, q: str) -> dict:
    """Deterministische Coverage-Note (Analog zu Auto Ontologys `check_answerable`).

    Ein signifikanter Query-Token gilt als „gedeckt“, wenn er in mindestens einem
    Chunk zusammen mit einem anderen signifikanten Token vorkommt (Ko-Lokation).
    Nahe-am-Thema-Fragen („Safe Zones für Pinterest“) treffen die Begriffe nur
    verstreut — `uncovered` nennt den isolierten Begriff, `term_coverage` ist < 1.
    Kein Modell, nur FTS5.
    """
    r = cfg["rank"]
    toks = tokens(q)
    if not toks:
        return {"term_coverage": 1.0, "uncovered": [], "uncovered_hint": {}}
    chunks_of: dict[str, set[int]] = {}
    hint: dict[str, str] = {}
    for t in toks:
        fq_t = f'"{t[:-2]}"*' if (r["stem_prefix"] and len(t) >= 7) else f'"{t}"'
        try:
            ids = [cid for (cid,) in c.execute("select rowid from t where t match ? limit 60", (fq_t,)).fetchall()]
        except Exception:
            ids = []
        chunks_of[t] = set(ids)
        if ids:
            hint[t] = next((p for (p,) in c.execute("select path from chunks where cid=?", (ids[0],))), "")
    if len(toks) == 1:
        t = toks[0]
        return {"term_coverage": 1.0 if chunks_of[t] else 0.0,
                "uncovered": [] if chunks_of[t] else [t],
                "uncovered_hint": {t: hint.get(t, "")} if not chunks_of[t] else {}}
    covered, uncovered = [], []
    for t in toks:
        if any(chunks_of[t] & chunks_of[o] for o in toks if o != t):
            covered.append(t)
        else:
            uncovered.append(t)
    return {"term_coverage": round(len(covered) / len(toks), 3),
            "uncovered": uncovered,
            "uncovered_hint": {t: hint.get(t, "") for t in uncovered}}


def _successor_in(s: str, paths: list[str]) -> bool:
    """Steht die Nachfolgerin (Wert von superseded_by) unter den Treffern (F14)? Das Register nennt den Pfad,
    Frontmatter meist nur den Dateinamen (Demo-Korpus: `superseded_by: preise_aktuell.md` bei
    `doku/preise_aktuell.md`): Ein nackter Name passt auf den Dateinamen, ein Pfad auf den Pfad."""
    s = src_norm(s)
    return s in paths if "/" in s else any(os.path.basename(p) == s for p in paths)


def search(c, cfg, q: str, k=5, *, graph=True, dense=None, filename=True, decision=None) -> dict:
    r = cfg["rank"]
    dense = cfg["embedding"]["enabled"] if dense is None else dense
    decision = cfg["decision"]["enabled"] if decision is None else decision
    lists, why = [], defaultdict(list)
    reg = cfg.get("_authority") or {}
    unr = unreadable_entries(c)
    if unr:   # ein Teil des Index ist von unbekannter Frische — vor den Register-Hinweisen, weil es jede Antwort betrifft
        why["_warn"].append(f"{len(unr)} Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand "
                            "(wikitila.py status für Details)")
    # ADR-019 (SB-2): Index-Format, Options-Fingerabdruck und optionales Index-Alter in search() melden,
    # damit nach einem Upgrade oder Optionen-Wechsel kein stiller Drift entsteht.
    fmt = index_format(c)
    if fmt is not None and fmt != INDEX_FORMAT:
        why["_warn"].append(f"Indexformat {fmt} ist veraltet (aktuell {INDEX_FORMAT}) — `wikitila.py build` ausführen")
    else:
        opt_diff = optionen_geaendert(c, cfg)
        if opt_diff:
            why["_warn"].append(f"Index-Optionen seit dem letzten Build geändert ({', '.join(opt_diff)}) — `wikitila.py build` ausführen")
    warn_h = int((cfg.get("index") or {}).get("warn_stale_hours") or 0)
    if warn_h > 0:
        row_b = c.execute("select v from meta where k='built'").fetchone()
        if row_b and row_b[0]:
            try:
                age_h = (datetime.now() - datetime.strptime(row_b[0], "%Y-%m-%dT%H:%M:%S")).total_seconds() / 3600.0
                if age_h > warn_h:
                    why["_warn"].append(f"Index ist {int(age_h)} Stunden alt (Stand {row_b[0]}) — `wikitila.py check` oder `build` prüfen")
            except ValueError:
                pass
    why["_warn"].extend(reg.get("warnings", []))
    auth_events: list[str] = []   # für den Trace: welche Register-Regeln gezogen haben
    fq = fts_query(q, r["stem_prefix"])
    bm = []
    bm25_top = None
    if fq:
        bm_rows = bm25_fenster(c, q, r["stem_prefix"])
        bm = [x[0] for x in bm_rows]
        bm25_top = bm_rows[0][1] if bm_rows else None
    lists.append(bm)
    if dense:
        try:
            dl = dense_list(c, cfg, q)
            if dl:
                lists.append(dl)
        except Exception as e:  # Ollama weg: BM25 trägt weiter
            why["_warn"].append(f"Embedding aus: {str(e)[:60]}")
    cand_ids = {cid for lst in lists for cid in lst}
    cpath = dict(in_rows(c, "select cid, path from chunks where cid in ({q})", cand_ids))
    lists = [[cid for cid in lst if cid in cpath] for lst in lists]
    sc = file_scores(lists, cpath, r["rrf_k"], r["chunks_per_file"])
    best_chunk = {}
    best_chunks = {}
    for lst in lists:
        for cid in lst:
            p = cpath[cid]
            best_chunk.setdefault(p, cid)
            if p not in best_chunks:
                best_chunks[p] = []
            if cid not in best_chunks[p] and len(best_chunks[p]) < 3:
                best_chunks[p].append(cid)
    for p in sc:
        why[p].append("Text")
    if filename:
        tk = tokens(q)
        for p in list(sc):
            hit = sum(1 for t in tk if t in os.path.basename(p).lower())
            if hit:
                sc[p] += r["filename_boost"] * hit; why[p].append("Dateiname")
    if graph:
        top = sorted(sc.items(), key=lambda x: -x[1])[: r["graph_top"]]
        add = defaultdict(float)
        for p, s in top:
            for (b,) in c.execute("select b from links where a=?", (p,)):
                add[b] += r["graph_weight"] * s; why[b].append(f"verlinkt mit {os.path.basename(p)}")
            for ent, lab, n in c.execute("select entity, label, n from ent where doc=?", (p,)):
                wgt = 1 / math.log(2 + n)
                for (d2,) in c.execute("select doc from ent where entity=? and doc!=?", (ent, p)):
                    lab_out = ausgabe_maskierung(cfg)(lab)   # F2: Entitäts-Labels aus dem Graph
                    add[d2] += r["graph_weight"] * s * wgt; why[d2].append(f"teilt '{lab_out}'")
        for b, a in add.items():
            sc[b] = sc.get(b, 0) + a
    need = set(sc) | set(reg.get("meta", {})) | set(reg.get("superseded_by", {})) | set(reg.get("superseded_by", {}).values())
    meta = {p: (t, st, sb, sm) for p, t, st, sb, sm in
            in_rows(c, "select path, title, status, superseded_by, summary from files where path in ({q})", need)}
    penalized = set()   # F11: Abwertungsfaktor höchstens einmal je Datei
    for p in list(sc):
        if p in meta and (meta[p][2] or meta[p][1].lower() == "superseded"):
            sc[p] *= r["superseded_factor"]; penalized.add(p)
    if reg:
        sbb = reg.get("superseded_by", {})
        for old, new in sbb.items():
            if old in sc and new in meta:
                sc[new] = max(sc.get(new, 0.0), sc[old] * 1.05)
                why[new].append(f"kanonisch (löst {os.path.basename(old)} ab)")
                auth_events.append(f"Register: {os.path.basename(new)} löst {os.path.basename(old)} ab")
                if new not in best_chunks:
                    vals = reg.get("meta", {}).get(new, {}).get("value") or []
                    if vals:
                        picked = [cid for (cid, bd) in in_rows(c, "select rowid, body from t where rowid in ({q})", chunk_ids(c, new))
                                  if any(v in bd for v in vals)]
                        if picked:
                            best_chunks[new] = picked[:3]
                    if new not in best_chunks and fq:
                        for (cid,) in c.execute("select rowid from t where t match ? and rowid in "
                                                "(select cid from chunks where path=?) order by bm25(t, 6.0, 3.0, 1.0) limit 3", (fq, new)):
                            best_chunks.setdefault(new, []).append(cid)
            if old in sc:
                if old not in penalized:
                    sc[old] *= r["superseded_factor"]; penalized.add(old)
                why[old].append(f"überholt durch {os.path.basename(new)}")
        # Register als Thema→kanonisch-Karte: Trifft die Frage ein Register-Thema, die kanonische Datei hochziehen.
        # ADR-014: Treffer ist ein Wort (Token) aus id, scope oder aliases — kein Teilstring, kein Freitext aus note.
        # Ein Treffer hebt auch ohne Texttreffer: Das ist die vom Owner bestätigte Zuordnung Thema → Datei.
        # Der Trace nennt den auslösenden Alias, damit die Einordnung prüfbar bleibt.
        qtoks = tokens(q)
        qs = set(qtoks)
        alte_regel = (cfg.get("authority") or {}).get("alias_match", "wort") == "teilstring"
        for canon, m in reg.get("meta", {}).items():
            if canon not in meta:
                continue
            if alte_regel:
                alias = m.get("alias") or ""
                treffer = [t for t in qtoks if t in alias]
            else:
                treffer = [t for t in qtoks if t in (m.get("alias_woerter") or frozenset())]
                treffer += [" ".join(g) for g in m.get("alias_gruppen") or [] if all(w in qs for w in g)]
            if treffer:
                # confirmed (Owner-Segen) hebt auf RRF-Spitzenniveau; unconfirmed bleibt einordnender Bodenwert
                floor = r["confirmed_boost"] if m.get("confirmed") else 0.015
                sc[canon] = max(sc.get(canon, 0.0), floor)
                why[canon].append("kanonisch (Thema im Register)")
                auth_events.append(f"Register-Thema: {os.path.basename(canon)} (Alias: {', '.join(dict.fromkeys(treffer))[:80]})")
                if canon not in best_chunks:
                    vals = m.get("value") or []
                    if vals:
                        picked = [cid for (cid, bd) in in_rows(c, "select rowid, body from t where rowid in ({q})", chunk_ids(c, canon))
                                  if any(v in bd for v in vals)]
                        if picked:
                            best_chunks[canon] = picked[:3]
                    if canon not in best_chunks and fq:
                        for (cid,) in c.execute("select rowid from t where t match ? and rowid in "
                                                "(select cid from chunks where path=?) order by bm25(t, 6.0, 3.0, 1.0) limit 3", (fq, canon)):
                            best_chunks.setdefault(canon, []).append(cid)
    ranked = sorted(sc.items(), key=lambda x: -x[1])
    note = None
    if decision and (cfg["decision"]["backend"] == "systemone" or cfg["decision"]["model"]) and ranked:
        kk = cfg["decision"]["top_k"]
        head = ranked[:kk]
        cands = []
        for p, _ in head:
            cid = best_chunk.get(p)
            row = c.execute("select head, body from t where rowid=?", (cid,)).fetchone() if cid else None
            if not row:
                ids = chunk_ids(c, p)[:1]
                row = (c.execute("select head, body from t where rowid=?", (ids[0],)).fetchone() if ids else None) or ("", "")
            cands.append((p + " / " + row[0], ausgabe_maskierung(cfg)(row[1])))
        try:
            ds = (decide_systemone if cfg["decision"]["backend"] == "systemone" else decide)(cfg, q, cands)
            order_d = sorted(range(len(head)), key=lambda i: -ds[i])
            rr = {i: 1 / (r["rrf_k"] + o + 1) for o, i in enumerate(order_d)}
            merged = sorted(range(len(head)), key=lambda i: -(1 / (r["rrf_k"] + i + 1) + rr[i]))
            ranked = [head[i] for i in merged] + ranked[kk:]
            note = "Decision-Modell angewendet"
        except Exception as e:
            note = f"Decision-Modell Rückfall: {str(e)[:60]}"
    widen = int(r.get("passage_widen", 0) or 0)
    out = []
    roh_texte_von, roh_titel = {}, {}   # unmaskierter Text je Datei, nur für die Term-Diagnose unten
    for p, s in ranked[:k]:
        rm = reg.get("meta", {}).get(p, {}) if reg else {}
        vals = rm.get("value") or []
        cids = _chunks_with_values(c, p, vals) if vals else []   # Wert-Chunks zuerst (Passagen-Präsenz)
        if not cids:
            cids = best_chunks.get(p, [])
        if not cids:
            cids = chunk_ids(c, p)[:1]
        primary_cid = cids[0] if cids else None
        matched_set = set(cids)
        if widen > 0 and cids:
            # AO-2 (auto-ontology _windows): ±widen Nachbar-Chunks derselben Datei überlappungsfrei verschmelzen
            # und in Dokumentreihenfolge (cid aufsteigend) liefern; Nachbarn tragen context=True.
            all_ids = chunk_ids(c, p)
            pos = {cid: idx for idx, cid in enumerate(all_ids)}
            spans = []
            for cid in sorted(matched_set, key=lambda x: pos.get(x, 0)):
                if cid not in pos:
                    continue
                lo, hi = max(0, pos[cid] - widen), min(len(all_ids) - 1, pos[cid] + widen)
                if spans and lo <= spans[-1][1] + 1:
                    spans[-1] = (spans[-1][0], max(spans[-1][1], hi))
                else:
                    spans.append((lo, hi))
            ordered_cids = [all_ids[idx] for lo, hi in spans for idx in range(lo, hi + 1)]
        else:
            # Vorgabe (widen=0): bester Treffer bleibt passages[0] (Vertrag mit heading/snippet),
            # weitere Passagen erscheinen in Dokumentreihenfolge (cid aufsteigend).
            ordered_cids = ([primary_cid] + sorted(x for x in cids[1:])) if primary_cid is not None else []
        rows = []
        for cid in ordered_cids:
            row = c.execute("select head, body from t where rowid=?", (cid,)).fetchone()
            if row:
                rows.append((cid, row[0], row[1]))
        if not rows:
            rows = [(None, "", "")]
        mk = ausgabe_maskierung(cfg)   # F2: alle Textfelder der Ausgabe, nicht nur body; Kontakte nur per Opt-in (ADR-016)
        passages = []
        primary_passage = None
        roh_texte = []
        for cid, head, body in rows:
            body = re.sub(r"\s+", " ", body).strip()
            roh_texte.append((head + " " + body).lower())   # unmaskiert, nur für die Term-Diagnose unten
            entry = {"heading": mk(head), "body": mk(body)}
            if widen > 0 and cid not in matched_set:
                entry["context"] = True
            passages.append(entry)
            if cid == primary_cid and primary_passage is None:
                primary_passage = entry
        lead = primary_passage or passages[0]
        snippet = EX.cut_at_boundary(lead["body"], 260)[0]
        today = time.strftime("%Y-%m-%d")
        stale = isinstance(rm.get("stale_after"), str) and rm["stale_after"] < today
        unverified = bool(rm) and (not rm.get("confirmed") or rm.get("status") in ("proposed", "draft"))
        sup_by = reg.get("superseded_by", {}).get(p) or meta.get(p, ("", "", ""))[2]
        out.append({"path": p, "score": round(s, 5), "title": mk(meta.get(p, ("",))[0]), "heading": lead["heading"],
                    "snippet": snippet, "passages": passages,
                    "why": list(dict.fromkeys(why[p]))[:4],   # Labels schon beim Erzeugen maskiert; Dateinamen bleiben lesbar
                    "superseded_by": sup_by or None,
                    "canonical": bool(rm.get("authority") == "canonical"),
                    "authority": mk(rm.get("authority")) if rm.get("authority") else None,
                    "verified_at": rm.get("verified_at"),
                    "stale": stale, "unverified": unverified})
        roh_texte_von[p], roh_titel[p] = roh_texte, str(meta.get(p, ("",))[0]).lower()
    # Auflösung sichtbar machen (F14): `widersprüchlich` heißt „eine abgelöste Quelle ist im Ergebnis“, nicht
    # „unerklärter Widerspruch“. Aufgelöst ist sie nur, wenn jede abgelöste Datei ihre Nachfolgerin ebenfalls
    # unter den Treffern hat — das ist ein Zusatzfeld, die Antwortstatus-Logik bleibt unverändert.
    sup = [(h["path"], h["superseded_by"]) for h in out if h.get("superseded_by")]
    hit_paths = [h["path"] for h in out]
    resolved = bool(sup) and all(_successor_in(s, hit_paths) for _, s in sup)
    # --- Antwort-Tor (modellfrei): vier Antwortstatus + Signale ---
    toks = tokens(q)
    matched = set()
    for t in toks:
        fq_t = f'"{t[:-2]}"*' if (r["stem_prefix"] and len(t) >= 7) else f'"{t}"'
        try:
            if c.execute("select 1 from t where t match ? limit 1", (fq_t,)).fetchone():
                matched.add(t)
        except Exception:
            pass
    unmatched = [t for t in toks if t not in matched]
    top1_missing = []
    if out:
        # Gegen den unmaskierten Text geprüft: Ein maskierter Begriff steht im Ergebnis, auch wenn die Fundstelle
        # ihn nicht zeigt — sonst meldete die Diagnose „fehlt“ für jede Telefonnummer und jeden Schlüssel.
        t1 = " ".join([roh_titel.get(out[0]["path"], "")] + roh_texte_von.get(out[0]["path"], []))
        top1_missing = [t for t in toks if t in matched and t not in t1]
    cov = coverage_grade(c, cfg, q)
    # ADR-008 (Opt-in, abstain_min_len 0 = aus): Ein im Index unbekannter Begriff, lang genug, plus geringe
    # Term-Abdeckung heißt, die Frage ist nicht beantwortbar. Die OR-Abfrage liefert sonst zu fast jeder
    # Frage einen Treffer und damit `belegt`. Die Ergebnisse bleiben sichtbar; die Ablösungsprüfung kommt danach.
    fremd = next((t for t in unmatched if len(t) >= r["abstain_min_len"]), None) if r["abstain_min_len"] else None
    gate_reason = ""
    if not ranked:
        answer_status = "nicht_belegt"; gate_reason = "keine Treffer"
    elif fremd and cov["term_coverage"] < r["abstain_max_coverage"]:
        answer_status = "nicht_belegt"
        gate_reason = f"unbekannter Begriff im Index ({fremd}), Term-Abdeckung {cov['term_coverage']:.2f}"
    elif any(h.get("superseded_by") for h in out):
        answer_status = "widersprüchlich"; gate_reason = "abgelöste Quelle im Ergebnis (Auflösung sichtbar)"
    elif out and out[0].get("unverified"):
        answer_status = "belegt_gueltigkeit_unbestaetigt"; gate_reason = "Top-1-Gültigkeit nicht bestätigt"
    elif out and out[0].get("stale"):
        answer_status = "belegt_gueltigkeit_unbestaetigt"; gate_reason = "Top-1-Quelle veraltet (stale_after überschritten)"
    else:
        answer_status = "belegt"; gate_reason = "Top-1 belegt"
    if unmatched:
        why["_warn"].append("Begriffe ohne Treffer im Repository: " + ", ".join(unmatched))
    if top1_missing:
        why["_warn"].append("Begriffe nicht im Top-1-Ergebnis: " + ", ".join(top1_missing))
    if cov["uncovered"]:
        why["_warn"].append("Begriffe ohne ko-lokalen Beleg: " + ", ".join(cov["uncovered"]))
    trace = {"query_tokens": toks, "authority": auth_events, "gate": gate_reason}
    return {"results": out, "note": note, "warnings": why.get("_warn", []),
            "answer_status": answer_status, "unmatched_terms": unmatched,
            "top1_missing_terms": top1_missing, "term_coverage": cov["term_coverage"],
            "uncovered": cov["uncovered"], "uncovered_hint": cov["uncovered_hint"],
            "trace": trace, "bm25_top": bm25_top,
            "superseded_in_results": [p for p, _ in sup],   # in Trefferreihenfolge
            "resolved_by_authority": resolved}


def require_index(root, cfg) -> sqlite3.Connection:
    """Index für Lesebefehle: fehlt er oder ist er leer, Fehler statt scheinbarem 'nicht_belegt' (F6)."""
    c = connect(root, cfg, create=False)
    if c.execute("select count(*) from files").fetchone()[0] == 0:
        c.close()
        raise WikitilaError(f"Index ist leer — zuerst `wikitila.py --root {root} build` ausführen "
                            "(oder include_ext/Ignore-Muster prüfen).")
    return c


def require_query(q: str) -> None:
    """Eine Frage ohne Suchbegriff ist ein Bedienfehler (Exit 2), kein Antwortstatus (ADR-003)."""
    if not tokens(q):
        raise WikitilaError("Frage enthält keinen Suchbegriff (leer oder nur Stoppwörter)")


def cmd_search(root, cfg, a):
    if getattr(a, "refresh", False):
        if getattr(a, "json", False):
            with contextlib.redirect_stdout(sys.stderr):
                cmd_build(root, cfg, argparse.Namespace(json=False))
        else:
            cmd_build(root, cfg, argparse.Namespace(json=False))
    with contextlib.closing(require_index(root, cfg)) as c:
        require_query(a.query)
        t0 = time.time()
        res = search(c, cfg, a.query, a.k)
    dt = (time.time() - t0) * 1000
    if a.json:
        print(json.dumps({**res, "ms": round(dt)}, ensure_ascii=False, indent=1)); return
    for i, h in enumerate(res["results"], 1):
        flags = []
        if h.get("superseded_by"):
            flags.append(f"überholt durch {h['superseded_by']}")
        if h.get("canonical"):
            flags.append("kanonisch")
        if h.get("stale"):
            flags.append("veraltet")
        if h.get("unverified"):
            flags.append("Gültigkeit nicht bestätigt")
        flag = f"  [{' | '.join(flags)}]" if flags else ""
        print(f"{i}. {h['path']}{flag}\n   {h['title']} > {h['heading']}\n   {h['snippet']}\n   ({', '.join(h['why'])})")
    paths = [h["path"] for h in res["results"]]   # Auflösung je abgelöster Datei (F14), höchstens drei Zeilen
    for h in [h for h in res["results"] if h.get("superseded_by")][:3]:
        aufgeloest = "Nachfolgerin im Ergebnis" if _successor_in(h["superseded_by"], paths) else "Nachfolgerin nicht im Ergebnis"
        print(f"Auflösung: {h['path']} → {h['superseded_by']} ({aufgeloest})")
    for w in res["warnings"] + ([res["note"]] if res["note"] else []):
        print("Hinweis:", w)
    if res.get("uncovered"):
        print(f"Term-Abdeckung: {res['term_coverage']:.2f} (ohne ko-lokalen Beleg: {', '.join(res['uncovered'])})")
    extra = f" (bm25_top {res['bm25_top']:.2f})" if res.get("bm25_top") is not None else ""
    print(f"Antwortstatus: {res.get('answer_status')}{extra}")
    print(f"{dt:.0f} ms")


def cmd_coverage(root, cfg, a):
    """Pre-Flight: wie gut deckt der Index die Frage ab (ohne Ranking). Analog zu `check_answerable`."""
    with contextlib.closing(require_index(root, cfg)) as c:
        require_query(a.query)
        t0 = time.time()
        cov = coverage_grade(c, cfg, a.query)
    dt = (time.time() - t0) * 1000
    if a.json:
        print(json.dumps({**cov, "ms": round(dt)}, ensure_ascii=False, indent=1)); return
    print(f"Frage: {a.query}")
    print(f"Term-Abdeckung: {cov['term_coverage']:.2f}")
    if cov.get("uncovered"):
        print("Ohne ko-lokalen Beleg:")
        for t in cov["uncovered"]:
            hint = cov.get("uncovered_hint", {}).get(t, "")
            print(f"  - {t}" + (f"  (nur in {hint})" if hint else "  (kein Treffer)"))
    print(f"{dt:.0f} ms")


# ---------- Embedding (optional) ----------
def cmd_embed(root, cfg, a=None):
    try:
        import numpy as np
    except ImportError:
        raise WikitilaError("embed braucht numpy (`pip install numpy`). Embedding ist optional, die Suche läuft ohne.")
    allow_cloud = bool(getattr(a, "allow_cloud", False))
    with contextlib.closing(require_index(root, cfg)) as c:
        _embed(c, cfg, np, root=root, allow_cloud=allow_cloud)


def _embed(c, cfg, np, *, root: Path | None = None, allow_cloud: bool = False):
    is_cloud = pruefe_cloud_freigabe(cfg["embedding"]["url"], cfg, "Embedding", allow_cloud=allow_cloud)
    rows = c.execute("select rowid, title, head, body, path from t").fetchall()
    have = {h for (h,) in c.execute("select h from emb")}
    local_only_cache: dict[str, bool] = {}
    skipped_local = 0
    todo = []
    for cid, t, h, b, path in rows:
        if is_cloud:
            if path not in local_only_cache:
                fm = {}
                if root is not None and path.lower().endswith(LINT_EXT):
                    raw, _ = read_source(root, path)
                    if raw:
                        fm, _ = parse_doc(raw)
                local_only_cache[path] = ist_local_only(path, fm, cfg)
            if local_only_cache[path]:
                skipped_local += 1
                continue
        txt = (t + " | " + h + "\n" + b)[:900]
        hh = hashlib.sha1(txt.encode()).hexdigest()
        if hh not in have:
            todo.append((cid, hh, txt))
    t0 = time.time()
    for i in range(0, len(todo), 32):
        batch = todo[i:i + 32]
        vs = np.array(embed_texts(cfg, [x[2] for x in batch], allow_cloud=allow_cloud), dtype="float32")
        norm = np.linalg.norm(vs, axis=1, keepdims=True)
        vs /= np.where(norm == 0, 1, norm)   # Nullvektor nicht durch 0 teilen
        for (cid, hh, _), v in zip(batch, vs):
            c.execute("insert or replace into emb values (?,?,?)", (cid, hh, v.tobytes()))
        c.commit()
    c.execute("delete from emb where cid not in (select rowid from t)")
    c.commit()
    extra = f", {skipped_local} local_only übersprungen" if skipped_local else ""
    print(f"Vektoren: {len(todo)} neu, {len(rows)} gesamt{extra}, {time.time()-t0:.0f}s, Modell {cfg['embedding']['model']}")


# ---------- Messung ----------
def jsonl_cases(path: str, required: dict) -> list[tuple[int, dict]]:
    """Liest ein Golden Set/einen Katalog (JSON Lines) als (Zeilennummer, Fall). required: {schlüssel: typ}.
    Fehler mit Zeilennummer; leerer Inhalt und `//`-Kommentare übersprungen."""
    p = Path(path)
    if not p.is_file():
        raise WikitilaError(f"Datei nicht gefunden: {path}")
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise WikitilaError(f"Datei unlesbar: {path}: {e}")
    out = []
    for i, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("//"):
            continue
        try:
            g = json.loads(line)
        except ValueError as e:
            raise WikitilaError(f"{path}:{i}: kein gültiges JSON ({e})")
        if not isinstance(g, dict):
            raise WikitilaError(f"{path}:{i}: erwartet ein JSON-Objekt je Zeile")
        for key, typ in required.items():
            if not isinstance(g.get(key), typ):
                raise WikitilaError(f"{path}:{i}: Feld '{key}' fehlt oder hat den falschen Typ "
                                    f"(erwartet {typ.__name__})")
        out.append((i, g))
    if not out:
        raise WikitilaError(f"{path} enthält keine Fälle.")
    return out


def load_jsonl(path: str, required: dict) -> list[dict]:
    """Fälle eines Golden Sets/eines Katalogs ohne Zeilennummern (siehe jsonl_cases)."""
    return [g for _, g in jsonl_cases(path, required)]


def require_case_terms(cases: list[tuple[int, dict]], path: str) -> None:
    """Ein Fall ohne Suchbegriff wäre `nicht_belegt` mit Exit 0 — ein Bedienfehler als Antwortstatus.
    Meldet Datei, Zeile und die erste betroffte Frage."""
    ln, g = next(((ln, g) for ln, g in cases if not tokens(g["q"])), (0, None))
    if g is not None:
        raise WikitilaError(f"{path}:{ln}: Fall ({g['q'][:40]!r}) enthält keinen Suchbegriff (leer oder nur Stoppwörter)")


def pct(values: list[float], p: float) -> float:
    """Perzentil nach Nearest-Rank (gleiche Definition wie validate_catalog.py)."""
    sl = sorted(values)
    return sl[max(0, math.ceil(len(sl) * p) - 1)] if sl else 0.0


def cmd_eval(root, cfg, a):
    cases = jsonl_cases(a.golden, {"q": str, "expect": list})
    with contextlib.closing(require_index(root, cfg)) as c:
        _eval(c, cfg, a, cases)


def _eval(c, cfg, a, cases):
    alle = [g for _, g in cases]
    gold = [g for g in alle if g["expect"]]   # Negativfälle (expect leer) misst validate_catalog.py, nicht eval
    if not gold:
        raise WikitilaError(f"Golden Set {a.golden} enthält keine Fälle mit erwarteter Datei (expect).")
    require_case_terms(cases, a.golden)   # erst nach der `expect`-Prüfung: ganz ohne messbare Fälle ist der grundlegendere Fehler
    skipped = len(alle) - len(gold)
    variants = {"BM25": dict(graph=False, dense=False, filename=False, decision=False),
                "BM25 + Dateiname": dict(graph=False, dense=False, filename=True, decision=False),
                "BM25 + Dateiname + Graph": dict(graph=True, dense=False, filename=True, decision=False)}
    has_emb = c.execute("select count(*) from emb").fetchone()[0] > 0
    if has_emb:
        variants["+ Embedding"] = dict(graph=True, dense=True, filename=True, decision=False)
    if cfg["decision"]["model"] or cfg["decision"]["backend"] == "systemone":
        variants["+ Decision-Modell"] = dict(graph=True, dense=has_emb, filename=True, decision=True)
    if not a.variants:
        variants = {"Konfiguration": dict()}
    for name, kw in variants.items():
        ranks, lat = [], []
        for g in gold:
            t0 = time.time()
            res = search(c, cfg, g["q"], 10, **kw)
            lat.append(time.time() - t0)
            exp = set(g["expect"])
            rk = next((i + 1 for i, h in enumerate(res["results"]) if h["path"] in exp), None)
            ranks.append(rk)
        n = len(ranks)
        rec = lambda k: sum(1 for x in ranks if x and x <= k) / n
        mrr = sum(1 / x for x in ranks if x) / n
        print(f"{name:28s} R@1 {rec(1):.2f} R@3 {rec(3):.2f} R@5 {rec(5):.2f} R@10 {rec(10):.2f} MRR {mrr:.3f} "
              f"p50 {pct(lat, 0.5)*1000:.0f}ms p95 {pct(lat, 0.95)*1000:.0f}ms (n={n}"
              + (f", {skipped} ohne expect übersprungen" if skipped else "") + ")")
        if a.misses:
            for g, x in zip(gold, ranks):
                if not x:
                    print("   verfehlt:", g["q"][:90])


def cmd_status(root, cfg, a=None):
    with contextlib.closing(connect(root, cfg, create=False)) as c:
        q = lambda s: c.execute(s).fetchone()[0]
        built = c.execute("select v from meta where k='built'").fetchone()
        built = built[0] if built else None
        fmt = index_format(c)
        g_hints, g_nums = graph_hints(c, cfg, root)   # nach den Index-Hinweisen: derselbe Bestand, dieselbe Sicht
        hints = list(cfg["_authority"].get("warnings", [])) + index_hints(c, cfg) + g_hints
        if getattr(a, "json", False):
            # JSON-Regel: auf stdout nur das Objekt; Register-Warnungen und Index-Hinweise stehen in `hints`
            print(json.dumps({"version": __version__, "index_format": fmt, "format_current": fmt == INDEX_FORMAT,
                              "built": built, "files": q("select count(*) from files"), "chunks": q("select count(*) from t"),
                              "link_edges": q("select count(*) from links") // 2,
                              "entity_assignments": q("select count(*) from ent"), "vectors": q("select count(*) from emb"),
                              "hints": hints, "graph": g_nums, "options_changed": list(optionen_geaendert(c, cfg))},
                             ensure_ascii=False, indent=1))
            return
        print(f"Dateien {q('select count(*) from files')}, Abschnitte {q('select count(*) from t')}, "
              f"Link-Kanten {q('select count(*) from links')//2}, Entitäts-Zuordnungen {q('select count(*) from ent')}, "
              f"Vektoren {q('select count(*) from emb')}, Stand {built or '-'}")
    print("Embedding:", "an" if cfg["embedding"]["enabled"] else "aus", "| Decision-Modell:",
          cfg["decision"]["model"] if cfg["decision"]["enabled"] else "aus")
    for w in hints:
        print("Hinweis:", w)


def index_hints(c, cfg) -> list[str]:
    """Hinweise zum Indexzustand: veraltetes Format, beim letzten Build nicht Lesbares,
    Register-Pfade ohne Datei im Index."""
    out = []
    fmt = index_format(c)
    if fmt != INDEX_FORMAT:
        out.append(f"Indexformat {fmt or 'alt'} ist veraltet (aktuell {INDEX_FORMAT}) — `build` baut ihn vollständig neu")
    for k, t in optionen_geaendert(c, cfg).items():
        out.append(f"Index-Optionen weichen ab ({k}: {t}) — `build` baut ihn vollständig neu")
    unr = unreadable_entries(c)
    if unr:
        out.append("Beim letzten Build nicht lesbar (letzter Indexstand): " + ", ".join(unr[:5])
                   + (", …" if len(unr) > 5 else ""))
    unex = unextractable_entries(c)
    if unex:
        pdf_miss = sorted(p for p, v in unex.items() if v.get("reason") == "fehlendes_paket")
        sonst = sorted((p, v.get("reason", "")) for p, v in unex.items() if v.get("reason") != "fehlendes_paket")
        if pdf_miss:
            out.append(f"{len(pdf_miss)} PDF-Datei(en) ohne Extraktor (pypdf nicht installiert: `pip install pypdf`): "
                       + ", ".join(pdf_miss[:5]) + (", …" if len(pdf_miss) > 5 else ""))
        if sonst:
            out.append(f"{len(sonst)} Datei(en) nicht extrahierbar: "
                       + ", ".join(f"{p} ({r})" for p, r in sonst[:5]) + (", …" if len(sonst) > 5 else ""))
    reg = cfg.get("_authority") or {}
    paths = {p for (p,) in c.execute("select path from files")}
    regp = set(reg.get("meta", {})) | set(reg.get("superseded_by", {}))
    missing = sorted(p for p in regp if p not in paths)
    for p in missing[:10]:
        out.append(f"Register-Pfad nicht im Index (Tippfehler, verschoben oder ignoriert?): {p}")
    if len(missing) > 10:
        out.append(f"… und {len(missing) - 10} weitere Register-Pfade nicht im Index")
    return out


def graph_hints(c, cfg, root: Path) -> tuple[list[str], dict]:
    """Diagnose des Graphen gegen den Index (ADR-010): was `build` aus graph.json zuordnen konnte — und wo
    der Graph nichts beiträgt. Unter Windows waren es 55 statt 3.808 Zuordnungen, und nichts hat es gemeldet.

    Rückgabe (Hinweise, Zahlen). Die Zahlen stehen in `status --json` unter `graph`:
    present, documents (Dokument-Knoten), entity_edges (Dokument–Entität-Kanten, gleich gezählt wie in build),
    resolved_entity_edges (davon mit indexierter Datei), only_index (indexierte Dateien ohne Dokument-Knoten),
    only_graph (Dokument-Knoten ohne Index-Datei). Ohne graph.json alles 0 und kein Hinweis. Ist die Datei
    unlesbar, ein Hinweis (derselbe wie in build) und die Zahlen null: „0“ wäre eine Aussage, die niemand prüfte.
    Beispiele sind Pfade wie die Register-Hinweise — unmaskiert, sonst machte die 40-Zeichen-Regel sie unlesbar;
    nur der Rückfall auf ein Knoten-Label geht durch die Maskierung.
    """
    zero = {"present": False, "documents": 0, "entity_edges": 0, "resolved_entity_edges": 0,
            "only_index": 0, "only_graph": 0}
    g, err = _read_graph(root, cfg)
    if g is None:
        if err:
            return [err], {**zero, "present": True, **{k: None for k in zero if k != "present"}}
        return [], zero
    paths = {p for (p,) in c.execute("select path from files")}
    nodes, edges = _graph_parts(g)
    docs = {i: src_norm(n.get("source_file")) for i, n in nodes.items() if n.get("file_type") == "document"}
    nums = {**zero, "present": True, "documents": len(docs)}
    lost = set()   # Dokument-Knoten mit Entitäts-Kanten, deren Pfad zu keiner indexierten Datei passt
    for e in edges:
        pair = _doc_entity(nodes.get(e.get("source")), nodes.get(e.get("target")))
        if not pair:
            continue
        nums["entity_edges"] += 1
        if docs[pair[0]["id"]] in paths:
            nums["resolved_entity_edges"] += 1
        else:
            lost.add(pair[0]["id"])
    only_index = sorted(paths - set(docs.values()))
    only_graph = sorted(p for p in docs.values() if p not in paths)
    nums["only_index"], nums["only_graph"] = len(only_index), len(only_graph)
    out = []
    if lost:
        bsp = sorted(docs[i] or ausgabe_maskierung(cfg)(str(nodes[i].get("label") or i)) for i in lost)[:3]
        out.append(f"Graph: {len(lost)} Dokument-Knoten mit Entitäts-Kanten passen zu keiner indexierten Datei "
                   f"(Pfadformat oder Scope?) — Beispiel: {', '.join(bsp)}")
    if docs and (only_index or only_graph):
        teile = []
        if only_index:
            teile.append(f"{len(only_index)} indexierte Dateien ohne Dokument-Knoten im Graph (noch nicht extrahiert?)")
        if only_graph:
            teile.append(f"{len(only_graph)} Dokument-Knoten ohne Index-Datei (gelöscht, ignoriert oder versteckt?)")
        bsp = (only_index[:2] + only_graph[:2])[:3]   # beide Seiten zeigen, solange der Platz reicht
        out.append(f"Graph und Index weichen ab: {', '.join(teile)} — Beispiele: {', '.join(bsp)}")
    return out, nums


def cmd_manifest(root: Path, cfg: dict, a):
    """Coverage-Report: Was ist auf der Platte, was ist indexiert, was ist warum ausgeschlossen.

    Schreibt `.wikitila/source_manifest.json` und druckt eine Kurzfassung. Scope = include_ext
    (ADR-013: Markdown/Text und Office-Formate); alles andere wird als „nach Typ ausgeschlossen“ geführt.
    """
    from collections import Counter
    db = root / cfg["index"]["db"]
    indexed = []
    unex_index: dict[str, dict] = {}
    if db.exists():
        with contextlib.closing(connect(root, cfg)) as c:
            indexed = [p for (p,) in c.execute("select path from files")]
            unex_index = unextractable_entries(c)
    pats = load_ignore(root, cfg)
    exts = tuple(e.lower() for e in cfg["corpus"]["include_ext"])
    disk = Counter()
    indexed_ext = Counter(Path(p).suffix.lower() or "(none)" for p in indexed)
    excl_type = Counter()
    excl_ignore = Counter()
    excl_hidden = Counter()   # versteckte Dateien und Ordner (ADR-011); ein Ordner zählt einmal
    unex_reason = Counter()   # nicht extrahierbare Dateien im Scope (ADR-013)
    locked_dirs = []   # nicht lesbare Ordner (eigener os.walk hier, derselbe onerror wie walk())
    oversized = unreadable = outside = 0
    for r, dirs, files in os.walk(root, onerror=_on_walk_error(root, locked_dirs)):
        rr = os.path.relpath(r, root).replace(os.sep, "/")
        rr = "" if rr == "." else rr
        keep = [d for d in dirs if not d.startswith(".git") and d != "node_modules" and not ist_junction(os.path.join(r, d))]
        for d in keep:
            if not versteckt_ok(d, cfg) and not ignored((rr + "/" + d).lstrip("/"), pats):
                excl_hidden["(Ordner)"] += 1
        dirs[:] = [d for d in keep if versteckt_ok(d, cfg) and not ignored((rr + "/" + d).lstrip("/"), pats)]
        for n in files:
            rel = (rr + "/" + n).lstrip("/")
            ext = Path(n).suffix.lower() or "(none)"
            if ignored(rel, pats):   # ausdrücklich Ignoriertes war schon vorher draußen: zählt nicht als neu ausgeschlossen
                excl_ignore[ext] += 1
            elif not versteckt_ok(n, cfg):
                excl_hidden[ext] += 1
            else:
                disk[ext] += 1
                if not n.lower().endswith(exts):
                    excl_type[ext] += 1
                elif not inside_root(root, rel):
                    outside += 1   # Symlink aus dem Ordner heraus oder ins Leere (F7)
                else:
                    try:
                        if (root / rel).stat().st_size > _size_limit(rel, cfg):
                            oversized += 1
                        elif rel in unex_index:
                            unex_reason[unex_index[rel].get("reason") or "beschaedigt"] += 1
                        elif not EX.extractor_verfuegbar(ext):
                            unex_reason["fehlendes_paket"] += 1
                    except OSError:
                        unreadable += 1
    unreadable += len(locked_dirs)
    total_disk = sum(disk.values())
    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "root": str(root),
        "scope_include_ext": list(exts),
        "totals": {
            "on_disk": total_disk,
            "indexed": len(indexed),
            "in_scope_on_disk": sum(v for e, v in disk.items() if e in exts),
            "excluded_type": sum(excl_type.values()),
            "excluded_ignore": sum(excl_ignore.values()),
            "excluded_hidden": sum(excl_hidden.values()),
            "oversized_skipped": oversized,
            "oversized_limit_bytes": _size_limit("a.txt", cfg),
            "oversized_binary_limit_bytes": int(cfg["corpus"]["max_binary_bytes"]),
            "symlink_outside_root": outside,
            "unreadable": unreadable,
            "unextractable": sum(unex_reason.values()),
        },
        "indexed_by_ext": dict(sorted(indexed_ext.items())),
        "excluded_type_by_ext": dict(sorted(excl_type.items())),
        "excluded_ignore_by_ext": dict(sorted(excl_ignore.items())),
        "excluded_hidden_by_ext": dict(sorted(excl_hidden.items())),
        "unextractable_by_reason": dict(sorted(unex_reason.items())),
    }
    mf = db.parent / "source_manifest.json"
    mf.parent.mkdir(parents=True, exist_ok=True)
    mf.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    if getattr(a, "json", False):
        print(json.dumps(manifest, ensure_ascii=False, indent=1))   # dasselbe Objekt wie die Datei, statt des Textes
        return
    print(f"Source-Manifest: {total_disk} Dateien auf Disk, {len(indexed)} indexiert "
          f"({', '.join(exts)}), {sum(excl_type.values())} nach Typ ausgeschlossen, "
          f"{sum(excl_ignore.values())} ignoriert, {sum(excl_hidden.values())} versteckt ausgeschlossen, "
          f"{oversized} zu groß übersprungen, {outside} Symlinks außerhalb, {unreadable} unlesbar"
          + (f", {sum(unex_reason.values())} nicht extrahierbar" if unex_reason else ""))
    print("  Indexiert nach Typ:", ", ".join(f"{e} {n}" for e, n in sorted(indexed_ext.items())))
    print("  Ausgeschlossen (Top):", ", ".join(f"{e} {n}" for e, n in excl_type.most_common(8)))
    if unex_reason:
        print("  Nicht extrahierbar:", ", ".join(f"{r} {n}" for r, n in sorted(unex_reason.items())))
    legacy = {e: n for e, n in excl_type.items() if e in EX.LEGACY_OFFICE_EXTS}
    if legacy:
        print("  Hinweis Legacy-Office:", ", ".join(f"{e} {n}" for e, n in sorted(legacy.items())),
              "— alte Binärformate (.doc/.xls/.ppt) in .docx/.xlsx/.pptx oder .odt/.ods/.odp speichern")
    print(f"  Manifest: {mf}")


def cmd_check(root: Path, cfg: dict, a) -> bool:
    """Index-/Quellstand-Abgleich: meldet Drift zwischen Index und Disk, ohne zu bauen.

    Nutzt Rohbyte-Hashing (entpackt keine Office-/PDF-Dateien). Deterministisch nicht extrahierbare
    Dateien (meta.unextractable) mit unverändertem Hash erzeugen keinen Endlos-Drift; sobald sich die
    Datei ändert oder pypdf nachinstalliert wird, gilt das als Drift.
    Rückgabe: True bei Drift, False wenn Index aktuell ist. main() endet bei True mit Exit 1 (ADR-007).
    """
    db = root / cfg["index"]["db"]
    known = {}
    known_unex = {}
    fmt_alt = False
    opt_diff: dict[str, str] = {}
    exists = db.exists()
    if exists:
        with contextlib.closing(connect(root, cfg)) as c:
            known = {p: s for p, s in c.execute("select path, sha from files")}
            known_unex = unextractable_entries(c)
            fmt_alt = bool(known or known_unex) and index_format(c) != INDEX_FORMAT
            opt_diff = optionen_geaendert(c, cfg)   # ADR-015: gleiche Datei, andere Index-Optionen
    seen = {}
    unreadable = []
    for rel in walk(root, cfg, unreadable):
        sha, why = source_fingerprint(root, rel, cfg)
        if sha is None:
            if why == "unlesbar":
                unreadable.append(rel)
            continue
        seen[rel] = sha
    unreadable = sorted(set(unreadable))
    still_unex: list[dict] = []
    new_changed: list[str] = []
    for p, s in sorted(seen.items()):
        if known.get(p) == s:
            continue
        prev_u = known_unex.get(p)
        if prev_u and prev_u.get("sha") == s:
            reason = prev_u.get("reason", "")
            if not (reason == "fehlendes_paket" and EX.extractor_verfuegbar(Path(p).suffix)):
                still_unex.append({"path": p, "reason": reason})
                continue
        new_changed.append(p)
    all_known = {**known, **{p: v.get("sha", "") for p, v in known_unex.items()}}
    present = retained(all_known, set(seen), unreadable)   # wie build: Unlesbares gilt nicht als entfernt
    removed = sorted(p for p in all_known if p not in present)
    drift = bool(new_changed or removed or fmt_alt or unreadable or opt_diff)
    if getattr(a, "json", False):
        print(json.dumps({"drift": drift, "index_exists": exists, "format_outdated": fmt_alt,
                          "counts": {"scope": len(seen), "indexed": len(known), "new_changed": len(new_changed),
                                     "removed": len(removed), "unreadable": len(unreadable)},
                          "new_changed": new_changed, "removed": removed, "unreadable": unreadable,
                          "unextractable": still_unex, "options_changed": list(opt_diff)},
                         ensure_ascii=False, indent=1))
        return drift
    if not exists:
        print(f"  Kein Index unter {db}.")
    if fmt_alt:
        print(f"  Indexformat veraltet (aktuell {INDEX_FORMAT}) — `build` baut den Index vollständig neu.")
    if opt_diff:
        print("  Index-Optionen geändert (" + ", ".join(f"{k}: {t}" for k, t in opt_diff.items())
              + ") — `build` baut den Index vollständig neu.")
    print(f"Quellstand: {len(seen)} Dateien im Scope, Index: {len(known)} Dateien, "
          f"{len(new_changed)} neu/geändert, {len(removed)} entfernt"
          + (f", {len(still_unex)} nicht extrahierbar" if still_unex else ""))
    if drift:
        print("  Drift erkannt — `wikitila.py --root . build` ausführen.")
        for p in new_changed[:8]:
            print(f"    neu/geändert: {p}")
        for p in removed[:8]:
            print(f"    entfernt: {p}")
        if unreadable:
            print(f"  Nicht lesbar: {len(unreadable)} (gesperrt, Cloud-Platzhalter, Rechte?)")
            for p in unreadable[:8]:
                print(f"    nicht lesbar: {p}")
    else:
        print("  OK — Index stimmt mit dem Quellstand überein (kein Drift).")
    return drift


# ---------- Lint (Schreibseite) ----------
LINT_EXT = (".md",)  # nur Markdown trägt Frontmatter; .txt bleibt im Such-Scope, aber außerhalb von lint


def lint_excluded(rel: str, pats: list[str]) -> bool:
    """True, wenn die Datei von lint ausgenommen ist (Muster auf Dateiname oder relativen Pfad,
    ohne Groß-/Kleinschreibung: `*template*` trifft auch `TEMPLATE.md`)."""
    rel_l = rel.lower()
    name = rel_l.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatchcase(name, p.lower()) or fnmatch.fnmatchcase(rel_l, p.lower()) for p in pats)


def lint_text(text: str, cfg: dict) -> tuple[list[str], list[str]]:
    """Prüft den Rohtext einer Datei gegen die Schreib-Konvention ([lint] in wikitila.toml).

    Verstösse = was der Index nicht verwerten kann: kein Frontmatter oder ein
    Pflichtfeld aus `require` fehlt/ist leer — gelesen mit derselben
    parse_doc-Logik wie der Build, damit „lint-konform = index-optimal" gilt.
    Hinweise = Konventionen ohne Suchbruch: unquotierter Doppelpunkt (bricht
    strikte YAML-Parser), status ausserhalb `status_values`, strukturlose
    Frontmatter-Zeilen. Hinweise haben keinen Einfluss auf den Exit-Code.
    """
    errors: list[str] = []
    notes: list[str] = []
    m, text = frontmatter(text)   # gleiche Erkennung wie parse_doc (BOM, leerer Block, Block am Dateiende)
    if not m:
        if text.startswith("---"):
            errors.append("Frontmatter nicht abgeschlossen (schließende '---'-Zeile fehlt)")
        else:
            errors.append("kein Frontmatter (Datei beginnt nicht mit '---')")
        return errors, notes
    for line in (m.group(1) or "").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        km = FM_KEY_RE.match(line)
        if km:
            val = km.group(2).strip()
            if val and not val.startswith(("\"", "'", "[", "{", "|", ">")) and ": " in val:
                notes.append(f"'{km.group(1)}' enthält einen unquotierten Doppelpunkt — strikte YAML-Parser "
                             "brechen daran, den Wert in Anführungszeichen setzen")
        elif not line.startswith((" ", "\t", "- ")):
            notes.append(f"Frontmatter-Zeile ohne erkennbare Struktur: {line[:40]!r}")
    fm, _ = parse_doc(text)  # bewusst dieselbe Sicht wie der Index
    for field in cfg["lint"]["require"]:
        if not fm.get(field):
            errors.append(f"Pflichtfeld '{field}' fehlt oder ist leer (der Index liest es nicht)")
    status = fm.get("status")
    sv = cfg["lint"]["status_values"]
    if status and sv and status not in sv:
        notes.append(f"'status' außerhalb der Konvention ({'/'.join(sv)}): {status!r}")
    return errors, notes


def cmd_lint(root: Path, cfg: dict, a) -> bool:
    """Schreibseite prüfen: Frontmatter gegen [lint] aus wikitila.toml.

    Einzeldatei (`lint <datei>`) oder Gesamt-Report (`lint --all [--json]`).
    Rückgabe: True, wenn Verstösse gefunden wurden (main gibt dann Exit 1).
    """
    lcfg = cfg.get("lint", {})
    pats = [str(p) for p in (lcfg.get("exclude") or [])]
    since = str(lcfg.get("since") or "").strip()
    cutoff = None
    if since:
        try:
            cutoff = time.mktime(time.strptime(since, "%Y-%m-%d"))
        except ValueError:
            raise WikitilaError(f"[lint] since ungültig (erwartet JJJJ-MM-TT): {since!r}")
    mk = ausgabe_maskierung(cfg)

    def pruefe(rel: str, raw: str) -> dict:
        errors, notes = lint_text(raw, cfg)
        return {"path": rel, "errors": [mk(e) for e in errors], "notes": [mk(n) for n in notes]}

    if a.all:
        ergebnisse, ok, ausgenommen = [], 0, 0
        unlesbar = []   # nicht lesbare Dateien und Ordner: übersprungen, aber gezählt (ADR-012)
        for rel in walk(root, cfg, unlesbar):
            if not rel.lower().endswith(LINT_EXT):
                continue  # .txt u. a.: kein Frontmatter-Format, nicht Teil der Schreib-Konvention
            if lint_excluded(rel, pats) or (cutoff is not None and os.path.getmtime(root / rel) < cutoff):
                ausgenommen += 1
                continue
            raw, why = read_source(root, rel)
            if raw is None:
                if why == "unlesbar":
                    unlesbar.append(rel)
                continue   # zu groß: wie bisher übersprungen, ein Scope-Ausschluss
            e = pruefe(rel, raw)
            if e["errors"] or e["notes"]:
                ergebnisse.append(e)
            else:
                ok += 1
        ver = [e for e in ergebnisse if e["errors"]]
        hin = [e for e in ergebnisse if not e["errors"]]
        n_unlesbar = len(set(unlesbar))
        if a.json:
            print(json.dumps({"checked": ok + len(ergebnisse), "ok": ok, "notes": len(hin),
                              "violations": len(ver), "excluded": ausgenommen, "unreadable": n_unlesbar,
                              "files": ergebnisse}, ensure_ascii=False, indent=1))
        else:
            print(f"Lint: {ok + len(ergebnisse)} geprüft, {ok} konform, {len(hin)} mit Hinweisen, "
                  f"{len(ver)} mit Verstößen, {ausgenommen} ausgenommen"
                  + (f", {n_unlesbar} nicht lesbar" if n_unlesbar else ""))
            for e in ergebnisse:
                tag = "VERSTOSS" if e["errors"] else "HINWEIS"
                erstes = e["errors"][0] if e["errors"] else e["notes"][0]
                print(f"  {tag} {e['path']}: {erstes}")
        return bool(ver)

    arg = getattr(a, "path", None)
    if not arg:
        raise WikitilaError("lint braucht eine Datei (`lint <datei>`) oder --all.")
    # Hooks übergeben oft absolute Pfade; relative gelten zum Ordner (--root).
    p = Path(arg) if Path(arg).is_absolute() else root / arg
    try:
        rel = p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise WikitilaError(f"Datei liegt außerhalb des Ordners ({root}): {arg}")
    if not (root / rel).is_file():
        raise WikitilaError(f"Datei nicht gefunden: {arg}")
    if not rel.lower().endswith(LINT_EXT) or lint_excluded(rel, pats):
        # Ausgenommen ist kein Fehler: ein Hook auf README.md oder notizen.txt bleibt bei Exit 0.
        if a.json:
            print(json.dumps({"path": rel, "excluded": True, "errors": [], "notes": []}, ensure_ascii=False, indent=1))
        else:
            print(f"AUSGENOMMEN — {rel} fällt nicht unter die Schreib-Konvention ([lint] exclude bzw. kein .md)")
        return False
    raw, why = read_source(root, rel)
    if raw is None:
        if why == "unlesbar":   # getrennt von „zu groß“: ein Lese-Fehler ist ein Zustand (Sperre, Platzhalter), keine Eigenschaft
            raise WikitilaError(f"Datei nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?): {rel}")
        raise WikitilaError(f"Datei unlesbar oder zu gross: {rel}")
    e = pruefe(rel, raw)
    if a.json:
        print(json.dumps(e, ensure_ascii=False, indent=1))
        return bool(e["errors"])
    for n in e["notes"]:
        print(f"  HINWEIS: {n}")
    if e["errors"]:
        for err in e["errors"]:
            print(f"  VERSTOSS: {err}")
        n = len(e["errors"])
        print(f"{rel}: {n} Verstoß" + ("" if n == 1 else "e"))
    else:
        print(f"OK — {rel} erfüllt die Schreib-Konvention" + (f" ({len(e['notes'])} Hinweis(e))" if e["notes"] else ""))
    return bool(e["errors"])


def positive_int(v: str) -> int:
    try:
        n = int(v)
    except ValueError:
        raise argparse.ArgumentTypeError(f"ganze Zahl erwartet: {v!r}")
    if n < 1:
        raise argparse.ArgumentTypeError(f"muss ≥ 1 sein: {n}")
    return n


def sqlite_hint(msg: str) -> str:
    """Zusatz zur SQLite-Fehlermeldung in main(): sagt, was zu tun ist. Der Index wartet 30 s auf die Sperre
    (connect); kommt sie trotzdem, läuft meist noch ein anderer build."""
    m = msg.lower()
    if "locked" in m or "busy" in m:
        return " — ein anderer build läuft noch (30 s gewartet). Später erneut ausführen."
    if "fts5" in m:
        return " — dieses SQLite hat kein FTS5; ein Python mit FTS5-fähigem SQLite nutzen"
    if any(x in m for x in ("malformed", "not a database")):
        return " — Index beschädigt? `.wikitila/` löschen und `build` erneut ausführen"
    return ""


# ---------- Installation und Gesundheitsprüfung ----------
LEERES_REGISTER = {
    "version": "1.0",
    "convention": "authority_confirmed=false heißt Vorschlag; nur der menschliche Owner setzt true und ändert "
                  "authority/canonical/supersedes. Aufbau der Einträge: authority_register.example.json im LLM-Wikitila-Repo.",
    "entries": [],
}
CLOUD_LAUFWERKE = ("onedrive", "dropbox", "google drive", "icloud", "nextcloud", "syncthing", "googledrive")


def sichere_indexdatei(db: Path, neu: bool) -> str | None:
    """Indexdatei nur für den Eigentümer lesbar (Modus 0600): Sie enthält Volltext, und mit der üblichen
    umask wäre sie für jeden lokalen Nutzer lesbar. Direkt nach dem Öffnen, damit auch das SQLite-Journal
    den Modus erbt. Gilt nur für POSIX; unter Windows gibt es keinen Dateimodus.
    Rückgabe: Hinweis, wenn eine schon vorhandene Datei angepasst wurde, sonst None."""
    if os.name == "nt":
        return None
    try:
        war = db.stat().st_mode & 0o777
        if war != 0o600:
            os.chmod(db, 0o600)
    except OSError:
        return None
    if war != 0o600 and not neu:
        return (f"Indexdatei {db.name} auf Modus 0600 gesetzt (nur für den Eigentümer lesbar, sie enthält "
                f"Volltext; vorher {war:04o})")
    return None


def _als_json(fn, *args):
    """Befehl mit --json aufrufen und stdout abfangen: liefert (Objekt, Rückgabewert des Befehls)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*args, argparse.Namespace(json=True))
    return json.loads(buf.getvalue()), rc


def config_aus_vorgaben() -> str:
    """wikitila.toml aus DEFAULTS, für ein installiertes Paket, in dem config.example.toml fehlt.
    Die Vorlage im Repo bleibt das Vorbild (mit Erklärungen); hier stehen dieselben Schlüssel und Werte."""
    def wert(v):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, str):
            return json.dumps(v, ensure_ascii=False)   # TOML-Grundzeichenkette, wie JSON
        if isinstance(v, (int, float)):
            return str(v)
        return "[" + ", ".join(wert(x) for x in v) + "]"
    zeilen = ["# LLM-Wikitila: Konfiguration (aus den Vorgaben erzeugt; Vorlage mit Erklärungen: config.example.toml im Repo)", ""]
    for sec, val in DEFAULTS.items():
        zeilen += [f"[{sec}]"] + [f"{k} = {wert(v)}" for k, v in val.items()] + [""]
    return "\n".join(zeilen)


def cmd_init(root: Path, a) -> dict:
    """Einrichtung in einem Ziel-Ordner, idempotent und für jede Plattform (die Installationslogik zog
    von install.sh hierher; das Skript ist seither dünne Hülle). Legt wikitila.toml (aus config.example.toml
    neben dem Werkzeug) und ein leeres authority_register.json an, trägt .wikitila/ und graphify-out/ in die
    .gitignore eines Git-Repos ein, baut den Index, gleicht ab und zeigt den Status."""
    hier = Path(__file__).resolve().parent
    erg = {"ordner": str(root), "config_neu": False, "register_neu": False, "gitignore_neu": False}
    if not (root / "wikitila.toml").exists():
        vorlage = hier / "config.example.toml"
        if vorlage.exists():
            (root / "wikitila.toml").write_bytes(vorlage.read_bytes())
        else:   # installiertes Paket ohne die Vorlagendatei: aus den Vorgaben erzeugen
            (root / "wikitila.toml").write_text(config_aus_vorgaben(), encoding="utf-8")
        erg["config_neu"] = True
    if not (root / "authority_register.json").exists():
        (root / "authority_register.json").write_text(
            json.dumps(LEERES_REGISTER, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        erg["register_neu"] = True
    # Der Index enthält Volltext: in Git-Repos .wikitila/ in die .gitignore aufnehmen (ADR-003). Dazu
    # graphify-out/ (Graph-Cache, Laufprotokolle, gesicherte Rohantworten mit Dokumenttext, B-067): Bestandsordner
    # holen den Eintrag über einen erneuten init-Lauf (idempotent) oder von Hand.
    gi = root / ".gitignore"
    if (root / ".git").exists():
        alt = gi.read_text(encoding="utf-8", errors="ignore") if gi.exists() else ""
        vorhanden = {zeile.strip() for zeile in alt.splitlines()}
        fehlend = [(n, k) for n, k in ((".wikitila/", "LLM-Wikitila-Index (Volltext, nie committen)"),
                                        ("graphify-out/", "LLM-Wikitila-Graph (Cache, Rohantworten, nie committen)"))
                   if n not in vorhanden]
        if fehlend:
            with open(gi, "a", encoding="utf-8") as f:
                f.write(("" if not alt or alt.endswith("\n") else "\n") + "".join(f"\n# {k}\n{n}\n" for n, k in fehlend))
            erg["gitignore_neu"] = True
    cfg = load_cfg(root)
    if getattr(a, "json", False):
        erg["build"], _ = _als_json(cmd_build, root, cfg)
        erg["check"], erg["drift"] = _als_json(cmd_check, root, cfg)
        erg["status"], _ = _als_json(cmd_status, root, cfg)
    else:
        print("== Index bauen ==")
        cmd_build(root, cfg, a)
        print("== Index-/Quellstand-Abgleich ==")
        erg["drift"] = cmd_check(root, cfg, a)
        print("== Status ==")
        cmd_status(root, cfg, a)
    # Bleibt nach dem eigenen Build Drift, schreibt gerade jemand anderes: kein Fehler der Einrichtung.
    hinweis = None
    if erg["drift"]:
        hinweis = ("Index und Quellstand weichen direkt nach dem Build ab: Schreibt gerade eine andere Sitzung? "
                   "`check` einmal wiederholen.")
    if getattr(a, "json", False):
        print(json.dumps({**erg, "hinweis": hinweis}, ensure_ascii=False, indent=1))
        return erg
    print(f"\nLLM-Wikitila ist eingerichtet in {root}. Nächste Schritte:")
    print("  1. authority_register.json befüllen (kanonische Quellen je Thema, siehe docs/authority-register.en.md)")
    print(f"  2. Suche testen:        python wikitila.py --root {root} search \"Ihre Frage\" -k 5")
    print(f"  3. Schreibseite prüfen: python wikitila.py --root {root} preflight <datei>  |  verify --all  |  triage")
    print("  4. optional der Wissensgraph (Ollama und Graphify, siehe docs/installation.en.md)")
    print(f"  5. Gesundheitsprüfung:  python wikitila.py --root {root} doctor")
    if hinweis:
        print("Hinweis:", hinweis)
    return erg


def config_abweichungen(root: Path) -> list[str]:
    """Unbekannte Sektionen und Schlüssel in wikitila.toml, dieselbe Sicht wie check_cfg, aber ohne Ausgabe."""
    env = os.environ.get("WIKITILA_CONFIG")
    p = Path(env) if env else root / "wikitila.toml"
    if tomllib is None or not p.exists():
        return []
    try:
        over = tomllib.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return []   # den Fehler meldet load_cfg
    out = []
    for sec, val in over.items():
        if sec not in DEFAULTS or not isinstance(val, dict):
            out.append(f"[{sec}]")
        else:
            out += [f"{sec}.{k}" for k in val if k not in DEFAULTS[sec]]
    return out


def doctor_befunde(root: Path, cfg: dict, a) -> list[dict]:
    """Gesundheitsprüfung (Plan 2026-11-30-partnerreview, 4.1): Umwelt, Konfiguration, Scope, Ordner, Index,
    Register, Graph und auf Wunsch die Schreibseite. Jeder Eintrag trägt einen stabilen `code`, eine Meldung
    und einen Lösungshinweis. Stufe „befund“ heißt handeln (Exit 1), „hinweis“ nur wissen (Exit 0)."""
    bef = []

    def add(level, code, message, hint):
        bef.append({"level": level, "code": code, "message": message, "hint": hint})

    try:
        with contextlib.closing(sqlite3.connect(":memory:")) as c:
            c.execute("create virtual table t using fts5(x)")
    except sqlite3.Error as e:
        add("befund", "ENV_KEIN_FTS5", f"Dieses SQLite kann kein FTS5 ({str(e)[:80]}).",
            "Ein anderes Python mit FTS5-fähigem SQLite nutzen und dem Werkzeug mit PYTHON= vorgeben.")
    unb = config_abweichungen(root)
    if unb:
        add("hinweis", "KONFIG_UNBEKANNT",
            f"wikitila.toml enthält Unbekanntes, das ignoriert wird: {', '.join(unb[:8])}.",
            "Schreibweise prüfen: Diese Werte wirken sonst nicht.")
    # Scope und Ordner: nur Namen lesen, auch auf großen Beständen schnell
    pats, exts = load_ignore(root, cfg), tuple(e.lower() for e in cfg["corpus"]["include_ext"])
    versteckt = pdf_count = legacy_count = 0
    for r, dirs, files in os.walk(root):
        rr = os.path.relpath(r, root).replace(os.sep, "/")
        dirs[:] = [d for d in dirs if not d.startswith(".git") and d != "node_modules" and versteckt_ok(d, cfg)
                   and not ignored((rr + "/" + d) if rr != "." else d, pats) and not ist_junction(os.path.join(r, d))]
        for n in files:
            rel = (rr + "/" + n).lstrip("/") if rr != "." else n
            if ignored(rel, pats):
                continue
            nl = n.lower()
            if nl.endswith(exts) and not versteckt_ok(n, cfg):
                versteckt += 1
            elif versteckt_ok(n, cfg):
                ext = Path(nl).suffix
                if ext == ".pdf" and ".pdf" in exts:
                    pdf_count += 1
                elif ext in EX.LEGACY_OFFICE_EXTS:
                    legacy_count += 1
    if versteckt:
        add("hinweis", "SCOPE_VERSTECKT",
            f"Mindestens {versteckt} versteckte Dateien mit indexierbarer Endung liegen außerhalb des Index.",
            "Das ist der Standard: Gelöschte Notizen in .trash/ sollen nicht antworten. Gewollt? Sonst den Ordner "
            "sichtbar anlegen oder den Namen in [corpus] include_hidden eintragen.")
    if pdf_count and not EX.pdf_verfuegbar():
        add("hinweis", "OFFICE_PDF_EXTRA_FEHLT",
            f"{pdf_count} PDF-Datei(en) im Scope, aber das optionale Paket pypdf ist nicht installiert.",
            "`pip install pypdf` installieren, um PDFs zu indexieren, oder `.pdf` aus [corpus] include_ext entfernen.")
    if legacy_count:
        add("hinweis", "OFFICE_LEGACY_VORHANDEN",
            f"{legacy_count} ältere Office-Binärdatei(en) (.doc/.xls/.ppt) im Ordner werden nicht direkt indexiert.",
            "In moderne Formate (.docx/.xlsx/.pptx oder .odt/.ods/.odp) speichern.")
    if cfg["corpus"].get("include_hidden"):
        add("hinweis", "SCOPE_INCLUDE_HIDDEN",
            f"Trotz verstecktem Namen im Index: {', '.join(cfg['corpus']['include_hidden'])}.",
            "Graphify überspringt versteckte Ordner: Der Inhalt hat keinen Platz im Graphen.")
    if not (root / cfg["corpus"]["ignore_file"]).exists():
        add("hinweis", "IGNORE_FEHLT", f"Keine {cfg['corpus']['ignore_file']} im Ordner.",
            "Ausschlüsse festlegen (Fremdcode, Kopien, Archive), sonst zählt alles zum Scope.")
    cloud = [n for n in CLOUD_LAUFWERKE if n in str(root).lower().replace("\\", "/")]
    if cloud:
        add("hinweis", "CLOUD_ORDNER", f"Der Ordner liegt in einem Cloud-Laufwerk ({cloud[0]}).",
            ".wikitila/ von der Synchronisation ausschließen; bei Bedarf geladene Platzhalter laden beim "
            "Indexieren den ganzen Bestand herunter.")
    # ADR-019: Remote-Endpunkte in [embedding] oder [decision] sichtbar melden
    remote_eps = []
    if cfg.get("embedding", {}).get("enabled") and not host_ist_lokal(cfg["embedding"].get("url", "")):
        remote_eps.append(f"embedding ({cfg['embedding']['url']})")
    if cfg.get("decision", {}).get("enabled") and not host_ist_lokal(cfg["decision"].get("url", "")):
        remote_eps.append(f"decision ({cfg['decision']['url']})")
    if remote_eps:
        add("hinweis", "CLOUD_ENDPOINT_KONFIGURIERT",
            f"Externer Endpunkt konfiguriert (nicht localhost): {', '.join(remote_eps)}.",
            "Prüfen, ob Dokumentinhalte diesen Rechner verlassen dürfen ([privacy] allow_cloud_endpoints / local_only).")
    if os.name == "nt" and len(str(root)) > 150:
        add("hinweis", "PFAD_LAENGE", f"Der Pfad des Ordners ist {len(str(root))} Zeichen lang.",
            "Lange Pfade in Windows freischalten oder den Ordner höher im Baum anlegen (Installation, Abschnitt Windows).")
    db = root / cfg["index"]["db"]
    if not db.exists():
        add("befund", "INDEX_FEHLT", f"Kein Index unter {db}.", "`wikitila.py --root <ordner> build` ausführen.")
    else:
        try:
            c = connect(root, cfg, create=False)
        except sqlite3.Error as e:
            c = None
            add("befund", "INDEX_BESCHAEDIGT", f"Der Index lässt sich nicht öffnen ({str(e)[:80]}).",
                "`doctor --fix` baut ihn neu auf.")
        if c is not None:
            with contextlib.closing(c):
                q = lambda s: c.execute(s).fetchone()[0]
                fmt = index_format(c)
                if fmt != INDEX_FORMAT:
                    add("befund", "FORMAT_VERALTET", f"Indexformat {fmt or 'alt'} ist veraltet (aktuell {INDEX_FORMAT}).",
                        "`build` baut den Index vollständig neu.")
                for k, t in optionen_geaendert(c, cfg).items():   # ADR-015
                    add("befund", "INDEX_OPTIONEN", f"Index-Optionen weichen ab ({k}: {t}).",
                        "Die Index-Option wurde nach dem letzten Build geändert: `build` baut den Index vollständig neu.")
                if not q("select count(*) from files"):
                    add("befund", "INDEX_LEER", "Der Index enthält keine Datei.",
                        "`build` ausführen; ist der Ordner leer, oder schließt die Ignore-Datei alles aus?")
                else:
                    n_t, n_ch = q("select count(*) from t"), q("select count(*) from chunks")
                    waisen = q("select count(*) from chunks c left join t on t.rowid=c.cid where t.rowid is null")
                    ohne = q("select count(*) from files f where not exists (select 1 from chunks where path=f.path)")
                    if n_t != n_ch or waisen or ohne:
                        add("befund", "CHUNKS_INKONSISTENT",
                            f"Die Zuordnung der Abschnitte ist beschädigt ({n_t} Abschnitte, {n_ch} Zuordnungen, "
                            f"{waisen} verwaist, {ohne} Dateien ohne Abschnitt).",
                            "`doctor --fix` baut den Index sauber neu.")
                    unr = unreadable_entries(c)
                    if unr:
                        add("hinweis", "INDEX_UNLESBAR", "Beim letzten Build nicht lesbar (letzter Indexstand): "
                            + ", ".join(unr[:5]),
                            "Datei entsperren, Platzhalter lokal verfügbar machen oder Rechte setzen, dann `build`.")
                    unex = {p: v for p, v in unextractable_entries(c).items() if v.get("reason") != "fehlendes_paket"}
                    if unex:
                        bsp = [f"{p} ({v.get('reason')})" for p, v in sorted(unex.items())[:5]]
                        add("hinweis", "OFFICE_UNEXTRAHIERBAR",
                            f"{len(unex)} Datei(en) nicht extrahierbar (verschlüsselt, beschädigt oder ohne Text): "
                            + ", ".join(bsp),
                            "Passwortschutz entfernen, beschädigte Datei reparieren oder Scan-PDF per OCR aufbereiten.")
                    reg = cfg.get("_authority") or {}
                    paths = {p for (p,) in c.execute("select path from files")}
                    fehlt = sorted((set(reg.get("meta", {})) | set(reg.get("superseded_by", {}))) - paths)
                    if fehlt:
                        add("hinweis", "REGISTER_PFAD_FEHLT",
                            f"{len(fehlt)} Register-Pfad(e) zeigen auf keine indexierte Datei: {', '.join(fehlt[:5])}.",
                            "Tippfehler, verschoben oder ignoriert? Pfad im Register korrigieren.")
                if getattr(a, "deep", False) and q("pragma integrity_check") != "ok":
                    add("befund", "INDEX_BESCHAEDIGT", "SQLite meldet einen beschädigten Index.",
                        "`doctor --fix` oder `.wikitila/` löschen und `build`.")
                for h in graph_hints(c, cfg, root)[0]:
                    if "unlesbar" in h:
                        add("befund", "GRAPH_UNLESBAR", h, "graph.json ist beschädigt: `wikitila_graph.py build` erneut ausführen.")
                    elif h.startswith("Graph:"):
                        add("hinweis", "GRAPH_PFADE", h, "Bei altem Cache `wikitila_graph.py migrate-cache --write`, dann Graph "
                            "und Index neu bauen; sonst Scope angleichen (`.graphifyignore`, versteckte Ordner).")
                    else:
                        add("hinweis", "GRAPH_SCOPE", h, "Noch nicht extrahierte Dateien: `wikitila_graph.py run`; sonst Scope angleichen.")
        if os.name != "nt" and db.exists() and db.stat().st_mode & 0o077:
            add("hinweis", "INDEX_RECHTE", f"Die Indexdatei ist für andere lokale Nutzer lesbar (Modus "
                f"{db.stat().st_mode & 0o777:04o}); sie enthält Volltext.", "`build` setzt den Modus 0600.")
    # Register: `note` wirkt seit 0.7.0 nicht mehr als Such-Alias (ADR-014). Sagen, wo es vorher gewirkt hätte,
    # damit ein Wort, das treffen soll, bewusst nach `aliases` wandert.
    felder = [f for f in (cfg.get("authority") or {}).get("alias_fields", DEFAULTS["authority"]["alias_fields"])
              if f in ALIAS_QUELLEN]
    if "note" not in felder:
        eintraege = 0
        haeufig: dict[str, int] = {}
        for m in ((cfg.get("_authority") or {}).get("meta") or {}).values():
            ohne = (set(tokens(m.get("note") or "")) - set(m.get("alias_woerter") or ())
                    - {w for g in m.get("alias_gruppen") or [] for w in g})
            if ohne:
                eintraege += 1
                for w in ohne:
                    haeufig[w] = haeufig.get(w, 0) + 1
        if eintraege:
            # Beispiele sind Wörter; reine Zahlen („11“, „2026“) sagen nichts über das Thema
            top = [w for w, _ in sorted(haeufig.items(), key=lambda x: (-x[1], x[0])) if not w.isdigit()][:5]
            add("hinweis", "REGISTER_NOTE_OHNE_WIRKUNG",
                f"{eintraege} Register-Einträge: `note` enthält Wörter ohne Alias-Wirkung (z. B. {', '.join(top)}).",
                "Das ist beabsichtigt: Es wirken nur id, scope und aliases. Soll eines der Wörter die kanonische "
                "Datei heben, im Eintrag das Feld `aliases` setzen.")
    if getattr(a, "lint", False):   # Schreibseite: liest den Bestand, deshalb nur auf Wunsch
        lpats = [str(p) for p in (cfg.get("lint", {}).get("exclude") or [])]
        verstoesse = sum(1 for rel in walk(root, cfg)
                         if rel.lower().endswith(LINT_EXT) and not lint_excluded(rel, lpats)
                         and (roh := read_source(root, rel))[0] and lint_text(roh[0], cfg)[0])
        if verstoesse:
            add("hinweis", "LINT_VERSTOSSE", f"{verstoesse} Dateien verletzen den Schreib-Vertrag (Frontmatter).",
                "`wikitila.py lint --all` zeigt welche; Pflichtfelder und Ausnahmen in [lint].")
    # ADR-020: veralteten Vault-Eintrittsblock in AGENTS.md / CLAUDE.md melden (nur Hinweis, Exit 0)
    _, eb_status = _entry_block_status(root)
    if eb_status == "outdated":
        add("hinweis", "ENTRY_BLOCK_VERALTET",
            "Eintrittsblock in AGENTS.md/CLAUDE.md verweist auf wikitila.py, nennt aber nicht preflight, verify und triage.",
            "Mit Owner-Freigabe auf die Vorlage in skills/llm-wikitila/references/vault-entry-block.md aktualisieren.")
    return bef


def index_neu_aufbauen(root: Path, cfg: dict, a) -> dict:
    """Erzwingt den vollständigen Neuaufbau: Bei lesbarem Index das Format zurücksetzen (build baut dann
    alles neu), bei beschädigter Datei die Indexdatei entfernen. Der Index ist ein abgeleitetes Artefakt."""
    db = root / cfg["index"]["db"]
    art = "Vollneubau"
    if db.exists():
        try:
            with contextlib.closing(connect(root, cfg)) as c:
                c.execute("delete from meta where k='format'"); c.commit()
        except sqlite3.Error:
            for alt in (db, Path(f"{db}-journal"), Path(f"{db}-wal"), Path(f"{db}-shm")):
                alt.unlink(missing_ok=True)
            art = "Indexdatei entfernt und neu aufgebaut"
    if getattr(a, "json", False):
        build, _ = _als_json(cmd_build, root, cfg)
        return {"art": art, "build": build}
    print(f"== Neuaufbau ({art}) ==")
    cmd_build(root, cfg, a)
    return {"art": art}


def cmd_doctor(root: Path, cfg: dict, a) -> bool:
    """Gesundheitsprüfung: sammelt die Befunde; `--fix` baut einen fehlenden, veralteten oder beschädigten
    Index sauber neu, bevor erneut geprüft wird. Rückgabe: True bei mindestens einem Befund (Exit 1)."""
    fix = None
    if getattr(a, "fix", False):
        codes = {b["code"] for b in doctor_befunde(root, cfg, a)}
        if codes & {"INDEX_FEHLT", "FORMAT_VERALTET", "INDEX_OPTIONEN", "CHUNKS_INKONSISTENT", "INDEX_BESCHAEDIGT"}:
            fix = index_neu_aufbauen(root, cfg, a)
    bef = doctor_befunde(root, cfg, a)
    n_befund = sum(1 for b in bef if b["level"] == "befund")
    if getattr(a, "json", False):
        print(json.dumps({"ok": n_befund == 0, "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
                          "findings": bef, **({"fix": fix} if fix else {})}, ensure_ascii=False, indent=1))
        return n_befund > 0
    print(f"Doctor: {root}")
    for b in bef:
        print(("BEFUND: " if b["level"] == "befund" else "Hinweis: ") + b["message"])
        if b["hint"]:
            print(f"  → {b['hint']}")
    if not bef:
        print("OK — keine Befunde.")
    print(f"{n_befund} Befund(e), {len(bef) - n_befund} Hinweis(e)")
    return n_befund > 0


# ---------- Nur-lesende Bestandsaufnahme (ADR-020) ----------
_INSPECT_DIR_GROUPS = {
    "raw": {"raw", "sources", "quellen", "clips", "clippings"},
    "archive": {"archive", "archiv", "old", "alt", "backup", "backups"},
    "inbox": {"inbox", "eingang", "triage", "unsorted"},
    "sensitive_candidates": {
        "private", "privat", "finance", "finanzen", "hr", "legal",
        "vertraege", "contracts", "steuer", "steuern", "tax",
        "health", "gesundheit", "credentials", "secrets", "personal",
    },
}
_INSPECT_SB_DIRS = {
    "wiki", "notes", "notizen", "daily", "areas", "projects", "projekte",
    "resources", "ressourcen", "templates", "vorlagen",
} | _INSPECT_DIR_GROUPS["raw"] | _INSPECT_DIR_GROUPS["archive"] | _INSPECT_DIR_GROUPS["inbox"]


def _entry_block_status(root: Path) -> tuple[list[str], str]:
    """Prüft AGENTS.md und CLAUDE.md im Ziel-Ordner nur-lesend auf einen LLM-Wikitila-Eintrittsblock."""
    gefunden: list[str] = []
    text_teile: list[str] = []
    for name in ("AGENTS.md", "CLAUDE.md"):
        p = root / name
        if p.is_file() and inside_root(root, name):
            gefunden.append(name)
            try:
                with open(p, "rb") as f:
                    text_teile.append(f.read(65536).decode("utf-8", errors="ignore"))
            except OSError:
                pass
    gesamt = "\n".join(text_teile).lower()
    if "wikitila.py" not in gesamt and "llm-wikitila" not in gesamt:
        return gefunden, "missing"
    if all(tok in gesamt for tok in ("preflight", "verify", "triage")):
        return gefunden, "current"
    return gefunden, "outdated"


def _graph_legacy_cache(root: Path) -> bool:
    """Erkennt alte Graphify-Cache-Dateien (Backslash-Pfade oder file_type=concept) rein mit Stdlib."""
    cdir = root / "graphify-out" / "cache"
    if not cdir.is_dir():
        return False
    geprueft = 0
    try:
        for p in sorted(cdir.iterdir()):
            if p.suffix.lower() != ".json" or not p.is_file():
                continue
            geprueft += 1
            if geprueft > 20:
                break
            try:
                data = json.loads(p.read_bytes()[:262144].decode("utf-8", errors="ignore"))
            except (OSError, ValueError):
                continue
            nodes = data.get("nodes") if isinstance(data, dict) else None
            if isinstance(nodes, list):
                for n in nodes:
                    if not isinstance(n, dict):
                        continue
                    if n.get("file_type") == "concept":
                        return True
                    sf = n.get("source_file")
                    if isinstance(sf, str) and "\\" in sf:
                        return True
    except OSError:
        return False
    return False


def inspect_ordner(root: Path, cfg: dict, sample_limit: int = 500) -> dict:
    """Strikt nur-lesende Bestandsaufnahme (ADR-020): klassifiziert greenfield, second_brain_migration
    oder wikitila_upgrade und liefert Inventar, Frontmatter-Sample und empfohlene Schritte."""
    m_out = ausgabe_maskierung(cfg)
    fts5_ok = True
    try:
        with contextlib.closing(sqlite3.connect(":memory:")) as c:
            c.execute("create virtual table t using fts5(x)")
    except sqlite3.Error:
        fts5_ok = False

    is_git = (root / ".git").exists()
    cloud = next((n for n in CLOUD_LAUFWERKE if n in str(root).lower().replace("\\", "/")), None)
    db_path = root / cfg["index"]["db"]
    cfg_exists = (root / "wikitila.toml").is_file()
    reg_rel = str((cfg.get("authority") or {}).get("register", "") or "").strip()
    reg_exists = (bool(reg_rel) and (root / reg_rel).is_file()) or (root / "authority_register.json").is_file()
    idx_exists = db_path.is_file()

    # Register-Zustand (bereits durch load_cfg geladen)
    reg = cfg.get("_authority") or {}
    meta_map = reg.get("meta") or {}
    today = datetime.now().strftime("%Y-%m-%d")
    reg_entries = len(reg.get("entries") or [])
    reg_confirmed = sum(1 for e in (reg.get("entries") or []) if isinstance(e, dict) and e.get("authority_confirmed"))
    reg_stale = sum(1 for m in meta_map.values() if isinstance(m.get("stale_after"), str) and m["stale_after"] < today)
    alias_felder = [f for f in (cfg.get("authority") or {}).get("alias_fields", DEFAULTS["authority"]["alias_fields"])
                    if f in ALIAS_QUELLEN]
    reg_note_unused = 0
    if "note" not in alias_felder:
        for m in meta_map.values():
            ohne = (set(tokens(m.get("note") or "")) - set(m.get("alias_woerter") or ())
                    - {w for g in m.get("alias_gruppen") or [] for w in g})
            if ohne:
                reg_note_unused += 1

    # Index-Zustand (nur-lesend)
    idx_fmt = None
    fmt_current = False
    opts_changed: dict[str, str] = {}
    if idx_exists:
        try:
            c = connect(root, cfg, create=False)
            with contextlib.closing(c):
                idx_fmt = index_format(c)
                fmt_current = idx_fmt == INDEX_FORMAT
                opts_changed = {k: m_out(v) for k, v in optionen_geaendert(c, cfg).items()}
        except sqlite3.Error:
            idx_fmt = None
            fmt_current = False

    # .gitignore-Lücken bei Git-Repos
    gi_missing: list[str] = []
    if is_git:
        gi = root / ".gitignore"
        vorhanden = {z.strip() for z in gi.read_text(encoding="utf-8", errors="ignore").splitlines()} if gi.exists() else set()
        for eintrag in (".wikitila/", "graphify-out/"):
            if eintrag not in vorhanden:
                gi_missing.append(eintrag)

    graph_exists = (root / "graphify-out" / "graph.json").is_file()
    graph_legacy = _graph_legacy_cache(root)

    # Inventar + Second-Brain-Signale in einem Durchlauf
    pats = load_ignore(root, cfg)
    exts = tuple(e.lower() for e in cfg["corpus"]["include_ext"])
    in_scope_by_ext: dict[str, int] = defaultdict(int)
    hidden_dirs: set[str] = set()
    legacy_office = 0
    html_count = 0
    notable_dirs: dict[str, list[str]] = {k: [] for k in _INSPECT_DIR_GROUPS}
    sb_dir_hit = False
    md_candidates: list[str] = []

    for r, dirs, files in os.walk(root):
        rr = os.path.relpath(r, root).replace(os.sep, "/")
        rr = "" if rr == "." else rr
        depth = 0 if not rr else rr.count("/") + 1
        kept_dirs: list[str] = []
        for d in sorted(dirs):
            rel_d = f"{rr}/{d}" if rr else d
            if d.startswith(".git") or d in ("node_modules", ".wikitila", "graphify-out") or ist_junction(os.path.join(r, d)):
                continue
            if not versteckt_ok(d, cfg):
                # Prüfen, ob versteckter Ordner indexierbare Dateien enthält (flach, ohne tieferen Walk)
                if d not in (".obsidian",):
                    try:
                        if any(f.lower().endswith(exts) for f in os.listdir(Path(r) / d)):
                            hidden_dirs.add(rel_d)
                    except OSError:
                        pass
                continue
            if ignored(rel_d, pats):
                continue
            dl = d.lower()
            if depth <= 1:
                for grp, names in _INSPECT_DIR_GROUPS.items():
                    if dl in names:
                        notable_dirs[grp].append(rel_d)
                if dl in _INSPECT_SB_DIRS:
                    sb_dir_hit = True
            kept_dirs.append(d)
        dirs[:] = kept_dirs
        for n in sorted(files):
            rel = f"{rr}/{n}" if rr else n
            if not versteckt_ok(n, cfg) or ignored(rel, pats) or not inside_root(root, rel):
                continue
            ext = Path(n.lower()).suffix
            if ext in exts:
                in_scope_by_ext[ext] += 1
                if ext == ".md":
                    md_candidates.append(rel)
            if ext in EX.LEGACY_OFFICE_EXTS:
                legacy_office += 1
            if ext in (".html", ".htm"):
                html_count += 1

    # Gekapptes Frontmatter-Sample (max sample_limit Dateien, je 4 KB Prefix)
    req_fields = [str(f).lower() for f in (cfg.get("lint") or {}).get("require", DEFAULTS["lint"]["require"])]
    scanned_md = with_fm = missing_req = 0
    obs_status: set[str] = set()
    obs_keys: set[str] = set()
    for rel in md_candidates[:max(0, int(sample_limit))]:
        p = root / rel
        try:
            with open(p, "rb") as f:
                head = f.read(4096).decode("utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
        except OSError:
            continue
        scanned_md += 1
        m_fm, _ = frontmatter(head)
        fm, _ = parse_doc(head)
        if m_fm:
            with_fm += 1
            for k in fm:
                obs_keys.add(m_out(k))
            st = (fm.get("status") or "").strip()
            if st:
                obs_status.add(m_out(st))
        if any(not (fm.get(k) or "").strip() for k in req_fields):
            missing_req += 1

    entry_files, entry_status = _entry_block_status(root)
    obsidian = (root / ".obsidian").is_dir()
    legacy_sbs = (root / ".sbs").is_dir() or (root / "sbs_search.py").is_file()
    total_in_scope = sum(in_scope_by_ext.values())

    if idx_exists or cfg_exists or reg_exists:
        mode = "wikitila_upgrade"
    elif legacy_sbs or obsidian or bool(entry_files) or sb_dir_hit or total_in_scope >= 5:
        mode = "second_brain_migration"
    else:
        mode = "greenfield"

    actions: list[dict[str, str]] = []
    def act(code: str, priority: str, summary: str):
        actions.append({"code": code, "priority": priority, "summary": m_out(summary)})

    if not fts5_ok:
        act("FIX_PYTHON_FTS5", "required", "Python/SQLite lacks FTS5; select a Python >= 3.11 interpreter with FTS5.")
    if mode != "wikitila_upgrade":
        act("INIT_WIKITILA", "required", "Run `wikitila.py --root <folder> init` after confirming scope and exclusions with the owner.")
    if gi_missing:
        act("ADD_GITIGNORE", "required", f"Add {', '.join(gi_missing)} to .gitignore (full-text index/graph cache must stay local).")
    if idx_exists and not fmt_current:
        act("REBUILD_INDEX_FORMAT", "required", f"Index format {idx_fmt or 'legacy'} -> {INDEX_FORMAT}: run `build` for one-time full rebuild.")
    if opts_changed:
        act("REBUILD_OPTIONS_CHANGED", "required", f"Index options changed ({', '.join(sorted(opts_changed))}): run `build` for full rebuild.")
    if reg_note_unused:
        act("MIGRATE_REGISTER_ALIASES", "ask_owner",
            f"{reg_note_unused} register entries have words only in `note`; move needed search triggers to `aliases` (ADR-014).")
    if reg_stale or (reg_entries > reg_confirmed):
        act("RUN_TRIAGE", "ask_owner",
            f"Run `triage`: {reg_stale} stale and {max(0, reg_entries - reg_confirmed)} unconfirmed authority register entries.")
    if entry_status != "current":
        act("UPDATE_ENTRY_BLOCK", "ask_owner",
            f"Vault AGENTS.md/CLAUDE.md entry block is {entry_status}; anchor the v0.7.0+ write/search contract with owner approval.")
    if legacy_sbs:
        act("MIGRATE_LEGACY_SBS", "ask_owner", "Legacy `.sbs/` or `sbs_search.py` detected; migrate references to `wikitila.py` before archiving.")
    if notable_dirs["raw"] or notable_dirs["archive"] or notable_dirs["inbox"]:
        found_d = notable_dirs["raw"] + notable_dirs["archive"] + notable_dirs["inbox"]
        act("REVIEW_RAW_ARCHIVE_SCOPE", "ask_owner",
            f"Clarify scope for {', '.join(found_d[:6])}: exclude large raw/archive dumps via `.graphifyignore` or use an on-demand bridge.")
    if notable_dirs["sensitive_candidates"]:
        act("REVIEW_LOCAL_ONLY", "ask_owner",
            f"Sensitive folder candidates ({', '.join(notable_dirs['sensitive_candidates'][:6])}): ask owner whether to add to `[privacy] local_only`.")
    known_status = {str(v).lower() for v in (cfg.get("lint") or {}).get("status_values", DEFAULTS["lint"]["status_values"])}
    unmapped_status = sorted(v for v in obs_status if v.lower() not in known_status)
    if unmapped_status:
        act("MAP_STATUS_VALUES", "ask_owner",
            f"Observed frontmatter status values not in [lint] status_values: {', '.join(unmapped_status[:8])}; map instead of mass-renaming.")
    if in_scope_by_ext.get(".pdf", 0) and not EX.pdf_verfuegbar():
        act("INSTALL_PYPDF", "optional", f"{in_scope_by_ext['.pdf']} PDF file(s) found; install optional `pypdf` to index them.")
    if graph_legacy:
        act("MIGRATE_GRAPH_CACHE", "required", "Legacy graph cache detected (backslashes or file_type=concept); run `wikitila_graph.py migrate-cache --write`.")

    return {
        "mode": mode,
        "root": m_out(str(root).replace("\\", "/")),
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "fts5_available": fts5_ok,
        "pypdf_available": EX.pdf_verfuegbar(),
        "is_git_repo": is_git,
        "cloud_drive": cloud,
        "wikitila": {
            "config_exists": cfg_exists,
            "register_exists": reg_exists,
            "register_entries": reg_entries,
            "register_confirmed": reg_confirmed,
            "register_stale": reg_stale,
            "register_note_unused_count": reg_note_unused,
            "index_exists": idx_exists,
            "index_format": idx_fmt,
            "format_current": fmt_current,
            "options_changed": opts_changed,
            "gitignore_missing": gi_missing,
            "graph_exists": graph_exists,
            "graph_legacy_cache": graph_legacy,
        },
        "second_brain_signals": {
            "obsidian": obsidian,
            "legacy_sbs": legacy_sbs,
            "entry_files": entry_files,
            "entry_block_status": entry_status,
            "notable_dirs": {k: sorted(v)[:20] for k, v in notable_dirs.items()},
            "frontmatter_sample": {
                "scanned_md": scanned_md,
                "with_frontmatter": with_fm,
                "missing_required": missing_req,
                "observed_status_values": sorted(obs_status)[:30],
                "observed_keys": sorted(obs_keys)[:30],
            },
        },
        "inventory": {
            "in_scope_by_ext": dict(sorted(in_scope_by_ext.items())),
            "hidden_indexable_dirs": sorted(hidden_dirs)[:20],
            "legacy_office_count": legacy_office,
            "html_count": html_count,
        },
        "recommended_actions": actions,
    }


def cmd_inspect(root: Path, cfg: dict, a) -> bool:
    """Nur-lesende Bestandsaufnahme (ADR-020): klassifiziert den Ziel-Ordner und nennt nächste Schritte."""
    limit = getattr(a, "sample_limit", 500)
    erg = inspect_ordner(root, cfg, sample_limit=limit)
    if getattr(a, "json", False):
        print(json.dumps(erg, ensure_ascii=False, indent=1))
        return False
    print(f"Inspect: {erg['root']}  [mode: {erg['mode']}]")
    print(f"Runtime: Python {erg['python']} ({erg['platform']}), FTS5={'ok' if erg['fts5_available'] else 'FEHLT'}, "
          f"pypdf={'ja' if erg['pypdf_available'] else 'nein'}, git={'ja' if erg['is_git_repo'] else 'nein'}"
          + (f", cloud={erg['cloud_drive']}" if erg["cloud_drive"] else ""))
    inv = erg["inventory"]
    ext_txt = ", ".join(f"{k}:{v}" for k, v in inv["in_scope_by_ext"].items()) or "keine"
    print(f"Inventory: {ext_txt}" + (f" (legacy office: {inv['legacy_office_count']})" if inv["legacy_office_count"] else "")
          + (f" (html: {inv['html_count']})" if inv["html_count"] else ""))
    sb = erg["second_brain_signals"]
    fm = sb["frontmatter_sample"]
    print(f"Second-Brain: obsidian={'ja' if sb['obsidian'] else 'nein'}, legacy_sbs={'ja' if sb['legacy_sbs'] else 'nein'}, "
          f"entry_block={sb['entry_block_status']}, fm={fm['with_frontmatter']}/{fm['scanned_md']}")
    if erg["recommended_actions"]:
        print("Recommended actions:")
        for ac in erg["recommended_actions"]:
            print(f"  [{ac['priority']}] {ac['code']}: {ac['summary']}")
    else:
        print("Recommended actions: none")
    return False


def cmd_verify(root: Path, cfg: dict, a) -> bool:
    import wikitila_verify as VF
    return VF.cmd_verify(sys.modules[__name__], root, cfg, a)


def cmd_triage(root: Path, cfg: dict, a) -> bool:
    import wikitila_verify as VF
    return VF.cmd_triage(sys.modules[__name__], root, cfg, a)


def cmd_preflight(root: Path, cfg: dict, a) -> bool:
    import wikitila_verify as VF
    return VF.cmd_preflight(sys.modules[__name__], root, cfg, a)


def main():
    # In Pipes hängt die Ausgabe sonst vom Zeichensatz des Systems ab (unter Windows die Codepage, nicht UTF-8)
    # und Zeichen wie → oder ≥ ließen den Aufruf abbrechen. Vor allen Meldungen, auch den frühen Fehlern.
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    if sys.version_info < (3, 11):
        print(f"FEHLER: LLM-Wikitila braucht Python ≥ 3.11 (gefunden {sys.version.split()[0]}: {sys.executable}).",
              file=sys.stderr)
        sys.exit(2)
    if sqlite3 is None:
        print(f"FEHLER: Dieses Python ({sys.executable}) hat kein sqlite3-Modul. Ein anderes Python ≥ 3.11 nutzen "
              "(z. B. das System-Python) oder Python mit SQLite-Unterstützung neu bauen.", file=sys.stderr)
        sys.exit(2)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"LLM-Wikitila {__version__}")
    ap.add_argument("--root", default=os.environ.get("WIKITILA_ROOT", "."))
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "status", "manifest", "check"):   # --json: auf stdout nur das Objekt, Hinweise und Warnungen auf stderr
        sp.add_parser(name).add_argument("--json", action="store_true")
    em = sp.add_parser("embed"); em.add_argument("--allow-cloud", action="store_true")
    i = sp.add_parser("init"); i.add_argument("--json", action="store_true")
    ins = sp.add_parser("inspect"); ins.add_argument("--sample-limit", type=positive_int, default=500)
    ins.add_argument("--json", action="store_true")
    d = sp.add_parser("doctor"); d.add_argument("--json", action="store_true"); d.add_argument("--deep", action="store_true")
    d.add_argument("--fix", action="store_true"); d.add_argument("--lint", action="store_true")
    s = sp.add_parser("search"); s.add_argument("query"); s.add_argument("-k", type=positive_int, default=5)
    s.add_argument("--refresh", action="store_true"); s.add_argument("--json", action="store_true")
    cv = sp.add_parser("coverage"); cv.add_argument("query"); cv.add_argument("--json", action="store_true")
    l = sp.add_parser("lint"); l.add_argument("path", nargs="?"); l.add_argument("--all", action="store_true"); l.add_argument("--json", action="store_true")
    vf = sp.add_parser("verify"); vf.add_argument("path", nargs="?"); vf.add_argument("--all", action="store_true")
    vf.add_argument("--strict-numbers", action="store_true"); vf.add_argument("--json", action="store_true")
    tr = sp.add_parser("triage"); tr.add_argument("--with-verify", action="store_true"); tr.add_argument("--json", action="store_true")
    pf = sp.add_parser("preflight"); pf.add_argument("path"); pf.add_argument("--strict-numbers", action="store_true")
    pf.add_argument("--json", action="store_true")
    e = sp.add_parser("eval"); e.add_argument("golden"); e.add_argument("--variants", action="store_true"); e.add_argument("--misses", action="store_true")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    try:
        if a.cmd == "init":
            root.mkdir(parents=True, exist_ok=True)   # nur das Einrichten legt den Ziel-Ordner an
        if not root.is_dir():
            raise WikitilaError(f"Ordner nicht gefunden: {root} (--root bzw. WIKITILA_ROOT prüfen)")
        if a.cmd == "init":
            rc = cmd_init(root, a)
        else:
            cfg = load_cfg(root)
            cmds = {"build": lambda: cmd_build(root, cfg, a), "embed": lambda: cmd_embed(root, cfg, a),
                    "status": lambda: cmd_status(root, cfg, a), "manifest": lambda: cmd_manifest(root, cfg, a),
                    "check": lambda: cmd_check(root, cfg, a), "search": lambda: cmd_search(root, cfg, a),
                    "coverage": lambda: cmd_coverage(root, cfg, a), "eval": lambda: cmd_eval(root, cfg, a),
                    "lint": lambda: cmd_lint(root, cfg, a), "doctor": lambda: cmd_doctor(root, cfg, a),
                    "inspect": lambda: cmd_inspect(root, cfg, a),
                    "verify": lambda: cmd_verify(root, cfg, a), "triage": lambda: cmd_triage(root, cfg, a),
                    "preflight": lambda: cmd_preflight(root, cfg, a)}
            rc = cmds[a.cmd]()
        if rc and a.cmd in ("lint", "check", "doctor", "verify", "triage", "preflight"):   # Prüfkriterium verletzt → Exit 1 (ADR-007 / ADR-019)
            sys.exit(1)
    except WikitilaError as e:
        print(f"FEHLER: {e}", file=sys.stderr)
        sys.exit(2)
    except sqlite3.Error as e:
        print(f"FEHLER: SQLite: {e}{sqlite_hint(str(e))}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        print("Abgebrochen.", file=sys.stderr)
        sys.exit(130)
    except BrokenPipeError:   # Ausgabe in `head` o. ä. umgeleitet und vorzeitig geschlossen
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)


if __name__ == "__main__":
    main()

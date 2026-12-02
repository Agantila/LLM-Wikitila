#!/usr/bin/env python3
"""Textextraktion für Office-Standard-Dateitypen (ADR-013): nur Standardbibliothek.

Liefert zu einer Datei ein `ExtractedDoc` (title, description, body mit Markdown-Überschriften),
damit `chunk_text`, FTS5-Gewichtung (Titel 6 · Überschrift 3 · Text 1) und `mask_secrets`
unverändert greifen wie bei Markdown. Die Überschrift einer Fundstelle benennt den Ort im
Dokument: Überschrift (`.docx`/`.odt`), Blattname (`.xlsx`/`.ods`), `Folie N: Titel`
(`.pptx`/`.odp`), `Seite N` (`.pdf`).

Unterstützt ohne Zusatzpakete: `.md`, `.txt`, `.csv`, `.tsv`, `.rtf`, die XML-Container
`.docx`, `.xlsx`, `.pptx` (OOXML) sowie `.odt`, `.ods`, `.odp` (OpenDocument) und als Opt-in
`.html`/`.htm` (lokale Web-Snapshots über `html.parser`, ADR-019).
`.pdf` nutzt das optionale Paket `pypdf` (rein Python, BSD-3-Clause); fehlt es, lautet der
Grund `fehlendes_paket` — nie ein Absturz, nie ein stilles Überspringen.

Festes Grund-Vokabular (zweiter Rückgabewert):
  zu_gross           Scope-Ausschluss, vor dem Lesen geprüft
  unlesbar           Ein-/Ausgabefehler (ADR-012: letzter Indexstand bleibt)
  fehlendes_paket    `.pdf` ohne installiertes `pypdf`
  verschluesselt     passwortgeschütztes OOXML/ODF/PDF
  beschaedigt        kaputter Container, ungültiges XML, ZIP-Bombe, kaputte PDF-Struktur
  leer_extrahierbar  Container valide, aber kein extrahierbarer Text (z. B. Scan-PDF)
"""
from __future__ import annotations

import csv
import hashlib
from html.parser import HTMLParser
import importlib.util
import io
import posixpath
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

TEXT_EXTS = frozenset({".md", ".txt", ".csv", ".tsv", ".rtf", ".html", ".htm"})
BINARY_EXTS = frozenset({".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".pdf"})
OFFICE_STDLIB_EXTS = frozenset({".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".csv", ".tsv", ".rtf"})
LEGACY_OFFICE_EXTS = frozenset({".doc", ".xls", ".ppt"})
UNEXTRACTABLE_REASONS = frozenset({"fehlendes_paket", "verschluesselt", "beschaedigt", "leer_extrahierbar"})

OLE2_SIG = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

# Sicherheitsgrenzen für unvertrauenswürdige Office-Container (ADR-013) und HTML-Snapshots (ADR-019)
MAX_XML_MEMBER_BYTES = 20_000_000   # 20 MB unkomprimiertes XML je Archiv-Eintrag
MAX_XML_TOTAL_BYTES = 50_000_000    # 50 MB unkomprimiertes XML gesamt je Datei
MAX_SHEET_COLS = 200                # Schutz gegen table:number-columns-repeated="16384" in Calc
MAX_SHEET_CELLS = 50_000            # Obergrenze nicht-leerer Zellen je Arbeitsmappe
MAX_RTF_DEPTH = 128
MAX_HTML_DEPTH = 128

# AO-1 (NVIDIA/auto-ontology kb_coverage.py): Unicode-Bindestriche auf ASCII `-` abbilden
_UNICODE_HYPHENS = str.maketrans({
    "\u2010": "-",   # hyphen
    "\u2011": "-",   # non-breaking hyphen
    "\u2012": "-",   # figure dash
    "\u2013": "-",   # en dash
    "\u2014": "-",   # em dash
    "\u2015": "-",   # horizontal bar
    "\u2212": "-",   # minus sign
    "\u00a0": " ",   # non-breaking space
    "\u202f": " ",   # narrow no-break space
})
_DEHYPHEN_RE = re.compile(r"([A-Za-zÄÖÜäöüß]{2,})-[ \t]*\n[ \t]*([a-zäöüß]{2,})")
_XML_UNSAFE_RE = re.compile(rb"<!(?:DOCTYPE|ENTITY)\b", re.I)

# XML-Namensräume
_NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
_NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_NS_DC = "http://purl.org/dc/elements/1.1/"
_NS_ODF_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_NS_ODF_TABLE = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
_NS_ODF_DRAW = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
_NS_ODF_PRES = "urn:oasis:names:tc:opendocument:xmlns:presentation:1.0"

_HEADING_STYLE_RE = re.compile(r"^(?:heading|überschrift|ueberschrift|titre|encabezado)\s*([1-6])$", re.I)


class _ContainerError(Exception):
    """Interner Fehler mit Grund aus dem festen Vokabular."""
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class ExtractedDoc:
    """Ergebnis der Textextraktion einer Office- oder PDF-Datei."""
    title: str
    description: str
    body: str
    truncated: bool = False


def normalize_text(text: str, *, dehyphenate: bool = False) -> str:
    """AO-1: NFC-Normalisierung, Unicode-Bindestriche → `-`, Soft-Hyphens entfernen.
    Mit dehyphenate=True (PDF) werden Worttrennungen am Zeilenende wieder zusammengefügt."""
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text).translate(_UNICODE_HYPHENS)
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", "")
    if dehyphenate:
        s = _DEHYPHEN_RE.sub(r"\1\2", s)
    return s


def cut_at_boundary(text: str, limit: int) -> tuple[str, bool]:
    """AO-5 (auto-ontology _cut): kappt bei limit sauber an Zeilen- oder Wortgrenze."""
    if limit <= 0 or len(text) <= limit:
        return text, False
    head = text[:limit]
    nl = head.rfind("\n")
    if nl > limit // 2:
        return head[:nl].rstrip(), True
    sp = head.rfind(" ")
    if sp > limit // 2:
        return head[:sp].rstrip(), True
    return head.rstrip(), True


def size_limit_for(ext: str, cfg: dict | None = None) -> int:
    """Dateigrößengrenze in Bytes: für Binärcontainer max_binary_bytes, für Text max_file_bytes."""
    corpus = (cfg or {}).get("corpus") or {}
    if ext.lower() in BINARY_EXTS:
        return int(corpus.get("max_binary_bytes", 26_214_400))
    return int(corpus.get("max_file_bytes", 600_000))


def pdf_verfuegbar() -> bool:
    """True, wenn das optionale Paket `pypdf` im aktuellen Python importierbar ist."""
    try:
        return importlib.util.find_spec("pypdf") is not None
    except (ValueError, ImportError):
        return False


def extractor_verfuegbar(ext: str) -> bool:
    """True, wenn die Endung ohne fehlendes Zusatzpaket gelesen werden kann."""
    e = ext.lower()
    if e == ".pdf":
        return pdf_verfuegbar()
    return e not in LEGACY_OFFICE_EXTS


def hash_file(path: Path, max_bytes: int) -> tuple[str | None, str | None]:
    """Streamender SHA-1 über die Rohbytes der Datei: (hex_sha, None) oder (None, 'zu_gross'|'unlesbar').
    Erspart check und unveränderten Dateien im build das Entpacken von Office-/PDF-Dateien."""
    try:
        st = path.stat()
        if st.st_size > max_bytes:
            return None, "zu_gross"
        h = hashlib.sha1()
        with path.open("rb") as f:
            while chunk := f.read(65_536):
                h.update(chunk)
        return h.hexdigest(), None
    except OSError:
        return None, "unlesbar"


# ---------- Sicheres ZIP- und XML-Lesen ----------
class _SafeZip:
    """ZIP-Leser mit Schutz gegen ZIP-Bomben (Header-Prüfung + begrenztes Stream-Lesen)."""

    def __init__(self, zf: zipfile.ZipFile):
        self.zf = zf
        self.total_read = 0
        self._names = {info.filename: info for info in zf.infolist()}

    def has(self, name: str) -> bool:
        return name in self._names

    def names(self) -> list[str]:
        return list(self._names)

    def read_bytes(self, name: str) -> bytes | None:
        info = self._names.get(name)
        if info is None:
            return None
        if info.file_size > MAX_XML_MEMBER_BYTES or self.total_read + info.file_size > MAX_XML_TOTAL_BYTES:
            raise _ContainerError("beschaedigt")
        remaining = min(MAX_XML_MEMBER_BYTES, MAX_XML_TOTAL_BYTES - self.total_read)
        try:
            with self.zf.open(info, "r") as f:
                data = f.read(remaining + 1)
        except RuntimeError as e:
            # Verschlüsselter ZIP-Eintrag ("File ... is encrypted, password required")
            if "encrypt" in str(e).lower() or "password" in str(e).lower():
                raise _ContainerError("verschluesselt") from e
            raise _ContainerError("beschaedigt") from e
        except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError) as e:
            raise _ContainerError("beschaedigt") from e
        if len(data) > remaining:
            raise _ContainerError("beschaedigt")
        self.total_read += len(data)
        return data

    def read_xml(self, name: str) -> ET.Element | None:
        data = self.read_bytes(name)
        if data is None:
            return None
        return _parse_xml_safe(data)


def _parse_xml_safe(data: bytes) -> ET.Element:
    """Parst XML mit Ablehnung von DOCTYPE/ENTITY (Defense-in-Depth gegen XML-Expansion)."""
    if _XML_UNSAFE_RE.search(data):
        raise _ContainerError("beschaedigt")
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise _ContainerError("beschaedigt") from e


def _open_zip_checked(path: Path, *, is_ooxml: bool) -> zipfile.ZipFile:
    """Öffnet einen ZIP-Container; erkennt OLE2-verschlüsseltes OOXML explizit als `verschluesselt`."""
    try:
        with path.open("rb") as f:
            head = f.read(8)
    except OSError as e:
        raise _ContainerError("unlesbar") from e
    if is_ooxml and head.startswith(OLE2_SIG):
        raise _ContainerError("verschluesselt")
    try:
        return zipfile.ZipFile(path, "r")
    except OSError as e:
        raise _ContainerError("unlesbar") from e
    except (zipfile.BadZipFile, zipfile.LargeZipFile, ValueError) as e:
        raise _ContainerError("beschaedigt") from e


def _ooxml_meta(sz: _SafeZip) -> tuple[str, str]:
    """Liest dc:title sowie dc:description/dc:subject aus docProps/core.xml."""
    root = sz.read_xml("docProps/core.xml")
    if root is None:
        return "", ""
    title = (root.findtext(f"{{{_NS_DC}}}title") or "").strip()
    desc = " ".join(x for x in (
        (root.findtext(f"{{{_NS_DC}}}description") or "").strip(),
        (root.findtext(f"{{{_NS_DC}}}subject") or "").strip(),
    ) if x)
    return normalize_text(title), normalize_text(desc)


def _odf_meta(sz: _SafeZip) -> tuple[str, str]:
    """Liest dc:title sowie dc:description/dc:subject aus meta.xml."""
    root = sz.read_xml("meta.xml")
    if root is None:
        return "", ""
    title = (root.findtext(f".//{{{_NS_DC}}}title") or "").strip()
    desc = " ".join(x for x in (
        (root.findtext(f".//{{{_NS_DC}}}description") or "").strip(),
        (root.findtext(f".//{{{_NS_DC}}}subject") or "").strip(),
    ) if x)
    return normalize_text(title), normalize_text(desc)


def _odf_check_encrypted(sz: _SafeZip) -> None:
    """Prüft META-INF/manifest.xml auf ODF-Verschlüsselung (`encryption-data`)."""
    raw = sz.read_bytes("META-INF/manifest.xml")
    if raw and b"encryption-data" in raw:
        raise _ContainerError("verschluesselt")


def _parse_rels(sz: _SafeZip, rels_path: str, base_dir: str) -> dict[str, str]:
    """Mappt OOXML-Relationship-IDs auf normalisierte Archivpfade."""
    root = sz.read_xml(rels_path)
    if root is None:
        return {}
    out: dict[str, str] = {}
    for el in root:
        if el.tag.endswith("Relationship"):
            rid = el.attrib.get("Id")
            tgt = el.attrib.get("Target")
            if rid and tgt and el.attrib.get("TargetMode", "").lower() != "external":
                full = tgt.lstrip("/") if tgt.startswith("/") else posixpath.normpath(posixpath.join(base_dir, tgt))
                out[rid] = full.lstrip("/")
    return out


# ---------- Tabellen-Formatierung (AO-5: Übersicht + selbsttragende Zeilen) ----------
def _format_table_sheet(name: str, rows: list[list[str]]) -> str:
    """Formatiert ein Tabellenblatt als Markdown-Abschnitt:
    - Überschrift `## <Blattname>`
    - Kompakte Spalten-/Zeilen-Übersicht (AO-5)
    - Selbsttragende Zeilen (`Spalte: Wert`), damit jeder 450-Zeichen-Chunk seine Spaltennamen behält."""
    cleaned = [[c.strip() for c in r] for r in rows]
    cleaned = [r for r in cleaned if any(r)]
    if not cleaned:
        return ""
    header = cleaned[0]
    data_rows = cleaned[1:]
    # Kopfzeile nur dann als Spaltennamen nutzen, wenn sie mindestens einen Text-Eintrag enthält
    has_header = bool(data_rows) and any(h and not re.fullmatch(r"[\d.,+\-%€$ ]+", h) for h in header)
    lines = [f"## {name}"]
    if has_header:
        cols = [h or f"Spalte {i + 1}" for i, h in enumerate(header)]
        non_empty_cols = [c for c in cols if c]
        lines.append(f"Spalten: {', '.join(non_empty_cols[:25])} | Zeilen: {len(data_rows)}")
        for r in data_rows:
            parts = []
            for i, val in enumerate(r):
                if not val:
                    continue
                col = cols[i] if i < len(cols) else f"Spalte {i + 1}"
                parts.append(f"{col}: {val}")
            if parts:
                lines.append(" | ".join(parts))
    else:
        lines.append(f"Zeilen: {len(cleaned)}")
        for r in cleaned:
            vals = [v for v in r if v]
            if vals:
                lines.append(" | ".join(vals))
    return "\n".join(lines)


# ---------- OOXML: .docx ----------
def _docx_heading_levels(sz: _SafeZip) -> dict[str, int]:
    """Liest Stil-IDs mit Überschriften-Ebene (1..3) aus word/styles.xml (outlineLvl + Name)."""
    levels: dict[str, int] = {}
    root = sz.read_xml("word/styles.xml")
    if root is None:
        return levels
    w = f"{{{_NS_W}}}"
    for st in root.findall(f"{w}style"):
        sid = st.attrib.get(f"{w}styleId")
        if not sid:
            continue
        ppr = st.find(f"{w}pPr")
        if ppr is not None:
            ol = ppr.find(f"{w}outlineLvl")
            if ol is not None:
                val = ol.attrib.get(f"{w}val")
                if val and val.isdigit() and 0 <= int(val) <= 5:
                    levels[sid] = min(3, int(val) + 1)
                    continue
        name_el = st.find(f"{w}name")
        if name_el is not None:
            nm = (name_el.attrib.get(f"{w}val") or "").strip()
            m = _HEADING_STYLE_RE.match(nm)
            if m:
                levels[sid] = min(3, int(m.group(1)))
            elif nm.lower() in ("title", "titel"):
                levels[sid] = 1
    return levels


def _docx_para_text(p: ET.Element) -> str:
    w = f"{{{_NS_W}}}"
    parts: list[str] = []
    for el in p.iter():
        if el.tag == f"{w}t" and el.text:
            parts.append(el.text)
        elif el.tag == f"{w}tab":
            parts.append("\t")
        elif el.tag in (f"{w}br", f"{w}cr"):
            parts.append("\n")
    return "".join(parts).strip()


def _docx_heading_level(p: ET.Element, style_levels: dict[str, int]) -> int:
    w = f"{{{_NS_W}}}"
    ppr = p.find(f"{w}pPr")
    if ppr is None:
        return 0
    ol = ppr.find(f"{w}outlineLvl")
    if ol is not None:
        val = ol.attrib.get(f"{w}val")
        if val and val.isdigit() and 0 <= int(val) <= 5:
            return min(3, int(val) + 1)
    ps = ppr.find(f"{w}pStyle")
    if ps is not None:
        sid = (ps.attrib.get(f"{w}val") or "").strip()
        if sid in style_levels:
            return style_levels[sid]
        m = _HEADING_STYLE_RE.match(sid)
        if m:
            return min(3, int(m.group(1)))
        if sid.lower() in ("title", "titel"):
            return 1
    return 0


def _docx_table_lines(tbl: ET.Element) -> list[str]:
    w = f"{{{_NS_W}}}"
    rows: list[list[str]] = []
    for tr in tbl.findall(f"{w}tr"):
        cells = []
        for tc in tr.findall(f"{w}tc"):
            txt = " ".join(_docx_para_text(p) for p in tc.findall(f".//{w}p"))
            cells.append(" ".join(txt.split()))
        if any(cells):
            rows.append(cells)
    return [" | ".join(c for c in r if c) for r in rows]


def _extract_docx(path: Path) -> ExtractedDoc:
    with _open_zip_checked(path, is_ooxml=True) as zf:
        sz = _SafeZip(zf)
        doc = sz.read_xml("word/document.xml")
        if doc is None:
            raise _ContainerError("beschaedigt")
        title, desc = _ooxml_meta(sz)
        style_levels = _docx_heading_levels(sz)
        w = f"{{{_NS_W}}}"
        body_el = doc.find(f"{w}body")
        blocks: list[str] = []
        if body_el is not None:
            for child in body_el:
                if child.tag == f"{w}p":
                    txt = _docx_para_text(child)
                    if not txt:
                        continue
                    lvl = _docx_heading_level(child, style_levels)
                    if lvl:
                        blocks.append(f"{'#' * lvl} {' '.join(txt.split())}")
                    else:
                        blocks.append(txt)
                elif child.tag == f"{w}tbl":
                    tlines = _docx_table_lines(child)
                    if tlines:
                        blocks.append("\n".join(tlines))
        # Fuß- und Endnoten anhängen (falls vorhanden)
        notes: list[str] = []
        for fn_path in ("word/footnotes.xml", "word/endnotes.xml"):
            fn_root = sz.read_xml(fn_path)
            if fn_root is None:
                continue
            for item in fn_root:
                ftype = item.attrib.get(f"{w}type", "")
                if ftype in ("separator", "continuationSeparator"):
                    continue
                txt = " ".join(_docx_para_text(p) for p in item.findall(f".//{w}p")).strip()
                if txt:
                    notes.append(txt)
        if notes:
            blocks.append("## Fußnoten\n\n" + "\n".join(notes))
        return ExtractedDoc(title=title, description=desc, body=normalize_text("\n\n".join(blocks)))


# ---------- OOXML: .xlsx ----------
def _col_ref_to_idx(ref: str) -> int:
    """Wandelt Excel-Zellbezug (`C12`) in 0-basierten Spaltenindex (`2`)."""
    col = 0
    for ch in ref:
        if "A" <= ch <= "Z":
            col = col * 26 + (ord(ch) - ord("A") + 1)
        elif "a" <= ch <= "z":
            col = col * 26 + (ord(ch) - ord("a") + 1)
        else:
            break
    return max(0, col - 1)


def _xlsx_shared_strings(sz: _SafeZip) -> list[str]:
    root = sz.read_xml("xl/sharedStrings.xml")
    if root is None:
        return []
    out: list[str] = []
    for si in root:
        if si.tag.endswith("}si") or si.tag == "si":
            out.append("".join(el.text or "" for el in si.iter() if el.tag.endswith("}t") or el.tag == "t"))
    return out


def _extract_xlsx(path: Path) -> ExtractedDoc:
    with _open_zip_checked(path, is_ooxml=True) as zf:
        sz = _SafeZip(zf)
        wb = sz.read_xml("xl/workbook.xml")
        if wb is None:
            raise _ContainerError("beschaedigt")
        title, desc = _ooxml_meta(sz)
        rels = _parse_rels(sz, "xl/_rels/workbook.xml.rels", "xl")
        sst = _xlsx_shared_strings(sz)
        sheets: list[tuple[str, str]] = []
        for el in wb.iter():
            if el.tag.endswith("}sheet") or el.tag == "sheet":
                name = el.attrib.get("name") or "Tabelle"
                rid = el.attrib.get(f"{{{_NS_R}}}id")
                target = rels.get(rid, "") if rid else ""
                if target and sz.has(target):
                    sheets.append((name, target))
        sections: list[str] = []
        total_cells = 0
        truncated = False
        for sname, spath in sheets:
            if total_cells >= MAX_SHEET_CELLS:
                truncated = True
                break
            sroot = sz.read_xml(spath)
            if sroot is None:
                continue
            rows: list[list[str]] = []
            for row_el in sroot.iter():
                if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                    continue
                row_map: dict[int, str] = {}
                next_col = 0
                for c in row_el:
                    if not (c.tag.endswith("}c") or c.tag == "c"):
                        continue
                    ref = c.attrib.get("r", "")
                    idx = _col_ref_to_idx(ref) if ref else next_col
                    next_col = idx + 1
                    if idx >= MAX_SHEET_COLS:
                        continue
                    ctype = c.attrib.get("t", "")
                    val = ""
                    if ctype == "inlineStr":
                        val = "".join(t.text or "" for t in c.iter() if t.tag.endswith("}t") or t.tag == "t")
                    else:
                        v_el = next((ch for ch in c if ch.tag.endswith("}v") or ch.tag == "v"), None)
                        raw_v = (v_el.text or "").strip() if v_el is not None else ""
                        if ctype == "s" and raw_v.isdigit():
                            si = int(raw_v)
                            val = sst[si] if 0 <= si < len(sst) else ""
                        elif ctype == "b":
                            val = "TRUE" if raw_v == "1" else "FALSE"
                        else:
                            val = raw_v
                    val = " ".join(val.split())
                    if val:
                        row_map[idx] = val
                        total_cells += 1
                if row_map:
                    max_c = max(row_map)
                    rows.append([row_map.get(i, "") for i in range(max_c + 1)])
                if total_cells >= MAX_SHEET_CELLS:
                    truncated = True
                    break
            sec = _format_table_sheet(normalize_text(sname), rows)
            if sec:
                sections.append(sec)
        return ExtractedDoc(title=title, description=desc, body=normalize_text("\n\n".join(sections)),
                            truncated=truncated)


# ---------- OOXML: .pptx ----------
def _pptx_shape_text(sp: ET.Element) -> str:
    a = f"{{{_NS_A}}}"
    paras: list[str] = []
    for p in sp.findall(f".//{a}p"):
        txt = "".join(t.text or "" for t in p.findall(f".//{a}t")).strip()
        if txt:
            paras.append(txt)
    return "\n".join(paras)


def _pptx_table_lines(tbl: ET.Element) -> list[str]:
    a = f"{{{_NS_A}}}"
    out: list[str] = []
    for tr in tbl.findall(f"{a}tr"):
        cells = []
        for tc in tr.findall(f"{a}tc"):
            txt = " ".join(t.text or "" for t in tc.findall(f".//{a}t")).strip()
            cells.append(" ".join(txt.split()))
        if any(cells):
            out.append(" | ".join(c for c in cells if c))
    return out


def _extract_pptx(path: Path) -> ExtractedDoc:
    with _open_zip_checked(path, is_ooxml=True) as zf:
        sz = _SafeZip(zf)
        pres = sz.read_xml("ppt/presentation.xml")
        if pres is None:
            raise _ContainerError("beschaedigt")
        title, desc = _ooxml_meta(sz)
        rels = _parse_rels(sz, "ppt/_rels/presentation.xml.rels", "ppt")
        p_ns, r_ns, a_ns = f"{{{_NS_P}}}", f"{{{_NS_R}}}", f"{{{_NS_A}}}"
        slide_paths: list[str] = []
        for sld_id in pres.findall(f".//{p_ns}sldId"):
            rid = sld_id.attrib.get(f"{r_ns}id")
            if rid and rid in rels and sz.has(rels[rid]):
                slide_paths.append(rels[rid])
        sections: list[str] = []
        for nr, spath in enumerate(slide_paths, 1):
            sroot = sz.read_xml(spath)
            if sroot is None:
                continue
            slide_title = ""
            parts: list[str] = []
            for sp in sroot.findall(f".//{p_ns}sp"):
                ph = sp.find(f".//{p_ns}ph")
                ph_type = ph.attrib.get("type", "") if ph is not None else ""
                if ph_type in ("sldNum", "ftr", "dt"):
                    continue
                txt = _pptx_shape_text(sp)
                if not txt:
                    continue
                if ph_type in ("title", "ctrTitle") and not slide_title:
                    slide_title = " ".join(txt.split())
                else:
                    parts.append(txt)
            for tbl in sroot.findall(f".//{a_ns}tbl"):
                tlines = _pptx_table_lines(tbl)
                if tlines:
                    parts.append("\n".join(tlines))
            # Sprechernotizen über die Slide-Relationships laden
            sdir, sfile = posixpath.split(spath)
            srels = _parse_rels(sz, posixpath.join(sdir, "_rels", f"{sfile}.rels"), sdir)
            for target in srels.values():
                if "notesSlide" in target and sz.has(target):
                    nroot = sz.read_xml(target)
                    if nroot is None:
                        continue
                    note_parts = []
                    for sp in nroot.findall(f".//{p_ns}sp"):
                        ph = sp.find(f".//{p_ns}ph")
                        ph_type = ph.attrib.get("type", "") if ph is not None else ""
                        if ph_type in ("sldNum", "sldImg", "hdr", "ftr", "dt"):
                            continue
                        ntxt = _pptx_shape_text(sp)
                        if ntxt:
                            note_parts.append(ntxt)
                    if note_parts:
                        parts.append("Notizen: " + "\n".join(note_parts))
            head = f"## Folie {nr}: {slide_title}" if slide_title else f"## Folie {nr}"
            if slide_title or parts:
                sections.append(head + ("\n\n" + "\n\n".join(parts) if parts else ""))
        return ExtractedDoc(title=title, description=desc, body=normalize_text("\n\n".join(sections)))


# ---------- OpenDocument (ODF): .odt, .ods, .odp ----------
def _odf_elem_text(el: ET.Element) -> str:
    """Liest Text inklusive <text:s>, <text:tab> und <text:line-break> in Dokumentreihenfolge."""
    t_ns = f"{{{_NS_ODF_TEXT}}}"
    parts: list[str] = []

    def walk_el(node: ET.Element):
        if node.text:
            parts.append(node.text)
        for ch in node:
            if ch.tag == f"{t_ns}s":
                cnt = ch.attrib.get(f"{t_ns}c", "1")
                parts.append(" " * min(int(cnt) if cnt.isdigit() else 1, 16))
            elif ch.tag == f"{t_ns}tab":
                parts.append("\t")
            elif ch.tag == f"{t_ns}line-break":
                parts.append("\n")
            else:
                walk_el(ch)
            if ch.tail:
                parts.append(ch.tail)

    walk_el(el)
    return "".join(parts).strip()


def _odf_table_rows(tbl: ET.Element, cell_budget: int) -> tuple[list[list[str]], int, bool]:
    """Liest ODF-Tabellenzeilen mit Schutz gegen `number-columns-repeated` und `number-rows-repeated`."""
    tb_ns = f"{{{_NS_ODF_TABLE}}}"
    t_ns = f"{{{_NS_ODF_TEXT}}}"
    rows: list[list[str]] = []
    used = 0
    truncated = False
    for tr in tbl.findall(f".//{tb_ns}table-row"):
        rep_r_raw = tr.attrib.get(f"{tb_ns}number-rows-repeated", "1")
        rep_r = int(rep_r_raw) if rep_r_raw.isdigit() else 1
        row_cells: list[str] = []
        for cell in tr:
            if cell.tag not in (f"{tb_ns}table-cell", f"{tb_ns}covered-table-cell"):
                continue
            rep_c_raw = cell.attrib.get(f"{tb_ns}number-columns-repeated", "1")
            rep_c = int(rep_c_raw) if rep_c_raw.isdigit() else 1
            txt = " ".join(_odf_elem_text(p) for p in cell.findall(f"{t_ns}p")).strip()
            txt = " ".join(txt.split())
            if not txt:
                # Leere Zellen nur begrenzt expandieren, falls danach noch Daten kommen
                add = min(rep_c, max(0, MAX_SHEET_COLS - len(row_cells)))
                if add:
                    row_cells.extend([""] * add)
            else:
                add = min(rep_c, max(0, MAX_SHEET_COLS - len(row_cells)))
                for _ in range(add):
                    row_cells.append(txt)
                    used += 1
            if len(row_cells) >= MAX_SHEET_COLS or used >= cell_budget:
                break
        # Nachfolgende leere Zellen am Zeilenende abschneiden
        while row_cells and not row_cells[-1]:
            row_cells.pop()
        if row_cells:
            # Wiederholte Datenzeilen (selten) konservativ begrenzen; leere End-Wiederholungen fallen weg
            for _ in range(min(rep_r, 50)):
                rows.append(row_cells)
                if used >= cell_budget:
                    truncated = True
                    break
        if used >= cell_budget:
            truncated = True
            break
    return rows, used, truncated


def _extract_odt(path: Path) -> ExtractedDoc:
    with _open_zip_checked(path, is_ooxml=False) as zf:
        sz = _SafeZip(zf)
        _odf_check_encrypted(sz)
        root = sz.read_xml("content.xml")
        if root is None:
            raise _ContainerError("beschaedigt")
        title, desc = _odf_meta(sz)
        t_ns, tb_ns = f"{{{_NS_ODF_TEXT}}}", f"{{{_NS_ODF_TABLE}}}"
        body = root.find(".//{urn:oasis:names:tc:opendocument:xmlns:office:1.0}text")
        blocks: list[str] = []
        if body is not None:
            for ch in body:
                if ch.tag == f"{t_ns}h":
                    txt = " ".join(_odf_elem_text(ch).split())
                    if txt:
                        lvl_raw = ch.attrib.get(f"{t_ns}outline-level", "1")
                        lvl = min(3, max(1, int(lvl_raw))) if lvl_raw.isdigit() else 1
                        blocks.append(f"{'#' * lvl} {txt}")
                elif ch.tag == f"{t_ns}p":
                    txt = _odf_elem_text(ch)
                    if txt:
                        blocks.append(txt)
                elif ch.tag == f"{t_ns}list":
                    items = [" ".join(_odf_elem_text(p).split()) for p in ch.findall(f".//{t_ns}p")]
                    items = [x for x in items if x]
                    if items:
                        blocks.append("\n".join(f"- {x}" for x in items))
                elif ch.tag == f"{tb_ns}table":
                    rows, _, _ = _odf_table_rows(ch, MAX_SHEET_CELLS)
                    tlines = [" | ".join(c for c in r if c) for r in rows if any(r)]
                    if tlines:
                        blocks.append("\n".join(tlines))
        return ExtractedDoc(title=title, description=desc, body=normalize_text("\n\n".join(blocks)))


def _extract_ods(path: Path) -> ExtractedDoc:
    with _open_zip_checked(path, is_ooxml=False) as zf:
        sz = _SafeZip(zf)
        _odf_check_encrypted(sz)
        root = sz.read_xml("content.xml")
        if root is None:
            raise _ContainerError("beschaedigt")
        title, desc = _odf_meta(sz)
        tb_ns = f"{{{_NS_ODF_TABLE}}}"
        sections: list[str] = []
        remaining = MAX_SHEET_CELLS
        truncated = False
        for tbl in root.findall(f".//{tb_ns}table"):
            if remaining <= 0:
                truncated = True
                break
            sname = tbl.attrib.get(f"{tb_ns}name") or "Tabelle"
            rows, used, trunc = _odf_table_rows(tbl, remaining)
            remaining -= used
            truncated = truncated or trunc
            sec = _format_table_sheet(normalize_text(sname), rows)
            if sec:
                sections.append(sec)
        return ExtractedDoc(title=title, description=desc, body=normalize_text("\n\n".join(sections)),
                            truncated=truncated)


def _extract_odp(path: Path) -> ExtractedDoc:
    with _open_zip_checked(path, is_ooxml=False) as zf:
        sz = _SafeZip(zf)
        _odf_check_encrypted(sz)
        root = sz.read_xml("content.xml")
        if root is None:
            raise _ContainerError("beschaedigt")
        title, desc = _odf_meta(sz)
        d_ns = f"{{{_NS_ODF_DRAW}}}"
        t_ns = f"{{{_NS_ODF_TEXT}}}"
        p_ns = f"{{{_NS_ODF_PRES}}}"
        tb_ns = f"{{{_NS_ODF_TABLE}}}"
        sections: list[str] = []
        for nr, page in enumerate(root.findall(f".//{d_ns}page"), 1):
            pname = (page.attrib.get(f"{d_ns}name") or "").strip()
            slide_title = ""
            parts: list[str] = []
            notes_el = page.find(f"{p_ns}notes")
            for ch in page:
                if ch is notes_el:
                    continue
                if ch.tag == f"{d_ns}frame":
                    cls = ch.attrib.get(f"{p_ns}class", "")
                    tbl = ch.find(f"{tb_ns}table")
                    if tbl is not None:
                        rows, _, _ = _odf_table_rows(tbl, MAX_SHEET_CELLS)
                        tlines = [" | ".join(c for c in r if c) for r in rows if any(r)]
                        if tlines:
                            parts.append("\n".join(tlines))
                        continue
                    txt = "\n".join(x for x in (_odf_elem_text(p) for p in ch.findall(f".//{t_ns}p")) if x)
                    if not txt:
                        continue
                    if cls == "title" and not slide_title:
                        slide_title = " ".join(txt.split())
                    else:
                        parts.append(txt)
            if notes_el is not None:
                ntxt = "\n".join(x for x in (_odf_elem_text(p) for p in notes_el.findall(f".//{t_ns}p")) if x)
                if ntxt:
                    parts.append("Notizen: " + ntxt)
            label = slide_title or (pname if pname and not pname.lower().startswith("page") else "")
            head = f"## Folie {nr}: {label}" if label else f"## Folie {nr}"
            if label or parts:
                sections.append(head + ("\n\n" + "\n\n".join(parts) if parts else ""))
        return ExtractedDoc(title=title, description=desc, body=normalize_text("\n\n".join(sections)))


# ---------- CSV / TSV ----------
def _decode_text_bytes(raw: bytes) -> str:
    """UTF-8 (mit optionalem BOM) mit CP1252-Fallback (deutsches Excel auf Windows)."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _extract_csv(path: Path, *, delimiter: str | None = None) -> ExtractedDoc:
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise _ContainerError("unlesbar") from e
    text = normalize_text(_decode_text_bytes(raw))
    if not text.strip():
        return ExtractedDoc(title="", description="", body="")
    if delimiter is None:
        sample = "\n".join(text.splitlines()[:10])
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = ";" if sample.count(";") > sample.count(",") else ","
    rows: list[list[str]] = []
    used = 0
    truncated = False
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    for row in reader:
        cells = [" ".join(c.split()) for c in row[:MAX_SHEET_COLS]]
        if any(cells):
            rows.append(cells)
            used += sum(1 for c in cells if c)
            if used >= MAX_SHEET_CELLS:
                truncated = True
                break
    body = _format_table_sheet(path.stem, rows)
    return ExtractedDoc(title="", description="", body=body, truncated=truncated)


# ---------- RTF (reine Standardbibliothek) ----------
_RTF_SKIP_DESTS = frozenset({
    "fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "datafield",
    "fldinst", "header", "footer", "headerl", "headerr", "headerf", "footerl",
    "footerr", "footerf", "listtable", "listoverridetable", "revtbl", "rsidtbl",
    "themedata", "colorschememapping", "latentstyles", "datastore", "xmlnstbl",
})


def _extract_rtf(path: Path) -> ExtractedDoc:
    """Kompakter zustandsbasierter RTF-Parser (Stdlib): ignoriert Meta-/Bildgruppen,
    dekodiert \\uN (Unicode) und \\'xx (CP1252), wandelt \\par/\\line/\\tab."""
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise _ContainerError("unlesbar") from e
    s = raw.decode("latin-1")
    if not s.lstrip().startswith("{\\rtf"):
        raise _ContainerError("beschaedigt")
    out: list[str] = []
    # Stack-Einträge: (uc_skip_count, ignoriere_gruppe)
    stack: list[tuple[int, bool]] = []
    uc = 1
    skip = False
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch == "{":
            if len(stack) >= MAX_RTF_DEPTH:
                raise _ContainerError("beschaedigt")
            stack.append((uc, skip))
            i += 1
            # `{\*...}` markiert optionale Zielgruppen (Metadaten/Erweiterungen)
            if i + 1 < n and s[i:i + 2] == "\\*":
                skip = True
                i += 2
        elif ch == "}":
            if stack:
                uc, skip = stack.pop()
            i += 1
        elif ch == "\\":
            i += 1
            if i >= n:
                break
            c = s[i]
            if c in ("\\", "{", "}"):
                if not skip:
                    out.append(c)
                i += 1
            elif c == "~":
                if not skip:
                    out.append(" ")
                i += 1
            elif c in ("_", "-"):
                if not skip and c == "_":
                    out.append("-")
                i += 1
            elif c == "\n" or c == "\r":
                if not skip:
                    out.append("\n")
                i += 1
            elif c == "'" and i + 2 < n:
                hx = s[i + 1:i + 3]
                i += 3
                if not skip:
                    try:
                        out.append(bytes([int(hx, 16)]).decode("cp1252", errors="ignore"))
                    except ValueError:
                        pass
            elif c.isalpha():
                j = i
                while j < n and s[j].isalpha():
                    j += 1
                word = s[i:j]
                k = j
                if k < n and s[k] == "-":
                    k += 1
                while k < n and s[k].isdigit():
                    k += 1
                param = s[j:k]
                i = k + 1 if k < n and s[k] == " " else k
                if word in _RTF_SKIP_DESTS:
                    skip = True
                elif word == "uc" and param.lstrip("-").isdigit():
                    uc = max(0, int(param))
                elif word == "u" and param.lstrip("-").isdigit():
                    cp = int(param)
                    if cp < 0:
                        cp += 65_536
                    if not skip and 0 <= cp <= 0x10FFFF:
                        out.append(chr(cp))
                    # nachfolgende Ersatzzeichen überspringen
                    rem = uc
                    while rem > 0 and i < n:
                        if s[i] == "\\" and i + 3 < n and s[i + 1] == "'":
                            i += 4
                        elif s[i] in ("{", "}"):
                            break
                        else:
                            i += 1
                        rem -= 1
                elif not skip:
                    if word in ("par", "line"):
                        out.append("\n")
                    elif word == "tab":
                        out.append(" | ")
                    elif word == "emdash":
                        out.append("-")
                    elif word == "endash":
                        out.append("-")
            else:
                i += 1
        elif ch in ("\r", "\n"):
            i += 1
        else:
            if not skip:
                out.append(ch)
            i += 1
    body = normalize_text("".join(out))
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return ExtractedDoc(title="", description="", body=body)


# ---------- PDF (optional: pypdf) ----------
def _extract_pdf(path: Path) -> ExtractedDoc:
    if not pdf_verfuegbar():
        raise _ContainerError("fehlendes_paket")
    try:
        import pypdf
    except ImportError as e:
        raise _ContainerError("fehlendes_paket") from e
    try:
        reader = pypdf.PdfReader(str(path))
    except OSError as e:
        raise _ContainerError("unlesbar") from e
    except Exception as e:
        if "encrypt" in str(e).lower() or "password" in str(e).lower():
            raise _ContainerError("verschluesselt") from e
        raise _ContainerError("beschaedigt") from e
    if getattr(reader, "is_encrypted", False):
        try:
            ok = reader.decrypt("")
        except Exception:
            ok = 0
        if not ok:
            raise _ContainerError("verschluesselt")
    title = desc = ""
    try:
        md = reader.metadata or {}
        title = normalize_text(str(md.get("/Title") or "").strip())
        desc = normalize_text(str(md.get("/Subject") or "").strip())
    except Exception:
        pass
    sections: list[str] = []
    try:
        for nr, page in enumerate(reader.pages, 1):
            txt = normalize_text(page.extract_text() or "", dehyphenate=True).strip()
            if txt:
                sections.append(f"## Seite {nr}\n\n{txt}")
    except Exception as e:
        if "encrypt" in str(e).lower() or "password" in str(e).lower():
            raise _ContainerError("verschluesselt") from e
        raise _ContainerError("beschaedigt") from e
    return ExtractedDoc(title=title, description=desc, body="\n\n".join(sections))


# ---------- HTML / HTM (reine Standardbibliothek, Opt-in via include_ext, ADR-019) ----------
_HTML_SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "template", "nav", "footer"})
_HTML_VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})
_HTML_BLOCK_TAGS = frozenset({"p", "div", "section", "article", "main", "header", "aside", "blockquote", "pre", "li", "dt", "dd"})
_HTML_HEAD_LEVELS = {"h1": 1, "h2": 2, "h3": 3, "h4": 3, "h5": 3, "h6": 3}


class _HTMLDocParser(HTMLParser):
    """Strukturerhaltender HTML-Extraktor (Stdlib): überspringt Skripte/Styles/Navigation,
    erhält Titel, Beschreibung, Überschriften (h1..h3 -> Markdown), Absätze und Tabellen."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.description = ""
        self.blocks: list[str] = []
        self._depth = 0
        self._skip_depth = 0
        self._in_title = False
        self._title_buf: list[str] = []
        self._head_level = 0
        self._buf: list[str] = []
        self._in_li = False
        self._in_table = False
        self._in_caption = False
        self._table_caption: list[str] = []
        self._table_rows: list[list[str]] = []
        self._cur_row: list[str] | None = None
        self._in_cell = False
        self._cell_buf: list[str] = []
        self._table_cells = 0
        self.truncated = False

    def _flush_buf(self, *, prefix: str = "") -> None:
        raw = " ".join("".join(self._buf).split())
        self._buf = []
        if raw:
            self.blocks.append(f"{prefix}{raw}" if prefix else raw)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t not in _HTML_VOID_TAGS:
            self._depth += 1
            if self._depth > MAX_HTML_DEPTH:
                raise _ContainerError("beschaedigt")
        if self._skip_depth > 0:
            if t not in _HTML_VOID_TAGS:
                self._skip_depth += 1
            return
        if t in _HTML_SKIP_TAGS:
            if t not in _HTML_VOID_TAGS:
                self._skip_depth = 1
            return
        if t == "meta":
            amap = {k.lower(): (v or "").strip() for k, v in attrs if k}
            if amap.get("name", "").lower() == "description" and amap.get("content") and not self.description:
                self.description = amap["content"]
            return
        if t == "title":
            self._in_title = True
            return
        if t == "br":
            if self._in_cell:
                self._cell_buf.append(" ")
            else:
                self._buf.append("\n")
            return
        if t == "table":
            self._flush_buf()
            self._in_table = True
            self._table_caption = []
            self._table_rows = []
            self._cur_row = None
            return
        if self._in_table:
            if t == "caption":
                self._in_caption = True
            elif t == "tr":
                self._cur_row = []
            elif t in ("td", "th") and self._cur_row is not None:
                self._in_cell = True
                self._cell_buf = []
            return
        if t in _HTML_HEAD_LEVELS:
            self._flush_buf()
            self._head_level = _HTML_HEAD_LEVELS[t]
        elif t == "li":
            self._flush_buf()
            self._in_li = True
        elif t in _HTML_BLOCK_TAGS:
            self._flush_buf()

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t not in _HTML_VOID_TAGS and self._depth > 0:
            self._depth -= 1
        if self._skip_depth > 0:
            if t not in _HTML_VOID_TAGS:
                self._skip_depth -= 1
            return
        if t == "title":
            self._in_title = False
            if not self.title:
                self.title = " ".join("".join(self._title_buf).split())
            self._title_buf = []
            return
        if self._in_table:
            if t == "caption":
                self._in_caption = False
            elif t in ("td", "th") and self._in_cell:
                self._in_cell = False
                if self._cur_row is not None and len(self._cur_row) < MAX_SHEET_COLS:
                    val = " ".join("".join(self._cell_buf).split())
                    self._cur_row.append(val)
                    if val:
                        self._table_cells += 1
                self._cell_buf = []
            elif t == "tr" and self._cur_row is not None:
                if any(self._cur_row):
                    if self._table_cells <= MAX_SHEET_CELLS:
                        self._table_rows.append(self._cur_row)
                    else:
                        self.truncated = True
                self._cur_row = None
            elif t == "table":
                self._in_table = False
                cap = " ".join("".join(self._table_caption).split()) or "Tabelle"
                sec = _format_table_sheet(normalize_text(cap), self._table_rows)
                if sec:
                    self.blocks.append(sec)
                self._table_rows = []
                self._table_caption = []
            return
        if t in _HTML_HEAD_LEVELS and self._head_level:
            lvl = self._head_level
            self._head_level = 0
            self._flush_buf(prefix="#" * lvl + " ")
        elif t == "li" and self._in_li:
            self._in_li = False
            self._flush_buf(prefix="- ")
        elif t in _HTML_BLOCK_TAGS:
            self._flush_buf()

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0 or not data:
            return
        if self._in_title:
            self._title_buf.append(data)
            return
        if self._in_table:
            if self._in_caption:
                self._table_caption.append(data)
            elif self._in_cell:
                self._cell_buf.append(data)
            return
        self._buf.append(data)


def _extract_html(path: Path) -> ExtractedDoc:
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise _ContainerError("unlesbar") from e
    text = _decode_text_bytes(raw)
    parser = _HTMLDocParser()
    parser.feed(text)
    parser.close()
    parser._flush_buf()
    body = normalize_text("\n\n".join(parser.blocks))
    return ExtractedDoc(title=normalize_text(parser.title), description=normalize_text(parser.description),
                        body=body, truncated=parser.truncated)


# ---------- Einheitlicher Einstieg ----------
_EXTRACTORS = {
    ".docx": _extract_docx,
    ".xlsx": _extract_xlsx,
    ".pptx": _extract_pptx,
    ".odt": _extract_odt,
    ".ods": _extract_ods,
    ".odp": _extract_odp,
    ".csv": lambda p: _extract_csv(p, delimiter=None),
    ".tsv": lambda p: _extract_csv(p, delimiter="\t"),
    ".rtf": _extract_rtf,
    ".pdf": _extract_pdf,
    ".html": _extract_html,
    ".htm": _extract_html,
}


def extract_file(
    path: Path,
    *,
    max_file_bytes: int = 600_000,
    max_binary_bytes: int = 26_214_400,
    max_extracted_chars: int = 600_000,
) -> tuple[ExtractedDoc | None, str | None]:
    """Liest eine Office-/PDF- oder Textdatei mit Größen-, Sicherheits- und Zeichengrenzen.

    Rückgabe: `(ExtractedDoc, None)` oder `(None, grund)` mit Grund aus:
    `zu_gross`, `unlesbar`, `fehlendes_paket`, `verschluesselt`, `beschaedigt`, `leer_extrahierbar`.
    """
    ext = path.suffix.lower()
    limit = max_binary_bytes if ext in BINARY_EXTS else max_file_bytes
    try:
        if path.stat().st_size > limit:
            return None, "zu_gross"
    except OSError:
        return None, "unlesbar"
    fn = _EXTRACTORS.get(ext)
    if fn is None:
        # Plaintext-Pfad (.md, .txt oder eigene Textendungen in include_ext)
        try:
            raw = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return None, "unlesbar"
        return ExtractedDoc(title="", description="", body=raw, truncated=False), None
    try:
        doc = fn(path)
    except _ContainerError as e:
        return None, e.reason
    except OSError:
        return None, "unlesbar"
    except Exception:
        return None, "beschaedigt"
    if not doc.body.strip() and not doc.title.strip():
        return None, "leer_extrahierbar"
    body, cut = cut_at_boundary(doc.body, max_extracted_chars)
    return ExtractedDoc(title=doc.title, description=doc.description, body=body,
                        truncated=doc.truncated or cut), None

"""Tests für wikitila_extract.py mit rein synthetischen Office-/PDF-Fixtures (nur Standardbibliothek).

Wird von der Gate-Datei test_wikitila.py geladen (wie test_wikitila_graph.py), damit alle Tests
über `python3 -m unittest test_wikitila` laufen.
"""
from __future__ import annotations

import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import wikitila_extract as EX


def _write_zip(path: Path, members: dict[str, str | bytes]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data.encode("utf-8") if isinstance(data, str) else data)
    return path


def make_docx(path: Path, *, title: str = "", desc: str = "", paragraphs: list[tuple[str | None, str]] | None = None,
              table: list[list[str]] | None = None, footnote: str = "") -> Path:
    """Erzeugt eine minimale, gültige .docx-Datei mit core.xml, styles.xml, document.xml und optional Fußnote."""
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    dc = "http://purl.org/dc/elements/1.1/"
    parts: list[str] = []
    for style, text in (paragraphs or []):
        ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        parts.append(f"<w:p>{ppr}<w:r><w:t>{text}</w:t></w:r></w:p>")
    if table:
        rows_xml = []
        for row in table:
            cells = "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in row)
            rows_xml.append(f"<w:tr>{cells}</w:tr>")
        parts.append(f"<w:tbl>{''.join(rows_xml)}</w:tbl>")
    members: dict[str, str | bytes] = {
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{w}"><w:body>{"".join(parts)}</w:body></w:document>',
        "word/styles.xml": (
            f'<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="{w}">'
            '<w:style w:styleId="Ueberschrift1"><w:name w:val="Überschrift 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
            '<w:style w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
            "</w:styles>"
        ),
    }
    if title or desc:
        members["docProps/core.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties '
            f'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="{dc}">'
            f"<dc:title>{title}</dc:title><dc:description>{desc}</dc:description></cp:coreProperties>"
        )
    if footnote:
        members["word/footnotes.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><w:footnotes xmlns:w="{w}">'
            '<w:footnote w:type="separator"><w:p><w:r><w:t>---</w:t></w:r></w:p></w:footnote>'
            f'<w:footnote w:id="1"><w:p><w:r><w:t>{footnote}</w:t></w:r></w:p></w:footnote>'
            "</w:footnotes>"
        )
    return _write_zip(path, members)


def make_xlsx(path: Path, sheets: dict[str, list[list[str | int]]], *, title: str = "") -> Path:
    """Erzeugt eine minimale, gültige .xlsx-Datei mit sharedStrings, workbook, rels und Arbeitsblättern."""
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    sst: list[str] = []
    sst_idx: dict[str, int] = {}

    def intern(s: str) -> int:
        if s not in sst_idx:
            sst_idx[s] = len(sst)
            sst.append(s)
        return sst_idx[s]

    members: dict[str, str | bytes] = {}
    wb_sheets, rel_items = [], []
    for i, (sname, rows) in enumerate(sheets.items(), 1):
        rid = f"rId{i}"
        wb_sheets.append(f'<sheet name="{sname}" sheetId="{i}" r:id="{rid}"/>')
        rel_items.append(f'<Relationship Id="{rid}" Type="sheet" Target="worksheets/sheet{i}.xml"/>')
        row_xml = []
        for r_nr, row in enumerate(rows, 1):
            c_xml = []
            for c_nr, val in enumerate(row):
                col = chr(ord("A") + c_nr)
                ref = f"{col}{r_nr}"
                if isinstance(val, int):
                    c_xml.append(f'<c r="{ref}"><v>{val}</v></c>')
                elif val == "":
                    continue
                else:
                    c_xml.append(f'<c r="{ref}" t="s"><v>{intern(val)}</v></c>')
            row_xml.append(f'<row r="{r_nr}">{"".join(c_xml)}</row>')
        members[f"xl/worksheets/sheet{i}.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{ns}"><sheetData>{"".join(row_xml)}</sheetData></worksheet>'
        )
    members["xl/workbook.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="{ns}" xmlns:r="{r_ns}"><sheets>{"".join(wb_sheets)}</sheets></workbook>'
    )
    members["xl/_rels/workbook.xml.rels"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{rel_ns}">{"".join(rel_items)}</Relationships>'
    )
    members["xl/sharedStrings.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="{ns}">'
        + "".join(f"<si><t>{s}</t></si>" for s in sst)
        + "</sst>"
    )
    if title:
        members["docProps/core.xml"] = (
            '<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{title}</dc:title></cp:coreProperties>"
        )
    return _write_zip(path, members)


def make_pptx(path: Path, slides: list[tuple[str, str, str]], *, title: str = "") -> Path:
    """Erzeugt eine minimale .pptx-Datei: slides = [(titel, inhalt, sprechernotiz), ...]."""
    p_ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
    a_ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
    r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    members: dict[str, str | bytes] = {}
    sld_ids, pres_rels = [], []
    for i, (stitle, body, note) in enumerate(slides, 1):
        rid = f"rId{i}"
        sld_ids.append(f'<p:sldId id="{255 + i}" r:id="{rid}"/>')
        pres_rels.append(f'<Relationship Id="{rid}" Type="slide" Target="slides/slide{i}.xml"/>')
        members[f"ppt/slides/slide{i}.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8"?><p:sld xmlns:p="{p_ns}" xmlns:a="{a_ns}"><p:cSld><p:spTree>'
            f'<p:sp><p:nvSpPr><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>{stitle}</a:t></a:r></a:p></p:txBody></p:sp>'
            f'<p:sp><p:nvSpPr><p:nvPr/></p:nvSpPr><p:txBody><a:p><a:r><a:t>{body}</a:t></a:r></a:p></p:txBody></p:sp>'
            '<p:sp><p:nvSpPr><p:nvPr><p:ph type="sldNum"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>99</a:t></a:r></a:p></p:txBody></p:sp>'
            "</p:spTree></p:cSld></p:sld>"
        )
        if note:
            members[f"ppt/slides/_rels/slide{i}.xml.rels"] = (
                f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{rel_ns}">'
                f'<Relationship Id="rId1" Type="notesSlide" Target="../notesSlides/notesSlide{i}.xml"/></Relationships>'
            )
            members[f"ppt/notesSlides/notesSlide{i}.xml"] = (
                f'<?xml version="1.0" encoding="UTF-8"?><p:notes xmlns:p="{p_ns}" xmlns:a="{a_ns}"><p:cSld><p:spTree>'
                f'<p:sp><p:nvSpPr><p:nvPr><p:ph type="body"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>{note}</a:t></a:r></a:p></p:txBody></p:sp>'
                "</p:spTree></p:cSld></p:notes>"
            )
    members["ppt/presentation.xml"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><p:presentation xmlns:p="{p_ns}" xmlns:r="{r_ns}">'
        f"<p:sldIdLst>{''.join(sld_ids)}</p:sldIdLst></p:presentation>"
    )
    members["ppt/_rels/presentation.xml.rels"] = (
        f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{rel_ns}">{"".join(pres_rels)}</Relationships>'
    )
    if title:
        members["docProps/core.xml"] = (
            '<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{title}</dc:title></cp:coreProperties>"
        )
    return _write_zip(path, members)


def make_odt(path: Path, *, title: str = "", heading: str = "", body: str = "", table: list[list[str]] | None = None) -> Path:
    o = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    t = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    tb = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
    dc = "http://purl.org/dc/elements/1.1/"
    tbl_xml = ""
    if table:
        rows = "".join(
            "<table:table-row>" + "".join(f"<table:table-cell><text:p>{c}</text:p></table:table-cell>" for c in r) + "</table:table-row>"
            for r in table
        )
        tbl_xml = f"<table:table>{rows}</table:table>"
    members = {
        "content.xml": (
            f'<?xml version="1.0" encoding="UTF-8"?><office:document-content xmlns:office="{o}" xmlns:text="{t}" xmlns:table="{tb}">'
            f'<office:body><office:text><text:h text:outline-level="2">{heading}</text:h>'
            f"<text:p>{body}</text:p>{tbl_xml}</office:text></office:body></office:document-content>"
        ),
        "meta.xml": f'<?xml version="1.0" encoding="UTF-8"?><office:document-meta xmlns:office="{o}" xmlns:dc="{dc}"><office:meta><dc:title>{title}</dc:title></office:meta></office:document-meta>',
    }
    return _write_zip(path, members)


def make_ods(path: Path, sheet_name: str, rows: list[list[str]], *, repeated_empty_cols: int = 0, repeated_empty_rows: int = 0) -> Path:
    o = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    t = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    tb = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
    row_xml = []
    for r in rows:
        cells = "".join(f"<table:table-cell><text:p>{c}</text:p></table:table-cell>" for c in r)
        if repeated_empty_cols:
            cells += f'<table:table-cell table:number-columns-repeated="{repeated_empty_cols}"/>'
        row_xml.append(f"<table:table-row>{cells}</table:table-row>")
    if repeated_empty_rows:
        row_xml.append(f'<table:table-row table:number-rows-repeated="{repeated_empty_rows}"><table:table-cell/></table:table-row>')
    return _write_zip(path, {
        "content.xml": (
            f'<?xml version="1.0" encoding="UTF-8"?><office:document-content xmlns:office="{o}" xmlns:text="{t}" xmlns:table="{tb}">'
            f'<office:body><office:spreadsheet><table:table table:name="{sheet_name}">{"".join(row_xml)}</table:table>'
            "</office:spreadsheet></office:body></office:document-content>"
        ),
    })


def make_odp(path: Path, slides: list[tuple[str, str, str]]) -> Path:
    o = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    t = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    d = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
    pr = "urn:oasis:names:tc:opendocument:xmlns:presentation:1.0"
    pages = []
    for i, (stitle, body, note) in enumerate(slides, 1):
        notes_xml = f'<presentation:notes><draw:frame><draw:text-box><text:p>{note}</text:p></draw:text-box></draw:frame></presentation:notes>' if note else ""
        pages.append(
            f'<draw:page draw:name="page{i}">'
            f'<draw:frame presentation:class="title"><draw:text-box><text:p>{stitle}</text:p></draw:text-box></draw:frame>'
            f"<draw:frame><draw:text-box><text:p>{body}</text:p></draw:text-box></draw:frame>"
            f"{notes_xml}</draw:page>"
        )
    return _write_zip(path, {
        "content.xml": (
            f'<?xml version="1.0" encoding="UTF-8"?><office:document-content xmlns:office="{o}" xmlns:text="{t}" '
            f'xmlns:draw="{d}" xmlns:presentation="{pr}"><office:body><office:presentation>{"".join(pages)}'
            "</office:presentation></office:body></office:document-content>"
        ),
    })


class TestExtract(unittest.TestCase):
    """Unit-Tests für alle Office-Extraktoren, AO-1/AO-5-Normalisierung und Sicherheitsgrenzen (ADR-013)."""

    def setUp(self):
        td = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)

    def test_docx_ueberschriften_tabelle_fussnote_und_metadaten(self):
        p = make_docx(
            self.root / "vertrag.docx",
            title="Liefervertrag 2026",
            desc="Konditionen und Kündigungsfristen",
            paragraphs=[
                ("Ueberschrift1", "Vertragsgegenstand"),
                (None, "Geliefert werden drei Preisstufen gemäss ADR\u2013001."),
                ("Heading2", "Kündigungsfrist"),
                (None, "Die Frist beträgt 30 Tage zum Quartalsende."),
            ],
            table=[["Stufe", "Preis"], ["Starter", "549 EUR"]],
            footnote="Gilt ab 01.01.2026.",
        )
        doc, why = EX.extract_file(p)
        self.assertIsNone(why)
        self.assertEqual(doc.title, "Liefervertrag 2026")
        self.assertEqual(doc.description, "Konditionen und Kündigungsfristen")
        self.assertIn("# Vertragsgegenstand", doc.body)
        self.assertIn("## Kündigungsfrist", doc.body)
        self.assertIn("ADR-001", doc.body)   # AO-1: En-Dash normalisiert
        self.assertIn("Starter | 549 EUR", doc.body)
        self.assertIn("## Fußnoten", doc.body)
        self.assertIn("Gilt ab 01.01.2026.", doc.body)

    def test_xlsx_blaetter_spaltenuebersicht_und_selbsttragende_zeilen(self):
        p = make_xlsx(self.root / "preise.xlsx", {
            "Preise 2026": [["Paket", "EUR", "Status"], ["Starter", 549, "aktiv"], ["Pro", 899, "aktiv"]],
            "Notizen": [["Hinweis"], ["Nur Jahresabrechnung"]],
        }, title="Preisliste")
        doc, why = EX.extract_file(p)
        self.assertIsNone(why)
        self.assertEqual(doc.title, "Preisliste")
        self.assertIn("## Preise 2026", doc.body)
        self.assertIn("Spalten: Paket, EUR, Status | Zeilen: 2", doc.body)   # AO-5
        self.assertIn("Paket: Starter | EUR: 549 | Status: aktiv", doc.body)
        self.assertIn("## Notizen", doc.body)
        self.assertIn("Hinweis: Nur Jahresabrechnung", doc.body)

    def test_pptx_folien_titel_und_sprechernotizen(self):
        p = make_pptx(self.root / "pitch.pptx", [
            ("Preismodell", "Starter kostet 549 EUR im Monat.", "Im Gespräch auf Jahresrabatt hinweisen."),
            ("Roadmap", "Q3 bringt direkte Office-Suche.", ""),
        ], title="Kundenpräsentation")
        doc, why = EX.extract_file(p)
        self.assertIsNone(why)
        self.assertEqual(doc.title, "Kundenpräsentation")
        self.assertIn("## Folie 1: Preismodell", doc.body)
        self.assertIn("Starter kostet 549 EUR", doc.body)
        self.assertIn("Notizen: Im Gespräch auf Jahresrabatt hinweisen.", doc.body)
        self.assertNotIn("99", doc.body)   # Foliennummer-Placeholder ausgeschlossen
        self.assertIn("## Folie 2: Roadmap", doc.body)

    def test_odt_ods_odp_mit_repeated_schutz(self):
        odt = make_odt(self.root / "handbuch.odt", title="Handbuch", heading="Sicherheit",
                       body="Index bleibt lokal.", table=[["Regel", "Wert"], ["Modus", "0600"]])
        d1, w1 = EX.extract_file(odt)
        self.assertIsNone(w1)
        self.assertEqual(d1.title, "Handbuch")
        self.assertIn("## Sicherheit", d1.body)
        self.assertIn("Modus | 0600", d1.body)

        ods = make_ods(self.root / "kalkulation.ods", "Budget",
                       [["Posten", "Betrag"], ["Server", "1200 EUR"]],
                       repeated_empty_cols=16384, repeated_empty_rows=1048576)
        d2, w2 = EX.extract_file(ods)
        self.assertIsNone(w2)
        self.assertIn("## Budget", d2.body)
        self.assertIn("Posten: Server | Betrag: 1200 EUR", d2.body)

        odp = make_odp(self.root / "slides.odp", [("Überblick", "Fokus auf Stabilität.", "Demo zeigen.")])
        d3, w3 = EX.extract_file(odp)
        self.assertIsNone(w3)
        self.assertIn("## Folie 1: Überblick", d3.body)
        self.assertIn("Notizen: Demo zeigen.", d3.body)

    def test_csv_tsv_und_cp1252_fallback(self):
        # Deutsches Excel-CSV mit Semikolon und CP1252-Umlauten
        p_csv = self.root / "kunden.csv"
        p_csv.write_bytes("Kunde;Ort;Umsatz\r\nBäckerei Müller;München;4500\r\n".encode("cp1252"))
        d1, w1 = EX.extract_file(p_csv)
        self.assertIsNone(w1)
        self.assertIn("Spalten: Kunde, Ort, Umsatz | Zeilen: 1", d1.body)
        self.assertIn("Kunde: Bäckerei Müller | Ort: München | Umsatz: 4500", d1.body)

        p_tsv = self.root / "daten.tsv"
        p_tsv.write_text("Schlüssel\tWert\nFarbe\tBlau\n", encoding="utf-8")
        d2, w2 = EX.extract_file(p_tsv)
        self.assertIsNone(w2)
        self.assertIn("Schlüssel: Farbe | Wert: Blau", d2.body)

    def test_rtf_unicode_cp1252_und_metagruppen_ignoriert(self):
        p = self.root / "notiz.rtf"
        p.write_text(
            r"{\rtf1\ansi{\fonttbl{\f0 Arial;}}{\*\generator Word}{\pict deadbeef}"
            r"K\u252?ndigung f\'fcr \'c4nderung\par Zweite Zeile\tab Wert 42}",
            encoding="latin-1",
        )
        doc, why = EX.extract_file(p)
        self.assertIsNone(why)
        self.assertIn("Kündigung für Änderung", doc.body)
        self.assertIn("Zweite Zeile | Wert 42", doc.body)
        self.assertNotIn("Arial", doc.body)
        self.assertNotIn("deadbeef", doc.body)

    def test_pdf_stub_seiten_silbentrennung_verschluesselt_und_scan(self):
        pdf = self.root / "bericht.pdf"
        pdf.write_bytes(b"%PDF-1.7\n%stub\n")

        # 1. Ohne pypdf → fehlendes_paket
        with mock.patch.object(EX, "pdf_verfuegbar", return_value=False):
            doc, why = EX.extract_file(pdf)
        self.assertIsNone(doc)
        self.assertEqual(why, "fehlendes_paket")

        # 2. Mit pypdf-Stub: Seitenüberschriften + PDF-Silbentrennung (AO-1)
        def fake_module(pages_txt, *, encrypted=False, decrypt_ok=0, title="Jahresbericht"):
            mod = types.ModuleType("pypdf")
            class _Page:
                def __init__(self, t): self._t = t
                def extract_text(self): return self._t
            class _Reader:
                def __init__(self, _path):
                    self.is_encrypted = encrypted
                    self.metadata = {"/Title": title, "/Subject": "Finanzen"}
                    self.pages = [_Page(t) for t in pages_txt]
                def decrypt(self, _pw): return decrypt_ok
            mod.PdfReader = _Reader
            return mod

        with mock.patch.object(EX, "pdf_verfuegbar", return_value=True), \
             mock.patch.dict(sys.modules, {"pypdf": fake_module(["Kündigungs-\nfrist 30 Tage.", "Gesamtumsatz 10.794 EUR."])}):
            doc, why = EX.extract_file(pdf)
        self.assertIsNone(why)
        self.assertEqual(doc.title, "Jahresbericht")
        self.assertIn("## Seite 1", doc.body)
        self.assertIn("Kündigungsfrist 30 Tage.", doc.body)
        self.assertIn("## Seite 2", doc.body)

        # 3. Passwortgeschütztes PDF → verschluesselt
        with mock.patch.object(EX, "pdf_verfuegbar", return_value=True), \
             mock.patch.dict(sys.modules, {"pypdf": fake_module([], encrypted=True, decrypt_ok=0)}):
            doc, why = EX.extract_file(pdf)
        self.assertEqual((doc, why), (None, "verschluesselt"))

        # 4. Scan-PDF (leere Seiten, leerer Titel) → leer_extrahierbar
        with mock.patch.object(EX, "pdf_verfuegbar", return_value=True), \
             mock.patch.dict(sys.modules, {"pypdf": fake_module(["   ", ""], title="")}):
            doc, why = EX.extract_file(pdf)
        self.assertEqual((doc, why), (None, "leer_extrahierbar"))

    def test_sicherheit_zipbombe_doctype_verschluesselt_und_kappung(self):
        # 1. XML mit DOCTYPE/ENTITY → beschaedigt
        xxe = _write_zip(self.root / "xxe.docx", {
            "word/document.xml": '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY x "boom">]><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>',
        })
        self.assertEqual(EX.extract_file(xxe), (None, "beschaedigt"))

        # 2. OLE2-verschlüsselte .docx → verschluesselt
        enc_docx = self.root / "geheim.docx"
        enc_docx.write_bytes(EX.OLE2_SIG + b"\x00" * 64)
        self.assertEqual(EX.extract_file(enc_docx), (None, "verschluesselt"))

        # 3. ODF mit encryption-data in META-INF/manifest.xml → verschluesselt
        enc_odt = _write_zip(self.root / "geheim.odt", {
            "META-INF/manifest.xml": "<manifest><encryption-data/></manifest>",
            "content.xml": "<office:document-content/>",
        })
        self.assertEqual(EX.extract_file(enc_odt), (None, "verschluesselt"))

        # 4. ZIP-Bombe: unkomprimiertes XML überschreitet MAX_XML_MEMBER_BYTES → beschaedigt
        bomb = _write_zip(self.root / "bombe.docx", {
            "word/document.xml": '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' + ("A" * 2048) + "</w:document>",
        })
        with mock.patch.object(EX, "MAX_XML_MEMBER_BYTES", 512):
            self.assertEqual(EX.extract_file(bomb), (None, "beschaedigt"))

        # 5. Kaputtes ZIP → beschaedigt
        broken = self.root / "kaputt.xlsx"
        broken.write_bytes(b"kein zip archiv")
        self.assertEqual(EX.extract_file(broken), (None, "beschaedigt"))

        # 6. Getrennte Größen- und Zeichenkappung (AO-5: Zeilengrenze)
        p = make_docx(self.root / "lang.docx", paragraphs=[(None, "Erste Zeile mit Fakten."), (None, "Zweite Zeile mit mehr Inhalt.")])
        doc, why = EX.extract_file(p, max_extracted_chars=30)
        self.assertIsNone(why)
        self.assertTrue(doc.truncated)
        self.assertEqual(doc.body, "Erste Zeile mit Fakten.")

    def test_hash_file_und_zu_gross(self):
        p = self.root / "bin.docx"
        p.write_bytes(b"1234567890")
        sha, why = EX.hash_file(p, max_bytes=100)
        self.assertIsNone(why)
        self.assertEqual(len(sha), 40)
        self.assertEqual(EX.hash_file(p, max_bytes=5), (None, "zu_gross"))

    def test_html_snapshot_headings_tabellen_und_sicherheit(self):
        """ADR-019 (E5): Stdlib-HTML-Extraktor erhält Titel, Beschreibung, Überschriften und Tabellen,
        entfernt script/style/nav/footer und begrenzt Verschachtelungstiefe."""
        p = self.root / "artikel.html"
        p.write_text(
            '<!doctype html><html><head><title>Agenten &amp; Werkzeuge</title>'
            '<meta name="description" content="Architektur-Snapshot.">'
            '<style>body{color:red}</style><script>var secret = "NOPE";</script></head>'
            '<body><nav><a href="/">Menü</a></nav><main>'
            '<h1>Agenten-Architektur</h1><p>Deterministischer Code zuerst.</p>'
            '<h2>Preise</h2>'
            '<table><caption>Pakete</caption><tr><th>Paket</th><th>Preis</th></tr>'
            '<tr><td>Starter</td><td>549 EUR</td></tr></table>'
            '</main><footer>Impressum</footer></body></html>',
            encoding="utf-8",
        )
        doc, why = EX.extract_file(p)
        self.assertIsNone(why)
        self.assertEqual(doc.title, "Agenten & Werkzeuge")
        self.assertEqual(doc.description, "Architektur-Snapshot.")
        self.assertIn("# Agenten-Architektur", doc.body)
        self.assertIn("Deterministischer Code zuerst.", doc.body)
        self.assertIn("## Preise", doc.body)
        self.assertIn("Paket: Starter | Preis: 549 EUR", doc.body)
        for raus in ("NOPE", "color:red", "Menü", "Impressum"):
            self.assertNotIn(raus, doc.body)

        # Verschachtelungstiefe überschritten → beschaedigt
        deep = self.root / "tief.htm"
        deep.write_text("<div>" * (EX.MAX_HTML_DEPTH + 10) + "x" + "</div>" * (EX.MAX_HTML_DEPTH + 10), encoding="utf-8")
        self.assertEqual(EX.extract_file(deep), (None, "beschaedigt"))


if __name__ == "__main__":
    unittest.main()

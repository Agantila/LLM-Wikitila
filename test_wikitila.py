"""Tests für wikitila.py mit einem synthetischen Mini-Korpus (keine Vault-Daten, kein Ollama).

Aufruf: python3 -m unittest test_wikitila -v   (im Repo-Wurzelordner)
Enthält die Graph-Tests aus test_wikitila_graph (Stubs für graphify und chat): eine Gate-Datei.
"""
import argparse, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

import validate_catalog as VC
import wikitila as W
import wikitila_extract as EX
from test_wikitila_extract import TestExtract, make_docx, make_odp, make_ods, make_odt, make_pptx, make_xlsx  # noqa: F401
from test_wikitila_graph import TestGraph, TestGraphBackend  # noqa: F401  — müssen im Namensraum stehen, damit unittest sie findet


def make(root: Path, files: dict):
    for rel, txt in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")


def neues_verzeichnis(case: unittest.TestCase) -> Path:
    """Temp-Ordner eines Tests. Das Aufräumen ist der erste angemeldete Cleanup, und cleanups laufen in
    umgekehrter Reihenfolge: Verbindungen schließen zuerst. Unter Windows ließe sich der Ordner sonst nicht
    löschen, solange index.db noch offen ist (33 Fehlalarme in der Partnerinstallation, Befund F16)."""
    d = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    case.addCleanup(d.cleanup)
    return Path(d.name)


def symlinks_verfuegbar() -> bool:
    """Symbolische Links verlangen unter Windows ein Recht; ohne bleibt der Test aus, statt zu scheitern."""
    try:
        with tempfile.TemporaryDirectory() as d:
            os.symlink(Path(d) / "ziel", Path(d) / "link")
        return True
    except (OSError, NotImplementedError, AttributeError):
        return False


# Der Testprozess schreibt UTF-8: Die Befehle drucken deutsche Texte, und unter einer ASCII-Codepage
# (C-Locale, Windows ohne UTF-8-Vorgabe) bricht `print` sonst mit UnicodeEncodeError ab. Dass die CLI
# selbst UTF-8 spricht, prüft ein Subprozess-Test (TestBetrieb.test_cli_schreibt_utf8_in_pipes).
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8")


CORPUS = {
    "01_Strategie/Preise.md": "---\ntitle: Preise\nstatus: superseded\nsuperseded_by: Preise_neu.md\n---\n# Preise\n\nDer Starter kostet 299 EUR.\n",
    "01_Strategie/Preise_neu.md": "# Preise neu\n\nDer Starter kostet 549 EUR. Siehe auch Preise.md und ADR-001.\n",
    "00_Projektmanagement/ADR/ADR-001-Preisstufen.md": "# ADR-001 Preisstufen\n\nEntscheidung zu drei Preisstufen.\n",
    "06_Marketing/TikTok_Specs.md": "# TikTok Specs\n\n## Safe Zones\n\nOben 10 Prozent, unten 20 Prozent frei halten.\n\n## Schrift\n\nBai Jamjuree.\n",
    "09_Personal/Zugang.md": "# Zugang\n\napi_key: sk-abcdefghijklmnopqrstuvwxyz123456\nPasswort: geheim123456\n",
    "node_modules/x/readme.md": "# Fremdcode\n\nSafe Zones in Fremdcode.\n",
    "Archiv/alt.md": "# Alt\n\nSafe Zones alt.\n",
    ".graphifyignore": "Archiv/\n*Template_*.md\n",
}


class T(unittest.TestCase):
    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, CORPUS)
        self.cfg = W.load_cfg(self.root)

    def build(self):
        W.cmd_build(self.root, self.cfg)
        c = W.connect(self.root, self.cfg)
        self.addCleanup(c.close)
        return c

    def test_ignore_and_sensitive_findable(self):
        c = self.build()
        paths = {p for (p,) in c.execute("select path from files")}
        self.assertNotIn("Archiv/alt.md", paths)
        self.assertNotIn("node_modules/x/readme.md", paths)
        self.assertIn("09_Personal/Zugang.md", paths)  # sensible Ordner bleiben auffindbar

    def test_search_finds_section_and_heading(self):
        c = self.build()
        r = W.search(c, self.cfg, "Welche Safe Zones gelten für TikTok?", 3)["results"]
        self.assertEqual(r[0]["path"], "06_Marketing/TikTok_Specs.md")
        self.assertEqual(r[0]["heading"], "Safe Zones")

    def test_passages_return_best_chunks(self):
        c = self.build()
        r = W.search(c, self.cfg, "Safe Zones TikTok Schrift", 3)["results"]
        self.assertIn("passages", r[0])
        self.assertTrue(1 <= len(r[0]["passages"]) <= 3)
        self.assertEqual(r[0]["passages"][0]["heading"], r[0]["heading"])
        joined = " ".join(p["heading"] + " " + p["body"] for p in r[0]["passages"])
        self.assertIn("20 Prozent", joined)

    def test_manifest_reports_coverage(self):
        self.build()
        W.cmd_manifest(self.root, self.cfg, None)
        mf = self.root / ".wikitila" / "source_manifest.json"
        self.assertTrue(mf.exists())
        m = json.loads(mf.read_text(encoding="utf-8"))
        self.assertGreaterEqual(m["totals"]["indexed"], 1)
        self.assertIn(".md", m["indexed_by_ext"])
        self.assertGreaterEqual(m["totals"]["on_disk"], m["totals"]["indexed"])  # .graphifyignore selbst ist nicht indexiert

    def test_authority_register_supersession(self):
        (self.root / "authority_register.json").write_text(json.dumps({
            "entries": [{"id": "preise", "scope": "Preise", "canonical": "01_Strategie/Preise_neu.md",
                         "authority": "canonical", "owner": "Owner", "verified_at": "2026-11-14",
                         "stale_after": None, "supersedes": ["01_Strategie/Preise.md"], "status": "accepted",
                         "authority_confirmed": True, "note": ""}]}), encoding="utf-8")
        cfg = W.load_cfg(self.root)   # neu laden, damit das Register gelesen wird
        c = self.build()
        r = W.search(c, cfg, "Starter kostet EUR", 5)["results"]
        paths = [h["path"] for h in r]
        self.assertIn("01_Strategie/Preise_neu.md", paths)
        neu = next(h for h in r if h["path"] == "01_Strategie/Preise_neu.md")
        alt = next(h for h in r if h["path"] == "01_Strategie/Preise.md")
        self.assertTrue(neu["canonical"])
        self.assertEqual(alt["superseded_by"], "01_Strategie/Preise_neu.md")
        self.assertLess(paths.index("01_Strategie/Preise_neu.md"), paths.index("01_Strategie/Preise.md"))

    def test_authority_register_scope_surfaces_canonical(self):
        (self.root / "authority_register.json").write_text(json.dumps({
            "entries": [{"id": "such-architektur", "scope": "Such-Architektur des Vaults",
                         "canonical": "00_Projektmanagement/ADR/ADR-001-Preisstufen.md",
                         "authority": "canonical", "owner": "Owner", "verified_at": "2026-11-14",
                         "stale_after": None, "supersedes": [], "status": "accepted",
                         "authority_confirmed": True, "note": ""}]}), encoding="utf-8")
        cfg = W.load_cfg(self.root)
        c = self.build()
        r = W.search(c, cfg, "Welche Such Architektur nutzt der Vault?", 5)["results"]
        self.assertIn("00_Projektmanagement/ADR/ADR-001-Preisstufen.md", [h["path"] for h in r])

    def test_authority_confirmed_boost_beats_unconfirmed_scope(self):
        # Gleicher scope-Trigger zweimal: confirmed hebt über unconfirmed (RRF-Bodenwert vs. Spitzenniveau)
        (self.root / "authority_register.json").write_text(json.dumps({
            "entries": [
                {"id": "thema-confirmed", "scope": "Safe Zones Reels Overlay Abstaende",
                 "canonical": "01_Strategie/Preise_neu.md",
                 "authority": "canonical", "owner": "Owner", "verified_at": "2026-11-14", "stale_after": None,
                 "supersedes": [], "status": "accepted", "authority_confirmed": True, "note": ""},
                {"id": "thema-proposal", "scope": "Safe Zones Reels Overlay Abstaende",
                 "canonical": "00_Projektmanagement/ADR/ADR-001-Preisstufen.md",
                 "authority": "canonical", "owner": "Owner", "verified_at": "2026-11-14", "stale_after": None,
                 "supersedes": [], "status": "proposed", "authority_confirmed": False, "note": ""},
            ]}), encoding="utf-8")
        cfg = W.load_cfg(self.root)
        c = self.build()
        r = W.search(c, cfg, "Safe Zones Reels Overlay", 5)["results"]
        paths = [h["path"] for h in r]
        self.assertIn("01_Strategie/Preise_neu.md", paths)
        self.assertIn("00_Projektmanagement/ADR/ADR-001-Preisstufen.md", paths)
        self.assertLess(paths.index("01_Strategie/Preise_neu.md"), paths.index("00_Projektmanagement/ADR/ADR-001-Preisstufen.md"))

    def test_answer_gate_status(self):
        c = self.build()
        self.assertEqual(W.search(c, self.cfg, "Sauerteig backen", 3)["answer_status"], "nicht_belegt")
        self.assertEqual(W.search(c, self.cfg, "Safe Zones TikTok", 3)["answer_status"], "belegt")
        self.assertEqual(W.search(c, self.cfg, "Starter kostet EUR", 3)["answer_status"], "widersprüchlich")

    def test_check_reports_drift(self):
        self.build()
        self.assertFalse(W.cmd_check(self.root, self.cfg, None))          # aktuell -> kein Drift
        (self.root / "06_Marketing/Neu.md").write_text("# Neu\n\nEin neuer Text über Reels.\n", encoding="utf-8")
        self.assertTrue(W.cmd_check(self.root, self.cfg, None))           # neue Datei -> Drift
        self.build()
        self.assertFalse(W.cmd_check(self.root, self.cfg, None))          # nach build -> kein Drift

    def test_stem_prefix_matches_inflection(self):
        c = self.build()
        r = W.search(c, self.cfg, "Preisstufe Entscheidungen", 3)["results"]
        self.assertEqual(r[0]["path"], "00_Projektmanagement/ADR/ADR-001-Preisstufen.md")

    def test_link_graph_and_adr_edges(self):
        c = self.build()
        n = c.execute("select count(*) from links where a='01_Strategie/Preise_neu.md'").fetchone()[0]
        self.assertGreaterEqual(n, 2)  # Preise.md und ADR-001

    def test_superseded_is_demoted_and_flagged(self):
        c = self.build()
        r = W.search(c, self.cfg, "Starter kostet EUR", 3)["results"]
        self.assertEqual(r[0]["path"], "01_Strategie/Preise_neu.md")
        old = next(h for h in r if h["path"] == "01_Strategie/Preise.md")
        self.assertEqual(old["superseded_by"], "Preise_neu.md")

    def test_secrets_are_masked_in_snippets(self):
        c = self.build()
        r = W.search(c, self.cfg, "api_key Passwort Zugang", 3)["results"]
        snip = " ".join(h["snippet"] for h in r)
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz123456", snip)
        self.assertNotIn("geheim123456", snip)
        self.assertIn("[maskiert]", snip)

    def test_incremental_build(self):
        self.build()
        (self.root / "06_Marketing/Neu.md").write_text("# Neu\n\nEin neuer Text über Reels.\n", encoding="utf-8")
        (self.root / "01_Strategie/Preise_neu.md").unlink()
        c = self.build()
        paths = {p for (p,) in c.execute("select path from files")}
        self.assertIn("06_Marketing/Neu.md", paths)
        self.assertNotIn("01_Strategie/Preise_neu.md", paths)
        self.assertEqual(c.execute("select count(*) from t where path='01_Strategie/Preise_neu.md'").fetchone()[0], 0)

    def test_graphify_entities_boost_sharing_docs(self):
        g = {"nodes": [
            {"id": "doc_a", "file_type": "document", "source_file": "06_Marketing/TikTok_Specs.md", "label": "A"},
            {"id": "doc_b", "file_type": "document", "source_file": "01_Strategie/Preise_neu.md", "label": "B"},
            {"id": "ent_x", "file_type": "concept", "label": "Bai Jamjuree", "source_file": "x"}],
            "links": [{"source": "doc_a", "target": "ent_x", "relation": "references"},
                      {"source": "ent_x", "target": "doc_b", "relation": "references"}]}  # zweite Kante vertauscht
        (self.root / "graphify-out").mkdir()
        (self.root / "graphify-out/graph.json").write_text(json.dumps(g), encoding="utf-8")
        c = self.build()
        self.assertEqual(c.execute("select count(*) from ent").fetchone()[0], 2)
        r = W.search(c, self.cfg, "Safe Zones TikTok", 5)["results"]
        b = next(h for h in r if h["path"] == "01_Strategie/Preise_neu.md")
        self.assertTrue(any("teilt" in w for w in b["why"]))

    def test_tiny_file_is_still_findable(self):
        (self.root / "06_Marketing/Kurz.md").write_text("# Flyer Kickoff\n", encoding="utf-8")
        c = self.build()
        r = W.search(c, self.cfg, "Flyer Kickoff", 3)["results"]
        self.assertEqual(r[0]["path"], "06_Marketing/Kurz.md")

    def test_decision_systemone_contract_with_mock_server(self):
        import http.server, threading

        seen = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path, body))
                p = 0.95 if "Safe Zones" in body["state"]["passage"] else 0.05
                out = json.dumps({"answers": {"relevant": {"type": "noul", "noul": p}}}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
                self.wfile.write(out)

            def log_message(self, *a):
                pass

        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = self.build()
            cfg = W.merge(self.cfg, {"decision": {"enabled": True, "backend": "systemone", "model": "laya:latest",
                                                  "url": f"http://127.0.0.1:{srv.server_address[1]}"}})
            res = W.search(c, cfg, "Safe Zones TikTok", 3)
            self.assertEqual(res["note"], "Decision-Modell angewendet")
            self.assertEqual(res["results"][0]["path"], "06_Marketing/TikTok_Specs.md")
            self.assertTrue(all(p == "/v1/systemone" for p, _ in seen))
            self.assertEqual(seen[0][1]["questions"]["relevant"]["type"], "noul")
            self.assertEqual(seen[0][1].get("model"), "laya:latest")
        finally:
            srv.shutdown(); srv.server_close()

    def test_decision_failure_falls_back_to_ranking(self):
        c = self.build()
        cfg = W.merge(self.cfg, {"decision": {"enabled": True, "model": "gibt-es-nicht", "url": "http://127.0.0.1:1"}})
        res = W.search(c, cfg, "Safe Zones TikTok", 3)
        self.assertIn("Rückfall", res["note"])
        self.assertEqual(res["results"][0]["path"], "06_Marketing/TikTok_Specs.md")

    def test_embedding_failure_keeps_bm25(self):
        c = self.build()
        cfg = W.merge(self.cfg, {"embedding": {"enabled": True, "url": "http://127.0.0.1:1"}})
        res = W.search(c, cfg, "Safe Zones TikTok", 3)
        self.assertEqual(res["results"][0]["path"], "06_Marketing/TikTok_Specs.md")


    # ---------- Review 2026-11-15 (F1–F13), siehe pm/plans/2026-11-15-review-fixes.md ----------

    def test_f1_example_config_uses_wikitila_dir(self):
        import tomllib
        here = Path(__file__).resolve().parent
        ex = tomllib.loads((here / "config.example.toml").read_text(encoding="utf-8"))
        self.assertEqual(ex["index"]["db"], W.DEFAULTS["index"]["db"])
        self.assertTrue(ex["index"]["db"].startswith(".wikitila/"))
        self.assertIn(".wikitila/", ex["corpus"]["extra_ignore"])

    def test_f2_secret_in_first_line_masked_everywhere(self):
        (self.root / "09_Personal/Notiz.md").write_text(
            "token: Zx9fakeSECRETvalue12345\n\nNotiz zur Lieferantenliste mit weiteren Details zum Projekt.\n", encoding="utf-8")
        c = self.build()
        res = W.search(c, self.cfg, "Lieferantenliste", 3)
        dump = json.dumps(res, ensure_ascii=False)
        self.assertNotIn("Zx9fakeSECRETvalue12345", dump)
        self.assertEqual(res["results"][0]["path"], "09_Personal/Notiz.md")

    def test_f3_chunks_mapping_stays_consistent(self):
        c = self.build()
        n = lambda q: c.execute(q).fetchone()[0]
        self.assertEqual(n("select count(*) from t"), n("select count(*) from chunks"))
        (self.root / "06_Marketing/TikTok_Specs.md").write_text("# TikTok Specs\n\n## Neu\n\nNur noch ein Abschnitt mit genug Text.\n", encoding="utf-8")
        (self.root / "01_Strategie/Preise.md").unlink()
        c = self.build()
        self.assertEqual(n("select count(*) from t"), n("select count(*) from chunks"))
        self.assertEqual(n("select count(*) from chunks c left join t on t.rowid=c.cid where t.rowid is null"), 0)
        self.assertEqual(n("select count(*) from chunks where path='01_Strategie/Preise.md'"), 0)
        self.assertEqual(n("select count(*) from chunks where path='06_Marketing/TikTok_Specs.md'"), 1)

    def test_f3_migration_of_old_index(self):
        c = self.build()
        c.execute("drop table chunks"); c.execute("delete from meta where k='schema'"); c.commit(); c.close()
        c = W.connect(self.root, self.cfg)
        self.addCleanup(c.close)
        self.assertEqual(c.execute("select count(*) from chunks").fetchone()[0], c.execute("select count(*) from t").fetchone()[0])
        self.assertEqual(W.search(c, self.cfg, "Safe Zones TikTok", 3)["results"][0]["path"], "06_Marketing/TikTok_Specs.md")

    def test_f5_broken_register_warns(self):
        (self.root / "authority_register.json").write_text("{kaputt", encoding="utf-8")
        cfg = W.load_cfg(self.root)
        res = W.search(self.build(), cfg, "Safe Zones TikTok", 3)
        self.assertTrue(any("Authority-Register" in w for w in res["warnings"]))

    def test_f5_register_wrong_types_do_not_crash(self):
        for data in ([], {"entries": "x"}, {"entries": [1, {"canonical": 5}, {"canonical": "06_Marketing/TikTok_Specs.md",
                                                                               "stale_after": 20250101, "value": "Safe",
                                                                               "supersedes": "x", "id": 3}]}):
            (self.root / "authority_register.json").write_text(json.dumps(data), encoding="utf-8")
            cfg = W.load_cfg(self.root)
            res = W.search(self.build(), cfg, "Safe Zones TikTok", 3)
            self.assertTrue(res["warnings"], data)
            self.assertEqual(res["results"][0]["path"], "06_Marketing/TikTok_Specs.md")

    def test_f6_missing_or_empty_index_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = W.load_cfg(root)
            with self.assertRaises(W.WikitilaError):
                W.require_index(root, cfg)
            self.assertFalse((root / ".wikitila").exists())   # Lesebefehle legen nichts an
            W.cmd_build(root, cfg)                              # leerer Ordner -> leerer Index
            with self.assertRaises(W.WikitilaError):
                W.require_index(root, cfg)

    def test_f6_cli_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            here = Path(__file__).resolve().parent
            r = subprocess.run([sys.executable, str(here / "wikitila.py"), "--root", d, "search", "x"],
                               capture_output=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)
            self.assertIn("build", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    @unittest.skipUnless(symlinks_verfuegbar(), "Symbolische Links brauchen unter Windows ein Recht")
    def test_f7_f8_symlinks_outside_root_and_broken(self):
        with tempfile.TemporaryDirectory() as outside:
            (Path(outside) / "x.md").write_text("# Aussen\n\nMarmelade Rezept außerhalb des Ordners mit Text.\n", encoding="utf-8")
            os.symlink(Path(outside) / "x.md", self.root / "link.md")
            os.symlink(self.root / "fehlt.md", self.root / "kaputt.md")
            (self.root / "intern.md").symlink_to(self.root / "06_Marketing/TikTok_Specs.md")
            c = self.build()
            paths = {p for (p,) in c.execute("select path from files")}
            self.assertNotIn("link.md", paths)
            self.assertNotIn("kaputt.md", paths)
            self.assertIn("intern.md", paths)                   # Symlink innerhalb des Ordners bleibt erlaubt
            W.cmd_manifest(self.root, self.cfg, None)            # darf nicht abbrechen
            m = json.loads((self.root / ".wikitila/source_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(m["totals"]["symlink_outside_root"], 2)

    def test_f9_broken_toml_is_clear_error(self):
        (self.root / "wikitila.toml").write_text("[rank\n", encoding="utf-8")
        with self.assertRaises(W.WikitilaError):
            W.load_cfg(self.root)

    def test_f9_broken_graph_json_does_not_stop_build(self):
        (self.root / "graphify-out").mkdir()
        (self.root / "graphify-out/graph.json").write_text("{x", encoding="utf-8")
        c = self.build()
        self.assertGreater(c.execute("select count(*) from files").fetchone()[0], 0)
        self.assertEqual(c.execute("select count(*) from ent").fetchone()[0], 0)

    def test_f10_oversized_file_skipped_by_bytes(self):
        (self.root / "gross.md").write_text("# Gross\n\n" + "ä" * (W.MAX_FILE_BYTES // 2 + 10), encoding="utf-8")
        c = self.build()
        self.assertNotIn("gross.md", {p for (p,) in c.execute("select path from files")})
        self.assertFalse(W.cmd_check(self.root, self.cfg, None))   # check zählt gleich wie build

    def test_f11_superseded_penalty_applied_once(self):
        c = self.build()
        q = "Starter kostet EUR"
        score = lambda cfg: next(h["score"] for h in W.search(c, cfg, q, 5)["results"] if h["path"] == "01_Strategie/Preise.md")
        only_fm = score(self.cfg)
        (self.root / "authority_register.json").write_text(json.dumps({"entries": [{
            "id": "p", "canonical": "01_Strategie/Preise_neu.md", "supersedes": ["01_Strategie/Preise.md"],
            "authority": "canonical", "authority_confirmed": True}]}), encoding="utf-8")
        both = score(W.load_cfg(self.root))
        self.assertAlmostEqual(only_fm, both, places=5)

    def test_f13_demo_corpus_reproduces_example_catalog(self):
        here = Path(__file__).resolve().parent
        root = neues_verzeichnis(self) / "demo"
        shutil.copytree(here / "examples/demo-corpus", root, ignore=shutil.ignore_patterns(".wikitila"))
        cfg = W.load_cfg(root)
        W.cmd_build(root, cfg)
        with contextlib_closing(W.require_index(root, cfg)) as c:
            for line in (here / "golden_catalog.example.jsonl").read_text(encoding="utf-8").splitlines():
                g = json.loads(line)
                if g["kind"] in ("positiv", "authority"):
                    paths = [h["path"] for h in W.search(c, cfg, g["q"], 10)["results"]]
                    self.assertTrue(set(g["expect"]) & set(paths), g["q"])

    # ---------- Qualität/Suchsicht (Plan 2026-11-25, P1–P5) ----------

    def test_numeric_tokens_kept(self):
        self.assertEqual(W.tokens("Preis 1.199 EUR"), ["preis", "199", "eur"])
        self.assertEqual(W.tokens("Stand 10.794 Knoten"), ["stand", "10", "794", "knoten"])

    def test_frontmatter_status_searchable(self):
        (self.root / "06_Marketing/Preisbeschluss.md").write_text(
            "---\ntitle: Preisbeschluss\nstatus: proposed\n---\n# Preisbeschluss\n\nDie Erhöhung ist noch nicht verbindlich.\n", encoding="utf-8")
        c = self.build()
        r = W.search(c, self.cfg, "Preisbeschluss proposed", 5)["results"]
        self.assertEqual(r[0]["path"], "06_Marketing/Preisbeschluss.md")

    def test_authority_value_chunks_preferred_and_metadata(self):
        (self.root / "06_Marketing/Preise_Multi.md").write_text(
            "# Preise\n\n## Einleitung\n\nViele Details zum Produkt und seinen Stufen.\n\n## Aktuell\n\nDer Preis beträgt 549 EUR heute.\n\n## Alt\n\nFrüher waren es 299 EUR.\n", encoding="utf-8")
        (self.root / "authority_register.json").write_text(json.dumps({
            "entries": [{"id": "preise", "scope": "Preise", "canonical": "06_Marketing/Preise_Multi.md",
                         "authority": "canonical", "verified_at": "2026-11-14", "stale_after": None,
                         "supersedes": [], "status": "accepted", "authority_confirmed": True,
                         "value": ["549"]}]}), encoding="utf-8")
        cfg = W.load_cfg(self.root)
        c = self.build()
        top = W.search(c, cfg, "Preise Produkt Details", 5)["results"][0]
        self.assertEqual(top["path"], "06_Marketing/Preise_Multi.md")
        joined = " ".join(p["heading"] + " " + p["body"] for p in top["passages"])
        self.assertIn("549", joined)
        self.assertEqual(top["authority"], "canonical")
        self.assertEqual(top["verified_at"], "2026-11-14")

    def test_authority_value_slash_separated(self):
        (self.root / "06_Marketing/Preise_Kompakt.md").write_text(
            "# Preise\n\n## Übersicht\n\nDrei Produktstufen mit unterschiedlichen Preisen für verschiedene Zielgruppen.\n\n"
            "## Starter\n\nDas Starter-Paket kostet 549 EUR monatlich und enthält Basis-Features.\n\n"
            "## Pro\n\nDas Pro-Paket kostet 899 EUR monatlich mit erweiterten Features.\n\n"
            "## Premium\n\nDas Premium-Paket kostet 1.199 EUR monatlich mit allen Features.\n", encoding="utf-8")
        (self.root / "authority_register.json").write_text(json.dumps({
            "entries": [{"id": "preise", "scope": "Preise", "canonical": "06_Marketing/Preise_Kompakt.md",
                         "authority": "canonical", "verified_at": "2026-11-14", "stale_after": None,
                         "supersedes": [], "status": "proposed", "authority_confirmed": False,
                         "value": ["549/899/1.199"]}]}), encoding="utf-8")
        cfg = W.load_cfg(self.root)
        c = self.build()
        res = W.search(c, cfg, "Preise Produktstufen Zielgruppen", 5)["results"]
        # Absicht: der Register-Wert-Chunk steht in den Passagen der kanonischen Datei (B-015).
        # Rang 1 ist hier nicht Gegenstand: im Mini-Korpus entscheidet ein Graph-Bonus von 0,001
        # zwischen den beiden Top-Dateien (seit B-010 zählt nur der beste Chunk je Datei).
        top = next(h for h in res if h["path"] == "06_Marketing/Preise_Kompakt.md")
        self.assertLessEqual(res.index(top), 1)
        joined = " ".join(p["heading"] + " " + p["body"] for p in top["passages"])
        self.assertIn("549", joined)

    def test_coverage_grade_near_topic_negative(self):
        (self.root / "06_Marketing/pinterest.md").write_text(
            "# Pinterest\n\nPinterest ist eine weitere Plattform.\n", encoding="utf-8")
        c = self.build()
        res = W.search(c, self.cfg, "Welche Safe Zones gelten für Pinterest?", 3)
        self.assertLess(res["term_coverage"], 1.0)
        self.assertIn("pinterest", res["uncovered"])
        full = W.search(c, self.cfg, "Safe Zones TikTok Prozent", 3)
        self.assertEqual(full["term_coverage"], 1.0)

    def test_trace_and_gate_reason(self):
        c = self.build()
        res = W.search(c, self.cfg, "Starter kostet EUR", 3)
        self.assertEqual(res["answer_status"], "widersprüchlich")
        self.assertIn("trace", res)
        self.assertEqual(res["trace"]["query_tokens"], W.tokens("Starter kostet EUR"))
        self.assertIn("abgelöste Quelle", res["trace"]["gate"])

    def test_short_section_with_heading_is_indexed(self):
        (self.root / "06_Marketing/Schrift.md").write_text(
            "# Fonts\n\n## Hauptschrift\n\nBai Jamjuree.\n", encoding="utf-8")
        c = self.build()
        r = W.search(c, self.cfg, "Bai Jamjuree", 3)["results"]
        self.assertEqual(r[0]["path"], "06_Marketing/Schrift.md")


class TestLint(unittest.TestCase):
    """Schreibseite (Plan 2026-11-27, B-020): lint prüft Frontmatter mit derselben
    Sicht wie der Index (parse_doc), zweistufig Verstoss/Hinweis."""

    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, {
            "konform.md": "---\ntitle: Preise\ndescription: \"Aktuelle Preise.\"\nstatus: draft\n---\n# Preise\n\nText.\n",
            "ohne_fm.md": "# Ohne Frontmatter\n\nText.\n",
            "ohne_description.md": "---\ntitle: Nur Titel\n---\n# Titel\n\nText.\n",
            "doppelpunkt.md": "---\ntitle: Runbook\ndescription: Anleitung für Produktionen: Schritt eins\n---\n# Runbook\n\nText.\n",
            "status_frei.md": "---\ntitle: Entscheid\ndescription: \"Beschluss.\"\nstatus: accepted\n---\n# X\n\nText.\n",
            "copy_social.md": "# Copy\n\nText ohne Frontmatter.\n",
        })
        self.cfg = W.load_cfg(self.root)

    def test_konform(self):
        errors, notes = W.lint_text((self.root / "konform.md").read_text(encoding="utf-8"), self.cfg)
        self.assertEqual(errors, [])
        self.assertEqual(notes, [])

    def test_kein_frontmatter_ist_verstoss(self):
        errors, _ = W.lint_text((self.root / "ohne_fm.md").read_text(encoding="utf-8"), self.cfg)
        self.assertTrue(any("kein Frontmatter" in e for e in errors))

    def test_fehlendes_pflichtfeld_ist_verstoss(self):
        errors, _ = W.lint_text((self.root / "ohne_description.md").read_text(encoding="utf-8"), self.cfg)
        self.assertTrue(any("'description'" in e for e in errors))

    def test_unquotierter_doppelpunkt_ist_hinweis_kein_verstoss(self):
        errors, notes = W.lint_text((self.root / "doppelpunkt.md").read_text(encoding="utf-8"), self.cfg)
        self.assertEqual(errors, [])  # der Index liest die Felder zeilenweise weiter
        self.assertTrue(any("Doppelpunkt" in n for n in notes))

    def test_status_ausserhalb_konvention_ist_hinweis(self):
        errors, notes = W.lint_text((self.root / "status_frei.md").read_text(encoding="utf-8"), self.cfg)
        self.assertEqual(errors, [])
        self.assertTrue(any("status" in n for n in notes))

    def test_exclude_muster_greift_auf_dateinamen(self):
        self.assertTrue(W.lint_excluded("06_Marketing/copy_social.md", self.cfg["lint"]["exclude"]))
        self.assertTrue(W.lint_excluded("x/README.md", self.cfg["lint"]["exclude"]))
        self.assertFalse(W.lint_excluded("06_Marketing/konform.md", self.cfg["lint"]["exclude"]))

    def test_require_aus_config_ueberschreibt_default(self):
        (self.root / "wikitila.toml").write_text('[lint]\nrequire = ["title"]\n', encoding="utf-8")
        cfg = W.load_cfg(self.root)
        errors, _ = W.lint_text((self.root / "ohne_description.md").read_text(encoding="utf-8"), cfg)
        self.assertEqual(errors, [])  # description ist hier nicht mehr Pflicht

    def run_lint(self, cfg=None, **kw):
        """cmd_lint mit --json ausführen; liefert (Verstöße?, JSON-Ergebnis), Ausgabe abgefangen."""
        import argparse, contextlib, io
        a = argparse.Namespace(**{"all": False, "json": True, "path": None, **kw})
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = W.cmd_lint(self.root, cfg or self.cfg, a)
        return rc, json.loads(buf.getvalue())

    def test_cmd_lint_all_zaehlt_und_filtert(self):
        rc, out = self.run_lint(all=True)
        self.assertTrue(rc)  # ohne_fm.md und ohne_description.md haben Verstösse
        pfade = {f["path"] for f in out["files"] if f["errors"]}
        self.assertEqual(pfade, {"ohne_fm.md", "ohne_description.md"})
        self.assertEqual(out["excluded"], 1)  # copy_social.md
        self.assertEqual(out["checked"], 5)

    def test_cmd_lint_since_laesst_alte_dateien_aussen_vor(self):
        os.utime(self.root / "ohne_fm.md", (1_000_000_000, 1_000_000_000))  # mtime 2001
        (self.root / "wikitila.toml").write_text('[lint]\nsince = "2026-01-01"\n', encoding="utf-8")
        _, out = self.run_lint(cfg=W.load_cfg(self.root), all=True)
        pfade = {f["path"] for f in out["files"] if f["errors"]}
        self.assertEqual(pfade, {"ohne_description.md"})
        self.assertEqual(out["excluded"], 2)  # copy_social.md + ohne_fm.md (zu alt)

    def test_cmd_lint_since_ungueltig_ist_bedienfehler(self):
        (self.root / "wikitila.toml").write_text('[lint]\nsince = "27.11.2026"\n', encoding="utf-8")
        with self.assertRaises(W.WikitilaError):
            self.run_lint(cfg=W.load_cfg(self.root), all=True)

    def test_cmd_lint_all_ignoriert_txt(self):
        (self.root / "notizen.txt").write_text("Freitext ohne Frontmatter.\n", encoding="utf-8")
        _, out = self.run_lint(all=True)
        self.assertNotIn("notizen.txt", {f["path"] for f in out["files"]})
        self.assertEqual(out["checked"], 5)

    def test_exclude_ohne_gross_klein(self):
        self.assertTrue(W.lint_excluded("pm/adr/TEMPLATE.md", self.cfg["lint"]["exclude"]))
        self.assertTrue(W.lint_excluded("x/OKF_FRONTMATTER_TEMPLATE.md", self.cfg["lint"]["exclude"]))

    def test_frontmatter_nicht_abgeschlossen(self):
        errors, _ = W.lint_text("---\ntitle: X\ndescription: \"Y\"\n# Kein Ende\n", self.cfg)
        self.assertTrue(any("nicht abgeschlossen" in e for e in errors))

    def test_cmd_lint_einzeldatei_exit_semantik(self):
        self.assertFalse(self.run_lint(path="konform.md")[0])
        self.assertTrue(self.run_lint(path="ohne_fm.md")[0])

    def test_cmd_lint_einzeldatei_absoluter_pfad(self):
        rc, out = self.run_lint(path=str(self.root / "ohne_fm.md"))
        self.assertTrue(rc)
        self.assertEqual(out["path"], "ohne_fm.md")

    def test_cmd_lint_einzeldatei_ausgenommen_ist_ok(self):
        rc, out = self.run_lint(path="copy_social.md")  # Hook auf ausgenommene Datei: Exit 0
        self.assertFalse(rc)
        self.assertTrue(out["excluded"])

    def test_cmd_lint_einzeldatei_ausserhalb_ist_bedienfehler(self):
        with tempfile.TemporaryDirectory() as fremd:
            f = Path(fremd) / "x.md"
            f.write_text("# X\n", encoding="utf-8")
            with self.assertRaises(W.WikitilaError):
                self.run_lint(path=str(f))
            with self.assertRaises(W.WikitilaError):
                self.run_lint(path=os.path.relpath(f, self.root))


HERE = Path(__file__).resolve().parent


def cli(*args, env=None):
    """wikitila.py als Subprozess (Exit-Codes und Fehlermeldungen wie beim Nutzer)."""
    e = {k: v for k, v in os.environ.items() if k not in ("WIKITILA_CONFIG", "WIKITILA_ROOT")}
    e.update(env or {})
    return subprocess.run([sys.executable, str(HERE / "wikitila.py"), *args], capture_output=True, encoding="utf-8", env=e)


class TestHaertung(unittest.TestCase):
    """Produktionsreife (Plan 2026-11-27-produktionsreife): Indexformat, Konfiguration,
    Frontmatter-Randfälle, eval, Fehlerpfade der CLI, Katalog-Gate."""

    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, CORPUS)
        self.cfg = W.load_cfg(self.root)

    def quiet(self, fn, *args):
        import contextlib, io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = fn(*args)
        return rc, out.getvalue(), err.getvalue()

    def toml(self, text):
        (self.root / "wikitila.toml").write_text(text, encoding="utf-8")

    # ---------- P1 Indexformat (ADR-006) ----------
    def test_formatwechsel_erzwingt_vollneubau(self):
        self.quiet(W.cmd_build, self.root, self.cfg)
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            self.assertEqual(W.index_format(c), W.INDEX_FORMAT)
            # Index eines älteren Formats simulieren: Verarbeitung anders, Hash gleich
            c.execute("update files set title='ALT' where path='01_Strategie/Preise_neu.md'")
            c.execute("update meta set v='1' where k='format'")
            c.commit()
        _, out, err = self.quiet(W.cmd_build, self.root, self.cfg)
        self.assertIn("Vollneubau", err)
        self.assertIn("5 neu/geändert", out)
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            title = c.execute("select title from files where path='01_Strategie/Preise_neu.md'").fetchone()[0]
            self.assertEqual(title, "Preise neu")
            self.assertEqual(W.index_format(c), W.INDEX_FORMAT)
        _, out, err = self.quiet(W.cmd_build, self.root, self.cfg)   # danach wieder inkrementell
        self.assertIn("0 neu/geändert", out)
        self.assertNotIn("Vollneubau", err)

    def test_check_meldet_veraltetes_format_als_drift(self):
        self.quiet(W.cmd_build, self.root, self.cfg)
        import argparse
        self.assertFalse(self.quiet(W.cmd_check, self.root, self.cfg, argparse.Namespace())[0])
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            c.execute("delete from meta where k='format'"); c.commit()
        drift, out, _ = self.quiet(W.cmd_check, self.root, self.cfg, argparse.Namespace())
        self.assertTrue(drift)
        self.assertIn("Indexformat veraltet", out)

    # ---------- P2 Konfiguration ----------
    def test_config_falscher_typ_ist_bedienfehler(self):
        for text in ('[lint]\nrequire = "title"\n', 'lint = 5\n', '[index]\nmax_chunk_chars = 0\n',
                     '[rank]\nrrf_k = "60"\n', '[privacy]\nmask_secrets = 1\n', '[index]\nmax_chunk_chars = -5\n'):
            with self.subTest(text=text):
                self.toml(text)
                with self.assertRaises(W.WikitilaError):
                    W.load_cfg(self.root)

    def test_config_unbekanntes_nur_warnung(self):
        self.toml('[lnit]\nrequire = ["title"]\n[rank]\nrrf = 5\nrrf_k = 50\n')
        import contextlib, io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            cfg = W.load_cfg(self.root)
        self.assertEqual(cfg["rank"]["rrf_k"], 50)
        self.assertIn("[lnit]", err.getvalue())
        self.assertIn("rank.rrf", err.getvalue())

    def test_config_float_akzeptiert_ganze_zahl(self):
        self.toml('[rank]\nsuperseded_factor = 1\n')
        self.assertEqual(W.load_cfg(self.root)["rank"]["superseded_factor"], 1)

    def test_config_beispiel_ist_gueltig(self):
        import contextlib, io
        shutil.copy(HERE / "config.example.toml", self.root / "wikitila.toml")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            W.load_cfg(self.root)
        self.assertEqual(err.getvalue(), "")

    def test_wikitila_config_auf_fehlende_datei(self):
        r = cli("--root", str(self.root), "status", env={"WIKITILA_CONFIG": str(self.root / "fehlt.toml")})
        self.assertEqual(r.returncode, 2)
        self.assertIn("WIKITILA_CONFIG", r.stderr)

    # ---------- P5 Frontmatter ----------
    def test_frontmatter_bom(self):
        fm, body = W.parse_doc("﻿---\ntitle: Mit BOM\n---\n# Kopf\n\nText.\n")
        self.assertEqual(fm["title"], "Mit BOM")
        self.assertTrue(body.startswith("# Kopf"))
        fm, body = W.parse_doc("﻿# Ohne Frontmatter\n")
        self.assertEqual(fm, {})
        self.assertTrue(body.startswith("# Ohne"))

    def test_frontmatter_am_dateiende_und_leer(self):
        self.assertEqual(W.parse_doc("---\ntitle: Nur Kopf\n---")[0]["title"], "Nur Kopf")
        fm, body = W.parse_doc("---\n---\n# Titel\n\nText\n\n---\n\nNach der Linie.\n")
        self.assertEqual(fm, {})
        self.assertIn("Nach der Linie", body)   # leerer Block verschluckt den Text nicht bis zur nächsten Linie
        self.assertTrue(body.startswith("# Titel"))

    def test_frontmatter_schluessel_mit_bindestrich_und_ziffern(self):
        fm, _ = W.parse_doc("---\ncreated-at: 2026-11-27\nokf2: ja\n---\n# T\n")
        self.assertEqual(fm["created-at"], "2026-11-27")
        self.assertEqual(fm["okf2"], "ja")
        errors, notes = W.lint_text("---\ntitle: T\ndescription: \"D\"\ncreated-at: 2026-11-27\n---\n# T\n", self.cfg)
        self.assertEqual((errors, notes), ([], []))

    def test_lint_bom_datei_konform(self):
        errors, _ = W.lint_text("﻿---\ntitle: T\ndescription: \"D\"\n---\n# T\n", self.cfg)
        self.assertEqual(errors, [])

    def test_bom_titel_im_index(self):
        (self.root / "bom.md").write_text("﻿# Bomtitel\n\nEin Absatz über das Kürbisfeld im Herbst.\n", encoding="utf-8")
        self.quiet(W.cmd_build, self.root, self.cfg)
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            self.assertEqual(c.execute("select title from files where path='bom.md'").fetchone()[0], "Bomtitel")

    # ---------- P4 eval ----------
    def test_eval_ueberspringt_negativfaelle(self):
        import argparse
        self.quiet(W.cmd_build, self.root, self.cfg)
        g = self.root / "gold.jsonl"
        g.write_text('{"q":"Was kostet der Starter?","expect":["01_Strategie/Preise_neu.md"]}\n'
                     '{"q":"Wetter in Zimbabwe","expect":[]}\n', encoding="utf-8")
        _, out, _ = self.quiet(W.cmd_eval, self.root, self.cfg, argparse.Namespace(golden=str(g), variants=False, misses=False))
        self.assertIn("R@10 1.00", out)
        self.assertIn("n=1, 1 ohne expect übersprungen", out)

    def test_eval_kaputtes_golden_set(self):
        import argparse
        self.quiet(W.cmd_build, self.root, self.cfg)
        g = self.root / "gold.jsonl"
        for text, msg in (('{"q":"a","expect":["x"]}\n{kaputt\n', ":2:"), ('{"q":"a"}\n', "expect"),
                          ('{"q":"a","expect":[]}\n', "keine Fälle mit erwarteter Datei")):
            with self.subTest(text=text):
                g.write_text(text, encoding="utf-8")
                with self.assertRaises(W.WikitilaError) as cm:
                    W.cmd_eval(self.root, self.cfg, argparse.Namespace(golden=str(g), variants=False, misses=False))
                self.assertIn(msg, str(cm.exception))
        with self.assertRaises(W.WikitilaError):
            W.load_jsonl(str(self.root / "fehlt.jsonl"), {"q": str})

    def test_perzentil_nearest_rank(self):
        self.assertEqual(W.pct(list(range(1, 11)), 0.95), 10)
        self.assertEqual(W.pct(list(range(1, 11)), 0.5), 5)
        self.assertEqual(W.pct([7], 0.95), 7)
        self.assertEqual(W.pct([], 0.95), 0.0)

    # ---------- P9 status ----------
    def test_status_meldet_register_pfade_ohne_index(self):
        (self.root / "authority_register.json").write_text(json.dumps({"entries": [
            {"canonical": "01_Strategie/Preise_neu.md", "supersedes": ["01_Strategie/Tippfehler.md"]}]}), encoding="utf-8")
        cfg = W.load_cfg(self.root)
        self.quiet(W.cmd_build, self.root, cfg)
        _, out, _ = self.quiet(W.cmd_status, self.root, cfg)
        self.assertIn("Register-Pfad nicht im Index", out)
        self.assertIn("Tippfehler.md", out)
        self.assertNotIn("Preise_neu.md (", out)

    # ---------- P3/P10 CLI-Fehlerpfade ----------
    def test_cli_k_muss_positiv_sein(self):
        self.quiet(W.cmd_build, self.root, self.cfg)
        for k in ("0", "-3", "zwei"):
            r = cli("--root", str(self.root), "search", "Preise", "-k", k)
            self.assertEqual(r.returncode, 2, k)
            self.assertNotIn("Traceback", r.stderr)

    def test_cli_root_fehlt(self):
        r = cli("--root", str(self.root / "gibt_es_nicht"), "build")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Ordner nicht gefunden", r.stderr)
        self.assertFalse((self.root / "gibt_es_nicht").exists())   # build legt keinen Phantom-Ordner an

    def test_cli_kaputter_index_ohne_traceback(self):
        db = self.root / ".wikitila" / "index.db"
        db.parent.mkdir(parents=True)
        db.write_bytes(b"kein SQLite " * 200)
        r = cli("--root", str(self.root), "status")
        self.assertEqual(r.returncode, 2)
        self.assertIn("SQLite", r.stderr)
        self.assertIn(".wikitila/", r.stderr)   # Hinweis: Index löschen und neu bauen
        self.assertNotIn("Traceback", r.stderr)

    def test_cli_embed_ohne_dienst_ohne_traceback(self):
        self.toml('[embedding]\nurl = "http://127.0.0.1:9"\n')
        self.assertEqual(cli("--root", str(self.root), "build").returncode, 0)
        r = cli("--root", str(self.root), "embed")
        self.assertEqual(r.returncode, 2)   # numpy fehlt (CI) oder Dienst nicht erreichbar
        self.assertIn("FEHLER", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_cli_kaputte_konfiguration(self):
        self.toml('[lint]\nrequire = "title"\n')
        r = cli("--root", str(self.root), "lint", "--all")
        self.assertEqual(r.returncode, 2)
        self.assertIn("lint.require", r.stderr)

    # ---------- P6/P7 Demo-Korpus und Katalog-Gate ----------
    def demo(self):
        root = self.root / "demo"
        shutil.copytree(HERE / "examples/demo-corpus", root, ignore=shutil.ignore_patterns(".wikitila"))
        return root

    def test_demo_korpus_ist_lint_konform(self):
        import argparse
        root = self.demo()
        rc, out, _ = self.quiet(W.cmd_lint, root, W.load_cfg(root), argparse.Namespace(all=True, json=True, path=None))
        self.assertFalse(rc, out)
        self.assertEqual(json.loads(out)["notes"], 0)

    def test_validate_catalog_gate(self):
        root = self.demo()
        self.assertEqual(cli("--root", str(root), "build").returncode, 0)
        vc = [sys.executable, str(HERE / "validate_catalog.py"), "--root", str(root), "--gate", "--catalog"]
        r = subprocess.run(vc + [str(HERE / "golden_catalog.example.jsonl")], capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("GATE: bestanden", r.stdout)
        bad = self.root / "bad.jsonl"
        bad.write_text('{"q":"Welche Farbe ist die Akzentfarbe der Marke?","kind":"positiv","expect":["doku/fehlt.md"]}\n',
                       encoding="utf-8")
        r = subprocess.run(vc + [str(bad)], capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 1)
        self.assertIn("GATE: nicht bestanden", r.stdout)
        bad.write_text('{"q":"x","kind":"unbekannt","expect":[]}\n', encoding="utf-8")
        r = subprocess.run(vc + [str(bad)], capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)


# ---------- AP 5/AP 6 (Plan 2026-11-30-partnerreview, ADR-012): robuster Build, JSON-Vertrag ----------

ROBUST_CORPUS = {
    "a.md": "---\ntitle: Alpha\ndescription: \"Alpha.\"\nstatus: draft\n---\n# Alpha\n\n"
            "Alte Notiz über Zucchini im Garten mit genug Text zum Auffinden. Siehe [[b]].\n",
    "ordner/b.md": "# Beta\n\nBeta Notiz über Tomaten auf dem Balkon mit genug Text. Siehe [[Alpha]].\n",
    "c.md": "---\ntitle: Gamma\ndescription: \"Gamma.\"\nstatus: draft\n---\n# Gamma\n\n"
            "Gamma Notiz über Basilikum im Topf mit genug Text hier.\n",
    "notiz.txt": "Freitext über Mangold und Rucola im Beet, mit genug Text zum Auffinden.\n",
}
ALLE = ["a.md", "c.md", "notiz.txt", "ordner/b.md"]
WARNSUCHE = ("1 Datei(en)/Ordner beim letzten Build nicht lesbar — letzter Indexstand "
             "(wikitila.py status für Details)")


def stille(fn, *args):
    """Funktionsaufruf mit abgefangener Ausgabe: (Rückgabe, stdout, stderr)."""
    import contextlib, io
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = fn(*args)
    return rc, out.getvalue(), err.getvalue()


def run_py(script: str, *args, env=None):
    """Skript aus dem Repo als Subprozess; Ausgabe fest als UTF-8 gelesen, unabhängig von der Locale.
    PYTHONIOENCODING wird nicht gesetzt: main() selbst stellt die Ausgabe auf UTF-8."""
    e = {k: v for k, v in os.environ.items() if k not in ("WIKITILA_CONFIG", "WIKITILA_ROOT")}
    e.update(env or {})
    return subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, encoding="utf-8", env=e)


def cli_utf8(*args, env=None):
    return run_py("wikitila.py", *args, env=env)


class TestRobustBuild(unittest.TestCase):
    """ADR-012 (Plan 2026-11-30-partnerreview, AP 5): Unlesbares bleibt im Index und wird gemeldet; leere
    Frage und gesperrter Index sind Bedienfehler mit eigener Meldung. Unlesbarkeit entsteht durch Patchen von
    read_source/walk (chmod wirkt unter Windows und als root nicht); ein POSIX-Test prüft sie zusätzlich echt."""

    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, ROBUST_CORPUS)
        self.cfg = W.load_cfg(self.root)

    def con(self):
        return W.connect(self.root, self.cfg)

    def paths(self):
        with contextlib_closing(self.con()) as c:
            return sorted(p for (p,) in c.execute("select path from files"))

    def unreadable(self):
        with contextlib_closing(self.con()) as c:
            return W.unreadable_entries(c)

    def search(self, q):
        with contextlib_closing(self.con()) as c:
            return W.search(c, self.cfg, q, 3)

    def hints(self):
        with contextlib_closing(self.con()) as c:
            return W.index_hints(c, self.cfg)

    def build(self, a=None):
        return stille(W.cmd_build, self.root, self.cfg, a)

    def patch_read(self, *rel):
        """read_source meldet für die Pfade „unlesbar“, alles andere bleibt wie sonst."""
        from unittest import mock
        real = W.read_source

        def fake(root, r):
            return (None, "unlesbar") if r in rel else real(root, r)
        return mock.patch.object(W, "read_source", fake)

    def patch_walk(self, *folder):
        """walk, als könnte os.walk die Ordner nicht öffnen: ihre Dateien fehlen, der Ordner wird gemeldet.
        `./` steht für den Root selbst: dann fehlt alles."""
        from unittest import mock
        real = W.walk

        def fake(root, cfg, unreadable=None):
            if unreadable is not None:
                unreadable.extend(folder)
            return (p for p in real(root, cfg) if "./" not in folder and not p.startswith(folder))
        return mock.patch.object(W, "walk", fake)

    def test_unlesbare_datei_bleibt_im_index(self):
        import argparse
        (self.root / "graphify-out").mkdir()
        (self.root / "graphify-out/graph.json").write_text(json.dumps({"nodes": [
            {"id": "doc_a", "file_type": "document", "source_file": "a.md", "label": "A"},
            {"id": "doc_b", "file_type": "document", "source_file": "ordner/b.md", "label": "B"},
            {"id": "ent_x", "file_type": "concept", "label": "Gemüse", "source_file": "x"}],
            "links": [{"source": "doc_a", "target": "ent_x"}, {"source": "ent_x", "target": "doc_b"}]}), encoding="utf-8")
        self.build()
        self.assertEqual(self.paths(), ALLE)
        with self.patch_read("ordner/b.md"):
            _, out, err = self.build(argparse.Namespace(json=True))
            self.assertIn("Warnung: 1 Einträge nicht lesbar (gesperrt, Cloud-Platzhalter, fehlende Rechte?) — "
                          "letzter Indexstand bleibt im Index: ordner/b.md", err)
            self.assertEqual((json.loads(out)["files"], json.loads(out)["removed"]), (4, []))
            self.assertEqual(self.paths(), ALLE)   # nichts „entfernt“: der letzte Stand bleibt und ist auffindbar
            self.assertEqual(self.unreadable(), ["ordner/b.md"])
            self.assertEqual(self.search("Tomaten")["results"][0]["path"], "ordner/b.md")
            self.assertEqual([w for w in self.search("Zucchini")["warnings"] if "nicht lesbar" in w], [WARNSUCHE])
            self.assertIn("Beim letzten Build nicht lesbar (letzter Indexstand): ordner/b.md", self.hints())
            with contextlib_closing(self.con()) as c:   # behaltene Dateien bleiben Ziel von Links und Entitäten
                self.assertEqual(c.execute("select count(*) from links where a='a.md' and b='ordner/b.md'").fetchone()[0], 1)
                self.assertEqual(c.execute("select count(*) from ent where doc='ordner/b.md'").fetchone()[0], 1)
        _, out, _ = stille(W.cmd_status, self.root, self.cfg, None)
        self.assertIn("Hinweis: Beim letzten Build nicht lesbar (letzter Indexstand): ordner/b.md", out)
        _, out, err = self.build()   # wieder lesbar: Schlüssel und Warnungen verschwinden
        self.assertNotIn("nicht lesbar", err + out)
        self.assertEqual(self.unreadable(), [])
        self.assertEqual([w for w in self.search("Zucchini")["warnings"] if "nicht lesbar" in w], [])
        self.assertEqual([h for h in self.hints() if "nicht lesbar" in h], [])

    def test_nach_vollneubau_gibt_es_keinen_letzten_stand(self):
        """Formatbedingter Vollneubau und Unlesbares im selben Build: Es gibt keinen letzten Stand, die Datei
        fehlt im Index. meta.unreadable bleibt frei (search warnt nicht fälschlich vor veraltetem Stand),
        und die Warnung sagt es so, statt „letzter Indexstand bleibt im Index“."""
        import argparse, sqlite3
        self.build()
        with contextlib_closing(sqlite3.connect(self.root / ".wikitila/index.db")) as c:
            c.execute("update meta set v='1' where k='format'"); c.commit()
        with self.patch_read("ordner/b.md"):
            _, out, err = self.build(argparse.Namespace(json=True))
            b = json.loads(out)
            self.assertTrue(b["full_rebuild"])
            self.assertEqual(b["unreadable"], ["ordner/b.md"])
            self.assertNotIn("ordner/b.md", self.paths())
            self.assertEqual(self.unreadable(), [])
            self.assertEqual([w for w in self.search("Zucchini")["warnings"] if "nicht lesbar" in w], [])
        self.assertIn("fehlen nach dem Vollneubau im Index: ordner/b.md", err)
        self.assertNotIn("letzter Indexstand bleibt im Index", err)

    def test_dateien_unter_unlesbarem_ordner_bleiben_im_index(self):
        import argparse
        self.build()
        (self.root / "c.md").unlink()   # sicher fehlend — im selben Build, damit der Unterschied sichtbar wird
        with self.patch_walk("ordner/"):
            _, out, err = self.build(argparse.Namespace(json=True))
            self.assertIn("letzter Indexstand bleibt im Index: ordner/", err)
        b = json.loads(out)
        self.assertEqual((b["files"], b["removed"], b["unreadable"]), (3, ["c.md"], ["ordner/"]))
        self.assertEqual(self.paths(), ["a.md", "notiz.txt", "ordner/b.md"])
        self.assertEqual(self.unreadable(), ["ordner/"])
        self.assertEqual([w for w in self.search("Tomaten")["warnings"] if "nicht lesbar" in w], [WARNSUCHE])

    def test_unlesbarer_root_behaelt_den_gesamten_index(self):
        import argparse
        self.build()
        with self.patch_walk("./"):
            _, out, _ = self.build(argparse.Namespace(json=True))
            drift, out_c, _ = stille(W.cmd_check, self.root, self.cfg, None)
        b = json.loads(out)
        self.assertEqual((b["files"], b["removed"], b["unreadable"]), (4, [], ["./"]))
        self.assertEqual(self.paths(), ALLE)
        self.assertTrue(drift)
        self.assertIn("nicht lesbar: ./", out_c)

    def test_zu_grosse_datei_wird_entfernt_und_ist_nicht_unlesbar(self):
        import argparse
        self.build()
        gross = "# Gross\n\n" + "ä" * (W.MAX_FILE_BYTES // 2 + 10)
        (self.root / "c.md").write_text(gross, encoding="utf-8")
        with self.patch_read("ordner/b.md"):
            _, out, err = self.build(argparse.Namespace(json=True))
        b = json.loads(out)
        self.assertEqual((b["files"], b["removed"], b["unreadable"]), (3, ["c.md"], ["ordner/b.md"]))
        self.assertNotIn("c.md", self.paths())
        self.assertEqual(self.unreadable(), ["ordner/b.md"])   # nur die gesperrte Datei, nicht die zu große
        self.build()
        self.assertEqual(self.unreadable(), [])                # Scope-Ausschluss: kein Eintrag, keine Warnung
        self.assertEqual(self.paths(), ["a.md", "notiz.txt", "ordner/b.md"])
        self.assertFalse(stille(W.cmd_check, self.root, self.cfg, None)[0])

    def test_check_zaehlt_unlesbares_als_drift(self):
        self.build()
        self.assertFalse(stille(W.cmd_check, self.root, self.cfg, None)[0])
        with self.patch_read("ordner/b.md"):
            drift, out, _ = stille(W.cmd_check, self.root, self.cfg, None)
        self.assertTrue(drift)
        self.assertIn("Nicht lesbar: 1 (gesperrt, Cloud-Platzhalter, Rechte?)", out)
        self.assertIn("nicht lesbar: ordner/b.md", out)
        self.assertIn("0 entfernt", out)
        with self.patch_walk("ordner/"):
            drift, out, _ = stille(W.cmd_check, self.root, self.cfg, None)
        self.assertTrue(drift)
        self.assertIn("nicht lesbar: ordner/", out)
        self.assertNotIn("entfernt: ordner/b.md", out)   # unter unlesbarem Ordner: nicht sicher fehlend

    def test_lint_zaehlt_und_meldet_unlesbare(self):
        import argparse
        alle = argparse.Namespace(all=True, json=True, path=None)
        _, out, _ = stille(W.cmd_lint, self.root, self.cfg, alle)
        self.assertEqual(json.loads(out)["unreadable"], 0)   # Schlüssel immer vorhanden
        with self.patch_read("ordner/b.md"):
            _, out, _ = stille(W.cmd_lint, self.root, self.cfg, alle)
            self.assertEqual(json.loads(out)["unreadable"], 1)
            self.assertNotIn("ordner/b.md", [f["path"] for f in json.loads(out)["files"]])
            _, out, _ = stille(W.cmd_lint, self.root, self.cfg, argparse.Namespace(all=True, json=False, path=None))
            self.assertIn(", 1 nicht lesbar", out)
            with self.assertRaises(W.WikitilaError) as cm:
                stille(W.cmd_lint, self.root, self.cfg, argparse.Namespace(all=False, json=True, path="ordner/b.md"))
            self.assertIn("Datei nicht lesbar", str(cm.exception))
        (self.root / "c.md").write_text("# Gross\n\n" + "ä" * (W.MAX_FILE_BYTES // 2 + 10), encoding="utf-8")
        with self.assertRaises(W.WikitilaError) as cm:
            stille(W.cmd_lint, self.root, self.cfg, argparse.Namespace(all=False, json=True, path="c.md"))
        self.assertIn("zu gross", str(cm.exception))
        _, out, _ = stille(W.cmd_lint, self.root, self.cfg, alle)
        self.assertEqual(json.loads(out)["unreadable"], 0)   # zu groß ist ein Scope-Ausschluss, nicht unlesbar
        _, out, _ = stille(W.cmd_lint, self.root, self.cfg, argparse.Namespace(all=True, json=False, path=None))
        self.assertNotIn("nicht lesbar", out)

    def test_leere_frage_ist_bedienfehler(self):
        self.build()
        for q in ("", "der die und", " "):
            for cmd in ("search", "coverage"):
                r = cli_utf8("--root", str(self.root), cmd, q)
                self.assertEqual((r.returncode, r.stdout), (2, ""), (cmd, q))
                self.assertIn("FEHLER: Frage enthält keinen Suchbegriff (leer oder nur Stoppwörter)", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(cli_utf8("--root", str(self.root), "search", "Zucchini").returncode, 0)

    def test_eval_und_katalog_melden_fall_ohne_suchbegriff(self):
        import argparse
        self.build()
        g = self.root / "gold.jsonl"
        g.write_text('{"q":"Zucchini Garten","expect":["a.md"]}\n// Kommentar\n{"q":"der die und","expect":["a.md"]}\n',
                     encoding="utf-8")
        with self.assertRaises(W.WikitilaError) as cm:
            stille(W.cmd_eval, self.root, self.cfg, argparse.Namespace(golden=str(g), variants=False, misses=False))
        self.assertIn(f"{g}:3:", str(cm.exception))
        self.assertIn("'der die und'", str(cm.exception))
        cat = self.root / "katalog.jsonl"
        cat.write_text('{"q":"Zucchini Garten","kind":"positiv","expect":["a.md"]}\n'
                       '\n{"q":" ","kind":"negativ","expect":[]}\n', encoding="utf-8")
        r = run_py("validate_catalog.py", "--root", str(self.root), "--catalog", str(cat), "--gate")
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn(f"{cat}:3:", r.stderr)
        self.assertIn("keinen Suchbegriff", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_sqlite_hint_gesperrt_und_bisherige_hinweise(self):
        self.assertIn(" — ein anderer build läuft noch (30 s gewartet). Später erneut ausführen.",
                      W.sqlite_hint("database is locked"))
        self.assertIn("ein anderer build läuft noch", W.sqlite_hint("database is busy"))
        self.assertIn("FTS5", W.sqlite_hint("no such tokenizer: Fts5"))
        self.assertIn("Index beschädigt", W.sqlite_hint("database disk image is malformed"))
        self.assertIn("Index beschädigt", W.sqlite_hint("file is not a database"))
        self.assertEqual(W.sqlite_hint("no such table: t"), "")

    def test_on_walk_error_meldet_ordner_und_root(self):
        unr = []
        err = W._on_walk_error(self.root, unr)
        err(PermissionError(13, "Permission denied", str(self.root / "ordner" / "x")))
        err(PermissionError(13, "Permission denied", str(self.root)))
        self.assertEqual(unr, ["ordner/x/", "./"])
        W._on_walk_error(self.root, None)(PermissionError(13, "Permission denied", str(self.root / "y")))   # ohne Liste
        self.assertEqual(unr, ["ordner/x/", "./"])

    @unittest.skipIf(os.name == "nt" or getattr(os, "geteuid", lambda: -1)() == 0,
                     "chmod 000 wirkt unter Windows und als root nicht")
    def test_echt_chmod_000_auf_datei_und_ordner(self):
        import argparse
        self.build()
        f, d = self.root / "ordner/b.md", self.root / "ordner"
        try:
            f.chmod(0)
            _, out, err = self.build()
            self.assertIn("nicht lesbar", err)
            self.assertEqual((self.unreadable(), self.paths()), (["ordner/b.md"], ALLE))
            self.assertTrue(stille(W.cmd_check, self.root, self.cfg, None)[0])
            f.chmod(0o644)
            d.chmod(0)
            unr = []
            self.assertEqual(sorted(W.walk(self.root, self.cfg, unr)), ["a.md", "c.md", "notiz.txt"])
            self.assertEqual(unr, ["ordner/"])
            self.assertEqual(sorted(W.walk(self.root, self.cfg)), ["a.md", "c.md", "notiz.txt"])   # ohne Liste kein Fehler
            _, out, err = self.build(argparse.Namespace(json=True))
            self.assertEqual((json.loads(out)["unreadable"], json.loads(out)["files"]), (["ordner/"], 4))
            self.assertEqual(self.paths(), ALLE)
            self.assertTrue(stille(W.cmd_check, self.root, self.cfg, None)[0])
            self.assertIn("1 unlesbar", stille(W.cmd_manifest, self.root, self.cfg, None)[1])
            d.chmod(0o755)
            _, out, _ = self.build(argparse.Namespace(json=True))
            self.assertEqual(json.loads(out)["unreadable"], [])
        finally:
            f.chmod(0o644)
            d.chmod(0o755)


JSON_CORPUS = {
    "a.md": "---\ntitle: Alpha\ndescription: \"Alpha.\"\nstatus: draft\n---\n# Alpha\n\n"
            "Alte Notiz über Zucchini im Garten mit genug Text zum Auffinden.\n",
    "b.md": "# Beta\n\nBeta Notiz über Tomaten auf dem Balkon mit genug Text.\n",   # ohne Frontmatter: lint-Verstoß
    "notiz.txt": "Freitext über Mangold und Rucola im Beet.\n",
}
JSON_KEYS = {   # Vertrag (AP 6 / ADR-013): additive Änderungen bewusst hier pflegen
    "build": {"format", "version", "full_rebuild", "files", "changed", "removed", "unreadable", "unextractable",
              "chunks", "link_edges", "entity_assignments", "seconds"},
    "status": {"version", "index_format", "format_current", "built", "files", "chunks", "link_edges",
               "entity_assignments", "vectors", "hints", "graph"},
    "search": {"results", "note", "warnings", "answer_status", "unmatched_terms", "top1_missing_terms",
               "term_coverage", "uncovered", "uncovered_hint", "trace", "bm25_top", "ms",
               "superseded_in_results", "resolved_by_authority"},
    "coverage": {"term_coverage", "uncovered", "uncovered_hint", "ms"},
    "lint --all": {"checked", "ok", "notes", "violations", "excluded", "unreadable", "files"},
    "check": {"drift", "index_exists", "format_outdated", "counts", "new_changed", "removed", "unreadable",
              "unextractable"},   # 0.5.0 (ADR-007, ADR-013)
}
GRAPH_LEER = {"present": False, "documents": 0, "entity_edges": 0, "resolved_entity_edges": 0,   # ohne graph.json
              "only_index": 0, "only_graph": 0}


class TestJsonContract(unittest.TestCase):
    """AP 6 (Plan 2026-11-30-partnerreview): Mit --json steht auf stdout genau ein JSON-Objekt — auch wenn
    stderr Warnungen trägt (kaputtes Register, unbekannter Konfigurationsschlüssel). Schlüsselmengen sind Vertrag.
    Jeder Befehl läuft als Subprozess, wie ein Agent ihn aufruft."""

    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, JSON_CORPUS)
        (self.root / "authority_register.json").write_text("{kaputt", encoding="utf-8")
        (self.root / "wikitila.toml").write_text("[rank]\nfoo = 1\n", encoding="utf-8")   # Warnung auf stderr

    def obj(self, *args, rc=0):
        """Läuft den Befehl und verlangt: Exit rc, Warnung auf stderr, stdout ist genau ein JSON-Objekt."""
        r = cli_utf8("--root", str(self.root), *args)
        self.assertEqual(r.returncode, rc, r.stderr)
        self.assertIn("Warnung:", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        o = json.loads(r.stdout)   # Text vor oder nach dem Objekt scheitert hier
        self.assertIsInstance(o, dict)
        return o, r

    def test_schluesselmenge_alle_befehle(self):
        b, _ = self.obj("build", "--json")
        s, _ = self.obj("status", "--json")
        m, _ = self.obj("manifest", "--json")
        sr, _ = self.obj("search", "Zucchini Garten", "--json")
        cv, _ = self.obj("coverage", "Zucchini Garten", "--json")
        li, _ = self.obj("lint", "--all", "--json", rc=1)   # b.md ohne Frontmatter: Exit 1, trotzdem reines JSON
        ck, _ = self.obj("check", "--json", rc=0)   # direkt nach dem Build: kein Drift, Exit 0
        for name, o in (("build", b), ("status", s), ("search", sr), ("coverage", cv), ("lint --all", li), ("check", ck)):
            with self.subTest(befehl=name):
                self.assertEqual(set(o), JSON_KEYS[name])
        self.assertEqual(m, json.loads((self.root / ".wikitila/source_manifest.json").read_text(encoding="utf-8")))
        self.assertEqual(m["totals"]["indexed"], 3)
        self.assertTrue(any("Authority-Register" in w for w in sr["warnings"]))
        self.assertEqual((li["violations"], li["unreadable"]), (1, 0))
        self.assertEqual((sr["superseded_in_results"], sr["resolved_by_authority"]), ([], False))   # keine Ablösung
        self.assertEqual(s["graph"], GRAPH_LEER)   # kein graph.json: Nullen, kein Hinweis
        self.assertFalse(any(h.startswith("Graph") for h in s["hints"]))

    def test_build_json_entspricht_dem_textbericht(self):
        import sqlite3
        b, r = self.obj("build", "--json")
        self.assertNotIn("Index:", r.stdout)
        self.assertEqual((b["format"], b["version"], b["full_rebuild"]), (W.INDEX_FORMAT, W.__version__, False))
        self.assertEqual((b["files"], b["changed"], b["removed"], b["unreadable"]), (3, 3, [], []))
        self.assertGreater(b["chunks"], 0)
        self.assertEqual(b["seconds"], round(b["seconds"], 1))
        b, _ = self.obj("build", "--json")   # nichts geändert
        self.assertEqual((b["files"], b["changed"], b["removed"]), (3, 0, []))
        (self.root / "notiz.txt").unlink()
        b, _ = self.obj("build", "--json")
        self.assertEqual((b["files"], b["changed"], b["removed"]), (2, 0, ["notiz.txt"]))
        with contextlib_closing(sqlite3.connect(self.root / ".wikitila/index.db")) as c:   # Index im Altformat
            c.execute("update meta set v='1' where k='format'")
            c.commit()
        s, _ = self.obj("status", "--json")
        self.assertEqual((s["index_format"], s["format_current"]), ("1", False))
        self.assertTrue(any("veraltet" in h for h in s["hints"]))
        b, r = self.obj("build", "--json")
        self.assertTrue(b["full_rebuild"])
        self.assertEqual((b["files"], b["changed"]), (2, 2))
        self.assertIn("Vollneubau", r.stderr)

    def test_status_json_entspricht_dem_text(self):
        self.assertEqual(cli_utf8("--root", str(self.root), "build").returncode, 0)
        s, r = self.obj("status", "--json")
        self.assertNotIn("Dateien", r.stdout)
        self.assertEqual((s["version"], s["index_format"], s["format_current"]), (W.__version__, W.INDEX_FORMAT, True))
        self.assertIsInstance(s["built"], str)
        self.assertEqual((s["files"], s["vectors"]), (3, 0))
        self.assertTrue(any("Authority-Register" in h for h in s["hints"]))   # Register-Warnung statt „Hinweis:“-Zeile
        self.assertEqual(s["graph"], GRAPH_LEER)   # ohne graph.json: kein Graph-Hinweis, aber der Block mit Nullen
        # Dieselben Hinweise wie im Text, gleiche Reihenfolge: JSON ist die Maschinenform der Hinweis-Zeilen
        t = cli_utf8("--root", str(self.root), "status")
        self.assertEqual(t.returncode, 0)
        hinweise = [l[len("Hinweis: "):] for l in t.stdout.splitlines() if l.startswith("Hinweis: ")]
        self.assertEqual(hinweise, s["hints"])
        self.assertNotIn("Graph", t.stdout)


ABLOESUNG_CORPUS = {
    "01_Preise/alt.md": "---\ntitle: Preis alt\nstatus: superseded\nsuperseded_by: neu.md\n---\n# Preis alt\n\n"
                        "Der Starter kostet 299 EUR.\n",
    "01_Preise/neu.md": "---\ntitle: Preis neu\n---\n# Preis neu\n\nDer Starter kostet 549 EUR. Siehe auch alt.md.\n",
    "anderes.md": "---\ntitle: Anderes\n---\n# Anderes\n\nRezepte für Quarkkuchen mit Rosinen und viel Zimt.\n",
}


class TestAufloesungF14(unittest.TestCase):
    """Auflösung sichtbar machen (F14, Plan 2026-11-30-partnerreview 4.3): `widersprüchlich` heißt „eine
    abgelöste Quelle ist im Ergebnis“, nicht „unerklärter Widerspruch“. superseded_in_results und
    resolved_by_authority zeigen, ob die Nachfolgerin ebenfalls im Ergebnis steht; der Antwortstatus bleibt."""

    FRAGE = "Starter kostet EUR"

    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, ABLOESUNG_CORPUS)
        self.cfg = W.load_cfg(self.root)

    def register(self, eintraege):
        (self.root / "authority_register.json").write_text(json.dumps({"entries": eintraege}), encoding="utf-8")
        self.cfg = W.load_cfg(self.root)

    def build(self):
        stille(W.cmd_build, self.root, self.cfg, None)

    def suche(self, q, k=5):
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            return W.search(c, self.cfg, q, k)

    def text(self, q, k=5):
        import argparse
        _, out, _ = stille(W.cmd_search, self.root, self.cfg, argparse.Namespace(query=q, k=k, json=False))
        return out

    def test_kanonische_vorne_nachfolgerin_im_ergebnis(self):
        self.register([{"id": "preise", "canonical": "01_Preise/neu.md", "supersedes": ["01_Preise/alt.md"],
                        "authority": "canonical", "authority_confirmed": True, "status": "accepted"}])
        self.build()
        res = self.suche(self.FRAGE)
        self.assertEqual([h["path"] for h in res["results"]], ["01_Preise/neu.md", "01_Preise/alt.md"])
        self.assertEqual((res["superseded_in_results"], res["resolved_by_authority"]), (["01_Preise/alt.md"], True))
        self.assertEqual(res["answer_status"], "widersprüchlich")   # die Status-Logik ist unverändert
        self.assertIn("Auflösung: 01_Preise/alt.md → 01_Preise/neu.md (Nachfolgerin im Ergebnis)\n", self.text(self.FRAGE))
        r = cli_utf8("--root", str(self.root), "search", self.FRAGE, "--json")
        self.assertEqual((r.returncode, json.loads(r.stdout)["resolved_by_authority"]), (0, True))
        self.assertEqual([l for l in r.stdout.splitlines() if l.startswith("Auflösung:")], [])

    def test_nackter_dateiname_im_frontmatter_passt_auf_den_dateinamen(self):
        """Demo-Korpus-Form: Frontmatter nennt nur den Namen (`superseded_by: neu.md`), der Treffer ist
        `01_Preise/neu.md`. Ein Pfad passt dagegen auf den Pfad, nicht auf den Namen."""
        self.build()
        res = self.suche(self.FRAGE)
        self.assertEqual([h["path"] for h in res["results"]], ["01_Preise/neu.md", "01_Preise/alt.md"])
        self.assertEqual((res["superseded_in_results"], res["resolved_by_authority"]), (["01_Preise/alt.md"], True))
        self.assertIn("Auflösung: 01_Preise/alt.md → neu.md (Nachfolgerin im Ergebnis)\n", self.text(self.FRAGE))
        make(self.root, {"01_Preise/alt.md": ABLOESUNG_CORPUS["01_Preise/alt.md"].replace("superseded_by: neu.md",
                                                                                        "superseded_by: woanders/neu.md")})
        self.build()
        res = self.suche(self.FRAGE)
        self.assertEqual((res["superseded_in_results"], res["resolved_by_authority"]), (["01_Preise/alt.md"], False))
        self.assertIn("Auflösung: 01_Preise/alt.md → woanders/neu.md (Nachfolgerin nicht im Ergebnis)\n",
                      self.text(self.FRAGE))

    def test_nachfolgerin_nicht_im_ergebnis(self):
        alt = ABLOESUNG_CORPUS["01_Preise/alt.md"]
        make(self.root, {"01_Preise/neu.md": "---\ntitle: Preis neu\n---\n# Preis neu\n\nDer Professional-Tarif enthält acht Plätze.\n"})
        self.build()   # Nachfolgerin im Index, trifft die Frage nicht und fällt bei k=1 hinten raus
        res = self.suche(self.FRAGE, k=1)
        self.assertEqual([h["path"] for h in res["results"]], ["01_Preise/alt.md"])
        self.assertEqual((res["superseded_in_results"], res["resolved_by_authority"]), (["01_Preise/alt.md"], False))
        self.assertEqual(res["answer_status"], "widersprüchlich")
        self.assertIn("Auflösung: 01_Preise/alt.md → neu.md (Nachfolgerin nicht im Ergebnis)\n", self.text(self.FRAGE, 1))
        make(self.root, {"01_Preise/alt.md": alt.replace("superseded_by: neu.md", "superseded_by: fehlt.md")})
        self.build()   # Nachfolgerin fehlt im Index (gelöscht oder verschoben)
        self.assertEqual(self.suche(self.FRAGE)["resolved_by_authority"], False)
        self.assertEqual([h["path"] for h in self.suche(self.FRAGE)["results"]], ["01_Preise/alt.md"])
        # zwei abgelöste Dateien, nur eine aufgelöst: „jede“ muss ihre Nachfolgerin im Ergebnis haben
        make(self.root, {"01_Preise/alt.md": alt,
                         "01_Preise/alt2.md": "---\ntitle: Preis früher\nsuperseded_by: fehlt.md\n---\n# Preis früher\n\n"
                                             "Der Starter kostete früher 199 EUR.\n"})
        self.build()
        res = self.suche(self.FRAGE)
        self.assertEqual(sorted(res["superseded_in_results"]), ["01_Preise/alt.md", "01_Preise/alt2.md"])
        self.assertFalse(res["resolved_by_authority"])
        zeilen = [l for l in self.text(self.FRAGE).splitlines() if l.startswith("Auflösung:")]
        self.assertEqual(zeilen, ["Auflösung: 01_Preise/alt.md → neu.md (Nachfolgerin im Ergebnis)",
                                  "Auflösung: 01_Preise/alt2.md → fehlt.md (Nachfolgerin nicht im Ergebnis)"])

    def test_ohne_abloesung_keine_zeile(self):
        self.build()
        for q, status in (("Quarkkuchen Rosinen Zimt", "belegt"), ("Sauerteig backen", "nicht_belegt")):
            res = self.suche(q)
            self.assertEqual((res["answer_status"], res["superseded_in_results"], res["resolved_by_authority"]),
                             (status, [], False), q)
            self.assertNotIn("Auflösung:", self.text(q))

    def test_text_zeigt_hoechstens_drei_aufloesungen(self):
        for i in range(2, 5):
            make(self.root, {f"01_Preise/alt{i}.md": f"---\ntitle: Preis {i}\nstatus: superseded\nsuperseded_by: neu.md\n---\n"
                                                     f"# Preis {i}\n\nDer Starter kostet {100 + i} EUR im Jahr {2000 + i}.\n"})
        self.build()
        res = self.suche(self.FRAGE, k=10)
        self.assertEqual(sorted(res["superseded_in_results"]),
                         sorted(["01_Preise/alt.md"] + [f"01_Preise/alt{n}.md" for n in range(2, 5)]))
        self.assertTrue(res["resolved_by_authority"])
        zeilen = [l for l in self.text(self.FRAGE, 10).splitlines() if l.startswith("Auflösung:")]
        self.assertEqual(len(zeilen), 3)
        self.assertTrue(all(l.endswith("(Nachfolgerin im Ergebnis)") for l in zeilen))
        self.assertEqual([l[len("Auflösung: "):].split(" → ")[0] for l in zeilen],   # die ersten drei, in Trefferreihenfolge
                         res["superseded_in_results"][:3])


GRAPH_CORPUS = {
    "a.md": "# Alpha\n\nAlte Notiz über Zucchini im Garten mit genug Text zum Auffinden.\n",
    "ordner/b.md": "# Beta\n\nBeta Notiz über Tomaten auf dem Balkon mit genug Text.\n",
    "c.md": "# Gamma\n\nNotiz über Mangold und Rucola im Beet mit genug Text.\n",
}


def graph_json(docs: dict, kanten: list, alt=False) -> dict:
    """Ein graph.json für die Tests: docs = {Dokument-ID: source_file}, kanten = ID-Paare; jede ID außerhalb
    von docs ist eine Entität. alt=True schreibt die alte Form (`concept`, Kanten unter `edges` wie der
    Extraktions-Cache), sonst `rationale` plus `entity_type` und `links` wie graphify exportiert."""
    nodes = [{"id": i, "label": "Label " + i, "file_type": "document", "source_file": p} for i, p in docs.items()]
    nodes += [{"id": i, "label": "Label " + i, "file_type": "concept" if alt else "rationale", "source_file": "x",
               **({} if alt else {"entity_type": "concept"})}
              for i in sorted({i for k in kanten for i in k} - set(docs))]
    return {"nodes": nodes, "edges" if alt else "links": [{"source": x, "target": y} for x, y in kanten]}


def graph_zahlen(**kw):
    return {"present": True, "documents": 0, "entity_edges": 0, "resolved_entity_edges": 0,
            "only_index": 0, "only_graph": 0, **kw}


class TestGraphReadSide(unittest.TestCase):
    """Leseseite des Graphen (ADR-010, Plan 2026-11-30-partnerreview AP 4): build ordnet Entitäten unabhängig
    von der Pfadform (Backslash aus altem Cache oder Windows) und vom Knotentyp (`concept` oder `rationale`
    plus `entity_type`) zu; status zeigt, wenn der Graph nichts zum Index beiträgt — unter Windows waren es
    55 statt 3.808 Zuordnungen, und nichts hat es gemeldet."""

    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, GRAPH_CORPUS)
        self.cfg = W.load_cfg(self.root)

    def schreibe(self, g):
        """graph.json anlegen (Dict wird JSON, Text landet unverändert auf der Platte)."""
        (self.root / "graphify-out").mkdir(exist_ok=True)
        (self.root / "graphify-out/graph.json").write_text(g if isinstance(g, str) else json.dumps(g), encoding="utf-8")

    def build(self):
        stille(W.cmd_build, self.root, self.cfg, None)

    def ent(self):
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            return sorted(c.execute("select * from ent"))

    def status(self, als_json=False):
        import argparse
        _, out, err = stille(W.cmd_status, self.root, self.cfg, argparse.Namespace(json=als_json))
        self.assertEqual(err, "")
        return json.loads(out) if als_json else out

    def graph_hinweise(self):
        """status --json: nur der Graph-Block und die Graph-Hinweise (der Rest ist Gegenstand anderer Tests)."""
        s = self.status(als_json=True)
        return s["graph"], [h for h in s["hints"] if h.startswith("Graph")]

    def test_backslash_und_concept_ergeben_dieselben_zuordnungen_wie_posix_und_rationale(self):
        import argparse
        kanten = [("doc_a", "ent_x"), ("ent_x", "doc_b"),   # dieselbe Entität, einmal vertauscht
                  ("ent_x", "ent_y"),                       # Entität – Entität
                  ("doc_a", "ent_einzeln")]                 # nur ein Dokument: unter der Grenze von 2
        zeilen = []
        for alt in (True, False):
            docs = {"doc_a": "ordner\\b.md" if alt else "ordner/b.md", "doc_b": "a.md"}
            self.schreibe(graph_json(docs, kanten, alt=alt))
            _, out, _ = stille(W.cmd_build, self.root, self.cfg, argparse.Namespace(json=True))
            zeilen.append(self.ent())
            self.assertEqual(json.loads(out)["entity_assignments"], len(zeilen[-1]))
        erwartet = [("a.md", "ent_x", "Label ent_x", 2), ("ordner/b.md", "ent_x", "Label ent_x", 2)]
        self.assertGreater(len(zeilen[0]), 0)   # die alte Form war unter 0.4.1 wirkungslos: 0 Zeilen
        self.assertEqual(zeilen, [erwartet, erwartet])
        self.assertEqual(W.src_norm("10_Projekt\\ADR\\ADR-008.md"), "10_Projekt/ADR/ADR-008.md")   # wie wikitila_graph
        self.assertEqual(W.src_norm(None), "")

    def test_kante_ohne_dokument_ergibt_keine_zuordnung(self):
        self.schreibe(graph_json({"doc_a": "a.md", "doc_b": "ordner/b.md"},
                                 [("ent_x", "ent_y"), ("ent_y", "ent_x"), ("doc_a", "ent_x"), ("doc_b", "ent_y"),
                                  ("doc_a", "doc_b")]))
        self.build()
        self.assertEqual(self.ent(), [])   # zwei Entitäten sind keine Zuordnung, zwei Dokumente auch nicht

    def test_is_entity_kennt_alt_und_neu(self):
        for n in ({"file_type": "concept"}, {"file_type": "rationale", "entity_type": "concept"},
                  {"file_type": "concept", "entity_type": ""}, {"entity_type": "person"}):
            self.assertTrue(W._is_entity(n), n)
        for n in ({"file_type": "document"}, {"file_type": "rationale"}, {"file_type": "code"}, {}, {"entity_type": ""}):
            self.assertFalse(W._is_entity(n), n)

    def test_konsistenter_graph_kein_hinweis(self):
        kanten = [("doc_a", "ent_x"), ("ent_x", "doc_b")]
        for alt in (True, False):   # die alte Pfadform ist kein Befund: der Leser normalisiert
            docs = {"doc_a": "a.md", "doc_b": "ordner\\b.md" if alt else "ordner/b.md", "doc_c": "c.md"}
            self.schreibe(graph_json(docs, kanten, alt=alt))
            self.build()
            self.assertEqual(self.graph_hinweise(), (graph_zahlen(documents=3, entity_edges=2, resolved_entity_edges=2), []))
            self.assertNotIn("Graph", self.status())

    def test_nicht_aufloesbare_dokumentknoten_mit_entitaetskanten(self):
        """Das Windows-Bild: Kanten sind da, aber kein Pfad passt — hier absolute Pfade, die auch nach der
        Normalisierung keine Index-Datei treffen. Zusätzlich ein Dokument-Knoten ohne Entitäts-Kante."""
        docs = {"doc_a": "C:\\Vault\\a.md", "doc_b": "C:\\Vault\\ordner\\b.md", "doc_c": "C:\\Vault\\c.md",
                "doc_d": "C:\\Vault\\d.md", "doc_neu": "raw/neu.md"}
        self.schreibe(graph_json(docs, [("doc_a", "ent_x"), ("ent_x", "doc_b"), ("doc_c", "ent_y"), ("doc_d", "ent_x"),
                                        ("doc_neu", "doc_a")]))
        make(self.root, {"d.md": "# Delta\n\nNotiz über Paprika und Chili im Gewächshaus.\n"})
        self.build()
        zahlen, hinweise = self.graph_hinweise()
        self.assertEqual(zahlen, graph_zahlen(documents=5, entity_edges=4, resolved_entity_edges=0,
                                              only_index=4, only_graph=5))
        self.assertEqual(hinweise, [
            "Graph: 4 Dokument-Knoten mit Entitäts-Kanten passen zu keiner indexierten Datei (Pfadformat oder "
            "Scope?) — Beispiel: C:/Vault/a.md, C:/Vault/c.md, C:/Vault/d.md",
            "Graph und Index weichen ab: 4 indexierte Dateien ohne Dokument-Knoten im Graph (noch nicht "
            "extrahiert?), 5 Dokument-Knoten ohne Index-Datei (gelöscht, ignoriert oder versteckt?) — "
            "Beispiele: a.md, c.md, C:/Vault/a.md"])
        text = self.status()
        self.assertEqual([l for l in text.splitlines() if l.startswith("Hinweis: Graph")], ["Hinweis: " + h for h in hinweise])
        r = cli_utf8("--root", str(self.root), "status", "--json")   # wie ein Agent ihn ruft
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(json.loads(r.stdout)["graph"], zahlen)

    def test_datei_nur_auf_einer_seite(self):
        kanten = [("doc_a", "ent_x"), ("ent_x", "doc_b")]
        self.schreibe(graph_json({"doc_a": "a.md", "doc_b": "ordner/b.md"}, kanten))   # c.md noch nicht extrahiert
        self.build()
        self.assertEqual(self.graph_hinweise(), (graph_zahlen(documents=2, entity_edges=2, resolved_entity_edges=2,
                                                              only_index=1), [
            "Graph und Index weichen ab: 1 indexierte Dateien ohne Dokument-Knoten im Graph (noch nicht "
            "extrahiert?) — Beispiele: c.md"]))
        docs = {"doc_a": "a.md", "doc_b": "ordner/b.md", "doc_c": "c.md", "doc_weg": "archiv/weg.md"}   # gelöscht
        self.schreibe(graph_json(docs, kanten))
        self.build()
        self.assertEqual(self.graph_hinweise(), (graph_zahlen(documents=4, entity_edges=2, resolved_entity_edges=2,
                                                              only_graph=1), [
            "Graph und Index weichen ab: 1 Dokument-Knoten ohne Index-Datei (gelöscht, ignoriert oder versteckt?) "
            "— Beispiele: archiv/weg.md"]))
        # Graph ohne Dokument-Knoten (nur AST): die Abweichung ist nicht aussagekräftig, kein Hinweis
        self.schreibe({"nodes": [{"id": "fn_1", "label": "main", "file_type": "code", "source_file": "a.py"}], "links": []})
        self.build()
        self.assertEqual(self.graph_hinweise(), (graph_zahlen(only_index=3), []))

    def test_ohne_graph_json_kein_hinweis(self):
        import argparse
        self.build()
        self.assertEqual(self.graph_hinweise(), (GRAPH_LEER, []))
        self.assertNotIn("Graph", self.status())
        self.assertEqual(self.ent(), [])
        self.schreibe(graph_json({"doc_a": "a.md"}, [("doc_a", "ent_x"), ("ent_x", "doc_b")]))
        _, out, _ = stille(W.cmd_status, self.root, W.merge(self.cfg, {"graph": {"use_graphify": False}}),
                           argparse.Namespace(json=True))   # ausgeschaltet: dasselbe wie ohne Datei
        self.assertEqual(json.loads(out)["graph"], GRAPH_LEER)
        self.assertFalse(any(h.startswith("Graph") for h in json.loads(out)["hints"]))

    def test_unlesbare_graph_json(self):
        gfile = str(self.root / "graphify-out/graph.json")
        nichts = graph_zahlen(documents=None, entity_edges=None, resolved_entity_edges=None, only_index=None,
                              only_graph=None)   # unlesbar: Zahlen null statt vorgetäuschter 0
        self.build()   # status braucht einen Index; der Graph kommt danach
        for kaputt in ("{x", "[]", '{"nodes": null}', '{"nodes": [], "links": null}'):
            with self.subTest(datei=kaputt):
                self.schreibe(kaputt)
                s = self.status(als_json=True)   # die Meldung beginnt mit dem Pfad, nicht mit „Graph“
                zahlen, hinweise = s["graph"], s["hints"]
                self.assertEqual(zahlen, nichts)
                self.assertEqual(len(hinweise), 1)
                self.assertTrue(hinweise[0].startswith(f"{gfile} unlesbar ("), hinweise[0])
                self.assertTrue(hinweise[0].endswith(" — Index ohne Entitäten gebaut"), hinweise[0])
                self.assertIn("Hinweis: " + hinweise[0] + "\n", self.status())
                _, _, err = stille(W.cmd_build, self.root, self.cfg, None)   # build sagt dasselbe, als Warnung
                self.assertEqual(err, f"Warnung: {hinweise[0]}\n")
                r = cli_utf8("--root", str(self.root), "status")
                self.assertEqual((r.returncode, "Traceback" in r.stderr), (0, False))
        self.schreibe({"nodes": [{"id": ["x"], "file_type": "document", "source_file": "a.md"}],   # lesbar, aber unsinnig
                       "links": [{"source": ["x"], "target": 1}, "kaputt"]})
        self.assertEqual(self.graph_hinweise(), (graph_zahlen(only_index=3), []))   # kein Absturz, keine Dokumente
        self.build()
        self.assertEqual(self.ent(), [])


class TestBetrieb(unittest.TestCase):
    """Dauertests für den Betrieb (Plan 2026-11-30-partnerreview, AP 10): drei Eigenschaften, die bisher nur
    aus dem Code abgeleitet waren. Ein Absturz mitten im Build lässt den Index im alten Stand, parallele
    Builds beschädigen nichts, ein Index im Altformat wird vollständig neu gebaut. Dazu der Nachweis, dass
    die CLI UTF-8 schreibt, auch wenn das System keine UTF-8-Vorgabe macht."""

    def setUp(self):
        self.root = neues_verzeichnis(self)
        self.cfg = W.load_cfg(self.root)

    def fuellen(self, n, start=0):
        """n Dateien in 30 Ordnern, jede mit eigenem Zahlwort, damit sie sich unterscheiden."""
        for i in range(start, start + n):
            p = self.root / f"ordner{i % 30}" / f"n{i}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"# Notiz {i}\n\nText Nummer {i} über Zucchini und Tomaten im Garten, "
                         "mit genug Worten für einen eigenen Abschnitt.\n", encoding="utf-8")

    def zaehl(self):
        with contextlib_closing(W.connect(self.root, self.cfg, create=False)) as c:
            q = lambda s: c.execute(s).fetchone()[0]
            return {"files": q("select count(*) from files"), "chunks": q("select count(*) from chunks"),
                    "t": q("select count(*) from t"), "check": q("pragma quick_check")}

    def build(self):
        return run_py("wikitila.py", "--root", str(self.root), "build")

    def test_absturz_mitten_im_build_laesst_index_im_alten_stand(self):
        self.fuellen(120)
        self.assertEqual(self.build().returncode, 0)
        vorher = self.zaehl()
        self.fuellen(60, start=1000)   # neue Dateien: der nächste Build hat etwas zu verarbeiten
        # os._exit überspringt jeden Aufräumer wie ein SIGKILL — mitten in der Transaktion, nach 40 Dateien
        code = (f"import os, sys; sys.path.insert(0, {str(HERE)!r}); import wikitila as W\n"
                f"from pathlib import Path\nroot = Path({str(self.root)!r}); n = [0]; orig = W.chunk_text\n"
                "def boom(*a, **k):\n"
                "    n[0] += 1\n"
                "    if n[0] > 40: os._exit(9)\n"
                "    return orig(*a, **k)\n"
                "W.chunk_text = boom; W.cmd_build(root, W.load_cfg(root))\n")
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 9, r.stderr)
        self.assertEqual(self.zaehl(), vorher)   # kein Mischstand: der alte Index ist vollständig da
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.zaehl()["files"], 180)

    def test_parallele_builds_enden_beide_erfolgreich(self):
        self.fuellen(900)
        ps = [subprocess.Popen([sys.executable, str(HERE / "wikitila.py"), "--root", str(self.root), "build"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8") for _ in range(2)]
        ausgaben = [(p.wait(timeout=120), p.communicate()) for p in ps]
        self.assertEqual([rc for rc, _ in ausgaben], [0, 0], ausgaben)
        z = self.zaehl()
        self.assertEqual(z["files"], 900)
        self.assertEqual(z["chunks"], z["t"])
        self.assertEqual(z["check"], "ok")

    def test_index_im_altformat_wird_komplett_neu_gebaut(self):
        import sqlite3
        make(self.root, {"a.md": "# Alpha\n\nAlte Fassung mit Zucchini und genug Text für einen Abschnitt hier.\n",
                         "b.md": "# Beta\n\nZweite Datei über Tomaten und genug Text für einen Abschnitt hier.\n"})
        (self.root / ".wikitila").mkdir(exist_ok=True)
        # Gestalt vor ADR-002 und ADR-006: ohne chunks-Tabelle, ohne meta.format, mit veraltetem Inhalt in t
        with contextlib_closing(sqlite3.connect(self.root / ".wikitila/index.db")) as c:
            c.executescript("""
                create table files(path text primary key, sha text, title text, status text, superseded_by text, summary text);
                create virtual table t using fts5(title, head, body, path unindexed, tokenize='unicode61 remove_diacritics 2');
                create table links(a text, b text);
                create table meta(k text primary key, v text);
            """)
            c.execute("insert into files values ('a.md','alt','Veraltet','','','')")
            c.execute("insert into t(title, head, body, path) values ('Veraltet','Veraltet','Nur alter Inhalt.','a.md')")
            c.commit()
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stderr)
        z = self.zaehl()
        self.assertEqual(z["files"], 2)
        self.assertEqual(z["chunks"], z["t"])
        with contextlib_closing(W.connect(self.root, self.cfg, create=False)) as c:
            self.assertEqual(W.index_format(c), W.INDEX_FORMAT)
        r = run_py("wikitila.py", "--root", str(self.root), "search", "Zucchini", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["results"][0]["path"], "a.md")
        self.assertNotIn("Nur alter Inhalt", r.stdout)

    def test_cli_schreibt_utf8_in_pipes(self):
        """main() stellt stdout auf UTF-8. Ohne jede UTF-8-Vorgabe des Systems — ASCII wie in Pipes unter
        Windows die System-Codepage — kommen Umlaute und Sonderzeichen unbeschädigt; ohne die Umschaltung
        bräche der Aufruf mit UnicodeEncodeError ab. Die Bytes werden geprüft, nicht decodierter Text."""
        make(self.root, {"notiz.md": "---\ntitle: Größe\ndescription: \"Maßstab\"\n---\n# Größe und Maß\n\n"
                                    "Die Übersicht über die Größe der Maßnahmen — hier steht ≥ ein → Satz mit "
                                    "Sonderzeichen und genug Text für einen Abschnitt.\n"})
        self.assertEqual(self.build().returncode, 0)
        env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}
        env.update(PYTHONUTF8="0", PYTHONCOERCECLOCALE="0", LC_ALL="C")
        # Die Frage bleibt ASCII: Unter einer ASCII-Codepage dekodiert Python Befehlszeilen-Argumente mit
        # Umlauten auf Linux verstümmelt — Verhalten des Interpreters, nicht der CLI. Die Umlaute stecken im Inhalt.
        for args, nadel in ((["search", "Sonderzeichen", "--json"], "Größe und Maß"), (["status"], "Dateien")):
            with self.subTest(args=args):
                r = subprocess.run([sys.executable, str(HERE / "wikitila.py"), "--root", str(self.root), *args],
                                   capture_output=True, env=env, timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
                self.assertIn(nadel.encode("utf-8"), r.stdout)


class TestRelease050(unittest.TestCase):
    """Release 0.5.0: Versteckte Einträge außerhalb des Scope (ADR-011), check per Exit-Code und JSON
    (ADR-007), die Antwort-Tor-Regel als Opt-in (ADR-008), Indexdatei mit Modus 0600, init und doctor."""

    def setUp(self):
        self.root = neues_verzeichnis(self)
        make(self.root, {"sichtbar.md": "# Sichtbar\n\nMarmelade im Garten mit genug Text für einen Abschnitt.\n",
                         ".trash/alt.md": "# Alt\n\nMarmelade war gestern da, mit genug Text für einen Abschnitt.\n",
                         ".obsidian/notiz.md": "# Obsidian\n\nKonfiguration des Vaults mit genug Text für einen Abschnitt.\n",
                         "doku/.versteckt.md": "# Drin\n\nVersteckte Notiz über Tomaten mit genug Text für einen Abschnitt.\n",
                         "doku/.config.json": "{}\n", ".graphifyignore": "Archiv/\n"})
        self.cfg = W.load_cfg(self.root)

    def paths(self):
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            return sorted(p for (p,) in c.execute("select path from files"))

    def demo(self):
        root = neues_verzeichnis(self) / "demo"
        shutil.copytree(HERE / "examples/demo-corpus", root, ignore=shutil.ignore_patterns(".wikitila"))
        return root

    # ---------- ADR-011: versteckte Einträge ----------

    def test_versteckte_sind_standardmaessig_aus_dem_scope(self):
        """Eine gelöschte Notiz in .trash/ antwortete bisher als belegt. Jetzt bleiben versteckte Dateien und
        Ordner außerhalb von Index, Suche und lint, und das Manifest zählt sie in einer eigenen Kategorie."""
        stille(W.cmd_build, self.root, self.cfg)
        self.assertEqual(self.paths(), ["sichtbar.md"])
        _, out, _ = stille(W.cmd_manifest, self.root, self.cfg, argparse.Namespace(json=True))
        m = json.loads(out)
        self.assertEqual(m["totals"]["excluded_hidden"], 5)   # .trash und .obsidian als Ordner, drei Dateien; .wikitila/ zählt weiter als ignoriert
        self.assertEqual(m["excluded_hidden_by_ext"], {"(Ordner)": 2, "(none)": 1, ".json": 1, ".md": 1})
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            res = W.search(c, self.cfg, "Marmelade", 5)
            self.assertEqual([h["path"] for h in res["results"]], ["sichtbar.md"])
            self.assertEqual(W.search(c, self.cfg, "Tomaten", 5)["results"], [])
        _, out, _ = stille(W.cmd_lint, self.root, self.cfg, argparse.Namespace(all=True, json=True, path=None))
        self.assertEqual([f["path"] for f in json.loads(out)["files"]], ["sichtbar.md"])

    def test_include_hidden_nimmt_einzelne_namen_zurueck(self):
        make(self.root, {"wikitila.toml": '[corpus]\ninclude_hidden = [".trash", ".git"]\n',
                         ".git/x.md": "# Git\n\nText mit genug Worten für einen Abschnitt im Git-Ordner.\n",
                         ".trash/.innen.md": "# Innen\n\nNoch ein Text mit genug Worten für einen Abschnitt hier drin.\n"})
        stille(W.cmd_build, self.root, W.load_cfg(self.root))
        p = self.paths()
        self.assertIn(".trash/alt.md", p)
        self.assertNotIn(".obsidian/notiz.md", p)   # nicht genannt
        self.assertNotIn(".trash/.innen.md", p)    # der Ordner ist frei, die Datei darin nicht
        self.assertNotIn(".git/x.md", p)           # .git bleibt immer draußen, auch wenn genannt

    # ---------- ADR-007: check ----------

    def test_check_endet_bei_drift_mit_exit_1(self):
        """Vor 0.5.0 endete check immer mit Exit 0; Aufrufer, die nur den Exit-Code kennen, hielten einen
        driftenden Index für gesund. Ohne Index, bei Änderung und bei Löschung: Exit 1. Im Gleiche: Exit 0."""
        r = cli("--root", str(self.root), "check", "--json")
        j = json.loads(r.stdout)
        self.assertEqual((r.returncode, j["drift"], j["index_exists"]), (1, True, False))
        self.assertEqual(j["new_changed"], ["sichtbar.md"])
        cli("--root", str(self.root), "build")
        r = cli("--root", str(self.root), "check", "--json")
        self.assertEqual((r.returncode, json.loads(r.stdout)["drift"]), (0, False))
        (self.root / "sichtbar.md").unlink()
        make(self.root, {"neu.md": "# Neu\n\nFrischer Text über Zucchini mit genug Worten für einen Abschnitt.\n"})
        r = cli("--root", str(self.root), "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Drift erkannt", r.stdout)
        r = cli("--root", str(self.root), "check", "--json")
        j = json.loads(r.stdout)
        self.assertEqual((r.returncode, j["new_changed"], j["removed"]), (1, ["neu.md"], ["sichtbar.md"]))
        self.assertEqual(j["counts"], {"scope": 1, "indexed": 1, "new_changed": 1, "removed": 1, "unreadable": 0})

    # ---------- ADR-008: Antwort-Tor-Regel ----------

    def test_antwort_tor_regel_ist_opt_in(self):
        """Mit der Vorgabe ändert sich kein Antwortstatus (10 von 10 Negativ-Fällen im Partner-Vault waren
        belegt, ADR-005 bleibt in Kraft). Mit abstain_min_len wird ein unbekannter Begriff bei geringer
        Abdeckung zu nicht_belegt; die Ergebnisse bleiben sichtbar."""
        root = self.demo()
        cli("--root", str(root), "build")
        frage = ("--root", str(root), "search", "Was kostet das Produkt in Zimbabwe?", "--json")
        positiv = ("--root", str(root), "search", "Welche Farbe ist die Akzentfarbe der Marke?", "--json")
        r = cli(*frage)
        j = json.loads(r.stdout)
        self.assertEqual((r.returncode, j["answer_status"], j["unmatched_terms"]), (0, "belegt", ["kostet", "produkt", "zimbabwe"]))
        self.assertEqual(json.loads(cli(*positiv).stdout)["answer_status"], "belegt")
        (root / "wikitila.toml").write_text("[rank]\nabstain_min_len = 7\n", encoding="utf-8")
        j = json.loads(cli(*frage).stdout)
        self.assertEqual(j["answer_status"], "nicht_belegt")
        self.assertIn("unbekannter Begriff im Index", j["trace"]["gate"])   # der erste unbekannte Begriff ab Mindestlänge
        self.assertTrue(j["results"])   # nicht_belegt heißt nicht „existiert nicht“: die Treffer bleiben sichtbar
        self.assertEqual(json.loads(cli(*positiv).stdout)["answer_status"], "belegt")
        # Nahe am Thema (Begriff unbekannt, Abdeckung 0,8): die Regel greift nicht, der Agent entscheidet.
        # Die Frage bleibt ASCII: Im Kodierungs-Gate sind keine Argumente mit Umlauten möglich (siehe TestBetrieb).
        j = json.loads(cli("--root", str(root), "search", "Welche Safe Zones gelten bei Pinterest Anzeigen?", "--json").stdout)
        self.assertEqual(j["answer_status"], "belegt")
        (root / "wikitila.toml").write_text("[rank]\nabstain_min_len = 7\nabstain_max_coverage = 1.0\n", encoding="utf-8")
        j = json.loads(cli("--root", str(root), "search", "Welche Safe Zones gelten bei Pinterest Anzeigen?", "--json").stdout)
        self.assertEqual(j["answer_status"], "nicht_belegt")

    # ---------- Indexdatei nur für den Eigentümer ----------

    @unittest.skipIf(os.name == "nt", "unter Windows gibt es keinen Dateimodus")
    def test_indexdatei_nur_fuer_den_eigentuemer(self):
        db = self.root / ".wikitila" / "index.db"
        _, _, err = stille(W.cmd_build, self.root, self.cfg)
        self.assertEqual(db.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("0600", err)   # eine neue Datei wird still gesichert
        os.chmod(db, 0o644)
        _, _, err = stille(W.cmd_build, self.root, self.cfg)
        self.assertEqual(db.stat().st_mode & 0o777, 0o600)
        self.assertIn("auf Modus 0600 gesetzt", err)

    # ---------- init ----------

    def test_init_ist_idempotent(self):
        ziel = neues_verzeichnis(self) / "ziel"   # gibt es noch: init legt den Ordner an
        r = cli("--root", str(ziel), "init", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        j = json.loads(r.stdout)
        self.assertEqual((j["config_neu"], j["register_neu"], j["gitignore_neu"], j["drift"], j["hinweis"]),
                         (True, True, False, False, None))
        self.assertEqual(set(j), {"ordner", "config_neu", "register_neu", "gitignore_neu", "build", "check",
                                  "status", "drift", "hinweis"})
        self.assertEqual((ziel / "wikitila.toml").read_bytes(), (HERE / "config.example.toml").read_bytes())
        self.assertEqual(json.loads((ziel / "authority_register.json").read_text(encoding="utf-8"))["entries"], [])
        self.assertTrue((ziel / ".wikitila" / "index.db").exists())
        j = json.loads(cli("--root", str(ziel), "init", "--json").stdout)
        self.assertEqual((j["config_neu"], j["register_neu"], j["gitignore_neu"]), (False, False, False))
        (ziel / ".git").mkdir()   # Git-Repo: .wikitila/ gehört in die .gitignore, genau einmal
        j = json.loads(cli("--root", str(ziel), "init", "--json").stdout)
        self.assertTrue(j["gitignore_neu"])
        j = json.loads(cli("--root", str(ziel), "init", "--json").stdout)
        self.assertFalse(j["gitignore_neu"])
        self.assertEqual((ziel / ".gitignore").read_text(encoding="utf-8").splitlines().count(".wikitila/"), 1)
        r = cli("--root", str(ziel), "init")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Nächste Schritte", r.stdout)

    def test_init_ohne_vorlagendatei(self):
        """Installiertes Paket ohne config.example.toml: init schreibt die Konfiguration aus den Vorgaben.
        Gültiges TOML, gleiche Schlüssel und Werte wie DEFAULTS."""
        import tomllib
        with mock.patch.object(W, "__file__", str(neues_verzeichnis(self) / "wikitila.py")):
            r = cli("--root", str(self.root), "init", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(r.stdout)["config_neu"])
        self.assertEqual(tomllib.loads((self.root / "wikitila.toml").read_text(encoding="utf-8")), W.DEFAULTS)

    def test_init_text_und_drift_nach_build(self):
        r = cli("--root", str(self.root), "init")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("eingerichtet", r.stdout)
        self.assertNotIn("weichen direkt nach dem Build ab", r.stdout)

    # ---------- doctor ----------

    def doctor(self, *args, root=None):
        r = cli("--root", str(root or self.root), "doctor", "--json", *args)
        j = json.loads(r.stdout)
        self.assertEqual(set(j) - {"fix"}, {"ok", "python", "sqlite", "findings"})
        self.assertTrue(all(set(b) == {"level", "code", "message", "hint"} for b in j["findings"]))
        return r.returncode, {b["code"] for b in j["findings"]}, j

    def test_doctor_ohne_befund(self):
        clean = neues_verzeichnis(self)
        make(clean, {"a.md": "---\ntitle: A\ndescription: \"A.\"\n---\n# A\n\nText mit genug Worten für einen Abschnitt.\n",
                     ".graphifyignore": ""})
        cli("--root", str(clean), "build")
        rc, codes, j = self.doctor(root=clean)
        self.assertEqual((rc, codes, j["ok"]), (0, set(), True))
        rc, codes, j = self.doctor("--deep", "--lint", root=clean)
        self.assertEqual((rc, codes), (0, set()))

    def test_doctor_index_fehlt_und_fix(self):
        rc, codes, j = self.doctor()
        self.assertEqual(rc, 1)
        self.assertIn("INDEX_FEHLT", codes)
        self.assertEqual([b["code"] for b in j["findings"] if b["level"] == "befund"], ["INDEX_FEHLT"])
        self.assertNotIn("fix", j)
        rc, codes, j = self.doctor("--fix")
        self.assertEqual((rc, j["ok"], j["fix"]["art"]), (0, True, "Vollneubau"))
        self.assertEqual(self.paths(), ["sichtbar.md"])

    def test_doctor_zuordnung_beschaedigt_und_fix(self):
        stille(W.cmd_build, self.root, self.cfg)
        with contextlib_closing(sqlite3.connect(self.root / ".wikitila" / "index.db")) as c:
            c.execute("delete from chunks where cid = (select min(cid) from chunks)"); c.commit()
        rc, _, j = self.doctor()
        self.assertEqual((rc, [b["code"] for b in j["findings"] if b["level"] == "befund"]), (1, ["CHUNKS_INKONSISTENT"]))
        rc, codes, j = self.doctor("--fix")
        self.assertEqual((rc, codes, j["ok"]), (0, {"SCOPE_VERSTECKT"}, True))
        with contextlib_closing(W.connect(self.root, self.cfg)) as c:
            self.assertEqual(c.execute("select count(*) from t").fetchone()[0],
                             c.execute("select count(*) from chunks").fetchone()[0])

    def test_doctor_format_veraltet(self):
        stille(W.cmd_build, self.root, self.cfg)
        with contextlib_closing(sqlite3.connect(self.root / ".wikitila" / "index.db")) as c:
            c.execute("update meta set v='1' where k='format'"); c.commit()
        rc, _, j = self.doctor()
        self.assertEqual((rc, [b["code"] for b in j["findings"] if b["level"] == "befund"]), (1, ["FORMAT_VERALTET"]))

    def test_doctor_hinweise(self):
        """Hinweise ändern den Exit-Code nicht: unbekannter Schlüssel, Register-Pfad, Graph, Schreibseite,
        versteckte Dateien. Ein Cloud-Laufwerk im Pfad ist ebenfalls nur ein Hinweis."""
        stille(W.cmd_build, self.root, self.cfg)
        (self.root / "wikitila.toml").write_text('[rank]\nschluessel_falsch = 1\n', encoding="utf-8")
        (self.root / "authority_register.json").write_text(json.dumps({"entries": [{
            "canonical": "gibt/es/nicht.md", "authority_confirmed": True}]}), encoding="utf-8")
        (self.root / "graphify-out").mkdir()
        (self.root / "graphify-out" / "graph.json").write_text(json.dumps({
            "nodes": [{"id": "d1", "file_type": "document", "source_file": "fremd/x.md"},
                      {"id": "e1", "file_type": "rationale", "entity_type": "tool", "source_file": "fremd/x.md"}],
            "links": [{"source": "d1", "target": "e1"}]}), encoding="utf-8")
        rc, codes, j = self.doctor("--lint")
        self.assertEqual(rc, 0)
        self.assertEqual(j["ok"], True)
        self.assertTrue({"KONFIG_UNBEKANNT", "REGISTER_PFAD_FEHLT", "GRAPH_PFADE", "LINT_VERSTOSSE", "SCOPE_VERSTECKT"} <= codes)
        self.assertTrue(all(b["hint"] for b in j["findings"]))
        cloud = neues_verzeichnis(self) / "OneDrive" / "Vault"
        make(cloud, {"a.md": "# A\n\nText mit genug Worten für einen Abschnitt hier.\n", ".graphifyignore": ""})
        self.assertIn("CLOUD_ORDNER", self.doctor(root=cloud)[1])

    @unittest.skipIf(os.name == "nt", "unter Windows gibt es keinen Dateimodus")
    def test_doctor_index_rechte(self):
        stille(W.cmd_build, self.root, self.cfg)
        os.chmod(self.root / ".wikitila" / "index.db", 0o644)
        rc, codes, _ = self.doctor()
        self.assertEqual((rc, "INDEX_RECHTE" in codes), (0, True))


class TestMessung050(unittest.TestCase):
    """validate_catalog.py in 0.5.0: Ziele je Vault, Erklärung verfehlter Fälle, JSON, der Sweep für das
    Antwort-Tor (ADR-008) und der Split in Kalibrierung und Holdout."""

    def setUp(self):
        self.root = neues_verzeichnis(self) / "demo"
        shutil.copytree(HERE / "examples/demo-corpus", self.root, ignore=shutil.ignore_patterns(".wikitila"))
        cli("--root", str(self.root), "build")
        self.vc = [sys.executable, str(HERE / "validate_catalog.py"), "--root", str(self.root)]
        self.katalog = str(HERE / "golden_catalog.example.jsonl")

    def messen(self, *args, katalog=None, rc=0):
        r = subprocess.run(self.vc + ["--catalog", katalog or self.katalog, *args], capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r

    def katalog_datei(self, fälle: list[dict]) -> str:
        pfad = neues_verzeichnis(self) / "katalog.jsonl"
        pfad.write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in fälle), encoding="utf-8")
        return str(pfad)

    def test_json_und_text_zeigen_dieselben_zahlen(self):
        j = json.loads(self.messen("--json").stdout)
        self.assertEqual(set(j), {"katalog", "index", "recall", "passagen", "coverage", "negativ", "antwortstatus"})
        self.assertEqual((j["katalog"]["gesamt"], j["recall"]["r10"], j["recall"]["mrr"]), (7, 1.0, 1.0))
        r = self.messen("--gate")
        self.assertIn("R@10 1.00", r.stdout)
        self.assertIn("GATE: bestanden", r.stdout)
        j = json.loads(self.messen("--gate", "--json").stdout)
        self.assertEqual((j["gate"]["bestanden"], j["gate"]["verletzt"]), (True, []))

    def test_ziele_gehoeren_zum_vault(self):
        """Bisher scheiterte das Gate an jedem verfehlten Fall und war auf einem großen Vault unbrauchbar.
        Mit --min-r10 gehört die Unterschranke zum Vault; ohne Angabe gilt weiter: jeder Fall muss treffen."""
        halb = self.katalog_datei([{"q": "Welche Farbe ist die Akzentfarbe der Marke?", "kind": "positiv",
                                    "expect": ["doku/brand_tokens.md"]},
                                   {"q": "Wo steht das Rezept fuer Kuchenteig?", "kind": "positiv",
                                    "expect": ["gibt/es/nicht.md"]}])
        self.messen("--gate", "--min-r10", "0.5", katalog=halb, rc=0)
        r = self.messen("--gate", "--min-r10", "0.6", katalog=halb, rc=1)
        self.assertIn("Datei-Recall@10 0.50 unter 0.60", r.stdout)
        self.messen("--gate", katalog=halb, rc=1)
        self.messen("--gate", "--min-mrr", "0.99")
        r = self.messen("--gate", "--min-mrr", "1.01", rc=1)
        self.assertIn("MRR 1.000 unter 1.01", r.stdout)

    def test_erklaerung_ordnet_verfehlte_faelle_ein(self):
        """Je Klasse ein anderer Hebel: nicht_im_index (Scope), vokabular (Synonym, Alias, Komposita),
        fenster (die Datei trifft die Frage, aber kein Abschnitt unter den besten 60), ranking (im Fenster,
        andere Dateien davor)."""
        # fenster: 70 Dateien mit vielen Treffern drängen die erwartete Datei mit einem Treffer aus dem Fenster.
        # Sie verdrängen im selben Korpus auch die alte Preisdatei bei „Preis Starter Paket“: ebenfalls fenster.
        for i in range(70):
            make(self.root, {f"laerm/wherei{i}.md": "# Laerm\n\n" + "Starter Preis Paket " * 30 + "\n"})
        make(self.root, {"doku/leise_suche.md": "# Leise Suche\n\nStarter Preis Paket\n"})
        cli("--root", str(self.root), "build")
        katalog = self.katalog_datei([
            {"q": "Wo steht das Rezept fuer Kuchenteig?", "kind": "positiv", "expect": ["gibt/es/nicht.md"]},
            {"q": "Welche Schrift nutzt die Anzeige im Tutorial?", "kind": "positiv", "expect": ["doku/brand_tokens.md"]},
            {"q": "Preis Starter Paket", "kind": "positiv", "expect": ["doku/preise_alt.md"]},
            {"q": "Starter Preis Paket", "kind": "positiv", "expect": ["doku/leise_suche.md"]}])
        r = self.messen("--explain", katalog=katalog)
        paare = re.findall(r"\[(\w+)\] (?:verfehlt|Rang \d+)\s+«(.+?)»", r.stdout)
        klassen = {frage: klasse for klasse, frage in paare}
        self.assertEqual(klassen, {"Wo steht das Rezept fuer Kuchenteig?": "nicht_im_index",
                                   "Welche Schrift nutzt die Anzeige im Tutorial?": "ranking",
                                   "Preis Starter Paket": "fenster", "Starter Preis Paket": "fenster"})
        self.assertIn("nicht_im_index 1 · vokabular 0 · fenster 2 · ranking 1", r.stdout)
        j = json.loads(self.messen("--explain", "--json", katalog=katalog).stdout)
        leise = next(e for e in j["erklaerung"] if e["expect"] == ["doku/leise_suche.md"])
        self.assertGreater(leise["bester_abschnitt"], 60)
        self.assertNotIn("erklaerung", json.loads(self.messen("--json").stdout))   # nur auf Wunsch

    def test_sweep_trifft_dieselbe_entscheidung_wie_die_regel(self):
        """Der Sweep sagt voraus, was die Regel im Suchpfad tut: Für jede geprüfte Zelle von R1 stimmt die
        Abstention aus den Signalen mit einer echten Suche unter genau dieser Konfigulation überein.
        Dazu: Länge 5 erzeugt am Demo-Korpus eine Fehl-Abstention, Länge 7 keine."""
        j = json.loads(self.messen("--sweep-gate", "--json").stdout)["sweep"]
        self.assertEqual((j["negativ_basis"], j["positiv"]), (2, 5))
        zelle = lambda L, C: next(z for z in j["R1"] if z["L"] == L and z["C"] == C)
        self.assertEqual((zelle(5, 1.01)["neg"], zelle(5, 1.01)["fp"]), (2, 2))   # „farbe“ und „tutorial“ sind unbekannt
        self.assertTrue(all(z["fp"] == 0 for z in j["R1"] if z["L"] == 7))
        gold = VC.load_catalog(self.katalog)
        with contextlib_closing(W.connect(self.root, W.load_cfg(self.root), create=False)) as c:
            for L, C in ((5, 0.5), (7, 0.5), (7, 1.01), (9, 0.34)):
                cfg = W.merge(W.DEFAULTS, {"rank": {"abstain_min_len": L, "abstain_max_coverage": C}})
                for g in gold:
                    voll = W.search(c, cfg, g["q"], 10)
                    basis = W.search(c, W.merge(W.DEFAULTS, {}), g["q"], 10)["answer_status"]
                    s = {"unmatched": voll["unmatched_terms"], "coverage": voll["term_coverage"],
                         "abstain": basis == "nicht_belegt"}
                    self.assertEqual(voll["answer_status"] == "nicht_belegt", s["abstain"] or VC.tor_r1(s, L, C),
                                     (L, C, g["q"]))
        self.assertTrue(VC.tor_r2({"unmatched": ["x"], "unerklärt": ["kakaoröstung"], "coverage": 0.0}, 7, 0.5))
        self.assertFalse(VC.tor_r2({"unmatched": ["x"], "unerklärt": ["kakaoröstung"], "coverage": 0.8}, 7, 0.5))
        self.assertTrue(VC.tor_r3({"bekannt": 3, "top1_missing": ["a", "b"]}, 0.5))   # zwei von drei fehlen: 0,67
        self.assertFalse(VC.tor_r3({"bekannt": 3, "top1_missing": ["a", "b"]}, 0.8))
        self.assertFalse(VC.tor_r3({"bekannt": 1, "top1_missing": ["a"]}, 0.5))   # ein einziger Begriff trägt nicht

    def test_lexikon_unterscheidet_fremdbegriff_und_umschreibung(self):
        """R2: „Werbespruch“ statt „Slogan“ ist eine Umschreibung, kein fremder Begriff, wenn das Lexikon
        einen Nachbarn kennt; ein Kompositum aus bekannten Teilen zählt ebenfalls als erklärt. Der
        Wortschatz wird über eine temporäre Tabelle gelesen: Die Indexdatei bleibt unverändert."""
        root = neues_verzeichnis(self)
        make(root, {"a.md": "# Werbung\n\nWerbung für Kakao und Röstung, mit genug Text für einen Abschnitt.\n",
                    "b.md": "# Preise\n\nWerbesprüche für Kakaoröstung im Garten, mit genug Text für einen Abschnitt.\n"})
        stille(W.cmd_build, root, W.load_cfg(root))
        db = root / ".wikitila" / "index.db"
        vor = hashlib.sha1(db.read_bytes()).hexdigest()
        with contextlib_closing(sqlite3.connect(f"file:{db}?mode=ro", uri=True)) as c:
            lex = VC.Lexikon(c)
            self.assertTrue(lex.bekannt("werbung"))
            self.assertFalse(lex.bekannt("börsenkurs"))
            self.assertTrue(lex.nachbar("werbesprueche"))    # Nachbar: werbesprüche (ein Zeichen getauscht)
            self.assertFalse(lex.nachbar("ukulele"))
            self.assertTrue(lex.zerlegbar("kakaoröstung"))    # kakao + röstung
            self.assertFalse(lex.zerlegbar("börsenkurs"))
            self.assertEqual(lex.unerklärt(["börsenkurs", "kakaoröstung", "werbesprueche", "ein"]),
                             ["börsenkurs", "ein"])
        self.assertEqual(hashlib.sha1(db.read_bytes()).hexdigest(), vor)
        self.assertEqual(VC.levenshtein("katz", "katze", 2), 1)
        self.assertEqual(VC.levenshtein("ab", "xyz", 1), 2)

    def test_split_ist_deterministisch_und_geschichtet(self):
        out = [neues_verzeichnis(self) for _ in range(2)]
        for o in out:
            self.messen("--split", "--out-dir", str(o), "--holdout", "0.4")
        a, b = (o / "golden_catalog.example.holdout.jsonl" for o in out)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        kal = (out[0] / "golden_catalog.example.kalibrierung.jsonl").read_text(encoding="utf-8")
        original = [json.loads(z) for z in Path(self.katalog).read_text(encoding="utf-8").splitlines()]
        teile = [[json.loads(z) for z in text.splitlines()] for text in (kal, a.read_text(encoding="utf-8"))]
        self.assertEqual(sorted(map(json.dumps, teile[0] + teile[1])), sorted(map(json.dumps, original)))   # nichts verloren, nichts doppelt
        for teil in teile:   # Reihenfolge wie im Katalog
            self.assertEqual([original.index(g) for g in teil], sorted(original.index(g) for g in teil))
        je_art = lambda text, art: sum(1 for z in text.splitlines() if json.loads(z)["kind"] == art)
        self.assertEqual((je_art(a.read_text(encoding="utf-8"), "positiv"), je_art(a.read_text(encoding="utf-8"), "authority"),
                          je_art(a.read_text(encoding="utf-8"), "negativ")), (1, 1, 1))
        self.assertEqual((je_art(kal, "positiv"), je_art(kal, "authority"), je_art(kal, "negativ")), (2, 1, 1))
        self.messen("--split", rc=2)   # ohne --out-dir
        self.messen("--split", "--out-dir", str(out[0]), "--holdout", "1.5", rc=2)


class TestRankingB010(unittest.TestCase):
    """B-010 (Plan 2026-11-27-b010-ranking): Dateiscore aus dem besten Chunk, nicht aus der Summe."""

    def test_bester_chunk_schlaegt_viele_schwache(self):
        # Datei "kurz" hat den besten Chunk (Rang 0); "lang" hat drei schwächere (Ränge 1–3)
        cpath = {10: "kurz.md", 11: "lang.md", 12: "lang.md", 13: "lang.md"}
        sc = W.file_scores([[10, 11, 12, 13]], cpath, 60)
        self.assertGreater(sc["kurz.md"], sc["lang.md"])
        sc3 = W.file_scores([[10, 11, 12, 13]], cpath, 60, per_file=3)   # alte Aggregation kehrt es um
        self.assertGreater(sc3["lang.md"], sc3["kurz.md"])

    def test_chunks_per_file_konfigurierbar_und_geprueft(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertEqual(W.load_cfg(root)["rank"]["chunks_per_file"], 1)
            (root / "wikitila.toml").write_text("[rank]\nchunks_per_file = 3\n", encoding="utf-8")
            self.assertEqual(W.load_cfg(root)["rank"]["chunks_per_file"], 3)
            (root / "wikitila.toml").write_text("[rank]\nchunks_per_file = 0\n", encoding="utf-8")
            with self.assertRaises(W.WikitilaError):
                W.load_cfg(root)

    def test_suche_praeziese_kurze_datei_vor_langer(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            lang = "# Handbuch\n\n" + "\n\n".join(
                f"## Abschnitt {i}\n\nAllgemeines zur Kampagne und zu Formaten, Teil {i}, mit vielen Wörtern." for i in range(8))
            make(root, {"handbuch.md": lang,
                        "reels.md": "# Reels\n\nBei Reels unten 20 Prozent für Buttons der Kampagne frei halten.\n"})
            cfg = W.load_cfg(root)
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                W.cmd_build(root, cfg)
            with contextlib.closing(W.require_index(root, cfg)) as c:
                r = W.search(c, cfg, "Reels Buttons Kampagne frei", 5)["results"]
            self.assertEqual(r[0]["path"], "reels.md")


class TestOfficeIntegration(unittest.TestCase):
    """ADR-013 + AO-1/AO-2/AO-5/AO-6: Office-Standard-Dateitypen im Suchkern, inkrementeller Link-Graph,
    unextractable vs. unreadable, Maskierung, Authority-Register, Lint-Ausnahme, Doctor-Codes."""

    def test_suche_maskierung_authority_und_lint_auf_office_dateien(self):
        root = neues_verzeichnis(self)
        make_docx(
            root / "01_Preise/Preise_2025.DOCX",
            title="Preise 2025",
            paragraphs=[("Heading2", "Starter Tarif"), (None, "Alter Preis 299 EUR. Zugang: sk-abcdefghijklmnopqrstuvwxyz123456")],
        )
        make_xlsx(
            root / "01_Preise/Preise_2026.xlsx",
            {"Tarife 2026": [["Paket", "Monatspreis", "Kontakt"], ["Starter", "549 EUR", "Team"], ["Pro", "899 EUR", "Team"]]},
            title="Preisliste 2026",
        )
        make_pptx(root / "02_Vertrieb/Pitch.pptx", [("Jahresrabatt", "Bei Vorauszahlung 15 Prozent Nachlass.", "Im Kundengespräch anbieten.")])
        make_odt(root / "03_Handbuch/Regeln.odt", title="Betriebshandbuch", heading="Datenschutz", body="Der Index bleibt lokal mit Modus 0600.")
        make_ods(root / "03_Handbuch/Budget.ods", "Serverkosten", [["Dienst", "Kosten"], ["Hosting", "120 EUR"]], repeated_empty_cols=16384)
        make_odp(root / "03_Handbuch/Ueberblick.odp", [("Architektur", "Kein Vector-Store-Dienst.", "Standardbibliothek genügt.")])
        (root / "04_Daten").mkdir(parents=True, exist_ok=True)
        (root / "04_Daten/Export.csv").write_bytes("Produkt;Lagerbestand\r\nKakaobohnen;420\r\n".encode("cp1252"))
        (root / "04_Daten/Notiz.rtf").write_text(r"{\rtf1\ansi K\u252?ndigungsfrist betr\'e4gt 30 Tage.}", encoding="latin-1")
        # MS-Office-Sperrdatei muss ignoriert werden (kein unlesbar/beschaedigt)
        (root / "01_Preise/~$Preise_2025.docx").write_bytes(b"lock-junk")
        # Authority-Register über Office-Pfade
        (root / "authority_register.json").write_text(json.dumps({
            "entries": [{
                "id": "preise", "scope": "Preise", "canonical": "01_Preise/Preise_2026.xlsx",
                "authority": "canonical", "verified_at": "2026-12-01", "stale_after": None,
                "supersedes": ["01_Preise/Preise_2025.DOCX"], "status": "accepted",
                "authority_confirmed": True, "value": ["549 EUR"],
            }]
        }), encoding="utf-8")
        cfg = W.load_cfg(root)
        stille(W.cmd_build, root, cfg)
        with contextlib_closing(W.require_index(root, cfg)) as c:
            paths = {p for (p,) in c.execute("select path from files")}
            self.assertIn("01_Preise/Preise_2025.DOCX", paths)   # Großschreibung erkannt
            self.assertIn("01_Preise/Preise_2026.xlsx", paths)
            self.assertNotIn("01_Preise/~$Preise_2025.docx", paths)   # Sperrdatei ignoriert
            self.assertEqual(len(paths), 8)
            # Authority-Register + Maskierung
            res = W.search(c, cfg, "Starter Preis EUR", 5)
            self.assertEqual(res["results"][0]["path"], "01_Preise/Preise_2026.xlsx")
            self.assertEqual(res["results"][0]["heading"], "Tarife 2026")
            self.assertTrue(res["results"][0]["canonical"])
            self.assertTrue(res["resolved_by_authority"])
            alt = next(h for h in res["results"] if h["path"] == "01_Preise/Preise_2025.DOCX")
            self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz", alt["snippet"])
            self.assertIn("[maskiert]", alt["snippet"])
            # PowerPoint-Notizen + Folien-Überschrift
            r_ppt = W.search(c, cfg, "Vorauszahlung Kundengespräch", 3)["results"]
            self.assertEqual(r_ppt[0]["path"], "02_Vertrieb/Pitch.pptx")
            self.assertEqual(r_ppt[0]["heading"], "Folie 1: Jahresrabatt")
            # CSV (CP1252) + RTF (Unicode)
            self.assertEqual(W.search(c, cfg, "Kakaobohnen Lagerbestand", 3)["results"][0]["path"], "04_Daten/Export.csv")
            self.assertEqual(W.search(c, cfg, "Kündigungsfrist 30 Tage", 3)["results"][0]["path"], "04_Daten/Notiz.rtf")
            # ODF-Formate
            self.assertEqual(W.search(c, cfg, "Hosting Serverkosten", 3)["results"][0]["path"], "03_Handbuch/Budget.ods")
            self.assertEqual(W.search(c, cfg, "Betriebshandbuch Modus 0600", 3)["results"][0]["path"], "03_Handbuch/Regeln.odt")
            self.assertEqual(W.search(c, cfg, "Architektur Standardbibliothek", 3)["results"][0]["path"], "03_Handbuch/Ueberblick.odp")
        # Lint nimmt Office-Dateien sauber aus (Exit 0)
        r_lint_all = cli_utf8("--root", str(root), "lint", "--all", "--json")
        self.assertEqual(r_lint_all.returncode, 0, r_lint_all.stderr)
        self.assertEqual(json.loads(r_lint_all.stdout)["checked"], 0)
        r_lint_one = cli_utf8("--root", str(root), "lint", "01_Preise/Preise_2025.DOCX")
        self.assertEqual(r_lint_one.returncode, 0)
        self.assertIn("AUSGENOMMEN", r_lint_one.stdout)

    def test_unveraenderte_office_dateien_werden_nicht_neu_extrahiert(self):
        """Rohbyte-Hashing (ADR-013): zweiter build und check entpacken unveränderte Office-Dateien nicht."""
        root = neues_verzeichnis(self)
        make_docx(root / "dok.docx", paragraphs=[(None, "Verbindliche Lieferzeit beträgt 14 Tage.")])
        cfg = W.load_cfg(root)
        stille(W.cmd_build, root, cfg)
        with mock.patch.object(EX, "extract_file", wraps=EX.extract_file) as spy:
            stille(W.cmd_build, root, cfg)
            drift, _, _ = stille(W.cmd_check, root, cfg, argparse.Namespace(json=False))
            self.assertFalse(drift)
            self.assertEqual(spy.call_count, 0)

    def test_unextractable_kein_endlos_drift_und_doctor_codes(self):
        """Fehlendes pypdf, verschlüsselte .docx und Legacy .doc werden gemeldet, erzeugen aber keinen
        Endlos-Drift in check. Sobald pypdf verfügbar ist, meldet check Drift und build indexiert das PDF."""
        import types
        root = neues_verzeichnis(self)
        make(root, {"basis.md": "# Basis\n\nGrunddokument für den Test des Index.\n"})
        (root / "bericht.pdf").write_bytes(b"%PDF-1.7\n%stub\n")
        (root / "geheim.docx").write_bytes(EX.OLE2_SIG + b"\x00" * 32)
        (root / "alt.doc").write_bytes(b"legacy binary")
        cfg = W.load_cfg(root)

        with mock.patch.object(EX, "pdf_verfuegbar", return_value=False):
            b, _ = W._als_json(W.cmd_build, root, cfg)
            self.assertEqual(b["unextractable"], [
                {"path": "bericht.pdf", "reason": "fehlendes_paket"},
                {"path": "geheim.docx", "reason": "verschluesselt"},
            ])
            ck, drift = W._als_json(W.cmd_check, root, cfg)
            self.assertFalse(drift)   # kein Endlos-Drift!
            self.assertEqual(len(ck["unextractable"]), 2)
            st, _ = W._als_json(W.cmd_status, root, cfg)
            self.assertTrue(any("pypdf" in h for h in st["hints"]))
            self.assertTrue(any("geheim.docx" in h for h in st["hints"]))
            mf, _ = W._als_json(W.cmd_manifest, root, cfg)
            self.assertEqual(mf["totals"]["unextractable"], 2)
            self.assertEqual(mf["unextractable_by_reason"], {"fehlendes_paket": 1, "verschluesselt": 1})
            doc_j, doc_rc = W._als_json(W.cmd_doctor, root, cfg)
            self.assertFalse(doc_rc)   # nur Hinweise, kein Befund
            codes = {f["code"] for f in doc_j["findings"]}
            self.assertTrue({"OFFICE_PDF_EXTRA_FEHLT", "OFFICE_UNEXTRAHIERBAR", "OFFICE_LEGACY_VORHANDEN"} <= codes)

        # Nachinstallation von pypdf simuliert → check meldet Drift, build indexiert Seite 1
        fake_pypdf = types.ModuleType("pypdf")
        class _P:
            def extract_text(self): return "Quartalsumsatz beträgt 98.400 EUR."
        class _R:
            is_encrypted = False
            metadata = {"/Title": "Quartalsbericht"}
            pages = [_P()]
            def __init__(self, _p): pass
        fake_pypdf.PdfReader = _R
        with mock.patch.object(EX, "pdf_verfuegbar", return_value=True), \
             mock.patch.dict(sys.modules, {"pypdf": fake_pypdf}):
            ck2, drift2 = W._als_json(W.cmd_check, root, cfg)
            self.assertTrue(drift2)
            self.assertIn("bericht.pdf", ck2["new_changed"])
            stille(W.cmd_build, root, cfg)
            with contextlib_closing(W.require_index(root, cfg)) as c:
                res = W.search(c, cfg, "Quartalsumsatz 98.400", 3)["results"]
                self.assertEqual(res[0]["path"], "bericht.pdf")
                self.assertEqual(res[0]["heading"], "Seite 1")

    def test_unicode_bindestrich_und_inkrementeller_link_graph(self):
        """AO-1 + B-011/AO-6: Suche mit En-Dash findet ADR-001; inkrementeller Link-Graph aktualisiert
        nur geänderte Dateien und liefert identische Kanten wie ein Vollneubau."""
        root = neues_verzeichnis(self)
        make(root, {
            "00_PM/ADR/ADR-001-Preise.md": "# ADR-001 Preise\n\nFestlegung der Preisstufen.\n",
            "notiz.md": "# Notiz\n\nAllgemeiner Text ohne Querverweis auf andere Dateien.\n",
        })
        make_docx(root / "plan.docx", paragraphs=[(None, "Details stehen in ADR\u2013001 und notiz.md.")])
        cfg = W.load_cfg(root)
        stille(W.cmd_build, root, cfg)
        with contextlib_closing(W.require_index(root, cfg)) as c:
            r = W.search(c, cfg, "ADR\u2013001 Preisstufen", 3)["results"]
            self.assertEqual(r[0]["path"], "00_PM/ADR/ADR-001-Preise.md")
            edges1 = set(c.execute("select a, b from links"))
            self.assertIn(("plan.docx", "00_PM/ADR/ADR-001-Preise.md"), edges1)
            self.assertIn(("plan.docx", "notiz.md"), edges1)

        # Inhalt einer bestehenden Datei ändern: inkrementeller Pfad (ohne Neu-Extraktion von plan.docx)
        (root / "notiz.md").write_text("# Notiz\n\nVerweist nun auf ADR-001 und plan.docx.\n", encoding="utf-8")
        with mock.patch.object(EX, "extract_file", wraps=EX.extract_file) as spy:
            stille(W.cmd_build, root, cfg)
            self.assertEqual(spy.call_count, 0)   # plan.docx nicht erneut extrahiert!
        with contextlib_closing(W.require_index(root, cfg)) as c:
            inc_edges = set(c.execute("select a, b from links"))
            self.assertIn(("notiz.md", "00_PM/ADR/ADR-001-Preise.md"), inc_edges)
            # Vergleich mit Vollneubau: exakt dieselben Kanten
            c.execute("delete from meta where k='format'")
            c.commit()
        stille(W.cmd_build, root, cfg)
        with contextlib_closing(W.require_index(root, cfg)) as c:
            full_edges = set(c.execute("select a, b from links"))
        self.assertEqual(inc_edges, full_edges)

    def test_passage_widen_opt_in_kontext_und_dokumentreihenfolge(self):
        """AO-2: Mit passage_widen = 1 werden angrenzende Nachbar-Chunks überlappungsfrei in
        Dokumentreihenfolge geliefert und mit context=True markiert; Vorgabe 0 ändert nichts."""
        root = neues_verzeichnis(self)
        make(root, {
            "vertrag.md": (
                "# Vertrag\n\n"
                "## Abschnitt 1\n\nVorbemerkung zum Geltungsbereich des Rahmenvertrags in Europa.\n\n"
                "## Abschnitt 2\n\nDie Kündigungsfrist für das Spezialpaket beträgt exakt 42 Tage.\n\n"
                "## Abschnitt 3\n\nNach Ablauf der Frist verlängert sich der Vertrag automatisch um ein Jahr.\n"
            ),
        })
        cfg0 = W.load_cfg(root)
        stille(W.cmd_build, root, cfg0)
        cfg1 = W.merge(cfg0, {"rank": {"passage_widen": 1}})
        with contextlib_closing(W.require_index(root, cfg0)) as c:
            r0 = W.search(c, cfg0, "Spezialpaket 42 Tage", 3)["results"][0]
            r1 = W.search(c, cfg1, "Spezialpaket 42 Tage", 3)["results"][0]
        self.assertEqual(len(r0["passages"]), 1)
        self.assertNotIn("context", r0["passages"][0])
        # Mit passage_widen=1: Abschnitt 1 (context), Abschnitt 2 (Treffer), Abschnitt 3 (context) in Dokumentreihenfolge
        self.assertEqual([p["heading"] for p in r1["passages"]], ["Abschnitt 1", "Abschnitt 2", "Abschnitt 3"])
        self.assertTrue(r1["passages"][0].get("context"))
        self.assertNotIn("context", r1["passages"][1])
        self.assertTrue(r1["passages"][2].get("context"))
        self.assertEqual(r1["heading"], "Abschnitt 2")   # Primärtreffer bleibt heading/snippet


def contextlib_closing(c):
    import contextlib
    return contextlib.closing(c)


if __name__ == "__main__":
    unittest.main()

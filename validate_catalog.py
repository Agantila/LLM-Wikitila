#!/usr/bin/env python3
"""Katalog-Validierung für den Second-Brain-Stack (Messwerkzeug, kein Laufzeitcode).

Misst den golden_catalog_*.jsonl auf fünf Ebenen, die der reine `wikitila.py eval`
nicht abdeckt:

  1. Datei-Recall     – steht eine erwartete Datei unter den Top-k? (wie `eval`)
  2. Passagen-Präsenz – enthält die ausgegebene Passage den antworttragenden Beleg?
  3. Coverage         – sind erwartete Dateien überhaupt indexiert?
  4. Negativ          – wird bei fehlendem Wissen ein Abstention-Signal?
  5. Antwortstatus    – stimmt der gelieferte Status mit dem Feld `answer` überein?

Der Katalog erweitert das Golden-Set-Schema um:
  kind     positiv | authority | coverage | negativ
  passage  Liste antworttragender Teilstrings (müssen in der Passage stehen)
  answer   erwarteter Antwortstatus: belegt | widerspruechlich |
           belegt_gueltigkeit_unbestaetigt | nicht_belegt

Aufruf:
  python3 validate_catalog.py --root <vault> --catalog <katalog.jsonl> [-k 10] [Optionen]

Optionen:
  --gate            Exit 1 bei verletztem Abnahmekriterium (siehe unten). Bedienfehler: Exit 2.
  --min-r10 X       Unterschranke für Datei-Recall@k (Vorgabe 1.00: jeder Fall muss treffen).
  --min-mrr X       Unterschranke für MRR (Vorgabe: keine Prüfung).
  --explain         Ordnet jeden verfehlten Fall ein: nicht_im_index, vokabular, fenster, ranking.
  --json            Alle Werte als ein JSON-Objekt (auf stdout sonst nichts).
  --sweep-gate      Antwort-Tor: Raster für die Regel (ADR-008) auf diesem Katalog, drei Regelvarianten.
  --split --out-dir DIR [--holdout 0.2] [--seed 20261130]
                    Teilt den Katalog deterministisch und geschichtet nach kind in Kalibrierung
                    und Holdout (braucht keinen Index).

Ziele gehören zum Vault (ADR-008): Die erste Messung ist die Baseline, das Gate prüft sie mit
--min-r10 und --min-mrr. Schwellen für das Antwort-Tor nur am Kalibrierungsteil wählen und am
Holdout bestätigen.

--gate: Exit 1, wenn Datei-Recall@k unter der Unterschranke liegt, MRR unter seiner, eine
coverage-Datei fehlt, ein positiv/authority-Fall einen anderen Antwortstatus als `answer`
liefert oder ein Negativfall ohne Abstention-Signal bleibt. Dass Negativfälle mit Vorgabe-
Konfiguration trotzdem einen Treffer liefern, ist kein Gate-Kriterium (ADR-005).
"""

from __future__ import annotations

import argparse, json, random, re, sys, time, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikitila as W


def rank_of(res: list[dict], expect: set[str]) -> int | None:
    for i, h in enumerate(res, 1):
        if h["path"] in expect:
            return i
    return None


KINDS = ("positiv", "authority", "coverage", "negativ")
TYPEN = ("stichwort", "paraphrase", "aktueller-stand", "frontmatter")   # Feld `type`: Zusammensetzung des Katalogs (docs/validation)
STATUS = {"belegt", "widersprüchlich", "belegt_gueltigkeit_unbestaetigt", "nicht_belegt"}
ERKLAERUNGEN = ("nicht_im_index", "vokabular", "fenster", "ranking")
LAENGEN = (5, 6, 7, 8, 9, 10)          # abstain_min_len
ABDECKUNGEN = (0.34, 0.5, 0.67, 1.01)  # abstain_max_coverage; 1.01 = ohne Coverage-Kriterium
ANTEILE = (0.5, 0.67, 1.0)             # R3: Anteil fehlender Begriffe im Top-1-Ergebnis


def norm_status(s: str) -> str:
    """Katalog darf ASCII schreiben (widerspruechlich); die Ausgabe nutzt widersprüchlich."""
    return "widersprüchlich" if s == "widerspruechlich" else s


def load_catalog(path: str, warnen: list | None = None) -> list[dict]:
    """Liest den Katalog und prüft kind, passage, answer und dass jeder Fall einen Suchbegriff hat
    (sonst wäre `nicht_belegt` mit Exit 0 ein Bedienfehler als Antwortstatus). Fehler mit Datei und Zeile.
    `type` außerhalb von TYPEN ist eine Warnung (mit Zeile in `warnen`), kein Fehler: Fehlend oder leer bleibt erlaubt."""
    cases = W.jsonl_cases(path, {"q": str, "kind": str, "expect": list})
    for i, (ln, g) in enumerate(cases, 1):
        if g["kind"] not in KINDS:
            raise W.WikitilaError(f"{path}: Fall {i} ({g['q'][:40]!r}): kind {g['kind']!r} unbekannt "
                                  f"(erlaubt: {', '.join(KINDS)})")
        typ = g.get("type")
        if typ is not None and (not isinstance(typ, str) or (typ and typ not in TYPEN)):
            if warnen is not None:
                warnen.append({"zeile": ln, "q": g["q"], "type": typ})
        if "passage" in g and not (isinstance(g["passage"], list) and all(isinstance(x, str) for x in g["passage"])):
            raise W.WikitilaError(f"{path}: Fall {i}: passage muss eine Liste von Texten sein")
        if g.get("answer") is not None and norm_status(g["answer"]) not in STATUS:
            raise W.WikitilaError(f"{path}: Fall {i}: answer {g['answer']!r} unbekannt (erlaubt: {', '.join(sorted(STATUS))})")
        if not W.tokens(g["q"]):
            raise W.WikitilaError(f"{path}:{ln}: Fall {i} ({g['q'][:40]!r}) enthält keinen Suchbegriff "
                                  f"(leer oder nur Stoppwörter)")
    return [g for _, g in cases]


# ---------- Erklärung: warum ein Fall verfehlt wird oder nicht auf Rang 1 landet ----------
def erkläre(c, cfg, g: dict, res: dict, rank: int | None, indexed: set[str]) -> dict:
    """Ordnet einen Fall ein. Die Klassen sagen, welcher Hebel weiterhilft:
    nicht_im_index (Scope, Ignore, Pfad), vokabular (kein Fragewort steht wörtlich in der Datei:
    Synonyme, Register-Alias, Komposita), fenster (die Datei trifft die Abfrage, aber keiner ihrer
    Abschnitte steht im BM25-Fenster), ranking (im Fenster, aber andere Dateien stehen davor)."""
    expect = set(g["expect"])
    da = sorted(expect & indexed)
    e = {"q": g["q"], "expect": sorted(expect), "rank": rank,
         "top1": res["results"][0]["path"] if res["results"] else None}
    if not da:
        e["klasse"] = "nicht_im_index"
        return e
    stem = cfg["rank"]["stem_prefix"]
    fq = W.fts_query(g["q"], stem)
    ids = [cid for p in da for cid in W.chunk_ids(c, p)]
    trifft = set()
    if ids and fq:
        trifft = {cid for (cid,) in W.in_rows(c, "select rowid from t where rowid in ({q}) and t match ?", ids, (fq,))}
    if not trifft:
        e["klasse"] = "vokabular"
        fehlt = []
        for t in W.tokens(g["q"]):
            fq_t = f'"{t[:-2]}"*' if (stem and len(t) >= 7) else f'"{t}"'
            if not any(True for _ in W.in_rows(c, "select rowid from t where rowid in ({q}) and t match ?", ids, (fq_t,))):
                fehlt.append(t)
        e["fehlende_begriffe"] = fehlt
        return e
    fenster = {cid for cid, _ in W.bm25_fenster(c, g["q"], stem)}
    e["klasse"] = "ranking" if trifft & fenster else "fenster"
    # Diagnose über das Fenster hinaus: auf welchem BM25-Platz der beste Abschnitt der Datei steht
    e["bester_abschnitt"] = next((i for i, (cid, _) in enumerate(W.bm25_fenster(c, g["q"], stem, n=1000), 1) if cid in trifft), None)
    return e


# ---------- Antwort-Tor: Sweep (ADR-008) ----------
def levenshtein(a: str, b: str, maxd: int) -> int:
    """Abstand mit Abbruch oberhalb maxd (liefert dann maxd + 1)."""
    if abs(len(a) - len(b)) > maxd:
        return maxd + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        if min(cur) > maxd:
            return maxd + 1
        prev = cur
    return prev[-1]


class Lexikon:
    """Wortschatz des Index über fts5vocab, als temporäre Tabelle auf der Verbindung: die Indexdatei
    bleibt unverändert. R2 braucht ihn, um zwischen einem fremden Begriff und einer Umschreibung zu
    unterscheiden („Werbespruch“ statt „Slogan“)."""

    def __init__(self, c):
        c.execute("create virtual table if not exists temp.wikitila_vocab using fts5vocab(main, t, col)")
        self.c = c

    @staticmethod
    def norm(t: str) -> str:
        """Der Index legt Begriffe ohne Diakritika ab (röstung wird zu rostung): Vergleiche genauso führen."""
        return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))

    def bekannt(self, t: str) -> bool:
        return self.c.execute("select 1 from wikitila_vocab where term=? limit 1", (self.norm(t),)).fetchone() is not None

    def nachbar(self, t: str) -> bool:
        """Gibt es einen bekannten Begriff mit Abstand 1 (kürzer als 8 Zeichen) bzw. 2 (ab 8)? Kandidaten
        sind alle Begriffe mit demselben Anfangsbuchstaben: Ein Nachbar mit höchstens einem editierten
        Zeichen am Anfang teilt zumindest das erste (die seltene Ausnahme bleibt unerklärt, also vorsichtig)."""
        t = self.norm(t)
        d = 1 if len(t) < 8 else 2
        for (u,) in self.c.execute("select term from wikitila_vocab where term >= ? and term < ?",
                                   (t[0], chr(ord(t[0]) + 1))):
            if u != t and levenshtein(t, u, d) <= d:
                return True
        return False

    def zerlegbar(self, t: str) -> bool:
        """Zwei bekannte Teile (deutsches Kompositum: kakao + röstung), Optional mit Fugenelement s."""
        t = self.norm(t)
        for i in range(3, len(t) - 2):
            for rechts in (t[i:], t[i + 1:] if t[i] == "s" and len(t) - i - 1 >= 3 else ""):
                if rechts and self.bekannt(t[:i]) and self.bekannt(rechts):
                    return True
        return False

    def unerklärt(self, begriffe: list[str]) -> list[str]:
        """Unbekannte Begriffe ohne Nachbarn und ohne Zerlegung im Wortschatz."""
        return [t for t in begriffe if len(t) <= 30 and not self.nachbar(t) and not self.zerlegbar(t)]


def tor_r1(s: dict, L: int, C: float) -> bool:
    """Regel im Suchpfad: unbekannter Begriff ab Länge L plus Abdeckung unter C."""
    return any(len(t) >= L for t in s["unmatched"]) and s["coverage"] < C


def tor_r2(s: dict, L: int, C: float) -> bool:
    """Unerklärter fremder Begriff (kein Nachbar, keine Zerlegung) ab Länge L plus Abdeckung unter C."""
    return any(len(t) >= L for t in s["unerklärt"]) and s["coverage"] < C


def tor_r3(s: dict, A: float) -> bool:
    """Mindestens zwei bekannte Begriffe, und der Anteil davon, die im Top-1-Ergebnis fehlen, erreicht A."""
    return s["bekannt"] >= 2 and len(s["top1_missing"]) / s["bekannt"] >= A


def sweep(signale: list[dict]) -> dict:
    """Je Zelle: abgefangene Negativ-Fälle und Fehl-Abstentionen bei positiv/authority.
    Nur Fälle zählen, die ohne Regel `belegt` sind: bei den anderen ändert die Regel nichts."""
    neg = [s for s in signale if s["kind"] == "negativ" and not s["abstain"]]
    pos = [s for s in signale if s["kind"] in ("positiv", "authority")]
    out = {"negativ_basis": len(neg), "positiv": len(pos)}
    for name, regel, stufen in (("R1", tor_r1, LAENGEN), ("R2", tor_r2, LAENGEN)):
        out[name] = [{"L": L, "C": C, "neg": sum(1 for s in neg if regel(s, L, C)),
                      "fp": sum(1 for s in pos if regel(s, L, C))} for L in stufen for C in ABDECKUNGEN]
    out["R3"] = [{"A": A, "neg": sum(1 for s in neg if tor_r3(s, A)), "fp": sum(1 for s in pos if tor_r3(s, A))}
                 for A in ANTEILE]
    return out


# ---------- Split: Kalibrierung und Holdout ----------
def teilen(gold: list[dict], holdout: float, seed: int) -> tuple[list[dict], list[dict]]:
    """Deterministisch (Seed) und geschichtet nach kind. Je Art mindestens ein Fall im Holdout, wenn die
    Art mindestens zwei hat; sonst bleibt der einzige Fall in der Kalibrierung. Reihenfolge wie im Katalog."""
    rng = random.Random(seed)
    kal, hold = set(), set()
    for kind in sorted({g["kind"] for g in gold}):
        idx = [i for i, g in enumerate(gold) if g["kind"] == kind]
        rng.shuffle(idx)
        n = min(len(idx) - 1, max(1, round(len(idx) * holdout))) if len(idx) >= 2 and holdout > 0 else 0
        hold.update(idx[:n]); kal.update(idx[n:])
    return [g for i, g in enumerate(gold) if i in kal], [g for i, g in enumerate(gold) if i in hold]


# ---------- Messung ----------
KNAPP_SCHWELLE = 0.05   # relativer BM25-Abstand, unter dem zwei Abschnitte derselben Datei als gleichwertig gelten


def knapper_abstand(c, cfg, q: str, path: str) -> bool:
    """Stabilität (ADR-024): Liegen die beiden besten Abschnitte der Top-1-Datei nach BM25 so nah
    beieinander, dass eine andere Auswahlregel `passages[0]` ohne echten Relevanzunterschied
    umstellen würde? Gemessen wird der relative Abstand der BM25-Werte; fehlt ein zweiter
    Abschnitt oder der Abstand ist groß genug, ist der Fall stabil."""
    try:
        stem = bool((cfg.get("rank") or {}).get("stem_prefix", True))
        fenster = W.bm25_fenster(c, q, stem)
        if len(fenster) < 2:
            return False
        cids = [cid for cid, _ in fenster]
        pfade = dict(c.execute("select cid, path from chunks where cid in ({})".format(",".join("?" * len(cids))), cids))
        eigene = [score for cid, score in fenster if pfade.get(cid) == path]
        if len(eigene) < 2:
            return False
        best, zweit = abs(eigene[0]), abs(eigene[1])
        return best > 0 and (best - zweit) / best < KNAPP_SCHWELLE
    except Exception:
        return False


def beleg_passage(treffer: dict) -> dict:
    """Die Beleg-Passage eines Treffers (ADR-003/ADR-024): die Passage, zu der `heading` und `snippet` des
    Treffers gehören (der Snippet ist ein Präfix ihres Textes). Bei der Vorgabe (`passage_widen = 0`) ist das
    `passages[0]`. Mit `passage_widen` stehen bis zu drei Treffer-Abschnitte und ihre Nachbarn in
    Dokumentreihenfolge; die Treffer-Passage kann dann weiter hinten stehen und ist nie `context: true`
    (B-099-Messung 2026-12-05: die „erste Passage ohne context“ traf in 4 von 27 Fällen einen Neben-Treffer)."""
    passagen = treffer.get("passages") or []
    if not passagen:
        return {}
    kopf, snip = treffer.get("heading"), (treffer.get("snippet") or "").strip()
    for p in passagen:
        if not p.get("context") and p.get("heading") == kopf and (p.get("body") or "").startswith(snip):
            return p
    return next((p for p in passagen if not p.get("context")), passagen[0])


def frage_deckung(qt: list[str], text: str, stem: bool) -> float:
    """Deckungsgrad (ADR-024): Anteil der Frage-Begriffe, die in `text` als Wort vorkommen — mit derselben
    Stamm-Präfix-Regel wie die Suche (`fts_query`: ab 7 Zeichen ohne die letzten zwei). Ein Teilstring
    zählt nicht ("rot" steckt nicht in "Brot"), sonst würde die Deckung überschätzt."""
    if not qt:
        return 1.0
    woerter = set(re.findall(r"\w+", W.EX.normalize_text(text).lower()))

    def drin(t: str) -> bool:
        if t in woerter:
            return True
        return stem and len(t) >= 7 and any(w.startswith(t[:-2]) for w in woerter)

    return sum(1 for t in qt if drin(t)) / len(qt)


def messen(c, cfg, gold: list[dict], a) -> dict:
    """Misst den Katalog und liefert alle Werte in einem Objekt (Grundlage für Text- und JSON-Bericht)."""
    indexed = {p for (p,) in c.execute("select path from files")}
    ranks, lat, verfehlt, passagen_fehlend, erklaerungen, signale = [], [], [], [], [], []
    p_total = p_top1 = p_voll = p_topk = 0
    p_passage0 = deckung_unter_1 = 0
    deckungen: list[float] = []
    knapp: list[dict] = []
    stem_prefix = bool((cfg.get("rank") or {}).get("stem_prefix", True))
    cov_total = cov_da = 0
    cov_fehlend = []
    n_total = n_fp = n_signal = n_cov = 0
    n_beispiele, n_ohne = [], []
    a_total = a_ok = 0
    a_abw = []
    lex = Lexikon(c) if a.sweep_gate else None
    for g in gold:
        t0 = time.time()
        full = W.search(c, cfg, g["q"], a.k)
        lat.append(time.time() - t0)
        res = full["results"]
        if g.get("answer") and g["kind"] != "coverage":
            a_total += 1
            got = full.get("answer_status")
            if got == norm_status(g["answer"]):
                a_ok += 1
            else:
                a_abw.append({"q": g["q"], "kind": g["kind"], "erwartet": norm_status(g["answer"]), "geliefert": got})
        if a.sweep_gate:
            unb = full.get("unmatched_terms") or []
            signale.append({"kind": g["kind"], "unmatched": unb, "coverage": full.get("term_coverage", 1.0),
                             "unerklärt": lex.unerklärt(unb) if unb else [],
                             "bekannt": len(W.tokens(g["q"])) - len(unb),
                             "top1_missing": full.get("top1_missing_terms") or [],
                             "abstain": full.get("answer_status") == "nicht_belegt"})
        if g["kind"] in ("positiv", "authority"):
            expect = set(g["expect"])
            rk = rank_of(res, expect)
            ranks.append(rk)
            if not rk:
                verfehlt.append({"q": g["q"], "expect": sorted(expect)})
            if a.explain and rk != 1:
                erklaerungen.append(erkläre(c, cfg, g, full, rk, indexed))
            if g.get("passage"):
                p_total += 1
                snip1 = res[0]["snippet"] if res else ""
                voll = " ".join(p["heading"] + " " + p["body"] for p in res[0]["passages"]) if res and res[0].get("passages") else ""
                alle = " ".join(h["snippet"] for h in res)
                p_top1 += any(kw in snip1 for kw in g["passage"])
                p_voll += any(kw in voll for kw in g["passage"])
                if any(kw in alle for kw in g["passage"]):
                    p_topk += 1
                else:
                    passagen_fehlend.append({"q": g["q"], "passage": g["passage"], "top1": res[0]["path"] if res else "-"})
                # ADR-024 (E2): die drei Messgrößen, mit denen eine Auswahlregel für passages[0] erst
                # belastbar entschieden werden kann.
                erste = beleg_passage(res[0]) if res else {}
                erster_text = erste.get("heading", "") + " " + erste.get("body", "")
                p_passage0 += any(kw in erster_text for kw in g["passage"])           # Belegquote (exakt wie top1_voll)
                qt = W.tokens(g["q"])
                if qt:
                    deckung = frage_deckung(qt, erster_text, stem_prefix)            # Deckungsgrad
                    deckungen.append(deckung)
                    deckung_unter_1 += deckung < 1.0
                if res and knapper_abstand(c, cfg, g["q"], res[0]["path"]):           # Stabilität
                    knapp.append({"q": g["q"], "top1": res[0]["path"]})
        elif g["kind"] == "coverage":
            cov_total += 1
            for p in g["expect"]:
                if p in indexed:
                    cov_da += 1
                else:
                    cov_fehlend.append(p)
        elif g["kind"] == "negativ":
            n_total += 1
            if full.get("answer_status") != "nicht_belegt":
                n_fp += 1
                n_beispiele.append({"q": g["q"], "path": res[0]["path"] if res else "-",
                                    "snippet": res[0]["snippet"][:70] if res else ""})
            sig = bool(full.get("unmatched_terms") or full.get("top1_missing_terms"))
            n_signal += sig
            n_cov += full.get("term_coverage", 1.0) < 1.0
            if not sig and full.get("term_coverage", 1.0) >= 1.0 and full.get("answer_status") != "nicht_belegt":
                n_ohne.append(g["q"])
    n = len(ranks)
    rec = {f"r{k_}": sum(1 for x in ranks if x and x <= k_) / n if n else 0.0 for k_ in (1, 3, 5, a.k)}
    mrr = sum(1 / x for x in ranks if x) / n if n else 0.0
    erg = {
        "katalog": {"gesamt": len(gold), **{k: sum(1 for g in gold if g["kind"] == k) for k in KINDS}},
        "index": {"dateien": len(indexed)},
        "recall": {"n": n, **rec, "mrr": mrr, "p50_ms": round(W.pct(lat, 0.50) * 1000), "p95_ms": round(W.pct(lat, 0.95) * 1000),
                   "verfehlt": verfehlt},
        "passagen": {"gesamt": p_total, "top1_snippet": p_top1, "top1_passage": p_passage0, "top1_voll": p_voll,
                     "topk_snippet": p_topk, "top1_deckung": round(sum(deckungen) / len(deckungen), 3) if deckungen else None,
                     "deckung_unter_1": deckung_unter_1, "knapp": knapp, "fehlend": passagen_fehlend},
        "coverage": {"gesamt": cov_total, "indexiert": cov_da, "fehlend": cov_fehlend},
        "negativ": {"gesamt": n_total, "falsch_positiv": n_fp, "signal": n_signal, "coverage_unter_1": n_cov,
                    "beispiele": n_beispiele, "ohne_signal": n_ohne},
        "antwortstatus": {"gesamt": a_total, "ok": a_ok, "abweichungen": a_abw},
    }
    if a.explain:
        erg["erklaerung"] = erklaerungen
    if a.sweep_gate:
        erg["sweep"] = sweep(signale)
    return erg


def gate_kriterien(erg: dict, a) -> list[str]:
    rec = erg["recall"]
    failed = []
    # Recall/MRR nur bewerten, wenn der Katalog positiv/authority-Fälle hat (n=0 wäre sonst immer 0,00).
    if rec["n"] > 0 and rec[f"r{a.k}"] < a.min_r10 - 1e-9:
        failed.append(f"Datei-Recall@{a.k} {rec[f'r{a.k}']:.2f} unter {a.min_r10:.2f}")
    if rec["n"] > 0 and a.min_mrr is not None and rec["mrr"] < a.min_mrr - 1e-9:
        failed.append(f"MRR {rec['mrr']:.3f} unter {a.min_mrr:.3f}")
    if erg["coverage"]["fehlend"]:
        failed.append(f"{len(erg['coverage']['fehlend'])} coverage-Datei(en) nicht im Index")
    pos_abw = [x for x in erg["antwortstatus"]["abweichungen"] if x["kind"] in ("positiv", "authority")]
    if pos_abw:
        failed.append(f"{len(pos_abw)} positiv/authority-Fall/Fälle mit falschem Antwortstatus")
    if erg["negativ"]["ohne_signal"]:
        failed.append(f"{len(erg['negativ']['ohne_signal'])} Negativfall/-fälle ohne Abstention-Signal")
    return failed


def bericht(erg: dict, a) -> None:
    """Textbericht; dieselben Zahlen wie das JSON-Objekt."""
    kat, rec, pa, cv, ne, an = (erg[k] for k in ("katalog", "recall", "passagen", "coverage", "negativ", "antwortstatus"))
    print(f"Katalog: {kat['gesamt']} Fälle ({kat['positiv']} positiv, {kat['authority']} authority, "
          f"{kat['coverage']} coverage, {kat['negativ']} negativ)")
    print(f"Index: {erg['index']['dateien']} Dateien\n")
    print(f"== 1. Datei-Recall (positiv + authority, n={rec['n']}) ==")
    print(f"R@1 {rec['r1']:.2f}  R@3 {rec['r3']:.2f}  R@5 {rec['r5']:.2f}  R@{a.k} {rec[f'r{a.k}']:.2f}  "
          f"MRR {rec['mrr']:.3f}  p50 {rec['p50_ms']}ms  p95 {rec['p95_ms']}ms")
    if rec["verfehlt"]:
        print("  verfehlt:")
        for v in rec["verfehlt"]:
            print(f"    - {v['q'][:80]}  erwartet: {v['expect']}")
    print("\n== 2. Passagen-Präsenz (positiv + authority, mit passage-Assertion) ==")
    t = max(1, pa["gesamt"])
    print(f"Top-1-Snippet (260 Zeichen): {pa['top1_snippet']}/{pa['gesamt']} ({pa['top1_snippet']/t:.0%})  |  "
          f"Top-1-Datei, volle Passagen: {pa['top1_voll']}/{pa['gesamt']} ({pa['top1_voll']/t:.0%})  |  "
          f"irgendein Top-{a.k}-Snippet: {pa['topk_snippet']}/{pa['gesamt']} ({pa['topk_snippet']/t:.0%})")
    if pa["gesamt"]:
        deck = pa["top1_deckung"]
        deck_txt = f"{deck:.2f}" if deck is not None else "-"
        print(f"ADR-024-Messgrößen für passages[0]:  Belegquote (volle erste Passage): {pa['top1_passage']}/{pa['gesamt']} "
              f"({pa['top1_passage']/t:.0%})  |  Deckungsgrad (Frage-Begriffe in passages[0]): {deck_txt} "
              f"(Fälle unter 1,0: {pa['deckung_unter_1']})  |  Stabilität: {pa['gesamt'] - len(pa['knapp'])}/{pa['gesamt']} "
              f"ohne knappen Abstand")
        if pa["knapp"]:
            print(f"  knapper BM25-Abstand (< {KNAPP_SCHWELLE:.0%}) zwischen den beiden besten Abschnitten der Top-1-Datei —")
            print("  eine andere Auswahlregel könnte passages[0] ohne echten Relevanzunterschied umstellen:")
            for v in pa["knapp"]:
                print(f"    - {v['q'][:70]}  (top1={v['top1']})")
    if pa["fehlend"]:
        print(f"  Beleg fehlt in allen Top-{a.k}-Snippets:")
        for v in pa["fehlend"]:
            print(f"    - {v['q'][:70]}  benötigt {v['passage']}  (top1={v['top1']})")
    print("\n== 3. Coverage (erwartete Dateien indexiert?) ==")
    print(f"{cv['indexiert']}/{cv['gesamt']} erwartete Dateien im Index")
    if cv["fehlend"]:
        print("  nicht indexiert (Erweiterung fehlt in include_ext):")
        for p in cv["fehlend"]:
            print(f"    - {p}")
    print("\n== 4. Negativ (Abstention erwartet, answer_status = nicht_belegt) ==")
    t = max(1, ne["gesamt"])
    print(f"Falsch-positive (keine Abstention): {ne['falsch_positiv']}/{ne['gesamt']} ({ne['falsch_positiv']/t:.0%})")
    print(f"Abstention-Signal vorhanden (unmatched_terms/top1_missing_terms): {ne['signal']}/{ne['gesamt']}")
    print(f"Coverage-Note < 1,0 (term_coverage/uncovered): {ne['coverage_unter_1']}/{ne['gesamt']}")
    if ne["ohne_signal"]:
        print("  Ohne Abstention-Signal bei voller Term-Deckung — die Stichwörter stehen im Korpus:")
        for q in ne["ohne_signal"]:
            print(f"    - {q[:70]}")
        print("  Hinweis: Erst den Korpus auf die Stichwörter prüfen (Selbstverschleppung durch Test-Doku?),")
        print("           erst dann Schwellen ändern — Korpus prüfen, dann Schwellen.")
    if ne["beispiele"]:
        print("  Beispiele (Frage -> gelieferter Treffer):")
        for b in ne["beispiele"]:
            print(f"    - {b['q'][:60]} -> {b['path']}  «{b['snippet']}»")
    print("\n== 5. Antwortstatus (Feld answer, positiv/authority/negativ) ==")
    print(f"{an['ok']}/{an['gesamt']} wie erwartet")
    for x in an["abweichungen"]:
        print(f"    - [{x['kind']}] {x['q'][:60]}  erwartet {x['erwartet']}, geliefert {x['geliefert']}")
    if "erklaerung" in erg:
        print("\n== 6. Erklärung (verfehlt oder nicht auf Rang 1) ==")
        anz = {k: sum(1 for e in erg["erklaerung"] if e["klasse"] == k) for k in ERKLAERUNGEN}
        print("Klassen: " + " · ".join(f"{k} {v}" for k, v in anz.items()))
        print("  nicht_im_index: Scope, Ignore oder Pfad prüfen · vokabular: Synonym, Register-Alias, Kompositum · "
              "fenster: Datei trifft die Frage, aber nicht unter den besten 60 Abschnitten · "
              "ranking: im Fenster, andere Dateien stehen davor")
        for e in erg["erklaerung"]:
            lage = "verfehlt" if e["rank"] is None else f"Rang {e['rank']}"
            print(f"  [{e['klasse']}] {lage}  «{e['q'][:70]}»  erwartet: {', '.join(e['expect'])}  Top-1: {e['top1']}")
            if e.get("fehlende_begriffe"):
                print(f"     Begriffe der Frage, die in der Datei nirgends stehen: {', '.join(e['fehlende_begriffe'])}")
            if e.get("bester_abschnitt"):
                print(f"     bester Abschnitt der Datei auf BM25-Platz {e['bester_abschnitt']} (die Suche sieht 60)")
    if "sweep" in erg:
        sw = erg["sweep"]
        print(f"\n== {'7' if 'erklaerung' in erg else '6'}. Antwort-Tor: Sweep (ADR-008) ==")
        print(f"Basis: {sw['negativ_basis']} Negativ-Fälle, die ohne Regel belegt sind; {sw['positiv']} positiv/authority-Fälle. "
              f"Zelle = abgefangene Negativ-Fälle / Fehl-Abstentionen. "
              f"Zur Vorgabe werden nur Zellen ohne Fehl-Abstention, und nur am Holdout bestätigt.")
        for name in ("R1", "R2"):
            titel = "unbekannter Begriff ab Länge L, Abdeckung unter C" if name == "R1" else \
                "unerklärter fremder Begriff (kein Nachbar, keine Zerlegung) ab L, Abdeckung unter C"
            print(f"{name}: {titel}")
            print("  L \\ C  " + "  ".join(f"{C:>8}" for C in ABDECKUNGEN))
            for L in LAENGEN:
                print(f"  {L:>5}  " + "  ".join(f"{z['neg']}/{z['fp']:<6}" for z in sw[name] if z["L"] == L))
        print("R3: Anteil der bekannten Begriffe, die im Top-1-Ergebnis fehlen, ab A (mindestens 2 bekannte)")
        print("  " + "  ".join(f"A {z['A']}: {z['neg']}/{z['fp']}" for z in sw["R3"]))
    print("\n== Einordnung ==")
    print("Datei-Recall ist KEIN Nachweis für Antwortqualität. Passagen-Präsenz, "
          "Negativ-Abstention und Coverage sind die eigentlichen Vertrauensmetriken.")
    if erg.get("unbekannte_typen"):
        print(f"\nWarnung: {len(erg['unbekannte_typen'])} Fall/Fälle mit type außerhalb von {', '.join(TYPEN)} "
              f"(Zeile {', '.join(str(u['zeile']) for u in erg['unbekannte_typen'])}) — gemessen, aber falsch etikettiert.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Katalog-Validierung (Recall, Passage, Coverage, Negativ, Antwortstatus)")
    ap.add_argument("--root", default=".")
    ap.add_argument("--catalog", required=True)
    ap.add_argument("-k", type=W.positive_int, default=10)
    ap.add_argument("--gate", action="store_true", help="Exit 1 bei verletztem Abnahmekriterium (CI)")
    ap.add_argument("--min-r10", type=float, default=1.0, help="Unterschranke für Datei-Recall@k (Vorgabe 1.00)")
    ap.add_argument("--min-mrr", type=float, default=None, help="Unterschranke für MRR (Vorgabe: keine Prüfung)")
    ap.add_argument("--explain", action="store_true", help="verfehlte Fälle einordnen")
    ap.add_argument("--json", action="store_true", help="alle Werte als JSON-Objekt")
    ap.add_argument("--sweep-gate", action="store_true", help="Antwort-Tor: Raster für die Regel auf diesem Katalog")
    ap.add_argument("--split", action="store_true", help="Katalog in Kalibrierung und Holdout teilen (kein Index nötig)")
    ap.add_argument("--out-dir", default=None, help="Ziel-Ordner für --split")
    ap.add_argument("--holdout", type=float, default=0.2, help="Anteil des Holdout an jeder Art (Vorgabe 0.2)")
    ap.add_argument("--seed", type=int, default=20261130, help="Seed für --split (deterministisch)")
    a = ap.parse_args()
    # In Pipes hängt die Ausgabe sonst vom Zeichensatz des Systems ab (unter Windows die Codepage, nicht UTF-8)
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    root = Path(a.root).resolve()
    unbekannt: list[dict] = []   # Fälle mit `type` außerhalb der dokumentierten Werte: Warnung, wird gemessen
    try:
        gold = load_catalog(a.catalog, unbekannt)
        for u in unbekannt:
            print(f"Warnung: {a.catalog}:{u['zeile']}: type {u['type']!r} ist keiner der dokumentierten Werte "
                  f"({', '.join(TYPEN)}) — Fall «{u['q'][:40]}» wird gemessen", file=sys.stderr)
        if a.split:
            if not a.out_dir:
                raise W.WikitilaError("--split braucht --out-dir (Ziel-Ordner für die beiden Teile)")
            if not 0 <= a.holdout < 1:
                raise W.WikitilaError(f"--holdout muss zwischen 0 und 1 liegen: {a.holdout}")
            kal, hold = teilen(gold, a.holdout, a.seed)
            out = Path(a.out_dir)
            out.mkdir(parents=True, exist_ok=True)
            stem = Path(a.catalog).stem
            arten = lambda fälle: ", ".join(f"{k} {sum(1 for g in fälle if g['kind'] == k)}" for k in KINDS if any(g["kind"] == k for g in fälle))
            for name, teile in (("kalibrierung", kal), ("holdout", hold)):
                pfad = out / f"{stem}.{name}.jsonl"
                pfad.write_text("".join(json.dumps(g, ensure_ascii=False) + "\n" for g in teile), encoding="utf-8")
                print(f"{name}: {len(teile)} Fälle ({arten(teile)}) → {pfad}")
            print("Schwellen und Ziele nur am Kalibrierungsteil wählen (validate_catalog.py --sweep-gate), "
                  "dann am Holdout bestätigen.")
            return
        if not root.is_dir():
            raise W.WikitilaError(f"Ordner nicht gefunden: {root}")
        cfg = W.load_cfg(root)
        c = W.require_index(root, cfg)
    except W.WikitilaError as e:
        print(f"FEHLER: {e}", file=sys.stderr)
        sys.exit(2)
    try:
        erg = messen(c, cfg, gold, a)
    finally:
        c.close()
    erg["unbekannte_typen"] = unbekannt
    failed = gate_kriterien(erg, a)
    if a.gate:
        erg["gate"] = {"bestanden": not failed, "verletzt": failed}
    if a.json:
        print(json.dumps(erg, ensure_ascii=False, indent=1))
    else:
        bericht(erg, a)
        if a.gate:
            print(f"\nGATE: {'bestanden' if not failed else 'nicht bestanden (' + '; '.join(failed) + ')'}")
    if a.gate and failed:
        sys.exit(1)


if __name__ == "__main__":
    main()

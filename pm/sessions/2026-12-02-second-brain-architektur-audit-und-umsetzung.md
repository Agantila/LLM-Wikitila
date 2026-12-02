# Sitzungsnotiz: Second-Brain-Architektur-Audit & Umsetzung ADR-019

**Datum:** 2026-12-02 · **Branch:** `fix/offene-punkte-0.7.0` (lokal committet) · **Bezug:** [Plan 2026-12-02-second-brain-architektur-audit](../plans/2026-12-02-second-brain-architektur-audit.md), [ADR-019](../adr/ADR-019-belegpruefung-freshness-und-cloud-grenze.md), B-077 bis B-084

## Was getan wurde

1. **Systematische Architektur-Prüfung gegen das hybride Second-Brain-/AIOS-Referenzmodell:**
   - Alle 14 Anforderungen aus der YouTube-Zusammenfassung (Leitprinzip, Hybrid-Trennung, Risse 1–4, Prüfzentrum-Lehren, Wissensaufnahme Schritte 1–5; Schritte 6–8 als nicht im Auszug markiert) am Quellcode von LLM-Wikitila (Stand 0.7.0) geprüft und nach **Besser / Gleich / Schlechter / Nicht abgedeckt** eingestuft.
   - Acht konkrete Code-Befunde (`SB-1` bis `SB-8`) verifiziert, darunter zwei echte Vertragsabweichungen (`stale_after` wirkte nicht im Antwort-Tor; `search()` warnte nicht bei Format-/Options-Drift) und eine Datenschutzlücke (Cloud-Graph maskierte Inhalte nicht; `[embedding]`/`[decision]` hatten keine `localhost`-Prüfung).
   - Bewusste Abgrenzung gegen ADR-001 dokumentiert (kein Cloud-Judge „Jeff“, kein AIOS-Monolith, kein Web-Crawler, kein manuelles Prüfzentrum).
2. **Umsetzung nach Owner-Freigabe (E1–E8):**
   - **AP 1 (B-077):** `stale_after`-Bugfix im Antwort-Tor (`belegt_gueltigkeit_unbestaetigt`), Format-/Options-/Alterswarnung (`[index] warn_stale_hours`) in `search()`, `search --refresh`.
   - **AP 2 (B-078):** Einheitliche Cloud-Sperre (`host_ist_lokal` + `pruefe_cloud_freigabe`) für `embed_texts`, `decide`, `decide_systemone`, `wikitila_graph.py`; Pflicht-Maskierung (`ausgabe_maskierung`) vor jedem Cloud-Versand; `[privacy] local_only` + Frontmatter `cloud: deny`/`privacy: local`; `graphify-out/wikitila_cloud_audit.jsonl`; `doctor`-Hinweis `CLOUD_ENDPOINT_KONFIGURIERT`.
   - **AP 3–5 (B-079, B-080, B-081):** Neues Stdlib-Modul `wikitila_verify.py` (in `pyproject.toml`, lazy-importiert in `wikitila.py`) für `verify` (Links, wörtliche Zitate inkl. Office/PDF, Zahlen/Daten/Versionen, `--strict-numbers`), `triage` (offene menschliche Entscheidungen, Exit 1 bei Fällen) und `preflight` (`lint` + `verify` + FTS5-/Authority-Konfliktprüfung); Stdlib-HTML-Extraktor (`.html`/`.htm`, Opt-in) in `wikitila_extract.py`.
   - **Tests & Doku (B-084):** 8 neue Tests in `test_wikitila.py`, `test_wikitila_extract.py` und `test_wikitila_graph.py` inkl. `TestJsonContract` und `test_maskierung_alle_befehle` erweitert; Doku DE+EN, `SECURITY.md`, `SKILL.md`, `AGENTS.md`, `config.example.toml`, `CHANGELOG.md`, `ADR-019` (`angenommen`), `INDEX.md`, `BACKLOG.md`, `STATUS.md`, `ROADMAP.md` und Plan-Ergebnis aktualisiert.

## Gates

Alle sechs Gates über `tools/gates.sh` grün (216/216 Unit-Tests inkl. `LC_ALL=C`, `ruff`, Demo-Korpus `build`, `--gate`, `lint --all`, dazu `verify --all` und `triage` auf dem Demo-Korpus mit Exit 0).

## Was offen ist / was die nächste Sitzung wissen muss

- **Lokal committet, noch nicht gepusht/veröffentlicht:** Der Stand (`0.7.0` + `ADR-019`) ist auf `fix/offene-punkte-0.7.0` lokal committet (`ADR-018` und `pm/plans/2026-12-02-mehrsprachigkeit.md` blieben als `0.8.0`-Entwurf uncommittet). Push/PR/Release folgen erst auf ausdrücklichen Auftrag des Owners.
- **Owner-Prüfung am Referenz-Vault vor Release:** Prüfen, ob abgelaufene `stale_after`-Einträge im eigenen `authority_register.json` nun erwartungsgemäß `belegt_gueltigkeit_unbestaetigt` liefern (und ggf. `stale_after` nachziehen); `triage` und `verify --all` einmal im echten Betrieb sichten.
- **Offene P3-Folgepunkte:** `B-082` (Graph-Zitatbelege `run --with-quotes`, zurückgestellt bis `B-061` am echten Ollama gemessen ist) und `B-083` (optionale lokale PDF-Brücke, verknüpft mit `B-043`).

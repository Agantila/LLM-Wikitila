# LLM-Wikitila

**Schnelle, belegte Suche + lokaler Wissensgraph für jeden Projekt-Ordner** — ohne Vector Store, ohne Cloud, ohne Modell im Laufzeitpfad.

LLM-Wikitila macht einen Projekt-Ordner (Second Brain, Dokumentations-Ordner, Markdown-Vault) in Sekunden durchsuchbar und liefert **belegte Aussagen statt bloßer Fundstellen**: Datei, Überschrift und Originalpassage, mit Authority-, Ablösungs- und Gültigkeits-Prüfung. Neben Markdown und Text werden **Office-Standard-Dateitypen direkt indexiert** — Word, Excel, PowerPoint (`.docx`/`.xlsx`/`.pptx`), LibreOffice (`.odt`/`.ods`/`.odp`), CSV/TSV und RTF (sowie Opt-in `.html`/`.htm`) ohne jedes Zusatzpaket, PDF mit dem optionalen Paket `pypdf`. Auf der Schreibseite prüfen reine Stdlib-Gates Links, wörtliche Zitate, Zahlen und Register-Konflikte (`lint`, `verify`, `preflight`, `triage`), während eine durchgängige Cloud-Grenze `local_only`-Dateien lokal hält und ausgehende Texte vor jedem Opt-in-`--allow-cloud`-Aufruf maskiert. Ein optionaler lokaler Wissensgraph (Graphify + kleines lokales Modell) ergänzt Navigation und Querbezüge — er ist nie die Belegquelle.

> English version: [README.md](README.md)

## Belegte Vorteile (gemessen)

| Vorteil | Messwert |
|---|---|
| Trefferquote | **R@10 1,00** auf einem 50-Fragen-Katalog; `graphify query` (Graph-RAG) erreicht 0,25 |
| Geschwindigkeit | ~20 ms je Suche, deterministisch, kein Dienst, keine GPU |
| Beleg statt Behauptung | Originalpassage + Zitat statt Graph-Zusammenfassung |
| Gültigkeit statt Relevanz | Authority-Register löst ab, welche Quelle maßgeblich und noch aktuell ist |
| Kontrolliertes „nicht belegt“ | Signale für fehlendes Wissen statt plausibler Falschantwort |
| Kein Vector Store nötig | SQLite FTS5/BM25 reicht; Embedding ist messbar überflüssig |
| Kein Modell im Laufzeitpfad | Decision-Modelle verschlechterten Ranking und Antwort-Tor gemessen |

*Gemessen am 2026-11-15 mit LLM-Wikitila 0.1.0–0.2.0 am privaten 50-Fragen-Katalog des Owners; aus dem Repo nicht nachmessbar. Die Werte altern mit jeder Änderung an Korpus, Katalog und Code — der aktuelle Stand der Werkzeugkette steht in der [CI](https://github.com/Agantila/LLM-Wikitila/actions), der eines Vaults kommt aus seinem eigenen Katalog ([docs/validation.de.md](docs/validation.de.md)).*

Details und Messgrenzen: [docs/benefits.de.md](docs/benefits.de.md) · [docs/validation.de.md](docs/validation.de.md)

## Schnellstart

```bash
# 1. In einem Projekt-Ordner einrichten (idempotent)
./install.sh /pfad/zum/projekt-ordner          # oder: python3 wikitila.py --root <ordner> init (unter Windows: wikitila.cmd)

# 2. Suchen (rund 20 ms; --refresh führt vorab einen inkrementellen Build aus)
python3 wikitila.py --root /pfad/zum/projekt-ordner search "Wie hoch ist der Preis?" -k 5

# 3. Coverage, Aktualität und Gesundheit prüfen
python3 wikitila.py --root /pfad/zum/projekt-ordner manifest
python3 wikitila.py --root /pfad/zum/projekt-ordner check      # Exit 0 = aktuell, Exit 1 = Drift
python3 wikitila.py --root /pfad/zum/projekt-ordner doctor     # Gesundheitsprüfung: Index, Register, Graph, Scope, Cloud-Endpunkte

# 4. Schreibseite & menschliche Entscheidungsliste prüfen (rein Stdlib)
python3 wikitila.py --root /pfad/zum/projekt-ordner preflight notiz.md  # Aufnahme-Gate: lint + verify + FTS5-/Register-Konflikte
python3 wikitila.py --root /pfad/zum/projekt-ordner verify --all        # prüft Links, wörtliche Zitate, Zahlen/Daten/Versionen
python3 wikitila.py --root /pfad/zum/projekt-ordner triage              # offene Entscheidungen: unbestätigte/abgelaufene Register-Einträge
python3 wikitila.py --root /pfad/zum/projekt-ordner lint --all          # Frontmatter-Konvention
```

Jede Antwort trägt `answer_status` (`belegt` · `widersprüchlich` · `belegt_gueltigkeit_unbestaetigt` · `nicht_belegt`), Flags wie `kanonisch` / `überholt durch` / `veraltet`, die Originalpassagen (`passages`) sowie eine Coverage-Note (`term_coverage`/`uncovered`) und einen `trace`.

Der Beleg ist die Passage, zu der `heading` und `snippet` des Treffers gehören (bei der Vorgabe `passages[0]`; mit `passage_widen` kann sie weiter hinten stehen, nie als `context: true`-Chunk). Der optionale Graph verstärkt nur vorhandene Text-Treffer — er ist kein Rückfall und nie Beleg: Bei `nicht_belegt` formulieren Agenten mit Wörtern aus dem Korpus um, versuchen `rg` und nutzen `graphify explain`/`path` nur für Kandidaten-Dateien ([agentische Einrichtung](docs/agentic-setup.de.md)).

## Installation

Für Menschen: [docs/installation.de.md](docs/installation.de.md) — Voraussetzungen, Schritt für Schritt, Fehlerbehebung.
Für KI-Agenten (Neuaufbau, Second-Brain-Übergang oder Updates): [docs/agentic-setup.de.md](docs/agentic-setup.de.md) — Universal-Bootstrap-Prompt, `wikitila.py inspect --json`, Antwortvertrag und Pflege-Regeln (Englisch: [docs/agentic-setup.en.md](docs/agentic-setup.en.md)).

**Plattform-Hinweis:** Die Befehle in diesem README zeigen die Linux-/macOS-Notation (`python3`, `/pfad/…`). Unter Windows heißt der Interpreter `python` oder `py -3` und Pfade lauten `C:/…`; `./install.sh` und `./wikitila` (Git Bash) wählen den Interpreter selbst. Details: Abschnitt [Windows](docs/installation.de.md#windows) in der Installationsanleitung.

## Was mitgeliefert wird

```
LLM-Wikitila/
├── wikitila.py                # Hauptwerkzeug: inspect · init · build · search · coverage · status · manifest · check · doctor · eval · lint · verify · triage · preflight · embed
├── wikitila_extract.py        # Office-/HTML-/PDF-Textextraktion (OOXML, ODF, CSV/TSV, RTF, Opt-in HTML rein Stdlib; PDF optional mit pypdf)
├── wikitila_verify.py         # Reine Stdlib-Belegprüfung (verify), Entscheidungsliste (triage) und Aufnahme-Gate (preflight)
├── wikitila_graph.py          # Optional: Graphify-Extraktion (Ollama oder OpenAI-kompatibel mit Cloud-Grenze & Audit), stats, verify, --window, migrate-cache, --consolidate
├── validate_catalog.py        # Validierung gegen einen Fragenkatalog (5 Messebenen, Ziele je Vault, Split, Sweep)
├── test_wikitila.py           # Unit-Tests (synthetischer Korpus, ohne Netz/Ollama; lädt Extraktions- und Graph-Tests)
├── install.sh, wikitila, wikitila.cmd  # Installer (Hülle um `init`) und Wrapper; wählen den Interpreter selbst
├── pyproject.toml            # Python-Paket (vorbereitet, nicht veröffentlicht: pip install -e .)
├── tools/gates.sh             # Alle sechs Qualitäts-Gates in einem Aufruf
├── tools/bench.py            # Perf-Messung auf synthetischen Korpora (Release-Checkliste)
├── requirements-optional.txt  # Optionale Abhängigkeiten des Wissensgraphen (gepinnt)
├── config.example.toml        # Beispielkonfiguration (→ wikitila.toml)
├── authority_register.example.json  # Vorlage für das Authority-Register
├── golden_catalog.example.jsonl     # Vorlage für den Fragenkatalog
├── AGENTS.md                  # Arbeitsanweisung für KI-Agenten (Entwicklung, Gates, Memory, PM)
├── CLAUDE.md                  # Verweis auf AGENTS.md für Claude Code
├── CHANGELOG.md               # Versionshistorie
├── SECURITY.md                # Sicherheitsmodell, Maskierung und Cloud-Grenze
├── examples/demo-corpus/      # Synthetischer Mini-Ordner zum Beispielkatalog (CI-Validierung)
├── pm/                        # Projektmanagement: Status, Backlog, Roadmap, Pläne, ADRs, Memory, Sitzungen
├── .github/                   # CI (Tests, statische Prüfung, Demo-Validierung), Dependabot (Actions, pip), Issue-/PR-Vorlagen
├── skills/llm-wikitila/       # Skill für KI-Agenten (mit Referenz)
├── diagrams/                  # Architektur-Übersicht (HTML, SVG, 2× PNG) + älteres Excalidraw-Stack-Diagramm
├── review/                    # Review-Metaprompt (DE + EN) und Review-Berichte
└── docs/                      # Dokumentation (Englisch + Deutsch)
```

## Architektur-Übersicht

![LLM-Wikitila v0.7.3 Architektur — deterministischer Kern, Schreib-Belegprüfung und Cloud-Grenze](diagrams/architecture-overview.png)

Interaktive HTML-Quelle: [diagrams/architecture-overview.html](diagrams/architecture-overview.html) · Vektor-Export: [diagrams/architecture-overview.svg](diagrams/architecture-overview.svg). Beschreibung der Komponenten: [docs/architecture.de.md](docs/architecture.de.md).

## Abhängigkeiten

| Baustein | Anforderung | Pflicht? |
|---|---|---|
| Python | **≥ 3.11** (Standardbibliothek reicht für Suche, Schreibprüfung `verify`/`triage`/`preflight` und `.md`/`.txt`/OOXML/ODF/CSV/TSV/RTF/Opt-in `.html`) | ja |
| SQLite mit FTS5 | in Python ≥ 3.11 enthalten | ja |
| `pypdf` (`pip install pypdf`, gepinnt in `requirements-optional.txt`) | nur für `.pdf`-Textextraktion (rein Python, BSD-Lizenz) | optional |
| Ollama + `maternion/ling-3.0-tiny:8b` | nur für den Wissensgraphen | optional |
| Graphify-Paket (`python3 -m pip install -r requirements-optional.txt`, gepinnt: `graphifyy==0.4.16`, `networkx==3.6.1`) | nur für den Wissensgraphen | optional |
| `embeddinggemma:latest` (Ollama) + `numpy` | nur für optionales Embedding | optional |

Kein Docker, kein Vector-Store-Dienst, standardmäßig keine Cloud. Jeder entfernte Endpunkt verlangt explizite Freigabe (`--allow-cloud` oder `[privacy] allow_cloud_endpoints`), erzwingt Ausgabe-Maskierung vor dem Versand, respektiert `[privacy] local_only` / `cloud: deny` und protokolliert Metadaten in `graphify-out/wikitila_cloud_audit.jsonl`. Der Suchindex liegt als eine SQLite-Datei im Ziel-Ordner (`.wikitila/index.db`, Modus `0600`).

## Dokumentation

| Thema | Deutsch | English |
|---|---|---|
| Installation | [docs/installation.de.md](docs/installation.de.md) | [docs/installation.en.md](docs/installation.en.md) |
| Architektur | [docs/architecture.de.md](docs/architecture.de.md) | [docs/architecture.en.md](docs/architecture.en.md) |
| Authority-Register | [docs/authority-register.de.md](docs/authority-register.de.md) | [docs/authority-register.en.md](docs/authority-register.en.md) |
| Betrieb & Pflege | [docs/operations.de.md](docs/operations.de.md) | [docs/operations.en.md](docs/operations.en.md) |
| Validierung | [docs/validation.de.md](docs/validation.de.md) | [docs/validation.en.md](docs/validation.en.md) |
| Belegte Vorteile | [docs/benefits.de.md](docs/benefits.de.md) | [docs/benefits.en.md](docs/benefits.en.md) |
| Agentische Installation | [docs/agentic-setup.de.md](docs/agentic-setup.de.md) | [docs/agentic-setup.en.md](docs/agentic-setup.en.md) |

## Lizenz

[MIT](LICENSE) — offen und kommerziell nutzbar. Entwickelt von AGANTILA als LLM-Wiki-Erweiterung mit Graphify und belegtem Evidenz-Vertrag.

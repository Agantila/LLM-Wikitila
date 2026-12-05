# ADR-Index

| ADR | Titel | Status | Datum |
|---|---|---|---|
| [ADR-001](ADR-001-verbindliche-designentscheidungen.md) | Verbindliche Designentscheidungen (Baseline) | angenommen | 2026-11-14 |
| [ADR-002](ADR-002-chunks-zuordnungstabelle.md) | Zuordnungstabelle `chunks` statt Pfadsuche in FTS5 | angenommen | 2026-11-15 |
| [ADR-003](ADR-003-index-ort-und-lesebefehle.md) | Index-Ort `.wikitila/` und Lesebefehle verlangen einen Index | angenommen | 2026-11-15 |
| [ADR-004](ADR-004-symlink-policy.md) | Symlinks nur innerhalb des Ordners | angenommen | 2026-11-15 |
| [ADR-005](ADR-005-coverage-note-signal.md) | Coverage-Note ist ein Signal, kein Antwort-Tor-Kriterium | angenommen | 2026-11-25 |
| [ADR-006](ADR-006-indexformat-version.md) | Indexformat-Version erzwingt Vollneubau | angenommen | 2026-11-27 |
| [ADR-007](ADR-007-check-exit-code-bei-drift.md) | `check` meldet Drift über Exit-Code und JSON | angenommen (2026-12-01) | 2026-11-30 |
| [ADR-008](ADR-008-antwort-tor-opt-in.md) | Antwort-Tor-Regel als Opt-in, Schwellen nur mit Holdout | angenommen (2026-12-01) | 2026-11-30 |
| [ADR-009](ADR-009-graph-backend-openai-kompatibel.md) | Graph-Extraktion mit wählbarem Backend (Ollama oder OpenAI-kompatibel) | angenommen (2026-12-01) | 2026-11-30 |
| [ADR-010](ADR-010-graph-schnittstelle-posix-rationale.md) | Graph-Schnittstelle: POSIX-Pfade, `rationale`-Knoten, lesbarer Leser, Diagnose | angenommen (2026-12-01) | 2026-11-30 |
| [ADR-011](ADR-011-ein-scope-versteckte-eintraege.md) | Ein Scope für Index und Graph: versteckte Einträge standardmäßig aus | angenommen (2026-12-01) | 2026-11-30 |
| [ADR-012](ADR-012-unlesbares-bleibt-im-index.md) | Unlesbare Dateien bleiben im Index und werden gemeldet | angenommen (2026-12-01) | 2026-12-01 |
| [ADR-013](ADR-013-office-dateitypen-im-scope.md) | Office-Standard-Dateitypen direkt im Such- und Graph-Scope | angenommen (2026-12-01) | 2026-12-01 |
| [ADR-014](ADR-014-register-alias-wort-treffer.md) | Register-Alias trifft nur bei Wort-Treffer in `id`, `scope` und `aliases` | angenommen (2026-12-02) | 2026-12-01 |
| [ADR-015](ADR-015-index-verarbeitungs-fingerabdruck.md) | Der Index merkt sich die Verarbeitungsoptionen und baut neu, wenn sie sich ändern | angenommen (2026-12-02) | 2026-12-01 |
| [ADR-016](ADR-016-mask-contacts-opt-in.md) | Kontaktdaten maskieren nur auf ausdrückliches Opt-in (`mask_contacts`) | angenommen (2026-12-02) | 2026-12-01 |
| [ADR-017](ADR-017-frontmatter-felder-opt-in.md) | Weitere Frontmatter-Felder werden nur auf Opt-in durchsuchbar (`frontmatter_fields`) | vorgeschlagen — als Messinstrument in 0.7.0 enthalten; Annahme oder Ablehnung als Vorgabe erst nach der Owner-Messung (E5) | 2026-12-01 |
| [ADR-018](ADR-018-mehrsprachige-suche-und-stoppwoerter.md) | Mehrsprachige Suche ohne externe Übersetzungsdienste (Stoppwort-Profile, FTS5-Tokenizer, lokales Glossar) | vorgeschlagen (wartet auf E1–E6; Plan `pm/plans/2026-12-02-mehrsprachigkeit.md`) | 2026-12-02 |
| [ADR-019](ADR-019-belegpruefung-freshness-und-cloud-grenze.md) | Schreibseitige Belegprüfung (`verify`), Menschen-Triage (`triage`), Aufnahme-Gate (`preflight`), Freshness-Vertrag und durchgängige Cloud-Grenze | angenommen (2026-12-02, E1–E8) | 2026-12-02 |
| [ADR-020](ADR-020-universal-onboarding-and-upgrade.md) | Universal onboarding, Second-Brain transition & upgrade architecture (`inspect`, single-source Skill playbooks, unified bootstrap prompt) | accepted (2026-12-02, E1–E5) | 2026-12-02 |
| [ADR-021](ADR-021-verify-external-source-refs-and-quote-tolerance.md) | Verify treats external source names as hints, not violations — and quote-character tolerance | accepted (2026-12-04, E1–E2) | 2026-12-04 |
| [ADR-022](ADR-022-catalog-coverage-direction.md) | Catalog `kind=coverage` asserts index inclusion — documentation aligned to the code | accepted (2026-12-04, E3) | 2026-12-04 |
| [ADR-023](ADR-023-authority-boden-und-scope-gruppe.md) | Authority floor stays a floor — documented scale; scope group-match not pursued | accepted (2026-12-05, E1) | 2026-12-05 |
| [ADR-024](ADR-024-passagen-auswahl-messung-vor-regel.md) | `passages[0]` selection — measurement first (Belegquote/Deckungsgrad/Stabilität), then a rule | accepted (2026-12-05, E2) | 2026-12-05 |
| [ADR-025](ADR-025-onboarding-pfad-traegt-vault-lehren.md) | The onboarding path carries the vault lessons (entry block, playbook, prompt, drift guard) | accepted (2026-12-05) | 2026-12-05 |

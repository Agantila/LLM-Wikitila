# ADR-016: Kontaktdaten maskieren nur auf ausdrückliches Opt-in (`mask_contacts`)

**Status:** angenommen (2026-12-02, mit der Freigabe des Plans durch den Owner; umgesetzt in 0.7.0) · **Datum:** 2026-12-01 · **Bezug:** B-039, Review 2026-11-30 (F15), ADR-001

## Kontext
`mask_secrets` ist standardmäßig an und gilt für alle Textfelder der Ausgabe (ADR-001). Die fünf Regeln erkennen Secret-Formate: Schlüssel mit Präfix, AWS- und GitHub-/Slack-Token, Zuweisungen an `password`/`token`/`secret`/`api key`, und Wörter ab 40 Zeichen. Diese Formate sind **eindeutig** — ein Treffer ist fast immer ein Secret. Eine Sonde vom 2026-12-01 über zehn Befehlsaufrufe hinweg zeigte keine Lücke für diese Klassen.

Kontaktdaten (E-Mail, Telefon, IBAN) sind anders. Der Review aus einer Partnerinstallation fragte nach einem Schalter dafür (F15); Verträge, Angebote und Kundenmails im Ordner tragen sie, und eine Passage kann eine Telefonnummer oder eine E-Mail-Adresse enthalten, die ein Agent wörtlich in eine Antwort übernimmt. auto-ontology (`pii_detection/rules.py`) diente als Vorlage für **fehlalarmarme** Regeln.

Der Unterschied zu Secrets: Kontaktdaten-Kandidaten sind Zahlen- und Zeichenfolgen, die auch als Datum (`2026-11-30`), Preis (`549/899/1.199`), Auflösung (`1080 × 1920`), Versionsnummer, Bestellnummer oder Zeitstempel auftauchen. Ein Fehlalarm ersetzt echten Beleg durch `[maskiert]` — er trifft den Kern des Werkzeugs („Beleg statt Behauptung“) härter als ein verpasster Treffer.

## Entscheidung
1. Neuer Schlüssel `[privacy] mask_contacts`, Vorgabe `false`. Nur wer ihn setzt, maskiert Kontaktdaten.
2. Drei Regelklassen, jede mit einer Prüfung gegen Fehlalarme:
   - **E-Mail:** Adresse mit `@` und Punkt in der Domain.
   - **Telefon:** Ziffernfolge mit `+ ( ) / -` und Leerzeichen; 7 bis 15 Ziffern; kein Datum in den Formen `JJJJ-MM-TT`, `TT.MM.JJJJ`, `TT/MM/JJJJ`, `TT-MM-JJJJ`. **Bei der Umsetzung verschärft (2026-12-02):** Die Telefonregel verlangt jetzt eine führende `0`, `+` oder `(` **und** ein Trennzeichen (mit `+` auch ohne) und lehnt Ketten aus drei oder mehr Zahlengruppen mit Schrägstrich ab. Die Formulierung „oder enthält ein Trennzeichen“ allein traf Jahresbereiche („2019 - 2024“) und Beträge („1000 - 5000 Euro“). Zwei Listen im Test (`test_mask_contacts_keine_fehlalarme`, `test_mask_contacts_trifft_kontaktdaten`) halten beide Seiten fest. US-Nummern ohne führende Null oder Plus (`555-0132`) werden bewusst nicht erkannt: Ein verpasster Treffer steht im Text, ein Fehlalarm versteckt Beleg.
   - **IBAN:** zwei Großbuchstaben, zwei Ziffern, Blöcke; Länge 15 bis 34 **und** richtige Prüfziffer (mod 97).
3. Ersatz ist `[maskiert]`, wie bei `mask_secrets`. Die Maskierung wirkt nur an der Ausgabe, nie im Index (wie bisher).
4. Eine zentrale Funktion liefert die Maskierung für alle Textausgaben (Suche, `coverage`, `status`-Hinweise, `doctor`, `lint`). Dateinamen und Pfade bleiben unmaskiert.
5. Nicht enthalten: Namen, Anschriften, URLs. Sie sind ohne Modell nicht zuverlässig zu erkennen — und ein Modell gehört nicht in den Laufzeitpfad (ADR-001).

## Alternativen
- **Standardmäßig an:** versteckt bei einem Fehlalarm den Beleg, auf den die Antwort gebaut war, und tut es in jeder Installation. Verworfen.
- **Mehr Datenklassen (Name, Anschrift):** nur per Modell zuverlässig; verletzt ADR-001. Verworfen.
- **Eigener Ersatztext je Klasse („[e-mail]“, „[telefon]“):** hilft der Lesbarkeit, bricht aber die einheitliche Prüfung „kein Secret in der Ausgabe“ und die Gewohnheit der Agenten. Verworfen; die Klasse steht, wenn nötig, im `trace`.
- **Nichts tun und auf `mask_secrets` verweisen:** lässt die Frage des Partners offen. Verworfen.

## Folgen
- Ein Vault mit Kontaktdaten in Verträgen kann sie auf einen Schalter aus der Ausgabe nehmen; alle anderen Installationen sehen keine Änderung.
- Zwei Testlisten halten die Regeln fest: eine Negativliste (Daten, Preise, Auflösungen, Versionen, Farben, Bestellnummern, Beträge) ohne Treffer und eine Positivliste (deutsche und internationale Nummern, Adressen, gültige und ungültige IBAN).
- `SECURITY.md` und die Betriebsdoku nennen den Umfang beider Schalter. Verbindlich bleibt: Maskierung an der Ausgabe, Index unmaskiert.

# Versand – so arbeiten wir sauber

**Zweck:** wie wir Daten sammeln und Firmen ansprechen, damit jede Kontaktaufnahme sauber und nachvollziehbar ist.
**Für wen:** Nutzer vor dem Versand und KI-Modelle, die Fragen dazu beantworten.
**Verwandt:** `09_sperrliste.md` · `10_abmahnung-was-tun.md` · Skill `abmahnung-werbemail-abwehr` (falls doch einmal eine Abmahnung kommt)
**Stand:** 2026-11-13, Deutschland · **Prüfen bis:** 2027-05-13. Keine Rechtsberatung.

---

## Das Wichtigste in drei Sätzen

1. **Wir schreiben passende Firmen gezielt und persönlich an:** ein echter Bezug zum Geschäft des Empfängers, klarer Absender, Abmeldeweg in jeder Mail.
2. **Wer keine Post mehr möchte, bekommt keine mehr:** Abmeldungen und Werbewidersprüche werden sofort und in allen Systemen gesperrt.
3. **Die Sperrliste hält bekannte Abmahner fern:** Gleich jede Liste vor dem Versand mit der Sperrliste ab (`09_sperrliste.md`) und übertrag die Treffer in die Blockliste deines Versandtools.

## Kanäle

| Kanal | So gehen wir vor |
|---|---|
| E-Mail | persönlich, mit konkretem Bezug zur Firma, klarer Absender, Abmeldelink, Datenschutzhinweis. Vorher mit der Sperrliste abgleichen. |
| Telefon | mit einem konkreten, sachlichen Bezug zum Geschäft des Angerufenen. |
| Brief | wie E-Mail: persönlich, klarer Absender, Widersprüche sofort vermerken. |
| LinkedIn/Xing-Nachricht | Regeln der Plattform beachten; einzeln und persönlich statt massenhaft automatisiert. |

## Das gehört in jede Nachricht

- **Absender klar erkennbar:** Name, Firma und Anschrift; ein Betreff, der sagt, worum es geht (§ 6 DDG).
- **Abmeldeweg:** ein Abmeldelink oder eine Adresse, über die der Empfänger weitere Nachrichten abbestellen kann.
- **Impressum und Rechtsträger** im Footer.
- **Ehrliche Aufhänger:** nur echte Beobachtungen, kein „Ein Kollege hat mich auf Sie aufmerksam gemacht“ und kein falsches „AW:“/„WG:“ im Betreff.

## Datenschutz (DSGVO)

| Thema | So machen wir es |
|---|---|
| **Personenbezug** | Namen der Geschäftsführung, persönliche E-Mail-Adressen (vorname.nachname@…) und Einzelunternehmer-Domains sind personenbezogene Daten. Firmendaten allein (info@, Firmenname) meist nicht. |
| **Rechtsgrundlage** | in der Regel berechtigtes Interesse (Art. 6 Abs. 1 lit. f, Erwägungsgrund 47): sachlicher Bezug, zurückhaltende Ansprache, einfacher Widerspruch. |
| **Informationspflicht** | Werden Daten aus anderen Quellen erhoben (Google Maps, Impressum, Amazon), informieren wir spätestens bei der ersten Kontaktaufnahme (Art. 14 Abs. 3 lit. b), z. B. per Link zu einer Datenschutz-Seite mit Quelle, Zweck, Speicherdauer und Widerspruchsrecht. |
| **Widerspruch** | Widerspricht jemand der Direktwerbung, gilt das dauerhaft (Art. 21 Abs. 2 und 3). Sofort sperren, in **allen** Systemen. |
| **Auskunft** | Anfragen nach Art. 15 innerhalb eines Monats vollständig beantworten: Quelle, Zwecke, Empfänger, Speicherdauer, Kopie der Daten. Die Exporte enthalten dafür Keyword, Stadt und Quelle je Lead. |
| **Löschkonzept** | Rohdaten (`data/`, `exports/`, Archiv) nicht unbegrenzt aufbewahren; eine Frist festlegen. |
| **Auftragsverarbeitung** | Versandtool, CRM und Anreicherungsdienste verarbeiten Daten im Auftrag. AV-Verträge abschließen; bei Diensten außerhalb der EU die Übermittlungsgrundlage prüfen. |

## Nutzungsbedingungen der Datenquellen

Der Scraper holt die Daten über Datendienste, für die du ein eigenes Konto hast. Für die Nutzung gelten die Bedingungen dieser Dienste und der jeweiligen Plattform.

- **Google Maps, Websites und Impressen:** über Skael. Es gelten die Bedingungen von Skael und Google.
- **Amazon:** über Oxylabs, Kontaktdaten der Verkäufer über Bright Data. Ein Amazon-Konto braucht der Pfad nicht. Es gelten die Bedingungen von Oxylabs, Bright Data und Amazon (`04_pfad-amazon.md`).
- **Stellenanzeigen (Indeed, Stepstone, Arbeitsagentur, Kununu):** über Skael. Es gelten die Bedingungen von Skael und der Portale (`18_pfad-stellensuche.md`).
- **Handelsregister und Wirtschaftsdatenbanken:** Es gelten die Bedingungen des jeweiligen Anbieters.
- **LinkedIn, Xing:** kein Pfad im Paket.

## Vor dem ersten Versand – Checkliste

- [ ] Kanal gewählt (siehe Tabelle oben)
- [ ] Nur bereinigte Listen (Abgleich mit der Sperrliste); gesperrte Domains auch in der Blockliste des Versandtools
- [ ] Absender, Footer mit Impressum, Abmeldeweg, Datenschutzhinweis nach Art. 14 vorhanden
- [ ] Nur echte Aufhänger in den Vorlagen
- [ ] Prozess für Widerspruch, Abmeldung und Auskunft steht (wer, wie schnell, in welchen Systemen)
- [ ] Leadquelle je Datensatz nachvollziehbar
- [ ] Falls doch eine Abmahnung kommt: nicht vorschnell zahlen oder unterschreiben → `10_abmahnung-was-tun.md`

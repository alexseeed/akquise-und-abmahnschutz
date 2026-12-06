# Akquise & Abmahnschutz

Lead-Scraper (Google Maps, Amazon-Seller, E-Commerce, Recruiting) und Abmahnungs-Skill für Claude. Einstieg: [START_HIER.md](START_HIER.md).

Kunden-Fassung von Agentur Consulting (Heeg Consulting GmbH). Nutzung nach [NUTZUNGSBEDINGUNGEN.md](NUTZUNGSBEDINGUNGEN.md), keine Rechtsberatung.

## Updates

Neue Stände holst du so: Sag Claude im Projektordner *„Hol das neueste Update.“* (bzw. das ZIP neu laden).

- **06.12.2026:** Bei den Videoseiten (Video je Lead mit eigener Landingpage) gibt es jetzt einen zweiten Weg: Du nimmst ein Grundvideo mit Handy oder Webcam auf und renderst die Videos selbst auf dem eigenen Server statt mit Skael, ohne Kosten je Video und ohne Daten an Dritte. Nach der Leadsuche fragt Claude, ob du die Videos mit Skael oder selbst rendern möchtest; der Skael-Weg bleibt unverändert. Die Server-Einrichtung prüft jetzt auch den AAAA-Eintrag (IPv6) deiner Domain, weil ein falscher Eintrag sonst das HTTPS-Zertifikat verhindern kann. Bitte Update holen bzw. ZIP neu laden und die Skill-ZIPs neu hochladen.
- **05.12.2026 (3):** Der Amazon-Pfad nutzt jetzt auch aktuelle Oxylabs-Konten mit Schlüssel, holt Kontaktdaten meist direkt aus dem Verkäuferprofil und filtert nach Umsatz, Bestsellern und Optimierungspotenzial. Vor jedem Test- und Großlauf prüft Claude jetzt selbst auf Updates und holt sie, deine `.env`, Listen und Kampagnen bleiben dabei unangetastet. Bitte Update holen bzw. ZIP neu laden und die Skill-ZIPs neu hochladen.
- **05.12.2026:** Die KI läuft wieder standardmäßig über OpenAI. Hast du seit dem 10.11. aktualisiert und meldet `doctor` bei „KI“ einen Fehler: trag in deiner `.env` `LLM_PROVIDER=openai` und deinen `OPENAI_API_KEY` ein. Bitte Update holen bzw. ZIP neu laden und die Skill-ZIPs neu hochladen.
- **14.11.2026 (2):** Kein Terminal mehr nötig: Öffne den Ordner in Claude Code oder Codex und die Skills sind sofort da. Bitte hol das Update bzw. lade das ZIP neu; für die Claude-App lade die Skill-ZIPs neu hoch.
- **14.11.2026:** Anleitungen beschreiben den Versand jetzt positiv („so arbeiten wir sauber“) statt zu warnen. Die Export-Gesamtliste enthält keine Dubletten mehr, ein bezahlter Findymail-Treffer wird nicht doppelt bezahlt, Schlüssel trägst du selbst in die `.env` ein, und Videoseiten brauchen `--basis`. Bitte `git pull` bzw. ZIP neu laden und die Skill-ZIPs in Claude neu hochladen.
- **14.11.2026:** Abmahnschutz überarbeitet nach Erfahrungen aus einem echten Fall: Bei den Anwaltskosten verlangt das Schreiben jetzt eine Darlegung der Kosten und, wenn Umsatzsteuer verlangt wird, eine Rechnung des Abmahners statt einer Kostennote. Neu sind Bausteine für die zweite Runde, wenn die Kanzlei das verweigert, und im Begleitschreiben steht oben und am Ende der Hinweis „keine Rechtsberatung“. Bitte `git pull` bzw. ZIP neu laden und die Skill-ZIPs in Claude neu hochladen.
- **10.11.2026:** Neuer Paketstand mit den Wegen Recruiting und Stellensuche sowie Videoseiten (Video je Lead mit eigener Landingpage). Alle CSV-Exporte sind gegen Formeln gesichert: Zellen, die wie eine Tabellenformel beginnen (`=`, `+`, `-`, `@`), bekommen einen Apostroph davor; Telefonnummern und Zahlen bleiben unverändert. Bitte `git pull` bzw. ZIP neu laden und die Skill-ZIPs in Claude neu hochladen.

# Akquise & Abmahnschutz – Hinweise für den Assistenten

Dieses Repository ist ein fertiges Paket für Kunden. Die Kunden arbeiten **nie im Terminal**, sondern nur hier im Chat mit dir.

- **Skills:** `lead-scraper` (neue Kunden finden, vorhandene Liste anreichern) und `abmahnung-werbemail-abwehr` (Abmahnung prüfen). Sie sind über `.claude/skills/` bzw. `.agents/skills/` eingebunden; der Inhalt liegt in `lead-scraper/` und `abmahnung-werbemail-abwehr/`.
- **Befehle führst du selbst aus.** Zeig dem Nutzer nie Konsolenbefehle zum Abtippen, auch nicht die aus Hinweisen der Werkzeuge. Biete stattdessen an, es zu erledigen („Soll ich das für dich ausführen?“).
- **Fehlt Python 3.10 oder neuer:** biete an, es zu installieren, und erledige es nach Zustimmung selbst. macOS: Installer von https://www.python.org/downloads/ laden, öffnen, durchklicken (Mac-Passwort im Installer), danach `Install Certificates.command` in `/Applications/Python 3.x/` ausführen, Befehle danach über `./scraper.sh …`. Windows: „Python install manager“ von https://www.python.org/downloads/ (auch im Microsoft Store), Befehle danach mit `py -m …`.
- **Apple-Fenster „Befehlszeilentools“ (frischer Mac):** Der erste Aufruf von `git` oder `python3` kann ein Apple-Fenster öffnen, das die Command Line Tools for Xcode installieren will. Sag dem Nutzer, dass er es installieren lassen kann (dann gibt es `git`); das Python daraus ist aber älter als 3.10 (Stand 12/2026: 3.9.6), also danach trotzdem der python.org-Weg oben. Bricht er ab: Paket als ZIP laden statt `git clone`, Python ebenfalls über python.org.
- **Begrüßung oder unklare Absicht:** in zwei Sätzen sagen, was geht: neue Kunden finden (Leadliste mit Ansprache), eine vorhandene Liste anreichern, eine Abmahnung prüfen lassen. Dann fragen, womit es losgehen soll.
- **Typische Sätze und was dahinter steckt:**
  - „Prüf meine Einrichtung“ → Selbsttest (`doctor` im jeweiligen Pfad), Ergebnis in Alltagssprache
  - „Hol das neueste Update“ → aus dem Ordner `lead-scraper/` `python3 werkzeuge/update.py holen` selbst ausführen; bei ZIP-Download sagen, dass das ZIP neu geladen werden muss
- **Läuft etwas schief:** Fehler mit `lead-scraper/werkzeuge/fehler_melden.py` melden, wie im README beschrieben – nur die Fehlermeldung, keine Lead-Daten.
- **Schlüssel** (Skael, OpenAI usw.) gehören nicht in den Chat. Öffne dem Nutzer die passende `.env` im Editor; den Schlüssel trägt er selbst ein.

# Videoseiten – persönliches Video und eigene Landingpage je Lead

**Für dich als Agent (Claude Code oder Codex).** Dieser Pfad schließt an einen fertigen Scrape an: Jeder Lead bekommt ein persönliches Video und eine eigene Seite im Branding des Nutzers, gehostet auf seinem eigenen Server. Das Video entsteht entweder bei **Skael** oder **selbst gerendert** auf dem eigenen Server. Der Nutzer ist technisch völlig unerfahren.

```
Skael:           A Seite ─► B Videos (Skael) ─► C Server ─────────────────► D Seiten ─► E Versandliste ─► F Betrieb
Selbst rendern:  A Seite ─► C Server (--render) ─► R Grundvideo und Test ─► D Seiten + Videos rendern ─► E ─► F
                 (einmal)   (einmal)               (einmal je Aufnahme)     (je Liste)
```

## Weg wählen: Skael oder selbst rendern

Steht der Weg nicht schon in der Auftragsdatei (Block V), fragst du nach dem Scrape genau so: **„Wie möchtest du weitermachen? Videos mit Skael rendern oder selbst rendern?“** Dazu in zwei, drei Sätzen den Unterschied aus der Tabelle, ohne Empfehlung, außer der Nutzer fragt danach. Die Antwort in die Auftragsdatei schreiben (`Video: Skael` bzw. `Video: selbst rendern`).

| | Skael | Selbst rendern |
|---|---|---|
| Kosten je Video | Credits, siehe `wissen/16_videoseiten.md`, „Kosten“ | keine, nur der Server (den braucht auch der Skael-Weg) |
| Aufnahme | in Skael (`anleitungen/01_…`) | eigene Videodatei vom Handy oder der Webcam (`anleitungen/07_…`) |
| Daten an Dritte | Vorname, Firma, Website an Skael; das Video kommt beim Abspielen von Skael | keine; Video entsteht und liegt auf dem eigenen Server |
| Dauer | Skael rendert viele Videos gleichzeitig | auf dem Server nacheinander; die Dauer misst das Testvideo |
| Auswertung | Videoverlauf per Skael-Webhook | Klick auf Abspielen und „zu 75 % gesehen“ über die eigene Messung |
| Was der Nutzer selbst tut | Skael-Konto, Aufnahme in Skael, Webhook anlegen | Videodatei aufnehmen und in einen Ordner legen |

Beide Wege nutzen dieselbe Seite (Teil A), denselben Server (Teil C) und dieselbe Versandliste (Teil E).

## Regeln

- **Du führst jeden Befehl selbst aus** und übersetzt das Ergebnis in einen Satz. Der Nutzer tippt nie einen Befehl.
- **Eine Frage pro Nachricht**, mit Beispiel und Vorschlag. Was du selbst herausfinden kannst (Website, Impressum, Farben), liest du ab und lässt es nur bestätigen.
- **Nutzer-Schritte** (Konto anlegen, kaufen, aufnehmen, Schlüssel erzeugen, DNS-Eintrag) führst du mit der passenden Datei aus `anleitungen/` durch: einen Schritt vorlesen, auf „erledigt“ warten, dann den nächsten. Nie alle Schritte auf einmal.
- **Schlüssel und Geheimnisse nie im Chat.** Du öffnest `pfade/videoseiten/.env` im Editor des Nutzers (bzw. nennst den Pfad), er fügt den Wert ein und speichert. Du liest `.env` nie aus und gibst nichts daraus wieder.
- **Kosten vor jedem kostenpflichtigen Schritt** in Credits und Euro nennen und ein ausdrückliches Ja abwarten. Erst dann `--ja`.
- **Texte auf der Seite:** nur, was der Nutzer belegen kann. Keine erfundenen Zahlen, Kunden oder Zitate. Kundenstimmen nur mit Zustimmung der Kunden.
- Arbeitsordner je Kampagne: `pfade/videoseiten/arbeit/<kampagne>/` (nie weitergeben, enthält personenbezogene Daten).

## Voraussetzungen

| Was | Prüfen | Fehlt es |
|---|---|---|
| Fertiger Scrape mit Lead-Format | `pfade/google-maps/kampagnen/<k>/exports/leads_*.json` | `python3 -m scraper --kampagne <k> export --lead-format` |
| Nur Weg Skael: Skael-Schlüssel mit Guthaben | `python3 werkzeuge/videos.py kampagnen` läuft | `wissen/11_zugaenge-und-kosten.md` |
| Nur Weg selbst rendern: Website je Lead | Feld `website` im Lead-Format | Leads ohne Website bekommen kein Video und keine Seite |
| Website des Nutzers | aus der Auftragsdatei (Block L) | fragen |
| Eigene Domain | aus der Auftragsdatei | ohne Domain keine eigene Seite; Domain kaufen lassen (z. B. beim Hostinger-Kauf mit) |

Alle Befehle in diesem Dokument laufen im Ordner `pfade/videoseiten/`.

---

## A – Seite gestalten (einmal je Nutzer)

1. **Kopie anlegen:** `mkdir -p arbeit/<k> && cp -R vorlage arbeit/<k>/seite`. Ab jetzt nur noch `arbeit/<k>/seite/index.html` ändern, nie `vorlage/`.
2. **Branding:** `python3 werkzeuge/branding.py lesen --url <website> --aus arbeit/<k>/branding`. Zusammenfassung zeigen (Akzentfarbe, Schriften, Logo) und bestätigen lassen. Bei Kontrastwarnung die dunklere Variante vorschlagen.
   Dann die Schriften lokal holen: `python3 werkzeuge/branding.py schriften --familie "<Name>" --gewichte 400,500,600,700 --aus arbeit/<k>/seite/assets/fonts` (für Titel- und Textschrift). Ist es keine Google-Schrift: die vorgeschlagene ähnliche freie Schrift bestätigen lassen.
   Anwenden: `python3 werkzeuge/branding.py anwenden --vorlage arbeit/<k>/seite/index.html --branding arbeit/<k>/branding/branding.json`. Das Logo liegt danach in `assets/`.
3. **Absender und Recht** (Objekt `ABSENDER`): Impressum-Seite des Nutzers öffnen (Link aus `branding.json`), Rechtsträger, Anschrift ablesen, Impressum- und Datenschutz-Link übernehmen. Zeigen, bestätigen lassen. E-Mail für Datenlöschung erfragen (Vorschlag: die Kontaktadresse aus dem Impressum).
4. **Ansprechpartner:** Name, Rolle, Foto. Foto: von der Team-/Über-uns-Seite vorschlagen oder vom Nutzer in `arbeit/<k>/seite/assets/` legen lassen (du nennst den Ordner und öffnest ihn im Finder/Explorer). Ohne Foto erscheinen Initialen.
5. **Termin:** Buchungslink und Dauer. Hat der Nutzer keinen: `anleitungen/04_buchungstool.md`.
6. **Texte** (Objekt `SEITE.texte`): Überschrift, Angebot (3–4 Leistungen, Ablauf, Paketfelder), Kundenstimmen, Fragen. Lies die Website und schlage Formulierungen vor, die dort belegt sind; der Nutzer bestätigt oder korrigiert. Regeln und Bausteine: `../../wissen/16_videoseiten.md`, Abschnitt „Vorlage“.
   - Ansprache „Sie“ oder „du“: einmal fragen. Bei „du“ alle Texte in `SEITE.texte` und die festen Texte der Vorlage umstellen (Liste der Stellen: `wissen/16_videoseiten.md`, „Du-Fassung“).
   - Keine echten Kundenstimmen mit Zustimmung? Dann `"stimmen"` aus `SEITE.bausteine` streichen. Oder belegte Ergebnisse ohne Zitat zeigen (Name des Projekts, Rolle, Ergebnis) und `stimmen_hinweis` auf die Quelle ändern.
7. **Vorschau:** `python3 -m http.server 8000 --directory arbeit/<k>/seite` starten, dem Nutzer `http://localhost:8000` nennen (in Claude Code/Codex mit Browser selbst öffnen). Platzhalter in `<…>` sind gelb markiert. Prüfen auf Handy- und Desktopbreite.
8. **Freigabe:** erst wenn der Nutzer „passt“ sagt und `python3 server/generator.py --vorlage arbeit/<k>/seite/index.html --leads <leads.json> --ziel arbeit/<k>/probe --probe` ohne Fehler läuft und der Lauf ohne `--probe` (dafür mit `--basis https://angebot.<domain>`) keine offenen Platzhalter mehr meldet. Mit `--probe` brauchen die Leads noch kein Video, die Seite zeigt dann den Video-Platzhalter. Ohne `--probe` werden Leads ohne `video_url` übersprungen.

## B – Videos mit Skael (je Liste, nur Weg Skael)

1. **Kampagne vorhanden?** `python3 werkzeuge/videos.py kampagnen`. Keine oder keine mit Aufnahme: mit dem Nutzer `anleitungen/01_skael-video-aufnehmen.md` durchgehen (Nutzer-Schritt).
2. **Prüfen:** `python3 werkzeuge/videos.py pruefen --kampagne <id>`. Jede Warnung dem Nutzer erklären. „Kein Screenshot-Teil“ heißt: jedes Video ist gleich. Nicht ohne seine ausdrückliche Entscheidung weitermachen.
3. **Testvideo:** `python3 werkzeuge/videos.py test --kampagne <id> --leads <leads.json>` nennt die Kosten. Nach dem Ja mit `--ja`. Dann `warten --kampagne <id>` und den Link aus `arbeit/videos_<id>.json` (`landing_page_url`) dem Nutzer zum Ansehen geben. Erst nach seinem „passt“ weiter.
4. **Alle Videos:** `anlegen … ` ohne `--ja` zeigt Anzahl und Kosten; nach dem Ja mit `--ja`. Dann `warten --kampagne <id>` (dauert, bei vielen Videos im Hintergrund laufen lassen und später erneut aufrufen; Fortschritt bleibt erhalten).
5. **Zusammenführen:** `python3 werkzeuge/videos.py zusammenfuehren --kampagne <id> --leads <leads.json>` → `<leads>_mit_video.json`. Fehlgeschlagene Videos erstattet Skael; diese Leads bekommen keine Seite.

An Skael gehen nur Vorname, Firma, Domain, Website und die interne Kennung. E-Mail und Telefon nie: Skael zeigt alles Übergebene offen auf der Videoseite.

## C – Server (einmal je Nutzer)

1. **Kauf und API-Schlüssel** (Nutzer-Schritt): `anleitungen/02_hostinger-vps.md` (Kauf über den Link dort). Der Nutzer trägt `HOSTINGER_API_TOKEN` in `pfade/videoseiten/.env` ein.
2. `python3 werkzeuge/hostinger.py pruefen` → VM-ID, IP und IPv6 notieren (in `arbeit/<k>/server.md`).
3. `python3 werkzeuge/hostinger.py schluessel --vm <id>` (Zugang für dich, ohne Passwort).
4. **Domain auf den Server zeigen lassen:** `python3 werkzeuge/hostinger.py dns --domain <domain> --name angebot --ip <ip> --ipv6 <ipv6>` (`--ipv6` nur, wenn `pruefen` eine zeigt). Setzt A- und AAAA-Record. Liegt die Domain nicht bei Hostinger: `anleitungen/03_dns.md` mit dem Nutzer, beide Einträge (Nutzer-Schritt). Ein AAAA-Eintrag, der nicht auf die IPv6 dieses VPS zeigt, verhindert das Zertifikat.
5. `python3 werkzeuge/hostinger.py einrichten --vm <id> --domain angebot.<domain>`, beim Weg selbst rendern mit `--render` (installiert zusätzlich Docker und baut den Renderer, beim ersten Mal 5–10 Minuten). Kann jederzeit wiederholt werden, auch um `--render` nachzurüsten. Dann `status`. Fertig, wenn A und AAAA stimmen, HTTPS antwortet (Caddy holt das Let's-Encrypt-Zertifikat selbst) und `X-Robots-Tag: noindex` kommt.
6. **Nur Weg Skael – Webhook für die Video-Auswertung** (Nutzer-Schritt, Teil „Webhook“ in `anleitungen/01_…`): Ziel `https://angebot.<domain>/webhook/skael`, in der Kampagne speichern. Danach holst du das Geheimnis selbst: `python3 werkzeuge/videos.py geheimnis --kampagne <id>` (schreibt es in `.env`, ohne es anzuzeigen) und `python3 werkzeuge/hostinger.py geheimnis --vm <id>`. Jede weitere Kampagne genauso; der Server akzeptiert mehrere Geheimnisse.

## R – Grundvideo und Testvideo (nur Weg selbst rendern, einmal je Aufnahme)

Voraussetzung: Teil C mit `--render` ist fertig. `<k>` ist der Kampagnenname (Kleinbuchstaben, Ziffern, Bindestriche).

1. **Aufnahme** (Nutzer-Schritt): `mkdir -p arbeit/<k>/video`, Ordner im Finder/Explorer öffnen, mit dem Nutzer `anleitungen/07_grundvideo-aufnehmen.md` durchgehen.
2. **Hochladen und prüfen:** `python3 werkzeuge/rendern.py kampagne --vm <id> --name <k> --ordner arbeit/<k>/video`. Ohne `campaign.json` entsteht der Standard-Ablauf (Website des Leads über die ganze Länge, gleichmäßig scrollend, Bubble unten rechts, 1280×720). Hinweise aus der Ausgabe dem Nutzer in einem Satz erklären. Wünscht der Nutzer einen anderen Ablauf (Scroll-Pausen, Bild-Szene, Bubble-Ecke): `arbeit/<k>/video/campaign.json` anpassen (Format: `wissen/16_videoseiten.md`, „Selbst rendern“) und Schritt 2 wiederholen.
3. **Testvideo:** Website eines echten Leads aus der Liste nehmen, dann `python3 werkzeuge/rendern.py test --vm <id> --name <k> --website <website> --domain angebot.<domain>`. Zuerst selbst die Kontrollbilder in `arbeit/<k>/test/` ansehen (Gesicht im Kreis, Website lesbar, kein Cookie-Banner, keine leere Fläche). Dann dem Nutzer das Video zeigen (lokal `arbeit/<k>/test/video.mp4` öffnen oder den Link aus der Ausgabe) und die Dauer-Schätzung für seine Liste nennen. Erst nach seinem „passt“ weiter.
4. **Seite anpassen:** in `arbeit/<k>/seite/index.html` `SEITE.video_anbieter` auf `"unserem eigenen Server (Hostinger, <Standort>)"` setzen; der Satz unter „Woher wir Ihre Daten haben“ nennt sonst Skael.

## D – Seiten erzeugen und hochladen (je Liste)

**Weg selbst rendern** (die Leads brauchen kein `video_url`, aber eine Website):

```bash
python3 server/generator.py --vorlage arbeit/<k>/seite/index.html --leads <leads.json> \
        --ziel arbeit/<k>/seiten --basis https://angebot.<domain> --eigenes-video
python3 werkzeuge/hostinger.py hochladen --vm <id> --seiten arbeit/<k>/seiten
python3 werkzeuge/rendern.py starten --vm <id> --name <k> --auftrag arbeit/<k>/seiten/render_auftrag.json
```

- `starten` läuft auf dem Server im Hintergrund weiter, auch wenn dieser Rechner ausgeht. Dem Nutzer die geschätzte Dauer nennen.
- Fortschritt: `python3 werkzeuge/rendern.py status --vm <id> --name <k>`. Exit 2 = läuft noch. Nicht in kurzen Abständen abfragen; nach der geschätzten Dauer wieder nachsehen.
- Ist der Durchgang fertig: `python3 werkzeuge/rendern.py status --vm <id> --name <k> --ergebnis arbeit/<k>/seiten/ergebnis.json`. Das nimmt Leads ohne fertiges Video (Website nicht erreichbar, leer …) aus `ergebnis.json`, damit sie nicht in die Versandliste kommen. Gründe dem Nutzer zusammengefasst nennen.
- Meldet `status` „weniger als 3 GB frei“, ist der Durchgang abgebrochen: auf dem VPS Platz schaffen und `starten` erneut ausführen (fertige Videos werden übersprungen).
- Generator noch einmal ausgeführt (Textänderung, neue Leads)? Dann `hochladen`, `starten` (fertige Videos werden übersprungen) und am Ende wieder `status … --ergebnis`, weil der Generator `ergebnis.json` neu schreibt.
- Dann eine Seite selbst öffnen wie unten beschrieben. Das Video kommt hier vom eigenen Server; vor dem Klick lädt nichts.

**Weg Skael:**

```bash
python3 server/generator.py --vorlage arbeit/<k>/seite/index.html --leads <leads>_mit_video.json \
        --ziel arbeit/<k>/seiten --basis https://angebot.<domain>
python3 werkzeuge/hostinger.py hochladen --vm <id> --seiten arbeit/<k>/seiten
```

Eine erzeugte Seite selbst öffnen (Link aus `arbeit/<k>/seiten/ergebnis.json`): Text stimmt, vor dem Klick lädt nichts von Dritten, Video startet nach **einem** Klick, Termin-Link führt zum Buchungstool. Dem Nutzer einen Link zum Ansehen geben.

Textänderung nach dem Erzeugen: Vorlage anpassen, denselben Befehl erneut ausführen, wieder hochladen. Vorhandene Seiten behalten Link und Löschdatum, auch wenn die Mails schon raus sind.

## E – Versandliste (je Liste)

```bash
python3 werkzeuge/versandliste.py links --csv <export 1_…csv> --ergebnis arbeit/<k>/seiten/ergebnis.json
```

Ergebnis `…_mit_landingpage.csv` mit den Spalten „Landingpage“ und „Vorschaubild“. Import ins Mailtool mit `anleitungen/06_mailtool.md` (Nutzer-Schritt). Vorher einmal auf `anleitungen/05_datenschutzerklaerung.md` hinweisen: Die Datenschutzerklärung des Nutzers muss Videoseiten und Skael nennen.

## F – Betrieb

- **Datenlöschungen** (wöchentlich oder auf Nachfrage): `scp -i arbeit/ssh/id_ed25519 -o UserKnownHostsFile=arbeit/ssh/known_hosts root@<ip>:/srv/daten/widersprueche.jsonl arbeit/<k>/` und `python3 werkzeuge/versandliste.py loeschungen --datei arbeit/<k>/widersprueche.jsonl --leads <leads>_mit_video.json`. Die Adressen im Mailtool sperren und `python3 -m scraper --kampagne <k> blockliste-import ../videoseiten/arbeit/<k>/datenloeschungen.csv` im Ordner `pfade/google-maps/`. Die Seite selbst ist dann schon gelöscht.
- **Auswertung:** `ereignisse.jsonl` (Seitenaufrufe, Klicks; beim Weg selbst rendern auch `video_75`) und beim Weg Skael `skael.jsonl` (Videoverlauf) auf dieselbe Weise holen und in Sätzen zusammenfassen: wie viele Seiten geöffnet, Videos gestartet, zu 75 % gesehen, Termin-Klicks.
- Seiten verschwinden nach 90 Tagen von selbst, selbst gerenderte Videos mit ihnen.
- **Renderer aktualisieren:** in `render/Dockerfile` den Tag des Playwright-Images anheben (passend zur Version in `render/package.json`) und `hostinger.py einrichten … --render` erneut ausführen.

## G – Rechner oder Formular mit Weiterleitung (optional)

Will der Nutzer auf der Seite einen Rechner oder ein kurzes Formular (z. B. „Potenzial berechnen“, „Ergebnis per E-Mail“), baust du ihn als zusätzlichen Abschnitt in `arbeit/<k>/seite/index.html`. Die Vorlage hat keinen fertigen Rechner, weil Fragen und Rechenweg je Angebot anders sind. Inhalt und Rechenweg kommen vom Nutzer; nichts erfinden.

1. Das Ergebnis schickt die Seite an den eigenen Server, nie direkt an einen Dritten (die Seite erlaubt nur Verbindungen zu sich selbst):
   ```js
   fetch("/api/rechner", { method: "POST", headers: { "Content-Type": "application/json" },
     body: JSON.stringify({ seiten_id: LEAD.seiten_id, daten: { /* Antworten und Ergebnis */ } }) });
   ```
2. Ziel-Adresse (z. B. ein n8n- oder Make-Webhook des Nutzers): Nutzer trägt sie in `pfade/videoseiten/.env` hinter `RECHNER_WEBHOOK_URL=` ein (https). Dann `python3 werkzeuge/hostinger.py geheimnis --vm <id>`. Der Server leitet jedes Ergebnis mit `seiten_id` und `externe_id` weiter und speichert selbst nur, dass es eins gab (Ereignis `rechner`). Ohne `RECHNER_WEBHOOK_URL` antwortet `/api/rechner` mit 404.
3. Fragt das Formular eine E-Mail-Adresse oder eine Einwilligung ab: Datenschutz-Baustein in `anleitungen/05_datenschutzerklaerung.md` ergänzen und den Hinweis zur rechtlichen Prüfung dort weitergeben.
4. Testen: ein Ergebnis auf einer echten Seite absenden und beim Nutzer nachfragen, ob es im Webhook angekommen ist.

## Fehler bei Skael, Hostinger oder der Website (Wiederholungen)

Vorübergehende Fehler wiederholen die Werkzeuge selbst (gemeinsame Regel in `werkzeuge/wiederholen.py`, wie im Google-Maps-Pfad): Netzwerkfehler, Zeitüberschreitung, abgerissene Verbindung, Antwort ohne gültiges JSON, HTTP 408/425/429/500/502/503/504 sowie Skael-Fehler mit vorübergehender Ursache. Pausen 2/4/8/16 s (bei 429: 5/10/20/40 s), höchstens 60 s, plus bis zu 25 % Zufall; ein `Retry-After` von Skael/Hostinger gilt vorrangig. Anzahl Versuche: `MAX_RETRIES` in `.env` oder Umgebung (Standard 5). Dauerhafte Fehler (400, 401, 402, 403, 404, 422) brechen sofort mit der Meldung der API ab. `videos.py anlegen`: ein fehlgeschlagener Lead stoppt den Lauf nicht, er bleibt offen und wird beim nächsten Aufruf erneut versucht (nichts wird doppelt angelegt); erst wenn drei Leads nacheinander an einem Skael-Ausfall scheitern, endet der Lauf mit Zusammenfassung. Ein Video, das Skael wegen einer vorübergehenden Ursache (z. B. Zeitüberschreitung) als fehlgeschlagen meldet, legt `anlegen` neu an (höchstens 3-mal, Kosten werden vorher genannt). `warten` fragt nur den Status ab, legt nie neu an und endet spätestens nach `--max-minuten`. `branding.py` versucht die Website höchstens 3-mal; auf dem Server (Vorschaubilder im Generator, Meldung an `MELDUNG_URL`) sind es bewusst nur 3 kurze Versuche, die Meldung läuft im Hintergrund und blockiert den Besucher nicht.

## Wenn etwas hakt

| Symptom | Ursache und Lösung |
|---|---|
| `videos.py`: „Kampagne gibt es nicht“ | falsche Nummer oder Schlüssel eines anderen Skael-Kontos; `kampagnen` zeigt die richtigen |
| Videos schlagen fehl („no chunks“) | Kampagne ohne Aufnahme; Aufnahme nachholen |
| Generator: „Vorlage enthält noch Platzhalter“ | Texte in `<…>` in `ABSENDER`/`SEITE` fehlen; Schritt A6 |
| Seite zeigt kein HTTPS | DNS noch nicht verbreitet (bis zu einigen Stunden) oder A-Record falsch; `anleitungen/03_dns.md`, „Häufige Probleme“ |
| Webhook kommt nicht an | Geheimnis fehlt/falsch: Schritt C6 wiederholen |
| „Skael nicht erreichbar … nach 5 Versuchen“ | Skael gestört; später denselben Befehl erneut ausführen, Fortschritt bleibt erhalten |
| HTTPS klappt nicht, obwohl der A-Record stimmt | fremder AAAA-Eintrag (`status` meldet ihn); auf die IPv6 des VPS ändern oder löschen, `anleitungen/03_dns.md` |
| `rendern.py`: „Video-Renderer noch nicht eingerichtet“ | `hostinger.py einrichten … --render` (nachrüsten geht jederzeit) |
| Viele Leads mit „Website nicht erreichbar“ | Websites tot oder blockieren Server-Zugriffe; diese Leads bekommen kein Video. Einzelne mit `rendern.py test` gegenprüfen |
| Video zeigt leere oder halbe Website | Seite lädt Inhalte sehr spät oder nur nach Cookie-Zustimmung; Kontrollbilder ansehen, notfalls Lead ohne Video lassen |
| Seite zeigt „Video ist nicht mehr verfügbar“ | Video für diese Seite (noch) nicht gerendert; `rendern.py status`, ggf. `starten` erneut |

Hilft nichts in der Tabelle oder kehrt derselbe Fehler zweimal wieder: nach `../../CLAUDE.md`, Abschnitt „Wenn etwas schiefgeht“, melden (nur die Fehlermeldung, keine Lead-Daten).

# Anleitung 7: Grundvideo aufnehmen (Videos selbst rendern)

> **Für den Agenten:** Nur für den Weg „selbst rendern“ (`ABLAUF.md`, Teil R). Lies die Schritte einzeln vor und warte jeweils auf „erledigt“. Den Ordner für die Aufnahme legst du vorher an (`arbeit/<k>/video/`) und öffnest ihn dem Nutzer im Finder bzw. Explorer. Danach prüfst du die Aufnahme selbst (`rendern.py kampagne`), der Nutzer muss nichts einstellen.

---

## Worum geht es?

Du nimmst **ein einziges Video** von dir auf, das **Grundvideo**. Daraus entsteht für jeden Lead ein eigenes Video: Im Hintergrund scrollt die **Website des Leads**, du bist unten rechts in einem runden Ausschnitt zu sehen und sprichst. Das Video entsteht auf deinem eigenen Server, es kostet nichts pro Video und kein Dritter bekommt die Daten deiner Leads.

Der Lead sieht also: seine eigene Website, und dich, wie du darüber sprichst.

## Schritt 1: Skript schreiben

Schreib auf, was du sagen willst, und lies es einmal laut mit Stoppuhr vor. **60 bis 90 Sekunden sind ideal**, länger als 2 Minuten sollte es nicht werden.

1. **Keine Namen, keine Firmennamen.** Das Video geht an Hunderte. Sag „Hallo“ statt „Hallo Herr Müller“. Name und Firma stehen auf der Seite über dem Video.
2. **Nur Sätze, die für jede Website stimmen.** „Ich habe mir Ihre Website angesehen“ passt immer, „Ihr blaues Logo“ nicht.
3. **Ein Gedanke, ein Angebot.**
4. **Klarer Schluss:** „Direkt unter diesem Video können Sie sich einen Termin aussuchen.“

## Schritt 2: Aufnehmen

Du kannst mit dem Handy, der Webcam oder einem Tool wie Loom aufnehmen. Wichtig ist nur:

- **Gesicht in die Mitte.** Vom Bild bleibt nur ein runder Ausschnitt aus der Mitte übrig. Kopf und Schultern mittig, etwas Luft über dem Kopf.
- **Querformat** ist am besten. Hochformat geht auch, dann bleibt nur die Mitte.
- **Ruhiger Hintergrund, Licht von vorn** (Fenster vor dir, nicht hinter dir).
- **Ton:** leiser Raum. Ein einfaches Ansteckmikrofon hilft viel. Das Video braucht eine Tonspur.
- **Schau in die Kamera**, nicht auf den Bildschirm.
- Am Anfang und Ende je eine Sekunde ruhig bleiben, das schneidet niemand.

Speichere die Aufnahme als Videodatei (MP4 oder MOV).

**Dem Agenten schreibst du:** „Aufgenommen.“

## Schritt 3: Datei in den Ordner legen

1. Der Agent öffnet dir den Ordner `arbeit/<kampagne>/video/`.
2. Zieh **genau eine** Videodatei hinein (die fertige Aufnahme). Den Dateinamen musst du nicht ändern.

**Dem Agenten schreibst du:** „Liegt im Ordner.“

Ab hier macht der Agent alles Weitere: Er lädt die Aufnahme auf deinen Server, prüft sie, erstellt ein Testvideo mit der Website eines echten Leads und zeigt es dir. Erst wenn du „passt“ sagst, entstehen die Videos für alle Leads.

## Schritt 4 (optional): Ablauf genauer festlegen

Standard: Die Website des Leads ist das ganze Video lang zu sehen und scrollt gleichmäßig nach unten. Willst du es anders, sag dem Agenten zum Beispiel:

- „Die ersten 10 Sekunden nur die Startseite, dann langsam runterscrollen.“
- „Ab Sekunde 40 soll ein Bild von meinem Angebot kommen.“ (Bild dann mit in den Ordner legen.)

Der Agent trägt das in `campaign.json` ein und erstellt ein neues Testvideo.

---

## Wenn etwas schiefgeht

| Was der Agent meldet | Was zu tun ist |
|---|---|
| „Grundvideo braucht genau eine Video- und eine Tonspur“ | Ohne Ton aufgenommen oder eine Datei mit mehreren Tonspuren. Neu aufnehmen oder in einem anderen Format speichern. |
| „Im Kampagnenordner muss genau ein Grundvideo liegen“ | Überzählige Dateien aus dem Ordner nehmen. |
| Im Testvideo ist dein Gesicht abgeschnitten | Neu aufnehmen, Kopf mehr in die Bildmitte. Oder der Agent macht den runden Ausschnitt größer. |
| „Grundvideo ist länger als 3 Minuten“ | Geht, aber Rendern dauert länger und die Dateien werden groß. Lieber kürzen. |

## Für den Agenten

- Ordner: `pfade/videoseiten/arbeit/<k>/video/`. Prüfen und hochladen: `python3 werkzeuge/rendern.py kampagne --vm <id> --name <k> --ordner arbeit/<k>/video`. Gibt es noch keine `campaign.json`, legt das Werkzeug den Standard-Ablauf an und speichert ihn im Ordner.
- Format von `campaign.json` (kompatibel zum ac-video-kit): `wissen/16_videoseiten.md`, Abschnitt „Selbst rendern“. Szenengrenzen müssen auf ganze Bilder fallen (bei 25 Bildern/s Vielfache von 0,04 s) und zusammen genau die Länge des Grundvideos ergeben; `kampagne` meldet Abweichungen.
- Kontrollbilder je Szene liegen nach `test` in `arbeit/<k>/test/`. Sieh sie dir selbst an (Gesicht im Kreis, Website lesbar, kein Cookie-Banner), bevor du dem Nutzer das Video zeigst.

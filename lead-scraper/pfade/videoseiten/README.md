# Videoseiten

Nach dem Scrape: ein persönliches Video je Lead (bei Skael oder selbst gerendert auf dem eigenen Server) und eine eigene Landingpage im Branding des Nutzers, auf seinem eigenen Server (Hostinger), plus Versandliste fürs Mailtool.

**Ablauf für den Agenten:** `ABLAUF.md` · **Wissen und Rückfragen:** `../../wissen/16_videoseiten.md`

```
pfade/videoseiten/
├── ABLAUF.md        Weg wählen, Teile A–G: Seite, Videos (Skael), Server, Grundvideo (selbst rendern),
│                    Hochladen, Versand, Betrieb, Rechner
├── vorlage/         neutrale Landingpage (wird je Nutzer nach arbeit/<kampagne>/seite kopiert)
├── server/          generator.py (Seite je Lead), server.py (Messung, Datenlöschung, Webhooks),
│                    Caddyfile, seiten-server.service, einrichten.sh
├── werkzeuge/       videos.py (Skael), branding.py (Website → Farben, Schriften, Logo),
│                    hostinger.py (Server per API), rendern.py (Renderer auf dem Server steuern),
│                    versandliste.py (Links, Datenlöschungen)
├── render/          Video-Renderer (Node.js, Playwright, ffmpeg) als Docker-Image, läuft nur auf dem VPS
├── anleitungen/     Schritt-für-Schritt für alles, was der Nutzer selbst tun muss
├── tests/           Offline-Tests: python3 -m unittest discover -s tests -v
├── arbeit/          je Kampagne: Seite, Branding, Video-Stand, erzeugte Seiten (nie weitergeben)
└── .env.example     Zugänge (Skael, Hostinger, Webhook-Geheimnis, Weiterleitungen)
```

Alles läuft lokal mit Python ab 3.10 ohne zusätzliche Pakete, in Claude Code und in Codex gleich. Der Renderer braucht lokal nichts: `hostinger.py einrichten --render` baut ihn auf dem Server.

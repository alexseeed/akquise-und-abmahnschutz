#!/usr/bin/env python3
"""Self-rendered videos on the user's VPS (alternative to Skael): upload campaign, test video, batch, status.

    python3 werkzeuge/rendern.py kampagne --vm 123456 --name beispiel --ordner arbeit/beispiel/video
    python3 werkzeuge/rendern.py test     --vm 123456 --name beispiel --website https://lead.example [--domain angebot.kunde.de]
    python3 werkzeuge/rendern.py starten  --vm 123456 --name beispiel --auftrag arbeit/beispiel/seiten/render_auftrag.json
    python3 werkzeuge/rendern.py status   --vm 123456 --name beispiel [--ergebnis arbeit/beispiel/seiten/ergebnis.json]

The VPS must be set up with `hostinger.py einrichten --render` (Docker image "videoseiten-render").
On the VPS each campaign lives in /srv/render/<name>/: kampagne/ (campaign.json, base recording, images),
arbeit/ (render cache), auftrag.json, status.json. Videos are written straight next to the pages in
/srv/seiten/v/<seiten_id>/ (video.mp4, poster.jpg, vorschau.gif); nothing goes to a third party.
Uses the SSH key and helpers of hostinger.py. Standard library only.
Exit codes: 0 ok/finished, 1 error, 2 user or agent action needed (e.g. batch still running).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shlex
import string
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostinger as h  # noqa: E402  (ssh, token, errors)

IMAGE = "videoseiten-render"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
SEITEN_ID_RE = re.compile(r"^[A-Za-z0-9]{22}$")
ALPHABET = string.ascii_letters + string.digits

GRUENDE = {
    "website_unreachable": "Website nicht erreichbar",
    "website_blank": "Website zeigt nichts an (leer oder einfarbig)",
    "render_failed": "Website ließ sich nicht rechtzeitig aufnehmen",
    "media_timeout": "Video-Erzeugung hat zu lange gedauert",
    "render_validation_failed": "fertiges Video war fehlerhaft",
    "seite_fehlt": "Seite fehlt auf dem Server (nicht hochgeladen oder nach Datenlöschung entfernt)",
}


def grund(code: str) -> str:
    return GRUENDE.get(code, code)


def name_pruefen(name: str) -> str:
    if not NAME_RE.match(name or ""):
        raise h.Abbruch(f"'{name}' ist kein gültiger Kampagnenname.", "Nur Kleinbuchstaben, Ziffern und Bindestriche, z. B. beispiel-zahnaerzte.")
    return name


def remote(name: str) -> str:
    return f"/srv/render/{name}"


def docker_optionen(name: str) -> str:
    # Runs as the page user, so rendered files belong to "seiten" like the pages themselves.
    # AC-Abweichung: Container gehärtet (keine Capabilities, keine neuen Privilegien, PID-Limit).
    return (f"--user \"$(id -u seiten):$(id -g seiten)\" --shm-size=1g --memory=3g "
            f"--cap-drop=ALL --security-opt=no-new-privileges --pids-limit=512 "
            f"-v {remote(name)}:/arbeit -v {h.SEITEN_ZIEL}:/seiten")


def verbinden(vm: int) -> str:
    token = h.token_holen()
    ip = h.vm_ip(token, vm)
    h.ssh_bereit(ip)
    r = h.ssh(ip, f"docker image inspect {IMAGE} >/dev/null 2>&1")
    if r.returncode != 0:
        raise h.Abbruch("Auf dem VPS ist der Video-Renderer noch nicht eingerichtet.",
                        f"'hostinger.py einrichten --vm {vm} --domain <seiten-domain> --render' ausführen (dauert beim ersten Mal 5–10 Minuten).")
    return ip


def lauf(ip: str, befehl: str, zeigen: bool = False) -> subprocess.CompletedProcess:
    return h.ssh(ip, befehl, ausgabe_zeigen=zeigen)


def json_aus(ergebnis: subprocess.CompletedProcess) -> dict | None:
    text = (ergebnis.stdout or b"").decode(errors="replace").strip()
    start = text.find("{")
    try:
        return json.loads(text[start:]) if start >= 0 else None
    except ValueError:
        return None


def fehlertext(ergebnis: subprocess.CompletedProcess) -> str:
    text = (ergebnis.stderr or b"").decode(errors="replace").strip()
    zeilen = [z for z in text.splitlines() if z.strip()]
    return (zeilen[-1] if zeilen else f"Exit-Code {ergebnis.returncode}")[:300]


def laeuft(ip: str, name: str) -> tuple[bool, int | None]:
    r = lauf(ip, f"docker inspect -f '{{{{.State.Running}}}} {{{{.State.ExitCode}}}}' render-{name} 2>/dev/null")
    teile = (r.stdout or b"").decode().split()
    if len(teile) != 2:
        return False, None
    return teile[0] == "true", int(teile[1]) if teile[1].lstrip("-").isdigit() else None


# ---------------------------------------------------------------- commands

def cmd_kampagne(args: argparse.Namespace) -> int:
    name = name_pruefen(args.name)
    ordner = Path(args.ordner).expanduser()
    if not ordner.is_absolute():
        ordner = (Path.cwd() / ordner) if (Path.cwd() / ordner).is_dir() else (h.HIER / ordner)
    videos = [p for p in ordner.glob("*") if p.suffix.lower() in (".mp4", ".mov", ".m4v", ".webm", ".mkv")] if ordner.is_dir() else []
    if not videos:
        raise h.Abbruch(f"In {ordner} liegt kein Grundvideo.",
                        "Nutzer die Aufnahme nach anleitungen/07_grundvideo-aufnehmen.md in diesen Ordner legen lassen.", 2)
    if not (ordner / "campaign.json").is_file() and len(videos) > 1:
        raise h.Abbruch(f"In {ordner} liegen {len(videos)} Videos; ohne campaign.json muss es genau eines sein.",
                        "Überzählige Videos aus dem Ordner nehmen oder campaign.json mit baseVideo anlegen.", 2)
    ip = verbinden(args.vm)
    ziel = f"{remote(name)}/kampagne"
    print(f"Lade den Kampagnenordner auf den VPS ({sum(p.stat().st_size for p in ordner.rglob('*') if p.is_file()) // 1_000_000} MB) …")
    r = lauf(ip, f"mkdir -p {ziel} && find {ziel} -mindepth 1 -delete")
    if r.returncode != 0:
        raise h.ssh_fehler(r, ip)
    umgebung = {**os.environ, "COPYFILE_DISABLE": "1"}
    tar = subprocess.Popen([h.programm("tar"), "-C", str(ordner), "--exclude", ".*", "-czf", "-", "."], stdout=subprocess.PIPE, env=umgebung)
    r = subprocess.run([h.programm("ssh"), *h.ssh_optionen(), f"root@{ip}",
                        f"tar -xzf - -C {ziel} --no-same-owner --warning=no-unknown-keyword && chown -R seiten:seiten {remote(name)}"],
                       stdin=tar.stdout, capture_output=True)
    tar.stdout.close()
    if tar.wait() != 0:
        raise h.Abbruch("Der Kampagnenordner konnte lokal nicht gepackt werden (tar).", "Ordner prüfen und erneut versuchen.")
    if r.returncode != 0:
        raise h.ssh_fehler(r, ip)
    r = lauf(ip, f"docker run --rm {docker_optionen(name)} {IMAGE} pruefen --kampagne /arbeit/kampagne --anlegen")
    daten = json_aus(r)
    if r.returncode != 0 or not daten:
        raise h.Abbruch(f"Die Kampagne ist so nicht verwendbar: {fehlertext(r)}",
                        "campaign.json korrigieren (Format: wissen/16_videoseiten.md, Abschnitt „Selbst rendern“) und erneut ausführen.")
    if daten.get("angelegt"):
        r = lauf(ip, f"cat {ziel}/campaign.json")
        if r.returncode == 0:
            (ordner / "campaign.json").write_bytes(r.stdout)
            print(f"Standard-Ablauf angelegt: {ordner / 'campaign.json'} (Website des Leads über die ganze Länge).")
    szenen = ", ".join(f"{s['typ']} {s['von']}–{s['bis']} s" for s in daten.get("szenen", []))
    aus = daten.get("ausgabe") or {}
    print(f"Kampagne '{name}' passt: Grundvideo {daten.get('dauer_s')} s ({daten.get('grundvideo')}), "
          f"Ausgabe {aus.get('width')}x{aus.get('height')} mit {aus.get('fps')} Bildern/s. Szenen: {szenen}.")
    for hinweis in daten.get("hinweise") or []:
        print(f"HINWEIS: {hinweis}")
    print(f"Weiter mit: test --vm {args.vm} --name {name} --website <website eines echten Leads>")
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    name = name_pruefen(args.name)
    if urlparse(args.website).scheme not in ("http", "https"):
        raise h.Abbruch(f"'{args.website}' ist keine Website-Adresse.", "Vollständig angeben, z. B. https://www.firma.de")
    ip = verbinden(args.vm)
    sid = "".join(secrets.choice(ALPHABET) for _ in range(22))
    jetzt = datetime.now(timezone.utc)
    meta = {"seiten_id": sid, "externe_id": "testvideo", "erstellt": jetzt.isoformat(timespec="seconds"),
            "ablauf": (jetzt + timedelta(days=7)).isoformat(timespec="seconds")}
    ordner = f"{h.SEITEN_ZIEL}/v/{sid}"
    r = lauf(ip, f"install -d -o seiten -g seiten -m 755 {ordner} && printf %s {shlex.quote(json.dumps(meta))} > {ordner}/.meta.json "
                 f"&& chown seiten:seiten {ordner}/.meta.json")
    if r.returncode != 0:
        raise h.ssh_fehler(r, ip)
    print("Rendere ein Testvideo auf dem VPS (meist 1–5 Minuten) …")
    r = lauf(ip, f"docker run --rm {docker_optionen(name)} {IMAGE} test --kampagne /arbeit/kampagne "
                 f"--website {shlex.quote(args.website)} --aus /seiten/v/{sid} --arbeit /arbeit/arbeit")
    daten = json_aus(r)
    if not daten or not daten.get("ok"):
        code = (daten or {}).get("grund") or fehlertext(r)
        lauf(ip, f"rm -rf {ordner}")
        raise h.Abbruch(f"Testvideo nicht erstellt: {grund(code)}.",
                        "Mit einer anderen Website erneut testen; bleibt es dabei, Kampagne mit 'kampagne' prüfen.")
    lokal = h.HIER / "arbeit" / name / "test"
    lokal.mkdir(parents=True, exist_ok=True)
    for alt in lokal.glob("*"):
        alt.unlink()
    dateien = ["video.mp4", "poster.jpg", "vorschau.gif", *daten.get("bilder", [])]
    r = subprocess.run([h.programm("scp"), "-q", *h.ssh_optionen(), *(f"root@{ip}:{ordner}/{d}" for d in dateien), str(lokal)],
                       capture_output=True)
    if r.returncode != 0:
        raise h.ssh_fehler(r, ip)
    sekunden = float(daten.get("totalSec") or 0)
    print(f"Testvideo fertig in {sekunden:.0f} s (Video {daten.get('durationSec'):.0f} s lang). Lokal: {lokal / 'video.mp4'}")
    print(f"Kontrollbilder je Szene: {', '.join(str(lokal / b) for b in daten.get('bilder', []))}")
    if args.domain:
        print(f"Zum Ansehen (7 Tage, nicht auffindbar): https://{h.caddy_domain_pruefen(args.domain)}/v/{sid}/video.mp4")
    if sekunden:
        print(f"Schätzung: etwa {sekunden * 100 / 60:.0f} Minuten je 100 Videos (ein Video nach dem anderen).")
    (lokal / "test.json").write_text(json.dumps({"website": args.website, "sekunden": sekunden}, indent=2), encoding="utf-8")
    return 0


def cmd_starten(args: argparse.Namespace) -> int:
    name = name_pruefen(args.name)
    auftrag_pfad = Path(args.auftrag).expanduser()
    if not auftrag_pfad.is_absolute() and not auftrag_pfad.is_file():
        auftrag_pfad = h.HIER / auftrag_pfad
    try:
        auftrag = json.loads(auftrag_pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise h.Abbruch(f"{auftrag_pfad} fehlt oder ist kein JSON.",
                        "Seiten zuerst mit server/generator.py --eigenes-video erzeugen; er schreibt render_auftrag.json.") from None
    leads = [l for l in auftrag.get("leads", []) if SEITEN_ID_RE.match(str(l.get("seiten_id") or "")) and l.get("website")]
    if not leads:
        raise h.Abbruch("Der Render-Auftrag enthält keine Leads.", "Generator mit --eigenes-video erneut ausführen und Fehler in ergebnis.json prüfen.")
    ip = verbinden(args.vm)
    if laeuft(ip, name)[0]:
        raise h.Abbruch(f"Für '{name}' läuft schon ein Durchgang.", f"Fortschritt mit 'status --vm {args.vm} --name {name}' ansehen.", 2)
    r = lauf(ip, f"test -f {remote(name)}/kampagne/campaign.json")
    if r.returncode != 0:
        raise h.Abbruch(f"Auf dem VPS gibt es die Kampagne '{name}' noch nicht.", f"Zuerst 'kampagne --vm {args.vm} --name {name} --ordner …' ausführen.")
    daten = json.dumps({"leads": leads}, ensure_ascii=False).encode()
    r = h.ssh(ip, f"cat > {remote(name)}/auftrag.json && chown seiten:seiten {remote(name)}/auftrag.json", eingabe=daten)
    if r.returncode != 0:
        raise h.ssh_fehler(r, ip)
    r = lauf(ip, f"docker rm -f render-{name} >/dev/null 2>&1; docker run -d --name render-{name} {docker_optionen(name)} "
                 f"-e RENDER_PARALLEL={args.parallel} {IMAGE} stapel --kampagne /arbeit/kampagne --auftrag /arbeit/auftrag.json "
                 f"--ziel /seiten --status /arbeit/status.json --arbeit /arbeit/arbeit")
    if r.returncode != 0:
        raise h.Abbruch(f"Der Durchgang konnte nicht gestartet werden: {fehlertext(r)}", "Befehl wiederholen; fertige Videos werden übersprungen.")
    print(f"Durchgang gestartet: {len(leads)} Videos für '{name}'. Fertige Videos werden übersprungen, ein Abbruch verliert nichts.")
    test = h.HIER / "arbeit" / name / "test" / "test.json"
    try:
        sekunden = float(json.loads(test.read_text(encoding="utf-8")).get("sekunden") or 0)
        if sekunden:
            print(f"Dauer geschätzt (aus dem Testvideo): etwa {sekunden * len(leads) / args.parallel / 60:.0f} Minuten.")
    except (OSError, ValueError):
        pass
    print(f"Fortschritt: status --vm {args.vm} --name {name}")
    return 0


def ergebnis_bereinigen(ergebnis_pfad: Path, fertige: set[str], fehler: dict[str, str]) -> int:
    """Move pages without a finished video from 'seiten' to 'fehler', so the send list leaves them out.

    Also catches pages that were never in the render order (e.g. generator run again with new leads)."""
    ergebnis = json.loads(ergebnis_pfad.read_text(encoding="utf-8"))
    bleiben, raus = [], 0
    for s in ergebnis.get("seiten", []):
        sid = s.get("seiten_id")
        if sid not in fertige:
            text = grund(fehler[sid]) if sid in fehler else "noch nicht gerendert (Durchgang mit aktuellem render_auftrag.json starten)"
            ergebnis.setdefault("fehler", []).append({"externe_id": s.get("externe_id"), "fehler": [f"Video: {text}"]})
            raus += 1
        else:
            bleiben.append(s)
    ergebnis["seiten"] = bleiben
    ergebnis_pfad.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=2), encoding="utf-8")
    return raus


def cmd_status(args: argparse.Namespace) -> int:
    name = name_pruefen(args.name)
    ip = verbinden(args.vm)
    r = lauf(ip, f"cat {remote(name)}/status.json 2>/dev/null")
    status = json_aus(r)
    aktiv, exit_code = laeuft(ip, name)
    if not status:
        if aktiv:
            print("Der Durchgang startet gerade.")
            return 2
        raise h.Abbruch(f"Für '{name}' wurde noch kein Durchgang gestartet.", f"'starten --vm {args.vm} --name {name} --auftrag …' ausführen.", 2)
    fehler = status.get("fehler") or {}
    gesamt, fertig, offen = status.get("gesamt", 0), status.get("fertig", 0), status.get("offen", 0)
    print(f"{fertig} von {gesamt} Videos fertig, {len(fehler)} nicht möglich, {offen} offen.")
    if aktiv:
        je = status.get("sekunden_je_video")
        if je and offen:
            print(f"Läuft noch, etwa {je * offen / 60:.0f} Minuten (rund {je} s je Video).")
        else:
            print("Läuft noch.")
        return 2
    # AC-Abweichung: Abbruch bei voller Platte melden (status.abbruch aus render.mjs).
    if status.get("abbruch") == "platte_voll":
        print("Abgebrochen: Auf dem Server sind weniger als 3 GB frei, darum wurden keine weiteren Videos begonnen (fertige Videos bleiben erhalten).")
        print(f"WAS TUN: Auf dem VPS Platz schaffen und 'starten --vm {args.vm} --name {name} --auftrag …' erneut ausführen; fertige Videos werden übersprungen.")
        return 1
    if offen and exit_code not in (None, 0):
        log = lauf(ip, f"docker logs --tail 15 render-{name} 2>&1")
        print("Der Durchgang ist vorzeitig beendet worden. Letzte Meldungen:")
        print((log.stdout or b"").decode(errors="replace").strip()[-1500:])
        print(f"WAS TUN: 'starten' erneut ausführen; fertige Videos werden übersprungen.")
        return 1
    zaehlung: dict[str, int] = {}
    for code in fehler.values():
        zaehlung[grund(code)] = zaehlung.get(grund(code), 0) + 1
    for text, n in sorted(zaehlung.items(), key=lambda x: -x[1]):
        print(f"  {n}× {text}")
    if args.ergebnis:
        pfad = Path(args.ergebnis).expanduser()
        if not pfad.is_absolute() and not pfad.is_file():
            pfad = h.HIER / pfad
        raus = ergebnis_bereinigen(pfad, set(status.get("fertige") or []), fehler)
        print(f"ergebnis.json aktualisiert: {raus} Leads ohne Video kommen nicht in die Versandliste.")
    print("Durchgang abgeschlossen.")
    return 0


def main(argv: list[str] | None = None) -> int:
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(errors="replace")  # type: ignore[attr-defined]
        except AttributeError:
            pass
    p = argparse.ArgumentParser(description="Videos selbst rendern (auf dem eigenen VPS)")
    sub = p.add_subparsers(dest="befehl", required=True)
    s = sub.add_parser("kampagne", help="Kampagnenordner (Grundvideo, campaign.json) hochladen und prüfen")
    s.add_argument("--vm", type=int, required=True)
    s.add_argument("--name", required=True, help="Kampagnenname, z. B. beispiel-zahnaerzte")
    s.add_argument("--ordner", required=True, help="lokaler Ordner mit Grundvideo (und campaign.json)")
    s = sub.add_parser("test", help="ein Testvideo für eine Website rendern und herunterladen")
    s.add_argument("--vm", type=int, required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--website", required=True)
    s.add_argument("--domain", help="Seiten-Domain, dann gibt es auch einen Link zum Ansehen")
    s = sub.add_parser("starten", help="alle Videos aus render_auftrag.json im Hintergrund rendern")
    s.add_argument("--vm", type=int, required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--auftrag", required=True, help="render_auftrag.json des Generators")
    s.add_argument("--parallel", type=int, default=1, choices=range(1, 5), help="Videos gleichzeitig (KVM 1: 1)")
    s = sub.add_parser("status", help="Fortschritt; am Ende Leads ohne Video aus ergebnis.json nehmen")
    s.add_argument("--vm", type=int, required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--ergebnis", help="ergebnis.json des Generators (wird nach Abschluss bereinigt)")
    args = p.parse_args(argv)
    befehle = {"kampagne": cmd_kampagne, "test": cmd_test, "starten": cmd_starten, "status": cmd_status}
    try:
        return befehle[args.befehl](args)
    except h.Abbruch as exc:
        print(f"FEHLER: {exc.was}\nWAS TUN: {exc.tun}", file=sys.stderr)
        return exc.code
    except KeyboardInterrupt:
        print("Abgebrochen.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

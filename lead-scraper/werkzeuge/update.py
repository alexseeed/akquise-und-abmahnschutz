#!/usr/bin/env python3
"""Prüft, ob es eine neuere Version des Pakets gibt, und holt sie. Nur Python-Standardbibliothek.

    python3 werkzeuge/update.py pruefen                      # aus dem Ordner lead-scraper/
    python3 werkzeuge/update.py holen
    python3 werkzeuge/update.py holen --quelle PAKET.zip     # Update aus einem gelieferten Paket (ZIP oder Ordner)
    python3 werkzeuge/update.py manifest                     # MANIFEST.sha256 neu erzeugen (nur für den Paketstand)

Die Version steht in lead-scraper/VERSION (Datum JJJJ-MM-TT, mehrere am Tag mit .2, .3 …).
Quelle ist fest dieses Kunden-Repository (Branch main):
    https://github.com/alexseeed/akquise-und-abmahnschutz

holen:
  * Git-Klon dieses Repositorys: git pull --ff-only. Hat jemand Paketdateien geändert, wird nichts
    überschrieben (Exit 3, die Dateien werden genannt). Liegt der Ordner in einem anderen Git-Repository,
    wird nichts geändert (Exit 2).
  * Sonst (aus einem ZIP entpackt): die neueste Fassung herunterladen und die Dateien des Pakets ersetzen.
    Ist nur der Skill installiert (ohne README.md und abmahnung-werbemail-abwehr/ daneben), nur den Ordner lead-scraper/.
    Vorher vergleicht holen jede installierte Paketdatei mit lead-scraper/MANIFEST.sha256: Wurde eine
    geändert, wird nichts geschrieben (Exit 3, die Dateien werden genannt). Liegt an einem Pfad,
    den erst die neue Fassung mitbringt, schon eine andere Datei, zählt das auch als geändert
    (byte-gleich ist ok). Gelöscht wird nichts.
    Nie angefasst werden .env-Dateien, arbeit/, auftraege/, data/, exports/, faelle/, node_modules/,
    eigene Kampagnen und alles, was nicht zum Paket gehört.

Exit-Codes: 0 aktuell bzw. aktualisiert · 10 Update verfügbar (pruefen) · 2 Prüfung nicht möglich (offline,
GitHub nicht erreichbar, Paket unvollständig) · 3 lokale Änderungen verhindern das Update.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

LS = Path(__file__).resolve().parent.parent          # lead-scraper/
PAKET = LS.parent                                    # package root (folder with lead-scraper/, skills/, README.md)
REPO = "alexseeed/akquise-und-abmahnschutz"          # fest: nie ein anderes Paket laden
BRANCH = "main"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/lead-scraper/VERSION"
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"
MANIFEST_NAME = "MANIFEST.sha256"
# Ordner mit Nutzer- und Laufzeitdaten: nie schreiben, nie vergleichen (Fundstellen je Pfad im Abschlussbericht)
SCHUTZ_ORDNER = {".git", "arbeit", "auftraege", "data", "exports", "faelle", "node_modules",
                 "__pycache__", "_update_sicherung"}
SCHUTZ_DATEIEN = {".DS_Store"}


def version_lokal() -> str:
    p = LS / "VERSION"
    return p.read_text(encoding="utf-8").strip() if p.exists() else "0000-00-00"


def version_tupel(v: str) -> tuple:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:\.(\d+))?$", v.strip())
    return (int(m[1]), int(m[2]), int(m[3]), int(m[4] or 1)) if m else (0, 0, 0, 0)


def hole(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "lead-scraper-update", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(PAKET), *args], capture_output=True, text=True)


def git_modus() -> str:
    """'klon' = Git clone of the package repository, 'fremd' = some other Git repository, '' = unpacked ZIP."""
    if not (PAKET / ".git").exists() or shutil.which("git") is None:
        return ""
    oben = git("rev-parse", "--show-toplevel")
    if oben.returncode != 0 or Path(oben.stdout.strip()).resolve() != PAKET.resolve():
        return "fremd"
    url = git("remote", "get-url", "origin").stdout.strip().lower()
    return "klon" if REPO.lower() in url else "fremd"


def ziel_und_teil() -> tuple[Path, str]:
    """Full package (README.md + abmahnung-werbemail-abwehr/ next to lead-scraper/): update everything.
    Skill installed on its own (e.g. ~/.claude/skills/lead-scraper/): update only that folder."""
    if (PAKET / "README.md").exists() and (PAKET / "abmahnung-werbemail-abwehr").is_dir():
        return PAKET, ""
    return LS, "lead-scraper"


def paket_ok() -> bool:
    """update.py must sit in lead-scraper/werkzeuge/ of a complete package, never in a copied werkzeuge/ folder."""
    return (LS / "SKILL.md").exists() and (LS / "pfade").is_dir()


def git_stand() -> tuple[int, str]:
    """-> (commits behind, error text)."""
    f = git("fetch", "--quiet", "origin", BRANCH)
    if f.returncode != 0:
        return -1, (f.stderr or f.stdout).strip()[:200]
    n = git("rev-list", "--count", f"HEAD..origin/{BRANCH}")
    return (int(n.stdout.strip() or 0), "") if n.returncode == 0 else (-1, n.stderr.strip()[:200])


def geschuetzt(rel: Path) -> bool:
    teile = rel.parts
    if set(teile) & SCHUTZ_ORDNER or rel.name in SCHUTZ_DATEIEN:
        return True
    if rel.name == ".env" or (rel.name.startswith(".env.") and rel.name != ".env.example"):
        return True
    if "kampagnen" in teile:
        # Eigene Kampagnen sind kein Paketbestandteil; nur Vorlage und Beispiele werden aktualisiert.
        i = teile.index("kampagnen") + 1
        naechstes = teile[i] if i < len(teile) else ""
        if naechstes != "_vorlage" and not naechstes.startswith("beispiel-"):
            return True
    return False


def ist_skill_zip(rel_posix: str) -> bool:
    """Gebaute Artefakte (skills/*.zip): nie ins MANIFEST, nie auf Änderung prüfen.

    Die ZIPs enthalten ihrerseits das MANIFEST — beides zugleich könnte nie stimmen.
    Beim Update werden sie wie jede Paketdatei geschrieben (einspielen)."""
    return rel_posix.startswith("skills/") and rel_posix.endswith(".zip")


def datei_hash(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def manifest_text(ziel: Path) -> str:
    zeilen = []
    for p in sorted(ziel.rglob("*")):
        rel = p.relative_to(ziel)
        if not p.is_file() or p.is_symlink() or geschuetzt(rel) or rel.name == MANIFEST_NAME:
            continue
        if ist_skill_zip(rel.as_posix()):
            continue
        zeilen.append(f"{datei_hash(p)}  {rel.as_posix()}")
    return "".join(z + "\n" for z in zeilen)


def manifest_lesen(pfad: Path) -> dict | None:
    try:
        text = pfad.read_text(encoding="utf-8")
    except OSError:
        return None
    erwartet = {}
    for zeile in text.splitlines():
        hashwert, _, rel = zeile.partition(" ")
        rel = rel.strip()
        if len(hashwert) != 64 or not rel:
            return None
        try:
            int(hashwert, 16)
        except ValueError:
            return None
        erwartet[rel] = hashwert
    return erwartet


def manifest_uebernehmen(wurzel: Path, ziel: Path, teil: str) -> None:
    """Das MANIFEST der neuen Fassung gilt danach (nur der Skill installiert: nur sein Anteil)."""
    neu = wurzel / "lead-scraper" / MANIFEST_NAME
    if not neu.is_file():
        (LS / MANIFEST_NAME).write_text(manifest_text(ziel), encoding="utf-8")
        return
    if not teil:
        shutil.copyfile(neu, LS / MANIFEST_NAME)
        return
    raus = []
    for zeile in neu.read_text(encoding="utf-8").splitlines():
        hashwert, _, rel = zeile.partition(" ")
        rel = rel.strip()
        if rel.startswith("lead-scraper/"):
            raus.append(f"{hashwert}  {rel[len('lead-scraper/'):]}")
    (LS / MANIFEST_NAME).write_text("".join(z + "\n" for z in raus), encoding="utf-8")


def einspielen(quelle: Path, ziel: Path) -> dict:
    """Schreibt jede Paketdatei aus quelle nach ziel. Gelöscht wird nichts, Geschütztes nie."""
    z = {"neu": 0, "ersetzt": 0, "gleich": 0}
    for p in sorted(quelle.rglob("*")):
        rel = p.relative_to(quelle)
        if not p.is_file() or p.is_symlink() or geschuetzt(rel) or rel.name == MANIFEST_NAME:
            continue
        t = ziel / rel
        if t.is_symlink():
            raise OSError(f"Symlink wird nicht geschrieben: {rel.as_posix()}")
        daten = p.read_bytes()
        if t.exists():
            if t.is_file() and t.read_bytes() == daten:
                z["gleich"] += 1
                continue
            modus = stat.S_IMODE(t.stat().st_mode)  # Ausführungsbit behalten (z. B. scraper.sh)
            t.write_bytes(daten)
            t.chmod(modus)
            z["ersetzt"] += 1
        else:
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_bytes(daten)
            t.chmod(stat.S_IMODE(p.stat().st_mode))
            z["neu"] += 1
    return z


def einspielen_mit_manifest(wurzel: Path, vorher: str) -> int:
    ziel, teil = ziel_und_teil()
    quelle = wurzel / teil if teil else wurzel
    manifest_lokal = LS / MANIFEST_NAME
    erwartet = manifest_lesen(manifest_lokal) if manifest_lokal.exists() else None
    if erwartet is None:
        print(f"Nicht aktualisiert: {manifest_lokal} fehlt oder ist beschädigt. Das Paket bitte einmal "
              "neu herunterladen (ZIP) bzw. frisch klonen, dann erneut holen. Nichts geändert.")
        return 3
    geaendert = []
    for rel, h in erwartet.items():
        if ist_skill_zip(rel):  # alte MANIFESTe listen sie noch; nie prüfen, nur schreiben
            continue
        t = ziel / rel
        if t.is_symlink():
            geaendert.append(rel)
            continue
        if t.is_file():
            lokal = datei_hash(t)
            if lokal != h:
                # Abgebrochenes Update: schon neue Inhalte gelten als unverändert.
                q = quelle / rel
                if not (q.is_file() and not q.is_symlink() and datei_hash(q) == lokal):
                    geaendert.append(rel)
    for p in sorted(quelle.rglob("*")):  # neue Pfade: liegt hier schon anderes, nie überschreiben
        rel = p.relative_to(quelle)
        if not p.is_file() or p.is_symlink() or geschuetzt(rel) or rel.name == MANIFEST_NAME:
            continue
        rel_posix = rel.as_posix()
        if rel_posix in erwartet:
            continue
        t = ziel / rel
        if t.is_symlink():
            geaendert.append(rel_posix)
            continue
        if ist_skill_zip(rel_posix):
            continue
        if t.exists() and (not t.is_file() or t.read_bytes() != p.read_bytes()):
            geaendert.append(rel_posix)
    if geaendert:
        print("Nicht aktualisiert: Diese Paketdateien wurden hier geändert und würden überschrieben:")
        print("\n".join("  " + r for r in geaendert[:20]))
        print("Änderungen sichern oder verwerfen, dann erneut holen. Nichts geändert.")
        return 3
    try:
        z = einspielen(quelle, ziel)
    except OSError as e:
        print(f"Update unvollständig, bitte erneut holen ({e.strerror or e}).")
        return 2
    manifest_uebernehmen(wurzel, ziel, teil)
    return bericht(z, vorher)


def paketwurzel(ordner: Path) -> Path | None:
    """The folder that contains lead-scraper/SKILL.md (an archive from GitHub has one extra top folder)."""
    for kandidat in [ordner, *sorted(p for p in ordner.iterdir() if p.is_dir())]:
        if (kandidat / "lead-scraper" / "SKILL.md").exists():
            return kandidat
    return None


def cmd_pruefen(_a) -> int:
    lokal = version_lokal()
    modus = git_modus()
    if modus == "fremd":
        print("Update-Prüfung übersprungen: Der Ordner gehört zu einem anderen Git-Repository. Dort mit Git aktualisieren.")
        return 2
    if modus == "klon":
        hinten, fehler = git_stand()
        if hinten < 0:
            print(f"Update-Prüfung nicht möglich (Git: {fehler}). Der Lauf kann trotzdem starten.")
            return 2
        if hinten == 0:
            print(f"Aktuell (Version {lokal}).")
            return 0
        print(f"Update verfügbar: {hinten} neue Änderung(en) im Repository (installiert: {lokal}). Holen: python3 werkzeuge/update.py holen")
        return 10
    try:
        fern = hole(VERSION_URL).decode("utf-8").strip()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"Update-Prüfung nicht möglich ({getattr(e, 'reason', e)}). Der Lauf kann trotzdem starten.")
        return 2
    if version_tupel(fern) > version_tupel(lokal):
        print(f"Update verfügbar: Version {fern} (installiert: {lokal}). Holen: python3 werkzeuge/update.py holen")
        return 10
    print(f"Aktuell (Version {lokal}).")
    return 0


def cmd_holen(a) -> int:
    vorher = version_lokal()
    if a.quelle:
        q = Path(a.quelle).expanduser().resolve()
        if not q.exists():
            print(f"Quelle nicht gefunden: {q}")
            return 2
        with tempfile.TemporaryDirectory() as tmp:
            if q.is_file():
                try:
                    with zipfile.ZipFile(q) as zf:
                        zf.extractall(tmp)
                except zipfile.BadZipFile:
                    print("Update nicht möglich: Die Quelle ist keine gültige ZIP-Datei. "
                          "Nichts geändert. Der Lauf kann trotzdem starten.")
                    return 2
                wurzel = paketwurzel(Path(tmp))
            else:
                wurzel = paketwurzel(q)
            if not wurzel:
                print("In der Quelle fehlt lead-scraper/SKILL.md — das ist kein vollständiges Paket.")
                return 2
            return einspielen_mit_manifest(wurzel, vorher)
    modus = git_modus()
    if modus == "fremd":
        print("Nicht aktualisiert: Der Ordner gehört zu einem anderen Git-Repository. Dort mit Git aktualisieren.")
        return 2
    if modus == "klon":
        aenderungen = [z for z in git("status", "--porcelain", "--untracked-files=no").stdout.splitlines() if z.strip()]
        if aenderungen:
            print("Nicht aktualisiert: Diese Paketdateien wurden hier geändert und würden überschrieben:")
            print("\n".join("  " + z[3:] for z in aenderungen[:20]))
            print("Änderungen sichern oder verwerfen, dann erneut holen.")
            return 3
        r = git("pull", "--ff-only", "--quiet", "origin", BRANCH)
        if r.returncode != 0:
            print(f"Git-Update fehlgeschlagen: {(r.stderr or r.stdout).strip()[:300]}")
            return 2
        print(f"Aktualisiert per Git: {vorher} → {version_lokal()}. Neu ist, was oben in lead-scraper/CHANGELOG.md steht.")
        return 0
    try:
        daten = hole(ZIP_URL, timeout=120)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"Download nicht möglich ({getattr(e, 'reason', e)}). Später erneut versuchen; der Lauf kann mit der installierten Version starten.")
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        try:
            with zipfile.ZipFile(io.BytesIO(daten)) as zf:
                zf.extractall(tmp)
        except zipfile.BadZipFile:
            print("Update nicht möglich: Das heruntergeladene Paket ist keine gültige ZIP-Datei. "
                  "Nichts geändert. Der Lauf kann trotzdem starten.")
            return 2
        wurzel = paketwurzel(Path(tmp))
        if not wurzel:
            print("Das heruntergeladene Paket ist unvollständig (lead-scraper/SKILL.md fehlt). Nichts geändert.")
            return 2
        return einspielen_mit_manifest(wurzel, vorher)


def bericht(z: dict, vorher: str) -> int:
    print(f"Aktualisiert: {vorher} → {version_lokal()} · {z['ersetzt']} Dateien ersetzt, {z['neu']} neu, {z['gleich']} unverändert.")
    print("Nicht angefasst: .env-Dateien, arbeit/, auftraege/, data/, exports/, faelle/, node_modules/, eigene Kampagnen und eigene Dateien. Neu ist, was oben in lead-scraper/CHANGELOG.md steht.")
    return 0


def cmd_manifest(_a) -> int:
    ziel, _ = ziel_und_teil()
    text = manifest_text(ziel)
    (LS / MANIFEST_NAME).write_text(text, encoding="utf-8")
    print(f"{MANIFEST_NAME} neu erzeugt: {len(text.splitlines())} Paketdateien ab {ziel}.")
    return 0


def main() -> int:
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(description="Update-Prüfung für das Paket")
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("pruefen", help="nur prüfen, ob es eine neuere Version gibt")
    h = sub.add_parser("holen", help="neueste Version holen und einspielen")
    h.add_argument("--quelle", help="ZIP-Datei oder Ordner eines gelieferten Pakets statt GitHub")
    sub.add_parser("manifest", help="MANIFEST.sha256 neu erzeugen (nur für den Paketstand)")
    a = p.parse_args()
    if not paket_ok():
        print(f"Update nicht möglich: {LS} ist kein vollständiger Paketordner (SKILL.md und pfade/ fehlen). "
              "Im Paketordner lead-scraper/ ausführen.")
        return 2
    return {"pruefen": cmd_pruefen, "holen": cmd_holen, "manifest": cmd_manifest}[a.befehl](a)


if __name__ == "__main__":
    sys.exit(main())

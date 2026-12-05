"""Offline-Tests für update.py (ZIP-Modus) und das eingecheckte MANIFEST — ganz ohne Netz.

    python3 -m unittest discover -s werkzeuge -v   (aus lead-scraper/)

Die Update-Läufe arbeiten in Temp-Ordnern: ein installiertes Paket und eine neue
Fassung als Ordner, geholt mit `holen --quelle <ordner>`. Nur der letzte Test liest
das echte Repo (MANIFEST aktuell? kein fremder Repo-Name?).
"""
from __future__ import annotations

import hashlib
import importlib.util
import shutil
import subprocess
import sys
import unittest
import zipfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

HIER = Path(__file__).resolve().parent
UPDATE_PY = HIER / "update.py"


def lade_update(pfad: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def schreibe(wurzel: Path, dateien: dict):
    for rel, inhalt in dateien.items():
        p = wurzel / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(inhalt.encode("utf-8") if isinstance(inhalt, str) else inhalt)


def paket_basis(extra: dict | None = None) -> dict:
    """Mindest-Paket: Vollpaket (README + Abmahnungs-Ordner), damit MANIFEST-Pfade ab Paketwurzel gelten."""
    d = {
        "README.md": "# Paket\n",
        "abmahnung-werbemail-abwehr/SKILL.md": "# Skill\n",
        "lead-scraper/SKILL.md": "# Lead-Scraper\n",
        "lead-scraper/VERSION": "2026-12-01\n",
        "lead-scraper/README.md": "# Lead-Scraper\n",
        "lead-scraper/pfade/dummy.txt": "alt\n",
    }
    if extra:
        d.update(extra)
    return d


def mit_update(wurzel: Path) -> None:
    ziel = wurzel / "lead-scraper" / "werkzeuge"
    ziel.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(UPDATE_PY, ziel / "update.py")


def startpaket(wurzel: Path, dateien: dict) -> Path:
    """Schreibt das Paket, legt update.py hinein und erzeugt das MANIFEST per `manifest`."""
    schreibe(wurzel, dateien)
    mit_update(wurzel)
    ls = wurzel / "lead-scraper"
    r = subprocess.run([sys.executable, "werkzeuge/update.py", "manifest"],
                       cwd=ls, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return ls


def hole(ls: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "werkzeuge/update.py", *args],
                          cwd=ls, capture_output=True, text=True)


def schnappschuss(wurzel: Path) -> dict:
    return {p.relative_to(wurzel).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(wurzel.rglob("*")) if p.is_file() and not p.is_symlink()}


KUNDENDATEIEN = {
    "lead-scraper/pfade/x/.env": "SCHLUESSEL=geheim\n",
    "lead-scraper/pfade/x/.env.local": "LOKAL=1\n",
    "lead-scraper/pfade/x/.env.example": "SCHLUESSEL=\n",
    "lead-scraper/pfade/x/data/x.db": "datenbank\n",
    "lead-scraper/pfade/x/exports/a.csv": "a;b\n",
    "lead-scraper/pfade/x/arbeit/a.log": "log\n",
    "lead-scraper/auftraege/a.md": "auftrag\n",
    "lead-scraper/faelle/f.md": "fall\n",
    "lead-scraper/pfade/x/node_modules/m.js": "modul\n",
    "lead-scraper/pfade/google-maps/kampagnen/meine/kampagne.env": "KAMPAGNE=meine\n",
    "lead-scraper/pfade/google-maps/kampagnen/_vorlage/README.md": "vorlage\n",
}


class UpdateHolenTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)

    def test_unveraendert_schreibt_neue_und_geaenderte_dateien(self):
        tmp = self.tmp
        alt = tmp / "alt"
        ls = startpaket(alt, paket_basis(KUNDENDATEIEN))
        neu_dateien = paket_basis(KUNDENDATEIEN)
        neu_dateien["lead-scraper/VERSION"] = "2026-12-05\n"
        neu_dateien["lead-scraper/pfade/dummy.txt"] = "neu\n"
        neu_dateien["lead-scraper/pfade/hinzu.txt"] = "hinzu\n"
        neu_dateien["lead-scraper/pfade/x/.env.example"] = "SCHLUESSEL=neu\n"
        neu_dateien["lead-scraper/pfade/google-maps/kampagnen/_vorlage/README.md"] = "vorlage-neu\n"
        neu = tmp / "neu"
        startpaket(neu, neu_dateien)

        r = hole(ls, "holen", "--quelle", str(neu))

        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((ls / "pfade" / "dummy.txt").read_text(), "neu\n")
        self.assertEqual((ls / "pfade" / "hinzu.txt").read_text(), "hinzu\n")
        self.assertEqual((ls / "VERSION").read_text(), "2026-12-05\n")
        # Paketdateien mit ähnlichem Namen werden aktualisiert …
        self.assertEqual((ls / "pfade" / "x" / ".env.example").read_text(), "SCHLUESSEL=neu\n")
        self.assertEqual((ls / "pfade" / "google-maps" / "kampagnen" / "_vorlage" / "README.md").read_text(),
                         "vorlage-neu\n")
        # … Kundendaten nicht, obwohl die neue Fassung anderes enthält.
        for rel in ("pfade/x/.env", "pfade/x/.env.local", "pfade/x/data/x.db", "pfade/x/exports/a.csv",
                    "pfade/x/arbeit/a.log", "auftraege/a.md", "faelle/f.md", "pfade/x/node_modules/m.js",
                    "pfade/google-maps/kampagnen/meine/kampagne.env"):
            self.assertEqual((ls / rel).read_bytes(), KUNDENDATEIEN[f"lead-scraper/{rel}"].encode(),
                             rel)
        # Das neue MANIFEST gilt danach.
        self.assertEqual((ls / "MANIFEST.sha256").read_bytes(),
                         (neu / "lead-scraper" / "MANIFEST.sha256").read_bytes())

    def test_lokal_geaendert_bricht_ab_ohne_zu_schreiben(self):
        tmp = self.tmp
        alt = tmp / "alt"
        ls = startpaket(alt, paket_basis(KUNDENDATEIEN))
        (ls / "pfade" / "dummy.txt").write_text("vom nutzer geaendert\n")
        neu = tmp / "neu"
        neu_dateien = paket_basis(KUNDENDATEIEN)
        neu_dateien["lead-scraper/VERSION"] = "2026-12-05\n"
        neu_dateien["lead-scraper/pfade/dummy.txt"] = "neu\n"
        startpaket(neu, neu_dateien)
        vorher = schnappschuss(alt)

        r = hole(ls, "holen", "--quelle", str(neu))

        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("dummy.txt", r.stdout)
        self.assertEqual(schnappschuss(alt), vorher)

    def test_fehlendes_manifest_bricht_ab_ohne_zu_schreiben(self):
        tmp = self.tmp
        alt = tmp / "alt"
        schreibe(alt, paket_basis(KUNDENDATEIEN))
        mit_update(alt)
        ls = alt / "lead-scraper"
        neu = tmp / "neu"
        startpaket(neu, paket_basis(KUNDENDATEIEN))
        vorher = schnappschuss(alt)

        r = hole(ls, "holen", "--quelle", str(neu))

        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("neu herunterladen", r.stdout)
        self.assertEqual(schnappschuss(alt), vorher)

    def test_neuer_pfad_lokal_abweichend_bricht_ab(self):
        tmp = self.tmp
        alt = tmp / "alt"
        ls = startpaket(alt, paket_basis(KUNDENDATEIEN))
        neu_dateien = paket_basis(KUNDENDATEIEN)
        neu_dateien["lead-scraper/VERSION"] = "2026-12-05\n"
        neu_dateien["lead-scraper/pfade/hinzu.txt"] = "neu\n"
        neu = tmp / "neu"
        startpaket(neu, neu_dateien)
        # Lokal liegt schon eine abweichende Datei am neuen Pfad (nicht im lokalen MANIFEST).
        (ls / "pfade" / "hinzu.txt").write_text("lokal abweichend\n")
        vorher = schnappschuss(alt)

        r = hole(ls, "holen", "--quelle", str(neu))

        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("hinzu.txt", r.stdout)
        self.assertEqual(schnappschuss(alt), vorher)

    def test_neuer_pfad_bytegleich_laeuft_durch(self):
        tmp = self.tmp
        alt = tmp / "alt"
        ls = startpaket(alt, paket_basis(KUNDENDATEIEN))
        neu_dateien = paket_basis(KUNDENDATEIEN)
        neu_dateien["lead-scraper/VERSION"] = "2026-12-05\n"
        neu_dateien["lead-scraper/pfade/hinzu.txt"] = "hinzu\n"
        neu = tmp / "neu"
        startpaket(neu, neu_dateien)
        (ls / "pfade" / "hinzu.txt").write_text("hinzu\n")

        r = hole(ls, "holen", "--quelle", str(neu))

        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((ls / "pfade" / "hinzu.txt").read_text(), "hinzu\n")

    def test_abgebrochenes_update_laeuft_beim_naechsten_holen_durch(self):
        tmp = self.tmp
        alt = tmp / "alt"
        ls = startpaket(alt, paket_basis(KUNDENDATEIEN))
        neu_dateien = paket_basis(KUNDENDATEIEN)
        neu_dateien["lead-scraper/VERSION"] = "2026-12-05\n"
        neu_dateien["lead-scraper/pfade/dummy.txt"] = "neu\n"
        neu_dateien["lead-scraper/pfade/hinzu.txt"] = "hinzu\n"
        neu = tmp / "neu"
        startpaket(neu, neu_dateien)
        # Abgebrochenes Update: ein Teil der Dateien schon neu, MANIFEST noch alt.
        (ls / "pfade" / "dummy.txt").write_text("neu\n")
        (ls / "pfade" / "hinzu.txt").write_text("hinzu\n")

        r = hole(ls, "holen", "--quelle", str(neu))

        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((ls / "VERSION").read_text(), "2026-12-05\n")
        self.assertEqual((ls / "pfade" / "dummy.txt").read_text(), "neu\n")
        self.assertEqual((ls / "pfade" / "hinzu.txt").read_text(), "hinzu\n")
        self.assertEqual((ls / "MANIFEST.sha256").read_bytes(),
                         (neu / "lead-scraper" / "MANIFEST.sha256").read_bytes())

    def test_kaputte_quell_zip_ergibt_exit_2_ohne_zu_schreiben(self):
        tmp = self.tmp
        alt = tmp / "alt"
        ls = startpaket(alt, paket_basis(KUNDENDATEIEN))
        kaputt = tmp / "kaputt.zip"
        kaputt.write_bytes(b"<html>kein zip</html>")
        vorher = schnappschuss(alt)

        r = hole(ls, "holen", "--quelle", str(kaputt))

        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("Nichts geändert", r.stdout)
        self.assertEqual(schnappschuss(alt), vorher)

    def test_symlink_am_paketpfad_bricht_ab_ohne_durchzuschreiben(self):
        tmp = self.tmp
        alt = tmp / "alt"
        ls = startpaket(alt, paket_basis(KUNDENDATEIEN))
        aussen = tmp / "aussen"
        aussen.mkdir()
        opfer = aussen / "opfer.txt"
        opfer.write_bytes(b"draussen\n")
        ziel = ls / "pfade" / "dummy.txt"
        ziel.unlink()
        ziel.symlink_to(opfer)
        neu_dateien = paket_basis(KUNDENDATEIEN)
        neu_dateien["lead-scraper/VERSION"] = "2026-12-05\n"
        neu_dateien["lead-scraper/pfade/dummy.txt"] = "neu\n"
        neu = tmp / "neu"
        startpaket(neu, neu_dateien)

        r = hole(ls, "holen", "--quelle", str(neu))

        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("dummy.txt", r.stdout)
        self.assertTrue(ziel.is_symlink())
        self.assertEqual(opfer.read_bytes(), b"draussen\n")

    def test_pruefen_offline_ergibt_exit_2(self):
        tmp = self.tmp
        alt = tmp / "alt"
        schreibe(alt, paket_basis())
        mit_update(alt)
        up = lade_update(alt / "lead-scraper" / "werkzeuge" / "update.py", "update_offline")
        up.VERSION_URL = "http://127.0.0.1:9/lead-scraper/VERSION"

        ausgabe = StringIO()
        with redirect_stdout(ausgabe):
            code = up.cmd_pruefen(None)

        self.assertEqual(code, 2)
        self.assertIn("Der Lauf kann trotzdem starten", ausgabe.getvalue())


class PaketstandTests(unittest.TestCase):
    def test_manifest_aktuell(self):
        up = lade_update(UPDATE_PY, "update_echt")
        ziel, _ = up.ziel_und_teil()
        self.assertEqual((up.LS / "MANIFEST.sha256").read_text(encoding="utf-8"),
                         up.manifest_text(ziel))

    def test_manifest_ohne_skill_zips(self):
        text = (HIER.parent / "MANIFEST.sha256").read_text(encoding="utf-8")
        for zeile in text.splitlines():
            rel = zeile.partition(" ")[2].strip()
            self.assertFalse(rel.startswith("skills/") and rel.endswith(".zip"), rel)

    def test_zip_manifest_bytegleich(self):
        wurzel = HIER.parent.parent  # Paketwurzel
        with zipfile.ZipFile(wurzel / "skills" / "lead-scraper.zip") as zf:
            innen = zf.read("lead-scraper/MANIFEST.sha256")
        aussen = (wurzel / "lead-scraper" / "MANIFEST.sha256").read_bytes()
        self.assertEqual(innen, aussen)

    def test_kein_fremder_repo_name(self):
        nadel = "".join(["mainof", "rengar"]).encode("utf-8")  # join: kein Literal, kein Konstanten-Folding
        wurzel = HIER.parent.parent  # Paketwurzel
        funde = []
        for p in sorted(wurzel.rglob("*")):
            if ".git" in p.parts or not p.is_file() or p.is_symlink():
                continue
            if p.suffix == ".zip":
                with zipfile.ZipFile(p) as zf:
                    for name in zf.namelist():
                        if nadel in zf.read(name):
                            funde.append(f"{p.name}:{name}")
            elif nadel in p.read_bytes():
                funde.append(p.relative_to(wurzel).as_posix())
            if len(funde) > 10:
                break
        self.assertEqual(funde, [])


if __name__ == "__main__":
    unittest.main()

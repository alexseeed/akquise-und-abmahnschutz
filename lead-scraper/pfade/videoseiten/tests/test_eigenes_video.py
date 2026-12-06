"""Offline: self-rendered path (generator --eigenes-video, mail list, rendern.ergebnis_bereinigen)."""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HIER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIER / "werkzeuge"))


def lade(name: str, pfad: Path):
    spec = importlib.util.spec_from_file_location(name, pfad)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


versand = lade("versand_e", HIER / "werkzeuge" / "versandliste.py")
rendern = lade("rendern_e", HIER / "werkzeuge" / "rendern.py")

LEADS = [
    {"externe_id": "E1", "firma": "Alpha GmbH", "domain": "alpha.example", "website": "https://alpha.example",
     "anrede": "Frau", "vorname": "Anna", "nachname": "Alpha", "email": "anna@alpha.example",
     "quelle": "Impressum", "quelle_url": "https://alpha.example/impressum", "erfasst_am": "2026-12-01"},
    {"externe_id": "E2", "firma": "Beta KG", "domain": "beta.example", "website": "",
     "email": "info@beta.example", "quelle": "Impressum", "erfasst_am": "2026-12-01"},
    {"externe_id": "E3", "firma": "Gamma AG", "domain": "gamma.example", "website": "ftp://gamma.example",
     "email": "info@gamma.example", "quelle": "Impressum", "erfasst_am": "2026-12-01"},
]


def generator(tmp: Path, *extra: str) -> subprocess.CompletedProcess:
    leads = tmp / "leads.json"
    leads.write_text(json.dumps(LEADS, ensure_ascii=False), encoding="utf-8")
    return subprocess.run([sys.executable, str(HIER / "server" / "generator.py"), "--vorlage", str(HIER / "vorlage" / "index.html"),
                           "--leads", str(leads), "--ziel", str(tmp / "seiten"), "--basis", "https://angebot.kunde.example",
                           "--probe", *extra], capture_output=True, text=True)


class EigenesVideoTest(unittest.TestCase):
    def test_generator_und_versandliste(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            r = generator(tmp, "--eigenes-video")
            self.assertEqual(r.returncode, 0, r.stderr)
            ergebnis = json.loads((tmp / "seiten" / "ergebnis.json").read_text(encoding="utf-8"))
            self.assertEqual([s["externe_id"] for s in ergebnis["seiten"]], ["E1"])   # no or non-http website: no page
            self.assertEqual({f["externe_id"] for f in ergebnis["fehler"]}, {"E2", "E3"})
            seite = ergebnis["seiten"][0]
            self.assertEqual(seite["vorschaubild"], "vorschau.gif")

            auftrag = json.loads((tmp / "seiten" / "render_auftrag.json").read_text(encoding="utf-8"))
            self.assertEqual(auftrag, {"leads": [{"seiten_id": seite["seiten_id"], "externe_id": "E1",
                                                  "website": "https://alpha.example"}]})

            html = (tmp / "seiten" / "v" / seite["seiten_id"] / "index.html").read_text(encoding="utf-8")
            self.assertIn('"video_datei": "video.mp4"', html)
            self.assertIn('"video_vorschaubild": "poster.jpg"', html)
            vorlage = (HIER / "vorlage" / "index.html").read_text(encoding="utf-8")
            video_host = re.search(r"frame-src (https://[^;\"\s]+)", vorlage).group(1)
            self.assertNotIn(video_host, html)                       # the template's video host is gone
            self.assertNotIn('"video_url": "https', html)
            self.assertNotIn("anna@alpha.example", html)

            export = tmp / "liste.csv"
            with export.open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["Firmenname", "E-Mail", "Externe ID"])
                w.writerow(["Alpha GmbH", "anna@alpha.example", "E1"])
            with redirect_stdout(io.StringIO()):
                versand.cmd_links(argparse.Namespace(csv=str(export), ergebnis=str(tmp / "seiten" / "ergebnis.json"), aus=None))
            zeile = next(csv.DictReader((tmp / "liste_mit_landingpage.csv").read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))
            self.assertEqual(zeile["Vorschaubild"], seite["link"].rstrip("/") + "/vorschau.gif")

    def test_ohne_flag_kein_renderauftrag(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            r = generator(tmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse((tmp / "seiten" / "render_auftrag.json").exists())
            ergebnis = json.loads((tmp / "seiten" / "ergebnis.json").read_text(encoding="utf-8"))
            self.assertNotIn("vorschau.gif", json.dumps(ergebnis))

    def test_frame_src_ohne_fremden_player(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            vorlage = (HIER / "vorlage" / "index.html").read_text(encoding="utf-8")
            vorlage = re.sub(r"frame-src [^;]+;", "frame-src https://video.example;", vorlage, count=1)
            (tmp / "index.html").write_text(vorlage, encoding="utf-8")
            (tmp / "leads.json").write_text(json.dumps(LEADS[:1]), encoding="utf-8")
            r = subprocess.run([sys.executable, str(HIER / "server" / "generator.py"), "--vorlage", str(tmp / "index.html"),
                                "--leads", str(tmp / "leads.json"), "--ziel", str(tmp / "seiten"),
                                "--basis", "https://angebot.kunde.example", "--probe", "--eigenes-video"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            html = next((tmp / "seiten" / "v").glob("*/index.html")).read_text(encoding="utf-8")
            self.assertIn("frame-src 'none';", html)

    def test_ergebnis_bereinigen(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "ergebnis.json"
            pfad.write_text(json.dumps({"seiten": [
                {"seiten_id": "A" * 22, "externe_id": "1", "link": "x"},
                {"seiten_id": "B" * 22, "externe_id": "2", "link": "y"},
                {"seiten_id": "C" * 22, "externe_id": "3", "link": "z"},   # added after the render run
            ], "fehler": [{"externe_id": "9", "fehler": ["alt"]}]}), encoding="utf-8")
            raus = rendern.ergebnis_bereinigen(pfad, {"A" * 22}, {"B" * 22: "website_unreachable"})
            self.assertEqual(raus, 2)
            ergebnis = json.loads(pfad.read_text(encoding="utf-8"))
            self.assertEqual([s["externe_id"] for s in ergebnis["seiten"]], ["1"])
            fehler = {f["externe_id"]: f["fehler"][0] for f in ergebnis["fehler"]}
            self.assertEqual(set(fehler), {"9", "2", "3"})
            self.assertIn("nicht erreichbar", fehler["2"])
            self.assertIn("noch nicht gerendert", fehler["3"])

    def test_name_pruefen(self):
        self.assertEqual(rendern.name_pruefen("zahnaerzte-bayern"), "zahnaerzte-bayern")
        for schlecht in ("../x", "Gross", "a b", "-x", ""):
            with self.assertRaises(Exception):
                rendern.name_pruefen(schlecht)

    # AC-Abweichung: alte Seitenvorlage erkennen (Review-Auflage PR #14).
    def test_alte_vorlage_ohne_video_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            alt = (HIER / "vorlage" / "index.html").read_text(encoding="utf-8").replace("LEAD.video_datei", "LEAD.video_url")
            assert "LEAD.video_datei" not in alt
            (tmp / "index.html").write_text(alt, encoding="utf-8")
            (tmp / "leads.json").write_text(json.dumps(LEADS[:1]), encoding="utf-8")
            basis = [sys.executable, str(HIER / "server" / "generator.py"), "--vorlage", str(tmp / "index.html"),
                     "--leads", str(tmp / "leads.json"), "--ziel", str(tmp / "seiten"),
                     "--basis", "https://angebot.kunde.example", "--probe"]
            r = subprocess.run([*basis, "--eigenes-video"], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("älter", r.stderr)
            self.assertFalse((tmp / "seiten").exists())   # nichts geschrieben
            r = subprocess.run(basis, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)   # Weg Skael läuft mit alter Vorlage

    # AC-Abweichung: Abbruch bei voller Platte (Review-Auflage PR #14).
    def test_status_platte_voll(self):
        status = {"gesamt": 3, "fertig": 1, "offen": 2, "fehler": {}, "fertige": ["A" * 22],
                  "abbruch": "platte_voll"}
        kat = subprocess.CompletedProcess([], 0, json.dumps(status).encode(), b"")
        args = argparse.Namespace(vm=1000001, name="beispiel", ergebnis=None)
        with mock.patch.object(rendern, "verbinden", return_value="203.0.113.10"), \
                mock.patch.object(rendern, "lauf", return_value=kat), \
                mock.patch.object(rendern, "laeuft", return_value=(False, 0)):
            out = io.StringIO()
            with redirect_stdout(out):
                code = rendern.cmd_status(args)
        self.assertEqual(code, 1)
        self.assertIn("weniger als 3 GB frei", out.getvalue())
        self.assertIn("WAS TUN", out.getvalue())


if __name__ == "__main__":
    unittest.main()

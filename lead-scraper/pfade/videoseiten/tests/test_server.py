"""Offline test for server/server.py: webhook signatures with several secrets, objections, events, bad bodies."""
from __future__ import annotations

import hashlib
import hmac
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parents[1]


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.sid = "A" * 22
        seite = root / "seiten" / "v" / cls.sid
        seite.mkdir(parents=True)
        (seite / ".meta.json").write_text(json.dumps({"externe_id": "X1"}), encoding="utf-8")
        # AC-Abweichung: eigene Seiten für die Rechner-Begrenzung (Rate-Limit-Tests teilen den Server).
        cls.sid2, cls.sid3 = "C" * 22, "D" * 22
        for sid, ext in ((cls.sid2, "X2"), (cls.sid3, "X3")):
            p = root / "seiten" / "v" / sid
            p.mkdir(parents=True)
            (p / ".meta.json").write_text(json.dumps({"externe_id": ext}), encoding="utf-8")
        cls.daten = root / "daten"
        cls.port = freier_port()

        # local receiver standing in for the operator's webhook (n8n, Make ...)
        cls.empfangen = []
        empfangen = cls.empfangen

        class Empfaenger(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                empfangen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass

        cls.empfaenger = http.server.HTTPServer(("127.0.0.1", 0), Empfaenger)
        threading.Thread(target=cls.empfaenger.serve_forever, daemon=True).start()
        env = dict(os.environ, SEITEN_DIR=str(root / "seiten"), DATEN_DIR=str(cls.daten),
                   SKAEL_WEBHOOK_SECRET="eins, zwei", PORT=str(cls.port),
                   RECHNER_WEBHOOK_URL=f"http://127.0.0.1:{cls.empfaenger.server_address[1]}/hook")
        cls.proc = subprocess.Popen([sys.executable, str(HIER / "server" / "server.py")], env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", cls.port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(5)
        cls.empfaenger.shutdown()
        cls.tmp.cleanup()

    def post(self, pfad, body: bytes, headers=None) -> int:
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{pfad}", data=body, method="POST",
                                     headers=dict({"Content-Type": "application/json"}, **(headers or {})))
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def webhook(self, geheimnis: str) -> int:
        body = json.dumps({"event": "video.started", "prospect": {"token": "T", "custom_vars": {"externe_id": "X1"}},
                           "metadata": {"ip": "1.2.3.4"}}).encode()
        ts = str(int(time.time()))
        sig = hmac.new(geheimnis.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
        return self.post("/webhook/skael", body, {"X-SkaelReach-Signature": sig, "X-SkaelReach-Timestamp": ts})

    def test_mehrere_geheimnisse(self):
        self.assertEqual(self.webhook("eins"), 200)
        self.assertEqual(self.webhook("zwei"), 200)
        self.assertEqual(self.webhook("falsch"), 401)
        zeilen = (self.daten / "skael.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("1.2.3.4", zeilen)      # no IP stored

    def signiert(self, body: bytes) -> int:
        ts = str(int(time.time()))
        sig = hmac.new(b"eins", ts.encode() + b"." + body, hashlib.sha256).hexdigest()
        return self.post("/webhook/skael", body, {"X-SkaelReach-Signature": sig, "X-SkaelReach-Timestamp": ts})

    def test_kein_objekt_oder_kaputtes_json_gibt_400(self):
        self.assertEqual(self.signiert(b"[1, 2]"), 400)          # validly signed, but not an object
        self.assertEqual(self.signiert(b"{kaputt"), 400)         # validly signed, invalid JSON
        self.assertEqual(self.post("/api/m", b"[]"), 400)
        self.assertEqual(self.post("/api/m", b'"text"'), 400)
        self.assertEqual(self.post("/api/widerspruch", b"null"), 400)
        self.assertEqual(self.post("/api/m", json.dumps({"seiten_id": self.sid, "ereignis": ["x"]}).encode()), 204)
        self.assertEqual(self.webhook("eins"), 200)              # server still alive

    def test_messung_nur_bekannte_seiten_und_ereignisse(self):
        self.assertEqual(self.post("/api/m", json.dumps({"seiten_id": self.sid, "ereignis": "ohne_video"}).encode()), 204)
        self.assertEqual(self.post("/api/m", json.dumps({"seiten_id": "B" * 22, "ereignis": "video_geklickt"}).encode()), 204)
        self.assertEqual(self.post("/api/m", json.dumps({"seiten_id": self.sid, "ereignis": "boese"}).encode()), 204)
        zeilen = [json.loads(z) for z in (self.daten / "ereignisse.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertIn((self.sid, "ohne_video"), [(z["seiten_id"], z["ereignis"]) for z in zeilen])
        self.assertTrue(all(z["seiten_id"] == self.sid and z["ereignis"] != "boese" for z in zeilen))

    def test_video_75(self):
        self.assertEqual(self.post("/api/m", json.dumps({"seiten_id": self.sid, "ereignis": "video_75"}).encode()), 204)
        zeilen = [json.loads(z) for z in (self.daten / "ereignisse.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertIn("video_75", [z["ereignis"] for z in zeilen])

    def test_rechner_wird_weitergeleitet_aber_nicht_gespeichert(self):
        daten = {"umsatz": 120000, "email": "test@lead.example"}
        self.assertEqual(self.post("/api/rechner", json.dumps({"seiten_id": self.sid, "daten": daten}).encode()), 202)
        self.assertEqual(self.post("/api/rechner", json.dumps({"seiten_id": "B" * 22, "daten": daten}).encode()), 404)
        self.assertEqual(self.post("/api/rechner", json.dumps({"seiten_id": self.sid, "daten": [1]}).encode()), 400)
        # AC-Abweichung: nur eigene Einträge zählen (Rate-Limit-Tests teilen sich diesen Server).
        for _ in range(50):
            eigene = [e for e in self.empfangen if e.get("seiten_id") == self.sid]
            if eigene:
                break
            time.sleep(0.1)
        self.assertEqual(len(eigene), 1)
        eintrag = eigene[0]
        self.assertEqual((eintrag["art"], eintrag["seiten_id"], eintrag["externe_id"], eintrag["daten"]),
                         ("rechner", self.sid, "X1", daten))
        gespeichert = "".join(p.read_text(encoding="utf-8") for p in self.daten.glob("*.jsonl"))
        self.assertIn('"rechner"', gespeichert)
        self.assertNotIn("test@lead.example", gespeichert)     # content is only forwarded

    # AC-Abweichung: Rechner-Weiterleitung begrenzt (Review-Auflage PR #14).
    def test_rechner_body_ueber_4kb_gibt_413(self):
        self.assertEqual(self.post("/api/rechner", b"x" * 4097), 413)
        self.assertEqual(self.post("/api/rechner", b"x" * 4096), 400)   # Grenze gilt, JSON bleibt Pflicht
        self.assertEqual(self.post("/api/m", b"x" * 4097), 400)         # globale Grenze unverändert

    def test_rechner_hoechstens_zehn_je_stunde(self):
        body = json.dumps({"seiten_id": self.sid2, "daten": {"a": 1}}).encode()
        for i in range(10):
            self.assertEqual(self.post("/api/rechner", body), 202, f"Anfrage {i + 1}")
        self.assertEqual(self.post("/api/rechner", body), 429)
        fremd = json.dumps({"seiten_id": self.sid3, "daten": {"a": 1}}).encode()
        self.assertEqual(self.post("/api/rechner", fremd), 202)


if __name__ == "__main__":
    unittest.main()

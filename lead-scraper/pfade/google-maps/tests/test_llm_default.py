"""KI-Standard ist OpenAI; Skael-KI nur bei ausdrücklichem LLM_PROVIDER=skael.

Regressionstest zum 05.12.2026: Ohne LLM_PROVIDER (z. B. .env von vor dem
10.11.) liefen die KI-Schritte über Skael und scheiterten ohne llm:invoke.

    cd pfade/google-maps && python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scraper import clients  # noqa: E402
from scraper.clients import ApiError, OpenAIClient  # noqa: E402
from scraper.config import CONFIG, Config, ist_platzhalter  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _konfig_ohne_vorgaben(**env: str | None) -> Config:
    """Frische Config mit kontrollierter Umgebung (leere Werte = nicht gesetzt)."""
    with mock.patch.dict(os.environ):
        for name in ("LLM_PROVIDER", "MODEL_DEFAULT", "OPENAI_MODEL_DEFAULT"):
            os.environ.pop(name, None)
        for name, wert in env.items():
            if wert is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = wert
        return Config()


class LlmStandardTest(unittest.TestCase):
    def test_ohne_llm_provider_gilt_openai(self):
        self.assertEqual(_konfig_ohne_vorgaben().llm_provider, "openai")

    def test_leerer_llm_provider_gilt_openai(self):
        self.assertEqual(_konfig_ohne_vorgaben(LLM_PROVIDER="").llm_provider, "openai")

    def test_skael_bleibt_skael(self):
        self.assertEqual(_konfig_ohne_vorgaben(LLM_PROVIDER="skael").llm_provider, "skael")

    def test_modell_folgt_dem_standard(self):
        self.assertEqual(_konfig_ohne_vorgaben().model_default, "gpt-4o-mini")
        self.assertEqual(_konfig_ohne_vorgaben(LLM_PROVIDER="skael").model_default, "skael/fast")

    def test_openai_platzhalter_aus_vorlage_gilt_als_platzhalter(self):
        zeile = next(
            z for z in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
            if z.startswith("OPENAI_API_KEY="))
        wert = zeile.partition("=")[2].strip()
        self.assertTrue(wert, ".env.example setzt OPENAI_API_KEY")
        self.assertTrue(ist_platzhalter(wert), f"{wert!r} muss als Platzhalter gelten")

    def test_403_meldung_nennt_dashboard(self):
        with (mock.patch.object(CONFIG, "llm_provider", "skael"),
              mock.patch.object(clients, "_request", return_value=(403, {"error": {"code": "permission_denied"}}))):
            with self.assertRaises(ApiError) as ctx:
                OpenAIClient().complete("Antworte nur mit: ok")
        meldung = str(ctx.exception)
        self.assertIn("llm:invoke", meldung)
        self.assertIn("https://api.skael.de/organization/api-keys", meldung)
        self.assertIn("LLM_PROVIDER=openai", meldung)


if __name__ == "__main__":
    unittest.main()

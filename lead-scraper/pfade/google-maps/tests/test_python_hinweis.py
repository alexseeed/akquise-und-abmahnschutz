"""Hinweis bei zu altem Python nennt python.org statt brew.

    cd pfade/google-maps && python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scraper.cli import _check_python  # noqa: E402


class PythonHinweisTest(unittest.TestCase):
    def test_altes_python_nennt_python_org(self):
        with mock.patch.object(sys, "version_info", (3, 9, 6, "final", 0)):
            with self.assertRaises(SystemExit) as ctx:
                _check_python()
        meldung = str(ctx.exception)
        self.assertIn("python.org", meldung)
        self.assertNotIn("brew", meldung)


if __name__ == "__main__":
    unittest.main()

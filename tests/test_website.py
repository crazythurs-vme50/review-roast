"""Offline tests for the build of the online version."""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("website_build", ROOT / "website/build.py")
assert _spec is not None and _spec.loader is not None
website = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(website)


class WebsiteBuildTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        pyodide = Path(folder.name) / "pyodide"
        pyodide.mkdir()
        for name in website.PYODIDE_FILES:
            (pyodide / name).write_text("stand-in")
        self.site = Path(folder.name) / "site"
        website.build(self.site, "Toaster/review-roast", pyodide)

    def test_policy_allows_exactly_the_inline_code(self) -> None:
        page = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("__NONCE__", page)
        self.assertNotRegex(page, r"unsafe-inline|'unsafe-eval")
        self.assertIn('data-source="https://github.com/Toaster/review-roast"', page)
        self.assertIn('content="https://toaster.github.io/review-roast/preview.png"', page)
        for tag in ("script", "style"):
            (code,) = re.findall(rf"<{tag}>(.*?)</{tag}>", page, re.DOTALL)
            digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", page)

    def test_packed_python_answers_like_the_installed_package(self) -> None:
        code = """
import json, sys
from review_roast.page_api import answer_json
for path, body in json.load(sys.stdin):
    print(answer_json(path, json.dumps(body)))
"""
        review = {"text": "Run a user study before the rebuttal.", "index": 0, "lang": "zh"}
        calls = [
            ["/api/roast", review],
            ["/api/prompt", review],
            ["/api/roast", {}],
            ["/api/llm", {}],
        ]
        with tempfile.TemporaryDirectory() as elsewhere:
            # The browser unpacks the zip, so the rules file must be reachable as a real file.
            subprocess.run(
                [sys.executable, "-m", "zipfile", "-e", self.site / "review_roast.zip", elsewhere],
                check=True,
            )
            result = subprocess.run(
                [sys.executable, "-c", code],
                input=json.dumps(calls),
                cwd=elsewhere,
                capture_output=True,
                text=True,
                check=True,
            )
        roast, prompt, missing_text, unknown = map(json.loads, result.stdout.splitlines())
        card = roast["reply"]["reviews"][0]["zh"]["card"]
        self.assertEqual(card["archetype"]["title"], "顶会许愿池大师")
        self.assertIn("Simplified Chinese", prompt["reply"]["prompt"])
        self.assertEqual(
            (missing_text["ok"], missing_text["reply"]["error"]), (False, "bad_request")
        )
        self.assertEqual((unknown["ok"], unknown["reply"]["error"]), (False, "not_found"))


if __name__ == "__main__":
    unittest.main()

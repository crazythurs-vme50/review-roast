"""Offline tests for the local web UI server and its privacy and access boundaries."""

from __future__ import annotations

import contextlib
import http.client
import io
import json
import re
import threading
import unittest
from typing import Any
from unittest import mock

from review_roast import web
from review_roast.cli import run
from review_roast.copy_catalog import RULE_COPY
from review_roast.llm_client import LlmError, LlmTarget
from review_roast.models import ARCHETYPE_IDS, ARCHETYPE_RULES
from review_roast.page_api import build_roast, load_examples

REVIEW = "SECRET_TOAST_MARKER appears here.\nRun a user study before the rebuttal.\n"


class WebServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = web.WebServer(0)
        thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(
        self, method: str, path: str, body: str | None = None, headers: dict[str, str] | None = None
    ) -> tuple[http.client.HTTPResponse, str]:
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        return response, response.read().decode("utf-8")

    def post(self, path: str, payload: Any, **headers: str) -> tuple[int, dict[str, Any]]:
        merged = {"Content-Type": "application/json", **headers}
        response, body = self.request("POST", path, json.dumps(payload), merged)
        return response.status, json.loads(body)

    def test_index_allows_only_its_own_inline_code(self) -> None:
        first, page = self.request("GET", "/")
        second, _ = self.request("GET", "/")
        self.assertEqual(first.status, 200)
        policy = first.getheader("Content-Security-Policy", "")
        nonce = re.search(r"script-src 'nonce-([^']+)'", policy)
        assert nonce is not None
        self.assertEqual(page.count(f'nonce="{nonce[1]}"'), 2)
        self.assertNotIn("__NONCE__", page)
        self.assertNotIn("unsafe-inline", policy)
        self.assertNotEqual(policy, second.getheader("Content-Security-Policy"))

    def test_page_loads_nothing_external_and_never_builds_markup_from_strings(self) -> None:
        _, page = self.request("GET", "/")
        self.assertNotRegex(page, r"""(?:src|href)=["']https?:|@import|url\(""")
        self.assertNotRegex(page, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write")

    def test_page_has_no_raw_line_separators(self) -> None:
        # A literal U+2028 or U+2029 inside a regex literal is a JavaScript syntax error.
        _, page = self.request("GET", "/")
        self.assertNotRegex(page, "[\\x00-\\x08\\x0b-\\x1f\\x80-\\x9f\\u2028\\u2029]")

    def test_server_listens_on_loopback_only(self) -> None:
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_roast_returns_both_languages_without_excerpts(self) -> None:
        status, data = self.post("/api/roast", {"text": REVIEW})
        self.assertEqual(status, 200)
        (review,) = data["reviews"]
        self.assertEqual(review["en"]["card"]["archetype"]["title"], "Wishlist Wizard")
        self.assertEqual(review["zh"]["card"]["archetype"]["title"], "顶会许愿池大师")
        self.assertEqual(review["en"]["card"]["badges"][0]["lines"], [2])
        self.assertEqual(review["en"]["share"]["title"], "Wishlist Wizard")
        self.assertIn("Wishlist Wizard", review["en"]["share_text"])
        self.assertNotIn("SECRET_TOAST_MARKER", json.dumps(data))
        self.assertNotIn("Run a user study", json.dumps(data))

    def test_blank_text_returns_no_reviews(self) -> None:
        status, data = self.post("/api/roast", {"text": " \n"})
        self.assertEqual((status, data["reviews"]), (200, []))
        self.assertIn("No reviews found", data["ui"]["en"]["no_reviews"])

    def test_page_starts_with_examples_and_every_type(self) -> None:
        _, body = self.request("GET", "/api/start")
        data = json.loads(body)
        self.assertEqual(len(data["examples"]), 7)
        _, page = self.request("GET", "/")
        for lang in ("en", "zh"):
            types = data["types"][lang]
            self.assertEqual(
                {entry["id"] for entry in types}, {*ARCHETYPE_IDS, "conflict", "shared"}
            )
            for entry in types:
                self.assertTrue(entry["title"] and entry["about"] and entry["quip"])
                self.assertIn(f'id="m-{entry["id"]}"', page)
        self.assertEqual(
            {rule for rules in ARCHETYPE_RULES.values() for rule in rules}, set(RULE_COPY["en"])
        )

    def test_prompt_is_built_for_the_requested_review(self) -> None:
        bundle = "Review #A\n=====\nThe toast is fine.\n\nReview #B\n=====\nThe crumb baseline is missing here.\n"
        status, data = self.post("/api/prompt", {"text": bundle, "index": 1, "lang": "zh"})
        self.assertEqual(status, 200)
        self.assertIn("crumb baseline", data["prompt"])
        self.assertNotIn("toast is fine", data["prompt"])
        self.assertIn("Chinese", data["prompt"])

    def test_pasted_reply_is_checked_and_added(self) -> None:
        finding = {
            "rule": "trust_me",
            "evidence": [{"line": 2, "quote": "run a user study"}],
            "note": "No reason given.",
        }
        request = {"text": REVIEW, "index": 0}
        reply = json.dumps({"findings": [finding], "quip": "Because."})
        status, data = self.post("/api/overlay", {**request, "reply": f"```json\n{reply}\n```"})
        self.assertEqual((status, data["added"], data["dropped"]), (200, 1, 0))
        self.assertEqual(data["review"]["en"]["card"]["quip"], "Because.")
        self.assertEqual(data["review"]["zh"]["card"]["badges"][-1]["badge"], "懂的都懂")
        self.assertNotIn("SECRET_TOAST_MARKER", json.dumps(data))

        finding["evidence"][0]["quote"] = "run a marathon"
        reply = json.dumps({"findings": [finding], "quip": "Because."})
        status, data = self.post("/api/overlay", {**request, "reply": reply})
        self.assertEqual((status, data["added"], data["dropped"]), (200, 0, 1))
        status, data = self.post("/api/overlay", {**request, "reply": "I like it."})
        self.assertEqual((status, data["error"]), (400, "bad_reply"))

    def test_every_armor_layer_has_an_inside_in_both_languages(self) -> None:
        _, page = self.request("GET", "/")
        counts = []
        for name in ("ARMOR", "LINING"):
            block = page.split(f"const {name} = {{", 1)[1].split("\n};", 1)[0]
            counts += [part.count('\n    "') for part in block.split("\n  zh: [")]
        self.assertEqual(len(set(counts)), 1, counts)

    def test_llm_button_needs_a_configured_target(self) -> None:
        _, body = self.request("GET", "/api/start")
        self.assertIsNone(json.loads(body)["llm"])
        status, _ = self.post("/api/llm", {"text": REVIEW, "index": 0, "lang": "en"})
        self.assertEqual(status, 404)

    def test_llm_call_uses_the_target_and_never_exposes_the_key(self) -> None:
        self.server.llm = LlmTarget(
            "https://llm.example/v1", "llm.example", "toast-1", "SECRET_KEY"
        )
        finding = {
            "rule": "trust_me",
            "evidence": [{"line": 2, "quote": "run a user study"}],
            "note": "No reason given.",
        }
        caller = mock.Mock(return_value=json.dumps({"findings": [finding], "quip": "Because."}))
        self.server.llm_caller = caller
        _, body = self.request("GET", "/api/start")
        self.assertEqual(json.loads(body)["llm"], {"host": "llm.example", "model": "toast-1"})
        self.assertNotIn("SECRET_KEY", body)

        request = {"text": REVIEW, "index": 0, "lang": "en"}
        status, data = self.post("/api/llm", request)
        self.assertEqual((status, data["added"]), (200, 1))
        self.assertEqual(data["review"]["en"]["card"]["quip"], "Because.")
        self.assertNotIn("SECRET_KEY", json.dumps(data))
        self.assertEqual(caller.call_args.args[1], self.server.llm)
        self.assertIn("user study", caller.call_args.args[0])

        self.assertEqual(self.post("/api/llm", {**request, "lang": "fr"})[0], 400)
        self.assertEqual(self.post("/api/llm", request, Origin="https://evil.example")[0], 403)
        self.assertEqual(caller.call_count, 1)
        caller.return_value = "I like it."
        self.assertEqual(self.post("/api/llm", request)[1]["error"], "llm_bad_reply")
        caller.side_effect = LlmError("auth", "HTTP 401")
        status, data = self.post("/api/llm", request)
        self.assertEqual((status, data), (502, {"error": "llm_auth", "detail": "HTTP 401"}))

        caller.side_effect = KeyError("SECRET_KEY")
        with mock.patch("sys.stderr", io.StringIO()) as log:
            status, data = self.post("/api/llm", request)
        self.assertEqual((status, data), (500, {"error": "internal"}))
        self.assertNotIn("SECRET_KEY", log.getvalue())

    def test_invalid_payloads_are_rejected(self) -> None:
        cases: list[tuple[str, Any]] = [
            ("/api/roast", []),
            ("/api/roast", {}),
            ("/api/roast", {"text": 5}),
            ("/api/prompt", {"text": REVIEW, "index": -1, "lang": "en"}),
            ("/api/prompt", {"text": REVIEW, "index": 9, "lang": "en"}),
            ("/api/prompt", {"text": REVIEW, "index": 0, "lang": "fr"}),
            ("/api/overlay", {"text": REVIEW, "index": 0}),
            ("/api/overlay", {"text": REVIEW, "index": 9, "reply": "{}"}),
        ]
        for path, payload in cases:
            with self.subTest(path=path, payload=payload):
                status, data = self.post(path, payload)
                self.assertEqual((status, data["error"]), (400, "bad_request"))

    def test_foreign_host_or_origin_is_refused(self) -> None:
        port = self.server.server_port
        for headers in (
            {"Host": f"evil.example:{port}"},
            {"Origin": "https://evil.example"},
            {"Origin": "null"},
        ):
            with self.subTest(headers=headers):
                self.assertEqual(self.post("/api/roast", {"text": REVIEW}, **headers)[0], 403)
        own_origin = {"Host": f"localhost:{port}", "Origin": f"http://localhost:{port}"}
        self.assertEqual(self.post("/api/roast", {"text": REVIEW}, **own_origin)[0], 200)

    def test_form_content_type_is_refused(self) -> None:
        response, _ = self.request("POST", "/api/roast", "{}", {"Content-Type": "text/plain"})
        self.assertEqual(response.status, 415)

    def test_oversized_body_is_refused_before_reading(self) -> None:
        headers = {
            "Content-Type": "application/json",
            "Content-Length": str(web.MAX_BODY_BYTES + 1),
        }
        response, body = self.request("POST", "/api/roast", "", headers)
        self.assertEqual((response.status, json.loads(body)["error"]), (413, "too_large"))

    def test_unknown_paths_return_404(self) -> None:
        self.assertEqual(self.request("GET", "/../pyproject.toml")[0].status, 404)
        self.assertEqual(self.post("/api/other", {})[0], 404)

    def test_requests_are_not_logged(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.post("/api/roast", {"text": REVIEW})
        self.assertEqual(stderr.getvalue(), "")


class ExampleTests(unittest.TestCase):
    def test_every_example_gets_findings_in_both_languages(self) -> None:
        self.assertEqual(len(load_examples()), 7)
        for example in load_examples():
            with self.subTest(example=example["id"]):
                self.assertEqual(set(example["label"]), {"en", "zh"})
                data = build_roast({"text": example["text"]})
                self.assertTrue(
                    data["panels"] or all(r["en"]["card"]["badges"] for r in data["reviews"])
                )

    def test_web_card_matches_cli_json(self) -> None:
        stdout = io.StringIO()
        run(["--format", "json"], stdin=io.StringIO(REVIEW), stdout=stdout, stderr=io.StringIO())
        data = build_roast({"text": REVIEW})
        self.assertEqual(
            json.loads(stdout.getvalue())["reviews"], [data["reviews"][0]["en"]["card"]]
        )


class LaunchTests(unittest.TestCase):
    def test_busy_port_returns_2_with_a_hint(self) -> None:
        with web.WebServer(0) as busy, contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(web.main(["--port", str(busy.server_port), "--no-open"]), 2)
        self.assertIn("--port", stderr.getvalue())

    def test_no_open_does_not_launch_a_browser(self) -> None:
        with (
            mock.patch.object(web.WebServer, "serve_forever", side_effect=KeyboardInterrupt),
            mock.patch.object(web.webbrowser, "open") as browser,
            contextlib.redirect_stdout(io.StringIO()) as stdout,
        ):
            self.assertEqual(web.main(["--port", "0", "--no-open"]), 0)
        browser.assert_not_called()
        self.assertIn("http://127.0.0.1:", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()

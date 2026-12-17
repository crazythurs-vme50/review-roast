"""Provider selection and every way a model call can fail, against a real local server."""

from __future__ import annotations

import json
import os
import socket
import threading
import time
import unittest
import urllib.error
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from unittest import mock

from review_roast import llm_client
from review_roast.llm_client import (
    ERROR_MESSAGES,
    PROVIDERS,
    LlmError,
    LlmTarget,
    call_llm,
    resolve_llm_target,
)

GOOD = {"choices": [{"finish_reason": "stop", "message": {"content": "toast"}}]}


class ResolveTargetTests(unittest.TestCase):
    def resolve(self, env: dict[str, str], **kwargs: Any) -> LlmTarget:
        with mock.patch.dict(os.environ, env, clear=True):
            return resolve_llm_target(**kwargs)

    def test_each_provider_has_an_address_a_model_and_its_own_key(self) -> None:
        env = {p.key_variable: f"{name}-key" for name, p in PROVIDERS.items() if p.key_variable}
        env["REVIEW_ROAST_API_KEY"] = "other-key"
        for name, provider in PROVIDERS.items():
            with self.subTest(provider=name):
                target = self.resolve(env, provider=name, model=provider.model or "toast-1")
                self.assertTrue(target.url.startswith(provider.base_url))
                expected = f"{name}-key" if provider.key_variable else None
                self.assertEqual(target.api_key, expected)
                self.assertNotIn("-key", repr(target))

    def test_default_is_openai(self) -> None:
        target = self.resolve({"OPENAI_API_KEY": "k"})
        self.assertEqual((target.host, target.model), ("api.openai.com", "gpt-6-luna"))

    def test_a_key_is_never_sent_to_another_provider(self) -> None:
        env = {"OPENAI_API_KEY": "k"}
        for kwargs in (
            {"provider": "gemini"},
            {"api_base": "https://llm.example/v1", "model": "m"},
            {"api_base": "https://localhost.evil.example/v1", "model": "m"},
        ):
            with self.subTest(**kwargs), self.assertRaisesRegex(RuntimeError, "Missing API key"):
                self.resolve(env, **kwargs)
        with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
            self.resolve({"REVIEW_ROAST_API_KEY": "k"}, provider="gemini")
        local = self.resolve(env, api_base="http://localhost:11434/v1", model="m")
        self.assertIsNone(local.api_key)

    def test_custom_address(self) -> None:
        env = {"REVIEW_ROAST_API_KEY": "mine", "DEEPSEEK_API_KEY": "theirs"}
        target = self.resolve(env, api_base="https://api.deepseek.com")
        self.assertEqual((target.api_key, target.model), ("mine", "deepseek-flash"))
        with self.assertRaisesRegex(RuntimeError, "--model"):
            self.resolve(env, api_base="https://llm.example/v1")

    def test_bad_settings_are_explained(self) -> None:
        key = {"REVIEW_ROAST_API_KEY": "k", "OPENAI_API_KEY": "k"}
        for base in (
            "http://llm.example/v1",
            "http://192.168.1.5:1/v1",
            "ftp://a",
            "https://[b",
            "x",
        ):
            with self.subTest(base=base), self.assertRaises(RuntimeError):
                self.resolve(key, api_base=base, model="m")
        with self.assertRaises(RuntimeError):
            self.resolve(key, provider="openai", api_base="https://llm.example/v1")
        with self.assertRaises(RuntimeError) as caught:
            self.resolve({"OPENAI_API_KEY": "SECRET\nSECRET"})
        self.assertNotIn("SECRET", str(caught.exception))
        self.assertEqual(self.resolve({"OPENAI_API_KEY": "k\n"}).api_key, "k")


class CallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.replies: list[Callable[[BaseHTTPRequestHandler], None]] = []
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.requests.append({"headers": dict(self.headers), "body": body})
                test.replies[min(len(test.requests), len(test.replies)) - 1](self)

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        url = f"http://127.0.0.1:{self.server.server_port}/v1/chat/completions"
        self.target = LlmTarget(url, "127.0.0.1", "toast-1", "SECRET_KEY")
        sleeper = mock.patch.object(llm_client.time, "sleep")
        self.sleep = sleeper.start()
        self.addCleanup(sleeper.stop)

    @staticmethod
    def reply(payload: Any, status: int = 200, **headers: str) -> Callable[..., None]:
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()

        def send(handler: BaseHTTPRequestHandler) -> None:
            handler.send_response(status)
            for name, value in headers.items():
                handler.send_header(name.replace("_", "-"), value)
            handler.send_header("Content-Length", str(len(data)))
            handler.end_headers()
            handler.wfile.write(data)

        return send

    def error_from(self, *replies: Callable[..., None], timeout: float = 30) -> LlmError:
        self.requests.clear()
        self.replies = list(replies)
        with self.assertRaises(LlmError) as caught:
            call_llm("hi", self.target, timeout=timeout)
        self.assertNotIn("SECRET_KEY", str(caught.exception))
        return caught.exception

    def test_success(self) -> None:
        self.replies = [self.reply(GOOD)]
        self.assertEqual(call_llm("hi", self.target), "toast")
        (request,) = self.requests
        self.assertEqual(request["headers"]["Authorization"], "Bearer SECRET_KEY")
        self.assertTrue(request["headers"]["User-Agent"].startswith("review-roast/"))
        self.assertEqual(request["body"]["model"], "toast-1")
        self.assertIn("max_tokens", request["body"])

    def test_provider_errors_are_told_apart(self) -> None:
        def error(message: str, code: str = "") -> dict[str, Any]:
            return {"error": {"message": message, "code": code}}

        cases: list[tuple[int, Any, str]] = [
            (401, error("bad key SECR****"), "auth"),
            (400, [error("Please pass a valid API key")], "auth"),  # Gemini
            (403, error("Country not supported"), "denied"),
            (402, error("Insufficient Balance"), "no_credit"),
            (429, error("Check your plan", "insufficient_quota"), "no_credit"),
            (400, error("Your credit balance is too low"), "no_credit"),
            (404, error("No such model"), "no_model"),
            (400, error("Too many tokens", "context_length_exceeded"), "too_long"),
            (400, error("Odd field SECRET_KEY"), "failed"),
            (504, b"<html>gateway</html>", "timeout"),
            (302, b"", "failed"),
        ]
        for status, payload, code in cases:
            with self.subTest(status=status, code=code):
                exc = self.error_from(self.reply(payload, status, Location="https://evil.example/"))
                self.assertEqual(exc.code, code)
                self.assertIn(str(status), exc.detail)
                self.assertEqual(len(self.requests), 1)
                if code in {"auth", "denied"}:
                    self.assertEqual(exc.detail, f"HTTP {status}")

    def test_short_outages_are_retried(self) -> None:
        def hang_up(handler: BaseHTTPRequestHandler) -> None:
            handler.connection.shutdown(socket.SHUT_RDWR)

        self.replies = [self.reply({}, 429, Retry_After="3"), hang_up, self.reply(GOOD)]
        self.assertEqual(call_llm("hi", self.target), "toast")
        self.assertEqual([call.args[0] for call in self.sleep.call_args_list], [3, 2])

        self.assertEqual(self.error_from(self.reply({}, 503)).code, "unavailable")
        self.assertEqual(len(self.requests), llm_client.MAX_ATTEMPTS)
        self.assertEqual(self.error_from(hang_up).code, "network")

    def test_a_long_wait_is_not_waited_for(self) -> None:
        self.assertEqual(
            self.error_from(self.reply({}, 429, Retry_After="3600")).code, "rate_limit"
        )
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(self.error_from(self.reply({}, 503), timeout=0.5).code, "unavailable")
        self.sleep.assert_not_called()

    def test_silence_and_slow_drips_time_out(self) -> None:
        done = threading.Event()
        self.addCleanup(done.set)

        def silence(handler: BaseHTTPRequestHandler) -> None:
            done.wait(5)

        def drip(handler: BaseHTTPRequestHandler) -> None:
            handler.send_response(200)
            handler.end_headers()
            while not done.wait(0.05):
                try:
                    handler.wfile.write(b" ")
                except OSError:
                    return

        for reply in (silence, drip):
            with self.subTest(reply=reply.__name__):
                start = time.monotonic()
                self.assertEqual(self.error_from(reply, timeout=0.3).code, "timeout")
                self.assertLess(time.monotonic() - start, 2)
                self.assertEqual(len(self.requests), 1)

    def test_unusable_answers(self) -> None:
        def choice(content: Any, reason: str = "stop", **extra: Any) -> dict[str, Any]:
            return {
                "choices": [{"finish_reason": reason, "message": {"content": content, **extra}}]
            }

        cases: list[tuple[Any, str]] = [
            (b"", "bad_reply"),
            (b"<html>captive portal</html>", "bad_reply"),
            ([], "bad_reply"),
            ({"choices": []}, "bad_reply"),
            ({"choices": [{"message": None}]}, "bad_reply"),
            (choice(None), "bad_reply"),
            (choice("  "), "bad_reply"),
            (choice("", "length"), "truncated"),
            (choice("", "content_filter"), "refused"),
            (choice(None, refusal="No."), "refused"),
            ({"error": {"message": "upstream SECRET_KEY failed"}}, "failed"),
            ({"choices": [{"error": {"message": "upstream failed"}}]}, "failed"),
        ]
        for payload, code in cases:
            with self.subTest(payload=payload):
                self.assertEqual(self.error_from(self.reply(payload)).code, code)
        with mock.patch.object(llm_client, "MAX_REPLY_BYTES", 10):
            self.assertEqual(self.error_from(self.reply(GOOD)).code, "bad_reply")

    def test_no_server(self) -> None:
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        self.target = LlmTarget(f"http://127.0.0.1:{port}/v1", "127.0.0.1", "m", None)
        self.assertEqual(self.error_from().code, "network")

    def test_local_models_bypass_the_system_proxy(self) -> None:
        self.replies = [self.reply(GOOD)]
        with mock.patch.dict(os.environ, {"http_proxy": "http://127.0.0.1:9"}, clear=True):
            self.assertEqual(call_llm("hi", self.target), "toast")

    def test_openai_gets_its_own_token_limit_name(self) -> None:
        sent: list[dict[str, Any]] = []

        def refuse(_opener: Any, request: Any, timeout: float) -> None:
            sent.append(json.loads(request.data))
            raise urllib.error.URLError("offline")

        target = LlmTarget("https://api.openai.com/v1", "api.openai.com", "m", "k")
        with (
            mock.patch("urllib.request.OpenerDirector.open", refuse),
            self.assertRaises(LlmError),
        ):
            call_llm("hi", target)
        self.assertIn("max_completion_tokens", sent[0])
        self.assertNotIn("max_tokens", sent[0])


class MessageTests(unittest.TestCase):
    def test_the_page_explains_every_error_in_both_languages(self) -> None:
        page = (llm_client.__file__).replace("llm_client.py", "static/index.html")
        with open(page, encoding="utf-8") as file:
            text = file.read()
        for code in ERROR_MESSAGES:
            self.assertEqual(text.count(f"      llm_{code}: "), 2, code)


if __name__ == "__main__":
    unittest.main()

"""Local web UI: a loopback-only stdlib server around the offline checkup."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
import threading
import webbrowser
from collections.abc import Callable, Sequence
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .llm import run_llm_overlay
from .llm_client import LlmError, LlmTarget, call_llm
from .page_api import (
    LlmRules,
    RequestError,
    answer,
    overlay_reply,
    pick_lang,
    pick_review,
    start_data,
)

LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY_BYTES = 1024 * 1024

_INDEX = Path(__file__).with_name("static") / "index.html"


def ask_llm(payload: dict[str, Any], server: WebServer) -> dict[str, Any]:
    """Send one review to the configured LLM and return the card with the answer added."""
    target = server.llm
    if target is None:
        raise RequestError(HTTPStatus.NOT_FOUND, "not_found")
    lang = pick_lang(payload)
    block, report = pick_review(payload)
    try:
        overlay = run_llm_overlay(
            block,
            report,
            target,
            lang=lang,
            caller=server.llm_caller,
            rules=server.llm_rules,
        )
    except LlmError as exc:
        raise RequestError(HTTPStatus.BAD_GATEWAY, f"llm_{exc.code}", exc.detail) from exc
    if overlay.malformed:
        raise RequestError(HTTPStatus.BAD_GATEWAY, "llm_bad_reply")
    return overlay_reply(report, overlay)


class WebServer(ThreadingHTTPServer):
    """Threaded server bound to loopback, with its collaborators injectable for tests."""

    daemon_threads = True

    def __init__(
        self,
        port: int,
        *,
        llm: LlmTarget | None = None,
        llm_caller: Callable[[str, LlmTarget], str] = call_llm,
        llm_rules: LlmRules | None = None,
    ) -> None:
        super().__init__((LOOPBACK, port), _Handler)
        self.llm = llm
        self.llm_caller = llm_caller
        self.llm_rules = llm_rules
        self.allowed_hosts = {f"{name}:{self.server_port}" for name in (LOOPBACK, "localhost")}

    @property
    def url(self) -> str:
        return f"http://{LOOPBACK}:{self.server_port}/"


class _Handler(BaseHTTPRequestHandler):
    server: WebServer  # ty: ignore[incompatible-mutable-override]
    timeout = 30

    def do_GET(self) -> None:
        self._respond(self._get)

    def do_POST(self) -> None:
        self._respond(self._post)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep request details out of the terminal."""

    def _respond(self, action: Callable[[], None]) -> None:
        try:
            self._check_caller()
            action()
        except RequestError as exc:
            # The body may be unread, so this connection cannot be reused.
            self.close_connection = True
            self._send_json({"error": exc.code, "detail": exc.detail}, exc.status)
        except ConnectionError:
            self.close_connection = True  # The browser left, for example after a reload.
        except Exception as exc:
            # Only the type, because the message could quote the review.
            sys.stderr.write(f"Error: unexpected {type(exc).__name__} in {self.path}\n")
            self.close_connection = True
            self._send_json({"error": "internal"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _check_caller(self) -> None:
        # Without these checks any open web page could drive this server (DNS rebinding, CSRF).
        origin = self.headers.get("Origin")
        allowed = self.server.allowed_hosts
        if self.headers.get("Host") not in allowed or (
            origin is not None and origin not in {f"http://{host}" for host in allowed}
        ):
            raise RequestError(HTTPStatus.FORBIDDEN, "forbidden")

    def _get(self) -> None:
        path = self.path.partition("?")[0]
        if path == "/":
            self._send_index()
        elif path == "/api/start":
            llm = self.server.llm
            self._send_json(
                {
                    **start_data(),
                    "llm": {"host": llm.host, "model": llm.model} if llm else None,
                }
            )
        else:
            raise RequestError(HTTPStatus.NOT_FOUND, "not_found")

    def _post(self) -> None:
        payload = self._read_json()
        if self.path == "/api/llm":
            reply = ask_llm(payload, self.server)
        else:
            reply = answer(self.path, payload, self.server.llm_rules)
        self._send_json(reply)

    def _read_json(self) -> dict[str, Any]:
        if self.headers.get_content_type() != "application/json":
            raise RequestError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "bad_request")
        length = self.headers.get("Content-Length", "")
        if not (length.isascii() and length.isdigit()):
            raise RequestError(HTTPStatus.LENGTH_REQUIRED, "bad_request")
        if int(length) > MAX_BODY_BYTES:
            raise RequestError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "too_large")
        try:
            payload = json.loads(self.rfile.read(int(length)))
        except ValueError as exc:
            raise RequestError(HTTPStatus.BAD_REQUEST, "bad_request") from exc
        if not isinstance(payload, dict):
            raise RequestError(HTTPStatus.BAD_REQUEST, "bad_request")
        return payload

    def _send_index(self) -> None:
        nonce = secrets.token_urlsafe(16)
        page = _INDEX.read_text(encoding="utf-8").replace("__NONCE__", nonce)
        policy = (
            f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
            "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'"
        )
        self._send(page.encode(), "text/html; charset=utf-8", HTTPStatus.OK, policy)

    def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(json.dumps(payload).encode(), "application/json", status, "default-src 'none'")

    def _send(self, body: bytes, content_type: str, status: HTTPStatus, policy: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", policy)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def serve_web(
    port: int = DEFAULT_PORT,
    open_browser: bool = True,
    llm: LlmTarget | None = None,
    llm_rules: LlmRules | None = None,
) -> int:
    """Serve the web UI on loopback until interrupted and return a process exit code."""
    try:
        server = WebServer(port, llm=llm, llm_rules=llm_rules)
    except (OSError, OverflowError) as exc:
        sys.stderr.write(f"Error: cannot listen on port {port}: {exc}. Try another --port.\n")
        return 2
    with server:
        print(f"review-roast is running at {server.url} (press Ctrl-C to stop)", flush=True)
        if llm:
            print(f"The LLM button sends a review to {llm.host} ({llm.model}).", flush=True)
        if open_browser:
            # Console browsers block until they exit, so keep them off the serving thread.
            threading.Thread(target=webbrowser.open, args=(server.url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the web UI as `python -m review_roast.web`."""
    parser = argparse.ArgumentParser(
        prog="python -m review_roast.web", description="Open the local review-roast web UI."
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help="Local port, or 0 to pick a free one (default: %(default)s).",
    )
    parser.add_argument("--no-open", action="store_true", help="Do not open a browser.")
    args = parser.parse_args(argv)
    return serve_web(args.port, open_browser=not args.no_open)


if __name__ == "__main__":
    raise SystemExit(main())

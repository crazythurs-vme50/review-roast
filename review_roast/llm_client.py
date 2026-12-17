"""Send one prompt to an OpenAI-compatible API, with explainable errors and no dependencies."""

from __future__ import annotations

import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from . import __version__

DEFAULT_PROVIDER = "openai"
DEFAULT_TIMEOUT = 180.0  # seconds for the whole call, retries included
DEFAULT_MAX_TOKENS = 8_000  # Reasoning models spend most of this before they answer.
MAX_ATTEMPTS = 3
MAX_RETRY_WAIT = 20.0  # seconds; with a longer wait it is better to tell the user
MAX_REPLY_BYTES = 4 * 1024 * 1024


@dataclass(frozen=True)
class Provider:
    """Connection defaults of one LLM provider."""

    base_url: str
    key_variable: str | None = None
    model: str | None = None


PROVIDERS: Mapping[str, Provider] = {
    "openai": Provider("https://api.openai.com/v1", "OPENAI_API_KEY", "gpt-6-luna"),
    "anthropic": Provider("https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", "claude-haiku-5-5"),
    "gemini": Provider(
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "GEMINI_API_KEY",
        "gemini-3.5-flash-lite",
    ),
    "deepseek": Provider("https://api.deepseek.com", "DEEPSEEK_API_KEY", "deepseek-flash"),
    "openrouter": Provider(
        "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "openai/gpt-6-luna"
    ),
    "ollama": Provider("http://localhost:11434/v1"),
}

ERROR_MESSAGES: Mapping[str, str] = {
    "auth": "The provider rejected the API key.",
    "denied": "The provider denied access. The key may lack permission, or the region is not supported.",
    "no_credit": "The account has no credit or quota left.",
    "no_model": "The provider does not know this model or address. Check --model and --api-base.",
    "rate_limit": "The provider is limiting requests. Wait a little and try again.",
    "too_long": "The review is too long for this model.",
    "unavailable": "The provider is overloaded or down. Try again later.",
    "timeout": "The model took too long to answer.",
    "network": "Could not reach the provider. Check the connection, proxy and address.",
    "truncated": "The model ran out of output tokens before it finished.",
    "refused": "The model declined to answer.",
    "bad_reply": "The provider sent an answer that could not be read.",
    "failed": "The provider rejected the request.",
}
_RETRIED = frozenset({"rate_limit", "unavailable", "network"})
# The next review would fail in the same way.
_PERMANENT = frozenset({"auth", "denied", "no_credit", "no_model"})


class LlmError(RuntimeError):
    """A failed call. `code` is a key of `ERROR_MESSAGES`, so the page can translate it."""

    def __init__(self, code: str, detail: str = "", retry_after: float | None = None) -> None:
        message = ERROR_MESSAGES[code]
        super().__init__(f"{message} ({detail})" if detail else message)
        self.code = code
        self.detail = detail
        self.retry_after = retry_after

    @property
    def permanent(self) -> bool:
        return self.code in _PERMANENT


@dataclass(frozen=True)
class LlmTarget:
    """Where one LLM call goes."""

    url: str
    host: str
    model: str
    api_key: str | None = field(repr=False)


def _is_loopback(host: str) -> bool:
    return host in {"localhost", "127.0.0.1", "::1"}


def _host(url: str) -> str:
    try:
        return (urllib.parse.urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def resolve_llm_target(
    *,
    provider: str | None = None,
    api_base: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> LlmTarget:
    """Decide the endpoint, model and key of the LLM calls.

    A named provider only ever gets its own key. A custom address gets REVIEW_ROAST_API_KEY, or
    the provider's own key if the address belongs to a known provider.

    Args:
        provider: A key of `PROVIDERS`. Defaults to OpenAI unless an address is configured.
        api_base: Base URL of any other OpenAI-compatible API.
        model: Model name. Defaults to the provider's preset.
        api_key: Key to use instead of the one in the environment.

    Raises:
        RuntimeError: If the address is unsafe, or the model or key is missing or malformed.
    """
    if provider and api_base:
        raise RuntimeError("Use either --provider or --api-base, not both.")
    if not provider:
        api_base = (
            api_base or os.environ.get("REVIEW_ROAST_API_BASE") or os.environ.get("OPENAI_BASE_URL")
        )
    if api_base:
        host = _host(api_base)
        preset = next((p for p in PROVIDERS.values() if _host(p.base_url) == host), Provider(""))
        variables = ["REVIEW_ROAST_API_KEY"]
        if preset.key_variable:
            variables.append(preset.key_variable)
        base = api_base.rstrip("/")
    else:
        preset = PROVIDERS[provider or DEFAULT_PROVIDER]
        variables = [preset.key_variable] if preset.key_variable else []
        base = preset.base_url
        host = _host(base)

    scheme = base.partition("://")[0].lower()
    if scheme not in {"http", "https"} or not host:
        raise RuntimeError(f"Invalid API base URL: {base}")
    if scheme == "http" and not _is_loopback(host):
        raise RuntimeError(f"Refusing to send a review to '{host}' without encryption. Use https.")

    model = model or os.environ.get("REVIEW_ROAST_MODEL")
    if not model and (
        preset is PROVIDERS["openai"]
        or (api_base and api_base == os.environ.get("OPENAI_BASE_URL"))
    ):
        model = os.environ.get("OPENAI_MODEL")
    model = model or preset.model
    if not model:
        raise RuntimeError(f"There is no default model for '{host}'. Choose one with --model NAME.")

    key = api_key or next((os.environ[name] for name in variables if os.environ.get(name)), "")
    key = key.strip()
    if not key and not _is_loopback(host):
        raise RuntimeError(
            f"Missing API key for '{host}'. Set {variables[-1]}, choose another --provider, "
            "or use --emit-prompt, which needs no key."
        )
    # http.client would put a malformed key into its error message.
    if not re.fullmatch(r"[!-~]*", key):
        raise RuntimeError(f"The API key for '{host}' contains spaces or unusual characters.")

    endpoint = "/chat/completions"
    url = base if base.endswith(endpoint) else base + endpoint
    return LlmTarget(url, host, model, key or None)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, which could carry the key and the review to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise LlmError("failed", f"refused a redirect, HTTP {code}")


def _one_line(text: str, secret: str | None) -> str:
    if secret:
        text = text.replace(secret, "***")
    text = re.sub(r"\s+", " ", "".join(c if c.isprintable() else " " for c in text)).strip()
    return text if len(text) <= 180 else text[:177] + "..."


def _error_text(payload: Any) -> str:
    """Return the provider's message from the error shapes in use, or an empty string."""
    if isinstance(payload, list) and payload:  # Gemini wraps its errors in a list.
        payload = payload[0]
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict):
        return " ".join(str(error[key]) for key in ("message", "code") if error.get(key))
    return error if isinstance(error, str) else ""


def _http_error(exc: urllib.error.HTTPError, secret: str | None) -> LlmError:
    try:
        text = _error_text(json.loads(exc.read(64 * 1024)))
    except (OSError, http.client.HTTPException, ValueError):
        text = ""
    status, lowered = exc.code, text.lower()
    retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
    wait = float(retry_after) if re.fullmatch(r"\d{1,6}(\.\d+)?", retry_after) else None

    # Providers may echo part of a rejected key, so these never show the provider's message.
    if status == 401 or (status == 400 and "api key" in lowered):
        return LlmError("auth", f"HTTP {status}")
    if status == 403:
        return LlmError("denied", f"HTTP {status}")

    detail = f"HTTP {status}"
    if text:
        detail += f": {_one_line(text, secret)}"
    if status == 402 or "insufficient_quota" in lowered or "credit balance" in lowered:
        return LlmError("no_credit", detail)
    if status == 413 or "context_length" in lowered or "context length" in lowered:
        return LlmError("too_long", detail)
    if status == 404:
        return LlmError("no_model", detail)
    if status in {408, 504}:
        return LlmError("timeout", detail)
    if status == 429:
        return LlmError("rate_limit", detail, wait)
    return LlmError("unavailable" if status >= 500 else "failed", detail, wait)


def _fetch(request: urllib.request.Request, target: LlmTarget, deadline: float) -> bytes:
    """Return the body of one HTTP answer, or raise `LlmError`."""
    handlers: list[urllib.request.BaseHandler] = [_NoRedirectHandler()]
    if _is_loopback(target.host):
        # A system proxy would take the review off this computer.
        handlers.append(urllib.request.ProxyHandler({}))
    opener = urllib.request.build_opener(*handlers)
    body = bytearray()
    try:
        with opener.open(request, timeout=max(deadline - time.monotonic(), 0.1)) as response:
            # The socket timeout restarts with every byte, so a slow drip needs its own check.
            while chunk := response.read1(64 * 1024):
                body += chunk
                if time.monotonic() > deadline:
                    raise LlmError("timeout")
                if len(body) > MAX_REPLY_BYTES:
                    raise LlmError("bad_reply", "too large")
    except urllib.error.HTTPError as exc:
        with exc:
            raise _http_error(exc, target.api_key) from exc
    except TimeoutError as exc:
        raise LlmError("timeout") from exc
    except (OSError, http.client.HTTPException, UnicodeError) as exc:
        reason = getattr(exc, "reason", None) or exc
        if isinstance(reason, TimeoutError):
            raise LlmError("timeout") from exc
        detail = _one_line(str(reason) or type(reason).__name__, target.api_key)
        raise LlmError("network", detail) from exc
    return bytes(body)


def _answer_text(body: bytes, secret: str | None) -> str:
    """Return the model's text from a chat-completions answer."""
    try:
        payload = json.loads(body)
    except ValueError as exc:
        raise LlmError("bad_reply", "not JSON") from exc
    choices = payload.get("choices") if isinstance(payload, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices else None
    # Some gateways report a failure with HTTP 200.
    if problem := _error_text(payload) or _error_text(choice):
        raise LlmError("failed", _one_line(problem, secret))
    message = choice.get("message") if isinstance(choice, dict) else None
    if not isinstance(choice, dict) or not isinstance(message, dict):
        raise LlmError("bad_reply", "no message")
    if choice.get("finish_reason") == "length":
        raise LlmError("truncated")
    if choice.get("finish_reason") == "content_filter" or message.get("refusal"):
        raise LlmError("refused")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise LlmError("bad_reply", "empty answer")
    return content


def call_llm(
    prompt: str,
    target: LlmTarget,
    *,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: float = DEFAULT_TIMEOUT,
) -> str:
    """Send one prompt and return the model's text.

    Short outages and rate limits are retried while the time allows it. Timeouts are not, because
    the provider may already have charged for the answer.

    Raises:
        LlmError: If there is no usable answer.
    """
    # Newer OpenAI models reject max_tokens, other servers may only know that name.
    is_openai = target.host == _host(PROVIDERS["openai"].base_url)
    body = {
        "model": target.model,
        "messages": [{"role": "user", "content": prompt}],
        "max_completion_tokens" if is_openai else "max_tokens": max_tokens,
    }
    headers = {"Content-Type": "application/json", "User-Agent": f"review-roast/{__version__}"}
    if target.api_key:
        headers["Authorization"] = f"Bearer {target.api_key}"
    request = urllib.request.Request(
        target.url, data=json.dumps(body).encode(), headers=headers, method="POST"
    )

    deadline = time.monotonic() + timeout
    attempt = 1
    while True:
        try:
            return _answer_text(_fetch(request, target, deadline), target.api_key)
        except LlmError as exc:
            wait = 2.0 ** (attempt - 1) if exc.retry_after is None else exc.retry_after
            if (
                exc.code not in _RETRIED
                or attempt == MAX_ATTEMPTS
                or wait > MAX_RETRY_WAIT
                or time.monotonic() + wait >= deadline
            ):
                raise
        time.sleep(wait)
        attempt += 1

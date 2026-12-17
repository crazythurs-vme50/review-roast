"""What the web page can ask for, without any network code.

The local server and the online version share this module. Online it runs inside the browser.
"""

from __future__ import annotations

import json
from http import HTTPStatus
from pathlib import Path
from typing import Any

from .conflicts import compare_reviews
from .copy_catalog import SUPPORTED_LANGS, get_ui
from .llm import LlmOverlay, LlmRule, build_roast_prompt, number_lines, parse_llm_response
from .models import ReviewBlock, ReviewReport
from .parser import parse_reviews
from .render import (
    panel_cards,
    panel_to_dict,
    render_share_text,
    report_to_dict,
    reviewer_types,
    share_card,
    share_panel,
)
from .rules import analyze_review, is_chinese, vary_quips

_EXAMPLES_DIR = Path(__file__).with_name("examples")
_EXAMPLE_LABELS: dict[str, dict[str, str]] = {
    "toaster_panel": {"en": "Feuding toaster panel", "zh": "为烤面包机吵架"},
    "rooster_panel": {"en": "Clockwork rooster", "zh": "发条公鸡"},
    "dishwasher_panel": {"en": "Polite dishwasher", "zh": "客气的洗碗机"},
    "wishlist_wizard": {"en": "Biscuit-tin scheduler", "zh": "饼干罐调度器"},
    "hotcrp_bundle": {"en": "Preheated mugs", "zh": "预热马克杯"},
    "easychair_bundle": {"en": "Sheet-folding robot", "zh": "叠床单机器人"},
    "next_paper": {"en": "Missing-sock theorem", "zh": "失踪袜子定理"},
}
LlmRules = dict[str, LlmRule]


class RequestError(Exception):
    """A request the page can explain to the user through a stable error code."""

    def __init__(self, status: HTTPStatus, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.status = status
        self.code = code
        self.detail = detail


def load_examples(directory: Path = _EXAMPLES_DIR) -> list[dict[str, Any]]:
    """Return the synthetic examples in display order."""
    return [
        {"id": name, "label": label, "text": path.read_text(encoding="utf-8")}
        for name, label in _EXAMPLE_LABELS.items()
        if (path := directory / f"{name}.txt").is_file()
    ]


def start_data() -> dict[str, Any]:
    """Return what the page needs before the first review: the examples and the card types."""
    return {
        "examples": load_examples(),
        "types": {lang: reviewer_types(lang) for lang in SUPPORTED_LANGS},
    }


def _share(share: dict[str, Any], lang: str) -> dict[str, Any]:
    return {"share": share, "share_text": render_share_text(share, lang=lang)}


def _card(report: ReviewReport, llm: LlmOverlay | None = None) -> dict[str, Any]:
    return {
        lang: {
            "card": report_to_dict(report, lang=lang, llm=llm),
            **_share(share_card(report, lang=lang, llm=llm), lang),
        }
        for lang in SUPPORTED_LANGS
    }


def _analyze(payload: dict[str, Any]) -> tuple[list[ReviewBlock], list[ReviewReport]]:
    text = payload.get("text")
    if not isinstance(text, str):
        raise RequestError(HTTPStatus.BAD_REQUEST, "bad_request", "Missing text.")
    blocks = parse_reviews(text)
    return blocks, vary_quips(blocks, [analyze_review(block) for block in blocks])


def build_roast(payload: dict[str, Any]) -> dict[str, Any]:
    """Analyze a request and return excerpt-free cards in every supported language."""
    blocks, reports = _analyze(payload)
    comparison = compare_reviews(blocks)
    panels = {lang: panel_cards(comparison, lang) for lang in SUPPORTED_LANGS}
    return {
        "chinese": is_chinese(payload["text"]),
        "ui": {lang: get_ui(lang) for lang in SUPPORTED_LANGS},
        "panels": [
            {
                lang: {"card": panel_to_dict(card), **_share(share_panel(card), lang)}
                for lang, card in zip(SUPPORTED_LANGS, cards, strict=False)
            }
            for cards in zip(*panels.values(), strict=False)
        ],
        "reviews": [_card(report) for report in reports],
    }


def pick_lang(payload: dict[str, Any]) -> str:
    """Return the requested language or refuse the request."""
    lang = payload.get("lang")
    if lang not in SUPPORTED_LANGS:
        raise RequestError(HTTPStatus.BAD_REQUEST, "bad_request", "Invalid lang.")
    return lang


def pick_review(payload: dict[str, Any]) -> tuple[ReviewBlock, ReviewReport]:
    """Return the review that the request points at, with its report."""
    index = payload.get("index")
    blocks, reports = _analyze(payload)
    if type(index) is not int or not 0 <= index < len(blocks):
        raise RequestError(HTTPStatus.BAD_REQUEST, "bad_request", "No such review.")
    return blocks[index], reports[index]


def build_prompt(payload: dict[str, Any], rules: LlmRules | None = None) -> dict[str, Any]:
    """Return the LLM prompt for one review. It contains the review text."""
    lang = pick_lang(payload)
    block, report = pick_review(payload)
    return {"prompt": build_roast_prompt(block, report, lang=lang, rules=rules)[0]}


def overlay_reply(report: ReviewReport, overlay: LlmOverlay) -> dict[str, Any]:
    """Return the card with the checked LLM findings on it."""
    return {
        "added": len(overlay.findings),
        "dropped": overlay.dropped,
        "review": _card(report, overlay),
    }


def build_overlay(payload: dict[str, Any], rules: LlmRules | None = None) -> dict[str, Any]:
    """Check an LLM answer that the user pasted back and return the card with it added."""
    reply = payload.get("reply")
    if not isinstance(reply, str):
        raise RequestError(HTTPStatus.BAD_REQUEST, "bad_request", "Missing reply.")
    block, report = pick_review(payload)
    overlay = parse_llm_response(reply, number_lines(block), rules)
    if overlay.malformed:
        raise RequestError(HTTPStatus.BAD_REQUEST, "bad_reply")
    return overlay_reply(report, overlay)


def answer(path: str, payload: dict[str, Any], rules: LlmRules | None = None) -> dict[str, Any]:
    """Answer one request of the page.

    Raises:
        RequestError: If the path is unknown or the request cannot be answered.
    """
    if path == "/api/roast":
        return build_roast(payload)
    if path == "/api/prompt":
        return build_prompt(payload, rules)
    if path == "/api/overlay":
        return build_overlay(payload, rules)
    raise RequestError(HTTPStatus.NOT_FOUND, "not_found")


def answer_json(path: str, body: str) -> str:
    """Answer one request of the online page as JSON with `ok` and `reply`. Never raises."""
    try:
        return json.dumps({"ok": True, "reply": answer(path, json.loads(body))})
    except RequestError as exc:
        reply = {"error": exc.code, "detail": exc.detail}
    except Exception:
        reply = {"error": "internal"}
    return json.dumps({"ok": False, "reply": reply})

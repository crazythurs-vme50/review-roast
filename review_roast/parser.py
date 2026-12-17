"""Split review exports without exposing source identifiers or guessing score scales."""

from __future__ import annotations

import re
from collections.abc import Iterator

from .models import ReviewBlock

_HOT = re.compile(r"Review\s+#([\w-]+)", re.IGNORECASE)
_EASY = re.compile(r"-{3,}\s*REVIEW\s+(\d+)\s*-{3,}", re.IGNORECASE)
_STOP = re.compile(r"(?:(?:Rebuttal|Main) Response by Author\b|Comment\s+@\S).*", re.IGNORECASE)
_SEPARATOR = re.compile(r"[-=]{3,}")
_TEXT = re.compile(r"-{3,}\s*TEXT\s*:\s*", re.IGNORECASE)

# Only these canonical strings may cross the default output boundary.
_VERDICTS = {
    "strong accept",
    "accept",
    "weak accept",
    "borderline accept",
    "borderline",
    "neutral",
    "borderline reject",
    "weak reject",
    "reject",
    "strong reject",
}
_RATINGS = {
    "excellent",
    "very good",
    "good",
    "strong",
    "high",
    "fair",
    "average",
    "adequate",
    "moderate",
    "incremental",
    "weak",
    "low",
    "poor",
    "very poor",
}
_OVERALL = {
    "overall",
    "overall merit",
    "overall evaluation",
    "overall score",
    "recommendation",
    "verdict",
    "rating",
    "score",
    "decision",
}
_CRITERIA = {
    "rigor",
    "rigour",
    "novelty",
    "originality",
    "clarity",
    "soundness",
    "technical soundness",
    "significance",
    "reproducibility",
    "presentation",
}
_EXPORT_META = {
    "submission",
    "title",
    "authors",
    "author",
    "reviewer",
    "reviewer expertise",
    "confidence",
}
_NUMBER = re.compile(r"^[+-]?\d+(?:\.\d+)?(?:\s*[/]\s*\d+)?\s*[.):-]?\s*")
_HOT_RUBRIC = _OVERALL | _CRITERIA | {"reviewer expertise", "confidence"}


def _score_label(value: str) -> str:
    return _NUMBER.sub("", value).strip("() ").lower().removesuffix(" paper")


def _hotcrp_fields(lines: list[str], start: int, end: int) -> Iterator[tuple[int, int, str, str]]:
    """Yield underlined fields within the body, bounded by the current review."""
    for heading in range(start, end - 2):
        name = lines[heading].strip().removesuffix(":").lower()
        if name not in _HOT_RUBRIC or not _SEPARATOR.fullmatch(lines[heading + 1].strip()):
            continue
        pos = heading + 2
        while pos < end and not lines[pos].strip():
            pos += 1
        if pos == end:
            return
        value = lines[pos].strip()
        label = _score_label(value)
        # A heading like "Clarity" can introduce ordinary prose, even a numbered list.
        if name in _EXPORT_META:
            if label not in {"expert", "knowledgeable", "familiar", "outsider"} | _RATINGS:
                continue
        elif label not in (_VERDICTS if name in _OVERALL else _RATINGS):
            continue
        yield heading, pos, name, label.capitalize()


def _block(lines: list[str], start: int, end: int, fmt: str, ordinal: int) -> ReviewBlock | None:
    """Read prefix fields and embedded HotCRP sections without shifting source lines."""
    criteria: dict[str, str] = {}
    criterion_lines: dict[str, int] = {}
    verdict = None
    i = start
    # EasyChair exports can have arbitrary metadata before the explicit TEXT boundary.
    marker_line = None
    if fmt == "easychair":
        marker_line = next((n for n in range(start, end) if _TEXT.match(lines[n].strip())), None)
    while i < end:
        line = lines[i].strip()
        if not line or _SEPARATOR.fullmatch(line):
            i += 1
            continue
        if i == marker_line:
            lines[i] = _TEXT.sub("", line, count=1)
            if not lines[i]:
                i += 1
            break
        field, _, value = line.lstrip("- ").partition(":")
        name = field.strip().lower()
        metadata = fmt == "hotcrp" and name in _EXPORT_META
        if not metadata and name not in _OVERALL and name not in _CRITERIA:
            if marker_line is not None:
                i += 1
                continue
            break

        # HotCRP can put the score below an underlined heading.
        j = i
        value = value.strip()
        if not value:
            j += 1
            while j < end and (not lines[j].strip() or _SEPARATOR.fullmatch(lines[j].strip())):
                j += 1
            if j == end:
                break
            value = lines[j].strip()
        label = _score_label(value)
        if name in _OVERALL and label in _VERDICTS:
            verdict = label.capitalize()
        elif name in _CRITERIA and label in _RATINGS:
            key = name.replace("rigour", "rigor").capitalize()
            criteria[key] = label.capitalize()
            criterion_lines[key] = j + 1
        elif marker_line is not None or (fmt != "plain" and name in _OVERALL and j == i):
            i += 1
            continue
        elif not _NUMBER.match(value) and not (metadata and j == i):
            break  # A prose heading such as "Clarity: the proof is hard to follow."
        i = j + 1

    if fmt == "hotcrp":
        for heading, pos, name, rating in _hotcrp_fields(lines, i, end):
            if name in _OVERALL:
                verdict = rating
            elif name in _CRITERIA:
                key = name.replace("rigour", "rigor").capitalize()
                criteria[key] = rating
                criterion_lines[key] = pos + 1
            # Keep a blank line per removed row so both rules and prompts cite the source.
            lines[heading : pos + 1] = [""] * (pos + 1 - heading)

    body = "\n".join(lines[i:end])
    if not body.strip() and not criteria and not verdict:
        return None
    return ReviewBlock(f"Review #{ordinal}", fmt, verdict, criteria, body, i + 1, criterion_lines)


def _looks_quoted(lines: list[str], header: int) -> bool:
    """Require supporting structure for a lone HotCRP header embedded in prose."""
    if not any(line.strip() for line in lines[:header]):
        return False
    for raw in lines[header + 1 :]:
        line = raw.strip()
        if _SEPARATOR.fullmatch(line) or _STOP.fullmatch(line):
            return False
        if line.partition(":")[0].lower() in _OVERALL:
            return False
    return True


def parse_reviews(text: str) -> list[ReviewBlock]:
    """Parse a single review or a bundle with distinct, standalone review headers."""
    lines = text.lstrip("\ufeff").splitlines()
    headers: list[tuple[int, str, str]] = []
    for i, raw in enumerate(lines):
        line = raw.strip()
        if match := _HOT.fullmatch(line):
            headers.append((i, "hotcrp", match[1]))
        elif match := _EASY.fullmatch(line):
            headers.append((i, "easychair", match[1]))

    # A repeated identifier or mixed delimiters can be a quotation inside prose.
    lone_reference = (
        len(headers) == 1 and headers[0][1] == "hotcrp" and _looks_quoted(lines, headers[0][0])
    )
    if (
        not headers
        or lone_reference
        or len({h[1] for h in headers}) != 1
        or len({h[2] for h in headers}) != len(headers)
    ):
        block = _block(lines, 0, len(lines), "plain", 1)
        return [block] if block else []

    blocks = []
    ends = [h[0] for h in headers[1:]] + [len(lines)]
    for (header, fmt, _), end in zip(headers, ends, strict=False):
        start = header + 1
        if fmt == "hotcrp":
            for i in range(start, end):
                if _STOP.fullmatch(lines[i].strip()):
                    end = i
                    break
        block = _block(lines, start, end, fmt, len(blocks) + 1)
        if block:
            blocks.append(block)
    return blocks

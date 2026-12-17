"""Locate the named sections of a review body."""

from __future__ import annotations

import re

_UNDERLINE = re.compile(r"[-=]{3,}")
_MARKED = re.compile(r"#{1,6}\s+(.+)|-{3,}\s*(\w.*?)\s*-{3,}|\*\*([^*]+)\*\*:?")
_BULLET = re.compile(r"(?:[-*+•]|\d+[.)])\s")
_KNOWN = re.compile(
    r"(?:(?:paper |overall )?summary|strengths?(?: and weaknesses)?|weakness(?:es)?|limitations?|"
    r"reasons? to (?:accept|reject)|rebuttal|overall assessment|"
    r"(?:(?:detailed|minor|major|other|additional|general) )?(?:comments?|questions?)"
    r"(?: (?:for|to) .{1,40})?)",
    re.IGNORECASE,
)
_MAX_HEADING_WORDS = 8


def _heading(lines: list[str], index: int) -> str | None:
    line = lines[index].strip()
    if not line or _UNDERLINE.fullmatch(line):
        return None
    if marked := _MARKED.fullmatch(line):
        return next(group for group in marked.groups() if group)
    if index + 1 < len(lines) and _UNDERLINE.fullmatch(lines[index + 1].strip()):
        return line
    if _BULLET.match(line) or len(line.split()) > _MAX_HEADING_WORDS:
        return None
    return line if line.endswith(":") or _KNOWN.fullmatch(line) else None


def section_names(text: str) -> list[str]:
    """Return the normalized heading in force on each line, or "" before the first one."""
    lines = text.splitlines()
    names = []
    current = ""
    for index in range(len(lines)):
        if heading := _heading(lines, index):
            current = " ".join(heading.casefold().split()).strip(" :*")
        names.append(current)
    return names

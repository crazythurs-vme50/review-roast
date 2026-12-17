"""Compare reviews of the same paper: where they clash and what they all point at."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import NamedTuple

from .models import (
    CONFLICT_AXES,
    Comparison,
    Conflict,
    ReviewBlock,
    SharedTarget,
    Stance,
)
from .rules import HIGH_RATINGS, LOW_RATINGS, sentences
from .sections import section_names

_VERDICT_LEVEL = {
    "Strong accept": 3,
    "Accept": 2,
    "Weak accept": 1,
    "Borderline accept": 1,
    "Borderline reject": -1,
    "Weak reject": -1,
    "Reject": -2,
    "Strong reject": -3,
}
# Weak accept against weak reject is an ordinary panel, not a fight. Accept against weak reject is
# worth a line next to other contradictions, but not a card of its own.
_MIN_VERDICT_GAP = 3
_MIN_LONE_VERDICT_GAP = 4

_AXIS_CRITERIA = {
    "soundness": ("Rigor", "Soundness", "Technical soundness"),
    "novelty": ("Novelty", "Originality"),
    "clarity": ("Clarity", "Presentation"),
    "significance": ("Significance",),
}

_BE = r"(?:is|are|was|were|seems?|appears?|looks?|remains?)(?: to be)?"
_ADVERB = r"(?:(?:\w+ly|very|quite|rather|somewhat|too|also|both|well[- ]designed and) ){0,2}"
_WORK = r"(?:paper|work|submission|manuscript|study|approach|method|technique|idea|framework)"
_REASONING = (
    r"(?:paper|work|approach|method(?:ology)?|technique|framework|design|proofs?|theorems?|"
    r"theory|formali[sz]ation|analysis|argument|derivation|rigou?r|soundness)"
)
_STUDY = (
    r"(?:(?:experimental |empirical )?(?:evaluation|validation)|experiments?|"
    r"experimental (?:design|results|setup)|empirical (?:results|study))"
)
_THOROUGH = r"(?:thorough|comprehensive|extensive|convincing|solid|rigorous|careful|thoughtful)"
_THIN = (
    r"(?:limited|insufficient|unconvincing|inadequate|weak|thin|flawed|unfair|questionable|"
    r"superficial|narrow)"
)
_NEW_THING = (
    r"(?:contributions?|approach|method|technique|idea|framework|connection|perspective|"
    r"combination|formulation|benchmark|concept|problem|setting)"
)
# A gap that may not cross a negation, so "the paper is not well written" is never praise.
_GAP = r"(?:(?!\b(?:not|never|nor|neither|no)\b)[^.,;:]){0,60}"
_PROSE = r"(?:paper|manuscript|submission|writing|presentation|exposition|draft)"
_BULLET = r"^(?:[-+*•]\s*|\d+[.)]\s*)?"


def _compile(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# Each judgment must sit next to its own subject. Papers about "sound proofs" or "incorrect labels"
# use the same words for their topic, so bare keywords are not evidence of an opinion.
_PRAISE = {
    "soundness": _compile(
        r"\b(?:technically|theoretically|mathematically|methodologically) (?:sound|solid|correct)\b"
        rf"|\b(?:{_REASONING}|this|it) {_BE} {_ADVERB}(?:sound|rigorous|solid)\b(?! to\b)"
        rf"|\b(?:proofs?|theorems?|derivation|analysis) {_BE} {_ADVERB}correct\b"
    ),
    "novelty": _compile(
        rf"\b(?:{_WORK}|contributions?|{_NEW_THING}) {_BE} {_ADVERB}"
        r"(?:novel|original|innovative)\b"
        r"|\b(?:a|an|its|very|highly|and|interesting) (?:conceptually |technically |truly )?"
        rf"(?:novel|original|innovative) (?:and \w+ )?(?:\w+ )?{_NEW_THING}\b"
        r"|\b(?:high|strong|clear|substantial) (?:technical )?(?:novelty|originality)\b"
    ),
    "evaluation": _compile(
        rf"\b{_THOROUGH}(?:,? and \w+| \w+)? {_STUDY}\b"
        rf"|\b{_STUDY} {_BE} {_ADVERB}{_THOROUGH}\b"
    ),
    "clarity": _compile(
        rf"\b{_PROSE}\b{_GAP}\b(?:well[- ](?:written|organi[sz]ed)|clearly written|readable|"
        r"easy to (?:follow|read|understand))\b"
        rf"|\b(?:writing|presentation|exposition) {_BE} {_ADVERB}(?:clear|excellent|polished)\b"
        rf"|{_BULLET}(?:well[- ]written|clearly written|easy to follow)\b"
    ),
    "significance": _compile(
        r"\b(?:important|timely|significant|relevant)(?:,? and \w+)? "
        r"(?:problem|topic|question|contribution)\b"
        rf"|\b(?:{_WORK}|problem|topic) {_BE} {_ADVERB}(?:important|timely|well[- ]motivated)\b"
        r"|\ba well[- ]motivated\b"
    ),
}
_CRITICISM = {
    "soundness": _compile(
        rf"\b(?:{_BE}|technically|theoretically|mathematically|methodologically) "
        rf"{_ADVERB}unsound\b"
        rf"|\b{_REASONING} {_BE} {_ADVERB}(?:not (?:\w+ )?(?:sound|correct|rigorous)|flawed|"
        r"incorrect|wrong|invalid)\b"
        r"|\b(?:fundamental|serious|major|critical|fatal) "
        r"(?:(?:technical|logical|mathematical|methodological) )?(?:flaws?|errors?|"
        r"soundness (?:issues?|concerns?|problems?))\b"
        r"|\b(?:lacks?|insufficient|limited|lack of) (?:\w+ )?rigou?r\b"
    ),
    "novelty": _compile(
        r"\b(?:limited|low|minimal|little|insufficient|weak|marginal|lacks?|lack of|no) "
        r"(?:(?:real|clear|substantial|sufficient|technical|methodological|theoretical|"
        r"conceptual|scientific) ){0,2}(?:novelty|originality)\b"
        rf"|\b(?:novelty|originality)\b{_GAP}\b{_BE} {_ADVERB}"
        r"(?:limited|low|minimal|weak|incremental|marginal|questionable)\b"
        rf"|\b(?:{_WORK}|contributions?) {_BE} {_ADVERB}"
        r"(?:incremental(?! (?:learning|computation))|"
        r"not (?:(?:very|particularly|sufficiently|really) )?(?:novel|new|original))\b"
    ),
    "evaluation": _compile(
        rf"\b{_THIN}(?:,? and \w+| \w+)? {_STUDY}\b"
        rf"|\b{_STUDY} {_BE} {_ADVERB}(?:{_THIN}|"
        r"not (?:\w+ )?(?:convincing|sufficient|thorough|comprehensive|fair|strong|adequate))\b"
    ),
    "clarity": _compile(
        rf"\b{_PROSE}\b{_GAP}\b(?:poorly (?:written|organi[sz]ed)|"
        r"(?:hard|difficult) to (?:follow|read|understand)|confusing)\b"
        rf"|\b{_PROSE} {_BE} {_ADVERB}(?:unclear|poor|"
        r"not (?:\w+ )?(?:clear|well[- ]written|easy to (?:follow|read|understand)))\b"
        rf"|{_BULLET}(?:poorly written|(?:hard|difficult) to follow)\b"
    ),
    "significance": _compile(
        r"\b(?:limited|low|little|unclear|questionable) (?:practical )?"
        r"(?:impact|significance|relevance|applicability|motivation)\b"
        rf"|\b(?:{_WORK}|problem|topic|motivation) {_BE} {_ADVERB}"
        r"(?:unimportant|irrelevant|poorly motivated|not (?:\w+ )?(?:important|well[- ]motivated))\b"
    ),
}
# A wish, a condition or a quoted claim is not the reviewer's own judgment.
_NOT_AN_OPINION = re.compile(
    r"\b(?:if|whether|unless|not|never|no|nor|without|hardly|isn't|aren't|don't|doesn't|more|"
    r"would|could|should|might|may|must|claims?|claimed|argues?|determine|verify)\b[^,.;]{0,40}$",
    re.IGNORECASE,
)
# Praise for one section or one example says little about the paper.
_PARTIAL = re.compile(r"\b(?:sections?|§|appendix|examples?|figures?|tables?)\b", re.IGNORECASE)
_LUKEWARM = re.compile(r"\b(?:somewhat|partially|partly|marginally|moderately)\b", re.IGNORECASE)
_PAPER_SUMMARY = re.compile(r"(?:paper )?summary(?: of (?:the )?(?:paper|submission))?")


_TARGET = re.compile(
    r"\b(theorem|lemma|corollary|proposition|definition|algorithm)[\s~]+(\d+(?:\.\d+)*)\b",
    re.IGNORECASE,
)


class _Evidence(NamedTuple):
    line: int
    excerpt: str


def _statements(block: ReviewBlock, axis: str) -> tuple[list[_Evidence], list[_Evidence]]:
    sections = section_names(block.text)
    sides: tuple[list[_Evidence], list[_Evidence]] = ([], [])
    for number, sentence in sentences(block):
        prose = sentence.replace("\n", " ").replace("*", " ")
        if prose.rstrip().endswith("?") or _PARTIAL.search(prose):
            continue
        for side, patterns in zip(sides, (_PRAISE, _CRITICISM), strict=False):
            for match in patterns[axis].finditer(prose):
                if _NOT_AN_OPINION.search(prose[: match.start()]):
                    continue
                if patterns is _PRAISE and _LUKEWARM.search(match[0]):
                    continue
                line = number + sentence.count("\n", 0, match.start())
                # A paper summary repeats what the authors say about themselves.
                if not _PAPER_SUMMARY.fullmatch(sections[line - block.line_offset]):
                    side.append(_Evidence(line, " ".join(match[0].split())))
    return sides


def _stance(block: ReviewBlock, axis: str) -> tuple[bool, Stance] | None:
    """Return whether the review is positive on this topic, or None if mixed or silent."""
    for criterion in _AXIS_CRITERIA.get(axis, ()):
        score = block.criteria.get(criterion, "")
        if score in HIGH_RATINGS or score in LOW_RATINGS:
            line = block.criterion_lines.get(criterion)
            lines = (line,) if line else ()
            return score in HIGH_RATINGS, Stance(block.review_id, lines, f"{criterion}: {score}")
    praise, criticism = _statements(block, axis)
    if bool(praise) == bool(criticism):
        return None
    evidence = praise or criticism
    lines = tuple(sorted({item.line for item in evidence}))
    return bool(praise), Stance(block.review_id, lines, excerpt=evidence[0].excerpt)


def _verdict_conflict(blocks: Sequence[ReviewBlock], min_gap: int) -> Conflict | None:
    levels = [(_VERDICT_LEVEL.get(block.verdict or "", 0), block) for block in blocks]
    scores = [level for level, _ in levels]
    if min(scores) >= 0 or max(scores) <= 0 or max(scores) - min(scores) < min_gap:
        return None
    sides = [
        tuple(
            Stance(b.review_id, rating=b.verdict or "") for level, b in levels if level * sign > 0
        )
        for sign in (1, -1)
    ]
    return Conflict("verdict", *sides)


def find_conflicts(blocks: Sequence[ReviewBlock]) -> tuple[Conflict, ...]:
    """Compare reviews that came from one input, which is assumed to cover one paper.

    A review that both praises and criticizes the same topic takes no side there.

    Args:
        blocks: Every review parsed from a single file, paste or forum.

    Returns:
        At most one conflict per topic, in display order.
    """
    if len(blocks) < 2:
        return ()
    conflicts = []
    for axis in CONFLICT_AXES:
        if axis == "verdict":
            min_gap = _MIN_VERDICT_GAP if conflicts else _MIN_LONE_VERDICT_GAP
            if verdict := _verdict_conflict(blocks, min_gap):
                conflicts.append(verdict)
            continue
        stances = [found for block in blocks if (found := _stance(block, axis))]
        positive = tuple(stance for good, stance in stances if good)
        negative = tuple(stance for good, stance in stances if not good)
        if positive and negative:
            conflicts.append(Conflict(axis, positive, negative))
    return tuple(conflicts)


def find_shared_targets(blocks: Sequence[ReviewBlock]) -> tuple[SharedTarget, ...]:
    """Find theorems, algorithms and the like that at least two reviews bring up themselves.

    Sections, tables and figures are left out: two reviews often mention one for unrelated reasons.
    Targets named by the most reviews come first.
    """
    found: dict[str, dict[str, set[int]]] = {}
    for block in blocks:
        sections = section_names(block.text)
        for index, line in enumerate(block.text.splitlines()):
            if _PAPER_SUMMARY.fullmatch(sections[index]):
                continue
            for match in _TARGET.finditer(line):
                reviews = found.setdefault(f"{match[1].capitalize()} {match[2]}", {})
                reviews.setdefault(block.review_id, set()).add(block.line_offset + index)
    shared = [
        SharedTarget(
            target, tuple(Stance(review, tuple(sorted(lines))) for review, lines in reviews.items())
        )
        for target, reviews in found.items()
        if len(reviews) >= 2
    ]
    return tuple(sorted(shared, key=lambda item: -len(item.stances)))


def compare_reviews(blocks: Sequence[ReviewBlock]) -> Comparison:
    """Run every cross-review check on the reviews from one input."""
    return Comparison(find_conflicts(blocks), find_shared_targets(blocks))

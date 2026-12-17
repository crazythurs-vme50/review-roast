"""Shared frozen data models and canonical IDs for review-roast."""

from __future__ import annotations

from dataclasses import dataclass, field

# Rule IDs by theme.
PASTE_CRAFT_RULES: tuple[str, ...] = (
    "paste_latex_leak",
    "paste_markdown_glitch",
    "deja_vu",
    "boilerplate_bingo",
    "spelling_mix",
)
TENSION_RULES: tuple[str, ...] = ("criterion_score_tension",)
WISHLIST_RULES: tuple[str, ...] = (
    "wishlist_rebuttal_scope",
    "wishlist_new_paper",
)
ATTITUDE_RULES: tuple[str, ...] = (
    "obvious_in_hindsight",
    "silent_reject",
    "fortune_teller",
    "free_tutoring",
)
DETAIL_RULES: tuple[str, ...] = (
    "detail_artifact_dig",
    "detail_artifact_check",
    "detail_line_anchor",
)
# Neither good nor bad, just worth a smile.
NOTE_RULES: tuple[str, ...] = (
    "long_read",
    "short_read",
    "many_questions",
    "hedged",
    "polite",
)

ROAST_RULE_IDS: frozenset[str] = frozenset(
    PASTE_CRAFT_RULES + TENSION_RULES + WISHLIST_RULES + ATTITUDE_RULES
)
DETAIL_RULE_IDS: frozenset[str] = frozenset(DETAIL_RULES)
NOTE_RULE_IDS: frozenset[str] = frozenset(NOTE_RULES)
ALL_RULE_IDS: frozenset[str] = ROAST_RULE_IDS | DETAIL_RULE_IDS | NOTE_RULE_IDS

ARCHETYPE_IDS: tuple[str, ...] = (
    "wishlist_wizard",
    "split_verdict",
    "seen_it_all",
    "cyber_formalist",
    "clipboard_alchemist",
    "clean_slate",
)

# The badges that bring out each archetype. `cyber_formalist` needs the first one and a detail.
ARCHETYPE_RULES: dict[str, tuple[str, ...]] = {
    "wishlist_wizard": WISHLIST_RULES,
    "split_verdict": TENSION_RULES,
    "seen_it_all": ATTITUDE_RULES,
    "cyber_formalist": ("boilerplate_bingo", *DETAIL_RULES),
    "clipboard_alchemist": PASTE_CRAFT_RULES,
    "clean_slate": DETAIL_RULES + NOTE_RULES,
}

# Topics two reviews can contradict each other on, in display order.
CONFLICT_AXES: tuple[str, ...] = (
    "soundness",
    "novelty",
    "evaluation",
    "clarity",
    "significance",
    "verdict",
)


@dataclass(frozen=True)
class ReviewBlock:
    """One parsed review block extracted from plain text, HotCRP, or EasyChair."""

    review_id: str
    source_format: str  # "hotcrp" | "easychair" | "plain"
    verdict: str | None
    criteria: dict[str, str]
    text: str
    line_offset: int  # 1-based start line of text in the source input
    criterion_lines: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Finding:
    """One deterministic evidence-backed finding for a review."""

    rule_id: str
    theme: str  # "paste_craft" | "tension" | "wishlist" | "attitude" | "detail" | "note"
    severity: int  # 1 (mild) | 2 (strong)
    lines: tuple[int, ...]  # sorted unique 1-based source line numbers, empty for a whole review
    meta: dict[str, str] = field(default_factory=dict)
    excerpt: str = ""  # local-only snippet; never rendered unless terminal --show-evidence


@dataclass(frozen=True)
class ReviewReport:
    """Ranked analysis report for one review block."""

    review_id: str
    source_format: str
    verdict: str | None
    findings: tuple[Finding, ...]
    archetype_id: str
    variant: int = 0  # selects among equivalent quips


@dataclass(frozen=True)
class Stance:
    """Where one review stands on one topic, with the lines that show it."""

    review_id: str
    lines: tuple[int, ...] = ()
    rating: str = ""  # canonical label only, such as "Rigor: Excellent" or "Weak accept"
    excerpt: str = ""  # local-only, under the same rules as Finding.excerpt


@dataclass(frozen=True)
class Conflict:
    """A topic on which reviews of the same paper take opposite sides."""

    axis: str
    positive: tuple[Stance, ...]
    negative: tuple[Stance, ...]


@dataclass(frozen=True)
class SharedTarget:
    """A numbered result that several reviews of the same paper all point at."""

    target: str  # controlled form, such as "Theorem 1"
    stances: tuple[Stance, ...]


@dataclass(frozen=True)
class Comparison:
    """What reviews of one paper say about each other."""

    conflicts: tuple[Conflict, ...] = ()
    shared: tuple[SharedTarget, ...] = ()

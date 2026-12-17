"""Terminal, Markdown, and Web-ready JSON renderers with strict export-privacy boundaries."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from .copy_catalog import (
    CLEAN_DETAIL_QUIPS,
    get_archetype_copy,
    get_conflict_copy,
    get_rule_copy,
    get_ui,
)
from .llm import LlmFinding, LlmOverlay
from .models import (
    ARCHETYPE_RULES,
    CONFLICT_AXES,
    DETAIL_RULE_IDS,
    NOTE_RULE_IDS,
    Comparison,
    Finding,
    ReviewReport,
    Stance,
)

MAX_VISIBLE_BADGES = 3

# Only controlled, non-verbatim metadata keys are displayed in default output.
ALLOWED_META_KEYS: tuple[str, ...] = (
    "words",
    "criterion",
    "score_label",
    "rating",
    "demand",
    "count",
    "kind",
)


@dataclass(frozen=True)
class RenderItem:
    """One review report plus optional source label and optional LLM overlay."""

    report: ReviewReport
    source_label: str = ""
    llm: LlmOverlay | None = None


def _ansi(text: str, code: str, use_color: bool) -> str:
    if not use_color:
        return text
    return f"\033[{code}m{text}\033[0m"


def _format_lines(lines: Sequence[int]) -> str:
    if not lines:
        return ""
    unique = sorted(set(lines))
    if len(unique) <= 4:
        return ", ".join(f"L{n}" for n in unique)
    head = ", ".join(f"L{n}" for n in unique[:3])
    return f"{head}, +{len(unique) - 3}"


def _sanitize_meta_value(value: str) -> str:
    clean = " ".join(value.split())
    if len(clean) > 40:
        clean = clean[:37] + "..."
    return clean


def _format_meta(meta: dict[str, str]) -> str:
    if not meta:
        return ""
    if "criterion" in meta and ("score_label" in meta or "rating" in meta):
        rating = meta.get("score_label") or meta.get("rating", "")
        crit = _sanitize_meta_value(meta["criterion"])
        val = _sanitize_meta_value(rating)
        return f"{crit}: {val}" if val else crit

    parts: list[str] = []
    for key in ALLOWED_META_KEYS:
        if meta.get(key):
            parts.append(f"{key}={_sanitize_meta_value(meta[key])}")
    return ", ".join(parts)


def _tone(rule_id: str) -> str:
    """Return "roast", "credit" or "note", which decides the colour and tag of a badge."""
    if rule_id in NOTE_RULE_IDS:
        return "note"
    return "credit" if rule_id in DETAIL_RULE_IDS else "roast"


def _llm_tone(finding: LlmFinding) -> str:
    return "credit" if finding.rule.positive else "roast"


def _choose_quip(
    report: ReviewReport,
    visible: Sequence[Finding],
    lang: str,
    llm: LlmOverlay | None = None,
) -> str:
    if llm and llm.quip:
        return llm.quip

    quips = get_archetype_copy(report.archetype_id, lang).quips

    first = {_tone(finding.rule_id): finding for finding in reversed(visible)}
    if report.archetype_id == "clean_slate":
        if "credit" in first:
            quips = CLEAN_DETAIL_QUIPS.get(lang, CLEAN_DETAIL_QUIPS["en"])
        elif "note" in first:
            quips = get_rule_copy(first["note"].rule_id, lang).quips or quips
    elif "roast" in first:
        quips = get_rule_copy(first["roast"].rule_id, lang).quips or quips
    return quips[report.variant % len(quips)]


def _more_badges(report: ReviewReport, lang: str) -> str:
    """Name the badges that did not fit on the card."""
    rest = report.findings[MAX_VISIBLE_BADGES:]
    return " / ".join(get_rule_copy(finding.rule_id, lang).badge for finding in rest)


def _llm_badge(finding: LlmFinding, lang: str) -> str:
    return finding.rule.badges[lang if lang in finding.rule.badges else "en"]


def _escape_md(text: str) -> str:
    """Escape Markdown link/image/formatting syntax in untrusted free-form LLM text."""
    return (
        text.replace("\\", "\\\\")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("`", "\\`")
        .replace("*", "\\*")
        .replace("_", "\\_")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _sanitize_excerpt(excerpt: str) -> str:
    clean = " ".join(excerpt.split())
    if len(clean) > 120:
        return clean[:117] + "..."
    return clean


def render_terminal_card(
    report: ReviewReport,
    *,
    lang: str = "en",
    show_evidence: bool = False,
    use_color: bool = False,
    llm: LlmOverlay | None = None,
) -> str:
    """Render one ReviewReport as a compact terminal card."""
    ui = get_ui(lang)
    report = _with_llm_persona(report, llm)
    arch = get_archetype_copy(report.archetype_id, lang)
    visible = report.findings[:MAX_VISIBLE_BADGES]
    quip = _choose_quip(report, visible, lang, llm=llm)

    header_bits = [report.review_id]
    if report.verdict:
        header_bits.append(f"{ui['verdict']}: {report.verdict}")
    header_bits.append(f"{ui['format']}: {report.source_format}")
    header_line = " | ".join(header_bits)

    rule = "=" * max(44, min(72, len(header_line) + 4))
    lines: list[str] = [
        _ansi(rule, "2", use_color),
        _ansi(header_line, "1", use_color),
        f"{ui['archetype']}: {_ansi(f'{arch.icon} {arch.title}', '1;36', use_color)}",
        f"{ui['quip']}: {quip}",
    ]

    llm_findings = llm.findings if llm else ()
    if visible or llm_findings:
        lines.append(f"{ui['badges']}:")
        for finding in visible:
            rcopy = get_rule_copy(finding.rule_id, lang)
            marker, tag_color = {"roast": ("*", "33"), "credit": ("+", "32"), "note": ("~", "36")}[
                _tone(finding.rule_id)
            ]
            loc = _format_lines(finding.lines)
            meta_str = _format_meta(finding.meta)

            details: list[str] = []
            if meta_str:
                details.append(meta_str)
            if loc:
                details.append(loc)
            suffix = f" ({'; '.join(details)})" if details else ""

            badge_text = _ansi(f"[{marker}] {rcopy.badge}", tag_color, use_color)
            lines.append(f"  {badge_text}{suffix}")
            lines.append(f"      {rcopy.blurb}")
            if show_evidence and finding.excerpt.strip():
                lines.append(f"      > {_ansi(_sanitize_excerpt(finding.excerpt), '2', use_color)}")
        for lf in llm_findings:
            loc = _format_lines(lf.lines)
            suffix = f" ({loc})" if loc else ""
            tag_color = "32" if lf.rule.positive else "35"
            badge_text = _ansi(f"[{ui['llm_tag']}] {_llm_badge(lf, lang)}", tag_color, use_color)
            lines.append(f"  {badge_text}{suffix}")
            lines.append(f"      {lf.note}")
        if more := _more_badges(report, lang):
            lines.append("  " + _ansi(f"{ui['extra_findings']}: {more}", "2", use_color))
    else:
        lines.append(f"{ui['badges']}: {ui['no_findings']}")

    lines.append(_ansi(rule, "2", use_color))
    return "\n".join(lines)


def render_markdown_card(
    report: ReviewReport,
    *,
    lang: str = "en",
    llm: LlmOverlay | None = None,
) -> str:
    """Render one ReviewReport as excerpt-free Markdown. Use `share_card` for public posts."""
    ui = get_ui(lang)
    report = _with_llm_persona(report, llm)
    arch = get_archetype_copy(report.archetype_id, lang)
    visible = report.findings[:MAX_VISIBLE_BADGES]
    quip = _choose_quip(report, visible, lang, llm=llm)

    meta_bits: list[str] = []
    if report.verdict:
        meta_bits.append(f"**{ui['verdict']}:** {report.verdict}")
    meta_bits.append(f"**{ui['format']}:** `{report.source_format}`")

    lines: list[str] = [
        f"### {report.review_id} — {arch.icon} {arch.title}",
        "",
        " | ".join(meta_bits),
        "",
        f"> {_escape_md(quip) if (llm and llm.quip) else quip}",
        "",
    ]

    llm_findings = llm.findings if llm else ()
    if visible or llm_findings:
        lines.append(f"**{ui['badges']}:**")
        for finding in visible:
            rcopy = get_rule_copy(finding.rule_id, lang)
            tag = ui[f"{_tone(finding.rule_id)}_tag"]
            loc = _format_lines(finding.lines)
            meta_str = _format_meta(finding.meta)

            details: list[str] = []
            if meta_str:
                details.append(meta_str)
            if loc:
                details.append(loc)
            suffix = f" ({'; '.join(details)})" if details else ""

            lines.append(f"- **[{tag}] {rcopy.badge}**{suffix} — {rcopy.blurb}")
        for lf in llm_findings:
            loc = _format_lines(lf.lines)
            suffix = f" ({loc})" if loc else ""
            lines.append(
                f"- **[{ui['llm_tag']}] {_escape_md(_llm_badge(lf, lang))}**{suffix} — {_escape_md(lf.note)}"
            )
        if more := _more_badges(report, lang):
            lines.append(f"- {ui['extra_findings']}: {more}")
    else:
        lines.append(f"**{ui['badges']}:** {ui['no_findings']}")

    return "\n".join(lines)


def _stance_text(stance: Stance) -> str:
    details = [part for part in (stance.rating, _format_lines(stance.lines)) if part]
    return stance.review_id + (f" ({'; '.join(details)})" if details else "")


@dataclass(frozen=True)
class _Side:
    says: str
    stances: tuple[Stance, ...]
    positive: bool


@dataclass(frozen=True)
class PanelCard:
    """A card about several reviews at once, already worded in one language."""

    kind: str  # "conflict" | "shared"
    title: str
    quip: str
    topics: tuple[tuple[str, tuple[_Side, ...]], ...]


def panel_cards(comparison: Comparison, lang: str = "en") -> list[PanelCard]:
    """Word the cross-review findings of one input, contradictions first."""
    ui = get_ui(lang)
    cards = []
    if conflicts := comparison.conflicts:
        quips = get_conflict_copy(conflicts[0].axis, lang).quips
        topics = []
        line_sum = 0
        for conflict in conflicts:
            ccopy = get_conflict_copy(conflict.axis, lang)
            sides = (
                _Side(ccopy.positive, conflict.positive, True),
                _Side(ccopy.negative, conflict.negative, False),
            )
            topics.append((ccopy.topic, sides))
            line_sum += sum(n for side in sides for stance in side.stances for n in stance.lines)
        quip = quips[line_sum % len(quips)]
        cards.append(PanelCard("conflict", ui["conflict_title"], quip, tuple(topics)))
    if comparison.shared:
        topics = [
            (item.target, (_Side(ui["shared_says"], item.stances, True),))
            for item in comparison.shared
        ]
        cards.append(PanelCard("shared", ui["shared_title"], ui["shared_quip"], tuple(topics)))
    return cards


def render_panel_terminal(
    card: PanelCard, *, show_evidence: bool = False, use_color: bool = False
) -> str:
    """Render a cross-review card for the terminal."""
    rule = _ansi("=" * 44, "2", use_color)
    color = "31" if card.kind == "conflict" else "32"
    marker = "x" if card.kind == "conflict" else "="
    lines = [rule, _ansi(card.title, f"1;{color}", use_color), card.quip]
    for topic, sides in card.topics:
        lines.append(f"  {_ansi(f'[{marker}] {topic}', color, use_color)}")
        for side in sides:
            for stance in side.stances:
                suffix = f" {side.says}" if card.kind == "conflict" else ""
                lines.append(f"      {_stance_text(stance)}{suffix}")
                if show_evidence and stance.excerpt:
                    excerpt = "".join(c if c.isprintable() else " " for c in stance.excerpt)
                    lines.append(f"      > {_ansi(_sanitize_excerpt(excerpt), '2', use_color)}")
    lines.append(rule)
    return "\n".join(lines)


def render_panel_markdown(card: PanelCard) -> str:
    """Render a cross-review card as excerpt-free Markdown."""
    lines = [f"### {card.title}", "", f"> {card.quip}", ""]
    for topic, sides in card.topics:
        if card.kind == "conflict":
            text = " / ".join(
                f"{_stance_text(stance)} {side.says}" for side in sides for stance in side.stances
            )
        else:
            text = ", ".join(_stance_text(stance) for side in sides for stance in side.stances)
        lines.append(f"- **{topic}** — {text}")
    return "\n".join(lines)


def panel_to_dict(card: PanelCard, *, source_label: str = "") -> dict[str, Any]:
    """Serialize a cross-review card into an excerpt-free dict."""
    payload: dict[str, Any] = {
        "kind": card.kind,
        "title": card.title,
        "quip": card.quip,
        "topics": [
            {
                "topic": topic,
                "sides": [
                    {
                        "positive": side.positive,
                        "says": side.says,
                        "reviews": [
                            {
                                "review_id": stance.review_id,
                                "rating": stance.rating,
                                "lines": list(stance.lines),
                            }
                            for stance in side.stances
                        ],
                    }
                    for side in sides
                ],
            }
            for topic, sides in card.topics
        ],
    }
    if source_label:
        payload["source"] = source_label
    return payload


def reviewer_types(lang: str = "en") -> list[dict[str, Any]]:
    """Describe every type of card, for readers who wonder which ones exist."""
    ui = get_ui(lang)
    types = []
    for archetype_id, rule_ids in ARCHETYPE_RULES.items():
        copy = get_archetype_copy(archetype_id, lang)
        badges = [{"badge": get_rule_copy(r, lang).badge, "tone": _tone(r)} for r in rule_ids]
        types.append((archetype_id, copy.title, copy.about, copy.quips[0], badges))
    topics = [
        {"badge": get_conflict_copy(axis, lang).topic, "tone": "roast"} for axis in CONFLICT_AXES
    ]
    quip = get_conflict_copy(CONFLICT_AXES[0], lang).quips[0]
    types.append(("conflict", ui["conflict_title"], ui["conflict_about"], quip, topics))
    types.append(("shared", ui["shared_title"], ui["shared_about"], ui["shared_quip"], []))
    keys = ("id", "title", "about", "quip", "badges")
    return [dict(zip(keys, entry, strict=True)) for entry in types]


def share_card(
    report: ReviewReport, *, lang: str = "en", llm: LlmOverlay | None = None
) -> dict[str, Any]:
    """Reduce a card to what is safe to post.

    Reviewers could recognize their own verdict, scores, line numbers or an LLM note about the
    paper, and that would identify the authors. Only wording from the catalogs is kept.
    """
    report = _with_llm_persona(report, llm)
    visible = report.findings[:MAX_VISIBLE_BADGES]
    badges = [
        {
            "badge": get_rule_copy(finding.rule_id, lang).badge,
            "tone": _tone(finding.rule_id),
        }
        for finding in visible
    ]
    badges += [
        {"badge": _llm_badge(finding, lang), "tone": _llm_tone(finding)}
        for finding in (llm.findings if llm else ())
    ]
    return {
        "archetype": report.archetype_id,
        "title": get_archetype_copy(report.archetype_id, lang).title,
        "quip": _choose_quip(report, visible, lang),
        "badges": badges,
    }


def share_panel(card: PanelCard) -> dict[str, Any]:
    """Reduce a cross-review card to what is safe to post, like `share_card`."""
    # A shared target such as "Theorem 2" comes from the reviews, the conflict topics do not.
    topics = [topic for topic, _ in card.topics] if card.kind == "conflict" else []
    return {
        "archetype": card.kind,
        "title": card.title,
        "quip": card.quip,
        "badges": [{"badge": topic, "tone": "roast"} for topic in topics],
    }


def render_share_text(*shares: dict[str, Any], lang: str = "en") -> str:
    """Render results of `share_card` and `share_panel` as plain text."""
    ui = get_ui(lang)
    chunks = []
    for share in shares:
        lines = [share["title"], share["quip"]]
        if badges := " / ".join(item["badge"] for item in share["badges"]):
            lines.append(f"{ui['badges']}: {badges}")
        chunks.append("\n".join(lines))
    return "\n\n".join([*chunks, ui["share_footer"]])


def _with_llm_persona(report: ReviewReport, llm: LlmOverlay | None) -> ReviewReport:
    """Do not stamp "nothing to roast" on a card that carries an LLM roast."""
    if llm and report.archetype_id == "clean_slate":
        for item in llm.findings:
            if not item.rule.positive:
                return replace(report, archetype_id=item.rule.persona)
    return report


def _badge_to_dict(finding: Finding, lang: str) -> dict[str, Any]:
    copy = get_rule_copy(finding.rule_id, lang)
    return {
        "source": "offline",
        "rule_id": finding.rule_id,
        "theme": finding.theme,
        "tone": _tone(finding.rule_id),
        "badge": copy.badge,
        "blurb": copy.blurb,
        "lines": list(finding.lines),
        "meta": {
            key: _sanitize_meta_value(value)
            for key, value in finding.meta.items()
            if key in ALLOWED_META_KEYS and value
        },
    }


def report_to_dict(
    report: ReviewReport,
    *,
    lang: str = "en",
    source_label: str = "",
    llm: LlmOverlay | None = None,
) -> dict[str, Any]:
    """Serialize one ReviewReport into a Web-UI-ready, excerpt-free dict."""
    report = _with_llm_persona(report, llm)
    arch = get_archetype_copy(report.archetype_id, lang)
    visible = report.findings[:MAX_VISIBLE_BADGES]
    quip = _choose_quip(report, visible, lang, llm=llm)

    badges = [_badge_to_dict(finding, lang) for finding in visible]
    if llm:
        for lf in llm.findings:
            badges.append(
                {
                    "source": "llm",
                    "rule_id": lf.rule.rule_id,
                    "theme": "llm",
                    "tone": _llm_tone(lf),
                    "badge": _llm_badge(lf, lang),
                    "blurb": lf.note,
                    "lines": list(lf.lines),
                    "meta": {},
                }
            )

    payload: dict[str, Any] = {
        "review_id": report.review_id,
        "source_format": report.source_format,
        "verdict": report.verdict,
        "archetype": {
            "id": report.archetype_id,
            "title": arch.title,
            "icon": arch.icon,
            "tagline": arch.quips[0],
        },
        "quip": quip,
        "badges": badges,
        "more_badges": [_badge_to_dict(f, lang) for f in report.findings[MAX_VISIBLE_BADGES:]],
    }
    if source_label:
        payload["source"] = source_label
    return payload


def _safe_export_source_labels(items: Sequence[RenderItem]) -> dict[str, str]:
    """Map raw file names to anonymized 'Source 1', 'Source 2' labels for shareable exports."""
    mapping: dict[str, str] = {}
    for item in items:
        if item.source_label and item.source_label not in mapping:
            mapping[item.source_label] = f"Source {len(mapping) + 1}"
    return mapping


def render_items(
    items: Sequence[RenderItem],
    *,
    fmt: str = "terminal",
    lang: str = "en",
    show_evidence: bool = False,
    use_color: bool = False,
    group_by_source: bool = False,
    comparisons: Mapping[str, Comparison] | None = None,
) -> str:
    """Render RenderItems (with optional multi-source grouping and LLM overlays).

    `comparisons` maps a source label to the cross-review findings inside that source. They are
    shown ahead of that source's cards.
    """
    pending = {label: panel_cards(found, lang) for label, found in (comparisons or {}).items()}
    ui = get_ui(lang)
    export_labels = _safe_export_source_labels(items) if group_by_source else {}
    if fmt == "json":
        payload = {
            "lang": lang,
            "disclaimer": ui["footer"],
            "panels": [
                panel_to_dict(card, source_label=export_labels.get(label, ""))
                for label, cards in pending.items()
                for card in cards
            ],
            "reviews": [
                report_to_dict(
                    item.report,
                    lang=lang,
                    source_label=export_labels.get(item.source_label, "")
                    if group_by_source
                    else "",
                    llm=item.llm,
                )
                for item in items
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    if not items:
        return ui["no_reviews"]

    if fmt == "share":
        shares = [share_panel(card) for cards in pending.values() for card in cards]
        shares += [share_card(item.report, lang=lang, llm=item.llm) for item in items]
        return render_share_text(*shares, lang=lang)

    if fmt == "md":
        chunks: list[str] = []
        last_source: str | None = None
        for item in items:
            safe_label = export_labels.get(item.source_label, "")
            if group_by_source and safe_label and safe_label != last_source:
                chunks.append(f"## {safe_label}")
                last_source = safe_label
            chunks.extend(render_panel_markdown(c) for c in pending.pop(item.source_label, ()))
            chunks.append(render_markdown_card(item.report, lang=lang, llm=item.llm))
        footer = f"\n\n---\n*{ui['footer']}*"
        return "\n\n".join(chunks) + footer

    chunks = []
    last_source = None
    for item in items:
        if group_by_source and item.source_label and item.source_label != last_source:
            banner = _ansi(f">>> {item.source_label} <<<", "1;34", use_color)
            chunks.append(banner)
            last_source = item.source_label
        chunks.extend(
            render_panel_terminal(card, show_evidence=show_evidence, use_color=use_color)
            for card in pending.pop(item.source_label, ())
        )
        chunks.append(
            render_terminal_card(
                item.report,
                lang=lang,
                show_evidence=show_evidence,
                use_color=use_color,
                llm=item.llm,
            )
        )
    return "\n\n".join(chunks) + f"\n{_ansi(ui['footer'], '2', use_color)}"


def render_reports(
    reports: Sequence[ReviewReport],
    *,
    fmt: str = "terminal",
    lang: str = "en",
    show_evidence: bool = False,
    use_color: bool = False,
) -> str:
    """Backward-compatible helper to render a flat list of ReviewReports."""
    return render_items(
        [RenderItem(report=r) for r in reports],
        fmt=fmt,
        lang=lang,
        show_evidence=show_evidence,
        use_color=use_color,
        group_by_source=False,
    )

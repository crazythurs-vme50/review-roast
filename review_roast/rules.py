"""Deterministic, evidence-backed review badges. All line numbers are source-relative."""

from __future__ import annotations

import re
import zlib
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import replace

from .models import DETAIL_RULE_IDS, NOTE_RULE_IDS, Finding, ReviewBlock, ReviewReport
from .sections import section_names

_MATH = re.compile(r"\\\((?:(?!\\\().)+?\\\)|\\\[(?:(?!\\\[).)+?\\\]", re.DOTALL)
_BOLD = re.compile(r"(?:^|\s)\d+\.\*\*\S|(?<!\w)\*\*(?:[^\s*][^*\n]*\s| [^*\n]+)\*\*")
_ANCHOR = re.compile(
    r"(?:\b(?:lines?|tables?|fig(?:ure)?s?|sec(?:tion)?s?)\.?\s*#?|§\s*|\bL)\d+\b"
    r"|第\s*\d+\s*行|[图表]\s*\d+",
    re.IGNORECASE,
)
# One stray "Table 2" is ordinary. Several located comments are a courtesy to the authors.
_MIN_ANCHOR_LINES = 3
_ARTIFACT = re.compile(
    r"\b(?:I|we)\s+(?:also\s+)?(?:checked|ran|tried|inspected|opened|tested|followed|read)"
    r"\b.{0,55}\b(?:readme|artifact|repository|repo|code|scripts?|replication package)\b"
    r"|\b(?:readme(?:\.md)?|artifact|repository|repo|scripts?|replication package)\b"
    r"[^.!?]{0,65}\b(?:missing|lacks?|omits?|fails?|crashes|lists?|specifies|requires|does not include)\b"
    r"|\b(?:missing|absent|omitted)\s+from\s+(?:the\s+)?(?:provided\s+)?"
    r"(?:readme|artifact|repo|repository|replication package)\b",
    re.IGNORECASE,
)
_CLICHES = re.compile(
    r"\b(?:well[- ](?:organized|structured) and (?:clearly|well)[- ]written|it remains unclear whether|"
    r"the paper is (?:well[- ]written|easy to follow)|the authors are encouraged to|"
    r"would benefit from|an interesting (?:and timely )?(?:topic|problem)|"
    r"the experimental results are promising|to the best of my knowledge|"
    r"should further (?:investigate|explore|elaborate|clarify)|robustness and generali[sz]ability|"
    r"(?:clarity|transparency|rigor) and reproducibility|strengths and weaknesses of|limited novelty|more comprehensive|"
    r"does not establish)\b",
    re.IGNORECASE,
)

# Match explicit opposites close to their own subject, never a global sentiment.
_SUBJECTS = {
    "Rigor": r"(?:experimental |methodological )?rigou?r|experimental design|methodology",
    "Soundness": r"(?:technical )?soundness|methodology|proof",
    "Novelty": r"novelty|originality",
    "Clarity": r"clarity|presentation|writing",
    "Significance": r"significance|impact",
    "Reproducibility": r"reproducibility",
}
_SUBJECTS["Technical soundness"] = _SUBJECTS["Soundness"]
_SUBJECTS["Originality"] = _SUBJECTS["Novelty"]
_SUBJECTS["Presentation"] = _SUBJECTS["Clarity"]
HIGH_RATINGS = {"Excellent", "Very good", "Good", "Strong", "High"}
LOW_RATINGS = {"Poor", "Very poor", "Weak", "Low"}

# Additional clashes only apply to an explicit high rating on the corresponding axis.
_EXPERIMENT = (
    r"(?:experimental (?:validity|design|robustness|validation|evaluation)|"
    r"(?:empirical )?(?:evaluation|validation)|"
    r"(?:validity|robustness) of (?:the )?(?:experiments?|evaluation|results|experimental design))"
)
_RIGOR_CLASH = (
    rf"\b(?:{_EXPERIMENT} (?:is|was|seems|remains) (?:deeply |clearly |largely )?"
    rf"(?:insufficient|unconvincing|inadequate|questionable|flawed|weak)|"
    rf"(?:insufficient|unconvincing|inadequate) {_EXPERIMENT}|"
    rf"(?:questions?|calls? into question|casts? doubt on|undermines?|"
    rf"(?:serious |major )?concerns? (?:about|over|regarding)) (?:the )?{_EXPERIMENT}|"
    r"question(?:s|ing)? whether (?:the )?(?:experimental design|experiments?|results) "
    r"(?:is|are) (?:valid|robust|sound))\b"
)
_NOVELTY_CLASH = (
    r"\b(?:(?:limited|low|minimal|little) (?:novelty|originality)|"
    r"(?:novelty|originality) (?:is|seems|appears|remains) (?:very )?(?:limited|minimal)|"
    r"(?:work|paper|method|contribution|approach|advance|novelty) (?:is|seems|appears|remains) "
    r"(?:(?:largely|mostly|purely|only|merely|highly) )?incremental(?=[.,;:!?]|$| (?:at best|in nature))|"
    r"incremental (?:contribution|advance|improvement))\b"
)
_HIGH_CLASH = {"Rigor": _RIGOR_CLASH, "Novelty": _NOVELTY_CLASH, "Originality": _NOVELTY_CLASH}

# Only a concrete large task paired with a directive is a wishlist item.
_PROVER = r"(?:lean|coq|rocq|isabelle)(?:\s*/\s*(?:lean|coq|rocq|isabelle))*"
_TASK = re.compile(
    r"\b(?:user stud(?:y|ies)|human (?:study|evaluation)|large[- ]scale (?:study|survey)|"
    rf"{_PROVER} formali[sz]ation|"
    rf"(?:formali[sz]ation|mechani[sz]ed proof)\b.{{0,40}}\b{_PROVER}|"
    r"(?:full |complete )?(?:mechanization|formal verification)|"
    r"(?:mechanize|formalize)\b.{0,65}\b(?:lean|coq|rocq|isabelle)|"
    r"re-?annotate\b.{0,40}\b(?:entire|full|all)\b|"
    r"(?:[3-9]|\d{2,}|three|four|five|ten) (?:additional |more |new )?model families)\b",
    re.IGNORECASE,
)
_DIRECTIVE = re.compile(
    r"\b(?:is required|is mandatory|condition (?:of|for) acceptance)\b"
    r"|\bwhy (?:is|was|are|were) there no\b"
    r"|(?:^(?:[-*•]|\d+[.)])?\s*(?:please\s+)?"
    r"|\b(?:must|should|needs? to|(?:are |is )?required to|require (?:the )?authors to)\s+)"
    r"(?:also |further )?"
    r"(?:run|conduct|perform|add|carry out|provide|include|complete|re-?annotate|"
    r"formalize|mechanize|test|evaluate|compare|benchmark)\b",
    re.IGNORECASE,
)
_SCORE_CONDITION = re.compile(
    r"\b(?:would|will) (?:gladly |happily )?(?:raise|increase|improve) (?:my |the )?"
    r"(?:score|rating) if "
    r"(?:(?:(?:the )?authors|you|they) (?:can |could |would )?"
    r"(?:run|ran|conduct(?:ed)?|perform(?:ed)?|add(?:ed)?|provid(?:e|ed)|includ(?:e|ed))\b"
    r"|[^.;]{0,80}\buser study (?:is|was|were) \w+ed\b)",
    re.IGNORECASE,
)
_OUT_OF_SCOPE = re.compile(
    r"\b(?:future (?:work|research|studies)|follow[- ]up|optional|might|not|never|no need|"
    r"needn't|don't|shouldn't|would be nice|if possible|existing|"
    r"(?:details?|citations?|references?|description|discussion) (?:of|for|about|on))\b",
    re.IGNORECASE,
)
_DEADLINE = re.compile(
    r"\b(?:before|by|during|in|within|for|at)\s+(?:(?:the|this|your|their|our)\s+)?"
    r"(?:rebuttal|author response)\b",
    re.IGNORECASE,
)


def _finding(
    rule: str, theme: str, severity: int, lines: tuple[int, ...], excerpt: str, **meta: str
) -> Finding:
    # Even opt-in terminal excerpts shouldn't contain terminal control sequences.
    snippet = "".join(c if c.isprintable() else " " for c in excerpt[:120]).strip()
    return Finding(rule, theme, severity, tuple(sorted(set(lines))), meta, snippet)


_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n+")
_SENTENCE_BREAK = re.compile(
    r"(?<=[.!?。！？])\s+|(?<=:)\n|(?<=---)\n|\n[ \t]*\n+|\n(?=[ \t]*(?:[-*•]|\d+[.)])\s)"
)


def _segments(block: ReviewBlock, separator: re.Pattern[str]) -> Iterator[tuple[int, str]]:
    """Keep wrapped prose together and track where each segment starts."""
    start = 0
    number = block.line_offset
    for boundary in separator.finditer(block.text):
        yield number, block.text[start : boundary.start()]
        number += block.text.count("\n", start, boundary.end())
        start = boundary.end()
    yield number, block.text[start:]


def sentences(block: ReviewBlock) -> Iterator[tuple[int, str]]:
    """Yield each sentence with its source line number, keeping soft-wrapped lines together."""
    return _segments(block, _SENTENCE_BREAK)


def _craft(block: ReviewBlock) -> Iterator[Finding]:
    if math := _MATH.search(block.text):
        start = block.line_offset + block.text.count("\n", 0, math.start())
        yield _finding(
            "paste_latex_leak", "paste_craft", 1, (start, start + math[0].count("\n")), math[0]
        )

    counts: Counter[str] = Counter()
    locations = []
    for number, line in enumerate(block.text.splitlines(), block.line_offset):
        if _BOLD.search(line):
            yield _finding("paste_markdown_glitch", "paste_craft", 1, (number,), line)
        for phrase in _CLICHES.finditer(line):
            counts[phrase[0].lower().replace("-", " ")] += 1
            locations.append(number)
            if len(locations) == 1:
                first = line
    if len(counts.keys() - {"does not establish"}) >= 3 or any(n >= 4 for n in counts.values()):
        yield _finding(
            "boilerplate_bingo",
            "paste_craft",
            1,
            tuple(locations),
            first,
            count=str(len(locations)),
        )


def _tension(block: ReviewBlock, sentence: str, number: int) -> Iterator[Finding]:
    # Replace soft wraps one-for-one so match offsets still point into the original.
    prose = sentence.replace("\n", " ")
    for criterion, score in block.criteria.items():
        subject = _SUBJECTS.get(criterion)
        header = block.criterion_lines.get(criterion)
        if not subject or not header:
            continue
        if score in HIGH_RATINGS:
            judgment = (
                r"(?:very |deeply |fundamentally |seriously )?"
                r"(?:poor|weak|low|flawed|invalid|unsound|missing|absent|unclear|inadequate|lacking)"
            )
            lack = (
                rf"|\b(?:lacks|lack of|no|insufficient)\s+(?:any\s+)?(?:{subject})\b"
                r"(?!\s+(?:concerns?|issues?|problems?))"
            )
        elif score in LOW_RATINGS:
            judgment = r"(?:excellent|outstanding|exceptional|very strong)"
            lack = ""
        else:
            continue
        pattern = rf"\b(?:{subject})\s+(?:is|was|seems|remains)\s+{judgment}\b{lack}"
        if score in HIGH_RATINGS and criterion in _HIGH_CLASH:
            pattern += "|" + _HIGH_CLASH[criterion]
        if match := re.search(pattern, prose, re.IGNORECASE):
            if re.search(
                r"\b(?:not|never|no|isn't|don't)\b[^,.;]{0,32}$",
                sentence[: match.start()],
                re.IGNORECASE,
            ):
                continue
            line = number + sentence.count("\n", 0, match.start())
            yield _finding(
                "criterion_score_tension",
                "tension",
                2,
                (header, line, line + sentence.count("\n", match.start(), match.end())),
                match[0],
                criterion=criterion,
                score_label=score,
            )


def _repeats(block: ReviewBlock, separator: re.Pattern[str]) -> Iterator[Finding]:
    # Copying a weakness into the author questions is normal, so compare within a section only.
    sections = section_names(block.text)
    seen: dict[tuple[str, str], int] = {}
    for number, sentence in _segments(block, separator):
        normal = " ".join(sentence.casefold().split()).strip(".!?。！？")
        if len(normal) >= 48 or len(normal.split()) >= 9:
            key = (sections[number - block.line_offset], normal)
            if key in seen:
                yield _finding("deja_vu", "paste_craft", 2, (seen[key], number), sentence)
            else:
                seen[key] = number


def _prose(block: ReviewBlock) -> Iterator[Finding]:
    yield from _repeats(block, _PARAGRAPH_BREAK)
    yield from _repeats(block, _SENTENCE_BREAK)
    for number, sentence in sentences(block):
        yield from _tension(block, sentence, number)
        normal = " ".join(sentence.split())
        if _OUT_OF_SCOPE.search(normal) or not _TASK.search(normal):
            continue
        deadline = _DEADLINE.search(normal)
        request = (
            normal[deadline.end() :].lstrip(" ,:") if deadline and not deadline.start() else normal
        )
        if _SCORE_CONDITION.search(request) or (
            _DIRECTIVE.search(request) and not re.search(r"\bcould\b", request, re.IGNORECASE)
        ):
            rule = "wishlist_rebuttal_scope" if deadline else "wishlist_new_paper"
            lines = tuple(range(number, number + sentence.count("\n") + 1))
            yield _finding(rule, "wishlist", 2, lines, sentence)


def _details(block: ReviewBlock) -> Iterator[Finding]:
    anchors = []
    for number, line in enumerate(block.text.splitlines(), block.line_offset):
        if _ARTIFACT.search(line):
            yield _finding("detail_artifact_check", "detail", 2, (number,), line)
        if _ANCHOR.search(line):
            if not anchors:
                first = line
            anchors.append(number)
    if len(anchors) >= _MIN_ANCHOR_LINES:
        yield _finding("detail_line_anchor", "detail", 1, tuple(anchors), first)


_OBVIOUS = re.compile(
    r"\b(?:not (?:(?:very|really|particularly|that|too) )?surprising|unsurprising|"
    r"(?:rather|fairly|quite) (?:immediate|obvious|trivial)|(?:a |like a )?common sense|"
    r"(?:relatively|fairly|rather|quite) intuitive|well[- ]known (?:facts?|results?|problems?|issues?)|"
    r"(?:already )?widely (?:known|recogni[sz]ed)|"
    r"(?:is|are|just|merely|simply|essentially|largely) (?:an? )?(?:very |rather |fairly )?"
    r"(?:straightforward|trivial|obvious)(?! to\b)|(?:idea|approach|technique|concept)s? (?:is|are) not new)\b",
    re.IGNORECASE,
)
_PROPHECY = re.compile(
    r"\bI(?:'d| would)? (?:(?:strongly|also|would) )?(?:bet|suspect|predict|guess|wager)\b"
    r"|\b(?:will|likely to|going to) (?:soon |quickly |shortly ){1,2}"
    r"(?:be |become )?(?:obsolete|outdated|eclipsed|outperformed|replaced|irrelevant)\b"
    r"|\bnot (?:likely|going) to (?:be|stay|remain) relevant\b",
    re.IGNORECASE,
)
# "Explain what X is" asks for a definition. "Explain what changed" asks about the paper.
_TUTORING = re.compile(
    r"\b(?:explain|clarify|define|tell (?:me|us)) what (?:an? |the )?[^.?!]{1,60}? "
    r"(?:is|are|does|means?|stands? for)(?=[\s]*(?:[.?!;]|$))",
    re.IGNORECASE,
)
_FILE = re.compile(
    r"(?<![\w/.])[\w][\w./-]*\.(?:py|json|ya?ml|toml|csv|sh|ipynb|cfg|log|rs|c|cpp|java|lean|v)\b"
)
_NO_QUESTIONS = re.compile(
    r"(?:none|nothing|nope|n/?a|no(?: (?:further |more )?questions?)?)[.!]?", re.IGNORECASE
)


def _attitude(block: ReviewBlock) -> Iterator[Finding]:
    """Habits that only count once they repeat, except an empty question list after a reject."""
    for rule, pattern in (
        ("obvious_in_hindsight", _OBVIOUS),
        ("fortune_teller", _PROPHECY),
        ("free_tutoring", _TUTORING),
    ):
        hits = []
        for number, sentence in sentences(block):
            prose = sentence.replace("\n", " ")
            for match in pattern.finditer(prose):
                hits.append((number + sentence.count("\n", 0, match.start()), match[0]))
        if len(hits) >= 2:
            lines = tuple(line for line, _ in hits)
            yield _finding(rule, "attitude", 1, lines, hits[0][1], count=str(len(hits)))

    if "reject" in (block.verdict or "").lower():
        answers = [
            (number, line.strip(" -*•\t"))
            for number, (line, section) in enumerate(
                zip(block.text.splitlines(), section_names(block.text), strict=False),
                block.line_offset,
            )
            if section.startswith("question") and line.strip(" -=*•\t")
        ]
        # The first line is the heading itself.
        if len(answers) == 2 and _NO_QUESTIONS.fullmatch(answers[1][1]):
            number, answer = answers[1]
            yield _finding("silent_reject", "attitude", 2, (number,), answer)


def _artifact_dig(block: ReviewBlock) -> Iterator[Finding]:
    files: dict[str, int] = {}
    for number, line in enumerate(block.text.splitlines(), block.line_offset):
        for match in _FILE.finditer(line):
            files.setdefault(match[0].casefold(), number)
    if len(files) >= 2:
        lines = tuple(files.values())
        first = block.text.splitlines()[lines[0] - block.line_offset]
        yield _finding("detail_artifact_dig", "detail", 2, lines, first, count=str(len(files)))


_END = r"(?:e|ed|es|ing|ation|ations)\b"
_IZE_STEMS = (
    r"anonym|author|categor|character|emphas|formal|general|initial|maxim|minim|neutral|normal|"
    r"optim|organ|priorit|random|real|recogn|special|standard|summar|util|visual"
)
_OUR_STEMS = r"behavi|col|fav|flav|hon|neighb|lab"
_BRITISH = re.compile(
    rf"\b(?:(?P<stem>{_IZE_STEMS})is{_END}|(?P<our>{_OUR_STEMS})our\w*|analys(?:e|ed|ing)\b|"
    r"artefacts?\b|centred?\b|defence\b|fibres?\b|(?:labell|modell)(?:ed|ing)\b)",
    re.IGNORECASE,
)
# British writers also use "-ize", so it only counts against "-ise" in the same word.
_AMERICAN = re.compile(
    rf"\b(?:(?P<stem>{_IZE_STEMS})iz{_END}|(?P<our>{_OUR_STEMS})or(?!at)\w*|analyz(?:e|ed|ing)\b|"
    r"centered\b|defense\b|fibers?\b|(?:label|model)(?:ed|ing)\b)",
    re.IGNORECASE,
)


def _spelling(block: ReviewBlock) -> Iterator[Finding]:
    """Find a word spelled both ways, or enough unrelated words from both sides."""
    sides: list[dict[str, int]] = [{}, {}]
    for number, line in enumerate(block.text.splitlines(), block.line_offset):
        for words, pattern in zip(sides, (_BRITISH, _AMERICAN), strict=True):
            for match in pattern.finditer(line):
                word = match["stem"] or match["our"] or match[0]
                words.setdefault(word.casefold(), number)
    british, american = sides
    both = british.keys() & american.keys()
    stems = set(_IZE_STEMS.split("|"))
    clear = american.keys() - stems
    if both:
        lines = tuple(words[word] for word in both for words in sides)
    elif british and clear and len(british) + len(clear) >= 3:
        lines = (*british.values(), *(american[word] for word in clear))
    else:
        return
    first = block.text.splitlines()[min(lines) - block.line_offset]
    yield _finding("spelling_mix", "paste_craft", 1, lines, first)


_LONG_READ = 1500  # words, about one in seven reviews
_SHORT_READ = 120
_MANY_QUESTIONS = 10
_HEDGE = re.compile(
    r"\b(?:perhaps|maybe|might|may|seems?|appears?|somewhat|possibly|arguably)\b", re.IGNORECASE
)
_POLITE = re.compile(r"\b(?:please|thank(?:s| you)?|appreciate|kindly)\b", re.IGNORECASE)


def is_chinese(text: str) -> bool:
    """Tell whether a review is mostly Chinese, which the patterns cannot read."""
    return len(re.findall(r"[\u3400-\u9fff]", text)) > len(text) * 0.2


def _notes(block: ReviewBlock) -> Iterator[Finding]:
    """Describe the shape and tone of a review without judging it."""
    size = len(re.findall(r"\w+", block.text))
    if not is_chinese(block.text):  # Chinese has no spaces, so there are no words to count.
        if size >= _LONG_READ:
            yield _finding("long_read", "note", 2, (), "", words=str(size))
        elif size <= _SHORT_READ and block.verdict:  # Without a verdict it may be an excerpt.
            yield _finding("short_read", "note", 1, (), "", words=str(size))

    for rule, pattern, minimum in (
        ("many_questions", re.compile(r"\?"), _MANY_QUESTIONS),
        ("hedged", _HEDGE, max(6, size // 100)),
        ("polite", _POLITE, 5),
    ):
        hits = [
            (number, line)
            for number, line in enumerate(block.text.splitlines(), block.line_offset)
            for _ in pattern.finditer(line)
        ]
        if len(hits) >= minimum:
            lines = tuple(number for number, _ in hits)
            yield _finding(rule, "note", 2, lines, hits[0][1], count=str(len(hits)))


def _archetype(visible: tuple[Finding, ...]) -> str:
    themes = {item.theme for item in visible}
    if "wishlist" in themes:
        return "wishlist_wizard"
    if "tension" in themes:
        return "split_verdict"
    if "attitude" in themes:
        return "seen_it_all"
    if "detail" in themes and any(item.rule_id == "boilerplate_bingo" for item in visible):
        return "cyber_formalist"
    return "clipboard_alchemist" if "paste_craft" in themes else "clean_slate"


def _rank(item: Finding) -> tuple[int, int, int, str]:
    # Roasts come first, then credits, then notes.
    group = 2 if item.rule_id in NOTE_RULE_IDS else int(item.rule_id in DETAIL_RULE_IDS)
    return group, -item.severity, min(item.lines, default=0), item.rule_id


def analyze_review(block: ReviewBlock) -> ReviewReport:
    """Keep the strongest, earliest instance of each badge and rank before display."""
    best: dict[str, Finding] = {}
    for detect in (_craft, _spelling, _prose, _attitude, _artifact_dig, _details, _notes):
        for item in detect(block):
            previous = best.get(item.rule_id)
            if previous is None or _rank(item) < _rank(previous):
                best[item.rule_id] = item
    findings = tuple(sorted(best.values(), key=_rank))
    return ReviewReport(
        block.review_id, block.source_format, block.verdict, findings, _archetype(findings[:3])
    )


def vary_quips(
    blocks: Sequence[ReviewBlock], reports: Sequence[ReviewReport]
) -> list[ReviewReport]:
    """Give each review of one input its own quip variant.

    The same input always gets the same quips. Consecutive reviews get consecutive variants, so
    neighbouring cards do not repeat a joke while there are variants left.
    """
    seed = zlib.crc32("\n".join(block.text for block in blocks).encode("utf-8", "replace"))
    return [replace(report, variant=seed + i) for i, report in enumerate(reports)]

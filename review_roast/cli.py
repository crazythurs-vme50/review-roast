"""Command-line interface for review-roast."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from . import __version__
from .conflicts import compare_reviews
from .copy_catalog import get_ui
from .llm import (
    RULES_PATH,
    LlmOverlay,
    build_roast_prompt,
    load_llm_rules,
    run_llm_overlay,
)
from .llm_client import (
    DEFAULT_PROVIDER,
    PROVIDERS,
    LlmError,
    LlmTarget,
    call_llm,
    resolve_llm_target,
)
from .models import Comparison, ReviewBlock, ReviewReport
from .parser import parse_reviews
from .render import RenderItem, render_items
from .rules import analyze_review, is_chinese, vary_quips
from .sources import load_sources
from .web import DEFAULT_PORT, serve_web


def build_parser() -> argparse.ArgumentParser:
    """Define the command line options."""
    parser = argparse.ArgumentParser(
        prog="review-roast",
        description=(
            "Lighthearted, zero-dependency checkup cards for academic peer reviews. "
            "Supports files, directories, stdin pipes, interactive paste, "
            "and an optional LLM pass."
        ),
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        help=(
            "Review file(s), directory, or '-' for stdin. "
            "Omit to read piped stdin or enter interactive paste mode."
        ),
    )
    parser.add_argument(
        "--paste",
        action="store_true",
        help="Interactively paste review text in the terminal (end with Ctrl-D / Ctrl-Z).",
    )
    parser.add_argument(
        "--lang",
        choices=("en", "zh"),
        default="en",
        help="Output language (default: en).",
    )
    parser.add_argument(
        "--format",
        dest="fmt",
        choices=("terminal", "share", "md", "json"),
        default="terminal",
        help="Output format: terminal card, share (short text without review details), excerpt-free Markdown, or JSON (default: terminal).",
    )
    parser.add_argument(
        "--show-evidence",
        action="store_true",
        help="Show short local source excerpts in terminal output (disallowed with --format md/json).",
    )
    parser.add_argument(
        "--emit-prompt",
        action="store_true",
        help="Print one LLM prompt per review (zero API keys; includes the review text).",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Send each review to an LLM for the findings that need judgment. With --web, add a button that does this for one review.",
    )
    parser.add_argument(
        "--llm-rules",
        type=Path,
        default=RULES_PATH,
        metavar="FILE",
        help="Markdown file with the rules for --llm and --emit-prompt (default: the built-in llm_rules.md).",
    )
    parser.add_argument(
        "--allow-llm-export",
        action="store_true",
        help="Explicitly allow free-form --llm output in --format md/json exports.",
    )
    parser.add_argument(
        "--provider",
        choices=PROVIDERS,
        default=None,
        help=f"LLM provider for --llm (default: {DEFAULT_PROVIDER}). Each one reads its own key, such as GEMINI_API_KEY.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model name for --llm (default: REVIEW_ROAST_MODEL, or a small model of the provider).",
    )
    parser.add_argument(
        "--api-base",
        default=None,
        help="Base URL of any other OpenAI-compatible API for --llm. Uses REVIEW_ROAST_API_KEY.",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Launch the local loopback-only Web UI (127.0.0.1) in your browser.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help="Local port for --web (0 picks a free port; default: %(default)s).",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not automatically open a browser window when using --web.",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI colors in terminal output.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def run(
    argv: Sequence[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    parser_fn: Callable[[str], list[ReviewBlock]] = parse_reviews,
    analyzer_fn: Callable[[ReviewBlock], ReviewReport] = analyze_review,
    llm_caller=call_llm,
    web_server_fn: Callable[..., int] = serve_web,
) -> int:
    """Run the command line with replaceable streams and collaborators, and return an exit code."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr

    arg_parser = build_parser()
    try:
        args = arg_parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    llm_rules = None
    if args.llm or args.emit_prompt or args.web:
        try:
            llm_rules = load_llm_rules(args.llm_rules)
        except (OSError, ValueError) as exc:
            err_stream.write(f"Error: {exc}\n")
            return 2

    llm_target: LlmTarget | None = None
    if args.llm:
        try:
            llm_target = resolve_llm_target(
                provider=args.provider, api_base=args.api_base, model=args.model
            )
        except RuntimeError as exc:
            err_stream.write(f"Error: {exc}\n")
            return 2
    elif args.provider:
        err_stream.write("Error: --provider only works together with --llm.\n")
        return 2

    if args.web:
        if args.inputs or args.paste or args.emit_prompt:
            err_stream.write(
                "Error: --web launches the local browser UI and cannot be combined with files, --paste or --emit-prompt.\n"
            )
            return 2
        return web_server_fn(args.port, not args.no_open, llm_target, llm_rules)

    if args.show_evidence and args.fmt != "terminal":
        err_stream.write(
            "Error: --show-evidence is only allowed in terminal mode so Markdown/JSON exports stay excerpt-free.\n"
        )
        return 2

    if args.emit_prompt and args.llm:
        err_stream.write("Error: choose either --emit-prompt or --llm, not both.\n")
        return 2

    if args.llm and args.fmt in {"md", "json"} and not args.allow_llm_export:
        err_stream.write(
            "Error: --llm free-form text is kept out of Markdown/JSON exports by default "
            "(pass --allow-llm-export to opt in explicitly).\n"
        )
        return 2

    try:
        sources = load_sources(
            args.inputs,
            stdin=in_stream,
            stderr=err_stream,
            paste=args.paste,
            lang=args.lang,
        )
    except (OSError, FileNotFoundError, ValueError, RuntimeError) as exc:
        err_stream.write(f"Error: {exc}\n")
        return 2

    if not args.emit_prompt and not args.llm and any(is_chinese(src.text) for src in sources):
        err_stream.write(f"{get_ui(args.lang)['chinese_hint']}\n")

    analyzed: list[tuple[str, ReviewBlock, ReviewReport]] = []
    comparisons: dict[str, Comparison] = {}
    for src in sources:
        blocks = parser_fn(src.text)
        reports = vary_quips(blocks, [analyzer_fn(block) for block in blocks])
        analyzed.extend(
            (src.label, block, report) for block, report in zip(blocks, reports, strict=False)
        )
        comparisons[src.label] = compare_reviews(blocks)

    if args.emit_prompt:
        if not analyzed:
            out_stream.write("No reviews found in input.\n")
            return 0
        err_stream.write(
            "Note: --emit-prompt includes the review text; avoid pasting confidential reviews into third-party web UIs.\n"
        )
        prompts: list[str] = []
        multi_source = len(sources) > 1
        for label, block, report in analyzed:
            prompt, _ = build_roast_prompt(block, report, lang=args.lang, rules=llm_rules)
            header = (
                f"=== {label} :: {report.review_id} ==="
                if multi_source
                else f"=== {report.review_id} ==="
            )
            prompts.append(f"{header}\n{prompt}")
        out_stream.write("\n\n".join(prompts) + "\n")
        return 0

    items: list[RenderItem] = []
    if llm_target and analyzed:
        err_stream.write(
            f"Note: --llm sends the text of each review to '{llm_target.host}' ({llm_target.model}).\n"
        )
    for label, block, report in analyzed:
        overlay: LlmOverlay | None = None
        if llm_target:
            try:
                overlay = run_llm_overlay(
                    block,
                    report,
                    llm_target,
                    lang=args.lang,
                    caller=llm_caller,
                    rules=llm_rules,
                )
                if overlay.warning:
                    err_stream.write(f"Warning ({report.review_id}): {overlay.warning}\n")
            except LlmError as exc:
                err_stream.write(f"Warning ({report.review_id}): {exc} Showing the offline card.\n")
                if exc.permanent:
                    llm_target = None
        items.append(RenderItem(report=report, source_label=label, llm=overlay))

    is_tty = bool(getattr(out_stream, "isatty", lambda: False)())
    use_color = args.fmt == "terminal" and is_tty and not args.no_color

    rendered = render_items(
        items,
        fmt=args.fmt,
        lang=args.lang,
        show_evidence=args.show_evidence,
        use_color=use_color,
        group_by_source=len(sources) > 1,
        comparisons=comparisons,
    )
    out_stream.write(rendered + "\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line as the `review-roast` program."""
    return run(argv)

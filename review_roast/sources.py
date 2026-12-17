"""Input loaders: files, directories, stdin and interactive paste."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

_SUPPORTED_EXTS = {".md", ".txt", ".text"}


@dataclass(frozen=True)
class SourceInput:
    """One logical input unit: a file, or a stdin or paste stream."""

    label: str
    text: str


def read_interactive_paste(stdin: TextIO, stderr: TextIO, *, lang: str = "en") -> SourceInput:
    """Prompt user on stderr and read pasted review text until EOF."""
    if lang == "zh":
        prompt = "请直接粘贴英文评审，粘贴完成后按 Ctrl-D（Windows 按 Ctrl-Z 后回车）开始体检：\n"
    else:
        prompt = "Paste an English review below, then press Ctrl-D (Ctrl-Z + Enter on Windows) to roast:\n"
    stderr.write(prompt)
    stderr.flush()
    return SourceInput(label="paste", text=stdin.read())


def load_sources(
    input_args: Sequence[str],
    *,
    stdin: TextIO,
    stderr: TextIO,
    paste: bool = False,
    lang: str = "en",
) -> list[SourceInput]:
    """Load review sources from files, directories, stdin, or interactive paste."""
    sources: list[SourceInput] = []

    if paste:
        if input_args:
            raise ValueError("Cannot combine --paste with file or directory arguments.")
        sources.append(read_interactive_paste(stdin, stderr, lang=lang))
        return sources

    if not input_args:
        is_tty = bool(getattr(stdin, "isatty", lambda: False)())
        if is_tty:
            sources.append(read_interactive_paste(stdin, stderr, lang=lang))
        else:
            sources.append(SourceInput(label="stdin", text=stdin.read()))
        return sources

    for raw in input_args:
        if raw == "-":
            sources.append(SourceInput(label="stdin", text=stdin.read()))
            continue

        path = Path(raw)
        if path.is_dir():
            files = sorted(
                p for p in path.iterdir() if p.is_file() and p.suffix.lower() in _SUPPORTED_EXTS
            )
            if not files:
                raise FileNotFoundError(f"No .md/.txt review files found in directory: {raw}")
            for child in files:
                sources.append(
                    SourceInput(
                        label=child.name,
                        text=child.read_text(encoding="utf-8", errors="replace"),
                    )
                )
            continue

        if not path.is_file():
            raise FileNotFoundError(f"Input file not found: {raw}")
        sources.append(
            SourceInput(
                label=path.name,
                text=path.read_text(encoding="utf-8", errors="replace"),
            )
        )

    return sources

"""Unit tests for copy catalog completeness, rendering, privacy boundary, and CLI."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from review_roast.cli import run
from review_roast.copy_catalog import ARCHETYPE_COPY, RULE_COPY, SUPPORTED_LANGS
from review_roast.models import (
    ALL_RULE_IDS,
    ARCHETYPE_IDS,
    Finding,
    ReviewBlock,
    ReviewReport,
)
from review_roast.render import render_reports, report_to_dict
from review_roast.rules import vary_quips


def _sample_report() -> ReviewReport:
    return ReviewReport(
        review_id="Review #1",
        source_format="hotcrp",
        verdict="Weak reject",
        findings=(
            Finding(
                rule_id="wishlist_rebuttal_scope",
                theme="wishlist",
                severity=2,
                lines=(18,),
                meta={"demand": "user study"},
                excerpt="SECRET_VERBATIM_SNIPPET_RUN_USER_STUDY_NOW",
            ),
            Finding(
                rule_id="criterion_score_tension",
                theme="tension",
                severity=2,
                lines=(5, 22),
                meta={"criterion": "Rigor", "score_label": "Excellent"},
                excerpt="SECRET_VERBATIM_SNIPPET_RIGOR_BROKEN",
            ),
            Finding(
                rule_id="detail_artifact_check",
                theme="detail",
                severity=1,
                lines=(31,),
                excerpt="SECRET_VERBATIM_SNIPPET_README_MISSING",
            ),
            Finding(
                rule_id="paste_latex_leak",
                theme="paste_craft",
                severity=1,
                lines=(11,),
                excerpt="SECRET_VERBATIM_SNIPPET_LATEX_LEAK",
            ),
        ),
        archetype_id="wishlist_wizard",
    )


class CopyCatalogTests(unittest.TestCase):
    def test_all_rules_and_archetypes_exist_in_all_languages(self) -> None:
        for lang in SUPPORTED_LANGS:
            self.assertTrue(ALL_RULE_IDS.issubset(RULE_COPY[lang].keys()))
            self.assertTrue(set(ARCHETYPE_IDS).issubset(ARCHETYPE_COPY[lang].keys()))
            for rule_id in ALL_RULE_IDS:
                entry = RULE_COPY[lang][rule_id]
                self.assertTrue(entry.badge.strip())
                self.assertTrue(entry.blurb.strip())
                self.assertTrue(entry.quips and all(quip.strip() for quip in entry.quips))
            for arch_id in ARCHETYPE_IDS:
                arch = ARCHETYPE_COPY[lang][arch_id]
                self.assertTrue(arch.title.strip())
                self.assertTrue(arch.quips and all(quip.strip() for quip in arch.quips))


class RenderTests(unittest.TestCase):
    def test_neighbouring_clean_cards_get_different_stable_quips(self) -> None:
        blocks = [
            ReviewBlock(f"Review #{n}", "plain", None, {}, "Fine tea.", 1) for n in range(1, 5)
        ]
        clean = ReviewReport("Review #1", "plain", None, (), "clean_slate")
        for lang in SUPPORTED_LANGS:
            quips = [
                report_to_dict(report, lang=lang)["quip"]
                for report in vary_quips(blocks, [clean] * 4)
            ]
            self.assertEqual(len(set(quips)), 4)
            again = vary_quips(blocks, [clean] * 4)
            self.assertEqual(quips, [report_to_dict(r, lang=lang)["quip"] for r in again])

    def test_terminal_caps_badges_and_hides_excerpts_by_default(self) -> None:
        report = _sample_report()
        out = render_reports([report], fmt="terminal", lang="en", show_evidence=False)
        self.assertIn("Wishlist Wizard", out)
        self.assertIn("Apparently the rebuttal comes with a recruiting budget.", out)
        self.assertIn("Rebuttal Scope Creep", out)
        self.assertIn("Score-Text Tug of War (Rigor: Excellent; L5, L22)", out)
        self.assertIn("Artifact Detective (L31)", out)
        self.assertIn("Also spotted: Raw LaTeX Leak\n", out)
        self.assertNotIn("SECRET_VERBATIM_SNIPPET", out)

    def test_terminal_show_evidence_reveals_excerpts(self) -> None:
        report = _sample_report()
        out = render_reports([report], fmt="terminal", lang="zh", show_evidence=True)
        self.assertIn("顶会许愿池大师", out)
        self.assertIn("照这个要求，rebuttal 期间还得现招人。", out)
        self.assertIn("SECRET_VERBATIM_SNIPPET_RUN_USER_STUDY_NOW", out)
        self.assertNotIn("SECRET_VERBATIM_SNIPPET_LATEX_LEAK", out)

    def test_markdown_never_includes_excerpts(self) -> None:
        report = _sample_report()
        out = render_reports([report], fmt="md", lang="en", show_evidence=True)
        self.assertIn("### Review #1 — [W] Wishlist Wizard", out)
        self.assertIn("**[roast] Rebuttal Scope Creep**", out)
        self.assertIn("**[credit] Artifact Detective**", out)
        self.assertNotIn("SECRET_VERBATIM_SNIPPET", out)

    def test_clean_slate_with_detail_badges_keeps_badges_and_no_roast(self) -> None:
        report = ReviewReport(
            review_id="Review #2",
            source_format="easychair",
            verdict="Accept",
            findings=(
                Finding(
                    rule_id="detail_line_anchor",
                    theme="detail",
                    severity=1,
                    lines=(14, 29),
                ),
            ),
            archetype_id="clean_slate",
        )
        out_en = render_reports([report], fmt="terminal", lang="en")
        self.assertIn("No Roast Today", out_en)
        self.assertIn("Line-Number Sniper (L14, L29)", out_en)
        self.assertIn("Rare sighting", out_en)

        out_zh = render_reports([report], fmt="md", lang="zh")
        self.assertIn("今天放过这位审稿人", out_zh)
        self.assertIn("精确到行", out_zh)

    def test_clean_slate_empty_findings(self) -> None:
        report = ReviewReport(
            review_id="Review #1",
            source_format="plain",
            verdict=None,
            findings=(),
            archetype_id="clean_slate",
        )
        out = render_reports([report], fmt="terminal", lang="en")
        self.assertIn("No Roast Today", out)
        self.assertIn("Nothing to roast in this one.", out)

    def test_markdown_footer_is_not_a_heading_underline(self) -> None:
        report = ReviewReport("Review #1", "plain", None, (), "clean_slate")
        self.assertIn("\n\n---\n", render_reports([report], fmt="md"))

    def test_empty_reports_message(self) -> None:
        self.assertIn("No reviews found", render_reports([], fmt="terminal", lang="en"))
        self.assertIn("未识别到评审", render_reports([], fmt="md", lang="zh"))


class CliTests(unittest.TestCase):
    def _fake_parser(self, text: str) -> list[ReviewBlock]:
        if not text.strip():
            return []
        return [
            ReviewBlock(
                review_id="Review #1",
                source_format="plain",
                verdict="Weak accept",
                criteria={},
                text=text,
                line_offset=1,
            )
        ]

    def _fake_analyzer(self, block: ReviewBlock) -> ReviewReport:
        return _sample_report()

    def test_cli_reads_stdin_and_file(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run(
            ["--lang", "zh"],
            stdin=io.StringIO("Some synthetic review text."),
            stdout=stdout,
            stderr=stderr,
            parser_fn=self._fake_parser,
            analyzer_fn=self._fake_analyzer,
        )
        self.assertEqual(code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn("顶会许愿池大师", stdout.getvalue())

        with tempfile.TemporaryDirectory() as tmpdir:
            sample_file = Path(tmpdir) / "rev.txt"
            sample_file.write_text("Synthetic review text.", encoding="utf-8")
            stdout2 = io.StringIO()
            stderr2 = io.StringIO()
            code2 = run(
                [str(sample_file), "--format", "md"],
                stdin=io.StringIO(""),
                stdout=stdout2,
                stderr=stderr2,
                parser_fn=self._fake_parser,
                analyzer_fn=self._fake_analyzer,
            )
            self.assertEqual(code2, 0)
            self.assertIn("### Review #1", stdout2.getvalue())

    def test_cli_blocks_show_evidence_with_markdown(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run(
            ["--format", "md", "--show-evidence"],
            stdin=io.StringIO("Synthetic review"),
            stdout=stdout,
            stderr=stderr,
            parser_fn=self._fake_parser,
            analyzer_fn=self._fake_analyzer,
        )
        self.assertEqual(code, 2)
        self.assertIn("--show-evidence", stderr.getvalue())

    def test_cli_missing_file_returns_2(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = run(
            ["/nonexistent/path/review.txt"],
            stdin=io.StringIO(""),
            stdout=stdout,
            stderr=stderr,
            parser_fn=self._fake_parser,
            analyzer_fn=self._fake_analyzer,
        )
        self.assertEqual(code, 2)
        self.assertIn("Input file not found", stderr.getvalue())

    def test_cli_web_launches_server_and_rejects_conflicting_flags(self) -> None:
        called: list[tuple] = []

        def fake_web(port, open_browser, llm, llm_rules) -> int:
            called.append((port, open_browser, llm and (llm.host, llm.model)))
            return 0

        code = run(
            ["--web", "--port", "9090", "--no-open"],
            stdin=io.StringIO(""),
            stdout=io.StringIO(),
            stderr=io.StringIO(),
            web_server_fn=fake_web,
        )
        self.assertEqual(code, 0)
        self.assertEqual(called, [(9090, False, None)])

        options = ["--web", "--llm", "--api-base", "https://llm.example/v1", "--model", "toast-1"]
        for key, expected in (("k", 0), ("", 2)):
            with mock.patch.dict("os.environ", {"REVIEW_ROAST_API_KEY": key}):
                code = run(options, stderr=io.StringIO(), web_server_fn=fake_web)
            self.assertEqual(code, expected)
        self.assertEqual(called[1:], [(8765, True, ("llm.example", "toast-1"))])

        err = io.StringIO()
        code2 = run(
            ["--web", "--paste"],
            stdin=io.StringIO(""),
            stdout=io.StringIO(),
            stderr=err,
            web_server_fn=fake_web,
        )
        self.assertEqual(code2, 2)
        self.assertIn("--web", err.getvalue())


if __name__ == "__main__":
    unittest.main()

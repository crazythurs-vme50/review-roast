"""Contradictions between invented reviews of the same paper."""

import io
import json
import unittest
from pathlib import Path

from review_roast.cli import run
from review_roast.conflicts import find_conflicts, find_shared_targets
from review_roast.copy_catalog import CONFLICT_COPY
from review_roast.models import CONFLICT_AXES
from review_roast.parser import parse_reviews

PANEL = Path(__file__).parents[1] / "review_roast/examples" / "toaster_panel.txt"


def panel(*bodies):
    return "\n".join(
        f"Review #{n}\n=====\nOverall merit: 3\n\n{body}\n" for n, body in enumerate(bodies, 1)
    )


def axes(*bodies):
    return [c.axis for c in find_conflicts(parse_reviews(panel(*bodies)))]


class ConflictTests(unittest.TestCase):
    def test_opposite_statements(self):
        for axis, praise, criticism in (
            ("soundness", "The approach is sound.", "The approach is unsound."),
            ("soundness", "+ Technically sound design", "The proof is not correct."),
            ("novelty", "A novel method for folding.", "- Limited novelty"),
            ("novelty", "The idea is original.", "The work is not novel."),
            ("evaluation", "The evaluation is thorough.", "The experiments are not convincing."),
            ("clarity", "The paper is well written.", "The paper is hard to follow."),
            ("clarity", "The writing is clear.", "The paper is not well written."),
            ("significance", "This is an important problem.", "- Unclear motivation"),
        ):
            with self.subTest(praise=praise, criticism=criticism):
                self.assertEqual(axes(praise, criticism), [axis])
                self.assertEqual(axes(criticism, praise), [axis])
                self.assertEqual(axes(praise, praise), [])

    def test_words_about_the_topic_are_not_opinions(self):
        critic = "The approach is unsound. Limited novelty. The evaluation is weak."
        for text in (
            "The tool rejects sound proofs.",
            "It is unclear whether the approach is sound.",
            "The approach is sound?",
            "The toast is somewhat novel, in a breakfast sense.",
            "The authors claim the approach is sound.",
            "A more comprehensive evaluation would help.",
            "Paper summary\n-------------\nThe paper presents a novel framework.",
        ):
            with self.subTest(text=text):
                self.assertEqual(axes(text, critic), [])

    def test_mixed_review_takes_no_side(self):
        mixed = "The paper is well written. The paper is hard to follow."
        self.assertEqual(axes(mixed, "The paper is well written."), [])
        self.assertEqual(axes(mixed, "The paper is hard to follow."), [])

    def test_ratings_outrank_text_and_keep_their_lines(self):
        source = (
            "Review #A\n=====\nRigor: 5 (Excellent)\n\nFine.\n"
            "Review #B\n=====\nRigor: 1 (Poor)\n\nThe approach is sound.\n"
        )
        (conflict,) = find_conflicts(parse_reviews(source))
        self.assertEqual(conflict.positive[0].rating, "Rigor: Excellent")
        self.assertEqual(conflict.positive[0].lines, (3,))
        self.assertEqual(conflict.negative[0].lines, (8,))

    def test_verdict_needs_a_real_gap(self):
        def verdicts(*labels):
            source = "".join(
                f"Review #{n}\n===\nVerdict: {v}\n\nOk.\n" for n, v in enumerate(labels)
            )
            return [c.axis for c in find_conflicts(parse_reviews(source))]

        self.assertEqual(verdicts("Accept", "Reject"), ["verdict"])
        self.assertEqual(verdicts("Accept", "Weak reject"), [])
        self.assertEqual(verdicts("Weak accept", "Weak reject"), [])
        self.assertEqual(verdicts("Strong accept", "Borderline"), [])

    def test_milder_verdict_gap_joins_other_conflicts(self):
        source = (
            "Review #A\n===\nVerdict: Accept\n\nThe approach is sound.\n"
            "Review #B\n===\nVerdict: Weak reject\n\nThe approach is unsound.\n"
        )
        found = [conflict.axis for conflict in find_conflicts(parse_reviews(source))]
        self.assertEqual(found, ["soundness", "verdict"])

    def test_single_review_has_no_opponent(self):
        self.assertEqual(axes("The approach is sound. The approach is unsound."), [])


class ShareTests(unittest.TestCase):
    def test_posted_text_names_no_review_verdict_or_theorem(self):
        source = panel("The approach is sound. Theorem 7.", "The approach is unsound. Theorem 7.")
        out = io.StringIO()
        run(["--format", "share"], stdin=io.StringIO(source), stdout=out, stderr=io.StringIO())
        self.assertIn("Reviewers at Odds", out.getvalue())
        self.assertIn("Great Minds", out.getvalue())
        self.assertNotRegex(out.getvalue(), r"Review #|Theorem 7|L\d|Accept|Reject")


class SharedTargetTests(unittest.TestCase):
    def targets(self, *bodies):
        found = find_shared_targets(parse_reviews(panel(*bodies)))
        return [(item.target, len(item.stances)) for item in found]

    def test_results_named_by_several_reviews(self):
        bodies = ("Theorem 1 looks wrong. Lemma 2 too.", "theorem 1 fails.", "Lemma~2. Theorem 1.")
        self.assertEqual(self.targets(*bodies), [("Theorem 1", 3), ("Lemma 2", 2)])

    def test_sections_single_reviews_and_summaries_are_ignored(self):
        self.assertEqual(self.targets("Section 2, Table 1.", "Section 2, Table 1."), [])
        self.assertEqual(self.targets("Theorem 1. Theorem 1.", "Theorem 11."), [])
        summary = "Paper summary\n----------\nTheorem 1 bounds the toast."
        self.assertEqual(self.targets(summary, "Theorem 1 fails."), [])


class ConflictOutputTests(unittest.TestCase):
    def output(self, *options):
        out = io.StringIO()
        self.assertEqual(run([str(PANEL), *options], stdin=io.StringIO(), stdout=out), 0)
        return out.getvalue()

    def test_copy_covers_every_axis(self):
        for table in CONFLICT_COPY.values():
            self.assertEqual(set(table), set(CONFLICT_AXES))

    def test_every_format_shows_conflicts_without_excerpts(self):
        for options in ([], ["--format", "md"], ["--format", "json"]):
            card = self.output(*options)
            self.assertIn("Reviewers at Odds", card)
            self.assertNotIn("unsound,", card)
            self.assertNotIn("toast does not", card)
        self.assertIn("is technically unsound", self.output("--show-evidence"))
        (conflict,) = json.loads(self.output("--format", "json"))["panels"]
        self.assertEqual(
            [topic["topic"] for topic in conflict["topics"]],
            ["Soundness", "Novelty", "Evaluation", "Clarity", "Verdict"],
        )

    def test_reviews_in_different_files_are_not_compared(self):
        files = ["examples/hotcrp_bundle.txt", "examples/next_paper.txt"]
        out = io.StringIO()
        paths = [str(PANEL.parents[1] / name) for name in files]
        self.assertEqual(run([*paths, "--format", "json"], stdin=io.StringIO(), stdout=out), 0)
        self.assertEqual(json.loads(out.getvalue())["panels"], [])


if __name__ == "__main__":
    unittest.main()

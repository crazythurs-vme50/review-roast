"""Rule boundaries, ranking, and end-to-end checks on invented reviews."""

import io
import unittest
from pathlib import Path

from review_roast.cli import run
from review_roast.models import ALL_RULE_IDS, ARCHETYPE_IDS
from review_roast.parser import parse_reviews
from review_roast.rules import analyze_review


def report(text):
    (block,) = parse_reviews(text)
    return analyze_review(block)


def ids(text):
    """Return the roasts and credits. Notes have their own tests."""
    return [item.rule_id for item in report(text).findings if item.theme != "note"]


class RuleTests(unittest.TestCase):
    def test_delimiters_and_bold(self):
        for text in (r"\(x\)", "\\[\nx\n\\]"):
            self.assertEqual(ids(text), ["paste_latex_leak"])
        for text in ("**Title. **Text", "1.**Bold**", "** Bad**"):
            self.assertEqual(ids(text), ["paste_markdown_glitch"])
        for text in ("English，中文。", "**Good** and **fine**", "1. **Good**", r"\(x\]"):
            self.assertEqual(ids(text), [])

    def test_repetition_is_normalized_and_deduped(self):
        phrase = "A small flock of paper cranes flew across the lab."
        (item,) = report(f"{phrase}\n{phrase.upper().replace(' ', '  ')}\n{phrase}").findings
        self.assertEqual((item.rule_id, item.lines), ("deja_vu", (1, 2)))
        self.assertEqual(ids("Good.\nGood."), [])
        self.assertEqual(ids(phrase + "\n" + phrase.replace("lab", "desk")), [])

    def test_repeated_paragraph_with_short_sentences(self):
        paragraph = "Fold the page. Wait a moment. Tap twice. Watch it fly."
        self.assertEqual(ids(f"{paragraph}\n\n{paragraph}"), ["deja_vu"])

    def test_repetition_across_sections_is_quiet(self):
        question = "Why does the paper crane refuse to fly when the window is open?"
        for text in (
            f"Weaknesses\n----------\n{question}\n\nQuestions for authors\n-----\n{question}",
            f"Weaknesses:\n{question}\n\nQuestions:\n{question}",
            f"## Weaknesses\n\n{question}\n\n## Questions\n\n{question}",
            f"Weaknesses\n\n{question}\n\nQuestions to the authors\n\n{question}",
            f"--- Weaknesses ---\n\n{question}\n\n--- Questions ---\n\n{question}",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), [])
        pasted_twice = f"Weaknesses\n----------\n{question}\n\nWeaknesses\n----------\n{question}"
        self.assertEqual(ids(pasted_twice), ["deja_vu"])

    def test_bingo_exact_thresholds(self):
        phrase = "It remains unclear whether "
        text = "\n".join(phrase + f"{i} is enough." for i in range(4))
        self.assertEqual(ids(text), ["boilerplate_bingo"])
        self.assertEqual(ids(text.rsplit("\n", 1)[0]), [])
        two = "Well-structured and clearly written. It remains unclear whether tea helps."
        self.assertEqual(ids(two), [])
        self.assertEqual(ids(two + " The authors are encouraged to try."), ["boilerplate_bingo"])

    def test_tension_must_match_criterion_and_include_both_lines(self):
        (item,) = report("Review #TEA\nClarity: 1 (Poor)\n\nThe clarity is excellent.").findings
        self.assertEqual(item.rule_id, "criterion_score_tension")
        self.assertEqual(item.lines, (2, 4))
        self.assertEqual(item.meta, {"criterion": "Clarity", "score_label": "Poor"})
        for text in (
            "Verdict: Reject\nThe clarity is excellent.",
            "Rigor: Excellent\nThe novelty is weak.",
            "Rigor: 5\nThe rigor is poor.",
            "Rigor: Excellent\nThe experimental design is not flawed.",
            "Rigor: Excellent\nI have no rigor concerns.",
            "Rigor: Excellent\nThe work does not lack rigor.",
            "Novelty: High\nThere is no lack of novelty.",
        ):
            self.assertEqual(ids(text), [])

    def test_mandatory_work_and_rebuttal_precedence(self):
        for text in (
            "Run a user study before rebuttal.",
            "Comments:\nRun a user study before rebuttal.",
            "In the rebuttal, please conduct a user study.",
            "The authors must run a user\nstudy during the author response.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), ["wishlist_rebuttal_scope"])
        self.assertEqual(ids("You must re-annotate the entire dataset."), ["wishlist_new_paper"])
        self.assertEqual(ids("Please test five more model families."), ["wishlist_new_paper"])

    def test_suggestions_and_small_requests_are_quiet(self):
        for text in (
            "A user study could be future work.",
            "Please consider a user study in future work.",
            "No need to run a user study in the rebuttal.",
            "The authors must not run a user study.",
            "Please clarify the sample size before rebuttal.",
            "The authors must describe the existing user study.",
            "The authors must provide a citation for the user study.",
            "The user study was helpful. Please add a legend.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), [])

    def test_detail_only_card_aggregates_anchors(self):
        result = report("Line 4 and Fig. 2.\nI ran the code.\nSee §3.2 and Table 1.\nL9 is odd.")
        self.assertEqual(result.archetype_id, "clean_slate")
        artifact, anchor = result.findings
        self.assertEqual((artifact.rule_id, artifact.lines), ("detail_artifact_check", (2,)))
        self.assertEqual((anchor.rule_id, anchor.lines), ("detail_line_anchor", (1, 3, 4)))
        self.assertEqual(ids("Please add a README."), [])
        self.assertEqual(ids("Line 4, Fig. 2, and §3.2.\nSee line 8 of the README."), [])

    def test_sort_visibility_and_archetype_precedence(self):
        text = (
            "Rigor: Excellent\nI checked the README.\n"
            "The rigor is poor.\nRun a user study before rebuttal.\n"
            "1.**Bold** and \\(x\\).\n1.**Again**\nTable 1.\nTable 2.\nTable 3."
        )
        result = report(text)
        self.assertEqual(result, report(text))
        self.assertEqual(result.archetype_id, "wishlist_wizard")
        self.assertEqual(
            ids(text),
            [
                "criterion_score_tension",
                "wishlist_rebuttal_scope",
                "paste_latex_leak",
                "paste_markdown_glitch",
                "detail_artifact_check",
                "detail_line_anchor",
            ],
        )
        self.assertEqual(result.findings[3].lines, (5,))
        text = (
            "Well-structured and clearly written. It remains unclear whether tea helps. "
            "The authors are encouraged to try.\n1.**Bold** and \\(x\\).\nLine 5.\nLine 6.\nLine 7."
        )
        self.assertEqual(report(text).archetype_id, "clipboard_alchemist")

    def test_no_badges(self):
        result = report("A delightful result.")
        self.assertEqual((result.archetype_id, result.findings), ("clean_slate", ()))


class AttitudeTests(unittest.TestCase):
    def test_habits_count_from_the_second_time(self):
        for rule, first, second in (
            ("obvious_in_hindsight", "The result is not very surprising.", "This is common sense."),
            ("fortune_teller", "I suspect a kite would win.", "It will soon be outdated."),
            ("free_tutoring", "Explain what a kite is.", 'Please clarify what "wind" means.'),
        ):
            with self.subTest(rule=rule):
                self.assertEqual(ids(first), [])
                self.assertEqual(ids(second), [])
                (item,) = report(f"{first}\n{second}").findings
                self.assertEqual((item.rule_id, item.lines), (rule, (1, 2)))
                self.assertEqual(report(f"{first}\n{second}").archetype_id, "seen_it_all")

    def test_lookalikes_are_quiet(self):
        for text in (
            "The result is surprising. The proof is not trivial.",
            "The steps are straightforward to follow. The tool is straightforward to use.",
            "Please explain what changed. Please explain what the authors measured.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), [])

    def test_empty_question_list_after_a_reject(self):
        def review(verdict, questions):
            return f"Verdict: {verdict}\n\nToo windy.\n\nQuestions for authors\n-----\n{questions}"

        for answer in ("None", "No questions.", "- N/A"):
            self.assertEqual(ids(review("Weak reject", answer)), ["silent_reject"])
        self.assertEqual(ids(review("Accept", "None")), [])
        self.assertEqual(ids(review("Reject", "None of the kites flew. Why?")), [])
        self.assertEqual(ids(review("Reject", "None\nActually, why a kite?")), [])

    def test_artifact_files(self):
        (item,) = report("See kite.py and data/wind.json.").findings
        self.assertEqual((item.rule_id, item.meta), ("detail_artifact_dig", {"count": "2"}))
        self.assertEqual(ids("See kite.py. Again kite.py, e.g. here."), [])


class SpellingTests(unittest.TestCase):
    def test_both_spellings(self):
        for text in (
            "The behaviour is odd.\nThis behavior is odd.",
            "Formalise it. The formalization is short.",
            "The organised fork has a nice color and labeled behavior.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), ["spelling_mix"])

    def test_consistent_or_unclear_spelling(self):
        for text in (
            "The behaviour and colour are organised.",
            "The behavior and color are organized.",
            "The behaviour is optimized and formalized.",  # Oxford spelling
            "The artifact shows its behaviour.",
            "We revise, advise and exercise. The size is precise.",
            "The centre has one color.",
            "Collaborators elaborate on colorations in the laboratory behaviour.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), [])


class NoteTests(unittest.TestCase):
    def notes(self, body):
        text = f"Overall merit: 3 (Weak accept)\n\n{body}"
        return [item.rule_id for item in report(text).findings if item.theme == "note"]

    def test_length(self):
        self.assertEqual(self.notes("Tea."), ["short_read"])
        self.assertEqual(self.notes("tea " * 300), [])
        self.assertEqual(self.notes("tea " * 1600), ["long_read"])
        self.assertEqual(report("Tea.").findings, ())

    def test_tone(self):
        filler = "tea " * 300
        for rule, phrase, few, many in (
            ("many_questions", "Why? ", 9, 10),
            ("hedged", "It might work. ", 5, 6),
            ("polite", "Thank you. ", 4, 5),
        ):
            with self.subTest(rule=rule):
                self.assertEqual(self.notes(filler + phrase * few), [])
                self.assertEqual(self.notes(filler + phrase * many), [rule])

    def test_notes_never_change_the_reviewer_type(self):
        self.assertEqual(report("Verdict: Accept\n\nTea.").archetype_id, "clean_slate")


class PipelineTests(unittest.TestCase):
    def test_examples_cover_catalog(self):
        expected = {
            "wishlist_wizard.txt": ["wishlist_wizard"],
            "hotcrp_bundle.txt": ["split_verdict", "clean_slate"],
            "easychair_bundle.txt": ["clipboard_alchemist", "cyber_formalist"],
            "next_paper.txt": ["wishlist_wizard"],
            "toaster_panel.txt": ["clean_slate", "clean_slate", "clean_slate"],
            "rooster_panel.txt": ["seen_it_all", "clean_slate"],
            "dishwasher_panel.txt": ["clipboard_alchemist", "clean_slate"],
        }
        rules = set()
        archetypes = set()
        for name, cards in expected.items():
            source = (Path(__file__).parents[1] / "review_roast/examples" / name).read_text(
                encoding="utf-8"
            )
            results = [analyze_review(b) for b in parse_reviews(source)]
            self.assertEqual([r.archetype_id for r in results], cards)
            for result in results:
                archetypes.add(result.archetype_id)
                for item in result.findings:
                    rules.add(item.rule_id)
                    self.assertEqual(bool(item.excerpt), bool(item.lines))
                    self.assertEqual(item.lines, tuple(sorted(set(item.lines))))
                    self.assertTrue(all(1 <= n <= len(source.splitlines()) for n in item.lines))
        self.assertEqual(rules, ALL_RULE_IDS - {"long_read"})
        self.assertEqual(archetypes, set(ARCHETYPE_IDS))

    def test_real_cli_default_privacy_and_local_evidence(self):
        source = (
            "Review #PRIVATE_HEADER\nVerdict: Accept PRIVATE_LABEL\n"
            "Run a user study with PRIVATE_BODY before rebuttal.\x1b[31m\n"
            "Comment @PRIVATE_COMMENT\nPRIVATE_OTHER"
        )
        for options in ([], ["--format", "md"], ["--show-evidence"]):
            out = io.StringIO()
            self.assertEqual(run(options, stdin=io.StringIO(source), stdout=out), 0)
            card = out.getvalue()
            self.assertIn("Wishlist Wizard", card)
            self.assertNotIn("\x1b", card)
            self.assertEqual("PRIVATE_BODY" in card, "--show-evidence" in options)
            for token in ("PRIVATE_HEADER", "PRIVATE_LABEL", "PRIVATE_COMMENT", "PRIVATE_OTHER"):
                self.assertNotIn(token, card)


class RecallTests(unittest.TestCase):
    def test_tension_and_details_after_hotcrp_summary(self):
        text = (
            "Review #WIND\nPaper summary\n---\nA flying envelope.\n"
            "Rigor\n---\n4. Excellent\nWeaknesses\n---\n"
            "The experimental validation is deeply unconvincing.\n"
            "Table 4 lists the wrong wind speed.\nTable 5 lists no wind.\nLine 9 sneezes."
        )
        result = report(text)
        self.assertEqual(result.archetype_id, "split_verdict")
        tension, detail = result.findings
        self.assertEqual(tension.lines, (7, 10))
        self.assertEqual(detail.lines, (11, 12, 13))
        self.assertEqual(tension.meta, {"criterion": "Rigor", "score_label": "Excellent"})

    def test_high_rigor_and_novelty_clashes(self):
        for criterion, sentence in (
            ("Rigor", "I question the experimental validity of this comparison."),
            ("Rigor", "I question whether the results are robust."),
            ("Rigor", "This calls into question the robustness of the results."),
            ("Rigor", "I have serious concerns about the experimental design."),
            ("Rigor", "The evaluation remains insufficient."),
            ("Rigor", "The validation is unconvincing."),
            ("Rigor", "Insufficient experimental validation undermines the claims."),
            ("Novelty", "This paper offers limited novelty."),
            ("Novelty", "The method has low novelty."),
            ("Novelty", "The contribution is largely incremental."),
            ("Originality", "The originality is very limited."),
        ):
            with self.subTest(sentence=sentence):
                text = f"{criterion}: Excellent\n{sentence}"
                self.assertEqual(ids(text), ["criterion_score_tension"])
                self.assertEqual(report(text).findings[0].lines, (1, 2))

    def test_wrapped_critique_preserves_both_lines_even_before_rating(self):
        text = "Review #WIND\nThe experimental\nvalidation is insufficient.\nRigor\n-----\nHigh"
        (item,) = report(text).findings
        self.assertEqual(item.lines, (2, 3, 6))

    def test_no_clash_on_other_axes_negation_or_technical_terms(self):
        for text in (
            "Rigor: High\nThe novelty is limited.",
            "Rigor: Excellent\nI do not question the experimental design.",
            "Rigor: Good\nI do not doubt the experimental validity.",
            "Rigor: Good\nThe evaluation is not insufficient.",
            "Rigor: Average\nThe evaluation is insufficient.",
            "Novelty: High\nThe approach is incremental learning with synthetic data.",
            "Novelty: Strong\nThe contribution is not incremental.",
            "Novelty: High\nWe do not claim limited novelty.",
            "Clarity: Excellent\nThe experimental validation is unconvincing.",
            "Verdict: Strong accept\nThe novelty is limited.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), [])

    def test_artifact_word_order_and_boundaries(self):
        for text in (
            "The command is missing from the README.",
            "Scripts for folding the final flap are missing from README.",
            "The replication package is missing a setup script.",
            "The download URL is absent from the repository.",
        ):
            self.assertEqual(ids(text), ["detail_artifact_check"])
        self.assertEqual(ids("Please add a README. The evaluation is missing."), [])
        self.assertEqual(ids("The scripts may be useful."), [])

    def test_conditional_or_direct_large_demands(self):
        for text in (
            "I would happily improve my rating if you conducted a user study.",
            "I will raise my score if they could provide a user study.",
            "I would raise my rating if a user study were included.",
            "Why is there no Coq/Isabelle formalization?",
            "Why was there no formalization of the kettle in Lean?",
            "The tea is lovely, but why is there no mechanized proof in Isabelle?",
            "I would raise the score if the tea were hotter and the user study was finished.",
            "The authors should conduct a large-scale study.",
            "They should run a user study.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), ["wishlist_new_paper"])
        for text in (
            "I would happily raise my score if you add a user study in the rebuttal.",
            "Please also run a full user study before rebuttal.",
        ):
            self.assertEqual(ids(text), ["wishlist_rebuttal_scope"])

    def test_conditional_negatives(self):
        for text in (
            "In future work, the authors should conduct a large-scale study.",
            "One could conduct a user study.",
            "The authors should consider a user study.",
            "The authors should not conduct a user study.",
            "The authors should add a discussion of the user study.",
            "I would raise my score if the authors clarified the user study.",
            "I would happily improve my rating if you added details about the user study.",
            "Why is there no mention of Lean?",
            "A Lean formalization would be nice.",
        ):
            with self.subTest(text=text):
                self.assertEqual(ids(text), [])

    def test_expanded_bingo_and_repeated_phrase_thresholds(self):
        text = (
            "The authors should further explore the lid.\n"
            "A more comprehensive test might help.\n"
            "Think of robustness and generalizability.\n"
            "The seed is missing from the README."
        )
        self.assertEqual(report(text).archetype_id, "cyber_formalist")
        self.assertEqual(report(text).findings[0].lines, (1, 2, 3))
        three = "\n".join(f"Case {n} does not establish flight." for n in range(3))
        self.assertEqual(ids(three), [])
        (item,) = report(three + "\nThis does not establish speed.").findings
        self.assertEqual((item.rule_id, item.meta), ("boilerplate_bingo", {"count": "4"}))

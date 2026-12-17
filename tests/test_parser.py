"""All source strings are synthetic."""

import unittest

from review_roast.parser import parse_reviews


class ParserTests(unittest.TestCase):
    def test_empty_and_blank(self):
        for text in ("", " \n\t", "\ufeff\n", "Review #EMPTY\n====\n"):
            self.assertEqual(parse_reviews(text), [])

    def test_plain_paste_preserves_body_and_inline_references(self):
        text = "Summary:\nSee Review #OTHER for more.\n\nRating: 9\nLine 8 is fine."
        (block,) = parse_reviews(text)
        self.assertEqual((block.review_id, block.source_format), ("Review #1", "plain"))
        self.assertEqual((block.line_offset, block.text), (1, text))
        self.assertIsNone(block.verdict)

    def test_middle_verdicts(self):
        for line, verdict in (("3. Neutral", "Neutral"), ("0 (borderline paper)", "Borderline")):
            (block,) = parse_reviews(f"Review #A\n===\nOverall merit: {line}\n\nTea.")
            self.assertEqual(block.verdict, verdict)

    def test_hotcrp_boundaries_offsets_and_rating_lines(self):
        text = (
            "\ufeffExport\r\nReview #MUG\r\n====\r\nOverall merit\r\n----\r\n"
            "3. Weak accept\r\nRigour\r\n----\r\n5 (Excellent)\r\n\r\n"
            "One.\r\n\r\nTwo.\r\nComment @tea\r\nSkip me.\r\n"
            "Review #CUP\r\nVerdict: Reject\r\nThree.\r\n"
            "Rebuttal Response by Author (draft)\r\nSkip me too."
        )
        first, second = parse_reviews(text)
        self.assertEqual([first.review_id, second.review_id], ["Review #1", "Review #2"])
        self.assertEqual(first.source_format, "hotcrp")
        self.assertEqual((first.verdict, second.verdict), ("Weak accept", "Reject"))
        self.assertEqual(first.criteria, {"Rigor": "Excellent"})
        self.assertEqual(first.criterion_lines, {"Rigor": 9})
        self.assertEqual((first.line_offset, first.text), (11, "One.\n\nTwo."))
        self.assertEqual((second.line_offset, second.text), (18, "Three."))
        self.assertFalse(second.criteria)

    def test_easychair_text_can_be_inline(self):
        a, b = parse_reviews(
            "--- REVIEW 7 ---\nSCORE: -1 (weak reject)\n----- TEXT: First.\n"
            "------ REVIEW 20 ------\nSCORE: 2 (ACCEPT)\n----- TEXT:\nSecond."
        )
        self.assertEqual((a.source_format, b.source_format), ("easychair", "easychair"))
        self.assertEqual((a.verdict, a.line_offset, a.text), ("Weak reject", 3, "First."))
        self.assertEqual((b.verdict, b.line_offset, b.text), ("Accept", 7, "Second."))

    def test_metadata_before_easychair_score(self):
        (block,) = parse_reviews(
            "--- REVIEW 9 ---\nSUBMISSION: synthetic\n--- Overall evaluation ---\n"
            "SCORE: 2 (accept)\n----- TEXT:\nHello."
        )
        self.assertEqual((block.verdict, block.line_offset, block.text), ("Accept", 6, "Hello."))

    def test_unknown_scale_and_untrusted_labels_are_not_echoed(self):
        for value in ("4", "9/10", "Accept SECRET", "1 (Reject) EXTRA"):
            with self.subTest(value=value):
                (block,) = parse_reviews(f"Verdict: {value}\nRigor: 4\nFine.")
                self.assertIsNone(block.verdict)
                self.assertFalse(block.criteria)
                self.assertFalse(block.criterion_lines)

    def test_ambiguous_headers_do_not_split(self):
        for text in (
            "Review #A\nFirst.\nReview #A\nAgain.",
            "Review #A\nFirst.\n--- REVIEW 2 ---\nSecond.",
            "I quote a heading here:\nReview #TEA\nNo other review.",
        ):
            with self.subTest(text=text):
                (block,) = parse_reviews(text)
                self.assertEqual((block.source_format, block.text), ("plain", text))

    def test_stop_only_on_standalone_headers(self):
        (block,) = parse_reviews(
            "Review #TEA\nI read Comment @tea.\n> Rebuttal Response by Author\n"
            "Comment @mug\nRun a user study."
        )
        self.assertEqual(block.text, "I read Comment @tea.\n> Rebuttal Response by Author")

    def test_prose_after_criterion_is_body(self):
        (block,) = parse_reviews("Novelty: Incremental\nClarity: the proof is hard to follow.")
        self.assertEqual(block.criteria, {"Novelty": "Incremental"})
        self.assertEqual(block.criterion_lines, {"Novelty": 1})
        self.assertEqual(block.text, "Clarity: the proof is hard to follow.")

    def test_hotcrp_expertise_does_not_hide_criteria(self):
        (block,) = parse_reviews(
            "Review #A\nReviewer expertise\n----\n3. Expert\nNovelty: Excellent\n"
            "The paper lacks novelty."
        )
        self.assertEqual(block.criterion_lines, {"Novelty": 5})
        self.assertEqual(block.line_offset, 6)

    def test_plain_overall_comment_is_not_lost(self):
        text = "Overall: a lovely result."
        (block,) = parse_reviews(text)
        self.assertEqual(block.text, text)

    def test_hotcrp_mid_review_rubric_preserves_source_positions(self):
        text = (
            "Review #KITE\nPaper summary\n-------------\nA kite sorts mail.\n"
            "Overall merit\n=============\n3. Weak accept\nReviewer expertise\n"
            "------------------\n4. Expert\nRigor\n-----\n\n4 (Excellent)\n"
            "Comments\n--------\nThe evaluation is insufficient.\n"
            "Novelty:\n--------\n3: High\nLine 8 concerns wind speed.\n"
            "Comment @wind\nNovelty\n-------\nPoor\n"
            "Review #BAG\nAn independent review.\nRebuttal Response by Author\n"
            "Overall merit\n------\nReject"
        )
        a, b = parse_reviews(text.replace("\n", "\r\n"))
        self.assertEqual(a.verdict, "Weak accept")
        self.assertEqual(a.criteria, {"Rigor": "Excellent", "Novelty": "High"})
        self.assertEqual(a.criterion_lines, {"Rigor": 14, "Novelty": 20})
        self.assertEqual(a.line_offset, 2)
        for n in (4, 17, 21):
            self.assertEqual(a.text.splitlines()[n - a.line_offset], text.splitlines()[n - 1])
        self.assertNotIn("Expert", a.text)
        self.assertNotIn("Excellent", a.text)
        self.assertIsNone(b.verdict)
        self.assertEqual(b.criteria, {})

    def test_mid_review_only_underlined_explicit_hotcrp_scores(self):
        body = (
            "Summary.\nRigor: Excellent\nNovelty\nHigh\nOverall merit\n---\n5\n"
            "Clarity\n---\n1. Explain the folded corner.\n> Rigor\n> ---\n> Excellent"
        )
        (block,) = parse_reviews("Review #KITE\n" + body)
        self.assertIsNone(block.verdict)
        self.assertEqual(block.criteria, {})
        self.assertEqual(block.text, body)
        for prefix in ("", "--- REVIEW 1 ---\n----- TEXT:\n"):
            (block,) = parse_reviews(prefix + "Summary.\nRigor\n---\nExcellent")
            self.assertEqual(block.criteria, {})

    def test_hotcrp_mixed_prefix_and_late_ratings(self):
        (block,) = parse_reviews(
            "Review #KITE\nNovelty: Strong\nA test.\nRigour\n----\nVery good\n"
            "Overall merit\n----\n2. Weak reject\nClarity\n----"
        )
        self.assertEqual(block.criteria, {"Novelty": "Strong", "Rigor": "Very good"})
        self.assertEqual(block.criterion_lines, {"Novelty": 2, "Rigor": 6})
        self.assertEqual(block.verdict, "Weak reject")

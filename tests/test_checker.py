"""Small, targeted checks on the rules in checker.py and text.py."""

import unittest

from grounded import check
from grounded.text import Number, numbers, split_claims

POLICY = """
## Refunds
Refunds go to the original payment method.
We issue the refund within 5-10 business days after the warehouse receives the item.
Gift cards are not refundable.

## Shipping
Return shipping costs $6.95.
"""


def verdicts(answer, reference=POLICY):
    return [c.verdict for c in check(reference, answer).claims]


class Verdicts(unittest.TestCase):
    def test_restated_line_is_supported(self):
        self.assertEqual(verdicts("Your refund goes to the original payment method."), ["supported"])

    def test_changed_number_is_contradicted(self):
        report = check(POLICY, "Return shipping costs $9.95.")
        self.assertEqual(report.claims[0].verdict, "contradicted")
        self.assertIn("$9.95", report.claims[0].conflicts[0])

    def test_dropped_negation_is_contradicted(self):
        self.assertEqual(verdicts("Gift cards are refundable."), ["contradicted"])

    def test_kept_negation_is_supported(self):
        self.assertEqual(verdicts("Gift cards aren't refundable."), ["supported"])

    def test_invented_detail_is_unsupported(self):
        self.assertEqual(verdicts("We also give you a free tote bag with every return."), ["unsupported"])

    def test_half_right_claim_is_partial_and_says_what_is_missing(self):
        claim = check(POLICY, "Refunds go to the original payment method or to store credit.").claims[0]
        self.assertEqual(claim.verdict, "partial")
        self.assertEqual(claim.not_found, ["store", "credit"])

    def test_heading_words_count_as_context(self):
        # "refund" only appears in the heading above this line
        reference = "## Refunds\nProcessed within 3 days of approval."
        self.assertEqual(verdicts("Refunds are processed within 3 days of approval.", reference), ["supported"])

    def test_filler_is_skipped_not_judged(self):
        report = check(POLICY, "Sorry about that! Gift cards are not refundable. Hope this helps!")
        self.assertEqual([c.verdict for c in report.claims], ["supported"])
        self.assertEqual(report.skipped, ["Sorry about that!", "Hope this helps!"])

    def test_required_fact_left_out(self):
        report = check(POLICY, "Refunds go to the original payment method.", required=["5-10 business days"])
        self.assertEqual(report.overall, "grounded")
        self.assertEqual(report.missing_facts, ["5-10 business days"])

    def test_off_topic_answer(self):
        self.assertEqual(check(POLICY, "Our sofas come in six colours and ship flat-packed.").overall, "off topic")

    def test_empty_reference_is_an_error(self):
        with self.assertRaises(ValueError):
            check("   \n", "Anything.")


class TextHelpers(unittest.TestCase):
    def test_numbers_pick_up_units(self):
        self.assertEqual(numbers("5-10 business days"), {Number(5, "day"), Number(10, "day")})
        self.assertEqual(numbers("costs $6.95"), {Number(6.95, "$")})
        self.assertEqual(numbers("a 10% bonus"), {Number(10, "%")})

    def test_weeks_become_days(self):
        self.assertEqual(numbers("two weeks"), numbers("14 days"))

    def test_compound_sentence_splits_on_new_subject_only(self):
        self.assertEqual(
            split_claims("Contact us within 7 days and we'll send a replacement."),
            ["Contact us within 7 days", "we'll send a replacement."],
        )
        # a plain list stays one claim
        self.assertEqual(len(split_claims("Items must be unused, clean, and boxed.")), 1)


if __name__ == "__main__":
    unittest.main()

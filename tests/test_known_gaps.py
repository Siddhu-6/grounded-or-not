"""Cases where the checker gives the wrong answer, written down as tests.

Each test asserts what a person would say. They are marked expectedFailure, so the
suite stays green today and reports an "unexpected success" if a change fixes one.
"""

import unittest

from grounded import check
from grounded.cases import load_cases

POLICY, _ = load_cases()


def verdict(answer):
    return check(POLICY, answer).claims[0].verdict


class KnownGaps(unittest.TestCase):
    @unittest.expectedFailure
    def test_paraphrase_with_different_words(self):
        # Same meaning as "Refunds go to the original payment method", almost no shared words.
        self.assertEqual(verdict("You'll get your money back on the card you paid with."), "supported")

    @unittest.expectedFailure
    def test_one_wrong_word_in_a_short_claim(self):
        # The policy says you *start* a return there; cancelling is never mentioned.
        # 4 of 5 content words match, which clears the 0.8 bar.
        self.assertNotEqual(verdict("You can cancel a return from the Orders page in your account."), "supported")

    @unittest.expectedFailure
    def test_quantifier_is_ignored(self):
        # The policy says *most* items, and Final Sale items can't be returned at all.
        # "all" and "most" are both stopwords, so this looks fully supported.
        self.assertNotEqual(verdict("All items can be returned within 30 days of delivery."), "supported")

    @unittest.expectedFailure
    def test_negation_that_does_not_flip_meaning(self):
        # "no later than 30 days" means "within 30 days", but it contains "no".
        self.assertNotEqual(verdict("Return it no later than 30 days after delivery."), "contradicted")


if __name__ == "__main__":
    unittest.main()

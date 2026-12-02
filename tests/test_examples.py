"""Runs every case in examples/cases.json and compares against the hand-written labels."""

import unittest

from grounded import check
from grounded.cases import compare, load_cases


class ExampleCases(unittest.TestCase):
    def test_every_case_matches_its_labels(self):
        reference, cases = load_cases()
        self.assertGreaterEqual(len(cases), 3)
        for case in cases:
            with self.subTest(case=case["name"]):
                report = check(reference, case["answer"], case.get("required"))
                self.assertEqual(compare(report, case["expected"]), [])

    def test_the_three_core_cases_cover_each_outcome(self):
        # The brief asks for one supported, one not, and one in between.
        reference, cases = load_cases()
        overall = {c["name"]: check(reference, c["answer"]).overall for c in cases}
        self.assertEqual(overall["supported"], "grounded")
        self.assertEqual(overall["not supported"], "not grounded")
        self.assertEqual(overall["in between"], "partly grounded")


if __name__ == "__main__":
    unittest.main()

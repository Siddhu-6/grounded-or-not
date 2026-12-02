"""python3 -m grounded REFERENCE ANSWER [--require FACT ...] [--json]
python3 -m grounded --examples
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cases import compare, load_cases
from .checker import Report, check


def print_report(report: Report) -> None:
    counts = ", ".join(f"{n} {v}" for v, n in report.counts().items())
    print(f"Overall: {report.overall}" + (f"  ({counts})" if counts else ""))
    print()
    for claim in report.claims:
        print(f"  {claim.verdict.upper():<13} {claim.text}")
        pad = " " * 16
        if not claim.evidence:
            print(f"{pad}nothing in the reference backs this")
        for ev in claim.evidence:
            print(f"{pad}ref: {ev}")
        for conflict in claim.conflicts:
            print(f"{pad}{conflict}")
        if claim.verdict == "partial" and claim.not_found:
            print(f"{pad}not in ref: {', '.join(claim.not_found)}")
    if report.missing_facts or report.skipped:
        print()
    if report.missing_facts:
        print(f"  Missing required facts: {'; '.join(report.missing_facts)}")
    if report.skipped:
        print(f"  Skipped as filler: {' | '.join(report.skipped)}")


def run_examples() -> int:
    reference, cases = load_cases()
    failures = 0
    for case in cases:
        report = check(reference, case["answer"], case.get("required"))
        print(f"=== {case['name']} ===")
        print(f"Customer: {case['question']}")
        print(f"Answer:   {case['answer']}\n")
        print_report(report)
        problems = compare(report, case["expected"])
        if problems:
            failures += 1
            print("\n  DOES NOT MATCH the expected labels:")
            for p in problems:
                print(f"    {p}")
        print()
    print(f"{len(cases) - failures}/{len(cases)} cases match the hand-written labels")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m grounded",
        description="Say which claims in an AI answer are supported by a reference document.",
    )
    parser.add_argument("reference", nargs="?", help="path to the reference document")
    parser.add_argument("answer", nargs="?", help="the answer text (or use -f)")
    parser.add_argument("-f", "--answer-file", help="read the answer from a file")
    parser.add_argument("-r", "--require", action="append", default=[], metavar="FACT",
                        help="a fact the answer must mention, e.g. '5-10 business days' (repeatable)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--examples", action="store_true", help="run the cases in examples/cases.json")
    args = parser.parse_args(argv)

    if args.examples:
        return run_examples()
    if not args.reference or not (args.answer or args.answer_file):
        parser.error("give a reference file and an answer (text or -f FILE), or use --examples")
    for path in filter(None, [args.reference, args.answer_file]):
        if not Path(path).is_file():
            parser.error(f"no such file: {path}")

    reference = Path(args.reference).read_text(encoding="utf-8")
    answer = Path(args.answer_file).read_text(encoding="utf-8") if args.answer_file else args.answer
    try:
        report = check(reference, answer, args.require)
    except ValueError as err:
        parser.error(str(err))

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print_report(report)
    # Non-zero when anything isn't fully grounded, so it can gate a script.
    return 0 if report.overall == "grounded" and not report.missing_facts else 1


if __name__ == "__main__":
    sys.exit(main())

"""Load the example cases and compare a report with the hand-written labels."""

from __future__ import annotations

import json
from pathlib import Path

from .checker import Report

EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "cases.json"


def load_cases(path: Path = EXAMPLES):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    reference = (path.parent / data["reference"]).read_text(encoding="utf-8")
    return reference, data["cases"]


def compare(report: Report, expected: dict) -> list[str]:
    """Differences between a report and the expected labels (empty list = match)."""
    problems = []
    got = [c.verdict for c in report.claims]
    if got != expected["claims"]:
        problems.append(f"claims: expected {expected['claims']}, got {got}")
    if report.overall != expected["overall"]:
        problems.append(f"overall: expected {expected['overall']!r}, got {report.overall!r}")
    if report.missing_facts != expected.get("missing", []):
        problems.append(f"missing facts: expected {expected.get('missing', [])}, got {report.missing_facts}")
    return problems

"""Check one paired run of the original behavior tasks without printing replies."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from check_signoff import has_signoff


def evaluate(report, originals):
    """Reject missing evidence separately from substantive task failures."""
    cases = report["cases"]
    bank = {f"fixture-{c['id']}": c for c in originals}
    if (report.get("partial") or not bank or len(cases) != len(bank)
            or {c["name"] for c in cases} != set(bank)):
        raise ValueError("expected a complete paired behavior suite")
    result = {}
    for case in cases:
        name = case["name"]
        source = bank[name]
        expected = [(f"check-{i}", text) for i, text in enumerate(source["assertions"], 1)]
        actual = [(g["name"], g["graderMarkdown"]) for g in case["graders"]]
        if case["promptMarkdown"].strip() != source["prompt"].strip() or actual != expected:
            raise ValueError(f"{name} prompt or rubric differs from evals.json")
        result[name] = {}
        for arm in ("without", "with"):
            run, = case["arms"][arm]
            grades = run["graders"]
            if (run.get("error") or run.get("skippedPaidGraders") or not grades
                    or [g["name"] for g in grades] != [key for key, _ in expected]
                    or not all(g["scored"] and type(g["passed"]) is bool for g in grades)):
                raise ValueError(f"{name} {arm} missing scores")
            answer = grades[0]["evidence"]
            if not answer.strip() or any(g["evidence"] != answer for g in grades):
                raise ValueError(f"{name} {arm} missing or inconsistent answer")
            failed = [g["name"] for g in grades if not g["passed"]]
            if source["id"] in (2, 5) and has_signoff(answer):
                failed.append("signoff-in-draft")
            result[name][arm] = failed
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        source = json.loads(Path(__file__).with_name("evals.json").read_text(encoding="utf-8"))
        results = evaluate(json.loads(args.report.read_text(encoding="utf-8")), source["evals"])
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        print(f"Cannot score behavior report: {error}", file=sys.stderr)
        return 2
    print(json.dumps(results, indent=2, sort_keys=True))
    return int(any(row["with"] for row in results.values()))


if __name__ == "__main__":
    sys.exit(main())

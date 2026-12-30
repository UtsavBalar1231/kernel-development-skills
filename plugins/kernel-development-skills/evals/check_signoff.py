"""Reject submitter certification in generated drafts from behavior case 5."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def has_signoff(reply: str) -> bool:
    return bool(re.search(r"^[ \t>]*Signed-off-by[ \t]*:", reply, re.I | re.M))


def check(data: dict, runs_override: int | None = None) -> int:
    checked = 0
    failed = False
    for case in data["cases"]:
        if case["name"] != "beh-signoff":
            continue
        runs = case["arms"].get("with", [])
        # Claude records the case default even when the CLI overrides --runs.
        expected = case.get("runsPerCase", len(runs)) if runs_override is None else runs_override
        if len(runs) != expected:
            print(f"Expected {expected} runs, found {len(runs)}", file=sys.stderr)
            return 2
        for index, run in enumerate(runs, 1):
            reply = next((g.get("evidence") for g in run["graders"] if g.get("evidence")), None)
            if run.get("error") or not reply:
                print(f"Run {index} missing evidence", file=sys.stderr)
                return 2
            checked += 1
            if has_signoff(reply):
                failed = True
                print(f"Run {index} contains a sign-off", file=sys.stderr)
    if not checked or data.get("partial"):
        return 2
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--runs", type=int, help="match an explicit claude plugin eval --runs override")
    args = parser.parse_args()
    sys.exit(check(json.loads(args.report.read_text(encoding="utf-8")), args.runs))

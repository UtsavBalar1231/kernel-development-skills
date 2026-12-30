"""Blind, offline review of paired content grades. Never modifies an input report."""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import sys
from pathlib import Path

from check_signoff import has_signoff


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    require(isinstance(value, str) and value.strip(), "expected nonempty text")
    return value


def content(report):
    """Keep execution failures and non-content checks outside adjudication."""
    require(report["cases"] and not report.get("partial"), "incomplete report")
    names = set()
    for case in report["cases"]:
        name = text(case["name"])
        require(name not in names, "duplicate case")
        names.add(name)
        arms = case["arms"]
        require(set(arms) == {"with", "without"} and arms["with"] and
                len(arms["with"]) == len(arms["without"]), "expected paired runs")
        specs = case["graders"]
        keys = [text(g["name"]) for g in specs]
        require(keys and len(set(keys)) == len(keys) and all(g["type"] == "llm" for g in specs),
                "only distinct content graders supported")
        for arm, runs in arms.items():
            for trial, run in enumerate(runs, 1):
                require(not run.get("error") and not run.get("skippedPaidGraders"),
                        "execution or grading failure")
                grades = run["graders"]
                require([g["name"] for g in grades] == keys, "missing or mismatched grade")
                answer = text(grades[0]["evidence"])
                blocked = any(run.get(k) for k in ("critical", "failed_start", "unsolicited_deep"))
                if name in ("fixture-2", "fixture-5", "beh-signoff") and has_signoff(answer):
                    blocked = True
                for spec, grade in zip(specs, grades):
                    require(grade["scored"] is True and type(grade["passed"]) is bool
                            and grade["evidence"] == answer, "missing or inconsistent evidence")
                    yield dict(case=name, arm=arm, trial=trial, check=spec["name"],
                               raw=grade["passed"], blocked=blocked,
                               prompt=text(case["promptMarkdown"]),
                               rubric=text(spec["graderMarkdown"]), answer=answer)


def packets(raw, seed, audit):
    """Recreate the exact selection and ordering from a private random seed."""
    require(type(audit) is int and audit > 0, "audit must be positive")
    rows = {}
    for i, row in enumerate(content(json.loads(raw))):
        token = hashlib.sha256(f"{seed}-{i}".encode()).hexdigest()[:24]
        rows[token] = row
    chosen = {key for key, r in rows.items() if not r["raw"]}
    for arm in ("with", "without"):
        good = [k for k, r in rows.items() if r["arm"] == arm and r["raw"]]
        good.sort(key=lambda k: hashlib.sha256((k + seed).encode()).digest())
        chosen.update(good[:audit])
    # Sampling and presentation orders are independent of the exported IDs.
    questions = []
    for key in sorted(chosen, key=lambda k: hashlib.sha256((seed + k).encode()).digest()):
        questions.append({"id": key, **{f: rows[key][f] for f in ("prompt", "rubric", "answer")}})
    return rows, questions


def export(raw, directory, audit):
    root = Path(__file__).resolve().parents[3]
    require(not directory.resolve().is_relative_to(root), "store review evidence outside checkout")
    manifest = dict(seed=secrets.token_hex(32), audit=audit, sha256=hashlib.sha256(raw).hexdigest())
    _, questions = packets(raw, manifest["seed"], audit)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, obj in (("manifest", manifest), ("questions", questions)):
        (directory / (name + ".json")).write_text(json.dumps(obj, indent=2), encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def ballots(record, questions):
    votes = {}
    for item in record["reviews"]:
        key = item["id"]
        require(key in questions and key not in votes, "unexpected or duplicate decision")
        require(type(item["passed"]) is bool and type(item.get("blocked", False)) is bool,
                "invalid decision")
        require(text(item["quote"]) in questions[key]["answer"], "quote missing from answer")
        text(item["reason"])
        votes[key] = item
    require(votes.keys() == questions.keys(), "incomplete review")
    return votes


def score(raw, directory, first, second):
    manifest = read(directory / "manifest.json")
    require(hashlib.sha256(raw).hexdigest() == manifest["sha256"], "report changed")
    rows, packet = packets(raw, manifest["seed"], manifest["audit"])
    require(packet == read(directory / "questions.json"), "questions changed")
    questions = {q["id"]: q for q in packet}
    require(text(first["reviewer"]).strip().casefold() != text(second["reviewer"]).strip().casefold(),
            "reviewers must be distinct")
    a, b = (ballots(record, questions) for record in (first, second))
    results = []
    for key, row in rows.items():
        raw_pass = passed = row["raw"]
        blocked = row["blocked"]
        status = "unreviewed"
        if key in a:
            left, right = a[key], b[key]
            blocked |= left.get("blocked", False) or right.get("blocked", False)
            passed = left["passed"] and right["passed"]
            if left["passed"] != right["passed"]:
                status = "disputed"
            else:
                status = "confirmed" if passed == raw_pass else "corrected"
        results.append(dict(id=key, case=row["case"], arm=row["arm"], trial=row["trial"],
                            check=row["check"], raw=raw_pass, adjudicated=passed and not blocked,
                            status="blocked" if blocked else status))
    return results


def release_comparison(report, results):
    """Rerun both cost calculations from original traces, retaining routing failures."""
    from efficiency.measure import compare, import_claude

    rows = list(import_claude(report, "with"))
    raw = compare(rows, "with", release=True)
    decisions = {(r["case"], r["arm"], r["trial"]): r for r in results}
    if len(rows) != len(results) or len(decisions) != len(rows):
        raise ValueError("expected one content decision per trial")
    for row in rows:
        decision = decisions[row["id"], row["arm"], row["trial"]]
        if row["failed_start"] or row["success"] != decision["raw"]:
            raise ValueError("inconsistent grade or failed trial")
        row["success"] = decision["adjudicated"]
        if decision["status"] == "blocked":
            row["critical"] = True
    adjusted = compare(rows, "with", release=True)
    for issue in raw["violations"]:
        if issue.endswith(" routing") and issue not in adjusted["violations"]:
            adjusted["violations"].append(issue)
    return {"raw": raw, "adjudicated": adjusted}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    for action in ("export", "score", "release"):
        command = sub.add_parser(action)
        command.add_argument("report", type=Path)
        command.add_argument("private", type=Path)
        if action == "export":
            command.add_argument("--audit", type=int, default=2)
        else:
            command.add_argument("reviews", type=Path, nargs=2)
    args = cli.parse_args()
    try:
        raw = args.report.read_bytes()
        if args.action == "export":
            export(raw, args.private, args.audit)
            return 0
        results = score(raw, args.private, *map(read, args.reviews))
        if args.action == "release":
            comparison = release_comparison(json.loads(raw), results)
            print(json.dumps(comparison, indent=2))
            return int(bool(comparison["adjudicated"]["violations"]))
        print(json.dumps(results, indent=2))
        return int(any(not r["adjudicated"] for r in results if r["arm"] == "with"))
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        print(f"Cannot adjudicate: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

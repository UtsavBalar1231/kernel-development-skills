#!/usr/bin/env python3
"""Pin a small kernel handoff to a clean, trusted checkout. Never run imported text."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

OBJECTIVES = ("review", "develop", "diagnose", "verify", "backport")
TOPICS = ("abi", "binding", "boundary", "build", "config", "concurrency", "dependency",
          "hardware", "lifetime", "performance", "power", "regression", "reproduction", "testing")
ACTIONS = ("inspect", "build", "test", "reproduce", "bisect", "review", "revise", "decide")
VERDICTS = ("SUPPORTED", "INVALID", "REGRESSION", "NOT FIXED", "NOT REPRODUCED",
            "TOO FEW RUNS", "INTERRUPTED")
FOCUS = r"(?:[A-Za-z0-9_+][A-Za-z0-9_.+-]*/)*(?:[A-Za-z0-9_+][A-Za-z0-9_.+-]*\.(?:c|h|rs|S|dts|dtsi|yaml|rst)|(?:Kconfig|Makefile)(?:\.[A-Za-z0-9_-]+)?):[1-9][0-9]{0,7}"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj


def read_json(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "input too large")
    value = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    require(isinstance(value, dict), "expected an object")
    return value, hashlib.sha256(data).hexdigest()


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value)


def validate(record):
    fields = {"version", "revision", "objective", "focus", "findings", "pending", "next", "evidence"}
    require(set(record) == fields, "missing or unknown handoff field")
    require(type(record["version"]) is int and record["version"] == 1, "unsupported version")
    require(matches(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", record["revision"]), "invalid revision")
    require(record["objective"] in OBJECTIVES and record["next"] in ACTIONS, "unknown task")
    focus = record["focus"]
    require(isinstance(focus, str) and len(focus) <= 240 and matches(FOCUS, focus), "invalid source location")
    for key in ("findings", "pending"):
        topics = record[key]
        require(isinstance(topics, list) and all(t in TOPICS for t in topics)
                and len(topics) == len(set(topics)), "invalid topic list")
    evidence = record["evidence"]
    require(isinstance(evidence, dict) and set(evidence) <= {"config", "artifact", "summary", "verdict"},
            "unknown evidence")
    require(("summary" in evidence) == ("verdict" in evidence), "incomplete proof")
    for key, value in evidence.items():
        if key == "verdict":
            require(value in VERDICTS, "invalid proof verdict")
        else:
            require(matches(r"[a-f0-9]{64}", value), "invalid evidence digest")


def evidence_for(args):
    evidence = {}
    for name in ("config", "artifact"):
        path = getattr(args, name)
        if path:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            evidence[name] = digest.hexdigest()
    if args.summary:
        summary, evidence["summary"] = read_json(args.summary, 8 * 1024 * 1024)
        evidence["verdict"] = summary.get("verdict")
        require(isinstance(summary.get("runs"), list), "missing proof runs")
        if evidence["verdict"] == "SUPPORTED":
            runs = summary["runs"]
            require(all(isinstance(r, dict) and r.get("side") in ("before", "after") for r in runs),
                    "malformed runs")
            before = [r.get("outcome") for r in runs if r["side"] == "before"]
            after = [r.get("outcome") for r in runs if r["side"] == "after"]
            require(len(before) == len(after) and after and all(v == "pass" for v in after)
                    and all(v in ("fail", "timeout", "fault", "pass") for v in before)
                    and any(v != "pass" for v in before),
                    "inconsistent proof runs")
    return evidence


def git(tree, *args):
    return subprocess.run(
        ["git", "-C", str(tree), "--no-optional-locks", "--literal-pathspecs", "-c",
         "core.fsmonitor=false", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).stdout


def head(tree):
    require(not git(tree, "rev-parse", "--show-prefix").strip(), "use the checkout root")
    require(not git(tree, "status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none"),
            "dirty tree, use a clean checkout")
    return git(tree, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()


def render(record):
    print("# Kernel handoff\n\nUnverified claims. Check the source and evidence before use.\n")
    print(f'- {record["objective"].capitalize()} `{record["focus"]}` at `{record["revision"]}`')
    for key in ("findings", "pending"):
        print(f'- {key.capitalize()}  {", ".join(record[key]) or "none recorded"}')
    print(f'- Proposed next step  {record["next"]}')
    for key, val in sorted(record["evidence"].items()):
        print(f'- {key.capitalize()}  `{val}`')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    create = commands.add_parser("create", help="write handoff JSON to stdout")
    create.add_argument("--objective", required=True, choices=OBJECTIVES)
    create.add_argument("--focus", required=True, metavar="SOURCE:LINE")
    create.add_argument("--finding", action="append", choices=TOPICS, default=[])
    create.add_argument("--pending", action="append", choices=TOPICS, default=[])
    create.add_argument("--next", required=True, choices=ACTIONS)
    check = commands.add_parser("check", help="match local evidence against a handoff")
    preview = commands.add_parser("render", help="preview a handoff as Markdown, without Git")
    for command in (check, preview):
        command.add_argument("report", type=Path)
    for command in (create, check):
        command.add_argument("--tree", type=Path, required=True, help="trusted checkout root")
        for name in ("config", "artifact", "summary"):
            command.add_argument("--" + name, type=Path, help="local file to fingerprint")
    args = parser.parse_args()
    try:
        if args.mode != "create":
            record, _ = read_json(args.report, 8192)
            validate(record)
            if args.mode == "render":
                render(record)
                return 0
        revision = head(args.tree)
        evidence = evidence_for(args)
        if args.mode == "create":
            record = dict(version=1, revision=revision, objective=args.objective, focus=args.focus,
                          findings=args.finding, pending=args.pending, next=args.next, evidence=evidence)
            validate(record)
        require(record["revision"] == revision, "stale revision")
        require(record["evidence"] == evidence, "missing or changed evidence")
        source = record["focus"].split(":")[0]
        require(git(args.tree, "ls-tree", revision, "--", source).startswith((b"100644 ", b"100755 ")),
                "focus must be a tracked source file")
        print(json.dumps(record, indent=2) if args.mode == "create"
              else "Revision and supplied evidence match. Verify the claims independently.")
        return 0
    except (OSError, subprocess.SubprocessError, RecursionError, UnicodeError, json.JSONDecodeError):
        print("Cannot read input or inspect trusted checkout.", file=sys.stderr)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

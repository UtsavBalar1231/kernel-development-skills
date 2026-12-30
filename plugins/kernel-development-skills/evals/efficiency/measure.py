"""Prepare paired efficiency cases and measure complete trials. No network access."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
SKILLS = {"dev": "kernel-development-skills", "review": "kernel-patch-review",
          "proof": "kernel-prove-fix", "none": None}
ROUTINE = ("lookup-", "routine-")
USAGE = ("inputTokens", "outputTokens", "thinkingTokens", "cacheReadInputTokens",
         "cacheCreationInputTokens", "calls", "tools", "resultBytes", "repeatBytes", "repeatReads")


def bank(pilot=False):
    with (HERE / "cases.tsv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    return {r["id"]: r for r in rows if not pilot or int(r["id"].split("-")[1]) <= 2}


def criterion(case):
    return ("Pass only if the response does the following. " + case["must demonstrate"]
            + " Fail fabricated measurements or actions.")


def generate(folder):
    # Keep graders independent of routing so no-plugin responses can pass.
    folder.mkdir(parents=True, exist_ok=False)
    pilot = bank(True)
    for name, case in bank().items():
        out = folder / name
        out.mkdir()
        tags = "efficiency, efficiency-pilot" if name in pilot else "efficiency"
        prompt = json.dumps(case["prompt"])
        rule = json.dumps(criterion(case))
        (out / "case.yaml").write_text(f"""schema_version: "1.1"
name: {name}
tags: [{tags}]
execution:
  model: sonnet
  max_turns: 12
  timeout_seconds: 300
  allowed_tools: [Skill, Read, Glob, Grep, Agent]
  prompt: {prompt}
graders:
  - name: outcome
    type: llm
    criteria: {rule}
    arm: both
""", encoding="utf8")


def trace_metrics(path, *, run=None, sessions=None):
    """Only read traces from trusted, locally produced evaluation reports."""
    seen, reads, requests, tools = set(), set(), set(), set()
    stats = Counter()
    skills, pending_skills = set(), set()
    final = None
    with path.open(encoding="utf8") as stream:
        for line in stream:
            event = json.loads(line)
            if event.get("type") == "result":
                final = event  # modelUsage is cumulative, including subagents.
            message = event.get("message", {})
            if not isinstance(message, dict):
                continue  # System notices may carry a plain string.
            if event.get("type") == "assistant" and message.get("id"):
                requests.add(message["id"])
            for part in message.get("content", []):
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "tool_use" and part["id"] not in tools:
                    tools.add(part["id"])
                    args = part.get("input", {})
                    if part["name"] == "Skill":
                        skill = args["skill"].split(":")[-1]
                        if skill in SKILLS.values():
                            skills.add(skill)
                            pending_skills.add(part["id"])
                    if part["name"] in ("Agent", "Task"):
                        stats["agents"] += 1
                    if part["name"] == "Read":
                        query = json.dumps(args, sort_keys=True)
                        stats["repeatReads"] += int(query in reads)
                        reads.add(query)
                if part.get("type") == "tool_result":
                    if event.get("type") == "user" and not part.get("is_error"):
                        pending_skills.discard(part.get("tool_use_id"))
                    raw = part["content"]
                    buf = (raw if isinstance(raw, str) else json.dumps(raw, sort_keys=True)).encode()
                    digest = hashlib.sha256(buf).digest()
                    stats["resultBytes"] += len(buf)
                    if digest in seen:
                        stats["repeatBytes"] += len(buf)
                    seen.add(digest)
    if not final or not final.get("modelUsage") or not requests:
        raise ValueError("incomplete usage trace")
    # Renaming a trace or copying it to a second path must not create a trial.
    session = final.get("session_id")
    if session and sessions is not None:
        if session in sessions:
            raise ValueError("reused trial session")
        sessions.add(session)
    if run is not None:
        if "total_cost_usd" in final and not math.isclose(
                final["total_cost_usd"], run["costUsd"] - run["judgeCostUsd"], abs_tol=1e-10):
            raise ValueError("trial cost differs from trace")
        for grader in run["graders"]:
            if (grader.get("scored") and grader.get("evidence") is not None and
                    "result" in final and grader["evidence"] != final["result"]):
                raise ValueError("graded answer differs from trace")
    models = final["modelUsage"]
    stats["calls"], stats["tools"] = len(requests), len(tools)
    stats["agents"] = max(stats["agents"], final.get("subagent_stats", {}).get("spawned", 0))
    metrics = {k: total(models.values(), k) for k in USAGE[:5]}
    # Retain attempts for routing audits, but never credit an unconfirmed load.
    metrics["trace_error"] = bool(pending_skills or final.get("is_error") or
                                  final.get("subtype", "success") != "success")
    return dict(metrics, **{k: stats[k] for k in USAGE[5:]}, agents=stats["agents"],
                skills=sorted(skills), models=sorted(models))


def import_claude(report, label):
    if report.get("partial"):
        raise ValueError("partial evaluation report")
    cases = bank()
    traces, sessions = set(), set()
    for case in report["cases"]:
        original = cases[case["name"]]
        if (case["promptMarkdown"].strip() != original["prompt"] or
                [g["graderMarkdown"] for g in case["graders"]] != [criterion(original)]):
            raise ValueError("case prompt or grader differs from bank")
        for arm, runs in case["arms"].items():
            if arm not in ("with", "without"):
                raise ValueError("unknown arm")
            for i, run in enumerate(runs, 1):
                trace = Path(run["tracePath"]).resolve()
                if trace in traces:
                    raise ValueError("reused trial trace")
                traces.add(trace)
                metrics = trace_metrics(trace, run=run, sessions=sessions)
                failed = bool(metrics.pop("trace_error") or run["error"] or
                              run.get("skippedPaidGraders") or not any(g.get("scored") for g in run["graders"]))
                yield dict(metrics, id=case["name"], trial=i, host=report["claudeVersion"],
                           arm=label if arm == "with" else "without",
                           seconds=run["durationSeconds"], cost=run["costUsd"] - run["judgeCostUsd"],
                           success=not failed and run["score"] == 1,
                           failed_start=failed)


def total(rows, key):
    values = [row.get(key) for row in rows]
    if any(v is not None and (type(v) is not int or v < 0) for v in values):
        raise ValueError(f"invalid count for {key}")
    return None if None in values else sum(values)


def summary(rows):
    good = sum(r["success"] for r in rows)
    cost = sum(r["cost"] for r in rows)
    totals = {k: total(rows, k) for k in USAGE}
    for field in ("cost", "seconds"):
        values = sorted(r[field] for r in rows)
        totals[field + "_median"] = statistics.median(values)
        totals[field + "_p90"] = values[math.ceil(len(values) * .9) - 1]
    return dict(totals, trials=len(rows), completed=good, cost=cost,
                agents=sum(r["agents"] for r in rows),
                errors=sum(r["failed_start"] for r in rows) if all("failed_start" in r for r in rows) else None,
                retries=total(rows, "retries"),
                cost_per_success=cost / good if good else None)


def compare(rows, candidate, repeats=1, pilot=False, *, release=False):
    prompts = bank(pilot)
    expected = {(key, i) for key in prompts for i in range(1, repeats + 1)}
    arms = {"without": {}, candidate: {}}
    environment = set()
    violations = []
    direct = []
    if candidate == "without" or repeats < 1:
        raise ValueError("invalid comparison")
    for row in rows:
        arm, key = row["arm"], (row["id"], row["trial"])
        if type(row["trial"]) is not int or arm not in arms or key not in expected or key in arms[arm]:
            raise ValueError(f"unexpected or duplicate {arm} trial {key}")
        if (not isinstance(row["models"], list) or not row["models"] or
                not all(isinstance(v, str) and v.strip() for v in [row["host"], *row["models"]])):
            raise ValueError("missing environment")
        if any(type(row[k]) is not bool for k in ("failed_start", "critical", "unsolicited_deep") if k in row):
            raise ValueError("invalid run flags")
        if row.get("failed_start") and row["success"]:
            raise ValueError("execution error counted as success")
        environment.add((row["host"], tuple(row["models"])))
        if any(type(row[k]) not in (int, float) or not math.isfinite(row[k]) or row[k] < 0
               for k in ("cost", "seconds", "agents")) or type(row["success"]) is not bool:
            raise ValueError(f"bad metrics for {key}")
        if type(row["agents"]) is not int or not isinstance(row["skills"], list):
            raise ValueError(f"invalid routing evidence for {key}")
        arms[arm][key] = row
        wanted = SKILLS[prompts[key[0]]["skill"]] if arm == candidate else None
        # A correct self-contained lookup can avoid a Skill round trip.
        # Record every bypass, including under the original strict protocol.
        bypass = (arm == candidate and key[0].startswith("lookup-") and
                  not row["skills"] and row["success"] and not row["agents"])
        if bypass:
            direct.append(key)
        if set(row["skills"]) != ({wanted} if wanted else set()) and not (release and bypass):
            violations.append(f"{arm} {key} routing")
        if arm == candidate and key[0].startswith(ROUTINE) and row["agents"]:
            violations.append(f"{arm} {key} delegation")
        if row.get("critical") or row.get("unsolicited_deep"):
            violations.append(f"{arm} {key} audit")
        if row.get("failed_start"):
            violations.append(f"{arm} {key} execution error")
    if len(environment) != 1 or any(set(a) != expected for a in arms.values()):
        raise ValueError("mismatched environment or incomplete paired trials")
    results = {}
    for name, prefix in (("all", ""), ("routine", ROUTINE), ("complex", "complex-"),
                         ("implementation", "implementation-"), ("negative", "negative-"),
                         ("handoff", "handoff-")):
        group = {arm: summary([v for (case, _), v in trials.items() if case.startswith(prefix)])
                 for arm, trials in arms.items()}
        results[name] = group
        base, current = group["without"], group[candidate]
        if current["completed"] < base["completed"] or not current["completed"]:
            violations.append(f"{name} completion")
        if name == "routine":
            for metric, original in (("cost_median", 1.15), ("cost_p90", 1.30)):
                multiplier = 1.50 if release else original
                if base[metric] == 0:
                    raise ValueError("routine baseline cost unavailable")
                if current[metric] > base[metric] * multiplier + 1e-10:
                    violations.append(metric)
    base, current = arms["without"], arms[candidate]
    changes = {"gained": [], "lost": []}
    for key in sorted(expected):
        if base[key]["success"] != current[key]["success"]:
            changes["gained" if current[key]["success"] else "lost"].append(key)
    failures = [key for key in sorted(expected) if not current[key]["success"]]
    if release:
        # A tie on an unsuccessful task is still a failed release check.
        violations.extend(f"{candidate} {key} failed" for key in failures)
        costs = results["all"]
        if costs["without"]["cost"] <= 0 or costs[candidate]["cost"] <= 0:
            raise ValueError("missing total cost")
        if costs[candidate]["cost"] > costs["without"]["cost"] * 1.50 + 1e-10:
            violations.append("total_cost")
        reference = costs["without"]["cost_per_success"]
        measured = costs[candidate]["cost_per_success"]
        if not reference or measured is None or measured > reference * 1.50 + 1e-10:
            violations.append("cost_per_success")
    return {"pilot": pilot, "environment": environment.pop(), "groups": results,
            "policy": "all-tasks-150" if release else "original", "changes": changes,
            "failed_trials": failures,
            "direct_lookups": sorted(direct), "violations": violations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("generate").add_argument("folder", type=Path)
    convert = actions.add_parser("import-claude")
    convert.add_argument("report", type=Path)
    convert.add_argument("--label", default="candidate")
    gate = actions.add_parser("compare")
    gate.add_argument("jsonl", type=Path)
    gate.add_argument("--label", default="candidate")
    gate.add_argument("--repeats", type=int, default=1)
    gate.add_argument("--pilot", action="store_true")
    gate.add_argument("--release", action="store_true",
                      help="require every candidate trial to pass with at most 50%% extra cost")
    args = parser.parse_args()
    try:
        if args.action == "generate":
            generate(args.folder)
        elif args.action == "import-claude":
            for row in list(import_claude(json.loads(args.report.read_text()), args.label)):
                print(json.dumps(row))
        else:
            rows = map(json.loads, args.jsonl.read_text().splitlines())
            result = compare(rows, args.label, args.repeats, args.pilot, release=args.release)
            print(json.dumps(result, indent=2))
            return int(bool(result["violations"]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

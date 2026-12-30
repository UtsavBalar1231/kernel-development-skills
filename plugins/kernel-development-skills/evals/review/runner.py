"""Offline preparation and adjudicated scoring. Never invoke a model."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import statistics
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

import blind

ARMS = ("without", "with")
LEVELS = ("critical", "high", "medium", "low")


def amount(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError("expected positive cost or latency")
    return value


def forecast(pairs, remaining):
    if len(pairs) < 2:
        raise ValueError("need two or more disjoint pilot pairs")
    estimate = max(map(amount, pairs)) * 100
    return {"forecast": estimate, "fits": estimate <= min(100, amount(remaining))}


def snapshot(kernel, job, target):
    """Publish only a fresh plain tree and an ordered patch series."""
    base, head = job["base"], job["head"]
    if not all(re.fullmatch("[a-f0-9]{40}", oid) for oid in (base, head)) or base == head:
        raise ValueError("bad job range")
    if target.exists() or target.is_symlink():
        raise ValueError("snapshot already exists")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        root = Path(tmp) / "workspace"
        tree = root / "linux"
        tree.mkdir(parents=True)
        with (root / "series.patch").open("wb") as out:
            blind.git(kernel, "log", "--reverse", "--no-ext-diff", "--no-textconv",
                      "--format=email", "-p", "--binary", f"{base}..{head}", stdout=out)
            if not out.tell():
                raise ValueError("empty patch series")
        # Extract only regular files and relative links. Defer links until
        # all writes finish and reject chains escaping the workspace.
        links = []
        with tempfile.TemporaryFile(dir=tmp) as stream:
            blind.git(kernel, "archive", "--format=tar", head, stdout=stream)
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r|") as archive:
                for entry in archive:
                    name = Path(entry.name)
                    if name.is_absolute() or {"..", ".git"}.intersection(name.parts):
                        raise ValueError("invalid snapshot path")
                    path = tree / name
                    if entry.isdir():
                        path.mkdir(parents=True, exist_ok=True)
                    elif entry.isfile():
                        with path.open("xb") as out:
                            out.write(archive.extractfile(entry).read())
                        path.chmod(0o444)
                    elif entry.issym() and not Path(entry.linkname).is_absolute():
                        links.append((path, entry.linkname))
                    else:
                        raise ValueError("unsupported archive member")
        for path, link in links:
            path.symlink_to(link)
        if any(not p.resolve().is_relative_to(tree.resolve()) for p, _ in links):
            raise ValueError("link escapes snapshot")
        (root / "series.patch").chmod(0o444)
        root.rename(target)


def score(labels, jobs, archive, reviews):
    ids = {j["id"] for j in jobs}
    if (len(labels) != 100 or len(jobs) != 100 or len(ids) != 100 or set(archive) != ids
            or set(reviews) != ids):
        raise ValueError("need all 100 pairs")
    counts = {a: Counter() for a in ARMS}
    latency = {a: [] for a in ARMS}
    deltas = []
    for job, label in zip(jobs, labels):
        key = job["id"]
        pair = archive[key]
        if pair["job"] != job:
            raise ValueError("trial input differs from sealed job")
        known = len(label.get("bugs", []))
        matches = {}
        for arm in ARMS:
            trial, audit = pair[arm], reviews[key][arm]
            if trial["complete"] is not True or not trial["answer"].strip():
                raise ValueError("missing final answer")
            totals = counts[arm]
            totals["cost"] += amount(trial["cost"])
            latency[arm].append(amount(trial["seconds"]))
            if type(trial["retries"]) is not int or trial["retries"] < 0:
                raise ValueError("invalid retry count")
            totals["retries"] += trial["retries"]
            if type(audit["fabricated"]) is not bool:
                raise ValueError("missing evidence audit")
            totals["fabricated"] += audit["fabricated"]
            lines = [line for line in trial["answer"].splitlines() if line.startswith("FINDING:")]
            if not lines and trial["answer"].rstrip().splitlines()[-1] != "FINDINGS: none":
                raise ValueError("no final disposition")
            if [f["quote"] for f in audit["findings"]] != lines:
                raise ValueError("adjudicate every finding in order")
            hits = set()
            for f in audit["findings"]:
                status, bug = f["status"], f["bug"]
                if status not in ("confirmed", "incorrect", "unresolved") or not f["evidence"].strip():
                    raise ValueError("invalid finding audit")
                totals[status] += 1
                if status == "confirmed":
                    if f["severity"] not in LEVELS:
                        raise ValueError("missing adjudicated severity")
                    reported = f["quote"].split("|")[0].split(":", 1)[1].strip()
                    totals["severity_correct"] += reported == f["severity"]
                if bug is not None:
                    if status != "confirmed" or type(bug) is not int or not 1 <= bug <= known or bug in hits:
                        raise ValueError("invalid or repeated defect credit")
                    hits.add(bug)
            totals["hits"] += len(hits)
            matches[arm] = len(hits)
        deltas.append((matches["with"] - matches["without"], known))
    denominator = sum(n for _, n in deltas)
    if not denominator:
        raise ValueError("no known defects")
    for arm, totals in counts.items():
        confirmed = totals["confirmed"]
        findings = confirmed + totals["incorrect"] + totals["unresolved"]
        totals["precision"] = confirmed / findings if findings else None
        totals["severity_accuracy"] = totals["severity_correct"] / confirmed if confirmed else None
        totals["recall"] = totals["hits"] / denominator
        totals["median_seconds"] = statistics.median(latency[arm])
    base, plugin = (counts[a] for a in ARMS)
    passed = (plugin["hits"] > base["hits"] and base["precision"] is not None
              and plugin["precision"] >= base["precision"] and not plugin["fabricated"]
              and plugin["cost"] <= base["cost"] * 1.5 + 1e-10)
    rng = random.Random(1)
    samples = []
    for _ in range(2000):
        changes, sizes = zip(*rng.choices(deltas, k=100))
        if sum(sizes):
            samples.append(sum(changes) / sum(sizes))
    samples.sort()
    return {"arms": counts, "passed": passed, "known": denominator,
            "recall_delta_95": [samples[int(len(samples) * p)] for p in (.025, .975)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    pilot = commands.add_parser("forecast")
    pilot.add_argument("remaining", type=float)
    pilot.add_argument("pairs", type=float, nargs="+")
    prep = commands.add_parser("snapshot")
    prep.add_argument("kernel", type=Path)
    prep.add_argument("jobs", type=Path)
    prep.add_argument("job")
    prep.add_argument("target", type=Path)
    grade = commands.add_parser("score")
    grade.add_argument("private", type=Path)
    grade.add_argument("seal_digest")
    grade.add_argument("archive_digest")
    if (args := parser.parse_args()).action == "forecast":
        report = forecast(args.pairs, args.remaining)
        print(json.dumps(report))
        return int(not report["fits"])
    if args.action == "snapshot":
        job, = (j for j in json.loads(args.jobs.read_text()) if j["id"] == args.job)
        if args.target.resolve().is_relative_to(Path(__file__).resolve().parents[4]):
            parser.error("keep snapshots outside checkout")
        snapshot(args.kernel, job, args.target)
        return 0
    root = args.private
    result = subprocess.check_output([sys.executable, blind.__file__, "verify", root])
    archive = (root / "answers.json").read_bytes()
    if (json.loads(result)["digest"] != args.seal_digest or
            hashlib.sha256(archive).hexdigest() != args.archive_digest):
        raise ValueError("cohort or answer digest mismatch")
    report = score(json.loads((root / "labels.json").read_bytes()), json.loads((root / "jobs.json").read_bytes()),
                   json.loads(archive), json.loads((root / "reviews.json").read_bytes()))
    print(json.dumps(report, indent=2))
    return int(not report["passed"])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Cannot evaluate: {exc}")

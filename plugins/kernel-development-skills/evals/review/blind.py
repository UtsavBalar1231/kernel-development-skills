"""Curator-side checks for a fresh review cohort. Never include labels in run jobs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path


def fingerprint(files):
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def freeze(plugin):
    files = [p for p in (plugin / "skills").rglob("*") if p.suffix in (".md", ".py", ".yaml")]
    if not files:
        raise ValueError("no skills found")
    protocol = [Path(__file__).with_name(name) for name in ("blind.py", "runner.py", "README.md", "cases.json")]
    return {"skills": fingerprint(files), "protocol": fingerprint(protocol)}


def historical():
    """Exclude every exposed case and its fix without consulting any labels."""
    original = json.loads(Path(__file__).with_name("cases.json").read_text())
    # Three public hwmon patches and two subsequent fixes from the December smoke test.
    smoke = {"31f3ff6fd194", "7656cd217761", "bf31689c9d64", "6da070dc0911", "30ba1f0636ea"}
    return smoke | {r["commit"] for r in original} | {b["fixed_by"] for r in original for b in r["bugs"]}


def jobs(rows, exclude):
    denied = tuple(historical().union(exclude))
    if Counter(r["kind"] for r in rows) != {"bug": 60, "comparison": 25, "series": 15}:
        raise ValueError("need 60 defects, 25 comparison changes, 15 series")
    jobs = []
    used = set()
    for i, row in enumerate(rows, 1):
        base, head = row["base"], row["head"]
        if not all(re.fullmatch("[0-9a-f]{40}", oid) for oid in (base, head)) or base == head:
            raise ValueError("expected two distinct full commit ids")
        # The base is outside base..head. Every reviewed commit must be new.
        commits = row.get("commits", [head])
        if (not isinstance(commits, list) or not commits or commits[-1] != head or
                (row["kind"] == "series") != (len(commits) > 1)):
            raise ValueError("provide all series commit IDs in order, ending with head")
        for oid in commits:
            if not re.fullmatch("[0-9a-f]{40}", oid) or oid == base or oid in used or oid.startswith(denied):
                raise ValueError("invalid, duplicate or previously exposed revision")
            used.add(oid)
        if row["kind"] == "bug" and (not isinstance(row.get("bugs"), list) or not row["bugs"]):
            raise ValueError("missing bug descriptions")
        jobs.append({"id": f"change-{i:03}", "base": base, "head": head})
    return jobs


def git(kernel, *args, stdout=subprocess.PIPE):
    return subprocess.run(
        ["git", "--no-replace-objects", "-C", str(kernel), "-c", "protocol.allow=never", *args],
        env={"PATH": os.environ["PATH"], "GIT_NO_LAZY_FETCH": "1", "GIT_CONFIG_GLOBAL": os.devnull,
             "GIT_CONFIG_NOSYSTEM": "1"}, stdout=stdout, check=True).stdout


def validate_history(kernel, rows):
    families = Counter(row["subsystem"].strip().casefold() for row in rows)
    if "" in families or len(families) < 8 or max(families.values()) > 20:
        raise ValueError("need eight or more subsystems, at most 20 changes each")
    # jobs() checked ID syntax and disjointness. Check the declared chain against
    # the actual objects, including every intermediate patch. Reject merges.
    for row in rows:
        parent = row["base"]
        git(kernel, "cat-file", "-e", parent + "^{commit}")
        for oid in row.get("commits", [row["head"]]):
            headers = git(kernel, "cat-file", "commit", oid).split(b"\n\n", 1)[0]
            parents = [s[7:].decode() for s in headers.splitlines() if s.startswith(b"parent ")]
            if parents != [parent]:
                raise ValueError("missing, reordered or non-linear history")
            parent = oid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "seal", "verify"])
    parser.add_argument("directory", type=Path, help="private directory outside the plugin")
    parser.add_argument("--kernel", type=Path, help="trusted complete local history, required for seal")
    args = parser.parse_args()
    root = args.directory.resolve()
    plugin = Path(__file__).resolve().parents[2]
    checkout = plugin.parents[1]
    if root == checkout or checkout in root.parents:
        parser.error("keep private records outside checkout")
    initial = root / "freeze.json"
    corpus = root / "labels.json"
    manifest = root / "jobs.json"
    seal = root / "seal.json"
    state = freeze(plugin)
    if args.action == "freeze":
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
        initial.write_text(json.dumps(state))
        return
    if json.loads(initial.read_text()) != state:
        raise ValueError("skill or protocol changed after freeze")
    excluded = (root / "exclude.txt").read_text().split()
    if not excluded or any(not re.fullmatch("[0-9a-f]{10,40}", oid) for oid in excluded):
        raise ValueError("list all previously exposed revision IDs in exclude.txt")
    rows = json.loads(corpus.read_text())
    clean = jobs(rows, excluded)
    if args.action == "seal":
        if args.kernel is None:
            parser.error("seal requires --kernel")
        validate_history(args.kernel, rows)
        with manifest.open("x") as out:
            json.dump(clean, out, indent=2)
        with seal.open("x") as out:
            json.dump({"digest": fingerprint([initial, corpus, manifest, root / "exclude.txt"])}, out)
    if (json.loads(manifest.read_text()) != clean or
            json.loads(seal.read_text())["digest"] != fingerprint([initial, corpus, manifest, root / "exclude.txt"])):
        raise ValueError("sealed corpus changed")
    print(seal.read_text())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))

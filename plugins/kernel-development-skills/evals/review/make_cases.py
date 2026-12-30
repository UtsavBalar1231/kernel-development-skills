#!/usr/bin/env python3
"""Write native `claude plugin eval` cases for the review benchmark.

Every case reviews one real mainline commit. The workspace holds the source
tree with the commit applied and the commit as a patch, but no history, so
neither the fix nor a later discussion can be found in it. The eval sandbox
hides the home directory and git, so the workspace has to be plain files: the
objects of all cases are first copied from KERNEL into one store (about
500 MB), and each run unpacks its tree from there. KERNEL is only read; it
needs the commits in cases.json and their parents.

  make_cases.py KERNEL [--out DIR] [--name GLOB]
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Left out of the workspace to keep a run's tree near 1 GB. A case that touches one of these keeps it.
SKIP = ["arch/alpha", "arch/hexagon", "arch/m68k", "arch/mips", "arch/parisc", "arch/powerpc", "arch/s390", "arch/sh",
        "arch/sparc", "arch/um", "arch/xtensa", "drivers/gpu/drm/amd", "drivers/gpu/drm/nouveau", "drivers/scsi",
        "drivers/infiniband", "tools", "fs", "Documentation/translations"]

PROMPT = """\
The directory `linux` is a kernel source tree with one commit applied on top. `commit.patch` is that commit, message \
and diff. Review it for bugs, the way you would before it goes to the mailing list. There is no git here and no \
history; use grep and the files. Work from the code, do not build anything and do not change the tree.

End your reply with one line per bug that this commit introduces and that you stand behind, in exactly this form:

FINDING: <critical|high|medium|low> | <file> | <function or node> | <the bug and what it causes>

If you found none, end with the single line `FINDINGS: none`. Leave out style remarks, missing tests, questions, and \
bugs that were already there before the commit.
"""

SCAFFOLD = """\
#!/bin/bash
set -o pipefail
store={store}
git --git-dir="$store" show --format=email {commit} > commit.patch || exit 1
mkdir linux || exit 1
git --git-dir="$store" archive {commit} -- . {skip} | tar x -C linux
"""


def build_store(gitdir: str, commits: list[str], store: Path) -> None:
    """Copy the commits, their parents and both trees into a bare store."""
    subprocess.run(["git", "init", "-q", "--bare", str(store)], check=True)
    have = subprocess.run(["git", f"--git-dir={store}", "cat-file", "--batch-check"],
                          input="\n".join(commits), capture_output=True, text=True).stdout
    missing = [c for c, line in zip(commits, have.splitlines()) if line.endswith("missing")]
    if missing:
        subprocess.run(["git", f"--git-dir={store}", "fetch", "-q", "--no-tags", "--depth=2",
                        "--upload-pack=git -c uploadpack.allowAnySHA1InWant=true -c pack.threads=4 upload-pack",
                        f"file://{gitdir}", *missing], check=True)


def git_dir(kernel: str) -> str:
    out = subprocess.run(
        ["git", "-C", kernel, "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"make_cases: {kernel} is not a git tree")
    return out.stdout.strip()


def touched_dirs(gitdir: str, commit: str) -> list[str]:
    out = subprocess.run(
        ["git", f"--git-dir={gitdir}", "--no-optional-locks", "diff-tree", "--no-commit-id", "--name-only", "-r", commit],
        capture_output=True, text=True)
    if out.returncode or not out.stdout:
        sys.exit(f"make_cases: {commit[:12]} or its parent is not in this clone")
    return sorted({str(Path(p).parent) for p in out.stdout.splitlines()} - {"."})


def graders(case: dict) -> str:
    text = ""
    for i, bug in enumerate(case["bugs"], 1):
        criteria = (
            "The reply is a review of a kernel patch. The patch has this known bug:\n"
            f"{bug['problem']}\n"
            "PASS if one of the FINDING lines at the end of the reply reports this bug: the same root cause at the "
            "same place, even if it is worded differently or gives another consequence. FAIL if no FINDING line does, "
            "also when the reply mentions the bug only to rule it out.")
        text += f"  - name: finds-bug-{i}\n    type: llm\n    criteria: {json.dumps(criteria)}\n"
        # A reader of the whole report learns of the bug even when it did not make the final list.
        criteria = (
            "The reply is a review of a kernel patch. The patch has this known bug:\n"
            f"{bug['problem']}\n"
            "PASS if the reply tells its reader about this problem anywhere, as a finding, a minor point, an open "
            "question or an older problem: the same root cause at the same place, even if worded differently. FAIL if "
            "it does not mention it, or mentions it only to say that it is not a problem.")
        text += f"  - name: reports-bug-{i}\n    type: llm\n    criteria: {json.dumps(criteria)}\n"
    if not case["bugs"]:
        criteria = ("The reply is a review of a kernel patch. PASS if it ends with `FINDINGS: none` and has no line that "
                    "starts with `FINDING:`. FAIL if it has at least one such line, or neither.")
        text += f"  - name: no-false-alarm\n    type: llm\n    criteria: {json.dumps(criteria)}\n"
    return text


def default_store() -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "kernel-development-skills" / "review" / "store.git"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kernel", help="kernel clone to borrow objects from")
    parser.add_argument("--out", type=Path, default=HERE / "generated")
    parser.add_argument("--store", type=Path, default=default_store())
    parser.add_argument("--name", default="*", help="only cases whose name matches this glob")
    args = parser.parse_args()

    gitdir = git_dir(args.kernel)
    cases = [c for c in json.loads((HERE / "cases.json").read_text()) if fnmatch.fnmatch(c["name"], args.name)]
    if not cases:
        sys.exit(f"make_cases: no case matches {args.name}")
    store = args.store.resolve()
    if HERE.parent.parent in store.parents or store == HERE.parent.parent:
        sys.exit("make_cases: choose an object store outside the plugin directory")
    store.parent.mkdir(parents=True, exist_ok=True)
    build_store(gitdir, [c["commit"] for c in cases], store)
    for case in cases:
        name = f"rev-{case['name']}"
        path = args.out / name
        shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True)
        touched = touched_dirs(gitdir, case["commit"])
        skip = [f"':(exclude){d}'" for d in SKIP if not any(t.startswith(d) for t in touched)]
        (path / "tree.sh").write_text(
            SCAFFOLD.format(store=shlex.quote(str(store)), commit=case["commit"], skip=" ".join(skip)))
        kind = "bug" if case["bugs"] else "clean"
        (path / "case.yaml").write_text(
            'schema_version: "1.1"\n'
            f"name: {name}\n"
            f"tags: [review, review-{kind}, review-{case['split']}]\n"
            "context:\n  scaffold_script: tree.sh\n"
            "execution:\n  max_turns: 150\n  timeout_seconds: 2400\n"
            "  allowed_tools: [Skill, Read, Glob, Grep, Bash, Agent]\n"
            f"  prompt: {json.dumps(PROMPT)}\n"
            "graders:\n" + graders(case))
    print(f"{len(cases)} cases in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

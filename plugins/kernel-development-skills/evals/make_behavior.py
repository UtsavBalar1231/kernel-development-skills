"""Translate the seven original behavior tasks into native paired cases."""

from __future__ import annotations

import argparse
import json
import shlex
from pathlib import Path

HERE = Path(__file__).resolve().parent


def scaffold(files, root=HERE):
    """Install only named fixtures. Never execute a submitted file."""
    lines = ["#!/bin/sh"]
    for name in files:
        relative = Path(name).relative_to("evals/files")
        source = root / "files" / relative
        if ".." in relative.parts or not source.resolve().is_relative_to((root / "files").resolve()):
            raise ValueError(f"invalid fixture path: {name}")
        content = source.read_bytes().decode("utf-8")
        lines.append(f"mkdir -p {shlex.quote('./' + relative.parent.as_posix())} || exit 1")
        lines.append(f"printf '%s' {shlex.quote(content)} > {shlex.quote('./' + relative.as_posix())} || exit 1")
    return "\n".join(lines) + "\n"


def generate(destination):
    cases = json.loads((HERE / "evals.json").read_text(encoding="utf-8"))["evals"]
    destination.mkdir(parents=True, exist_ok=False)
    for case in cases:
        name = f"fixture-{int(case['id'])}"
        folder = destination / name
        folder.mkdir()
        lines = ['schema_version: "1.1"', f"name: {name}", "tags: [original-behavior]"]
        if case["files"]:
            (folder / "setup.sh").write_text(scaffold(case["files"]), encoding="utf-8")
            lines.extend(["context:", "  scaffold_script: setup.sh"])
        lines.extend(["execution:", "  model: sonnet", "  max_turns: 24", "  timeout_seconds: 420",
                      "  allowed_tools: [Skill, Read, Glob, Grep]",
                      "  prompt: " + json.dumps(case["prompt"]), "graders:"])
        for i, assertion in enumerate(case["assertions"], 1):
            lines.extend([f"  - name: check-{i}", "    type: llm", "    arm: both",
                          "    criteria: " + json.dumps(assertion)])
        (folder / "case.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    generate(parser.parse_args().destination)

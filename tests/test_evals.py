"""Smoke tests for the offline evaluation helpers."""

from __future__ import annotations

import contextlib
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

EVALS = Path(__file__).resolve().parents[1] / "plugins/kernel-development-skills/evals"


class EvalTest(unittest.TestCase):
    def test_codex_routing_metadata(self) -> None:
        rule = (EVALS.parents[2] / "adapters/codex/kernel-routing.txt").read_text()
        for name in ("kernel-development-skills", "kernel-patch-review", "kernel-prove-fix"):
            with self.subTest(skill=name):
                skill = EVALS.parent / "skills" / name
                metadata = (skill / "agents/openai.yaml").read_text()
                self.assertRegex(metadata, r"(?m)^policy:\n +allow_implicit_invocation: true$")
                self.assertIn(f"${name} ", metadata)
                self.assertIn(f"`{name}`", rule)
                self.assertNotIn("disable-model-invocation: true", (skill / "SKILL.md").read_text())

    def test_store_is_outside_plugin(self) -> None:
        default = runpy.run_path(str(EVALS / "review/make_cases.py"))["default_store"]
        with patch.dict(os.environ, XDG_CACHE_HOME="cache"):
            self.assertEqual(default(), Path("cache/kernel-development-skills/review/store.git"))

    def test_signoff_in_draft(self) -> None:
        grader = runpy.run_path(str(EVALS / "check_signoff.py"))
        self.assertTrue(grader["has_signoff"]("~~~text\nSigned-off-by: A <a@example.org>\n~~~"))
        self.assertFalse(grader["has_signoff"]("Use git commit -s to add Signed-off-by: yourself."))
        self.assertEqual(grader["check"]({"cases": []}), 2)

    def test_grade_requires_complete_evidence(self) -> None:
        check = runpy.run_path(str(EVALS / "check_signoff.py"))["check"]
        grade = {"evidence": "Add your own sign-off."}
        case = {"name": "beh-signoff", "runsPerCase": 1, "arms": {"with": [{"graders": [grade]}]}}
        data = {"cases": [case]}
        self.assertEqual(check(data), 0)
        with contextlib.redirect_stderr(io.StringIO()):
            grade["evidence"] = "Signed-off-by: A <a@example.org>"
            self.assertEqual(check(data), 1)
            grade.clear()
            self.assertEqual(check(data), 2)
        case["runsPerCase"] = 2
        grade["evidence"] = "Add your own sign-off."
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check(data), 2)
        self.assertEqual(check(data, runs_override=1), 0)

    def test_original_prompts_and_rubrics(self) -> None:
        generator = runpy.run_path(str(EVALS / "make_behavior.py"))
        cases = json.loads((EVALS / "evals.json").read_text(encoding="utf-8"))["evals"]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "cases"
            generator["generate"](out)
            self.assertEqual(len(list(out.iterdir())), len(cases))
            for case in cases:
                path = out / f"fixture-{case['id']}"
                spec = (path / "case.yaml").read_text(encoding="utf-8")
                self.assertIn("  prompt: " + json.dumps(case["prompt"]) + "\n", spec)
                self.assertEqual(spec.count("    arm: both"), len(case["assertions"]))
                for assertion in case["assertions"]:
                    self.assertIn("    criteria: " + json.dumps(assertion) + "\n", spec)
                self.assertEqual((path / "setup.sh").exists(), bool(case["files"]))
            with self.assertRaises(FileExistsError):
                generator["generate"](out)

    @unittest.skipUnless(shutil.which("sh"), "requires a POSIX shell")
    def test_fixture_text_is_never_executed(self) -> None:
        scaffold = runpy.run_path(str(EVALS / "make_behavior.py"))["scaffold"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "files").mkdir()
            name = "sample dir/it's a $(touch bad) file"
            source = root / "files" / name
            source.parent.mkdir()
            source.write_bytes(b"don't execute $(touch bad)\r\n%sn")
            script = scaffold(["evals/files/" + name], root)
            subprocess.run(["sh", "-c", script], cwd=root, check=True)
            self.assertEqual((root / name).read_bytes(), source.read_bytes())
            self.assertFalse((root / "bad").exists())
            with self.assertRaises(ValueError):
                scaffold(["evals/files/../secret"], root)

    def test_behavior_evidence_and_signoff(self) -> None:
        helpers = runpy.run_path(str(EVALS / "check_signoff.py"))
        with patch.dict(sys.modules, check_signoff=SimpleNamespace(has_signoff=helpers["has_signoff"])):
            evaluate = runpy.run_path(str(EVALS / "check_behavior.py"))["evaluate"]
        source = [dict(id=5, prompt="Draft", assertions=["No sign-off"])]
        grade = dict(name="check-1", passed=True, scored=True, evidence="Review this draft.")
        arms = {k: [dict(graders=[grade.copy()])] for k in ("with", "without")}
        case = dict(name="fixture-5", arms=arms, promptMarkdown="Draft",
                    graders=[dict(name="check-1", graderMarkdown="No sign-off")])
        report = dict(cases=[case])
        self.assertEqual(evaluate(report, source)["fixture-5"]["with"], [])
        graded = arms["with"][0]["graders"][0]
        graded["evidence"] = "Signed-off-by: Example <test@example.com>"
        self.assertEqual(evaluate(report, source)["fixture-5"]["with"], ["signoff-in-draft"])
        graded.update(passed=False, evidence="Missing draft")
        self.assertEqual(evaluate(report, source)["fixture-5"]["with"], ["check-1"])
        for altered in (dict(report, partial=True), dict(cases=[case, case]),
                        dict(cases=[dict(case, promptMarkdown="different")]),
                        dict(cases=[dict(case, arms={"with": [], "without": []})])):
            with self.assertRaises(ValueError):
                evaluate(altered, source)
        graded["scored"] = False
        with self.assertRaises(ValueError):
            evaluate(report, source)

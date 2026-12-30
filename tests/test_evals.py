"""Smoke tests for the offline evaluation helpers."""

from __future__ import annotations

import contextlib
import io
import os
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

EVALS = Path(__file__).resolve().parents[1] / "plugins/kernel-development-skills/evals"


class EvalTest(unittest.TestCase):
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

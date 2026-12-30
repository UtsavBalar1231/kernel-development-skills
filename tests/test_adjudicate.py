"""Paired content adjudication must not rewrite grades or reveal arm metadata."""

from __future__ import annotations

import json
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

EVALS = Path(__file__).resolve().parents[1] / "plugins/kernel-development-skills/evals"
helpers = runpy.run_path(str(EVALS / "check_signoff.py"))
with patch.dict(sys.modules, check_signoff=SimpleNamespace(has_signoff=helpers["has_signoff"])):
    A = runpy.run_path(str(EVALS / "adjudicate.py"))


def report():
    case = dict(name="fixture-5", promptMarkdown="Draft a commit.",
                graders=[dict(name="content", type="llm", graderMarkdown="Explain the cause.")])
    case["arms"] = {}
    for arm in ("with", "without"):
        grade = dict(name="content", scored=True, passed=arm == "without", evidence="Cause X.")
        case["arms"][arm] = [dict(model="secret", tracePath="/secret", graders=[grade])]
    return dict(cases=[case])


class AdjudicationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "export"

    def prepare(self, data):
        self.raw = json.dumps(data).encode()
        A["export"](self.raw, self.folder, 2)
        packet = A["read"](self.folder / "questions.json")
        self.votes = [dict(reviewer=name, reviews=[
            dict(id=q["id"], quote="Cause X", reason="States cause", passed=True) for q in packet])
            for name in ("a", "b")]
        return packet

    def score(self):
        return A["score"](self.raw, self.folder, *self.votes)

    def test_blind_export_and_agreement(self):
        packet = self.prepare(report())
        self.assertEqual(len(packet), 2)
        for q in packet:
            self.assertEqual(set(q), {"id", "prompt", "answer", "rubric"})
            self.assertNotIn("secret", str(q))
        result = self.score()
        self.assertEqual([r["raw"] for r in result], [False, True])
        self.assertEqual([r["adjudicated"] for r in result], [True, True])
        self.assertEqual([r["status"] for r in result], ["corrected", "confirmed"])
        with self.assertRaises(FileExistsError):
            A["export"](self.raw, self.folder, 2)

    def test_dispute_and_blocker(self):
        self.prepare(report())
        for item in self.votes[0]["reviews"]:
            item["passed"] = False
        self.assertTrue(all(not r["adjudicated"] and r["status"] == "disputed" for r in self.score()))
        for item in self.votes[0]["reviews"]:
            item.update(passed=True, blocked=True)
        self.assertTrue(all(not r["adjudicated"] and r["status"] == "blocked" for r in self.score()))

    def test_invalid_ballots(self):
        self.prepare(report())
        for change in (dict(reviewer=" A "), dict(reviews=[]),
                       dict(reviews=self.votes[1]["reviews"] * 2)):
            with patch.dict(self.votes[1], change), self.assertRaises(ValueError):
                self.score()
        for change in (dict(quote="missing"), dict(reason=" "), dict(passed=1), dict(id="unknown")):
            with patch.dict(self.votes[1]["reviews"][0], change), self.assertRaises(ValueError):
                self.score()

    def test_non_overridable_checks(self):
        data = report()
        run = data["cases"][0]["arms"]["with"][0]
        run["graders"][0]["evidence"] += "\nSigned-off-by: Person <user@example.org>"
        data["cases"][0]["arms"]["without"][0]["critical"] = True
        self.prepare(data)
        self.assertTrue(all(r["status"] == "blocked" for r in self.score()))

    def test_drift(self):
        self.prepare(report())
        self.raw += b" "
        with self.assertRaisesRegex(ValueError, "report changed"):
            self.score()
        self.raw = self.raw[:-1]
        (self.folder / "questions.json").write_text("[]")
        with self.assertRaisesRegex(ValueError, "questions changed"):
            self.score()

    def test_missing_or_ineligible_evidence(self):
        data = report()
        case = data["cases"][0]
        run = case["arms"]["with"][0]
        for obj, changes in [(data, dict(partial=True)), (case["graders"][0], dict(type="tool_used")),
                             (case["arms"], dict(without=[])), (run, dict(error="interrupted")),
                             (run["graders"][0], dict(scored=False)), (run["graders"][0], dict(evidence=""))]:
            with patch.dict(obj, changes), self.assertRaises(ValueError):
                list(A["content"](data))

    def test_cost_recalculation_preserves_missed_route(self):
        meter = runpy.run_path(str(EVALS / "efficiency/measure.py"))
        rows, grades = [], []
        for name, task in meter["bank"]().items():
            for arm in ("without", "with"):
                target = meter["SKILLS"][task["skill"]] if arm == "with" else None
                missed = name == "lookup-01" and arm == "with"
                rows.append(dict(arm=arm, id=name, trial=1, host="test", models=["example"],
                                 cost=1, agents=0, seconds=1, success=not missed, failed_start=False,
                                 skills=[target] if target and not missed else []))
                grades.append(dict(arm=arm, case=name, trial=1, raw=not missed,
                                   adjudicated=True, status="corrected" if missed else "confirmed"))
        stub = SimpleNamespace(compare=meter["compare"], import_claude=lambda *_: map(dict, rows))
        with patch.dict(sys.modules, {"efficiency.measure": stub}):
            result = A["release_comparison"]({}, grades)
            self.assertEqual(result["raw"]["groups"]["all"]["with"]["completed"], 99)
            self.assertEqual(result["adjudicated"]["groups"]["all"]["with"]["cost_per_success"], 1)
            self.assertTrue(any(x.endswith(" routing") for x in result["adjudicated"]["violations"]))
            rows[0]["failed_start"] = True
            with self.assertRaises(ValueError):
                A["release_comparison"]({}, grades)

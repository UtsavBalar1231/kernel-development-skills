"""Exercise the local benchmark without models or kernel checkouts."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "plugins/kernel-development-skills/evals"
E = runpy.run_path(str(ROOT / "efficiency/measure.py"))
B = runpy.run_path(str(ROOT / "review/blind.py"))


def responses():
    return [dict(id=name, trial=1, host="test", models=["model"], arm=arm, cost=1, seconds=1, success=True,
                 agents=0, skills=[E["SKILLS"][r["skill"]]] if arm == "plugin" and r["skill"] != "none" else [])
            for name, r in E["bank"]().items() for arm in ("without", "plugin")]


class EfficiencyTests(unittest.TestCase):
    def test_trigger_cases_name_intended_skill(self):
        paths = list((ROOT / "trigger").glob("pos-*/case.yaml"))
        self.assertEqual(len(paths), 17)
        for path in paths:
            matches = [skill for skill in E["SKILLS"].values() if skill and skill in path.read_text()]
            self.assertEqual(len(matches), 1, path)

    def test_bank(self):
        cases = E["bank"]()
        self.assertEqual(Counter(n.split("-")[0] for n in cases),
                         dict(lookup=20, routine=20, implementation=15, complex=15, negative=20, handoff=10))
        self.assertEqual(len({r["prompt"] for r in cases.values()}), 100)
        self.assertEqual(len(E["bank"](True)), 12)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "suite"
            E["generate"](path)
            self.assertEqual(len(list(path.glob("*/case.yaml"))), 100)
            with self.assertRaises(FileExistsError):
                E["generate"](path)

    def test_pilot(self):
        pilot = E["bank"](True)
        rows = [r for r in responses() if r["id"] in pilot]
        self.assertFalse(E["compare"](rows, "plugin", pilot=True)["violations"])
        with self.assertRaises(ValueError):
            E["compare"](rows, "plugin")
        with self.assertRaises(ValueError):
            list(E["import_claude"]({"partial": True}, "plugin"))

    def test_pairing(self):
        rows = responses()
        compare = E["compare"]
        self.assertFalse(compare(rows, "plugin")["violations"])
        for bad in (rows[:-1], rows + rows[:1], [dict(rows[0], models=["other"])] + rows[1:]):
            with self.assertRaises(ValueError):
                compare(bad, "plugin")

    def test_unknown_metrics_and_crossed_models(self):
        rows = responses()
        rows[0].update(retries=1, failed_start=False, inputTokens=5)
        report = E["compare"](rows, "plugin")
        for key in ("errors", "retries", "inputTokens"):
            self.assertIsNone(report["groups"]["all"]["without"][key])
        for bad in (dict(models=["model", "other"]), dict(models=[None]), dict(host="another-host"),
                    dict(retries=-1), dict(failed_start=True), dict(cost=float("nan")), dict(trial=True)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                E["compare"]([dict(rows[0], **bad)] + rows[1:], "plugin")

    def test_gates_and_failed_attempt_cost(self):
        rows = responses()
        for r in rows[1::2]:
            r["cost"] = 1.31
        rows[1].update(success=False, skills=[], agents=1, failed_start=True)
        report = E["compare"](rows, "plugin")
        self.assertTrue({"cost_median", "cost_p90", "routine completion"}.issubset(report["violations"]))
        for why in ("routing", "delegation", "execution error"):
            self.assertTrue(any(item.endswith(why) for item in report["violations"]))
        self.assertAlmostEqual(report["groups"]["all"]["plugin"]["cost_per_success"], 131 / 99)

    def test_release_distinguishes_lookup_from_missed_routing(self):
        rows = responses()
        trial = next(x for x in rows if x["arm"] == "plugin" and x["id"] == "lookup-01")
        trial["skills"] = []
        self.assertTrue(E["compare"](rows, "plugin")["violations"])
        report = E["compare"](rows, "plugin", release=True)
        self.assertFalse(report["violations"])
        self.assertEqual(report["direct_lookups"], [("lookup-01", 1)])
        for field in ({"success": False}, {"skills": ["kernel-patch-review"]}, {"agents": 1}):
            altered = [dict(r, **field) if r is trial else r for r in rows]
            result = E["compare"](altered, "plugin", release=True)
            self.assertTrue(any(v.endswith("routing") for v in result["violations"]))
        trial["success"] = False
        self.assertEqual(E["compare"](rows, "plugin", release=True)["changes"]["lost"],
                         [("lookup-01", 1)])

    def test_release_cost_targets(self):
        rows = responses()
        for row in rows[1::2]:
            row["cost"] = 1.50
        self.assertFalse(E["compare"](rows, "plugin", release=True)["violations"])
        for row in rows[1::2]:
            row["cost"] += .001
        self.assertEqual(set(E["compare"](rows, "plugin", release=True)["violations"]),
                         {"cost_median", "cost_p90", "total_cost", "cost_per_success"})

    def test_release_cannot_offset_failed_trials(self):
        rows = responses()
        for row in rows[:2]:
            row["success"] = False
        report = E["compare"](rows, "plugin", release=True)
        self.assertFalse(report["changes"]["lost"])
        self.assertEqual(report["failed_trials"], [("lookup-01", 1)])
        self.assertTrue(report["violations"])
        repeated = responses() + [dict(r, trial=2) for r in rows]
        report = E["compare"](repeated, "plugin", repeats=2, release=True)
        self.assertEqual(report["failed_trials"], [("lookup-01", 2)])
        self.assertTrue(report["violations"])

    def test_release_compares_total_even_if_baseline_fails(self):
        rows = responses()
        for row in rows[::2]:
            row["success"] = False
        rows[0]["success"] = True
        rows[-1]["cost"] = 52
        self.assertIn("total_cost", E["compare"](rows, "plugin", release=True)["violations"])

    def test_skill_requires_successful_tool_result(self):
        skill = "kernel-development-skills"
        call = dict(type="tool_use", name="Skill", id="s", input={"skill": "plugin:" + skill})
        assistant = dict(type="assistant", message=dict(id="a", content=[call]))
        final = dict(type="result", modelUsage={"model": {"outputTokens": 5}})
        result = dict(type="tool_result", tool_use_id="s", content="response")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace"
            for reply in (result, dict(result, is_error=True), dict(result, tool_use_id="other"), None):
                with self.subTest(reply=reply):
                    events = [assistant, dict(type="user", message=dict(content=[reply])), final]
                    path.write_text("".join(json.dumps(e) + "\n" for e in events))
                    metrics = E["trace_metrics"](path)
                    self.assertEqual(metrics["skills"], [skill])
                    self.assertEqual(metrics["trace_error"], reply != result)

    def test_trace_matches_report_and_is_unique_across_copies(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a", Path(folder) / "b"
            events = [dict(type="assistant", message=dict(id="a", content=[])),
                      dict(type="result", session_id="same", total_cost_usd=.1, result="answer",
                           modelUsage={"model": {"outputTokens": 5}})]
            for path in (a, b):
                path.write_text("".join(json.dumps(e) + "\n" for e in events))
            run = dict(tracePath=str(a), error=None, durationSeconds=1, score=1,
                       costUsd=.3, judgeCostUsd=.2, graders=[dict(scored=True, evidence="answer")])
            case = E["bank"]()["lookup-01"]
            arms = {"with": [run]}
            report = dict(claudeVersion="test", cases=[dict(name=case["id"], promptMarkdown=case["prompt"],
                          graders=[dict(graderMarkdown=E["criterion"](case))], arms=arms)])
            self.assertTrue(next(E["import_claude"](report, "plugin"))["success"])
            for field, value, reason in (("costUsd", .25, "cost differs"),
                                         ("graders", [dict(scored=True, evidence="other")], "answer differs")):
                arms["with"] = [dict(run, **{field: value})]
                with self.assertRaisesRegex(ValueError, reason):
                    list(E["import_claude"](report, "plugin"))
            arms.update({"with": [run], "without": [dict(run, tracePath=str(b))]})
            with self.assertRaisesRegex(ValueError, "reused trial session"):
                list(E["import_claude"](report, "plugin"))

    def test_trace_cumulative_and_import(self):
        part = dict(type="tool_use", name="Read", id="read", input={"file_path": "test"})
        item = dict(type="tool_result", content="text")
        result = dict(type="result", modelUsage={"model": {"outputTokens": 5}},
                      subagent_stats={"spawned": 1})
        events = [dict(type="system", message="notice"),
                  dict(type="assistant", message=dict(id="a", content=[part, dict(part, id="2")])),
                  dict(type="user", message=dict(content=[item, item])), result, result]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace"
            path.write_text("".join(json.dumps(e) + "\n" for e in events))
            run = dict(tracePath=str(path), error=None, durationSeconds=4, score=1,
                       costUsd=3, judgeCostUsd=1, graders=[dict(scored=True)])
            case = E["bank"]()["lookup-01"]
            report = dict(claudeVersion="test", cases=[dict(name=case["id"], promptMarkdown=case["prompt"],
                          graders=[dict(graderMarkdown=E["criterion"](case))], arms={"with": [run]})])
            row, = E["import_claude"](report, "plugin")
            self.assertEqual((row["cost"], row["outputTokens"], row["repeatBytes"], row["agents"],
                              row["repeatReads"], row["calls"]), (2, 5, 4, 1, 1, 1))
            self.assertIsNone(row["inputTokens"])
            run["graders"][0]["scored"] = False
            failed, = E["import_claude"](report, "plugin")
            self.assertTrue(failed["failed_start"])
            self.assertFalse(failed["success"])
            self.assertEqual(failed["cost"], 2)
            report["cases"][0]["arms"]["without"] = [run]
            with self.assertRaisesRegex(ValueError, "reused trial"):
                list(E["import_claude"](report, "plugin"))
            report["cases"][0]["promptMarkdown"] = "different test"
            with self.assertRaisesRegex(ValueError, "differs"):
                list(E["import_claude"](report, "plugin"))
            path.write_text("")
            with self.assertRaises(ValueError):
                E["trace_metrics"](path)

    def test_blind_cohort(self):
        kinds = ["bug"] * 60 + ["comparison"] * 25 + ["series"] * 15
        rows = [dict(kind=kind, head=f"{i:040x}", base="f" * 40, bugs=["private"])
                for i, kind in enumerate(kinds, 1)]
        for i, row in enumerate(rows):
            if row["kind"] == "series":
                row["commits"] = [f"{i + 200:040x}", row["head"]]
        self.assertEqual(set(B["jobs"](rows, [])[0]), {"id", "base", "head"})
        for oid in ("31f3ff6fd194", "7656cd217761", "bf31689c9d64", "6da070dc0911", "30ba1f0636ea"):
            with self.assertRaisesRegex(ValueError, "previously exposed"):
                B["jobs"]([dict(rows[0], head=oid.ljust(40, "0"))] + rows[1:], [])
        original = json.loads((ROOT / "review/cases.json").read_text())
        for split in ("dev", "held"):
            old = next(r for r in original if r["split"] == split and r["bugs"])
            for oid in (old["commit"], old["bugs"][0]["fixed_by"].ljust(40, "0")):
                with self.assertRaisesRegex(ValueError, "previously exposed"):
                    B["jobs"]([dict(rows[0], head=oid)] + rows[1:], [])
                with self.assertRaisesRegex(ValueError, "previously exposed"):
                    B["jobs"](rows[:-1] + [dict(rows[-1], commits=[oid, rows[-1]["head"]])], [])
        with self.assertRaisesRegex(ValueError, "series commit"):
            B["jobs"](rows[:-1] + [dict(rows[-1], commits=[])], [])
        with self.assertRaises(ValueError):
            B["jobs"](rows, [rows[0]["head"]])
        with self.assertRaises(ValueError):
            B["jobs"](rows[:-1], [])
        rows[0]["head"] = rows[1]["head"]
        with self.assertRaises(ValueError):
            B["jobs"](rows, [])

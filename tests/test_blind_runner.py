"""Offline tests of the sealed review workflow."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REVIEW = Path(__file__).resolve().parents[1] / "plugins/kernel-development-skills/evals/review"
with patch.object(sys, "path", [str(REVIEW), *sys.path]):
    R = runpy.run_path(str(REVIEW / "runner.py"))
B = R["blind"]


class BlindRunnerTest(unittest.TestCase):
    def test_pilot(self):
        self.assertTrue(R["forecast"]([.1, .49], 49)["fits"])
        self.assertFalse(R["forecast"]([.1, .50], 49)["fits"])
        for pairs in ([.1], [.1, float("nan")], [.1, 0]):
            with self.assertRaises(ValueError):
                R["forecast"](pairs, 49)

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "source"
            repo.mkdir()

            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), "-c", "user.name=Tester",
                                                "-c", "user.email=test@example.com", *args],
                                               env={"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull,
                                                    "GIT_CONFIG_NOSYSTEM": "1"}).decode().strip()

            git("init", "-q")
            ids = []
            for i in range(10):
                (repo / "code").write_text(f"v{i}\n")
                git("add", "code")
                git("commit", "-qm", f"revision {i}")
                ids.append(git("rev-parse", "HEAD"))
            rows = [dict(base=a, head=b, subsystem=str(i)) for i, (a, b) in enumerate(zip(ids, ids[1:]))]
            B.validate_history(repo, rows)
            with self.assertRaisesRegex(ValueError, "history"):
                B.validate_history(repo, [*rows[:-1], dict(rows[-1], base=ids[0])])
            with self.assertRaisesRegex(ValueError, "subsystems"):
                B.validate_history(repo, rows[:5])
            out = root / "output"
            R["snapshot"](repo, {"base": ids[0], "head": ids[2]}, out)
            self.assertEqual((out / "linux/code").read_text(), "v2\n")
            self.assertFalse((out / "linux/.git").exists())
            series = (out / "series.patch").read_text()
            self.assertIn("revision 1", series)
            self.assertIn("revision 2", series)
            self.assertNotIn("revision 3", series)
            with self.assertRaisesRegex(ValueError, "exists"):
                R["snapshot"](repo, rows[0], out)
            if os.name == "posix":
                (repo / "leak").symlink_to("../../source/code")
                git("add", "leak")
                git("commit", "-qm", "outside link")
                with self.assertRaisesRegex(ValueError, "escapes"):
                    R["snapshot"](repo, dict(base=ids[-1], head=git("rev-parse", "HEAD")), root / "unsafe")
                self.assertFalse((root / "unsafe").exists())

    def test_paired_scores(self):
        labels = [dict(bugs=["one"])] * 60 + [{}] * 40
        jobs = [dict(id=str(i)) for i in range(100)]
        archive, reviews = {}, {}
        quote = "FINDING: high | file | function | outcome"
        for i, job in enumerate(jobs):
            pair, audit = {}, {}
            for arm in R["ARMS"]:
                found = i < (45 if arm == "with" else 40)
                pair[arm] = dict(answer=quote if found else "FINDINGS: none", cost=1, seconds=2,
                                 retries=0, complete=True)
                finding = dict(status="confirmed", evidence="file:1", quote=quote, severity="high", bug=1)
                audit[arm] = dict(fabricated=False, findings=[finding] if found else [])
            archive[str(i)], reviews[str(i)] = dict(pair, job=job), audit
        args = labels, jobs, archive, reviews
        report = R["score"](*args)
        self.assertTrue(report["passed"])
        self.assertEqual(report["arms"]["with"]["recall"], .75)
        reviews["0"]["with"]["fabricated"] = True
        self.assertFalse(R["score"](*args)["passed"])
        reviews["0"]["with"]["fabricated"] = False
        archive["0"]["with"]["cost"] = 52
        self.assertFalse(R["score"](*args)["passed"])
        archive["0"]["with"]["cost"] = 1
        reviews["0"]["with"]["findings"][0].update(status="unresolved", bug=None)
        self.assertFalse(R["score"](*args)["passed"])
        reviews["0"]["with"]["findings"] = []
        with self.assertRaisesRegex(ValueError, "every finding"):
            R["score"](*args)
        del archive["99"]
        with self.assertRaisesRegex(ValueError, "100 pairs"):
            R["score"](*args)

    def test_recorded_digests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            freeze = root / "freeze.json"
            freeze.write_text(json.dumps(B.freeze(REVIEW.parents[1])))
            rows = []
            for i, kind in enumerate(["bug"] * 60 + ["comparison"] * 25 + ["series"] * 15, 1):
                row = dict(kind=kind, base="f" * 40, head=f"{i:040x}", bugs=["one"], subsystem=str(i))
                if kind == "series":
                    row["commits"] = [f"{i + 100:040x}", row["head"]]
                rows.append(row)
            excluded = root / "exclude.txt"
            excluded.write_text("c" * 40)
            labels = root / "labels.json"
            labels.write_text(json.dumps(rows))
            jobs = root / "jobs.json"
            jobs.write_text(json.dumps(B.jobs(rows, [excluded.read_text()])))
            digest = B.fingerprint([freeze, excluded, labels, jobs])
            (root / "seal.json").write_text(json.dumps({"digest": digest}))
            (root / "answers.json").write_bytes(b"{}")
            command = [sys.executable, str(REVIEW / "runner.py"), "score", tmp, digest,
                       hashlib.sha256(b"original").hexdigest()]
            result = subprocess.run(command, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"digest mismatch", result.stderr)
            labels.write_text(json.dumps(rows, indent=2))
            result = subprocess.run(command, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"sealed corpus changed", result.stderr)

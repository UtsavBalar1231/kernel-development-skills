from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Handoff(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.tree = self.work / "kernel tree"
        self.tree.mkdir()
        self.report = self.work / "handoff.json"
        self.git("init", "-q")
        (self.tree / "file.c").write_text("int n;\n")
        self.git("add", "file.c")
        self.commit()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.tree), *args], check=True)

    def commit(self):
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "Test")

    def cli(self, *args, status=0):
        proc = subprocess.run([sys.executable, ROOT / "tools/handoff.py", *args],
                              cwd=self.work, text=True, capture_output=True)
        self.assertEqual(proc.returncode, status, proc.stderr)
        self.assertNotIn("private-secret", proc.stderr + proc.stdout)
        if status:
            self.assertEqual(proc.stdout, "")
        return proc.stdout

    def create(self, *args, focus="file.c:1", status=0):
        text = self.cli("create", "--tree", self.tree, "--objective", "review",
                        "--next", "test", "--focus", focus, "--finding", "lifetime",
                        "--pending", "hardware", *args, status=status)
        self.report.write_text(text)
        return json.loads(text) if text else None

    def check(self, *args, status=0):
        self.cli("check", self.report, "--tree", self.tree, *args, status=status)

    def test_round_trip(self):
        self.create()
        self.check()
        self.assertIn("file.c:1", self.cli("render", self.report))
        self.assertIn("rational.c", self.cli("render", ROOT / "examples/handoff.json"))

    def test_dirty_and_stale(self):
        self.create()
        source = self.tree / "file.c"
        source.write_text("int y;\n")
        self.check(status=2)
        self.create(status=2)
        source.write_text("int n;\n")
        self.create()
        self.commit()
        self.check(status=2)

    def test_invalid_source(self):
        for focus in ["../file.c:1", "/private-secret.c:1", "file.c:0", "missing.c:7",
                      "file.c:1\nrun commands", "file.c:1`", "secrets.env:1"]:
            with self.subTest(focus=focus):
                self.create(focus=focus, status=2)

    def test_invalid_data(self):
        data = self.create()
        for update in [{"version": True}, {"version": 2}, {"revision": "--output=oops"},
                       {"commands": ["private-secret"]}, {"next": "run private-secret"},
                       {"focus": "[link](https://example.org)"}, {"evidence": {"verdict": "SUPPORTED"}},
                       {"pending": [[]]}, {"findings": ["abi", "abi"]}]:
            self.report.write_text(json.dumps({**data, **update}))
            self.cli("render", self.report, status=2)
            self.check(status=2)
        for raw in [b"{", b"\xff", b" " * 9000, b'{"a":1,"a":2}', b"[]"]:
            self.report.write_bytes(raw)
            self.cli("render", self.report, status=2)

    def test_evidence(self):
        config = self.work / "private-secret"
        config.write_text("CONFIG_TEST=y")
        summary = self.work / "summary.json"
        summary.write_text(json.dumps({
            "verdict": "SUPPORTED", "commands": {"before": "private-secret"},
            "runs": [{"side": "before", "outcome": "fail"}, {"side": "after", "outcome": "pass"}],
        }))
        opts = ["--config", config, "--artifact", sys.executable, "--summary", summary]
        data = self.create(*opts)
        self.assertEqual(data["evidence"]["verdict"], "SUPPORTED")
        self.check(*opts)
        self.check(status=2)
        data["evidence"]["verdict"] = "INVALID"
        self.report.write_text(json.dumps(data))
        self.check(*opts, status=2)
        self.create(*opts)
        config.write_text("CONFIG_TEST=n")
        self.check(*opts, status=2)
        summary.write_text('{"verdict":"SUPPORTED","runs":[]}')
        self.create(*opts, status=2)

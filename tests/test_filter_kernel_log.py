"""Regression tests for bounded excerpts from kernel and build logs."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / (
    "plugins/kernel-development-skills/skills/kernel-development-skills/scripts/filter_kernel_log.py"
)


class FilterTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log = Path(tmp.name) / "build.log"

    def read(self, *flags: str, code: int = 0) -> str:
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.log), *flags],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def test_large_log(self) -> None:
        body = (b"foo.c:3: warning: unused variable\n" * 40000 +
                b"make[1]: *** [foo.o] Error 2\n\x1b[31mfoo.c:99: error: invalid type\x1b[0m\n"
                b"   int *foo = 42;\nbar.c:5: error: later\n")
        self.log.write_bytes(body)
        output = self.read()
        self.assertIn("40004 lines, 2 errors, 1 build stops, 40000 warnings", output)
        self.assertIn("> 40002: foo.c:99: error: invalid type", output)
        self.assertIn("int *foo", output)
        self.assertNotIn("\x1b", output)
        self.assertLess(len(output), 1200)
        self.assertEqual(self.log.read_bytes(), body)

    def test_targeted_lookup(self) -> None:
        self.log.write_bytes(b"WARNING: CPU: 0\n[ 1.23] BUG: KASAN: bad\nnode\xff\nnot ok 1 - case\n")
        self.assertIn("> 2: [ 1.23] BUG:", self.read())
        output = self.read("--line", "3", "--context", "0")
        self.assertIn("> 3: node", output)
        self.assertNotIn("BUG", output)
        self.assertIn("2 errors", output)
        self.read("--line", "5", code=2)
        self.read("--line", "0", code=2)
        self.read("--context", "21", code=2)

    def test_long_line_and_no_diagnostic(self) -> None:
        self.read(code=2)
        self.log.write_bytes(b"x" * 120000 + b"\nkasan: initialized\nkfence: initialized\n")
        self.assertIn("No matching diagnostic", self.read())
        self.log.write_bytes(b"x" * 120000 + b"\n" + b"z" * 500 + b": error: bad\n")
        output = self.read()
        self.assertIn("1 long line", output)
        self.assertIn("> 2: ...", output)
        self.assertIn("error: bad", output)
        self.assertLess(len(output), 1200)

"""Tests for prove_fix.py. Stdlib only, so they run on the Python 3.9 floor.

Run from the repository root: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.util
import json
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/kernel-development-skills/skills/kernel-prove-fix/scripts/prove_fix.py"

SPEC = importlib.util.spec_from_file_location("prove_fix", SCRIPT)
prove_fix = importlib.util.module_from_spec(SPEC)
sys.dont_write_bytecode = True  # harnesses load every file in a skill directory
SPEC.loader.exec_module(prove_fix)

PASS = "true"
FAIL = "exit 1"
SPLAT = "echo '[   12.345678] BUG: KASAN: slab-use-after-free in foo_remove+0x1c/0x40'"
SIGNATURE = "BUG: KASAN: slab-use-after-free in foo_remove"


def alive(pid: int) -> bool:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] != "Z"


class ProveCase(unittest.TestCase):
    def test_brief_preserves_evidence_and_limits_console(self) -> None:
        result = self.run_script("--before", "echo 'BUG: " + "x" * 4000 + "'", "--after", PASS,
                                 "--runs", "3", "--brief", "--out", "brief")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SUPPORTED", result.stdout)
        self.assertIn("before: 3 fault", result.stdout)
        self.assertIn("after: 3 pass", result.stdout)
        self.assertIn("summary.json", result.stdout)
        self.assertLess(len(result.stdout), 1000)
        summary = json.loads((self.tmp / "brief" / "summary.json").read_text())
        self.assertEqual(len(summary["runs"]), 6)
        self.assertIn("x" * 4000, summary["runs"][0]["signature"])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.count = 0

    def run_script(self, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=str(self.tmp), env=env, text=True, capture_output=True, timeout=60,
        )

    def prove(self, before: str, after: str, *args: str, runs: int = 1) -> tuple[int, dict]:
        self.count += 1
        result = self.run_script(
            "--before", before, "--after", after, "--runs", str(runs),
            "--out", f"out{self.count}", "--json", *args,
        )
        self.assertEqual(result.stderr, "")
        summary = json.loads(result.stdout)
        saved = json.loads((self.tmp / f"out{self.count}" / "summary.json").read_text())
        self.assertEqual(saved, summary)
        return result.returncode, summary

    def first_times(self, times: int, then: str = PASS, first: str = FAIL) -> str:
        """A command that does `first` on its first `times` runs and `then` afterwards."""
        counter = shlex.quote(str(self.tmp / f"counter{times}"))
        return f"echo >> {counter}; if [ $(wc -l < {counter}) -le {times} ]; then {first}; else {then}; fi"


class OutcomeTest(ProveCase):
    def outcome(self, command: str, *args: str) -> dict:
        return self.prove(command, PASS, *args)[1]["runs"][0]

    def test_exit_statuses_that_mean_the_test_did_not_run_are_invalid(self) -> None:
        for command in ("exit 125", "exit 126", "no-such-command-here", f"{SPLAT}; exit 125", "exit 255"):
            self.assertEqual(self.outcome(command)["outcome"], "invalid", command)

    def test_splat_wins_over_exit_status_and_timeout(self) -> None:
        self.assertEqual(self.outcome(SPLAT)["outcome"], "fault")
        self.assertEqual(self.outcome(f"{SPLAT}; exit 255")["outcome"], "fault")
        run = self.outcome(f"{SPLAT} >&2; exit 1")
        self.assertEqual((run["outcome"], run["signature"]), ("fault", SIGNATURE))
        self.assertEqual(self.outcome(f"{SPLAT}; sleep 30", "--timeout", "0.3")["outcome"], "fault")

    def test_fault_and_ignore_options(self) -> None:
        run = self.outcome("echo 'foo: probe failed'", "--fault", "probe failed")
        self.assertEqual((run["outcome"], run["signature"]), ("fault", "foo: probe failed"))
        self.assertEqual(self.outcome(SPLAT, "--ignore", "foo_remove")["outcome"], "pass")

    def test_fail_and_timeout(self) -> None:
        self.assertEqual(self.outcome(FAIL)["signature"], "exit status 1")
        run = self.outcome("sleep 30", "--timeout", "0.3")
        self.assertEqual((run["outcome"], run["exit_status"]), ("timeout", None))

    def test_exit_zero_without_the_expected_text_is_invalid(self) -> None:
        self.assertEqual(self.outcome("echo lost", "--pass-marker", "^DONE$")["outcome"], "invalid")
        self.assertEqual(self.outcome("echo DONE", "--reached", "foo_remove")["outcome"], "invalid")
        code, summary = self.prove(
            "echo in foo_remove; exit 1", "echo in foo_remove; echo DONE",
            "--pass-marker", "^DONE$", "--reached", "foo_remove", runs=3,
        )
        self.assertEqual((code, summary["verdict"]), (0, "SUPPORTED"))

    def test_failing_before_the_changed_code_is_no_evidence(self) -> None:
        for command in (FAIL, "sleep 30"):
            run = self.outcome(command, "--timeout", "0.3", "--reached", "foo_remove")
            self.assertEqual((run["outcome"], run["note"]), ("invalid", prove_fix.UNREACHED))
        run = self.outcome(SPLAT, "--reached", "foo_probe")
        self.assertEqual((run["outcome"], run["note"]), ("invalid", prove_fix.UNREACHED))

    def test_timeout_kills_the_whole_group_even_if_term_is_ignored(self) -> None:
        command = "trap '' TERM; sleep 30 & echo $! > pid; wait"
        self.outcome(command, "--timeout", "0.3")
        self.assertFalse(alive(int((self.tmp / "pid").read_text())))

    def test_processes_left_behind_by_a_finished_run_are_killed(self) -> None:
        self.outcome("sleep 30 & echo $! > pid")
        self.assertFalse(alive(int((self.tmp / "pid").read_text())))


class SignatureTest(unittest.TestCase):
    def signature(self, line: str) -> str | None:
        return prove_fix.splat_signature(line, [], [])

    def test_builtin_patterns(self) -> None:
        for line in (
            "BUG: kernel NULL pointer dereference",
            "kernel BUG at mm/slub.c:5!",
            "WARNING: CPU: 0 PID: 1 at kernel/foo.c:2 foo+0x1/0x2",
            "WARNING: possible circular locking dependency detected",
            "Oops: 0000 [#1] SMP",
            "Internal error: synchronous external abort",
            "KASAN: null-ptr-deref in range",
            "KCSAN: data-race in a / b",
            "KFENCE: out-of-bounds read",
            "UBSAN: shift-out-of-bounds in a.c:1",
            "general protection fault, probably for non-canonical address",
            "Unable to handle kernel paging request",
            "Kernel panic - not syncing: Fatal exception",
            "INFO: task cat:12 blocked for more than 120 seconds.",
            "rcu: INFO: rcu_preempt detected stalls on CPUs/tasks:",
            "watchdog: BUG: soft lockup - CPU#1 stuck for 22s!",
            "watchdog: Watchdog detected hard LOCKUP on cpu 1",
            "possible deadlock",
            "WARNING: suspicious RCU usage",
            "refcount_t: underflow; use-after-free.",
            "unreferenced object 0xffff888100000000 (size 64):",
            "SError Interrupt on CPU0",
            "DEBUG_LOCKS_WARN_ON(1)",
        ):
            self.assertIsNotNone(self.signature(line), line)

    def test_healthy_lines_are_not_splats(self) -> None:
        for line in ("DEBUG: probe", "WARNING: low disk", "kasan: KernelAddressSanitizer initialized"):
            self.assertIsNone(self.signature(line), line)

    def test_two_boots_of_one_bug_share_a_signature(self) -> None:
        for one, two in (
            (
                "[    1.000001] WARNING: CPU: 0 PID: 71 at drivers/a.c:42 foo+0x1c/0x40 [a]",
                "<4>[  900.5][ T9] WARNING: CPU: 3 PID: 8123 at drivers/a.c:45 foo+0x2c/0x50 [a]",
            ),
            (
                "WARNING: drivers/a.c:42 at foo+0x1c/0x40, CPU#0: insmod/71",
                "WARNING: drivers/a.c:45 at foo+0x1c/0x44, CPU#5: modprobe/902",
            ),
            (
                "watchdog: BUG: soft lockup - CPU#1 stuck for 22s! [kworker/1:2:33]",
                "watchdog: BUG: soft lockup - CPU#6 stuck for 23s! [kworker/6:0:4100]",
            ),
            (
                "INFO: task cat:12 blocked for more than 120 seconds.",
                "INFO: task cat:9001 blocked for more than 122 seconds.",
            ),
            (
                "Unable to handle kernel paging request at virtual address ffff800012345678",
                "Unable to handle kernel paging request at virtual address ffff8000deadbeef",
            ),
        ):
            self.assertEqual(self.signature(one), self.signature(two))


class VerdictTest(ProveCase):
    def test_runs_alternate_and_each_has_a_log(self) -> None:
        self.prove("echo before >> order; exit 1", "echo after >> order", runs=2)
        self.assertEqual((self.tmp / "order").read_text().split(), ["before", "after"] * 2)
        self.assertEqual(
            sorted(p.name for p in (self.tmp / "out1").glob("*.log")),
            ["after-01.log", "after-02.log", "before-01.log", "before-02.log"],
        )

    def test_proven(self) -> None:
        code, summary = self.prove(f"{SPLAT}; exit 1", PASS, runs=3)
        self.assertEqual((code, summary["verdict"]), (0, "SUPPORTED"))
        self.assertEqual(
            summary["sentence"],
            f"Without the patch 3 of 3 runs failed ({SIGNATURE}); with it 3 of 3 passed.",
        )

    def test_unrelated_failures_do_not_add_up_to_a_proof(self) -> None:
        # exit 1, exit 2, exit 3 are three different failures, each seen once.
        counter = shlex.quote(str(self.tmp / "n"))
        code, summary = self.prove(f"echo >> {counter}; exit $(wc -l < {counter})", PASS, runs=3)
        self.assertEqual((code, summary["verdict"]), (2, "INVALID"))

    def test_expect_names_the_failure_to_count(self) -> None:
        code, summary = self.prove(self.first_times(1, then=SPLAT), PASS, "--expect", "foo_remove", runs=4)
        self.assertEqual((code, summary["verdict"]), (0, "SUPPORTED"))
        self.assertIn(f"3 of 4 runs failed ({SIGNATURE})", summary["sentence"])
        code, summary = self.prove(FAIL, PASS, "--expect", "foo_remove", runs=3)
        self.assertEqual((code, summary["verdict"]), (1, "NOT REPRODUCED"))

    def test_unreached_crash_requires_explicit_boot_target(self) -> None:
        args = ("--reached", "ready", "--expect", "panic")
        for extra, expected in [((), "INVALID"), (("--early-boot",), "SUPPORTED")]:
            _, result = self.prove("echo Kernel panic", "echo ready", *args, *extra, runs=3)
            self.assertEqual(result["verdict"], expected)
            self.assertEqual(result["runs"][0]["signature"], "Kernel panic")

    def test_unexpected_boot_fault_and_missing_pass_reach_are_invalid(self) -> None:
        args = ("--early-boot", "--reached", "ready", "--expect", "panic")
        for before, after in (("echo BUG: unrelated", "echo ready"), ("echo Kernel panic", PASS)):
            code, result = self.prove(before, after, *args, runs=3)
            self.assertEqual((code, result["verdict"]), (2, "INVALID"))

    def test_clean_baseline_and_patch(self) -> None:
        code, result = self.prove(PASS, PASS)
        self.assertEqual((code, result["verdict"]), (1, "NOT REPRODUCED"))

    def test_broad_expect_does_not_pool_failures(self) -> None:
        command = self.first_times(1, then="echo BUG: KASAN: in bar", first=SPLAT)
        code, result = self.prove(command, PASS, "--expect", "KASAN", runs=3)
        self.assertEqual((code, result["verdict"]), (2, "INVALID"))

    def test_luck(self) -> None:
        # One clean run after 1 of 1 failed: (1/2) / (1 + 1/2 + 1/2) with a Jeffreys prior.
        self.assertAlmostEqual(prove_fix.luck(1, 1, 1), 0.25)
        self.assertGreater(prove_fix.luck(1, 50, 316), 0.05)
        self.assertLessEqual(prove_fix.luck(1, 50, 317), 0.05)
        for hits, needed in ((5, 2), (3, 5), (2, 10), (1, 31)):
            self.assertLessEqual(prove_fix.luck(hits, 5, needed), 0.05)
            self.assertGreater(prove_fix.luck(hits, 5, needed - 1), 0.05)

    def test_blank_arguments_cannot_prove_a_fix(self) -> None:
        for flag in ("--before", "--after", "--pass-marker", "--reached", "--expect", "--fault", "--ignore"):
            values = ("", "  ") if flag in ("--before", "--after") else ("", "  ", ".*")
            for value in values:
                with self.subTest(flag=flag, value=value):
                    result = self.run_script("--before", FAIL, "--after", PASS, flag, value,
                                             "--out", "unused")
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(flag, result.stderr)
                    self.assertFalse((self.tmp / "unused").exists())

    def test_invalid(self) -> None:
        code, summary = self.prove(FAIL, "exit 125")
        self.assertEqual((code, summary["verdict"]), (2, "INVALID"))

    def test_regression_when_only_after_fails(self) -> None:
        for after in (SPLAT, FAIL):
            code, summary = self.prove(PASS, after)
            self.assertEqual((code, summary["verdict"]), (1, "REGRESSION"))

    def test_not_fixed_says_whether_the_failure_changed(self) -> None:
        code, summary = self.prove(SPLAT, SPLAT)
        self.assertEqual((code, summary["verdict"]), (1, "NOT FIXED"))
        self.assertIn("the same failure", summary["details"][0])
        summary = self.prove(SPLAT, FAIL)[1]
        self.assertIn("a different failure: exit status 1", summary["details"][0])

    def test_too_few_runs_for_an_intermittent_bug(self) -> None:
        code, summary = self.prove(self.first_times(1), PASS, runs=5)
        self.assertEqual((code, summary["verdict"]), (1, "TOO FEW RUNS"))
        self.assertIn("baseline: 31.", summary["details"][-1])

    def test_a_single_failure_is_too_few(self) -> None:
        code, summary = self.prove(FAIL, PASS)
        self.assertEqual((code, summary["verdict"]), (1, "TOO FEW RUNS"))
        self.assertIn("(25%)", summary["details"][-1])

    def test_intermittent_bug_with_enough_runs_is_proven(self) -> None:
        code, summary = self.prove(self.first_times(4), PASS, runs=5)
        self.assertEqual((code, summary["verdict"]), (0, "SUPPORTED"))


class CommandLineTest(ProveCase):
    def test_text_output_and_default_directory_in_the_cache(self) -> None:
        env = dict(os.environ, XDG_CACHE_HOME=str(self.tmp / "cache"))
        result = self.run_script("--before", FAIL, "--after", PASS, "--runs", "3", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertTrue(lines[0].startswith("before-01  fail"), lines[0])
        self.assertIn("SUPPORTED", lines)
        out = Path(lines[-1][len("output: "):])
        self.assertEqual(out.parent, self.tmp / "cache" / "kernel-development-skills")
        self.assertTrue((out / "summary.json").is_file())
        self.assertEqual([p.name for p in self.tmp.iterdir()], ["cache"])

    def test_bad_arguments_exit_2_with_one_line(self) -> None:
        (self.tmp / "full").mkdir()
        (self.tmp / "full" / "x").write_text("x")
        for extra in (
            ["--runs", "0"],
            ["--timeout", "0"],
            ["--reached", "("],
            ["--fault", "["],
            ["--out", "full"],
            ["--out", "full/x"],
        ):
            result = self.run_script("--before", "touch ran", "--after", PASS, *extra)
            self.assertEqual(result.returncode, 2, extra)
            self.assertEqual(len(result.stderr.splitlines()), 1, result.stderr)
        self.assertFalse((self.tmp / "ran").exists())

    def interrupt(self, before: str, delay: float = 0) -> None:
        """Send SIGINT `delay` seconds after `before` has written its child's PID."""
        proc = subprocess.Popen(
            [sys.executable, str(SCRIPT), "--before", before, "--after", PASS, "--out", "out"],
            cwd=str(self.tmp), stdout=subprocess.DEVNULL,
        )
        self.addCleanup(proc.kill)
        pidfile = self.tmp / "pid"
        deadline = time.monotonic() + 10
        while not (pidfile.exists() and pidfile.read_text().strip()):
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.02)
        time.sleep(delay)
        proc.send_signal(signal.SIGINT)
        self.assertEqual(proc.wait(timeout=10), 130)
        self.assertFalse(alive(int(pidfile.read_text())))

    def test_interrupt_kills_the_group_and_writes_a_summary(self) -> None:
        self.interrupt("sleep 30 & echo $! > pid; wait")
        summary = json.loads((self.tmp / "out" / "summary.json").read_text())
        self.assertEqual(summary["verdict"], "INTERRUPTED")

    def test_interrupt_during_the_grace_period_still_kills(self) -> None:
        # The shell exits at once, leaving a child that ignores TERM.
        self.interrupt("trap '' TERM; sleep 30 & echo $! > pid", delay=0.3)


if __name__ == "__main__":
    unittest.main()

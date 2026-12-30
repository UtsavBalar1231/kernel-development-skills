"""Tests for the bundled scripts. Stdlib only, so they run on the Python 3.9 floor.

Run from the repository root: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "kernel-development-skills"
SCRIPTS = PLUGIN / "skills" / "kernel-development-skills" / "scripts"
FIXTURES = PLUGIN / "evals" / "files"


def run_script(name: str, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *args], cwd=str(cwd), text=True, capture_output=True
    )


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
        cwd=str(cwd),
        check=True,
        capture_output=True,
    )


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class KernelTreeCase(unittest.TestCase):
    """A git repository shaped like a kernel tree, inside an SDK directory with a wrapper."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sdk = Path(self.tmp.name).resolve() / "sdk"
        self.tree = self.sdk / "kernel"
        write(self.sdk / "build.sh", "#!/bin/sh\n")
        write(self.tree / "drivers/hwmon/old.c", "int old;\n")
        write(self.tree / "tools/testing/selftests/mm/Makefile", "\n")
        write(self.tree / "tools/testing/selftests/bpf/Makefile", "\n")
        # A suite directory without a Makefile is not a kselftest target.
        (self.tree / "tools/testing/selftests/net").mkdir(parents=True)
        git(self.tree, "init", "-q")
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "init")


class TriageTest(KernelTreeCase):
    def test_brief_and_json_cover_every_path(self) -> None:
        paths = [f"drivers/foo/x{i}.c" for i in range(80)] + ["arch/arm/boot/dts/foo.dtsi"]
        brief = run_script("triage_kernel_change.py", "--brief", *paths, cwd=self.tree)
        self.assertEqual(brief.returncode, 0, brief.stderr)
        self.assertLess(len(brief.stdout), 1200)
        for hint in ("81 path(s)", "Shared .dtsi", "build.sh", "--json", "omitted"):
            self.assertIn(hint, brief.stdout)
        result = run_script("triage_kernel_change.py", "--json", *paths, cwd=self.tree)
        plan = json.loads(result.stdout)
        self.assertEqual([entry["path"] for entry in plan["paths"]], paths)
        self.assertIn("devicetree.md", plan["paths"][-1]["references"])
        self.assertTrue(plan["common_checks"])
        self.assertIn("build.sh", plan["wrapper"])

    def test_no_paths_and_mode_conflict(self) -> None:
        for mode in ("--brief", "--json"):
            result = run_script("triage_kernel_change.py", mode, cwd=self.tree)
            self.assertEqual(result.returncode, 0)
            if mode == "--brief":
                self.assertIn("No changed paths", result.stdout)
            else:
                self.assertEqual(json.loads(result.stdout)["paths"], [])
        result = run_script("triage_kernel_change.py", "--brief", "--json", cwd=self.tree)
        self.assertEqual(result.returncode, 2)

    def test_default_mode_lists_untracked_files_from_a_subdirectory(self) -> None:
        write(self.tree / "drivers/hwmon/new.c", "int new;\n")
        result = run_script("triage_kernel_change.py", cwd=self.tree / "drivers/hwmon")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("## `drivers/hwmon/new.c`", result.stdout)

    def test_wrapper_above_the_git_root_is_found(self) -> None:
        result = run_script("triage_kernel_change.py", "drivers/hwmon/old.c", cwd=self.tree)
        self.assertIn(str(self.sdk / "build.sh"), result.stdout)

    def test_overlay_is_checked_through_a_composite_dtb(self) -> None:
        result = run_script(
            "triage_kernel_change.py", "arch/arm64/boot/dts/acme/cam.dtso", cwd=self.tree
        )
        self.assertNotIn("cam.dtbo`", result.stdout)
        self.assertIn("never schema-checked", result.stdout)

    def test_core_kernel_code_gets_object_checks_and_its_selftests(self) -> None:
        result = run_script("triage_kernel_change.py", "mm/slub.c", "net/core/dev.c", cwd=self.tree)
        self.assertIn("`make W=1 mm/slub.o`", result.stdout)
        self.assertIn("TARGETS=mm run_tests", result.stdout)
        # selftests/net has no Makefile in this tree, so no target is suggested for net/.
        self.assertNotIn("TARGETS=net", result.stdout)

    def test_skipped_by_default_suites_get_an_empty_skip_list(self) -> None:
        result = run_script("triage_kernel_change.py", "kernel/bpf/verifier.c", cwd=self.tree)
        self.assertIn("TARGETS=bpf SKIP_TARGETS= run_tests", result.stdout)

    def test_long_path_lists_are_capped(self) -> None:
        paths = [f"drivers/foo/f{i}.c" for i in range(45)]
        result = run_script("triage_kernel_change.py", *paths, cwd=self.tree)
        self.assertEqual(result.stdout.count("\n## `"), 40)
        self.assertIn("5 more paths not shown: drivers (5).", result.stdout)

    def test_option_like_revision_is_refused(self) -> None:
        target = self.tree / "pwned"
        for script in ("triage_kernel_change.py", "check_kernel_api_patterns.py"):
            result = run_script(script, f"--against=--output={target}", cwd=self.tree)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(target.exists())


class ApiCheckerTest(KernelTreeCase):
    def test_brief_preserves_totals_and_strict_status(self) -> None:
        write(self.tree / "drivers/foo.c", "strcpy(a, b);\n" * 1000 + "del_timer(&t);\n")
        result = run_script("check_kernel_api_patterns.py", "--brief", "--strict", "drivers/foo.c", cwd=self.tree)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("1001 advisory", result.stdout)
        self.assertIn(":1001:", result.stdout)
        self.assertEqual(result.stdout.count("strcpy"), 1)
        self.assertLess(len(result.stdout), 500)
        missing = run_script("check_kernel_api_patterns.py", "--brief", "gone", "missing", cwd=self.tree)
        self.assertEqual(missing.returncode, 2)
        self.assertIn("2 missing", missing.stderr)

    def findings(self, *args: str, cwd: Path) -> list:
        result = run_script("check_kernel_api_patterns.py", "--json", *args, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_default_mode_from_a_subdirectory_scans_changed_and_untracked_files(self) -> None:
        write(self.tree / "drivers/hwmon/old.c", "void f(void) { strcpy(a, b); }\n")
        write(self.tree / "drivers/hwmon/new.c", "#include <linux/gpio.h>\n")
        found = {(f["path"], f["rule"]) for f in self.findings(cwd=self.tree / "drivers/hwmon")}
        self.assertIn(("drivers/hwmon/old.c", "strcpy"), found)
        # legacy-gpio only applies under drivers/, so this also proves the path is tree-relative.
        self.assertIn(("drivers/hwmon/new.c", "legacy-gpio"), found)

    def test_each_rule_fires_on_the_api_it_names(self) -> None:
        samples = {
            "platform-remove-int": "static int foo_remove(struct platform_device *pdev)",
            "pm-runtime-get-sync": "ret = pm_runtime_get_sync(dev);",
            "no-llseek": ".llseek = no_llseek,",
            "class-create-owner": 'cls = class_create(THIS_MODULE, "foo");',
            "asm-unaligned": "#include <asm/unaligned.h>",
            "pwm-apply-state": "pwm_apply_state(pwm, &state);",
            "strtobool": "ret = strtobool(buf, &on);",
            "legacy-gpio": "#include <linux/gpio/legacy.h>",
            "kmalloc-obj": "st = devm_kzalloc(dev, sizeof(*st), GFP_KERNEL);",
            "alloc-mul": "p = devm_kzalloc(dev, n * sizeof(*p), GFP_KERNEL);",
            "workqueue-placement": 'wq = alloc_workqueue("foo", WQ_BH, 0);',
            "timer-del": "del_timer_sync(&t);",
            "remove-new": ".remove_new = foo_remove,",
        }
        for rule, line in samples.items():
            with self.subTest(rule=rule):
                write(self.tree / "drivers/sample.c", line + "\n")
                rules = [f["rule"] for f in self.findings("drivers/sample.c", cwd=self.tree)]
                self.assertIn(rule, rules)

    def test_correct_code_is_left_alone(self) -> None:
        write(
            self.tree / "drivers/fine.c",
            'wq = alloc_workqueue("foo", WQ_BH | WQ_PERCPU, 0);\n'
            "st = devm_kzalloc_obj(dev, *st);\n"
            "static void foo_remove(struct platform_device *pdev)\n"
            "ret = pm_runtime_resume_and_get(dev);\n"
            "#include <linux/unaligned.h>\n",
        )
        self.assertEqual(self.findings("drivers/fine.c", cwd=self.tree), [])

    def test_comments_are_ignored_and_strings_are_kept(self) -> None:
        write(
            self.tree / "drivers/foo.c",
            '/* strcpy(a, b); */\n// del_timer(&t);\nvoid f(void) { pr_info("%p\\n", p); }\n',
        )
        rules = [f["rule"] for f in self.findings("drivers/foo.c", cwd=self.tree)]
        self.assertEqual(rules, ["raw-pointer-print"])

    def test_patch_scan_reports_only_added_lines(self) -> None:
        patch = (
            "--- a/drivers/foo.c\n+++ b/drivers/foo.c\n@@ -10,3 +10,3 @@\n"
            " strcpy(keep, context);\n-strlcpy(gone, removed, 4);\n+strncpy(added, line, 4);\n"
            " return 0;\n"
        )
        write(self.tree / "fix.patch", patch)
        found = [(f["line"], f["rule"]) for f in self.findings("fix.patch", cwd=self.tree)]
        self.assertEqual(found, [(11, "strncpy")])

    def test_review_fixture_patch(self) -> None:
        rules = {f["rule"] for f in self.findings(str(FIXTURES / "e3-acme-sensor.diff"), cwd=ROOT)}
        self.assertLessEqual({"strcpy", "legacy-gpio", "raw-ioremap", "platform-remove-int"}, rules)

    def test_exit_codes(self) -> None:
        write(self.tree / "drivers/foo.c", "void f(void) { strcpy(a, b); }\n")
        strict = run_script("check_kernel_api_patterns.py", "--strict", "drivers/foo.c", cwd=self.tree)
        self.assertEqual(strict.returncode, 1)
        missing = run_script("check_kernel_api_patterns.py", "nope.c", cwd=self.tree)
        self.assertEqual(missing.returncode, 2)


class DocIndexTest(unittest.TestCase):
    def test_writes_only_to_the_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "tree"
            out = Path(tmp) / "out"
            write(tree / "Makefile", "VERSION = 7\nPATCHLEVEL = 0\nSUBLEVEL = 0\n")
            write(tree / "Documentation/process/submitting-patches.rst", "Submitting patches\n====\n")
            secret = tree / "Documentation/process/unreadable.rst"
            write(secret, "x\n")
            secret.chmod(0)  # removing the temporary directory needs no read access
            before = sorted(p.relative_to(tree) for p in tree.rglob("*"))
            result = run_script("index_kernel_docs.py", str(tree), "--out", str(out), cwd=Path(tmp))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Linux 7.0.0", result.stdout)
            self.assertEqual(before, sorted(p.relative_to(tree) for p in tree.rglob("*")))
            index = (out / "kernel-doc-index.jsonl").read_text(encoding="utf-8").splitlines()
            titles = [json.loads(line)["title"] for line in index]
            self.assertIn("Submitting patches", titles)
            if os.geteuid() != 0:  # root can read a mode-0 file
                self.assertIn("skipped 1 unreadable", result.stderr)

    def test_missing_documentation_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_script("index_kernel_docs.py", tmp, cwd=Path(tmp))
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()

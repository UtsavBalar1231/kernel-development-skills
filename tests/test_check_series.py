"""Tests for check_series.py, on throwaway git repositories. Stdlib only."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "plugins/kernel-development-skills/skills/kernel-patch-review/scripts/check_series.py"
)
BINDING = "Documentation/devicetree/bindings/foo/acme,foo.yaml"
BOARD = "arch/arm64/boot/dts/acme/board.dts"
AUTHOR = "t <t@example.org>"


def node(compatible: str) -> str:
    return f'/ {{\n\tcompatible = "acme,board";\n\n\tfoo@0 {{\n\t\tcompatible = "{compatible}";\n\t}};\n}};\n'


def driver(*compatibles: str) -> str:
    entries = "".join(f'\t{{ .compatible = "{value}" }},\n' for value in compatibles)
    return f"static const struct of_device_id ids[] = {{\n{entries}\t{{ }}\n}};\n"


def schema(*compatibles: str) -> str:
    entries = "".join(f"      - {value}\n" for value in compatibles)
    return f"properties:\n  compatible:\n    enum:\n{entries}"


class SeriesCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.tree = self.tmp / "linux"
        self.tree.mkdir()
        self.git("init", "-q")
        self.base = self.commit(
            "init",
            {
                "MAINTAINERS": "FOO\nF:\tdrivers/foo/\nF:\tDocumentation/devicetree/bindings/foo/\n\n"
                "THE REST\nF:\t*\nF:\t*/\n",
                BINDING: schema("acme,foo", "acme,board"),
                "drivers/foo/foo.c": driver("acme,foo"),
                "drivers/foo/Kconfig": "config FOO\n\ttristate \"foo\"\n",
                "drivers/foo/Makefile": "obj-$(CONFIG_FOO) += foo.o\n",
                BOARD: node("acme,foo"),
            },
        )

    def git(self, *args: str, cwd: Path = None) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false",
             # A contributor's global hooks would rewrite the messages under test.
             "-c", "core.hooksPath=/dev/null", *args],
            cwd=str(cwd or self.tree),
            check=True,
            text=True,
            capture_output=True,
        ).stdout.strip()

    def commit(self, subject: str, files: dict = None, body: str = "", signoff: str = AUTHOR,
               prose: str = "Foo fails without it, seen on the bench.") -> str:
        for name, text in (files or {}).items():
            path = self.tree / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        trailers = f"Signed-off-by: {signoff}\n" if signoff else ""
        self.git("commit", "-q", "--allow-empty", "-m", subject, "-m", f"{prose}\n\n{body}\n{trailers}".strip() or "x")
        return self.git("rev-parse", "HEAD")

    def script(self, *args: str, cwd: Path = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=str(cwd or self.tree), text=True, capture_output=True
        )

    def findings(self, *args: str, cwd: Path = None, checkpatch: bool = False) -> list:
        flags = ["--checkpatch"] if checkpatch else ["--no-checkpatch"]
        result = self.script("--json", *flags, *args, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def messages(self, check: str, *args: str) -> list:
        return [(f["level"], f["message"]) for f in self.findings(*args) if f["check"] == check]


class FixesTest(SeriesCase):
    def test_brief_bounds_findings_and_preserves_status(self) -> None:
        self.commit("foo: fix", body="".join(f'Fixes: {self.base[:12]} ("wrong{i}")\n' for i in range(12)))
        full = self.findings("HEAD")
        self.assertGreaterEqual(len(full), 12)
        brief = self.script("--strict", "--brief", "HEAD")
        self.assertEqual(brief.returncode, 1, brief.stderr)
        self.assertEqual(brief.stdout.count("fixes-tag:"), 4)
        self.assertIn(f"{len(full) - 4} more finding(s)", brief.stdout)
        self.assertIn("12 error(s)", brief.stdout)
        self.assertIn("Not checked here", brief.stdout)

    def test_a_correct_tag_and_full_trailers_are_clean(self) -> None:
        self.commit("foo: fix", body=f'Fixes: {self.base[:12]} ("init")\nCc: stable@vger.kernel.org\n')
        self.assertEqual(self.findings("HEAD"), [])

    def test_wrong_tags_are_errors_with_the_right_line(self) -> None:
        right = f'Fixes: {self.base[:12]} ("init")'
        for tag in (f'Fixes: {self.base[:8]} ("init")', f'Fixes: {self.base[:12]} ("wrong")',
                    f"Fixes: {self.base[:12]}"):
            self.commit("foo: fix", body=f"{tag}\n")
            [(level, message)] = self.messages("fixes-tag")
            self.assertEqual(level, "error", tag)
            self.assertIn(right, message)

    def test_missing_and_unrelated_commits_are_errors(self) -> None:
        self.git("checkout", "-q", "-b", "side")
        other = self.commit("side work", {"side": "1\n"})
        self.git("checkout", "-q", "-")
        self.commit("foo: fix", body=f'Fixes: {other[:12]} ("side work")\nFixes: {"0" * 12} ("gone")\n')
        messages = self.messages("fixes-tag")
        self.assertEqual([level for level, _ in messages], ["error", "error"])
        self.assertIn("not an ancestor", messages[0][1])
        self.assertIn("no commit", messages[1][1])

    def test_fixing_a_commit_of_the_same_series_is_an_error(self) -> None:
        first = self.commit("foo: add", {"a": "1\n"})
        self.commit("foo: fix add", body=f'Fixes: {first[:12]} ("foo: add")\n')
        [(level, message)] = self.messages("fixes-tag", f"{self.base}..HEAD")
        self.assertEqual(level, "error")
        self.assertIn("squash", message)

    def test_a_shallow_clone_cannot_check(self) -> None:
        self.commit("foo: fix", body=f'Fixes: {self.base[:12]} ("init")\n')
        clone = self.tmp / "shallow"
        self.git("clone", "-q", "--depth", "2", self.tree.as_uri(), str(clone))
        self.assertEqual(self.findings("HEAD", cwd=clone), [])
        self.commit("foo: fix again", body=f'Fixes: {"0" * 12} ("gone")\n')
        clone = self.tmp / "shallower"
        self.git("clone", "-q", "--depth", "2", self.tree.as_uri(), str(clone))
        found = self.findings("HEAD", cwd=clone)
        self.assertEqual([(f["level"], f["check"]) for f in found], [("note", "fixes-tag")])
        self.assertIn("cannot check: not in this clone", found[0]["message"])

    def test_the_shallow_boundary_is_not_read_as_all_new(self) -> None:
        self.commit("foo: next", {"drivers/bar/bar.c": "int x;\n"})
        clone = self.tmp / "boundary"
        self.git("clone", "-q", "--depth", "1", self.tree.as_uri(), str(clone))
        found = self.findings("HEAD", cwd=clone)
        self.assertEqual([(f["level"], f["check"]) for f in found], [("note", "tree")])


class MessageTest(SeriesCase):
    def checks(self) -> set:
        return {(f["level"], f["check"]) for f in self.findings("HEAD")}

    def test_missing_author_signoff_is_an_error(self) -> None:
        self.commit("foo: a", signoff="Someone <else@example.org>")
        self.assertEqual(self.checks(), {("error", "signoff")})
        self.commit("foo: b", signoff="Other Name <T@Example.org>")
        self.assertEqual(self.checks(), set())

    def test_trailer_notes(self) -> None:
        self.commit(
            "UPSTREAM: foo: a",
            body="Reported-by: A <a@example.org>\nCc: <stable@vger.kernel.org>\nChange-Id: I123\n",
        )
        self.assertEqual(
            self.checks(),
            {("note", name) for name in ("reported-by", "cc-stable", "change-id", "subject-prefix")},
        )

    def test_reported_by_with_a_link_is_clean(self) -> None:
        self.commit("foo: a", body="Reported-by: A <a@example.org>\nCloses: https://example.org/1\n")
        self.assertEqual(self.checks(), set())

    def test_a_dash_line_cuts_the_message(self) -> None:
        self.commit("foo: a", body="text\n---\nnotes\n")
        self.assertEqual(self.checks(), {("error", "message-cut")})
        self.commit("foo: b", body="----------\n---x\n")
        self.assertEqual(self.checks(), set())

    def test_assisted_by_is_noted_only_where_the_tree_does_not_know_it(self) -> None:
        self.commit("foo: a", body="Assisted-by: Tool:model-1\n")
        self.assertEqual(self.checks(), {("note", "assisted-by")})
        self.commit("docs: tags", {"Documentation/process/submitting-patches.rst": "Assisted-by:\n"})
        self.commit("foo: b", body="Assisted-by: Tool:model-1\n")
        self.assertEqual(self.checks(), set())


class CompatibleTest(SeriesCase):
    def test_binding_after_its_user_is_an_error(self) -> None:
        self.commit("foo: add bar", {"drivers/foo/foo.c": driver("acme,foo", "acme,bar")})
        self.commit("dt-bindings: add bar", {BINDING: schema("acme,foo", "acme,board", "acme,bar")})
        [(level, message)] = self.messages("binding-order", f"{self.base}..HEAD")
        self.assertEqual(level, "error")
        self.assertIn('"acme,bar"', message)

    def test_binding_first_is_clean(self) -> None:
        self.commit("dt-bindings: add bar", {BINDING: schema("acme,foo", "acme,board", "acme,bar")})
        self.commit("foo: add bar", {"drivers/foo/foo.c": driver("acme,foo", "acme,bar")})
        self.commit("arm64: dts: use bar", {BOARD: node("acme,bar")})
        self.assertEqual(self.findings(f"{self.base}..HEAD"), [])

    def test_a_longer_compatible_does_not_document_a_shorter_one(self) -> None:
        self.commit("dt-bindings: add bar-v2", {BINDING: schema("acme,foo", "acme,board", "acme,bar-v2")})
        self.commit("foo: add bar", {"drivers/foo/foo.c": driver("acme,foo", "acme,bar")})
        [(level, message)] = self.messages("undocumented-compatible")
        self.assertEqual((level, '"acme,bar"' in message), ("note", True))

    def test_a_dts_typo_is_an_error_naming_the_likely_string(self) -> None:
        self.commit("arm64: dts: typo", {BOARD: node("acme,f0o")})
        [(level, message)] = self.messages("unknown-compatible")
        self.assertEqual(level, "error")
        self.assertIn('likely meant "acme,foo"', message)

    def test_known_to_c_or_old_or_commented_out_is_not_unknown(self) -> None:
        self.commit("foo: add", {"drivers/foo/foo.h": '#define ID "acme,quux"\n'})
        self.commit("arm64: dts: use", {BOARD: node("acme,quux") + '/* compatible = "acme,nope"; */\n'})
        self.assertEqual(self.messages("unknown-compatible"), [])

    def test_root_family_and_unprefixed_strings_are_only_notes(self) -> None:
        self.commit(
            "dt-bindings: family",
            {"Documentation/devicetree/bindings/foo/fam.yaml": "items:\n  - pattern: '^acme,x[0-9]+-uart$'\n"},
        )
        board = node("acme,x1-uart").replace('"acme,board"', '"acme,board-two"')
        self.commit("arm64: dts: new", {BOARD: board + '/ { bar { compatible = "widget"; }; };\n'})
        levels = [level for level, _ in self.messages("unknown-compatible")]
        self.assertEqual(levels, ["note", "note", "note"])

    def test_a_naming_rule_pattern_does_not_soften_a_typo(self) -> None:
        directory = "Documentation/devicetree/bindings/foo"
        self.commit(
            "dt-bindings: naming",
            {
                f"{directory}/acme-soc.yaml": "- pattern: '^acme,f.+$'\n",
                f"{directory}/any.yaml": "- pattern: '^acme,.+$'\n",
            },
        )
        self.commit("arm64: dts: typo", {BOARD: node("acme,f0o")})
        self.assertEqual([level for level, _ in self.messages("unknown-compatible")], ["error"])


class TreeTest(SeriesCase):
    def test_mixed_patches_are_noted(self) -> None:
        self.commit("all", {BINDING: schema("acme,foo", "acme,board", "acme,z"), BOARD: node("acme,z"),
                            "drivers/foo/foo.c": driver("acme,foo", "acme,z")})
        self.assertEqual([level for level, _ in self.messages("mixed-patch")], ["note", "note"])
        self.commit("driver only", {"drivers/foo/foo.c": driver("acme,foo")})
        self.assertEqual(self.messages("mixed-patch"), [])

    def test_new_files_need_a_maintainers_pattern(self) -> None:
        self.commit("add", {"drivers/foo/new.c": "int a;\n", "drivers/bar/bar.c": "int b;\n"})
        [(level, message)] = self.messages("maintainers")
        self.assertEqual((level, "drivers/bar/bar.c" in message), ("note", True))
        self.commit("claim", {"MAINTAINERS": "FOO\nF:\tdrivers/foo/\n\nBAR\nF:\tdrivers/ba?/*.c\n"})
        self.assertEqual(self.messages("maintainers", f"{self.base}..HEAD"), [])

    def test_kconfig_symbols(self) -> None:
        kconfig = "config FOO\n\ttristate \"foo\"\nconfig USED\n\tbool\nconfig SELECTED\n\tbool\n"
        self.commit(
            "add symbols",
            {
                "drivers/foo/Kconfig": kconfig + "config DEAD\n\tbool\nconfig OTHER\n\tbool\n\tselect SELECTED\n",
                "drivers/foo/foo.h": "#if IS_ENABLED(CONFIG_USED) || defined(CONFIG_OTHER_MODULE)\n#endif\n",
            },
        )
        [(level, message)] = self.messages("kconfig-unused")
        self.assertEqual((level, "DEAD" in message), ("note", True))
        self.assertEqual(self.messages("kconfig-undefined"), [])
        self.commit("makefile", {"drivers/foo/Makefile": "obj-$(CONFIG_FOO) += foo.o\nobj-$(CONFIG_FO0) += x.o\n"})
        [(level, message)] = self.messages("kconfig-undefined")
        self.assertEqual((level, "FO0" in message), ("error", True))

    def test_contents_come_from_the_commit_not_the_working_tree(self) -> None:
        self.commit("arm64: dts: typo", {BOARD: node("acme,f0o")})
        (self.tree / BOARD).unlink()
        (self.tree / BINDING).write_text(schema("acme,f0o"), encoding="utf-8")
        self.assertEqual([level for level, _ in self.messages("unknown-compatible")], ["error"])


@unittest.skipUnless(shutil.which("perl"), "perl is not installed")
class CheckpatchTest(SeriesCase):
    STUB = 'print "$ARGV[-1]:7: ERROR: bad\\n$ARGV[-1]:9: WARNING: meh\\n"; exit 1;\n'

    def checkpatch(self) -> list:
        found = self.findings("HEAD", checkpatch=True)
        return [(f["level"], f["message"]) for f in found if f["check"] == "checkpatch"]

    def test_lines_are_relayed_and_failures_reported_as_not_run(self) -> None:
        self.commit("foo: a")
        self.assertIn("not in the working tree", self.checkpatch()[0][1])
        script = self.tree / "scripts/checkpatch.pl"
        script.parent.mkdir()
        script.write_text(self.STUB, encoding="utf-8")
        self.assertEqual(
            self.checkpatch(),
            [("error", "ERROR: bad (patch line 7)"), ("note", "WARNING: meh (patch line 9)")],
        )
        script.write_text('die "boom\\n";\n', encoding="utf-8")
        [(level, message)] = self.checkpatch()
        self.assertEqual((level, message.startswith("not run: boom")), ("note", True))

    def test_static_default(self) -> None:
        self.commit("foo: a")
        script = self.tree / "scripts/checkpatch.pl"
        script.parent.mkdir()
        script.write_text(self.STUB, encoding="utf-8")
        self.assertEqual(json.loads(self.script("--json").stdout), [])

    def test_checkpatch_skipped_when_series_changes_a_helper(self) -> None:
        self.commit("prepare", {"scripts/checkpatch.pl": self.STUB})
        for helper in ("scripts/get_maintainer.pl", "scripts/spdxcheck.py"):
            self.commit("update helper", {helper: "# changed"})
            self.assertIn("not run", self.checkpatch()[0][1])

    def test_a_checkpatch_the_series_changes_is_not_executed(self) -> None:
        self.commit("checkpatch: change", {"scripts/checkpatch.pl": 'open(F, ">ran"); exit 0;\n'})
        self.assertIn("not run", self.checkpatch()[0][1])
        self.assertFalse((self.tree / "ran").exists())


class CommandLineTest(SeriesCase):
    def test_exit_codes(self) -> None:
        self.commit("foo: a", signoff="")
        self.assertEqual(self.script("--no-checkpatch").returncode, 0)
        self.assertEqual(self.script("--no-checkpatch", "--strict").returncode, 1)
        self.assertEqual(self.script("no-such-rev").returncode, 2)
        self.assertEqual(self.script("--tree", str(self.tmp / "nowhere")).returncode, 2)

    def test_option_like_revision_is_refused(self) -> None:
        target = self.tree / "pwned"
        self.assertEqual(self.script("--", f"--output={target}").returncode, 2)
        self.assertFalse(target.exists())

    def test_the_not_checked_list_follows_the_touched_files(self) -> None:
        self.commit("docs", {"Documentation/foo.rst": "x\n"})
        self.assertIn("requires --checkpatch", self.script().stdout)
        self.commit("dts", {BOARD: node("acme,foo") + "\n"})
        output = self.script().stdout
        self.assertIn("CHECK_DTBS", output)
        self.assertNotIn("sparse", output)
        self.assertNotIn("dt_binding_check", output)


class ShapeTest(SeriesCase):
    def names(self) -> set:
        return {finding["check"] for finding in self.findings()}

    def test_prose_and_commented_objects(self) -> None:
        self.commit("usb: fix", {"drivers/foo/Makefile": "# obj-$(CONFIG_EXAMPLE) += demo.o\n"},
                    prose="USB: Handle the missing descriptor.")
        self.assertEqual(self.names(), set())

    def test_untrusted_patterns(self) -> None:
        self.commit("add", {"MAINTAINERS": "F: [z-a]\nN: (a+)+$\n",
                            BINDING: "pattern: '^acme,(a+)+$'\n",
                            BOARD: node("acme,aaa"), "drivers/bar/x.c": "int x;"})
        self.assertIn("maintainers", self.names())
        self.assertIn("unknown-compatible", self.names())

    def test_empty_message(self) -> None:
        self.commit("foo: fix", {"drivers/foo/foo.c": "x\n"}, prose="")
        self.assertEqual(self.messages("message-empty")[0][0], "error")

    def test_changelog_above_the_line(self) -> None:
        for text in ("Changes in v2:\n- rebased", "v3: drop the lock", "v1 -> v2: rebased"):
            self.commit("foo: fix", {"drivers/foo/foo.c": text}, prose=f"Why.\n\n{text}")
            self.assertEqual(self.names(), {"message-changelog"}, text)
        self.commit("foo: fix", {"drivers/foo/foo.c": "y\n"}, prose="The changes in v2 of the chip need this.")
        self.assertEqual(self.names(), set())

    def test_stable_wants_a_sign_that_somebody_hit_it(self) -> None:
        tags = f'Fixes: {self.base[:12]} ("init")\nCc: stable@vger.kernel.org'
        self.commit("foo: harden", {"drivers/foo/foo.c": "1\n"}, body=tags, prose="The firmware could return 7.")
        self.assertEqual(self.names(), {"stable-evidence"})
        self.commit("foo: fix", {"drivers/foo/foo.c": "2\n"}, body=tags, prose="Unbind gives a KASAN report.")
        self.assertEqual(self.names(), set())

    def test_long_message_for_a_small_change(self) -> None:
        essay = "word " * 201
        self.commit("foo: fix", {"drivers/foo/foo.c": "1\n"}, prose=essay)
        self.assertEqual(self.names(), {"message-length"})
        self.commit("foo: fix", {"drivers/foo/foo.c": "2\n"}, prose="Seen here:\n\n  " + essay)
        self.assertEqual(self.names(), set())

    def test_subject_style_of_the_directory(self) -> None:
        for number in range(10):
            self.commit(f"foo: step {number}", {"drivers/foo/foo.c": f"{number}\n"})
        self.assertEqual(self.names(), set())
        self.commit("drivers: foo: fix", {"drivers/foo/foo.c": "x\n"})
        self.assertEqual(self.names(), {"subject-style"})


if __name__ == "__main__":
    unittest.main()

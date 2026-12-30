#!/usr/bin/env python3
"""Print a path-based checklist (references to read, checks to run) for a kernel change.

The output is a Markdown checklist, not a verdict. Changed paths come from the
unstaged and staged git diff plus untracked files, unless you pass paths or
--against REV. Commands are upstream `make` targets; if the tree documents its
own build wrapper, run the equivalent targets through that wrapper instead.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Optional

SCRIPT_DIR = Path(__file__).resolve().parent

EPILOG = """\
examples:
  triage_kernel_change.py                        # unstaged, staged and untracked files
  triage_kernel_change.py --against origin/master
  triage_kernel_change.py drivers/hwmon/foo.c Documentation/devicetree/bindings/hwmon/acme,foo.yaml

exit codes:
  0  always; the checklist is advisory
  2  bad arguments
"""

BINDINGS_DIR = "Documentation/devicetree/bindings/"
DTS_RE = re.compile(r"^arch/([^/]+)/boot/dts/(.+)\.(dts|dtsi|dtso)$")
THERMAL_RE = re.compile(r"(?:^|[/_-])(?:thermal|cooling|hwmon|fan)(?:[/_.-]|$)")
# Build wrappers that vendor, Android and BSP kernel trees commonly ship.
WRAPPER_CANDIDATES = ("build.sh", "build/build.sh", "tools/bazel", "build/kernel/kleaf")
# SDK and Android checkouts keep the wrapper above the kernel's own git root.
WRAPPER_LEVELS_ABOVE_GIT_ROOT = 3
# More untracked files than this means build output or an unpacked SDK, not the change.
MAX_UNTRACKED = 200
MAX_PATHS = 40
# Code built for the host or for userspace; kernel object targets do not apply.
NOT_KERNEL_OBJECTS = ("tools/", "scripts/", "Documentation/", "usr/")
# Longest prefix wins; a target is suggested only if the tree has that suite's Makefile.
SELFTEST_TARGETS = (
    ("arch/arm64/", "arm64"),
    ("arch/powerpc/", "powerpc"),
    ("arch/riscv/", "riscv"),
    ("arch/x86/", "x86"),
    ("arch/x86/kvm/", "kvm"),
    ("arch/arm64/kvm/", "kvm"),
    ("drivers/gpio/", "gpio"),
    ("drivers/hid/", "hid"),
    ("drivers/iommu/", "iommu"),
    ("drivers/net/", "drivers/net"),
    ("drivers/ptp/", "ptp"),
    ("drivers/rtc/", "rtc"),
    ("drivers/watchdog/", "watchdog"),
    ("fs/proc/", "proc"),
    ("ipc/", "ipc"),
    ("kernel/bpf/", "bpf"),
    ("kernel/cgroup/", "cgroup"),
    ("kernel/futex/", "futex"),
    ("kernel/livepatch/", "livepatch"),
    ("kernel/locking/", "locking"),
    ("kernel/sched/", "sched"),
    ("kernel/sched/ext", "sched_ext"),
    ("kernel/time/", "timers"),
    ("kernel/trace/", "ftrace"),
    ("mm/", "mm"),
    ("mm/damon/", "damon"),
    ("net/", "net"),
    ("net/sched/", "tc-testing"),
    ("security/landlock/", "landlock"),
    ("sound/", "alsa"),
    ("virt/kvm/", "kvm"),
)


@dataclass
class Triage:
    kinds: list[str] = field(default_factory=list)
    references: set[str] = field(default_factory=set)
    checks: list[str] = field(default_factory=list)
    guardrails: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def git_revision(value: str) -> str:
    # git parses a leading dash as an option, and --output=FILE would write a file.
    if not value or value.startswith("-"):
        raise argparse.ArgumentTypeError(f"not a git revision: {value!r}")
    return value


def git_toplevel() -> Optional[Path]:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], check=True, text=True, capture_output=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(result.stdout.strip())


def git_changed_paths(top: Optional[Path], against: Optional[str] = None) -> list[str]:
    """Changed and untracked paths, relative to the git root whatever the cwd is."""
    if top is None:
        print("warning: not inside a git work tree; pass paths explicitly", file=sys.stderr)
        return []
    git = ["git", "-C", str(top)]
    if against:
        commands = [git + ["diff", against, "--name-only", "--diff-filter=ACMRT"]]
    else:
        commands = [
            git + ["diff", "--name-only", "--diff-filter=ACMRT"],
            git + ["diff", "--cached", "--name-only", "--diff-filter=ACMRT"],
        ]
    # A new file is untracked until `git add`, so the diff alone misses it.
    untracked = git + ["ls-files", "--others", "--exclude-standard"]
    commands.append(untracked)
    paths: list[str] = []
    seen: set[str] = set()
    for command in commands:
        try:
            result = subprocess.run(command, check=True, text=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError) as error:
            detail = getattr(error, "stderr", "") or str(error)
            print(f"warning: {' '.join(command)} failed: {detail.strip()}", file=sys.stderr)
            continue
        found = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if command is untracked and len(found) > MAX_UNTRACKED:
            print(
                f"note: ignoring {len(found)} untracked files (more than {MAX_UNTRACKED}); "
                "pass the paths you changed explicitly",
                file=sys.stderr,
            )
            continue
        for path in found:
            if path not in seen:
                seen.add(path)
                paths.append(path)
    return paths


def add_unique(items: list[str], value: str) -> None:
    if value not in items:
        items.append(value)


def find_build_wrapper() -> Optional[str]:
    """Look for a build wrapper from the cwd up to a few levels above the git root.

    An SDK or Android manifest checkout keeps its wrapper beside the kernel
    directory, not inside the kernel's git repository. The search stops at a
    `.repo` manifest root and never looks in the home directory or above it.
    """
    cwd = Path.cwd()
    home = Path.home()
    above_git_root: Optional[int] = None
    for directory in [cwd, *cwd.parents]:
        if directory == home or directory == directory.parent:
            break
        for candidate in WRAPPER_CANDIDATES:
            found = directory / candidate
            if found.exists():
                return f"./{found.relative_to(cwd)}" if directory == cwd else str(found)
        if (directory / ".repo").exists():
            break
        if above_git_root is not None:
            above_git_root += 1
            if above_git_root >= WRAPPER_LEVELS_ABOVE_GIT_ROOT:
                break
        elif (directory / ".git").exists():
            above_git_root = 0
    return None


def run(command: str, note: str = "") -> str:
    return f"`{command}` ({note})" if note else f"`{command}`"


def object_target(path: str) -> str:
    return str(PurePosixPath(path).with_suffix(".o"))


COMMON_CHECKS = (
    run("git diff --check"),
    run("scripts/checkpatch.pl --strict <patch-file>", "or -g <commit> for committed work"),
    run("scripts/get_maintainer.pl <patch-file>"),
)


def selftest_target(path: str, tree: Optional[Path]) -> Optional[str]:
    """The kselftest TARGETS value for a path, if this tree ships that suite."""
    matches = [(prefix, target) for prefix, target in SELFTEST_TARGETS if path.startswith(prefix)]
    if not matches or tree is None:
        return None
    target = max(matches, key=lambda item: len(item[0]))[1]
    return target if (tree / "tools/testing/selftests" / target / "Makefile").is_file() else None


def classify(raw_path: str, tree: Optional[Path] = None) -> Triage:
    path = PurePosixPath(raw_path.replace("\\", "/")).as_posix()
    name = PurePosixPath(path).name
    lowered = path.lower()
    triage = Triage()
    refs = triage.references
    checks = triage.checks
    notes = triage.notes

    if path.startswith(BINDINGS_DIR) and path.endswith((".yaml", ".yml")):
        rel = path[len(BINDINGS_DIR) :]
        triage.kinds.append("devicetree binding")
        refs.add("devicetree.md")
        add_unique(checks, run(f"make dt_binding_check DT_SCHEMA_FILES={rel}"))
        add_unique(checks, run(f"make {rel}", "single-binding check, v7.0+"))
        add_unique(notes, "Bindings are ABI. Subject prefix is `dt-bindings: <binding dir>:` for most subsystems.")
        add_unique(notes, "Send the binding patch before the driver and DTS patches in the series.")
        add_unique(notes, "dt_binding_check needs dtschema (`pip install dtschema`); v7.2+ also runs dt-check-style.")

    if path.startswith("include/dt-bindings/"):
        triage.kinds.append("devicetree binding header")
        refs.add("devicetree.md")
        add_unique(notes, "Binding headers ship in the same patch as the binding schema that uses them.")

    dts = DTS_RE.match(path)
    if dts:
        arch, stem, suffix = dts.groups()
        triage.kinds.append("devicetree source")
        refs.add("devicetree.md")
        if suffix == "dts":
            add_unique(checks, run(f"make ARCH={arch} CHECK_DTBS=y {stem}.dtb"))
        elif suffix == "dtso":
            add_unique(
                checks,
                run(
                    f"make ARCH={arch} CHECK_DTBS=y <vendor>/<base-with-overlay>.dtb",
                    "the composite DTB that applies this overlay",
                ),
            )
            add_unique(
                notes,
                "A lone .dtbo is never schema-checked. Apply it to a base in the dts Makefile "
                "(`<name>-dtbs := <base>.dtb <overlay>.dtbo`, then `dtb-y += <name>.dtb`) and "
                "check that composite .dtb.",
            )
        else:
            add_unique(checks, run(f"make ARCH={arch} CHECK_DTBS=y <vendor>/<board>.dtb", "each board including it"))
            add_unique(
                triage.guardrails,
                "Shared .dtsi (SoC or SoM): put board-only wiring in the board .dts and leave "
                "board-dependent nodes `status = \"disabled\"` here.",
            )
        add_unique(checks, run(f"make ARCH={arch} dtbs_check", "every DTB enabled by the current .config"))
        add_unique(notes, "A plain `make <board>.dtb` runs no schema validation; keep CHECK_DTBS=y.")
        add_unique(notes, "DTS patches go through the SoC maintainer tree, not the driver tree.")

    if path.startswith(("drivers/", "sound/")) and not name.startswith(("Kconfig", "Makefile")):
        triage.kinds.append("kernel driver")
        refs.update({"drivers.md", "review.md", "testing.md"})
        if path.endswith(".c"):
            add_unique(checks, run(f"python3 {SCRIPT_DIR / 'check_kernel_api_patterns.py'} {path}"))
            add_unique(checks, run(f"make W=1 {object_target(path)}"))
            add_unique(checks, run(f"make C=1 {object_target(path)}", "sparse"))
        add_unique(checks, "probe and runtime validation on hardware or a suitable emulator")
        add_unique(
            notes,
            "Review API choice, resource lifetime, devm use, PM, locking, IRQ context, DMA, and error paths.",
        )

    if path.endswith(".c") and not triage.kinds and not path.startswith(NOT_KERNEL_OBJECTS):
        triage.kinds.append("kernel C code")
        refs.update({"review.md", "testing.md"})
        add_unique(checks, run(f"make W=1 {object_target(path)}"))
        add_unique(checks, run(f"make C=1 {object_target(path)}", "sparse"))

    suite = selftest_target(path, tree)
    if suite and path.endswith((".c", ".h")):
        refs.add("testing.md")
        # The selftests Makefile skips these two unless SKIP_TARGETS is overridden.
        skip = " SKIP_TARGETS=" if suite in ("bpf", "sched_ext") else ""
        add_unique(
            checks,
            run(
                f"make headers && make -C tools/testing/selftests TARGETS={suite}{skip} run_tests",
                "on a kernel built from this tree",
            ),
        )

    if path.startswith("include/linux/"):
        triage.kinds.append("kernel internal API")
        refs.update({"drivers.md", "review.md"})
        add_unique(checks, run(f"scripts/kernel-doc -none -Wall {path}"))
        add_unique(checks, "build every caller (`git grep` the changed symbols) with W=1")
        add_unique(notes, "Internal API changes need call-site review and subsystem maintainer routing.")

    if path.startswith(("include/uapi/", "Documentation/ABI/")):
        triage.kinds.append("userspace ABI")
        refs.add("review.md")
        if path.startswith("include/uapi/"):
            add_unique(checks, run("scripts/check-uapi.sh -p <previous-release-tag>"))
        add_unique(checks, "update Documentation/ABI/ and add or adjust a userspace-facing test when feasible")
        add_unique(notes, "UAPI, sysfs, ioctl and netlink changes need compatibility review; Cc linux-api@vger.kernel.org.")

    is_config = (
        name.startswith("Kconfig")
        or re.match(r"^arch/[^/]+/configs/", path) is not None
        or name.endswith(".config")
    )
    if is_config:
        triage.kinds.append("Kconfig or kernel config")
        refs.update({"build.md", "tree.md"})
        if name.startswith("Kconfig"):
            add_unique(checks, run("make kconfig-sym-check", "v7.2+; dangling symbol references"))
        add_unique(checks, run("make olddefconfig", "then confirm the resolved .config values with scripts/diffconfig"))
        if "/configs/" in path and name.endswith("defconfig"):
            add_unique(checks, run(f"make {name} && make savedefconfig && diff defconfig {path}"))
            add_unique(
                notes,
                "Shared defconfigs affect every board built from them; prefer a board fragment "
                "(scripts/kconfig/merge_config.sh) when the tree supports one.",
            )

    if path.startswith("rust/") or path.endswith(".rs"):
        triage.kinds.append("Rust kernel code")
        refs.update({"build.md", "drivers.md"})
        add_unique(checks, run("make LLVM=1 rustavailable"))
        add_unique(checks, run("make LLVM=1 rustfmtcheck"))
        add_unique(checks, run("make LLVM=1 CLIPPY=1 <focused-target>"))
        if path.startswith("rust/"):
            add_unique(checks, run("make LLVM=1 rusttest"))
        add_unique(notes, "Minimum Rust and bindgen versions are in Documentation/process/changes.rst.")

    if path.startswith("Documentation/") and path.endswith(".rst"):
        triage.kinds.append("documentation")
        refs.add("patches.md")
        subdir = PurePosixPath(path).parts[1] if len(PurePosixPath(path).parts) > 2 else "."
        add_unique(checks, run(f"make SPHINXDIRS={subdir} htmldocs", "no new warnings"))

    if path == "MAINTAINERS":
        triage.kinds.append("MAINTAINERS entry")
        add_unique(checks, run("scripts/get_maintainer.pl --self-test=patterns"))
        add_unique(notes, "Keep entries alphabetical and make every F: pattern match real files.")

    if path.startswith("tools/testing/selftests/"):
        parts = PurePosixPath(path).parts
        target = parts[3] if len(parts) > 4 else "<target>"
        triage.kinds.append("kselftest")
        refs.add("testing.md")
        add_unique(checks, run(f"make headers && make -C tools/testing/selftests TARGETS={target} run_tests"))
        add_unique(notes, "Keep the KTAP output when using the result as evidence.")

    is_kunit = (
        name == ".kunitconfig"
        or name.endswith("_kunit.c")
        or (name.endswith("_test.c") and not path.startswith("tools/"))
        or "kunit" in lowered
    )
    if is_kunit:
        triage.kinds.append("KUnit test")
        refs.add("testing.md")
        kunitconfig = str(PurePosixPath(path).parent) if name == ".kunitconfig" else "<dir-with-.kunitconfig>"
        add_unique(checks, run(f"./tools/testing/kunit/kunit.py run --kunitconfig={kunitconfig}"))
        add_unique(checks, run("./tools/testing/kunit/kunit.py run --arch=x86_64 '<suite-glob>'", "QEMU instead of UML"))
        add_unique(notes, "Keep the KTAP output when using the result as evidence.")

    if THERMAL_RE.search(lowered):
        refs.update({"drivers.md", "testing.md"})
        add_unique(checks, "verify thermal trips, cooling maps, fan limits and fault reporting on the target")
        add_unique(notes, "Tie RPM, temperature and safety claims to the datasheet or live readings.")

    if not triage.kinds:
        triage.kinds.append("general kernel change")
    return triage


def render(paths: list[str], wrapper: Optional[str], tree: Optional[Path] = None) -> str:
    lines = ["# Kernel change triage", ""]
    if not paths:
        lines.append("No changed paths were found. Pass paths explicitly or use --against REV.")
        return "\n".join(lines) + "\n"

    lines.append(
        "Read the subsystem's rules first: `scripts/get_maintainer.pl --sections -f <path>` prints "
        "the MAINTAINERS entry, and its P: line names the subsystem profile."
    )
    lines.append("Before sending any change, read `patches.md` and run:")
    lines.extend(f"- {check}" for check in COMMON_CHECKS)
    lines.append("")
    if wrapper:
        lines.append(
            f"This tree has a build wrapper (`{wrapper}`): read its usage and run the checks "
            "below through it instead of plain `make`. `tree.md` and `downstream.md` cover "
            "product and vendor trees."
        )
    lines.append("References are files under the skill's `references/` directory.")
    lines.append("")
    for raw_path in paths[:MAX_PATHS]:
        triage = classify(raw_path, tree)
        normalized = PurePosixPath(raw_path.replace("\\", "/")).as_posix()
        lines.append(f"## `{normalized}`")
        lines.append("")
        lines.append(f"- Type: {', '.join(triage.kinds)}")
        if triage.references:
            lines.append("- Read: " + ", ".join(f"`{ref}`" for ref in sorted(triage.references)))
        for title, items in (
            ("Guardrails", triage.guardrails),
            ("Checks", triage.checks),
            ("Notes", triage.notes),
        ):
            if items:
                lines.append(f"- {title}:")
                lines.extend(f"  - {item}" for item in items)
        lines.append("")
    rest = paths[MAX_PATHS:]
    if rest:
        by_top: dict[str, int] = {}
        for raw_path in rest:
            top = PurePosixPath(raw_path.replace("\\", "/")).parts[0]
            by_top[top] = by_top.get(top, 0) + 1
        summary = ", ".join(f"{top} ({count})" for top, count in sorted(by_top.items()))
        lines.append(f"{len(rest)} more paths not shown: {summary}.")
        lines.append("Pass the paths you care about explicitly, or narrow --against.")
        lines.append("")
    return "\n".join(lines)


def plan(paths: list[str], wrapper: Optional[str], tree: Path) -> dict:
    entries = []
    for path in paths:
        item = classify(path, tree)
        entries.append(dict(asdict(item), path=path, references=sorted(item.references)))
    return {"wrapper": wrapper, "common_checks": COMMON_CHECKS if paths else [], "paths": entries}


def brief(report: dict) -> str:
    entries = report["paths"]
    if not entries:
        return "No changed paths found. Pass paths explicitly or use --against REV."
    kinds = sorted({kind for entry in entries for kind in entry["kinds"]})
    refs = sorted({ref for entry in entries for ref in entry["references"]})
    checks = dict.fromkeys(check for entry in entries for check in entry["checks"])
    lines = [f"{len(entries)} path(s), {len(checks)} specific check(s). " + ", ".join(kinds)]
    if report["wrapper"]:
        lines.append("Use the tree's build wrapper: " + report["wrapper"])
    if refs:
        lines.append("References: " + ", ".join(refs))
    lines.extend(dict.fromkeys(rule for entry in entries for rule in entry["guardrails"]))
    lines.extend(checks)
    # Never truncate a command mid-line. All paths, notes and shared checks
    # remain available in JSON, even past the Markdown preview's MAX_PATHS.
    out = []
    remaining = 1100
    for line in lines:
        if len(line) > remaining or not line.isprintable():
            out.append("Further details omitted.")
            break
        out.append(line)
        remaining -= len(line) + 1
    out.append("Full checklist and notes: use --json instead of --brief.")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("paths", nargs="*", help="changed paths, relative to the kernel root (default: git diff)")
    parser.add_argument(
        "--against",
        metavar="REV",
        type=git_revision,
        help="use files changed since REV (e.g. HEAD~1, origin/master) plus untracked files",
    )
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--brief", action="store_true", help="print a compact summary")
    output.add_argument("--json", action="store_true", help="report all paths and their checks as JSON")
    args = parser.parse_args()
    top = git_toplevel()
    paths = args.paths or git_changed_paths(top, args.against)
    wrapper = find_build_wrapper()
    tree = top or Path.cwd()
    if args.json:
        print(json.dumps(plan(paths, wrapper, tree)))
    elif args.brief:
        print(brief(plan(paths, wrapper, tree)))
    else:
        print(render(paths, wrapper, tree))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

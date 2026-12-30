#!/usr/bin/env python3
"""Prove a kernel fix: the same test must fail without the patch and pass with it.

Runs --before and --after alternately, so that drift in the machine or the run
order hits both sides alike, keeps one log per run, and only says SUPPORTED when
the runs support it. Each command goes through /bin/sh in its own process group
with stdin at /dev/null; whatever it leaves running in that group is killed when
the run ends. It may boot QEMU or virtme-ng, or test a board over ssh.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import suppress
from pathlib import Path

GRACE = 2.0  # seconds between TERM and KILL
LUCK = 0.05  # highest acceptable chance that the patched runs passed by luck
UNREACHED = "changed code not shown to be reached"
NOT_RUN = (125, 126, 127, 255)  # 255 is ssh saying that the connection broke

# Case matters: boot logs say "kasan:", "kfence:" and "kcsan:" when all is well.
SPLAT = re.compile("|".join((
    r"\bBUG:",
    r"\bkernel BUG at\b",
    r"\bWARNING:.*\b(?:at|possible)\b",
    r"\bOops\b",
    r"\bInternal error\b",
    r"\bKASAN\b",
    r"\bKCSAN\b",
    r"\bKFENCE\b",
    r"\bUBSAN:",
    r"\bgeneral protection fault\b",
    r"\bUnable to handle kernel\b",
    r"\bKernel panic\b",
    r"\bINFO: task .+ blocked (?:for )?more than\b",
    r"\brcu: INFO: .*detected.*stall",
    r"\bsoft lockup\b",
    r"\bhard LOCKUP\b",
    r"\bpossible deadlock\b",
    r"\bsuspicious RCU usage\b",
    r"\brefcount_t:",
    r"\bunreferenced object\b",
    r"\bSError\b",
    r"\bDEBUG_LOCKS_WARN_ON\b",
)))

# Everything that differs between two boots, or between builds, for one bug.
NOISE = tuple((re.compile(pattern), repl) for pattern, repl in (
    (r"^(?:<\d+>)?(?:\s*\[[^\]]*\d[^\]]*\])+", ""),  # timestamp and caller prefixes
    (r", CPU#\d+: .*$", ""),
    (r"\+0x[0-9a-f]+/0x[0-9a-f]+", ""),
    (r"\b(?:0x[0-9a-fA-F]+|[0-9a-f]{8,})\b", ""),
    (r"\[#\d+\]", ""),
    (r"\b(?:CPU|cpu|PID|UID|pid)\s*[:#=]?\s*\d+", ""),
    (r"\b(kworker|ksoftirqd|swapper|migration)/[\w:+-]+", r"\1"),
    (r"(?<=\w)(?:/\d+|:\d+(?=\]| blocked))\b", ""),
    (r"(\.(?:[chS]|rs)):\d+", r"\1"),  # the patch itself moves line numbers
    (r"\b\d+(?:\.\d+)?\s?(?:s|ms|seconds|jiffies)\b", ""),
    (r"\s+", " "),
))

EPILOG = """\
outcome of a run, first match wins:
  invalid  exit status 125 (cannot test, as in git bisect run), 126 or 127
  invalid  required reach marker absent, even on a crash (except --early-boot)
  fault    a log line is a kernel splat or matches --fault, and no --ignore
  invalid  exit status 255: ssh lost the connection. Log the console as well,
           so that a crash shows up as a fault
  invalid  exit 0 without the --pass-marker
  timeout  still running after --timeout
  fail     non-zero exit status
  pass

verdicts and exit codes:
  0    SUPPORTED
  1    REGRESSION, NOT REPRODUCED, NOT FIXED, TOO FEW RUNS
  2    INVALID, or bad arguments
  130  INTERRUPTED

Regexes are Python regexes. The logs and summary.json go to --out, by default a
new directory under ${XDG_CACHE_HOME:-$HOME/.cache}/kernel-development-skills.
"""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, f"error: {message}\n")


def splat_signature(text: str, faults: list, ignores: list) -> str | None:
    for line in text.split("\n"):
        builtin = SPLAT.search(line)
        if not builtin and not any(rx.search(line) for rx in faults):
            continue
        if any(rx.search(line) for rx in ignores):
            continue
        signature = line[builtin.start():] if builtin else line
        for rx, repl in NOISE:
            signature = rx.sub(repl, signature)
        return signature.strip()
    return None


def kill_group(proc: subprocess.Popen) -> None:
    try:
        with suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGTERM)
            deadline = time.monotonic() + GRACE
            while time.monotonic() < deadline:
                proc.poll()  # an unreaped shell would keep the group alive
                os.killpg(proc.pid, 0)
                time.sleep(0.02)
    finally:  # an interrupt during the grace period must still reach KILL
        with suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()


def run_once(side: str, number: int, args: argparse.Namespace, out: Path) -> dict:
    name = f"{side}-{number:02d}"
    log = out / f"{name}.log"
    started = time.monotonic()
    with log.open("wb") as handle:
        proc = subprocess.Popen(
            getattr(args, side), shell=True, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT,
        )
        try:
            status = proc.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            status = None
        finally:
            kill_group(proc)
    duration = round(time.monotonic() - started, 2)
    text = log.read_text(encoding="utf-8", errors="replace")
    reached = not args.reached or bool(args.reached.search(text))
    signature = note = None
    if status not in NOT_RUN[:3]:
        signature = splat_signature(text, args.fault, args.ignore)
    expected_boot_fault = args.early_boot and signature is not None and args.expect.search(signature)
    if not reached and not expected_boot_fault:
        outcome, note = "invalid", UNREACHED
    elif signature is not None:
        outcome, note = "fault", None if reached else UNREACHED
    elif status in NOT_RUN:
        outcome, note = "invalid", f"exit status {status}"
    elif status is None:
        outcome, signature = "timeout", "timeout"
    elif status:
        outcome, signature = "fail", f"exit status {status}"
    elif args.pass_marker and not args.pass_marker.search(text):
        outcome, note = "invalid", "exit 0 without the pass marker"
    else:
        outcome = "pass"
    return {
        "name": name, "side": side, "outcome": outcome, "exit_status": status,
        "duration": duration, "signature": signature, "note": note, "log": str(log),
    }


def luck(hits: int, before: int, after: int) -> float:
    """Chance of `after` clean runs in a row if the patch changed nothing.

    The failure rate is known only from `hits` in `before` runs, so this averages
    over the rates that fit them (beta-binomial, Jeffreys prior).
    """
    def beta(a: float, b: float) -> float:
        return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)

    a, b = hits + 0.5, before - hits + 0.5
    return math.exp(beta(a, b + after) - beta(a, b))


def judge(results: list, runs: int, expect: re.Pattern | None) -> tuple[str, int, list]:
    """Return the verdict, the exit code and the lines that explain it."""
    invalid = [r for r in results if r["outcome"] == "invalid"]
    if invalid:
        first = invalid[0]
        return "INVALID", 2, [
            f"{len(invalid)} of {len(results)} runs could not be judged "
            f"({first['name']}: {first['note']}), so there is no result."
        ]
    bad = [r for r in results if r["side"] == "before" and r["outcome"] != "pass"]
    still = [r for r in results if r["side"] == "after" and r["outcome"] != "pass"]
    seen = Counter(r["signature"] for r in bad)
    # Three unrelated failures are not one bug seen three times.
    if still and not any(not expect or expect.search(s) for s in seen):
        failures = list(dict.fromkeys(r["signature"] for r in still))
        return ("REGRESSION" if not bad else "NOT FIXED"), 1, [
            f"Target not reproduced before. With the patch {len(still)} of {runs} failed.",
            *failures,
        ]
    if expect:
        wanted = [s for s in seen if expect.search(s)]
        if len(wanted) > 1:
            return "INVALID", 2, ["Multiple signatures match --expect. Narrow the expression.", *wanted]
    else:
        wanted = [s for s, _ in seen.most_common(1)]
    hits = seen[wanted[0]] if wanted else 0
    if not expect and sum(n == hits for n in seen.values()) > 1:
        return "INVALID", 2, ["No unique most frequent failure. Specify --expect.", *seen]
    others = [f"  {n}x {s}" for s, n in seen.most_common() if s not in wanted]
    if others:
        others.insert(0, "other failures without the patch, not counted:")
    if not hits:
        return "NOT REPRODUCED", 1, [
            f"Without the patch 0 of {runs} runs showed the bug, so this test does not show it."
        ] + others
    without = f"Without the patch {hits} of {runs} runs failed ({wanted[0]})"
    lines = others
    unreached = sum(r["note"] == UNREACHED for r in bad if r["signature"] in wanted)
    if unreached:
        lines.append(f"note: {unreached} failing runs without the patch: {UNREACHED}")
    if still:
        lines += [
            f"with the patch, {'the same failure' if s in seen else 'a different failure'}: {s}"
            for s in dict.fromkeys(r["signature"] for r in still)
        ]
        sentence = f"{without}; with it {len(still)} of {runs} still failed."
        return "NOT FIXED", 1, [sentence] + lines
    sentence = f"{without}; with it {runs} of {runs} passed."
    chance = luck(hits, runs, runs)
    lines.append(f"Predictive probability of {runs} clean runs at an unchanged rate: {chance:.3%} "
                 "(independent runs, Jeffreys prior).")
    if chance > LUCK:
        needed = runs
        while luck(hits, runs, needed) > LUCK:
            needed += 1
        lines.append(
            f"With so few failures seen, {runs} clean runs can be luck ({chance:.0%}). "
            f"Estimated clean runs at this baseline: {needed}. A new baseline changes the estimate."
        )
        return "TOO FEW RUNS", 1, [sentence] + lines
    return "SUPPORTED", 0, [sentence] + lines


def parse_args() -> argparse.Namespace:
    parser = Parser(description=__doc__, epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--before", required=True, metavar="CMD", help="run the test without the patch")
    parser.add_argument("--after", required=True, metavar="CMD", help="run the same test with the patch")
    parser.add_argument("--runs", type=int, default=5, metavar="N", help="runs of each side (default: 5)")
    parser.add_argument("--timeout", type=float, default=600, metavar="SEC", help="per run (default: 600)")
    parser.add_argument("--pass-marker", metavar="REGEX", help="text every passing run must log")
    parser.add_argument("--reached", metavar="REGEX", help="log text showing the changed code ran")
    parser.add_argument("--early-boot", action="store_true",
                        help="allow the expected boot fault before --reached (requires --expect and --reached)")
    parser.add_argument("--expect", metavar="REGEX",
                        help="one normalized failure signature (default: unique most frequent one)")
    parser.add_argument("--fault", action="append", default=[], metavar="REGEX", help="extra failure line")
    parser.add_argument("--ignore", action="append", default=[], metavar="REGEX", help="line that is no failure")
    parser.add_argument("--out", metavar="DIR", help="new or empty directory for logs and summary.json")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--brief", action="store_true", help="print a compact summary")
    output.add_argument("--json", action="store_true", help="print only the summary object on stdout")
    args = parser.parse_args()
    for flag, command in (("--before", args.before), ("--after", args.after)):
        if not command.strip():
            parser.error(f"{flag} requires a nonempty command")
    if args.early_boot and not (args.reached and args.expect):
        parser.error("--early-boot requires --reached and --expect")
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if not (math.isfinite(args.timeout) and args.timeout > 0):
        parser.error("--timeout must be a positive number of seconds")

    def regex(flag: str, pattern: str) -> re.Pattern:
        try:
            compiled = re.compile(pattern, re.MULTILINE)
            if not pattern.strip() or compiled.search("") is not None:
                parser.error(f"{flag} must require nonempty evidence")
            return compiled
        except re.error as exc:
            parser.error(f"invalid regex for {flag}: {pattern!r}: {exc}")

    if args.pass_marker is not None:
        args.pass_marker = regex("--pass-marker", args.pass_marker)
    if args.reached is not None:
        args.reached = regex("--reached", args.reached)
    if args.expect is not None:
        args.expect = regex("--expect", args.expect)
    args.fault = [regex("--fault", pattern) for pattern in args.fault]
    args.ignore = [regex("--ignore", pattern) for pattern in args.ignore]

    try:
        if args.out:
            out = Path(args.out).resolve()
            out.mkdir(parents=True, exist_ok=True)
            if any(out.iterdir()):
                parser.error(f"--out is not empty: {out}")
        else:
            cache_home = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
            base = Path(cache_home).resolve() / "kernel-development-skills"
            base.mkdir(parents=True, exist_ok=True)
            tree_id = hashlib.sha256(str(Path.cwd()).encode()).hexdigest()[:8]
            out = Path(tempfile.mkdtemp(prefix=f"prove-{tree_id}-", dir=str(base)))
    except OSError as exc:
        parser.error(f"cannot use the output directory: {exc}")
    args.out = out
    return args


def interrupt(*_: object) -> None:
    # A second signal must not cut off the group kill or the summary.
    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, signal.SIG_IGN)
    raise KeyboardInterrupt


def main() -> int:
    args = parse_args()
    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    if signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:  # respect nohup
        signal.signal(signal.SIGHUP, interrupt)

    results: list = []
    try:
        for number in range(1, args.runs + 1):
            for side in ("before", "after"):
                result = run_once(side, number, args, args.out)
                results.append(result)
                if not (args.json or args.brief):
                    detail = "; ".join(filter(None, (result["signature"], result["note"])))
                    line = f"{result['name']:<10} {result['outcome']:<8} {result['duration']:>7.1f}s  {detail}"
                    print(line.rstrip(), flush=True)
        verdict, code, lines = judge(results, args.runs, args.expect)
    except KeyboardInterrupt:
        verdict, code = "INTERRUPTED", 130
        lines = [f"Interrupted after {len(results)} finished runs, so there is no result."]

    summary = {
        "commands": {"before": args.before, "after": args.after},
        "options": {
            "runs": args.runs,
            "early_boot": args.early_boot,
            "timeout": args.timeout,
            "pass_marker": args.pass_marker and args.pass_marker.pattern,
            "reached": args.reached and args.reached.pattern,
            "expect": args.expect and args.expect.pattern,
            "fault": [rx.pattern for rx in args.fault],
            "ignore": [rx.pattern for rx in args.ignore],
            "out": str(args.out),
        },
        "runs": results,
        "verdict": verdict,
        "sentence": lines[0],
        "details": lines[1:],
    }
    rendered = json.dumps(summary, indent=2)
    (args.out / "summary.json").write_text(rendered + "\n", encoding="utf-8")
    if args.json:
        print(rendered)
    elif args.brief:
        print(verdict)
        for side in ("before", "after"):
            counts = Counter(r["outcome"] for r in results if r["side"] == side)
            print(side + ": " + ", ".join(f"{n} {key}" for key, n in sorted(counts.items())))
        for line in lines[:3]:
            safe = "".join(ch if ch.isprintable() else " " for ch in line[:220])
            print(safe + ("..." if len(line) > 220 else ""))
        print(f"Full result: {args.out / 'summary.json'}")
    else:
        print("\n".join([f"\n{verdict}", *lines, f"output: {args.out}"]))
    return code


if __name__ == "__main__":
    sys.exit(main())

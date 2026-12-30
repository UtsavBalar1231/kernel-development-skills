#!/usr/bin/env python3
"""Show the first diagnostic and nearby lines in a saved build, test or kernel log.

Reports matching lines, not independent failures. Prefer a compiler error or
kernel fault over a cascading make failure or warning. Always keep the full log.
"""

from __future__ import annotations

import argparse
import re
from collections import Counter, deque
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
ERROR = re.compile(
    r"\b(?:fatal error|error|BUG|Oops|(?-i:KASAN|KCSAN|KFENCE|UBSAN)):"
    r"|\b(?:undefined reference to|undefined symbol|No rule to make target|No such file or directory"
    r"|kernel panic|general protection fault|unable to handle kernel|soft lockup|hard LOCKUP"
    r"|possible circular locking dependency|rcu: .{0,120}stall|not ok \d+)\b",
    re.IGNORECASE,
)
MAKE = re.compile(r"\b(?:g?make(?:\[\d+\])?:\s+\*\*\*|ninja: build stopped)")
WARNING = re.compile(r"\bwarning:", re.IGNORECASE)
MAX_LINE = 65536


def excerpt(number: int, line: str, column: int) -> str:
    # Keep the actual diagnostic even if a compiler printed a long command first.
    start = max(0, column - 60)
    part = line[start:start + 180]
    prefix = "..." if start else ""
    suffix = "..." if start + len(part) < len(line) else ""
    text = "".join(ch if ch.isprintable() else " " for ch in part)
    return f"{number}: {prefix}{text}{suffix}"


def inspect(path: Path, target: int | None, context: int) -> str:
    counts: Counter = Counter()
    before: deque = deque(maxlen=context)
    selected = []
    focus = None
    best = 0
    total = 0
    clipped = 0
    with path.open("rb") as stream:
        while raw := stream.readline(MAX_LINE):
            total += 1
            if len(raw) == MAX_LINE and not raw.endswith(b"\n"):
                clipped += 1
                while more := stream.readline(MAX_LINE):
                    if more.endswith(b"\n"):
                        break
            line = ANSI.sub("", raw.decode("utf-8", "replace").rstrip("\r\n"))
            for severity, category, pattern in (
                (3, "errors", ERROR), (2, "build stops", MAKE), (1, "warnings", WARNING)
            ):
                match = pattern.search(line)
                if match:
                    counts[category] += 1
                    break
            else:
                severity = 0
            row = excerpt(total, line, match.start() if match else 0)
            if (target is None and severity > best) or total == target:
                best, focus = severity, total
                selected = [*before, "> " + row]
            elif focus and total <= focus + context:
                selected.append(row)
            before.append(row)
    if target and target > total:
        raise ValueError(f"line {target} exceeds log length ({total})")
    header = [f"{total} lines, {counts['errors']} errors, {counts['build stops']} build stops, "
              f"{counts['warnings']} warnings (pattern matches only)."]
    if clipped:
        header.append(f"Only the first {MAX_LINE} bytes scanned on {clipped} long line(s).")
    if not selected:
        selected.append("No matching diagnostic. Check the exit status and full log.")
    else:
        selected.append("Use --line N for another excerpt. See the original file for uncut lines.")
    return "\n".join(header + selected)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="saved log file")
    parser.add_argument("--line", type=int, help="focus on this line (1-based)")
    parser.add_argument("--context", type=int, default=2, help="lines on each side (default 2, maximum 20)")
    args = parser.parse_args()
    if not 0 <= args.context <= 20 or (args.line is not None and args.line < 1):
        parser.error("use a positive line number and context from 0 to 20")
    try:
        if not args.log.is_file():
            parser.error("expected a regular log file")
        print(inspect(args.log, args.line, args.context))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

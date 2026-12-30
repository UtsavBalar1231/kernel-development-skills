#!/usr/bin/env python3
"""Find the mistakes in a kernel patch series that a program can find, before review.

checkpatch looks at one patch at a time and does not look at the series or the
tree. This checks Fixes: tags and trailers, binding and patch order, DTS
compatible strings nothing knows, mixed patches, MAINTAINERS coverage, Kconfig
symbols and the shape of the message, then optionally relays scripts/checkpatch.pl.

By default the tree is only read: no checkout, no writes, no fetching. File contents come
from git at the commit in question, not from the working tree. Only use --checkpatch in a trusted checkout. It executes local scripts.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import PurePosixPath
from typing import Iterable

EPILOG = """\
examples:
  check_series.py                               # the last commit
  check_series.py origin/master..HEAD --strict
  check_series.py 1a2b3c4d5e6f --tree ~/linux --json

exit codes:
  0  the check ran (findings are advisory unless --strict)
  1  --strict was given and there is an error
  2  bad arguments
"""

BINDINGS = "Documentation/devicetree/bindings"
DTS_SUFFIXES = (".dts", ".dtsi", ".dtso")
C_SUFFIXES = (".c", ".h", ".rs")
# Compatible strings below these are test data or host code, not drivers or boards.
NOT_PRODUCT = ("Documentation/", "tools/", "scripts/", "samples/", "drivers/of/unittest")
VENDOR_PREFIXES = ("UPSTREAM", "BACKPORT", "FROMGIT", "FROMLIST", "WIP", "LOCAL", "ANDROID", "CHROMIUM")
COMMENT_RE = re.compile(r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])+'|//[^\n]*|/\*.*?\*/""", re.S)
DRIVER_COMPATIBLE_RE = re.compile(r'\.compatible\s*=\s*"([^"\\\n]+)"')
CONFIG_RE = re.compile(r"^[ \t]*(?:menu)?config[ \t]+(\w+)[ \t]*(?:#.*)?$", re.M)
OBJ_RE = re.compile(r"^[ \t]*obj-\$\(CONFIG_(\w+)\)", re.M)
TRAILER_RE = re.compile(r"^(?:[\w-]+-by|Fixes|Link|Closes|Cc|To|Change-Id): \S|^\[.*\]$|^\(cherry picked from ")
# Signs that somebody met the problem: a report, a splat, a reproduction, a test.
EVIDENCE_RE = re.compile(
    r"^(?:Reported-by|Closes|Tested-by|Link):|\b(?:BUG|WARNING|KASAN|Oops|Call [Tt]race|panic)\b"
    r"|\b(?:reproduc|observed|noticed|triggered|encountered|reported|tested|found (?:by|with|on)|seen)", re.M)
CHECKPATCH_RE = re.compile(r"^\S*?:(?:(\d+):)? (ERROR|WARNING|CHECK): (.*)$")


class GitError(Exception):
    pass


@dataclass(frozen=True)
class Finding:
    level: str
    commit: str
    check: str
    message: str


@dataclass
class Commit:
    sha: str
    parents: list[str]
    author: str
    email: str
    subject: str
    body: list[str]
    # (status, old path, new path); contents are keyed by the same paths.
    changes: list[tuple[str, str, str]] = field(default_factory=list)
    old: dict[str, str] = field(default_factory=dict)
    new: dict[str, str] = field(default_factory=dict)

    @property
    def short(self) -> str:
        return self.sha[:12]

    def paths(self) -> set[str]:
        return {path for _, old, new in self.changes for path in (old, new)}


class Repo:
    def __init__(self, top: str) -> None:
        self.top = top
        # A partial clone would otherwise fetch missing blobs on demand.
        self.env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")

    def run(self, *args: str, stdin: str = "") -> subprocess.CompletedProcess:
        command = ["git", "-C", self.top, "-c", "grep.lineNumber=false", "-c", "grep.column=false", *args]
        return subprocess.run(command, input=stdin.encode(), env=self.env, capture_output=True)

    def out(self, *args: str) -> str:
        result = self.run(*args)
        if result.returncode:
            raise GitError(result.stderr.decode(errors="replace").strip())
        return result.stdout.decode(errors="replace")

    def grep(self, rev: str, patterns: Iterable[str], paths: list[str], *flags: str) -> list[str]:
        result = self.run(
            "grep", "-I", "-h", *(flags or ("-F",)), "-f", "-", rev, "--", *paths,
            stdin="".join(f"{pattern}\n" for pattern in sorted(patterns)),
        )
        errors = result.stderr.decode(errors="replace")
        # An unreadable blob must not look like "no match".
        if result.returncode > 1 or "error:" in errors or "fatal:" in errors:
            raise GitError(errors.strip())
        return result.stdout.decode(errors="replace").splitlines()

    def objects(self, names: list[str]) -> dict[str, str]:
        """Read many objects with one git process; unreadable ones are left out."""
        data = self.run("cat-file", "--batch", stdin="".join(f"{name}\n" for name in names)).stdout
        found: dict[str, str] = {}
        offset = 0
        for name in names:
            end = data.find(b"\n", offset)
            if end < 0:
                break
            header = data[offset:end].split()
            offset = end + 1
            if len(header) == 3 and header[2].isdigit():
                size = int(header[2])
                found[name] = data[offset : offset + size].decode(errors="replace")
                offset += size + 1
        return found


def is_dts(path: str) -> bool:
    return path.endswith(DTS_SUFFIXES) and not path.startswith(NOT_PRODUCT)


def is_driver(path: str) -> bool:
    return (
        path.endswith(C_SUFFIXES)
        and not path.startswith(NOT_PRODUCT)
        and not path.endswith(("_test.c", "_kunit.c"))
    )


def is_binding(path: str) -> bool:
    return path.startswith(f"{BINDINGS}/") and path.endswith((".yaml", ".txt"))


def is_kconfig(path: str) -> bool:
    return PurePosixPath(path).name.startswith("Kconfig") and not path.startswith(NOT_PRODUCT)


def is_makefile(path: str) -> bool:
    return PurePosixPath(path).name in ("Makefile", "Kbuild") and not path.startswith(NOT_PRODUCT)


def load_commit(repo: Repo, sha: str, raw: str, findings: list[Finding]) -> Commit:
    header, _, message = raw.partition("\n\n")
    parents = re.findall(r"^parent (\w+)$", header, re.M)
    author = re.search(r"^author (.*) <(.*)> \d+ [+-]\d+$", header, re.M)
    title, _, body = message.strip("\n").partition("\n\n")
    commit = Commit(
        sha, parents, author.group(1) if author else "", author.group(2) if author else "",
        " ".join(title.split("\n")), body.split("\n"),
    )
    if len(parents) > 1:
        return commit
    trees = [parents[0], sha] if parents else ["--root", sha]
    try:
        fields = repo.out("diff-tree", "-r", "-z", "-M", "--no-commit-id", "--name-status", *trees).split("\0")
    except GitError as error:
        reason = f"cannot check the diff, not in this clone: {str(error).splitlines()[0]}"
        findings.append(Finding("note", commit.short, "tree", reason))
        return commit
    index = 0
    while index + 1 < len(fields):
        status = fields[index][:1]
        old = new = fields[index + 1]
        index += 2
        if status in "RC":
            new = fields[index]
            index += 1
        commit.changes.append((status, old, new))

    wanted: dict[str, tuple[dict[str, str], str]] = {}
    for status, old, new in commit.changes:
        for side, rev, path, absent in ((commit.old, parents[:1], old, "A"), (commit.new, [sha], new, "D")):
            readable = is_dts(path) or is_driver(path) or is_binding(path) or is_kconfig(path) or is_makefile(path)
            if readable and status != absent and rev and "\n" not in path:
                wanted[f"{rev[0]}:{path}"] = (side, path)
    contents = repo.objects(list(wanted))
    for name, (side, path) in wanted.items():
        if name in contents:
            side[path] = contents[name]
    for path in sorted({path for name, (_, path) in wanted.items() if name not in contents}):
        findings.append(Finding("note", commit.short, "tree", f"cannot check {path}: not in this clone"))
    # Without both sides everything in the file would look newly added.
    for status, old, new in commit.changes:
        if status in "MRC" and (old not in commit.old or new not in commit.new):
            commit.new.pop(new, None)
    return commit


def check_fixes(repo: Repo, commit: Commit, series: set[str], incomplete: str) -> list[Finding]:
    findings: list[Finding] = []

    def report(level: str, message: str) -> None:
        findings.append(Finding(level, commit.short, "fixes-tag", message))

    for line in commit.body:
        if not line.startswith("Fixes:"):
            continue
        match = re.match(r'Fixes:\s*([0-9a-fA-F]{7,40})\b\s*(?:\("(.*)"\))?(.*)$', line)
        if not match:
            report("note", f'not in the form Fixes: <12 hex digits> ("<subject>"): {line}')
            continue
        digits, subject, rest = match.groups()
        resolved = repo.run("rev-parse", "--verify", "-q", f"{digits}^{{commit}}")
        if resolved.returncode:
            if repo.out("rev-parse", f"--disambiguate={digits}").strip():
                report("note", f"cannot check: {digits} is ambiguous or not a commit")
            elif incomplete:
                report("note", f"cannot check: not in this clone ({digits}, {incomplete} clone)")
            else:
                report("error", f"no commit {digits} in this repository")
            continue
        fixed = resolved.stdout.decode().strip()
        real = repo.out("log", "-1", "--no-show-signature", "--format=%s", fixed).rstrip("\n")
        right = f'Fixes: {fixed[:12]} ("{real}")'
        if fixed in series:
            report("error", f"{fixed[:12]} is part of this series; squash the fix into it instead")
            continue
        if repo.run("merge-base", "--is-ancestor", fixed, commit.sha).returncode:
            # A shallow history can stop before it reaches the fixed commit.
            if incomplete == "shallow":
                report("note", f"cannot check: no path to {fixed[:12]} in this shallow clone")
            else:
                report("error", f"{fixed[:12]} is not an ancestor of this commit")
        if len(digits) < 12:
            report("error", f"fewer than 12 hex digits; use: {right}")
        elif subject is None or " ".join(subject.split()) != " ".join(real.split()) or (
            rest.strip() and not rest.strip().startswith("#")
        ):
            report("error", f"the subject does not match the commit; use: {right}")
    return findings


def check_message(repo: Repo, commit: Commit) -> list[Finding]:
    findings: list[Finding] = []

    def report(level: str, check: str, message: str) -> None:
        findings.append(Finding(level, commit.short, check, message))

    body = commit.body
    signoffs = [line.split(":", 1)[1].strip() for line in body if line.startswith("Signed-off-by:")]
    emails = {match.lower() for line in signoffs for match in re.findall(r"<([^>]*)>", line)}
    if commit.email.lower() not in emails:
        other = next((line for line in signoffs if line.startswith(f"{commit.author} <")), "")
        detail = f"; the sign-off with that name is {other}" if other else ""
        report("error", "signoff", f"no Signed-off-by with the author's email <{commit.email}>{detail}")

    for number, line in enumerate(body):
        if line.startswith("Reported-by:"):
            following = next(
                (text for text in body[number + 1 :] if text and not text.startswith(("Reported-by:", "["))), ""
            )
            if not following.startswith(("Closes:", "Link:")):
                report("note", "reported-by", f"not followed by Closes: or Link: ({line})")
        if re.match(r"---(?: \S|\s*$)", line):
            report("error", "message-cut", "a --- line in the message: git am drops everything after it")
    has_fixes = any(line.startswith("Fixes:") for line in body)
    if not has_fixes and any(re.match(r"Cc:.*\bstable@(?:vger\.)?kernel\.org", line, re.I) for line in body):
        report("note", "cc-stable", "Cc: stable without Fixes:, so stable cannot tell how far back to go")
    if any(line.startswith("Change-Id:") for line in body):
        report("note", "change-id", "Change-Id: is not for a mailing list")
    prefix = re.match(rf"\s*\[?({'|'.join(VENDOR_PREFIXES)})[:\]]", commit.subject)
    if prefix:
        report("note", "subject-prefix", f"{prefix.group(1)}: in the subject is not for a mailing list")
    if any(line.startswith("Assisted-by:") for line in body):
        paths = ["Documentation/process", "scripts/checkpatch.pl"]
        try:
            if not repo.grep(commit.sha, ["Assisted-by"], paths):
                report("note", "assisted-by", "this tree's process documents and checkpatch do not know Assisted-by")
        except GitError as error:
            report("note", "tree", f"cannot check Assisted-by: {error}")
    return findings


def check_shape(repo: Repo, commit: Commit) -> list[Finding]:
    """What reviewers send back before they read the code."""
    findings: list[Finding] = []

    def note(check: str, message: str, level: str = "note") -> None:
        findings.append(Finding(level, commit.short, check, message))

    prose = [line for line in commit.body if line.strip() and not TRAILER_RE.match(line)]
    if not prose:
        note("message-empty", "no message body: say what is wrong, who sees it, and why this is the fix", "error")
    if any(re.match(r"(?:changes (?:in|since|from) v\d|changelog\b|v\d+(?: ?-> ?v?\d+)?:)", line, re.I) for line in prose):
        note("message-changelog", "the changes between versions go below the --- line, not into the message")
    text = "\n".join(commit.body)
    if re.search(r"^Cc:.*\bstable@", text, re.I | re.M) and not EVIDENCE_RE.search(text):
        note("stable-evidence", "Cc: stable, but the message does not say that anybody hit this or how it was tested")

    if not commit.parents or not commit.changes:  # root, empty, or cut off by a shallow clone
        return findings
    counts = re.findall(r"^(\d+)\t(\d+)\t", repo.out("diff-tree", "-r", "--numstat", commit.parents[0], commit.sha), re.M)
    changed = sum(int(added) + int(removed) for added, removed in counts)
    # Quoted logs are indented and are not what makes a message long.
    words = sum(len(line.split()) for line in prose if not line.startswith((" ", "\t", ">")))
    if words > 200 and words > 5 * changed:
        note("message-length", f"{words} words for {changed} changed lines; maintainers ask for less")

    where = next((str(PurePosixPath(old).parent) for status, old, _ in commit.changes if status == "M"), "")
    if where and ":" in commit.subject:
        prefix = commit.subject.split(":")[0]
        history = repo.out("log", "-n", "20", "--no-merges", "--format=%s", commit.parents[0], "--", where).splitlines()
        used = [line.split(":")[0] for line in history if ":" in line]
        usual = max(set(used), key=used.count, default="")
        if len(used) >= 10 and used.count(usual) >= 0.9 * len(used) and prefix.lower() != usual.lower():
            note("subject-style", f'subjects in {where} start with "{usual}:", this one with "{prefix}:"')
    return findings


def check_paths(commit: Commit) -> list[Finding]:
    paths = commit.paths()
    drivers = any(path.startswith("drivers/") for path in paths)
    findings = []
    for present, what in (
        (any(re.match(r"arch/[^/]+/boot/dts/", path) for path in paths), "DTS files"),
        (any(path.startswith(f"{BINDINGS}/") for path in paths), "bindings"),
    ):
        if drivers and present:
            findings.append(
                Finding("note", commit.short, "mixed-patch", f"touches both {what} and drivers/; split the patch")
            )
    return findings


def uncomment(text: str) -> str:
    return COMMENT_RE.sub(lambda match: " " if match.group().startswith("/") else match.group(), text)


def dts_compatibles(text: str) -> list[tuple[str, bool]]:
    """Return (compatible string, whether it is on the root node)."""
    text = re.sub(r"^[ \t]*#[ \t]*(?:include|define|undef|if\w*|elif|else|endif)\b.*$", "", uncomment(text), flags=re.M)
    text = text.replace("&{/}", "/")
    found: list[tuple[str, bool]] = []
    nodes: list[str] = []
    statement = ""
    for token in re.findall(r'"(?:\\.|[^"\\])*"|&\{[^}]*\}|[{};]|[^"{};&]+|[&"]', text):
        if token == "{":
            words = statement.split()
            nodes.append(words[-1] if words else "")
        elif token == "}":
            nodes = nodes[:-1]
        elif token != ";":
            statement += token
            continue
        elif re.match(r"\s*compatible\s*=", statement):
            found.extend((value, nodes == ["/"]) for value in re.findall(r'"([^"\n]+)"', statement))
        statement = ""
    return found


def added_compatibles(commit: Commit) -> tuple[set[str], dict[str, bool]]:
    """Driver strings and DTS strings (with their root flag) that this commit adds."""
    drivers: list[set[str]] = [set(), set()]
    boards: list[dict[str, bool]] = [{}, {}]
    for side, files in enumerate((commit.old, commit.new)):
        for path, text in files.items():
            if is_driver(path):
                drivers[side].update(DRIVER_COMPATIBLE_RE.findall(uncomment(text)))
            elif is_dts(path):
                for value, root in dts_compatibles(text):
                    boards[side][value] = root and boards[side].get(value, True)
    return drivers[1] - drivers[0], {value: root for value, root in boards[1].items() if value not in boards[0]}


def mentions(strings: Iterable[str], lines: Iterable[str]) -> set[str]:
    """Which of the strings appear whole, not as part of a longer compatible."""
    alternatives = "|".join(re.escape(value) for value in sorted(strings, key=len, reverse=True))
    if not alternatives:
        return set()
    return set(re.findall(rf"(?<![\w,.+-])(?:{alternatives})(?![\w+-]|[.,]\w)", "\n".join(lines)))


def distance(first: str, second: str) -> int:
    row = list(range(len(second) + 1))
    for i, a in enumerate(first, 1):
        previous, row[0] = row[0], i
        for j, b in enumerate(second, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (a != b))
    return row[-1]


def closest(value: str, known: set[str]) -> list[str]:
    near = [(distance(value, other), other) for other in known if abs(len(value) - len(other)) <= 2 and other != value]
    best = min((score for score, _ in near if score <= 2), default=None)
    return sorted(other for score, other in near if score == best)[:3]


def binding_patterns(repo: Repo, rev: str) -> list[re.Pattern[str]]:
    # The *-soc.yaml schemas restrict how compatibles are named and document none.
    paths = [BINDINGS, ":!*-soc.yaml"]
    lines = repo.grep(rev, [r"^[[:space:]]*(-[[:space:]]*)?pattern:.*,"], paths, "-E")
    patterns = []
    for line in lines:
        source = line.split("pattern:", 1)[1].strip()
        if source[:1] in ("'", '"'):
            source = source[1 : source.rfind(source[0])]
        # Never evaluate arbitrary schema regexes. Accept only anchored
        # literals and one simple variable-width character class.
        if len(source) > 256 or not re.fullmatch(
            r"\^[a-zA-Z0-9,_-]+(?:\[[a-zA-Z0-9_-]+\][+*?]?[a-zA-Z0-9,_-]*)?\$", source
        ):
            continue
        try:
            pattern = re.compile(source)
        except re.error:
            continue
        # Exclusion patterns match nearly any string and document nothing.
        if not pattern.search("zzvendor,zzpart"):
            patterns.append(pattern)
    return patterns


def check_compatibles(repo: Repo, commits: list[Commit]) -> list[Finding]:
    added = [added_compatibles(commit) for commit in commits]
    boards = {value for _, dts in added for value in dts}
    wanted = boards | {value for drivers, _ in added for value in drivers if "," in value}
    if not wanted:
        return []
    tip = commits[-1].sha
    findings: list[Finding] = []
    documented = mentions(wanted, repo.grep(tip, wanted, [BINDINGS]))

    for index, (commit, (drivers, dts)) in enumerate(zip(commits, added)):
        later: dict[str, Commit] = {}
        for value in sorted((drivers | set(dts)) & documented):
            for other in commits[index + 1 :]:
                if "," in value and any(
                    is_binding(path) and mentions([value], [text]) and not mentions([value], [other.old.get(path, "")])
                    for path, text in other.new.items()
                ):
                    later[value] = other
                    break
        if later:
            here = mentions(later, repo.grep(commit.sha, later, [BINDINGS]))
            for value, other in later.items():
                if value not in here:
                    findings.append(Finding(
                        "error", commit.short, "binding-order",
                        f'adds "{value}" before {other.short} documents it; the binding must come first',
                    ))

    missing = wanted - documented
    if not missing:
        return findings
    patterns = binding_patterns(repo, tip)
    unknown = missing & boards
    sources: set[str] = set()
    similar: set[str] = set()
    placeholders: set[str] = set()
    if unknown:
        # One pass answers both "does C know it" and "what was meant".
        needles = set(unknown)
        for value in unknown:
            vendor, comma, part = value.partition(",")
            if comma:
                needles.update((f"{vendor},", f",{part}"))
        code = repo.grep(tip, needles, ["*.c", "*.h", "*.rs"])
        bindings = repo.grep(tip, needles, [BINDINGS])
        sources = mentions(unknown, code)
        similar = {found for line in code for found in re.findall(r'"([\w.+-]+,[\w.+,-]+)"', line)}
        similar |= {found.rstrip(".,") for line in bindings for found in re.findall(r"[\w.+-]+,[\w.+-]+", line)}
        placeholders = {found for line in bindings for found in re.findall(r"([\w-]+),<", line)}

    reported: set[str] = set()
    for commit, (drivers, dts) in zip(commits, added):
        for value in sorted((drivers | set(dts)) & missing - reported):
            vendor = value.partition(",")[0]
            # A pattern that takes any part after the vendor restricts naming; it is not a family.
            family = any(p.search(value) and not p.search(f"{vendor},zzq-zzq") for p in patterns)
            if value in dts and value not in sources:
                # Root strings, bus IDs and generic names are often documented outside this tree.
                soft = (
                    dts[value] or family or "," not in value or vendor in placeholders
                    or re.match(r"(?:pci|usb)[0-9a-f]+,", value)
                )
                what = "board compatible" if dts[value] else "compatible"
                message = f'{what} "{value}" is in no binding and no .c, .h or .rs file'
                if family:
                    message += "; a binding pattern: could cover it"
                near = closest(value, similar)
                if near:
                    names = ", ".join(f'"{other}"' for other in near)
                    message += f"; likely meant {names}" if len(near) == 1 else f"; closest known: {names}"
                findings.append(Finding("note" if soft else "error", commit.short, "unknown-compatible", message))
            elif "," in value and not family:
                findings.append(Finding(
                    "note", commit.short, "undocumented-compatible", f'no binding documents "{value}"'
                ))
            else:
                continue
            reported.add(value)
    return findings


def covered(path: str, patterns: list[str]) -> bool:
    # Match F: globs by component. Never evaluate untrusted N: regexes.
    parts = path.split("/")
    for pattern in patterns:
        fields = pattern.rstrip("/").split("/")
        if len(fields) > len(parts) or any(len(g) > 255 or g.count("*") > 3 for g in fields):
            continue
        try:
            if all(fnmatch.fnmatchcase(part, glob) for part, glob in zip(parts, fields)):
                return True
        except re.error:  # Python 3.9 rejects reversed ranges in glob classes
            continue
    return False


def check_maintainers(repo: Repo, commits: list[Commit]) -> list[Finding]:
    added = [
        (commit, new)
        for commit in commits
        for status, _, new in commit.changes
        if status in "AC" and new.startswith(("drivers/", f"{BINDINGS}/"))
    ]
    name = f"{commits[-1].sha}:MAINTAINERS"
    text = repo.objects([name]).get(name) if added else None
    if text is None:
        return []
    patterns = [line[2:].strip() for line in text.splitlines()
                if line.startswith("F:") and line[2:].strip() not in ("*", "*/")]
    return [
        Finding("note", commit.short, "maintainers", f"no MAINTAINERS F: pattern matches the new file {path} (check N: and X: manually)")
        for commit, path in added
        if not covered(path, patterns)
    ]


def added_symbols(commit: Commit, wanted: re.Pattern[str], relevant) -> set[str]:
    old, new = (
        {name for path, text in files.items() if relevant(path) for name in wanted.findall(text)}
        for files in (commit.old, commit.new)
    )
    return new - old


def unused_symbols(repo: Repo, rev: str, symbols: set[str]) -> set[str]:
    unused = set(symbols)
    everywhere = [":!Documentation", ":!arch/*/configs"]
    # Cheapest places first; the whole tree is read only for what is still unused.
    for paths, prefix in ((["*Makefile*", "*Kbuild*"], "CONFIG_"), (["*Kconfig*"], ""), (everywhere, "CONFIG_")):
        if not unused:
            break
        needles = {f"{prefix}{name}" for name in unused}
        if prefix:
            needles |= {f"{needle}_MODULE" for needle in needles}
        lines = repo.grep(rev, needles, paths, "-w", "-F")
        if not prefix:
            lines = [line for line in lines if not CONFIG_RE.match(line)]
        words = set(re.findall(r"\w+", "\n".join(lines)))
        unused = {name for name in unused if not {f"{prefix}{name}", f"{prefix}{name}_MODULE"} & words}
    return unused


def check_kconfig(repo: Repo, commits: list[Commit]) -> list[Finding]:
    symbols: dict[str, Commit] = {}
    objects: dict[str, Commit] = {}
    for commit in commits:
        for name in added_symbols(commit, CONFIG_RE, is_kconfig):
            symbols.setdefault(name, commit)
        for name in added_symbols(commit, OBJ_RE, is_makefile):
            objects.setdefault(name, commit)
    tip = commits[-1].sha
    findings = []
    if objects:
        definition = rf"^[[:space:]]*(menu)?config[[:space:]]+({'|'.join(sorted(objects))})[[:space:]]*(#.*)?$"
        lines = repo.grep(tip, [definition], ["*Kconfig*"], "-E")
        defined = set(CONFIG_RE.findall("\n".join(lines)))
        for name in sorted(set(objects) - defined):
            message = f"obj-$(CONFIG_{name}) is added, but no Kconfig defines {name}"
            findings.append(Finding("error", objects[name].short, "kconfig-undefined", message))
    for name in sorted(unused_symbols(repo, tip, set(symbols))):
        message = f"new symbol {name} is used by no Makefile, Kconfig or source file"
        findings.append(Finding("note", symbols[name].short, "kconfig-unused", message))
    return findings


def run_checkpatch(repo: Repo, commits: list[Commit]) -> list[Finding]:
    def skipped(reason: str, commit: str = "-") -> Finding:
        return Finding("note", commit, "checkpatch", f"not run: {reason}")

    script = os.path.join(repo.top, "scripts", "checkpatch.pl")
    perl = shutil.which("perl")
    if not os.path.isfile(script):
        return [skipped("scripts/checkpatch.pl is not in the working tree")]
    if not perl:
        return [skipped("perl is not installed")]
    # Defense in depth only. The caller must trust the entire working tree.
    helpers = {"scripts/checkpatch.pl", "scripts/get_maintainer.pl", "scripts/spdxcheck.py", ".checkpatch.conf"}
    if any(helpers & commit.paths() for commit in commits):
        return [skipped("the series changes checkpatch; review it, then run it by hand")]
    findings = []
    for commit in commits:
        command = [perl, "scripts/checkpatch.pl", "--strict", "--no-summary", "--terse", "-g", commit.sha]
        result = subprocess.run(command, cwd=repo.top, env=repo.env, capture_output=True)
        matches = [CHECKPATCH_RE.match(line) for line in result.stdout.decode(errors="replace").splitlines()]
        for match in filter(None, matches):
            number, kind, message = match.groups()
            where = f" (patch line {number})" if number else ""
            level = "error" if kind == "ERROR" else "note"
            findings.append(Finding(level, commit.short, "checkpatch", f"{kind}: {message}{where}"))
        if result.returncode and (result.returncode != 1 or not any(matches)):
            error = result.stderr.decode(errors="replace").strip().splitlines()
            findings.append(skipped(error[0] if error else f"exit code {result.returncode}", commit.short))
    return findings


def check_series(repo: Repo, revisions: list[str], checkpatch: bool) -> tuple[list[Commit], list[Finding]]:
    findings: list[Finding] = []
    raw = repo.objects(revisions)
    commits = [load_commit(repo, sha, raw[sha], findings) for sha in revisions]
    commits = [commit for commit in commits if len(commit.parents) < 2]
    if not commits:
        return commits, findings
    series = {commit.sha for commit in commits}
    partial = repo.run("config", "--get-regexp", r"^(extensions\.partialclone|remote\..*\.promisor)$").returncode == 0
    shallow = repo.out("rev-parse", "--is-shallow-repository").strip() == "true"
    incomplete = "shallow" if shallow else "partial" if partial else ""
    for commit in commits:
        findings += check_fixes(repo, commit, series, incomplete)
        findings += check_message(repo, commit)
        findings += check_shape(repo, commit)
        findings += check_paths(commit)
    for check in (check_compatibles, check_maintainers, check_kconfig):
        try:
            findings += check(repo, commits)
        except GitError as error:
            findings.append(Finding("note", "-", "tree", f"{check.__name__} did not finish: {error}"))
    if checkpatch:
        findings += run_checkpatch(repo, commits)
    order = {commit.short: index for index, commit in enumerate(commits)}
    findings.sort(key=lambda finding: order.get(finding.commit, len(order)))
    return commits, findings


def not_checked(commits: list[Commit], checkpatch: bool) -> list[str]:
    paths = {path for commit in commits for path in commit.paths()}
    code = any(path.endswith((".c", ".h", ".rs", ".S")) for path in paths)
    build = code or any(is_kconfig(path) or is_makefile(path) or is_dts(path) for path in paths)
    lines = []
    if build:
        lines.append(f"every commit builds: git rebase -x '<build command>' {commits[0].short}^")
    if code:
        lines.append("W=1 and sparse (C=1) on the touched objects")
    if any(path.startswith(f"{BINDINGS}/") for path in paths):
        lines.append("make dt_binding_check")
    if any(is_dts(path) for path in paths):
        lines.append("CHECK_DTBS=y on the boards that use the touched DT files")
    if build:
        lines.append("runtime test")
    if not checkpatch:
        lines.append("checkpatch (requires --checkpatch in a trusted tree)")
    return lines


def git_revision(value: str) -> str:
    # git parses a leading dash as an option, and --output=FILE would write a file.
    if not value or value.startswith("-") or "\n" in value:
        raise argparse.ArgumentTypeError(f"not a git revision: {value!r}")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "range", nargs="?", default="HEAD~1..HEAD", type=git_revision, metavar="RANGE",
        help="commits to check, oldest first; a single revision means that one commit (default: HEAD~1..HEAD)",
    )
    parser.add_argument("--tree", default=".", metavar="DIR", help="kernel git tree (default: .)")
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument("--checkpatch", action="store_true", help="execute checkpatch and helpers in a trusted tree")
    checks.add_argument("--no-checkpatch", dest="checkpatch", action="store_false", help="static only (default)")
    parser.set_defaults(checkpatch=False)
    parser.add_argument("--strict", action="store_true", help="exit 1 when there is an error")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--brief", action="store_true", help="print a compact summary")
    output.add_argument("--json", action="store_true", help="print findings as a JSON list on stdout")
    args = parser.parse_args()

    try:
        repo = Repo(Repo(args.tree).out("rev-parse", "--show-toplevel").rstrip("\n"))
        if ".." in args.range:
            listed = repo.out("rev-list", "--reverse", "--topo-order", "--no-merges", args.range, "--")
        else:
            listed = repo.out("rev-parse", "--verify", f"{args.range}^{{commit}}")
    except (OSError, GitError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    commits, findings = check_series(repo, listed.split(), args.checkpatch)

    if args.json:
        print(json.dumps([asdict(finding) for finding in findings], indent=2))
    elif not commits:
        print(f"No non-merge commits in {args.range}.")
    else:
        shown = findings
        if args.brief:
            shown = sorted(findings, key=lambda item: item.level != "error")[:4]
        for finding in shown:
            message = finding.message
            if args.brief:
                message = "".join(ch if ch.isprintable() else " " for ch in message[:160])
                if len(finding.message) > 160:
                    message += "..."
            print(f"{finding.level:5} {finding.commit:12} {finding.check}: {message}")
        if args.brief and findings:
            if len(shown) < len(findings):
                print(f"{len(findings) - len(shown)} more finding(s).")
            print("Omit --brief for full diagnostics.")
        errors = sum(finding.level == "error" for finding in findings)
        print(f"{errors} error(s), {len(findings) - errors} note(s) in {len(commits)} commit(s).")
        remaining = not_checked(commits, args.checkpatch)
        if remaining:
            print("\nNot checked here:")
            for line in remaining:
                print(f"- {line}")
    return 1 if args.strict and any(finding.level == "error" for finding in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())

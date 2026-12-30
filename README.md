# Kernel Field Guide

Three skills help your coding agent work in a Linux kernel tree. Ask why
a device never probed, get a review of a patch series, or check whether
your test actually exercised a fix.

| What you want to do | Skill | What to give it |
| --- | --- | --- |
| Trace a driver or build failure | `kernel-development-skills` | The revision, first error and relevant config or DTS |
| Review a change before posting | `kernel-patch-review` | A commit range or patch and its base |
| Check a fix | `kernel-prove-fix` | The failure signature and logs from both builds |

Review and fix verification are experimental in v1. See the
[test results and limitations](VALIDATION.md).

## Install

Choose one method for your agent. You can try the example below in an
empty project. For real work, open the kernel tree you want to inspect.

### Claude Code

Run these commands in a terminal.

```sh
claude plugin marketplace add UtsavBalar1231/kernel-development-skills
claude plugin install kernel-development-skills@kernel-development-skills
```

Start a fresh Claude Code session in your project. Type `/` and search
for `kernel` to check which skills are available.

### Codex Desktop or CLI

From the project root, run this once in a terminal with Node.js and
`npx` available. It installs all three skills in the project.

```sh
npx skills add UtsavBalar1231/kernel-development-skills -a codex -s '*' -y
```

Open the same folder in Codex Desktop or start `codex` there. In a new
conversation, type `$` and look for `kernel-prove-fix`. To install only
that skill, replace `-s '*'` with `-s kernel-prove-fix` in the command.

[Setup for Copilot, Cursor, Gemini CLI, OpenCode and other agents](adapters/major-agent-setup.md)

## Try it without a kernel build

Paste this into the chat. This summary uses two runs of the
[same QEMU experiment](media/demo/README.md). You need no files or
hardware for this question.

```text
I'm writing the testing notes for a Linux kernel fix. Which result
can I cite, and what should I rerun? Use only the evidence below.

A: Before the patch, all three runs hit "ratio: FAIL".
   After the patch, all three reached the calculation and passed.

B: Before the patch, one run hit "ratio: FAIL".
   After the patch, the guest shut down before the test module loaded.
```

**Check the answer.** A supports the fix for this input. B is invalid
because the new code never ran. Repeat B and confirm that the module
loads and the calculation completes. Neither result measures a physical
clock signal.

To check routing, look for `kernel-prove-fix` in the session activity.
If it did not load, select `kernel-prove-fix` explicitly and retry.
A correct answer alone doesn't tell you which skill ran.

## Work in your kernel tree

Start with a read-only request. Replace the example paths and revisions
with your own.

**A device never probes**

> Compare boot.log and live.dts with the driver's match table. Where
> does the evidence stop? Give me one read-only check for the board.

**A patch series is ready for review**

> Review HEAD~3..HEAD one commit at a time. Can an interrupt still reach
> the queue after teardown starts? Show the call path and flag anything
> that needs a build. Leave the tree unchanged.

**A fix needs testing**

> Read before.log and after.log. Did both boots reach the failing path?
> Draft a testing note with the run counts and any gaps. Don't run tests.

Start with one reviewer. Ask for a second reader only when you have a
specific concern to cross-check. The optional helpers need Python 3.9
or newer. Review commands before running them on a build host or board.

## Guides

- [Getting started](docs/index.html) covers probe failures, series review
  and a local test you can run without QEMU. Open `docs/index.html` in
  your browser from a checkout to read it offline.
- [Usage and cost](docs/usage.html) explains what adds context and when
  to ask for a deeper review.
- [Hand off an investigation](docs/handoff.md) when the build machine
  or test board is on another host.
- [Contributing](CONTRIBUTING.md) covers development and validation.

## License and trademarks

The plugin is MIT licensed except for Apache-2.0 benchmark material in
`evals/review/`. The [local typefaces](docs/assets/fonts/) carry their own
licenses. Test commands and optional helpers can use the network. See
[`PRIVACY.md`](PRIVACY.md) and [`SECURITY.md`](SECURITY.md).

Linux® is the registered trademark of Linus Torvalds in the U.S. and other
countries. This project is not affiliated with or endorsed by the Linux
Foundation or the kernel maintainers.

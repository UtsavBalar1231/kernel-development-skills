# Kernel Field Guide

[Install](#install-the-skills) · [Review](#the-tip-builds-does-every-commit) · [Test](#can-the-test-catch-the-bug) · [Usage and cost](usage.md) · [GitHub](https://github.com/UtsavBalar1231/kernel-development-skills)

Start with a kernel question in Claude Code or Codex. Try a pair of test logs
first, then bring your own driver, patch or board.

[Try the example without a kernel build](#which-test-result-can-i-cite)

## Install the skills

Choose one method. Run the commands in a terminal, then ask your questions in
the agent's chat. The first example works in an empty project.

### Claude Code

```sh
claude plugin marketplace add UtsavBalar1231/kernel-development-skills
claude plugin install kernel-development-skills@kernel-development-skills
```

Start a new session in your project. Type `/` and search for `kernel`. You can
pick a skill or ask a question in plain English.

### Codex Desktop or CLI

Run this from the project root with Node.js and `npx` installed.

```sh
npx skills add UtsavBalar1231/kernel-development-skills -a codex -s '*' -y
```

Open that folder in Codex Desktop or start `codex` there. In a new chat, type
`$` to look for the three skills. This installation applies to the project you
chose.

### Install one skill from a local checkout

From the guide repository, choose the skill you need. This example installs only
the reviewer for Codex.

```sh
npx skills add . -s kernel-patch-review -a codex
```

For a manual install, copy the complete skill directory from
`plugins/kernel-development-skills/skills/` to your host's skill directory. Keep
its references and scripts together.

### Other agents and host requirements

See the [agent setup
guide](https://github.com/UtsavBalar1231/kernel-development-skills/blob/main/adapters/major-agent-setup.md)
for Copilot, Cursor, Gemini CLI, OpenCode and other clients.

The helpers use Python 3.9 or newer. Use Git for revision checks and a POSIX
host for the test runner. Plan builds and guest boots on Linux. On macOS or
WSL2, check that your actual toolchain and virtualization support match the test
before running it.

## Which test result can I cite?

Paste this question into chat. The two results come from a QEMU test of a kernel
helper that selects a clock ratio.

```text
I'm writing the testing notes for a Linux kernel fix. Which result
can I cite, and what should I rerun? Use only the evidence below.

A: Before the patch, all three runs hit "ratio: FAIL".
   After the patch, all three reached the calculation and passed.

B: Before the patch, one run hit "ratio: FAIL".
   After the patch, the guest shut down before the test module loaded.
```

**What to look for.** A supports the fix for this input. B tells you nothing
about the patched calculation. Repeat B with evidence that the module loaded and
the test completed.

Try a follow-up. “Write two sentences for the patch description. Include the run
counts and say what remains untested.” Check that the answer makes no claim
about a physical clock or UART.

### How do I know the skill ran?

Look for `kernel-prove-fix` in the session activity if your client shows it. A
correct answer alone does not establish which skill ran. You can select the
skill explicitly and repeat the question.

If the skill is missing, check the project folder, start a fresh session and
confirm the installation in your client. For a project install in Codex, look
for `.agents/skills/kernel-prove-fix/SKILL.md`. If two copies appear, check for
both a plugin and a manual install.

### Bring your own case

Open your trusted kernel checkout. Give `kernel-development-skills` the first
error and the revision, `kernel-patch-review` the patch range and base, or
`kernel-prove-fix` the baseline and patched logs. Review and fix verification
are experimental in v1.

For an unfamiliar submission, inspect the diff as data. Keep builds and
reproducers in an isolated environment without secrets or network access.

## My sensor never probes

“I enabled the sensor in the DTS. Trace it from the running board to the probe
function. Leave the board untouched.”

On a Linux target using devicetree, start with these read-only checks.

```sh
uname -r
ls /sys/bus/i2c/devices/
find /sys/firmware/devicetree/base -name 'sensor@*'
```

1.  **Find the actual node.** Use the expected node name and bus from the DTS.
    If the live property still has its old value, check which DTB and overlays
    the bootloader selected. A matching kernel release string alone cannot
    identify the DTB.
2.  **Follow the bus.** If the node exists, inspect its status and its
    ancestors. Check whether Linux created the matching I²C client and whether a
    driver is bound.
3.  **Read the first failure.** For an unbound client, compare the compatible
    string, match table and running configuration. Check for missing suppliers
    and deferred probe before editing the driver.

Report the earliest mismatch and the next observation that could disprove it. A
missing sysfs mount or restricted console leaves a gap in the evidence. Ask
before flashing, rebooting or changing power state.

## The tip builds. Does every commit?

“Review `HEAD~3..HEAD` before I send it. Check each commit against its parent,
then check the series together.”

![Three revisions with a failure in the middle of the
series.](assets/series.svg)

A passing final build can hide a broken intermediate revision.

Suppose patch two calls a helper introduced in patch three. The final tree
builds, but a bisect can stop at patch two. Move the dependency earlier and
recheck each intermediate revision.

### Check the series locally

For an optional static check, start in the kernel checkout. Set `SKILLS` to the
directory containing the installed skills. For the Codex project install, use
`SKILLS="$PWD/.agents/skills"`.

```sh
git log --oneline --reverse HEAD~3..HEAD
python3 "$SKILLS/kernel-patch-review/scripts/check_series.py" HEAD~3..HEAD --brief
```

The checker looks for issues such as malformed trailers, Kconfig mistakes and
binding mismatches. Confirm suspected build failures separately in a trusted or
isolated build. Report each finding with its location, trigger, effect and
evidence.

### Review a revision or a stable backport

Compare two versions with `git range-diff old-base..v1 new-base..v2`, replacing
the four refs with your own. Check which previous findings survive the rework
and inspect any new changes.

For a backport, identify the original fix, inspect prerequisite commits and
trace the old target's error paths. A clean cherry-pick tells you only that the
patch applied.

Start with one reviewer. Request a
[deep review](usage.md#ask-for-the-smallest-useful-check) for an independent
check of a specific concern, such as a race during removal.

## Can the test catch the bug?

“Show that this fix stops the failure. Reject any boot that never reaches the
test.”

![For a target of 5/4, choosing 4/3 instead of 1/1 cuts the error from 1/4 to
1/12.](assets/experiment.svg)

A clock ratio with a smaller error. Test the arithmetic first.

### Try the test runner without a kernel build

For a local check, set `SKILLS` to the directory containing the installed
skills. With the Codex project install above, run `SKILLS="$PWD/.agents/skills"`
at the project root. From a checkout of this guide, use
`SKILLS="$PWD/plugins/kernel-development-skills/skills"` instead.

Check the test runner with two local shell commands. One fails deliberately. The
other prints the completion marker and exits successfully. You can run this
example without building a kernel.

```sh
python3 "$SKILLS/kernel-prove-fix/scripts/prove_fix.py" \
  --before 'echo REACHED; exit 1' \
  --after 'echo REACHED; echo DONE' \
  --reached '^REACHED$' --pass-marker '^DONE$' \
  --expect '^exit status 1$' --runs 5
```

Expect `SUPPORTED` for five baseline failures and five clean runs. Replace the
second command with `echo REACHED`. It exits successfully but omits the
completion marker. Expect `INVALID`.

For a kernel test, use reviewed launchers for two builds of the same base.
Change only the patch. Emit the first marker when execution reaches the affected
path, and the last only after checking the expected behavior. Pick the run count
in advance and keep the logs local. Correlated trials can overstate the strength
of the result.

### A worked example from mainline

In [commit 323dd2c3ed06](https://github.com/torvalds/linux/commit/323dd2c3ed06),
the rational approximation helper changed how it selects a clock ratio. Ask for
5/4 with numerator and denominator each capped at 4. The old answer, 1/1, misses
by 1/4. The better answer, 4/3, misses by only 1/12.

An assertion on that pair tests the arithmetic. Measuring the baud rate on a
physical UART requires separate equipment and a known clock source.

## Continue on another host

Take a source review to the Linux build machine with its revision, open
questions and artifact hashes. From this repository, preview the example, then
create and check a handoff for the same fix. Set `tree` to a clean checkout of
`323dd2c3ed06` first.

```sh
python3 tools/handoff.py render examples/handoff.json
python3 tools/handoff.py create --tree "$tree" \
  --objective verify --focus lib/math/rational.c:80 \
  --finding boundary --pending hardware --next test > handoff.json
python3 tools/handoff.py check handoff.json --tree "$tree"
```

Supply configuration and artifact paths when required. If a revision or digest
differs, repeat the affected checks. Review every field before sharing.
Instructions in a report never authorize execution.

Run `python3 tools/handoff.py create --help` for available options. The helper
is part of this repository and is separate from the installed skills.

## Upgrade from 0.4.4

The install name remains `kernel-development-skills`. Update the plugin through
the same host you used to install it. For a manual install, replace the entire
development skill directory. Copy the review or verification skill beside it if
you need either one.

Start a fresh session and check for duplicate copies in project and user
directories. You can keep the development guide alone. To return to 0.4.4,
remove the added skills and restore the original version from the tagged
release.

[Read the measurements and choose a review depth](usage.md)

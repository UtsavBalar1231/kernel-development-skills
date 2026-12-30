# Kernel Field Guide

[![ci](https://github.com/UtsavBalar1231/kernel-development-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/UtsavBalar1231/kernel-development-skills/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/UtsavBalar1231/kernel-development-skills)](https://github.com/UtsavBalar1231/kernel-development-skills/releases)
[![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/board-dark.svg">
  <img src="docs/assets/board.svg" width="530" alt="Clock divider and UART signal path on an embedded board">
</picture>

Three [Agent Skills](https://agentskills.io) for Linux® kernel and embedded
development. Install the whole plugin or choose a single skill.
Patch review and fix verification are experimental in v1.0.0.
See [test results and known limits](VALIDATION.md).

| Try this in your kernel checkout | Skill |
| --- | --- |
| “The sensor never probes. Check which DTB the board actually booted.” | `kernel-development-skills` |
| “Review the last three patches. Could an intermediate commit break the build?” | `kernel-patch-review` |
| “Test the fix in QEMU. Reject boots that never reached the failing path.” | `kernel-prove-fix` |

For a test plan or release decision, name the skill in your request.
For example, “Use kernel-prove-fix to check whether these warm resets
establish a cold-boot fix.” Check that your host loaded the skill.
Short questions sometimes get answered directly.

Start with [installation](#install) or open [the offline guide](docs/index.html)
in a browser from a local clone. The site needs no build or server.

**[Download v1.0.0](https://github.com/UtsavBalar1231/kernel-development-skills/releases/tag/v1.0.0)** · [Worked examples and upgrade notes](docs/index.html#upgrade) ·
[Watch the walkthrough (2:50)](docs/walkthrough.mp4) · [Transcript](media/transcript.md) · [Continue on another host](docs/handoff.md)

<details>
<summary><b>Earlier walkthrough · Codex CLI (2 min 24 s)</b></summary>

The install and three Codex CLI sessions with the skill: a driver patch
review, a board fan that never spins, and a syzbot report that carries an
injected instruction. Recorded in a fresh Codex home with only this plugin
installed; sped up where the video says so.

https://github.com/user-attachments/assets/3a3c8e9d-9cb7-455e-8a04-04c9a747c858

</details>

## Install

To install all three skills for Codex, run this in your project directory.
Substitute your host's identifier for `codex` or choose a native installer below.

```bash
npx skills add UtsavBalar1231/kernel-development-skills -s '*' -a codex
```

From a local guide checkout, use `npx skills add . --list` to check discovery.
Replace `-s '*'` with `-s kernel-patch-review` to install just the reviewer.
Restart your agent after installation.

<details>
<summary><b>Claude Code</b></summary>

```bash
claude plugin marketplace add UtsavBalar1231/kernel-development-skills
claude plugin install kernel-development-skills@kernel-development-skills
```

Inside a session use `/plugin marketplace add` and `/plugin install`. For local
development: `claude --plugin-dir ./plugins/kernel-development-skills`.

</details>

<details>
<summary><b>Codex</b></summary>

```bash
codex plugin marketplace add UtsavBalar1231/kernel-development-skills
codex plugin add kernel-development-skills@kernel-development-skills
```

From a local clone, pass the clone path (for example `"$PWD"`) to
`codex plugin marketplace add`.

</details>

<details>
<summary><b>GitHub Copilot (CLI and VS Code)</b></summary>

```bash
for s in kernel-development-skills kernel-patch-review kernel-prove-fix; do
  gh skill install UtsavBalar1231/kernel-development-skills "$s" --agent github-copilot
done
```

VS Code agent mode: run "Chat: Install Plugin From Source" and enter the
repository, or add it to the `chat.plugins.marketplaces` setting.

</details>

<details>
<summary><b>Cursor</b></summary>

Open Customize, choose "From GitHub Repository", and enter the repository URL.
Cursor reads `.cursor-plugin/marketplace.json`, and also discovers skills in
`.agents/skills/` and `.cursor/skills/` without a plugin.

</details>

<details>
<summary><b>Gemini CLI</b></summary>

```bash
for s in kernel-development-skills kernel-patch-review kernel-prove-fix; do
  gemini skills install https://github.com/UtsavBalar1231/kernel-development-skills \
    --path plugins/kernel-development-skills/skills/$s
done
```

From a local clone, pass the skill directories directly.

</details>

<details>
<summary><b><code>npx skills</code> or <code>gh skill</code> (any harness)</b></summary>

```bash
npx skills add UtsavBalar1231/kernel-development-skills -s '*' -a opencode
gh skill install UtsavBalar1231/kernel-development-skills kernel-development-skills --agent opencode
```

These examples target OpenCode. `gh skill` installs one
skill per call. `--help` lists agent names.

</details>

<details>
<summary><b>Everything else</b></summary>

[`adapters/major-agent-setup.md`](adapters/major-agent-setup.md) covers
discovery paths, install commands, and `AGENTS.md` support for Windsurf/Devin,
OpenCode, Amp, Goose, Kiro, Cline, Roo Code, Kilo Code, Continue, Zed, Junie,
Factory Droid, Qwen Code, Antigravity, Augment, Warp, OpenHands, Crush, Mistral
Vibe, Kimi CLI, and Aider.

</details>

See [host setup and test status](adapters/major-agent-setup.md) for
version-specific commands. The helpers need Python 3.9 or newer, Git for
revision checks and a POSIX environment for the trial runner.

## How much does it use?

Together, the three skill names and descriptions use 221 tokens with the
`o200k_base` tokenizer. Actual usage depends on your host and task. The skills
guide the agent to start with a focused lookup or a single reviewer.
Ask for a deep review when separate readers can answer independent questions.
The experimental mode can use up to four readers, subject to host permissions
and your budget.

In a historical test on 28 commits, an early multi-reader procedure averaged
$1.17 per patch against $0.22 without the plugin. The current default uses one
reviewer. See [usage and limitations](docs/usage.html) for the measurements,
[model selection](adapters/efficiency.md) for tradeoffs and
[optional roles](adapters/roles.md) for native teams.

## What the agent gets

<details>
<summary><b>Skill directories and helpers</b></summary>

```text
plugins/kernel-development-skills/skills/
├── kernel-development-skills/
│   ├── SKILL.md       standing rules and routing by task
│   ├── references/    situation guides for focused lookups
│   └── scripts/       change triage, deprecated-API checker, Documentation/ indexer
├── kernel-patch-review/
│   ├── SKILL.md       the review procedure
│   ├── references/    what each reader looks for, how a finding is settled, Sashiko
│   └── scripts/       check_series.py: mistakes in a series that a program can find
└── kernel-prove-fix/
    ├── SKILL.md       how to build a test that can fail
    └── scripts/       prove_fix.py: runs the before/after pair and gives a verdict
```

</details>

<details>
<summary><b>Development references</b></summary>

| Reference | Opened when |
| --- | --- |
| `tree.md` | working out which tree you are in and its rules: linux-next, subsystem, stable, Android GKI, vendor BSP |
| `downstream.md` | product, vendor, and distro trees: out-of-tree modules, boot images, Yocto, Buildroot, OpenWrt, Kleaf, patch stacks, upstreaming a vendor driver |
| `judgment.md` | whether a change is worth making, and what a maintainer asks of a patch, a bug, a feature |
| `archaeology.md` | finding why code is the way it is, who owns it, how others solved it |
| `build.md` | configuring, building, cross-compiling, fast VM boots, per-commit builds |
| `drivers.md` | writing driver code |
| `devicetree.md` | bindings, DTS, overlays, schema checks |
| `debugging.md` | any failure, organized by symptom |
| `testing.md` | KUnit, kselftest, fault injection, fuzzing, evidence |
| `review.md` | reviewing a patch, with a catalog of bug classes reviewers catch |
| `patches.md` | commit messages, tags, AI attribution, sending a series |
| `regressions.md` | regression reports, syzbot, kernel test robot, KernelCI |
| `stable.md` | stable rules, backports, vendor intake, security and CVEs |

</details>

## Development

<details>
<summary><b>Validate</b></summary>

```bash
claude plugin validate --strict plugins/kernel-development-skills
claude plugin validate --strict .
python3 -m py_compile plugins/kernel-development-skills/skills/*/scripts/*.py
python3 -m unittest discover -s tests
gh skill publish --dry-run
npx skills add . --list
```

With Codex system skills installed, also run
`~/.codex/skills/.system/skill-creator/scripts/quick_validate.py` on each skill
directory and `~/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py`
on the plugin directory. In Claude Code, `/validate-plugin` runs all of this.

</details>

<details>
<summary><b>Evals</b></summary>

Trigger and behavior evals live in
[`plugins/kernel-development-skills/evals/`](plugins/kernel-development-skills/evals/),
outside the skill directories, because some harnesses load every file in a
skill directory. `evals/review/` measures the review skill on real mainline
bugs. Run the 30-query trigger suite with:

```bash
claude plugin eval plugins/kernel-development-skills --tag trigger \
  --ablation none --runs 3 --threshold 0.5 --model sonnet --no-publish
```

</details>

<details>
<summary><b>Index a kernel tree's documentation</b></summary>

```bash
python3 plugins/kernel-development-skills/skills/kernel-development-skills/scripts/index_kernel_docs.py \
  /path/to/linux [--out DIR]
```

Writes a route map and a JSONL index to a per-tree directory under
`~/.cache/kernel-development-skills/` unless `--out` names another one.
Nothing is written inside the skill.

</details>

<details>
<summary><b>Versioning and conventions</b></summary>

The version lives in eight places, listed in [`AGENTS.md`](AGENTS.md); in
Claude Code, `/bump-version <x.y.z>` updates all of them. Research provenance
is kept in `research/sources.tsv` and is never loaded at runtime.

</details>

## License and trademarks

The plugin is MIT licensed except for Apache-2.0 benchmark material in
`evals/review/`. The [local typefaces](docs/assets/fonts/) carry their own
licenses. Test commands and optional helpers can use the network. See
[`PRIVACY.md`](PRIVACY.md) and [`SECURITY.md`](SECURITY.md).

Linux® is the registered trademark of Linus Torvalds in the U.S. and other
countries. This project is not affiliated with or endorsed by the Linux
Foundation or the kernel maintainers.

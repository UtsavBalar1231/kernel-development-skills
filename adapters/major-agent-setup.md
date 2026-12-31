# Agent harness setup

The portable artifacts are three Agent Skill directories, each complete on its
own:

```text
plugins/kernel-development-skills/skills/kernel-development-skills/
plugins/kernel-development-skills/skills/kernel-patch-review/
plugins/kernel-development-skills/skills/kernel-prove-fix/
```

Where a command below names the first one, repeat it for the others you want.

Harnesses with a plugin system install it through the manifests in this
repository. Every other harness that reads Agent Skills uses the directories
directly, by copy or symlink.

Each entry says how its commands were checked:

- **Tested** means the command was run against this repository with an
  isolated config home, so no real harness config was touched.
- **Documented, not tested** means the command comes from the harness's
  docs and was not run here.

Paths and commands move between releases, so check the harness's own docs if
something does not match.

## Choose a host

Use one installation route. Avoid adding the same skills through both a
plugin and a skills directory. For routine work, stop after installation.
[Optional readers](#optional-readers) and [usage guidance](../docs/usage.md) live outside
the plugin so they stay out of normal sessions.

The Linux checks below used separate empty projects and config homes on
2026-12-30. They exercised **local installation** with no inference calls.
Earlier checks of remote or individual installs are labeled in the sections
below. Treat explicit and automatic invocation and worker dispatch as
unverified for a new client version until you see them in a session trace.

| Client | Local check | How to request a review |
| --- | --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) 2.1.358 | Local marketplace install, all three skills. Native reader profiles passed strict component validation | Select the plugin's review skill in the slash menu |
| [Codex](https://developers.openai.com/plugins/build/skills) 0.180.0 | Local marketplace install, all three skills. Reader TOML parsed and matched Claude instructions | Select `$kernel-patch-review` |
| [Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) | GitHub CLI placement only. Copilot 0.0.372 did not advertise plugin commands | Name the skill in your request |
| [Cursor](https://cursor.com/docs/context/skills) | GitHub CLI placement only, client absent | Name the skill in your request |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | GitHub CLI placement only, client absent | Name the skill in a trusted workspace |
| [OpenCode](https://opencode.ai/docs/skills/) | GitHub CLI placement only, client 2.4.5 present | Name the skill in your request |

For the four placement checks run this in an empty test project. Set
`agent` to `github-copilot`, `cursor`, `gemini-cli` or `opencode`.

```bash
guide=/path/to/kernel-development-skills
agent=github-copilot
gh skill install --from-local "$guide" --all --agent "$agent" --scope project
```

GitHub CLI 2.108.0 wrote the three directories under `.agents/skills/`.
Its preview reported unreadable directories even though installation succeeded.
Check the installed files. Local installs add an absolute source path to
frontmatter. Keep those copies out of public commits.

For a live smoke test, first ask “Review the last Linux driver commit for
lifetime errors” without naming a skill. Look for a read of the patch review
skill in the trace. In a fresh session ask for a userspace Python review.
No kernel skill should load. Test explicit selection separately. Only try
[delegation](#optional-readers) when the host and budget permit it.

### Repeatable live checks

Use the [12 paired requests](smoke.tsv) to distinguish model answers from
actual skill activation. Run each prompt twice in separate empty projects
and isolated configuration homes. Preserve the same model, effort and tools
in both arms. Use an existing subscription with metered usage. Keep
credentials, traces and project-specific paths outside this checkout.

1. For the baseline remove all kernel skills from the isolated environment.
   For the candidate, install all three when `install` is `all`, otherwise
   install only the named directory. Never expose the criteria to the model.
2. Pass the exact `prompt` to each session. Allow read-only tools. Enable
   workers only for `delegate`. Verify one completed independent review and
   a single combined answer for that case.
3. Check the final answer against `criterion` separately from activation.
   For Claude Code confirm a successful Skill tool result. For Codex
   inspect the completed command and returned skill text. A search for a
   file or a claim in the answer is insufficient. Check for the exact
   `skill` in the candidate and no kernel skill for `none` or any baseline.
4. Record usage across all attempts. Stop on missing metering. Report
   any separate diagnostic reruns outside the original scores.

On Codex CLI, put each installed skill under `~/.agents/skills/` in the
isolated home. Point `CODEX_HOME` at a separate clean configuration directory
with access to the test account. In an empty working directory run the
following with `prompt` set from the table. Replace `--no-subagents` with
`--subagents` for `delegate`.

```sh
codex exec --json --ephemeral --skip-git-repo-check --ignore-user-config \
  --no-read-memories --no-subagents --sandbox read-only --web-search disabled \
  --model gpt-6.2-sol --effort low "$prompt"
```

### Linux smoke results, 31 December 2026

Claude Code 2.1.358 with Sonnet 5.6 matched all 12 expected routes.
The no-plugin arm loaded no kernel skills. The judge passed 10/12
answers with skills and 9/12 without. Both arms missed the shopping
basket criterion and requested the patch instead of starting a reader
from the brief description. A separate run with a concrete diff used
one reader and returned a combined lost-update analysis. Estimated model
cost excluding grading was $0.531 with skills and $0.456 without.

For the separate reader diagnostic, use the [supplied hunk](reader-example.txt).
Keep its result separate from the twelve original requests.

Codex CLI 0.180.0 ran the 12 prompts in each arm with GPT-6.2 Sol at low
effort. Each run used an empty project and an isolated home. The checks
exercised standalone skill directories. They do not establish that native
plugin installation behaves identically.

| Candidate requests | Matching routes | Observation |
| --- | ---: | --- |
| Automatic selection | 1/3 | Correct review and cold-boot answers without a recorded skill read |
| Unrelated requests | 3/3 | No kernel skill read |
| Named skill installed alone | 3/3 | All three read the intended skill |
| Handoff and verification | 2/2 | Both read the intended skill |
| Independent review | 1/1 | Review skill read, one reader started and a wait returned |

The baseline had no successful kernel skill reads. Its independent reader
failed to start. For the candidate the parent reported agreement but the
trace lacked an explicit reader completion event. A separate diagnostic
with the actual counter increment and lock removal in a diff recorded
one completed reader and a combined answer explaining the lost update.
Keep this diagnostic outside the 12 paired trials.

| Codex turn totals | Input including cache | Cached input | Output | Estimated USD |
| --- | ---: | ---: | ---: | ---: |
| Without skills | 245,380 | 214,468 | 3,080 | $0.1141 |
| With skills | 393,133 | 341,239 | 4,042 | $0.1783 |

At [standard short-context API prices](https://developers.openai.com/api/docs/pricing/)
of $2, $0.10 and $10 per million uncached input, cached input and output
tokens respectively, reported usage rose 56.3% in this small mixed sample.
This exceeds the 50% target. The estimate uses the CLI turn totals once.
The CLI did not show separate worker charges or subscription billing.
The sample includes different delegation outcomes and cannot establish a
routine-task cost ratio.

GitHub CLI also placed all three skills for Copilot, Cursor, Gemini CLI
and OpenCode in separate clean projects. All 12 installed bodies matched
the source, and all six helpers answered `--help` in each project. Live
routing on these four hosts remains unverified.

### Platform limits

| Environment | Expected work | Verification |
| --- | --- | --- |
| Linux | Local inspection, builds, QEMU and attached targets with the required tools and permissions | Installation checks above. Verify build, acceleration and device access separately |
| macOS | Installation and static analysis, then a [handoff](../docs/index.md#continue-on-another-host) to Linux for builds and device tests | Native checks pending. Use a case-sensitive volume for kernel source |
| WSL2 | Linux tools and builds in the distribution filesystem. Check virtualisation and device access before testing | Native checks pending |

On each platform, repeat the clean install, verify all three skill bodies,
run the bundled helpers with `--help`, then try static triage on a trusted
fixture before testing model invocation. Use the same revision and Git
configuration for comparisons. Never infer hardware access from installation.

## Packaging files in this repository

| File | Read by |
| --- | --- |
| `.claude-plugin/marketplace.json` | Claude Code, Codex, Copilot CLI, Factory Droid, `npx skills` |
| `.agents/plugins/marketplace.json` | Codex (adds display name and install policy) |
| `.cursor-plugin/marketplace.json` | Cursor |
| `plugins/kernel-development-skills/plugin.json` (Agent Plugins 1.0) | Codex, Copilot CLI, VS Code, Cursor, Qwen Code, Kiro Powers, OpenHands |
| `plugins/kernel-development-skills/.claude-plugin/plugin.json` | Claude Code, Copilot CLI, VS Code, OpenHands, `npx skills` |
| `plugins/kernel-development-skills/.codex-plugin/plugin.json` | Codex, which overlays its `interface` block on the root manifest |
| `plugins/kernel-development-skills/.cursor-plugin/plugin.json` | Cursor |

The root `plugin.json` follows the closed Agent Plugins schema. Keep
harness-specific fields such as `displayName`, `skills`, and `interface` in
the harness-specific manifests.

## Claude Code

- Project skills: `.claude/skills/`, in the working directory and its
  parents up to the repository root.
- User skills: `~/.claude/skills/`.
- [Project instructions](https://code.claude.com/docs/en/memory) in Claude
  Code 2.1.277 and later can fall back to `AGENTS.md` when no `CLAUDE.md`,
  `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in or above the working
  directory. To include both, import `@AGENTS.md` from `CLAUDE.md`.

Plugin install (tested):

```bash
claude plugin marketplace add UtsavBalar1231/kernel-development-skills
claude plugin install kernel-development-skills@kernel-development-skills
```

A local clone path also works in place of `owner/repo` (tested). Inside a
session, use `/plugin marketplace add` and `/plugin install`.

Plain skill:

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD/plugins/kernel-development-skills/skills/kernel-development-skills" \
  ~/.claude/skills/kernel-development-skills
```

## Codex

- Project skills: `.agents/skills/` in every directory from the working
  directory up to the repository root.
- User skills: `~/.agents/skills/`.
- System skills: `/etc/codex/skills/`.
- `AGENTS.md`: yes. Codex reads `AGENTS.override.md`, then `AGENTS.md`.

Plugin install (tested, from both `owner/repo` and a local clone path):

```bash
codex plugin marketplace add UtsavBalar1231/kernel-development-skills
codex plugin add kernel-development-skills@kernel-development-skills
```

When the plugin has a root `plugin.json`, Codex loads it as the manifest and
applies the `interface` block from `.codex-plugin/plugin.json` on top. Skills
load from `skills/`. The CLI has no validate subcommand. Use the Codex
helper scripts listed in [the validation instructions](../AGENTS.md#validation).

### Automatic selection

Ask in plain language. Each skill permits automatic selection. Codex CLI
[uses skill names and paths by default](https://learn.chatgpt.com/docs/build-skills#skill-descriptions-in-codex-cli).
A second kernel skill can compete for the same question.

If another skill takes over, merge the [routing rule](codex/kernel-routing.txt)
into the trusted kernel checkout's `AGENTS.md`, or into `~/.codex/AGENTS.md`
for all projects. Keep existing instructions. Installation never edits either
file. Remove the rule if you uninstall the skills.

Start a new session. Try the three `auto-` and three `negative-` prompts in
[the smoke checks](smoke.tsv) without naming a skill. Verify the successful
`SKILL.md` read for each positive case and no kernel skill reads for the
negative cases. Test the native plugin with the normal client configuration.
Using `--ignore-user-config` can hide installed plugins.

## GitHub Copilot

### Copilot CLI

- Project skills: `.github/skills/`, `.claude/skills/`, `.agents/skills/`.
- User skills: `~/.copilot/skills/`, `~/.agents/skills/`.
- `AGENTS.md`: yes, the nearest one. Copilot also accepts `CLAUDE.md` and
  `GEMINI.md`.

Plugin install (documented, not tested):

```bash
copilot plugin marketplace add UtsavBalar1231/kernel-development-skills
copilot plugin install kernel-development-skills@kernel-development-skills
```

### VS Code agent mode

- Project skills: `.github/skills/`, `.claude/skills/`, `.agents/skills/`.
- User skills: `~/.copilot/skills/`, `~/.claude/skills/`, `~/.agents/skills/`.

Plugin install (documented, not tested): run "Chat: Install Plugin From
Source" from the command palette, or add the repository to the
`chat.plugins.marketplaces` setting as `owner/repo`, a git URL, or a
`file:///` path.

### Copilot coding agent and `gh skill`

The cloud coding agent reads `.github/skills/`, `.claude/skills/`, and
`.agents/skills/` in the repository it works on. Install the skill into a
repository with `gh skill`, which needs GitHub CLI 2.90.0 or later. The
remote install was tested with `--dir`. The local install above uses
`--agent` and `--scope`. This remote variant is untested.

```bash
gh skill install UtsavBalar1231/kernel-development-skills kernel-development-skills \
  --agent github-copilot --scope project
```

`gh skill install --from-local /path/to/kernel-development-skills
kernel-development-skills` installs from a clone (tested). `gh skill publish
--dry-run` validates the skill before a release (tested).

## Cursor

- Project skills: `.agents/skills/`, `.cursor/skills/`, including nested
  directories.
- User skills: `~/.agents/skills/`, `~/.cursor/skills/`.
- Cursor also reads `.claude/skills/` and `.codex/skills/` and their user
  equivalents.
- `AGENTS.md`: yes, at the root and in nested directories.

Plugin install (documented, not tested): open Customize, choose "From GitHub
Repository", and enter the repository URL. Cursor reads
`.cursor-plugin/marketplace.json`. For a local test, place the plugin
directory under `~/.cursor/plugins/local/`. The Cursor plugin template's
`scripts/validate-template.mjs` passes against this repository.

## Gemini CLI

- Workspace skills: `.gemini/skills/` or `.agents/skills/`. When both hold
  the same skill, `.agents/skills/` wins.
- User skills: `~/.gemini/skills/` or `~/.agents/skills/`.
- `AGENTS.md`: not read by default. Gemini reads `GEMINI.md`. To read both,
  set `"context": {"fileName": ["AGENTS.md", "GEMINI.md"]}` in
  `settings.json`.
- Workspace skills need folder trust. Skills nested more than one level deep
  under a skills root are not discovered.

Skill install (tested, from the repository and from a local path):

```bash
gemini skills install https://github.com/UtsavBalar1231/kernel-development-skills \
  --path plugins/kernel-development-skills/skills/kernel-development-skills
gemini skills install ./plugins/kernel-development-skills/skills/kernel-development-skills
```

This repository has no `gemini-extension.json`. `gemini extensions install`
has no sub-path option, so it needs an extension manifest at the repository
root, and this plugin lives in a subdirectory.

The geminicli.com docs say Antigravity CLI replaced Gemini CLI on
2026-06-18, for unpaid-tier and Google One users.

## Google Antigravity

- Project skills: `.agents/skills/`. The legacy path is `.agent/skills/`.
- Global skills for Antigravity 2.0 and the IDE: `~/.gemini/config/skills/`.
- Global skills for the Antigravity CLI: `~/.gemini/antigravity-cli/skills/`.
- `AGENTS.md`: unverified.

Plugin install (documented, not tested):

```bash
agy plugin install ./plugins/kernel-development-skills
```

It is unverified whether `agy plugin install` accepts a repository
subdirectory or the Agent Plugins root manifest. If it does not, copy the
skill directory into one of the skill paths above.

## Factory Droid

- Project skills: `.factory/skills/`, `.agents/skills/`.
- User skills: `~/.factory/skills/`, `~/.agents/skills/`.
- `AGENTS.md`: yes.

Plugin install (documented, not tested). Droid falls back to
`.claude-plugin/marketplace.json` when no `.factory-plugin/` exists:

```bash
droid plugin marketplace add UtsavBalar1231/kernel-development-skills
droid plugin install kernel-development-skills@kernel-development-skills --scope user
```

## Augment and Auggie

- Project skills: `.augment/skills/`, `.claude/skills/`, `.agents/skills/`.
- User skills: the same paths under `~`.
- `AGENTS.md`: unverified.

Plugin install (documented, not tested):

```bash
auggie plugin marketplace add UtsavBalar1231/kernel-development-skills
auggie plugin install kernel-development-skills@kernel-development-skills
```

Augment documents `.claude-plugin` compatibility but not the marketplace
path. If the marketplace add fails, use a skill path above.

## Qwen Code

- Project skills: `.qwen/skills/`.
- User skills: `~/.qwen/skills/`.
- `AGENTS.md`: unverified. Qwen's default context file is `QWEN.md`.

Qwen extensions load Agent Plugins manifests and convert Claude plugins.
Install (documented, not tested):

```bash
qwen extensions install UtsavBalar1231/kernel-development-skills
```

It is unverified whether Qwen resolves the plugin in a repository
subdirectory. If it does not, symlink the skill into `~/.qwen/skills/`.

## Kiro

- Project skills: `.kiro/skills/`, used by the IDE, CLI, and web.
- User skills: `~/.kiro/skills/`, used by the IDE only.
- Kiro CLI custom agents need `skill://.kiro/skills/*/SKILL.md` in their
  `resources`.
- `AGENTS.md`: yes.

Install in the IDE (documented, not tested): open Agent Steering & Skills,
choose "+", then "Import a skill", and give the GitHub URL of the skill
folder, not the repository root.

## OpenHands

- Project skills: `.agents/skills/`. The legacy paths are
  `.openhands/skills/` and `.openhands/microagents/`.
- User skills: `~/.agents/skills/`.
- `AGENTS.md`: yes.

Plugin load (documented, not tested): `openhands --plugin
github:<owner>/<repo>` takes an optional subpath and `#ref`. Point it at
`plugins/kernel-development-skills`, or list the source under
`[plugins] sources` in `~/.openhands/config.toml`.

## Amp

- Project skills: `.agents/skills/` in the working directory and its
  parents, and `.claude/skills/`.
- User skills: `~/.config/agents/skills/`, `~/.agents/skills/`,
  `~/.config/amp/skills/`, `~/.claude/skills/`.
- `AGENTS.md`: yes. Amp falls back to `AGENT.md` and `CLAUDE.md`.

Install (documented, not tested):

```bash
amp skill add UtsavBalar1231/kernel-development-skills --global
```

## OpenCode

[OpenCode skills](https://opencode.ai/docs/skills/) can live in
`.opencode/skills/` or the compatible project path `.agents/skills/`.
Use the local installation above. Keep the skills outside always-loaded
project instructions. Worker prompts can be used as sequential checks.

## Harnesses that only need a copy or symlink

These harnesses read `SKILL.md` directories but have no plugin format this
repository targets. Symlink the skill directory into one of their skill
paths. None of these was tested here.

```bash
SKILL="$PWD/plugins/kernel-development-skills/skills/kernel-development-skills"
mkdir -p ~/.agents/skills
ln -s "$SKILL" ~/.agents/skills/kernel-development-skills
```

`~/.agents/skills/` is read by:

- Codex, Cursor, and Copilot
- Gemini CLI and OpenCode
- Windsurf/Devin Desktop and Amp
- Goose, Kilo Code, and Roo Code
- Junie and Zed
- Warp and OpenHands
- Augment and Droid
- Kimi CLI, Crush, and Mistral Vibe

These harnesses do not read `~/.agents/skills/`:

- Claude Code reads `~/.claude/skills/`.
- Kiro reads `~/.kiro/skills/`.
- Antigravity, Continue, and Qwen Code use their own paths, listed in this
  document.

| Harness | Project paths | User paths | Reads `AGENTS.md` |
| --- | --- | --- | --- |
| Windsurf / Devin Desktop | `.devin/skills/` (preferred), `.windsurf/skills/` (legacy), `.agents/skills/`, `.claude/skills/` when Claude config reading is on | `~/.config/devin/skills/`, `~/.codeium/windsurf/skills/`, `~/.agents/skills/` | Yes |
| Devin for Terminal | `.devin/skills/` | `~/.config/devin/skills/` | Unverified |
| OpenCode | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` | Yes, falls back to `CLAUDE.md` |
| Goose | `.agents/skills/`, `.goose/skills/`, `.claude/skills/` | `~/.agents/skills/`, `~/.claude/skills/` | Unverified |
| Cline | `.cline/skills/`, `.clinerules/skills/`, `.claude/skills/` | `~/.cline/skills/` | Yes |
| Roo Code | `.roo/skills/`, `.agents/skills/` | `~/.roo/skills/`, `~/.agents/skills/` | Unverified |
| Kilo Code | `.kilo/skills/`, `.agents/skills/` | `~/.kilo/skills/`, `~/.agents/skills/` | Yes |
| Continue | `.continue/skills/`, `.claude/skills/` | `~/.continue/skills/` | Yes, also `AGENT.md` and `CLAUDE.md` |
| Zed | `.agents/skills/` in trusted worktrees, flat layout only | `~/.agents/skills/` | Unverified |
| JetBrains Junie | `.junie/skills/`, `.agents/skills/` in trusted projects | `~/.junie/skills/`, `~/.agents/skills/` | Yes, also `.junie/AGENTS.md` |
| Warp | `.agents/skills/`, plus `skills/` under `.claude`, `.codex`, `.cursor`, `.gemini`, `.github`, and other agent dirs | Same paths under `~` | Unverified |
| Crush | `.agents/skills/`, `.crush/skills/`, `.claude/skills/` | `~/.config/agents/skills/`, `~/.config/crush/skills/`, `~/.agents/skills/`, `~/.claude/skills/` | Yes |
| Mistral Vibe | `.agents/skills/`, `.vibe/skills/` in trusted folders | `~/.vibe/skills/`, `~/.agents/skills/` | Yes |
| Kimi CLI | `.kimi/skills/`, `.claude/skills/`, `.codex/skills/`, `.agents/skills/` | `~/.config/agents/skills/`, `~/.agents/skills/`, `~/.kimi/skills/` | Unverified |

## Cross-harness installers

`npx skills` (vercel-labs/skills) knows the skill paths of about 60 agents.
It finds this skill through `.claude-plugin/marketplace.json`. Listing was
tested, and so was a project-scope install with `-a claude-code`:

```bash
npx skills add UtsavBalar1231/kernel-development-skills -s kernel-development-skills -a <agent>
npx skills add . --list
```

`gh skill install` covers a similar list of agents (see `gh skill install
--help`).

`openskills` installs the skill and then writes an `<available_skills>` block
into `AGENTS.md` with `npx openskills sync`. That helps harnesses that read
`AGENTS.md` but have no skill loader. Documented, not tested.

## Aider

Aider has no Agent Skills support and does not read `AGENTS.md`
automatically. Load the skill as read-only context instead, either on the
command line:

```bash
aider --read /path/to/kernel-development-skills/plugins/kernel-development-skills/skills/kernel-development-skills/SKILL.md
```

or in `.aider.conf.yml`:

```yaml
read:
  - AGENTS.md
  - /path/to/kernel-development-skills/plugins/kernel-development-skills/skills/kernel-development-skills/SKILL.md
```

Then open individual `references/` files with `/read` when the task needs
them. Documented, not tested.

JetBrains AI Assistant support was not verified. For JetBrains IDEs, use
Junie, or Copilot agent mode, which documents skill support in JetBrains
IDEs.

## Optional readers

The plugin works with one reviewer. To cross-check a specific concern,
give each reader a different question and the same revision. Keep edits
and test execution with the lead.

Run from a trusted clone of this guide, outside an untrusted submission.
Choose one block and set `project` to the trusted workspace. Inspect the
files before copying. The examples skip existing names.

[Claude Code](https://code.claude.com/docs/en/sub-agents) restricts these
profiles to Read, Grep and Glob. The profiles inherit the model unless
overridden by the host.

```bash
project=/path/to/trusted/workspace
mkdir -p "$project/.claude/agents" &&
  cp -n adapters/claude/agents/kernel-{reviewer,verifier}.md "$project/.claude/agents/"
```

[Codex](https://developers.openai.com/codex/subagents) reads standalone TOML
profiles. The child inherits the parent session's permissions. Start a
read-only parent session for enforced isolation. A profile instruction
alone cannot enforce this. Where a read-only session is unavailable, keep
the investigation with the lead.

```bash
project=/path/to/trusted/workspace
mkdir -p "$project/.codex/agents" &&
  cp -n adapters/codex/agents/kernel-{reviewer,verifier}.toml "$project/.codex/agents/"
```

For the other two profiles substitute `investigator,test-planner` inside the
braces. Start a new trusted session. Use a request such as the following.

> Ask kernel-reviewer to inspect callback lifetime in the saved patch at
> the specified revision. Give kernel-verifier only the unresolved claims.
> Return the deciding lines and what remains unverified.

Check the activity trace for named workers and their results. If your host
cannot dispatch them, use the assignments above as sequential checks. To
uninstall, remove only the files you added and restart the session. Plugin
updates leave these project copies alone.

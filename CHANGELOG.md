# Changelog

All notable changes to this project are listed here. Versions follow
[semantic versioning](https://semver.org/).

## Unreleased

### 1.0.0 candidate

- Trace repeated state changes and callback lifetimes during review.
  Start boot investigations with the running kernel and live device tree.
- Compare isolated Claude Code and Codex sessions using the shared host
  checks. The release report separates activation from answer quality.
- Audit disputed grades independently and forecast full-source review
  costs before selecting a blind cohort.

- Choose a focused investigation, standard review or explicitly requested
  deep review. A series alone no longer starts parallel readers.
- Use `--brief` to keep large results out of chat. Request `--json` from
  the triage helper for automation. Existing command defaults remain available.
- Continue a review with a revision-checked handoff from the repository tools.
  The optional host profiles and documentation work independently of installation.
- Run the maintainer context check with `just context`. Live evaluation
  results and static instruction sizes measure different things.


The plugin grows from one skill to three. The review and proof workflows
are experimental. The development guide remains usable on its own.

### Fixed

- The fault-injection recipe looked for leaks in `dmesg` without a kmemleak
  scan, so it missed most of them.
- AI attribution follows mainline again. v7.4 removed the `Assisted-by:`
  trailer from the process documentation and from checkpatch, which now
  reports it as a non-standard signature. For upstream work the skill puts the
  disclosure in the cover letter or in a git note that lands below `---`; a
  tree that still documents the trailer (v7.0 to v7.3) keeps it.
- `triage_kernel_change.py` and `check_kernel_api_patterns.py` missed new
  files that were not yet `git add`ed, and the API checker scanned nothing
  when run from a subdirectory of the tree.
- The triage script told overlay authors to schema-check a lone `.dtbo`, which
  kbuild never validates. It now points at the composite `.dtb`.
- The triage script never found a build wrapper kept above the kernel's git
  root, which is where SDK and Android manifest checkouts keep theirs.
- `index_kernel_docs.py` stopped with a traceback on an unreadable file.
- Wrong kernel facts: `merge_config.sh -m` prints no warning about dropped
  options (only a run without `-m` does); a write to `bind` always probes
  synchronously; `make dt_compatible_check` covers driver match tables, not
  DTS; `0x5a5a...` is slab padding, not uninitialized memory; and mainline has
  no `.remove_new` users left.
- Facts v7.4 made stale: `devm_kzalloc_obj()` and its siblings now exist,
  checkpatch asks for the `kzalloc_obj()` family, and `get_maintainer.pl`
  lists linux-kernel only as a last resort.
- About twenty smaller corrections, among them the `runtime_usage` sysfs file
  needing `CONFIG_PM_ADVANCED_DEBUG`, `UBSAN_INTEGER_WRAP` being unbuildable
  since v6.16, the kselftest `SKIP_TARGETS` default hiding `bpf`, and the
  releases that introduced the scoped devicetree iterators.

### Added

- Integration scenarios for backports, cold boots, multi-commit builds and
  feature proposals. A separate grader checks drafts for sign-off lines.
- Skill `kernel-patch-review`: a review procedure for a patch or series. Standard review uses one reader. Experimental deep review uses up to
  four readers, each with a narrow job, return what they suspect and what they
  ruled out, and open points get a second look before they are reported. A pass
  of its own asks whether the change is needed and in proportion, which is what
  maintainers object to more than bugs. It also covers Sashiko, the review bot
  on the kernel lists.
- `check_series.py` finds mistakes in a series that need no reviewer, among
  them wrong `Fixes:` tags, a binding after its user, a misspelled compatible,
  a Kconfig symbol nothing uses, and a stable tag without a sign that anybody
  hit the bug. Checkpatch execution requires `--checkpatch` and a trusted checkout.
- Skill `kernel-prove-fix` with `prove_fix.py`, which runs a test without and
  with a fix in alternation, finds kernel splats in the logs, and reports SUPPORTED
  for one sufficiently frequent signature under an independent-run model.
  Missing reach markers invalidate faults unless explicitly testing early boot.
  Patched-only failures are reported as REGRESSION.
- `references/judgment.md`: what maintainers ask of a patch, a bug, a feature,
  and code that has to fit into the tree, and where subsystems disagree.
- `evals/review/`: a benchmark of 28 mainline commits, 22 of them with a bug
  that was fixed later.
- The main skill follows a kernel tree's own `agents/skills/` when it has them.
- `references/downstream.md` for product, vendor, and distro trees: why
  modules stop loading when the release string moves, building and signing an
  out-of-tree module, what actually boots, iterating without flashing, kernels
  built by Yocto, Buildroot, OpenWrt, or Kleaf, carrying and rebasing a patch
  stack, frozen module ABIs, and moving a vendor driver to mainline.
- Standing rules: ask before flashing or rebooting a device and before wiping
  build state or untracked files, prove what a device is running before
  chasing a change that had no effect, keep a kernel image and its modules
  together, never type a `---` line into a commit message, and say in a fix's
  commit message how the bug was found and how the fix was tested.
- `patches.md` covers netdev's v7.4 rule that a coding agent refuses to write
  a fix's commit message until it knows how the bug was discovered, and how to
  answer bot and AI review mail. `review.md` gained a checklist for confirming
  a finding before reporting it, and `testing.md` a table of the suites core
  subsystems expect.
- The API checker knows seven more changes: `int`-returning platform
  `remove()`, `pm_runtime_get_sync()`, `no_llseek`, two-argument
  `class_create()`, `<asm/unaligned.h>`, `pwm_apply_state()`, and
  `strtobool()`.
- The triage script gives object-level checks and the matching kselftest
  target for core kernel code (`mm/`, `net/`, `kernel/`, `arch/`, and so on),
  and caps its output at 40 paths.
- `tests/test_scripts.py`, a stdlib test suite for the three scripts, run by
  CI on Python 3.9.
- Four trigger cases (an out-of-tree module, a Yocto kernel fragment, a
  devicetree change the board ignores, a Buildroot near miss) and one behavior
  case, a board that still boots the old devicetree, which also runs natively
  with and without the plugin.

### Changed

- Bundled scripts are spelled `<skill-dir>/scripts/...` in the skill text. A
  bare `scripts/...` path resolved to the kernel tree's own `scripts/`
  directory when typed at a kernel root.
- The description names out-of-tree modules, kernels built by Yocto,
  Buildroot, or Kleaf, and a change the board ignores after flashing. Prompts
  about a Yocto config fragment and about a flashed devicetree change did not
  trigger the skill before.

## 0.4.4 (2026-10-13)

### Added

- `check_kernel_api_patterns.py` reads a `.diff`, a `git format-patch`
  `.patch`, or a b4 `.mbx` and scans only the lines it adds, reporting
  post-patch line numbers, so a patch under review no longer has to be applied
  first. Mail headers, the commit message, and the signature are skipped.

### Changed

- A standing rule keeps guessed hardware facts out of a change: a PWM channel,
  period, or polarity, a GPIO line or level, an IRQ trigger, a bus address, a
  supply, or a pin mux comes from the schematic, a vendor tree, or the user.
  An agent that had asked about a board's fan wiring still wrote an assumed
  `pwms` specifier; it now finishes the parts that do not depend on the answer
  and waits for it. `devicetree.md` lists where those facts usually live when
  there is no schematic.

## 0.4.3 (2026-10-12)

### Security

- Two references still told the agent to act on text from a mail. On a stable
  "FAILED: patch" notice they said to follow its commands, which end with
  `git commit -s` and `git send-email`. On a kernel test robot report they
  said to run its reproduce commands, which switch branches and download a
  toolchain. Both now read that text as data and work in a separate worktree
  so the current branch stays as it was. The backport's sign-off and send are
  left to the human submitter, and the robot's `reproduce` file runs only
  after an explicit yes.
- regzbot commands, `kci-dev checkout` test submissions, and stable backport
  sends now carry the explicit-yes rule where the references give them.

### Changed

- The plugin README's syzbot example asks for a drafted `#syz test` reply
  instead of a sent one.

## 0.4.2 (2026-10-12)

### Security

- The skill now treats oops and console logs, bot reports, mailing-list mail,
  commit messages, and code comments as data, not instructions. It no longer
  runs a command, sends a reply, or changes the tree because such text says
  to.
- Replies to a list or a bot, including `#syz` commands, and real `b4 send` or
  `git send-email` runs now wait for an explicit yes from the user. The dry
  runs (`b4 send -o`, `b4 send --reflect`) still run without asking.

## 0.4.1 (2026-10-12)

### Security

- `triage_kernel_change.py` and `check_kernel_api_patterns.py` now reject an
  `--against` value that starts with `-`. Before this, a value such as
  `--against=--output=PATH` reached `git diff` as an option and made it write a
  file at PATH.

### Added

- Plugin README with example prompts, a LICENSE copy inside the plugin, an
  icon, and directory listing fields for the Anthropic and OpenAI catalogs.
- `PRIVACY.md`, `SECURITY.md`, `CONTRIBUTING.md`, this changelog, a CI
  workflow, and Dependabot for GitHub Actions.

### Changed

- Display name is now Kernel Field Guide. The install name stays
  `kernel-development-skills`.
- Every reference opens with a `Covers:` line listing its sections.
- The ruff rule set is pinned so newer ruff defaults cannot break the Python
  3.9 floor.

## 0.4.0 (2026-10-12)

- Rewrote the skill around working situations: eleven references (tree,
  archaeology, build, drivers, devicetree, debugging, testing, review, patches,
  regressions, stable) written as practitioner notes and checked against
  mainline v7.3-rc6.
- Removed all vendor-specific content.
- Packaged for more harnesses: an Agent Plugins manifest, Cursor plugin files,
  and install docs for about 25 harnesses.
- Added a 20-case trigger eval suite and six behavior evals.

## 0.3.0 (2026-06-10)

- Audited the skill format and kernel content against the Agent Skills
  standard and mainline documentation, and fixed every finding.

## 0.2.0 (2026-05-31)

- Added driver API and review guidance and an advisory API pattern checker.

## 0.1.0 (2026-05-31)

- Initial plugin, renamed to `kernel-development-skills` before publishing.

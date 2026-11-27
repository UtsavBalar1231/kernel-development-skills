# Contributing

Corrections and additions from people who work on the kernel are the most
useful contributions: an API that changed in a release the references miss, a
review trap they do not list, or a harness install path that moved.

## Before you open a pull request

- Read [`AGENTS.md`](AGENTS.md). It holds the repository rules: generic
  content only, references named for the situation they serve, `Covers:` lines,
  Python 3.9 stdlib-only scripts, and the eight places the version lives.
- Back every kernel fact with a source: a `Documentation/` path, a commit, or a
  header in current mainline. Write facts newer than v6.1 as "since vX.Y", and
  bracket the version between two release tags instead of trusting memory or
  a changelog. Tree-only tag fetches make that cheap:

  ```bash
  git clone --depth 1 --branch <newest tag> https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git
  cd linux
  for t in v6.1 v6.2; do git fetch --depth 1 --filter=blob:none --no-tags origin "refs/tags/${t}:refs/tags/${t}"; done
  git show v6.1:include/linux/timer.h | grep -c timer_delete   # 0: not there yet
  git show v6.2:include/linux/timer.h | grep -c timer_delete   # non-zero: since v6.2
  ```

  For a claim about behavior (who logs, what warns, what a function returns),
  read the function at both tags; a grep hit does not prove it.
- Run the checks:

  ```bash
  claude plugin validate --strict plugins/kernel-development-skills
  claude plugin validate --strict .
  python3 -m py_compile plugins/kernel-development-skills/skills/kernel-development-skills/scripts/*.py
  python3 -m unittest discover -s tests
  ruff check .
  npx skills add . --list
  ```

  CI runs these and more on every pull request. If you change the SKILL.md
  description, also run the trigger suite in
  `plugins/kernel-development-skills/evals/README.md`.

## Commits

Imperative, sentence-case subjects with no conventional-commit prefix. Explain
why in the body.

## AI-assisted contributions

Welcome, with the same disclosure the skill teaches for kernel patches: say in
the pull request which tools helped and how you checked the result. You are
responsible for every line you submit.

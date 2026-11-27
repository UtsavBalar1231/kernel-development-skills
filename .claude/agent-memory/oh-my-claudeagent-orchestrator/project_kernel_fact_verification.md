---
name: project-kernel-fact-verification
description: Kernel facts in the skill go stale within weeks; how and when to re-verify them against mainline, and the last tag they were checked against (v7.4-rc4, 2026-11-28)
metadata:
  type: project
---

The skill's kernel claims were last verified against mainline v7.4-rc4 on 2026-11-28: every "since vX.Y" was bracketed between two release tags, about 590 claims in all, and roughly 60 were wrong, stale, or imprecise. Re-verify before every release and before adding content, not only when something looks wrong.

**Why:** v0.4.4 shipped on 2026-10-13 teaching the `Assisted-by:` trailer, and mainline removed that trailer from the docs and from checkpatch the next day (commit 1e035297ffda, in v7.4). The earlier "checked against v7.3-rc6" pass also let through claims that were never true, such as `merge_config.sh -m` printing a dropped-option warning, because they were checked by grep instead of by reading the code. A documentation change can also lag the code: the external-module install directory changed in v6.3 while `modules.rst` only said so in v6.10.

**How to apply:**
- Start with `git diff --name-status <last verified tag> <newest tag> -- Documentation/process Documentation/dev-tools scripts/checkpatch.pl scripts/get_maintainer.pl` in a mainline clone; it shows which governing docs moved. The clone recipe with tree-only tag fetches is in `CONTRIBUTING.md`.
- Bracket each version claim with the release before and the release named; for behavior, read the function at both tags.
- When delegating verification, require the command and its decisive output for every row. Three parallel checkers split by reference file covered the whole skill in about 25 minutes.
- The process documents that move fastest are `coding-assistants.rst`, `maintainer-netdev.rst`, `submitting-patches.rst`, and `security-bugs.rst`; all four gained rules aimed at coding agents during 2026.

Related: [[feedback-kernel-skill-voice]], [[project-publishing-channels]]

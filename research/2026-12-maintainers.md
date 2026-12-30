# How maintainers work, 2026-12-30

Research behind `kernel-patch-review`, `kernel-prove-fix`, and `judgment.md`.
Nothing here is loaded at runtime. Quotes and links were collected from lore,
kernel `Documentation/`, talks, and LWN; 14 quotes picked at random
were checked against the mails, and all matched.

## What maintainers object to

Sample: 200 review replies by 25 maintainers of driver, devicetree, media, PM,
and networking code, September to December 2026, picked by a fixed rule (for
each maintainer and month the two newest substantive replies). 141 carried 185
objections. One person coded them, so treat small differences as noise.

| Group | Share |
| --- | --- |
| Sending and process: tags, base, series, subject, prior art, unanswered bots | 38% |
| Need and design: not needed, wrong layer, exists already, split | 18% |
| Justification and evidence: why, testing, hardware claims, AI look | 15% |
| Bugs in the code | 12% |
| Style, comments, naming | 9% |
| Devicetree | 7% |

The largest single category is a wrong, missing, or unwarranted `Fixes:` or
stable tag. About a third of all objections could be found by a script. The
median author text in an objection-bearing reply is 32 words.

What came of it: the worth pass, the message checks in `check_series.py`, and
the order of questions in `judgment.md`.

Not built, because they need the network or are easy to get wrong: prior art on
lore, whether a series applies to the maintainer's tree, unanswered findings
from the previous version, netdev's open and closed windows. `b4 review` takes
external checks as a command that reads one message and prints JSON
(`b4.review-perpatch-check-cmd`); `check_series.py` could speak that protocol.

## Tools around review

- Sashiko: specialist passes that also list what they ruled out, then a check of
  each open point. Its authors report 76.6% of a 999-bug benchmark with their
  model, and under 20% false alarms.
- `agents/skills/` in linux-next (commit-message, find-fixes, find-siblings,
  stable-tag, writing-kunit-tests), not in mainline on this date. The skill
  defers to them.
- Jakub Kicinski and Chris Mason both say that written instructions for review
  lose value as models improve. Reason to measure text here before adding more.
- Clang context analysis checks lock rules at compile time since v7.0.

## Statistics for a flaky bug

`prove_fix.py` asks how likely the clean runs are if the patch changed nothing.
The failure rate is known only from the runs without the patch, so it averages
over the rates that fit (beta-binomial, Jeffreys prior) instead of using k/n.
One failure in five runs needs 31 clean ones, not 17. Only one failure
signature counts, because three different failures are not one bug seen three
times. Paul McKenney's advice comes first: make the bug fail more often.

## Not covered yet

Honest performance comparison, lists of known failures, control and recovery of
boards, and booting every commit of a series are practices the sources agree on
and the plugin does not help with.

## Review and proof checks, 2026-12-30

The original multi-reader run listed 17 of 24 known bugs, compared with
14 without the plugin. Readers started on 26 of 28 patches. Only five
traces showed separate verification agents. This does not mean all other
patches needed one. Several reports explicitly said that the primary
reviewer settled open issues alone. The original author had seen all
the labels, including the held split.

After switching to standard review by default, one development case
that had dropped a documented lock requirement listed it in the final
findings. One run cost $0.23. This is a regression check, not an estimate
of average cost.

A separate pilot used three public ARM64 commits with labels hidden
during selection. From Sashiko's benchmark_arm64.json at revision
`9dfd1397fb9ea403566c200f1968eddba62d6332`, exclude commits in the
existing 28 cases, benchmark.json and benchmark_missed.json. Sort by
SHA-256 of the ASCII commit ID and take the first three distinct ancestors
of v7.4-rc4. Use the same prompt and graders as the development cases.
Keep labels outside the installed plugin.

One paired Sonnet run per patch, Claude Code 2.1.358, gave these results
on the frozen pilot snapshot before final wording edits.

| Arm | Known bugs listed | Findings | Mean cost | Median duration |
| --- | --- | --- | --- | --- |
| Standard review | 3/3 | 4 | $0.22 | 42 s |
| Without plugin | 3/3 | 4 | $0.15 | 35 s |

Both arms found all three known issues. The additional findings have
not been adjudicated, so precision is unknown. Do not infer a general
advantage or use these cases to tune the instructions.

A QEMU control alternated three deliberate SysRq guest crashes with
three clean boots of the same kernel. This checked the runner and marker
handling only. The early mount failure control returned INVALID when
the driver marker was absent. The statistical estimate assumes
independent observations under a stable failure rate.

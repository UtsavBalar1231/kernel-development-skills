# Kernel Field Guide 1.0.0 candidate

30 December 2026 · Local validation on Linux · Publication on hold

The [follow-up experiments](research/2026-12-followup.md) checked all twelve
graded differences, tested two smaller variants and verified bounded output
on twelve QEMU boots. Both experimental variants remain outside the plugin.

## What the measurements support

The three names and descriptions take 226 o200k_base tokens together, down
from 504. The complete skill files take 1,461, 923 and 883 tokens. The largest
level-two reference section takes 1,305. Run `just context` to check them.
These measurements exclude host instructions and tool output.

[One hundred paired questions](plugins/kernel-development-skills/evals/efficiency/README.md)
ran in Claude Code 2.1.358 with Sonnet 5.6, once per arm. Twelve prompts also
appeared in two development pilots. The second pilot and the full run used
the shorter-answer guidance. See the [aggregate results](research/2026-12-efficiency.json)
for exact counts, observed cache usage, version fingerprints and failed checks.

| Grader passes | Baseline | Candidate |
| --- | ---: | ---: |
| Lookup and routine diagnostics | 39/40 | 38/40 |
| Implementation | 13/15 | 14/15 |
| Complex investigation | 13/15 | 12/15 |
| Unrelated requests | 18/20 | 19/20 |
| Resuming work | 6/10 | 6/10 |
| All | 89/100 | 89/100 |

The two arms disagreed on 12 outcomes, six in each direction. Estimated
model cost per successful task rose from $0.0385 to $0.0444, counting
unsuccessful attempts and excluding grader fees. The whole experiment
including grading was $7.79 at list prices. Subscription usage varies.

Median cost for lookup and routine work rose 4.7%, under the 15% limit.
The 90th percentile rose 23.1%, under the 30% limit. No subagents ran.
A skipped skill can reduce apparent overhead. The 38 missed activations
include all 20 lookup questions, which passed, seven routine diagnoses,
six implementation tasks, four handoffs and one complex case. Keep this
result intact. Investigate appropriate routing on fresh prompts before
changing any criterion. Neither a cost saving nor a quality gain is established.

## Checks and open issues

- The separate trigger suite passed 90/90 trials with skill-specific checks
  on all positives. Three sign-off checks passed. A separate behavior
  scenario scored 0.80 in both arms. The integration set passed 8 of 13
  assertions. Investigate board identity, authorization, baseline controls,
  invalid inputs and backport stress coverage. Graders sometimes missed
  evidence present in the answer, including the cold-boot comparison.
- The QEMU experiment reproduced the wrong fraction in three runs and
  returned the correct fraction in all three patched runs. Removing the
  test module produced INVALID. Physical UART timing remains unmeasured.
- Both Python 3.9 and 3.14 passed 111 tests. Ruff, plugin and marketplace
  validation, the eight version fields, Codex skill checks, GitHub dry run,
  three-skill discovery and isolated package validation passed. The optional
  Codex plugin validator was absent. Native installs are described in the
  [host matrix](adapters/major-agent-setup.md). A separate three-prompt
  Codex smoke test encountered a global kernel skill in the comparison
  environment. Exclude it from performance estimates.
- Before release, investigate the two completion regressions and routing
  misses, audit the live replies, validate on real macOS and WSL2 hosts,
  and independently curate and run the [blind patch cohort](plugins/kernel-development-skills/evals/review/README.md).
  The earlier exposed patches cannot support a blind claim. Keep deep
  review experimental. No public release or submission has been made.

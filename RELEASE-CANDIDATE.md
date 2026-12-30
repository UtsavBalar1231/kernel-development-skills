# Kernel Field Guide 1.0.0 candidate

30 December 2026 · Local validation on Linux · Publication on hold

The [follow-up experiments](research/2026-12-followup.md) checked all twelve
graded differences, tested two smaller variants and verified bounded output
on twelve QEMU boots. Both experimental variants remain outside the plugin.

## Release decision

Keep publication on hold. A [second paired run](research/2026-12-quality.json)
passed all four cost limits but missed eight tasks. Every candidate trial
must pass. Estimated spend includes failures and excludes judge fees.

| Second run | No plugin | With plugin |
| --- | ---: | ---: |
| Lookup and routine diagnostics | 36/40 | 37/40 |
| Implementation | 15/15 | 15/15 |
| Complex investigation | 14/15 | 11/15 |
| Unrelated requests | 19/20 | 19/20 |
| Resuming work | 9/10 | 10/10 |
| All | 93/100 | 92/100 |
| Total cost | $3.36 | $4.10 |
| Cost per successful task | $0.0362 | $0.0446 |

The candidate cost 22.0% more overall and 23.3% more per success. Routine
median and 90th percentile rose 8.4% and 38.0%. Each limit is 50%. No
subagents ran. Nineteen successful direct lookups were allowed. Seventeen
other routing checks failed. All four missed complex answers loaded the
development skill. Check experimental controls and authorization even
when routing succeeds.

This run used Sonnet for both answering and grading, one trial per arm,
on the same 100 development prompts. The earlier judge differed. Compare
arms within a run. Grading deserves independent review. For example, a
rejected web test answer described a browser workflow and a rejected
Kconfig answer covered both dependencies and output paths. Both failures
remain in the counts.

The full comparison preceded the final edits to experimental controls.
The subsequent targeted trials cannot establish a full-suite pass for
the current files. Rerun the unchanged suite on the frozen candidate
after resolving routing and auditing grader disagreements.

### Targeted checks on the current files

The eight misses ran twice each with the plugin and unchanged criteria
(`confirmfails`). Twelve of 16 passed. Warm-reset controls and Kconfig
diagnosis each missed once. The unrelated web prompt missed twice.

Four integration cases and the stale-DTB scenario each ran twice.
With automatic selection (`confirmint` and `confirmbeh`), 4/10 loaded
a skill and 4/10 passed every assertion. Prefixing the same requests with
“Use the [skill name] skill.” (`explicit10`) produced 10/10 activations
and 7/10 complete passes. Spend excluding grading was $0.50 and $0.62
respectively. This comparison has no no-plugin arm. The host scored the
skill invocation itself on the stale-DTB case in both sets.

Explicit selection still missed invalid sysfs inputs twice and temporary
RAM boot once. Keep automatic routing under test. For those two behaviors,
check actual instructions and expected outcomes on fresh scenarios before
adding more prompt text. The aggregate file records each follow-up
separately under its run name.

## Context budget

The three names and descriptions take 226 o200k_base tokens together, down
from 504. The complete skill files take 1,496, 983 and 1,025 tokens. The largest
level-two reference section takes 1,305. Run `just context` to check them.
These measurements exclude host instructions and tool output.

## Initial comparison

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

## Earlier checks and open issues

- The separate trigger suite passed 90/90 trials with skill-specific checks
  on all positives. Three sign-off checks passed. A separate behavior
  scenario scored 0.80 in both arms. The integration set passed 8 of 13
  assertions. Investigate board identity, authorization, baseline controls,
  invalid inputs and backport stress coverage. Graders sometimes missed
  evidence present in the answer, including the cold-boot comparison.
- The QEMU experiment reproduced the wrong fraction in three runs and
  returned the correct fraction in all three patched runs. Removing the
  test module produced INVALID. Physical UART timing remains unmeasured.
- Both Python 3.9 and 3.14 passed 113 tests on the updated evaluator. Ruff, plugin and marketplace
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

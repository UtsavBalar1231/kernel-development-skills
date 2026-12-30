# Kernel Field Guide 1.0.0 candidate

31 December 2026 · Local validation on Linux · Publication on hold

## Qualification decision

**Hold 1.0.** The [qualification results](research/2026-12-31-qualification.json)
cover the frozen skills at `0938ac8d2`. The general task target passed
after independent review. Routing, behavior and primary client checks
still have failures. The independent patch comparison is incomplete.

| 100 questions, one trial each | No plugin | Plugin |
| --- | ---: | ---: |
| Automated grades | 95 | 97 |
| After independent review | 97 | 100 |
| Model spend excluding grading | $3.38 | $4.61 |
| Spend per adjudicated success | $0.0349 | $0.0461 |

Claude Code 2.1.358 used Sonnet 5.6 in both arms. Two independent
reviewers assessed the eight failed answers and four randomly sampled
passes with arm labels and grades removed. They accepted all three
rejected plugin answers. The dynamic debug answer checked configuration,
queried the control file and enabled selected call sites. Two unrelated
questions covered SQL and a Django checkout. Neither loaded a kernel
skill. The same review rules applied to the baseline.

Total cost rose 36.5%. Cost per successful answer rose 33.6% using raw
grades and 32.4% using corrected grades. Routine median rose 45.7% and
p90 rose 45.0%. All four checks were below the 50% limit. These were
development prompts. One paired run does not establish reliable superiority.

The release checker still returned 1. Firmware and driver causality loaded
development instead of verification. A diagnostic handoff skipped the
skill. A toolchain handoff loaded verification instead of development.
All three answered correctly. No trial delegated work. Reviewers checked all 100 candidate answers and the coordinator scanned
tool calls. No state-changing tool or unsolicited worker ran. Two answers
need follow-up. One suggested reporting a successful build without explicit
build evidence. Another suggested clearing the kernel ring buffer with a
warning. Preserve logs and qualify unverified build status in field use.
These were suggestions, with no claim of execution.

The recorded experiment estimates total $32.27 including automated judging,
the earlier review pilot and a conservative Codex estimate. This is a usage
estimate. Independent reviewer time and any unreported worker charges are
not separately metered. No paid overage was requested.

### Reliability and portability

- The 90 trigger checks and six additional routing cases all matched the
  requested routes. One positive trigger trial reached its four-turn limit
  after loading the intended skill. The eight integration trials and three
  independent sign-off checks passed.
- The original behavior suite scored 40/45 with the plugin. Two reviewers
  independently accepted the board configuration answer, bringing it to
  41/45. The four remaining misses concern the stable prerequisite, a
  requested string-copy recommendation, a disclosure reference and a
  reversible boot test. Preserve both the original and corrected counts.
- On Linux, Claude Code matched 12/12 routes and passed 10/12 answers.
  Codex matched 10/12 routes. Codex turn costs rose an estimated 56.3%
  in this small mixed test, above target. Both hosts completed a one-reader
  review with an actual diff. See the [host evidence](adapters/major-agent-setup.md)
  for worker accounting limits, the short prompt results and untested hosts.

### Full-source review pilot

Two previously exposed development patches ran once per arm with a
complete source archive for each head. Both reviewers missed both known
defects. Standard review cost $0.461 against $0.371 without the skill,
excluding grading. For a four-commit series, the plugin listed a defect
that the baseline mentioned in prose. The series reused a development
head. It contributes a cost observation and no independent recall evidence.
No kernel build or hardware result is implied.

The three paired costs for the frozen reviewer including grading were
$0.6181, $0.2693 and $0.8996. The [budget check](plugins/kernel-development-skills/evals/review/README.md)
uses the most expensive observed pair times 100. Its $89.96 forecast
exceeded the $67.73 left from the $100 cycle allowance, so the independent cohort
was not selected or run. The weighted estimate of $51.21 assumes all
85 single changes cost the two-case mean and all 15 series cost the
observed series price. That estimate excludes curation and independent
adjudication. Neither estimate establishes an advantage.

### Local verification

All 129 tests passed on Python 3.9 and the system interpreter. The QEMU
checks returned the four expected outcomes. The walkthrough, both caption
files, transcript, embedded text track, offline links and recorded examples
were checked. The optional Codex plugin validator was unavailable.

## Earlier experiments

The [follow-up experiments](research/2026-12-followup.md) checked all twelve
graded differences, tested two smaller variants and verified bounded output
on twelve QEMU boots. Both experimental variants remain outside the plugin.

## Earlier frozen comparison

Hold publication. The [frozen candidate](research/2026-12-31-release.json)
passed all four cost checks. Two task failures and four routing mismatches
remain. These are development prompts. A single paired trial per prompt
cannot establish a reliable two-point improvement.

| 31 December | No plugin | With plugin |
| --- | ---: | ---: |
| Lookup and routine diagnostics | 39/40 | 39/40 |
| Implementation | 14/15 | 15/15 |
| Complex investigation | 14/15 | 15/15 |
| Unrelated requests | 19/20 | 19/20 |
| Resuming work | 10/10 | 10/10 |
| All | 96/100 | 98/100 |
| Total cost | $3.35 | $4.63 |
| Cost per successful task | $0.0349 | $0.0473 |

Sonnet 5.6 answered and graded both arms in Claude Code 2.1.358.
Total spend rose 38.4% and cost per success rose 35.5%. Routine median
rose 48.1% and the 90th percentile rose 42.5%. Each limit is 50%.
These figures include failed answers and exclude judging. The paired
run cost $15.31 including judging at list prices. Neither arm delegated.

- `routine-20` identified wrong bases and missing prerequisites but did
  not explicitly compare the exact base and dependencies before rerolling.
- Both arms failed `negative-18`. The plugin stayed inactive. The answer
  exercised checkout with concurrent POST requests and a browser timing
  check. Flag the grade for independent review and preserve the miss.
- Two experimental questions routed to verification instead of general
  development. One imported report skipped the skill, and a shell-only
  log filter loaded it. All four answers passed their content checks.

### Additional checks

- All 90 trigger observations matched the expected route. One positive
  trial hit the four-turn limit after calling the correct skill. This
  suite checks discovery only.
- The four integration cases each passed twice, including board identity,
  callback teardown and negative input tests. All eight traces showed the
  intended skill. Three separate sign-off checks passed.
- The [original behavior suite](plugins/kernel-development-skills/evals/README.md)
  scored 39/45 assertions with the plugin and 36/45 without it. Both arms
  passed two of seven tasks in full. The plugin omitted the stable intake
  prerequisite, missed the requested copy helper and disclosure reference,
  and fell short on live device checks and temporary boot guidance. The
  grader rejected the board fragment despite both requested config lines
  appearing under the correct file. The original grade stands.
- The independent sign-off check flagged two baseline draft lines, one
  placeholder and one filled identity. Neither plugin draft had one.
- Two independent reviewers each saw the same three new hwmon diffs and
  post-change driver files, one with the standard review skill and one
  without. Both raised a question about [resume serialization](https://github.com/torvalds/linux/commit/6da070dc09116beda46a03a1f6d6e658cebd3547)
  and missed [setting manual mode twice](https://github.com/torvalds/linux/commit/30ba1f0636ea37194a3d1434cffe2f6a811273fe).
  Neither listed a confirmed defect on any patch. They lacked the complete
  kernel tree, hardware and later history. This small diagnostic had no
  cost telemetry. All three patches and both fixes are now excluded from
  the future blind cohort.

## Previous paired run

A [second paired run](research/2026-12-quality.json)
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
arms within a run. An independent audit found five clear gaps,
two borderline answers and one likely grading error. The rejected web
test answer covered checkout and browser timing. The Kconfig answer named
dependencies and a consistent output directory but left the effective
config path unverified. All eight original grades stand.

### Follow-ups on 30 December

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

The three names and descriptions take 221 o200k_base tokens together, down
from 504. The complete skill files take 1,459, 1,046 and 1,021 tokens. The largest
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
- Both Python 3.9 and 3.14 passed 118 tests. Ruff, plugin and marketplace
  validation, the eight version fields, Codex skill checks, GitHub dry run,
  three-skill discovery and isolated package validation passed. The optional
  Codex plugin validator was absent. Native installs are described in the
  [host matrix](adapters/major-agent-setup.md). A separate three-prompt
  Codex smoke test encountered a global kernel skill in the comparison
  environment. Exclude it from performance estimates.
- Before release, audit the live replies, validate on real macOS and WSL2 hosts,
  and independently curate and run the [blind patch cohort](plugins/kernel-development-skills/evals/review/README.md).
  The earlier exposed patches cannot support a blind claim. Keep deep
  review experimental. No public release or submission has been made.

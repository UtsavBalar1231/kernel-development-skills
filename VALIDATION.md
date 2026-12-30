# Kernel Field Guide 1.0.0 validation

31 December 2026 · Local validation on Linux

Patch review and fix verification are experimental in 1.0.0. Check the
loaded skill and its evidence before acting on a recommendation.

## What was tested

The [qualification results](research/2026-12-31-qualification.json)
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
All three answered correctly. No trial delegated work. Reviewers checked all 100 answers with the plugin and scanned tool calls. No state-changing tool or unsolicited worker ran. Two answers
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

All 129 pre-release tests passed on Python 3.9 and the system interpreter. The QEMU
checks returned the four expected outcomes. The walkthrough, both caption
files, transcript, embedded text track, offline links and recorded examples
were checked. The optional Codex plugin validator was unavailable.

## Final release checks

After the paired run, the release review tightened proof argument validation
and corrected guidance on mail delivery, private recipients and suspend tests.
The paired results above predate those edits. The skill entry points and
descriptions did not change. All 130 tests passed on Python 3.9 and 3.14.
The four QEMU verdicts remained unchanged.

## Earlier measurements

The [initial comparison](research/2026-12-efficiency.json) scored 89/100 in
each arm. The [next run](research/2026-12-quality.json) scored 92/100 with
the plugin and 93/100 without. A [later run](research/2026-12-31-release.json)
scored 98/100 and 96/100. The judge changed after the first run and the
development prompts informed edits. Compare arms within each run.
See the [follow-up experiments](research/2026-12-followup.md) for the
QEMU method, output sizes and earlier variations.

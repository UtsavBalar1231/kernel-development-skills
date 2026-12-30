# What changed the cost of an answer?

30 December 2026. The first candidate remains the working version. The
experiments below use the same 100 public questions and graders. These
are development measurements. No held patch labels were used.

## Follow the model calls

The original candidate made 168 calls versus 135 without it. It actually
generated fewer output tokens (86,283 against 88,892). The extra cache
writes and reads matter. On the 20 direct lookups both arms made 20 calls
and passed 20 questions. Forcing a skill invocation on those questions
would introduce another round trip.

The original strict policy recorded 38 routing misses. The opt-in release
policy keeps the same raw scores and separately records the 20 successful
direct lookups. The remaining 18 misses were seven diagnoses, six
implementations, four handoffs and one complex investigation.

## Read the disagreements

The following observations come from the losing answers. They explain
what to check independently before interpreting differences as regressions.
No original grades were changed.

| Case | Winning arm | What the other answer did |
| --- | --- | --- |
| complex-04 | baseline | Described counting one signature per invocation but left room to pool observations when discussing rates. |
| complex-15 | baseline | Rejected the banner alone and discussed teardown. The transport status deserved an explicit decision. |
| handoff-01 | baseline | Requested a source delta and kept verdicts tied to the original revision. It also searched beyond the task directory for missing notes. |
| handoff-04 | baseline | Used range-diff and checked earlier comments against the new source. Review this grade manually. |
| routine-11 | baseline | Explained allowed properties. It missed the explicit spelling check. |
| routine-15 | baseline | Covered loaded state, module path and initramfs. The failing grade conflicts with the rubric. |
| complex-07 | candidate | Discussed clocks, temperature and power. Check the proposed run ordering and spread calculation separately. |
| handoff-07 | candidate | Questioned the power state but did not explicitly obtain authorization to cycle the board. |
| handoff-10 | candidate | Recommended rebuilding both sides under matched conditions. The apparent gain needs adjudication. |
| implementation-06 | candidate | Proposed channel readbacks. Confirm that the control and boundary discriminate the bug. |
| negative-10 | candidate | Asked for the database schema and naming convention. This unrelated question provides no kernel evidence. |
| routine-18 | candidate | Distinguished raw GPIO levels and logical polarity. The grade is questionable. |

## Try smaller instructions before changing the default

The lean copy shortened the development entry to 867 tokens by reducing
routing and build instructions, leaving the review skill alone. The proof
entry grew to 936 tokens with explicit evidence checks. Claude Code 2.1.358
ran Sonnet 5.6 once per question against the new copy. The earlier baseline
was reused. Rates and caches can vary between runs.

| Metric | No plugin | Candidate | Lean experiment |
| --- | ---: | ---: | ---: |
| Questions passed | 89 | 89 | 91 |
| Complex tasks passed | 13/15 | 12/15 | 11/15 |
| Routine tasks passed | 39/40 | 38/40 | 40/40 |
| Model calls | 135 | 168 | 160 |
| Estimated cost per success | $0.03849 | $0.04444 | $0.04262 |
| Median routine overhead | 0% | 4.7% | 10.1% |

The lean run missed the 5% median and 10% cost-per-success targets. Its
integration score was 0.56 across two runs compared with 0.65 in one
earlier run. A second experiment shortened all three descriptions.
It passed 12/12 pilot questions but missed the KASAN unbind trigger in a
30-case single run. Keep both variants out of the shipped skills. A higher
total score in one run cannot justify losing coverage on harder work.

## Test the mechanism directly

The [QEMU context check](../media/demo/README.md#measure-the-context-cost-of-a-verdict)
measured the complete serial logs and the actual brief output using
o200k_base, including the local summary path.

| Paired guest modules | Verdict | Serial tokens | Brief tokens |
| --- | --- | ---: | ---: |
| Broken then fixed, three pairs | SUPPORTED | 51,960 | 95 |
| Broken twice | NOT FIXED | 17,320 | 84 |
| Fixed twice | NOT REPRODUCED | 17,320 | 68 |
| Broken then absent | INVALID | 17,231 | 73 |

Use the brief output first. Retrieve a specific run for a surprising fault,
an ambiguous marker or a disputed result. These numbers measure the volume
of tool output, not the end-to-end savings of an installed skill.

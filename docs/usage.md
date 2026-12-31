# Usage and cost

[Getting started](index.md) · [Cost](#what-100-questions-cost) · [Context](#discovery-and-activation) · [GitHub](https://github.com/UtsavBalar1231/kernel-development-skills)

Start with one reviewer. A lookup may need just a few lines of source. For a
second opinion, name the question you want another reader to check.

## Ask for the smallest useful check

**Lookup.** “Find where this symbol is defined and show the dependencies. Stop
there.” Use a narrow search for the relevant configuration or API. No build or
delegation is needed.

**Standard review.** “Review this commit for bugs. Keep it to one reviewer and
show the deciding lines.” This is the default. Ask for the full record of
dismissed concerns only when you need it.

**Deep review.** “Check whether the interrupt handler can still run after
teardown. Use two independent readers at most.” Give each reader a distinct
question. A host without delegation can check each path in turn, but a
self-check does not establish independent agreement.

**Series review.** Name the range and what you need checked at each revision. If
the budget covers only part, require the reviewer to identify uncovered commits.
One reviewer can follow dependencies across the series.

Set hard spending and tool limits in your host, if supported.

## What 100 questions cost

We asked Sonnet 5.6 the same 100 questions with and without the plugin in Claude
Code 2.1.358. Estimated spend rose 36.5% with the plugin. No session used a
second agent.

Estimated model charges, excluding grading

| Scope                                 | Without   | With skills |
|---------------------------------------|-----------|-------------|
| 40 routine questions, median          | $0.03131 | $0.04562   |
| 40 routine questions, 90th percentile | $0.03657 | $0.05302   |
| All 100 questions, total              | $3.38    | $4.61      |

Automated grading accepted 97 answers with the plugin and 95 without. Two
independent reviewers checked all rejected answers and four sampled passes. The
revised scores were 100 with the plugin and 97 without. In three cases, the host
skipped the expected skill or chose a different one.

Each question ran once per setup. This test cannot establish a consistent
quality gain or predict the cost of reviewing a large series. For a board test,
ask the agent to identify the running build, control and recovery steps before
you authorize any changes.

### What to keep out of the conversation

Start with the first error, the relevant source lines and the command that
produced the error. Keep full build logs local. If the first error is a
consequence of an earlier failure, work backwards from it.

## Why review starts with one reader

An early multi-reader version listed three more known bugs than the baseline in
one run. It cost about five times as much per patch.

Second Sonnet run, 28 mainline commits, 24 known bugs

| Setup              | Mean cost | Mean time | Bugs listed |
|--------------------|-----------|-----------|-------------|
| No plugin          | $0.22    | 49 s      | 14          |
| Version 0.4.4      | $0.25    | 51 s      | 14          |
| Early multi-reader | $1.17    | 120 s     | 17          |

Costs are model estimates in US dollars, excluding the grader. Subscription
accounting varies by provider. The grader scored the final findings. On the held
subset the same run found 11 of 13 bugs against 9 without the plugin. In the
first run the multi-reader procedure found 9 against 10.

The author had seen the known defects. Treat this comparison as exploratory. The
standard reviewer in 1.0.0 missed both known defects in a separate two-patch
pilot. The planned independent 100-patch comparison remains incomplete.

Of the 13 development cases in the second multi-reader run, 12 used delegation.
The agent started 43 assistants in total. Shell commands accounted for roughly
89% of the recorded tool-result characters. This is one reason to extract the
first useful diagnostic and retain the full log locally.

[Review benchmark and
attribution](https://github.com/UtsavBalar1231/kernel-development-skills/tree/main/plugins/kernel-development-skills/evals/review)

## Discovery and activation

Hosts that support progressive loading can list skill names and descriptions
before opening a skill. Activation brings in its instructions. References,
source reads, helper output and follow-up messages add to the working context.

Estimated token counts for 1.0.0 using o200k_base

| Text measured        | Earlier | 1.0   | Limit |
|----------------------|---------|-------|-------|
| Discovery, all three | 504     | 221   | 300   |
| Development          | 3,884   | 1,459 | 1,500 |
| Review               | 1,947   | 1,046 | 1,200 |
| Verification         | 1,921   | 1,021 | 1,100 |

Discovery counts only names and descriptions, including their field labels. Each
complete skill file already includes its metadata. Run
`node tools/check-context.cjs` in the repository with `tiktoken@1.0.22`
installed under `tools/` to repeat the measurement. A different tokenizer, a
host that loads entire directories or an attached tool catalog changes what
reaches the model.

Use `--brief` on the triage, API, series and proof helpers for short output.
Inspect omitted details when they could change the decision. Keep full logs
outside the conversation until needed.

## Measure a task you do often

1.  Pick a familiar change. Write down what a correct answer must contain before
    testing.
2.  Run the same request in fresh sessions with and without the skill. Keep the
    model, reasoning effort, repository revision, tool access and time limit
    fixed.
3.  Use your host's usage report. Include child sessions and retries once.
    Separate cache reads, cache writes and output where available. Mark missing
    counters as unknown.
4.  Compare correct outcomes first. Divide the total spend, including failed
    attempts, by the number of successful tasks. With no successes, report the
    failures and total spend.

The skills have no telemetry. Your host may process prompts and tool output
remotely. Keep raw traces private and remove sensitive values before sharing
results.

[Return to the patch review example](index.md#the-tip-builds-does-every-commit)

# Usage and cost

[Getting started](index.md) · [Features](features.md) · [Limit context](#keep-logs-local) · [Check cost](#check-session-cost) · [GitHub](https://github.com/UtsavBalar1231/kernel-development-skills)

Kernel Field Guide v1.0.0 starts a review with one reader. Ask for a second
opinion when you have a specific concern to check.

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

## Keep logs local

For a build failure, give the agent the command, the first error and a few
lines of context. Keep the full log available for follow-up. Remove secrets
and private identifiers before sharing output.

The triage, API, series and proof helpers accept `--brief`. Use it for a
short summary, then inspect the relevant findings or run logs before
drawing a conclusion.

## Check session cost

Use your client's usage report. Include retries and any child sessions
that the total excludes. A short reply can still involve many source
reads or tool calls.

To limit work up front, name the files to inspect and where to stop.

> Check only the driver and its Kconfig entry. Show the first unmet
> dependency, then stop. Don't build or start another reader.

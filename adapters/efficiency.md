# Keeping kernel work within budget

Start with the model already selected in your editor. The skills neither
switch providers nor configure reasoning effort. A larger context window
still costs tokens to fill. A second reader gets a context of its own.

## Ask for the smallest useful check

| Question | Where to start | When to expand |
| --- | --- | --- |
| Why did a symbol vanish? | Its Kconfig definition, dependencies and effective configuration | Follow the build wrapper only if those disagree with the requested value |
| Will this driver build? | Target object, configuration and first compiler error | Check other configurations affected by the same guards |
| Is this change safe? | One reviewer, the changed path and relevant callers | Ask for an independent check if a consequential claim remains disputed |
| Did this fix the hang? | One matched before/after experiment with a reached marker | Repeat when the failure is intermittent, keeping the planned sample fixed |

Try a request such as “Check only why this symbol is off in the final
configuration. Show the first unmet dependency and the deciding lines.”
For a cross-subsystem race, ask for the interleaving and an independent
attempt to disprove it. Shortening the final answer alone won't cut the
cost of all the preceding searches.

Install only the skills you use. Choose one installation method per host.
Leave [specialist profiles](roles.md) out of routine sessions. Use
`--brief` on the triage, API, series and proof helpers to see the next
decision before reading the full output. Inspect any omitted findings
before declaring a review complete. Keep logs local and quote only relevant
lines. Reuse old evidence only after checking the revision, working changes,
configuration, tools and target identity.

## Model experiments

These are candidates for local comparison as of December 2026. Availability,
effort controls and billing depend on the client and plan. No kernel-specific
ranking has been established.

| Provider | Focused extraction | Routine engineering | Hard investigation |
| --- | --- | --- | --- |
| [OpenAI](https://developers.openai.com/api/docs/guides/model-selection) | GPT-6 Luna | GPT-6.2 Sol, medium | GPT-6.3 Astra |
| [Anthropic](https://platform.claude.com/docs/en/build-with-claude/effort) | Sonnet 5.6, low | Sonnet 5.6, medium | Opus 5.6 |
| Google | [Gemini Helium](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/) | Helium or Neon | [Gemini 4 Neon](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/) |

Try a smaller model on a repeatable extraction task with a known answer.
For review, compare both missed defects and unsupported findings. Keep the
model fixed when comparing skill revisions. Change one variable at a time.

## Measure the whole job

Use fresh isolated homes, the same task, tree, model, effort, tools and
permissions. Compare installed and uninstalled runs. Include a task that
should never trigger the skill. Record actual skill reads, repeated tool
output, child runs and retries. Track elapsed time and separate input,
cache writes, cache reads and output when exposed. Record reasoning separately
without adding it twice if the host includes it in output. Count aggregate
session totals once even when multiple events repeat them.

Divide total usage across **all attempts** by successful tasks. With no
successes, report failure. Keep warm and cold measurements separate.
Missing counters are unknown. Model prices and subscription credits may
differ, as [Claude Code's usage guide](https://code.claude.com/docs/en/costs)
explains. File token counts estimate potential context. See
the [evaluation instructions](../plugins/kernel-development-skills/evals/README.md)
for the reproducible checks. The plugin collects no usage telemetry.

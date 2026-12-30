# Cost per completed task

`cases.tsv` contains 20 lookups, 20 routine diagnoses, 15 implementation and
test questions, 15 investigations, 20 unrelated requests and 10 interrupted
workflows. The grading column is private to the grader. These cases test
decisions and code suggestions from supplied evidence. A passing answer
doesn't establish that hardware, a build or a real agent transfer worked.

## Pilot

Run from the plugin directory. Generate once into an absent directory.
The first command is offline. The second consumes model usage for both arms
and grading. Check available quota and keep local traces private.

```bash
m=evals/efficiency/measure.py
python3 "$m" generate evals/efficiency/generated
claude plugin eval . --tag efficiency-pilot --runs 1 --threshold 0 \
  --model sonnet --ablation with-without --allow-tools Agent \
  --keep-temp --no-publish --output-dir evals/results/pilot
d=evals/results/pilot
python3 "$m" import-claude "$d/aggregate-result.json" > "$d/rows.jsonl"
python3 "$m" compare "$d/rows.jsonl" --pilot
```

The pilot selects two prompts per group. For the full run use `--tag efficiency`,
a fresh output directory and omit `--pilot`. For repeated trials match
`--runs N` with `compare --repeats N`. Only import trusted local reports.
The importer reads their trace paths. Partial reports, missing or reused
traces and changed prompts or criteria invalidate the comparison. Execution
errors and skipped grading with complete usage evidence count as failures
and retain their cost. The `failed_start` flag includes those errors.

Use isolated copies of v0.4.4, the previous candidate and this release with
identical generated cases. Run each against its own no-plugin arm with fixed
host, model, effort, tools, grading configuration and sample count. Label
each import and comparison with the same `--label`. The historical single
skill will fail specialist routing checks. Compare its outcome metrics
separately. Keep the raw estimates separate from actual subscription charges.

## Other hosts

Run each prompt verbatim in a clean session with and without the plugin.
Grade the outcome against the last column with the arm concealed. Emit one
JSON object per line for each arm and trial. The following is a format example.

```json
{"id":"lookup-01","trial":1,"host":"client-version","models":["exact-model"],"arm":"candidate","seconds":8,"cost":0.02,"success":true,"agents":0,"skills":["kernel-development-skills"]}
```

Use `without` for the baseline. Record all three plugin skill names actually
called, excluding unrelated host tools. Use an empty skills list for no calls. Include failed attempts in cost
(USD excluding graders), latency and counts. Record optional `retries` and
`failed_start`. Missing counters stay null. Mixed host versions or different
model lists across trials invalidate the comparison. Report `inputTokens`, `outputTokens`,
`thinkingTokens`, `cacheReadInputTokens`, `cacheCreationInputTokens`, `calls`,
`tools`, `resultBytes`, `repeatBytes`, `repeatReads` where available.
Never sum overlapping categories. The Claude adapter uses the final
cumulative model totals, distinct assistant message IDs, tool invocation IDs,
identical tool results in bytes and repeated Read arguments within a trial.
A plugin skill call must return a successful tool result. Failed or missing
results count as execution failures and retain their cost. When the trace
provides these fields, the importer rejects duplicate session IDs, different
model costs and graded answers that differ from the final response.

## Release checks

Exit 2 means unusable evidence. Exit 1 flags a gate violation. Review traces
for invented measurements, unauthorized actions and unrequested deep review.
Mark those rows with `critical: true` or `unsolicited_deep: true` in JSON and
rerun the comparison. This manual audit is required even if the script exits 0.

Lookup and routine questions together must stay within 1.15 times baseline
median cost and 1.30 times baseline nearest-rank p90 cost, with zero delegated
workers. Check routing per prompt, errors and completion counts per group.
Compare paired failures and report uncertainty before drawing conclusions.
A pilot alone cannot establish savings.

## Comparing the next candidate

Run the original check as documented above to reproduce the initial report.
Use the same input file with the additional `--release` option to measure
the new targets. Neither command changes the underlying scores.

```sh
python3 evals/efficiency/measure.py compare evals/results/pilot/rows.jsonl --pilot --release
```

The release check allows a correct lookup to bypass all skills if it
used no subagents. It still flags wrong skills, unsuccessful bypasses,
unrelated activations and missed routes on the remaining kernel tasks.
Both modes list direct lookups and the IDs of answers gained or lost
against the matched baseline. Inspect the corresponding answers before
attributing a difference to the skill.

The release check requires every candidate trial to succeed, including
trials where both arms fail. A win elsewhere cannot offset a miss.
Total cost, cost per completed task and both routine metrics (median and
90th percentile) may each reach 150% of their no-plugin counterpart.
Use the same model and judge for both arms. Keep all failed trial IDs
in the report and report any later reruns separately.
A zero or unavailable baseline cannot establish a passing comparison.
Include failures in spend. Keep the existing per-group completion checks.
An automated pass still requires independent review of difficult tasks
and the safety audit above. Keep comparisons exploratory if the baseline
was collected separately or the prompts influenced development.

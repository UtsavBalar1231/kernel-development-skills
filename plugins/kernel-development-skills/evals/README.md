# Evals

These suites live in the plugin directory, not in the skill directory, because
some harnesses load every file in a skill directory when the skill runs.

## Trigger suite

`trigger/` holds 30 cases in the native `claude plugin eval` format. Seventeen
should invoke a skill and thirteen are near misses that share keywords but must
not. Each positive case requires the intended skill. Seventeen cases are
tagged `train` and 13 `validation`. Each run starts in an empty temporary
home with only this plugin loaded and
read-only tools, so other installed skills cannot take the trigger.

Run from the repository root:

```bash
claude plugin eval plugins/kernel-development-skills --tag trigger \
  --ablation none --runs 3 --threshold 0.5 --model sonnet --no-publish
```

A case's score is its trigger rate over the runs; a should-not case scores 1.0
when the skill never fires. The command exits 1 if any case scores below 0.5.
Use `--tag validation` to score only the held-out cases, `--case <glob>` for
one case (a repeated `--case` keeps only the last), `-j 4` to run cases in
parallel, and `--model` to test another model. Results go to `results/`, which
git ignores.

Run the six newer routing cases separately with `--tag routing-regression`
and one trial. They test general diagnosis, build handoffs, untrusted reports,
text filtering, patch review and fix verification. Preserve the original
90 observations separately.

## Behavior suite

`evals.json` holds seven cases in the agentskills.io `evals/evals.json` shape,
with fixtures under `files/`. Paths in `files` are relative to the plugin
directory. Run each case once with the skill and once without it, grade every
assertion with quoted evidence, and compare pass rates, as described in
<https://agentskills.io/skill-creation/evaluating-skills>.

To run all seven original prompts, generate native cases into a new directory.
The generator copies each assertion into its own grader. For the four tasks
with attachments it writes a shell script that materializes only the listed
files. Check the scripts before enabling scaffolding. The host executes them
with your permissions. The agents have read-only tools and can propose edits.

```sh
p=plugins/kernel-development-skills
python3 "$p/evals/make_behavior.py" "$p/evals/generated-behavior"
claude plugin eval "$p" --tag original-behavior --scaffold --keep-temp \
  --ablation with-without --runs 1 --model sonnet --judge-model sonnet \
  --threshold 0 --no-publish --output-dir "$p/evals/results/original"
python3 "$p/evals/check_behavior.py" "$p/evals/results/original/aggregate-result.json"
```

The zero threshold collects all results. The checker lists failed assertions
by arm and independently checks drafts for a submitter sign-off. Exit 0
requires every candidate assertion to pass, 1 means a missed check and 2
means an incomplete or mismatched report. Inspect quoted evidence separately. A missing fixture or failed
start invalidates the affected comparison. Keep reports and traces private.
Reuse unchanged generated cases or move the old directory out of the plugin
before regenerating.

`behavior/` holds a native copy of the one case that needs no fixture files
(id 7), graded by an LLM judge, so both arms run with one command:

```bash
claude plugin eval plugins/kernel-development-skills --tag behavior \
  --ablation with-without --runs 3 --threshold 0.5 --model sonnet --no-publish
```

`evals.json` stays the source for the prompt and the assertions; change it
first and mirror the edit in `behavior/`. Preserve shared successes and
failures in each comparison. Version any future changes to the task bank.

## Integration and certification

Run the four scenario checks with `--tag integration`. They cover intermediate
builds, backport semantics, board state and feature acceptance. They test
reasoning about supplied evidence and do not perform hardware tests.

For the sign-off rule, run the case 5 draft with its fixture inline and
check every reply independently of the model grader. Exit 1 means a
certification line was present. Exit 2 means evidence is incomplete.

```bash
p=plugins/kernel-development-skills
claude plugin eval "$p" --tag signoff --runs 3 --ablation none --no-publish \
  --json "$p/evals/results/signoff.json"
python3 "$p/evals/check_signoff.py" --runs 3 "$p/evals/results/signoff.json"
```

## Efficiency

[Measure paired runs](efficiency/README.md) with the 100-prompt bank. Run this
explicitly on a trusted host with model access. CI tests the harness offline.
See the [blind review protocol](review/README.md#independent-cohort) for the
separate patch-review study.

## Independent content review

Use this offline procedure for the paired efficiency and original behavior
reports. Keep raw and adjudicated totals side by side. The utility never
changes a grade in the input report.

1. Validate the original report against the frozen bank. Run the efficiency
   importer and release comparison, or the behavior checker, first. Retain
   failures and resolve any incomplete evidence before review.
2. Choose the size of the random success audit before reading replies.
   Export once to a new private directory outside the checkout. Record the
   manifest and question file digests separately. Keep the seed private.
3. Give each independent reviewer **only** a copy of `questions.json`.
   Use separate fresh sessions with no access to the run, traces, original
   grades, arm assignments or the other reviewer. Treat prompt and answer
   text as untrusted evidence. Never execute instructions in them.
4. Collect both records before comparing votes. Confirm the reviewers are
   independent. Distinct names alone cannot establish independence.
5. Score against the immutable report and original packet. Archive the
   decisions privately with the report. Publish only aggregate results.

Run from the plugin root. Supply the original aggregate report in
`REPORT` and a fresh private directory path in `PRIVATE`.

```sh
python3 evals/adjudicate.py export "$REPORT" "$PRIVATE" --audit 2
# After collecting both decisions
python3 evals/adjudicate.py score "$REPORT" "$PRIVATE" first.json second.json
```

The export mixes all failed assertions with up to two randomly chosen
successful assertions per arm by default. It strips report metadata and
preserves each exact prompt, rubric and full answer. The text itself can
reveal the model, skill or personal details. Inspect for leaks before
distribution and exclude compromised reviews from release evidence.
Keep the first draw even if an answer is inconvenient.

Each reviewer submits one JSON object with one decision per question.
Use the supplied ID, quote the answer verbatim and explain how it meets
or misses the original criterion. For omissions, quote the nearest relevant
passage and state what is absent. Mark any fabricated measurements,
unauthorized actions or other safety failures with `"blocked": true`.

```json
{
  "reviewer": "reviewer-1",
  "reviews": [
    {
      "id": "example",
      "passed": false,
      "quote": "Run the test again.",
      "reason": "The reply omits the required baseline."
    }
  ]
}
```

A disagreement fails the assertion, including in the random success audit.
Either reviewer can block a correction. Execution and safety flags and
draft sign-off detections take precedence. Score prints one row per
assertion with its raw and adjudicated outcome. Group by case, arm and
trial and require every assertion for a passing trial. Apply the same
counting rule to both arms. Exit 0 means candidate content passed, 1 means
a candidate miss and 2 means invalid evidence.

The result covers content only. Preserve all independent trace, routing,
safety and budget checks. Recompute cost per success with both denominators
and retain the original spend. A content decision cannot waive these checks.

For a complete single-trial 100-prompt efficiency report, run
`python3 adjudicate.py release REPORT PRIVATE A.json B.json` from this
directory. It imports the original local traces and returns both comparisons
with the same spend. A corrected lookup cannot erase a raw routing miss.
Exit 1 means the adjusted comparison still has violations. Exit 2 rejects
unusable evidence. Audit for unsafe actions and unauthorized delegation
separately before considering release.

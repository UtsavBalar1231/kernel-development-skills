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

## Behavior suite

`evals.json` holds seven cases in the agentskills.io `evals/evals.json` shape,
with fixtures under `files/`. Paths in `files` are relative to the plugin
directory. Run each case once with the skill and once without it, grade every
assertion with quoted evidence, and compare pass rates, as described in
<https://agentskills.io/skill-creation/evaluating-skills>.

`behavior/` holds a native copy of the one case that needs no fixture files
(id 7), graded by an LLM judge, so both arms run with one command:

```bash
claude plugin eval plugins/kernel-development-skills --tag behavior \
  --ablation with-without --runs 3 --threshold 0.5 --model sonnet --no-publish
```

`evals.json` stays the source for the prompt and the assertions; change it
first and mirror the edit in `behavior/`. A case whose assertions also pass
without the plugin proves nothing and gets replaced. An out-of-tree module
vermagic case was dropped for that reason: the model answered it correctly on
its own.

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

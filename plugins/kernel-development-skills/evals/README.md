# Evals

These suites live in the plugin directory, not in the skill directory, because
some harnesses load every file in a skill directory when the skill runs.

## Trigger suite

`trigger/` holds 24 cases in the native `claude plugin eval` format. Thirteen
should invoke the skill and eleven are near misses that share keywords but
must not. Tags fix a 60/40 split: 14 cases are tagged `train` and 10
`validation`.
Each run starts in an empty temporary home with only this plugin loaded and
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

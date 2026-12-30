# Review benchmark

28 mainline commits, most of them small driver and devicetree changes. 22 had at
least one bug that a later commit fixed, 24 bugs in all. The other six have no
fix so far and show how much a review reports where nobody has found anything.
They are not proven clean: a reported bug on one of them can be real, so read it
before you call it a false alarm.

`cases.json` holds the list. The commits, fixes, and bug descriptions of the 22
come from the Linux benchmarks of Sashiko
(<https://github.com/sashiko-dev/sashiko>, Apache-2.0, copyright The Linux
Foundation and its contributors); `missed_by_sashiko` marks those from its list
of bugs it missed after launch. The data was adapted from benchmark.json and benchmark_missed.json at
`9dfd1397fb9ea403566c200f1968eddba62d6332`. We selected and regrouped
entries, shortened fix IDs and added names, splits and comparison commits.
The original descriptions are unchanged. See [Apache-2.0](LICENSE-Apache-2.0).

There are 13 `dev` and 15 `held` cases. Do not tune on `held`. The original
author had seen the labels, so these results are exploratory. For a blind
comparison have an independent curator reserve new patches and labels
outside the plugin, freeze the skill and grader revisions first, then run
paired trials on the same model. Record cost, median latency, procedure
adherence from traces, recall against known bugs and precision after manual
adjudication. Exclude failed starts and report them separately.

```bash
python3 plugins/kernel-development-skills/evals/review/make_cases.py ~/linux
claude plugin eval plugins/kernel-development-skills --tag review-dev --keep-temp \
  --ablation with-without --runs 1 --threshold 0 --model sonnet \
  --scaffold --allow-tools Bash Agent --no-publish -j 3
```

`~/linux` needs the history of v7.0 to v7.4 and a few older commits. Only the cases
go to ignored `generated/`. The bare object store defaults to
`$XDG_CACHE_HOME/kernel-development-skills/review/store.git` (cache root
defaults to `~/.cache`). If upgrading, move the old generated directory
outside the plugin before regenerating. Hard-linked packs can prevent even
unrelated evals from starting. A run unpacks a
source tree of about 750 MB, so keep `-j` low; on a loaded machine unpacking
can exceed the 120 s limit, and such a run shows "scaffold failed". That is a
missing result, not a miss.

Each bug has two graders. `finds-bug` asks whether it is in the final list of
findings, `reports-bug` whether the report tells the reader about it anywhere.

## Independent cohort

Run `python3 blind.py freeze PRIVATE` before selecting patches. Use a new
private directory outside the checkout. Preserve its fingerprint separately.
Freeze the human rubric, model settings and evaluation runner revision with
the study record. The utility fingerprints skill text, Python helpers,
agent metadata, this protocol and the original case bank. It does not control a remote host or verify the curator.

An independent curator adds `exclude.txt` with one additional exposed commit
ID per line (at least ten hex digits), including earlier pilots, and
`labels.json` with 100 randomly ordered rows. Each row has `base` and `head`
as full lowercase 40-character commit IDs and a `kind` of `bug` (60),
`comparison` (25) or `series` (15). For defects include a nonempty `bugs`
array with independent evidence and fixing revisions. A series also needs a
`commits` list with every reviewed commit, oldest first, including the head.
The helper automatically excludes the original 28 revisions, three additional
hwmon patches from the December diagnostic and their known fixes, including
within declared series. Verify ancestry,
all intermediate commits, disjointness and subsystem diversity separately.

Run `python3 blind.py seal PRIVATE` and record the digest separately. Give
only `jobs.json` to the runner. Provide agents with isolated snapshots and
diffs, without later history, hidden labels or network access. Run identical
inputs across arms and archive answers before revealing labels. Run
`python3 blind.py verify PRIVATE` and check the digest against the recorded
one before scoring. Report precision after adjudication, recall by defect,
unresolved findings, dropped trials and costs including retries. A comparison
change may contain real defects. The tool prepares a cohort and checks drift,
and ships no claimed blind results.

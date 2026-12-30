# Independent content review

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

# Checking integration

## Series

Read the cover letter and subjects once. Identify the intended merge tree,
prerequisites and cross-tree dependencies. Check that each helper gets a
user and that cleanup commits preserve behavior.

For every commit, check that its parent supplies the APIs, Kconfig symbols,
headers and bindings it uses. Check built-in versus module combinations.
In a trusted or isolated build environment, build each intermediate revision
in a disposable checkout with a separate output directory. Record the
effective config and changed objects. Build and test the combined result too.
A later fix leaves a broken bisection point. Report the first bad commit.

Reuse unchanged evidence only when its inputs, configuration and dependencies
still match. If the budget runs out, name the unchecked commits and tests.

## Rerolls

```bash
git range-diff <old-base>..<old-tip> <new-base>..<new-tip>
```

Match dropped, split and reordered patches by hand where pairing is
ambiguous. Check each previous objection against the new code. Mark it
resolved, open or obsolete with the deciding change. Inspect new paths
created by the fix and any changed base assumptions.

## Backports

Compare with the original fix and its parent. Look for missing prerequisites,
different helper semantics, configuration changes and teardown ordering.
Check callers in the destination and run the reproducer there. A clean
cherry-pick alone tells you nothing about behavior.

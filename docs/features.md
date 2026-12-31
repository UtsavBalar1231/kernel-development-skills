# Features

[Getting started](index.md) · [Usage and cost](usage.md) · [GitHub](https://github.com/UtsavBalar1231/kernel-development-skills)

Kernel Field Guide v1.0.1 includes three skills. You can use each on its
own or follow one issue from the first error to a tested fix.

## Trace a failure

`kernel-development-skills` follows a symptom through the kernel source,
configuration and logs. It can check why a driver didn't build, why a
device never probed or where a boot failure started.

> My I²C sensor stopped probing after a devicetree change. Compare
> boot.log and live.dts with the driver's match table. What should I
> check before changing the driver?

Look for the first mismatch the evidence supports and a read-only check
that could rule it out. [Work through a probe failure](index.md#my-sensor-never-probes).

## Review a patch series

`kernel-patch-review` checks each commit against its parent and follows
the change through callers, error paths and cleanup. It can also compare
patch revisions or check whether a backport fits the target tree.

> Review the last three commits. If the sensor's regulator is unavailable,
> does probe return the original error? Check each commit separately.

A finding should name the source location, trigger and effect. The review
distinguishes what the source shows from what a test confirmed.
[Review a series](index.md#the-tip-builds-does-every-commit).

## Verify a fix

`kernel-prove-fix` can assess saved logs or run paired tests using
commands you approve. It checks whether each run reached the affected
code, whether the original failure recurred and whether the test finished.

> Compare the boot logs before and after the fix. How many times did
> the sensor bind successfully? Flag any boot where the device was absent.

A boot without the sensor cannot demonstrate that probe succeeded.
The report gives the run counts and limits the conclusion to the conditions
tested. [Try the test runner](index.md#try-the-test-runner-without-a-kernel-build).

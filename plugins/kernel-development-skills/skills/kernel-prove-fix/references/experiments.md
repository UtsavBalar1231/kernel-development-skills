# Running paired experiments

## Board

- Identify the target and lock it for the whole experiment. Agree on recovery
  and authorization before disturbing it. Prefer a temporary RAM boot when
  possible. Use a watchdog if the board can hang and safe recovery is known.
- Distinguish a cold power cycle from a warm reboot. Match retained state,
  peripheral power and firmware. Verify which boot slot, kernel, DTB and
  modules actually loaded. Compare build IDs or unique build markers against
  the artifacts. A version string alone may be identical on both sides.
- Capture serial output from startup through shutdown. Print it from the
  wrapper so a kernel crash remains visible even if SSH drops. Use exit 125
  for a setup failure when the test cannot run. Preserve the console and
  distinguish a boot regression from a broken harness.
- Restore the original deployment and verify recovery after authorized tests.

## Guest

Example wrapper for an arm64 image and a prepared test initramfs.
The guest runs the assertions in `/init`, prints the completion marker
on success and powers off. Run in an isolated environment with no host
credentials, shared writable directories or network.

```bash
#!/bin/sh
exec qemu-system-aarch64 -M virt -cpu max -smp 4 -m 2G -nographic \
    -no-reboot -nic none -kernel "$1" -initrd rootfs.cpio.gz \
    -append 'console=ttyAMA0 panic=-1'
```

A zero QEMU exit can follow a guest failure. Require the pass marker.
For virtme-ng, check the installed version's syntax for running a command
under a chosen kernel. Verify that the wrapper propagates the test result.

## Intermittent failures

Choose a detector for the symptom. Use KASAN for lifetime errors,
PROVE_LOCKING for lock ordering, DEBUG_ATOMIC_SLEEP for sleeping in atomic
context, KCSAN for data races and a kmemleak scan for leaks. Keep timing
measurements separate from instrumented builds.

Reduce the reproducer to the failing step. Try load on other CPUs or a
delay in the suspected window. Use the same instrumentation on both sides.
For a teardown race overlap unbind with active work, check the result of
every operation and restore the starting state. Repetition in a single boot
can amplify a bug without yielding independent observations.

One hit in 50 baseline runs needs 317 clean observations at that fixed
baseline for the predictive probability to fall below 5%. A fresh paired
experiment changes the estimate. If runs share a leaked reference or
depend on thermal drift, report the dependence and redesign the experiment.

# Which divider is closest?

Ask the kernel to approximate 5/4 when both register values must fit
between 1 and 4. The exact numerator is too large. The old helper returns
1/1, an absolute error of 1/4. The closest legal value is 4/3, with an
error of just 1/12.

[Upstream commit 323dd2c3ed06](https://github.com/torvalds/linux/commit/323dd2c3ed06)
describes this example and explains why it matters to clock dividers.
The experiment exercises the calculation in a kernel module in QEMU.
Physical clock accuracy, UART timing and the rest of the historical kernel
remain untested.

## Run it

Use a trusted x86-64 Linux build host with QEMU, a bootable guest kernel
and its matching prepared Kbuild tree. The guest needs serial console,
initramfs and unsigned module support. Use a separate test guest if your
usual kernel requires signed modules. Leave host security settings alone.

Install Bash, GNU coreutils, Git, curl, cpio, make, a C compiler with static
libc, the kernel's build prerequisites, and Python 3.9 or newer. Start in
this directory. The defaults use the running kernel's module directory
and its build link. If necessary, export absolute paths in
`KERNEL_IMAGE` and `KERNEL_BUILD` before running these commands.

```bash
./demo build
./demo revisions
./demo before
./demo after
./demo proof
./demo invalid
```

The build downloads two pinned versions of `lib/math/rational.c`, checks
their SHA-256 digests, then compiles each with the same wrapper. The
wrapper renames the symbol so the module can coexist with the guest's own
helper. Only guest PID 1 loads the test module. Each invocation boots
a fresh VM without networking or host storage. Run one experiment at a
time. The two builds share the same working directory.

The before and after commands print the module's result. The proof
command feeds complete serial logs to the repository's fix verification
script. Look for `SUPPORTED` and exit 0 after three alternating pairs.
The invalid control omits the module in the second guest. Expect
`INVALID` and exit 2 because the guest shut down without reaching the test.
Find full diagnostics under `.build/pair-*/`. A deterministic example
doesn't establish the reliability of a fix for an intermittent bug.

## Reproduce the film excerpts

Run `./capture` to rebuild, replace the six transcripts, and check the
observed values, verdicts and exit codes. Durations and temporary directory
names will vary. The command prompts identify the executed commands.
The demo strips serial prefixes for the short displays and renders
the proof output directory relative to this folder. The recorded guest
used Linux 7.3.11 on x86-64 with KVM.

## Source and licensing

The [helper](https://github.com/torvalds/linux/blob/323dd2c3ed0641f49e89b4e420f9eef5d3d5a881/lib/math/rational.c)
and the excerpt in `captures/source.txt` are copyright 2009 emlix GmbH,
Oskar Schirmer and 2019 Trent Piepho. They and the test module
`demo_test.c` use [GPL-2.0-only](COPYING). The guest initializer and
shell scripts use the [repository license](../../LICENSE).

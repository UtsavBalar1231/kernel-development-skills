# Settling one open point

Decide each claim separately and keep its ID. It may be a suspected bug or a reason why
something is safe. Decide from the code. Where it came from and who believes
it does not matter.

1. Restate it so that it can be false: "`foo_remove()` can free `priv` while
   `foo_work()` still runs, because nothing cancels the work." Name the trigger
   and the effect.
2. Try to break it. For a bug, look for whatever would prevent it: the caller
   that checks, the lock taken two levels up, the devres order, the core that
   refuses the second call, a config that rules it out. For a reason of safety,
   look for the caller, config, or timing where it does not hold.
3. Read the bodies. A comment, a name, or "the core handles this" proves
   nothing until you have the line that does it, in this commit, for this
   configuration. Check both sides of an `#ifdef`.
4. For "no caller does that", list the callers. For "the lock is held", list
   the paths that lead here. One exception decides it.
5. For a race, write the interleaving, one step per line, with the function and
   line for each CPU. Check parent locks, ordered workqueues, completion
   ordering, references and subsystem guarantees before accepting the path. If you cannot write it down, it is not a finding.
6. Check whether the commit causes it: does the same path fail in the parent
   (`git show <commit>^:<file>`)?

These are not bugs by themselves:

- a missing check for a value no caller passes, in code that only the kernel
  calls
- an unchecked return of a debugfs function, or of a disable or put in a
  teardown path
- an allocation failure in `__init` code of the core kernel
- a missing API in some other tree, when you have not looked at that tree
- something a later line of the same function repairs before anybody can see it

These are, although they look harmless:

- a call that breaks a written rule of the function it calls: "must be called
  with the lock held", "the return value has to be checked", "not from atomic
  context". You do not have to show the crash. The rule is what the function's
  owner builds on, and he fixes callers that break it.
- an error that is swallowed, so that the caller believes a step happened that
  did not
- a wait without a timeout on an event that can stop coming
- a leak that needs a failed probe; deferred probe repeats it on every boot
- a fault that nothing in the tree triggers today, in code that is there to be
  used by the next patch

REAL and harmless today is still REAL. Say so in the severity.

For each ID answer in this form.

```text
REAL | NOT REAL | CANNOT TELL
Deciding lines: <file>:<line> what it does (each one you relied on)
Path or interleaving: step by step, for REAL
Introduced by this commit: yes | exposed by it | no
Open assumption: the one fact that would change the answer, or none
```

CANNOT TELL is right when the answer is outside the tree: a datasheet, a
schematic, firmware. Say which document would decide it.

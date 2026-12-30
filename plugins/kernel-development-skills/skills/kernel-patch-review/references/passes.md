# The passes

Covers: rules for every pass; worth; contract; flow; lifetime; concurrency;
hardware; devicetree; build; boundary.

Read the first section and your own pass, not the others.

## Rules for every pass

- Inspect the pinned diff once. Read changed functions or nodes in full and
  trace relevant callers and callees. Search at the revision with
  `git grep -n '<name>' <commit>`.
- Ask which state becomes reachable. Check all changed paths in scope,
  including failure and cancellation. For universal claims, enumerate the
  entries and verify each one. Keep the report focused on exceptions and gaps.
- Check assumptions against implementations. Compare a neighboring user
  when a contract is unclear. A name or comment alone proves nothing.
- Return concerns with file, line, trigger, effect and any open assumption.
  Report coverage once. Keep rare failures for the lead to assess.

## worth

Maintainers spend more of their replies on this than on bugs. Would they want
the patch at all, and is what it claims in proportion?

- **Can it happen?** Name the machine, input, or sequence that gets there. "A
  firmware could return" is no answer if no known firmware does. Quiet
  hardening against values nobody has seen gets rejected; if the value would
  mean broken firmware, the code should complain, not clamp.
- **Was the old behavior meant?** Look for the comment, the commit that wrote
  it (`git log -S'<text>' -- <file>`), and the datasheet or spec line. A "fix"
  for something deliberate breaks somebody.
- **Does it exist already?** A core helper, a subsystem framework, a quirk
  table, another driver for the same IP under another name, a userspace
  setting. Search by what it does, not by the name in the patch.
- **Is it the right layer?** A workaround in one driver for a fault in the core,
  a board fact in the SoC file, policy in the devicetree, a driver's need given
  as the reason for a binding.
- **Does every hunk have an effect?** Checks that cannot fail, properties no
  driver reads, a setting equal to the default, a helper with one user, a
  rename for taste. Name what would break without it; if you cannot, it goes.
- **Are the tags in proportion?** `Fixes:` is for behavior that was wrong for
  somebody. `Cc: stable` needs that somebody can hit it. Hardening, cleanups,
  theoretical overflows, and warnings from a static checker get neither.
- **Is the message in proportion?** Problem, who sees it, cause, why this is
  the fix. A page of analysis for three lines gets sent back, and so does an
  empty body. Behavior that changes on the way is named.
- **What did the test cover?** The hardware, the base, and the neighboring
  feature this could break: wake-up for a power change, the other variants for
  shared match data.
- **Who will copy it?** Accepted code is the argument for the next patch. A
  one-off hack in a core or a binding is worth more resistance than in a leaf
  driver.
- **Where else?** The same mistake in probe when remove was fixed, in the
  sibling driver, in the copy this came from. Report these as follow-ups.

Report these as questions or as a recommendation to drop, not as bugs.

## contract

Does the patch do what it says, and does everybody around it still work?

- Take the message apart into claims, and find the hunk for each one. Then find
  the hunks no claim covers.
- When a function's return value, error code, locking, or units change, read
  **every** caller: `git grep -nw <function> <commit>`. "Returns 0 instead of a
  positive value" breaks whoever tests for the positive value.
- When a struct, an array order, or an enum changes, find everything that
  indexes, initializes, or copies it by position.
- When a list, a mask, an ID range, or a quirk is widened, name a device that
  is now matched and should not be. When one is narrowed, name one that falls
  out.
- A copied table or block keeps the values of its source. Check each entry
  against the register layout, header, or manual it claims to describe, and
  look for the line that was not adapted.
- sysfs, ioctl, netlink, module parameters, DT properties: does an existing
  user see a difference?
- For a repeated request, track requested, cached and observed values
  separately. Trace an unchanged setting through the next restore or
  readback. Check whether the interface promises to preserve it.
- For a fix, name the line that creates the bad state. If the patch changes only
  the place where it blew up, look for the other readers of that state and show
  one that still breaks.
- `Fixes:` names the commit that introduced the bug, and the bug the message
  describes can really happen on the path it gives. Function names in the
  message exist.

## flow

Follow the control flow as the compiler would.

- Write down every exit of each changed function and what the caller sees
  there. A new early return skips everything below it: list what that was.
- Error values: `NULL` against `ERR_PTR` against negative int against
  `false`. Look at what the callee really returns, in its body. An unsigned
  variable or a `u8` cannot hold an error. A function that logs a failure and
  returns 0 has hidden it.
- Error paths keep the right code: `-EPROBE_DEFER` reaches the driver core,
  `-ENOMEM` does not become `-EINVAL`.
- Loops and bounds: `<=` against an array size, a count that comes from
  somewhere else than the array, the index used after the loop, the last
  element.
- Copies: check destination capacity and termination. For unbounded string
  copies, consider `strscpy()` and check how the caller handles truncation.
- Bits: field cleared before it is set, `BIT(n)` with n of 32 or more on a
  32-bit build, shifts of a signed int, masks that overlap.
- A condition that was split, inverted, or moved: build its truth table for
  before and after.

## lifetime

For each thing the patch acquires, write down three lines: where it is taken,
who else can see it from when on, and where it goes away. Then check:

- Walk probe from the top. At each exit, everything taken above it is released,
  exactly once. Ordinary kfree on managed memory risks double free. A matching
  devm_kfree removes the devres entry (drivers/base/devres.c).
- devm runs after `remove()`, in reverse order of the calls. Whatever a devm
  release touches must still be there then. Whatever `remove()` tears down must
  not be needed by an interrupt, work item, or child that devm releases later.
- The lifetime of a devm resource is that of the device given to it. Look for a
  second user: another interface, a child device, a subsystem object with its
  own reference count, a file that is still open.
- Published before ready: an IRQ, a list, `*_register()`, a sysfs file, or
  `pm_runtime_enable()` that can call back before the state it uses is set.
- References from `of_*`, `fwnode_*`, `get_device()`, `kref`: one put on every
  path. Helpers that consume the reference they are given, such as the `from`
  argument of `of_find_*()`, are a put.
- Partial failure inside a loop: item 3 fails, who frees items 0 to 2?
- State shared by several devices, freed by "the last one": see concurrency.

## concurrency

- **What if this runs on two devices at once?** Check the bus and device
  locks in drivers/base/dd.c, including need_parent_lock. Sibling devices
  can serialize on a parent. Check PM ordering separately. Any file-scope variable, shared parent, counter,
  or "first one sets up, last one tears down" in these paths needs a lock that
  covers both the change of the counter and the action that depends on it.
- What if it runs twice, or not at all, or after remove? Unbind while a file is
  open, bind again after a failed bind, module unload while work is queued.
- For each shared field, identify readers, writers and their contexts.
  If locks differ, check for an outer exclusion or lifetime guarantee.
  Follow indirect callbacks through the operations table into the calling
  subsystem. Cite the dispatch site and the competing path.
- For checks outside a lock, find a writer that can invalidate the result
  before use. Check whether the locked code revalidates it.
- Lock taken while another is held: find the opposite order. Include the locks
  the called core takes, and the callbacks it makes while you hold yours.
  Waiting for work, an IRQ thread, or a device removal while holding a lock
  that it needs is a deadlock.
- Functions with a locking rule in their kernel-doc or a `lockdep_assert_held()`
  in the body: is the lock held on this path?
- Sleeping calls in atomic context, and the reverse: a chip or callback marked
  as able to sleep whose users run in atomic context.
- Flags and memory order: a flag that announces data is set after the data,
  with the barrier or lock that makes the other side see it that way.

## hardware

- Clock, reset, and power domain are on before the first register access, on
  every path: probe, IRQ, resume, debugfs, error handling, and the first access
  after a runtime suspend. On many SoCs a read without a clock hangs the bus
  instead of failing.
- Suspend: what is lost, who restores it, and in which order do the callbacks
  of the parent, the controller, and the client run? If a client can start a
  transfer after the controller went to sleep, the phase is wrong. A failure in
  suspend is returned, or the core believes the device is off.
- The interrupt trigger, clearing order, and masking fit the hardware: level
  against edge, status cleared before the event is handled or after, an enable
  bit left on for a source nobody handles.
- Register math: offset, stride, field width, write-one-to-clear, and
  read-modify-write against a register that hardware changes too.
- A feature taken over from a similar chip: does this variant have the DMA
  engine, FIFO depth, voltage, or extra instance? Read the match data for every
  variant the code path serves.
- DMA: mask, mapping errors, direction, sync before the CPU reads, alignment of
  buffers in non-coherent systems.
- Delays and order from the datasheet's power-up sequence. If nobody has the
  datasheet, that is a question in the report, not a guess.

## devicetree

Take each added or changed node and hold it against three things: its binding,
the driver that parses it, and the same node on a sibling SoC or board.

- Compatible: exact spelling, character by character, against the binding and
  the driver's match table (`git grep -F '<string>' <commit>`). The fallback
  the binding requires is there.
- Cells: for each phandle with arguments, read `#*-cells` in the provider node
  that is really referenced, and count. `iommu-map`, `interrupt-map`, `ranges`,
  and `dma-ranges` count too, with the parent's and the child's address cells.
- Pairs: `clocks` with `clock-names`, `dmas` with `dma-names`, `interrupts`
  with `interrupt-names`, `reg` with `reg-names`. The order is the binding's.
- Supplies: follow each `*-supply` to its regulator and compare the voltage and
  the rail name with what the consumer's supply is for. Two supplies of one
  block swapped pass every schema.
- Interrupts and GPIOs: a flag from `irq.h` in an interrupt specifier, one from
  `gpio.h` in a GPIO specifier. Shared lines have the same trigger. Level or
  edge fits the chip's output.
- Unit address equals the first `reg`. Addresses and sizes do not overlap a
  sibling. `ranges` windows lie inside the controller's address space.
- A clock, reset, or compatible that this tree does not define yet often comes
  through another maintainer's tree. Say what is missing and ask; it is a bug
  only if nobody has posted it.
- What the driver needs outside the node: an alias it reads its index from, a
  parent with `status = "okay"`, a pinctrl state it looks up by name, a
  regulator that must stay on.
- Overlays and new boards are in the Makefile in a form that builds and checks
  them.
- Bindings: `required`, `minItems`, and `maxItems` match the hardware for each
  compatible, and existing DTS files still pass. A conversion keeps every value
  the driver accepts.

## build

Think in configurations, not in the one that was tested.

- For each function or header newly used: which symbol builds it? Follow it to
  `depends on` or `select` of the driver, and ask what happens with that symbol
  off, `=m` while the driver is `=y`, and on another architecture under
  `COMPILE_TEST`.
- `select` ignores the dependencies of what it selects. For hidden symbols check defaults and
  reverse dependencies. A dependency alone does not enable a symbol
  (`Documentation/kbuild/kconfig-language.rst`).
- One source file built into two modes (host and endpoint, core and module):
  the new call links in both.
- Code or data left unused when an option is off: a warning with `W=1` or
  `-Werror`.
- `IS_ENABLED()` against `IS_REACHABLE()`, `#ifdef CONFIG_FOO` when FOO can be
  a module.
- 32-bit builds: 64-bit division, `BIT()`, a pointer cast to an enum or int,
  `%zu` and `%pa` formats.
- Each commit of a series builds alone.

## boundary

- For every length, index, offset, and count in the diff: where does the value
  come from, and which line limits it before use? Name the line.
- The check covers the bytes that are read afterwards, for each branch and each
  type of message. A check that is too strict is a bug as well: find devices
  or firmware that send the short form.
- Values read twice from shared memory, a register, or userspace.
- Structs copied out: padding and unset fields.
- Say who controls the value: any user, a peer on the network, a plugged-in
  device, root, the board's own firmware. For the first three a missing check
  is a bug. For the last two it is one only if you can say who really sends the
  bad value; otherwise it belongs to the worth pass.

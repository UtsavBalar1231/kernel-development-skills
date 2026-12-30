# What a maintainer asks

Covers: a patch, a bug, fitting into the tree, a new feature, where the answer
depends on the subsystem.

## A patch

Start with the affected user, what happens now and what should happen.
A diff shows the mechanics. The message should explain why this change
belongs in the kernel. Check `Documentation/process/submitting-patches.rst`.

- Can an existing helper or a small change to its caller solve the problem?
- Does each patch make one reviewable change? Keep moves, cleanup and
  behavior changes separate. Avoid making a fix depend on cosmetic work.
- Which path would a success-only test miss? Try a timeout during streaming,
  a failed read or concurrent teardown between a check and its use.
- Which commit, config and target were tested? Name remaining gaps.
- What could another driver accidentally copy? Drop redundant checks,
  unnecessary interfaces and comments that only translate the code.

For a long series, explain dependencies and open design questions in the
cover letter. Resolve the design before polishing later patches. Preserve
the answer to a non-obvious review question in the patch or its message.

## A bug

- Show the path to the failure. Name who can trigger it and what they
  observe. Distinguish a code inspection from a reproduction. Record any
  instrumentation, injected failures or artificial delay.
- Find the first invalid state. A NULL check can silence the crash while
  leaving the object broken for another reader. Explain why the fix prevents
  that state or makes it safe. For a race, draw both timelines and identify
  the operation providing the missing ordering.
- Check why the offending line was added. Test that original use as well.
  For a regression confirm the culprit and weigh a revert promptly. Urgency
  depends on severity, reach and release timing. See
  [Handling regressions](https://docs.kernel.org/process/handling-regressions.html).
- Separate the smallest safe fix from redesign. Identify prerequisites and
  affected releases. Check `Documentation/process/stable-kernel-rules.rst`
  before proposing a backport.

## Fitting into the tree

1. Compare the register layout and callbacks with existing drivers. A block
   sold under several names may already have a driver.
2. Find the core that owns each behavior. Extend an existing subsystem where
   that serves the other users too. Keep board policy out of bindings.
3. Boot with an older devicetree and exercise an existing userspace client.
   An in-tree conversion can hide an ABI break.
4. Walk the dependency graph in merge order. Can each subsystem merge its
   own part? If a driver needs a new helper from another tree, coordinate
   an immutable branch with the owners or stage the changes across releases.
   Explain which commits build independently and who needs to acknowledge them.

## A new feature

Name the user and the limitation of existing interfaces. Before adding an
attribute, compare the standard subsystem ABI. Who will maintain the new
behavior across hardware generations? Include an actual caller for a new
helper and a userspace example for a new interface.

Quantify the benefit on a representative workload. Alternate baseline and
candidate, report variability and measure CPU time, latency or power spent
to get the improvement. Include unchanged workloads that could regress.
Test boundary values, malformed inputs and state after rejection. Prove
that existing clients work when the feature is absent or disabled.

## Where the answer depends on the subsystem

Check the receiving tree's version of the profile and recent accepted
patches. The following examples explain why the choice matters.

- [hwmon](https://docs.kernel.org/hwmon/submitting-patches.html) recommends
  managed resources when possible. [netdev](https://docs.kernel.org/process/maintainer-netdev.html)
  accepts them without preferring them. Netdev also favors incremental
  fixes and treats full reverts as a last resort.
- [tip](https://docs.kernel.org/process/maintainer-tip.html) suggests
  context, problem, solution. [KVM x86](https://docs.kernel.org/process/maintainer-kvm-x86.html)
  asks for a brief statement of the change first. For runtime changes,
  run KVM selftests and KVM-unit-tests. Check the profile for configurations
  required for the affected code.
- [XFS](https://docs.kernel.org/filesystems/xfs/xfs-maintainer-entry-profile.html)
  puts fixes before cleanup to ease backporting. New features need fstests
  coverage of functionality and input corner cases.

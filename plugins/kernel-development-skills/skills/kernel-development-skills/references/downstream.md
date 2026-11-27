# Product, vendor, and distro trees

Work that ships from a tree other than mainline: a module built outside the
tree, a kernel that has to get onto a device, a patch stack carried across
rebases, a vendor driver on its way upstream. The kernel is one input here.
The build system, the boot image, and the modules on the device are the rest,
and most "my change did nothing" reports come from one of those.

Covers: the release string decides which modules load; building a module
outside the tree; signed modules; what actually boots; iterate without
flashing; build systems that own the kernel source; carrying a patch stack;
moving to a new base; frozen module ABIs; moving a vendor driver to mainline.

## The release string decides which modules load

```bash
make -s kernelrelease           # what this build calls itself, e.g. 6.6.52-00012-gabc123def456-dirty
uname -r                        # what the running kernel calls itself
ls /lib/modules/                # one directory per release string
modinfo -F vermagic foo.ko      # release string plus SMP, preempt, mod_unload, modversions
```

- A module loads only into a kernel with the same vermagic; otherwise the log
  says `foo: version magic '<built for>' should be '<running>'`. The string is
  the release plus a few config flags (`include/linux/vermagic.h`).
- The release string moves more easily than people expect
  (`scripts/setlocalversion`). With `CONFIG_LOCALVERSION_AUTO=y`, every new
  commit changes the `-g<sha>` part and an uncommitted edit appends `-dirty`.
  Without it, a git checkout that is not exactly at the release tag gets a
  `+`, and the same source unpacked from a tarball gets none. Passing
  `LOCALVERSION=` on the make command line, even empty, suppresses the `+`.
- So a new kernel image flashed without its modules boots with the modules of
  the previous release string. `modprobe` finds nothing, and whatever was built
  `=m` (often Wi-Fi, GPU, camera, the touch panel) is silently gone. Install
  the image and the `make modules_install` output together, and rebuild the
  initramfs when it carries modules.
- Holding the release string fixed lets old modules load, but only that. If
  the change altered a structure or an exported function they use, they load
  and corrupt memory unless `CONFIG_MODVERSIONS` catches it.

## Building a module outside the tree

```bash
make -C <kernel build dir> M="$PWD" modules             # the configured, fully built tree of the target kernel
make -C <kernel build dir> M="$PWD" INSTALL_MOD_PATH=<staging root> modules_install
make -C <kernel build dir> M="$PWD" MO=<output dir>     # since v6.13: objects outside the module source
```

On a distro, `<kernel build dir>` is `/lib/modules/$(uname -r)/build`. For a
board it is the `O=` directory of the kernel build, with the same `ARCH=` and
`CROSS_COMPILE=` or `LLVM=` on the command line (`Documentation/kbuild/modules.rst`).

- The module has to be built against the config and release string it will
  load into. A neighbouring tree "of the same version" with another config is
  the usual source of vermagic and symbol-version failures.
- `make modules_prepare` is enough to compile but does not produce
  `Module.symvers`, so with `CONFIG_MODVERSIONS` the symbol CRCs are missing
  and loading fails with `disagrees about version of symbol <name>`. Use a
  full kernel build.
- A module that calls into another external module needs that module's
  symbols: build both from one top-level Kbuild (`obj-m := foo/ bar/`), or pass
  `KBUILD_EXTRA_SYMBOLS=<path>/Module.symvers`.
- External modules install into `/lib/modules/<release>/updates/` since v6.3
  (`extra/` before); `INSTALL_MOD_DIR=` changes it.
- Loading one sets the `O` taint, and `E` when it is unsigned on a kernel that
  checks signatures (`Documentation/admin-guide/tainted-kernels.rst`). Say so
  in a bug report; upstream will ask whether the bug happens without it.
- For a module that must build against several kernels, test for the feature,
  not `LINUX_VERSION_CODE`: vendor and stable trees backport APIs without
  changing the version. Code headed upstream carries no version checks at all
  (checkpatch: `LINUX_VERSION_CODE should be avoided`).
- DKMS rebuilds a module for every installed kernel from a `dkms.conf`
  (`PACKAGE_NAME`, `PACKAGE_VERSION`, `BUILT_MODULE_NAME[0]`), then
  `dkms add`, `dkms build`, and `dkms install -m <name>/<version> -k <release>`.
  Check `man dkms` on the target distro.

## Signed modules

- With `CONFIG_MODULE_SIG` the kernel checks each module's signature; with
  `CONFIG_MODULE_SIG_FORCE` or `module.sig_enforce=1` it refuses a module that
  is unsigned or signed with an unknown key (`Loading of ... is rejected`).
  Without enforcement the module loads and taints the kernel
  (`Documentation/admin-guide/module-signing.rst`).
- `modules_install` signs modules when `CONFIG_MODULE_SIG_ALL` is set and the
  build tree has the signing key. Otherwise sign by hand with
  `scripts/sign-file sha256 <private key> <x509 certificate> foo.ko`.
- The signature is appended to the file, so strip first and sign last. A
  module stripped after signing no longer verifies.
- The private key of a product kernel belongs to whoever signs releases. Do
  not generate a replacement, copy one around, or print it. A locally built
  kernel gets its own throwaway key in `certs/`, which is why its modules
  never load into the released kernel.

## What actually boots

The kernel build stops at an image (`Image`, `zImage`, `bzImage`), DTBs, and
modules. A separate step packs them into whatever the bootloader reads. When a
change has no effect, check that step and the place the device booted from
before debugging the code.

```bash
cat /proc/version               # compiler, build number, and build date of the running kernel
cat /proc/cmdline               # what the bootloader really passed
make -s image_name              # which image file this config produces
```

| Packaging | Holds | After a change |
| --- | --- | --- |
| FIT image (`.itb`, U-Boot) | kernel, DTBs, optional initramfs, named configurations | rebuild with `mkimage -f <its> <itb>`; `mkimage -l <itb>` lists the contents |
| `extlinux.conf`, GRUB, or systemd-boot entry | paths to kernel, initrd, and DTB, plus the command line | copy the files it names; `make install` and `make dtbs_install INSTALL_DTBS_PATH=<dir>` do it on a self-hosted machine |
| Android boot images | `boot` holds the generic kernel; vendor modules needed for boot sit in the vendor ramdisk in `vendor_boot`, the generic ramdisk in `init_boot` (Android 13 and later), overlays in `dtbo` | rebuild every image the change touches; which image carries the DTB depends on the boot header version, so read the device's layout first |
| distro package | image, modules, and config as one unit | `make bindeb-pkg`, `binrpm-pkg`, or `pacman-pkg` (since v6.11); `tar-pkg` and `dir-pkg` for anything else |

- Find out where the device loads its kernel from before assuming: A/B slots,
  a recovery partition, an SD card that takes priority, or a network boot each
  make a correct flash look like a failed one.
- `scripts/extract-ikconfig <image>` recovers the config from a kernel built
  with `CONFIG_IKCONFIG`, and `scripts/extract-vmlinux <image>` recovers an ELF
  for disassembly. Both help when all you have is the vendor's binary.

## Iterate without flashing

Flash wear, bricked boards, and ten-minute cycles are avoidable for most
changes. In rough order of speed:

- A module-only change: copy the `.ko`, then `rmmod foo; insmod ./foo.ko`. No
  reboot.
- Boot from RAM. `fastboot boot <image>` on Android-style bootloaders downloads
  and boots a kernel without writing it. In U-Boot, load the image and DTB into
  memory over the network, USB, or serial and start them with
  `booti <kernel addr> - <fdt addr>` (`bootm` for a FIT or legacy image).
- `kexec -l <image> --initrd=<initrd> --append="$(cat /proc/cmdline)"`, then
  `kexec -e`, boots a new kernel from a running system. It skips the
  bootloader, so it cannot test anything the bootloader sets up.
- NFS root keeps modules and userspace on the build host:
  `root=/dev/nfs nfsroot=<server>:<dir> ip=dhcp`
  (`Documentation/admin-guide/nfs/nfsroot.rst`).

Ask before flashing, erasing or repartitioning storage, switching boot slots,
or rebooting a board someone else may be using, and prefer a RAM boot for the
first try of anything that can fail early. Keep a known-good image and a way
to load it (serial console, recovery mode) before the first flash.

## Build systems that own the kernel source

When Yocto, Buildroot, OpenWrt, or Android's Kleaf builds the kernel, the
directory you are looking at may be a generated copy that the next build
overwrites. Find the source of truth before editing, and put the change there.

- Yocto: `devtool modify <kernel recipe>` checks out an editable git tree and
  `devtool build <kernel recipe>` builds from it. Config changes are `.cfg`
  fragments listed in `SRC_URI`, applied after the defconfig.
  `bitbake <kernel recipe> -c kernel_configcheck -f` reports requested options
  that did not reach the final `.config`, and `-c menuconfig` followed by
  `-c diffconfig` writes your menu changes as `fragment.cfg`. Edits under
  `tmp/work*/` are lost on the next fetch.
- Buildroot: `LINUX_OVERRIDE_SRCDIR = <path>` in `local.mk` builds from your
  own tree, which Buildroot copies into `output/build/linux-custom/`. Edit the
  original, not the copy, then `make linux-rebuild`. `make linux-menuconfig`
  followed by `make linux-update-defconfig` saves a config change.
- OpenWrt: kernel changes are quilt patches. `make target/linux/{clean,prepare}
  V=s QUILT=1`, edit with `quilt` in the prepared tree under `build_dir/`, then
  `make target/linux/update V=s` copies the patches back. The directory says
  what a patch is: `backport-*` came from a newer kernel, `pending-*` is posted
  upstream, `hack-*` is not upstreamable as it stands.
- Android (Kleaf): `tools/bazel run //common:kernel_aarch64_dist -- --destdir=<dir>`
  builds and collects the artifacts, and `tools/bazel run
  //common:kernel_aarch64_config -- menuconfig` edits the config.
  `build/build.sh` is not supported from Android 14 on. Target names differ per
  branch and per device, so read the checkout's own Kleaf docs.

These tools change between releases; confirm a command against the manual of
the release in the checkout before relying on it.

## Carrying a patch stack

A downstream tree is an upstream base plus a stack of commits, and every
rebase asks the same question of each one: is it upstream yet, and if not, why
is it here?

- Make each commit answer that itself, in the convention the tree already
  uses: `git cherry-pick -x` for a backport, a lore link for something posted
  and not yet merged, and the tree's marker for downstream-only changes (a
  subject prefix in Android, ChromeOS, and Ubuntu kernels, patch header fields
  in others).
- Keep backports verbatim and put local adaptation in a separate commit on
  top. A backport with vendor changes folded in no longer matches its upstream
  commit, so neither tooling nor the next engineer can tell it has landed.
- One logical change per commit, as upstream. A "sync vendor drop" commit of
  ten thousand lines cannot be rebased, bisected, or upstreamed.

```bash
git cherry -v <new base> <stack tip> <old base>           # "-" marks commits whose patch is already in the new base
git log --oneline --grep='cherry picked from commit' <old base>..<stack tip>   # backports, by their recorded upstream SHA
git range-diff <old base>..<old tip> <new base>..<new tip>                     # what a rebase changed, commit by commit
git config rerere.enabled true                             # replay conflict resolutions on the next attempt
```

`git cherry` compares patch IDs, so a backport that needed conflict fixes
shows as missing. Check those by the upstream SHA in their message.

## Moving to a new base

- Sort the stack before rebasing: drop what the new base already contains,
  drop backports of things it contains, and what remains is the real
  downstream delta. Rebase that in subsystem-sized pieces and build after each
  one (`git rebase -x '<build command>' <new base>`), so a break points at one
  commit.
- Internal APIs changed between the bases. `git diff <old tag>..<new tag> --
  include/linux/<header>.h` shows how, and the compiler finds the callers.
  Fix each downstream driver in its own commit instead of in the merge.
- Carry the config forward with `make olddefconfig`, then read
  `scripts/diffconfig <old .config> <new .config>`. Renamed or removed symbols
  vanish silently, and `make listnewconfig` shows what was defaulted for you.
- Recheck devicetree against the new base's bindings
  (`make CHECK_DTBS=y <vendor>/<board>.dtb`): properties a vendor driver
  parsed may be spelled differently upstream.
- Rebuild every out-of-tree module and regenerate every boot image. Prebuilt
  modules and blobs built for the old base do not carry over.
- Prove it per board: boot log diff against the old kernel, the probe list
  (`ls /sys/bus/*/drivers/*/`), suspend and resume, and the product's own test
  plan.

## Frozen module ABIs

Android GKI and enterprise distro kernels promise that modules built earlier
keep loading. In such a tree a change to an exported function's signature, to
a structure that modules see, or to a config option that alters either is an
ABI break even when everything compiles.

- Read the tree's ABI document first. It names the frozen symbol list, the
  reserved padding fields meant for later additions, and the update procedure.
- A vendor-neutral check on any tree built with `CONFIG_MODVERSIONS`: compare
  `Module.symvers` before and after. A changed CRC is a changed ABI for that
  symbol.

  ```bash
  diff <(sort old/Module.symvers) <(sort new/Module.symvers)
  ```
- Android: a module that needs a new exported symbol adds it to the symbol
  list (`tools/bazel run //common:kernel_aarch64_abi_update_symbol_list`), and
  the ABI definition is updated only through the GKI target
  (`tools/bazel run //common:kernel_aarch64_abi_update`), in that order.
  Vendor hooks are the sanctioned way to add behavior to frozen core code.
- Asking the owner of the ABI is part of the change. Do not regenerate an ABI
  reference file to make a check pass.

## Moving a vendor driver to mainline

- Port to current mainline first and develop there. Upstream reviews against
  mainline, and the vendor history of the driver is not reviewable as it is.
- Check provenance before anything else. A submission certifies the
  Developer's Certificate of Origin for all of the code
  (`Documentation/process/submitting-patches.rst`), so the human submitter
  needs the right to submit the original authors' work and keeps their
  authorship. An agent cannot settle that; raise it.
- Remove what reviewers reject on sight: kernel version checks and
  compatibility wrappers, OS abstraction layers, private logging macros,
  board files and platform data where firmware properties belong, private
  sysfs, ioctl, or debugfs control interfaces where a subsystem ABI exists, and
  dependencies on vendor-only frameworks.
- Every devicetree property the driver reads needs a documented binding, and
  vendor-private properties rarely survive review. Write the binding from the
  hardware, then make the driver follow it.
- Firmware the driver loads has to be redistributable and submitted to
  linux-firmware, or the driver has to work without it.
- Send a minimal driver that probes and does one thing, then features as
  follow-up series. `drivers/staging/` takes a driver that still needs cleanup,
  with a `TODO` file listing what is left (`Documentation/process/2.Process.rst`).
- Once it lands, backport the upstream version into the product tree instead
  of keeping two drivers alive.

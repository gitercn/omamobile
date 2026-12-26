<!-- SPDX-License-Identifier: MIT -->
# OnePlus 8 (instantnoodle) bring-up notes

Findings from one retail OnePlus 8 (`IN2010`, `oneplus,instantnoodle`,
Qualcomm SM8250 / Snapdragon 865), newest first. Identifiers and captures
stay off the repository.

## State

| Date | What | Checked on |
| --- | --- | --- |
| 2026-12-26 | the root image from `userdata` and the boot image from `boot_a`: the desktop at 1080x2400, 90 Hz on the GPU, touch, Wi-Fi, Bluetooth powered, battery and charging readings, the DSPs, SSH over USB, H.264 decoding by `venus` (300 frames the same as the software decoder's) | the phone |
| 2026-12-26 | front and ultrawide cameras with libcamera 4.24, run from a temporary directory: pictures with sensible exposure | the phone |
| 2026-12-26 | installed: device package 0.1.1, libcamera 4.24 and the boot image with the PMIC's reboot reason built in: cameras, torch and vibration, tried by the owner | the phone |
| 2026-12-26 | both speakers and both microphones: a tone on each side, recorded by the microphones; 8 s without a gap through PipeWire with 0.1.2's rule in a separate session; then installed, and heard by the owner. 0.1.1 still asked for S16, which the playback front end doesn't take, and had only "Dummy Output" | the phone |
| 2026-12-26 | rebooting to fastboot with the new boot image, tried by the owner | the phone |
| 2026-12-26 | device package 0.1.5: the sensor service starts at boot and the screen turns with the phone, but upside down in all four directions. 0.1.6 takes x = +y and y = -x of the chip's axes instead of the device tree's mount matrix, whose x and y have the signs iio-sensor-proxy wants (upright reads y < 0), the reverse of the kernel's documentation. 0.1.3 (a drop-in, which can't take `Requires=omamobile-aoc.service` away) and 0.1.4 (a second unit with the same `BusName=`, which systemd refuses to load) never started | the phone (0.1.5); 0.1.6 with simulated readings only |
| 2026-12-26 | descriptor, device package, kernel options, boot image and root image built | the computer only |

With another root, the same kernel tree also had the speakers and a USB-C
monitor working on this phone. What works with this root is added here as
it is tried.

## Slots and what is on them (CONTRIBUTING.md §3.1)

**This port runs from slot A, by its owner's decision**, and it is put on
the phone by hand with `fastboot`: `BOOT_METHOD=android-v0` makes `flash`,
`push` and the installer refuse the phone. That is not the slot-B install
§3.1 asks for, and it needs the maintainer's ruling before anyone else
follows it. The reasons on this phone:

- Slot A already held no stock Android: the owner had replaced it with
  another Linux system before this port began (`boot_a`, `dtbo_a` and
  `super`). Full backups of the phone's original partitions, taken before
  that, are kept off the repository.
- Slot B's firmware partitions are a mix of two stock versions, so starting
  from B is the riskier choice here.

| Partition | Written by this port | What it holds |
| --- | --- | --- |
| `userdata` | `fastboot flash userdata` (sparse image) | the root image; whatever was there is lost |
| `boot_a` | `fastboot flash boot_a`, after a RAM start (`fastboot boot`) | the boot image |
| `dtbo_a` | no; written before this port | an empty DT table. The stock one is applied onto any DTB ABL starts and breaks a mainline one |

`super`, slot B, `vbmeta_*`, the bootloader, the radio firmware, `persist`
and the modem's partitions are not written. On this phone the slot flags
are GPT attributes, so `fastboot --set-active` and ABL itself (which marks
a slot unbootable after failed starts) rewrite the partition table.

The way back to the system before it: flash its boot image to `boot_a`
again. Its root is in `super`, which this port doesn't touch.

## Where the kernel comes from

Linus's tree and linux-omamobile have no OnePlus 8. The kernel is Linux
6.19 with the phone's device tree and drivers, from
[`gitercn/mainline-instantnoodle`, branch `op8-defconfig-drivers`][kernel]
at `691b94dd3`: [`Xo666/mainline-instantnoodle`][base] with the charger,
DisplayPort and configuration fixes proposed there in
[Xo666/mainline-instantnoodle#5][pr5], and [`patches/`](patches) on top
(the flash LED under the name the torch tile looks for). Moving the board onto
linux-omamobile is open work.

Its options are that tree's own `op8efi_defconfig` with
[`kernel.config`](kernel.config) on top, not `defconfig` with
`omamobile.config`. Built with clang 23.1.7:

```
git clone --single-branch -b op8-defconfig-drivers https://github.com/gitercn/mainline-instantnoodle linux
cd linux && git checkout 691b94dd3
git am <repo>/device/instantnoodle/patches/*.patch
make ARCH=arm64 LLVM=1 O=$KERNEL_OUT op8efi_defconfig
scripts/kconfig/merge_config.sh -m -O $KERNEL_OUT $KERNEL_OUT/.config <repo>/device/instantnoodle/kernel.config
make ARCH=arm64 LLVM=1 O=$KERNEL_OUT olddefconfig
make ARCH=arm64 LLVM=1 O=$KERNEL_OUT LOCALVERSION= -j"$(nproc)" Image.gz dtbs modules
```

`LOCALVERSION=` keeps the `+` of an untagged tree out of the release name.

- `msm`, the panel, UFS and the USB gadget are built in: the initramfs needs
  no modules, and msm has the panel before the session starts.
- The remote processors' loaders are modules. Built in, they probe before
  the root is there, find no firmware and stay offline.

[kernel]: https://github.com/gitercn/mainline-instantnoodle/tree/op8-defconfig-drivers
[base]: https://github.com/Xo666/mainline-instantnoodle
[pr5]: https://github.com/Xo666/mainline-instantnoodle/pull/5

## The boot image

[`build-images`](build-images) packs it: header v2, a gzip kernel, the DTB
in its own section at `0x01f00000`, page size 4096, kernel at `0x8000`,
ramdisk at `0x01000000`, tags at `0x100`. An image of that layout with this
kernel tree starts from `boot_a` on this phone. The boot partitions are
96 MiB.

```
DEVICE=instantnoodle KERNEL_OUT=$KERNEL_OUT bin/omamobile initramfs
KERNEL_OUT=$KERNEL_OUT device/instantnoodle/build-images      # $KERNEL_OUT/images/boot.img
```

The initramfs carries the builder's SSH public keys (its rescue SSH), so a
boot image built this way is for the builder's own phone.

## Firmware

Nothing of the vendor's is in this repository or in the device package.
linux-firmware supplies `qcom/a650_sqe.fw`, `qcom/a650_gmu.bin`, the
QCA6390 Bluetooth files and a Wi-Fi set. The device tree also asks for the
phone's own signed files, which come from its stock Android:

| File under `qcom/sm8250/OnePlus/` | For | In the stock system |
| --- | --- | --- |
| `a650_zap.mbn` | the GPU | `vendor`, `firmware/a650_zap.*` |
| `adsp.mbn`, `cdsp.mbn`, `slpi.mbn` | sound, compute, sensors | `modem`, `image/*.mdt` and `.bNN` |
| `venus.mbn` | video | `modem`, `image/venus.*` |

Without the zap shader the GPU doesn't start, so neither does the desktop.
The owner puts the files into `/usr/lib/firmware/updates/`, which the
kernel searches first and no package owns. They go in whole (one `.mbn` per
image, not split), since the loader follows only 40 links for a request.
Reading them from the phone's own partitions at boot, as the OnePlus 8T's
port does ([#1138](https://github.com/omamobile/omamobile/pull/1138)), is
open: on this phone `super` no longer holds the stock `vendor`.

## Known gaps

- **Suspend** is off (`10-instantnoodle-no-suspend.conf`) until a wake from
  s2idle has been tested.
- **Sound through a USB-C monitor**: the ADSP refuses to start the
  DisplayPort port (`0x6020`), so the UCM leaves it out. The picture works,
  4K at 30 Hz (two lanes).
- **Cameras**: the front (IMX471) and ultrawide (IMX481) cameras need
  libcamera 0.7.2-4.24, which has their sensor entries; without them every
  picture is flat grey. Colours are not calibrated. The ultrawide's driver
  has one mode, 4656x3496 at 7.5 frames/s.
- **Main camera** (IMX586): no driver, and its node in the device tree is
  commented out. The stock module's settings put the sensor in C-PHY mode
  on three trios (`0x0111` = 3, `0x0114` = 2, 19.2 MHz clock; 4000x3000 at
  30 frames/s and up), where the other two are four-lane D-PHY. This
  kernel's CAMSS takes D-PHY only. Two series on linux-media add C-PHY:
  David Heidelberg's (v9, 2026-06-17) and Anusha Arun Nandi's on top of it
  (2026-07-17), with SM8250 tables and tested on SM8250. It then needs a
  sensor driver, libcamera entries and the focus motor.
- **Positioning**: the GNSS receiver is in the external modem (SDX55M), so
  the Location tile says "No GNSS" until the modem runs. The Galaxy S20 FE
  has the same modem working ([its plan](../r8q/MODEM-PLAN.md)).
- **Proximity** (STK3310) and the compass (MMC5603) have kernel readings
  that nothing serves; the proximity threshold is not checked.
- **Shell animations** stutter: quickshell's main thread stays on the little
  cores at about 1 GHz. A utilisation clamp of 512 on that thread alone cut
  the longest block from 65-69 to 43 ms (launcher), 39-43 to 10 ms (quick
  settings) and 25-28 to 8 ms (recents). Not in the device package yet; its
  power cost is not measured.
- **Fingerprint reader**: no driver.
- **Modem**: no calls, texts or mobile data; the external SDX55M is not
  started.
- **Charging**: OnePlus's own fast charging (Warp) is not implemented. USB PD
  chargers and ordinary ones work.
- **Clock**: the PMIC's clock starts at 1970 and can't be set, so the time
  is right only once the network has given it.
- **Mesa**: `[omamobile]`'s build has no Adreno driver, so the root image is
  built with `--allow-missing "mesa vulkan-panfrost"` and takes Arch Linux
  ARM's Mesa.
  `mesa` is held back in the phone's `pacman.conf` (`IgnorePkg`), or the
  first newer `[omamobile]` build would replace it and stop the desktop.

## The root image

A contributor's build (docs/RELEASES.md §10), with the packages this phone
doesn't use left out of the import:

```
tools/local-key-init instantnoodle
tools/fetch-published out/instantnoodle/published
tools/build-packages --local instantnoodle --import <the packages it needs> packages/omamobile-device-instantnoodle
KERNEL_OUT=$KERNEL_OUT tools/build-rootfs --local instantnoodle --channel stable --allow-missing "mesa vulkan-panfrost"
```

On 2026-12-26 the published repository did not have the `aquamarine
0.16.0-2` that `rootfs/packages.pinned` lists yet, and nothing resolved
without it. Arch Linux ARM's own file (SHA-256 as pinned, its signature
good and kept) went into the local repository by hand.

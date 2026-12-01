# FieldMoisterOS

**M0 build recipe — first bootable USB installer prototype**

FieldMoisterOS is a lightweight, modular security, privacy, development, and digital-forensics Linux distribution.

## What this repository creates

- A 64-bit x86 PC (`amd64`) hybrid ISO.
- A live LXQt desktop that can run from USB.
- The Calamares graphical installer, with the GRUB/shim/LUKS packages it needs shipped on the ISO so **offline installs work**.
- A compact starter set of network and forensic utilities, plus opt-in tool modules via the `fmos` helper.
- A **Forensic Mode** boot entry that write-blocks every attached disk and disables automount.
- Baseline hardening: ufw firewall (deny inbound), Wi-Fi MAC randomization, Tor off until you ask for it, automatic security updates on installed systems.
- A GitHub Actions workflow that validates the config in seconds, builds the ISO, checks its contents, and publishes releases on `v*` tags.

## The `fmos` helper

```text
fmos info                     system, firewall, Tor, and forensic-mode status
fmos update                   apt update + full-upgrade
fmos module list              optional tool modules and install status
fmos module install osint     install a module (recon, web-audit, wireless-lab,
                              osint, forensics, privacy, developer, audit,
                              packet-analysis)
fmos tor on|off|status|check  control Tor and verify routing
fmos firewall status|on|off   manage ufw
fmos case new <name>          create ~/Cases/<date>-<name> with notes and hash log
fmos hash <file>...           timestamped SHA-256 + MD5 for evidence files
```

Module package lists live in `config/includes.chroot/usr/share/fieldmoisteros/modules/` and are checked against the Debian 13 archive on every CI run.

## Forensic Mode

Pick **Forensic Mode** in the boot menu (kernel parameter `fmos_forensic`). Every physical disk and partition, including drives plugged in later, is set read-only at the block layer, udisks automount is disabled, and swap is never used. This is a software write-block for preventing accidental changes; it does not replace a hardware write-blocker for evidential work. To mount ext4 read-only without replaying the journal: `sudo mount -o ro,noload /dev/sdX1 /mnt`.

This repository is a **build recipe**, not a prebuilt or hardware-tested ISO. The first build must complete and the resulting ISO must be tested in a virtual machine and on target hardware before it is described as a stable release.

## Base and package policy

M0 uses Debian 13 (Trixie) repositories only. We do not mix Kali, Parrot, CSI Linux, or third-party repositories into the base image. Tool families will be curated as separate modules and installed from maintained Debian packages or isolated environments. This keeps dependency resolution and security updates predictable.

## Build on a Debian 13 amd64 machine

A build host needs a working internet connection, root/sudo access, and several GB of free storage. A practical target is 25 GB free disk space. Building a compressed live image is storage- and CPU-intensive; a Chromebook with 4 GB RAM may struggle, so the included GitHub Actions workflow is the preferred first build route.

```bash
git clone https://github.com/streatsweaper67/FieldMoisterOS-M0.git
cd FieldMoisterOS-M0
./scripts/validate.sh   # optional: fast static checks (needs shellcheck, python3-yaml)
./build.sh
```

The script installs the Debian live-build prerequisites if they are missing, fills in default bootloader files, configures the live image, and runs the build. Expected output:

```text
output/fieldmoisteros-0.1.0-amd64.hybrid.iso
output/SHA256SUMS
```

## Build using GitHub Actions (recommended for a low-resource Chromebook)

Follow [BUILD-ON-CHROMEBOOK.md](docs/BUILD-ON-CHROMEBOOK.md) for exact Chromebook Terminal commands, GitHub authentication, repository creation, and ISO download steps. The workflow installs Node.js as well as the Debian live-build dependencies so GitHub JavaScript actions can run inside the Debian build container.

The first workflow run is a build test, not a signed public release. Do not install it on a machine containing important data until it has been tested.

## Flashing the ISO to USB

Use an 8 GB or larger USB drive (16 GB recommended). Writing an ISO to USB erases the USB drive.

- On Windows, macOS, or a supported Linux desktop, use a reputable image writer such as balenaEtcher or Raspberry Pi Imager in custom-image mode.
- Select the extracted `fieldmoisteros-0.1.0-amd64.hybrid.iso`, select the USB drive, and write it.
- Verify the image checksum before writing when possible:

```bash
sha256sum -c SHA256SUMS
```

A hybrid ISO is intended to boot from USB. Boot-menu keys and firmware requirements vary by computer. On Chromebooks, USB booting may require model-specific firmware/developer-mode configuration; this ISO does not bypass Chromebook firmware restrictions. Do not flash firmware or disable device protections without confirming the exact model and recovery path.

## M0 limitations

- **Architecture:** amd64 only. ARM Chromebooks and ARM PCs need a separate build configuration.
- **Hardware:** no Chromebook model has been certified yet.
- **Installer:** every CI build runs a full offline Calamares install in both UEFI and legacy BIOS virtual machines and boots the installed disk (see below). Encrypted (LUKS) installs and dual-boot "Install alongside" are not covered by the automated test yet; test them by hand before relying on them.
- **Security tooling:** this release includes a small baseline only. Larger Kali-style tool groups, privacy tooling, OSINT workflows, and forensic suites will be optional modules rather than all being installed by default.
- **Secure Boot:** live-build is configured to include signed UEFI boot components when available. Secure Boot behavior still needs testing on real hardware.

## Installing to disk

1. Boot the USB stick (or ISO in a VM) and pick **FieldMoisterOS ... Live**. Login, if asked, is `user` / `live`.
2. Double-click **Install FieldMoisterOS** on the desktop (or find it in the menu).
3. Go through Welcome, Location, Keyboard, Partitions, Users and Summary, then click **Install**. No network connection is needed: the bootloader and encryption packages come from the ISO.
4. When it finishes, reboot and remove the USB stick.

Requirements: 64-bit x86 PC, 2 GB RAM (4 GB recommended), **20 GB disk** (the installer refuses less than 15 GB). Choosing **Erase disk** deletes everything on the selected disk.

On the installed system: the first user you create has `sudo`, there is no root password, the firewall is on, Tor is off until `fmos tor on`, and Debian security updates install automatically. Other operating systems on the same machine (e.g. Windows) are added to the GRUB menu.

### Automated install test

`scripts/install-test.py` boots the ISO in QEMU with networking disabled, runs the shipped Calamares job sequence onto a blank 20 GB disk, then boots that disk on its own and checks it: FieldMoisterOS identity, no live-boot/Calamares leftovers, a clean dpkg state, working sudo, firewall, display manager, the final Debian apt sources, os-prober, no failed systemd units, and the right bootloader (shim + signed GRUB with a firmware boot entry on UEFI; grub-pc on BIOS).

```bash
sudo apt install qemu-system-x86 qemu-utils xorriso ovmf python3-yaml
./scripts/install-test.py output/fieldmoisteros-*.iso uefi
./scripts/install-test.py output/fieldmoisteros-*.iso bios
```

The only test-only changes are made inside the live session: Erase disk is preselected, the Users page is replaced by a scripted test user, and the installed system gets a serial console. Logs and screenshots of every installer page are uploaded as the `boot-test-logs` artifact. To re-run only the install tests against an existing build, use the **Install test (reuse ISO)** workflow with that build's run ID.

## Releasing a new version

```bash
./scripts/set-version.sh 0.2.0     # updates every versioned file
git commit -am "Release 0.2.0"
git tag v0.2.0 && git push && git push --tags
```

CI refuses to publish a release if the tag does not match the `VERSION` file.

## Project layout

```text
FieldMoisterOS-M0/
├── VERSION                         single source of truth for the version
├── build.sh                        local build entry point
├── auto/config                     live-build options
├── scripts/
│   ├── validate.sh                 package-name, shellcheck, YAML, .desktop checks
│   ├── boot-test.py                QEMU live-session boot test (normal + Forensic Mode)
│   ├── install-test.py             QEMU offline install test (UEFI + BIOS)
│   └── set-version.sh              version bump helper
├── config/
│   ├── package-lists/
│   │   ├── *.list.chroot           installed in the live system
│   │   └── *.list.binary           shipped in the ISO pool for offline installs
│   ├── hooks/normal/               branding, Plymouth, hardening
│   ├── bootloaders/                GRUB (UEFI) and isolinux (BIOS) menus
│   └── includes.chroot/            files copied into the image (fmos, modules,
│                                   Calamares, udev/systemd forensic mode, skel)
├── docs/
└── .github/workflows/build-iso.yml
```

## Safe-use statement

FieldMoisterOS is intended for lawful administration, defensive security, education, digital forensics, and assessments performed with authorization. Users are responsible for obtaining permission before testing systems or networks they do not own.

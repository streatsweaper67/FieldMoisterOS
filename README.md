# FieldMoisterOS

**M0 build recipe — first bootable USB installer prototype**

FieldMoisterOS is a lightweight, modular security, privacy, development, and digital-forensics Linux distribution.

## What this repository creates

- A 64-bit x86 PC (`amd64`) hybrid ISO.
- A live LXQt desktop that can run from USB.
- The Debian Calamares graphical installer, using Debian's settings package.
- A compact starter set of network and forensic utilities.
- A GitHub Actions workflow that builds the ISO and publishes it as a downloadable workflow artifact.

This repository is a **build recipe**, not a prebuilt or hardware-tested ISO. The first build must complete and the resulting ISO must be tested in a virtual machine and on target hardware before it is described as a stable release.

## Base and package policy

M0 uses Debian 13 (Trixie) repositories only. We do not mix Kali, Parrot, CSI Linux, or third-party repositories into the base image. Tool families will be curated as separate modules and installed from maintained Debian packages or isolated environments. This keeps dependency resolution and security updates predictable.

## Build on a Debian 13 amd64 machine

A build host needs a working internet connection, root/sudo access, and several GB of free storage. A practical target is 25 GB free disk space. Building a compressed live image is storage- and CPU-intensive; a Chromebook with 4 GB RAM may struggle, so the included GitHub Actions workflow is the preferred first build route.

```bash
git clone https://github.com/REPLACE_WITH_YOUR_ACCOUNT/FieldMoisterOS.git
cd FieldMoisterOS
chmod +x build.sh
./build.sh
```

The script installs the Debian live-build prerequisites if they are missing, configures the live image, and runs the build. Expected output:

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
- **Installer:** Calamares is included via Debian's live-image settings package; the first ISO must be boot-tested to confirm the launch entry and install path.
- **Security tooling:** this release includes a small baseline only. Larger Kali-style tool groups, privacy tooling, OSINT workflows, and forensic suites will be optional modules rather than all being installed by default.
- **Secure Boot:** live-build is configured to include signed UEFI boot components when available. Secure Boot behavior still needs testing on real hardware.

## Project layout

```text
FieldMoisterOS/
├── .github/workflows/build-iso.yml
├── auto/config
├── build.sh
├── config/
│   ├── includes.chroot/etc/os-release
│   ├── includes.chroot/etc/issue
│   ├── includes.chroot/usr/share/fieldmoisteros/motd.txt
│   └── package-lists/
│       ├── 00-core.list.chroot
│       ├── 10-desktop-installer.list.chroot
│       └── 20-field-basics.list.chroot
├── docs/
└── modules/
```

## Safe-use statement

FieldMoisterOS is intended for lawful administration, defensive security, education, digital forensics, and assessments performed with authorization. Users are responsible for obtaining permission before testing systems or networks they do not own.

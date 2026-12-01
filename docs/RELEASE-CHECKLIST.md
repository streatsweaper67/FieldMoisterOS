# M0 Release Gate

Do not label an image stable until each applicable item passes.

- [ ] GitHub Actions build completes without package resolution errors.
- [ ] ISO exists and `sha256sum -c SHA256SUMS` passes.
- [ ] ISO boots in a UEFI virtual machine.
- [ ] ISO boots in a legacy BIOS virtual machine if legacy boot is claimed.
- [ ] LXQt desktop starts and networking works.
- [ ] Calamares launcher opens and identifies the target disk correctly.
- [ ] Offline install (network unplugged) completes on both UEFI and legacy BIOS VMs.
- [ ] Forensic Mode: `blockdev --getro /dev/sda` prints 1 and the desktop does not automount.
- [ ] `fmos info`, `fmos module list`, and `fmos tor on` / `fmos tor check` work.
- [ ] Test installation succeeds on a disposable virtual disk.
- [ ] Installed system boots after reboot and can receive Debian security updates.
- [ ] Secure Boot tested on representative hardware before claiming support.
- [ ] Target Chromebook model compatibility separately tested before claiming Chromebook support.

# M0 Release Gate

Do not label an image stable until each applicable item passes.
Items marked (CI) are checked automatically on every build by `scripts/boot-test.py` and `scripts/install-test.py`; the rest still need a person.

- [ ] GitHub Actions build completes without package resolution errors.
- [ ] ISO exists and `sha256sum -c SHA256SUMS` passes.
- [ ] ISO boots in a UEFI virtual machine. (CI)
- [ ] ISO boots in a legacy BIOS virtual machine if legacy boot is claimed. (CI)
- [ ] LXQt desktop starts and networking works.
- [ ] Calamares launcher opens and identifies the target disk correctly.
- [ ] Offline install (network unplugged) completes on both UEFI and legacy BIOS VMs. (CI)
- [ ] Forensic Mode: `blockdev --getro /dev/sda` prints 1 and the desktop does not automount.
- [ ] `fmos info`, `fmos module list`, and `fmos tor on` / `fmos tor check` work.
- [ ] Test installation succeeds on a disposable virtual disk. (CI)
- [ ] Installed system boots after reboot (CI) and can receive Debian security updates (needs network; check `sudo apt update` by hand).
- [ ] Encrypted (LUKS) install boots and asks for the passphrase.
- [ ] Dual-boot: an existing Windows install shows up in the GRUB menu.
- [ ] Installed on at least one real laptop: Wi-Fi, sound, suspend/resume work.
- [ ] Secure Boot tested on representative hardware before claiming support.
- [ ] Target Chromebook model compatibility separately tested before claiming Chromebook support.

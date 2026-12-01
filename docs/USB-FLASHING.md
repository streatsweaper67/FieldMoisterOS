# Create a FieldMoisterOS USB installer

1. Download the `FieldMoisterOS-amd64-ISO` workflow artifact.
2. Extract the ZIP artifact.
3. Verify the checksum with `sha256sum -c SHA256SUMS` on Linux, or a trusted SHA-256 utility elsewhere.
4. Insert an 8 GB or larger USB drive. **All data on the selected drive will be erased.**
5. Use balenaEtcher or another reputable raw-image writer. Choose the `.iso` file and the USB drive, then write it.
6. Safely eject the drive and select it from the target computer's boot menu.
7. Choose the live option to try FieldMoisterOS, or launch the Calamares installer from the desktop to install it.

A bootable USB is not the same as guaranteed compatibility with every device. Check UEFI/BIOS support, CPU architecture, storage, graphics, Wi-Fi, Secure Boot, and Chromebook-specific firmware restrictions before installing.

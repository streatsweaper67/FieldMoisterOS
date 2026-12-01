#!/usr/bin/env bash
# Build the FieldMoisterOS live/installer ISO with Debian live-build.
set -Eeuo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

VERSION="$(tr -d '[:space:]' < VERSION)"
ISO="fieldmoisteros-${VERSION}-amd64.hybrid.iso"

if [[ "$(dpkg --print-architecture)" != "amd64" ]]; then
    echo "ERROR: FieldMoisterOS M0 currently builds amd64 images only." >&2
    exit 1
fi

if [[ "$(id -u)" -eq 0 ]]; then
    SUDO=""
else
    command -v sudo >/dev/null 2>&1 || { echo "ERROR: sudo is required." >&2; exit 1; }
    SUDO="sudo"
fi

# Install build prerequisites on a Debian host if they are missing.
DEPS=(live-build debootstrap xorriso squashfs-tools dosfstools mtools rsync apt-utils)
MISSING=()
for pkg in "${DEPS[@]}"; do
    dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q 'install ok installed' || MISSING+=("$pkg")
done
if (( ${#MISSING[@]} )); then
    echo "Installing build prerequisites: ${MISSING[*]}"
    $SUDO apt-get update
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${MISSING[@]}"
fi

# Fill in any bootloader files we do not override with live-build's defaults
# (no-clobber, so the FieldMoisterOS menus and themes always win).
for bl in isolinux grub-pc; do
    mkdir -p "config/bootloaders/$bl"
    cp -rn "/usr/share/live/build/bootloaders/$bl/." "config/bootloaders/$bl/"
done

FREE_GB=$(( $(df --output=avail -k . | tail -1) / 1024 / 1024 ))
if (( FREE_GB < 20 )); then
    echo "WARNING: only ${FREE_GB} GB free here; a full build needs about 20-25 GB." >&2
fi

mkdir -p output

echo "========== CONFIGURING FIELDMOISTEROS ${VERSION} =========="
$SUDO lb config

echo
echo "========== BUILDING DEBIAN TRIXIE ISO =========="
$SUDO lb build

FOUND=""
for candidate in "$ISO" "fieldmoisteros-${VERSION}-amd64.hybrid.iso" live-image-amd64.hybrid.iso; do
    if [[ -f "$candidate" ]]; then FOUND="$candidate"; break; fi
done
[[ -n "$FOUND" ]] || FOUND="$(find . -maxdepth 2 -type f -name '*.hybrid.iso' -not -path './output/*' -print -quit)"

if [[ -z "$FOUND" || ! -f "$FOUND" ]]; then
    echo "ERROR: No hybrid ISO was generated." >&2
    exit 1
fi

$SUDO mv -f "$FOUND" "output/$ISO"
$SUDO chown "$(id -u):$(id -g)" "output/$ISO"

( cd output && sha256sum "$ISO" > SHA256SUMS )

echo
echo "========== BUILD COMPLETED =========="
ls -lh output/
echo "Verify using: cd output && sha256sum -c SHA256SUMS"

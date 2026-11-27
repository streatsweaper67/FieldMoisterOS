#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

if [[ "$(dpkg --print-architecture 2>/dev/null || true)" != "amd64" ]]; then
  echo "ERROR: M0 currently builds amd64 images only. Use a Debian 13 amd64 builder." >&2
  exit 1
fi

if [[ ! -f /etc/debian_version ]]; then
  echo "ERROR: Use Debian 13 (Trixie) as the build environment." >&2
  exit 1
fi

if [[ "$(id -u)" -ne 0 ]]; then
  if ! command -v sudo >/dev/null 2>&1; then
    echo "ERROR: Run as root or install sudo." >&2
    exit 1
  fi
  SUDO=sudo
else
  SUDO=
fi

if ! command -v lb >/dev/null 2>&1; then
  echo "Installing live-build prerequisites..."
  $SUDO apt-get update
  $SUDO apt-get install -y live-build debootstrap xorriso squashfs-tools ca-certificates
fi

mkdir -p output

echo "Configuring FieldMoisterOS live image..."
$SUDO lb config

echo "Building FieldMoisterOS hybrid ISO..."
$SUDO lb build

ISO="fieldmoisteros-0.1.0-amd64.hybrid.iso"
FOUND=""
for candidate in fieldmoisteros-0.1.0-amd64.hybrid.iso live-image-amd64.hybrid.iso; do
  if [[ -f "$candidate" ]]; then
    FOUND="$candidate"
    break
  fi
done
if [[ -z "$FOUND" ]]; then
  FOUND="$(find . -maxdepth 2 -type f -name '*.hybrid.iso' -print -quit)"
fi
if [[ -z "$FOUND" || ! -f "$FOUND" ]]; then
  echo "ERROR: live-build completed without an expected hybrid ISO. Inspect the build log." >&2
  exit 1
fi

cp -f "$FOUND" "output/$ISO"
(
  cd output
  sha256sum "$ISO" > SHA256SUMS
)
echo
echo "Build completed. Output files:"
ls -lh output/
echo "Verify with: cd output && sha256sum -c SHA256SUMS"

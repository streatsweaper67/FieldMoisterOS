#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

if [[ "$(dpkg --print-architecture)" != "amd64" ]]; then
    echo "ERROR: FieldMoisterOS M0 currently builds amd64 images only." >&2
    exit 1
fi

if [[ "$(id -u)" -eq 0 ]]; then
    SUDO=""
else
    command -v sudo >/dev/null 2>&1 || {
        echo "ERROR: sudo is required." >&2
        exit 1
    }
    SUDO="sudo"
fi

if ! command -v lb >/dev/null 2>&1; then
    echo "ERROR: live-build is not installed." >&2
    exit 1
fi

mkdir -p output

echo "========== CONFIGURING FIELDMOISTEROS =========="
$SUDO lb config

echo
echo "========== BUILDING DEBIAN TRIXIE ISO =========="
$SUDO lb build

ISO="fieldmoisteros-0.1.0-amd64.hybrid.iso"
FOUND=""

for candidate in \
    fieldmoisteros-0.1.0-amd64.hybrid.iso \
    live-image-amd64.hybrid.iso; do
    if [[ -f "$candidate" ]]; then
        FOUND="$candidate"
        break
    fi
done

if [[ -z "$FOUND" ]]; then
    FOUND="$(find . -maxdepth 2 -type f -name '*.hybrid.iso' -print -quit)"
fi

if [[ -z "$FOUND" || ! -f "$FOUND" ]]; then
    echo "ERROR: No hybrid ISO was generated." >&2
    exit 1
fi

$SUDO mv -f "$FOUND" "output/$ISO"
$SUDO chown "$(id -u):$(id -g)" "output/$ISO"

(
    cd output
    sha256sum "$ISO" > SHA256SUMS
)

echo
echo "========== BUILD COMPLETED =========="
ls -lh output/
echo "Verify using: cd output && sha256sum -c SHA256SUMS"

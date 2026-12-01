#!/usr/bin/env bash
# Static checks that catch most broken builds in seconds instead of an hour:
#  - every package name exists in Debian 13 (trixie) for amd64
#  - shell scripts pass shellcheck
#  - Calamares YAML parses, .desktop files validate, hooks are executable
set -Eeuo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/.."

FAIL=0
fail() { echo "FAIL: $*"; FAIL=1; }

SUITE="trixie"
MIRROR="${MIRROR:-http://deb.debian.org/debian}"
CACHE="${TMPDIR:-/tmp}/fmos-pkgindex-$SUITE"

echo "== Package names (Debian $SUITE amd64)"
if [[ ! -s "$CACHE" ]]; then
    for comp in main contrib non-free non-free-firmware; do
        curl -fsSL "$MIRROR/dists/$SUITE/$comp/binary-amd64/Packages.xz" | xz -d
    done | awk '/^Package:/{print $2} /^Provides:/{sub(/^Provides: /,""); n=split($0,a,/, */); for(i=1;i<=n;i++){split(a[i],b," "); print b[1]}}' \
         | sort -u > "$CACHE"
fi
while IFS= read -r list; do
    while IFS= read -r pkg; do
        grep -qxF "$pkg" "$CACHE" || fail "$list: package '$pkg' not found in $SUITE"
    done < <(sed -e 's/#.*//' "$list" | tr -s ' \t' '\n' | sed '/^$/d')
done < <(find config/package-lists config/includes.chroot/usr/share/fieldmoisteros/modules \
            -type f \( -name '*.list.chroot' -o -name '*.list.binary' -o -name '*.list' \) | sort)

echo "== Shell scripts"
mapfile -t SCRIPTS < <( { echo build.sh; echo auto/config; ls scripts/*.sh;
    find config/hooks -type f -name '*.hook.*';
    find config/includes.chroot/usr/local/bin config/includes.chroot/usr/share/calamares/helpers -type f; } | sort -u)
if command -v shellcheck >/dev/null; then
    shellcheck -S warning "${SCRIPTS[@]}" || fail "shellcheck reported problems"
else
    echo "shellcheck not installed; skipping"
fi
for s in "${SCRIPTS[@]}"; do [[ -x "$s" ]] || fail "$s is not executable"; done

echo "== Calamares YAML"
python3 - <<'PY' || FAIL=1
import glob, sys, yaml
bad = 0
for f in sorted(glob.glob("config/includes.chroot/etc/calamares/**/*.conf", recursive=True)
                + glob.glob("config/includes.chroot/etc/calamares/branding/*/branding.desc")):
    try:
        yaml.safe_load(open(f))
    except Exception as e:
        print(f"FAIL: {f}: {e}"); bad = 1
sys.exit(bad)
PY

echo "== Desktop entries"
if command -v desktop-file-validate >/dev/null; then
    while IFS= read -r d; do
        out="$(desktop-file-validate "$d" 2>&1 | grep -v 'hint:' || true)"
        [[ -z "$out" ]] || fail "$out"
    done < <(find config/includes.chroot -name '*.desktop')
else
    echo "desktop-file-validate not installed; skipping"
fi

(( FAIL == 0 )) && echo "All checks passed." || { echo "Validation failed."; exit 1; }

#!/usr/bin/env bash
# Bump the FieldMoisterOS version everywhere it appears.
#   ./scripts/set-version.sh 0.2.0
set -Eeuo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/.."

NEW="${1:-}"
[[ "$NEW" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "usage: $0 X.Y.Z" >&2; exit 1; }
OLD="$(tr -d '[:space:]' < VERSION)"
[[ "$OLD" != "$NEW" ]] || { echo "Already at $NEW"; exit 0; }

mapfile -t FILES < <(git grep -lF "$OLD" -- VERSION auto config README.md docs | sort -u)
for f in "${FILES[@]}"; do
    sed -i "s/${OLD//./\\.}/${NEW}/g" "$f"
    echo "updated $f"
done
echo "Now at $NEW. Review with 'git diff', commit, then tag: git tag v$NEW && git push --tags"

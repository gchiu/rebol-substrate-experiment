#!/usr/bin/env bash
# check-frozen-s1.sh - mechanically enforce the frozen S1 substrate.
#
# 1. Each frozen file has the SHA-256 pinned below: the hashes of the files in the
#    approved freeze commit.  This needs no Git, so it also holds in a source
#    archive.
# 2. In a Git checkout also: the tag s1-frozen-v1 points at that commit, and the
#    files have not changed since.
#
# Exits 0 (with a success message) iff all that applies holds; otherwise exits 1
# with a clear error.

set -u

EXPECTED="f90496c26dc45c7a387d8fc8639cd2781507d3d2"
PINNED="\
7e9fa3dec94336e38812224a41c24ccbe5ac68f9df9f6e8d56b2ae7820a12fa4 s1.c
6eb27466395e90e278b8ff2e1a785bb95f76ab02b7aaefd0a39c8cdc2020af15 s1.h
2281faf06cb58efc03126e050fa4b1176af132626d485b59bec63026dcc956ec tests.c
27dc7af949fe67043efb5c729a539bfe91f51434bac3151416e706e9385df788 adversarial.c
d348bab2a047b77c39ec8308a0ee289e93c6e2c8ba0de1131d055844bb1cb4ed claims.c"
FROZEN_FILES=(
    s1.c
    s1.h
    tests.c
    adversarial.c
    claims.c
)

fail() {
    echo "ERROR: $1" >&2
    exit 1
}

cd "$(dirname "$0")" || fail "cannot enter the repository"

# 1. The frozen files must be, byte for byte, the ones that were approved.
if command -v sha256sum >/dev/null; then sum() { sha256sum "$1"; }
elif command -v shasum >/dev/null; then sum() { shasum -a 256 "$1"; }
else fail "neither sha256sum nor shasum is there to check the frozen files with"
fi
checked=0
while read -r want file; do
    [ -f "$file" ] || fail "frozen file $file is missing"
    have="$(sum "$file")" || fail "cannot read $file"
    [ "${have:0:64}" = "$want" ] || fail "frozen substrate modified: $file has SHA-256 ${have:0:64}, pinned is $want"
    checked=$((checked + 1))
done <<< "$PINNED"
[ "$checked" -eq "${#FROZEN_FILES[@]}" ] || fail "$checked of ${#FROZEN_FILES[@]} frozen files were checked"

# A source archive has no history to look at.  A .git that cannot be read is not
# an archive, and fails below.
if [ ! -e .git ]; then
    echo "OK: S1 substrate frozen at $EXPECTED; all $checked frozen files have their pinned hashes (no Git history here)."
    exit 0
fi

# 2. The tag must resolve to the exact approved freeze commit.
if ! resolved="$(git rev-parse 's1-frozen-v1^{commit}' 2>/dev/null)"; then
    fail "tag 's1-frozen-v1' does not exist or cannot be resolved"
fi
if [ "$resolved" != "$EXPECTED" ]; then
    fail "tag 's1-frozen-v1' resolves to $resolved, expected $EXPECTED"
fi

# 3. The frozen files must be byte-for-byte unchanged since the tag.
if ! git diff --quiet "$EXPECTED" -- "${FROZEN_FILES[@]}"; then
    echo "ERROR: frozen S1 files differ from tag 's1-frozen-v1' ($EXPECTED):" >&2
    git diff --stat "$EXPECTED" -- "${FROZEN_FILES[@]}" >&2
    fail "frozen substrate modified"
fi

echo "OK: S1 substrate frozen at $EXPECTED; all frozen files unchanged."

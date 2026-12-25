#!/bin/sh
# lean-install.sh DIR -- the pinned Lean for 64-bit Linux on x86, from its own release and checked against the hash
# in MODEL-PIN.  Says which directory to put in the PATH.
set -eu
H=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1"; D=$(cd "$1" && pwd)
v=$(awk '$1 == "toolchain" { sub(/.*:v/, "", $NF); print $NF }' "$H/MODEL-PIN"); hash=$(awk '$1 == "linux-x86" { print $NF }' "$H/MODEL-PIN")
curl -fsSL --retry 3 -o "$D/lean.tar.zst" "https://github.com/leanprover/lean4/releases/download/v$v/lean-$v-linux.tar.zst"
echo "$hash  $D/lean.tar.zst" | sha256sum -c - >&2
tar --zstd -xf "$D/lean.tar.zst" -C "$D"; rm "$D/lean.tar.zst"
echo "$D/lean-$v-linux/bin"

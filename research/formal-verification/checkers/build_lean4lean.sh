#!/bin/sh
# Build lean4lean, a second implementation of the Lean 4 kernel written in Lean,
# at the commit pinned to Lean v4.33.0. Use it with the Lean 4.33.1 toolchain on PATH.
# Usage: checkers/build_lean4lean.sh DIR   (DIR: a new, empty directory)
# Builds only the command-line checker, not lean4lean's metatheory proofs.
# Measured: 38 s with 12 CPUs, peak 1.7 GB of memory, 311 MB of disk.
set -eu
DIR=$1
COMMIT=61ff34ddcc852e9cec61a73f3e688b6b2011b78e      # "chore: bump Lean toolchain to v4.33.0", 2026-11-21
BATTERIES=4488d40d070b9700d4d5a6aa342f0d40c31b2a2d   # pinned by lean4lean's lake-manifest.json at COMMIT
git clone -q https://github.com/digama0/lean4lean.git "$DIR/lean4lean"
cd "$DIR/lean4lean"
git checkout -q "$COMMIT"
lake build lean4lean
[ "$(git -C .lake/packages/batteries rev-parse HEAD)" = "$BATTERIES" ] || { echo "unexpected batteries revision"; exit 2; }
echo "built: $DIR/lean4lean/.lake/build/bin/lean4lean"

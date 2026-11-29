#!/bin/sh
# view/tests/test_utf8_root.sh -- GV-PORT-1 Phase 3 regression test: the
# application root is a non-ASCII path (Latin and CJK: glon-ü-路径-root).
# The membership application loads, saves (temporary file, then replaced
# over the original) and reloads its data there, and images (PNG through
# Cairo, JPEG through libjpeg) are read from below it.  On Windows this
# exercises the UTF-8 -> UTF-16 file opening (gv_platform_fopen,
# gv_platform_replace_file, gv_sdl_fopen, Cairo's own opener); the same
# cases must pass on Linux and macOS.
#
# The root is a copy of the files the cases read, in a new temporary
# directory (TMPDIR, TEMP or TMP if set).
#
# Usage (from view/, or through make test-utf8-root): sh tests/test_utf8_root.sh
set -eu
cd "$(dirname "$0")/.." || exit 2
base=$(mktemp -d)
root="$base/glon-ü-路径-root"
trap 'st=$?; [ "$st" -eq 0 ] || echo "test_utf8_root: a case failed (exit $st), root $root" >&2; rm -rf "$base"' EXIT
mkdir -p "$root/view/build/intent6"
( cd .. && git ls-files -z -- view/glon view/data view/images view/tests/images glon lib '*.glon' | tar --null -T - -cf - ) | tar -xf - -C "$root"
for c in intent6-load intent6-new-edit intent6-reload intent6-delete; do
    ./build/test_gui_p2_4m "$root" "$c"
done
./build/test_gui_p2 "$root" intent5-image
printf 'utf8-root verified: membership load, save (replace), reload, delete and images under %s\n' "$root"

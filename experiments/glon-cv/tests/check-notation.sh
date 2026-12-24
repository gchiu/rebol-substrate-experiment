#!/bin/sh
# check-notation.sh -- the notation and its compiler: contracts, both targets
# against the notation executed directly, and times.  Needs no display and no
# GUI; run ./check.sh first (it writes build/contour.glon and the profile).
set -e
cd "$(dirname "$0")/.."
root=../..
libs="jupyter/prelude.glon demo/shop/strings.glon demo/shop/strings-ext.glon demo/shop/list.glon"
for t in kernel_test contract_test; do
    cc -std=c17 -fwrapv -O2 -include $root/build/profile/desktop-4m/glon_profile.h -I$root -w -o build/$t tests/$t.c \
        $root/r0_s1_runtime.c $root/r0_s1_session.c $root/r0_s1_show.c $root/build/profile/desktop-4m/s1_profile.c
done
# every routine that can be a masm word, whichever way the applications use it
python3 tools/methodc.py --plain=cv/left-pixel,cv/right-pixel,cv/up-pixel,cv/down-pixel,cv/trace common.method contour.method > build/contour_masm.glon
python3 tools/methodc.py --plain=cv/lines common.method hough.method > build/hough_masm.glon
for app in contour hough; do
    (cd $root && experiments/glon-cv/build/contract_test $libs experiments/glon-cv/build/${app}_masm.glon)
done
python3 tests/contracts.py build/kernel_test $root
python3 tests/differential.py build/kernel_test $root ${1:-600} ${2:-1}
python3 tests/timing.py build/kernel_test $root

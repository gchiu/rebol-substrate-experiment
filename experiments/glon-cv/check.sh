#!/bin/sh
# check.sh -- build both applications and their test programs (4M profile, the
# host's own sources unmodified) and compare them with RedCV's recorded results.
# Then press buttons in the middle of the work.  About two and a half minutes.
# build/profile (tests/profile.c) is for PERFORMANCE.md's table.
set -e
cd "$(dirname "$0")"
./build.sh
root=../..
make -s -C $root/view build/glon_demo_4m
cmd=$(make -n -W tests/glon_demo.c -C $root/view build/glon_demo_4m | grep 'tests/glon_demo.c' | tail -1)
for t in gui_test hough_test turns_test; do
    (cd $root/view && sh -c "$(echo "$cmd" | sed "s#-o build/glon_demo_4m#-o ../experiments/glon-cv/build/$t#; s#tests/glon_demo.c#../experiments/glon-cv/tests/$t.c#")" 2>/dev/null)
done
(cd $root/view && sh -c "$(echo "$cmd" | sed "s#-o build/glon_demo_4m#-o ../experiments/glon-cv/build/profile#; s#tests/glon_demo.c#../experiments/glon-cv/tests/profile.c#; s#src/gv_glon_host.c##")" 2>/dev/null)
python3 tests/parity.py build/gui_test $root "$@"
python3 tests/hough_parity.py build/hough_test $root "$@"
e=experiments/glon-cv
build/turns_test $root $e/build/hough_test.glon $e/images/square.pgm
build/turns_test $root $e/build/contour_test.glon $e/images/leaf.pgm

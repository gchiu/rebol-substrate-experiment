#!/bin/sh
# check.sh -- build the application and its test program (4M profile, the
# host's own sources unmodified) and compare it with RedCV's recorded results.
set -e
cd "$(dirname "$0")"
./build.sh
root=../..
make -s -C $root/view build/glon_demo_4m
cmd=$(make -n -W tests/glon_demo.c -C $root/view build/glon_demo_4m | grep 'tests/glon_demo.c' | tail -1 |
      sed 's#-o build/glon_demo_4m#-o ../experiments/glon-cv/build/gui_test#; s#tests/glon_demo.c#../experiments/glon-cv/tests/gui_test.c#')
(cd $root/view && sh -c "$cmd" 2>/dev/null)
python3 tests/parity.py build/gui_test $root "$@"

#!/bin/sh
# TASK-ITER-1: the real glon CLI with the optional loop module.
#   cli.sh GLON MODE      MODE: loop | loop,task | none (a build without it)
glon=$1; mode=$2; dir=$(dirname "$0")
fail() { echo "task-iter-cli ($mode): FAIL: $*"; exit 1; }
case "$mode" in
loop|loop,task)
    out=$("$glon" "$dir/loops.glon" 2>&1) || fail "loops.glon exited $?: $out"
    want=$(printf '499999500000\n385\n300\n1')
    [ "$out" = "$want" ] || fail "loops.glon printed [$out], want [$want]"
    if [ "$mode" = loop,task ]; then
        out=$("$glon" "$dir/tasks.glon" 2>&1) || fail "tasks.glon exited $?: $out"
        [ "$out" = 200000 ] || fail "tasks.glon printed [$out], want [200000]"
    fi ;;
none)
    # the module is optional: a build without MODULES=loop does not define it
    if out=$("$glon" "$dir/loops.glon" 2>&1); then fail "loops.glon ran without the module: $out"; fi
    ;;
*) fail "unknown mode" ;;
esac
echo "task-iter-cli ($mode): PASS"

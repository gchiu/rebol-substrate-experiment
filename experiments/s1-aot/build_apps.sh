#!/bin/sh
# build_apps.sh OUT [CC [SUFFIX [FLAGS]]] -- the programs of ../s1-fast/bench_apps.py on four backends:
#   OUT/frozen, OUT/fast   as ../s1-fast/build_apps.sh makes them
#   OUT/evaluator          native code for Glon's evaluator alone
#   OUT/package            the same and the application's own masm: recipes/*.aot
# The code images come from programs built with cc and run here, so CC may be a cross compiler.
set -eu
cd "$(dirname "$0")/../.."
H=experiments/s1-aot; mkdir -p "$1"; OUT=$(cd "$1" && pwd); CC=${2:-cc}; X=${3:-}; F=${4:-}
sh experiments/s1-fast/build_apps.sh "$OUT" "$CC" "$X" "$F"
mkdir -p "$OUT/recipes"
for r in $H/recipes/*.aot; do grep -v '^app' $r > "$OUT/recipes/$(basename $r)"; done
one() {  # KIND RECIPE
    d=$OUT/work/$1-$(basename "$2" .aot)
    sh $H/aot.sh build "$2" "$d" --cc "$CC" --flags "$F" --suffix "$X" > "$d.log" 2>&1 || { cat "$d.log"; return 1; }
    mkdir -p "$OUT/$1"; cp -r "$d"/* "$OUT/$1/"; rm -f "$OUT/$1/blocks.h"
}
mkdir -p "$OUT/work"; bad=0
R=$PWD; CC1=${HOSTCC:-cc}; . $H/translator.sh; need_translator "$OUT/work"                  # once, for all
for r in $H/recipes/*.aot; do
    one evaluator "$OUT/recipes/$(basename $r)" & a=$!
    one package $r & b=$!
    wait $a || bad=1; wait $b || bad=1
done
exit $bad

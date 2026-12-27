#!/bin/sh
# bootstrap.sh OUT
# The compiler compiles itself.  $GLON is OUT/glon of ../build.sh, or a faster one of the same profile.  No Python.
#
#   stage 1   the core, compiled by the compiler that the evaluator runs
#   stage 2   the core, compiled by stage 1
#   stage 3   the core, compiled by stage 2
#
# Stages 2 and 3 have to be the same file, byte for byte.  Then stage 2 compiles the programs, and the sources that must be refused, as the evaluated
# compiler does: the same output, report and exit.  OUT/result has a line for each step.
#
# The core is sealed: every function of it, `g2m/seal`, is overwritten where it is, by its compiled form or by an error.  So the evaluator has nothing left
# of the core that it could run instead.  driver.glon is not compiled: files, the order of the steps, memory for tables, SHA-256 and what is said.
set -eu
[ -n "${GLON:-}" ] && [ $# = 1 ] || { sed -n '2,3s/^# //p' "$0" >&2; exit 2; }
S=$(cd "$(dirname "$0")" && pwd); H=$(dirname "$S"); LIB=$(cd "$H/../../demo/shop" && pwd); mkdir -p "$1"; O=$(cd "$1" && pwd)
: > "$O/result"; say() { echo "$*" | tee -a "$O/result"; }; bad=0
"$S/core-source" > "$O/core.glon"
core() { "$H/glon-to-masm" "$O/core.glon" "$1" --with "$LIB/strings.glon" --with "$LIB/strings-ext.glon" --with "$H/base.glon" --sealed-for "$H/driver.glon"; }

say "stage 1: $(core "$O/stage-1.glon" | tail -n 1)"
"$S/make-compiled" "$O/stage-1.glon" "$O/compiler-1" > "$O/said"
say "stage 2: $(COMPILED=$O/compiler-1 core "$O/stage-2.glon" | tail -n 1)"
"$S/make-compiled" "$O/stage-2.glon" "$O/compiler-2" > "$O/said"
say "stage 3: $(COMPILED=$O/compiler-2 core "$O/stage-3.glon" | tail -n 1)"
cmp "$O/stage-2.glon" "$O/stage-3.glon" && say "stages 2 and 3 are the same file" || { say "BAD stages 2 and 3 differ"; bad=1; }
cmp "$O/stage-1.glon" "$O/stage-2.glon" && say "stages 1 and 2 are the same file" || { say "BAD stages 1 and 2 differ"; bad=1; }

functions=$(grep -c '^[^ ;"]*: func \[' "$O/core.glon"); sealed=$(grep -c '^g2m/seal [^ ]*\.table :' "$O/stage-2.glon")
[ "$functions" = "$sealed" ] && say "all $functions functions of the core are sealed" || { say "BAD $functions functions in the core, $sealed sealed"; bad=1; }

# what each compiler makes of a source, and says, and its exit
one() { code=0; "$H/glon-to-masm" "$1" "$2.glon" > "$2.said" 2>&1 || code=$?; echo "exit $code" >> "$2.said"; }
mkdir -p "$O/evaluated" "$O/compiled"; same=0; refused=0
for source in "$H"/programs/*.glon "$H"/refused/*.glon; do
    name=$(basename "$source" .glon); rm -f "$O/evaluated/$name".* "$O/compiled/$name".*
    one "$source" "$O/evaluated/$name" & (export COMPILED="$O/compiler-2"; one "$source" "$O/compiled/$name") & wait
    # where Glon says that it stopped, there are addresses and the name of a directory: only the reason is compared
    a=$(sed '/^\[dump\]/d; s#/tmp/[^ :]*##g' "$O/evaluated/$name.said"); b=$(sed '/^\[dump\]/d; s#/tmp/[^ :]*##g' "$O/compiled/$name.said")
    if [ "$a" != "$b" ]; then say "BAD $name: said another thing"; bad=1
    elif [ -f "$O/evaluated/$name.glon" ] || [ -f "$O/compiled/$name.glon" ]; then
        if cmp "$O/evaluated/$name.glon" "$O/compiled/$name.glon"; then same=$((same + 1)); else say "BAD $name: another output"; bad=1; fi
    else refused=$((refused + 1)); fi
done
say "programs: $same with the same output, $refused refused in the same words"
[ $same -gt 0 ] && [ $refused -gt 0 ] || bad=1
(cd "$O" && sha256sum core.glon stage-1.glon stage-2.glon stage-3.glon) | tee -a "$O/result"
[ $bad = 0 ] && say "all right" || say "NOT right"
exit $bad

#!/bin/sh
# aot.sh build RECIPE OUT [--cc CC] [--flags FLAGS] [--suffix .exe] [--lean WORK]
# aot.sh check RECIPE OUT [--suffix .exe]
#
# build: a program with native code for Glon's evaluator and for the masm of its applications.  Needs a C compiler, sh and make: no Python.
# The translation is always made again from the sources, never kept: a host that writes its code down is built and runs each application, the translator in
# Glon makes OUT/blocks.h (translator.sh says with what), and the program is compiled with it.  Then the program runs each application itself and must say that
# its translation is current (not with a cross compiler).
#
# --lean WORK, a directory made by lean-setup.sh: also have Lean compare the translation with the proved one (prove-blocks.sh, FORMAL.md) before anything is
# compiled.
#
# check: is the program in OUT still what the sources give?  Makes the translation again, elsewhere, and compares.  Changes nothing.  Exits 1 and says what is
# stale.
#
# A RECIPE is a text file; paths are from the repository's root, and words are separated by spaces, without quotes:
#   program NAME
#   profile NAME                 of profiles/, or default
#   source  FILE...              all but s1.c
#   flags   FLAG...              for the C compiler
#   app     NAME ARGUMENT...     how the program loads an application; one line each, any number
#
# aot.py does the same in Python, with translate.py.  compare-aot.py compares them.
set -eu
stop() { echo "aot: $*" >&2; exit 1; }
usage() { sed -n '2,3s/^# //p' "$0" >&2; exit 2; }
H=$(cd "$(dirname "$0")" && { pwd -W 2> /dev/null || pwd; }); R=$(cd "$H/../.." && { pwd -W 2> /dev/null || pwd; }); CC1=${HOSTCC:-cc}; CC=cc FLAGS= X= LEAN=; what=${1:-}
[ $# -ge 3 ] || usage
recipe=$2; OUT=$3; shift 3
while [ $# -gt 0 ]; do
    [ $# -ge 2 ] || usage
    case $1 in --cc) CC=$2 ;; --flags) FLAGS=$2 ;; --suffix) X=$2 ;; --lean) LEAN=$(cd "$2" && pwd) ;; *) usage ;; esac; shift 2
done
case $what in build|check) ;; *) usage ;; esac
[ -f "$recipe" ] || stop "there is no recipe $recipe"
W=$(mktemp -d "${TMPDIR:-/tmp}/aot-XXXXXX"); GONE=; trap 'rm -rf "$W"; [ -z "$GONE" ] || rm -f "$GONE"' EXIT; trap 'exit 1' HUP INT TERM
. "$H/translator.sh"

# ---- the recipe
tr -d '\r' < "$recipe" | sed 's/#.*//' > "$W/recipe"
bad=$(awk 'NF && ($1 !~ /^(program|profile|source|flags|app)$/ || NF < 2 || /["\\'\''`$*?]/) { print NR ": " $0; exit }' "$W/recipe"); [ -z "$bad" ] || stop "$recipe:$bad"
field() { awk -v k="$1" '$1 == k { $1 = ""; print }' "$W/recipe" | tr '\n' ' '; }
program=$(field program | awk '{ print $1 }'); profile=$(field profile | awk '{ print $1 }'); SOURCE=$(field source); GIVEN=$(field flags)
[ -n "$program" ] && [ -n "$(echo $SOURCE)" ] || stop "$recipe: needs program and source"
sed -n 's/^[ 	]*app[ 	][ 	]*//p' "$W/recipe" > "$W/apps"
cd "$R"; case $OUT in /*|?:*) ;; *) OUT=$OLDPWD/$OUT ;; esac

# ---- the S1 of its profile
S1=$R/s1.c; IN=
if [ "${profile:-default}" != default ]; then sh scripts/glon-profile.sh "profiles/$profile.profile" "$W/profile" > /dev/null; S1=$W/profile/s1_profile.c; IN=$W/profile/glon_profile.h; fi
# compile COMPILER OUTPUT WORDS...: COMPILER may be several words, as "zig cc"
compile() { comp=$1; to=$2; shift 2; $comp -std=gnu17 -fwrapv -w -I. ${IN:+-include "$IN"} "$@" "-DS1_FROZEN_SOURCE=\"$S1\"" -o "$to" || stop "$to: the C compiler failed"; [ -s "$to" ] || stop "$to was not made"; }
libraries() {                                                    # the command line looks for glon-lib beside itself
    libs="prelude binding strings strings-ext"; to=$1                # and what each module that the recipe compiles in reads
    for m in $(echo "$GIVEN" | tr ' ' '\n' | sed -n 's/^-DGLON_MODULE_//p' | tr 'A-Z' 'a-z'); do libs="$libs $m"; [ "$m" != file ] || libs="$libs file-stream"; done
    mkdir -p "$to/glon-lib"; for m in $libs; do make -s "glon-lib/$m.glon" || stop "no glon-lib/$m.glon"; cp "glon-lib/$m.glon" "$to/glon-lib/"; done
}

# ---- the translation, from the sources as they are
compile "$CC1" "$W/evaluator" -O1 $GIVEN "$H/evaluator.c" r0_s1_runtime.c r0_s1_session.c r0_s1_show.c "$H/code_dump.c"
S1_DUMP=$W/evaluator.txt "$W/evaluator" > /dev/null; [ -s "$W/evaluator.txt" ] || stop "the evaluator's code was not written down"
set -- "$W/blocks.h" --evaluator "$W/evaluator.txt"
if [ -s "$W/apps" ]; then
    compile "$CC1" "$W/host" -O2 $GIVEN $SOURCE "$H/code_dump.c"; libraries "$W"
    while read -r name args; do
        S1_DUMP=$W/$name.txt "$W/host" $args > "$W/said" 2>&1 < /dev/null || { tail -20 "$W/said" >&2; stop "$name does not run"; }
        [ -s "$W/$name.txt" ] || stop "the code of $name was not written down"
        set -- "$@" "$name=$W/$name.txt"
    done < "$W/apps"
fi
need_translator "$W" || stop "no translator"
said=$(translate "$@") || stop "no translation"
new=$(name_in "$W/blocks.h"); echo "translation $said"
old=$OUT/blocks.h; P=$OUT/$program$X
id_in() { LC_ALL=C grep -a -o 's1-aot-id:[0-9a-f]\{16\}' "$1" 2> /dev/null | head -1 | cut -d: -f2; }

if [ "$what" = check ]; then
    bad=0; stale() { echo "STALE: $*"; bad=1; }
    if [ ! -f "$old" ]; then stale "there is no $old"; elif ! cmp -s "$old" "$W/blocks.h"; then stale "$old is not what the sources give now"; fi
    has=$(id_in "$P"); [ "$has" = "$new" ] || stale "$P has translation ${has:-none}; the sources give $new"
    [ $bad = 0 ] || exit 1
    echo "current: $P"; exit 0
fi

# ---- the program
mkdir -p "$OUT"; rm -f "$P"; GONE=$P                              # neither one from before nor one that fails below may be taken for a good one
if [ ! -f "$old" ]; then echo "blocks.h made"; cp "$W/blocks.h" "$old"; elif cmp -s "$old" "$W/blocks.h"; then echo "blocks.h unchanged"; else echo "blocks.h made again"; cp "$W/blocks.h" "$old"; fi
[ -z "$LEAN" ] || sh "$H/prove-blocks.sh" "$LEAN" "$old"
compile "$CC" "$P" -O2 $FLAGS $GIVEN $SOURCE "-DS1_AOT_BLOCKS=\"$old\"" "$H/s1_aot.c"; libraries "$OUT"
[ "$(id_in "$P")" = "$new" ] || stop "the program does not have the translation just made"
if [ "$CC" = "$CC1" ]; then                                       # not with a cross compiler
    while read -r name args; do
        rm -f "$W/log"; S1_AOT_REPORT=1 S1_AOT_LOG=$W/log "$P" $args > "$W/said" 2>&1 < /dev/null || { tail -20 "$W/said" >&2; stop "$name does not run in $P"; }
        first=$(head -1 "$W/log" 2> /dev/null || true); printf '  %-12s %s\n' "$name" "${first#s1-aot: }"
        # current, and by this application's blocks if it has masm of its own
        case $first in "s1-aot: current"*) ;; *) cat "$W/log" >&2 || true; stop "$name does not use its translation" ;; esac
        if grep -q 'masm:' "$W/log" && ! grep -q 'masm: 0' "$W/log" && ! grep -q "nearest to $name:" "$W/log"; then cat "$W/log" >&2; stop "$name does not use its own translation"; fi
    done < "$W/apps"
fi
GONE=; echo "built $P"

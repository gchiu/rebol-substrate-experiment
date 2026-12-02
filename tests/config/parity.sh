#!/bin/sh
# tests/config/parity.sh -- GPK-2 C3: a configuration-file build produces the
# same bytes as the equivalent direct build.
#   sh tests/config/parity.sh [--no-wasm]
# For every native-cli combination in config/validated.list (and the samples
# that set CFLAGS) it builds glon directly (make glon MODULES=... MEM_PROFILE=...)
# and through a configuration file (make CONFIG=... config-build), touching
# glon.c before each build so both really relink, and compares the sha256 of
# ./glon and of every staged glon-lib/*.glon.  With emcc available it does the
# same for the WASM targets.  Run from a clean tree; it changes only build
# outputs (./glon, glon-lib/, build/, .glon-config); the WASM modules it
# rebuilds (some are tracked) are restored afterwards.
set -u
cd "$(dirname "$0")/../.."
WASM=1; [ "${1:-}" = --no-wasm ] && WASM=0
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-parity.XXXXXX")
pass=0; fail=0
# h FILE...: one hash of the files (glon and the libraries a build stages)
h() { for f in "$@"; do sha256sum "$f"; done 2>/dev/null | sha256sum | cut -c1-16; }
kvv() { awk -F= -v k="$2" '/^[ \t]*#/ { next } $1 == k { sub(/^[^=]*=/, ""); v = $0 } END { print v }' "$1"; }
one() {  # one LABEL "DIRECT MAKE ARGS" CONFIGFILE
    touch glon.c
    eval "make glon $2" > "$tmp/direct.log" 2>&1 || { echo "  FAIL: $1: direct build failed (see $tmp/direct.log)"; fail=$((fail + 1)); return; }
    od=$(eval "make -s --no-print-directory glon-outputs $2")
    hd=$(h $od); gd=$(sha256sum ./glon | cut -c1-16)
    touch glon.c
    make CONFIG="$3" config-build > "$tmp/config.log" 2>&1 || { echo "  FAIL: $1: config build failed (see $tmp/config.log)"; fail=$((fail + 1)); return; }
    oc=$(make -s --no-print-directory glon-outputs CONFIG="$3" 2>/dev/null)
    hc=$(h $od); gc=$(sha256sum ./glon | cut -c1-16)
    # GPK-2 L2: a configuration build may stage further libraries; they must be
    # exactly its own, each identical to its catalogue source
    extra=; for f in $oc; do case " $od " in *" $f "*) ;; *) extra="$extra $f" ;; esac; done
    bad=; for f in $extra; do n=$(basename "$f" .glon); src=$(kvv "config/libraries/$n.library" PATH)
        [ -n "$src" ] && cmp -s "$f" "$src" || bad="$bad $f"; done
    for f in $od; do case " $oc " in *" $f "*) ;; *) bad="$bad (missing $f)" ;; esac; done
    if [ "$hd" = "$hc" ] && [ -z "$bad" ]; then echo "  ok: $1: glon $gd, glon + libraries $hd identical${extra:+; staged as well:$extra}"; pass=$((pass + 1))
    else echo "  FAIL: $1: direct $gd/$hd, config $gc/$hc${bad:+; staged libraries wrong:$bad}"; fail=$((fail + 1)); fi
}
echo "== native-cli: direct build vs configuration file"
grep '^COMBO=native-cli:' config/validated.list | while IFS=: read -r t p c ev; do
    echo "$p|$c"
done > "$tmp/list"
while IFS='|' read -r p c; do
    printf 'TARGET=native-cli\nPROFILE=%s\nCAPABILITIES=%s\n' "$p" "$(echo "$c" | tr ',' ' ')" > "$tmp/$p-$c.config"
    one "$p {$c}" "MODULES=$c MEM_PROFILE=$p" "$tmp/$p-$c.config"
done < "$tmp/list"
# MODULES order does not matter to the binary
printf 'PROFILE=constrained\nCAPABILITIES=file http\n' > "$tmp/order.config"
one "constrained {http,file} (direct order reversed)" "MODULES=http,file MEM_PROFILE=constrained" "$tmp/order.config"
# a sample with CFLAGS
one "sample worlds-base (CFLAGS -O2)" "MODULES=file,http,task,loop MEM_PROFILE=server-https CFLAGS=-std=c17\ -fwrapv\ -O2\ -g" config/samples/worlds-base.config
# the default
one "default (make glon / samples/default.config)" "" config/samples/default.config

if [ $WASM = 1 ] && command -v emcc >/dev/null 2>&1; then
    echo "== WASM targets: direct goal vs configuration file"
    # some WASM outputs are tracked in git: keep the working copies and put them back
    for f in standalone/glon.wasm demo/shop/glon.wasm demo/shop/glon-live.wasm demo/shop/glon-kaka.wasm; do
        [ -f "$f" ] && cp -p "$f" "$tmp/saved-$(echo "$f" | tr / _)"
    done
    for s in wasm-standalone:standalone/glon.wasm wasm-shop:demo/shop/glon.wasm wasm-live:demo/shop/glon-live.wasm wasm-kaka:demo/shop/glon-kaka.wasm; do
        n=${s%%:*}; f=${s#*:}
        touch standalone/glon.c; make "$f" > "$tmp/wd.log" 2>&1 || { echo "  FAIL: $n direct"; fail=$((fail + 1)); continue; }
        a=$(sha256sum "$f" | cut -c1-16)
        touch standalone/glon.c; make CONFIG="config/samples/$n.config" config-build > "$tmp/wc.log" 2>&1 || { echo "  FAIL: $n config"; fail=$((fail + 1)); continue; }
        b=$(sha256sum "$f" | cut -c1-16)
        [ "$a" = "$b" ] && { echo "  ok: $n: $f $a identical"; pass=$((pass + 1)); } || { echo "  FAIL: $n: $a vs $b"; fail=$((fail + 1)); }
    done
    for f in standalone/glon.wasm demo/shop/glon.wasm demo/shop/glon-live.wasm demo/shop/glon-kaka.wasm; do
        s="$tmp/saved-$(echo "$f" | tr / _)"; [ -f "$s" ] && cp -p "$s" "$f"
    done
else
    echo "== WASM targets: skipped (no emcc; source emsdk_env.sh)"
fi
echo "GLON_CONFIG_PARITY $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass identical, $fail failed)"
[ $fail = 0 ]

#!/bin/sh
# tests/config/manifest_test.sh -- GPK-2 C5: build manifests and
# reproducibility.  For a set of native samples:
#   - make CONFIG=F config-check config-build writes manifest.glon with every
#     required field, and the glon it built loads the manifest as Glon data;
#   - a second, relinked config-build gives an identical manifest (same
#     output hashes: the build is reproducible);
#   - the equivalent direct build (make glon MODULES=... MEM_PROFILE=...
#     [CFLAGS=...]) gives the bytes the manifest records;
#   - make CONFIG=F config-verify: current for the last build, stale (the
#     changed output named) for an earlier one whose glon was replaced;
#   - make glon without CONFIG writes no manifest.
# With emcc available, the same for the four WASM targets (with
# GLON_WASM_VALIDATION=FILE the manifests record that result).  An invalid
# WASM selection stops config-build with its diagnostic.
# GPK2_EXPECT_CLEAN=1 (CI) also requires a clean tree for every build and
# record "reproducible" for supported combinations ("development
# (unvalidated combination)" otherwise, e.g. desktop-loop).
# It rebuilds ./glon many times; run it on a runner (make config-manifest-test).
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-manifest.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
fld() { sed -n "s/^    $2: \"\(.*\)\"\$/\1/p" "$1" | head -1; }
outs() { grep '^    output: ' "$1"; }
FIELDS="config-hash config-file target target-kind make-goal profile capabilities modules lib-chain lib-on-demand platform status record catalogue-sha256 source-commit source-dirty frozen-s1 host build-flags budget"

check_fields() {  # check_fields LABEL MANIFEST
    miss=
    grep -q '^glon-build-manifest: \[$' "$2" && grep -q '^    format: 1$' "$2" || miss="$miss header"
    for k in $FIELDS; do grep -q "^    $k: \"" "$2" || miss="$miss $k"; done
    outs "$2" | grep -q . || miss="$miss output"
    outs "$2" | grep -q '"missing" 0\]' && miss="$miss (an output is missing)"
    [ "$(fld "$2" frozen-s1 | cut -d' ' -f1)" = pass ] || miss="$miss frozen-s1=pass"
    if [ "${GPK2_EXPECT_CLEAN:-0}" = 1 ]; then
        [ "$(fld "$2" source-dirty)" = no ] || miss="$miss source-dirty=no($(fld "$2" source-dirty))"
        if [ "$(fld "$2" status)" = supported ]; then want=reproducible; else want="development ($(fld "$2" status) combination)"; fi
        [ "$(fld "$2" record)" = "$want" ] || miss="$miss record=$want($(fld "$2" record))"
    fi
    [ -z "$miss" ] && ok "$1: manifest fields complete ($(fld "$2" record))" || bad "$1: manifest lacks:$miss"
}

manifest_of() { sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$1" | tail -1; }

echo "== native-cli: manifest, rebuild, direct build"
for s in default standard server desktop-loop https-g3 worlds-base; do
    f=config/samples/$s.config
    touch glon.c
    make --no-print-directory CONFIG="$f" config-check config-build > "$tmp/$s-1.log" 2>&1 || { bad "$s: config-check config-build failed: $(tail -3 "$tmp/$s-1.log" | tr '\n' ' ')"; continue; }
    m=$(manifest_of "$tmp/$s-1.log"); [ -f "$m" ] || { bad "$s: no manifest reported"; continue; }
    cp "$m" "$tmp/$s-1.glon"; cp "$m" "$tmp/manifest-$s.glon"
    check_fields "$s" "$tmp/$s-1.glon"
    case $(fld "$tmp/$s-1.glon" budget) in code_free=*) grep -q '^    budget-result: "ok"$' "$tmp/$s-1.glon" && ok "$s: budget recorded" || bad "$s: budget result not ok" ;; *) bad "$s: budget not recorded" ;; esac
    # the manifest is Glon data: the glon just built loads it
    if ./glon "$tmp/$s-1.glon" > "$tmp/$s-load.log" 2>&1; then ok "$s: glon loads the manifest"
    else bad "$s: glon cannot load the manifest: $(head -3 "$tmp/$s-load.log" | tr '\n' ' ')"; fi
    # a relinked build of the same configuration: identical manifest
    touch glon.c
    make --no-print-directory CONFIG="$f" config-build > "$tmp/$s-2.log" 2>&1 || { bad "$s: second config-build failed"; continue; }
    cp "$(manifest_of "$tmp/$s-2.log")" "$tmp/$s-2.glon"
    if cmp -s "$tmp/$s-1.glon" "$tmp/$s-2.glon"; then ok "$s: rebuild gives an identical manifest ($(outs "$tmp/$s-1.glon" | wc -l | tr -d ' ') outputs)"
    else bad "$s: rebuild differs: $(diff "$tmp/$s-1.glon" "$tmp/$s-2.glon" | grep '^[<>]' | head -4 | tr '\n' ' ')"; fi
    # the equivalent direct build: the bytes the manifest records
    d=$(dirname "$m"); mods=$(sed -n 's/^MODULES=//p' "$d/resolved.config"); prof=$(sed -n 's/^PROFILE=//p' "$d/resolved.config"); cf=$(sed -n 's/^CFLAGS=//p' "$d/resolved.config")
    touch glon.c
    if [ -n "$cf" ]; then make --no-print-directory glon MODULES="$mods" MEM_PROFILE="$prof" CFLAGS="$cf" > "$tmp/$s-d.log" 2>&1
    else make --no-print-directory glon MODULES="$mods" MEM_PROFILE="$prof" > "$tmp/$s-d.log" 2>&1; fi || { bad "$s: direct build failed"; continue; }
    od=$(make -s --no-print-directory glon-outputs MODULES="$mods" MEM_PROFILE="$prof")
    diffs=$(outs "$tmp/$s-1.glon" | sed 's/^    output: \["\([^"]*\)" "\([0-9a-f]*\)".*/\1 \2/' | while read -r p h; do
        case " $od " in
        *" $p "*) [ "$(sha256sum "$p" | cut -d' ' -f1)" = "$h" ] || printf '%s ' "$p" ;;
        *)  # a library only the configuration stages (L2): the catalogue source's bytes
            n=$(basename "$p" .glon); src=$(sed -n 's/^PATH=//p' "config/libraries/$n.library" 2>/dev/null)
            [ -n "$src" ] && [ "$(sha256sum "$src" | cut -d' ' -f1)" = "$h" ] || printf '%s(staged) ' "$p" ;;
        esac; done)
    [ -z "$diffs" ] && ok "$s: direct build (MODULES=$mods MEM_PROFILE=$prof${cf:+ CFLAGS=$cf}) has the recorded bytes" || bad "$s: direct build differs in: $diffs"
done

echo "== config-verify: a later build makes an earlier manifest stale"
# the loop built worlds-base last (its direct build has the recorded bytes)
make -s --no-print-directory CONFIG=config/samples/worlds-base.config config-verify > "$tmp/v1.log" 2>&1 \
  && grep -q '^MANIFEST=current' "$tmp/v1.log" && ok "worlds-base, built last: MANIFEST=current (exit 0)" || bad "worlds-base verify: $(tail -2 "$tmp/v1.log" | tr '\n' ' ')"
if make -s --no-print-directory CONFIG=config/samples/default.config config-verify > "$tmp/v2.log" 2>&1; then bad "default verify passed after another build replaced glon"
else grep -q '^CHANGED glon$' "$tmp/v2.log" && grep -q '^MANIFEST=stale' "$tmp/v2.log" && ok "default, replaced since: CHANGED glon, MANIFEST=stale (exit 1)" || bad "default verify: $(tail -2 "$tmp/v2.log" | tr '\n' ' ')"; fi
grep -q '^;; the outputs below are current only while their hashes match' "$tmp/manifest-default.glon" && ok "the manifest says how to check it is current" || bad "no config-verify note in the manifest"

echo "== the default build writes no manifest"
make -n --no-print-directory glon 2>/dev/null | grep -q 'glon-config.sh manifest' && bad "make glon runs the manifest step" || ok "make glon (no CONFIG) has no manifest step"

echo "== an invalid WASM selection stops config-build"
printf 'TARGET=wasm-live\nCFLAGS=-O2\n' > "$tmp/bad-wasm.config"
if make --no-print-directory CONFIG="$tmp/bad-wasm.config" CONFIG_NO_HOST_CHECKS=1 config-build > "$tmp/bad-wasm.log" 2>&1; then bad "CFLAGS on wasm-live was built"
else grep -q "CFLAGS does not apply to WASM target 'wasm-live'" "$tmp/bad-wasm.log" && ok "CFLAGS on wasm-live refused with its diagnostic" || bad "wasm refusal text: $(head -5 "$tmp/bad-wasm.log" | tr '\n' ' ')"; fi

if command -v "${EMCC:-emcc}" >/dev/null 2>&1; then
    echo "== WASM targets: manifest and direct build"
    for f in standalone/glon.wasm demo/shop/glon.wasm demo/shop/glon-live.wasm demo/shop/glon-kaka.wasm; do
        [ -f "$f" ] && cp -p "$f" "$tmp/saved-$(echo "$f" | tr / _)"
    done
    for s in wasm-standalone wasm-shop wasm-live wasm-kaka; do
        g=$(sed -n 's/^MAKE_GOAL=//p' "config/targets/$s.target")
        touch standalone/glon.c
        make --no-print-directory CONFIG="config/samples/$s.config" config-build ${GLON_WASM_VALIDATION:+GLON_WASM_VALIDATION=$GLON_WASM_VALIDATION} > "$tmp/$s.log" 2>&1 || { bad "$s: config-build failed: $(tail -3 "$tmp/$s.log" | tr '\n' ' ')"; continue; }
        m=$(manifest_of "$tmp/$s.log"); cp "$m" "$tmp/manifest-$s.glon"
        check_fields "$s" "$m"
        pin=$(sed -n 's/^EMSDK_VERSION=//p' "config/targets/$s.target")
        fld "$m" emcc | grep -q ") $pin " && [ "$(fld "$m" emsdk-pin)" = "$pin" ] && ok "$s: emcc $pin recorded" || bad "$s: emcc: $(fld "$m" emcc)"
        [ -n "$(fld "$m" wasm-validation)" ] && ok "$s: wasm-validation: $(fld "$m" wasm-validation)" || bad "$s: no wasm-validation field"
        h=$(outs "$m" | sed 's/^    output: \["[^"]*" "\([0-9a-f]*\)".*/\1/')
        make -B --no-print-directory "$g" > "$tmp/$s-d.log" 2>&1 || { bad "$s: direct make -B $g failed"; continue; }
        [ "$(sha256sum "$g" | cut -d' ' -f1)" = "$h" ] && ok "$s: direct make -B $g has the recorded bytes" || bad "$s: direct $g differs from the manifest"
    done
    for f in standalone/glon.wasm demo/shop/glon.wasm demo/shop/glon-live.wasm demo/shop/glon-kaka.wasm; do
        sv="$tmp/saved-$(echo "$f" | tr / _)"; [ -f "$sv" ] && cp -p "$sv" "$f"
    done
else
    echo "== WASM targets: skipped (no emcc; source emsdk_env.sh)"
fi
[ -n "${GPK2_MANIFEST_OUT:-}" ] && mkdir -p "$GPK2_MANIFEST_OUT" && cp "$tmp"/manifest-*.glon "$GPK2_MANIFEST_OUT"/ 2>/dev/null
echo "GLON_CONFIG_MANIFEST $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]

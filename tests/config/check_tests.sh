#!/bin/sh
# tests/config/check_tests.sh -- GPK-2 C2: the catalogue and the validator.
#   1 catalogue lint: every referenced file, library, dependency and goal exists
#   2 every config/validated.list combination checks as VALID, SUPPORTED
#   3 a verdict table: the measured combination matrix (GPK-2 design 1.6),
#     the known failures, and each rule, with the expected rule and status
#   4 the samples in config/samples
# Host dependencies are not probed (--no-host-checks) except in one case, so
# the verdicts do not depend on this machine.
set -u
cd "$(dirname "$0")/../.."
G="sh scripts/glon-config.sh"
# the host platform, as the validator detects it (RC1 F1/F2: expectations per platform)
case $(uname -s 2>/dev/null) in Linux) HOSTP=linux ;; Darwin) HOSTP=macos ;; MINGW*|MSYS*|CYGWIN*) HOSTP=windows ;; *) HOSTP=unknown ;; esac
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
kvv() { awk -F= -v k="$2" '$1 == k { sub(/^[^=]*=/, ""); print; exit }' "$1"; }

echo "== 1 catalogue lint"
for f in config/options/*.option; do
    n=$(kvv "$f" NAME); [ "config/options/$n.option" = "$f" ] && ok "option $n: NAME matches its file" || bad "option $f: NAME $n"
    for l in $(kvv "$f" LIBRARIES); do [ -f "config/libraries/$l.library" ] || bad "option $n: library $l missing"; done
    for d in $(kvv "$f" HOST_DEPS); do [ -f "config/deps/$d.dep" ] || bad "option $n: dependency $d missing"; done
    for t in $(kvv "$f" TARGETS); do [ -f "config/targets/$t.target" ] || bad "option $n: target $t missing"; done
    grep -q "filter-out .*\b$(kvv "$f" MODULE)\b" Makefile && ok "option $n: Makefile accepts MODULES=$(kvv "$f" MODULE)" || bad "option $n: Makefile does not know MODULES=$(kvv "$f" MODULE)"
done
for f in config/libraries/*.library; do
    p=$(kvv "$f" PATH); [ -f "$p" ] && ok "library $(kvv "$f" NAME): $p exists" || bad "library $f: $p missing"
    for r in $(kvv "$f" REQUIRES_LIBS); do [ -f "config/libraries/$r.library" ] || bad "library $f: requires unknown $r"; done
done
for f in config/targets/*.target; do
    g=$(kvv "$f" MAKE_GOAL)
    grep -q "^$g:" Makefile && ok "target $(kvv "$f" NAME): make goal $g exists" || bad "target $f: make goal $g missing"
    set -f; for p in $(kvv "$f" PROFILES); do [ "$p" = "*" ] || [ -f "profiles/$p.profile" ] || bad "target $f: profile $p missing"; done; set +f
    for d in $(kvv "$f" HOST_DEPS); do [ -f "config/deps/$d.dep" ] || bad "target $f: dependency $d missing"; done
    if [ "$(kvv "$f" KIND)" = wasm ]; then   # C5: a pinned emcc and only 64K-map profiles
        [ -n "$(kvv "$f" EMSDK_VERSION)" ] && ok "target $(kvv "$f" NAME): EMSDK_VERSION=$(kvv "$f" EMSDK_VERSION)" || bad "target $f: WASM target without EMSDK_VERSION"
        for p in $(kvv "$f" PROFILES); do [ "$(kvv "profiles/$p.profile" MEM_CELLS)" = 65536 ] || bad "target $f: profile $p is not the 64K map"; done
    fi
done

echo "== 2 validated combinations are SUPPORTED"
grep '^COMBO=' config/validated.list | while IFS=: read -r t p c ev; do
    t=${t#COMBO=}
    out=$($G check --target "$t" --profile "$p" --capabilities "$c" --no-host-checks --format=kv)
    st=$(echo "$out" | sed -n 's/^STATUS=//p')
    [ "$st" = supported ] && echo "  ok: $t $p {$c}: supported" || echo "  FAIL: $t $p {$c}: $st"
done > /tmp/gpk2-validated.$$
cat /tmp/gpk2-validated.$$
pass=$((pass + $(grep -c '  ok:' /tmp/gpk2-validated.$$))); fail=$((fail + $(grep -c 'FAIL' /tmp/gpk2-validated.$$)))
rm -f /tmp/gpk2-validated.$$

echo "== 3 verdicts"
# expect "TARGET PROFILE CAPS STATUS RULE FREE"  (CAPS '-' = none; RULE '-' = no error; FREE '-' = not checked)
while read -r t p c st rule free note; do
    case $t in ''|'#'*) continue ;; esac
    [ "$c" = - ] && c=
    out=$($G check --target "$t" --profile "$p" --capabilities "$c" --no-host-checks --format=kv)
    got=$(echo "$out" | sed -n 's/^STATUS=//p'); gfree=$(echo "$out" | sed -n 's/^CODE_FREE=//p')
    msg="$t $p {$c} -> $got${rule:+ }$( [ "$rule" != - ] && echo "($rule)")${free:+ free=$gfree} $note"
    good=1
    [ "$got" = "$st" ] || good=0
    [ "$rule" = - ] || echo "$out" | grep -q "^ERROR rule=$rule " || good=0
    [ "$free" = - ] || [ "$gfree" = "$free" ] || good=0
    [ $good = 1 ] && ok "$msg" || bad "$msg (expected $st $rule $free; got: $(echo "$out" | grep '^ERROR' | head -2 | tr '\n' ' '))"
done <<'TABLE'
# measured matrix (code cells free beyond the reserve; aaf2bf88)
native-cli constrained - supported - 2194 core
native-cli desktop-4m - unvalidated - 3164 core
native-cli server-https - unvalidated - 6236 core
native-cli large - supported - 2140 core
native-cli constrained file,http supported - 1690 file+http
native-cli desktop-4m file,http unvalidated - 2660 file+http
native-cli server-https file,http supported - 5732 file+http
native-cli constrained loop supported - 1416 loop
native-cli desktop-4m loop unvalidated - 2386 loop
native-cli large loop unvalidated - 1362 loop
native-cli server-https loop unvalidated - 5458 loop
native-cli desktop-4m task unvalidated - 384 task(tight)
native-cli server-https task unvalidated - 3456 task
native-cli server-https task,loop supported - 2678 task+loop
native-cli server-https file,http,task,loop supported - 2678 worlds-base
# known failures
native-cli constrained task invalid code-budget -586 task-on-64K
native-cli large task invalid code-budget -640 task-on-large
native-cli desktop-4m task,loop invalid code-budget -394 task+loop-desktop
native-cli desktop-256k task,loop invalid code-budget -394 task+loop-desktop
native-cli server task,loop invalid code-budget -394 task+loop-server
native-cli constrained-notask task invalid profile - no-task-slots
# rules
native-cli nosuch - invalid names - unknown-profile
native-cli constrained bogus invalid names - unknown-capability
nosuch constrained - invalid names - unknown-target
wasm-shop constrained http invalid target - wasm-no-host-modules
wasm-shop server - invalid target - wasm-fixed-map
wasm-standalone constrained - supported - 2981 wasm
wasm-kaka constrained-notask - supported - 2981 wasm-kaka
wasm-live desktop-1m - invalid target - wasm-fixed-map
TABLE

# platform rule, and a requires rule through a temporary option
out=$($G check --capabilities file --platform beos --no-host-checks --format=kv)
echo "$out" | grep -q '^ERROR rule=platform' && ok "unknown platform is rule 'platform'" || bad "platform rule"
# library prerequisites
out=$($G check --profile server-https --libraries json --no-host-checks --format=kv)
echo "$out" | grep -q '^ERROR rule=requires library=json missing=strings-ext' && ok "json without strings-ext: requires, with the fix" || bad "json requires: $out"
out=$($G check --profile server-https --capabilities file,http --libraries "json web" --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=unvalidated' && echo "$out" | grep -q '^CODE_FREE=4518' && echo "$out" | grep -q '^WARN rule=validated message="extra libraries not validated with this combination: json web:' \
  && ok "file,http + json web on server-https: buildable, 4518 code cells free, but the extra libraries are not validated there" || bad "json web budget: $(echo "$out" | grep -E 'STATUS|CODE_FREE')"
# a missing host dependency is reported with the package (a probe that fails)
out=$(OPENSSL_CFLAGS=-I/nonexistent-gpk2 PATH=/nonexistent-gpk2:$PATH $G check --capabilities http --format=kv 2>&1 | grep '^ERROR rule=host-dep dep=openssl3' || true)
if command -v cc >/dev/null 2>&1; then
    # with OpenSSL installed system-wide the probe still finds it; only check the wiring when it fails
    # the fix names this platform's package (config/deps/openssl3.dep)
    case $HOSTP in macos) pkg='brew install openssl@3' ;; windows) pkg='mingw-w64-ucrt-x86_64-openssl' ;; *) pkg='libssl-dev' ;; esac
    [ -n "$out" ] && { echo "$out" | grep -qF "$pkg" && ok "missing OpenSSL names $pkg ($HOSTP)" || bad "host-dep fix text ($HOSTP, expected $pkg): $out"; } || ok "OpenSSL found on this host (host-dep probe ran)"
fi
# selection files: unknown key, both forms at once
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2.XXXXXX")
printf 'TARGET=native-cli\nMODULES=file\n' > "$tmp/bad.config"
out=$($G check --config "$tmp/bad.config" --no-host-checks --format=kv)
echo "$out" | grep -q "^ERROR rule=names message=\"unknown key 'MODULES'" && ok "selection file: unknown key MODULES reported" || bad "unknown key: $out"
$G check --config "$tmp/bad.config" --profile constrained >/dev/null 2>&1; [ $? = 2 ] && ok "--config with direct options: usage error" || bad "--config + direct"
rm -f "$tmp/bad.config"; rmdir "$tmp"

# L1: the promoted shop libraries -- explicit dependencies and measured costs
out=$($G check --libraries "list" --no-host-checks --format=kv)
echo "$out" | grep -q "^ERROR rule=requires library=list missing=block .*fix=\"add 'block' to LIBRARIES before 'list'\"" \
  && ok "list without block: requires, and no capability is named (none loads block)" || bad "list requires: $out"
out=$($G check --profile constrained --libraries "strings-ext case block list strings-text numbers block-parse" --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^CODE_FREE=1112$' && ok "the text set + block PARSE on the 64K map: 1112 code cells free (measured)" || bad "text set 64K: $(echo "$out" | grep -E 'CODE_FREE|ERROR')"
out=$($G check --profile server-https --capabilities "file loop" --libraries "case block list strings-text numbers block-parse json file-atomic" --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^CODE_FREE=3162$' && ok "the Standard candidate on server-https: 3162 code cells free (measured)" || bad "standard candidate: $(echo "$out" | grep -E 'CODE_FREE|ERROR')"

# validator correction: loader, globals, symbols and sites (estimates), and
# extra libraries in the status
out=$($G check --profile constrained --capabilities file --libraries "case block list strings-text numbers" --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=invalid' && echo "$out" | grep -q '^ERROR rule=capacity resource=loader profile=constrained need=17028 cap=14800 ' \
  && echo "$out" | grep -q 'choose a profile where everything fits: constrained-notask(1265 free)' \
  && ok "64K text set + file: INVALID, loader 17028 of 14800 (estimate), constrained-notask suggested" || bad "64K text+file: $(echo "$out" | grep -E 'STATUS|ERROR')"
out=$($G check --profile constrained-notask --capabilities file --libraries "case block list strings-text numbers" --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^EST_LOADER=17028/25536$' && ok "the same on constrained-notask: valid, loader 17028/25536" || bad "notask: $(echo "$out" | grep -E 'RESULT|EST_|ERROR')"
out=$($G check --profile server-https --capabilities "file loop" --libraries "case block list strings-text numbers block-parse json file-atomic" --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^EST_LOADER=28728/500000$' && echo "$out" | grep -q '^EST_GLOBALS=265/512$' \
  && echo "$out" | grep -q '^EST_SYMBOLS=602/2048$' && echo "$out" | grep -q '^EST_SITES=233/1024$' \
  && ok "the Standard candidate on server-https: valid; loader 28728, globals 265, symbols 602, sites 233 (estimates)" || bad "standard estimates: $(echo "$out" | grep -E 'RESULT|EST_')"
out=$($G check --profile constrained --libraries "strings-ext case block list strings-text numbers block-parse" --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=supported' && echo "$out" | grep -q '^WARN rule=capacity resource=loader profile=constrained use=13952 cap=14800 ' \
  && ok "the 64K text set: SUPPORTED (LIBS= evidence), with the loader warned over 90% (13952/14800)" || bad "64K text set: $(echo "$out" | grep -E 'STATUS|WARN')"
out=$($G check --profile constrained --libraries "json strings-ext" --no-host-checks --format=kv)
echo "$out" | grep -q '^ERROR rule=requires library=json missing=strings-ext' && ok "order still matters: json before strings-ext is a requires error" || bad "order"
out=$($G check --target wasm-shop --no-host-checks --format=kv)
echo "$out" | grep -q '^EST_LOADER=$' && echo "$out" | grep -q '^RESULT=ok' && ok "WASM targets: no library estimates (their bundles are fixed)" || bad "wasm estimates: $(echo "$out" | grep EST_)"
out=$($G check --profile server-https --capabilities file,http,task,loop --libraries "json web" --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=supported' && ok "the Worlds base with json web: SUPPORTED (LIBS= evidence)" || bad "worlds libs status"

# GPK-2 P1: the general profile
out=$($G check --config tests/config/stdlib/std-general.config --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^CODE_FREE=1114$' && echo "$out" | grep -q '^EST_LOADER=30264/200000$' \
  && echo "$out" | grep -q '^EST_GLOBALS=265/1024$' && echo "$out" | grep -q '^EST_SITES=233/1024$' \
  && ok "the intended Standard set on general: valid, 1114 code cells free, loader 30264/200000 (estimates)" || bad "std-general: $(echo "$out" | grep -E 'RESULT|CODE_FREE|EST_|ERROR')"
out=$($G check --profile constrained --capabilities file --libraries "case block list strings-text numbers" --no-host-checks --format=kv)
echo "$out" | grep -q 'general(3259 free)' && ok "the 64K overflow's fix also names general (3259 free)" || bad "general not suggested: $(echo "$out" | grep -o 'fits:[^;]*')"
out=$($G check --config tests/config/stdlib/std-general.config --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=supported$' && ok "the intended Standard set on general: SUPPORTED (P1 evidence)" || bad "std-general status: $(echo "$out" | grep -E 'STATUS|WARN')"
out=$($G check --profile general --capabilities file,loop --libraries "json web" --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=unvalidated$' && echo "$out" | grep -q 'not validated with this combination: web (validated here: case block' \
  && ok "general + an unvalidated library (web): UNVALIDATED, naming only web" || bad "general + web: $(echo "$out" | grep -E 'STATUS|WARN')"
out=$($G check --profile general --capabilities task --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && ok "general has task slots: task can be selected (and is not implied)" || bad "general task: $(echo "$out" | grep ERROR)"

# GPK-2 PA1: the experimental string-parse library
out=$($G check --profile general --capabilities file --libraries string-parse --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=invalid' && echo "$out" | grep -q "^ERROR rule=requires library=string-parse missing=loop .*loop comes with loop" \
  && ok "string-parse without the loop feature: INVALID, needs loop (and says the loop feature brings it)" || bad "string-parse without loop: $(echo "$out" | grep -E 'STATUS|ERROR')"
out=$($G check --profile constrained --capabilities loop --libraries string-parse --no-host-checks --format=kv)
echo "$out" | grep -q '^ERROR rule=requires library=string-parse missing=strings-ext' && ok "string-parse on 64K + loop without strings-ext: needs strings-ext first" || bad "string-parse strings-ext: $(echo "$out" | grep -E 'STATUS|ERROR')"
out=$($G check --config tests/config/string-parse/sp-general.config --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^STATUS=unvalidated$' && echo "$out" | grep -q "^WARN rule=experimental library=string-parse message=\"library 'string-parse' is experimental" \
  && echo "$out" | grep -q '^CODE_FREE=2848$' \
  && ok "string-parse on general (file loop): valid, 2848 code cells free, UNVALIDATED (in no validated set) and warned experimental" || bad "sp-general: $(echo "$out" | grep -E 'RESULT|STATUS|WARN|CODE_FREE')"
out=$($G check --config tests/config/string-parse/sp-64k.config --no-host-checks --format=kv)
echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^EST_LOADER=8538/14800$' && ok "string-parse on the 64K map (loop + strings-ext): valid, loader 8538/14800 (estimate)" || bad "sp-64k: $(echo "$out" | grep -E 'RESULT|EST_LOADER|ERROR')"
sh scripts/glon-config.sh list 2>/dev/null | grep -q '^LIBRARY name=string-parse .* status=experimental$' && ok "the catalogue lists string-parse as experimental" || bad "list: no experimental status"

# GPK-2 HC2: the HTTPS client capability (net)
out=$($G check --profile general --capabilities net --no-host-checks --format=kv)
echo "$out" | grep -q '^STATUS=invalid' && echo "$out" | grep -q "^ERROR rule=requires option=net missing=loop " \
  && ok "net without loop: INVALID, requires loop" || bad "net without loop: $(echo "$out" | grep -E 'STATUS|ERROR')"
out=$($G check --profile constrained --capabilities "loop net" --no-host-checks --format=kv)
echo "$out" | grep -q "^ERROR rule=profile option=net predicate=MANAGED_CELLS>=262144 " && echo "$out" | grep -q 'fix="choose a profile with MANAGED_CELLS>=262144: .*general' \
  && ok "net on the 64K map: INVALID (MANAGED_CELLS>=262144), general offered" || bad "net 64K: $(echo "$out" | grep -E 'STATUS|ERROR')"
out=$($G check --target wasm-standalone --capabilities net --no-host-checks --format=kv)
echo "$out" | grep -q "^ERROR rule=target target=wasm-standalone option=net " && ok "net on a WASM target: INVALID (target)" || bad "net wasm: $(echo "$out" | grep -E 'STATUS|ERROR')"
out=$($G check --profile general --capabilities "loop net" --platform windows --no-host-checks --format=kv)
echo "$out" | grep -q "^ERROR rule=platform option=net platform=windows " && ok "net on Windows: INVALID (Linux only in HC2)" || bad "net windows: $(echo "$out" | grep -E 'STATUS|ERROR')"
for c in net-general net-file-general net-http-general; do
    # valid for Linux (net is Linux only, HC2), checked on every host
    out=$($G check --config tests/config/net/$c.config --platform linux --no-host-checks --format=kv)
    echo "$out" | grep -q '^RESULT=ok' && echo "$out" | grep -q '^HOST_DEPS=.*libcurl' \
      && ok "$c for linux: valid ($(echo "$out" | sed -n 's/^STATUS=//p'), $(echo "$out" | sed -n 's/^CODE_FREE=//p') code cells free), needs libcurl" || bad "$c linux: $(echo "$out" | grep -E 'RESULT|STATUS|ERROR')"
    # on this host: valid on Linux, refused (rule platform) anywhere else
    out=$($G check --config tests/config/net/$c.config --no-host-checks --format=kv)
    if [ "$HOSTP" = linux ]; then
        echo "$out" | grep -q '^RESULT=ok' && ok "$c on this linux host: valid" || bad "$c on linux: $(echo "$out" | grep -E 'RESULT|STATUS|ERROR')"
    else
        echo "$out" | grep -q '^STATUS=invalid' && echo "$out" | grep -q "^ERROR rule=platform option=net platform=$HOSTP " \
          && ok "$c on this $HOSTP host: refused, net is Linux only" || bad "$c on $HOSTP: $(echo "$out" | grep -E 'RESULT|STATUS|ERROR')"
    fi
done

# C6: the budget breakdown behind CODE_FREE, for the menu
out=$($G check --profile server-https --capabilities file,http --libraries "json web" --no-host-checks --format=kv)
c=$(echo "$out" | sed -n 's/^CODE_CAP=//p'); r=$(echo "$out" | sed -n 's/^CODE_RESERVED=//p')
rt=$(echo "$out" | sed -n 's/^CODE_RUNTIME=//p'); l=$(echo "$out" | sed -n 's/^CODE_LIBRARIES=//p'); fr=$(echo "$out" | sed -n 's/^CODE_FREE=//p')
[ -n "$c" ] && [ $((c - r - rt - l)) = "$fr" ] && ok "budget breakdown: $c - $r - $rt - $l = $fr free" || bad "budget breakdown: cap=$c reserved=$r runtime=$rt libs=$l free=$fr"

# C5: WASM targets -- selection keys that do not apply, and the pinned emcc
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-wasm.XXXXXX")
printf 'TARGET=wasm-live\nCFLAGS=-O2\n' > "$tmp/w1.config"
out=$($G check --config "$tmp/w1.config" --no-host-checks --format=kv)
echo "$out" | grep -q '^ERROR rule=target target=wasm-live key=CFLAGS ' && ok "wasm-live with CFLAGS: target error" || bad "wasm CFLAGS: $out"
printf 'TARGET=wasm-standalone\nDEPS=/nonexistent-gpk2\n' > "$tmp/w2.config"
out=$($G check --config "$tmp/w2.config" --no-host-checks --format=kv)
echo "$out" | grep -q '^ERROR rule=target target=wasm-standalone key=DEPS ' && ok "wasm-standalone with DEPS: target error" || bad "wasm DEPS: $out"
out=$($G check --target wasm-kaka --capabilities task --profile constrained-notask --no-host-checks --format=kv)
echo "$out" | grep -q '^ERROR rule=target target=wasm-kaka option=task ' && ok "wasm-kaka with task: target error" || bad "wasm-kaka task: $out"
out=$($G check --target wasm-shop --no-host-checks --format=kv)
echo "$out" | grep -q '^TARGET_KIND=wasm$' && echo "$out" | grep -q '^EMSDK_VERSION=6.0.9$' && ok "wasm-shop: kind and pinned emsdk in kv output" || bad "wasm kv: $out"
mkdir -p "$tmp/emcc-old" "$tmp/emcc-pin"
printf '#!/bin/sh\necho "emcc (Emscripten gcc/clang-like replacement + linker emulating GNU ld) 6.0.10 (stub)"\n' > "$tmp/emcc-old/emcc"
printf '#!/bin/sh\necho "emcc (Emscripten gcc/clang-like replacement + linker emulating GNU ld) 6.0.9 (stub)"\n' > "$tmp/emcc-pin/emcc"
chmod +x "$tmp/emcc-old/emcc" "$tmp/emcc-pin/emcc"
out=$(PATH="$tmp/emcc-old:$PATH" EMCC= $G check --target wasm-live --format=kv)
echo "$out" | grep -q '^ERROR rule=host-dep dep=emsdk found=6.0.10 want=6.0.9 ' && ok "emcc 6.0.10 refused for the 6.0.9 pin" || bad "emsdk pin: $out"
out=$(PATH="$tmp/emcc-pin:$PATH" EMCC= $G check --target wasm-live --format=kv)
echo "$out" | grep -q '^RESULT=ok' && ok "emcc 6.0.9 accepted" || bad "emsdk pin ok: $out"

echo "== 4 samples"
for f in config/samples/*.config; do
    [ -f "$f" ] || continue
    want=$(sed -n 's/^# expect: //p' "$f")
    got=$($G check --config "$f" --no-host-checks --format=kv | sed -n 's/^STATUS=//p')
    [ "$got" = "$want" ] && ok "sample $(basename "$f"): $got" || bad "sample $f: $got (expected $want)"
done

echo "GLON_CONFIG_CHECK $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]

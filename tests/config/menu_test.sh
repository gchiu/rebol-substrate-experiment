#!/bin/sh
# tests/config/menu_test.sh -- GPK-2 C6: make menuconfig.
#   - plain menu, a new file: target, profile, capabilities and libraries are
#     chosen independently; the headroom shown is the validator's; the saved
#     file is KEY=VALUE and checks VALID, SUPPORTED;
#   - a loaded file is saved back with every key kept (CFLAGS included);
#   - the profile screen shows each profile's verdict (code-budget refusals
#     included);
#   - an unsupported combination is shown with its rule and fix and is never
#     changed: refusing the save writes nothing, accepting it keeps the
#     choice exactly;
#   - a missing host dependency (emcc) is shown with its fix;
#   - whiptail and dialog (recording stubs) drive the same menu: menu,
#     checklist ON/OFF state, save;
#   - GPK2_MENU_REAL_TUI=1 (CI): the real whiptail (auto-detected) and dialog
#     on a pseudo-terminal (script), driven by arrow keys to Save;
#   - make menuconfig runs the menu; leaving without saving is not an error;
#   - GPK2_MENU_BUILD=1 (CI): make CONFIG=<saved> config-check config-build
#     builds it (budget RESULT=ok, manifest written).
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-menu.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
kvv() { awk -F= -v k="$2" '$1 == k { sub(/^[^=]*=/, ""); v = $0 } END { print v }' "$1"; }
M="sh scripts/glon-menuconfig.sh"
G="sh scripts/glon-config.sh"
# menu FILE OUT ANSWERS [ARGS...]: a plain session fed by ANSWERS (\n-separated)
menu() { f=$1; o=$2; a=$3; shift 3; printf "$a" | $M --ui=plain --file "$f" "$@" > "$o" 2>&1; }

echo "== 1 plain menu: a new selection, chosen independently"
menu "$tmp/new.config" "$tmp/1.out" 'profile\nserver-https\ncaps\nfile http task loop\nlibs\njson web\nsave\n' --no-host-checks; rc=$?
[ $rc = 0 ] && ok "session saved (exit 0)" || bad "session exit $rc: $(tail -3 "$tmp/1.out" | tr '\n' ' ')"
if [ -f "$tmp/new.config" ]; then
    [ "$(kvv "$tmp/new.config" TARGET)" = native-cli ] && [ "$(kvv "$tmp/new.config" PROFILE)" = server-https ] \
      && [ "$(kvv "$tmp/new.config" CAPABILITIES)" = "file http task loop" ] && [ "$(kvv "$tmp/new.config" LIBRARIES)" = "json web" ] \
      && ok "saved KEY=VALUE: TARGET PROFILE CAPABILITIES LIBRARIES as chosen" || bad "saved file: $(grep -v '^#' "$tmp/new.config" | tr '\n' ' ')"
    grep -q -E '^(CFLAGS|DEPS|PLATFORM)=' "$tmp/new.config" && bad "unset keys written" || ok "unset CFLAGS/DEPS/PLATFORM not written"
    st=$($G check --config "$tmp/new.config" --no-host-checks --format=kv)
    echo "$st" | grep -q '^STATUS=supported$' && ok "validator: the saved file is VALID, SUPPORTED" || bad "validator: $(echo "$st" | head -3 | tr '\n' ' ')"
    fr=$(echo "$st" | sed -n 's/^CODE_FREE=//p')
    grep -q "code headroom: $fr cells free of 20480 (reserved 512 + runtime 12945 + libraries " "$tmp/1.out" \
      && ok "headroom shown is the validator's ($fr cells of 20480)" || bad "headroom line: $(grep 'code headroom' "$tmp/1.out" | tail -1)"
else bad "no file saved"; fi

echo "== 2 a loaded file keeps every key"
cp config/samples/worlds-base.config "$tmp/load.config"
menu "$tmp/load.config" "$tmp/2.out" 'save\n' --no-host-checks; rc=$?
d=; for k in TARGET PROFILE CAPABILITIES LIBRARIES CFLAGS DEPS PLATFORM; do
    a=$(kvv config/samples/worlds-base.config $k); b=$(kvv "$tmp/load.config" $k)
    [ $k = TARGET ] && [ -z "$a" ] && a=native-cli
    [ "$a" = "$b" ] || d="$d $k($a|$b)"
done
[ $rc = 0 ] && [ -z "$d" ] && ok "worlds-base loaded and saved unchanged (CFLAGS=$(kvv "$tmp/load.config" CFLAGS))" || bad "reload differs:$d (exit $rc)"
grep -q '(loaded)' "$tmp/2.out" && ok "the menu says the file was loaded" || bad "no 'loaded' marker"

echo "== 3 the profile screen: every profile with its verdict"
menu "$tmp/p.config" "$tmp/3.out" 'caps\ntask loop\nprofile\n\nquit\ny\n' --no-host-checks; rc=$?
np=$(ls profiles/*.profile | wc -l | tr -d ' ')
seen=$(sed -n '/== Memory profile ==/,/Choose/p' "$tmp/3.out" | grep -c -E '^ .[ 0-9][0-9]\) ')
[ "$seen" = $((np + 1)) ] && ok "profile screen lists default + $np profiles" || bad "profile screen lists $seen items"
grep -E 'desktop-4m +code 17408, tasks 3, map 4194304: NO: code-budget \(-394 free\)' "$tmp/3.out" >/dev/null \
  && ok "task+loop on desktop-4m shown refused: code-budget (-394 free)" || bad "desktop-4m line: $(grep 'desktop-4m ' "$tmp/3.out" | tail -1)"
grep -E 'server-https +code 20480.*: fits, [0-9]+ free' "$tmp/3.out" >/dev/null && ok "server-https shown fitting, with headroom" || bad "server-https line"
[ $rc = 1 ] && [ ! -f "$tmp/p.config" ] && ok "quit (confirmed): nothing saved, exit 1" || bad "quit: exit $rc"

echo "== 4 an unsupported combination is shown and never changed"
menu "$tmp/bad.config" "$tmp/4.out" 'target\nwasm-live\ncaps\nhttp\nsave\nn\nquit\ny\n' --no-host-checks; rc=$?
grep -q 'Status: INVALID' "$tmp/4.out" && grep -q "error \[target\] target 'wasm-live' cannot include capability 'http'" "$tmp/4.out" \
  && grep -q "fix: remove 'http', or choose TARGET=native-cli" "$tmp/4.out" && ok "wasm-live + http: INVALID, rule and fix shown" || bad "invalid not shown"
[ $rc = 1 ] && [ ! -f "$tmp/bad.config" ] && ok "save refused at the prompt: nothing written" || bad "refused save: exit $rc, file $( [ -f "$tmp/bad.config" ] && echo written)"
menu "$tmp/bad.config" "$tmp/4b.out" 'target\nwasm-live\ncaps\nhttp\nsave\ny\n' --no-host-checks; rc=$?
[ $rc = 0 ] && [ "$(kvv "$tmp/bad.config" TARGET)" = wasm-live ] && [ "$(kvv "$tmp/bad.config" CAPABILITIES)" = http ] \
  && ok "save accepted: TARGET=wasm-live CAPABILITIES=http kept exactly" || bad "accepted save: exit $rc: $(grep -v '^#' "$tmp/bad.config" 2>/dev/null | tr '\n' ' ')"
grep -q 'Profile:      constrained (target default)' "$tmp/4b.out" && ok "profile left unset (target default), not forced" || bad "profile line"

echo "== 5 a missing host dependency is shown with its fix"
# emcc may be on PATH (CI): hide it, keeping cc, make and sh
mkdir -p "$tmp/bin"; for t in sh awk sed grep tr sort head tail cut cat wc ls mkdir mv dirname env uname date git sha256sum printf; do
    p=$(command -v $t 2>/dev/null) && ln -sf "$p" "$tmp/bin/$t"; done
printf 'target\nwasm-live\ndeps\nback\nquit\ny\n' | PATH="$tmp/bin" $M --ui=plain --file "$tmp/dep.config" > "$tmp/5.out" 2>&1
grep -q "error \[host-dep\] Emscripten (emcc), pinned 6.0.9 not found" "$tmp/5.out" && ok "main menu: emsdk not found, as an error" || bad "host-dep error not shown: $(grep -m2 'error' "$tmp/5.out" | tr '\n' ' ')"
grep -q "emsdk: PROBLEM -- Emscripten (emcc), pinned 6.0.9 not found" "$tmp/5.out" && grep -q 'fix: set EMCC. Install emsdk 6.0.9' "$tmp/5.out" \
  && ok "dependency screen: emsdk PROBLEM with its fix" || bad "deps screen: $(sed -n '/== Toolchain/,/Choose/p' "$tmp/5.out" | head -8 | tr '\n' ' ')"
grep -q '(the target is pinned to Emscripten 6.0.9)' "$tmp/5.out" && ok "the pinned version is shown" || bad "pin not shown"

echo "== 6 whiptail and dialog (recording stubs)"
cat > "$tmp/bin-stub" <<'EOF'
#!/bin/sh
# a whiptail/dialog stand-in: log the arguments, answer from $STUB_ANSWERS
# (one line per call; '|' separates checklist lines; CANCEL = status 1)
printf '%s' "$*" | tr '\n' ' ' >> "$STUB_LOG"; echo >> "$STUB_LOG"
n=$(($(cat "$STUB_N" 2>/dev/null || echo 0) + 1)); echo $n > "$STUB_N"
a=$(sed -n "${n}p" "$STUB_ANSWERS")
[ "$a" = CANCEL ] && exit 1
printf '%s' "$a" | tr '|' '\n' >&2
exit 0
EOF
for ui in whiptail dialog; do
    mkdir -p "$tmp/$ui"; cp "$tmp/bin-stub" "$tmp/$ui/$ui"; chmod +x "$tmp/$ui/$ui"
    printf 'caps\nfile|http\nlibs\nCANCEL\nsave\n' > "$tmp/$ui.answers"
    STUB_LOG="$tmp/$ui.log" STUB_N="$tmp/$ui.n" STUB_ANSWERS="$tmp/$ui.answers" PATH="$tmp/$ui:$PATH" \
        $M --ui=$ui --file "$tmp/$ui.config" --no-host-checks > "$tmp/$ui.out" 2>&1; rc=$?
    [ $rc = 0 ] && [ "$(kvv "$tmp/$ui.config" CAPABILITIES)" = "file http" ] && [ "$(kvv "$tmp/$ui.config" LIBRARIES)" = "" ] \
      && ok "$ui: checklist answer saved (CAPABILITIES=file http); a cancelled screen changed nothing" || bad "$ui: exit $rc, $(grep -v '^#' "$tmp/$ui.config" 2>/dev/null | tr '\n' ' ')"
    grep -q -- '--menu .*target Target: *native-cli' "$tmp/$ui.log" && grep -q -- '--separate-output --checklist .* file Asynchronous host file I/O .* OFF' "$tmp/$ui.log" \
      && ok "$ui: --menu and --checklist (ON/OFF) arguments" || bad "$ui: arguments: $(head -c 300 "$tmp/$ui.log")"
done

if [ "${GPK2_MENU_REAL_TUI:-0}" = 1 ]; then
    echo "== 6b the real whiptail (auto-detected) and dialog on a pseudo-terminal"
    # seven Down keys from the default item (Target) to "Save", then Enter.
    # The Down key is the terminal's own (terminfo kcud1, ESC O B for xterm):
    # dialog puts the terminal in application-cursor mode, where ESC [ B is
    # read as a lone Escape (Cancel).
    dn=$(TERM=xterm tput kcud1 2>/dev/null || printf '\033OB')
    keys="$dn$dn$dn$dn$dn$dn$dn$(printf '\r')"
    for ui in whiptail dialog; do
        if ! command -v $ui >/dev/null 2>&1 || ! command -v script >/dev/null 2>&1; then bad "$ui or script not installed"; continue; fi
        sel=$ui; [ $ui = whiptail ] && sel=auto
        { sleep 4; printf '%s' "$keys"; sleep 6; } | TERM=xterm script -q -e -c \
            "sh scripts/glon-menuconfig.sh --ui=$sel --file $tmp/real-$ui.config --no-host-checks" /dev/null > "$tmp/real-$ui.out" 2>&1; rc=$?
        [ $rc = 0 ] && [ "$(kvv "$tmp/real-$ui.config" TARGET)" = native-cli ] && ok "real $ui (--ui=$sel): navigated to Save, glon.config written" \
            || bad "real $ui: exit $rc, $(tr -cd '[:print:]\n' < "$tmp/real-$ui.out" | tail -3 | tr '\n' ' ' | cut -c1-200)"
    done
fi

echo "== 7 make menuconfig"
printf 'caps\nfile\nsave\n' | make --no-print-directory menuconfig MENUCONFIG_UI=plain MENUCONFIG_FILE="$tmp/make.config" MENUCONFIG_NO_HOST_CHECKS=1 > "$tmp/7.out" 2>&1; rc=$?
[ $rc = 0 ] && [ "$(kvv "$tmp/make.config" CAPABILITIES)" = file ] && ok "make menuconfig saved MENUCONFIG_FILE" || bad "make menuconfig: exit $rc"
printf 'quit\n' | make --no-print-directory menuconfig MENUCONFIG_UI=plain MENUCONFIG_FILE="$tmp/none.config" MENUCONFIG_NO_HOST_CHECKS=1 > "$tmp/7b.out" 2>&1; rc=$?
[ $rc = 0 ] && [ ! -f "$tmp/none.config" ] && ok "make menuconfig: leaving without saving is not a make error" || bad "make menuconfig quit: exit $rc"
make -n --no-print-directory glon 2>/dev/null | grep -q glon-menuconfig && bad "make glon runs the menu" || ok "make glon does not involve the menu"

if [ "${GPK2_MENU_BUILD:-0}" = 1 ]; then
    echo "== 8 the saved file builds: make CONFIG=<saved> config-check config-build"
    touch glon.c
    if make --no-print-directory CONFIG="$tmp/new.config" config-check config-build > "$tmp/8.log" 2>&1; then
        grep -q '^RESULT=ok' "$tmp/8.log" && ok "config-check: budget RESULT=ok ($(grep '^BUDGET' "$tmp/8.log" | cut -c1-60))" || bad "config-check result"
        m=$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/8.log" | tail -1)
        [ -f "$m" ] && ok "config-build: glon built, manifest $(sed -n 's/^    record: "\(.*\)"/\1/p' "$m")" || bad "no manifest"
        ./glon "$m" > /dev/null 2>&1 && ok "the built glon runs (loads its manifest)" || bad "built glon does not run"
    else bad "config-check config-build failed: $(tail -5 "$tmp/8.log" | tr '\n' ' ')"; fi
else
    echo "== 8 build of the saved file: skipped (GPK2_MENU_BUILD=1 on the runner)"
fi
echo "GLON_CONFIG_MENU $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]

#!/bin/sh
# tests/config/menu_test.sh -- GPK-2 C6: make menuconfig (usability revision).
#   1  plain menu: target, profile, features and libraries chosen
#      independently; saved KEY=VALUE checks VALID, SUPPORTED; the code-space
#      line is the validator's figure
#   2  a loaded file keeps every key (CFLAGS included)
#   3  memory screen: every profile with its verdict, in size order
#   4  an unsupported combination is shown, with rule and fix, never changed
#   5  a missing host dependency is shown with its fix (Advanced)
#   6  whiptail and dialog (recording stubs): menus, checklists (ON/OFF),
#      dialog item help and Help button (ticks kept), save
#   6b (GPK2_MENU_REAL_TUI=1) the real whiptail and dialog on a pty
#   7  make menuconfig
#   8  (GPK2_MENU_BUILD=1) the saved file builds
#   9  presets: every ready preset loads exactly and saves; memory stays
#      changeable; Intent and Games are explanations only
#   10 the HTTPS warning: presets with http, Review with http, not without
#      Review lists sec/sqlite as loaded on use, not at start; the feature
#      checklist charges a shared library (strings-ext) once, not per feature
#   11 contextual help: plain ? and ?NAME keep the ticks; help topics
#   12 code space in detail: the validator's figures, per library
#   14 the distribution screen and pages (Choose -> Read -> Build/Back)
#   15 make menuconfig DIST=... without screens: strict errors, overwrite
#      protection, the same presets
#   16 builds: a failed build never reports success, keeps its log;
#      (GPK2_MENU_BUILD=1) DIST builds and an interactive Build succeed
#   13 the result cache: hits on a second session, identical screens,
#      invalidation by any catalogue edit, one validator at a time, DEPS
#      and host probes never kept across sessions
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-menu.XXXXXX")
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
kvv() { awk -F= -v k="$2" '/^[ \t]*#/ { next } $1 == k { sub(/^[^=]*=/, ""); v = $0 } END { print v }' "$1"; }
num() { echo "$1" | awk '{ s = $1; n = ""; if (s ~ /^-/) { n = "-"; s = substr(s, 2) } while (length(s) > 3) { n2 = "," substr(s, length(s) - 2) n2; s = substr(s, 1, length(s) - 3) } print n s n2 }'; }
M="sh scripts/glon-menuconfig.sh"
G="sh scripts/glon-config.sh"
# menu FILE OUT ANSWERS [ARGS...]: a plain Custom-build session fed by ANSWERS
# (\n-separated; "custom" is chosen on the distribution screen first)
menu() { f=$1; o=$2; a=$3; shift 3; printf "custom\n$a" | $M --ui=plain --file "$f" "$@" > "$o" 2>&1; }
# dmenu: the same from the distribution screen
dmenu() { f=$1; o=$2; a=$3; shift 3; printf "$a" | $M --ui=plain --file "$f" "$@" > "$o" 2>&1; }
screen() { sed -n "/== $2 ==/,/^Choose\|^Select\|^(Enter/p" "$1"; }   # screen OUT TITLE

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
    grep -q "Code space  \[[#.]*\] [0-9]*% used, $(num $fr) cells free" "$tmp/1.out" && grep -q "code: $(num $fr) free" "$tmp/1.out" \
      && ok "code space shown is the validator's ($(num $fr) cells free; back title too)" || bad "code line: $(grep 'Code space' "$tmp/1.out" | tail -1)"
    grep -q "You are building the glon command with file, http, task, loop, on the" "$tmp/1.out" && ok "the opening sentence describes the selection" || bad "sentence"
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
grep -q '^ \* 7) review' "$tmp/2.out" && ok "a loaded file opens at Review" || bad "loaded default item"
grep -q '^ \* 5) worlds ' "$tmp/2.out" && ok "the distribution screen highlights the distribution a saved file equals (Worlds)" || bad "dist highlight"

echo "== 3 the memory screen: every profile with its verdict"
menu "$tmp/p.config" "$tmp/3.out" 'caps\ntask loop\nprofile\n\nquit\ny\n' --no-host-checks; rc=$?
np=$(ls profiles/*.profile | wc -l | tr -d ' ')
s3=$(screen "$tmp/3.out" 'Memory size and limits')
seen=$(echo "$s3" | grep -c -E '^ .[ 0-9][0-9]\) ')
[ "$seen" = $((np + 2)) ] && ok "memory screen lists default + $np profiles + help" || bad "memory screen lists $seen items"
echo "$s3" | grep -E 'desktop-4m +4M +17,408 +3 +NO: code-budget \(over by 394\)' >/dev/null \
  && ok "task+loop on desktop-4m: NO: code-budget (over by 394)" || bad "desktop-4m line: $(echo "$s3" | grep 'desktop-4m')"
echo "$s3" | grep -E 'server-https +derived +20,480 +3 +fits, [0-9,]+ free' >/dev/null && ok "server-https: fits, with headroom" || bad "server-https line"
[ "$(echo "$s3" | grep -o -E '^ .[ 0-9][0-9]\) [a-z0-9-]+' | awk '{print $2}' | sed -n '2,4p' | tr '\n' ' ')" = "constrained constrained-notask large " ] \
  && ok "profiles in size order (64K first)" || bad "profile order"
[ $rc = 1 ] && [ ! -f "$tmp/p.config" ] && ok "quit (confirmed): nothing saved, exit 1" || bad "quit: exit $rc"

echo "== 4 an unsupported combination is shown and never changed"
menu "$tmp/bad.config" "$tmp/4.out" 'target\nwasm-live\ncaps\nhttp\nsave\nn\nquit\ny\n' --no-host-checks; rc=$?
grep -q 'INVALID: 1 error' "$tmp/4.out" && grep -q "error \[target\] target 'wasm-live' cannot include capability 'http'" "$tmp/4.out" \
  && grep -q "fix: remove 'http', or choose TARGET=native-cli" "$tmp/4.out" && ok "wasm-live + http: INVALID, rule and fix shown" || bad "invalid not shown"
[ $rc = 1 ] && [ ! -f "$tmp/bad.config" ] && ok "save refused at the prompt: nothing written" || bad "refused save: exit $rc"
menu "$tmp/bad.config" "$tmp/4b.out" 'target\nwasm-live\ncaps\nhttp\nsave\ny\n' --no-host-checks; rc=$?
[ $rc = 0 ] && [ "$(kvv "$tmp/bad.config" TARGET)" = wasm-live ] && [ "$(kvv "$tmp/bad.config" CAPABILITIES)" = http ] \
  && ok "save accepted: TARGET=wasm-live CAPABILITIES=http kept exactly" || bad "accepted save: exit $rc"
grep -q 'Memory size and limits ..... constrained (target default)' "$tmp/4b.out" && ok "profile left unset (target default), not forced" || bad "profile line"

echo "== 5 a missing host dependency is shown with its fix"
mkdir -p "$tmp/bin"; for t in sh awk sed grep tr sort head tail cut cat wc ls mkdir mv dirname basename env uname date git sha256sum printf fold make; do
    p=$(command -v $t 2>/dev/null) && ln -sf "$p" "$tmp/bin/$t"; done
printf 'custom\ntarget\nwasm-live\nadvanced\ndeps\n\nback\nquit\ny\n' | PATH="$tmp/bin" $M --ui=plain --file "$tmp/dep.config" > "$tmp/5.out" 2>&1
grep -q "error \[host-dep\] Emscripten (emcc), pinned 6.0.9 not found" "$tmp/5.out" && ok "main menu: emsdk not found, as an error" || bad "host-dep error not shown"
grep -q "emsdk: PROBLEM -- Emscripten (emcc), pinned 6.0.9 not found" "$tmp/5.out" && grep -q 'fix: set EMCC. Install emsdk 6.0.9' "$tmp/5.out" \
  && ok "Advanced -> Dependencies: emsdk PROBLEM with its fix" || bad "deps screen: $(screen "$tmp/5.out" 'Dependencies on this computer' | head -6 | tr '\n' ' ')"
grep -q 'Dependencies ............ PROBLEMS: see Dependencies' "$tmp/5.out" && ok "Advanced summarises the problem" || bad "advanced summary"
grep -q '(the target is pinned to Emscripten 6.0.9)' "$tmp/5.out" && ok "the pinned version is shown" || bad "pin not shown"

echo "== 6 whiptail and dialog (recording stubs)"
cat > "$tmp/bin-stub" <<'EOF'
#!/bin/sh
# a whiptail/dialog stand-in: log the arguments; answer --menu, --checklist,
# --inputbox and --yesno from $STUB_ANSWERS (one line per call; '|' separates
# lines; CANCEL = status 1; "EXIT<n> text" = status n); boxes and gauges
# are shown without an answer
printf '%s' "$*" | tr '\n' ' ' >> "$STUB_LOG"; echo >> "$STUB_LOG"
case " $* " in *" --gauge "*) cat > /dev/null; exit 0 ;; *" --textbox "*|*" --msgbox "*) exit 0 ;; esac
n=$(($(cat "$STUB_N" 2>/dev/null || echo 0) + 1)); echo $n > "$STUB_N"
a=$(sed -n "${n}p" "$STUB_ANSWERS")
[ "$a" = CANCEL ] && exit 1
case $a in EXIT*) rc=${a%% *}; rc=${rc#EXIT}; a=${a#* }; printf '%s' "$a" | tr '|' '\n' >&2; exit "$rc" ;; esac
printf '%s' "$a" | tr '|' '\n' >&2
exit 0
EOF
for ui in whiptail dialog; do
    mkdir -p "$tmp/$ui"; cp "$tmp/bin-stub" "$tmp/$ui/$ui"; chmod +x "$tmp/$ui/$ui"
    if [ $ui = dialog ]; then printf 'custom\ncaps\nEXIT2 HELP http|file\nfile|http\nlibs\nCANCEL\nsave\n' > "$tmp/$ui.answers"
    else printf 'custom\ncaps\nfile|http\nlibs\nCANCEL\nsave\n' > "$tmp/$ui.answers"; fi
    STUB_LOG="$tmp/$ui.log" STUB_N="$tmp/$ui.n" STUB_ANSWERS="$tmp/$ui.answers" PATH="$tmp/$ui:$PATH" \
        $M --ui=$ui --file "$tmp/$ui.config" --no-host-checks > "$tmp/$ui.out" 2>&1; rc=$?
    [ $rc = 0 ] && [ "$(kvv "$tmp/$ui.config" CAPABILITIES)" = "file http" ] && [ "$(kvv "$tmp/$ui.config" LIBRARIES)" = "" ] \
      && ok "$ui: checklist answer saved (CAPABILITIES=file http); a cancelled screen changed nothing" || bad "$ui: exit $rc, $(grep -v '^#' "$tmp/$ui.config" 2>/dev/null | tr '\n' ' ')"
    grep -q -- '--backtitle Custom build | .* | native-cli | constrained | VALID, SUPPORTED | code: 2,194 free .*--menu .*start Start from a ready-made configuration' "$tmp/$ui.log" \
      && ok "$ui: back title with the status, and the main menu" || bad "$ui: main menu arguments: $(head -c 300 "$tmp/$ui.log")"
    grep -q -- '--checklist .* file Asynchronous host file I/O .* OFF' "$tmp/$ui.log" && ok "$ui: --checklist with ON/OFF state" || bad "$ui: checklist arguments"
done
grep -q -- '--item-help --help-button --help-status --checklist .* http HTTPS listener (CivetWeb + OpenSSL 3).* OFF HTTPS server (CivetWeb + OpenSSL 3); experimental' "$tmp/dialog.log" \
  && ok "dialog: item help (one line per item) and a Help button" || bad "dialog item help: $(grep -m1 -- '--checklist' "$tmp/dialog.log" | cut -c1-300)"
grep -q -- '--title Help: http --textbox' "$tmp/dialog.log" && [ "$(grep -c -- '--item-help' "$tmp/dialog.log")" -ge 2 ] \
  && sed -n '/--title Help: http/,$p' "$tmp/dialog.log" | grep -m1 -- '--checklist' | grep -q 'file Asynchronous host file I/O[^O]* ON ' \
  && ok "dialog: Help on http shown, then the checklist again with file still ticked" || bad "dialog help round trip"

if [ "${GPK2_MENU_REAL_TUI:-0}" = 1 ]; then
    echo "== 6b the real whiptail (auto-detected) and dialog on a pseudo-terminal"
    # on the distribution screen, six Down keys from Glon Standard (the default
    # for a new file) to Custom build, Enter; then nine from Start to "Save",
    # Enter.  The terminal's own Down key (terminfo kcud1; ESC O B for xterm).
    dn=$(TERM=xterm tput kcud1 2>/dev/null || printf '\033OB')
    cr=$(printf '\r')
    # one batch per screen, after it is up: whiptail/dialog drop keys typed
    # before they start.  timeout: a lost key fails the check, never hangs.
    k1="$dn$dn$dn$dn$dn$dn$cr"; k2="$dn$dn$dn$dn$dn$dn$dn$dn$dn$cr"
    for ui in whiptail dialog; do
        if ! command -v $ui >/dev/null 2>&1 || ! command -v script >/dev/null 2>&1; then bad "$ui or script not installed"; continue; fi
        sel=$ui; [ $ui = whiptail ] && sel=auto
        { sleep 4; printf '%s' "$k1"; sleep 8; printf '%s' "$k2"; sleep 8; } | TERM=xterm timeout 90 script -q -e -c \
            "sh scripts/glon-menuconfig.sh --ui=$sel --file $tmp/real-$ui.config --no-host-checks" /dev/null > "$tmp/real-$ui.out" 2>&1; rc=$?
        [ $rc = 0 ] && [ "$(kvv "$tmp/real-$ui.config" TARGET)" = native-cli ] && ok "real $ui (--ui=$sel): navigated to Save, glon.config written" \
            || bad "real $ui: exit $rc, $(tr -cd '[:print:]\n' < "$tmp/real-$ui.out" | tail -3 | tr '\n' ' ' | cut -c1-200)"
    done
fi

echo "== 7 make menuconfig"
printf 'custom\ncaps\nfile\nsave\n' | make --no-print-directory menuconfig MENUCONFIG_UI=plain MENUCONFIG_FILE="$tmp/make.config" MENUCONFIG_NO_HOST_CHECKS=1 > "$tmp/7.out" 2>&1; rc=$?
[ $rc = 0 ] && [ "$(kvv "$tmp/make.config" CAPABILITIES)" = file ] && ok "make menuconfig saved MENUCONFIG_FILE" || bad "make menuconfig: exit $rc"
printf '\n' | make --no-print-directory menuconfig MENUCONFIG_UI=plain MENUCONFIG_FILE="$tmp/none.config" MENUCONFIG_NO_HOST_CHECKS=1 > "$tmp/7b.out" 2>&1; rc=$?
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

echo "== 9 presets"
for pf in config/presets/*.config; do
    n=$(basename "$pf" .config); g=$(sed -n 's/^# group: //p' "$pf")
    cnt=$(grep -l "^# group: $g\$" config/presets/*.config | wc -l | tr -d ' ')
    if [ "$cnt" = 1 ]; then a="start\n$g\n\ny\nsave\n"; else a="start\n$g\n$n\n\ny\nsave\n"; fi
    menu "$tmp/pre-$n.config" "$tmp/pre-$n.out" "$a" --no-host-checks; rc=$?
    d=; for k in TARGET PROFILE CAPABILITIES LIBRARIES CFLAGS; do [ "$(kvv "$pf" $k)" = "$(kvv "$tmp/pre-$n.config" $k 2>/dev/null)" ] || d="$d $k"; done
    [ $rc = 0 ] && [ -z "$d" ] && ok "preset $n ($g): loaded and saved exactly" || bad "preset $n: exit $rc, differs:$d"
done
menu "$tmp/pm.config" "$tmp/pm.out" 'start\nWorlds\n\ny\nprofile\nserver\nsave\ny\n' --no-host-checks; rc=$?
[ "$(kvv "$tmp/pm.config" PROFILE)" = server ] && [ "$(kvv "$tmp/pm.config" CAPABILITIES)" = "file http task loop" ] \
  && ok "after a preset the memory profile alone changes (server), features kept" || bad "memory after preset: exit $rc"
grep -q 'Worlds development base' "$tmp/pm.out" && grep -q 'not a complete Glon Worlds (W5.7) server' "$tmp/pm.out" \
  && ok "Worlds preset: 'Worlds development base', not a complete W5.7 server" || bad "Worlds wording"
menu "$tmp/pi.config" "$tmp/pi.out" 'start\nIntent\n\nGames\n\n\nquit\n' --no-host-checks; rc=$?
[ $rc = 1 ] && [ ! -f "$tmp/pi.config" ] && ! grep -q 'Load this preset' "$tmp/pi.out" && ! grep -q '(modified)' "$tmp/pi.out" \
  && ok "Intent and Games: explanation only; nothing selected, modified or saved" || bad "informational presets: exit $rc"
grep -q 'Intent .*needs integration' "$tmp/pi.out" && grep -q 'Games .*needs integration' "$tmp/pi.out" && grep -q "declarative native GUI" "$tmp/pi.out" \
  && grep -q 'State: needs integration. *Nothing is selected or saved.' "$tmp/pi.out" && ok "Intent and Games marked 'needs integration', with their help" || bad "informational wording"
grep -q 'Standard .*4 presets.*ready' "$tmp/pi.out" && ok "groups show their presets and state" || bad "group lines"

echo "== 10 the HTTPS warning"
grep -q '!!! The HTTPS server is experimental: do not expose it to the public internet.' "$tmp/pre-services-web.out" \
  && grep -q 'DO NOT EXPOSE IT TO THE PUBLIC INTERNET' "$tmp/pre-services-web.out" && ok "the preset view of an http preset carries the full warning" || bad "preset warning"
grep -q 'DO NOT EXPOSE' "$tmp/pre-minimal.out" && bad "warning on a preset without http" || ok "no warning on a preset without http"
menu "$tmp/rv.config" "$tmp/rv1.out" 'caps\nfile http\nreview\n\nquit\ny\n' --no-host-checks
screen "$tmp/rv1.out" 'Review configuration' > "$tmp/rv1.screen"
[ "$(grep -n 'DO NOT EXPOSE IT TO THE PUBLIC INTERNET' "$tmp/rv1.screen" | head -1 | cut -d: -f1)" -lt "$(grep -n '^The build produces' "$tmp/rv1.screen" | cut -d: -f1)" ] 2>/dev/null \
  && ok "Review with http: the warning comes before the contents" || bad "review warning"
grep -q '^- http: run with --host-bridge native' "$tmp/rv1.screen" && grep -q '^Compiled in      file' "$tmp/rv1.screen" \
  && ok "Review lists compiled-in features and known limitations" || bad "review contents"
menu "$tmp/rv.config" "$tmp/rv2.out" 'caps\nfile\nreview\n\nquit\ny\n' --no-host-checks
screen "$tmp/rv2.out" 'Review configuration' | grep -q 'DO NOT EXPOSE' && bad "warning on Review without http" || ok "Review without http: no warning"
menu "$tmp/rv.config" "$tmp/rv3.out" 'caps\nhttp loop sec sqlite\nreview\n\nquit\ny\n' --no-host-checks
screen "$tmp/rv3.out" 'Review configuration' > "$tmp/rv3.screen"
grep '^Loaded at start' "$tmp/rv3.screen" | grep -q -w -e sec -e sqlite && bad "Review: sec/sqlite listed as loaded at start" \
  || { grep -q '^Loaded on use    sec sqlite (only when a program names sec/ or sqlite/)$' "$tmp/rv3.screen" \
       && ok "Review: sec and sqlite are loaded on use, not at start" || bad "Review on-use line: $(grep '^Loaded' "$tmp/rv3.screen" | tr '\n' ' ')"; }
grep -q '^Shared: strings-ext (+504 code) is counted once' "$tmp/rv3.out" \
  && grep -q 'sec  .*\[provisional, +0 code, shares strings-ext\]' "$tmp/rv3.out" && grep -q 'task  .*\[supported, +2,276 code, shares strings-ext\]' "$tmp/rv3.out" \
  && ! grep -q '\[[a-z]*, +504 code' "$tmp/rv3.out" \
  && ok "feature checklist: each feature's own cost; shared strings-ext counted once" || bad "checklist costs: $(grep -E 'Shared:|\] (sec|task) ' "$tmp/rv3.out" | head -3 | tr '\n' ' ')"

echo "== 11 contextual help"
menu "$tmp/h.config" "$tmp/h.out" 'caps\n?\n?http\nfile http\nsave\n' --no-host-checks; rc=$?
[ $rc = 0 ] && [ "$(kvv "$tmp/h.config" CAPABILITIES)" = "file http" ] && grep -q 'Compiles an HTTPS server into glon' "$tmp/h.out" \
  && grep -q '\[loop\] Constant-depth loops' "$tmp/h.out" && ok "plain ? and ?http show help and return to the checklist" || bad "plain help: exit $rc"
menu "$tmp/t.config" "$tmp/t.out" 'help\nfeatures\n\nmemory\n\n\nquit\n' --no-host-checks
grep -q 'Host features (capabilities) are C code compiled into the glon' "$tmp/t.out" && grep -q 'Glon libraries are Glon source code' "$tmp/t.out" \
  && ok "help: host features vs Glon libraries" || bad "features topic"
grep -q 'Glon runs inside a fixed block of memory measured in cells' "$tmp/t.out" && ok "help: memory profiles" || bad "memory topic"
screen "$tmp/1.out" 'Built-in host features' | grep -q '^http  HTTPS server (CivetWeb + OpenSSL 3); experimental, never expose it to the internet' \
  && ok "the feature screen shows every item's one-line help" || bad "one-line help"

echo "== 12 code space in detail"
menu "$tmp/b.config" "$tmp/b.out" 'profile\nserver-https\ncaps\nfile http\nbudget\n\nquit\ny\n' --no-host-checks
printf 'PROFILE=server-https\nCAPABILITIES=file http\n' > "$tmp/b.ref"
kvo=$($G check --config "$tmp/b.ref" --no-host-checks --format=kv); kf() { echo "$kvo" | sed -n "s/^$1=//p"; }
bs=$(screen "$tmp/b.out" 'Code space in detail')
echo "$bs" | grep -q "Code area of server-https .* $(num $(kf CODE_CAP)) cells" && echo "$bs" | grep -q "reserved .* $(kf CODE_RESERVED)\$" \
  && echo "$bs" | grep -q "Glon runtime .* $(num $(kf CODE_RUNTIME))\$" && echo "$bs" | grep -q "libraries .* $(num $(kf CODE_LIBRARIES))\$" \
  && echo "$bs" | grep -q "free for your program .* $(num $(kf CODE_FREE))\$" && ok "figures equal the validator's ($(kf CODE_CAP) = $(kf CODE_RESERVED) + $(kf CODE_RUNTIME) + $(kf CODE_LIBRARIES) + $(kf CODE_FREE))" || bad "budget figures: $(echo "$bs" | head -8 | tr '\n' '|')"
miss=; for l in $(kf LIB_CHAIN); do echo "$bs" | grep -q -E "^ +$l +[0-9,]+\$" || miss="$miss $l"; done
[ -z "$miss" ] && ok "every library of the chain is itemised" || bad "libraries missing:$miss"

echo "== 13 the result cache"
r=$tmp/root; mkdir -p "$r/scripts"; cp -R config profiles "$r/"; cp scripts/glon-config.sh scripts/glon-menuconfig.sh "$r/scripts/"
RM="sh $r/scripts/glon-menuconfig.sh"
printf 'custom\nprofile\n\nquit\n' | GLON_MENU_TRACE="$tmp/c1.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c1.out" 2>&1
printf 'custom\nprofile\n\nquit\n' | GLON_MENU_TRACE="$tmp/c2.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c2.out" 2>&1
m1=$(grep -c '^miss ' "$tmp/c1.trace"); h2=$(grep -c '^hit ' "$tmp/c2.trace"); m2=$(grep -c '^miss ' "$tmp/c2.trace")
[ "$m1" -ge "$np" ] && [ "$m2" = 0 ] && [ "$h2" -ge "$np" ] && ok "second session: every check a cache hit ($m1 misses, then $h2 hits, 0 misses)" || bad "cache: $m1 misses, then $h2 hits, $m2 misses"
[ "$(screen "$tmp/c1.out" 'Memory size and limits')" = "$(screen "$tmp/c2.out" 'Memory size and limits')" ] && ok "cached and uncached screens are identical" || bad "cached screen differs"
grep -q '  checking' "$tmp/c1.out" && ! grep -q '  checking' "$tmp/c2.out" && ok "progress shown while checking; none when cached" || bad "progress lines"
sed -i 's/^CODE_CAP=17408$/CODE_CAP=18432/' "$r/profiles/desktop-4m.profile"
printf 'custom\nprofile\n\nquit\n' | GLON_MENU_TRACE="$tmp/c3.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c3.out" 2>&1
[ "$(grep -c '^miss ' "$tmp/c3.trace")" -ge "$np" ] && screen "$tmp/c3.out" 'Memory size and limits' | grep -q -E 'desktop-4m +4M +18,432' \
  && ok "editing a profile invalidates every cached verdict (desktop-4m now 18,432)" || bad "invalidation: $(grep -c '^miss ' "$tmp/c3.trace") misses"
awk '/^start /{ if (open) bad = 1; open = 1 } /^(miss|miss-session) /{ open = 0 } END { exit bad }' "$tmp/c1.trace" "$tmp/c3.trace" \
  && ok "one validator at a time (start/finish never overlap)" || bad "overlapping checks"
printf 'custom\nadvanced\ntree\n/nonexistent-gpk2-deps\nback\nprofile\n\nquit\ny\n' | GLON_MENU_TRACE="$tmp/c4.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c4.out" 2>&1
# once DEPS is set (the first session-only check), nothing is read from or
# written to the persistent cache
awk 'f && /^(hit|miss) / { bad = 1 } /^miss-session / { f = 1 } END { exit !(f && !bad) }' "$tmp/c4.trace" \
  && ok "with DEPS set, checks are kept for the session only" || bad "DEPS selection used the persistent cache"
n1=$(ls "$r/build/menuconfig/cache" | wc -l | tr -d ' ')
printf 'custom\nquit\n' | GLON_MENU_TRACE="$tmp/c5.trace" $RM --ui=plain --file "$tmp/c.config" > "$tmp/c5.out" 2>&1
! grep -q '^\(hit\|miss\) ' "$tmp/c5.trace" && grep -q '^miss-session ' "$tmp/c5.trace" && [ "$(ls "$r/build/menuconfig/cache" | wc -l | tr -d ' ')" = "$n1" ] \
  && ok "host-probing checks are kept for the session only (nothing written)" || bad "host checks cached"

echo "== 14 the distribution screen and pages"
dmenu "$tmp/d.config" "$tmp/14.out" '\n' --no-host-checks; rc=$?
ds=$(screen "$tmp/14.out" 'Choose a Glon distribution')
for t in 'Minimal Glon .*Ready' 'Glon Standard .*files, loops and the Standard libraries .*Ready' 'Glon Intent .*Not yet integrated' 'Glon Services .*Ready' \
         'Glon Worlds .*development runtime .*Ready (development)' 'Glon Games .*Not yet integrated' 'Glon WASM .*Ready' 'Custom build .*choose everything yourself'; do
    echo "$ds" | grep -q "$t" || bad "distribution line: $t"
done
[ "$(echo "$ds" | grep -c -E '^ .[ 0-9][0-9]\) ')" = 8 ] && ok "eight entries: seven distributions and Custom build, with availability" || bad "entries: $(echo "$ds" | grep -c -E '^ .[ 0-9][0-9]\) ')"
echo "$ds" | grep -q '^ \* 2) standard ' && ok "a new file starts at Glon Standard" || bad "default item"
[ $rc = 1 ] && [ ! -f "$tmp/d.config" ] && ok "leaving the distribution screen saves nothing (exit 1)" || bad "leave: exit $rc"
dmenu "$tmp/d.config" "$tmp/14b.out" 'standard\n\nintent\n\ngames\n\nworlds\n\nservices\n\n\n' --no-host-checks; rc=$?
[ $rc = 1 ] && [ ! -f "$tmp/d.config" ] && ok "reading pages and choosing Back saves nothing" || bad "pages: exit $rc"
sp=$(screen "$tmp/14b.out" 'Glon Standard')
echo "$sp" | grep -q '^Availability   Ready: a tested combination' && echo "$sp" | grep -q '^Contains       the glon command; file access; constant-depth loops' \
  && echo "$sp" | grep -q '^This computer  ready to build' && echo "$sp" | grep -q 'Not included: the HTTPS server (choose Glon Services)' \
  && ! echo "$sp" | grep -q '^! The HTTPS server is experimental' && grep -q 'Build or back? \[b = build, Enter = back\]' "$tmp/14b.out" \
  && ok "Glon Standard page: explanation, availability, contents, readiness, no HTTPS server and no warning (RC1, B2), Build/Back" || bad "standard page: $(echo "$sp" | head -12 | tr '\n' '|')"
for n in Intent Games; do
    ip=$(sed -n "/== Glon $n ==/,/(Enter = back)/p" "$tmp/14b.out")
    echo "$ip" | grep -q 'Availability   Not yet integrated' && ! echo "$ip" | grep -q 'Build or back' \
      && ok "Glon $n: not yet integrated, Back only" || bad "Glon $n page"
done
wp=$(screen "$tmp/14b.out" 'Glon Worlds')
echo "$wp" | grep -q 'Ready (development runtime)' && echo "$wp" | grep -q 'not the complete Glon Worlds W5.7 messaging' \
  && echo "$wp" | grep -q '^! The HTTPS server' && ok "Glon Worlds page: development runtime, not the complete W5.7 messaging application" || bad "worlds page"
printf 'wasm\nkaka\n\n\n' | PATH="$tmp/bin" $M --ui=plain --file "$tmp/dw.config" > "$tmp/14c.out" 2>&1
wa=$(sed -n '/== Glon WASM ==/,/(Enter = back)/p' "$tmp/14c.out")
grep -q '1) standalone' "$tmp/14c.out" && grep -q '4) kaka' "$tmp/14c.out" && echo "$wa" | grep -q '^Module         WASM: Kaka game module' \
  && ok "Glon WASM: one distribution, a choice of the four modules" || bad "wasm modules"
echo "$wa" | grep -q 'cannot build yet' && echo "$wa" | grep -q 'fix: set EMCC. Install emsdk 6.0.9' && ! echo "$wa" | grep -q 'Build or back' \
  && ok "without emcc: 'cannot build yet' with the fix, and no Build" || bad "wasm missing emcc: $(echo "$wa" | tail -5 | tr '\n' '|')"
cp config/presets/minimal.config "$tmp/ow.config"
dmenu "$tmp/ow.config" "$tmp/14d.out" 'standard\nb\nn\n\n' --no-host-checks; rc=$?
grep -q 'Replace your saved configuration?' "$tmp/14d.out" && [ "$(sed -n 's/^CAPABILITIES=//p' "$tmp/ow.config")" = "" ] && ! grep -q '== Building' "$tmp/14d.out" \
  && ok "Build over a different saved file asks first; No keeps it and builds nothing" || bad "interactive overwrite: exit $rc"
dmenu "$tmp/cb.config" "$tmp/14e.out" 'custom\nback\n\n' --no-host-checks; rc=$?
grep -q 'build *Save and build now' "$tmp/14e.out" && grep -q 'back *Back to the distributions' "$tmp/14e.out" && [ "$(grep -c '== Choose a Glon distribution ==' "$tmp/14e.out")" = 2 ] \
  && ok "Custom build: Save and build now, and Back to the distributions" || bad "custom items"

echo "== 15 make menuconfig DIST=... without screens"
NI="make --no-print-directory menuconfig MENUCONFIG_NO_HOST_CHECKS=1 MENUCONFIG_FILE=$tmp/ni.config"
# the script's status: make exits 2 on any failing recipe and names the
# recipe's own status as "Error N"
mkrc() { r=$(sed -n 's/.*menuconfig\] Error \([0-9]*\)$/\1/p' "$1" | tail -1); [ -n "$r" ] && echo "$r" || echo "$2"; }
ni() { $NI "$@" > "$tmp/ni.out" 2>&1; mkrc "$tmp/ni.out" $?; }
[ "$(ni DIST=nosuch)" = 2 ] && grep -q "unknown distribution 'nosuch'; choose one of: minimal standard intent services worlds games wasm" "$tmp/ni.out" && ok "unknown DIST: usage error listing the names" || bad "DIST=nosuch"
[ "$(ni DIST=intent BUILD=1)" = 5 ] && grep -q 'Glon Intent is not yet integrated' "$tmp/ni.out" && [ ! -f "$tmp/ni.config" ] && ok "DIST=intent: not yet integrated (5), nothing saved" || bad "DIST=intent"
[ "$(ni DIST=games)" = 5 ] && ok "DIST=games: not yet integrated (5)" || bad "DIST=games"
[ "$(ni BUILD=1)" = 2 ] && grep -q 'need DIST=NAME' "$tmp/ni.out" && ok "BUILD without DIST: usage error" || bad "BUILD alone"
[ "$(ni DIST=standard BUILD=maybe)" = 2 ] && [ "$(ni DIST=standard MODULE=shop)" = 2 ] && [ "$(ni DIST=wasm MODULE=bogus)" = 2 ] \
  && ok "BUILD=maybe, MODULE on a single distribution, an unknown module: usage errors" || bad "strict arguments"
[ "$(ni DIST=standard)" = 0 ] && [ "$(sel() { grep -v '^#' "$1"; }; sel "$tmp/ni.config" | tr '\n' ' ')" = "$(grep -v '^#' config/presets/standard.config | tr '\n' ' ')" ] \
  && grep -q 'not built (no BUILD=1)' "$tmp/ni.out" && ok "DIST=standard: saved exactly the standard preset, not built" || bad "DIST=standard save"
[ "$(ni DIST=standard)" = 0 ] && ok "the same configuration again: no overwrite question" || bad "same again"
[ "$(ni DIST=minimal)" = 4 ] && grep -q 'already holds a different configuration' "$tmp/ni.out" && grep -q 'CAPABILITIES=file loop' "$tmp/ni.config" \
  && ok "a different saved file is protected (4) and left unchanged" || bad "overwrite protection"
[ "$(ni DIST=minimal OVERWRITE=1)" = 0 ] && [ "$(sed -n 's/^CAPABILITIES=//p' "$tmp/ni.config")" = "" ] && ok "OVERWRITE=1 replaces it" || bad "OVERWRITE=1"
[ "$(ni DIST=wasm MODULE=kaka OVERWRITE=1)" = 0 ] && [ "$(sed -n 's/^TARGET=//p' "$tmp/ni.config")" = wasm-kaka ] \
  && [ "$(ni DIST=wasm MODULE=wasm-shop OVERWRITE=1)" = 0 ] && [ "$(sed -n 's/^TARGET=//p' "$tmp/ni.config")" = wasm-shop ] \
  && ok "DIST=wasm MODULE=kaka / wasm-shop select those presets" || bad "wasm modules"
printf 'TARGET=native-cli\nPROFILE=constrained\nCAPABILITIES=\nLIBRARIES=\n' > "$tmp/ni.config"
PATH="$tmp/bin" make --no-print-directory menuconfig DIST=wasm MENUCONFIG_FILE="$tmp/ni.config" > "$tmp/ni.out" 2>&1; rc=$(mkrc "$tmp/ni.out" $?)
[ $rc = 5 ] && grep -q 'cannot be built on this computer' "$tmp/ni.out" && grep -q 'fix: set EMCC' "$tmp/ni.out" && [ "$(sed -n 's/^TARGET=//p' "$tmp/ni.config")" = native-cli ] \
  && ok "a missing dependency: 5, with the fix, nothing saved" || bad "missing dep: exit $rc"

sh scripts/glon-menuconfig.sh --dist intent > /dev/null 2>&1; a=$?; sh scripts/glon-menuconfig.sh --dist nosuch > /dev/null 2>&1; b=$?
[ $a = 5 ] && [ $b = 2 ] && ok "run directly, the script exits with its own statuses (5 not integrated, 2 usage)" || bad "direct statuses: $a $b"

echo "== 16 builds"
make --no-print-directory menuconfig DIST=minimal BUILD=1 OVERWRITE=1 MENUCONFIG_FILE="$tmp/fail.config" CC=false > "$tmp/fail.out" 2>&1; rc=$(mkrc "$tmp/fail.out" $?)
lg=$(sed -n 's/^  full build log   //p' "$tmp/fail.out")
[ $rc = 6 ] && grep -q 'Minimal Glon: BUILD FAILED.' "$tmp/fail.out" && ! grep -q 'BUILT\.' "$tmp/fail.out" && [ -f "$lg" ] && grep -q 'false' "$lg" \
  && grep -q 'is saved; nothing was installed or deleted' "$tmp/fail.out" \
  && ok "a failing build (CC=false): exit 6, BUILD FAILED, no success message, log kept ($lg)" || bad "failed build: exit $rc: $(tail -6 "$tmp/fail.out" | tr '\n' '|')"
if [ "${GPK2_MENU_BUILD:-0}" = 1 ]; then
    touch glon.c
    make --no-print-directory menuconfig DIST=standard BUILD=1 MENUCONFIG_FILE="$tmp/ok.config" > "$tmp/ok.out" 2>&1; rc=$(mkrc "$tmp/ok.out" $?)
    man=$(sed -n 's/^  manifest         \([^ ]*\) .*/\1/p' "$tmp/ok.out"); lg=$(sed -n 's/^  build log        //p' "$tmp/ok.out")
    [ $rc = 0 ] && grep -q 'Glon Standard: BUILT.' "$tmp/ok.out" && [ -f "$man" ] && grep -q '(record: reproducible)' "$tmp/ok.out" && [ -f "$lg" ] \
      && grep -q 'run it           .*/glon your-program.glon --io-root DIR --allow-file-read --allow-file-write$' "$tmp/ok.out" \
      && ! grep -q 'DO NOT EXPOSE IT TO THE PUBLIC INTERNET' "$tmp/ok.out" && ./glon "$man" > /dev/null 2>&1 \
      && ok "DIST=standard BUILD=1: BUILT, glon runs, manifest reproducible, log, run line (no HTTPS server, no warning)" || bad "standard build: exit $rc: $(tail -8 "$tmp/ok.out" | tr '\n' '|')"
    if command -v emcc >/dev/null 2>&1; then
        for f in demo/shop/glon.wasm; do [ -f "$f" ] && cp -p "$f" "$tmp/saved-shop.wasm"; done
        make --no-print-directory menuconfig DIST=wasm MODULE=shop BUILD=1 MENUCONFIG_FILE="$tmp/w.config" > "$tmp/w.out" 2>&1; rc=$(mkrc "$tmp/w.out" $?)
        [ -f "$tmp/saved-shop.wasm" ] && cp -p "$tmp/saved-shop.wasm" demo/shop/glon.wasm
        [ $rc = 0 ] && grep -q 'Glon WASM: BUILT.' "$tmp/w.out" && grep -q 'module           .*/demo/shop/glon.wasm' "$tmp/w.out" \
          && ok "DIST=wasm MODULE=shop BUILD=1: BUILT, the module path reported" || bad "wasm build: exit $rc"
    fi
    touch glon.c
    dmenu "$tmp/ib.config" "$tmp/ib.out" 'worlds\nb\n' --no-host-checks; rc=$?
    [ $rc = 0 ] && grep -q 'Glon Worlds: BUILT.' "$tmp/ib.out" && grep -q 'development runtime, not the complete Glon Worlds' "$tmp/ib.out" \
      && [ "$(grep -v '^#' "$tmp/ib.config" | tr '\n' ' ')" = "$(grep -v '^#' config/presets/worlds-base.config | tr '\n' ' ')" ] \
      && ok "interactive Glon Worlds -> Build: saved the preset, BUILT, development-runtime note" || bad "interactive build: exit $rc: $(tail -6 "$tmp/ib.out" | tr '\n' '|')"
else
    echo "  (successful builds: on the runner, GPK2_MENU_BUILD=1)"
fi

echo "== 17 resource estimates (loader, globals, symbols, sites) in the menu"
menu "$tmp/cap.config" "$tmp/17.out" 'caps\nfile\nlibs\ncase block list strings-text numbers\nprofile\n\nreview\n\nquit\ny\n' --no-host-checks
grep -q "error \[capacity\] the selection's libraries need about 17028 loader (estimate) but profile 'constrained' has 14800" "$tmp/17.out" \
  && grep -q 'fix: choose a profile where everything fits: constrained-notask' "$tmp/17.out" \
  && ok "64K text set + file: the loader overflow is an error, with the profiles where everything fits" || bad "capacity error not shown"
grep -q '^Estimated  *loader 17,028/14,800  globals 175/256  symbols 359/512  sites 177/640' "$tmp/17.out" && ok "the main screen shows the estimated loader, globals, symbols and sites" || bad "estimate line: $(grep -m1 Estimated "$tmp/17.out")"
s17=$(screen "$tmp/17.out" 'Memory size and limits')
echo "$s17" | grep -q -E '^ .[ 0-9][0-9]\) constrained +64K .*NO: loader$' && echo "$s17" | grep -q -E 'constrained-notask 64K .*fits, 1,265 free' \
  && ok "the memory screen names the limiting resource (constrained: NO: loader; constrained-notask fits)" || bad "profile verdicts: $(echo "$s17" | grep constrained | tr '\n' '|')"
r17=$(screen "$tmp/17.out" 'Review configuration')
echo "$r17" | grep -q '^STATUS: INVALID' && echo "$r17" | grep -q '^Estimated' && echo "$r17" | grep -q 'config-check measures code, loader, globals, symbols' \
  && ok "Review: INVALID, the estimates, and config-check named as the authority" || bad "review estimates"
menu "$tmp/cap2.config" "$tmp/17b.out" 'caps\nfile\nlibs\ncase block list strings-text numbers\nprofile\nconstrained-notask\nsave\n' --no-host-checks; rc=$?
[ $rc = 0 ] && [ "$(kvv "$tmp/cap2.config" PROFILE)" = constrained-notask ] && ok "the same selection on constrained-notask is valid and saved" || bad "notask save: exit $rc"

echo "GLON_CONFIG_MENU $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]

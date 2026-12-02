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
#   11 contextual help: plain ? and ?NAME keep the ticks; help topics
#   12 code space in detail: the validator's figures, per library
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
# menu FILE OUT ANSWERS [ARGS...]: a plain session fed by ANSWERS (\n-separated)
menu() { f=$1; o=$2; a=$3; shift 3; printf "$a" | $M --ui=plain --file "$f" "$@" > "$o" 2>&1; }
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
mkdir -p "$tmp/bin"; for t in sh awk sed grep tr sort head tail cut cat wc ls mkdir mv dirname basename env uname date git sha256sum printf fold; do
    p=$(command -v $t 2>/dev/null) && ln -sf "$p" "$tmp/bin/$t"; done
printf 'target\nwasm-live\nadvanced\ndeps\n\nback\nquit\ny\n' | PATH="$tmp/bin" $M --ui=plain --file "$tmp/dep.config" > "$tmp/5.out" 2>&1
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
    if [ $ui = dialog ]; then printf 'caps\nEXIT2 HELP http|file\nfile|http\nlibs\nCANCEL\nsave\n' > "$tmp/$ui.answers"
    else printf 'caps\nfile|http\nlibs\nCANCEL\nsave\n' > "$tmp/$ui.answers"; fi
    STUB_LOG="$tmp/$ui.log" STUB_N="$tmp/$ui.n" STUB_ANSWERS="$tmp/$ui.answers" PATH="$tmp/$ui:$PATH" \
        $M --ui=$ui --file "$tmp/$ui.config" --no-host-checks > "$tmp/$ui.out" 2>&1; rc=$?
    [ $rc = 0 ] && [ "$(kvv "$tmp/$ui.config" CAPABILITIES)" = "file http" ] && [ "$(kvv "$tmp/$ui.config" LIBRARIES)" = "" ] \
      && ok "$ui: checklist answer saved (CAPABILITIES=file http); a cancelled screen changed nothing" || bad "$ui: exit $rc, $(grep -v '^#' "$tmp/$ui.config" 2>/dev/null | tr '\n' ' ')"
    grep -q -- '--backtitle .* | native-cli | constrained | VALID, SUPPORTED | code: 2,194 free .*--menu .*start Start from a ready-made configuration' "$tmp/$ui.log" \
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
    # nine Down keys from the default item (Start) to "Save", then Enter; the
    # terminal's own Down key (terminfo kcud1; ESC O B for xterm)
    dn=$(TERM=xterm tput kcud1 2>/dev/null || printf '\033OB')
    keys="$dn$dn$dn$dn$dn$dn$dn$dn$dn$(printf '\r')"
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

echo "== 11 contextual help"
menu "$tmp/h.config" "$tmp/h.out" 'caps\n?\n?http\nfile http\nsave\n' --no-host-checks; rc=$?
[ $rc = 0 ] && [ "$(kvv "$tmp/h.config" CAPABILITIES)" = "file http" ] && grep -q 'Compiles a web server into glon' "$tmp/h.out" \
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
printf 'profile\n\nquit\n' | GLON_MENU_TRACE="$tmp/c1.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c1.out" 2>&1
printf 'profile\n\nquit\n' | GLON_MENU_TRACE="$tmp/c2.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c2.out" 2>&1
m1=$(grep -c '^miss ' "$tmp/c1.trace"); h2=$(grep -c '^hit ' "$tmp/c2.trace"); m2=$(grep -c '^miss ' "$tmp/c2.trace")
[ "$m1" -ge "$np" ] && [ "$m2" = 0 ] && [ "$h2" -ge "$np" ] && ok "second session: every check a cache hit ($m1 misses, then $h2 hits, 0 misses)" || bad "cache: $m1 misses, then $h2 hits, $m2 misses"
[ "$(screen "$tmp/c1.out" 'Memory size and limits')" = "$(screen "$tmp/c2.out" 'Memory size and limits')" ] && ok "cached and uncached screens are identical" || bad "cached screen differs"
grep -q '  checking' "$tmp/c1.out" && ! grep -q '  checking' "$tmp/c2.out" && ok "progress shown while checking; none when cached" || bad "progress lines"
sed -i 's/^CODE_CAP=17408$/CODE_CAP=18432/' "$r/profiles/desktop-4m.profile"
printf 'profile\n\nquit\n' | GLON_MENU_TRACE="$tmp/c3.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c3.out" 2>&1
[ "$(grep -c '^miss ' "$tmp/c3.trace")" -ge "$np" ] && screen "$tmp/c3.out" 'Memory size and limits' | grep -q -E 'desktop-4m +4M +18,432' \
  && ok "editing a profile invalidates every cached verdict (desktop-4m now 18,432)" || bad "invalidation: $(grep -c '^miss ' "$tmp/c3.trace") misses"
awk '/^start /{ if (open) bad = 1; open = 1 } /^(miss|miss-session) /{ open = 0 } END { exit bad }' "$tmp/c1.trace" "$tmp/c3.trace" \
  && ok "one validator at a time (start/finish never overlap)" || bad "overlapping checks"
printf 'advanced\ntree\n/nonexistent-gpk2-deps\nback\nprofile\n\nquit\ny\n' | GLON_MENU_TRACE="$tmp/c4.trace" $RM --ui=plain --file "$tmp/c.config" --no-host-checks > "$tmp/c4.out" 2>&1
# once DEPS is set (the first session-only check), nothing is read from or
# written to the persistent cache
awk 'f && /^(hit|miss) / { bad = 1 } /^miss-session / { f = 1 } END { exit !(f && !bad) }' "$tmp/c4.trace" \
  && ok "with DEPS set, checks are kept for the session only" || bad "DEPS selection used the persistent cache"
n1=$(ls "$r/build/menuconfig/cache" | wc -l | tr -d ' ')
printf 'quit\n' | GLON_MENU_TRACE="$tmp/c5.trace" $RM --ui=plain --file "$tmp/c.config" > "$tmp/c5.out" 2>&1
! grep -q '^\(hit\|miss\) ' "$tmp/c5.trace" && grep -q '^miss-session ' "$tmp/c5.trace" && [ "$(ls "$r/build/menuconfig/cache" | wc -l | tr -d ' ')" = "$n1" ] \
  && ok "host-probing checks are kept for the session only (nothing written)" || bad "host checks cached"

echo "GLON_CONFIG_MENU $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]

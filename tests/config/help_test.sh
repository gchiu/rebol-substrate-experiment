#!/bin/sh
# tests/config/help_test.sh -- GPK-2 C6: menu help texts and presets.
#   - config/help has a file for every target, profile, option, library and
#     dependency, every topic the menu opens, the HTTPS warning and the
#     informational presets, each in the documented format;
#   - every config/presets/*.config is a validated, buildable selection
#     (VALID, SUPPORTED) with title, group, order and help; groups are the
#     documented seven, Intent and Games only as help;
#   - nothing offers intent or SQLite; Worlds is the development base.
# Needs only sh and awk (no compiler).
set -u
cd "$(dirname "$0")/../.."
pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "  ok: $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL: $1"; }
kvv() { awk -F= -v k="$2" '$1 == k { sub(/^[^=]*=/, ""); v = $0 } END { print v }' "$1"; }
fmt() {  # fmt FILE [SKIP]: line 1+SKIP a one-liner, the next line empty, then text
    s=${2:-0}
    l1=$(sed -n "$((1 + s))p" "$1"); l2=$(sed -n "$((2 + s))p" "$1"); n=$(wc -l < "$1")
    [ -n "$l1" ] && [ ${#l1} -le 100 ] && [ -z "$l2" ] && [ "$n" -ge $((3 + s)) ]
}

echo "== 1 a help file for every catalogue entry"
for kind in target:config/targets:target profile:profiles:profile option:config/options:option library:config/libraries:library dep:config/deps:dep; do
    k=${kind%%:*}; rest=${kind#*:}; dir=${rest%%:*}; ext=${rest#*:}
    for f in "$dir"/*."$ext"; do
        n=$(basename "$f" ".$ext"); h=config/help/$k-$n.txt
        if [ ! -f "$h" ]; then bad "$k $n: no $h"
        elif fmt "$h"; then ok "$k $n: $h"
        else bad "$k $n: $h is not in the format (one line, empty line, text)"; fi
    done
done
for t in menu presets target memory features-vs-libraries libraries code-space advanced; do
    h=config/help/topic-$t.txt; [ -f "$h" ] && fmt "$h" && ok "topic $t" || bad "topic $t: $h missing or malformed"
done
h=config/help/warning-https.txt
[ -f "$h" ] && fmt "$h" && grep -q 'DO NOT EXPOSE IT TO THE PUBLIC INTERNET' "$h" && grep -q 'serialised' "$h" \
  && ok "the HTTPS warning (AGENTS.md wording)" || bad "warning-https.txt"
for p in intent games; do
    h=config/help/preset-$p.txt
    [ -f "$h" ] && [ "$(sed -n 1p "$h")" = "state: needs integration" ] && fmt "$h" 1 && ok "informational preset $p" || bad "preset-$p.txt"
done
grep -q -i 'declarative native GUI' config/help/preset-intent.txt && ! grep -q -i 'profile.*required\|requires.*desktop' config/help/preset-intent.txt \
  && ok "Intent: a native GUI capability; no memory profile required" || bad "Intent wording"

echo "== 2 presets: validated, buildable, documented"
groups=; np=0
for f in $(for x in config/presets/*.config; do echo "$(sed -n 's/^# order: //p' "$x") $x"; done | sort -n | cut -d' ' -f2); do
    np=$((np + 1)); n=$(basename "$f" .config)
    t=$(sed -n 's/^# title: //p' "$f"); g=$(sed -n 's/^# group: //p' "$f"); o=$(sed -n 's/^# order: //p' "$f"); hp=$(sed -n 's/^# help: //p' "$f")
    [ -n "$t" ] && [ -n "$g" ] && [ -n "$o" ] && [ -n "$hp" ] || { bad "preset $n: title/group/order/help missing"; continue; }
    case " Minimal Standard Services Worlds WASM " in *" $g "*) ;; *) bad "preset $n: group '$g' is not a buildable group"; continue ;; esac
    case " $groups " in *" $g "*) ;; *) groups="$groups $g" ;; esac
    out=$(sh scripts/glon-config.sh check --config "$f" --no-host-checks --format=kv)
    echo "$out" | grep -q '^STATUS=supported$' && ok "preset $n ($g: $t): VALID, SUPPORTED" || bad "preset $n: $(echo "$out" | grep -E '^(STATUS|ERROR)' | head -2 | tr '\n' ' ')"
    echo "$out" | grep -q '^WARNINGS=0$' || bad "preset $n has warnings"
done
[ "$(echo $groups)" = "Minimal Standard Services Worlds WASM" ] && ok "buildable groups in order: Minimal Standard Services Worlds WASM ($np presets)" || bad "groups: $groups"
ls config/presets | grep -q -i -E 'intent|games' && bad "an Intent or Games preset file exists" || ok "Intent and Games have no preset file (help only)"
grep -r -l -i 'intent' config/presets config/options config/libraries config/deps config/validated.list 2>/dev/null | grep -q . \
  && bad "intent appears in the buildable catalogue" || ok "intent is in no preset, option, library, dependency or validated combination"
grep -r -l -i 'sqlite' config/presets config/help 2>/dev/null | grep -q . && bad "SQLite is offered" || ok "no preset or help offers SQLite"
[ "$(sed -n 's/^# title: //p' config/presets/worlds-base.config)" = "Worlds development base" ] && grep -q 'not a complete Glon Worlds (W5.7) server' config/presets/worlds-base.config \
  && ok "Worlds: 'Worlds development base', not a complete W5.7 server" || bad "Worlds title/wording"
nh=0; for f in config/presets/*.config; do
    case " $(kvv "$f" CAPABILITIES) " in *" http "*) nh=$((nh + 1)) ;; esac
done
[ "$nh" -ge 4 ] && ok "$nh presets include http (the menu shows the HTTPS warning on each)" || bad "http presets: $nh"

echo "GLON_CONFIG_HELP $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed)"
[ $fail = 0 ]

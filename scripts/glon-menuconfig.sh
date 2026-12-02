#!/bin/sh
# scripts/glon-menuconfig.sh -- GPK-2 C6: the interactive Glon build
# configuration menu (usability revision: docs/design/GPK-2-C6-USABILITY.md).
#
#   make menuconfig [MENUCONFIG_FILE=glon.config] [MENUCONFIG_UI=plain]
#   sh scripts/glon-menuconfig.sh [--file FILE] [--ui auto|whiptail|dialog|plain]
#                                 [--no-host-checks]
#
# A front end over the read-only catalogue (config/, profiles/), the presets
# (config/presets/*.config, validated selections), the help texts
# (config/help/), the selection file (KEY=VALUE, config/README.md) and
# scripts/glon-config.sh check --format=kv, which supplies every verdict,
# error, fix and code figure.  The menu holds no rules and never adds,
# removes or reorders a choice by itself: an unsupported combination or a
# missing dependency is shown with its rule and fix, and the selection stays
# as chosen.  Only Save writes FILE.
#
# Validator results are cached (sequentially; one validator process at a
# time): verdicts without host probes in build/menuconfig/cache/, keyed by
# the sha256 of the selection, the check mode, the host OS, the catalogue,
# the profiles and glon-config.sh (any edit gives a new key); a selection
# with DEPS, and checks that probe the host, are kept for this session only
# and re-probed when PATH, CC, EMCC or OPENSSL_* change.
#
# UI: whiptail, or dialog, when stdin and stdout are terminals and one is
# installed; otherwise a plain numbered menu on stdin/stdout.  In the plain
# menu a choice is its number or its name; a checklist takes numbers or
# names separated by spaces ('-' none, Enter keep, '?' help, '?NAME' help on
# one item).  GLON_MENU_TRACE=FILE logs each validator call (hit or miss).
# Exit status: 0 saved, 1 left without saving, 2 usage, 3 input ended
# (plain UI; nothing saved).
set -u
LC_ALL=C; export LC_ALL
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CFG=$ROOT/config
HELP=$CFG/help
GC="$ROOT/scripts/glon-config.sh"
FILE=glon.config; UI=${GLON_MENU_UI:-auto}; HOSTOPT=

usage() { sed -n '2,/^set -u/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit "${1:-2}"; }
while [ $# -gt 0 ]; do
    case $1 in
    --file) FILE=${2:-}; shift 2 ;;
    --file=*) FILE=${1#*=}; shift ;;
    --ui) UI=${2:-}; shift 2 ;;
    --ui=*) UI=${1#*=}; shift ;;
    --no-host-checks) HOSTOPT=--no-host-checks; shift ;;
    -h|--help) usage 0 ;;
    *) echo "glon-menuconfig: unknown argument '$1'" >&2; exit 2 ;;
    esac
done
[ -n "$FILE" ] || usage
if [ "$UI" = auto ]; then
    UI=plain
    if [ -t 0 ] && [ -t 1 ]; then
        if command -v whiptail >/dev/null 2>&1; then UI=whiptail
        elif command -v dialog >/dev/null 2>&1; then UI=dialog; fi
    fi
fi
case $UI in
whiptail|dialog) command -v "$UI" >/dev/null 2>&1 || { echo "glon-menuconfig: $UI is not installed (use --ui=plain)" >&2; exit 2; } ;;
plain) ;;
*) echo "glon-menuconfig: unknown UI '$UI' (auto, whiptail, dialog or plain)" >&2; exit 2 ;;
esac

# ---- the catalogue (the same KEY=VALUE reading as glon-config.sh) ---------
kv() {
    awk -v k="$2" '
        /^[ \t]*#/ { next }
        { i = index($0, "="); if (i == 0) next
          key = substr($0, 1, i - 1); gsub(/[ \t]/, "", key)
          if (key != k) next
          v = substr($0, i + 1)
          if (k != "CHECK" && k != "VERSION") sub(/[ \t]+#.*$/, "", v)
          sub(/^[ \t]+/, "", v); sub(/[ \t]+$/, "", v); val = v; found = 1 }
        END { if (found) print val }' "$1" 2>/dev/null
}
words() { echo "$*" | tr ',' ' ' | tr -s ' \t' '  ' | sed 's/^ //; s/ $//'; }
has() { case " $1 " in *" $2 "*) return 0 ;; esac; return 1; }
num() { echo "$1" | awk '{ s = $1; n = ""; if (s ~ /^-/) { n = "-"; s = substr(s, 2) } while (length(s) > 3) { n2 = "," substr(s, length(s) - 2) n2; s = substr(s, 1, length(s) - 3) } print n s n2 }'; }
lib_cost() { _c=0; for _l in $1; do _v=$(kv "$CFG/libraries/$_l.library" COST_CODE); _c=$((_c + ${_v:-0})); done; echo $_c; }
names_of() { for _f in "$1"/*."$2"; do [ -f "$_f" ] && kv "$_f" NAME; done; }
options_ordered() { for _f in "$CFG"/options/*.option; do echo "$(kv "$_f" ORDER) $(kv "$_f" NAME)"; done | sort -n | awk '{ print $2 }'; }
sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum | cut -d' ' -f1; else shasum -a 256 | cut -d' ' -f1; fi; }
CORE_LIBS=$(kv "$CFG/runtime.conf" CORE_LIBRARIES)
CAP_LIBS=$(for _f in "$CFG"/options/*.option; do kv "$_f" LIBRARIES; done | tr '\n' ' ')

# ---- help texts (config/help: line 1 one-line help, then text, Limitations:) --
hfile() { echo "$HELP/$1.txt"; }
h_one() { _f=$(hfile "$1"); [ -f "$_f" ] || { echo "(no help: $1)"; return; }; case $1 in preset-*) sed -n 2p "$_f" ;; *) sed -n 1p "$_f" ;; esac; }
h_body() {  # the text after the one-liner, without the Limitations section
    _f=$(hfile "$1"); [ -f "$_f" ] || { echo "(no help text for $1)"; return; }
    _s=3; case $1 in preset-*) _s=4 ;; esac
    sed -n "$_s,\$p" "$_f" | sed '/^Limitations:$/,$d'
}
h_limits() { _f=$(hfile "$1"); [ -f "$_f" ] && sed -n '/^Limitations:$/,$p' "$_f" | sed -n 's/^- //p'; }

# ---- the selection ----------------------------------------------------------
S_TARGET=native-cli; S_PROFILE=; S_CAPS=; S_LIBS=; S_CFLAGS=; S_DEPS=; S_PLATFORM=
LOADED=no
if [ -f "$FILE" ]; then
    LOADED=yes
    v=$(kv "$FILE" TARGET); [ -n "$v" ] && S_TARGET=$v
    S_PROFILE=$(kv "$FILE" PROFILE); S_CAPS=$(words "$(kv "$FILE" CAPABILITIES)")
    S_LIBS=$(words "$(kv "$FILE" LIBRARIES)"); S_CFLAGS=$(kv "$FILE" CFLAGS)
    S_DEPS=$(kv "$FILE" DEPS); S_PLATFORM=$(kv "$FILE" PLATFORM)
fi
MODIFIED=no
WORK=$ROOT/build/menuconfig
CACHE=$WORK/cache
mkdir -p "$CACHE" || exit 2
SEL=$WORK/selection.config

write_sel() {  # write_sel FILE [PROFILE-OVERRIDE]: the selection as KEY=VALUE
    _p=${2-$S_PROFILE}
    {
        echo "# Glon build configuration -- written by make menuconfig (scripts/glon-menuconfig.sh)"
        echo "# KEY=VALUE, see config/README.md; build with make CONFIG=<this file> config-check config-build"
        echo "TARGET=$S_TARGET"
        [ -n "$_p" ] && echo "PROFILE=$_p"
        echo "CAPABILITIES=$S_CAPS"
        echo "LIBRARIES=$S_LIBS"
        [ -n "$S_CFLAGS" ] && echo "CFLAGS=$S_CFLAGS"
        [ -n "$S_DEPS" ] && echo "DEPS=$S_DEPS"
        if [ -n "$S_PLATFORM" ]; then echo "PLATFORM=$S_PLATFORM"; fi
    } > "$1"
}

# ---- validator results, cached --------------------------------------------
UNAME=$(uname -s 2>/dev/null)
SESSION="$$.$(date +%s 2>/dev/null)"
CATH=
cat_hash() {  # everything a verdict depends on in the tree
    CATH=$(cat "$CFG"/options/*.option "$CFG"/libraries/*.library "$CFG"/targets/*.target "$CFG"/deps/*.dep \
               "$CFG/runtime.conf" "$CFG/validated.list" "$ROOT"/profiles/*.profile "$GC" 2>/dev/null | sha256)
}
trace() { [ -n "${GLON_MENU_TRACE:-}" ] && echo "$*" >> "$GLON_MENU_TRACE"; return 0; }
LASTHKEY=; LASTHCK=
# check MODE [PROFILE-OVERRIDE]: CK = the validator's kv output for the
# selection (MODE host: with host probes unless --no-host-checks was given;
# nohost: verdicts only)
check() {
    _m=$1; shift
    write_sel "$SEL" ${1+"$1"}
    _opt=; { [ "$_m" = nohost ] || [ -n "$HOSTOPT" ]; } && _opt=--no-host-checks
    _key=$({ cat "$SEL"; echo "mode=$_opt os=$UNAME cat=$CATH"; } | sha256)
    if [ -n "$_opt" ] && [ -z "$S_DEPS" ]; then
        # verdicts only: kept across sessions, keyed by everything they depend on
        if [ -f "$CACHE/$_key.kv" ]; then CK=$(cat "$CACHE/$_key.kv"); trace "hit $_key"; return 0; fi
        trace "start $_key"
        CK=$(sh "$GC" check --config "$SEL" $_opt --format=kv 2>&1); _rc=$?
        trace "miss $_key"
        if [ $_rc -le 1 ]; then printf '%s\n' "$CK" > "$CACHE/$_key.kv.$$" && mv "$CACHE/$_key.kv.$$" "$CACHE/$_key.kv"; fi
        return 0
    fi
    # host probes (or a DEPS tree): this session only, and only while the
    # environment the probes read is unchanged
    _hk=$({ echo "$_key"; echo "$SESSION|$PATH|${CC:-}|${EMCC:-}|${OPENSSL_CFLAGS:-}|${OPENSSL_LIBS:-}"; } | sha256)
    if [ "$_hk" = "$LASTHKEY" ]; then CK=$LASTHCK; trace "hit-session $_key"; return 0; fi
    trace "start $_key"
    CK=$(sh "$GC" check --config "$SEL" $_opt --format=kv 2>&1)
    trace "miss-session $_key"
    LASTHKEY=$_hk; LASTHCK=$CK
}
f() { echo "$CK" | sed -n "s/^$1=//p" | head -1; }
msg_of() { echo "$1" | sed -n 's/.* message="\([^"]*\)".*/\1/p'; }
fix_of() { echo "$1" | sed -n 's/.* fix="\([^"]*\)".*/\1/p'; }

status_text() {  # from $CK
    st=$(f STATUS); ne=$(f ERRORS); nw=$(f WARNINGS)
    case $st in
    supported) s="VALID, SUPPORTED" ;;
    unvalidated) s="VALID, UNVALIDATED" ;;
    *) s="INVALID: ${ne:-?} error(s)" ;;
    esac
    [ "${nw:-0}" -gt 0 ] 2>/dev/null && s="$s, $nw warning(s)"
    echo "$s"
}
status_note() {
    case $(f STATUS) in
    supported) echo "a tested combination" ;;
    unvalidated) echo "allowed by the rules, but not a tested combination" ;;
    *) echo "this selection cannot be built as it is; see the problems" ;;
    esac
}
# the code-space bar and its meaning (from the validator's figures)
code_line() {
    fr=$(f CODE_FREE); cap=$(f CODE_CAP); rs=$(f CODE_RESERVED)
    case $fr in ''|unknown) echo "Code space  unknown (no such memory profile)"; return ;; esac
    us=$((cap - rs - fr)); tot=$((cap - rs)); pct=$((us * 100 / tot)); [ $pct -gt 100 ] && pct=100
    n=$((pct * 30 / 100)); bar=$(printf '%*s' $n '' | tr ' ' '#')$(printf '%*s' $((30 - n)) '' | tr ' ' '.')
    if [ "$fr" -lt 0 ]; then echo "Code space  [$bar] over by $(num ${fr#-}) cells"
    else echo "Code space  [$bar] $pct% used, $(num $fr) cells free"; fi
}
code_meaning() {
    fr=$(f CODE_FREE)
    case $fr in ''|unknown) return ;; esac
    if [ "$fr" -lt 0 ]; then echo "            Does not fit: the libraries would not load.  Choose a larger profile or drop a feature."
    elif echo "$CK" | grep -q '^WARN rule=code-budget '; then echo "            Tight: little room is left for your program's own functions."
    else echo "            Fits: room remains for your program's own functions."; fi
}
problems_text() {  # the errors and warnings, with their fixes (at most $1 lines)
    echo "$CK" | grep -E '^(ERROR|WARN) ' | while IFS= read -r l; do
        r=$(echo "$l" | sed -n 's/^[A-Z]* rule=\([^ ]*\).*/\1/p')
        case $l in ERROR*) echo "- error [$r] $(msg_of "$l")"; x=$(fix_of "$l"); [ -n "$x" ] && echo "    fix: $x" ;;
        *) echo "- warning [$r] $(msg_of "$l")" ;; esac
    done | head -"${1:-8}"
}
has_http() { has "$S_CAPS" http; }

# ---- the UI -------------------------------------------------------------------
REPLY_=
abort() { echo "glon-menuconfig: input ended; nothing saved" >&2; exit 3; }
readln() { IFS= read -r LINE || abort; }
H=24; W=80
if [ "$UI" != plain ] && sz=$(stty size 2>/dev/null); then
    r=${sz% *}; c=${sz#* }
    [ "$r" -gt 16 ] 2>/dev/null && H=$((r - 3)); [ "$c" -gt 60 ] 2>/dev/null && W=$((c - 4))
    [ $W -gt 120 ] && W=120
fi
TW=$((W - 6))  # text width inside a window
BT=
tui() { "$UI" --backtitle "$BT" "$@" 3>&1 1>&2 2>&3; }
plain_head() { printf '\n%s\n== %s ==\n' "$BT" "$1"; }
# wrap: reflow help paragraphs to the window (blank lines separate
# paragraphs; "- " items keep a hanging indent; other indented lines are kept
# as they are); fold: only break over-long lines of structured text
wrap() {
    awk -v w="${1:-$TW}" '
        function out(s, ind,   n, i, line, a) {
            n = split(s, a, " "); line = ""
            for (i = 1; i <= n; i++) {
                if (line == "") line = (i == 1 ? "" : ind) a[i]
                else if (length(line) + 1 + length(a[i]) > w) { print line; line = ind a[i] }
                else line = line " " a[i]
            }
            if (line != "") print line
        }
        function flush() { if (p != "") out(p, ind); p = ""; ind = "" }
        /^[ \t]*$/ { flush(); print ""; next }
        /^- / { flush(); p = $0; ind = "  "; next }
        /^[ \t]/ { if (p != "" && ind != "") { sub(/^[ \t]+/, ""); p = p " " $0 } else { flush(); print } next }
        { if (p == "") { p = $0; ind = "" } else p = p " " $0 }
        END { flush() }'
}
fold_() { fold -s -w "${1:-$TW}"; }
# lh N: the list height for N items, leaving the rest of the window for text
lh() { _n=$1; _max=$((H - 10)); [ $_max -lt 3 ] && _max=3; [ "$_n" -gt $_max ] && _n=$_max; echo "$_n"; }

# ui_menu TITLE TEXT DEFAULT TAG ITEM ...: REPLY_=TAG; status 1 = back
ui_menu() {
    t=$1; x=$2; d=$3; shift 3
    if [ "$UI" != plain ]; then
        REPLY_=$(tui --title "$t" --default-item "$d" --menu "$x" $H $W "$(lh $(($# / 2)))" "$@") || return 1
        return 0
    fi
    while :; do
        plain_head "$t"; printf '%s\n\n' "$x"
        i=0
        n=1; while [ $n -le $# ]; do
            eval "tag=\${$n}; item=\${$((n + 1))}"
            i=$((i + 1)); mark=' '; [ "$tag" = "$d" ] && mark='*'
            printf ' %s%2d) %-18s %s\n' "$mark" $i "$tag" "$item"
            n=$((n + 2))
        done
        printf 'Choose a number or name (Enter = back): '
        readln
        [ -z "$LINE" ] && return 1
        i=0; n=1; while [ $n -le $# ]; do
            eval "tag=\${$n}"; i=$((i + 1))
            if [ "$LINE" = "$i" ] || [ "$LINE" = "$tag" ]; then REPLY_=$tag; return 0; fi
            n=$((n + 2))
        done
        echo "  no such choice: $LINE"
    done
}
# ui_checklist TITLE TEXT HELPPREFIX TAG ITEM on|off ...: REPLY_="TAG TAG";
# status 1 = back.  Optional help: dialog item help + Help button, plain ?.
ui_checklist() {
    t=$1; x=$2; hp=$3; shift 3
    if [ "$UI" = whiptail ]; then
        k=0; cnt=$#
        while [ $k -lt $cnt ]; do
            tg=$1; it=$2; s=$3; shift 3
            [ "$s" = on ] && s=ON || s=OFF
            set -- "$@" "$tg" "$it" "$s"
            k=$((k + 3))
        done
        REPLY_=$(tui --title "$t" --separate-output --checklist "$x" $H $W "$(lh $(($# / 3)))" "$@") || return 1
        REPLY_=$(echo $REPLY_ | tr -d '"'); return 0
    fi
    if [ "$UI" = dialog ]; then
        # dialog: one-line help per item on the bottom line, and a Help
        # button that shows the item's full help and returns with the ticks kept
        _dl_checklist "$t" "$x" "$hp" "$@"; return $?
    fi
    while :; do
        plain_head "$t"; printf '%s\n\n' "$x"
        i=0; cur=; n=1; while [ $n -le $# ]; do
            eval "tag=\${$n}; item=\${$((n + 1))}; st=\${$((n + 2))}"
            i=$((i + 1)); m=' '; [ "$st" = on ] && { m=x; cur="$cur $tag"; }
            printf '  %2d) [%s] %-12s %s\n' $i "$m" "$tag" "$item"
            n=$((n + 3))
        done
        printf "Select: numbers or names, space-separated ('-' none, Enter keep, '?' help, '?NAME' one item): "
        readln
        case $LINE in
        '') REPLY_=$(words "$cur"); return 0 ;;
        -) REPLY_=; return 0 ;;
        '?') n=1; while [ $n -le $# ]; do eval "tag=\${$n}"; printf '\n[%s] %s\n' "$tag" "$(h_one "$hp-$tag")"; h_body "$hp-$tag" | sed '/^$/d; s/^/    /'; n=$((n + 3)); done; continue ;;
        '?'*) tag=${LINE#?}; if [ -f "$(hfile "$hp-$tag")" ]; then printf '\n[%s] %s\n' "$tag" "$(h_one "$hp-$tag")"; h_body "$hp-$tag" | sed 's/^/    /'; else echo "  no help for: $tag"; fi; continue ;;
        esac
        out=; okk=1
        for w in $LINE; do
            hit=; i=0; n=1; while [ $n -le $# ]; do
                eval "tag=\${$n}"; i=$((i + 1))
                [ "$w" = "$i" ] || [ "$w" = "$tag" ] && hit=$tag
                n=$((n + 3))
            done
            if [ -z "$hit" ]; then echo "  no such choice: $w"; okk=0; elif ! has "$out" "$hit"; then out="$out $hit"; fi
        done
        [ $okk = 1 ] && { REPLY_=$(words "$out"); return 0; }
    done
}
# dialog checklist with --item-help and --help-button (ticks kept across help)
_dl_checklist() {
    t=$1; x=$2; hp=$3; shift 3
    on=; n=1; while [ $n -le $# ]; do eval "tg=\${$n}; s=\${$((n + 2))}"; [ "$s" = on ] && on="$on $tg"; n=$((n + 3)); done
    while :; do
        # rebuild tag item ON/OFF help quadruples from the current ticks
        cnt=$#; k=0
        while [ $k -lt $cnt ]; do
            tg=$1; it=$2; shift 3
            s=OFF; has "$on" "$tg" && s=ON
            set -- "$@" "$tg" "$it" "$s" "$(h_one "$hp-$tg")"
            k=$((k + 3))
        done
        out=$(tui --title "$t" --separate-output --item-help --help-button --help-status --checklist "$x" $H $W "$(lh $(($# / 4)))" "$@"); rc=$?
        # back to triples for the next round
        cnt=$#; k=0
        while [ $k -lt $cnt ]; do tg=$1; it=$2; s=$3; shift 4; set -- "$@" "$tg" "$it" "$s"; k=$((k + 4)); done
        case $rc in
        0) REPLY_=$(echo $out | tr -d '"'); return 0 ;;
        2)  # HELP <tag> then the current ticks (--help-status)
            ht=$(echo "$out" | sed -n '1s/^HELP //p' | sed 's/ .*//' | tr -d '"')
            on=$(echo "$out" | sed '1d' | tr -d '"' | tr '\n' ' ')
            hf=$WORK/help.txt
            { h_one "$hp-$ht"; echo; h_body "$hp-$ht"; [ "$ht" = http ] && { echo; h_body warning-https; }; } | wrap > "$hf"
            tui --title "Help: $ht" --textbox "$hf" $H $W >/dev/null ;;
        *) return 1 ;;
        esac
    done
}
# ui_input TITLE TEXT CURRENT: REPLY_; status 1 = back
ui_input() {
    if [ "$UI" != plain ]; then REPLY_=$(tui --title "$1" --inputbox "$2" $H $W "$3") || return 1; return 0; fi
    plain_head "$1"; printf '%s\nValue [%s] (Enter = keep, - = clear): ' "$2" "$3"
    readln
    case $LINE in '') REPLY_=$3 ;; -) REPLY_= ;; *) REPLY_=$LINE ;; esac
    return 0
}
# ui_yesno TITLE TEXT: status 0 = yes
ui_yesno() {
    if [ "$UI" != plain ]; then tui --title "$1" --defaultno --yesno "$2" $H $W >/dev/null; return; fi
    plain_head "$1"; printf '%s\n[y/N]: ' "$2"
    readln
    case $LINE in y|Y|yes|YES) return 0 ;; esac
    return 1
}
# ui_text TITLE FILE: show a text file (scrolling)
ui_text() {
    if [ "$UI" = whiptail ]; then tui --title "$1" --scrolltext --textbox "$2" $H $W >/dev/null; return 0; fi
    if [ "$UI" = dialog ]; then tui --title "$1" --textbox "$2" $H $W >/dev/null; return 0; fi
    plain_head "$1"; cat "$2"
    printf '(Enter to continue) '; readln
}
show_help() {  # show_help TITLE NAME...: help texts in one scrolling box
    _t=$1; shift; hf=$WORK/help.txt
    for _n in "$@"; do h_one "$_n"; echo; h_body "$_n"; echo; done | wrap > "$hf"
    ui_text "$_t" "$hf"
}

# ---- the back title (always visible) and the opening sentence --------------
refresh() {  # validate the current selection (host probes unless disabled)
    cat_hash; check host
    ep=$(f PROFILE)
    BT="$FILE$( [ $MODIFIED = yes ] && echo ' (modified)') | $S_TARGET | ${ep:-?} | $(status_text) | code: $(case $(f CODE_FREE) in ''|unknown) echo '?' ;; -*) echo "over by $(num $(( - $(f CODE_FREE) )))" ;; *) echo "$(num $(f CODE_FREE)) free" ;; esac)"
}
sentence() {
    tk=$(kv "$CFG/targets/$S_TARGET.target" KIND)
    if [ "$tk" = wasm ]; then echo "You are building $(h_one target-$S_TARGET | sed 's/\.$//; s/^A /a /; s/^The /the /')."
    else
        fl=; for c in $S_CAPS; do fl="$fl, $c"; done; fl=${fl#, }
        echo "You are building the glon command$( [ -n "$S_CAPS" ] && echo " with $fl" || echo ' with no built-in host features'), on the $ep memory profile$( [ -n "$S_LIBS" ] && echo "; your program also loads $S_LIBS")."
    fi
}

# ---- screens --------------------------------------------------------------
preset_files() { for _x in "$CFG"/presets/*.config; do [ -f "$_x" ] && echo "$(sed -n 's/^# order: //p' "$_x") $_x"; done | sort -n | cut -d' ' -f2; }
p_meta() { sed -n "s/^# $2: //p" "$1"; }
load_preset() {  # load_preset FILE: after showing it and asking
    pf=$1; hf=$WORK/preset.txt
    {
        echo "$(p_meta "$pf" title)   (ready: a tested combination)"; echo
        p_meta "$pf" help | tr '\n' ' ' | wrap; echo; echo
        echo "Target:              $(kv "$pf" TARGET)"
        echo "Memory profile:      $(kv "$pf" PROFILE)$( [ -z "$(kv "$pf" PROFILE)" ] && echo "(the target's default)")"
        echo "Built-in features:   $(kv "$pf" CAPABILITIES)"
        echo "Extra libraries:     $(kv "$pf" LIBRARIES)"
        [ -n "$(kv "$pf" CFLAGS)" ] && echo "Compiler flags:      $(kv "$pf" CFLAGS)"
        case " $(kv "$pf" CAPABILITIES) " in *" http "*) echo; echo "!!! $(h_one warning-https)"; h_body warning-https | wrap ;; esac
        echo
        echo "Loading it replaces the target, memory profile, features and libraries"
        echo "(compiler flags too if it sets them).  You can change anything afterwards."
    } > "$hf"
    ui_text "Preset: $(p_meta "$pf" title)" "$hf"
    ui_yesno "Load this preset?" "Load \"$(p_meta "$pf" title)\"?$( [ $MODIFIED = yes ] && echo "

Your unsaved changes to the current selection will be replaced.")" || return 0
    S_TARGET=$(kv "$pf" TARGET); S_PROFILE=$(kv "$pf" PROFILE)
    S_CAPS=$(words "$(kv "$pf" CAPABILITIES)"); S_LIBS=$(words "$(kv "$pf" LIBRARIES)")
    _cf=$(kv "$pf" CFLAGS); [ -n "$_cf" ] && S_CFLAGS=$_cf
    MODIFIED=yes
}
screen_presets() {
    groups=$(for _x in $(preset_files); do p_meta "$_x" group; done | awk '!s[$0]++')
    while :; do
        set --
        for g in $groups; do
            cnt=0; one=; for _x in $(preset_files); do [ "$(p_meta "$_x" group)" = "$g" ] && { cnt=$((cnt + 1)); one=$_x; }; done
            if [ $cnt = 1 ]; then d="$(p_meta "$one" title)"; else d="$cnt presets..."; fi
            set -- "$@" "$g" "$(printf '%-44s ready' "$d")"
        done
        set -- "$@" Intent "$(printf '%-44s needs integration' "$(h_one preset-intent | sed 's/:.*//; s/^Intent/declarative native GUI/')")"
        set -- "$@" Games "$(printf '%-44s needs integration' "native games")"
        set -- "$@" help "About presets"
        ui_menu "Start from a ready-made configuration" "$(h_body topic-presets | wrap)" "${pg:-Minimal}" "$@" || return 0
        pg=$REPLY_
        case $pg in
        help) show_help "About presets" topic-presets ;;
        Intent|Games)
            n=$(echo "$pg" | tr 'A-Z' 'a-z')
            hf=$WORK/help.txt
            { echo "$(h_one preset-$n)"; echo; echo "State: needs integration.  Nothing is selected or saved."; echo; h_body preset-$n; } | wrap > "$hf"
            ui_text "$pg (needs integration)" "$hf" ;;
        *)
            set --; for _x in $(preset_files); do [ "$(p_meta "$_x" group)" = "$pg" ] && set -- "$@" "$_x"; done
            if [ $# = 1 ]; then load_preset "$1"; [ $MODIFIED = yes ] && return 0; continue; fi
            files="$*"; set --
            for _x in $files; do set -- "$@" "$(basename "$_x" .config)" "$(p_meta "$_x" title)"; done
            ui_menu "$pg presets" "Ready presets: each was built and tested as listed.  Choose one to see what it contains before loading it." "$(basename "${1:-x}" .config)" "$@" || continue
            load_preset "$CFG/presets/$REPLY_.config"; return 0 ;;
        esac
    done
}

screen_target() {
    while :; do
        set --
        for n in $(names_of "$CFG/targets" target); do set -- "$@" "$n" "$(h_one target-$n)"; done
        set -- "$@" help "What is a target?"
        ui_menu "What to build" "$(h_one topic-target | sed 's/?$//'): the program the build produces.  The current target is $S_TARGET." "$S_TARGET" "$@" || return 0
        [ "$REPLY_" = help ] && { show_help "What is a target?" topic-target; continue; }
        [ "$REPLY_" != "$S_TARGET" ] && { S_TARGET=$REPLY_; MODIFIED=yes; }
        return 0
    done
}

# profiles in a readable order (smallest first), then any others
profiles_ordered() {
    _all=$(names_of "$ROOT/profiles" profile | tr "\n" " ")
    for _p in constrained constrained-notask large server server-https desktop-256k desktop-1m desktop-4m; do has "$_all" "$_p" && echo "$_p"; done
    for _p in $_all; do case " constrained constrained-notask large server server-https desktop-256k desktop-1m desktop-4m " in *" $_p "*) ;; *) echo "$_p" ;; esac; done
}
memsize() { case $1 in 65536) echo 64K ;; 262144) echo 256K ;; 1048576) echo 1M ;; 4194304) echo 4M ;; auto) echo derived ;; *) echo "$1" ;; esac; }
sweep_progress() {  # check every profile (sequentially), printing gauge lines
    _np=$(names_of "$ROOT/profiles" profile | wc -l | tr -d ' '); _i=0
    for p in $(names_of "$ROOT/profiles" profile); do
        _i=$((_i + 1))
        printf 'XXX\n%d\nChecking how your selection fits each memory profile: %d of %d (%s)\nXXX\n' $((_i * 100 / _np)) $_i $_np "$p"
        check nohost "$p" >/dev/null
    done
}
uncached_profiles() {
    _u=0
    for p in $(names_of "$ROOT/profiles" profile); do
        write_sel "$SEL" "$p"
        _key=$({ cat "$SEL"; echo "mode=--no-host-checks os=$UNAME cat=$CATH"; } | sha256)
        [ -f "$CACHE/$_key.kv" ] || _u=$((_u + 1))
    done
    echo $_u
}
screen_profile() {
    while :; do
        cat_hash
        if [ -n "$S_DEPS" ] || [ "$(uncached_profiles)" -gt 0 ]; then
            if [ "$UI" = plain ]; then sweep_progress | sed -n 's/^Checking/  checking/p'
            else sweep_progress | "$UI" --backtitle "$BT" --title "Memory size and limits" --gauge "Checking how your selection fits each memory profile..." 8 $W 0; fi
        fi
        tdef=$(kv "$CFG/targets/$S_TARGET.target" DEFAULT_PROFILE)
        set -- default "(the target's default: ${tdef:-constrained})"
        for p in $(profiles_ordered); do
            pf=$ROOT/profiles/$p.profile
            check nohost "$p"
            fr=$(f CODE_FREE)
            if echo "$CK" | grep -q '^RESULT=ok'; then
                v="fits, $(num $fr) free"; [ "$(f STATUS)" = supported ] && v="$v (tested)"
            else
                v="NO: $(echo "$CK" | sed -n 's/^ERROR rule=\([^ ]*\).*/\1/p' | sort -u | tr '\n' ' ' | sed 's/ $//')"
                case $fr in -*) v="$v (over by $(num ${fr#-}))" ;; esac
            fi
            set -- "$@" "$p" "$(printf '%-7s %6s %3s  %s' "$(memsize "$(kv "$pf" MEM_CELLS)")" "$(num "$(kv "$pf" CODE_CAP)")" "$(kv "$pf" TASKS)" "$v")"
        done
        set -- "$@" help "What do these numbers mean?"
        check host   # back to the current selection for the rest of the menu
        cur=${S_PROFILE:-default}
        ui_menu "Memory size and limits" "A memory profile fixes how big Glon's memory is and how much room there is for compiled code, tasks and names.  Choosing one never changes your other choices.
Current: $ep -- $(h_one profile-$ep)

$(printf '%25s%-7s %6s %5s  %s' '' memory code tasks 'your current selection')" "$cur" "$@" || return 0
        [ "$REPLY_" = help ] && { show_help "Memory profiles" topic-memory; continue; }
        np=$REPLY_; [ "$np" = default ] && np=
        [ "$np" != "$S_PROFILE" ] && { S_PROFILE=$np; MODIFIED=yes; }
        return 0
    done
}

screen_caps() {
    tcaps=$(kv "$CFG/targets/$S_TARGET.target" CAPABILITIES)
    x="Host features are C code compiled into the glon program; they give Glon programs access to the outside world.  Space ticks, Enter confirms.
"
    set --
    for o in $(options_ordered); do
        of=$CFG/options/$o.option
        cost=$(lib_cost "$(kv "$of" LIBRARIES)")
        note=; has "$tcaps" "$o" || note=" (not for target $S_TARGET)"
        pr=$(kv "$of" PROFILE_REQUIRES); [ -n "$pr" ] && note="$note (needs $pr)"
        st=off; has "$S_CAPS" "$o" && st=on
        set -- "$@" "$o" "$(kv "$of" TITLE) [$(kv "$of" STATUS), +$(num $cost) code]$note" "$st"
        x="$x
$(printf '%-5s %s' "$o" "$(h_one option-$o)")"
    done
    case $UI in
    dialog) x="$x

Help: the bottom line describes the highlighted item; the Help button shows more." ;;
    plain) x="$x

Help: ? for every item, ?NAME for one; main menu -> Help for host features and libraries." ;;
    *) x="$x

More: main menu -> Help -> host features and libraries." ;;
    esac
    ui_checklist "Built-in host features" "$x" option "$@" || return 0
    nc=$(words "$REPLY_")
    [ "$nc" != "$S_CAPS" ] && { S_CAPS=$nc; MODIFIED=yes; }
}

screen_libs() {
    x="Glon libraries are Glon code your program loads; ticking one only makes the code-space check count it.  Nothing is added to the binary.
"
    set --
    for l in $(names_of "$CFG/libraries" library); do
        has "$CORE_LIBS" "$l" && continue
        has "$CAP_LIBS" "$l" && continue
        lf=$CFG/libraries/$l.library
        rq=$(kv "$lf" REQUIRES_LIBS)
        st=off; has "$S_LIBS" "$l" && st=on
        set -- "$@" "$l" "$(kv "$lf" TITLE) [+$(num "$(kv "$lf" COST_CODE)") code]${rq:+ (needs $rq)}" "$st"
        x="$x
$(printf '%-12s %s' "$l" "$(h_one library-$l)")"
    done
    case $UI in plain) x="$x

Help: ? for every item, ?NAME for one." ;; dialog) x="$x

Help: the bottom line describes the highlighted item; the Help button shows more." ;; esac
    ui_checklist "Extra Glon libraries" "$x" library "$@" || return 0
    nl=$(words "$REPLY_")
    [ "$nl" != "$S_LIBS" ] && { S_LIBS=$nl; MODIFIED=yes; }
}

screen_budget() {
    hf=$WORK/budget.txt
    {
        h_body topic-code-space | wrap; echo
        fr=$(f CODE_FREE)
        case $fr in ''|unknown) echo "No figures: the memory profile is unknown." ;;
        *)
            printf '  Code area of %-24s %8s cells\n' "$ep" "$(num $(f CODE_CAP))"
            printf '  - reserved (base and data-stack reserve)   %8s\n' "$(num $(f CODE_RESERVED))"
            printf '  - Glon runtime (this memory map)           %8s\n' "$(num $(f CODE_RUNTIME))"
            printf '  - libraries                                %8s\n' "$(num $(f CODE_LIBRARIES))"
            for l in $(f LIB_CHAIN); do printf '        %-14s %6s\n' "$l" "$(num "$(kv "$CFG/libraries/$l.library" COST_CODE)")"; done
            printf '  = free for your program                    %8s\n' "$(num $fr)"
            echo; code_line; code_meaning ;;
        esac
    } > "$hf"
    ui_text "Code space in detail" "$hf"
}

screen_deps_text() {
    {
        echo "Host dependencies of target $S_TARGET and features ${S_CAPS:-none}:"
        for d in $(f HOST_DEPS); do
            df=$CFG/deps/$d.dep
            e=$(echo "$CK" | grep "^ERROR rule=host-dep dep=$d ")
            if [ -n "$HOSTOPT" ]; then echo "  $d: not probed (--no-host-checks) -- $(kv "$df" TITLE)"
            elif [ -n "$e" ]; then echo "  $d: PROBLEM -- $(msg_of "$e")"; echo "      fix: $(fix_of "$e")"
            else echo "  $d: ok -- $(sh -c "$(kv "$df" VERSION)" 2>/dev/null | head -1)"; fi
        done
        [ -n "$(f EMSDK_VERSION)" ] && echo "  (the target is pinned to Emscripten $(f EMSDK_VERSION))"
        echo
        for d in $(f HOST_DEPS); do echo "$d: $(h_one dep-$d)"; done
    }
}
screen_advanced() {
    while :; do
        check host
        dsum="all found"; echo "$CK" | grep -q '^ERROR rule=host-dep ' && dsum="PROBLEMS: see Dependencies"; [ -n "$HOSTOPT" ] && dsum="not probed"
        ui_menu "Advanced" "Settings most builds leave alone.  Compiler flags apply to native builds only; dependencies are what this computer needs in order to build." back \
            cflags "C compiler flags ........ ${S_CFLAGS:-(project default)}" \
            deps "Dependencies ............ $dsum" \
            tree "Pinned dependency tree .. ${S_DEPS:-(none)}" \
            platform "Build for platform ...... ${S_PLATFORM:-(this computer: $(f PLATFORM))}" \
            raw "Show the validator's full output" \
            help "About these settings" \
            back "Back to the main menu" || return 0
        case $REPLY_ in
        cflags) ui_input "C compiler flags (CFLAGS)" "Options for the C compiler on a native build.  Empty: the project default (-std=c17 -fwrapv -Wall -Wextra -O0 -g).  WebAssembly targets take none." "$S_CFLAGS" && [ "$REPLY_" != "$S_CFLAGS" ] && { S_CFLAGS=$REPLY_; MODIFIED=yes; } ;;
        deps) hf=$WORK/deps.txt; screen_deps_text | fold_ > "$hf"; ui_text "Dependencies on this computer" "$hf" ;;
        tree) ui_input "Pinned dependency tree (DEPS)" "A directory of exact dependency versions with a MANIFEST, for reproducible server builds.  Empty: none." "$S_DEPS" && [ "$REPLY_" != "$S_DEPS" ] && { S_DEPS=$REPLY_; MODIFIED=yes; } ;;
        platform) ui_input "Platform" "linux, macos or windows (empty: this computer)." "$S_PLATFORM" && [ "$REPLY_" != "$S_PLATFORM" ] && { S_PLATFORM=$REPLY_; MODIFIED=yes; } ;;
        raw) write_sel "$SEL"; hf=$WORK/raw.txt; sh "$GC" check --config "$SEL" $HOSTOPT > "$hf" 2>&1; ui_text "The validator's output" "$hf" ;;
        help) show_help "About these settings" topic-advanced ;;
        *) return 0 ;;
        esac
    done
}

matching_preset() {  # the preset the selection equals, if any
    for _x in $(preset_files); do
        [ "$(kv "$_x" TARGET)" = "$S_TARGET" ] && [ "$(kv "$_x" PROFILE)" = "$S_PROFILE" ] \
          && [ "$(words "$(kv "$_x" CAPABILITIES)")" = "$S_CAPS" ] && [ "$(words "$(kv "$_x" LIBRARIES)")" = "$S_LIBS" ] \
          && [ "$(kv "$_x" CFLAGS)" = "$S_CFLAGS" ] && { echo "$_x"; return; }
    done
}
screen_review() {
    check host
    hf=$WORK/review.txt
    pf=$ROOT/profiles/$ep.profile
    tk=$(kv "$CFG/targets/$S_TARGET.target" KIND)
    mp=$(matching_preset)
    {
        echo "STATUS: $(status_text) -- $(status_note)$( [ -n "$(f EVIDENCE)" ] && echo " (tested as: $(f EVIDENCE))")"
        [ -n "$mp" ] && echo "Preset: $(p_meta "$mp" title)"
        pr=$(problems_text 40); [ -n "$pr" ] && { echo; echo "Problems:"; echo "$pr"; }
        if has_http; then echo; echo "!!! $(h_one warning-https)"; h_body warning-https | wrap; fi
        echo
        echo "The build produces"
        if [ "$tk" = wasm ]; then echo "  $(kv "$CFG/targets/$S_TARGET.target" OUTPUTS)   $(h_one target-$S_TARGET)"
        else echo "  glon        the Glon command for ${S_PLATFORM:-$(f PLATFORM)} (native-cli)"; echo "  glon-lib/   the Glon libraries it loads at start"; fi
        echo
        echo "Memory profile   $ep: code $(num "$(kv "$pf" CODE_CAP)") cells, $(kv "$pf" TASKS) task slots, $(num "$(kv "$pf" GLOBAL_CAP)") globals, $(num "$(kv "$pf" SYM_CAP)") symbols"
        if [ -n "$S_CAPS" ]; then
            first=Compiled\ in; for c in $S_CAPS; do printf '%-16s %-5s %s\n' "$first" "$c" "$(h_one option-$c)"; first=; done
        else echo "Compiled in      no built-in host features"; fi
        ch=$(f LIB_CHAIN); st=; for l in $ch; do has "$S_LIBS" "$l" || st="$st $l"; done
        echo "Loaded at start ${st:- (none)}"
        echo "Your program     ${S_LIBS:-(no extra libraries)}$( [ -n "$S_LIBS" ] && echo ' (counted in code space; you load them)')"
        echo "$(code_line)"
        echo "Compiler         $( [ "$tk" = wasm ] && echo "emcc (Emscripten $(f EMSDK_VERSION)); flags fixed by the target" || echo "$(command -v cc >/dev/null 2>&1 && cc --version 2>/dev/null | head -1)"), CFLAGS: ${S_CFLAGS:-(project default)}"
        lim=$( { h_limits target-$S_TARGET; h_limits profile-$ep; for c in $S_CAPS; do h_limits option-$c; done; for l in $S_LIBS; do h_limits library-$l; done; } )
        if [ -n "$lim" ] || [ -n "$mp" ]; then
            echo; echo "Known limitations"
            [ -n "$lim" ] && echo "$lim" | sed 's/^/- /'
            [ -n "$mp" ] && case $(basename "$mp") in worlds-base.config) echo "- This is the Worlds development base, not a complete Glon Worlds (W5.7) server." ;; esac
        fi
        echo
        echo "Next   save, then: make CONFIG=$FILE config-check config-build"
        echo "       (the build writes build/config/<hash>/manifest.glon)"
    } | fold_ > "$hf"
    ui_text "Review configuration" "$hf"
}

screen_help() {
    while :; do
        ui_menu "Help" "Help topics.  Every screen also has its own help." menu \
            menu "How this menu works" \
            presets "About presets" \
            target "What is a target?" \
            memory "Memory profiles: what the numbers mean" \
            features "Host features and Glon libraries: the difference" \
            options "Every built-in host feature" \
            libraries "Extra Glon libraries" \
            code "Code space" \
            https "The HTTPS warning" \
            advanced "Advanced settings" || return 0
        case $REPLY_ in
        menu) show_help "How this menu works" topic-menu ;;
        presets) show_help "About presets" topic-presets ;;
        target) show_help "What is a target?" topic-target ;;
        memory) show_help "Memory profiles" topic-memory ;;
        features) show_help "Host features and Glon libraries" topic-features-vs-libraries ;;
        options) set --; for o in $(options_ordered); do set -- "$@" option-$o; done; show_help "Built-in host features" "$@" warning-https ;;
        libraries) set -- topic-libraries; for l in $(names_of "$CFG/libraries" library); do set -- "$@" library-$l; done; show_help "Glon libraries" "$@" ;;
        code) show_help "Code space" topic-code-space ;;
        https) show_help "The HTTPS server" warning-https ;;
        advanced) show_help "Advanced settings" topic-advanced ;;
        esac
    done
}

save() {
    if [ "$(f RESULT)" != ok ]; then
        ui_yesno "Save an invalid selection?" "The selection is $(status_text).
$(problems_text 4)

It will not build until corrected.  Save it anyway?" || return 1
    fi
    dir=$(dirname "$FILE")
    [ -d "$dir" ] || { echo "glon-menuconfig: no such directory: $dir" >&2; return 1; }
    write_sel "$FILE.tmp.$$" && mv "$FILE.tmp.$$" "$FILE" || { echo "glon-menuconfig: cannot write $FILE" >&2; return 1; }
    echo "glon-menuconfig: saved $FILE ($(status_text)); build with: make CONFIG=$FILE config-check config-build"
    return 0
}

# ---- the main menu ----------------------------------------------------------
last=start; [ $LOADED = yes ] && last=review
while :; do
    refresh
    pr=$(problems_text 6)
    text="$(sentence | wrap)

$(code_line)
$(code_meaning)
Problems    $( [ -z "$pr" ] && echo none || echo "(see below; Review lists them all)")$( [ -n "$pr" ] && printf '\n%s' "$pr")$(has_http && printf '\n!!! %s' "$(h_one warning-https)")"
    feat=${S_CAPS:-(none)}; libs=${S_LIBS:-(none)}
    if ! ui_menu "Glon build configuration" "$text" "$last" \
        start "Start from a ready-made configuration..." \
        target "What to build .............. $S_TARGET" \
        profile "Memory size and limits ..... $ep$( [ -z "$S_PROFILE" ] && echo ' (target default)')" \
        caps "Built-in host features ..... $feat" \
        libs "Extra Glon libraries ....... $libs" \
        budget "Code space in detail..." \
        review "Review configuration..." \
        advanced "Advanced: compiler flags, dependencies, platform..." \
        help "Help" \
        save "Save to $FILE and exit" \
        quit "Exit without saving"; then
        REPLY_=quit
    fi
    last=$REPLY_
    case $REPLY_ in
    start) screen_presets ;;
    target) screen_target ;;
    profile) screen_profile ;;
    caps) screen_caps ;;
    libs) screen_libs ;;
    budget) screen_budget ;;
    review) screen_review ;;
    advanced) screen_advanced ;;
    help) screen_help ;;
    save) save && exit 0 ;;
    quit)
        if [ $MODIFIED = no ] || ui_yesno "Exit" "Leave without saving the changes?"; then
            echo "glon-menuconfig: nothing saved"; exit 1
        fi ;;
    esac
done

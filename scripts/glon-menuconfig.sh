#!/bin/sh
# scripts/glon-menuconfig.sh -- GPK-2 C6: the interactive Glon build
# configuration menu.
#
#   make menuconfig [MENUCONFIG_FILE=glon.config] [MENUCONFIG_UI=plain]
#   sh scripts/glon-menuconfig.sh [--file FILE] [--ui auto|whiptail|dialog|plain]
#                                 [--no-host-checks]
#
# A front end over three things only: the read-only catalogue (config/ and
# profiles/), the selection file (KEY=VALUE, config/README.md) and
# scripts/glon-config.sh check --format=kv, which supplies every verdict,
# error, fix and code figure shown.  The menu itself holds no rules.  It
# never adds, removes or reorders a choice: an unsupported combination or a
# missing dependency is shown with its rule and fix, and the selection stays
# as chosen.  It writes only FILE (on Save), keeping DEPS and PLATFORM from a
# loaded file; its scratch files live in build/menuconfig/.
#
# Screens: Target; Memory profile (capacities, and the verdict and code
# headroom of the selection in each profile); Capabilities (title, status,
# code cost); Libraries; CFLAGS; Toolchain and dependencies (each host
# dependency found or missing, DEPS, PLATFORM); Review (the full check);
# Save.
#
# UI: whiptail, or dialog, when stdin and stdout are terminals and one is
# installed; otherwise a plain numbered menu on stdin/stdout (for scripts,
# dumb terminals and SSH).  In the plain menu a choice is its number or its
# name; a checklist takes numbers or names separated by spaces ('-' for
# none, Enter to keep).  Exit status: 0 saved, 1 left without saving,
# 2 usage, 3 input ended (plain UI; nothing saved).
set -u
LC_ALL=C; export LC_ALL
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CFG=$ROOT/config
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
        END { if (found) print val }' "$1"
}
words() { echo "$*" | tr ',' ' ' | tr -s ' \t' '  ' | sed 's/^ //; s/ $//'; }
has() { case " $1 " in *" $2 "*) return 0 ;; esac; return 1; }
lib_cost() { _c=0; for _l in $1; do _v=$(kv "$CFG/libraries/$_l.library" COST_CODE); _c=$((_c + ${_v:-0})); done; echo $_c; }
names_of() { for _f in "$1"/*."$2"; do [ -f "$_f" ] && kv "$_f" NAME; done; }
options_ordered() { for _f in "$CFG"/options/*.option; do echo "$(kv "$_f" ORDER) $(kv "$_f" NAME)"; done | sort -n | awk '{ print $2 }'; }
CORE_LIBS=$(kv "$CFG/runtime.conf" CORE_LIBRARIES)
CAP_LIBS=$(for _f in "$CFG"/options/*.option; do kv "$_f" LIBRARIES; done | tr '\n' ' ')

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
mkdir -p "$WORK" || exit 2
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
# check [HOSTOPT] [PROFILE-OVERRIDE]: the validator's kv verdict for the selection
check() {
    write_sel "$SEL" ${2+"$2"}
    sh "$GC" check --config "$SEL" ${1:-} --format=kv 2>&1
}
f() { echo "$CK" | sed -n "s/^$1=//p" | head -1; }
msg_of() { echo "$1" | sed -n 's/.* message="\([^"]*\)".*/\1/p'; }
fix_of() { echo "$1" | sed -n 's/.* fix="\([^"]*\)".*/\1/p'; }

status_text() {  # from $CK
    st=$(f STATUS); ne=$(f ERRORS); nw=$(f WARNINGS)
    case $st in
    supported) s="VALID, SUPPORTED" ;;
    unvalidated) s="VALID, UNVALIDATED (allowed by the rules, not validated)" ;;
    *) s="INVALID: ${ne:-?} error(s)" ;;
    esac
    [ "${nw:-0}" -gt 0 ] 2>/dev/null && s="$s, $nw warning(s)"
    echo "$s"
}
code_text() {
    fr=$(f CODE_FREE); cap=$(f CODE_CAP)
    case $fr in
    ''|unknown) echo "code budget: unknown (no such profile)" ;;
    -*) echo "code budget: OVER by ${fr#-} cells (capacity $cap = reserved $(f CODE_RESERVED) + runtime $(f CODE_RUNTIME) + libraries $(f CODE_LIBRARIES))" ;;
    *) echo "code headroom: $fr cells free of $cap (reserved $(f CODE_RESERVED) + runtime $(f CODE_RUNTIME) + libraries $(f CODE_LIBRARIES))" ;;
    esac
}
problems_text() {  # the errors and warnings, with their fixes
    echo "$CK" | grep -E '^(ERROR|WARN) ' | head -${1:-6} | while IFS= read -r l; do
        r=$(echo "$l" | sed -n 's/^[A-Z]* rule=\([^ ]*\).*/\1/p')
        case $l in ERROR*) echo "- error [$r] $(msg_of "$l")"; x=$(fix_of "$l"); [ -n "$x" ] && echo "    fix: $x" ;;
        *) echo "- warning [$r] $(msg_of "$l")" ;; esac
    done
}

# ---- the UI -------------------------------------------------------------------
REPLY_=
abort() { echo "glon-menuconfig: input ended; nothing saved" >&2; exit 3; }
readln() { IFS= read -r LINE || abort; }
H=22; W=76
if [ "$UI" != plain ] && sz=$(stty size 2>/dev/null); then
    r=${sz% *}; c=${sz#* }
    [ "$r" -gt 12 ] 2>/dev/null && H=$((r - 2)); [ "$c" -gt 40 ] 2>/dev/null && W=$((c - 4))
    [ $W -gt 100 ] && W=100
fi
LH=$((H - 12)); [ $LH -lt 4 ] && LH=4
tui() { "$UI" "$@" 3>&1 1>&2 2>&3; }

# ui_menu TITLE TEXT DEFAULT TAG ITEM ...: REPLY_=TAG; status 1 = back
ui_menu() {
    t=$1; x=$2; d=$3; shift 3
    if [ "$UI" != plain ]; then
        REPLY_=$(tui --title "$t" --default-item "$d" --menu "$x" $H $W $LH "$@") || return 1
        return 0
    fi
    while :; do
        printf '\n== %s ==\n%s\n\n' "$t" "$x"
        i=0
        n=1; while [ $n -le $# ]; do
            eval "tag=\${$n}; item=\${$((n + 1))}"
            i=$((i + 1)); mark=' '; [ "$tag" = "$d" ] && mark='*'
            printf ' %s%2d) %-14s %s\n' "$mark" $i "$tag" "$item"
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
# ui_checklist TITLE TEXT TAG ITEM on|off ...: REPLY_="TAG TAG"; status 1 = back
ui_checklist() {
    t=$1; x=$2; shift 2
    if [ "$UI" != plain ]; then
        # rotate the triples once, spelling on/off as the tools' ON/OFF
        k=0; cnt=$#
        while [ $k -lt $cnt ]; do
            tg=$1; it=$2; s=$3; shift 3
            [ "$s" = on ] && s=ON || s=OFF
            set -- "$@" "$tg" "$it" "$s"
            k=$((k + 3))
        done
        REPLY_=$(tui --title "$t" --separate-output --checklist "$x" $H $W $LH "$@") || return 1
        REPLY_=$(echo $REPLY_ | tr -d '"')
        return 0
    fi
    while :; do
        printf '\n== %s ==\n%s\n\n' "$t" "$x"
        i=0; cur=; n=1; while [ $n -le $# ]; do
            eval "tag=\${$n}; item=\${$((n + 1))}; st=\${$((n + 2))}"
            i=$((i + 1)); m=' '; [ "$st" = on ] && { m=x; cur="$cur $tag"; }
            printf '  %2d) [%s] %-12s %s\n' $i "$m" "$tag" "$item"
            n=$((n + 3))
        done
        printf "Select: numbers or names, space-separated ('-' = none, Enter = keep): "
        readln
        [ -z "$LINE" ] && { REPLY_=$(words "$cur"); return 0; }
        [ "$LINE" = - ] && { REPLY_=; return 0; }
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
# ui_input TITLE TEXT CURRENT: REPLY_; status 1 = back
ui_input() {
    if [ "$UI" != plain ]; then REPLY_=$(tui --title "$1" --inputbox "$2" $H $W "$3") || return 1; return 0; fi
    printf '\n== %s ==\n%s\nValue [%s] (Enter = keep, - = clear): ' "$1" "$2" "$3"
    readln
    case $LINE in '') REPLY_=$3 ;; -) REPLY_= ;; *) REPLY_=$LINE ;; esac
    return 0
}
# ui_yesno TITLE TEXT: status 0 = yes
ui_yesno() {
    if [ "$UI" != plain ]; then tui --title "$1" --defaultno --yesno "$2" $H $W >/dev/null; return; fi
    printf '\n== %s ==\n%s\n[y/N]: ' "$1" "$2"
    readln
    case $LINE in y|Y|yes|YES) return 0 ;; esac
    return 1
}
# ui_text TITLE FILE: show a text file
ui_text() {
    if [ "$UI" = whiptail ]; then tui --title "$1" --scrolltext --textbox "$2" $H $W >/dev/null; return 0; fi
    if [ "$UI" = dialog ]; then tui --title "$1" --textbox "$2" $H $W >/dev/null; return 0; fi
    printf '\n== %s ==\n' "$1"; cat "$2"
    printf '(Enter to continue) '; readln
}

# ---- screens --------------------------------------------------------------
screen_target() {
    set --
    for n in $(names_of "$CFG/targets" target); do
        tf=$CFG/targets/$n.target
        set -- "$@" "$n" "$(kv "$tf" TITLE) [$(kv "$tf" KIND), $(kv "$tf" STATUS)]"
    done
    ui_menu "Target" "What is built.  Each target lists the memory profiles and
capabilities it can take; a WASM module is fixed to the 64K map." "$S_TARGET" "$@" || return 0
    [ "$REPLY_" != "$S_TARGET" ] && { S_TARGET=$REPLY_; MODIFIED=yes; }
}

screen_profile() {
    tdef=$(kv "$CFG/targets/$S_TARGET.target" DEFAULT_PROFILE 2>/dev/null)
    set -- default "(the target's default: ${tdef:-constrained})"
    for p in $(names_of "$ROOT/profiles" profile); do
        pf=$ROOT/profiles/$p.profile
        ck=$(check --no-host-checks "$p")
        fr=$(echo "$ck" | sed -n 's/^CODE_FREE=//p')
        if echo "$ck" | grep -q '^RESULT=ok'; then v="fits, $fr free"; [ "$(echo "$ck" | sed -n 's/^STATUS=//p')" = supported ] && v="$v, supported" || v="$v, unvalidated"
        else v="NO: $(echo "$ck" | sed -n 's/^ERROR rule=\([^ ]*\).*/\1/p' | sort -u | tr '\n' ' ' | sed 's/ $//')"; [ -n "$fr" ] && v="$v ($fr free)"; fi
        set -- "$@" "$p" "code $(kv "$pf" CODE_CAP), tasks $(kv "$pf" TASKS), map $(kv "$pf" MEM_CELLS): $v"
    done
    ui_menu "Memory profile" "Capacities of each profile, and how the current selection
(target $S_TARGET, capabilities: ${S_CAPS:-none}, libraries: ${S_LIBS:-none})
fits in it: code headroom, or the rule that refuses it." "${S_PROFILE:-default}" "$@" || return 0
    np=$REPLY_; [ "$np" = default ] && np=
    [ "$np" != "$S_PROFILE" ] && { S_PROFILE=$np; MODIFIED=yes; }
}

screen_caps() {
    tcaps=$(kv "$CFG/targets/$S_TARGET.target" CAPABILITIES 2>/dev/null)
    set --
    for o in $(options_ordered); do
        of=$CFG/options/$o.option
        cost=$(lib_cost "$(kv "$of" LIBRARIES)")
        note=; has "$tcaps" "$o" || note=" (not for target $S_TARGET)"
        pr=$(kv "$of" PROFILE_REQUIRES); [ -n "$pr" ] && note="$note (needs $pr)"
        rq=$(kv "$of" REQUIRES); [ -n "$rq" ] && note="$note (requires $rq)"
        st=off; has "$S_CAPS" "$o" && st=on
        set -- "$@" "$o" "$(kv "$of" TITLE) [$(kv "$of" STATUS), +$cost code]$note" "$st"
    done
    ui_checklist "Capabilities" "Host capabilities (MODULES).  Code costs are the libraries each
loads; a choice the target or profile cannot take is shown in the
main menu with its rule and fix, never removed." "$@" || return 0
    nc=$(words "$REPLY_")
    [ "$nc" != "$S_CAPS" ] && { S_CAPS=$nc; MODIFIED=yes; }
}

screen_libs() {
    set --
    for l in $(names_of "$CFG/libraries" library); do
        has "$CORE_LIBS" "$l" && continue
        has "$CAP_LIBS" "$l" && continue
        lf=$CFG/libraries/$l.library
        rq=$(kv "$lf" REQUIRES_LIBS)
        st=off; has "$S_LIBS" "$l" && st=on
        set -- "$@" "$l" "$(kv "$lf" TITLE) [+$(kv "$lf" COST_CODE) code]${rq:+ (needs $rq)}" "$st"
    done
    ui_checklist "Libraries" "Extra Glon libraries the application loads (counted in the code
budget; core and capability libraries are loaded already)." "$@" || return 0
    nl=$(words "$REPLY_")
    [ "$nl" != "$S_LIBS" ] && { S_LIBS=$nl; MODIFIED=yes; }
}

screen_cflags() {
    ui_input "CFLAGS" "C compiler flags for a native build (empty: the Makefile's default).
WASM targets take no CFLAGS." "$S_CFLAGS" || return 0
    [ "$REPLY_" != "$S_CFLAGS" ] && { S_CFLAGS=$REPLY_; MODIFIED=yes; }
}

screen_deps() {
    while :; do
        CK=$(check "$HOSTOPT")
        out=$WORK/deps.txt
        {
            echo "Host dependencies of target $S_TARGET and capabilities ${S_CAPS:-none}:"
            for d in $(f HOST_DEPS); do
                df=$CFG/deps/$d.dep
                e=$(echo "$CK" | grep "^ERROR rule=host-dep dep=$d ")
                if [ -n "$HOSTOPT" ]; then echo "  $d: not probed (--no-host-checks) -- $(kv "$df" TITLE)"
                elif [ -n "$e" ]; then echo "  $d: PROBLEM -- $(msg_of "$e")"; echo "      fix: $(fix_of "$e")"
                else echo "  $d: ok -- $(sh -c "$(kv "$df" VERSION)" 2>/dev/null | head -1)"; fi
            done
            [ -n "$(f EMSDK_VERSION)" ] && echo "  (the target is pinned to Emscripten $(f EMSDK_VERSION))"
            echo
            echo "DEPS (pinned dependency tree): ${S_DEPS:-(none)}"
            echo "PLATFORM: ${S_PLATFORM:-(this host: $(f PLATFORM))}"
        } > "$out"
        ui_menu "Toolchain and dependencies" "$(cat "$out")" show \
            deps "Set DEPS (a GPK-1 R0 pinned dependency tree)" \
            platform "Set PLATFORM (linux, macos, windows; empty = this host)" \
            back "Back to the main menu" || return 0
        case $REPLY_ in
        deps) ui_input "DEPS" "Path of a pinned dependency tree with a MANIFEST (empty: none)." "$S_DEPS" && [ "$REPLY_" != "$S_DEPS" ] && { S_DEPS=$REPLY_; MODIFIED=yes; } ;;
        platform) ui_input "PLATFORM" "linux, macos or windows (empty: this host)." "$S_PLATFORM" && [ "$REPLY_" != "$S_PLATFORM" ] && { S_PLATFORM=$REPLY_; MODIFIED=yes; } ;;
        *) return 0 ;;
        esac
    done
}

screen_review() {
    write_sel "$SEL"
    out=$WORK/review.txt
    {
        sh "$GC" check --config "$SEL" $HOSTOPT 2>&1
        echo
        echo "$(code_text)"
        echo
        echo "The file $FILE would contain:"
        sed 's/^/  /' "$SEL"
        echo
        echo "After saving:  make CONFIG=$FILE config-check config-build"
    } > "$out"
    ui_text "Review: the full check" "$out"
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
last=target
while :; do
    CK=$(check "$HOSTOPT")
    ep=$(f PROFILE)
    text="File: $FILE ($( [ $LOADED = yes ] && echo loaded || echo new)$( [ $MODIFIED = yes ] && echo ', modified'))
Status: $(status_text)
$(code_text)
$(problems_text 6)"
    if ! ui_menu "Glon build configuration" "$text" "$last" \
        target "Target:       $S_TARGET" \
        profile "Profile:      $ep$( [ -z "$S_PROFILE" ] && echo ' (target default)')" \
        caps "Capabilities: ${S_CAPS:-(none)}" \
        libs "Libraries:    ${S_LIBS:-(none)}" \
        cflags "CFLAGS:       ${S_CFLAGS:-(Makefile default)}" \
        deps "Toolchain and dependencies" \
        review "Review the full check" \
        save "Save to $FILE and exit" \
        quit "Exit without saving"; then
        REPLY_=quit
    fi
    last=$REPLY_
    case $REPLY_ in
    target) screen_target ;;
    profile) screen_profile ;;
    caps) screen_caps ;;
    libs) screen_libs ;;
    cflags) screen_cflags ;;
    deps) screen_deps ;;
    review) screen_review ;;
    save) save && exit 0 ;;
    quit)
        if [ $MODIFIED = no ] || ui_yesno "Exit" "Leave without saving the changes?"; then
            echo "glon-menuconfig: nothing saved"; exit 1
        fi ;;
    esac
done

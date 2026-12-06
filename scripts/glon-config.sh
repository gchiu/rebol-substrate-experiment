#!/bin/sh
# scripts/glon-config.sh -- GPK-2: validate and resolve a Glon build
# configuration against the catalogue in config/ (see config/README.md).
#
#   sh scripts/glon-config.sh check   [SELECTION] [--format=text|kv] [--no-host-checks]
#   sh scripts/glon-config.sh resolve [SELECTION] [--out DIR] [--no-host-checks]
#   sh scripts/glon-config.sh list    [--format=kv]
#   sh scripts/glon-config.sh measure --dir CONFIG_DIR --probe BUDGET_PROBE
#   sh scripts/glon-config.sh manifest --dir CONFIG_DIR [--wasm-validation RESULTS]
#   sh scripts/glon-config.sh verify   --dir CONFIG_DIR
#
# SELECTION is either --config FILE (a KEY=VALUE glon.config) or direct
# options: --target T --profile P --capabilities "a,b" --libraries "x y"
# --platform linux|macos|windows (the same as a direct
# `make glon MODULES=a,b MEM_PROFILE=P`).
#
# check applies the rules in order and reports every problem with a fix:
#   1 names        unknown keys, targets, profiles, capabilities, libraries
#   2 requires     an option's REQUIRES/CONFLICTS (never added silently)
#   3 target       the target's allowed profiles and capabilities
#   4 platform     the option's PLATFORMS
#   5 profile      PROFILE_REQUIRES predicates (e.g. TASKS>=1)
#   6 code budget  runtime + libraries within CODE_CAP minus the 256-cell
#                  reserve; tight configurations are warned about, and the
#                  profiles where an over-budget selection fits are named
#   7 host deps    each dependency's probe; a pinned tree's MANIFEST
# It needs only POSIX sh and awk: no compiler, no glon.  Exit status: 0 valid,
# 1 invalid, 2 usage.  STATUS=supported only for config/validated.list.
#
# measure (make CONFIG=... config-check) runs the budget probe built for the
# configuration's profile over its library chain: the authoritative code,
# loader, global, symbol and site use.  Each library's measured code cost and
# the runtime size must equal the catalogue's (drift is an error); tight
# code (< TIGHT_CODE) and capacities over 90% used are warnings.  It writes
# CONFIG_DIR/budget.txt.
#
# manifest (run by make CONFIG=... config-build after the build) writes
# CONFIG_DIR/manifest.glon: the resolved configuration (lib-chain: every
# library counted, in order; lib-on-demand: those of them glon loads only
# when a source names them, config/libraries LOAD=on-demand), source revision and
# whether the tree is dirty, the frozen-S1 check, the toolchain and each host
# dependency's version, the budget (when config-check ran), the WASM
# validation result (when given) and the sha256 and size of every output.
# It is Glon data with one "name: value" field per line, deterministic (no
# dates), so two builds of one configuration compare with diff.
#
# verify (make CONFIG=... config-verify) compares every output the manifest
# records with the file now at that path.  Builds write ./glon and glon-lib/
# in place, so a later build (another configuration, or a plain make glon)
# leaves an earlier manifest describing files that are no longer there.  It
# names each CHANGED or MISSING output and prints MANIFEST=current or
# MANIFEST=stale (MANIFEST=none: the configuration, as now resolved, has no
# manifest).  Exit status: 0 current, 1 stale or none, 2 usage.
set -u
LC_ALL=C; export LC_ALL

cmd=${1:-}; [ $# -gt 0 ] && shift
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CFG=$ROOT/config
FORMAT=text; HOSTCHECK=1; SELFILE=; OUT=; MDIR=; MPROBE=; WASMVAL=
S_TARGET=; S_PROFILE=; S_CAPS=; S_LIBS=; S_CFLAGS=; S_DEPS=; S_PLATFORM=; DIRECT=0

usage() { sed -n '2,/^set -u/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 2; }

while [ $# -gt 0 ]; do
    case $1 in
    --config) SELFILE=${2:-}; shift 2 ;;
    --config=*) SELFILE=${1#*=}; shift ;;
    --target) S_TARGET=${2:-}; DIRECT=1; shift 2 ;;
    --profile) S_PROFILE=${2:-}; DIRECT=1; shift 2 ;;
    --capabilities|--modules) S_CAPS=${2:-}; DIRECT=1; shift 2 ;;
    --libraries) S_LIBS=${2:-}; DIRECT=1; shift 2 ;;
    --platform) S_PLATFORM=${2:-}; shift 2 ;;
    --format=*) FORMAT=${1#*=}; shift ;;
    --no-host-checks) HOSTCHECK=0; shift ;;
    --out) OUT=${2:-}; shift 2 ;;
    --dir) MDIR=${2:-}; shift 2 ;;
    --probe) MPROBE=${2:-}; shift 2 ;;
    --wasm-validation) WASMVAL=${2:-}; shift 2 ;;
    -h|--help) usage ;;
    *) echo "glon-config: unknown argument '$1'" >&2; exit 2 ;;
    esac
done
case $cmd in check|resolve|list|measure|manifest|verify) ;; *) usage ;; esac

# ---- reading KEY=VALUE files ----------------------------------------------
# kv FILE KEY: the last value of KEY.  A trailing " # comment" is dropped,
# except for the CHECK/VERSION shell probes of config/deps.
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
keys_of() { awk '/^[ \t]*#/ { next } { i = index($0, "="); if (i) { k = substr($0, 1, i - 1); gsub(/[ \t]/, "", k); print k } }' "$1"; }
words() { echo "$*" | tr ',' ' ' | tr -s ' \t' '  ' | sed 's/^ //; s/ $//'; }
has() { case " $1 " in *" $2 "*) return 0 ;; esac; return 1; }

lib_name_of_path() { for _f in "$CFG"/libraries/*.library; do [ "$(kv "$_f" PATH)" = "$1" ] && { kv "$_f" NAME; return; }; done; }
emcc_version() { "${EMCC:-emcc}" --version 2>/dev/null | head -1 | sed -n 's/.*) \([0-9][0-9.]*\).*/\1/p'; }
sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum | cut -d' ' -f1; else shasum -a 256 | cut -d' ' -f1; fi; }

host_platform() {
    case $(uname -s 2>/dev/null) in
    Linux) echo linux ;; Darwin) echo macos ;; MINGW*|MSYS*|CYGWIN*) echo windows ;; *) echo unknown ;;
    esac
}

# ---- reporting ------------------------------------------------------------
NERR=0; NWARN=0; REPORT=
err() {  # err RULE "message" "fix" [kv-extra]
    NERR=$((NERR + 1))
    if [ "$FORMAT" = kv ]; then REPORT="$REPORT
ERROR rule=$1 ${4:-}message=\"$2\" fix=\"$3\""
    else REPORT="$REPORT
  error [$1] $2
        fix: $3"; fi
}
warn() {
    NWARN=$((NWARN + 1))
    if [ "$FORMAT" = kv ]; then REPORT="$REPORT
WARN rule=$1 ${3:-}message=\"$2\""
    else REPORT="$REPORT
  warning [$1] $2"; fi
}

# ---- list -----------------------------------------------------------------
if [ "$cmd" = list ]; then
    for f in "$CFG"/targets/*.target; do
        echo "TARGET name=$(kv "$f" NAME) kind=$(kv "$f" KIND) profiles=\"$(kv "$f" PROFILES)\" capabilities=\"$(kv "$f" CAPABILITIES)\" default_profile=$(kv "$f" DEFAULT_PROFILE) title=\"$(kv "$f" TITLE)\""
    done
    for f in "$ROOT"/profiles/*.profile; do
        echo "PROFILE name=$(kv "$f" NAME) status=$(kv "$f" STATUS) mem_cells=$(kv "$f" MEM_CELLS) code_cap=$(kv "$f" CODE_CAP) tasks=$(kv "$f" TASKS) loader=$(kv "$f" LOADER_CELLS) globals=$(kv "$f" GLOBAL_CAP) symbols=$(kv "$f" SYM_CAP) sites=$(kv "$f" SITE_CAP)"
    done
    for f in "$CFG"/options/*.option; do
        echo "OPTION name=$(kv "$f" NAME) order=$(kv "$f" ORDER) status=$(kv "$f" STATUS) libraries=\"$(kv "$f" LIBRARIES)\" requires=\"$(kv "$f" REQUIRES)\" profile_requires=\"$(kv "$f" PROFILE_REQUIRES)\" host_deps=\"$(kv "$f" HOST_DEPS)\" title=\"$(kv "$f" TITLE)\""
    done
    for f in "$CFG"/libraries/*.library; do
        echo "LIBRARY name=$(kv "$f" NAME) path=$(kv "$f" PATH) cost_code=$(kv "$f" COST_CODE) requires=\"$(kv "$f" REQUIRES_LIBS)\" status=$(kv "$f" STATUS)"
    done
    exit 0
fi

# ---- measure --------------------------------------------------------------
if [ "$cmd" = measure ]; then
    RC=$MDIR/resolved.config
    [ -f "$RC" ] && [ -x "$MPROBE" ] || { echo "glon-config: measure needs --dir (with resolved.config) and an executable --probe" >&2; exit 2; }
    PROFILE=$(kv "$RC" PROFILE); PF=$ROOT/profiles/$PROFILE.profile
    paths=$(kv "$RC" LIB_PATHS)
    out=$MDIR/budget.txt
    ( cd "$ROOT" && "$MPROBE" "$ROOT" $paths ) > "$out.raw" 2>&1; prc=$?
    bad=0; warns=0
    {
        echo "# budget of configuration $(kv "$RC" CONFIG_HASH): target $(kv "$RC" TARGET), profile $PROFILE, capabilities: $(kv "$RC" CAPABILITIES)"
        rt=$(sed -n 's/^RUNTIME code=\([0-9]*\).*/\1/p' "$out.raw")
        if [ "$(kv "$PF" MEM_CELLS)" = 65536 ]; then want=$(kv "$CFG/runtime.conf" RUNTIME_CODE_MAP64K); else want=$(kv "$CFG/runtime.conf" RUNTIME_CODE_MAP); fi
        if [ "$rt" = "$want" ]; then echo "ok runtime: $rt code cells (catalogue $want)"
        else echo "ERROR runtime: $rt code cells, catalogue says $want (update config/runtime.conf)"; bad=1; fi
        while IFS= read -r line; do
            case $line in
            "LIB path="*)
                p=$(echo "$line" | sed 's/^LIB path=\([^ ]*\).*/\1/'); okf=$(echo "$line" | sed -n 's/.* ok=\([01]\).*/\1/p')
                d=$(echo "$line" | sed -n 's/.* code=+\([0-9]*\).*/\1/p')
                if [ "$okf" != 1 ]; then echo "ERROR load: $p did not load: $(echo "$line" | cut -d' ' -f4-)"; bad=1; continue; fi
                n=$(lib_name_of_path "$p")
                if [ -n "$n" ]; then
                    c=$(kv "$CFG/libraries/$n.library" COST_CODE)
                    if [ "$d" = "$c" ]; then echo "ok library $n: +$d code cells (catalogue $c)"
                    else echo "ERROR library $n: +$d code cells, catalogue says $c (update config/libraries/$n.library)"; bad=1; fi
                else echo "ok application file $p: +$d code cells (not catalogued)"; fi ;;
            esac
        done < "$out.raw"
        last=$(grep '^LIB \|^START ' "$out.raw" | tail -1)
        cap=$(sed -n '1p' "$out.raw")
        v() { echo "$2" | sed -n "s/.* $1=\([0-9-]*\).*/\1/p"; }
        free=$(v free "$last"); tight=$(kv "$CFG/runtime.conf" TIGHT_CODE)
        echo "BUDGET code_free=$free code_limit=$(v code_limit "$cap") loader_used=$(v loader_used "$last")/$(v loader_cap "$cap") globals=$(v globals "$last")/$(v globals_cap "$cap") symbols=$(v symbols "$last")/$(v symbols_cap "$cap") sites=$(v sites "$last")/$(v sites_cap "$cap")"
        [ -n "$free" ] && [ "$free" -lt "$tight" ] && { echo "WARN code: only $free code cells remain beyond the reserve (tight)"; warns=1; }
        for k in loader_used:loader_cap globals:globals_cap symbols:symbols_cap sites:sites_cap; do
            u=$(v "${k%%:*}" "$last"); c=$(v "${k#*:}" "$cap")
            [ -n "$u" ] && [ -n "$c" ] && [ "$c" -gt 0 ] && [ $((u * 10)) -gt $((c * 9)) ] && { echo "WARN ${k%%:*}: $u of $c used (over 90%)"; warns=1; }
        done
        [ $prc = 0 ] || bad=1
        [ $bad = 0 ] && echo "RESULT=ok" || echo "RESULT=error"
    } > "$out"
    cat "$out"
    [ $bad = 0 ] && exit 0 || exit 1
fi

# ---- verify ---------------------------------------------------------------
if [ "$cmd" = verify ]; then
    MF=$MDIR/manifest.glon
    [ -n "$MDIR" ] || { echo "glon-config: verify needs --dir CONFIG_DIR" >&2; exit 2; }
    # the directory is keyed by the selection and the catalogue: none there
    # means this configuration, as now resolved, was never built
    [ -f "$MF" ] || { echo "MANIFEST=none (no $MF: this configuration has not been built since it or the catalogue last changed; build with make CONFIG=FILE config-check config-build)"; exit 1; }
    cd "$ROOT" || exit 2
    rep=$(sed -n 's/^    output: \["\([^"]*\)" "\([^"]*\)" \([0-9]*\)\]$/\1 \2 \3/p' "$MF" | while read -r p h n; do
        if [ "$h" = missing ] || [ ! -f "$p" ]; then echo "MISSING $p"
        elif [ "$(sha256 < "$p")" != "$h" ] || [ "$(wc -c < "$p" | tr -d ' ')" != "$n" ]; then echo "CHANGED $p"
        else echo "OK $p"; fi
    done)
    total=$(printf '%s\n' "$rep" | grep -c .); nbad=$(printf '%s\n' "$rep" | grep -c -v -e '^OK ' -e '^$')
    printf '%s\n' "$rep" | grep -v -e '^OK ' -e '^$'
    if [ "$total" -gt 0 ] && [ "$nbad" = 0 ]; then echo "MANIFEST=current ($total outputs match $MF)"; exit 0; fi
    cf=$(sed -n 's/^    config-file: "\(.*\)"$/\1/p' "$MF")
    echo "MANIFEST=stale ($nbad of $total outputs differ from $MF; another build has replaced them: rebuild with make CONFIG=${cf:-FILE} config-build)"
    exit 1
fi

# ---- manifest -------------------------------------------------------------
# Field values are Glon strings: a value never contains '"' (replaced by ')
# and is one line.  CC, EMCC, GLON_CONFIG_FILE, GLON_BUILD_FLAGS and
# GLON_OUTPUT_FILES come from the Makefile (config-build).
if [ "$cmd" = manifest ]; then
    RC=$MDIR/resolved.config
    [ -f "$RC" ] || { echo "glon-config: manifest needs --dir CONFIG_DIR (with resolved.config)" >&2; exit 2; }
    q() { printf '%s' "$*" | tr '\n"' " '" | sed 's/ *$//'; }
    f() { printf '    %s: "%s"\n' "$1" "$(q "$2")"; }
    TGT=$(kv "$RC" TARGET); TKIND=$(kv "$RC" TARGET_KIND); OUTS=$(kv "$RC" OUTPUTS)
    STATUS=$(kv "$RC" STATUS)
    cd "$ROOT" || exit 2
    # every catalogue target's outputs are excluded from the dirty check: they
    # are build products, never sources (some WASM modules are tracked, and
    # building one target may leave another's module rebuilt)
    allouts=$(for t in "$CFG"/targets/*.target; do kv "$t" OUTPUTS; done)
    set -f; ex=; for o in $allouts; do ex="$ex :(exclude)$o"; done
    dirty=$(git status --porcelain --untracked-files=no -- . $ex 2>/dev/null | cut -c4- | tr '\n' ' '); set +f
    if git rev-parse HEAD >/dev/null 2>&1; then [ -n "$dirty" ] && dstate="yes: $dirty" || dstate=no; else dstate=unknown; fi
    if [ "$STATUS" != supported ]; then record="development ($STATUS combination)"
    elif [ "$dstate" != no ]; then record="development (dirty tree)"
    else record=reproducible; fi
    if bash check-frozen-s1.sh >/dev/null 2>&1; then fz="pass $(git rev-parse --short=12 's1-frozen-v1^{commit}' 2>/dev/null)"; else fz=fail; fi
    out=$MDIR/manifest.glon
    {
        echo ";; manifest.glon -- GPK-2 build manifest (scripts/glon-config.sh manifest; do not edit)"
        echo ";; one 'name: value' field per line: read with sed/awk, or load as Glon data"
        echo ";; the outputs below are current only while their hashes match: later builds replace them in place (make CONFIG=FILE config-verify)"
        echo "glon-build-manifest: ["
        echo "    format: 1"
        f config-hash "$(kv "$RC" CONFIG_HASH)"
        f config-file "${GLON_CONFIG_FILE:-}"
        f target "$TGT"; f target-kind "$TKIND"; f make-goal "$(kv "$RC" MAKE_GOAL)"
        f profile "$(kv "$RC" PROFILE)"; f capabilities "$(kv "$RC" CAPABILITIES)"; f modules "$(kv "$RC" MODULES)"
        f libraries "$(kv "$RC" LIBRARIES)"; f lib-chain "$(kv "$RC" LIB_CHAIN)"
        # the chain's LOAD=on-demand libraries: glon loads each only when a
        # source names its words (sec/, sqlite/), not at start
        f lib-on-demand "$(for l in $(kv "$RC" LIB_CHAIN); do [ "$(kv "$CFG/libraries/$l.library" LOAD)" = on-demand ] && printf '%s ' "$l"; done)"
        f platform "$(kv "$RC" PLATFORM)"; f cflags-selected "$(kv "$RC" CFLAGS)"
        f status "$STATUS"; f evidence "$(kv "$RC" EVIDENCE)"; f record "$record"
        f catalogue-sha256 "$(kv "$RC" CATALOGUE_SHA256)"
        f source-commit "$(kv "$RC" SOURCE_COMMIT)"; f source-dirty "$dstate"
        f frozen-s1 "$fz"
        f host "$(uname -sm)"
        if [ "$TKIND" = wasm ]; then
            f emcc "$("${EMCC:-emcc}" --version 2>/dev/null | head -1)"
            f emsdk-pin "$(kv "$CFG/targets/$TGT.target" EMSDK_VERSION)"
            f build-flags "fixed by the make rule for $(kv "$RC" MAKE_GOAL)"
        else
            f cc "$(${CC:-cc} --version 2>/dev/null | head -1)"
            f build-flags "${GLON_BUILD_FLAGS:-}"
        fi
        for d in $(kv "$RC" HOST_DEPS); do
            printf '    dep: ["%s" "%s"]\n' "$d" "$(q "$(sh -c "$(kv "$CFG/deps/$d.dep" VERSION)" 2>/dev/null)")"
        done
        dp=$(kv "$RC" DEPS)
        [ -n "$dp" ] && printf '    deps-tree: ["%s" "%s"]\n' "$(q "$dp")" "$( [ -f "$dp/MANIFEST" ] && sha256 < "$dp/MANIFEST" || echo missing)"
        if [ -f "$MDIR/budget.txt" ]; then
            f budget "$(sed -n 's/^BUDGET //p' "$MDIR/budget.txt")"; f budget-result "$(sed -n 's/^RESULT=//p' "$MDIR/budget.txt")"
        else f budget "not measured (make CONFIG=... config-check)"; fi
        if [ "$TKIND" = wasm ]; then
            if [ -n "$WASMVAL" ] && [ -f "$WASMVAL" ]; then f wasm-validation "$(grep '^WASM_VALIDATION ' "$WASMVAL" | tail -1)"
            else f wasm-validation "not run (bash scripts/ci/wasm-validation.sh OUT_DIR)"; fi
        fi
        # the files this build produced (from the Makefile: glon and the
        # libraries it stages), else the target's OUTPUTS
        for o in ${GLON_OUTPUT_FILES:-$OUTS}; do
            if [ -d "$o" ]; then ls "$o" | LC_ALL=C sort | sed "s|^|$o/|"; else echo "$o"; fi
        done | while IFS= read -r o; do
            if [ -f "$o" ]; then printf '    output: ["%s" "%s" %s]\n' "$o" "$(sha256 < "$o")" "$(wc -c < "$o" | tr -d ' ')"
            else printf '    output: ["%s" "missing" 0]\n' "$o"; fi
        done
        echo "]"
    } > "$out"
    echo "manifest: $out ($record)"
    exit 0
fi

# ---- the selection --------------------------------------------------------
if [ -n "$SELFILE" ]; then
    [ -f "$SELFILE" ] || { echo "glon-config: no such configuration file: $SELFILE" >&2; exit 2; }
    [ $DIRECT = 1 ] && { echo "glon-config: give either --config or --target/--profile/--capabilities, not both" >&2; exit 2; }
    for k in $(keys_of "$SELFILE"); do
        case $k in TARGET|PROFILE|CAPABILITIES|LIBRARIES|CFLAGS|DEPS|PLATFORM) ;;
        *) err names "unknown key '$k' in $SELFILE" "use TARGET, PROFILE, CAPABILITIES, LIBRARIES, CFLAGS, DEPS or PLATFORM (config/README.md)" ;;
        esac
    done
    S_TARGET=$(kv "$SELFILE" TARGET); S_PROFILE=$(kv "$SELFILE" PROFILE)
    S_CAPS=$(kv "$SELFILE" CAPABILITIES); S_LIBS=$(kv "$SELFILE" LIBRARIES)
    S_CFLAGS=$(kv "$SELFILE" CFLAGS); S_DEPS=$(kv "$SELFILE" DEPS)
    [ -z "$S_PLATFORM" ] && S_PLATFORM=$(kv "$SELFILE" PLATFORM)
fi
case $S_DEPS in '~'/*) S_DEPS=$HOME${S_DEPS#'~'} ;; '$HOME'/*) S_DEPS=$HOME${S_DEPS#'$HOME'} ;; esac
TARGET=${S_TARGET:-native-cli}
PLATFORM=${S_PLATFORM:-$(host_platform)}

# rule 1: names
TF=$CFG/targets/$TARGET.target
if [ ! -f "$TF" ]; then
    err names "unknown target '$TARGET'" "choose one of: $(cd "$CFG/targets" && ls *.target | sed 's/\.target$//' | tr '\n' ' ')"
    TF=
fi
PROFILE=$S_PROFILE
[ -z "$PROFILE" ] && [ -n "$TF" ] && PROFILE=$(kv "$TF" DEFAULT_PROFILE)
PROFILE=${PROFILE:-constrained}
PF=$ROOT/profiles/$PROFILE.profile
if [ ! -f "$PF" ]; then
    err names "unknown memory profile '$PROFILE'" "choose one of: $(cd "$ROOT/profiles" && ls *.profile | sed 's/\.profile$//' | tr '\n' ' ')"
    PF=
fi
CAPS_IN=$(words "$S_CAPS")
CAPS=
for c in $CAPS_IN; do
    if [ ! -f "$CFG/options/$c.option" ]; then
        err names "unknown capability '$c'" "choose from: $(cd "$CFG/options" && ls *.option | sed 's/\.option$//' | tr '\n' ' ')"
    elif ! has "$CAPS" "$c"; then CAPS="$CAPS $c"; fi
done
# canonical order: the options' ORDER (the Makefile compiles modules in a fixed order too)
CAPS=$(for c in $CAPS; do echo "$(kv "$CFG/options/$c.option" ORDER) $c"; done | sort -n | awk '{ printf "%s%s", (NR > 1 ? " " : ""), $2 }')
MODULES=$(echo "$CAPS" | tr ' ' ',')
CAPS_COMMA=$MODULES

# rule 2: requires / conflicts
for c in $CAPS; do
    of=$CFG/options/$c.option
    for r in $(kv "$of" REQUIRES); do
        has "$CAPS" "$r" || err requires "capability '$c' requires '$r', which is not selected" "add '$r' to CAPABILITIES (or remove '$c')" "option=$c missing=$r "
    done
    for x in $(kv "$of" CONFLICTS); do
        has "$CAPS" "$x" && err requires "capabilities '$c' and '$x' cannot be combined" "remove one of them" "option=$c conflict=$x "
    done
done

# rule 3: target
if [ -n "$TF" ]; then
    tprof=$(kv "$TF" PROFILES); tcaps=$(kv "$TF" CAPABILITIES)
    if [ "$tprof" != "*" ] && [ -n "$PF" ] && ! has "$tprof" "$PROFILE"; then
        err target "target '$TARGET' is built only with profile(s): $tprof" "set PROFILE=$(kv "$TF" DEFAULT_PROFILE) (or leave PROFILE unset)" "target=$TARGET profile=$PROFILE "
    elif [ "$(kv "$TF" KIND)" = wasm ] && [ -n "$PF" ] && [ "$(kv "$PF" MEM_CELLS)" != 65536 ]; then
        # a catalogue guard: the WASM modules are fixed to the frozen 64K map
        err target "WASM target '$TARGET' lists profile '$PROFILE', which is not the 64K reference map (MEM_CELLS=$(kv "$PF" MEM_CELLS))" "correct config/targets/$TARGET.target PROFILES; a sized WASM profile is a separate, approved decision" "target=$TARGET profile=$PROFILE "
    fi
    if [ "$(kv "$TF" KIND)" = wasm ]; then
        [ -n "$S_CFLAGS" ] && err target "CFLAGS does not apply to WASM target '$TARGET': its emcc flags are fixed by its make rule" "remove CFLAGS, or choose TARGET=native-cli" "target=$TARGET key=CFLAGS "
        [ -n "$S_DEPS" ] && err target "DEPS (a pinned native dependency tree) does not apply to WASM target '$TARGET'" "remove DEPS, or choose TARGET=native-cli" "target=$TARGET key=DEPS "
    fi
    for c in $CAPS; do
        has "$tcaps" "$c" || err target "target '$TARGET' cannot include capability '$c'" "remove '$c', or choose TARGET=native-cli" "target=$TARGET option=$c "
    done
fi

# rule 4: platform
case $PLATFORM in linux|macos|windows) ;; *) err platform "unknown platform '$PLATFORM'" "set PLATFORM=linux, macos or windows" ;; esac
for c in $CAPS; do
    pl=$(kv "$CFG/options/$c.option" PLATFORMS)
    has "$pl" "$PLATFORM" || err platform "capability '$c' is not available on $PLATFORM (only: $pl)" "remove '$c' or build on: $pl" "option=$c platform=$PLATFORM "
done

# rule 5: profile predicates
pred_ok() {  # pred_ok PROFILEFILE "KEY>=N"
    _pp=$2; _pk=$(echo "$_pp" | sed 's/[<>=!].*//'); _po=$(echo "$_pp" | sed 's/^[A-Z_]*\([<>=!]*\).*/\1/'); _pn=${_pp##*[<>=]}
    _pv=$(kv "$1" "$_pk")
    case $_pv in ''|*[!0-9]*) return 2 ;; esac
    case $_po in
    '>=') [ "$_pv" -ge "$_pn" ] ;; '<=') [ "$_pv" -le "$_pn" ] ;; '='|'==') [ "$_pv" -eq "$_pn" ] ;;
    '>') [ "$_pv" -gt "$_pn" ] ;; '<') [ "$_pv" -lt "$_pn" ] ;; '!=') [ "$_pv" -ne "$_pn" ] ;; *) return 2 ;;
    esac
}
profile_fits_preds() {  # all capabilities' predicates hold for profile file $1
    for _fc in $CAPS; do
        for _fp in $(kv "$CFG/options/$_fc.option" PROFILE_REQUIRES); do pred_ok "$1" "$_fp" || return 1; done
    done
    return 0
}
if [ -n "$PF" ]; then
    for c in $CAPS; do
        for p in $(kv "$CFG/options/$c.option" PROFILE_REQUIRES); do
            pred_ok "$PF" "$p"; rc=$?
            if [ $rc = 2 ]; then
                warn profile "cannot evaluate '$p' for profile '$PROFILE' (value not an integer)"
            elif [ $rc != 0 ]; then
                ok=; for f in "$ROOT"/profiles/*.profile; do pred_ok "$f" "$p" && ok="$ok $(kv "$f" NAME)"; done
                err profile "capability '$c' needs $p; profile '$PROFILE' has $(echo "$p" | sed 's/[<>=!].*//')=$(kv "$PF" "$(echo "$p" | sed 's/[<>=!].*//')")" "choose a profile with $p:$ok" "option=$c predicate=$p "
            fi
        done
    done
fi

# library chain: what the CLI loads (core, then each capability's libraries in
# ORDER; task.glon is loaded on demand and counted), then the application's
lib_name_of() {  # a catalogue name, or a path matching a library's PATH
    if [ -f "$CFG/libraries/$1.library" ]; then echo "$1"; return; fi
    for f in "$CFG"/libraries/*.library; do
        [ "$(kv "$f" PATH)" = "$1" ] && { kv "$f" NAME; return; }
    done
}
CHAIN=; UNKNOWN_LIBS=
add_lib() { has "$CHAIN" "$1" || CHAIN="$CHAIN $1"; }
TKIND=native
[ -n "$TF" ] && TKIND=$(kv "$TF" KIND)
if [ "$TKIND" = native ]; then
    for l in $(kv "$CFG/runtime.conf" CORE_LIBRARIES); do add_lib "$l"; done
    for c in $CAPS; do for l in $(kv "$CFG/options/$c.option" LIBRARIES); do add_lib "$l"; done; done
fi
for l in $(words "$S_LIBS"); do
    n=$(lib_name_of "$l")
    if [ -n "$n" ]; then
        for r in $(kv "$CFG/libraries/$n.library" REQUIRES_LIBS); do
            if ! has "$CHAIN" "$r"; then
                by=; for _o in "$CFG"/options/*.option; do has "$(kv "$_o" LIBRARIES)" "$r" && by="$by, $(kv "$_o" NAME)"; done; by=${by#, }
                err requires "library '$n' needs '$r' loaded before it" "add '$r' to LIBRARIES before '$n'${by:+ (or a capability that loads it: $r comes with $by)}" "library=$n missing=$r "
            fi
        done
        add_lib "$n"
        [ "$(kv "$CFG/libraries/$n.library" STATUS)" = experimental ] \
            && warn experimental "library '$n' is experimental: its interface and limits may change (config/help/library-$n.txt)" "library=$n "
    elif [ -f "$ROOT/$l" ]; then
        UNKNOWN_LIBS="$UNKNOWN_LIBS $l"
    else
        err names "unknown library '$l'" "use a config/libraries name ($(cd "$CFG/libraries" && ls *.library | sed 's/\.library$//' | tr '\n' ' ')) or an existing .glon path"
    fi
done
CHAIN=${CHAIN# }

# rule 6: code budget
CODE_BASE=$(kv "$CFG/runtime.conf" CODE_BASE); RESERVE=$(kv "$CFG/runtime.conf" CODE_RESERVE)
TIGHT=$(kv "$CFG/runtime.conf" TIGHT_CODE)
lib_cost() { _lc=0; for _ll in $1; do _lc=$((_lc + $(kv "$CFG/libraries/$_ll.library" COST_CODE))); done; echo $_lc; }
free_in() {  # free code cells for profile file $1 and the chain
    _fcap=$(kv "$1" CODE_CAP)
    if [ "$(kv "$1" MEM_CELLS)" = 65536 ]; then _frt=$(kv "$CFG/runtime.conf" RUNTIME_CODE_MAP64K); else _frt=$(kv "$CFG/runtime.conf" RUNTIME_CODE_MAP); fi
    echo $((_fcap - RESERVE - CODE_BASE - _frt - $(lib_cost "$CHAIN")))
}
# The other capacities (GPK-2 validator correction): loader, globals, symbols
# and sites, estimated as the profile's measured base use (config/capacity.conf)
# plus each library of the chain once (COST_LOADER, COST_GLOBALS, COST_SYMBOLS,
# COST_SITES, measured after the library's own dependencies).  These are
# catalogue ESTIMATES of the libraries alone (loader and symbols are upper
# bounds: libraries share some symbols); make CONFIG=... config-check measures
# the build and stays the authority.  Native targets only.
CAPF=$CFG/capacity.conf
RES_LIST="loader globals symbols sites"
res_key() { case $1 in loader) echo LOADER ;; globals) echo GLOBALS ;; symbols) echo SYMBOLS ;; sites) echo SITES ;; esac; }
res_sum() { _rs=0; for _rl in $CHAIN; do _rv=$(kv "$CFG/libraries/$_rl.library" "COST_$1"); _rs=$((_rs + ${_rv:-0})); done; echo $_rs; }
res_cap() {  # res_cap RES PROFILEFILE PROFILENAME: capacity, empty if unmeasured
    case $1 in
    loader) kv "$CAPF" "CAP_LOADER_$3" ;; globals) kv "$2" GLOBAL_CAP ;;
    symbols) kv "$2" SYM_CAP ;; sites) kv "$2" SITE_CAP ;;
    esac
}
res_use() {  # res_use RES PROFILENAME: estimated use, empty if the base is unmeasured
    _rk=$(res_key "$1")
    if [ "$1" = loader ]; then _rb=$(kv "$CAPF" "BASE_LOADER_$2"); else _rb=$(kv "$CAPF" "BASE_$_rk"); fi
    [ -n "$_rb" ] || return 0
    echo $((_rb + $(res_sum "$_rk")))
}
# profile_fits_all PROFILEFILE: code and every measured capacity fit
profile_fits_all() {
    [ "$(free_in "$1")" -ge 0 ] || return 1
    [ "$TKIND" = native ] || return 0
    _pn=$(kv "$1" NAME)
    for _r in $RES_LIST; do
        _u=$(res_use "$_r" "$_pn"); _c=$(res_cap "$_r" "$1" "$_pn")
        [ -n "$_u" ] && [ -n "$_c" ] && [ "$_u" -gt "$_c" ] && return 1
    done
    return 0
}
fits_list() {  # profiles (allowed by the target and the predicates) where everything fits
    _fl=; _tp=*; [ -n "$TF" ] && _tp=$(kv "$TF" PROFILES)
    for _f in "$ROOT"/profiles/*.profile; do
        _n=$(kv "$_f" NAME)
        [ "$_tp" = "*" ] || has "$_tp" "$_n" || continue
        profile_fits_preds "$_f" || continue
        profile_fits_all "$_f" && _fl="$_fl $_n($(free_in "$_f") free)"
    done
    echo "$_fl"
}
FREE=; B_CAP=; B_RT=; B_LIBS=; EST=
if [ -n "$PF" ]; then
    FREE=$(free_in "$PF")
    B_CAP=$(kv "$PF" CODE_CAP); B_LIBS=$(lib_cost "$CHAIN")
    if [ "$(kv "$PF" MEM_CELLS)" = 65536 ]; then B_RT=$(kv "$CFG/runtime.conf" RUNTIME_CODE_MAP64K); else B_RT=$(kv "$CFG/runtime.conf" RUNTIME_CODE_MAP); fi
    if [ "$FREE" -lt 0 ]; then
        fits=$(fits_list)
        big=$(for l in $CHAIN; do echo "$(kv "$CFG/libraries/$l.library" COST_CODE) $l"; done | sort -rn | awk '$1 > 0 { printf "%s%s %s", (n++ ? ", " : ""), $2, $1 }')
        err code-budget "the selection needs $((0 - FREE)) more code cells than profile '$PROFILE' has (code libraries: $big)" \
            "${fits:+choose a profile where it fits:$fits; }or drop a capability or library" "profile=$PROFILE need=$((0 - FREE)) "
    elif [ "$FREE" -lt "$TIGHT" ]; then
        warn code-budget "only $FREE code cells remain in '$PROFILE' (beyond the $RESERVE-cell reserve): tight" "profile=$PROFILE free=$FREE "
    fi
    [ -n "$UNKNOWN_LIBS" ] && warn code-budget "no recorded cost for:$UNKNOWN_LIBS; run make config-check after the build for the real figure"
    if [ "$TKIND" = native ]; then
        nomeas=
        for r in $RES_LIST; do
            u=$(res_use "$r" "$PROFILE"); c=$(res_cap "$r" "$PF" "$PROFILE")
            if [ -z "$u" ] || [ -z "$c" ]; then nomeas="$nomeas $r"; continue; fi
            EST="$EST $r=$u/$c"
            if [ "$u" -gt "$c" ]; then
                fits=$(fits_list)
                err capacity "the selection's libraries need about $u $r (estimate) but profile '$PROFILE' has $c" \
                    "${fits:+choose a profile where everything fits:$fits; }or drop a library or capability" "resource=$r profile=$PROFILE need=$u cap=$c "
            elif [ $((u * 10)) -gt $((c * 9)) ]; then
                warn capacity "about $u of $c $r used by the libraries alone (estimate, over 90%): little is left for the program" "resource=$r profile=$PROFILE use=$u cap=$c "
            fi
        done
        [ -n "$nomeas" ] && warn capacity "no measured capacities for profile '$PROFILE' ($(echo $nomeas)): only code space is estimated (add them to config/capacity.conf)"
    fi
fi

# rule 7: host dependencies
DEPLIST=
[ -n "$TF" ] && for d in $(kv "$TF" HOST_DEPS); do has "$DEPLIST" "$d" || DEPLIST="$DEPLIST $d"; done
for c in $CAPS; do for d in $(kv "$CFG/options/$c.option" HOST_DEPS); do has "$DEPLIST" "$d" || DEPLIST="$DEPLIST $d"; done; done
DEPLIST=${DEPLIST# }
if [ $HOSTCHECK = 1 ]; then
    for d in $DEPLIST; do
        df=$CFG/deps/$d.dep
        [ -f "$df" ] || { err host-dep "no catalogue entry for dependency '$d'" "add config/deps/$d.dep"; continue; }
        if ! sh -c "$(kv "$df" CHECK)" >/dev/null 2>&1; then
            case $PLATFORM in
            linux) pkg=$(kv "$df" DEBIAN_PKG); how="apt-get install $pkg" ;;
            windows) pkg=$(kv "$df" MSYS2_PKG); how="pacman -S $pkg" ;;
            macos) pkg=$(kv "$df" BREW_PKG); how="brew install $pkg" ;;
            esac
            vars=$(kv "$df" VARS)
            err host-dep "$(kv "$df" TITLE) not found (needed by:$(for c in $CAPS; do has "$(kv "$CFG/options/$c.option" HOST_DEPS)" "$d" && printf ' %s' "$c"; done)${TF:+ $( has "$(kv "$TF" HOST_DEPS)" "$d" && echo "target $TARGET")})" \
                "${pkg:+$how}${vars:+${pkg:+, or }set $vars}. $(kv "$df" HELP)" "dep=$d "
        fi
    done
fi
# a WASM target's pinned Emscripten (EMSDK_VERSION in its .target): another
# emcc is refused, since only the pinned version is validated
EMSDK_PIN=; [ -n "$TF" ] && EMSDK_PIN=$(kv "$TF" EMSDK_VERSION)
if [ $HOSTCHECK = 1 ] && [ -n "$EMSDK_PIN" ] && command -v "${EMCC:-emcc}" >/dev/null 2>&1; then
    ev=$(emcc_version)
    [ "$ev" = "$EMSDK_PIN" ] || err host-dep "emcc ${ev:-of unknown version} found; target '$TARGET' is pinned to Emscripten $EMSDK_PIN" \
        "emsdk install $EMSDK_PIN && emsdk activate $EMSDK_PIN, then source emsdk_env.sh (only $EMSDK_PIN is validated; 6.0.10 breaks the -nostdlib link)" "dep=emsdk found=${ev:-unknown} want=$EMSDK_PIN "
fi
if [ -n "$S_DEPS" ]; then
    if [ ! -f "$S_DEPS/MANIFEST" ]; then
        err host-dep "pinned dependency tree '$S_DEPS' has no MANIFEST" "point DEPS at a tree made by GPK-1 R0 (~/glon-deps/...), or leave DEPS unset"
    elif [ -f "$S_DEPS/HEADERS.sha256" ] && command -v sha256sum >/dev/null 2>&1; then
        (cd "$S_DEPS" && sha256sum --quiet -c HEADERS.sha256 >/dev/null 2>&1) || \
        (cd "$S_DEPS/root" 2>/dev/null && sha256sum --quiet -c ../HEADERS.sha256 >/dev/null 2>&1) || \
            err host-dep "pinned dependency tree '$S_DEPS' does not match its HEADERS.sha256" "restore the tree from its .deb files (see its MANIFEST)"
    fi
fi

# validated?
VALIDATED=; EVIDENCE=
key="$TARGET:$PROFILE:$CAPS_COMMA:"
# the extra libraries: the chain beyond the core and the capabilities' own
EXTRA_LIBS=
if [ "$TKIND" = native ]; then
    base_libs="$(kv "$CFG/runtime.conf" CORE_LIBRARIES)"; for c in $CAPS; do base_libs="$base_libs $(kv "$CFG/options/$c.option" LIBRARIES)"; done
    for l in $CHAIN; do has "$base_libs" "$l" || EXTRA_LIBS="$EXTRA_LIBS $l"; done
fi
EXTRA_LIBS=${EXTRA_LIBS# }; LIBS_OK=1; LIBS_EVIDENCE=; LIBS_SEEN=
if [ -n "$EXTRA_LIBS" ] || [ -n "$UNKNOWN_LIBS" ]; then LIBS_OK=0; fi
while IFS= read -r line; do
    case $line in
    COMBO=*) v=${line#COMBO=}
        case $v in "$key"*) VALIDATED=1; EVIDENCE=${v#"$key"} ;; esac ;;
    LIBS=*) v=${line#LIBS=}
        # LIBS=target:profile:capabilities:library library ...:evidence
        case $v in "$key"*)
            rest=${v#"$key"}; vl=${rest%%:*}; ve=${rest#*:}; LIBS_SEEN="$LIBS_SEEN $vl"
            allin=1; for l in $EXTRA_LIBS; do has "$vl" "$l" || allin=0; done
            [ -z "$UNKNOWN_LIBS" ] && [ $allin = 1 ] && { LIBS_OK=1; LIBS_EVIDENCE=$ve; } ;;
        esac ;;
    esac
done < "$CFG/validated.list"
if [ $NERR = 0 ]; then
    if [ -n "$VALIDATED" ] && [ $LIBS_OK = 1 ]; then STATUS=supported
        [ -n "$LIBS_EVIDENCE" ] && EVIDENCE="$EVIDENCE; libraries: $LIBS_EVIDENCE"
    elif [ -n "$VALIDATED" ]; then STATUS=unvalidated
        nv=; for l in $EXTRA_LIBS; do has "$LIBS_SEEN" "$l" || nv="$nv $l"; done
        warn validated "extra libraries not validated with this combination:${nv}${UNKNOWN_LIBS:+ $UNKNOWN_LIBS}$( [ -n "$LIBS_SEEN" ] && [ -n "$nv" ] && echo " (validated here:$LIBS_SEEN)"): it is not offered as supported (config/validated.list LIBS=)"
    else STATUS=unvalidated
        warn validated "this combination is allowed by the rules but not validated: it is not offered as supported (config/validated.list)"
    fi
else STATUS=invalid; fi

# ---- output ---------------------------------------------------------------
summary_kv() {
    echo "RESULT=$( [ $NERR = 0 ] && echo ok || echo error )"
    echo "STATUS=$STATUS"
    echo "TARGET=$TARGET"
    echo "PROFILE=$PROFILE"
    echo "CAPABILITIES=$CAPS"
    echo "MODULES=$MODULES"
    echo "PLATFORM=$PLATFORM"
    echo "LIB_CHAIN=$CHAIN"
    echo "EXTRA_UNCATALOGUED=${UNKNOWN_LIBS# }"
    echo "HOST_DEPS=$DEPLIST"
    echo "TARGET_KIND=$( [ -n "$TF" ] && kv "$TF" KIND)"
    echo "EMSDK_VERSION=$EMSDK_PIN"
    echo "CODE_FREE=${FREE:-unknown}"
    # the budget behind CODE_FREE = CODE_CAP - CODE_RESERVED - CODE_RUNTIME - CODE_LIBRARIES
    echo "CODE_CAP=$B_CAP"
    echo "CODE_RESERVED=$((CODE_BASE + RESERVE))"
    echo "CODE_RUNTIME=$B_RT"
    echo "CODE_LIBRARIES=$B_LIBS"
    # catalogue estimates of the libraries alone (config-check measures the build)
    for r in $RES_LIST; do
        e=; for x in $EST; do case $x in "$r="*) e=${x#*=} ;; esac; done
        echo "EST_$(res_key "$r")=$e"
    done
    echo "EXTRA_LIBRARIES=$EXTRA_LIBS"
    echo "EVIDENCE=$EVIDENCE"
    echo "ERRORS=$NERR"
    echo "WARNINGS=$NWARN"
}
if [ "$cmd" = check ]; then
    if [ "$FORMAT" = kv ]; then
        summary_kv; [ -n "$REPORT" ] && printf '%s\n' "$REPORT" | sed '/^$/d'
    else
        echo "Glon configuration: target $TARGET, profile $PROFILE, capabilities: ${CAPS:-(none)}"
        echo "  libraries counted (glon loads core + capabilities; then LIBRARIES): ${CHAIN:-(none)}${UNKNOWN_LIBS:+ + uncatalogued:$UNKNOWN_LIBS}"
        [ -n "$FREE" ] && echo "  code cells free after them: $FREE (beyond the $RESERVE-cell reserve)"
        [ -n "$EST" ] && echo "  estimated use by the libraries (catalogue; make CONFIG=... config-check measures the build):$(for x in $EST; do printf ' %s %s;' "${x%%=*}" "${x#*=}"; done | sed 's/;$//')"
        [ -n "$REPORT" ] && printf '%s\n' "$REPORT" | sed '/^$/d'
        case $STATUS in
        supported) echo "  VALID, SUPPORTED (validated: $EVIDENCE)" ;;
        unvalidated) echo "  VALID, UNVALIDATED (allowed by the rules; not offered as supported)" ;;
        *) echo "  INVALID: $NERR error(s)" ;;
        esac
    fi
    [ $NERR = 0 ] && exit 0 || exit 1
fi

# ---- resolve --------------------------------------------------------------
if [ $NERR != 0 ]; then
    echo "glon-config: the configuration is invalid:" >&2
    printf '%s\n' "$REPORT" | sed '/^$/d' >&2
    exit 1
fi
[ "$FORMAT" = text ] && [ -n "$REPORT" ] && printf '%s\n' "$REPORT" | sed '/^$/d' >&2
COMMIT=$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo unknown)
CATHASH=$( (cd "$ROOT" && find config -type f -name '*.*' ! -path 'config/samples/*' | sort | xargs cat; cat "profiles/$PROFILE.profile") | sha256)
GOAL=glon; [ -n "$TF" ] && GOAL=$(kv "$TF" MAKE_GOAL)
RESOLVED="TARGET=$TARGET
TARGET_KIND=$TKIND
MAKE_GOAL=$GOAL
OUTPUTS=$( [ -n "$TF" ] && kv "$TF" OUTPUTS)
PROFILE=$PROFILE
CAPABILITIES=$CAPS
MODULES=$MODULES
LIBRARIES=$(words "$S_LIBS")
LIB_CHAIN=$CHAIN
LIB_PATHS=$(for l in $CHAIN; do printf '%s ' "$(kv "$CFG/libraries/$l.library" PATH)"; done)$(echo $UNKNOWN_LIBS)
PLATFORM=$PLATFORM
CFLAGS=$S_CFLAGS
DEPS=$S_DEPS
HOST_DEPS=$DEPLIST
STATUS=$STATUS
EVIDENCE=$EVIDENCE
CODE_FREE_ESTIMATE=${FREE:-unknown}
CATALOGUE_SHA256=$CATHASH
SOURCE_COMMIT=$COMMIT"
HASH=$(printf '%s\n' "$RESOLVED" | sha256 | cut -c1-16)
DIR=${OUT:-$ROOT/build/config/$HASH}
mkdir -p "$DIR"
printf '# resolved by scripts/glon-config.sh (GPK-2); do not edit\nCONFIG_HASH=%s\n%s\n' "$HASH" "$RESOLVED" > "$DIR/resolved.config"
{
    echo "# generated by scripts/glon-config.sh from ${SELFILE:-direct options} -- do not edit"
    echo "CONFIG_HASH := $HASH"
    echo "CONFIG_DIR := $DIR"
    echo "CONFIG_TARGET := $TARGET"
    echo "CONFIG_GOAL := $GOAL"
    echo "MODULES := $MODULES"
    echo "MEM_PROFILE := $PROFILE"
    # GPK-2 L2: the library chain (name:path), for staging into glon-lib/
    printf 'CONFIG_STAGE_LIBS :='; for l in $CHAIN; do printf ' %s:%s' "$l" "$(kv "$CFG/libraries/$l.library" PATH)"; done; echo
    [ -n "$S_CFLAGS" ] && { echo "CFLAGS := $S_CFLAGS"; echo "CONFIG_SETS_CFLAGS := 1"; }
    if [ -n "$S_DEPS" ]; then
        echo "SQLITE_CFLAGS := -I$S_DEPS/root/usr/include"
        echo "SQLITE_LIBS := -l:libsqlite3.so.0"
    fi
} > "$DIR/config.mk"
echo "$DIR/config.mk"

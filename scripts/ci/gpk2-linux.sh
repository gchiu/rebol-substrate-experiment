#!/usr/bin/env bash
# scripts/ci/gpk2-linux.sh - the GPK-2 (configurable builds) verification
# suite for one Linux runner: frozen S1, the constrained regression target,
# compilation of the default and sample configurations, the configuration
# validator, the C4 budget check and cost re-measurement, the C5 manifests
# and reproducibility (WASM targets too when emcc is on PATH), and C3 parity.
#
#   GPK2_SUITE=quick  (default) everything above, including the PA1
#                     string-parse library (semantics, nesting, input
#                     scaling) and the BP1 block-parse iteration (semantics
#                     against the pre-BP1 version, input scaling), except C3
#                     parity
#   GPK2_SUITE=full   adds scripts/ci/wasm-validation.sh (recorded in the WASM
#                     manifests) and config-parity-test
#   GPK2_SUITE=net    GPK-2 HC2 only: frozen S1 and the HTTPS client acceptance
#                     (make config-net-test).  It runs as its own job
#                     (gpk2-net), so the client's evidence does not depend on
#                     the whole suite finishing; quick and full do not run it.
#
# It is the development check (.github/workflows/gpk-2-linux.yml); the full
# five-platform matrix (scripts/ci/native-suite.sh) stays for integration.
# Steps run serially (no make -j) and all run even after a failure; logs and
# per-configuration budget.txt files go to CI_LOG_DIR (default ci-logs).

set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
SUITE="${GPK2_SUITE:-quick}"
LOG_DIR="${CI_LOG_DIR:-ci-logs}"
mkdir -p "$LOG_DIR"
SUMMARY="$LOG_DIR/summary.md"
FAIL=0
TOTAL=0
printf '# GPK-2 Linux suite (%s) at %s\n\n| Step | Result | Log |\n|---|---|---|\n' \
    "$SUITE" "$(git rev-parse --short HEAD 2>/dev/null || echo '?')" > "$SUMMARY"

run_step() {
    name="$1"; shift
    TOTAL=$((TOTAL + 1))
    echo "::group::$name"
    ( "$@" ) 2>&1 | tee "$LOG_DIR/$name.log"
    rc=${PIPESTATUS[0]}
    echo "::endgroup::"
    if [ "$rc" -eq 0 ]; then
        echo "PASS $name"
        printf '| %s | PASS | `%s.log` |\n' "$name" "$name" >> "$SUMMARY"
    else
        echo "::error::FAIL $name (exit $rc)"
        FAIL=$((FAIL + 1))
        printf '| %s | **FAIL** (exit %s) | `%s.log` |\n' "$name" "$rc" "$name" >> "$SUMMARY"
    fi
}

# make CONFIG=SAMPLE config-check for every valid native-cli sample; the
# budget report of each is copied into the log directory.
config_check_samples() {
    rc=0
    for f in config/samples/*.config; do
        case $f in */invalid-*) continue ;; esac
        t=$(sh scripts/glon-config.sh check --config "$f" --format=kv --no-host-checks 2>/dev/null | sed -n 's/^TARGET=//p')
        [ "$t" = native-cli ] || { echo "skip $f (target ${t:-?})"; continue; }
        echo "== $f"
        out=$(make --no-print-directory CONFIG="$f" config-check 2>&1); r=$?
        echo "$out"
        b=$(echo "$out" | sed -n 's/^# budget of configuration \([0-9a-f]*\).*/\1/p' | head -1)
        [ -n "$b" ] && [ -f "build/config/$b/budget.txt" ] && cp "build/config/$b/budget.txt" "$LOG_DIR/budget-$(basename "$f" .config).txt"
        [ $r = 0 ] || { echo "FAIL config-check $f (exit $r)"; rc=1; }
    done
    return $rc
}

# make CONFIG=SAMPLE config-build for every valid native-cli sample.
config_build_samples() {
    rc=0
    for f in config/samples/*.config; do
        case $f in */invalid-*) continue ;; esac
        t=$(sh scripts/glon-config.sh check --config "$f" --format=kv --no-host-checks 2>/dev/null | sed -n 's/^TARGET=//p')
        [ "$t" = native-cli ] || { echo "skip $f (target ${t:-?})"; continue; }
        echo "== $f"
        make --no-print-directory CONFIG="$f" config-build || { echo "FAIL config-build $f"; rc=1; }
    done
    return $rc
}

run_step frozen bash check-frozen-s1.sh
if [ "$SUITE" = net ]; then
    run_step config-net env GPK2_NET_OUT="$(cd "$LOG_DIR" && pwd)/net" make config-net-test
    printf '\n%s of %s steps failed.\n' "$FAIL" "$TOTAL" >> "$SUMMARY"
    [ -n "${GITHUB_STEP_SUMMARY:-}" ] && cat "$SUMMARY" >> "$GITHUB_STEP_SUMMARY"
    echo "GPK2_LINUX $( [ $FAIL = 0 ] && echo PASS || echo FAIL ) ($FAIL of $TOTAL steps failed)"
    [ "$FAIL" -eq 0 ]
    exit $?
fi
run_step core make test
run_step build-default make glon
run_step build-minimal make glon MODULES=
run_step config make config-test
run_step config-build config_build_samples
run_step config-check config_check_samples
run_step config-costs make config-costs-test
run_step config-date make config-date-test
run_step lib1 make lib1-test
run_step config-stdlib make config-stdlib-test
run_step config-general make config-general-test
run_step config-string-parse env GPK2_STRPARSE_OUT="$(cd "$LOG_DIR" && pwd)/string-parse" make config-string-parse-test
run_step config-block-parse env GPK2_BLOCKPARSE_OUT="$(cd "$LOG_DIR" && pwd)/block-parse" make config-block-parse-test
run_step config-menu env GPK2_MENU_BUILD=1 GPK2_MENU_REAL_TUI=1 make menuconfig-test
run_step acct-r1 make config-acct-r1-test
run_step https-bridge make https-bridge-test
run_step https-static make https-static-test
run_step web-forms make web-forms-test
run_step acct-r4 make acct-r4-test
run_step web-foundation make web-foundation-test
run_step web-foundation-sw make web-foundation-sw-test
run_step sql-construction sh scripts/check-sql-construction.sh
# C5: WASM validation (full suite) in a separate worktree of HEAD, so its
# rebuilt (partly tracked) modules do not dirty this tree; the manifests then
# record its result.
LOG_ABS=$(cd "$LOG_DIR" && pwd)
wasm_validation() {
    command -v emcc >/dev/null 2>&1 || { echo "no emcc"; return 1; }
    wt=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/gpk2-wasmval.XXXXXX")/tree
    git worktree add --detach "$wt" HEAD && (cd "$wt" && bash scripts/ci/wasm-validation.sh "$LOG_ABS/wasm-validation")
}
if [ "$SUITE" = full ]; then
    run_step wasm-validation wasm_validation
    [ -f "$LOG_ABS/wasm-validation/results.txt" ] && export GLON_WASM_VALIDATION="$LOG_ABS/wasm-validation/results.txt"
fi
run_step config-manifest env GPK2_MANIFEST_OUT="$LOG_ABS/manifests" make config-manifest-test
if [ "$SUITE" = full ]; then
    run_step config-parity make config-parity-test
fi

printf '\n%s of %s steps failed.\n' "$FAIL" "$TOTAL" >> "$SUMMARY"
[ -n "${GITHUB_STEP_SUMMARY:-}" ] && cat "$SUMMARY" >> "$GITHUB_STEP_SUMMARY"
echo "GPK2_LINUX $( [ $FAIL = 0 ] && echo PASS || echo FAIL ) ($FAIL of $TOTAL steps failed)"
[ "$FAIL" -eq 0 ]

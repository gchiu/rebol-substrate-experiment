#!/usr/bin/env bash
# scripts/ci/gpk2-linux.sh - the GPK-2 (configurable builds) verification
# suite for one Linux runner: frozen S1, the constrained regression target,
# compilation of the default and sample configurations, the configuration
# validator, the C4 budget check and cost re-measurement, and C3 parity.
#
#   GPK2_SUITE=quick  (default) everything above except C3 parity
#   GPK2_SUITE=full   adds config-parity-test (rebuilds ./glon many times)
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
run_step core make test
run_step build-default make glon
run_step build-minimal make glon MODULES=
run_step config make config-test
run_step config-build config_build_samples
run_step config-check config_check_samples
run_step config-costs make config-costs-test
if [ "$SUITE" = full ]; then
    run_step config-parity make config-parity-test
fi

printf '\n%s of %s steps failed.\n' "$FAIL" "$TOTAL" >> "$SUMMARY"
[ -n "${GITHUB_STEP_SUMMARY:-}" ] && cat "$SUMMARY" >> "$GITHUB_STEP_SUMMARY"
echo "GPK2_LINUX $( [ $FAIL = 0 ] && echo PASS || echo FAIL ) ($FAIL of $TOTAL steps failed)"
[ "$FAIL" -eq 0 ]

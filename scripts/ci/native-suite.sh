#!/usr/bin/env bash
# scripts/ci/native-suite.sh - the native verification suite for one runner.
#
# The workflow supplies CI_PLATFORM (linux|macos|windows) and, on Windows,
# CFLAGS with the small CRT name mappings used by the POSIX-oriented test
# harness.  This script never changes Glon semantics: it builds the same
# configurations and runs the same tests on every supported host.
#
# Exit status is 0 only when every step applicable to the host passes.  All
# steps run even after a failure so one platform produces a complete diagnosis.

set -u

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

PLATFORM="${CI_PLATFORM:-$(uname -s | tr '[:upper:]' '[:lower:]')}"
case "$PLATFORM" in
    linux) ;;
    macos) ;;
    windows) ;;
    *) echo "unknown CI_PLATFORM=$PLATFORM" >&2; exit 2 ;;
esac
SUPPORT_FILE="${CI_SUPPORT_FILE:-1}"
if [ "$PLATFORM" = windows ]; then
    SUPPORT_FILE=1
    # The native CRT maps /tmp/... to <current-drive>:\tmp.  The test harness
    # uses that path for stderr-capture files; create it before the suite.
    mkdir -p /d/tmp 2>/dev/null || true
    mkdir -p /c/tmp 2>/dev/null || true
fi
LOG_DIR="${CI_LOG_DIR:-ci-logs}"
mkdir -p "$LOG_DIR"
SUMMARY="$LOG_DIR/summary.md"
FAIL=0
TOTAL=0
: > "$SUMMARY"
printf '| Step | Result | Log |\n|---|---|---|\n' >> "$SUMMARY"

run_step() {
    name="$1"; shift
    TOTAL=$((TOTAL + 1))
    echo "::group::$name"
    ( "$@" ) 2>&1 | tee "$LOG_DIR/$name.log"
    rc=${PIPESTATUS[0]}
    echo "::endgroup::"
    if [ "$rc" -eq 0 ]; then
        echo "PASS $name"
        printf '| %s | PASS | `%s/%s.log` |\n' "$name" "$LOG_DIR" "$name" >> "$SUMMARY"
    else
        echo "FAIL $name (exit $rc)"
        FAIL=$((FAIL + 1))
        printf '| %s | **FAIL** (exit %s) | `%s/%s.log` |\n' "$name" "$rc" "$LOG_DIR" "$name" >> "$SUMMARY"
    fi
}

run_suite() {
    name="$1"; shift
    run_step "$name" "$@"
}

glon_bin() {
    if [ -f ./glon.exe ]; then echo ./glon.exe; elif [ -x ./glon ]; then echo ./glon; else echo ./glon; fi
}

conformance() {
    out="$("$(glon_bin)" glon-lib/strings-ext.glon ci/conformance.glon | grep -v '^#\[func\]$')"
    printf '%s\n' "$out"
    printf '%s\n' "$out" | grep -qx 'C15=576460752303423487' || return 1
    printf '%s\n' "$out" | grep -qx 'C16=-576460752303423488' || return 1
}

https_windows() {
    make glon MODULES=file,http
    bash tests/https-g1/make-cert.sh
    python3 tests/https-g1/acceptance.py --glon "$(glon_bin)"
    python3 tests/https-g2/acceptance.py --glon "$(glon_bin)"
    make glon MODULES=http MEM_PROFILE=constrained-notask
    python3 tests/https-g3/acceptance.py --glon "$(glon_bin)"
    make glon MODULES=file,http MEM_PROFILE=server
    python3 tests/https-g3a/acceptance.py --glon "$(glon_bin)"
}

https_posix() {
    make https-g3-test
}

# GL-OPS-1: several I/O workers; silent connections must not stall others
# ACCT-R R2/R3: the same with --http-bridge, and --http-root static files
https_stall() {
    make glon MODULES=http || return 1
    bash tests/https-g1/make-cert.sh || return 1
    python3 tests/https-stall/stall_test.py --glon "$(glon_bin)" || return 1
    python3 tests/https-stall/stall_test.py --glon "$(glon_bin)" --bridge || return 1
    python3 tests/https-static/static_test.py --glon "$(glon_bin)"
}

# GLON-TCP-01/02: native non-blocking transport and the HTTPS service pump.
# POSIX only: the host uses poll(2), pipes and pthreads; a Winsock port is a
# separate, not-yet-accepted increment.
tcp_transport() {
    make tcp-test || return 1
    make tcp-g2-test || return 1
    make tcp-g3-test || return 1
    make tcp-g4-test || return 1
    make tcp-stress-test
}

# GLON-BIN-01: pure Glon binary codec (loop + strings-ext + bin).
bin_codec() {
    make bin-test || return 1
    make bin-bench
}

# GLON-FIREBIRD-CRYPTO-01: SRP256/ChaCha KATs (OpenSSL + libsodium).
fb_crypto() {
    make fb-test
}

# GPK-1 R3.3: native host bridge vs source bridge (glon.exe on Windows)
host_bridge() {
    make host-bridge-dispatch-test || return 1
    make glon MODULES=file,http MEM_PROFILE=server-https || return 1
    bash tests/https-g1/make-cert.sh || return 1
    python3 tests/host-values/bridge_cli.py "$(glon_bin)"
}

sizes() {
    out="$LOG_DIR/sizes.txt"
    : > "$out"
    # GLON-VIEW-CORE-V5: a failed build fails the step; it used to record the
    # previous configuration's binary under the new label and pass.
    record_size() {
        label="$1"; shift
        if ! make glon "$@"; then
            printf '%s BUILD-FAILED\n' "$label" | tee -a "$out"
            return 1
        fi
        bin="$(glon_bin)"
        cp "$bin" "$LOG_DIR/glon-$label"
        bytes=$(wc -c < "$bin" | tr -d ' ')
        printf '%s %s\n' "$label" "$bytes" | tee -a "$out"
    }
    rc=0
    record_size minimal MODULES= || rc=1
    record_size file MODULES=file || rc=1
    record_size combined MODULES=file,http || rc=1
    if [ "$PLATFORM" != windows ]; then
        record_size tcp MODULES=tcp,loop || rc=1
        record_size http-tcp MODULES=http,tcp,loop || rc=1
    fi
    record_size large MODULES=file,http MEM_PROFILE=server || rc=1
    return $rc
}

# ---- frozen substrate and the complete native regression -------------------
run_step frozen bash check-frozen-s1.sh
run_step core make test
run_step arch-build make arch-check
run_step arch-run ./arch-check
run_step json make json-test
# GLON-C3-3: the J2 json.glon against its J1 and J2 reference suites
run_step json-j1 make json-j1-test
run_step json-j2 make json-j2-test
run_step iterators make iterators-test
run_step m1-large make m1-large-test MEM_PROFILE=large

# ---- minimal executable, conformance probe, out-of-tree smoke -------------
run_step build-minimal make glon MODULES=
run_step conformance conformance
if [ "$PLATFORM" != windows ]; then
    run_step smoke bash glon-smoke.sh
fi

# ---- optional file module --------------------------------------------------
if [ "$SUPPORT_FILE" = 1 ]; then
    if [ "$PLATFORM" = windows ]; then
        run_step file-acceptance make io-file-windows-test
    else
        run_step file-c make io-file-c-test
        run_step file-acceptance make io-file-test
        run_step file-inplace make io-file-inplace-test
    fi
fi

# ---- HTTPS G1/G2/G3 (and G3A where the file module is supported) ----------
if [ "$PLATFORM" = windows ]; then
    run_step https-g1g2g3 https_windows
else
    run_step https-g1g2g3 https_posix
    run_step https-g3a make https-g3a-test
fi
run_step https-stall https_stall
if [ "$PLATFORM" != windows ]; then
    run_step tcp tcp_transport
fi
run_step bin bin_codec
if [ "$PLATFORM" != windows ]; then
    run_step fb-crypto fb_crypto
fi

# ---- GLON-VIEW-CORE integration checks (portable; `make test` above already
# runs test-vocab1).  Function-site and code capacity per profile, the checked
# block-set!, INTENT-7 on C2's hash, the shared list/text libraries, the C2
# modules as s-vocabulary members, the two s/ searches and the static library
# audit.  mem-diff-test (about 9 minutes) runs in the View acceptance suite
# instead (make -C view test-c1-accept with C1_ACCEPT_VARIANTS=1). ----------
run_step integration-capacity make site-capacity-test code-capacity-check
run_step integration-literal make literal-store-check literal-block-gc-check
run_step integration-intent7 make intent7-set-check
run_step integration-libraries make lib1-test modules-check
run_step integration-s-find make s-find-check
run_step integration-library-audit make library-audit
# GLON-CORE-CI-1A: a configuration change relinks glon (and recompiles
# civetweb.o) even when the new stamp has the output's timestamp, as a
# one-second-resolution make sees it; the executable's modules and profile are
# checked.
run_step config-rebuild make config-rebuild-check
# GLON-CORE-CI-1C: the harness itself must not depend on GNU `timeout` or
# discard the host's OPENSSL_CFLAGS (both broke the CI-1B macOS runs).
run_step harness-portability make harness-portability-check

# ---- GLON-C3: Glon Worlds Native server stack -------------------------------
# C3-1: the stack's OpenSSL/SQLite/pthread dependencies on this host.
run_step server-deps make server-deps-check
# C3-2: the task runtime (task.glon, TREC_RESP root with its negative
# control, handle checks, task-stack exhaustion as a task failure).
run_step task-runtime make task-runtime-test
# C3-2E: the same suite under AddressSanitizer + UBSan where the toolchain has
# them (Linux gcc, macOS clang).  MinGW-w64 has no ASan; on Windows the
# suite's poisoned-neighbour and stack-sentry checks are the memory-safety
# evidence.
if [ "$PLATFORM" != windows ]; then
    run_step task-runtime-asan make task-runtime-asan
fi

# ---- GPK-1 R3: the host value builder against the parser --------------------
# identical programs, identical rejections, limits, rollback, 1,000-turn
# lifetime with collections; ASan+UBSan where the toolchain has them.
run_step host-values make host-values-test
if [ "$PLATFORM" != windows ]; then
    run_step host-values-asan make host-values-san-test
fi
run_step host-bridge host_bridge

# ---- TASK-ITER-1: loop.glon (MODULES=loop) ----------------------------------
# constant return-stack depth in the main world and in yielding tasks,
# semantics, errors, interleaving, nesting, cancellation, collections, long
# runs (constrained 64K, desktop-4m, server-https); ASan+UBSan where the
# toolchain has them; the real glon with MODULES=loop and loop,task.
run_step task-iter make task-iter-test
if [ "$PLATFORM" != windows ]; then
    run_step task-iter-asan make task-iter-san-test
fi
run_step task-iter-cli make task-iter-cli-test

# ---- GPK-2: build configuration catalogue and validator --------------------
run_step config make config-test
run_step config-costs make config-costs-test

# ---- explicit build matrix and sizes --------------------------------------
run_step sizes sizes

# ---- per-platform summary --------------------------------------------------
cat "$SUMMARY"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    summary_path="$GITHUB_STEP_SUMMARY"
    if command -v cygpath >/dev/null 2>&1; then
        summary_path="$(cygpath -u "$summary_path")"
    fi
    cat "$SUMMARY" >> "$summary_path"
fi
printf '\nRESULT platform=%s arch=%s steps=%s failures=%s\n' \
    "$PLATFORM" "${CI_ARCH:-unknown}" "$TOTAL" "$FAIL"
[ "$FAIL" -eq 0 ]

#!/bin/bash
# scripts/ci/view-windows.sh -- GV-PORT-1 Phase 3: Glon View on Windows
# (MSYS2 UCRT64, the real MinGW-w64 toolchain), headless under SDL's dummy
# video driver.  Run from the repository root by .github/workflows/
# view-windows.yml.
#
# Every step runs under a time limit and is recorded with its real exit
# status in $LOG/summary.txt; a failing step never stops the run, so one
# CI run reports every build and test result.  The script exits non-zero if
# any step failed.  Screenshots go to $LOG/shots.
#
# What it shows: that the View host, the unit tests, the Intent
# demonstrations and the membership application compile and link with
# MinGW-w64 and pass their headless tests on Windows.  It does NOT show
# that a real Windows desktop GUI works (no display, no real input):
# that is the separate manual check (GV-PORT-1 Phase 7).
set -u
LOG=${CI_LOG_DIR:-ci-logs/view-windows}
mkdir -p "$LOG/shots" "$LOG/cases"
LOG=$(cd "$LOG" && pwd)
SUMMARY=$LOG/summary.txt
: > "$SUMMARY"
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
# a separately supplied SDL (the official build): its pkg-config directory first
if [ -n "${GV_SDL_PC_DIR:-}" ]; then
    export PKG_CONFIG_PATH="$GV_SDL_PC_DIR${PKG_CONFIG_PATH:+;$PKG_CONFIG_PATH}"
fi
JOBS=${JOBS:-4}
fail=0
nsteps=0
nfail=0

step() {   # name seconds command...  (log: $LOG/<name>.log)
    local name=$1 limit=$2 rc t0 t1 what
    shift 2
    mkdir -p "$(dirname "$LOG/$name.log")"
    t0=$(date +%s)
    timeout "$limit" "$@" > "$LOG/$name.log" 2>&1
    rc=$?
    t1=$(date +%s)
    if [ $rc -eq 124 ]; then what=TIMEOUT; elif [ $rc -eq 0 ]; then what=ok; else what=FAIL; fi
    printf '%-44s exit %3d  %5ds  %s\n' "$name" "$rc" "$((t1 - t0))" "$what" | tee -a "$SUMMARY"
    nsteps=$((nsteps + 1))
    if [ $rc -ne 0 ]; then fail=1; nfail=$((nfail + 1)); fi
    return $rc
}

# one test_gui_p2 case per process, so every case is reported
case_step() {   # suite binary case [env...]
    local suite=$1 bin=$2 c=$3
    shift 3
    step "cases/$suite-$c" 600 env "$@" "./build/$bin" .. "$c"
}

mkvar() { make -s --no-print-directory --eval "pv:;@echo \$($1)" pv; }

section() { printf '\n== %s\n' "$1" | tee -a "$SUMMARY"; }

# ---- toolchain -------------------------------------------------------------
section "toolchain"
{
    uname -a
    gcc --version | head -1
    make --version | head -1
    for p in sdl2 cairo pangocairo libjpeg; do printf '%-12s %s\n' "$p" "$(pkg-config --modversion $p 2>&1)"; done
    echo "sdl2 libs: $(pkg-config --libs sdl2)"
    echo "sdl2 prefix: $(pkg-config --variable=prefix sdl2)"
    echo "GV_SDL_DLL: ${GV_SDL_DLL:-none, MSYS2 package SDL2.dll}"
    echo "PKG_CONFIG_PATH: ${PKG_CONFIG_PATH:-}"
    echo "git HEAD:  $(git rev-parse HEAD)"
} > "$LOG/toolchain.txt" 2>&1
cat "$LOG/toolchain.txt"

# ---- build (each binary its own step: a compile error names its target) ----
section "build (MinGW-w64, UCRT64)"
step build-profiles 600 make --no-print-directory -C view \
    ../build/profile/desktop-256k/s1_profile.c ../build/profile/desktop-1m/s1_profile.c ../build/profile/desktop-4m/s1_profile.c
BINS="test_platform test_backend test_view test_glon test_table test_table_host_1m test_table_data test_vid_widgets \
test_gui_p2 test_gui_p2_1m test_gui_p2_4m test_gui_f2 test_gui4b2c widget_gallery_shot test_wg_runner test_vg_runner \
glon_demo_1m glon_demo_4m"
for b in $BINS; do
    step "build/$b" 900 make --no-print-directory -C view -j"$JOBS" "build/$b"
done
make --no-print-directory -C view evidence > /dev/null 2>&1
# a separately supplied SDL2.dll (the official build): next to the programs,
# where Windows looks first
if [ -n "${GV_SDL_DLL:-}" ]; then cp "$GV_SDL_DLL" view/build/ && echo "SDL2.dll copied from $GV_SDL_DLL" | tee -a "$SUMMARY"; fi
ls -l view/build/*.exe > "$LOG/build-binaries.txt" 2>&1

# the subsystem each binary was linked for (GUI apps: -mwindows = 2; tests: console = 3)
for b in test_gui_p2_4m glon_demo_4m; do
    [ -f "view/build/$b.exe" ] && printf '%s subsystem %s\n' "$b" "$(objdump -p "view/build/$b.exe" | sed -n 's/^Subsystem[[:space:]]*//p' | head -1)"
done | tee -a "$SUMMARY"

# the tests run from view/ with the repository root "..", as the Makefile does
cd view || exit 2

# ---- the SDL actually loaded at run time ---------------------------------------
# ldd: the SDL2.dll path Windows resolves for the program; test_gui_p2 prints
# SDL_GetVersion (running) beside SDL_VERSION (compiled).  The step fails if
# they differ.
section "runtime SDL"
{ ldd ./build/test_gui_p2.exe 2>&1 | grep -iE 'sdl' || echo "ldd: no SDL entry"; } | tee "$LOG/runtime-sdl.txt" | tee -a "$SUMMARY"
step runtime-sdl-version 120 sh -c './build/test_gui_p2 .. sizes | grep "SDL compiled" > "$1"; cat "$1"; v=$(sed -n "s/.*compiled \([0-9.]*\), running \([0-9.]*\).*/\1 \2/p" "$1"); set -- $v; [ -n "${1:-}" ] && [ "$1" = "${2:-}" ]' sh "$LOG/runtime-sdl-version.txt"
cat "$LOG/runtime-sdl-version.txt" >> "$SUMMARY" 2>/dev/null

# ---- portable layer: UTF-8 paths, path confinement, file replacement -------
section "platform layer"
step test-platform 120 ./build/test_platform

# ---- unit tests (make -C view test runs these, stopping at the first) ------
section "unit tests"
step unit/test_backend 300 ./build/test_backend
step unit/test_view 300 ./build/test_view
step unit/test_table 300 ./build/test_table
step unit/test_glon 300 ./build/test_glon
step unit/test_table_host_1m 300 ./build/test_table_host_1m ..
step unit/test_table_data 300 ./build/test_table_data ..
step unit/test_vid_widgets 300 ./build/test_vid_widgets ..

# ---- widget interaction ------------------------------------------------------
section "widget interaction (GUI-P2 runner, synthetic SDL events)"
for c in $(mkvar GUI_P2_CASES); do case_step gui-p2 test_gui_p2 "$c"; done
for c in $(mkvar GUI_P2_WSLG_CASES); do case_step gui-p2-wslgpolicy test_gui_p2 "$c" GV_ASSUME_WSLG=1; done
for c in $(mkvar GUI_F2_CASES); do step "cases/gui-f2-$c" 300 ./build/test_gui_f2 .. "$c"; done
for c in $(mkvar GUI_B2C_CASES); do step "cases/gui4b2c-$c" 300 ./build/test_gui4b2c .. "$c"; done
step suite/test-widget-gallery 900 make --no-print-directory test-widget-gallery
step suite/test-gui-core 900 make --no-print-directory test-gui-core
step suite/test-gui3 900 env GV_TEST_KEEP="$LOG/keep/test-gui3" sh -x tests/test_gui3.sh   # traced; outputs kept on failure
step suite/test-gui4 900 env GV_TEST_KEEP="$LOG/keep/test-gui4" sh -x tests/test_gui4.sh   # traced; outputs kept on failure
step suite/test-gui4-scroll 900 env GV_TEST_KEEP="$LOG/keep/test-gui4-scroll" sh -x tests/test_gui4_scroll.sh   # traced; outputs kept on failure
step suite/test-wg-runner 900 make --no-print-directory test-wg-runner
step suite/test-vg-runner 900 make --no-print-directory test-vg-runner

# ---- Intent demonstrations ---------------------------------------------------
section "Intent dialect and demonstrations"
for c in $(mkvar INTENT_CASES); do case_step intent test_gui_p2 "$c"; done

# ---- membership application (load/select/search/edit/save/delete/reload) -----
section "membership application"
for c in $(mkvar MEMBERS_CASES); do case_step members-4m test_gui_p2_4m "$c"; done
for c in $(mkvar MEMBERS_CASES) $(mkvar INTENT7_CASES); do case_step members-1m test_gui_p2_1m "$c"; done

# ---- multiple native windows in one session ----------------------------------
section "multi-window (GLON-INST-3B) and instances"
for c in $(mkvar WIN3_CASES); do
    case_step win3-4m test_gui_p2_4m "$c"
    case_step win3-1m test_gui_p2_1m "$c"
done
case_step win3-1m test_gui_p2_1m win3-heap
case_step win3-4m test_gui_p2_4m win3-scale
case_step inst3-4m test_gui_p2_4m inst3-lifecycle
case_step inst3-1m test_gui_p2_1m inst3-lifecycle
case_step c1-4m test_gui_p2_4m c1-accept
case_step c1-1m test_gui_p2_1m c1-accept

# ---- a non-ASCII application root (UTF-8 path end to end) -------------------
# tests/test_utf8_root.sh: membership load, save (replace), reload, delete and
# PNG/JPEG images under glon-ü-路径-root
section "non-ASCII root path"
step suite/test-utf8-root 900 make --no-print-directory test-utf8-root

# ---- screenshots (dummy driver framebuffer; Windows fonts) ---------------------
section "screenshots"
S=$LOG/shots
step shot/membership-1m 300 ./build/glon_demo_1m --root .. --app view/glon/membership.glon --vid --width 1000 --height 650 --screenshot "$S/membership-1m.png"
step shot/membership-4m 300 ./build/glon_demo_4m --root .. --app view/glon/membership.glon --vid --width 1000 --height 650 --screenshot "$S/membership-4m.png"
step shot/members-app 300 ./build/glon_demo_4m --root .. --vocab-vid --app view/glon/membership_app.glon --width 1240 --height 820 --screenshot "$S/members-app.png"
step shot/windows-demo 300 ./build/glon_demo_4m --root .. --vocab-vid --windows --app view/glon/intent_windows_demo.glon --width 760 --height 560 --screenshot "$S/windows-demo.png"
step shot/table3 300 ./build/glon_demo_1m --root .. --app view/glon/table3.glon --width 760 --height 360 --screenshot "$S/table3.png"
step shot/widget-gallery 300 ./build/widget_gallery_shot --root .. --app view/glon/widget_gallery.glon --width 1200 --height 700 --screenshot "$S/widget-gallery.png"
for c in intent-demo intent4-layout-demo intent5-look intent5-gallery source; do
    step "shot/p2-$c" 300 ./build/test_gui_p2 .. "$c" "$S"
done
ls -l "$S" > "$LOG/shots-list.txt" 2>&1

# ---- multi-window diagnosis: the window/event trace of win3-windows ------------
# (GV_TRACE_WINDOW: SDL window events, presses, focus; stderr survives a crash)
if grep -qE 'cases/win3-(1m|4m)-win3-windows +exit +[1-9]' "$SUMMARY"; then
    section "win3-windows trace (diagnostic, not counted)"
    mkdir -p "$LOG/diag"
    timeout 300 env GV_TRACE_WINDOW=1 ./build/test_gui_p2_1m .. win3-windows > "$LOG/diag/win3-1m-trace.txt" 2>&1
    echo "win3-windows trace: exit $?, $(wc -l < "$LOG/diag/win3-1m-trace.txt") lines in diag/win3-1m-trace.txt" | tee -a "$SUMMARY"
fi

# ---- crash diagnosis: backtraces for crashing cases (gdb, when installed) ----
# A crash loses the process's buffered output, so the case log is empty;
# gdb shows where it died.  Diagnostic only: not counted as steps.
if command -v gdb > /dev/null; then
    section "crash backtraces (diagnostic, not counted)"
    mkdir -p "$LOG/gdb"
    n=0
    for f in $(grep -E ' exit 139 ' "$SUMMARY" | awk '{print $1}' | grep '^cases/' | head -6); do
        c=${f#cases/}
        case $c in
            gui4b2c-*) bin=test_gui4b2c; arg=${c#gui4b2c-};;
            members-4m-*|win3-4m-*|inst3-4m-*|c1-4m-*) bin=test_gui_p2_4m; arg=${c#*-4m-};;
            members-1m-*|win3-1m-*|inst3-1m-*|c1-1m-*) bin=test_gui_p2_1m; arg=${c#*-1m-};;
            gui-p2-wslgpolicy-*) bin=test_gui_p2; arg=${c#gui-p2-wslgpolicy-};;
            gui-p2-*) bin=test_gui_p2; arg=${c#gui-p2-};;
            intent-*) bin=test_gui_p2; arg=${c#intent-};;
            *) continue;;
        esac
        timeout 300 gdb -q -batch -ex run -ex bt -ex 'info registers rip' --args "./build/$bin.exe" .. "$arg" > "$LOG/gdb/$c.txt" 2>&1
        echo "gdb $c: $(grep -m1 -E 'SIGSEGV|Exception|signal' "$LOG/gdb/$c.txt" | cut -c1-120)" | tee -a "$SUMMARY"
        n=$((n + 1))
    done
fi

# ---- summary ---------------------------------------------------------------
section "result"
printf 'steps %d, failed %d\n' "$nsteps" "$nfail" | tee -a "$SUMMARY"
grep -E ' (FAIL|TIMEOUT)$' "$SUMMARY" > "$LOG/failures.txt" || true
exit $fail

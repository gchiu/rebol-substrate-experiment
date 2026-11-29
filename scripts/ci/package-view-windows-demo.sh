#!/bin/bash
# scripts/ci/package-view-windows-demo.sh -- GV-PORT-1: a Windows desktop
# demonstration package of the membership application, for manual desktop
# verification (Phase 7).  Run by .github/workflows/view-windows.yml in the
# sdl2-classic job, after the headless suite, from the repository root: it
# packages the very glon_demo_4m.exe that job built and tested (no other
# build configuration), the official SDL2.dll it ran with, the MSYS2 UCRT64
# runtime DLLs the program imports (directly or through another DLL), the
# unchanged Intent application and library files, the sample data, licence
# notices and launchers.
#
# Then it checks the package on its own: every bundled PE file's imports are
# present beside it or are Windows system DLLs (check_windows_deps.py), and a
# copy in a fresh directory whose path has spaces and non-ASCII characters
# starts both applications with the MSYS2 directories removed from PATH
# (SDL dummy driver, one screenshot each).  Exit status non-zero on any
# failure.
#
# Output: dist/GlonView-Windows-Demo/ (uploaded as an artifact).
set -euo pipefail
# everything this script prints also goes to dist/package-check/package.log
# (uploaded even when the script fails)
mkdir -p dist/package-check
exec > >(tee dist/package-check/package.log) 2>&1
OUT=dist/GlonView-Windows-Demo
B=view/build
[ -f "$B/glon_demo_4m.exe" ] || { echo "package: $B/glon_demo_4m.exe not built" >&2; exit 1; }
[ -f "$B/SDL2.dll" ] || { echo "package: the official SDL2.dll is not beside the programs" >&2; exit 1; }
mkdir -p "$OUT"

# ---- program and runtime DLLs ------------------------------------------------
cp "$B/glon_demo_4m.exe" "$OUT/"
cp "$B/SDL2.dll" "$OUT/"
# ldd lists every DLL the program loads, also those another DLL imports;
# the MSYS2 ones are copied (Windows' own stay with Windows)
ldd "$B/glon_demo_4m.exe" | awk '/\/ucrt64\// {print $3}' | sort -u > "$OUT/.dlls"
while IFS= read -r dll; do cp "$dll" "$OUT/"; done < "$OUT/.dlls"

# ---- application files: unchanged, at their repository paths -------------------
# (the files the two applications open, measured: view/glon/, the shop string
# and list libraries, the prelude; the sample data; the icons)
git ls-files -z -- view/glon view/images view/data/members-seed.tsv \
    demo/shop/case.glon demo/shop/list.glon demo/shop/strings.glon demo/shop/strings-ext.glon demo/shop/strings-text.glon \
    jupyter/prelude.glon | tar --null -T - -cf - | tar -xf - -C "$OUT"

# ---- licences ---------------------------------------------------------------------
mkdir -p "$OUT/licenses"
sdl_root=$(dirname "$(dirname "$(dirname "${GV_SDL_DLL:-/nonexistent/x/bin/SDL2.dll}")")")
[ -f "$sdl_root/LICENSE.txt" ] && cp "$sdl_root/LICENSE.txt" "$OUT/licenses/SDL2-LICENSE.txt"
{
    echo "Runtime libraries in this package and the MSYS2 packages they come from."
    echo "Sources: https://packages.msys2.org/  (package name and version below)."
    echo "SDL2.dll: official SDL 2.32.10 MinGW build, https://github.com/libsdl-org/SDL/releases/tag/release-2.32.10 (zlib licence)"
    echo
    while IFS= read -r dll; do
        pkg=$(pacman -Qoq "$dll" 2>/dev/null | head -1 || true)
        printf '%-32s %s\n' "$(basename "$dll")" "${pkg:-?} $( [ -n "$pkg" ] && pacman -Q "$pkg" 2>/dev/null | cut -d' ' -f2 )"
        if [ -n "$pkg" ] && [ -d "/ucrt64/share/licenses/${pkg#mingw-w64-ucrt-x86_64-}" ]; then
            cp -r "/ucrt64/share/licenses/${pkg#mingw-w64-ucrt-x86_64-}" "$OUT/licenses/" 2>/dev/null || true
        fi
    done < "$OUT/.dlls"
} > "$OUT/licenses/RUNTIME-LIBRARIES.txt"
rm "$OUT/.dlls"

# ---- launchers ------------------------------------------------------------------
crlf() { sed 's/$/\r/'; }
crlf > "$OUT/Start-Members.bat" <<'EOF'
@echo off
rem Glon View membership application (Intent): one window, table and form
cd /d "%~dp0"
start "" glon_demo_4m.exe --root . --vocab-vid --app view/glon/membership_app.glon --width 1240 --height 820
EOF
crlf > "$OUT/Start-Members-Windows.bat" <<'EOF'
@echo off
rem Glon View multi-window demonstration: members opened in native windows
cd /d "%~dp0"
start "" glon_demo_4m.exe --root . --vocab-vid --windows --app view/glon/intent_windows_demo.glon --width 760 --height 560
EOF
crlf > "$OUT/Start-Members-with-log.bat" <<'EOF'
@echo off
rem The membership application with its messages written to glon-view.log
cd /d "%~dp0"
glon_demo_4m.exe --root . --vocab-vid --app view/glon/membership_app.glon --width 1240 --height 820 > glon-view.log 2>&1
echo Exit code %ERRORLEVEL%. Messages are in glon-view.log
pause
EOF

# ---- provenance and the manual checklist ------------------------------------------
exe_sum=$(sha256sum "$OUT/glon_demo_4m.exe" | cut -d' ' -f1)
sdl_sum=$(sha256sum "$OUT/SDL2.dll" | cut -d' ' -f1)
crlf > "$OUT/README.txt" <<EOF
Glon View -- Windows desktop demonstration (GV-PORT-1)
=====================================================

Start
  Start-Members.bat          the membership application (one window)
  Start-Members-Windows.bat  the multi-window demonstration
  Start-Members-with-log.bat the membership application, messages in glon-view.log

Unzip the whole folder first (the launchers use the files beside them).
No installation; nothing is written outside this folder.  The first start
loads the 120 sample members from view/data/members-seed.tsv; Save writes
view/data/members.tsv (delete that file to start again from the sample).

Provenance
  Source commit   ${GITHUB_SHA:-unknown}
  CI run          ${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-?}/actions/runs/${GITHUB_RUN_ID:-?}
  Program         glon_demo_4m.exe (the 4M memory profile), the binary that run's
                  headless suite tested; SHA-256 $exe_sum
  SDL             official SDL 2.32.10 (SDL2.dll SHA-256 $sdl_sum)
  Other libraries MSYS2 UCRT64 (Cairo, Pango, GLib, HarfBuzz, FreeType, libpng,
                  libjpeg-turbo, ...): licenses/RUNTIME-LIBRARIES.txt
  Application     view/glon/membership_app.glon and intent_windows_demo.glon,
                  unchanged from the source commit

What was verified before packaging (automatically, in CI)
  The build and the headless tests (SDL dummy driver, synthetic input).  A
  real Windows desktop with real mouse and keyboard input has NOT been
  verified: that is what this package is for.

Manual checklist (please note anything that differs)
  Windows    the window opens, has a title, can be moved, minimised, restored
             and closed; text is legible
  Tables     the member table shows 120 members; clicking a row selects it and
             fills the form; the column headers and Sort work
  Text input Search narrows the table as you type; a field can be edited,
             including non-ASCII text (e.g. é, 漢字 through the IME); copy and
             paste to and from another application (Notepad)
  Scrolling  the mouse wheel and the scroll bar move the table; Shift+wheel
             moves sideways where content is wider
  Resizing   dragging the window edge or maximising re-lays the form and table
  Saving     New / edit / Save, close, start again: the change is kept
  Multiple   Start-Members-Windows.bat: open two members, each in its own
  windows    native window; type in each; keys go to the window clicked; close
             one with its close button, the other stays

Known limitation (scheduled): the lower part of letters such as g, y, p can be
clipped in single-line fields (field descender clipping, GV-PORT-1 Phase 6).
EOF

# ---- self-check: dependencies -------------------------------------------------------
# Every DLL a bundled PE file imports must be in the package or be a Windows
# system DLL.  System = present in the runner's C:\Windows\System32 (an
# api-ms-win-*/ext-ms-win-* API set counts as system).  check_windows_deps.py
# is not used here: its fixed system list was written for glon.exe and lacks
# gdi32, imm32, winmm, setupapi, version, ... which View and SDL2 import.
echo "== dependency check (every bundled PE file)"
rc=0
SYS=/c/Windows/System32
SYSLIST=$(mktemp)
for f in "$OUT"/*.exe "$OUT"/*.dll; do
    for dep in $(objdump -p "$f" | sed -n 's/^[[:space:]]*DLL Name:[[:space:]]*//p' | tr -d '\r'); do
        low=$(printf '%s' "$dep" | tr 'A-Z' 'a-z')
        case $low in api-ms-win-*|ext-ms-win-*) continue;; esac
        # (NTFS names are case-insensitive: -f matches any case)
        if [ -f "$OUT/$dep" ]; then continue; fi
        if [ -f "$SYS/$dep" ]; then echo "$low" >> "$SYSLIST"; continue; fi
        echo "  MISSING: $(basename "$f") imports $dep (neither bundled nor a system DLL)"; rc=1
    done
done
echo "  system DLLs relied on: $(sort -u "$SYSLIST" | tr '\n' ' ')"
[ $rc -eq 0 ] && echo "  all bundled PE files: every import bundled or system (WINDOWS_RUNTIME_DEPS_OK)"

# ---- self-check: start both applications from a copy, without MSYS2 on PATH ----------
T=$(cygpath -u "${RUNNER_TEMP:-/tmp}")/"Glon View Demo ü 路径"
mkdir -p "$T"
cp -r "$OUT"/. "$T"/
echo "== start check in: $T"
mkdir -p dist/package-check
for app in "membership:--vocab-vid --app view/glon/membership_app.glon --width 1240 --height 820" \
           "windows:--vocab-vid --windows --app view/glon/intent_windows_demo.glon --width 760 --height 560"; do
    name=${app%%:*}; args=${app#*:}
    # shellcheck disable=SC2086
    if (cd "$T" && env PATH="/c/Windows/System32:/c/Windows" SDL_VIDEODRIVER=dummy ./glon_demo_4m.exe --root . $args --screenshot "start-$name.png" > "start-$name.log" 2>&1) \
       && [ -s "$T/start-$name.png" ]; then
        echo "  $name: started from the package alone, screenshot $(stat -c %s "$T/start-$name.png") bytes"
        cp "$T/start-$name.png" "$T/start-$name.log" dist/package-check/
    else
        echo "  $name: FAILED to start from the package"; cat "$T/start-$name.log" 2>/dev/null | tail -5; rc=1
    fi
done
ls -l "$OUT" > dist/package-check/listing.txt 2>&1 || true
du -sh "$OUT"
exit $rc

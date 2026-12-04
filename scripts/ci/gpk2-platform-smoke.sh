#!/usr/bin/env bash
# scripts/ci/gpk2-platform-smoke.sh -- RC1 (B1): the GPK-2 checks on each
# platform of the native matrix (linux-x86_64, linux-aarch64, windows-x86_64
# under MSYS2 UCRT64, macos-arm64, macos-x86_64).
#
#   1 the validator accepts the native presets of the distributions here,
#     and refuses net off Linux
#   2 make CONFIG=config/presets/standard.config config-check config-build
#     (Glon Standard: general, file loop, the Standard libraries, json)
#   3 the GETTING-STARTED examples through that glon (hello, the libraries,
#     a file read under a grant, and the refusal without one)
#   4 direct-versus-CONFIG parity (RC1 F4): the compile command of
#     make glon MODULES=file,loop MEM_PROFILE=general equals the CONFIG
#     build's on every platform; the bytes are compared on Linux only, where
#     RC1 guarantees byte-identical builds (on macOS and Windows the
#     toolchains are not byte-deterministic: not claimed)
#   5 make menuconfig DIST=standard BUILD=1 (plain UI): BUILT, manifest
#     reproducible, and the same manifest as the CONFIG build in 2 except the
#     selection file's path (and, off Linux, the glon binary's hash)
#   F5 diagnostics: whenever git reports modified tracked files, the files,
#     their line-ending state (git ls-files --eol), their attributes, the
#     line-ending settings with their origin, and whether the change is only
#     CR at line ends.  Nothing is changed.
#
# Serial; about three builds.  Writes CI_LOG_DIR/gpk2-smoke.txt and prints
# GPK2_PLATFORM_SMOKE PASS|FAIL.  It changes no source file.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
PLATFORM="${CI_PLATFORM:-linux}"
LOG="${CI_LOG_DIR:-ci-logs/local}"
mkdir -p "$LOG"
OUT="$LOG/gpk2-smoke.txt"
: > "$OUT"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gpk2-smoke.XXXXXX")
pass=0; fail=0
say() { echo "$*" | tee -a "$OUT"; }
ok()  { pass=$((pass + 1)); say "  ok: $1"; }
bad() { fail=$((fail + 1)); say "  FAIL: $1"; }
glon_bin() { if [ -f ./glon.exe ]; then echo ./glon.exe; else echo ./glon; fi; }
crlf() { tr -d '\r'; }

# F5: report (never change) a dirty tree: which tracked files, and why
dirty_report() {   # dirty_report LABEL
    d=$(git status --porcelain --untracked-files=no 2>/dev/null)
    if [ -z "$d" ]; then say "  tree ($1): clean"; return 0; fi
    say "  tree ($1): DIRTY, $(printf '%s\n' "$d" | wc -l | tr -d ' ') tracked file(s) modified"
    {
        echo "---- F5 dirty-tree diagnostics ($1) ----"
        echo "git: $(command -v git) $(git --version 2>&1)"
        echo "-- status (porcelain)"; printf '%s\n' "$d" | head -50
        files=$(printf '%s\n' "$d" | cut -c4- | head -50)
        echo "-- line-ending state (git ls-files --eol: index / worktree / attributes)"
        for f in $files; do git ls-files --eol -- "$f"; done
        echo "-- attributes (git check-attr -a)"
        for f in $files; do git check-attr -a -- "$f"; done
        echo "-- line-ending settings, with origin"
        git config --show-origin --get-all core.autocrlf 2>&1 || echo "core.autocrlf: unset"
        git config --show-origin --get-all core.eol 2>&1 || echo "core.eol: unset"
        git config --show-origin --get-all core.safecrlf 2>&1 || echo "core.safecrlf: unset"
        git config --show-origin --get-all core.filemode 2>&1 || echo "core.filemode: unset"
        echo "-- diff --stat"; git diff --stat 2>&1 | tail -20
        echo "-- diff --stat ignoring CR at line ends (empty: only line endings differ)"; git diff --ignore-cr-at-eol --stat 2>&1 | tail -20
        echo "-- mode changes"; git diff --summary 2>&1 | grep -i mode | head -20
        echo "---- end F5 ----"
    } >> "$OUT" 2>&1
    sed -n '/---- F5 dirty-tree diagnostics ('"$1"')/,/---- end F5 ----/p' "$OUT" | head -80
}

say "== GPK-2 platform smoke ($PLATFORM, $(uname -s) $(uname -m))"
say "== 0 tree state"
dirty_report "after the native suite"

say "== 1 validator"
for p in minimal standard standard-files services-web; do
    sh scripts/glon-config.sh check --config "config/presets/$p.config" > "$tmp/v-$p.txt" 2>&1; rc=$?
    if [ $rc = 0 ] && grep -q 'VALID' "$tmp/v-$p.txt" && ! grep -q 'INVALID' "$tmp/v-$p.txt"; then
        ok "preset $p: $(grep -o 'VALID[^(]*' "$tmp/v-$p.txt" | head -1)"
    else
        bad "preset $p: exit $rc: $(tail -4 "$tmp/v-$p.txt" | tr '\n' '|')"
    fi
done
printf 'TARGET=native-cli\nPROFILE=general\nCAPABILITIES=file loop net\n' > "$tmp/net.config"
sh scripts/glon-config.sh check --config "$tmp/net.config" > "$tmp/v-net.txt" 2>&1; rc=$?
if [ "$PLATFORM" = linux ]; then
    say "  (net on Linux: $(grep -o 'VALID[^(]*\|INVALID[^(]*' "$tmp/v-net.txt" | head -1); libcurl may be absent here)"
else
    [ $rc != 0 ] && grep -q 'INVALID' "$tmp/v-net.txt" && grep -qi 'platform\|linux' "$tmp/v-net.txt" \
      && ok "net refused on $PLATFORM (Linux only)" || bad "net on $PLATFORM not refused: $(tail -4 "$tmp/v-net.txt" | tr '\n' '|')"
fi

say "== 2 Glon Standard through CONFIG"
touch glon.c
if make --no-print-directory CONFIG=config/presets/standard.config config-check config-build > "$tmp/std.log" 2>&1; then
    grep -q '^RESULT=ok' "$tmp/std.log" && ok "config-check: $(grep '^BUDGET' "$tmp/std.log" | tail -1)" || bad "config-check: $(grep -E '^(BUDGET|RESULT)' "$tmp/std.log" | tr '\n' ' ')"
    man=$(sed -n 's/^manifest: \([^ ]*\).*/\1/p' "$tmp/std.log" | tail -1)
    [ -n "$man" ] && [ -f "$man" ] && { ok "manifest written: $man ($(sed -n 's/^    record: "\(.*\)"$/\1/p' "$man"))"; cp "$man" "$tmp/manifest-config.glon"; } || bad "no manifest"
    G=$(glon_bin); cp "$G" "$tmp/glon-config"
else
    bad "standard CONFIG build: $(tail -6 "$tmp/std.log" | tr '\n' '|')"
    G=""
fi

say "== 3 the GETTING-STARTED examples"
if [ -n "$G" ]; then
    w="$tmp/walk"; mkdir -p "$w/data"
    printf 's/print "Hello from Glon Standard"\n' > "$w/hello.glon"
    printf 'words: s/split "alpha beta gamma" 32\ns/print s/+ "words: " s/from-int list/length words\ns/print s/upper s/join words ", "\n' > "$w/words.glon"
    printf 'file/read "info.json"\n    func [text] [ s/print json/object-get json/decode text "name" ]\n    func [e] [ raise e ]\n' > "$w/info.glon"
    printf '{ "name": "glon" }\n' > "$w/data/info.json"
    r=$("$G" "$w/hello.glon" 2>&1 | crlf)
    [ "$r" = "Hello from Glon Standard" ] && ok "hello" || bad "hello: $r"
    L=glon-lib
    r=$("$G" $L/strings-ext.glon $L/case.glon $L/block.glon $L/list.glon $L/strings-text.glon "$w/words.glon" 2>&1 | crlf | grep -v '^#\[func\]$' | tr '\n' '|')
    [ "$r" = "words: 3|ALPHA, BETA, GAMMA|" ] && ok "the Standard libraries (split, list, join, upper)" || bad "libraries: $r"
    r=$("$G" --io-root "$w/data" --allow-file-read $L/json.glon "$w/info.glon" 2>&1 | crlf)
    [ "$r" = "glon" ] && ok "a file read under a grant, JSON decoded" || bad "file read: $r"
    "$G" $L/json.glon "$w/info.glon" > "$tmp/nogrant.txt" 2>&1; rc=$?
    [ $rc != 0 ] && grep -q 'permission' "$tmp/nogrant.txt" && ok "without a grant: io permission" || bad "no grant: exit $rc: $(crlf < "$tmp/nogrant.txt" | tail -2 | tr '\n' '|')"
fi

say "== 4 direct versus CONFIG parity"
if [ -n "$G" ]; then
    touch glon.c
    if make --no-print-directory glon MODULES=file,loop MEM_PROFILE=general > "$tmp/direct.log" 2>&1; then
        # the compile command (the line that links glon) of both builds
        cmdline() { grep -E '(^| )-o glon( |$)' "$1" | tail -1 | sed 's/[[:space:]]*$//'; }
        cc_cfg=$(cmdline "$tmp/std.log"); cc_dir=$(cmdline "$tmp/direct.log")
        [ -n "$cc_cfg" ] && [ "$cc_cfg" = "$cc_dir" ] && ok "compile-command parity: the direct and CONFIG builds run the same command" \
          || bad "compile commands differ: CONFIG '$cc_cfg' direct '$cc_dir'"
        if [ "$PLATFORM" = linux ]; then
            cmp -s "$(glon_bin)" "$tmp/glon-config" && ok "byte parity (Linux): make glon MODULES=file,loop MEM_PROFILE=general = the CONFIG build" \
              || bad "parity (Linux): the direct and CONFIG builds differ"
        else
            cmp -s "$(glon_bin)" "$tmp/glon-config" && say "  note: the binaries are byte-identical here as well (not claimed off Linux)" \
              || say "  note: the binaries differ in bytes; expected off Linux (toolchain, not configuration; RC1 claims byte parity on Linux only)"
        fi
    else
        bad "direct build: $(tail -4 "$tmp/direct.log" | tr '\n' '|')"
    fi
fi

say "== 5 make menuconfig DIST=standard BUILD=1 (plain)"
touch glon.c
make --no-print-directory menuconfig DIST=standard BUILD=1 MENUCONFIG_UI=plain MENUCONFIG_FILE="$tmp/menu.config" > "$tmp/menu.log" 2>&1; rc=$?
[ $rc = 0 ] && grep -q 'Glon Standard: BUILT.' "$tmp/menu.log" && grep -q '(record: reproducible)' "$tmp/menu.log" \
  && ok "menu: Glon Standard BUILT, manifest reproducible" || bad "menu: exit $rc: $(tail -8 "$tmp/menu.log" | tr '\n' '|')"
dirty_report "after the builds"
man2=$(sed -n 's/^manifest: \([^ ]*\).*/\1/p' "$tmp/menu.log" | tail -1)
if [ -f "$tmp/manifest-config.glon" ] && [ -n "$man2" ] && [ -f "$man2" ]; then
    # the same selection built twice: identical manifests apart from the
    # selection file's path, and off Linux the glon binary's own hash
    norm() { grep -v '^    config-file: ' "$1" | { if [ "$PLATFORM" = linux ]; then cat; else grep -v '^    output: \["glon\(\.exe\)\{0,1\}" '; fi; }; }
    norm "$tmp/manifest-config.glon" > "$tmp/m1"; norm "$man2" > "$tmp/m2"
    if cmp -s "$tmp/m1" "$tmp/m2"; then
        ok "manifest consistency: the CONFIG and menu builds of Standard record the same build$( [ "$PLATFORM" = linux ] || echo ' (binary hash excluded off Linux)')"
    else
        bad "manifest consistency: $(diff "$tmp/m1" "$tmp/m2" | head -6 | tr '\n' '|')"
    fi
else
    bad "manifest consistency: a manifest is missing"
fi

cp "$tmp"/*.log "$tmp"/v-*.txt "$LOG/" 2>/dev/null
say "GPK2_PLATFORM_SMOKE $( [ $fail = 0 ] && echo PASS || echo FAIL ) ($pass ok, $fail failed; $PLATFORM)"
[ $fail = 0 ]

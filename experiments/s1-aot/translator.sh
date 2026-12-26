# translator.sh -- for aot.sh and evaluators.sh, which read it with `.`: what translates S1 code to C.  Needs $R, the repository, and $CC1, a C compiler for
# programs that run here.  Defines translate OUT.h --evaluator IMAGE [NAME=IMAGE ...], and need_translator WORK, to be called first.
#
# It is the translator in Glon (../s1-aot-glon).  $GLON is the program that runs it: one that bootstrap.sh made, or a `glon` built with MODULES=file,loop
# MEM_PROFILE=server-https.  If GLON is not set, one is made in WORK: Glon on frozen S1, with nothing but the C compiler.  That one is slow, about 10 s for each
# translation of the evaluator, and right.  S1_AOT_TRANSLATE="python3 .../translate.py" takes another translator, for comparison.
need_translator() {
    [ -z "${S1_AOT_TRANSLATE:-}" ] || return 0
    [ -z "${GLON:-}" ] || { [ -x "$GLON" ] || { echo "GLON: there is no program $GLON" >&2; return 1; }; return 0; }
    case $(uname -s) in
    MINGW*|MSYS*|CYGWIN*) io="glon_io_file_windows.c glon_io_file_cli_windows.c" ;;
    *) io="glon_io_file_posix.c glon_io_file_cli.c -pthread" ;;
    esac
    tp=$1/translator; mkdir -p "$tp/glon-lib"
    sh "$R/scripts/glon-profile.sh" "$R/profiles/server-https.profile" "$tp/profile" > /dev/null
    for f in jupyter/prelude demo/shop/binding demo/shop/strings demo/shop/strings-ext modules/file modules/file-stream modules/loop; do cp "$R/$f.glon" "$tp/glon-lib/"; done
    (cd "$R" && $CC1 -std=gnu17 -fwrapv -w -I. -O2 -DGLON_MODULE_FILE -DGLON_MODULE_LOOP -include "$tp/profile/glon_profile.h" glon.c r0_s1_runtime.c r0_s1_session.c \
        r0_s1_show.c glon_io_file.c $io "$tp/profile/s1_profile.c" -o "$tp/glon") || return 1
    GLON=$tp/glon; export GLON
}

translate() {
    rm -f "$1"
    if [ -n "${S1_AOT_TRANSLATE:-}" ]; then $S1_AOT_TRANSLATE "$@"; else sh "$R/experiments/s1-aot-glon/translate-glon" "$@"; fi || { echo "no translation: $1" >&2; return 1; }
    named "$1" || { echo "not a whole translation: $1" >&2; rm -f "$1"; return 1; }
}

# is a translation whole?  Its name is that of its content, and it has as many blocks as it says
name_in() { sed -n '3s/^#define S1_AOT_ID "\([0-9a-f]\{16\}\)"$/\1/p' "$1"; }
sha() { if command -v sha256sum > /dev/null; then sha256sum; else shasum -a 256; fi | cut -c1-"$1"; }
named() {
    [ -s "$1" ] && nm=$(name_in "$1") && [ -n "$nm" ] && [ "$(sed '3s/"[0-9a-f]*"$/""/' "$1" | sha 16)" = "$nm" ] || return 1
    bl=$(sed -n '4s/.* BLOCKS = \([0-9]*\),.*/\1/p' "$1"); [ "${bl:-0}" -gt 0 ] && [ "$(grep -c '^case [0-9]*: BEGIN(' "$1")" = "$bl" ]
}

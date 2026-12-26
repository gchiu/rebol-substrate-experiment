#!/bin/sh
# windows-kit.sh FAST OUT -- everything windows.py needs on a Windows machine, made here: OUT/kit with bin (programs for Windows), repo and kept; OUT/linux has the
# same programs for this machine, which say what is to be expected.  FAST: made by FAST=1 build.sh.  ZIG: a compiler for x86_64-windows-gnu
set -eu
F=$(cd "$1" && pwd); mkdir -p "$2"; O=$(cd "$2" && pwd); H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../.." && pwd); A=experiments/s1-aot; P=$F/profile; cd "$R"
python3 "$H/measure.py" "$F" "$O/native" 1 nasch > "$O/speed.txt"             # nasch.h: native blocks for the traffic simulation
python3 "$H/modules/native.py" "$F" "$O/module" > /dev/null                    # native.h: and for a module
SRC="glon.c r0_s1_runtime.c r0_s1_session.c r0_s1_show.c"; FROZEN="-DS1_FROZEN_SOURCE=\"$P/s1_profile.c\""
make_all() { # bin, extension, files of the file module, options, compiler
    B=$1; E=$2; IO=$3; MORE=$4; shift 4; mkdir -p "$B/run"; cp -r "$F/glon-lib" "$B/"; cp -r "$F/run/glon-lib" "$B/run/"
    C="$* -std=gnu17 -fwrapv -w -I. -O2 -DGLON_MODULE_LOOP -include $P/glon_profile.h"
    $C -DGLON_MODULE_FILE $SRC $IO $FROZEN experiments/s1-fast/s1_fast.c $MORE -o "$B/glon$E" &
    $C $SRC $FROZEN experiments/s1-fast/s1_fast.c $MORE -o "$B/run/fast$E" &
    $C $SRC "$P/s1_profile.c" $MORE -o "$B/run/frozen$E" & wait
    $C $SRC $FROZEN "-DS1_AOT_BLOCKS=\"$O/native/nasch.h\"" $A/s1_aot.c $MORE -o "$B/run/native$E" &
    $C $SRC $FROZEN "-DS1_AOT_BLOCKS=\"$O/module/native.h\"" $A/s1_aot.c $MORE -o "$B/run/module-native$E" & wait
    cp "$B/run/fast$E" "$B/run/glon$E"; rm -f "$B"/*.pdb "$B"/run/*.pdb
    for f in glon run/fast run/frozen run/native run/module-native; do [ -s "$B/$f$E" ] || { echo "$f$E was not made"; exit 1; }; done
}
make_all "$O/linux" "" "glon_io_file.c glon_io_file_posix.c glon_io_file_cli.c" -pthread ${CC:-cc}
make_all "$O/kit/bin" .exe "glon_io_file.c glon_io_file_windows.c glon_io_file_cli_windows.c" "-lshell32" $ZIG
python3 -c "import sys; sys.path.insert(0, '$H'); import latency; latency.build('$F', '$O/kit/bin/timing.new', ('$ZIG',), '.exe')"    # and three that can tell the time, for modules/steps.py
mv "$O/kit/bin/timing.new" "$O/kit/bin/timing"; rm -f "$O"/kit/bin/timing/*/*.pdb
K=$O/kit/repo; mkdir -p "$K/experiments" "$K/demo/shop/demos" "$K/modules" "$O/kit/kept/sums"
git archive HEAD experiments/glon-to-masm experiments/s1-aot-glon/cells.glon demo/shop/demos/nasch.glon modules | tar x -C "$K"; rm -rf "$K/experiments/glon-to-masm/lean"

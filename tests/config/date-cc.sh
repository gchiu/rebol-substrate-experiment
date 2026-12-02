#!/bin/sh
# tests/config/date-cc.sh -- compiler wrapper for tests/config/date_test.sh.
#   GPK2_FAKE_DATE=Mmm_dd_yyyy (_ for space), GPK2_FAKE_TIME=hh:mm:ss: force
#     __DATE__, __TIME__ and __TIMESTAMP__ in every compile, as if built then
#   GPK2_DROP_BUILD_DATE=1: drop -DBUILD_DATE=... (the build before the pin)
#   GPK2_REAL_CC: the compiler (default cc)
real=${GPK2_REAL_CC:-cc}
for a; do
    shift
    case $a in -DBUILD_DATE=*) [ "${GPK2_DROP_BUILD_DATE:-0}" = 1 ] && continue ;; esac
    set -- "$@" "$a"
done
if [ -n "${GPK2_FAKE_DATE:-}" ]; then
    d=$(printf '%s' "$GPK2_FAKE_DATE" | tr _ ' '); t=${GPK2_FAKE_TIME:-00:00:00}
    set -- "-D__DATE__=\"$d\"" "-D__TIME__=\"$t\"" "-D__TIMESTAMP__=\"Mon $d $t\"" "$@"
fi
exec "$real" "$@"

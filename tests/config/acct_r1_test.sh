#!/bin/sh
# tests/config/acct_r1_test.sh -- ACCT-R R1: the sec and sqlite capabilities
# (ported from Glon Worlds W5.10) as independently selectable GPK-2 options.
#   1 existing builds are byte-identical to the base commit (-O2, no -g;
#     the candidate carries the base commit's CivetWeb date stamp)
#   2 the validator: each needs loop, neither needs the other or file; Linux
#     only; a missing development package is reported with its fix; no
#     preset selects either
#   3 builds: sec alone, sqlite alone, both with file/http/task (general);
#     each stages only its own library; C unit tests; the Worlds acceptance
#     programs; the database grant and path confinement
#   4 a CONFIG build: same bytes as the direct build, the manifest records
#     openssl3 and sqlite3 and sec/sqlite as lib-on-demand, a second build
#     gives the same manifest
#   5 MEASURE: binary and shared-library cost (Linux)
# ACCT_R1_BASE (default 1ca79327, the worker-stall fix this work is based on)
# is the commit the existing builds are compared with; ACCT_R1_HTTP_BASE
# (default a1711506, WF-5 follow-up --http-static-public; before it 825576a4, GLON-WEB-FOUNDATION-01 WF-5 --http-static-cache: reviewed
# at -O2 against 683d9a08, only glon_http_run, main, the http state and the
# CivetWeb functions that inline send_static_cache_header changed, plus the
# new mg_glon_static_revalidate; .text +448 bytes in MODULES=http server;
# before it 0c5db27b, GLON-WEB-FOUNDATION-01 WF-2 and its follow-up: glon_http.c's functions, its
# state and main only, .text +7,358 bytes at -O2 in MODULES=http server,
# reviewed against 6ad61d09; before it 0c7f0efe,
# GL-RUNTIME-REQUEST-ISOLATION; before that 73d43bae, ACCT-R
# R3 --http-root, and df73bbf3, R2 --http-bridge: each changed the http builds
# on purpose, only glon_http.c's functions, its state and main, reviewed at -O2
# against the commit before; 0c7f0efe changed only http_serve, .text +240
# bytes in the http,loop general build)
# is the base for the builds with http.  ACCT_R1_HTTP_REF (default 0c7f0efe,
# the last http runtime before the web foundation) is kept as a historical
# performance reference: section 5 reports the http,loop general and
# http server builds' size against it (informational, never a failure).
# Linux only.
set -u
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d "${TMPDIR:-/tmp}/acct-r1.XXXXXX")
BASE=${ACCT_R1_BASE:-1ca79327}
HTTP_BASE=${ACCT_R1_HTTP_BASE:-a1711506}
HTTP_REF=${ACCT_R1_HTTP_REF:-0c7f0efe}
O2="-std=c17 -fwrapv -O2"
pass=0; fail=0
ok()   { pass=$((pass + 1)); echo "  ok: $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL: $1"; }
note() { echo "  $1"; }
chk()  { sh scripts/glon-config.sh check --no-host-checks --format=kv "$@" 2>&1; }

echo "== 1 existing builds unchanged (base $BASE, with http $HTTP_BASE; -O2, no -g)"
wt=$tmp/base
if git worktree add --detach "$wt" "$BASE" > "$tmp/wt.log" 2>&1 &&
   git worktree add --detach "$wt-http" "$HTTP_BASE" >> "$tmp/wt.log" 2>&1; then
    for combo in ":constrained" "file:constrained" "file,http:constrained" "file,loop:general" \
                 "http,loop:general" "file,http,task,loop:server-https" "task:desktop-1m" "loop:large"; do
        m=${combo%%:*} p=${combo#*:}
        case ",$m," in *,http,*) bw="$wt-http"; br=$HTTP_BASE ;; *) bw=$wt; br=$BASE ;; esac
        # CivetWeb's BUILD_DATE is the commit's UTC date (Makefile): the base
        # is built as it always is, the candidate with the base commit's own
        # date, so every byte is compared and only that stamp is normalised
        bd=$(TZ=UTC0 git log -1 --format=%cd --date=format-local:'%b %e %Y' "$br")
        (cd "$bw" && make --no-print-directory glon MODULES="$m" MEM_PROFILE="$p" CFLAGS="$O2" > "$tmp/b.log" 2>&1) || bad "base build $combo"
        make --no-print-directory glon MODULES="$m" MEM_PROFILE="$p" CFLAGS="$O2" CIVETWEB_BUILD_DATE="$bd" > "$tmp/c.log" 2>&1 || bad "build $combo: $(tail -3 "$tmp/c.log")"
        hb=$(sha256sum "$bw/glon" | cut -c1-16); hc=$(sha256sum glon | cut -c1-16)
        [ "$hb" = "$hc" ] && ok "MODULES='$m' MEM_PROFILE=$p: byte-identical to $br ($hc)" || bad "MODULES='$m' $p: $hb at $br, $hc now"
    done
    # the cost of sec+sqlite over the same build without them (-O2)
    make --no-print-directory glon MODULES=file,http,task,loop MEM_PROFILE=general CFLAGS="$O2" > "$tmp/c.log" 2>&1 && cp glon "$tmp/glon-without"
    make --no-print-directory glon MODULES=file,http,task,loop,sec,sqlite MEM_PROFILE=general CFLAGS="$O2" > "$tmp/c.log" 2>&1 && cp glon "$tmp/glon-with" \
      || bad "build with sec,sqlite at -O2: $(tail -3 "$tmp/c.log")"
    # historical performance reference (section 5)
    if git worktree add --detach "$wt-ref" "$HTTP_REF" >> "$tmp/wt.log" 2>&1; then
        for combo in "http,loop:general" "http:server"; do
            m=${combo%%:*} p=${combo#*:}; tag=$(echo "$m-$p" | tr ',' '_')
            (cd "$wt-ref" && make --no-print-directory glon MODULES="$m" MEM_PROFILE="$p" CFLAGS="$O2" > "$tmp/r.log" 2>&1) && cp "$wt-ref/glon" "$tmp/ref-$tag"
            make --no-print-directory glon MODULES="$m" MEM_PROFILE="$p" CFLAGS="$O2" > "$tmp/c.log" 2>&1 && cp glon "$tmp/cur-$tag"
        done
        git worktree remove --force "$wt-ref" > /dev/null 2>&1
    else
        note "historical reference $HTTP_REF not available: $(tail -1 "$tmp/wt.log")"
    fi
    git worktree remove --force "$wt" > /dev/null 2>&1
    git worktree remove --force "$wt-http" > /dev/null 2>&1
else
    bad "cannot check out $BASE / $HTTP_BASE: $(tail -2 "$tmp/wt.log")"
fi

echo "== 2 the validator"
for c in sec sqlite; do
    out=$(chk --capabilities $c --profile general)
    echo "$out" | grep -q "rule=requires option=$c missing=loop" && ok "$c without loop: refused (requires loop)" || bad "$c without loop: $(echo "$out" | grep -E '^(RESULT|ERROR)' | tr '\n' ' ')"
    out=$(chk --capabilities $c,loop --profile general --platform linux)
    echo "$out" | grep -q '^RESULT=ok' && ok "$c,loop on linux: valid (neither file nor the other capability needed)" || bad "$c,loop linux: $(echo "$out" | grep -E '^(RESULT|ERROR)' | tr '\n' ' ')"
    for pl in macos windows; do
        out=$(chk --capabilities $c,loop --profile general --platform $pl)
        echo "$out" | grep -q "rule=platform option=$c platform=$pl" && ok "$c on $pl: refused (Linux only)" || bad "$c on $pl: $(echo "$out" | grep -E '^(RESULT|ERROR)' | tr '\n' ' ')"
    done
done
out=$(SQLITE_LIBS=-lglon_no_such_sqlite sh scripts/glon-config.sh check --capabilities sqlite,loop --profile general 2>&1)
echo "$out" | grep -q 'not found (needed by: sqlite' && echo "$out" | grep -q 'libsqlite3-dev' \
  && ok "a missing libsqlite3 is reported with its package (libsqlite3-dev)" || bad "missing sqlite3: $(echo "$out" | head -3 | tr '\n' ' ')"
mkdir -p "$tmp/old-ssl/openssl"; printf '#define OPENSSL_VERSION_MAJOR 1\n' > "$tmp/old-ssl/openssl/opensslv.h"
out=$(OPENSSL_CFLAGS="-I$tmp/old-ssl" sh scripts/glon-config.sh check --capabilities sec,loop --profile general 2>&1)
echo "$out" | grep -q 'not found (needed by: sec' && echo "$out" | grep -q 'libssl-dev' \
  && ok "a missing OpenSSL 3 (only 1.x headers) is reported for sec with its package" || bad "missing OpenSSL 3: $(echo "$out" | head -3 | tr '\n' ' ')"
grep -l -E 'CAPABILITIES=.*\b(sec|sqlite)\b' config/presets/*.config 2>/dev/null | grep -q . && bad "a preset selects sec or sqlite" || ok "no preset selects sec or sqlite (presets unchanged)"

echo "== 3 builds, unit tests, acceptance, grants"
make --no-print-directory sec-test > "$tmp/u.log" 2>&1 && ok "sec C unit tests: $(tail -1 "$tmp/u.log")" || bad "sec-test: $(tail -3 "$tmp/u.log")"
make --no-print-directory sqlite-test > "$tmp/u.log" 2>&1 && ok "sqlite C unit tests: $(tail -1 "$tmp/u.log")" || bad "sqlite-test: $(tail -3 "$tmp/u.log")"
for combo in "sec,loop:server-https:sec" "sqlite,loop:server-https:sqlite" "file,http,task,loop,sec,sqlite:general:sec sqlite"; do
    m=${combo%%:*}; rest=${combo#*:}; p=${rest%%:*}; libs=${rest#*:}
    if ! make --no-print-directory glon MODULES="$m" MEM_PROFILE="$p" > "$tmp/b.log" 2>&1; then bad "build $m ($p): $(tail -3 "$tmp/b.log")"; continue; fi
    outs=$(make -s --no-print-directory glon-outputs MODULES="$m" MEM_PROFILE="$p")
    staged=ok; for l in sec sqlite; do
        case " $libs " in *" $l "*) want=1 ;; *) want=0 ;; esac
        case " $outs " in *"glon-lib/$l.glon"*) have=1 ;; *) have=0 ;; esac
        [ $want = $have ] || staged="$l staged=$have"
    done
    [ $staged = ok ] && ok "MODULES=$m ($p): builds; stages exactly: $libs" || bad "MODULES=$m staging: $staged"
    case " $libs " in *" sec "*)
        python3 tests/security-g3c/acceptance.py --glon ./glon > "$tmp/a.log" 2>&1 && ok "  sec acceptance (W5.10): $(grep -c PASS "$tmp/a.log") PASS lines" || bad "  sec acceptance: $(tail -3 "$tmp/a.log" | tr '\n' ' ')" ;; esac
    case " $libs " in *" sqlite "*)
        python3 tests/sqlite-g3d/acceptance.py --glon ./glon > "$tmp/a.log" 2>&1 && ok "  sqlite acceptance (W5.10): $(tail -1 "$tmp/a.log")" || bad "  sqlite acceptance: $(tail -3 "$tmp/a.log" | tr '\n' ' ')"
        g=$tmp/grant; mkdir -p "$g/root"
        cat > "$g/p.glon" <<'EOF'
[
sqlite/open "t.db" func [db] [ s/print "OPEN_OK" sqlite/close db func [c] [ s/print "CLOSED" ] func [e] [ s/print "CLOSE_FAIL" ] ] func [e] [ s/print "OPEN_DENIED" ]
sqlite/open "../escape.db" func [db] [ s/print "ESCAPE_OPENED" ] func [e] [ s/print "ESCAPE_DENIED" ]
]
EOF
        r0=$(./glon --host-bridge native --io-root "$g/root" "$g/p.glon" 2>&1 | tr '\n' ' ')
        r1=$(./glon --host-bridge native --io-root "$g/root" --allow-file-read "$g/p.glon" 2>&1 | tr '\n' ' ')
        r2=$(./glon --host-bridge native --io-root "$g/root" --allow-file-read --allow-file-write "$g/p.glon" 2>&1 | tr '\n' ' ')
        case "$r0|$r1" in *OPEN_OK*) bad "  a database opened without the write grant: $r0 | $r1" ;; *) ok "  no grant / read only: database refused" ;; esac
        case "$r2" in *OPEN_OK*CLOSED*) ok "  read+write grant: opened and closed under --io-root" ;; *) bad "  granted open: $r2" ;; esac
        case "$r0$r1$r2" in *ESCAPE_OPENED*) bad "  ../escape.db opened" ;; *) ok "  a path outside --io-root is always refused" ;; esac
        [ ! -e "$g/escape.db" ] && ok "  nothing was created outside --io-root" || bad "  escape.db exists" ;; esac
done

echo "== 4 CONFIG build: parity and manifest"
C=$tmp/r1.config
printf 'TARGET=native-cli\nPROFILE=general\nCAPABILITIES=file http task loop sec sqlite\n' > "$C"
touch glon.c
make --no-print-directory glon MODULES=file,http,task,loop,sec,sqlite MEM_PROFILE=general > "$tmp/d.log" 2>&1 || bad "direct build"
hd=$(sha256sum glon | cut -c1-16)
touch glon.c
if make --no-print-directory CONFIG="$C" config-build > "$tmp/c1.log" 2>&1; then
    hc=$(sha256sum glon | cut -c1-16)
    [ "$hd" = "$hc" ] && ok "direct and CONFIG builds give the same glon ($hc)" || bad "parity: direct $hd, CONFIG $hc"
    m=$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/c1.log" | tail -1); cp "$m" "$tmp/m1.glon"
    for d in openssl3 sqlite3; do
        grep -q "dep: \[\"$d\" \"" "$tmp/m1.glon" && ok "the manifest records $(grep "dep: \[\"$d\"" "$tmp/m1.glon" | sed 's/^ *//')" || bad "no $d in the manifest"
    done
    for l in sec sqlite; do grep -q "output: \[\"glon-lib/$l.glon\"" "$tmp/m1.glon" && ok "the manifest hashes glon-lib/$l.glon" || bad "glon-lib/$l.glon not in the manifest"; done
    grep -q '^    lib-on-demand: "sec sqlite"$' "$tmp/m1.glon" && ok "the manifest records sec and sqlite as loaded on demand" || bad "lib-on-demand: $(grep 'lib-on-demand' "$tmp/m1.glon")"
    touch glon.c
    make --no-print-directory CONFIG="$C" config-build > "$tmp/c2.log" 2>&1 \
      && cmp -s "$tmp/m1.glon" "$(sed -n 's/^manifest: \([^ ]*\) .*/\1/p' "$tmp/c2.log" | tail -1)" \
      && ok "a second CONFIG build gives an identical manifest" || bad "manifest not reproducible"
else
    bad "CONFIG build: $(grep -E 'error' "$tmp/c1.log" | head -3 | tr '\n' ' ')"
fi

echo "== 5 MEASURE"
if [ -f "$tmp/glon-with" ] && [ -f "$tmp/glon-without" ]; then
    tn=$(size -A "$tmp/glon-without" | awk '$1 == ".text" { print $2 }'); tw=$(size -A "$tmp/glon-with" | awk '$1 == ".text" { print $2 }')
    fn=$(stat -c %s "$tmp/glon-without"); fw=$(stat -c %s "$tmp/glon-with")
    note "MEASURE binary (-O2, general, file+http+task+loop -> +sec+sqlite): .text $tn -> $tw (+$((tw - tn)) bytes); file $fn -> $fw (+$((fw - fn)) bytes)"
    ldd "$tmp/glon-without" | awk '{ print $1 }' | sort > "$tmp/l0"; ldd "$tmp/glon-with" | awk '{ print $1 }' | sort > "$tmp/l1"
    note "MEASURE shared libraries: $(wc -l < "$tmp/l0") -> $(wc -l < "$tmp/l1"); new: $(comm -13 "$tmp/l0" "$tmp/l1" | tr '\n' ' ')"
    ldd "$tmp/glon-with" | grep -q libsqlite3 && ok "glon links the system's shared libsqlite3 (not bundled)" || bad "no libsqlite3 in ldd"
fi
for tag in http_loop-general http-server; do
    if [ -f "$tmp/ref-$tag" ] && [ -f "$tmp/cur-$tag" ]; then
        tr=$(size -A "$tmp/ref-$tag" | awk '$1 == ".text" { print $2 }'); tc=$(size -A "$tmp/cur-$tag" | awk '$1 == ".text" { print $2 }')
        note "MEASURE http reference ($tag, -O2): .text $tr at $HTTP_REF -> $tc now ($((tc - tr)) bytes)"
    fi
done
note "MEASURE library costs (catalogue): sec loader $(awk -F= '$1=="COST_LOADER"{print $2}' config/libraries/sec.library), sqlite loader $(awk -F= '$1=="COST_LOADER"{print $2}' config/libraries/sqlite.library) cells; code 0 each"

echo "ACCT_R1 $([ $fail = 0 ] && echo PASS || echo FAIL) ($pass ok, $fail failed)"
[ $fail = 0 ]

#!/bin/sh
# Run the SRS7 independent acceptance suite end to end (about 2 hours).
#
# Required environment: GLA_HOST GLA_PORT GLA_SITE_USER GLA_SITE_PASS
#                       GLA_TEACHER_USER GLA_TEACHER_PASS
# Optional: WORK (results directory; default: a new mktemp -d),
#           GLA_PREFIX (account-name prefix; default: g + 4 random hex digits),
#           LATENCY_MS (added browser latency; default 1500),
#           SKIP_GROWTH=1 (skip the 2k/5k growth runs, about 25 minutes).
#
# Every account is created here with a random password stored only in
# $WORK/accounts.json. Exit status is 0 only if every check and reconciliation passed.
set -u
: "${GLA_HOST:?}" "${GLA_PORT:?}" "${GLA_SITE_USER:?}" "${GLA_SITE_PASS:?}" "${GLA_TEACHER_USER:?}" "${GLA_TEACHER_PASS:?}"
cd "$(dirname "$0")"
WORK=${WORK:-$(mktemp -d)}
GLA_PREFIX=${GLA_PREFIX:-g$(python3 -c 'import secrets; print(secrets.token_hex(2))')}
LAT=${LATENCY_MS:-1500}
export GLA_PREFIX
P=$GLA_PREFIX
echo "WORK=$WORK  prefix=$P"
python3 -c "import sys; sys.path.insert(0,'../lib'); import gl; gl.new_accounts('$WORK',['a','b','c','d','x','y','v1','v2','h','k','e1','r1'],'$P')" || exit 2
C1=fsi-01-day-01,fsi-01-day-02,fsi-01-day-03,fsi-01-day-04,fsi-01-day-05,fsi-01-day-06
ALL=$C1,fsi-02-day-01,fsi-02-day-02,fsi-02-day-03,fsi-02-day-04,fsi-02-day-05,fsi-02-day-06

# 1. Concurrent browser students (about 12 minutes) beside scripted and hostile load.
python3 -I load.py "$WORK" victim "${P}v1" 900 > "$WORK/o-v1.txt" 2>&1 &
python3 -I load.py "$WORK" victim "${P}v2" 900 > "$WORK/o-v2.txt" 2>&1 &
python3 -I load.py "$WORK" hostile "${P}h" 900 > "$WORK/o-h.txt" 2>&1 &
python3 student.py "$WORK" "${P}a" desktop "$C1" 220 101 --latency "$LAT" > "$WORK/o-a.txt" 2>&1 &
python3 student.py "$WORK" "${P}b" phone "$C1" 220 102 --latency "$LAT" > "$WORK/o-b.txt" 2>&1 &
python3 student.py "$WORK" "${P}c" desktop fsi-01-day-01,fsi-01-day-02,fsi-02-day-01 220 103 --latency "$LAT" > "$WORK/o-c.txt" 2>&1 &
python3 student.py "$WORK" "${P}d" phone "$C1" 220 104 > "$WORK/o-d.txt" 2>&1 &
python3 student.py "$WORK" "${P}x" desktop fsi-01-day-01,fsi-01-day-02,fsi-01-day-03 90 111 --latency "$LAT" > "$WORK/o-x1.txt" 2>&1 &
python3 student.py "$WORK" "${P}x" phone "" 90 112 --latency "$LAT" --start-delay 200 > "$WORK/o-x2.txt" 2>&1 &
python3 student.py "$WORK" "${P}x" desktop "" 90 113 --start-delay 215 > "$WORK/o-x3.txt" 2>&1 &
python3 student.py "$WORK" "${P}y" desktop fsi-01-day-01,fsi-01-day-03,fsi-01-day-05 60 121 --latency "$LAT" > "$WORK/o-y1.txt" 2>&1 &
python3 student.py "$WORK" "${P}y" phone fsi-01-day-03,fsi-01-day-01,fsi-01-day-06 60 122 --latency "$LAT" > "$WORK/o-y2.txt" 2>&1 &
python3 student.py "$WORK" "${P}k" desktop "$ALL" 0 131 > "$WORK/o-k.txt" 2>&1 &
wait

# 2. Extended synchronisation scenarios (about 30 minutes).
python3 sync.py "$WORK" stale three clocks lostack legacy offline slide > "$WORK/o-sync.txt" 2>&1

# 3. SQLite error paths with a login canary; authentication and isolation (about 10 minutes).
python3 -I load.py "$WORK" errorpath "${P}e1" 1000 > "$WORK/o-errorpath.txt" 2>&1
python3 isolation.py "$WORK" > "$WORK/o-isolation.txt" 2>&1

# 4. Bounded authentication bursts beside a legitimate student (about 6 minutes).
for kk in "plain1k 8" "pct1k 8" "pct1k 24" "big12k 24" "rotate 8"; do
    set -- $kk; python3 -I authburst.py "$WORK" "${P}r1" "$2" 60 "$1" >> "$WORK/o-authburst.txt" 2>&1
done

# 5. Long-term growth (about 25 minutes), using the item keys of the account that completed every lesson.
if [ "${SKIP_GROWTH:-0}" != 1 ]; then
    python3 -c "import sys; sys.path.insert(0,'../lib'); import gl; gl.new_accounts('$WORK',['p2k','p5k'],'$P')"
    python3 growth.py "$WORK" "${P}p2k" 2000 11 "${P}k" --latency "$LAT" > "$WORK/o-growth2k.txt" 2>&1
    python3 growth.py "$WORK" "${P}p5k" 5000 12 "${P}k" --latency "$LAT" > "$WORK/o-growth5k.txt" 2>&1
fi

# 6. Verdicts.
python3 reconcile.py "$WORK" > "$WORK/o-reconcile.txt" 2>&1; rc=$?
grep -h -E "^(PASS|FAIL)" "$WORK/o-sync.txt" "$WORK/o-reconcile.txt" | cut -c1-200
grep -h -E "^isolation|canaries" "$WORK/o-isolation.txt" "$WORK/o-errorpath.txt"
cat "$WORK/o-authburst.txt"
fail=0
grep -q "^FAIL" "$WORK/o-sync.txt" && fail=1
grep -q "RECONCILE PASS" "$WORK/o-reconcile.txt" || fail=1
grep -q "CANARY FAILED" "$WORK/o-errorpath.txt" && fail=1
grep -q -E "^isolation ([0-9]+) / \1$" "$WORK/o-isolation.txt" || fail=1
echo "results in $WORK"
[ "$fail" = 0 ] && [ "$rc" = 0 ] && echo "SRS7 ACCEPTANCE: PASS" && exit 0
echo "SRS7 ACCEPTANCE: FAIL"; exit 1

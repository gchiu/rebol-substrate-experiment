#!/bin/sh
# SRS8 independent probes, run after the unchanged baseline ../srs7/run_all.sh
# (about 75 minutes; about 85 with the crash reproducer).
#
# Required environment: GLA_HOST GLA_PORT GLA_SITE_USER GLA_SITE_PASS
#                       GLA_TEACHER_USER GLA_TEACHER_PASS
# Optional: WORK (results directory; default: a new mktemp -d),
#           GLA_PREFIX (account-name prefix; default: q + 4 random hex digits),
#           LATENCY_MS (added browser latency; default 1500),
#           GLA_ALLOW_SERVER_CRASH=1  also run the P1 reproducer, which STOPS THE
#                                     SERVER FOR EVERY STUDENT (staging only).
#
# Every account is created here with a random password stored only in
# $WORK/accounts.json. Exit status is 0 only if every probe passed.
set -u
: "${GLA_HOST:?}" "${GLA_PORT:?}" "${GLA_SITE_USER:?}" "${GLA_SITE_PASS:?}" "${GLA_TEACHER_USER:?}" "${GLA_TEACHER_PASS:?}"
cd "$(dirname "$0")"
WORK=${WORK:-$(mktemp -d)}
mkdir -p "$WORK" && WORK=$(cd "$WORK" && pwd)   # absolute: later steps run from ../srs7
GLA_PREFIX=${GLA_PREFIX:-q$(python3 -c 'import secrets; print(secrets.token_hex(2))')}
LAT=${LATENCY_MS:-1500}
KEYS=data/item-keys-712.json
export GLA_PREFIX
P=$GLA_PREFIX
echo "WORK=$WORK  prefix=$P"
python3 -c "import sys; sys.path.insert(0,'../lib'); import gl; gl.new_accounts('$WORK',['ks','n5k','n10k','l2k','ovr','pg'],'$P')" || exit 2
fail=0

# 1. Browser scheduler: call budget, interval cap, hostile states (1 minute).
python3 scheduler_probe.py 12000 > "$WORK/o-scheduler.txt" 2>&1 || fail=1

# 2. Long-term growth with SRS8-format ids: 5,000 and 10,000 reviews (about 35 minutes).
python3 growth_s8ids.py "$WORK" "${P}n5k" 5000 12 "${P}ks" --latency "$LAT" --keyfile "$KEYS" > "$WORK/o-n5k.txt" 2>&1
python3 growth_s8ids.py "$WORK" "${P}n10k" 10000 13 "${P}ks" --latency "$LAT" --keyfile "$KEYS" > "$WORK/o-n10k.txt" 2>&1
(cd ../srs7 && python3 reconcile.py "$WORK" "${P}n5k" "${P}n10k") > "$WORK/o-reconcile-n.txt" 2>&1 || fail=1

# 3. P2: legacy (pre-SRS8) ids seeded by the unchanged baseline growth run, then the duplicate count (about 15 minutes).
(cd ../srs7 && python3 growth.py "$WORK" "${P}l2k" 2000 11 "${P}ks" --latency "$LAT" --keyfile "../srs8/$KEYS") > "$WORK/o-l2k.txt" 2>&1
python3 legacy_duplicates.py "$WORK" "${P}l2k" > "$WORK/o-legacy.txt" 2>&1 || fail=1

# 4. SRS7 B3: one long-keyed item must not block later saves (about 5 minutes).
LK=$(python3 -I -c "import json,sys; k=json.load(open(sys.argv[1])); print(max(k,key=lambda x:len(x.encode())))" "$KEYS")
(cd ../srs7 && python3 oversize_row.py "$WORK" "${P}ovr" "$LK" && python3 reconcile.py "$WORK" "${P}ovr") > "$WORK/o-ovr.txt" 2>&1 || fail=1

# 5. P1 (opt-in): grow one history row through the server union, then re-sync it.
if [ "${GLA_ALLOW_SERVER_CRASH:-0}" = 1 ]; then
    python3 oversized_history.py "$WORK" "${P}pg" grow 12 > "$WORK/o-p1.txt" 2>&1
    sleep 10
    python3 oversized_history.py "$WORK" "${P}pg" resync >> "$WORK/o-p1.txt" 2>&1
    grep -q -E "RESULT P1 (REPRODUCED|RECURS)" "$WORK/o-p1.txt" && fail=1
    echo "P1 ran: quarantine ${P}pg on the host (vps/quarantine.py) before anyone else syncs it."
fi

# 6. Per-client login limit and header spoofing.  LAST: locks this client address out of logins for up to 5 minutes.
python3 login_rate.py "$WORK" "${P}r" > "$WORK/o-loginrate.txt" 2>&1
grep -q "spoofing does not bypass" "$WORK/o-loginrate.txt" || fail=1

grep -h "RESULT\|^PASS\|^FAIL" "$WORK"/o-*.txt | cut -c1-200
echo "results in $WORK"
[ "$fail" = 0 ] && echo "SRS8 PROBES: PASS" && exit 0
echo "SRS8 PROBES: FAIL"; exit 1

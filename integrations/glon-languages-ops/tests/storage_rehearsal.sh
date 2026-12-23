#!/usr/bin/env bash
# GL-LANG-OPS-JAN27 rehearse migrate_storage.sh (migrate, then rollback) on an
# isolated, production-shaped copy while a synthetic student keeps saving.
#
#   storage_rehearsal.sh WORKDIR BASEPORT
#
# Builds WORKDIR/var-tmp/{stage,runtime}, a copy of the TLS dir, and two real
# (runtime, non-persistent) user units mirroring the production ones in
# $XDG_RUNTIME_DIR/systemd/user. The edge stands in for the root Caddy.
# Checks: every save acknowledged with HTTP 200 is present after migration and
# after rollback; downtime measured by the migration and by the client.
set -euo pipefail
W=$1 BASE=$2
OPS=$(cd "$(dirname "$0")/.." && pwd)
LIVE=/var/tmp/glon-card-accounts-stage
mkdir -p "$W"; W=$(cd "$W" && pwd)
TAG=migreh-$(echo -n "$W" | sha256sum | cut -c1-6)
UD=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/systemd/user
APP_UNIT=glon-$TAG-app.service CADDY_UNIT=glon-$TAG-caddy.service EDGE_UNIT=glon-$TAG-edge

# 1. a replica (database copied from live), reshaped to the production layout
"$OPS/replica/setup_replica.sh" "$W/rep" --db copy --base "$BASE" >/dev/null
. "$W/rep/replica.env"
S="$W/var-tmp/stage" RT="$W/var-tmp/runtime"
mkdir -p "$S/private-card-accounts" "$S/caddy-data" "$S/edge" "$RT"
cp -a "$W/rep/rt/." "$RT/"
cp "$W/rep/app.glon" "$S/app9457.glon"
cp -al "$LIVE/web" "$S/web"
cp -a "$W/rep/io/accounts.db" "$S/private-card-accounts/"
cp -a "$W/rep/caddy-acc/data" "$S/caddy-data/data"; mkdir -p "$S/caddy-data/config"
sed "s#$W/rep/logs/acc-access.log#$S/access.log#; s#$W/rep/logs/learn-access.log#$S/learn-access.log#" "$W/rep/caddy-acc/Caddyfile" > "$S/Caddyfile"
echo "rehearsal" > "$S/LAST-DEPLOY-MODE"
cp -a /home/graham/repos/glon-acct-r/tests/https-g1/.cert "$W/var-tmp/cert"
mkdir -p "$UD"
cat > "$UD/$APP_UNIT" <<EOF
[Unit]
Description=storage rehearsal app ($TAG)
[Service]
Type=simple
WorkingDirectory=$S
ExecStart=$RT/glon-o2 --http-bridge --host-bridge native --http-cert $W/var-tmp/cert/server.pem --http-bind 127.0.0.1 --http-max-body 12288 --http-root $S/web --io-root $S/private-card-accounts --allow-file-read --allow-file-write $RT/web.glon $S/app9457.glon
Restart=on-failure
RestartSec=2s
MemoryMax=300M
CPUWeight=40
StandardOutput=append:$S/server.log
StandardError=append:$S/server.log
EOF
cat > "$UD/$CADDY_UNIT" <<EOF
[Unit]
Description=storage rehearsal accounts Caddy ($TAG)
[Service]
Type=simple
Environment=XDG_DATA_HOME=$S/caddy-data/data
Environment=XDG_CONFIG_HOME=$S/caddy-data/config
ExecStart=$HOME/.local/bin/caddy run --config $S/Caddyfile --adapter caddyfile
Restart=on-failure
RestartSec=2s
MemoryMax=200M
CPUWeight=40
StandardOutput=append:$S/caddy.log
StandardError=append:$S/caddy.log
EOF
systemctl --user daemon-reload
systemctl --user start "$APP_UNIT" "$CADDY_UNIT"
systemd-run --user --unit "$EDGE_UNIT" --collect -p MemoryMax=200M -p CPUWeight=40 \
  -E XDG_DATA_HOME="$W/rep/caddy-edge/data" -E XDG_CONFIG_HOME="$W/rep/caddy-edge/config" \
  "$HOME/.local/bin/caddy" run --config "$W/rep/caddy-edge/Caddyfile" --adapter caddyfile >/dev/null
cat > "$W/rehearsal.conf" <<EOF
OLD_STAGE=$S
OLD_RUNTIME=$RT
CERT_DIR=$W/var-tmp/cert
NEW=$W/home/glon-languages-prod
UNIT_DIR=$UD
APP_UNIT=$APP_UNIT
CADDY_UNIT=$CADDY_UNIT
CHECK_URL=https://learn.tungjung.nz:$P_EDGE/api/session
CHECK_RESOLVE=learn.tungjung.nz:$P_EDGE:127.0.0.1
INCLUDE_BACKUPS=0
EOF
for i in $(seq 1 40); do
  [ "$(curl -sk -o /dev/null -w '%{http_code}' --resolve "learn.tungjung.nz:$P_EDGE:127.0.0.1" "https://learn.tungjung.nz:$P_EDGE/api/session")" = 200 ] && break; sleep 0.5
done

# 2. a synthetic student saving continuously (retrying like the student client)
export GLC_CONNECT=127.0.0.1:$P_EDGE GLC_TEACHER_PASS_FILE=$W/rep/private/teacher.pass
cat > "$W/writer.py" <<'EOF'
import json, os, sys, time
sys.path.insert(0, os.environ["OPS_LIB"])
import glc
stop, out = sys.argv[1], sys.argv[2]
user, pw = "migwriter" + os.urandom(3).hex(), "Rehearse-" + os.urandom(6).hex()
t = glc.Teacher(); assert t.create_student(user, pw)[0] == 201
d = glc.Device("w"); assert d.login(user, pw)[0] == 200
acked, fails, gap_start, gaps, i, first_err = [], 0, None, [], 0, None
while not os.path.exists(stop):
    lesson = f"mig-{i:05d}"
    st, body, dt = d.put(glc.COURSE_EN, lesson, glc.lesson_state(lesson, 3, 1, "3/3"), 0)
    if st == 200:
        acked.append(lesson); i += 1
        if gap_start: gaps.append(round(time.time() - gap_start, 2)); gap_start = None
    else:
        fails += 1; first_err = first_err or [st, body]; gap_start = gap_start or time.time()
        if st == 401: d.login(user, pw)
        time.sleep(0.25)
    time.sleep(0.05)
json.dump({"user": user, "acked": acked, "first_error": first_err, "failed_attempts": fails, "client_gaps_s": gaps}, open(out, "w"))
EOF
export OPS_LIB=$OPS/lib
check_acked() {   # check_acked PHASE : every acknowledged save is in the serving database
  python3 - "$1" "$W" <<'EOF'
import json, os, sys, sqlite3
phase, w = sys.argv[1], sys.argv[2]
r = json.load(open(f"{w}/writer-{phase}.json"))
db = f"{w}/home/glon-languages-prod/private-card-accounts/accounts.db" if phase == "migrate" else f"{w}/var-tmp/stage/private-card-accounts/accounts.db"
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
have = {x[0] for x in c.execute("SELECT lesson_id FROM student_lessons l JOIN students s ON s.id=l.student_id WHERE s.username=?", (r["user"],))}
lost = [x for x in r["acked"] if x not in have]
print(json.dumps({"phase": phase, "acked_saves": len(r["acked"]), "lost": len(lost), "failed_attempts": r["failed_attempts"], "first_error": r.get("first_error"), "client_gaps_s": r["client_gaps_s"]}))
sys.exit(1 if lost or not r["acked"] else 0)
EOF
}
for phase in migrate rollback; do
  python3 "$W/writer.py" "$W/stop-$phase" "$W/writer-$phase.json" & WP=$!
  sleep 4
  "$OPS/storage/migrate_storage.sh" "$phase" "$W/rehearsal.conf" | tee "$W/$phase.out"
  sleep 4; touch "$W/stop-$phase"; wait $WP
  check_acked "$phase"
done
echo "--- unit after rollback"; grep ExecStart "$UD/$APP_UNIT" | cut -c1-120
systemctl --user stop "$APP_UNIT" "$CADDY_UNIT" "$EDGE_UNIT" 2>/dev/null || true
echo STORAGE_REHEARSAL_DONE

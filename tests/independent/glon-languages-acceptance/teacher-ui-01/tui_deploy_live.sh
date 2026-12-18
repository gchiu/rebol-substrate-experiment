#!/usr/bin/env bash
# TEACHER-UI-01 live deployment, following docs/design/teacher-ui-01/DEPLOYMENT.md at b211937d (Claude).
# Operator approval: 2026-12-18 ("Approved. Confirm publication, deploy b211937d and perform live verification.")
#
# usage: tui_deploy_live.sh WORKDIR        (WORKDIR: a fresh private directory for this run)
# Marked deviations from the document:
#   [L1] TEACHER_CURL_CONFIG is supplied per call by process substitution from ~/.config/glon/learn-teacher.env
#        (never written to disk, never on a command line)
#   [L2] CAND is a `git archive b211937d` of DeepSeek's repository into WORKDIR (D5)
#   [L3] automatic rollback only if the service or /student/ is down after the restart; any other smoke
#        failure stops here for an operator decision
set -u -o pipefail
W=$1; mkdir -p "$W"; chmod 700 "$W"; LOG=$W/deploy.log; exec > >(tee -a "$LOG") 2>&1
TOOLS=$(cd "$(dirname "$0")" && pwd)
PROD_ROOT=/var/tmp/glon-card-accounts-stage
WEB=$PROD_ROOT/web
APP=$PROD_ROOT/app9457.glon
DB=$PROD_ROOT/private-card-accounts/accounts.db
SERVICE=glon-accounts-staging.service
TEACHER_API_BASE=https://learn.tungjung.nz
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BK=/home/graham/glon-languages/backups/teacher-ui-01-$STAMP
COMMIT=b211937d8e5db3c67639eedf8c8e7a5e866b8686
die() { echo "STOP: $*"; exit 1; }
set -a; . ~/.config/glon/learn-teacher.env; set +a
tcfg() { printf 'user = "%s:%s"\n' "$(printf %s "$GLA_TEACHER_USER" | sed 's/[\\"]/\\&/g')" "$(printf %s "$GLA_TEACHER_PASS" | sed 's/[\\"]/\\&/g')"; }
tcurl() { curl --config <(tcfg) "$@"; }                                         # [L1]
code() { tcurl -s -o /dev/null -w '%{http_code}' "$@"; }

echo "== $(date -u +%FT%TZ) TEACHER-UI-01 deployment of $COMMIT, stamp $STAMP"
# [L2] committed overlay
git -C /home/graham/repos/glon-acct-r cat-file -e "$COMMIT" || die "commit missing"
mkdir -p "$W/cand"; git -C /home/graham/repos/glon-acct-r archive "$COMMIT" docs/design/teacher-ui-01/candidate | tar -C "$W/cand" -xf -
CAND=$W/cand/docs/design/teacher-ui-01/candidate

echo "== records snapshot before (private)"
python3 -I "$TOOLS/tui_live_records.py" snapshot "$DB" "$W/records.before.json" || die "snapshot"; chmod 600 "$W/records.before.json"

echo "== 2. preflight"
systemctl --user show "$SERVICE" -p MainPID -p ActiveState -p NRestarts -p ExecStart | sed -E 's/(argv\[\]=[^;]{0,160}).*/\1 …/'
PID=$(systemctl --user show "$SERVICE" -p MainPID --value); echo "MainPID $PID cwd $(readlink /proc/$PID/cwd)"
ss -ltnp 2>/dev/null | grep -E ":9455\b" | sed -E 's/users:.*pid=([0-9]+).*/pid=\1/'
sha256sum "$CAND/app9457.glon" "$CAND/web/classroom/teacher.html" "$CAND/web/classroom/progress.html" "$APP" "$WEB/classroom/progress.html" 2>/dev/null || true
test "$(sha256sum "$CAND/app9457.glon" | awk '{print $1}')" = 9253d0c391be154ded5cac3f3b6cbf3562d323897b62fb611a58cd700e93cca4 || die "candidate app hash"
test "$(sha256sum "$CAND/web/classroom/teacher.html" | awk '{print $1}')" = 5e6e825db5e0ab55c0a3158a8b0574e277b5e1632015a971364486deb3f87167 || die "teacher.html hash"
test "$(sha256sum "$CAND/web/classroom/progress.html" | awk '{print $1}')" = 832b3494c48382002e685ad79f5faa9ee8ef434f4f585ca52db36592bb3d7a10 || die "progress.html hash"
test "$(sha256sum "$APP" | awk '{print $1}')" = 5f2f56bb8e844c154c032f1ad617af6389217b0a71d02d30a93d94585921f9b4 || die "live app is not the Pilot-12 baseline"
test ! -e "$WEB/classroom/teacher.html" || die "teacher.html already present"
df -h / "$PROD_ROOT"
stat -c '%U:%G %a %h %n' "$APP" "$WEB/classroom/progress.html" 2>/dev/null || true
python3 - "$DB" <<'PY' || die "integrity"
import sqlite3, sys
from pathlib import Path
uri = Path(sys.argv[1]).resolve().as_uri() + "?mode=ro"
con = sqlite3.connect(uri, uri=True, timeout=30)
try:
    row = con.execute("PRAGMA integrity_check").fetchone()
    assert row and row[0] == "ok", row
    print("integrity_check:", row[0])
finally:
    con.close()
PY

echo "== 3. backup"
umask 077
mkdir -p "$BK"
cp -a "$APP" "$BK/app9457.glon.pre"
cp -a "$WEB/classroom/progress.html" "$BK/progress.html.pre" 2>/dev/null || true
[ -e "$WEB/classroom/teacher.html" ] && cp -a "$WEB/classroom/teacher.html" "$BK/teacher.html.pre" || true
python3 - "$DB" "$BK/accounts.db" <<'PY' || die "backup"
import sqlite3, sys
from pathlib import Path
src = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
dst = sqlite3.connect(sys.argv[2])
with dst:
    src.backup(dst)
dst.execute("PRAGMA journal_mode=DELETE")
assert dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
dst.close(); src.close()
PY
tcurl --fail --silent --show-error -H 'Accept: application/json' -o "$BK/teacher-students.before.json" "$TEACHER_API_BASE/api/teacher/students" || die "before capture"
tcurl --fail --silent --show-error -H 'Accept: application/json' -o "$BK/teacher-progress.before.json" "$TEACHER_API_BASE/api/teacher/progress" || die "before capture"
sha256sum "$APP" "$WEB/classroom/progress.html" "$BK/app9457.glon.pre" "$BK/progress.html.pre" "$BK/accounts.db" \
          "$BK/teacher-students.before.json" "$BK/teacher-progress.before.json" | tee "$BK/SHA256SUMS"
stat -c '%a %s %n' "$BK" "$BK"/* | tee "$BK/STAT"
umask 022

echo "== 4. stage and install"
T0=$(date +%s); echo "DEPLOY_T0=$T0 ($(date -u -d @$T0 +%FT%TZ))"; echo "$T0" > "$W/T0"
cp "$CAND/app9457.glon" "$APP.new.$STAMP"
chown --reference="$APP" "$APP.new.$STAMP" 2>/dev/null || true
chmod --reference="$APP" "$APP.new.$STAMP"
cp "$CAND/web/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP"
chown --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP" 2>/dev/null || true
chmod --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP"
cp "$CAND/web/classroom/teacher.html" "$WEB/classroom/teacher.html.new.$STAMP"
chown --reference="$WEB/classroom/progress.html" "$WEB/classroom/teacher.html.new.$STAMP" 2>/dev/null || true
chmod 0644 "$WEB/classroom/teacher.html.new.$STAMP"
mv -f "$APP.new.$STAMP" "$APP"
mv -f "$WEB/classroom/progress.html.new.$STAMP" "$WEB/classroom/progress.html"
mv -f "$WEB/classroom/teacher.html.new.$STAMP" "$WEB/classroom/teacher.html"
sha256sum "$APP" "$WEB/classroom/progress.html" "$WEB/classroom/teacher.html"

rollback() {
  echo "== 6. ROLLBACK: $*"
  cp "$BK/app9457.glon.pre" "$APP.rollback.$STAMP"; chmod --reference="$APP" "$APP.rollback.$STAMP"; mv -f "$APP.rollback.$STAMP" "$APP"
  cp "$BK/progress.html.pre" "$WEB/classroom/progress.html.rollback.$STAMP"
  chmod --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.rollback.$STAMP"
  mv -f "$WEB/classroom/progress.html.rollback.$STAMP" "$WEB/classroom/progress.html"
  [ -e "$WEB/classroom/teacher.html" ] && mv -f "$WEB/classroom/teacher.html" "$BK/teacher.html.removed-by-rollback.$STAMP"
  systemctl --user restart "$SERVICE"; sleep 2; systemctl --user is-active "$SERVICE"
  sha256sum "$APP" "$WEB/classroom/progress.html"
  exit 2
}

echo "== 5. restart and smoke"
systemctl --user show "$SERVICE" -p MainPID -p ActiveState -p NRestarts
R0=$(date +%s.%N)
systemctl --user restart "$SERVICE"
sleep 2
systemctl --user is-active "$SERVICE" || rollback "service not active"              # [L3]
for i in $(seq 1 20); do [ "$(curl -s -o /dev/null -w '%{http_code}' https://learn.tungjung.nz/student/)" = 200 ] && break; sleep 0.5; done
R1=$(date +%s.%N); echo "restart to /student/ 200: $(python3 -c "print(round($R1-$R0,1))") s"
[ "$(curl -s -o /dev/null -w '%{http_code}' https://learn.tungjung.nz/student/)" = 200 ] || rollback "/student/ not 200"   # [L3]
systemctl --user show "$SERVICE" -p MainPID -p ActiveState -p NRestarts
FAILS=0; chk() { if [ "$2" = "$3" ]; then echo "PASS: $1 ($2)"; else echo "FAIL: $1 (got $2, want $3)"; FAILS=$((FAILS+1)); fi; }
J=$(journalctl --user -u "$SERVICE" --since "@$T0" --no-pager 2>/dev/null | grep -c -E 'halted|site_table_full|too_large|drain failed|bind failed|SQLite' || true)
chk "1 service log since deploy: no halt/site/SQLite/bind errors" "$J" 0
# step 4 comparison first (before any smoke save)
tcurl --fail --silent --show-error -H 'Accept: application/json' -o "$BK/teacher-students.after.json" "$TEACHER_API_BASE/api/teacher/students"
tcurl --fail --silent --show-error -H 'Accept: application/json' -o "$BK/teacher-progress.after.json" "$TEACHER_API_BASE/api/teacher/progress"
python3 - "$BK" <<'PY'; chk "4 teacher listings before/after (legacy fields and rows)" $? 0
import json, pathlib, sys
bk = pathlib.Path(sys.argv[1])
b = json.loads((bk / "teacher-students.before.json").read_text())
a = json.loads((bk / "teacher-students.after.json").read_text())
for k in ("filter", "total", "active", "students"):
    assert b.get(k) == a.get(k), "legacy student listing changed: %s" % k
bp = json.loads((bk / "teacher-progress.before.json").read_text())
ap = json.loads((bk / "teacher-progress.after.json").read_text())
assert bp.get("students") == ap.get("students"), "legacy progress listing changed"
print("teacher listings before/after identical (legacy fields/rows)")
PY
chk "2 /classroom/teacher.html with teacher auth" "$(code "$TEACHER_API_BASE/classroom/teacher.html")" 200
chk "2 /classroom/progress.html with teacher auth" "$(code "$TEACHER_API_BASE/classroom/progress.html")" 200
chk "3 paged students list" "$(code "$TEACHER_API_BASE/api/teacher/students?status=active&per_page=25&page=1")" 200
chk "3 paged progress" "$(code "$TEACHER_API_BASE/api/teacher/progress?per_page=25&page=1")" 200
chk "3 NUL q rejected" "$(code "$TEACHER_API_BASE/api/teacher/students?q=%00&per_page=25")" 400
chk "3 overflow page rejected" "$(code "$TEACHER_API_BASE/api/teacher/students?per_page=25&page=99999999999999999999")" 400
chk "3 per_page 501 rejected" "$(code "$TEACHER_API_BASE/api/teacher/students?per_page=501")" 400
python3 - "$DB" <<'PY'; chk "6 integrity_check" $? 0
import sqlite3, sys
from pathlib import Path
con = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
PY
sha256sum "$BK/accounts.db" | diff -q - <(grep " $BK/accounts.db\$" "$BK/SHA256SUMS") > /dev/null; chk "6 backup database unchanged" $? 0
echo "BACKUP=$BK"; echo "$BK" > "$W/BK"
echo "DEPLOY_SMOKE fails=$FAILS"
[ "$FAILS" = 0 ] && echo "TUI_DEPLOY PASS" || echo "TUI_DEPLOY SMOKE-FAIL (operator decision: investigate or run the rollback block)"

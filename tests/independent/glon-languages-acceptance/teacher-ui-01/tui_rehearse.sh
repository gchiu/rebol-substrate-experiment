#!/usr/bin/env bash
# Rehearsal of docs/design/teacher-ui-01/DEPLOYMENT.md (6a46548e) on an isolated p12stack (Claude, independent).
#
# usage: tui_rehearse.sh STACK_DIR STACK_SCRIPT CAND_DIR
# Precondition: the stack is running as the Pilot-12 stand-in (tui_accept.py UPPILOT12): baseline app
# 5f2f56bb, baseline progress.html, no teacher.html, a seeded synthetic database.
#
# The procedure's commands are used as written, with these marked substitutions:
#   [S1] service restart: the stack's stop/start stands in for `systemctl --user restart`
#   [S2] the procedure's `sqlite3 "$DB" 'PRAGMA integrity_check;'` is run as written (the VPS has no
#        sqlite3 CLI), then the same check through python3's sqlite3 module
#   [S3] rollback moves teacher.html into the backup directory instead of `rm -f` (deletion policy)
#   [S4] the parameterless teacher list is captured before installation so the smoke check has a baseline
# Credentials: the stack's teacher login is read from STACK_DIR/stack.priv into the environment only.
set -u -o pipefail
D=$1; STACK=$2; CAND=$3
PROD_ROOT=$D/stage; WEB=$PROD_ROOT/web; APP=$PROD_ROOT/app9457.glon; DB=$PROD_ROOT/private-card-accounts/accounts.db
STAMP=$(date -u +%Y%m%dT%H%M%SZ); BK=$D/r2/backups/teacher-ui-01-$STAMP
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); echo "PASS: $*"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL: $*"; }
chk()  { local label=$1; shift; if "$@"; then ok "$label"; else bad "$label"; fi; }
hash() { sha256sum "$1" | awk '{print $1}'; }
TU=$(sed -n 1p "$D/stack.priv"); TP=$(sed -n 2p "$D/stack.priv"); export TU TP

api() {  # api PATH -> "STATUS BODYFILE"; teacher basic auth through the edge
  python3 -I - "$D" "$1" <<'PY'
import base64, os, pathlib, ssl, sys, urllib.error, urllib.request, tempfile
D = pathlib.Path(sys.argv[1]); port = int((D / "edge.port").read_text())
a = "Basic " + base64.b64encode(("%s:%s" % (os.environ["TU"], os.environ["TP"])).encode()).decode()
req = urllib.request.Request("https://127.0.0.1:%d%s" % (port, sys.argv[2]), headers={"Authorization": a})
try:
    r = urllib.request.urlopen(req, context=ssl._create_unverified_context(), timeout=60); st, b = r.status, r.read()
except urllib.error.HTTPError as e:
    st, b = e.code, e.read()
f = tempfile.NamedTemporaryFile(delete=False, dir=str(D / "r2"), prefix="resp."); f.write(b); f.close()
print(st, f.name)
PY
}
status() { api "$1" | awk '{print $1}'; }
student_smoke() {  # sign in as a synthetic student, save a new lesson, read it back
  python3 -I - "$D" "$1" <<'PY'
import pathlib, sys
sys.path.insert(0, str(pathlib.Path.home() / ".cache/agent-tmp/p12tools/pilot12"))
import p12lib as L
s = L.Stack(sys.argv[1]); st = s.student("synthreal1", "synthpass1")
a = st.login()[0]; b = st.save(L.EN, "rehearsal-" + sys.argv[2], slide=2)[0]
c = st.lessons() if hasattr(st, "lessons") else None
print(a, b); sys.exit(0 if a == 200 and b in (200, 201) else 1)
PY
}
counts() { python3 -I -c "
import sqlite3,sys; c=sqlite3.connect('file:%s?mode=ro'%sys.argv[1],uri=True)
print(' '.join('%s=%d'%(t,c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0]) for t in ('students','sessions','class_enrolments','supplementary_course_access','student_lessons','password_events')))" "$DB"; }
integrity() { python3 -I -c "
import sqlite3,sys; c=sqlite3.connect('file:%s?mode=ro'%sys.argv[1],uri=True); print(c.execute('PRAGMA integrity_check').fetchone()[0])" "$DB"; }

echo "== 2. preflight (read-only)"
chk "candidate app hash 9253d0c3"      test "$(hash "$CAND/app9457.glon")" = 9253d0c391be154ded5cac3f3b6cbf3562d323897b62fb611a58cd700e93cca4
chk "candidate teacher.html hash 5e6e825d" test "$(hash "$CAND/web/classroom/teacher.html")" = 5e6e825db5e0ab55c0a3158a8b0574e277b5e1632015a971364486deb3f87167
chk "candidate progress.html hash 832b3494" test "$(hash "$CAND/web/classroom/progress.html")" = 832b3494c48382002e685ad79f5faa9ee8ef434f4f585ca52db36592bb3d7a10
chk "stand-in app is the Pilot-12 baseline 5f2f56bb" test "$(hash "$APP")" = 5f2f56bb8e844c154c032f1ad617af6389217b0a71d02d30a93d94585921f9b4
chk "stand-in classic dashboard is the Pilot-12 copy 2e94b7f8" test "$(hash "$WEB/classroom/progress.html")" = 2e94b7f83e6e2e522ab3b7207f42abe29587bf3c5846ce83096fe7e80761da69
chk "no teacher.html before deployment" test ! -e "$WEB/classroom/teacher.html"
echo "-- [S2] procedure's integrity command as written:"
if sqlite3 "$DB" 'PRAGMA integrity_check;' 2>&1; then ok "[S2] sqlite3 CLI integrity check runs"; else bad "[S2] procedure's sqlite3 CLI integrity check cannot run on this host (exit $?) - procedure defect D1"; fi
chk "[S2] integrity_check via python3 = ok" test "$(integrity)" = ok
PRE_COUNTS=$(counts); echo "INFO pre-deploy counts: $PRE_COUNTS"
read -r st f < <(api "/api/teacher/students"); cp "$f" "$D/r2/legacy-list-before.json"; echo "INFO [S4] parameterless list before: $st $(wc -c < "$f") B"
read -r st f < <(api "/api/teacher/progress"); cp "$f" "$D/r2/legacy-progress-before.json"

echo "== 3. backup (procedure commands)"
( umask 077
  mkdir -p "$BK"
  cp -a "$APP" "$BK/app9457.glon.pre"
  cp -a "$WEB/classroom/progress.html" "$BK/progress.html.pre" 2>/dev/null || true
  [ -e "$WEB/classroom/teacher.html" ] && cp -a "$WEB/classroom/teacher.html" "$BK/teacher.html.pre" || true
  python3 - "$DB" "$BK/accounts.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1], timeout=30)
dst = sqlite3.connect(sys.argv[2])
with dst:
    src.backup(dst)
dst.execute("PRAGMA journal_mode=DELETE")
assert dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
dst.close(); src.close()
PY
  sha256sum "$APP" "$WEB/classroom/progress.html" "$BK/app9457.glon.pre" "$BK/progress.html.pre" "$BK/accounts.db" | tee "$BK/SHA256SUMS"
  stat -c '%a %s %n' "$BK" "$BK"/* | tee "$BK/STAT" )
chk "backup: directory mode 700, database backup integrity ok" test "$(stat -c %a "$BK")" = 700 -a -s "$BK/accounts.db"
DB_BK_HASH=$(hash "$BK/accounts.db")

echo "== 4. stage and install the three files (procedure commands)"
cp "$CAND/app9457.glon" "$APP.new.$STAMP"
chmod --reference="$APP" "$APP.new.$STAMP"
cp "$CAND/web/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP"
chmod --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.new.$STAMP"
cp "$CAND/web/classroom/teacher.html" "$WEB/classroom/teacher.html.new.$STAMP"
chmod 0644 "$WEB/classroom/teacher.html.new.$STAMP"
mv -f "$APP.new.$STAMP" "$APP"
mv -f "$WEB/classroom/progress.html.new.$STAMP" "$WEB/classroom/progress.html"
mv -f "$WEB/classroom/teacher.html.new.$STAMP" "$WEB/classroom/teacher.html"
chk "installed app = 9253d0c3" test "$(hash "$APP")" = 9253d0c391be154ded5cac3f3b6cbf3562d323897b62fb611a58cd700e93cca4
chk "installed teacher.html = 5e6e825d" test "$(hash "$WEB/classroom/teacher.html")" = 5e6e825db5e0ab55c0a3158a8b0574e277b5e1632015a971364486deb3f87167

echo "== 5. [S1] restart and smoke"
T0=$(date +%s.%N); bash "$STACK" stop "$D" > /dev/null; bash "$STACK" start "$D" | tail -1; T1=$(date +%s.%N)
echo "INFO restart (stop+start until the edge answers) took $(python3 -c "print(round($T1-$T0,1))") s"
chk "smoke: no halt/site_table_full/bind errors in the backend log since restart" bash -c "! tail -n 20 '$D/server.log' | grep -E 'halted|site_table_full|too_large|bind failed|drain failed'"
chk "smoke: /classroom/teacher.html 200"  test "$(status /classroom/teacher.html)" = 200
chk "smoke: /classroom/progress.html 200" test "$(status /classroom/progress.html)" = 200
read -r st f < <(api "/api/teacher/students?status=active&per_page=25&page=1")
chk "smoke: paged list 200 with legacy and additive fields" python3 -I -c "
import json,sys; j=json.load(open(sys.argv[1])); need={'students','filter','total','active','q','course_id','sort','order','page','per_page','matched','pages'}
sys.exit(0 if sys.argv[2]=='200' and need<=set(j) else 1)" "$f" "$st"
read -r st f < <(api "/api/teacher/students")
chk "[S4] smoke: parameterless list has the same students, in the same order, as before deployment" python3 -I -c "
import json,sys; a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2]))
key=lambda j:[(s['username'],s.get('status'),s.get('class_id')) for s in j['students']]
sys.exit(0 if key(a)==key(b) and all(k in b for k in a) else 1)" "$D/r2/legacy-list-before.json" "$f"
read -r st f < <(api "/api/teacher/progress")
chk "smoke: parameterless progress has the same rows as before" python3 -I -c "
import json,sys; a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2]))
k=lambda j:[(s['username'],s.get('started'),s.get('completed')) for s in j['students']]; sys.exit(0 if k(a)==k(b) else 1)" "$D/r2/legacy-progress-before.json" "$f"
chk "smoke: progress?per_page=25&page=1 200" test "$(status '/api/teacher/progress?per_page=25&page=1')" = 200
chk "smoke: NUL q 400"            test "$(status '/api/teacher/students?q=%00&per_page=25')" = 400
chk "smoke: over-long q 400"      test "$(status "/api/teacher/students?per_page=25&q=$(python3 -c 'print("a"*97)')")" = 400
chk "smoke: overflow page 400"    test "$(status '/api/teacher/students?per_page=25&page=99999999999999999999')" = 400
chk "smoke: per_page 501 400"     test "$(status '/api/teacher/students?per_page=501')" = 400
chk "smoke: student sign-in and save" student_smoke "deploy-$STAMP"
chk "smoke: integrity ok"         test "$(integrity)" = ok
POST_COUNTS=$(counts); echo "INFO post-deploy counts: $POST_COUNTS"
chk "smoke: only the smoke save added rows (students/sessions/enrolments/grants unchanged)" python3 -I -c "
import sys; a=dict(x.split('=') for x in sys.argv[1].split()); b=dict(x.split('=') for x in sys.argv[2].split())
same=all(a[k]==b[k] for k in ('students','class_enrolments','supplementary_course_access','password_events')); sys.exit(0 if same and int(b['student_lessons'])-int(a['student_lessons']) in (0,1) else 1)" "$PRE_COUNTS" "$POST_COUNTS"
chk "backup unchanged after deployment" test "$(hash "$BK/accounts.db")" = "$DB_BK_HASH"

echo "== 6. rollback (procedure commands; [S3] move instead of rm)"
cp "$BK/app9457.glon.pre" "$APP.rollback.$STAMP"
chmod --reference="$APP" "$APP.rollback.$STAMP"
mv -f "$APP.rollback.$STAMP" "$APP"
cp "$BK/progress.html.pre" "$WEB/classroom/progress.html.rollback.$STAMP"
chmod --reference="$WEB/classroom/progress.html" "$WEB/classroom/progress.html.rollback.$STAMP"
mv -f "$WEB/classroom/progress.html.rollback.$STAMP" "$WEB/classroom/progress.html"
mv "$WEB/classroom/teacher.html" "$BK/teacher.html.removed-by-rollback"     # [S3]
T0=$(date +%s.%N); bash "$STACK" stop "$D" > /dev/null; bash "$STACK" start "$D" | tail -1; T1=$(date +%s.%N)
echo "INFO rollback restart took $(python3 -c "print(round($T1-$T0,1))") s"
chk "rollback: app = Pilot-12 5f2f56bb"   test "$(hash "$APP")" = 5f2f56bb8e844c154c032f1ad617af6389217b0a71d02d30a93d94585921f9b4
chk "rollback: progress.html = 2e94b7f8" test "$(hash "$WEB/classroom/progress.html")" = 2e94b7f83e6e2e522ab3b7207f42abe29587bf3c5846ce83096fe7e80761da69
chk "rollback: teacher.html absent (kept in the backup)" test ! -e "$WEB/classroom/teacher.html" -a -s "$BK/teacher.html.removed-by-rollback"
chk "rollback: classic dashboard 200"  test "$(status /classroom/progress.html)" = 200
chk "rollback: /classroom/teacher.html no longer served (404)" test "$(status /classroom/teacher.html)" = 404
read -r st f < <(api "/api/teacher/students")
chk "rollback: parameterless list equals the pre-deployment answer" python3 -I -c "
import json,sys; a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2]))
key=lambda j:[(s['username'],s.get('status'),s.get('class_id')) for s in j['students']]; sys.exit(0 if key(a)==key(b) else 1)" "$D/r2/legacy-list-before.json" "$f"
chk "rollback: student sign-in and save" student_smoke "rollback-$STAMP"
chk "rollback: the deployment-time save is still there (no data rollback)" python3 -I -c "
import sqlite3,sys; c=sqlite3.connect('file:%s?mode=ro'%sys.argv[1],uri=True)
sys.exit(0 if c.execute(\"SELECT COUNT(*) FROM student_lessons WHERE lesson_id=?\", ('rehearsal-deploy-'+sys.argv[2],)).fetchone()[0]==1 else 1)" "$DB" "$STAMP"
chk "rollback: integrity ok" test "$(integrity)" = ok
chk "rollback: no halt/site errors in the backend log" bash -c "! tail -n 20 '$D/server.log' | grep -E 'halted|site_table_full|too_large|bind failed'"
echo "INFO backup directory: $BK"
echo "RESULT pass=$PASS fail=$FAIL"
[ "$FAIL" = 0 ] && echo "TUI_REHEARSE PASS" || echo "TUI_REHEARSE FAIL"

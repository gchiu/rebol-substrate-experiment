#!/usr/bin/env bash
# Deploy GL-LANGUAGES-CLASS-ENROLMENT-01 (build pilot-12) to the classroom.
#
#   deploy-class-enrolment-01.sh SRC            # preflight only, changes nothing
#   deploy-class-enrolment-01.sh SRC --apply    # deploys
#
# SRC is built from Git, e.g. docs/design/class-enrolment-01/candidate.
# Normal deployment requires the live files to be the published Pilot-11
# baseline.  Forward recovery (for example after a refused unsafe rollback, or
# as the production recovery strategy) also accepts an already-deployed known
# Pilot-12 candidate build and reapplies the corrected candidate preserving the
# database.
#
# A genuine versioned Pilot-12 tutorial package (English + separate
# Simplified-Chinese Mandarin: real screenshots, valid walkthrough media,
# captions, actual browser evidence, passing test results and verified
# TESTED-BUILD.json hashes) is REQUIRED before any production deploy.  The old
# Pilot-11 tutorial is never sed-relabelled.  Rehearsal-only fixtures are
# accepted ONLY with DEPLOY_REHEARSAL_FIXTURES=1 on an empty-unit non-staging
# root; the production path rejects them.
#
# Incomplete deployments fail closed: an atomic deploy marker is written before
# the service stops; old app/web backups are preserved; the candidate app is
# atomically installed before web swap; rollback guards are dropped only after
# smoke verification; the marker is removed only after all post-checks pass.
# Interrupted deploy/rollback is recovered with recover-class-enrolment-01.sh.
set -euo pipefail
SRC=$(cd "$1" && pwd); APPLY=${2:-}
REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
PORT=${DEPLOY_PORT:-9455}
OLD=20261215-srs9-pilot-11; NEW=20261216-srs9-pilot-12
TS=$(date -u +%Y%m%dT%H%M%SZ)
NEWWEB=$S/web.pilot12-$TS
PRE_APP=$S/app9457.glon.pre-class-enrolment-$TS
PRE_WEB=$S/web.pre-class-enrolment-$TS
MARKER=$S/DEPLOY-INCOMPLETE.json
ROLLBACK_MARKER=$S/ROLLBACK-INCOMPLETE.json
MANDARIN_TOOL=$REPO/integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py
TUTORIAL_VALIDATOR=$(cd "$(dirname "$0")" && pwd)/validate_tutorial.py
say() { printf '%s\n' "$*"; }
fail() { say "STOP: $*"; exit 1; }
sha256() { sha256sum < "$1" | cut -c1-64; }
FIXTURE_MODE=0
TUT_ARGS=()
if [ "${DEPLOY_REHEARSAL_FIXTURES:-0}" = "1" ]; then
  [ -z "$UNIT" ] || fail "DEPLOY_REHEARSAL_FIXTURES requires empty DEPLOY_UNIT"
  [ "$S" != "/var/tmp/glon-card-accounts-stage" ] || fail "DEPLOY_REHEARSAL_FIXTURES is not allowed on the live staging root"
  FIXTURE_MODE=1
  TUT_ARGS=(--rehearsal-fixture)
fi
fault_point() {
  local point="$1"
  if [ "${DEPLOY_TEST_FAULT:-}" = "$point" ]; then
    if [ "${DEPLOY_REHEARSAL:-0}" != "1" ] || [ -n "$UNIT" ] || [ "$S" = "/var/tmp/glon-card-accounts-stage" ]; then
      say "STOP: $point fault injection is only allowed in explicit rehearsal mode"
      exit 2
    fi
    say "FAULT-INJECTED:$point" >&2
    kill -9 $$
  fi
}
atomic_copy_file() {
  python3 -I - "$1" "$2" <<'PY'
import os, shutil, sys, tempfile
src, dst = sys.argv[1], sys.argv[2]
fd, tmp = tempfile.mkstemp(prefix=".deploy-", dir=os.path.dirname(dst))
try:
    with os.fdopen(fd, "wb") as out, open(src, "rb") as inp:
        shutil.copyfileobj(inp, out)
        out.flush()
        os.fsync(out.fileno())
    shutil.copystat(src, tmp)
    os.replace(tmp, dst)
finally:
    if os.path.exists(tmp):
        try: os.unlink(tmp)
        except OSError: pass
PY
}

# ---- candidate inputs and tutorial package (production validation by default)
for f in app9457.glon web/classroom/progress.html web/student/app.js web/student/cloud.js web/student/index.html web/student/style.css web/version.js web/sw.js \
         web/student/tutorial.html web/student/tutorial/TESTED-BUILD.json \
         web/courses/mandarin/deploy-meta.json web/courses/mandarin/student/index.html web/courses/mandarin/student/app.js web/courses/mandarin/student/cloud.js web/courses/mandarin/audio/manifest.json \
         web/courses/mandarin/student/tutorial.html web/courses/mandarin/student/tutorial/TESTED-BUILD.json; do
  [ -f "$SRC/candidate/$f" ] || fail "missing $SRC/candidate/$f"
done
[ -f "$TUTORIAL_VALIDATOR" ] || fail "missing tutorial validator: $TUTORIAL_VALIDATOR"
if [ "$FIXTURE_MODE" = "1" ]; then
  python3 -I "$TUTORIAL_VALIDATOR" --rehearsal-fixture "$SRC/candidate/web" "$NEW" || fail "rehearsal-only tutorial fixture invalid"
else
  python3 -I "$TUTORIAL_VALIDATOR" "$SRC/candidate/web" "$NEW" || fail "candidate tutorial package is not a genuine versioned Pilot-12 package with valid media and browser/test evidence (English + Simplified-Chinese Mandarin)"
fi
grep -q "$NEW" "$SRC/candidate/web/version.js" || fail "candidate version.js is not $NEW"
grep -q "http/listen 9455" "$SRC/candidate/app9457.glon" || fail "candidate app does not listen on 9455"
python3 -I - "$SRC/candidate/web/courses/mandarin" <<'PY' || fail "candidate Mandarin edition shell is invalid"
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
meta = json.loads((root / "deploy-meta.json").read_text(encoding="utf-8"))
assert meta.get("courseId") == "yue-for-mandarin-01", meta
assert meta.get("editionPath") == "/courses/mandarin/", meta
assert meta.get("build") == "20261216-srs9-pilot-12", meta
assert len(meta.get("lessons") or []) == 4, meta
man = json.loads((root / "audio/manifest.json").read_text(encoding="utf-8"))
assert len(man.get("entries") or []) == 253, len(man.get("entries") or [])
assert man.get("narration", {}).get("instructionVoice") == "zh-CN-XiaoxiaoNeural"
assert man.get("narration", {}).get("instructionRate") == "-5%"
PY
(cd "$SRC/candidate" && sha256sum -c SHA256SUMS >/dev/null) || fail "candidate SHA256SUMS does not match"
CANDAPP=$(sha256 "$SRC/candidate/app9457.glon")
APP12_PREV=efa6fd50c672ff0d2b3793885532411e8ffeb002b4eb5c9f2f2e6ae28d4891e8

# ---- preflight: no unresolved interrupted operation; live baseline / forward mode
[ ! -e "$MARKER" ] || fail "incomplete deployment marker exists ($MARKER); run recover-class-enrolment-01.sh --apply first"
[ ! -e "$ROLLBACK_MARKER" ] || fail "incomplete rollback marker exists ($ROLLBACK_MARKER); run recover-class-enrolment-01.sh --apply first"
APP11=0c2f97dd1db741b3eae7d6f3d3121eb89663b0a0ea42ce8bf9e9b0888f7acfb8
CLOUD11=69690f9537241483fa69cbb41175c17fd4303776a99dab3af9e7728a619b15d5
PROGRESS11=c5875f49f1702106cd74165f1c1417fd8962f7397d12326bb0eabc538b0021ce
INDEX11=3c17c1cdc6cb458b15eced7f384317a2bcb33857192aafe1f219f18698fbaa28
STYLE11=28f25ace95efb30afd72ec80a8f1ce5d670858bd9112e8c670d298aa41878666
VERSION11=eb26988586c93876e86fbd247a4c8580f993e8b3fc92f4996c95163df7bf8c15
SW11=2776ebfcde492eb4d6858ef3f9090d12b68c8ae4d9da14e2a3a935f92e683c34
APPJS11=c9e81accb288129af28b8a62af9ae4f31b4b852e279b79b14d9c01786a5594f6
TUTORIAL11=d096412f480816d9cf91c7dd32ede38cca17393500dde9539d14e7c1ac0fc531
LIVE_APP=$(sha256 "$S/app9457.glon")
case "$LIVE_APP" in
  "$APP11")
    MODE="pilot-11-upgrade"
    [ "$(sha256 "$S/web/student/cloud.js")" = "$CLOUD11" ] || fail "live cloud.js is not published pilot-11"
    [ "$(sha256 "$S/web/classroom/progress.html")" = "$PROGRESS11" ] || fail "live progress.html is not published pilot-11"
    [ "$(sha256 "$S/web/student/index.html")" = "$INDEX11" ] || fail "live student index.html is not published pilot-11"
    [ "$(sha256 "$S/web/student/style.css")" = "$STYLE11" ] || fail "live student style.css is not published pilot-11"
    [ "$(sha256 "$S/web/version.js")" = "$VERSION11" ] || fail "live version.js is not published pilot-11"
    [ "$(sha256 "$S/web/sw.js")" = "$SW11" ] || fail "live sw.js is not published pilot-11"
    [ "$(sha256 "$S/web/student/app.js")" = "$APPJS11" ] || fail "live app.js is not published pilot-11"
    [ "$(sha256 "$S/web/student/tutorial.html")" = "$TUTORIAL11" ] || fail "live tutorial.html is not the published pilot-11 password tutorial"
    grep -q "Your password" "$S/web/student/tutorial.html" || fail "live tutorial is missing the password section"
    grep -q "$OLD" "$S/web/version.js" || fail "live build is not $OLD"
    ;;
  "$APP12_PREV"|"$CANDAPP")
    MODE="forward-recovery"
    grep -q "$NEW" "$S/web/version.js" || fail "forward recovery requires live $NEW web build"
    for f in web/classroom/progress.html web/student/app.js web/student/cloud.js web/student/index.html web/student/style.css web/version.js web/sw.js; do
      [ -f "$S/$f" ] || fail "forward recovery missing live $f"
    done
    ;;
  *) fail "live app9457.glon is neither published pilot-11 nor a known pilot-12 candidate (hash $LIVE_APP)" ;;
esac
LIVE_CLOUD=$(sha256 "$S/web/student/cloud.js")
LIVE_APPJS=$(sha256 "$S/web/student/app.js")
LIVE_VERSION=$(sha256 "$S/web/version.js")
LIVE_INDEX=$(sha256 "$S/web/student/index.html")
[ -f "$MANDARIN_TOOL" ] || fail "missing Mandarin edition asset installer: $MANDARIN_TOOL"
[ "$(find "$REPO/integrations/glon-languages-card-lessons/mandarin/audio/narration" -maxdepth 1 -name 'nar-zh-*.mp3' | wc -l)" = "173" ] || fail "Mandarin narration audio source incomplete"
avail=$(df --output=avail -m /var/tmp | tail -1); [ "$avail" -gt 300 ] || fail "only ${avail} MB free in /var/tmp"
if [ "$FIXTURE_MODE" = "1" ]; then
  say "preflight ok: live $MODE, candidate $NEW, REHEARSAL-ONLY tutorial fixture validated (NOT production evidence), ${avail} MB free"
else
  say "preflight ok: live $MODE, candidate $NEW, genuine English+Mandarin tutorial packages verified, ${avail} MB free"
fi
say "plan: build $NEWWEB; back up app/DB; install candidate app atomically; swap web; start; smoke test; drop rollback guards last"
[ "$APPLY" = "--apply" ] || { say "dry run: nothing changed"; exit 0; }

# ---- build the new tree beside live (live untouched, service still running)
[ ! -e "$NEWWEB" ] || fail "$NEWWEB already exists"
ISO_TOOL=$(cd "$(dirname "$0")/../../../.." && pwd)/scripts/glon_mutable_isolation.py
[ -f "$ISO_TOOL" ] || fail "missing isolation check tool: $ISO_TOOL"
cp -al "$S/web" "$NEWWEB"
for f in classroom/progress.html student/app.js student/cloud.js student/index.html student/style.css version.js sw.js; do
  cp --remove-destination "$SRC/candidate/web/$f" "$NEWWEB/$f"
done
mkdir -p "$NEWWEB/courses"
rm -rf "$NEWWEB/courses/mandarin"
cp -a "$SRC/candidate/web/courses/mandarin" "$NEWWEB/courses/mandarin"
rm -rf "$NEWWEB/student/tutorial"
cp -a "$SRC/candidate/web/student/tutorial" "$NEWWEB/student/tutorial"
cp --remove-destination "$SRC/candidate/web/student/tutorial.html" "$NEWWEB/student/tutorial.html"
python3 "$ISO_TOOL" ensure "$NEWWEB" --compare "$S/web" || fail "mutable inode isolation check failed (live untouched)"
python3 "$MANDARIN_TOOL" --web-root "$NEWWEB" --install-assets-only >/dev/null || fail "Mandarin edition asset installation failed (live untouched)"
# Non-tutorial configuration/root HTML build strings may be updated; tutorial
# material is copied genuine and is never sed-relabelled.
for f in author/index.html classroom/index.html classroom/review.html classroom/substitution.html demo/index.html \
         deploy-meta.json index.html preview.html style.css sw-demo.js student/manifest.webmanifest; do
  [ -f "$NEWWEB/$f" ] && sed -i "s/$OLD/$NEW/g" "$NEWWEB/$f"
done
python3 "$ISO_TOOL" check "$NEWWEB" >/dev/null || fail "post-edit mutable isolation check failed"
if grep -rl "$OLD" "$NEWWEB" --include=*.html --include=*.js --include=*.json --include=*.webmanifest --include=*.css; then
  fail "old build string left in $NEWWEB (live untouched)"
fi
python3 -I "$TUTORIAL_VALIDATOR" "${TUT_ARGS[@]}" "$NEWWEB" "$NEW" || fail "installed tutorial package failed post-build validation"
[ "$(sha256 "$S/web/student/cloud.js")" = "$LIVE_CLOUD" ] || fail "live cloud.js changed while building"
[ "$(sha256 "$S/web/student/app.js")" = "$LIVE_APPJS" ] || fail "live app.js changed while building"
[ "$(sha256 "$S/web/version.js")" = "$LIVE_VERSION" ] || fail "live version.js changed while building"
[ "$(sha256 "$S/web/student/index.html")" = "$LIVE_INDEX" ] || fail "live student index.html changed while building"
[ "$(sha256 "$S/app9457.glon")" = "$LIVE_APP" ] || fail "live app9457.glon changed while building"

# ---- pre-stop backups and atomic deploy journal (live still untouched until stop)
mkdir -p "$S/backups"
[ ! -e "$PRE_APP" ] || fail "backup $PRE_APP already exists"
[ ! -e "$PRE_WEB" ] || fail "backup $PRE_WEB already exists"
atomic_copy_file "$S/app9457.glon" "$PRE_APP"
PRE_WEB_VER_SHA=$(sha256 "$S/web/version.js")
python3 -I - "$MARKER" "$TS" "$MODE" "$NEW" "$CANDAPP" "$LIVE_APP" "$PRE_WEB_VER_SHA" "$PRE_APP" "$PRE_WEB" "$NEWWEB" <<'PY'
import json, os, sys, tempfile
path, ts, mode, new_build, new_app, prev_app, prev_web_ver, pre_app, pre_web, new_web = sys.argv[1:]
marker = {
    "type": "deploy", "ts": ts, "mode": mode, "new_build": new_build,
    "new_app_sha256": new_app, "prev_app_sha256": prev_app,
    "prev_web_version_sha256": prev_web_ver,
    "pre_app": os.path.basename(pre_app), "pre_web": os.path.basename(pre_web),
    "new_web": os.path.basename(new_web), "allow_complete_forward": False,
}
fd, tmp = tempfile.mkstemp(prefix=".marker-", dir=os.path.dirname(path))
with os.fdopen(fd, "w") as f:
    json.dump(marker, f, indent=2, sort_keys=True); f.write("\n"); f.flush(); os.fsync(f.fileno())
os.replace(tmp, path)
PY
fault_point after_marker_write
[ -n "$UNIT" ] && systemctl --user stop "$UNIT"
fault_point after_stop
python3 -I - "$S/private-card-accounts/accounts.db" "$S/backups/accounts-pre-class-enrolment-$TS.db" <<'PY'
import os, sqlite3, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
tmp_path = dst_path + ".tmp"
src = sqlite3.connect(src_path)
dst = sqlite3.connect(tmp_path)
try:
    src.backup(dst)
    ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
    n = dst.execute("SELECT status, COUNT(*) FROM students GROUP BY status").fetchall()
finally:
    dst.close(); src.close()
assert ok == "ok", ok
os.chmod(tmp_path, 0o600)
os.replace(tmp_path, dst_path)
print("db backup", ok, n)
PY
fault_point after_db_backup
# Install candidate app atomically; candidate enforces auth even before web swap.
atomic_copy_file "$SRC/candidate/app9457.glon" "$S/app9457.glon"
[ "$(sha256 "$S/app9457.glon")" = "$CANDAPP" ] || fail "candidate app install hash mismatch"
[ "$(stat -c %h "$S/app9457.glon")" = "1" ] || fail "app9457.glon does not have an independent inode"
fault_point after_app_swap
mv "$S/web" "$PRE_WEB"
fault_point after_web_old_moved
mv "$NEWWEB" "$S/web"
fault_point after_web_swap

# Capture the complete response and verify its HTTP status before checking the
# body with shell pattern matching. Do not pipe curl into an early-exit grep:
# under pipefail grep exits on first match and curl's SIGPIPE becomes a false
# smoke failure on large responses such as the 241 KB Mandarin manifest (F7).
smoke_check() {
  local expected="$1" needle="$2" url="$3" mode="${4:-GET}" resp code body
  case "$mode" in
    POST)
      resp=$(curl -sk --max-time 10 -X POST -H 'Content-Type: application/x-www-form-urlencoded' --data '' -w '\n%{http_code}' "$url") || return 1
      ;;
    TEACHER)
      resp=$(curl -sk --max-time 10 -H 'X-Glon-Teacher: 1' -w '\n%{http_code}' "$url") || return 1
      ;;
    *)
      resp=$(curl -sk --max-time 10 -w '\n%{http_code}' "$url") || return 1
      ;;
  esac
  code=${resp##*$'\n'}
  body=${resp%$'\n'*}
  [ "$code" = "$expected" ] || return 1
  case "$body" in
    *"$needle"*) return 0 ;;
    *) return 1 ;;
  esac
}

smoke_ok=1
if [ -n "$UNIT" ]; then
  systemctl --user start "$UNIT"
  sleep 3
  systemctl --user is-active "$UNIT" || smoke_ok=0
  [ "$smoke_ok" = "1" ] && { smoke_check 200 "$NEW" "https://127.0.0.1:$PORT/version.js" || smoke_ok=0; }
  [ "$smoke_ok" = "1" ] && { smoke_check 401 "login required" "https://127.0.0.1:$PORT/api/account/password" POST || smoke_ok=0; }
  [ "$smoke_ok" = "1" ] && { smoke_check 200 "yue-for-mandarin-01" "https://127.0.0.1:$PORT/api/teacher/classes" TEACHER || smoke_ok=0; }
  [ "$smoke_ok" = "1" ] && { smoke_check 200 "yue-for-mandarin-01" "https://127.0.0.1:$PORT/courses/mandarin/student/curriculum.json" || smoke_ok=0; }
  [ "$smoke_ok" = "1" ] && { smoke_check 200 "nar-zh-" "https://127.0.0.1:$PORT/courses/mandarin/audio/manifest.json" || smoke_ok=0; }
  [ "$smoke_ok" = "1" ] && { smoke_check 200 "$NEW" "https://127.0.0.1:$PORT/student/tutorial.html" || smoke_ok=0; }
  [ "$smoke_ok" = "1" ] && { smoke_check 200 "$NEW" "https://127.0.0.1:$PORT/student/tutorial/TESTED-BUILD.json" || smoke_ok=0; }
  [ "$smoke_ok" = "1" ] && { smoke_check 200 "$NEW" "https://127.0.0.1:$PORT/courses/mandarin/student/tutorial.html" || smoke_ok=0; }
  if [ "$smoke_ok" != "1" ]; then
    systemctl --user stop "$UNIT" || true
    say "STOP: smoke test failed after swap; service stopped; incomplete marker left. Run recover-class-enrolment-01.sh --apply, then rerun deploy"
    exit 1
  fi
fi
# Smoke passed: allow recovery to complete forward if interrupted before marker removal.
python3 -I - "$MARKER" <<'PY'
import json, os, sys, tempfile
path = sys.argv[1]
m = json.load(open(path))
m["allow_complete_forward"] = True
fd, tmp = tempfile.mkstemp(prefix=".marker-", dir=os.path.dirname(path))
with os.fdopen(fd, "w") as f:
    json.dump(m, f, indent=2, sort_keys=True); f.write("\n"); f.flush(); os.fsync(f.fileno())
os.replace(tmp, path)
PY
fault_point after_smoke

# Drop rollback guards last, only after the new app/web is installed and smoke-verified.
fault_point before_guard_drop
python3 -I - "$S/private-card-accounts/accounts.db" <<'PY'
import sqlite3, sys
db = sqlite3.connect(sys.argv[1], timeout=15, isolation_level=None)
try:
    db.execute("BEGIN IMMEDIATE")
    for name in ("rollback_must_change_guard", "rollback_course_enrolment_guard_ins",
                 "rollback_course_enrolment_guard_upd", "rollback_course_enrolment_guard_del"):
        db.execute("DROP TRIGGER IF EXISTS " + name)
    db.execute("COMMIT")
finally:
    db.close()
PY
fault_point after_guard_drop

python3 -I - "$S" "$TS" "$MODE" <<'PY'
import os, pathlib, sys
stage, ts, mode = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
(stage / "LAST-DEPLOY-class-enrolment").write_text(ts + "\n")
(stage / "LAST-DEPLOY-MODE").write_text(mode + "\n")
if mode == "pilot-11-upgrade":
    (stage / "LAST-PILOT11-ROLLBACK-TIMESTAMP").write_text(ts + "\n")
PY
fault_point before_marker_remove
rm -f "$MARKER"
if [ "$MODE" = "pilot-11-upgrade" ]; then
  say "deployed $NEW at $TS. Rollback (Pilot-11 backup): rollback-class-enrolment-01.sh $TS"
else
  PREV_RB=$(cat "$S/LAST-PILOT11-ROLLBACK-TIMESTAMP" 2>/dev/null || true)
  say "deployed $NEW at $TS (forward recovery; no new Pilot-11 rollback point created; previous Pilot-11 backup timestamp: ${PREV_RB:-none}). Production recovery is forward redeploy."
fi

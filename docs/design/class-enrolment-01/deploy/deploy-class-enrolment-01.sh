#!/usr/bin/env bash
# Deploy GL-LANGUAGES-CLASS-ENROLMENT-01 (build pilot-12) to the classroom.
#
#   deploy-class-enrolment-01.sh SRC            # preflight only, changes nothing
#   deploy-class-enrolment-01.sh SRC --apply    # deploys
#
# SRC is built from Git, e.g. docs/design/class-enrolment-01/candidate.
# Normal deployment requires the live files to be the published Pilot-11
# baseline.  Forward recovery (for example after a refused unsafe rollback)
# also accepts an already-deployed known Pilot-12 candidate build and reapplies
# the corrected candidate while preserving the database.
#
# Nothing is deleted; the new web tree is built beside the live one with hard
# links for immutable assets only and replaced files are unlinked/independent
# copies. The SQLite DB is backed up with the SQLite backup API. Any rollback
# course guard triggers are dropped so this build can enforce class enrolment
# and temporary-password flow.
#
# A genuine versioned Pilot-12 tutorial package (English and the separate
# Simplified-Chinese Mandarin tutorial: screenshots, video, captions and
# verified TESTED-BUILD.json) is REQUIRED in the candidate overlay before any
# deploy. The old Pilot-11 tutorial is never sed-relabelled.
set -euo pipefail
SRC=$(cd "$1" && pwd); APPLY=${2:-}
REPO=$(cd "$(dirname "$0")/../../../.." && pwd)
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
PORT=${DEPLOY_PORT:-9455}
OLD=20261215-srs9-pilot-11; NEW=20261216-srs9-pilot-12
TS=$(date -u +%Y%m%dT%H%M%SZ)
NEWWEB=$S/web.pilot12-$TS
MANDARIN_TOOL=$REPO/integrations/glon-languages-card-lessons/tools/build_mandarin_edition.py
TUTORIAL_VALIDATOR=$(cd "$(dirname "$0")" && pwd)/validate_tutorial.py
say() { printf '%s\n' "$*"; }
fail() { say "STOP: $*"; exit 1; }
sha256() { sha256sum < "$1" | cut -c1-64; }

# ---- candidate inputs and tutorial package (must be genuine and versioned) --
for f in app9457.glon web/classroom/progress.html web/student/app.js web/student/cloud.js web/student/index.html web/student/style.css web/version.js web/sw.js \
         web/student/tutorial.html web/student/tutorial/TESTED-BUILD.json \
         web/courses/mandarin/deploy-meta.json web/courses/mandarin/student/index.html web/courses/mandarin/student/app.js web/courses/mandarin/student/cloud.js web/courses/mandarin/audio/manifest.json \
         web/courses/mandarin/student/tutorial.html web/courses/mandarin/student/tutorial/TESTED-BUILD.json; do
  [ -f "$SRC/candidate/$f" ] || fail "missing $SRC/candidate/$f"
done
[ -f "$TUTORIAL_VALIDATOR" ] || fail "missing tutorial validator: $TUTORIAL_VALIDATOR"
python3 -I "$TUTORIAL_VALIDATOR" "$SRC/candidate/web" "$NEW" || fail "candidate tutorial package is not a genuine versioned Pilot-12 package (English + Simplified-Chinese Mandarin)"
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

# ---- preflight: live baseline (Pilot-11 upgrade, or forward recovery over a known Pilot-12 candidate) ----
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
say "preflight ok: live $MODE, candidate $NEW, genuine English+Mandarin tutorial packages verified, ${avail} MB free"
say "plan: build $NEWWEB from candidate + verified tutorial packages; back up app and DB; drop rollback guards; swap app/web; start; smoke test"
[ "$APPLY" = "--apply" ] || { say "dry run: nothing changed"; exit 0; }

# ---- build the new tree beside live
# Share immutable assets only. Before any mutable file is modified, every
# mutable file in NEWWEB must have an independent inode (checked/ensured by the
# automated isolation tool; live files are untouched at this point).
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
# Install the genuine versioned English tutorial package (never relabelled).
rm -rf "$NEWWEB/student/tutorial"
cp -a "$SRC/candidate/web/student/tutorial" "$NEWWEB/student/tutorial"
cp --remove-destination "$SRC/candidate/web/student/tutorial.html" "$NEWWEB/student/tutorial.html"
python3 "$ISO_TOOL" ensure "$NEWWEB" --compare "$S/web" || fail "mutable inode isolation check failed (live untouched)"
# Install only shared immutable assets and the accepted Mandarin narration audio
# into the candidate shell; mutable edition files remain independent copies.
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
# Publish the exact verified tutorial packages into the new tree.
python3 -I "$TUTORIAL_VALIDATOR" "$NEWWEB" "$NEW" || fail "installed tutorial package failed post-build validation"
[ "$(sha256 "$S/web/student/cloud.js")" = "$LIVE_CLOUD" ] || fail "live cloud.js changed while building"
[ "$(sha256 "$S/web/student/app.js")" = "$LIVE_APPJS" ] || fail "live app.js changed while building"
[ "$(sha256 "$S/web/version.js")" = "$LIVE_VERSION" ] || fail "live version.js changed while building"
[ "$(sha256 "$S/web/student/index.html")" = "$LIVE_INDEX" ] || fail "live student index.html changed while building"
[ "$(sha256 "$S/app9457.glon")" = "$LIVE_APP" ] || fail "live app9457.glon changed while building"

# ---- backups and stop
mkdir -p "$S/backups"
cp --remove-destination -p "$S/app9457.glon" "$S/app9457.glon.pre-class-enrolment-$TS"
[ -n "$UNIT" ] && systemctl --user stop "$UNIT"
python3 -I - "$S/private-card-accounts/accounts.db" "$S/backups/accounts-pre-class-enrolment-$TS.db" <<'PY'
import sqlite3, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
src = sqlite3.connect(src_path)
dst = sqlite3.connect(dst_path)
src.backup(dst)
src.close()
ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
n = dst.execute("SELECT status, COUNT(*) FROM students GROUP BY status").fetchall()
print("db backup", ok, n)
assert ok == "ok"
dst.close()
db = sqlite3.connect(src_path)
db.execute("DROP TRIGGER IF EXISTS rollback_must_change_guard")
db.execute("DROP TRIGGER IF EXISTS rollback_course_enrolment_guard_ins")
db.execute("DROP TRIGGER IF EXISTS rollback_course_enrolment_guard_upd")
db.execute("DROP TRIGGER IF EXISTS rollback_course_enrolment_guard_del")
db.commit()
db.close()
PY
chmod 600 "$S/backups/accounts-pre-class-enrolment-$TS.db"

# ---- swap and start
cp --remove-destination "$SRC/candidate/app9457.glon" "$S/app9457.glon"
[ "$(stat -c %h "$S/app9457.glon")" = "1" ] || fail "app9457.glon does not have an independent inode"
mv "$S/web" "$S/web.pre-class-enrolment-$TS"
mv "$NEWWEB" "$S/web"
echo "$TS" > "$S/LAST-DEPLOY-class-enrolment"
if [ -n "$UNIT" ]; then
  systemctl --user start "$UNIT"
  sleep 3
  systemctl --user is-active "$UNIT"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/version.js" | grep -o "$NEW" || fail "backend not serving $NEW — run rollback-class-enrolment-01.sh $TS"
  body=$(curl -sk --max-time 10 -X POST -H 'Content-Type: application/x-www-form-urlencoded' --data '' "https://127.0.0.1:$PORT/api/account/password")
  printf '%s' "$body" | grep -q 'login required' || fail "password endpoint missing — rollback-class-enrolment-01.sh $TS"
  curl -sk --max-time 10 -H 'X-Glon-Teacher: 1' "https://127.0.0.1:$PORT/api/teacher/classes" | grep -q 'yue-for-mandarin-01' || fail "class endpoint missing — rollback-class-enrolment-01.sh $TS"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/courses/mandarin/student/curriculum.json" | grep -q 'yue-for-mandarin-01' || fail "Mandarin edition curriculum missing — rollback-class-enrolment-01.sh $TS"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/courses/mandarin/audio/manifest.json" | grep -q 'nar-zh-' || fail "Mandarin edition audio manifest missing — rollback-class-enrolment-01.sh $TS"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/student/tutorial.html" | grep -q "$NEW" || fail "genuine Pilot-12 English tutorial not served — rollback-class-enrolment-01.sh $TS"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/student/tutorial/TESTED-BUILD.json" | grep -q "$NEW" || fail "English TESTED-BUILD.json not served — rollback-class-enrolment-01.sh $TS"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/courses/mandarin/student/tutorial.html" | grep -q "$NEW" || fail "genuine Pilot-12 Mandarin tutorial not served — rollback-class-enrolment-01.sh $TS"
fi
say "deployed $NEW at $TS. Rollback: rollback-class-enrolment-01.sh $TS"

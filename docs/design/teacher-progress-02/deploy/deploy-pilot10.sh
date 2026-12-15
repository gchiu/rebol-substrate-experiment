#!/usr/bin/env bash
# Deploy pilot-10 (TEACHER-PROGRESS-02) to the live classroom behind learn.tungjung.nz.
#
#   deploy-pilot10.sh SRC            # preflight only: checks, prints the plan, changes nothing
#   deploy-pilot10.sh SRC --apply    # deploys
#
# SRC is a folder made from Git (see DEPLOY-ROLLBACK.md):
#   SRC/candidate/           docs/design/teacher-progress-02/candidate from glon-languages-policy
#   SRC/tutorial/            integrations/glon-languages-tutorial from acct-r/runtime
#
# Nothing is deleted. The new web tree is a hard-linked copy of the live one in
# which changed files are replaced (never edited in place), so live files are
# untouched until the folders are swapped by rename. The database schema does
# not change; the database is backed up but not modified.
set -euo pipefail
SRC=$(cd "$1" && pwd); APPLY=${2:-}
# DEPLOY_ROOT / DEPLOY_UNIT / DEPLOY_PORT exist only for rehearsal on a copy
# (DEPLOY_UNIT= empty skips the service stop/start and the smoke test).
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
PORT=${DEPLOY_PORT:-9455}
OLD=20261211-srs9-pilot-09; NEW=20261214-srs9-pilot-10
TS=$(date -u +%Y%m%dT%H%M%SZ)
NEWWEB=$S/web.pilot10-$TS
say() { printf '%s\n' "$*"; }
fail() { say "STOP: $*"; exit 1; }

# ---- preflight
APP09=25327974c5dfb55bb4dc8e2620ee599fc521aacdd8fd020909b82030407d038d
CLOUD09=add76d93440cc68f2efbf0b7aac934dd7cf047f41acd8d1ab01c1dc3892b755e
[ "$(sha256sum < $S/app9457.glon | cut -c1-64)" = $APP09 ] || fail "live app9457.glon is not the recorded pilot-09 file"
[ "$(sha256sum < $S/web/student/cloud.js | cut -c1-64)" = $CLOUD09 ] || fail "live cloud.js is not the recorded pilot-09 file"
grep -q "$OLD" $S/web/version.js || fail "live build is not $OLD"
for f in app9457.glon web/classroom/progress.html web/student/cloud.js web/student/index.html web/student/style.css web/version.js web/sw.js; do
  [ -f "$SRC/candidate/$f" ] || fail "missing $SRC/candidate/$f"
done
grep -q "$NEW" "$SRC/candidate/web/version.js" || fail "candidate version.js is not $NEW"
grep -q "http/listen 9455" "$SRC/candidate/app9457.glon" || fail "candidate app does not listen on 9455"
grep -q "tut-20261214a" "$SRC/tutorial/site/student/tutorial.html" || fail "tutorial is not tut-20261214a"
avail=$(df --output=avail -m /var/tmp | tail -1); [ "$avail" -gt 300 ] || fail "only ${avail} MB free"
say "preflight ok: live $OLD, candidate $NEW, ${avail} MB free"
say "plan: build $NEWWEB; back up DB and app; stop $UNIT; swap app and web; start; smoke test"
[ "$APPLY" = "--apply" ] || { say "dry run: nothing changed"; exit 0; }

# ---- build the new tree beside the live one
cp -al $S/web "$NEWWEB"
for f in classroom/progress.html student/cloud.js student/index.html student/style.css version.js sw.js; do
  cp --remove-destination "$SRC/candidate/web/$f" "$NEWWEB/$f"
done
# the tutorial first, so the build-string pass below also covers its tutorial.html
bash "$SRC/tutorial/tools/install.sh" "$NEWWEB" --apply
# the build string in the other files (sed -i writes a new file, so live links are untouched)
for f in author/index.html classroom/index.html classroom/review.html classroom/substitution.html demo/index.html \
         deploy-meta.json index.html preview.html style.css sw-demo.js student/manifest.webmanifest student/tutorial.html; do
  [ -f "$NEWWEB/$f" ] && sed -i "s/$OLD/$NEW/g" "$NEWWEB/$f"
done
grep -rl "$OLD" "$NEWWEB" --include=*.html --include=*.js --include=*.json --include=*.webmanifest --include=*.css \
  | grep -v -e '/tutorial.bak-' -e 'TESTED-BUILD.json' && fail "old build string left in $NEWWEB (live untouched)" || true
[ "$(sha256sum < $S/web/student/cloud.js | cut -c1-64)" = $CLOUD09 ] || fail "live cloud.js changed while building"

# ---- backups
mkdir -p $S/backups
cp -p $S/app9457.glon $S/app9457.glon.pre-pilot10-$TS
[ -n "$UNIT" ] && systemctl --user stop $UNIT
python3 -I - "$S/private-card-accounts/accounts.db" "$S/backups/accounts-pre-pilot10-$TS.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst)
ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
n = dst.execute("SELECT status, COUNT(*) FROM students GROUP BY status").fetchall()
print("db backup", ok, n); assert ok == "ok"
PY
chmod 600 "$S/backups/accounts-pre-pilot10-$TS.db"

# ---- swap and start
cp --remove-destination "$SRC/candidate/app9457.glon" $S/app9457.glon
mv $S/web $S/web.pre-pilot10-$TS
mv "$NEWWEB" $S/web
echo "$TS" > $S/LAST-DEPLOY-pilot10
if [ -n "$UNIT" ]; then
  systemctl --user start $UNIT
  sleep 3
  systemctl --user is-active $UNIT
  curl -sk --max-time 10 https://127.0.0.1:$PORT/version.js | grep -o "$NEW" || fail "backend not serving $NEW — run rollback-pilot10.sh $TS"
fi
say "deployed $NEW at $TS. Rollback: rollback-pilot10.sh $TS"

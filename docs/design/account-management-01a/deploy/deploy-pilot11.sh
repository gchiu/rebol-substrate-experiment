#!/usr/bin/env bash
# Deploy pilot-11 (GL-LANGUAGES-ACCOUNT-MANAGEMENT-01A) to the live classroom
# behind learn.tungjung.nz.
#
#   deploy-pilot11.sh SRC            # preflight only: checks, prints the plan, changes nothing
#   deploy-pilot11.sh SRC --apply    # deploys
#
# SRC is a folder made from Git (see DEPLOY-ROLLBACK.md):
#   SRC/candidate/           docs/design/account-management-01a/candidate
#   SRC/tutorial/            integrations/glon-languages-tutorial from acct-r/runtime
#                            (design/gpk-2-acct-r), tutorial tut-20261216a
#
# Nothing is deleted. The new web tree is a hard-linked copy of the live one in
# which changed files are replaced (never edited in place), so live files are
# untouched until the folders are swapped by rename. The database is backed up
# with SQLite's backup API and the additive password schema is created by the
# new application at startup. If rollback previously installed the
# rollback_must_change_guard trigger it is dropped before pilot-11 starts.
set -euo pipefail
SRC=$(cd "$1" && pwd); APPLY=${2:-}
# DEPLOY_ROOT / DEPLOY_UNIT / DEPLOY_PORT exist only for rehearsal on a copy
# (DEPLOY_UNIT= empty skips the service stop/start and the smoke test).
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}
UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}
PORT=${DEPLOY_PORT:-9455}
OLD=20261214-srs9-pilot-10; NEW=20261215-srs9-pilot-11
TS=$(date -u +%Y%m%dT%H%M%SZ)
NEWWEB=$S/web.pilot11-$TS
say() { printf '%s\n' "$*"; }
fail() { say "STOP: $*"; exit 1; }

# ---- preflight: live files must be the published pilot-10 baseline
APP10=bd91527c5fc8eef5bc7cff70056d8371d7796682d19ffb2792361ded0a501ce4
CLOUD10=6b33ca56ec4f66fd7a609c384f93a6b1c97745ba05216d579de3539e855757b0
PROGRESS10=8311cabaefb89794446884061bdc34c3680e3815997ebacc3221fe1d77de46ab
INDEX10=3e7924b6695fa83bbc74abc17b889cbf59e2b87ebcb171af1a65e70d08d7a717
STYLE10=28f25ace95efb30afd72ec80a8f1ce5d670858bd9112e8c670d298aa41878666
VERSION10=67471dc8afffceb58eea3234c781fed3565f45646c789409b32953195018d0e5
SW10=a58f849952923dd299fe9fee400b7f42b47846328f00d5e72712aa02233cc443

sha256() { sha256sum < "$1" | cut -c1-64; }
[ "$(sha256 "$S/app9457.glon")" = "$APP10" ] || fail "live app9457.glon is not the published pilot-10 file"
[ "$(sha256 "$S/web/student/cloud.js")" = "$CLOUD10" ] || fail "live cloud.js is not the published pilot-10 file"
[ "$(sha256 "$S/web/classroom/progress.html")" = "$PROGRESS10" ] || fail "live progress.html is not the published pilot-10 file"
[ "$(sha256 "$S/web/student/index.html")" = "$INDEX10" ] || fail "live student index.html is not the published pilot-10 file"
[ "$(sha256 "$S/web/student/style.css")" = "$STYLE10" ] || fail "live student style.css is not the published pilot-10 file"
[ "$(sha256 "$S/web/version.js")" = "$VERSION10" ] || fail "live version.js is not the published pilot-10 file"
[ "$(sha256 "$S/web/sw.js")" = "$SW10" ] || fail "live sw.js is not the published pilot-10 file"
grep -q "$OLD" "$S/web/version.js" || fail "live build is not $OLD"

for f in app9457.glon web/classroom/progress.html web/student/cloud.js web/student/index.html web/student/style.css web/version.js web/sw.js; do
  [ -f "$SRC/candidate/$f" ] || fail "missing $SRC/candidate/$f"
done
grep -q "$NEW" "$SRC/candidate/web/version.js" || fail "candidate version.js is not $NEW"
TUT=tut-20261216a
[ -f "$SRC/tutorial/tools/install.sh" ] || fail "missing $SRC/tutorial (the pilot-11 tutorial)"
grep -q "$TUT" "$SRC/tutorial/site/student/tutorial.html" || fail "tutorial is not $TUT"
grep -q "$NEW" "$SRC/tutorial/site/student/tutorial.html" || fail "tutorial does not name $NEW"
grep -q "http/listen 9455" "$SRC/candidate/app9457.glon" || fail "candidate app does not listen on 9455"
(cd "$SRC/candidate" && sha256sum -c SHA256SUMS >/dev/null) || fail "candidate SHA256SUMS does not match"
avail=$(df --output=avail -m /var/tmp | tail -1); [ "$avail" -gt 300 ] || fail "only ${avail} MB free"
say "preflight ok: live $OLD, candidate $NEW, ${avail} MB free"
say "plan: build $NEWWEB with tutorial $TUT; back up DB and app; stop $UNIT; swap app and web; start; smoke test"
[ "$APPLY" = "--apply" ] || { say "dry run: nothing changed"; exit 0; }

# ---- build the new tree beside the live one
[ ! -e "$NEWWEB" ] || fail "$NEWWEB already exists"
cp -al "$S/web" "$NEWWEB"
for f in classroom/progress.html student/cloud.js student/index.html student/style.css version.js sw.js; do
  cp --remove-destination "$SRC/candidate/web/$f" "$NEWWEB/$f"
done
# The pilot-11 tutorial (release gate G13), installed before the build-string
# pass; install.sh moves the old tutorial aside inside NEWWEB, never in live.
bash "$SRC/tutorial/tools/install.sh" "$NEWWEB" --apply
grep -q "$TUT" "$NEWWEB/student/tutorial.html" || fail "tutorial $TUT not installed in $NEWWEB (live untouched)"
# Build string in the remaining static pages (sed -i writes a new file, so
# live hard links are untouched).
for f in author/index.html classroom/index.html classroom/review.html classroom/substitution.html demo/index.html \
         deploy-meta.json index.html preview.html style.css sw-demo.js student/manifest.webmanifest student/tutorial.html; do
  [ -f "$NEWWEB/$f" ] && sed -i "s/$OLD/$NEW/g" "$NEWWEB/$f"
done
if grep -rl "$OLD" "$NEWWEB" --include=*.html --include=*.js --include=*.json --include=*.webmanifest --include=*.css \
  | grep -v -e '/tutorial.bak-' -e 'TESTED-BUILD.json'; then
  fail "old build string left in $NEWWEB (live untouched)"
fi
[ "$(sha256 "$S/web/student/cloud.js")" = "$CLOUD10" ] || fail "live cloud.js changed while building"
[ "$(sha256 "$S/app9457.glon")" = "$APP10" ] || fail "live app9457.glon changed while building"

# ---- backups and stop
mkdir -p "$S/backups"
cp -p "$S/app9457.glon" "$S/app9457.glon.pre-pilot11-$TS"
[ -n "$UNIT" ] && systemctl --user stop "$UNIT"
python3 -I - "$S/private-card-accounts/accounts.db" "$S/backups/accounts-pre-pilot11-$TS.db" <<'PY'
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
# A prior rollback may have installed the safe guard trigger.  Remove it so
# pilot-11 can issue temporary-password sessions again.
db = sqlite3.connect(src_path)
db.execute("DROP TRIGGER IF EXISTS rollback_must_change_guard")
db.commit()
db.close()
PY
chmod 600 "$S/backups/accounts-pre-pilot11-$TS.db"

# ---- swap and start
cp --remove-destination "$SRC/candidate/app9457.glon" "$S/app9457.glon"
mv "$S/web" "$S/web.pre-pilot11-$TS"
mv "$NEWWEB" "$S/web"
echo "$TS" > "$S/LAST-DEPLOY-pilot11"
if [ -n "$UNIT" ]; then
  systemctl --user start "$UNIT"
  sleep 3
  systemctl --user is-active "$UNIT"
  curl -sk --max-time 10 "https://127.0.0.1:$PORT/version.js" | grep -o "$NEW" || fail "backend not serving $NEW — run rollback-pilot11.sh $TS"
  body=$(curl -sk --max-time 10 -X POST -H 'Content-Type: application/x-www-form-urlencoded' --data '' "https://127.0.0.1:$PORT/api/account/password")
  printf '%s' "$body" | grep -q 'login required' || fail "new /api/account/password route not active — run rollback-pilot11.sh $TS"
fi
say "deployed $NEW at $TS. Rollback: rollback-pilot11.sh $TS"

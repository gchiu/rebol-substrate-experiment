#!/usr/bin/env bash
# GL-LANG-OPS-JAN27 move the live classroom out of /var/tmp into persistent storage.
#
#   migrate_storage.sh plan     CONFIG    show what would happen; changes nothing
#   migrate_storage.sh migrate  CONFIG    copy, cut over, verify (auto-reverts on failure)
#   migrate_storage.sh rollback CONFIG    return to the old location, carrying the
#                                         database forward (no progress is lost)
#
# CONFIG is a shell file setting (production values in storage/production.conf):
#   OLD_STAGE    current classroom directory (/var/tmp/glon-card-accounts-stage)
#   OLD_RUNTIME  current runtime directory   (/var/tmp/glon-srs9-runtime)
#   CERT_DIR     directory holding the app's --http-cert
#   NEW          new persistent root          (/home/graham/glon-languages-prod)
#   UNIT_DIR     directory of the app and Caddy unit files
#   APP_UNIT, CADDY_UNIT   unit names
#   CHECK_URL, CHECK_RESOLVE   end-to-end check (curl --resolve form)
#   INCLUDE_BACKUPS=1      also hard-link the existing deployment backups
#
# Nothing is deleted. The old directory stays in place; its database is made
# read-only after cut-over so nothing can write to the stale copy by mistake.
# Static files are hard-linked (same filesystem: no extra space, and the
# /var/tmp cleanup removing the old names cannot touch the new ones). The
# database is copied with the SQLite backup API while the app is stopped.
set -euo pipefail
MODE=${1:?plan|migrate|rollback}; CONF=${2:?config file}
# shellcheck disable=SC1090
. "$CONF"
: "${OLD_STAGE:?}" "${OLD_RUNTIME:?}" "${CERT_DIR:?}" "${NEW:?}" "${UNIT_DIR:?}" "${APP_UNIT:?}" "${CADDY_UNIT:?}" "${CHECK_URL:?}" "${CHECK_RESOLVE:?}"
SYSTEMCTL=${SYSTEMCTL:-systemctl --user}
CADDY=${CADDY:-$HOME/.local/bin/caddy}
DBREL=private-card-accounts/accounts.db
MIG="$NEW/migration"
now_ms() { date +%s%3N; }
say() { printf '%s %s\n' "$(date -u +%H:%M:%S)" "$*"; }
check() {   # end-to-end: edge -> accounts Caddy -> app
  local i
  for i in $(seq 1 60); do
    [ "$(curl -sk --max-time 3 -o /dev/null -w '%{http_code}' --resolve "$CHECK_RESOLVE" "$CHECK_URL")" = 200 ] && return 0
    sleep 0.5
  done
  return 1
}
subst() {   # old paths -> new paths
  sed -e "s#$OLD_RUNTIME#$NEW/runtime#g" -e "s#$CERT_DIR#$NEW/tls#g" -e "s#$OLD_STAGE#$NEW#g" "$1"
}
dbcopy() {  # dbcopy SRC DST : online backup, integrity check, row counts must match
  python3 - "$1" "$2" <<'EOF'
import sqlite3, sys, json
s = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True, timeout=30)
d = sqlite3.connect(sys.argv[2]); s.backup(d); d.execute("PRAGMA journal_mode=WAL"); d.commit()
def counts(c):
    t = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    return {x: c.execute(f'SELECT COUNT(*) FROM "{x}"').fetchone()[0] for x in t}
a, b = counts(s), counts(d)
ic = d.execute("PRAGMA integrity_check").fetchone()[0]
print(json.dumps({"integrity": ic, "rows_match": a == b, "students": b.get("students"), "lesson_rows": b.get("student_lessons")}))
sys.exit(0 if ic == "ok" and a == b else 1)
EOF
}

APPF="$UNIT_DIR/$APP_UNIT"; CADF="$UNIT_DIR/$CADDY_UNIT"
case $MODE in
plan)
  echo "== $APP_UNIT after migration"; subst "$APPF" | sed -e "s#$NEW/server.log#$NEW/logs/server.log#g" | grep -E "WorkingDirectory|ExecStart|Standard"
  echo "== $CADDY_UNIT after migration"; subst "$CADF" | sed -e "s#$NEW/caddy.log#$NEW/logs/caddy.log#g" | grep -E "Environment|ExecStart|Standard"
  echo "== Caddyfile lines that change"; diff <(cat "$OLD_STAGE/Caddyfile") <(subst "$OLD_STAGE/Caddyfile" | sed -e "s#$NEW/access.log#$NEW/logs/access.log#g") | grep '^>' || echo "(none)"
  echo "== space"; du -sh "$OLD_STAGE/$DBREL" "$OLD_STAGE/web" "$OLD_STAGE/caddy-data" 2>/dev/null
  [ "${INCLUDE_BACKUPS:-0}" = 1 ] && du -sh "$OLD_STAGE/backups"
  df -h "$(dirname "$NEW")" | tail -1
  [ -e "$NEW" ] && echo "WARNING: $NEW already exists"
  exit 0 ;;

migrate)
  [ -e "$NEW" ] && { echo "refusing: $NEW exists"; exit 1; }
  [ -e "$OLD_STAGE/MIGRATED-TO" ] && { echo "refusing: already migrated ($(cat "$OLD_STAGE/MIGRATED-TO"))"; exit 1; }
  $SYSTEMCTL is-active -q "$APP_UNIT" && $SYSTEMCTL is-active -q "$CADDY_UNIT" || { echo "units not active"; exit 1; }
  check || { echo "pre-check failed: $CHECK_URL"; exit 1; }
  T0=$(now_ms); STAMP=$(date -u +%Y%m%dT%H%M%SZ)
  umask 027
  mkdir -p "$NEW" "$MIG" "$NEW/private-card-accounts" "$NEW/logs"
  chmod 700 "$NEW/private-card-accounts"
  say "copy runtime, app, config and TLS"
  cp -a "$OLD_RUNTIME" "$NEW/runtime"
  cp -a "$CERT_DIR" "$NEW/tls"; chmod 700 "$NEW/tls"
  for f in "$OLD_STAGE"/app9457.glon "$OLD_STAGE"/LAST-* "$OLD_STAGE"/RUNTIME-DEPLOY-*.json "$OLD_STAGE"/README*; do
    [ -e "$f" ] && cp -a "$f" "$NEW/"
  done
  cp -a "$OLD_STAGE/edge" "$NEW/edge" 2>/dev/null || true
  cp -a "$OLD_STAGE/caddy-data" "$NEW/caddy-data"
  say "hard-link web files"
  cp -al "$OLD_STAGE/web" "$NEW/web"
  if [ "${INCLUDE_BACKUPS:-0}" = 1 ] && [ -d "$OLD_STAGE/backups" ]; then cp -al "$OLD_STAGE/backups" "$NEW/backups"; fi
  for f in "$OLD_STAGE"/private-card-accounts/*; do
    case $f in *.db|*.db-wal|*.db-shm) ;; *) cp -a "$f" "$NEW/private-card-accounts/";; esac
  done
  say "prepare unit files and Caddyfile"
  cp -a "$APPF" "$MIG/$APP_UNIT.pre-migration"; cp -a "$CADF" "$MIG/$CADDY_UNIT.pre-migration"
  cp -a "$OLD_STAGE/Caddyfile" "$MIG/Caddyfile.pre-migration"
  subst "$APPF" | sed -e "s#$NEW/server.log#$NEW/logs/server.log#g" > "$MIG/$APP_UNIT"
  subst "$CADF" | sed -e "s#$NEW/caddy.log#$NEW/logs/caddy.log#g" > "$MIG/$CADDY_UNIT"
  subst "$OLD_STAGE/Caddyfile" | sed -e "s#$NEW/access.log#$NEW/logs/access.log#g" > "$NEW/Caddyfile"
  XDG_DATA_HOME="$NEW/caddy-data/data" XDG_CONFIG_HOME="$NEW/caddy-data/config" \
    "$CADDY" validate --config "$NEW/Caddyfile" --adapter caddyfile >"$MIG/caddy-validate.log" 2>&1 \
    || { echo "new Caddyfile does not validate; nothing changed (see $MIG/caddy-validate.log)"; exit 1; }
  if grep -q -E "$OLD_STAGE|$OLD_RUNTIME" "$MIG/$APP_UNIT" "$MIG/$CADDY_UNIT" "$NEW/Caddyfile"; then
    echo "old paths remain after substitution; nothing changed"; exit 1
  fi
  T1=$(now_ms)
  say "cut-over: stop app"
  revert() {
    say "REVERTING: restoring unit files, old database untouched"
    cp -a "$MIG/$APP_UNIT.pre-migration" "$APPF"; cp -a "$MIG/$CADDY_UNIT.pre-migration" "$CADF"
    $SYSTEMCTL daemon-reload; $SYSTEMCTL restart "$CADDY_UNIT"; $SYSTEMCTL start "$APP_UNIT"
    check && say "reverted; service restored from the old location" || say "REVERT CHECK FAILED: run rollback"
    exit 1
  }
  $SYSTEMCTL stop "$APP_UNIT"
  T2=$(now_ms)
  dbcopy "$OLD_STAGE/$DBREL" "$NEW/$DBREL" > "$MIG/dbcopy.json" || revert
  chmod 600 "$NEW/$DBREL"
  cp "$MIG/$APP_UNIT" "$APPF"; cp "$MIG/$CADDY_UNIT" "$CADF"
  $SYSTEMCTL daemon-reload
  $SYSTEMCTL restart "$CADDY_UNIT"
  $SYSTEMCTL start "$APP_UNIT"
  check || revert
  T3=$(now_ms)
  chmod a-w "$OLD_STAGE/$DBREL"
  echo "$NEW $STAMP" > "$OLD_STAGE/MIGRATED-TO"
  python3 - "$MIG/MIGRATION.json" <<EOF
import json, sys
json.dump({"stamp": "$STAMP", "old": "$OLD_STAGE", "runtime_old": "$OLD_RUNTIME", "new": "$NEW",
           "prepare_ms": $((T1 - T0)), "downtime_ms": $((T3 - T2)), "stop_ms": $((T2 - T1)),
           "db": json.load(open("$MIG/dbcopy.json"))}, open(sys.argv[1], "w"), indent=1)
EOF
  cat "$MIG/MIGRATION.json"; echo MIGRATE_OK ;;

rollback)
  [ -f "$MIG/$APP_UNIT.pre-migration" ] || { echo "no migration record in $MIG"; exit 1; }
  T0=$(now_ms)
  $SYSTEMCTL stop "$APP_UNIT"
  chmod u+w "$OLD_STAGE/$DBREL"
  # carry progress made since the migration back to the old location
  STAMP=$(date -u +%Y%m%dT%H%M%SZ)
  mv "$OLD_STAGE/$DBREL" "$OLD_STAGE/$DBREL.pre-rollback-$STAMP"
  for x in -wal -shm; do [ -e "$OLD_STAGE/$DBREL$x" ] && mv "$OLD_STAGE/$DBREL$x" "$OLD_STAGE/$DBREL$x.pre-rollback-$STAMP"; done
  dbcopy "$NEW/$DBREL" "$OLD_STAGE/$DBREL" > "$MIG/rollback-dbcopy.json"
  cp -a "$MIG/$APP_UNIT.pre-migration" "$APPF"; cp -a "$MIG/$CADDY_UNIT.pre-migration" "$CADF"
  $SYSTEMCTL daemon-reload; $SYSTEMCTL restart "$CADDY_UNIT"; $SYSTEMCTL start "$APP_UNIT"
  check || { echo "ROLLBACK CHECK FAILED"; exit 1; }
  echo "rolled back $STAMP" >> "$OLD_STAGE/MIGRATED-TO"; mv "$OLD_STAGE/MIGRATED-TO" "$OLD_STAGE/MIGRATED-TO.rolled-back-$STAMP"
  chmod a-w "$NEW/$DBREL"
  T1=$(now_ms)
  cat "$MIG/rollback-dbcopy.json"; echo "rollback downtime_ms $((T1 - T0))"; echo ROLLBACK_OK ;;
esac

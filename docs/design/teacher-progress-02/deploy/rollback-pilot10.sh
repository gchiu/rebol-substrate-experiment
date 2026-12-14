#!/usr/bin/env bash
# Roll the live classroom back from pilot-10 to pilot-09.
#   rollback-pilot10.sh TS     (TS from deploy-pilot10.sh, also in LAST-DEPLOY-pilot10)
# Restores the pilot-09 app and web tree by rename. The database is NOT restored:
# pilot-10 does not change the schema, and restoring the backup would lose student
# progress saved since the deploy. Nothing is deleted; the pilot-10 tree is kept
# as web.failed-pilot10-TS for diagnosis.
set -euo pipefail
TS=${1:?usage: rollback-pilot10.sh TS}
S=${DEPLOY_ROOT:-/var/tmp/glon-card-accounts-stage}; UNIT=${DEPLOY_UNIT-glon-accounts-staging.service}; PORT=${DEPLOY_PORT:-9455}
[ -f $S/app9457.glon.pre-pilot10-$TS ] && [ -d $S/web.pre-pilot10-$TS ] || { echo "no pilot-09 backup for $TS"; exit 1; }
[ -n "$UNIT" ] && systemctl --user stop $UNIT
cp --remove-destination $S/app9457.glon.pre-pilot10-$TS $S/app9457.glon
mv $S/web $S/web.failed-pilot10-$TS
mv $S/web.pre-pilot10-$TS $S/web
[ "$(sha256sum < $S/app9457.glon | cut -c1-64)" = 25327974c5dfb55bb4dc8e2620ee599fc521aacdd8fd020909b82030407d038d ] && echo "app is pilot-09"
grep -q 20261211-srs9-pilot-09 $S/web/version.js && echo "web tree is pilot-09"
if [ -n "$UNIT" ]; then
  systemctl --user start $UNIT
  sleep 3
  systemctl --user is-active $UNIT
  curl -sk --max-time 10 https://127.0.0.1:$PORT/version.js | grep -o 20261211-srs9-pilot-09 && echo "backend serving pilot-09"
fi

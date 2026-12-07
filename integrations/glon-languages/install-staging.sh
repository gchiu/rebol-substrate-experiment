#!/bin/sh
# Build an isolated staging web tree from the published Glon Languages tree.
#   sh install-staging.sh APP_DIR STAGE_DIR
# APP_DIR is the deployed tree (read only for this script).  STAGE_DIR is
# recreated.  The live service is not touched.
set -eu

APP=${1:-/home/graham/glon-languages}
STAGE=${2:-/var/tmp/glon-languages-acct-r4-stage}
HERE=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
ACCT=$(CDPATH= cd -- "$HERE/../.." && pwd)

[ -d "$APP/web" ] || { echo "missing $APP/web" >&2; exit 2; }

rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -a "$APP/web" "$STAGE/web"
mkdir -p "$STAGE/private"
cp "$HERE/student/cloud.js" "$STAGE/web/student/cloud.js"
cp "$HERE/classroom/progress.html" "$STAGE/web/classroom/progress.html"
patch -p1 -d "$STAGE/web" < "$HERE/patches/index.html.patch"
patch -p1 -d "$STAGE/web" < "$HERE/patches/app.js.patch"
patch -p1 -d "$STAGE/web" < "$HERE/patches/classroom-index.html.patch"
patch -p1 -d "$STAGE/web" < "$HERE/patches/sw.js.patch"

mkdir -p "$STAGE/deploy"
cp "$APP/deploy/Caddyfile.template" "$STAGE/deploy/Caddyfile.template"
patch -p1 -d "$STAGE" < "$HERE/patches/Caddyfile.template.patch"

cp "$ACCT/apps/glon-languages-accounts/app.glon" "$STAGE/app.glon"
cp "$ACCT/apps/glon-languages-accounts/README.md" "$STAGE/README.acct-r4.md"

echo "staging tree: $STAGE"
echo "web root:     $STAGE/web"
echo "private:      $STAGE/private"
echo "app:          $STAGE/app.glon (change http/listen 8443 if needed)"
echo "caddy:        $STAGE/deploy/Caddyfile.template"

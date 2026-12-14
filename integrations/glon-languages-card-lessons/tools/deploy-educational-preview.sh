#!/bin/sh
# Publish a prepared web root to the shared educational-preview release and
# verify the served build and resources.
#
# Usage:
#   tools/deploy-educational-preview.sh /path/to/prepared/web
#
# Environment:
#   PREVIEW_AUTH        Basic auth for the internal loopback preview (default canto:test)
#   PREVIEW_TRUST_AUTH  Basic auth for the trusted preview.canto.tungjung.nz URL (if available)
#   PREVIEW_LOOPBACK    Internal loopback preview URL (default https://127.0.0.1:9466)
# Browser-facing URLs are always https://preview.canto.tungjung.nz (trusted 443);
# loopback/high-port checks are internal operations only.
#   PREVIEW_KEEP        Number of old releases to retain (default 3)
#   PREVIEW_LESSON_COUNT Expected curriculum lesson count (default 50)
set -eu

WEB_DIR=${1:?usage: deploy-educational-preview.sh /path/to/prepared/web}
PREVIEW_AUTH=${PREVIEW_AUTH:-canto:test}
PREVIEW_KEEP=${PREVIEW_KEEP:-3}
CUR=/var/tmp/glon-fsi-preview-current
RELROOT=/var/tmp/glon-fsi-preview-releases
TRUSTED=https://preview.canto.tungjung.nz
PORT9466=${PREVIEW_LOOPBACK:-https://127.0.0.1:9466}

[ -f "$WEB_DIR/version.js" ] || { echo "missing $WEB_DIR/version.js" >&2; exit 2; }
BUILD=$(sed -n 's/.*__GLON_BUILD__ = "\([^"]*\)".*/\1/p' "$WEB_DIR/version.js" | head -1)
[ -n "$BUILD" ] || { echo "cannot read build identifier" >&2; exit 2; }
REL="$RELROOT/$BUILD"

mkdir -p "$RELROOT"
if [ "$(readlink -f "$WEB_DIR")" = "$(readlink -f "$REL" 2>/dev/null || true)" ]; then
  echo "source is already the active release; nothing to copy"
else
  tmp="$REL.tmp.$$"
  rm -rf "$tmp"
  mkdir -p "$tmp"
  cp -a "$WEB_DIR/." "$tmp/"
  rm -rf "$REL"
  mv "$tmp" "$REL"
fi

# Atomically repoint the single authoritative root.
ln -sfn "$REL" "$CUR.tmp.$$"
mv -Tf "$CUR.tmp.$$" "$CUR"

# Trusted-hostname and 9466 preview roots both follow the same release.
for link in /var/tmp/glon-fsi-intermediate-preview-web /var/tmp/glon-fsi-fsi28-preview-web; do
  if [ -e "$link" ] && [ ! -L "$link" ]; then
    mv "$link" "$link.pre-authoritative-$(date -u +%Y%m%dT%H%M%SZ)"
  fi
  ln -sfn "$CUR" "$link"
done

# Retain a bounded number of releases.
ls -1dt "$RELROOT"/* 2>/dev/null | tail -n +$((PREVIEW_KEEP + 1)) | while read -r old; do
  [ "$old" = "$REL" ] || rm -rf "$old"
done

verify_url() {
  base=$1
  auth=$2
  label=$3
  curl_args="-sk"
  [ -n "$auth" ] && curl_args="$curl_args -u $auth"
  got=$(curl $curl_args "$base/version.js" | sed -n 's/.*__GLON_BUILD__ = "\([^"]*\)".*/\1/p' | head -1)
  [ "$got" = "$BUILD" ] || { echo "$label build mismatch: $got != $BUILD" >&2; return 1; }
  for rel in version.js sw.js student/curriculum.json host.js style.css \
             bundles/fsi-original-25-day-01.glon narration/fsi-original-25-day-01.json; do
    local_sha=$(sha256sum "$CUR/$rel" | awk '{print $1}')
    remote_sha=$(curl $curl_args "$base/$rel" | sha256sum | awk '{print $1}')
    [ "$local_sha" = "$remote_sha" ] || { echo "$label hash mismatch: $rel" >&2; return 1; }
  done
  count=$(curl $curl_args "$base/student/curriculum.json" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(sum(len(u.get("lessons",[])) for u in d.get("units",[])))')
  expected=${PREVIEW_LESSON_COUNT:-50}
  [ "$count" = "$expected" ] || { echo "$label lesson count: $count (expected $expected)" >&2; return 1; }
  echo "$label OK: $BUILD, $count lessons"
}

echo "active root: $CUR -> $(readlink "$CUR")"
verify_url "$PORT9466" "$PREVIEW_AUTH" "internal-loopback"
if [ -n "${PREVIEW_TRUST_AUTH:-}" ]; then
  verify_url "$TRUSTED" "$PREVIEW_TRUST_AUTH" "trusted-hostname"
else
  code=$(curl -sS -o /dev/null -w '%{http_code}' "$TRUSTED/version.js" || true)
  if [ "$code" = "401" ]; then
    echo "trusted-hostname (https://preview.canto.tungjung.nz): authentication not supplied; skipped (401 preserved)" >&2
  else
    echo "trusted-hostname: unexpected status $code without credentials" >&2
    exit 1
  fi
fi

#!/usr/bin/env bash
# Copy the student tutorial into a deployed web root.
#
#   install.sh WEB_ROOT          # dry run: shows what would change
#   install.sh WEB_ROOT --apply  # copies, after backing up the current files
#
# WEB_ROOT is the folder that contains student/ (for example the accounts
# staging web/ folder behind learn.tungjung.nz, or a preview release folder).
# Only student/tutorial.html and student/tutorial/ are touched.  The previous
# tutorial is moved to student/tutorial.bak-<UTC time>/ and nothing is deleted.
# Asset URLs carry ?v=tut-20261211, so the service worker fetches the new files
# without a player build bump; tutorial.html itself is fetched network-first.
set -euo pipefail
WEB=$1 MODE=${2:-}
SRC=$(cd "$(dirname "$0")/../site/student" && pwd)
[ -d "$WEB/student" ] || { echo "no student/ folder in $WEB" >&2; exit 1; }
echo "source: $SRC"
echo "target: $WEB/student"
(cd "$SRC" && find tutorial.html tutorial -type f | sort) | while read -r f; do
  if [ -f "$WEB/student/$f" ] && cmp -s "$SRC/$f" "$WEB/student/$f"; then s=same; elif [ -f "$WEB/student/$f" ]; then s=changed; else s=new; fi
  printf '%-8s %s\n' "$s" "$f"
done
if [ "$MODE" != "--apply" ]; then echo "dry run; add --apply to install"; exit 0; fi
BAK="$WEB/student/tutorial.bak-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BAK"
[ -f "$WEB/student/tutorial.html" ] && mv "$WEB/student/tutorial.html" "$BAK/"
[ -d "$WEB/student/tutorial" ] && mv "$WEB/student/tutorial" "$BAK/"
cp -r "$SRC/tutorial.html" "$SRC/tutorial" "$WEB/student/"
echo "installed; previous tutorial kept in $BAK"
sha256sum "$WEB/student/tutorial.html"

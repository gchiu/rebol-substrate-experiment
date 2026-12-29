#!/bin/sh
# build.sh -- one application file for the unmodified host, which loads one
set -e
cd "$(dirname "$0")"
mkdir -p build
join() { echo '['; sed 's/^\[$/do [/' "$@"; echo ']'; }
join metrics.glon tests/nothing.glon > build/metrics_test.glon
[ ! -f app.glon ] || join metrics.glon app.glon > build/face_app.glon

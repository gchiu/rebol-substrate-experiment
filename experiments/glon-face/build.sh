#!/bin/sh
# build.sh -- one application file each for the unmodified host, which loads one:
# face_app.glon measures, mark_app.glon is for placing the points by hand
set -e
cd "$(dirname "$0")"
mkdir -p build
join() { echo '['; sed 's/^\[$/do [/' "$@"; echo ']'; }
join metrics.glon tests/nothing.glon > build/metrics_test.glon
join metrics.glon mode/measure.glon app.glon > build/face_app.glon
join metrics.glon mode/mark.glon mark.glon app.glon > build/mark_app.glon

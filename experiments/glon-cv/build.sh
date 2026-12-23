#!/bin/sh
# build.sh -- contour.intent + cv.glon + app.glon -> contour_app.glon,
# one application file for the unmodified host (it loads one).
set -e
cd "$(dirname "$0")"
mkdir -p build
# the routines whose loops touch every pixel are compiled to masm; the rest
# run once a line or once a border pixel and stay ordinary Glon: the Intent
# stack leaves 935 code cells and all of them would need more (README.md)
PLAIN=cv/left-pixel,cv/right-pixel,cv/up-pixel,cv/down-pixel,cv/chain-code,cv/next,cv/mark,cv/trace
python3 tools/intentc.py --plain=$PLAIN contour.intent > build/contour.glon
join() { echo '['; sed 's/^\[$/do [/' build/contour.glon cv.glon "$@"; echo ']'; }
join app.glon > contour_app.glon
join tests/words.glon app.glon > build/contour_test.glon
python3 tools/intentc.py --sizes --plain=$PLAIN contour.intent

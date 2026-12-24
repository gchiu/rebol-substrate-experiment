#!/bin/sh
# build.sh -- one application file each for the unmodified host (it loads one):
#   common.intent + contour.intent + pgm.glon + cv.glon + app.glon         -> contour_app.glon
#   common.intent + hough.intent + trig.glon + pgm.glon + hough.glon + hough_ui.glon -> hough_app.glon
set -e
cd "$(dirname "$0")"
mkdir -p build
# the routines whose loops touch every pixel are compiled to masm as far as the
# 935 code cells that the Intent stack leaves allow; the rest are ordinary
# Glon (README.md)
CONTOUR=cv/left-pixel,cv/right-pixel,cv/up-pixel,cv/down-pixel,cv/chain-code,cv/next,cv/mark,cv/trace
HOUGH=cv/threshold,cv/find,cv/scale,cv/largest,cv/grey-votes,cv/at-least,cv/peak?,cv/lines
python3 tools/intentc.py --plain=$CONTOUR common.intent contour.intent > build/contour.glon
python3 tools/intentc.py --plain=$HOUGH common.intent hough.intent > build/hough.glon
join() { echo '['; sed 's/^\[$/do [/' "$@"; echo ']'; }
join build/contour.glon pgm.glon cv.glon app.glon > contour_app.glon
join build/contour.glon pgm.glon cv.glon tests/words.glon app.glon > build/contour_test.glon
join build/hough.glon trig.glon pgm.glon hough.glon hough_ui.glon > hough_app.glon
join build/hough.glon trig.glon pgm.glon hough.glon tests/hough_words.glon hough_ui.glon > build/hough_test.glon
for app in contour hough; do
    echo "$app: code cells"
    plain=$CONTOUR; [ $app = contour ] || plain=$HOUGH
    python3 tools/intentc.py --sizes --plain=$plain common.intent $app.intent | grep -v ' Glon$'
done

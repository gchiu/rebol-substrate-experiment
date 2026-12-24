#!/bin/sh
# build.sh -- one application file each for the unmodified host (it loads one):
#   common.method + contour.method + pgm.glon + draw.glon + cv.glon + app.glon -> contour_app.glon
#   common.method + hough.method + trig.glon + pgm.glon + draw.glon + hough.glon + hough_ui.glon -> hough_app.glon
set -e
cd "$(dirname "$0")"
mkdir -p build
# the routines whose loops touch every pixel are compiled to masm as far as the
# 935 code cells that the Intent stack leaves allow; the rest are ordinary
# Glon (README.md)
CONTOUR=cv/chain-code,cv/next,cv/mark,cv/trace
HOUGH=cv/peak,cv/cross
python3 tools/methodc.py --plain=$CONTOUR common.method contour.method > build/contour.glon
python3 tools/methodc.py --plain=$HOUGH common.method hough.method > build/hough.glon
join() { echo '['; sed 's/^\[$/do [/' "$@"; echo ']'; }
join build/contour.glon pgm.glon draw.glon cv.glon app.glon > contour_app.glon
join build/contour.glon pgm.glon draw.glon cv.glon tests/words.glon app.glon > build/contour_test.glon
join build/hough.glon trig.glon pgm.glon draw.glon hough.glon hough_ui.glon > hough_app.glon
join build/hough.glon trig.glon pgm.glon draw.glon hough.glon tests/hough_words.glon hough_ui.glon > build/hough_test.glon
for app in contour hough; do
    echo "$app: code cells"
    plain=$CONTOUR; [ $app = contour ] || plain=$HOUGH
    python3 tools/methodc.py --sizes --plain=$plain common.method $app.method | grep -v ' Glon$'
done

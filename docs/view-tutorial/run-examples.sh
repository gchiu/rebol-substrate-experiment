#!/bin/bash
# Render every tutorial example with the existing View launcher (SDL dummy
# driver: no window opens) and save a screenshot of its first frame.
#
#   bash run-examples.sh            # all examples
#   bash run-examples.sh 06-table   # one example
#
# To open an example in a real window instead, run from <repo>/view:
#   ./build/glon_demo_1m --root .. --vocab-vid --app <path>/examples/06-table.glon
# (add --windows for 11-windows; build it first with make -C view build/glon_demo_1m)
T="$(cd "$(dirname "$0")" && pwd)"
REPO=${GLON_REPO:?set GLON_REPO to a checkout of the ci/glon-core-ci-3 branch}
cd "$REPO/view" || exit 2
make --no-print-directory build/glon_demo_1m build/glon_demo_4m > /dev/null || exit 2
mkdir -p "$T/shots"
export SDL_VIDEODRIVER=dummy
size() {
    case "$1" in
        01-hello) echo "620 200" ;;   02-layout) echo "760 560" ;;   03-text-input) echo "640 420" ;;
        04-check-choice) echo "620 330" ;;  05-dropdown-list) echo "620 330" ;;  06-table) echo "720 330" ;;
        07-tabs) echo "640 360" ;;    08-buttons-styles) echo "820 420" ;;  09-forms) echo "640 360" ;;
        10-drawing) echo "560 320" ;; 11-windows) echo "560 220" ;;  12-component) echo "620 260" ;;
        *) echo "700 480" ;;
    esac
}
fail=0
for f in "$T"/examples/${1:-*}.glon; do
    n=$(basename "$f" .glon); set -- $(size "$n")
    extra=""; bin=glon_demo_1m
    [ "$n" = 11-windows ] && { extra="--windows"; bin=glon_demo_4m; }
    if ./build/$bin --root .. --vocab-vid $extra --app "$f" --width "$1" --height "$2" \
           --screenshot "$T/shots/$n.png" > "$T/shots/$n.log" 2>&1; then
        echo "ok    $n"
    else
        echo "FAIL  $n (see shots/$n.log)"; fail=1
    fi
done
exit $fail

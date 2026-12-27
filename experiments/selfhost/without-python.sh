#!/bin/sh
# without-python.sh SOURCE WORK [FAULT] -- build-all.sh where no Python can run, and every program that is started is written down.
# SOURCE: a source tree, or a .tar.gz or .tar of one.  WORK must not exist.  Linux and WSL; needs root, or user namespaces, and strace.
#
# In a mount namespace of its own every Python program and library on the computer is covered by a program that only fails, and that is tried out first; names
# that the computer does not have are given to it too, first in the PATH, since a shell that finds no such file leaves no trace.  So a build that needs
# Python fails, and one that only tries it is found: the program that is there instead writes down each time that it is started, also for a script whose first line
# names Python, wherever that script is and if it is gone afterwards.  And in the trace: any start, or attempt at one, of a program whose name has python or pypy in it, or of a script whose
# first line has, and any .exe, since on WSL a Windows Python could run.  Passes only if build-all.sh does (which wants every file, freshly made) and nothing is found.
#
# FAULT: one of those below is put into a copy of the sources first, and then this must not pass.  all-faults: each in turn, only as far as each needs.
set -u
FAULTS="swallowed path script relative gone env needed changed unmade exe"
[ $# -ge 2 ] || { sed -n '2,3s/^# //p' "$0" >&2; exit 2; }
H=$(cd "$(dirname "$0")" && pwd)
if [ "${3:-}" = all-faults ]; then
    bad=0; mkdir -p "$2" || exit 1
    # each must be noticed for what it is
    reason() { case $1 in needed) echo 'build-all.sh: compiler' ;; changed) echo 'build-all.sh: ' ;; unmade) echo 'build-all.sh: .*missing' ;; exe) echo 'started or tried: .*helper.exe' ;; script) echo 'Python was called: .*helper' ;; relative) echo 'Python was called: .*tool' ;; gone) echo 'Python was called: .*helper' ;; *) echo 'Python was called: .*python3' ;; esac; }
    for f in $FAULTS; do if sh "$0" "$1" "$2/$f" $f > "$2/$f.txt" 2>&1; then echo "$f: NOT NOTICED"; bad=1; elif grep -q "^NOT PASSED: $(reason $f)" "$2/$f.txt"; then echo "$f: noticed: $(sed -n 's/^NOT PASSED: //p' "$2/$f.txt" | head -1 | cut -c1-150)"; else echo "$f: DID NOT GET TO THE END: $(tail -1 "$2/$f.txt")"; bad=1; fi; done
    exit $bad
fi
if [ "${WITHOUT_PYTHON_INSIDE:-}" != yes ]; then
    [ ! -e "$2" ] || { echo "$2 exists already" >&2; exit 2; }
    for t in strace unshare; do command -v $t > /dev/null || { echo "needs $t" >&2; exit 2; }; done
    mkdir -p "$2/source" "$2/empty"; W=$(cd "$2" && pwd); printf '#!/bin/sh\necho "$0 $*" >> "%s/called"\necho "there is no Python here" >&2\nexit 127\n' "$W" > "$W/nothing"; chmod 755 "$W/nothing"
    mkdir "$W/first"; for p in python python2 python3 pypy pypy3 python3.6 python3.7 python3.8 python3.9 python3.10 python3.11 python3.12 python3.13 python3.14 python3.15; do cp "$W/nothing" "$W/first/$p"; done
    if [ -d "$1" ]; then (cd "$1" && tar -cf - --exclude=./.git .) | tar -xf - -C "$W/source"; else tar -xf "$1" -C "$W/source"; fi || exit 1
    [ -f "$W/source/s1.c" ] || { d=$(ls "$W/source"); [ -f "$W/source/$d/s1.c" ] && mv "$W/source/$d" "$W/s" && rmdir "$W/source" && mv "$W/s" "$W/source"; } || { echo "no sources" >&2; exit 2; }
    own=-m; [ "$(id -u)" = 0 ] || own=-rm
    WITHOUT_PYTHON_INSIDE=yes exec unshare $own sh "$0" "$1" "$W" ${3:+"$3"}
fi
W=$2; fault=${3:-}; PATH=$W/first:/usr/local/bin:/usr/bin:/bin; export PATH; unset PYTHONPATH PYTHONHOME PYTHON 2> /dev/null; mount --make-rprivate / 2> /dev/null

# ---- no Python
find / -xdev \( -path /proc -o -path /sys -o -path "$W" \) -prune -o \( -type f -o -type l \) \( -name 'python*' -o -name 'pypy*' -o -name 'libpython*' \) -print 2> /dev/null |
    while read -r f; do r=$(readlink -f "$f"); [ -f "$r" ] && { [ -x "$r" ] || case $r in *libpython*) true ;; *) false ;; esac; } && echo "$r"; done | sort -u > "$W/pythons"
n=0; while read -r f; do mount --bind "$W/nothing" "$f" && n=$((n + 1)); done < "$W/pythons"
for d in /usr/lib/python3* /usr/local/lib/python3*; do [ ! -d "$d" ] || mount --bind "$W/empty" "$d"; done
# may be on another file system
for p in python python2 python3 pypy pypy3 $(cat "$W/pythons"); do ! "$p" -c 'print(1)' > /dev/null 2>&1 || { echo "NOT PASSED: $p still runs"; exit 1; }; done
: > "$W/called"                                                  # what was tried here does not count
echo "covered: $n Python programs and libraries; none runs"

# ---- the fault
cd "$W/source"; B=experiments/selfhost/build-all.sh; s1sh=experiments/s1-aot/aot.sh
early() { sed -i "s|^set -u\$|set -u; $1|" $B; grep -q "^set -u; " $B || exit 1; }
case $fault in
'') ;;
swallowed) early 'x=$(python3 -c "print(1)" 2> /dev/null) \|\| true' ;;                      # fails, and nobody minds
path) early '/usr/bin/python3 --version > /dev/null 2>\&1 \|\| :' ;;
script) printf '#!/usr/bin/python3\nprint(1)\n' > helper; chmod +x helper; early "$W/source/helper > /dev/null 2>\\&1 \\|\\| :" ;;
relative) mkdir helpers; printf '#!/usr/bin/python3\nprint(1)\n' > helpers/tool; chmod +x helpers/tool; early '(cd helpers \&\& ./tool) > /dev/null 2>\&1 \|\| :' ;;
gone) printf '#!/usr/bin/env python3\nprint(1)\n' > helper; chmod +x helper; early './helper > /dev/null 2>\&1; rm -f helper' ;;
env) early 'env python3 -c 1 > /dev/null 2>\&1 \|\| :' ;;
needed) sed -i 's|^set -eu$|set -eu; python3 -c 1|' experiments/glon-to-masm/build.sh ;;     # what is made here is needed
changed) sed -i 's/fib - n 1/fib - n 2/' experiments/glon-to-masm/programs/fib.glon ;;        # the sources are not those that expected was made from
unmade) sed -i 's|^step native-alone .*|:|' $B ;;                                              # one part is not made, and nothing says so
exe) printf '#!/bin/sh\nexit 0\n' > helper.exe; chmod +x helper.exe; early "$W/source/helper.exe" ;;
*) echo "no such fault: $fault" >&2; exit 2 ;;
esac
# what is found in the trace needs no whole build: it stops after the first line
case $fault in swallowed|path|script|relative|gone|env|exe) sed -i 's|^set -u; .*|&; exit 0|' $B ;; esac

# ---- the build
strace -f -qq -s 300 -e trace=execve,execveat -e signal=none -o "$W/trace" sh $B "$W/source" "$W/out"; rc=$?
sed -n 's/^[0-9]* *execve\(at\)\{0,1\}([^"]*"\([^"]*\)".*/\2/p' "$W/trace" | sort | uniq -c | sort -rn > "$W/started"
{ awk '{ $1 = ""; print substr($0, 2) }' "$W/started" | while read -r f; do
    case ${f##*/} in *python*|*pypy*) echo "$f" ;; *.exe) echo "$f" ;; *) { [ -f "$f" ] && head -c 200 "$f" 2> /dev/null | head -1 | tr -d '\0' | grep -q '^#!.*\(python\|pypy\)'; } && echo "$f (a Python script)" ;; esac; done; } > "$W/found"
echo "$(awk '{ n += $1 } END { print n + 0 }' "$W/started") programs were started or tried, $(wc -l < "$W/started") different"
bad=0
[ ! -s "$W/called" ] || { echo "NOT PASSED: Python was called: $(head -3 "$W/called" | tr '\n' ';')"; bad=1; }
[ $rc = 0 ] || { echo "NOT PASSED: build-all.sh: $(head -1 "$W/out/failed" 2> /dev/null)"; bad=1; }
[ ! -s "$W/found" ] || { echo "NOT PASSED: started or tried: $(tr '\n' ' ' < "$W/found")"; bad=1; }
[ $bad = 1 ] || grep -q '/cc$' "$W/started" || { echo "NOT PASSED: the trace has no compiler: it is not a trace of this"; bad=1; }
[ $bad = 0 ] && echo "PASSED: built without Python, in $W/out"
exit $bad

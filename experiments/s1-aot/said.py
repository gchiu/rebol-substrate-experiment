"""said.py - a copy of s1_aot.c that says where it is at every turn, for runtime_diff.py and runtime_apps.py.

`text(said)` gives the C.  `said` is C text that defines

    static void said(char at, int n, cell ip, cell sp)      at `enter` E, `jump` J, GO(n, ip) G, NEXT in the interpreter N
    static void begins(cell start), ends(void)              around every s1_run

and may use tables(), a hash of native[] and covered[], and mix().  Nothing else in s1_aot.c is changed."""
import os
H = os.path.dirname(os.path.abspath(__file__))
FIRST = r'''
#include <stdint.h>
#include <stdlib.h>
static uint64_t mix(uint64_t h, cell v) { return h * 1099511628211u + (uint64_t)(int64_t)v; }
static uint64_t tables(void) { uint64_t h = 0; for (int i = 0; i < CODE_END; i++) h = mix(mix(h, native[i]), covered[i]); return h; }
static uint64_t memory(void) { uint64_t h = 0; for (int i = 2; i < MEM_CELLS; i++) h = mix(h, M[i]); return h; }
static int quiet;
#define SAID(at, n, ip, sp) do { if (quiet) quiet = 0; else said(at, n, ip, sp); } while (0)
'''
# what is said, and where: each text is in s1_aot.c exactly so many times
PLACES = [
    (1, 'while (!CLEAR(IP)', "while (({ SAID('E', 0, IP, SP); 0; }) || !CLEAR(IP)"),
    (3, 'goto jump;', "do { SAID('J', 0, ip, sp); goto jump; } while (0);"),
    (1, 'do { if (native[a] == (n))', "do { SAID('G', n, a, sp); if (native[a] == (n))"),
    (1, '#define NEXT do { cell op_;', "#define NEXT do { SAID('N', 0, ip, sp); cell op_;"),
    (1, '#define NEXT goto next', "#define NEXT do { SAID('N', 0, ip, sp); goto next; } while (0)"),
    (1, 'enter_synced:\n', 'enter_synced:\n    quiet = 1;\n'),       # the turn has been told of
    (1, 'void s1_run(cell start) {', 'static void quiet_run(cell start) {'),
]


def text(said):
    s = open(H + '/s1_aot.c').read()
    for n, old, new in PLACES + [(1, '/* One frozen turn from', FIRST + said + '/* One frozen turn from')]:
        if s.count(old) != n: raise SystemExit('s1_aot.c has %r %d times, not %d' % (old, s.count(old), n))
        s = s.replace(old, new)
    return s.replace('"../s1-fast/s1_fast.c"', '"%s/../s1-fast/s1_fast.c"' % H).replace('"s1_aot.h"', '"%s/s1_aot.h"' % H) + \
        '\nvoid s1_run(cell start) { begins(start); quiet_run(start); quiet = 0; ends(); }\n'

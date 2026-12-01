#define _POSIX_C_SOURCE 200809L
/* TASK-ITER-1: modules/loop.glon (loop/while, loop/repeat, loop/range).
 *
 *   loop_tests ROOT [quick]
 *
 * Sessions load the core libraries and modules/loop.glon, with
 * modules/task.glon where the profile's code space holds both (server-https;
 * not the 64K or 16K-code profiles); one group loads loop.glon alone,
 * without task.glon or any other library.  Groups:
 *   A  constant return-stack depth: the recursion still possible at the last
 *      step is the same after 1, 10^3 and 10^6 steps (main world), and after
 *      1, 10^3, 10^5 steps in a task yielding every step
 *   B  semantics: truth, bounds, counts, index binding, caller scope, nesting,
 *      return, results discarded, loader and stack balance
 *   C  termination and errors: stop flags, SIN! from the body, argument
 *      errors ('type), judge, stack intact afterwards
 *   D  tasks: interleaving with a step witness, mixed loops, task-private
 *      indices in functions, cancellation, one task's error, long runs
 *   E  forced collection in every step (main and tasks), managed values
 *      carried across yields
 *   F  footprint: the module's code cells; loop.glon without task.glon
 * "quick" lowers the long counts (for sanitizer builds). */
#include "r0_s1.h"
#include "m1_layout.h"
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

cell asm_here(void);

static const char *root = ".";
static int quick;
static r0_s1_outcome oc;
static int checks, failures;
#define CHECK(c, ...) do { checks++; if (c) { printf("  ok: "); printf(__VA_ARGS__); printf("\n"); } \
    else { failures++; printf("  FAIL: "); printf(__VA_ARGS__); printf("\n"); } fflush(stdout); } while (0)

static int run_src(const char *src) {
    int perr = 0; cell prog = r0_s1_parse(src, &perr);
    if (perr) { r0_s1_session_parse_error(&oc); return -1; }
    r0_s1_session_run_block(prog, &oc);
    return oc.status == R0S1_OUT_OK ? 0 : -1;
}
static int load_file(const char *rel) {
    char path[2048]; snprintf(path, sizeof path, "%s/%s", root, rel);
    FILE *f = fopen(path, "rb"); if (!f) { printf("cannot open %s\n", path); return -1; }
    static char buf[200000]; size_t n = fread(buf, 1, sizeof buf - 1, f); fclose(f); buf[n] = 0;
    char *r = buf, *w = buf; int in_str = 0;
    while (*r) { if (*r == '"') in_str = !in_str; if (!in_str && r[0] == ';' && r[1] == ';') { while (*r && *r != '\n') r++; continue; } *w++ = *r++; }
    *w = 0; return run_src(buf);
}

static int have_task;          /* the profile holds task.glon */
static long loop_cells;        /* code cells loop.glon emits */

/* mode 0: core libraries (+ task.glon if it fits) + loop; 1: loop.glon alone;
 * 2: the View library stack (GLON-LIB-1: block.glon, list.glon) + loop */
static int session(int mode) {
    cell entry = r0_s1_init(); M[M1_MAIN_ENTRY_CELL] = entry; M[M1_CURSOR] = 0; M[M1_STRESS_CNT] = 0;
    if (mode == 2) {
        const char *files[] = { "jupyter/prelude.glon", "demo/shop/strings.glon", "demo/shop/strings-ext.glon",
                                "demo/shop/block.glon", "demo/shop/list.glon" };
        for (size_t i = 0; i < sizeof files / sizeof files[0]; i++) if (load_file(files[i]) != 0) return -1;
    }
    if (mode == 0) {
        const char *files[] = { "jupyter/prelude.glon", "demo/shop/binding.glon", "demo/shop/strings.glon", "demo/shop/strings-ext.glon" };
        for (size_t i = 0; i < sizeof files / sizeof files[0]; i++) if (load_file(files[i]) != 0) return -1;
        if (have_task && load_file("modules/task.glon") != 0) return -1;
    }
    long before = (long)asm_here();
    if (load_file("modules/loop.glon") != 0) return -1;
    loop_cells = (long)asm_here() - before;
    char src[512];
    snprintf(src, sizeof src, "[ collect: raw [ CALL %ld ARITY 0 EXIT ] rec: func [d] [ either > d 0 [ + 1 rec - d 1 ] [ 0 ] ] ]",
             (long)r0_s1_gc_collect_addr());
    return run_src(src);
}
static void fresh(void) { if (session(0) != 0) { printf("FATAL: session setup failed\n"); exit(2); } }

static char buf[16384];
static long geti(const char *expr) {
    snprintf(buf, sizeof buf, "[ %s ]", expr);
    if (run_src(buf) != 0 || oc.count < 1) return LONG_MIN;
    cell v = r0_s1_result(oc.count - 1, oc.count); return r0_tag(v) == T_INT ? (long)int_val(v) : LONG_MIN;
}
static int is_none(const char *expr) {
    snprintf(buf, sizeof buf, "[ %s ]", expr);
    return run_src(buf) == 0 && oc.count == 1 && r0_s1_result(0, 1) == R0_NONE;
}
/* "type id arg-int" of the SIN! that judge [expr] answers, or "" */
static const char *sin_of(const char *expr) {
    static char out[256]; char e[8192];
    snprintf(e, sizeof e, "[ e: judge [ %s ] either sin? e [ reduce [ sin-type e sin-id e sin-arg e ] ] [ none ] ]", expr);
    out[0] = 0;
    if (run_src(e) != 0 || oc.count != 1) { snprintf(out, sizeof out, "(status %d)", oc.status); return out; }
    r0_s1_mold(r0_s1_result(0, 1), out, sizeof out);
    return out;
}
static char ebuf[8192];

/* deepest extra recursion at the last of n steps (fmt has %ld n, %ld n, %ld d) */
static long headroom(const char *fmt, long n) {
    long lo = 0, hi = 400;
    while (hi - lo > 1) {
        long d = (lo + hi) / 2;
        fresh(); snprintf(ebuf, sizeof ebuf, fmt, n, n, d);
        if (geti(ebuf) == n + d) lo = d; else hi = d;
    }
    return lo;
}
/* the same headroom h after n steps?  h passes and h + 1 fails (two runs);
 * otherwise the full search, so a difference is reported with its value */
static int ok_at(const char *fmt, long n, long d) {
    fresh(); snprintf(ebuf, sizeof ebuf, fmt, n, n, d);
    return geti(ebuf) == n + d;
}
static long headroom_same(const char *fmt, long n, long h) {
    if (ok_at(fmt, n, h) && !ok_at(fmt, n, h + 1)) return h;
    return headroom(fmt, n);
}
static long rec_limit(int in_task) {
    long lo = 0, hi = 400;
    while (hi - lo > 1) {
        long d = (lo + hi) / 2; fresh();
        if (in_task) snprintf(ebuf, sizeof ebuf, "c: 0 spawn [ c: rec %ld ] run-tasks c", d);
        else snprintf(ebuf, sizeof ebuf, "rec %ld", d);
        if (geti(ebuf) == d) lo = d; else hi = d;
    }
    return lo;
}

static void group_depth(void) {
    printf("== A. constant return-stack depth\n");
    long big = quick ? 20000 : 1000000, tbig = quick ? 5000 : 100000;
    long ns[3] = { 1, 1000, big }, ts[3] = { 1, 1000, tbig };
    long rm = rec_limit(0);
    long w[3], r[3], f[3];
    const char *mw = "c: 0 loop/while [ < c %ld ] [ c: + c 1 either = c %ld [ c: + c rec %ld ] [ none ] ] c";
    const char *mr = "c: 0 loop/repeat %ld [ c: + c 1 either = c %ld [ c: + c rec %ld ] [ none ] ] c";
    const char *mf = "c: 0 loop/range 'j 0 %ld [ c: + c 1 either = c %ld [ c: + c rec %ld ] [ none ] ] c";
    w[0] = headroom(mw, ns[0]); r[0] = headroom(mr, ns[0]); f[0] = headroom(mf, ns[0]);
    for (int k = 1; k < 3; k++) {
        w[k] = headroom_same(mw, ns[k], w[0]);
        r[k] = headroom_same(mr, ns[k], r[0]);
        f[k] = headroom_same(mf, ns[k], f[0]);
    }
    CHECK(w[0] == w[1] && w[1] == w[2] && w[0] >= rm - 1, "main, loop/while: recursion left %ld / %ld / %ld after 1 / 1,000 / %ld steps (plain limit %ld)", w[0], w[1], w[2], big, rm);
    CHECK(r[0] == r[1] && r[1] == r[2] && r[0] >= rm - 1, "main, loop/repeat: %ld / %ld / %ld", r[0], r[1], r[2]);
    CHECK(f[0] == f[1] && f[1] == f[2] && f[0] >= rm - 1, "main, loop/range: %ld / %ld / %ld", f[0], f[1], f[2]);
    /* nested: 3 levels, the innermost at the last step */
    long nd = headroom_same("c: 0 loop/repeat 1 [ loop/while [ < c %ld ] [ loop/range 'k 0 1 [ c: + c 1 either = c %ld [ c: + c rec %ld ] [ none ] ] ] ] c", quick ? 2000 : 100000, w[0]);
    CHECK(nd >= rm - 3, "main, three nested loops cost at most 3 levels: %ld left (plain %ld)", nd, rm);
    if (!have_task) { printf("  (tasks: task.glon does not fit beside loop.glon in this profile)\n"); return; }
    long rt = rec_limit(1);
    long tw[3], tr[3], tf[3];
    const char *tw_ = "c: 0 spawn [ loop/while [ < c %ld ] [ c: + c 1 yield either = c %ld [ c: + c rec %ld ] [ none ] ] ] run-tasks c";
    const char *tr_ = "c: 0 spawn [ loop/repeat %ld [ c: + c 1 yield either = c %ld [ c: + c rec %ld ] [ none ] ] ] run-tasks c";
    const char *tf_ = "c: 0 spawn [ loop/range 'j 0 %ld [ c: + c 1 yield either = c %ld [ c: + c rec %ld ] [ none ] ] ] run-tasks c";
    tw[0] = headroom(tw_, ts[0]); tr[0] = headroom(tr_, ts[0]); tf[0] = headroom(tf_, ts[0]);
    for (int k = 1; k < 3; k++) {
        tw[k] = headroom_same(tw_, ts[k], tw[0]);
        tr[k] = headroom_same(tr_, ts[k], tr[0]);
        tf[k] = headroom_same(tf_, ts[k], tf[0]);
    }
    CHECK(tw[0] == tw[1] && tw[1] == tw[2] && tw[0] >= rt - 1, "task + yield every step, loop/while: %ld / %ld / %ld after 1 / 1,000 / %ld steps (plain task limit %ld)", tw[0], tw[1], tw[2], tbig, rt);
    CHECK(tr[0] == tr[1] && tr[1] == tr[2] && tr[0] >= rt - 1, "task + yield, loop/repeat: %ld / %ld / %ld", tr[0], tr[1], tr[2]);
    CHECK(tf[0] == tf[1] && tf[1] == tf[2] && tf[0] >= rt - 1, "task + yield, loop/range: %ld / %ld / %ld", tf[0], tf[1], tf[2]);
}

static void group_semantics(void) {
    printf("== B. semantics\n");
    fresh();
    /* truth as either */
    CHECK(geti("n: 0 loop/while [ n: + n 1 < n 4 ] [ none ] n") == 4, "cond evaluated before each step, last value decides (4 conds, 3 bodies)");
    CHECK(geti("n: 0 loop/while [ 0 ] [ n: 1 ] n") == 0, "0 is false");
    CHECK(geti("n: 0 loop/while [ none ] [ n: 1 ] n") == 0, "none is false");
    CHECK(geti("n: 0 loop/while [ ] [ n: 1 ] n") == 0, "an empty cond is false");
    CHECK(geti("n: 0 loop/while [ either < n 3 [ \"yes\" ] [ 0 ] ] [ n: + n 1 ] n") == 3, "a string is true");
    CHECK(geti("n: 0 loop/while [ either < n 3 [ -1 ] [ none ] ] [ n: + n 1 ] n") == 3, "-1 is true");
    CHECK(geti("n: 0 loop/while [ 1 2 either < n 2 [ 5 ] [ 0 ] ] [ n: + n 1 ] n") == 2, "several values: the last decides");
    CHECK(is_none("loop/while [ 0 ] [ ]") && is_none("loop/repeat 2 [ 1 ]") && is_none("loop/range 'q 0 2 [ 1 ]"), "each answers none");
    CHECK(geti("a: 1 b: 2 loop/repeat 5 [ 7 8 9 ] + a b") == 3, "body results are discarded (caller's stack balanced)");
    CHECK(geti("loop/repeat 100 [ values [ 1 2 3 ] ] 42") == 42, "multiple results per step are discarded");
    /* loop/repeat */
    CHECK(geti("n: 0 loop/repeat 0 [ n: 1 ] n") == 0 && geti("n: 0 loop/repeat -3 [ n: 1 ] n") == 0, "repeat 0 and repeat -3 evaluate nothing");
    CHECK(geti("k: 3 n: 0 loop/repeat k [ k: 100 n: + n 1 ] n") == 3, "n is read once");
    /* loop/range bounds, direction, index */
    CHECK(geti("s: 0 loop/range 'i 0 5 [ s: + * s 10 i ] s") == 1234, "half-open and ascending: 0 1 2 3 4");
    CHECK(geti("s: 0 loop/range 'i -2 2 [ s: + s i ] s") == -2, "negative bounds: -2 -1 0 1");
    CHECK(geti("n: 0 i: 99 loop/range 'i 5 5 [ n: 1 ] + n i") == 99, "hi = lo: nothing, the word is not assigned");
    CHECK(geti("n: 0 loop/range 'i 5 2 [ n: 1 ] n") == 0, "hi < lo: nothing (no descending form)");
    CHECK(geti("loop/range 'i 0 7 [ ] i") == 6, "afterwards the word holds hi - 1");
    CHECK(geti("n: 0 loop/range 'i 0 10 [ i: 100 n: + n 1 ] n") == 10, "assigning the word in body does not change the iteration");
    CHECK(geti("h: 4 n: 0 loop/range 'i 0 h [ h: 100 n: + n 1 ] n") == 4, "lo and hi are read once");
    {   /* the largest native integer: a cell with the 4 tag bits clear */
        long long mx = (long long)(((unsigned long long)~(cell)0 >> 1) / 16);
        snprintf(ebuf, sizeof ebuf, "n: 0 last: 0 loop/range 'i %lld %lld [ n: + n 1 last: i ] + * n 1000 - last %lld", mx - 3, mx, mx - 3);
        CHECK(geti(ebuf) == 3002, "a range ending at the largest integer (%lld): 3 steps, no overflow", mx);
    }
    /* nesting */
    CHECK(geti("s: 0 loop/range 'i 0 3 [ loop/range 'j 0 4 [ s: + s 1 ] ] s") == 12, "nested loop/range");
    CHECK(geti("s: 0 loop/range 'i 0 3 [ loop/range 'i 0 2 [ s: + s 1 ] ] + * s 10 i") == 61, "inner loop over the same word: outer still runs 3 steps (6 bodies), i = 1 after");
    CHECK(geti("t: 0 i: 0 loop/while [ < i 10 ] [ i: + i 1 loop/repeat i [ loop/range 'k 0 i [ t: + t 1 ] ] ] t") == 385, "three kinds nested (sum of squares to 10)");
    /* caller scope */
    CHECK(geti("sum-to: func [n] [ i: 0 s: 0 loop/while [ < i n ] [ i: + i 1 s: + s i ] s ] sum-to 100") == 5050, "a function's parameter and locals in cond and body");
    /* index binding = SET's (the runtime set-word rule), VOCAB-1 spellings.  A
     * fresh session: a data global of an earlier source would capture a
     * function's set-word of the same name (that is the language's rule). */
    fresh();
    CHECK(geti("tri: func [n] [ s: 0 ti: 0 loop/range 'local/ti 1 + n 1 [ s: + s ti ] s ] tri 10") == 55, "a declared local index is named 'local/ti (VOCAB-1)");
    CHECK(geti("tp: func [n] [ s: 0 tq: 0 loop/range 'tq 0 n [ s: + s tq ] s ] tp 4") == 0,
          "plain 'tq beside a declared local assigns another binding, as set does (pinned: the body's tq is the local, still 0)");
    CHECK(geti("f-nl: func [n] [ s: 0 loop/range 'idx 0 n [ s: + s idx ] s ] f-nl 5") == 10,
          "an undeclared index in a function becomes a binding of that call");
    CHECK(geti("fp: func [i n] [ s: 0 loop/range 'i 0 n [ s: + s i ] s ] fp 1000 4") == 6, "the index may be a parameter");
    CHECK(geti("outer: func [n] [ c: 0 inner: func [m] [ loop/repeat m [ c: + c 1 ] ] inner n inner n c ] outer 21") == 42, "a closure's loop updates its enclosing function's variable");
    CHECK(geti("first-over: func [lim] [ loop/range 'i 0 1000 [ either > * i i lim [ return i ] [ none ] ] -1 ] first-over 50") == 8, "return from a function inside loop/range");
    CHECK(geti("wr: func [] [ n: 0 loop/while [ 1 ] [ n: + n 1 either = n 9 [ return n ] [ none ] ] ] wr") == 9, "return ends an endless loop/while");
    CHECK(geti("nr: func [] [ loop/repeat 5 [ loop/repeat 5 [ return 33 ] ] 0 ] + nr nr") == 66, "return from nested loops");
    CHECK(geti("hd: 0 loop/repeat 10 [ hd: rec 30 ] hd") == 30, "the stack is intact afterwards");
    /* the loader is not grown by iteration */
    cell here0 = asm_here();
    CHECK(geti("n: 0 loop/repeat 20000 [ n: + n 1 ] n") == 20000 && asm_here() == here0, "20,000 steps emit no code");
}

static void group_errors(void) {
    printf("== C. termination and errors\n");
    fresh();
    CHECK(geti("n: 0 go: 1 loop/while [ go ] [ n: + n 1 either = n 500 [ go: 0 ] [ none ] ] n") == 500, "a stop flag ends loop/while at step 500");
    CHECK(geti("n: 0 e: judge [ loop/while [ 1 ] [ n: + n 1 either = n 77 [ raise create-sin 'test 'stop n ] [ none ] ] ] either sin? e [ + n * 1000 sin-arg e ] [ -1 ]") == 77077,
          "a SIN! raised in the body leaves the loop to judge, with its arg");
    CHECK(geti("n: 0 e: judge [ loop/range 'i 0 10 [ loop/repeat 10 [ n: + n 1 either = n 55 [ raise create-sin 'test 'deep n ] [ none ] ] ] ] sin-arg e") == 55, "a SIN! from a nested loop");
    CHECK(geti("e: judge [ loop/while [ raise create-sin 'test 'in-cond 3 ] [ none ] ] sin-arg e") == 3, "a SIN! raised in cond");
    CHECK(geti("x: 0 loop/repeat 1000 [ x: + x 1 ] x") == 1000, "loops work after the errors");
    CHECK(!strcmp(sin_of("loop/while 5 [ ]"), "[ type loop/while 5 ]"), "loop/while with a non-block cond: %s", sin_of("loop/while 5 [ ]"));
    CHECK(!strcmp(sin_of("loop/while [ 0 ] none"), "[ type loop/while none ]"), "loop/while with a non-block body: %s", sin_of("loop/while [ 0 ] none"));
    CHECK(!strcmp(sin_of("loop/repeat [ 3 ] [ ]"), "[ type loop/repeat [ 3 ] ]"), "loop/repeat with a non-integer count: %s", sin_of("loop/repeat [ 3 ] [ ]"));
    CHECK(!strcmp(sin_of("loop/repeat 3 7"), "[ type loop/repeat 7 ]"), "loop/repeat with a non-block body: %s", sin_of("loop/repeat 3 7"));
    CHECK(!strcmp(sin_of("loop/range 5 0 3 [ ]"), "[ type loop/range 5 ]"), "loop/range with a non-word: %s", sin_of("loop/range 5 0 3 [ ]"));
    CHECK(!strcmp(sin_of("loop/range 'i none 3 [ ]"), "[ type loop/range none ]"), "loop/range with a non-integer lo: %s", sin_of("loop/range 'i none 3 [ ]"));
    CHECK(!strcmp(sin_of("loop/range 'i 0 'x [ ]"), "[ type loop/range x ]"), "loop/range with a non-integer hi: %s", sin_of("loop/range 'i 0 'x [ ]"));
    CHECK(!strcmp(sin_of("loop/range 'i 0 3 0"), "[ type loop/range 0 ]"), "loop/range with a non-block body: %s", sin_of("loop/range 'i 0 3 0"));
    CHECK(geti("n: 0 e: judge [ loop/range 'i 0 3 [ n: + n 1 loop/repeat \"x\" [ ] ] ] + n either sin? e [ 100 ] [ 0 ]") == 101, "an argument error inside a loop ends it at that step");
    CHECK(geti("hd: 0 loop/repeat 10 [ hd: rec 30 ] hd") == 30, "the stack is intact after the argument errors");
    CHECK(is_none("loop/install-error :loop/while [ 1 ]") && is_none("loop/install-error :rec [ 1 ]") && is_none("loop/install-error 5 [ 1 ]"),
          "the error block is installed once: a second install, a non-masm word or a non-word are refused");
    CHECK(!strcmp(sin_of("loop/repeat 'a [ ]"), "[ type loop/repeat a ]"), "and the installed error blocks are unchanged after the refused installs");
}

static void group_tasks(void) {
    printf("== D. tasks\n");
    if (!have_task) { printf("  (task.glon does not fit beside loop.glon in this profile)\n"); return; }
    long n = quick ? 5000 : 50000;
    fresh();
    snprintf(ebuf, sizeof ebuf, "a: 0 b: 0 c: 0 log: 0 "
             "spawn [ loop/while [ < a %ld ] [ a: + a 1 yield ] ] "
             "spawn [ loop/repeat %ld [ b: + b 1 yield ] ] "
             "spawn [ loop/range 'k 0 %ld [ c: + c 1 either = c 10 [ log: + * a 1000000 b ] [ none ] yield ] ] "
             "run-tasks + + a b c", n, n, n);
    CHECK(geti(ebuf) == 3 * n, "three tasks (while, repeat, range) of %ld yielding steps each complete", n);
    CHECK(geti("log") == 10 * 1000000 + 10, "they interleave step by step (at the for task's 10th step a = b = 10)");
    CHECK(geti("tasks/pending?") == 0, "nothing is left pending");
    fresh();
    CHECK(geti("t: 0 u: 0 "
               "spawn [ i: 0 loop/while [ < i 30 ] [ i: + i 1 loop/range 'j 0 30 [ loop/repeat 30 [ t: + t 1 ] yield ] ] ] "
               "spawn [ loop/repeat 900 [ u: + u 1 yield ] ] "
               "run-tasks + t u") == 27000 + 900, "three nested kinds (30x30x30) in a task, yielding, beside another task");
    fresh();
    CHECK(geti("walk: func [base] [ i: 0 s: 0 loop/range 'local/i 0 2000 [ yield s: + s + i base ] s ] "
               "r1: 0 r2: 0 r3: 0 "
               "spawn [ r1: walk 1 ] spawn [ r2: walk 2 ] spawn [ r3: walk 3 ] "
               "run-tasks + + r1 r2 r3") == 3 * 1999000 + 2000 * 6, "three tasks run the same function: each call's 'local/i index is its own across yields");
    CHECK(geti("p: 0 q: 0 "
               "spawn [ loop/while [ 1 ] [ p: + p 1 either = p 50 [ raise create-sin 'test 'boom p ] [ none ] yield ] ] "
               "spawn [ loop/repeat 200 [ q: + q 1 yield ] ] "
               "run-tasks + * p 1000 q") == 50 * 1000 + 200, "one task's SIN! ends only that task; the other completes");
    fresh();
    CHECK(geti("g: 0 h: spawn [ loop/while [ 1 ] [ g: + g 1 yield ] ] "
               "spawn [ loop/repeat 20 [ yield ] task-cancel h ] "
               "run-tasks either < g 30 [ g ] [ 0 ]") > 0, "an endless loop in a task is cancelled by another task");
    CHECK(geti("tasks/pending?") == 0, "and nothing is left pending");
    CHECK(geti("z: 0 spawn [ loop/repeat 300 [ z: + z 1 yield ] ] run-tasks z") == 300, "the scheduler runs new looping tasks afterwards");
    fresh();
    long tl = quick ? 5000 : 100000;
    snprintf(ebuf, sizeof ebuf, "x1: 0 x2: 0 x3: 0 spawn [ loop/repeat %ld [ x1: + x1 1 yield ] ] spawn [ loop/range 'w 0 %ld [ x2: + x2 1 yield ] ] "
             "spawn [ loop/while [ < x3 %ld ] [ x3: + x3 1 yield ] ] run-tasks + + x1 x2 x3", tl, tl, tl);
    CHECK(geti(ebuf) == 3 * tl, "long run: %ld yielding steps in each of 3 tasks", tl);
}

/* GC-STALE-TREC (fixed in the collector with these tests): a collection in
 * a task used to fail-stop when the task's last yield was deeper on its data
 * stack -- the normal case for a loop, which yields inside body.  The
 * loop-free reproducer stays as a check. */
static const char *gc_repro = "spawn [ x: + 1 + 1 do [ yield 0 ] y: + 1 + 2 + 3 collect ] run-tasks 1";

static void group_gc(void) {
    printf("== E. forced collection\n");
    long n = quick ? 300 : 3000;
    fresh();
    snprintf(ebuf, sizeof ebuf, "s: none ok: 1 loop/range 'i 0 %ld [ s: s/from-int i collect either = s/length s s/length s/from-int i [ none ] [ ok: 0 ] ] + s/length s ok", n);
    CHECK(geti(ebuf) == (quick ? 3 : 4) + 1, "main: a collection in every one of %ld steps; the strings survive", n);
    snprintf(ebuf, sizeof ebuf, "s: none ok: 1 loop/repeat 3 [ loop/while [ < s/length either = s none [ \"\" ] [ s ] 5 ] [ s: s/+ either = s none [ \"\" ] [ s ] \"x\" collect ] s: none ] ok");
    CHECK(geti(ebuf) == 1, "main: nested loops building strings with a collection each step");
    if (!have_task) return;
    fresh();
    snprintf(ebuf, sizeof ebuf, "k: 0 s: none ok: 1 "
             "spawn [ loop/while [ < k %ld ] [ k: + k 1 s: s/from-int k collect yield either = s/length s s/length s/from-int k [ none ] [ ok: 0 ] ] ] "
             "spawn [ loop/repeat %ld [ collect yield ] ] "
             "spawn [ t: s/from-int 12345 loop/range 'q 0 %ld [ collect yield either = 5 s/length t [ none ] [ ok: 0 ] ] ] "
             "run-tasks + k ok", n, n, n);
    CHECK(geti(ebuf) == n + 1, "three tasks (while, repeat, range), a collection in every step of each, managed values carried across yields");
    CHECK(geti("s/length s") == (quick ? 3 : 4), "the last string survives");
    fresh();
    CHECK(geti("acc: func [tag] [ i: 0 s: none loop/range 'local/i 0 200 [ s: s/from-int + * tag 1000 i yield collect ] s/length s ] "
                  "r1: 0 r2: 0 spawn [ r1: acc 1 ] spawn [ r2: acc 22 ] run-tasks + * r1 100 r2") == 4 * 100 + 5,
             "two tasks running the same function, a collection after every yield; each call's string is its own");
    fresh();
    CHECK(geti("ok: 1 "
               "nest: func [tag] [ s: s/from-int tag i: 0 t: 0 "
               "  loop/range 'local/i 0 6 [ loop/while [ < t 1000000 ] [ loop/repeat 3 [ t: + t 1 yield collect ] t: + t 1000000 ] t: 0 ] "
               "  either str-eq s s/from-int tag [ none ] [ ok: 0 ] ] "
               "spawn [ nest 111 ] spawn [ nest 222 ] spawn [ loop/repeat 40 [ junk: s/from-int 999 collect yield ] ] "
               "run-tasks ok") == 1,
          "nested loops (range, while, repeat) in two tasks, a collection after every yield; locals intact");
    fresh();
    CHECK(geti(gc_repro) == 1, "the loop-free reproducer (a yield deeper on the data stack, then a collection)");
}

static void group_footprint(void) {
    printf("== F. footprint and independence\n");
    if (session(1) != 0) { CHECK(0, "loop.glon loads alone"); return; }
    CHECK(1, "loop.glon loads with no other library (no task.glon, no prelude)");
    CHECK(geti("n: 0 loop/range 'i 0 10 [ loop/repeat 2 [ n: + n 1 ] ] i: 0 loop/while [ < i 5 ] [ i: + i 1 n: + n 1 ] n") == 25, "and works there");
    CHECK(!strcmp(sin_of("loop/repeat [ ] [ ]"), "[ type loop/repeat [ ] ]"), "its argument errors raise there too");
    printf("  loop.glon emits %ld code cells\n", loop_cells);
    /* GLON-LIB-1 (the View library) defines loop/for lo hi f and loop/until */
    if (session(2) != 0) { printf("  (the View library stack and loop.glon do not fit together in this profile)\n"); return; }
    CHECK(geti("c: 0 loop/for 0 5 func [i] [ c: + c i ] c") == 10 && geti("c: 0 loop/until func [] [ c: + c 1 = c 7 ] c") == 7,
          "with GLON-LIB-1 loaded: its loop/for lo hi f and loop/until are unchanged");
    CHECK(geti("s: 0 loop/range 'i 0 5 [ s: + * s 10 i ] s") == 1234 && geti("n: 0 loop/repeat 4 [ n: + n 1 ] n") == 4,
          "and loop/range, loop/repeat work beside them");
}

int main(int argc, char **argv) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (argc > 1) root = argv[1];
    if (argc > 2 && !strcmp(argv[2], "quick")) quick = 1;
    /* task.glon where it fits beside loop.glon (code space) */
    have_task = 1;
    if (session(0) != 0) {
        have_task = 0;
        printf("note: task.glon and loop.glon do not fit together in this profile's code space; task groups skipped\n");
    }
    fresh();
    printf("TASK-ITER-1 loop tests: profile %s, code limit %ld, task.glon %s%s\n",
#ifdef GLON_PROFILE_NAME
           GLON_PROFILE_NAME,
#else
           "frozen 64K",
#endif
           (long)R0S1_CODE_LIMIT, have_task ? "loaded" : "not loaded (does not fit with loop.glon)", quick ? ", quick" : "");
    group_semantics();
    group_errors();
    group_gc();
    group_tasks();
    group_footprint();
    group_depth();
    printf("GLON_LOOP %s (%d checks, %d failures)\n", failures ? "FAIL" : "PASS", checks, failures);
    return failures ? 1 : 0;
}

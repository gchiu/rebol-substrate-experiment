/* r0_s1_return_tests.c - `return EXPR` leaves its own function.
 *
 * `return` belongs to the function whose text it is in: it leaves the nearest
 * live call of that function, whatever EXPR does while it is worked out.
 * The runtime keeps the function's site in RV_SITE, which three things that
 * EXPR may do overwrite: another `return`, the index that a context gets with
 * its fourth name, and `func`.  Before the repair each program marked * below
 * stopped the machine or gave another answer; the others are controls.
 */

#include "r0_s1.h"
#include "m1_layout.h"
#include <stdio.h>
#include <string.h>

static int failures = 0;
static char src[8192];
static int N;

#define CHECK(c, m) do { if (c) printf("  ok: %s\n", m); \
                         else { printf("  FAIL: %s\n", m); failures++; } } while (0)

static void eval(const char *prog) {
    strcpy(src, prog);
    int err = 0;
    cell save_lhp = M[GC_LOADER_HP];
    cell b = r0_s1_parse(src, &err);
    if (err) { M[GC_LOADER_HP] = save_lhp; N = -1; return; }
    N = r0_s1_run_persistent(b);
    M[GC_LOADER_HP] = save_lhp;
}

static int got(int i) { return (i < N) ? (int)int_val(r0_s1_result(i, N)) : 0; }

static void t(const char *prog, int want) {
    eval(prog);
    int ok = r0_s1_ran_cleanly() && N == 1 && got(0) == want;
    CHECK(ok, prog);
    if (!ok) printf("        wanted %d, got %d (%d results, clean %d)\n", want, got(0), N, r0_s1_ran_cleanly());
    if (!r0_s1_ran_cleanly()) r0_s1_init();
}

int run_r0_s1_return_tests(void) {
    r0_s1_init();
    printf("R0-S1 return leaves its own function\n");

    /* another `return` */
    t("[ i: func [n] [ return n ]  f: func [n] [ return i n ]  f 3 ]", 3);                      /* * */
    t("[ i: func [n] [ return n ]  f: func [n] [ x: i n  return x ]  f 3 ]", 3);
    t("[ i: func [n] [ return n ]  f: func [n] [ return i i i n ]  f 3 ]", 3);                  /* * */
    t("[ i: func [n] [ return n ]  f: func [n] [ return + i n i 1 ]  + f 3 f 4 ]", 9);          /* * */
    t("[ ev: func [n] [ either = n 0 [ return 1 ] [ return od - n 1 ] ]"
      "  od: func [n] [ either = n 0 [ return 0 ] [ return ev - n 1 ] ]  + * 10 ev 6 ev 7 ]", 10); /* * */
    /* the wrong call was left, without any error */
    t("[ h: func [n] [ either = n 0 [ return 7 ] [ + 1000 g n ] ]"
      "  g: func [n] [ return h - n 1 ]  h 1 ]", 1007);                                         /* * */
    t("[ h: func [n] [ either = n 0 [ return 7 ] [ + 1000 g n ] ]"
      "  g: func [n] [ return h - n 1 ]  + h 2 h 1 ]", 3014);                                   /* * */
    /* a function that returns a call of itself */
    t("[ f: func [n a] [ either = n 0 [ return a ] [ return f - n 1 + a n ] ]  f 10 0 ]", 55);

    /* the fourth name of a context: 3, 4 and 5 parameters, and locals */
    t("[ w: func [a b c] [ a ]  f: func [n] [ return w n 1 2 ]  f 3 ]", 3);
    t("[ w: func [a b c d] [ a ]  f: func [n] [ return w n 1 2 3 ]  f 3 ]", 3);                 /* * */
    t("[ w: func [a b c d e] [ e ]  f: func [n] [ return w 1 2 3 4 n ]  f 3 ]", 3);             /* * */
    t("[ w: func [a] [ b: a c: b d: c d ]  f: func [n] [ return w n ]  f 3 ]", 3);              /* * */
    t("[ f: func [a b c] [ return + a d: 4 ]  f 3 1 2 ]", 7);                                   /* * */
    /* `func` */
    t("[ m: func [n] [ g: func [x] [ x ] n ]  f: func [n] [ return m n ]  f 3 ]", 3);           /* * */
    t("[ f: func [n] [ return do [ g: func [x] [ + x 1 ]  g n ] ]  f 3 ]", 4);                  /* * */

    /* where the `return` stands: in branches, loops, blocks and judge */
    t("[ i: func [n] [ return n ]  f: func [n] [ either n [ either n [ return i n ] [ 0 ] 5 ] [ 0 ] 6 ]  f 3 ]", 3); /* * */
    t("[ i: func [n] [ return n ]  f: func [n] [ do [ do [ return i n ] 5 ] 6 ]  f 3 ]", 3);    /* * */
    t("[ i: func [n] [ return n ]  f: func [n] [ judge [ return i n ] 6 ]  f 3 ]", 3);          /* * */
    t("[ i: func [n] [ return n ]  f: func [n] [ return judge [ i n ] ]  f 3 ]", 3);            /* * */
    t("[ i: func [n] [ return n ]  f: func [n] [ return do [ return i n ] ]  f 3 ]", 3);        /* * */

    /* several results; an error in the argument; memory collected in it */
    eval("[ i: func [n] [ return n ]  p: func [n] [ return values [ i n i 4 ] ]  p 3 ]");
    CHECK(r0_s1_ran_cleanly() && N == 2 && got(0) == 3 && got(1) == 4, "return values [ i n i 4 ] gives both"); /* * */
    if (!r0_s1_ran_cleanly()) r0_s1_init();
    t("[ i: func [n] [ return n ]  f: func [n] [ return / i n 0 ]  either sin? judge [ f 3 ] [ 1 ] [ 0 ] ]", 1);
    t("[ i: func [n] [ return n ]  k: func [n] [ either = n 0 [ return 3 ] [ x: reduce [ n n n n ] return k - n 1 ] ]"
      "  f: func [n] [ return + i n k 40 ]  f 3 ]", 6);                                        /* * */

    /* outside a function `return` still stops the machine, and nothing else is run */
    eval("[ return 3 ]");
    CHECK(!r0_s1_ran_cleanly(), "[ return 3 ] outside a function stops");
    r0_s1_init();
    t("[ f: func [] [ return 42 ]  f ]", 42);

    if (failures == 0) printf("all return tests passed\n");
    return failures;
}

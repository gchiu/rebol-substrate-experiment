/* r0_s1_missing_argument_tests.c - a call with too few arguments.
 *
 * An argument is the next expression of the block.  When the block has ended
 * there is none, and the call raises SIN! call/missing-argument.  Before the
 * repair the evaluator took what lies behind the block in memory: programs
 * marked * gave a value, which changed with what was loaded before.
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

/* the call raises, wherever memory behind the block has something in it or not */
static void missing(const char *call) {
    static const char *const behind[] = { "", " z: [ 7 8 9 ] ", " z: func [ q ] [ q ] " };
    for (int i = 0; i < 3; i++) {
        char p[1024];
        snprintf(p, sizeof p, "[ h: func [ a b c ] [ c ] one: func [ a ] [ a ] none0: func [] [ 5 ]%s"
                 " e: judge [ %s ] either sin? e [ either = sin-id e 'missing-argument [ 1 ] [ 2 ] ] [ 3 ] ]", behind[i], call);
        t(p, 1);
    }
}

int run_r0_s1_missing_argument_tests(void) {
    r0_s1_init();
    printf("R0-S1 a call with too few arguments\n");

    missing("h 1");                         /* * */
    missing("h 1 2");                       /* * */
    missing("h");
    missing("one");
    missing("+ 1");
    missing("+");
    missing("block-at [ 1 2 ]");
    missing("either 1");
    missing("either 1 [ 2 ]");
    missing("x: ");
    missing("+ 1 one");
    missing("one one one");
    missing("func [ a ]");
    missing("do");
    missing("judge");
    missing("do [ one ] 5");                /* the inner block ends: what follows outside is not taken */
    missing("reduce [ 1 one ]");
    missing("k: func [ n ] [ + n ] k 3");
    missing("k: func [ n ] [ return ] k 3");
    missing("k: func [ n ] [ return one ] k 3");

    /* with the repair of `return`: a missing argument inside its argument, and one behind another return */
    missing("i: func [ n ] [ return n ] k: func [ n ] [ return i ] k 3");
    missing("i: func [ n ] [ return ] k: func [ n ] [ return i n ] k 3");
    t("[ i: func [ n ] [ return ] k: func [ n ] [ e: judge [ i n ] return + 1 n ] k 3 ]", 4);

    /* it is an ordinary SIN!: the program goes on */
    t("[ h: func [ a b c ] [ c ] e: judge [ h 1 ] + 40 2 ]", 42);
    eval("[ h: func [ a b c ] [ c ] h 1 ]");
    CHECK(!r0_s1_ran_cleanly(), "uncaught, it stops the program");
    r0_s1_init();

    /* as before: calls that have all they take, at the very end of a block too */
    t("[ h: func [ a b c ] [ c ] h 1 2 3 ]", 3);
    t("[ h: func [ a b c ] [ c ] h 1 2 h 3 4 5 ]", 5);
    t("[ f: func [] [ 42 ] f ]", 42);
    t("[ f: func [ n ] [ return n ] f 7 ]", 7);
    t("[ x: 5 :x ]", 5);
    t("[ either = 'a 'a [ 1 ] [ 2 ] ]", 1);
    t("[ do [ do [ + 1 2 ] ] ]", 3);

    if (failures == 0) printf("all missing-argument tests passed\n");
    return failures;
}

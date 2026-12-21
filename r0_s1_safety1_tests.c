/* r0_s1_safety1_tests.c - GL-SAFETY1 regression tests.
 *
 * Checked ordinary Glon arithmetic and block operations:
 *   - + - * / trap division by zero, overflow/underflow, minimum negation and
 *     min / -1 with catchable SIN! [math divide-by-zero|overflow <left>];
 *   - arithmetic/comparison/print operands are validated before untagging,
 *     raising SIN! [type <operation> <first-invalid-value>];
 *   - arguments are evaluated left-to-right before that validation;
 *   - block-len/block-at validate block type, region/header/header-count
 *     bounds, index type and range with structured SIN! values;
 *   - raw S1 arithmetic/memory semantics are untouched (frozen s1.c).
 *
 * Each case runs in a fresh runtime with the prelude (needed for mk-string,
 * so malformed-operand tests can build real STRING! values).
 */

#include "r0_s1.h"
#include "m1_layout.h"
#include <stdio.h>
#include <string.h>

static int failures = 0;
static char src[65536];
static int N;

#define CHECK(c, m) do { if (c) printf("  ok: %s\n", m); \
                         else { printf("  FAIL: %s\n", m); failures++; } } while (0)

static void strip_comments(char *s) {
    char *r = s, *w = s;
    while (*r) {
        if (r[0] == ';' && r[1] == ';') { while (*r && *r != '\n') r++; continue; }
        *w++ = *r++;
    }
    *w = 0;
}

static int load_file(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    size_t n = fread(src, 1, sizeof src - 1, f);
    fclose(f);
    src[n] = 0;
    strip_comments(src);
    int err = 0;
    cell b = r0_s1_parse(src, &err);
    if (err) return -2;
    N = r0_s1_run_persistent(b);
    return r0_s1_ran_cleanly() ? 0 : -3;
}

static int fresh(void) {
    cell me = r0_s1_init();
    M[M1_MAIN_ENTRY_CELL] = me;
    M[M1_CURSOR] = 0;
    M[M1_STRESS_CNT] = 0;
    for (int i = 0; i < M1_MAX_TASKS; i++)
        M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_STATE] = TASK_EMPTY;
    if (load_file("jupyter/prelude.glon") != 0) return -1;
    return 0;
}

static int eval(const char *prog) {
    snprintf(src, sizeof src, "%s", prog);
    strip_comments(src);
    int err = 0;
    cell b = r0_s1_parse(src, &err);
    if (err) { N = -1; return -1; }
    N = r0_s1_run_persistent(b);
    return r0_s1_ran_cleanly() ? 0 : -1;
}

static cell res(int i) { return (i >= 0 && i < N) ? r0_s1_result(i, N) : 0; }
static int is_int(cell v, long x) { return r0_tag(v) == T_INT && (long)int_val(v) == x; }
static int sym_is(cell v, const char *name) {
    int t = r0_tag(v);
    if (t != T_WORD && t != T_SET && t != T_GET && t != T_LIT) return 0;
    const char *s = r0_s1_sym_name(word_id(v));
    return s && strcmp(s, name) == 0;
}
static int string_is(cell v, const char *bytes) {
    if (r0_tag(v) != T_STRING) return 0;
    cell p = r0_untag(v);
    cell n = M[p];
    size_t want = strlen(bytes);
    if (n != (cell)want) return 0;
    for (size_t i = 0; i < want; i++)
        if (M[p + 1 + (cell)i] != (cell)(unsigned char)bytes[i]) return 0;
    return 1;
}

static int value_is(const char *prog, long v) {
    if (fresh() != 0) return 0;
    if (eval(prog) != 0) return 0;
    return N == 1 && is_int(res(0), v);
}

/* Evaluate `expr` inside a judge and inspect sin?/sin-type/sin-id/sin-arg.
 * `setup` (may be NULL/empty) runs earlier in the same fresh session. */
static int err_fields(const char *setup, const char *expr,
                      const char *type, const char *id, cell *arg) {
    if (fresh() != 0) return 0;
    if (setup && setup[0] && eval(setup) != 0) return 0;
    char prog[8192];
    snprintf(prog, sizeof prog,
             "[ e: judge [ %s ]  values [ sin? e  sin-type e  sin-id e  sin-arg e ] ]", expr);
    if (eval(prog) != 0) return 0;
    if (N != 4) return 0;
    if (!is_int(res(0), 1)) return 0;
    if (!sym_is(res(1), type)) return 0;
    if (!sym_is(res(2), id)) return 0;
    if (arg) *arg = res(3);
    return 1;
}

int run_r0_s1_safety1_tests(void) {
    printf("R0-S1 GL-SAFETY1: checked arithmetic and block operations\n");

    /* ---------------- valid arithmetic and boundary values ---------------- */
    CHECK(value_is("[ + 2 3 ]", 5) &&
          value_is("[ - 2 3 ]", -1) &&
          value_is("[ * 6 7 ]", 42) &&
          value_is("[ / 7 2 ]", 3) &&
          value_is("[ / -7 2 ]", -3) &&
          value_is("[ / 7 -2 ]", -3) &&
          value_is("[ / -7 -2 ]", 3),
          "A1: ordinary + - * / keep their exact integer semantics");
    CHECK(value_is("[ + " "576460752303423487" " 0 ]", (long)R0_INT_MAX) &&
          value_is("[ + " "-576460752303423488" " 0 ]", (long)R0_INT_MIN) &&
          value_is("[ - " "576460752303423487" " 0 ]", (long)R0_INT_MAX) &&
          value_is("[ * " "-576460752303423488" " 1 ]", (long)R0_INT_MIN) &&
          value_is("[ * " "-576460752303423487" " 1 ]", (long)(-R0_INT_MAX)) &&
          value_is("[ * -1 " "576460752303423487" " ]", (long)(-R0_INT_MAX)) &&
          value_is("[ * 0 " "576460752303423487" " ]", 0) &&
          value_is("[ * 0 " "-576460752303423488" " ]", 0),
          "A2: valid arithmetic at the tagged-integer extremes");
    {
        char p[512];
        snprintf(p, sizeof p, "[ + %ld 10 ]", (long)(R0_INT_MAX - 10));
        CHECK(value_is(p, (long)R0_INT_MAX), "A3: in-range addition near the top still works");
        snprintf(p, sizeof p, "[ / %ld 2 ]", (long)R0_INT_MIN);
        CHECK(value_is(p, (long)(R0_INT_MIN / 2)), "A4: in-range negative division still works");
        snprintf(p, sizeof p, "[ * %ld 2 ]", (long)(R0_INT_MAX / 2));
        CHECK(value_is(p, (long)(R0_INT_MAX - 1)), "A5: in-range multiplication still works");
        snprintf(p, sizeof p, "[ <= %ld %ld ]", (long)R0_INT_MAX, (long)R0_INT_MAX);
        CHECK(value_is(p, 1), "A6: comparisons still accept checked integer extremes");
    }
    CHECK(value_is("[ = 1 1 ]", 1) && value_is("[ = none 0 ]", 0) &&
          value_is("[ = 1 none ]", 0),
          "A7: type-safe identity = is unchanged and is not numeric coercion");

    /* ---------------- overflow / zero / minimum traps ---------------- */
    {
        cell arg = 0;
        char expr[128];
        snprintf(expr, sizeof expr, "+ %ld 1", (long)R0_INT_MAX);
        CHECK(err_fields(NULL, expr, "math", "overflow", &arg) && is_int(arg, (long)R0_INT_MAX),
              "M1: max + 1 raises SIN! [math overflow max]");
        snprintf(expr, sizeof expr, "- %ld 1", (long)R0_INT_MIN);
        CHECK(err_fields(NULL, expr, "math", "overflow", &arg) && is_int(arg, (long)R0_INT_MIN),
              "M2: min - 1 raises SIN! [math overflow min]");
        snprintf(expr, sizeof expr, "- 0 %ld", (long)R0_INT_MIN);
        CHECK(err_fields(NULL, expr, "math", "overflow", &arg) && is_int(arg, 0),
              "M3: 0 - min (negation boundary) raises SIN! [math overflow 0]");
        CHECK(err_fields(NULL, "/ 7 0", "math", "divide-by-zero", &arg) && is_int(arg, 7),
              "M4: division by zero raises SIN! [math divide-by-zero 7]");
        snprintf(expr, sizeof expr, "/ %ld -1", (long)R0_INT_MIN);
        CHECK(err_fields(NULL, expr, "math", "overflow", &arg) && is_int(arg, (long)R0_INT_MIN),
              "M5: min / -1 raises SIN! [math overflow min]");
        snprintf(expr, sizeof expr, "* %ld 2", (long)R0_INT_MAX);
        CHECK(err_fields(NULL, expr, "math", "overflow", &arg) && is_int(arg, (long)R0_INT_MAX),
              "M6: max * 2 raises SIN! [math overflow max]");
        snprintf(expr, sizeof expr, "* %ld -1", (long)R0_INT_MIN);
        CHECK(err_fields(NULL, expr, "math", "overflow", &arg) && is_int(arg, (long)R0_INT_MIN),
              "M7: min * -1 raises SIN! [math overflow min]");
        snprintf(expr, sizeof expr, "* %ld %d", (long)R0_INT_MAX, 2);
        CHECK(err_fields(NULL, expr, "math", "overflow", &arg) && is_int(arg, (long)R0_INT_MAX),
              "M8: overflow error carries the left operand exactly");
    }

    /* ---------------- malformed operands, exact fields/order ---------------- */
    {
        cell arg = 0;
        CHECK(err_fields(NULL, "+ \"x\" 1", "type", "+", &arg) && string_is(arg, "x"),
              "T1: + STRING! 1 raises SIN! [type + <first-invalid string>]");
        CHECK(err_fields(NULL, "+ none 1", "type", "+", &arg) && arg == R0_NONE,
              "T2: + NONE 1 raises SIN! [type + none]");
        CHECK(err_fields(NULL, "+ 1 none", "type", "+", &arg) && arg == R0_NONE,
              "T3: + 1 NONE reports the second operand as first invalid");
        CHECK(err_fields(NULL, "- \"x\" none", "type", "-", &arg) && string_is(arg, "x"),
              "T4: both operands bad reports the leftmost invalid operand");
        CHECK(err_fields(NULL, "* none 1", "type", "*", &arg) && arg == R0_NONE,
              "T5: * rejects NONE");
        CHECK(err_fields(NULL, "/ none 1", "type", "/", &arg) && arg == R0_NONE,
              "T6: / rejects NONE before division checks");
        CHECK(err_fields(NULL, "< none 0", "type", "<", &arg) && arg == R0_NONE,
              "T7: < rejects NONE");
        CHECK(err_fields(NULL, "> 0 none", "type", ">", &arg) && arg == R0_NONE,
              "T8: > rejects NONE");
        CHECK(err_fields(NULL, "<= \"x\" \"y\"", "type", "<=", &arg) && string_is(arg, "x"),
              "T9: <= rejects non-integer");
        CHECK(err_fields(NULL, ">= 1 \"y\"", "type", ">=", &arg) && string_is(arg, "y"),
              "T10: >= rejects non-integer");
        CHECK(err_fields(NULL, "print \"x\"", "type", "print", &arg) && string_is(arg, "x"),
              "T11: print STRING! raises SIN! [type print <value>]");
        CHECK(err_fields(NULL, "print none", "type", "print", &arg) && arg == R0_NONE,
              "T12: print NONE raises SIN! [type print none]");
    }
    {
        if (fresh() == 0) {
            eval("[ x: 0  e: judge [ + none x: + x 1 ]  values [ x sin-type e sin-id e ] ]");
            CHECK(r0_s1_ran_cleanly() && N == 3 && is_int(res(0), 1) &&
                  sym_is(res(1), "type") && sym_is(res(2), "+"),
                  "T13: both operands are evaluated left-to-right before validation (x=1)");
        } else CHECK(0, "T13: setup");
        if (fresh() == 0) {
            eval("[ x: 0  e: judge [ + / 1 0 x: + x 1 ]  values [ x sin-type e sin-id e ] ]");
            CHECK(r0_s1_ran_cleanly() && N == 3 && is_int(res(0), 0) &&
                  sym_is(res(1), "math") && sym_is(res(2), "divide-by-zero"),
                  "T14: a raising first argument aborts before the second is evaluated (x=0)");
        } else CHECK(0, "T14: setup");
        if (fresh() == 0) {
            eval("[ x: 0  e: judge [ + \"bad\" x: + x 10 ]  values [ x sin-id e ] ]");
            CHECK(r0_s1_ran_cleanly() && N == 2 && is_int(res(0), 10) &&
                  sym_is(res(1), "+"),
                  "T15: an invalid first value does not skip evaluation of the second argument (x=10)");
        } else CHECK(0, "T15: setup");
    }
    CHECK(value_is("[ e: judge [ / 1 0 ]  x: 5  x ]", 5),
          "T16: execution continues after a judged arithmetic error");
    if (fresh() == 0) {
        eval("[ + none 1 ]");
        cell t = 0, i = 0, a = 0;
        int unc = r0_s1_uncaught_error(&t, &i, &a);
        CHECK(!r0_s1_ran_cleanly() && unc && sym_is(t, "type") && sym_is(i, "+") &&
              a == R0_NONE, "T17: uncaught type error reports structured SIN! fields");
    } else CHECK(0, "T17: setup");

    /* ---------------- checked block-len / block-at ---------------- */
    CHECK(value_is("[ block-len [ 1 2 3 ] ]", 3) &&
          value_is("[ block-len [] ]", 0) &&
          value_is("[ block-at [ 7 8 9 ] 0 ]", 7) &&
          value_is("[ block-at [ 7 8 9 ] 2 ]", 9),
          "B1: loader block-len/block-at values");
    if (fresh() == 0) {
        eval("[ b: [ [ 10 20 ] 30 ]  values [ block-len b  block-at b 0  block-at block-at b 0 1 ] ]");
        CHECK(r0_s1_ran_cleanly() && N == 3 && is_int(res(0), 2) && r0_tag(res(1)) == T_BLOCK &&
              is_int(res(2), 20), "B2: nested block values and block-at return values unchanged");
    } else CHECK(0, "B2: setup");
    if (fresh() == 0) {
        eval("[ b: reduce [ 10 20 30 ]  values [ block-len b  block-at b 1 ] ]");
        CHECK(r0_s1_ran_cleanly() && N == 2 && is_int(res(0), 3) && is_int(res(1), 20),
              "B3: managed reduce blocks work with checked block-len/block-at");
    } else CHECK(0, "B3: setup");
    {
        char setup[256];
        snprintf(setup, sizeof setup,
                 "[ g: masm [ LIT G1_OUT LIT T_BLOCK ADD ARITY 1 EXIT ] b: g ]");
        M[G1_OUT] = 0;
        CHECK(err_fields(setup, "block-at b 0", "range", "block-at", NULL),
              "B4: fixed G1_OUT byte block with zero length rejects index 0 as range");
        M[G1_OUT] = 0;
    }

    /* wrong operand types and corrupt blocks */
    {
        cell arg = 0;
        CHECK(err_fields(NULL, "block-len \"abc\"", "type", "block-len", &arg) &&
              string_is(arg, "abc"), "B5: block-len STRING! raises type block-len <string>");
        CHECK(err_fields(NULL, "block-len 5", "type", "block-len", &arg) &&
              is_int(arg, 5), "B6: block-len 5 raises type block-len 5");
        CHECK(err_fields(NULL, "block-len none", "type", "block-len", &arg) &&
              arg == R0_NONE, "B7: block-len NONE raises type block-len none");
        CHECK(err_fields(NULL, "block-at \"abc\" 0", "type", "block-at", &arg) &&
              string_is(arg, "abc"), "B8: block-at validates the block before the index");
        CHECK(err_fields(NULL, "block-at none -1", "type", "block-at", &arg) &&
              arg == R0_NONE, "B9: block-at NONE block reports type block-at none");
    }
    {
        cell arg = 0;
        CHECK(err_fields("[ b: [ 1 2 3 ] ]", "block-at b -1", "range", "block-at", &arg) &&
              is_int(arg, -1), "B10: negative index raises SIN! [range block-at -1]");
        CHECK(err_fields("[ b: [ 1 2 3 ] ]", "block-at b 3", "range", "block-at", &arg) &&
              is_int(arg, 3), "B11: index == length raises SIN! [range block-at 3]");
        CHECK(err_fields("[ b: [ 1 2 3 ] ]", "block-at b 100000", "range", "block-at", &arg) &&
              is_int(arg, 100000), "B12: out-of-range index never reads memory");
        CHECK(err_fields("[ b: [ 1 2 3 ] ]", "block-at b \"x\"", "type", "block-at", &arg) &&
              string_is(arg, "x"), "B13: non-integer index raises SIN! [type block-at <string>]");
        CHECK(err_fields("[ b: [ 1 2 3 ] ]", "block-at b none", "type", "block-at", &arg) &&
              arg == R0_NONE, "B14: NONE index raises SIN! [type block-at none]");
        CHECK(err_fields("[ b: [ 1 2 3 ] ]", "block-at b reduce [1]", "type", "block-at", &arg) &&
              r0_tag(arg) == T_BLOCK, "B15: block index raises SIN! [type block-at <block>]");
    }
    {
        cell arg = 0;
        char setup[256], expr[128];
        long forged = 123;
        snprintf(setup, sizeof setup,
                 "[ g: masm [ LIT %ld LIT T_BLOCK ADD ARITY 1 EXIT ] b: g ]", forged);
        CHECK(err_fields(setup, "block-len b", "type", "block-len", &arg) &&
              arg == mk_block(forged), "B16: forged low-address T_BLOCK is a structured error");
        CHECK(err_fields(setup, "block-at b -1", "type", "block-at", &arg) &&
              arg == mk_block(forged), "B17: block-at on a corrupt block reports the block first");
        forged = 39008;   /* 16-aligned, inside managed heap, header cleared below */
        if (fresh() == 0) {
            cell h = forged - GC_HDR_STRIDE;
            M[h] = 0;
            M[h + GC_HDR_FLAGS] = 0;
            snprintf(setup, sizeof setup,
                     "[ g: masm [ LIT %ld LIT T_BLOCK ADD ARITY 1 EXIT ] b: g"
                     "  e: judge [ block-len b ]  values [ sin? e sin-type e sin-id e sin-arg e ] ]",
                     forged);
            eval(setup);
            CHECK(r0_s1_ran_cleanly() && N == 4 && is_int(res(0), 1) &&
                  sym_is(res(1), "type") && sym_is(res(2), "block-len") &&
                  res(3) == mk_block(forged),
                  "B18: forged managed-address T_BLOCK is rejected");
        } else CHECK(0, "B18: setup");
        forged = 60000;
        snprintf(setup, sizeof setup,
                 "[ g: masm [ LIT %ld LIT T_BLOCK ADD ARITY 1 EXIT ] b: g ]", forged);
        CHECK(err_fields(setup, "block-len b", "type", "block-len", &arg) &&
              arg == mk_block(forged), "B19: forged above-loader T_BLOCK is rejected");
        snprintf(expr, sizeof expr, "block-at [ 1 2 ] %ld", (long)R0_INT_MAX);
        CHECK(err_fields(NULL, expr, "range", "block-at", &arg) &&
              is_int(arg, (long)R0_INT_MAX), "B20: extreme index is a range error, not a crash");
    }
    /* corrupt count on a managed block and a fixed G1 buffer */
    {
        cell braw = 0, arg = 0;
        if (fresh() == 0) {
            eval("[ b: reduce [ 1 2 3 ] b ]");
            if (N == 1 && r0_tag(res(0)) == T_BLOCK) braw = res(0);
            cell p = r0_untag(braw);
            M[p] = 100000;
            if (eval("[ e: judge [ block-len b ]  values [ sin-type e sin-id e sin-arg e ] ]") == 0 &&
                N == 3 && sym_is(res(0), "type") && sym_is(res(1), "block-len"))
                arg = res(2);
            CHECK(arg == braw, "B21: corrupt managed block count is rejected by bounds");
        } else CHECK(0, "B21: setup");
        if (fresh() == 0) {
            eval("[ g: masm [ LIT G1_OUT LIT T_BLOCK ADD ARITY 1 EXIT ] b: g ]");
            M[G1_OUT] = G1_OUT_CAP + 1;
            eval("[ e: judge [ block-len b ]  values [ sin-type e sin-id e sin-arg e ] ]");
            CHECK(r0_s1_ran_cleanly() && N == 3 && sym_is(res(0), "type") &&
                  sym_is(res(1), "block-len") && res(2) == mk_block(G1_OUT),
                  "B22: fixed G1_OUT count above capacity is rejected");
            M[G1_OUT] = 0;
        } else CHECK(0, "B22: setup");
    }
    CHECK(value_is("[ e: judge [ block-at [ 1 2 ] 5 ]  + 2 3 ]", 5),
          "B23: execution continues after a judged block error");

    if (failures == 0) printf("all GL-SAFETY1 tests passed\n");
    return failures;
}

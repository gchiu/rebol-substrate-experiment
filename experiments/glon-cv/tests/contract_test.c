/* tests/contract_test.c -- what a compiled routine may touch.
 *
 *   contract_test FILE... -- the Glon files of the application, compiled routines included
 *
 * Every masm routine of either application that is loaded is run beside a masm word that takes
 * the same arguments and does nothing, from the same saved memory; whatever
 * differs afterwards, in all of S1's memory, is what the routine itself did.
 * Allowed: its result, the scratch cells the compiler uses (A B C F, M1_S0 to
 * M1_S8), dead data-stack cells above the top, and elements 0 to n - 1 of the
 * matrix it is documented to write.  Built like tests/kernel_test.c. */
#include "r0_s1.h"
#include "m1_layout.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GUARD 1024
_Static_assert(T_STRING == 12, "tools/methodc.py: T_STRING");
#define N 1600                          /* 40 x 40 */
#define CELLS ((size_t)GLON_PROFILE_MEM_CELLS)

static char *slurp(const char *p) {
    FILE *f = fopen(p, "rb"); if (!f) return NULL;
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    char *s = malloc((size_t)n + 1);
    if (!s || fread(s, 1, (size_t)n, f) != (size_t)n) { fclose(f); free(s); return NULL; }
    s[n] = 0; fclose(f);
    for (char *r = s, *w = s; ; r++) {
        if (r[0] == ';' && r[1] == ';') while (*r && *r != '\n') r++;
        *w++ = *r;
        if (!*r) break;
    }
    return s;
}
static r0_s1_outcome oc;
static cell parse(const char *src) {
    int e = 0; cell p = r0_s1_parse(src, &e);
    if (e) { printf("PARSE ERROR %.60s\n", src); exit(1); }
    return p;
}
static void exec(cell prog, const char *what) {
    r0_s1_session_run_block(prog, &oc);
    if (oc.status != R0S1_OUT_OK) { printf("FAIL %.60s (status %d)\n", what, (int)oc.status); exit(1); }
}
static cell value(const char *src) { exec(parse(src), src); return r0_s1_result(oc.count - 1, oc.count); }

static int fails;
static void check(int ok, const char *what) { printf("  %s %s\n", ok ? "ok  " : "FAIL", what); fails += !ok; }

static const struct { const char *name, *args; int arity; const char *writes; } T[] = {
    { "cv/pgm-row",   "line 0 600 dst 0 1600 255", 7, "dst" },
    { "cv/pgm-row",   "line 0 600 dst 0 1600",     6, "dst" },      /* the line detection application's */
    { "cv/threshold", "src dst 1600 127 255 0",    6, "dst" },
    { "cv/scan",      "src 0 1600 40 1 40 0 255",  8, NULL },
    { "cv/border",    "bits 40 40 255 dst",        5, "dst" },
    { "matrix/poke",  "dst 7 99",                  0, "dst" },
    { "cv/convolve",  "src dst 40 40 kernel 3 1 0", 8, "dst" },
    { "cv/hough",     "src 1600 40 0 dst 1600 src 180 180", 9, "dst" },
    { "cv/hough",     "src 1600 40 1 dst 1600 src 256 300", 9, "dst" },
    { "cv/above",     "src 0 1600 40 40 255",      6, NULL },
    { "cv/cross",     "100 700 800 256 900000",    5, NULL },
};

int main(int argc, char **argv) {
    static cell m0[GLON_PROFILE_MEM_CELLS], m1[GLON_PROFILE_MEM_CELLS];
    cell me = r0_s1_init();
    M[M1_MAIN_ENTRY_CELL] = me;
    for (int i = 0; i < M1_MAX_TASKS; i++) M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_STATE] = TASK_EMPTY;
    for (int a = 1; a < argc; a++) {
        char *s = slurp(argv[a]);
        if (!s) { printf("cannot read %s\n", argv[a]); return 1; }
        exec(parse(s), argv[a]);
        free(s);
    }
    char src[2000];
    value("grow: func [s n] [ either <= n 1 [ s ] [ grow s/+ s s / n 2 ] ]"
          " bytes: grow mk-string [ 0 200 127 128 255 3 90 131 ] 1024"
          " mk: func [x] [ s/+ x mk-string [] ]"
          " src: mk bytes dst: mk bytes bits: mk bytes line: grow \"12 200 7 255 \" 64"
          " nop0: masm 3 [ DROP DROP DROP ARITY 0 EXIT ]"     /* a store has no result */
          " kernel: mk mk-string [ 0 1 0 1 1 1 0 1 0 ] kernel: s/+ s/span bytes 0 1024 s/+ kernel s/span bytes 0 1024"
          " nop2: masm 2 [ DROP DROP LIT 0 ARITY 1 EXIT ]"
          " nop3: masm 3 [ DROP DROP DROP LIT 0 ARITY 1 EXIT ]"
          " nop4: masm 4 [ DROP DROP DROP DROP LIT 0 ARITY 1 EXIT ]"
          " nop8: masm 8 [ DROP DROP DROP DROP DROP DROP DROP DROP LIT 0 ARITY 1 EXIT ]"
          " nop9: masm 9 [ DROP DROP DROP DROP DROP DROP DROP DROP DROP LIT 0 ARITY 1 EXIT ]"
          " nop5: masm 5 [ DROP DROP DROP DROP DROP LIT 0 ARITY 1 EXIT ]"
          " nop6: masm 6 [ DROP DROP DROP DROP DROP DROP LIT 0 ARITY 1 EXIT ]"
          " nop7: masm 7 [ DROP DROP DROP DROP DROP DROP DROP LIT 0 ARITY 1 EXIT ] 0");
    if (value("e: judge [ probe: :cv/threshold 1 ] either sin? e [ 0 ] [ 1 ]") != mk_int(0))
        value("cv/threshold src bits 1600 127 255 0");      /* border's input */
    int tested = 0;
    for (size_t t = 0; t < sizeof T / sizeof *T; t++) {
        snprintf(src, sizeof src, "e: judge [ probe: :%s 1 ] either sin? e [ 0 ] [ 1 ]", T[t].name);
        if (value(src) == mk_int(0)) continue;          /* not in this application */
        snprintf(src, sizeof src, ":%s", T[t].name);
        cell word = value(src);
        if (T[t].arity && M[r0_untag(word) + RAW_ARITY] != T[t].arity) continue;
        tested++;
        printf("%s %s\n", T[t].name, T[t].args);
        /* one program for both, so that only the word it finds differs */
        snprintf(src, sizeof src, "probe: :%s 0", T[t].name);
        cell be_real = parse(src);
        snprintf(src, sizeof src, "probe: :nop%d 0", T[t].arity);
        cell be_idle = parse(src);
        snprintf(src, sizeof src, "probe %s", T[t].args);
        exec(be_idle, "probe");
        cell prog = parse(src);
        cell to = T[t].writes ? r0_untag(value(T[t].writes)) + 1 + GUARD : 0;
        snprintf(src, sizeof src, ":nop%d", T[t].arity);
        cell nop = value(src);
        exec(prog, "nop");                              /* settle whatever a first run changes */
        memcpy(m0, M, sizeof m0);
        exec(prog, "nop");
        cell collected = M[GC_COLLECT_CNT];
        memcpy(m1, M, sizeof m1);
        memcpy(M, m0, sizeof m0);
        exec(be_real, "probe");
        exec(prog, T[t].name);
        long which = 0, regs = 0, code = 0, scratch = 0, above = 0, dest = 0, other = 0, high = 0, res = 0;
        for (size_t i = 0; i < CELLS; i++) {
            if (M[i] == m1[i]) continue;
            cell c = (cell)i;
            if (c < 256) { regs++; printf("    register %ld: %ld, was %ld\n", (long)c, (long)M[i], (long)m1[i]); }
            /* the evaluator's own note of which word it called */
            else if ((M[i] == word && m1[i] == nop) || (M[i] == M[r0_untag(word)] && m1[i] == m1[r0_untag(nop)])
                     || (M[i] == r0_untag(word) && m1[i] == r0_untag(nop))) which++;
            else if (c < M[RV_DSLIM] - R0S1_DS_GUARD) { code++; printf("    code %ld: %ld, was %ld\n", (long)c, (long)M[i], (long)m1[i]); }
            else if (c < R0S1_DS_INIT) { above++; if (R0S1_DS_INIT - c > high) high = R0S1_DS_INIT - c; }
            else if (c == RV_SCRATCH_A || c == RV_SCRATCH_B || c == RV_SCRATCH_C || c == RV_SCRATCH_F
                     || (c >= M1_S0 && c <= M1_S0 + 8)) scratch++;
            else if (to && c >= to && c < to + N) dest++;
            else if (c >= RV_RES_BUF && c < RV_RES_BUF + 4) res++;
            else { if (other++ < 8) printf("    cell %ld: %ld, was %ld\n", (long)c, (long)M[i], (long)m1[i]); }
        }
        printf("  changed: %ld elements of %s, %ld scratch cells, %ld data-stack cells (deepest %ld), %ld result\n",
               dest, T[t].writes ? T[t].writes : "nothing", scratch, above, high, res);
        check(regs == 0, "stack pointers and machine registers as after the word that does nothing");
        check(code == 0, "emitted code unchanged");
        check(other == 0, "nothing else in S1's memory changed: no allocation, no neighbour, no runtime cell");
        check(M[GC_COLLECT_CNT] == collected, "no collection");
    }
    printf("%d routines, %d failures\n", tested, fails);
    return fails != 0 || !tested;
}

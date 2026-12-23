/* tests/kernel_test.c -- run Glon files, then expressions, in one session and
 * time them (a test program; the application needs only the unmodified host).
 *
 *   kernel_test FILE... [-t NAME REPS EXPR | -e EXPR | -f CASES]...
 *
 * -e prints the molded results of EXPR; -t runs it REPS times and prints the
 * mean time; -f does as -e for each line of a file.  Built as tests/core-v2/libload.c is (see check.sh). */
#define _POSIX_C_SOURCE 200809L   /* clock_gettime */
#include "r0_s1.h"
#include "m1_layout.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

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
static double ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static int run(const char *src, const char *what, r0_s1_outcome *oc) {
    int perr = 0; cell prog = r0_s1_parse(src, &perr);
    if (perr) { printf("PARSE ERROR in %s\n", what); return 1; }
    r0_s1_session_run_block(prog, oc);
    if (oc->status != R0S1_OUT_OK) {
        printf("FAIL %s (status %d", what, (int)oc->status);
        static char t[200];
        if (oc->status == R0S1_OUT_UNCAUGHT_SIN)
            for (int k = 0; k < 3; k++) { r0_s1_mold(k == 0 ? oc->sin_type : k == 1 ? oc->sin_id : oc->sin_arg, t, sizeof t); printf(" %s", t); }
        printf(")\n");
        return 1;
    }
    return 0;
}
static void results(const r0_s1_outcome *oc) {
    static char buf[70000];
    for (int k = 0; k < oc->count; k++) { r0_s1_mold(r0_s1_result(k, oc->count), buf, sizeof buf); printf(" %s", buf); }
    printf("\n");
}
int main(int argc, char **argv) {
    cell me = r0_s1_init();
    M[M1_MAIN_ENTRY_CELL] = me;
    for (int i = 0; i < M1_MAX_TASKS; i++) M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_STATE] = TASK_EMPTY;
    r0_s1_outcome oc;
    for (int a = 1; a < argc; a++) {
        if (!strcmp(argv[a], "-e") && a + 1 < argc) {
            a++;
            if (run(argv[a], argv[a], &oc)) return 1;
            printf("=");
            results(&oc);
        } else if (!strcmp(argv[a], "-f") && a + 1 < argc) {
            char *src = slurp(argv[++a]);
            if (!src) return 1;
            for (char *l = strtok(src, "\n"); l; l = strtok(NULL, "\n")) {
                cell loader = M[GC_LOADER_HP];          /* the line itself is not kept */
                if (run(l, l, &oc)) return 1;
                printf("=");
                results(&oc);
                fflush(stdout);
                M[GC_LOADER_HP] = loader;
            }
            free(src);
        } else if (!strcmp(argv[a], "-t") && a + 3 < argc) {
            int reps = atoi(argv[a + 2]);
            double best = 1e30, sum = 0;
            for (int k = 0; k < reps; k++) {
                double t = ms();
                if (run(argv[a + 3], argv[a + 1], &oc)) return 1;
                t = ms() - t; sum += t; if (t < best) best = t;
            }
            printf("TIME %s mean %.3f best %.3f ms\n", argv[a + 1], sum / reps, best);
            a += 3;
        } else {
            char *src = slurp(argv[a]);
            if (!src) { printf("cannot read %s\n", argv[a]); return 1; }
            int bad = run(src, argv[a], &oc);
            free(src);
            if (bad) return 1;
            printf("LOADED %s code_free %ld\n", argv[a], (long)R0S1_CODE_LIMIT - (long)(M[RV_DSLIM] - R0S1_DS_GUARD));
        }
    }
    return 0;
}

/* wrap.c - GL-FV1 differential-test hook around the FROZEN s1_run.
 * Linked with -Wl,--wrap=s1_run: every call of s1_run from another object
 * (tests.c, adversarial.c, claims.c, rand_driver.c) comes here first.
 * Records the memory image before the run (S1_IMG) and the result after it
 * (S1_RES), in the format of the Lean runner. s1.c itself is not modified. */
#define _POSIX_C_SOURCE 200809L
#include "s1.h"
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

extern cell M[MEM_CELLS];
void __real_s1_run(cell start);

static FILE *img, *res;
static int seq;
/* set by a driver to label the next run with its own program id */
int s1_wrap_id = -1;

static FILE *open_env(const char *name) {
    const char *p = getenv(name);
    FILE *f = fopen(p ? p : "/dev/null", "w");
    if (!f) { perror(name); exit(2); }
    return f;
}

static void hex_of(FILE *src, FILE *dst) {
    int ch;
    rewind(src);
    while ((ch = fgetc(src)) != EOF) fprintf(dst, "%02x", ch);
}

static void dump_mem(FILE *f) {
    for (long i = 0; i < MEM_CELLS; i++)
        if (M[i] != 0) fprintf(f, "%ld %ld\n", i, (long)M[i]);
}

void __wrap_s1_run(cell start) {
    if (!img) { img = open_env("S1_IMG"); res = open_env("S1_RES"); }
    int id = s1_wrap_id >= 0 ? s1_wrap_id : seq;
    seq++;
    fprintf(img, "P %d %ld\n", id, (long)start);
    dump_mem(img);
    fprintf(img, "E\n");
    fflush(img);

    fflush(stdout); fflush(stderr);
    FILE *to = tmpfile(), *te = tmpfile();
    int o = dup(1), e = dup(2);
    dup2(fileno(to), 1); dup2(fileno(te), 2);
    __real_s1_run(start);
    fflush(stdout); fflush(stderr);
    dup2(o, 1); dup2(e, 2); close(o); close(e);

    /* s1_run returns only at OP_HALT or after an unknown opcode; IP is past it */
    cell ip = M[REG_IP];
    const char *status = (ip >= 1 && ip <= MEM_CELLS && M[ip - 1] == OP_HALT) ? "halt" : "badop";
    fprintf(res, "R %d %s -\nO ", id, status);
    hex_of(to, res);
    fprintf(res, "\nX ");
    hex_of(te, res);
    fprintf(res, "\n");
    dump_mem(res);
    fprintf(res, "E\n");
    fflush(res);
    fclose(to); fclose(te);
}

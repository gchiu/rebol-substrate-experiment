/* run_images.c RESULTS < IMAGES - memory images (P id start / address value / E) given to
 * s1_run one after another; what each leaves goes to RESULTS in the format of the Lean
 * runner.  For any width of cell and of long, also Windows, where long has 32 bits. */
#include "s1.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#define BINARY_OUTPUT _setmode(1, _O_BINARY); _setmode(2, _O_BINARY)
#else
#include <unistd.h>
#define BINARY_OUTPUT (void)0
#endif
#undef printf
extern cell M[MEM_CELLS];
static FILE *res;

/* Not tmpfile(): on Windows it writes to the root of the drive and runs out of names. */
static char name[2][1000];
static FILE *scratch(const char *results, const char *end) {
    char *n = name[end[1] == 'e'];
    snprintf(n, sizeof *name, "%s%s", results, end);
    return fopen(n, "w+b");
}

static void take(FILE *f, const char *what) {
    int ch;
    fputs(what, res);
    rewind(f);
    while ((ch = fgetc(f)) != EOF) fprintf(res, "%02x", ch);
    fputs("\n", res);
    fclose(f);
}

int main(int argc, char **argv) {
    static char line[256];
    int64_t start = 0, a, v;
    long id = 0;
    res = fopen(argc > 1 ? argv[1] : "", "wb");
    if (!res) return 2;
    int o = dup(1), e = dup(2);
    while (fgets(line, sizeof line, stdin)) {
        if (line[0] == 'P') {
            char *p;
            id = strtol(line + 1, &p, 10); start = strtoll(p, 0, 10);
            memset(M, 0, sizeof(cell) * MEM_CELLS);
        } else if (line[0] == 'E') {
            FILE *to = scratch(argv[1], ".o"), *te = scratch(argv[1], ".e");
            if (!to || !te) return 3;
            fflush(stdout); fflush(stderr);
            dup2(fileno(to), 1); dup2(fileno(te), 2); BINARY_OUTPUT;
            s1_run((cell)start);
            fflush(stdout); fflush(stderr);
            dup2(o, 1); dup2(e, 2);
            /* s1_run returns only at OP_HALT or behind an unknown opcode */
            cell ip = M[REG_IP];
            fprintf(res, "R %ld %s -\n", id, ip >= 1 && ip <= MEM_CELLS && M[ip - 1] == OP_HALT ? "halt" : "badop");
            take(to, "O "); take(te, "X ");
            for (long i = 0; i < MEM_CELLS; i++) if (M[i]) fprintf(res, "%ld %" PRId64 "\n", i, (int64_t)M[i]);
            fputs("E\n", res); fflush(res);
        } else {
            char *p;
            a = strtoll(line, &p, 10); v = strtoll(p, 0, 10);
            if (a >= 0 && a < MEM_CELLS) M[a] = (cell)v;
        }
    }
    remove(name[0]); remove(name[1]);
    return fclose(res) != 0;
}

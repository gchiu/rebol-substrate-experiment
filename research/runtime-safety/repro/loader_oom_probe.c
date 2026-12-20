/* loader_oom_probe.c - standalone reproduction/regression probe for the
 * loader-heap exhaustion path (GL-SAFETY0).
 *
 * Build from the repository root:
 *   cc -std=c17 -fwrapv -O1 -g -I. \
 *      research/runtime-safety/repro/loader_oom_probe.c r0_s1_runtime.c s1.c \
 *      -o /tmp/loader_oom_probe
 *
 * It parses one source containing 35 quoted 500-byte string literals. The
 * loader heap cannot hold all the literal blocks, so the parser must fail
 * with R0S1_PARSE_LOADER_EXHAUSTED, return R0_NONE, restore the loader heap
 * pointer, and not write through a failed allocation.
 */
#include "r0_s1.h"
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    r0_s1_init();
    cell hp0 = M[GC_LOADER_HP];
    size_t cap = 20000;
    char *src = malloc(cap);
    if (!src) return 2;
    size_t p = 0;
    src[p++] = '[';
    for (int k = 0; k < 35; k++) {
        src[p++] = ' ';
        src[p++] = '"';
        for (int j = 0; j < 500; j++) src[p++] = 'x';
        src[p++] = '"';
    }
    src[p++] = ' ';
    src[p++] = ']';
    src[p] = 0;

    int err = 0;
    cell b = r0_s1_parse(src, &err);
    int kind = r0_s1_parse_error_kind();
    int ok = err && kind == R0S1_PARSE_LOADER_EXHAUSTED &&
             b == R0_NONE && M[GC_LOADER_HP] == hp0;
    printf("err=%d kind=%d b_none=%d hp_restored=%d\n",
           err, kind, b == R0_NONE, M[GC_LOADER_HP] == hp0);
    free(src);
    return ok ? 0 : 1;
}

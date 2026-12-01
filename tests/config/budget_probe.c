/* tests/config/budget_probe.c -- GPK-2 C4: the authoritative code and
 * capacity budget of a configuration.  Built with the configuration's memory
 * profile (as glon is), it loads a library chain the way the glon CLI does
 * (;; comments stripped, each file run in the persistent session) and prints,
 * after the runtime and after each library:
 *
 *   RUNTIME code=N code_limit=L free=F loader_cap=C globals_cap=G symbols_cap=S sites_cap=T
 *   LIB path=P ok=1 code=+D free=F loader_used=U globals=G symbols=S sites=T
 *
 * free = code cells left below the code limit (CODE_CAP minus the 256-cell
 * data-stack reserve).  A library that fails to load prints ok=0 and its
 * outcome, and the probe exits 1.
 *
 *   budget_probe ROOT LIB...        (paths relative to ROOT) */
#define _POSIX_C_SOURCE 200809L
#include "r0_s1.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

cell asm_here(void);

static long symbols_used(void) {
    long n = 0;
    for (cell id = 0; id < (cell)R0S1_SYM_CAP; id++) if (r0_s1_sym_name(id)) n++;
    return n;
}

static void usage_line(const char *tag, const char *path, int ok, long delta) {
    cell g, gcap, s, scap;
    r0_s1_global_usage(&g, &gcap);
    r0_s1_site_usage(&s, &scap);
    long loader = (long)(M[GC_LOADER_HP] - R0S1_LOAD_BASE);
    printf("%s path=%s ok=%d code=+%ld free=%ld loader_used=%ld globals=%ld symbols=%ld sites=%ld\n",
           tag, path, ok, delta, (long)R0S1_CODE_LIMIT - (long)asm_here(), loader, (long)g, symbols_used(), (long)s);
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: budget_probe ROOT LIB...\n"); return 2; }
    const char *root = argv[1];
    r0_s1_init();
    {
        cell g, gcap, s, scap;
        r0_s1_global_usage(&g, &gcap);
        r0_s1_site_usage(&s, &scap);
        printf("RUNTIME code=%ld code_limit=%ld free=%ld loader_cap=%ld globals_cap=%ld symbols_cap=%ld sites_cap=%ld\n",
               (long)r0_s1_code_size(), (long)R0S1_CODE_LIMIT, (long)R0S1_CODE_LIMIT - (long)asm_here(),
               (long)(R0S1_HEAP_LIMIT - R0S1_LOAD_BASE), (long)gcap, (long)R0S1_SYM_CAP, (long)scap);
        usage_line("START", "-", 1, 0);
    }
    static char buf[400000];
    for (int i = 2; i < argc; i++) {
        char path[4096];
        snprintf(path, sizeof path, "%s/%s", root, argv[i]);
        FILE *f = fopen(path, "rb");
        if (!f) { printf("LIB path=%s ok=0 error=cannot-open\n", argv[i]); return 1; }
        size_t n = fread(buf, 1, sizeof buf - 1, f);
        fclose(f);
        buf[n] = 0;
        char *r = buf, *w = buf;   /* strip ;; comments outside strings, as glon does */
        int in_str = 0;
        while (*r) {
            if (*r == '"') in_str = !in_str;
            if (!in_str && r[0] == ';' && r[1] == ';') { while (*r && *r != '\n') r++; continue; }
            *w++ = *r++;
        }
        *w = 0;
        long before = (long)asm_here();
        int perr = 0;
        cell prog = r0_s1_parse(buf, &perr);
        r0_s1_outcome oc;
        if (perr) r0_s1_session_parse_error(&oc);
        else r0_s1_session_run_block(prog, &oc);
        int ok = oc.status == R0S1_OUT_OK;
        if (!ok) {
            printf("LIB path=%s ok=0 status=%s detail=%s code=+%ld free=%ld\n", argv[i],
                   r0_s1_outcome_status_name(oc.status), r0_s1_outcome_detail_name(oc.detail),
                   (long)asm_here() - before, (long)R0S1_CODE_LIMIT - (long)asm_here());
            return 1;
        }
        usage_line("LIB", argv[i], 1, (long)asm_here() - before);
    }
    return 0;
}

/* code_dump.c - the fast backend, and when the program ends the code region of M to
 * the file named by S1_DUMP: its end, then M[256] up to it.  For translate.py. */
#include "../s1-fast/s1_fast.c"
#include <stdlib.h>

__attribute__((destructor)) static void dump(void) {
    const char *name = getenv("S1_DUMP");
    FILE *f = name ? fopen(name, "w") : 0;
    if (!f) return;
    fprintf(f, "%ld\n", (long)here);
    for (cell i = CODE_BASE; i < here; i++) fprintf(f, "%ld\n", (long)M[i]);
    fclose(f);
}

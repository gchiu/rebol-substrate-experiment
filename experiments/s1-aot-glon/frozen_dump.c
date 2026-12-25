/* frozen_dump.c - frozen S1, and when the program ends its code region to the file named by S1_DUMP,
 * in the form of ../s1-aot/code_dump.c, and whole also where a long has 32 bits (Windows).  For bootstrap.sh,
 * so that no other interpreter takes part. */
#include S1_FROZEN_SOURCE
#include <stdlib.h>

__attribute__((destructor)) static void dump(void) {
    const char *name = getenv("S1_DUMP");
    FILE *f = name ? fopen(name, "w") : 0;
    if (!f) return;
    fprintf(f, "%lld\n", (long long)here);
    for (cell i = CODE_BASE; i < here; i++) fprintf(f, "%lld\n", (long long)M[i]);
    fclose(f);
}

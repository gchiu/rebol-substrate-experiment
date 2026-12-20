/* rand_driver.c - loads memory images (P/E blocks on stdin) into the frozen
 * machine and calls s1_run on each (recorded by wrap.c). */
#include "s1.h"
#include <stdio.h>
#include <string.h>

extern cell M[MEM_CELLS];
extern int s1_wrap_id;

int main(void) {
    char line[256];
    long start = 0;
    int id = 0;
    while (fgets(line, sizeof line, stdin)) {
        long a, v;
        if (sscanf(line, "P %d %ld", &id, &start) == 2) {
            memset(M, 0, sizeof(cell) * MEM_CELLS);
        } else if (line[0] == 'E') {
            s1_wrap_id = id;
            s1_run((cell)start);
        } else if (sscanf(line, "%ld %ld", &a, &v) == 2) {
            if (a >= 0 && a < MEM_CELLS) M[a] = (cell)v;
        }
    }
    return 0;
}

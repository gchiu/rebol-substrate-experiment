/* s1_aot.h - does the native code in this program still belong to the S1 code in M? */
#ifndef S1_AOT_H
#define S1_AOT_H
#include <stdio.h>

struct s1_aot_status {
    const char *verdict;                        /* "current", or "STALE: ..." or "INCOMPLETE: ..." */
    const char *id;                             /* the translation's hash */
    int evaluator_blocks, evaluator_live;
    int masm_cells;                             /* code behind the evaluator */
    const char *application;                    /* the translated application nearest to it, or 0 */
    int application_blocks, application_live;
    int application_differ;                     /* blocks where M now has other code */
    int behind_cells;                           /* masm loaded after the application's */
    int dropped;                                /* blocks that the program's own stores ended */
};

/* Looks at M as it is now; answers the verdict. */
const char *s1_aot_status(struct s1_aot_status *s);
void s1_aot_report(FILE *f);
#endif

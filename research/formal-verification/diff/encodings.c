/* Prints the cells the frozen S1 assembler emits for each derived word, so
   that check_encodings.py can compare them with the code lists in
   lean/S1/Derived.lean and lean/S1/Compose.lean. */
#include <stdio.h>
#include "s1.h"
extern cell M[MEM_CELLS];   /* defined (not static) in the frozen s1.c */
static void show(const char *name, cell from) {
    printf("%s", name);
    for (cell a = from; a < asm_here(); a++) printf(" %ld", (long)M[a]);
    printf("\n");
}
#define ONE(name, stmt) do { asm_reset(); cell p = asm_here(); stmt; show(name, p); } while (0)
int main(void) {
    ONE("swap", asm_swap());
    ONE("toR", asm_toR());
    ONE("fromR", asm_fromR());
    ONE("fetchR", asm_fetchR());
    ONE("exit", asm_exit());
    ONE("branch@777", asm_branch(777));
    ONE("call@777", asm_call(777));
    /* SQ: DUP HOST MUL EXIT */
    ONE("sq", (asm_dup(), asm_mul(), asm_exit()));
    /* SUMSQ calling SQ at 999 */
    ONE("sumsq@999", (asm_call(999), asm_swap(), asm_call(999), asm_add()));
    asm_reset(); printf("base %ld\n", (long)asm_here());
    return 0;
}

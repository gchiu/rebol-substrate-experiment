/* corpus_main.c - runs the frozen S1 test programs (tests.c, adversarial.c,
 * claims.c, unchanged) so that wrap.c records every s1_run they make. */
#include <stdio.h>
int run_tests(void);
int run_adversarial_tests(void);
int run_claim_tests(void);
int main(void) {
    int f = run_tests();
    f += run_adversarial_tests();
    f += run_claim_tests();
    fprintf(stderr, "frozen S1 test failures: %d\n", f);
    return f != 0;
}

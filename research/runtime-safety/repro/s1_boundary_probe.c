/* s1_boundary_probe.c - raw S1 machine-cell arithmetic probe (GL-SAFETY0).
 *
 * This exercises the FROZEN S1 HOST switch directly, without the higher-level
 * tagged Glon arithmetic layer. Build from the repository root:
 *
 *   cc -std=c17 -fwrapv -O0 -g -I. \
 *      research/runtime-safety/repro/s1_boundary_probe.c s1.c \
 *      -o /tmp/s1_boundary_probe
 *
 * Usage: s1_boundary_probe MODE
 * Modes: neg_min, div_min_neg1, mod_min_neg1, add_max_one, sub_min_one,
 *        mul_max_two, div_zero, mod_zero.
 *
 * Run each mode in its own process; divisor/overflow cases may terminate by
 * SIGFPE on native x86-64. The build uses -fwrapv, matching the current
 * native Makefile; without it the signed overflow/negation cases are C
 * undefined behaviour rather than defined wraparound.
 */
#include "s1.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    int mode = 0;
    if (!strcmp(argv[1], "neg_min")) mode = 1;
    else if (!strcmp(argv[1], "div_min_neg1")) mode = 2;
    else if (!strcmp(argv[1], "mod_min_neg1")) mode = 3;
    else if (!strcmp(argv[1], "add_max_one")) mode = 4;
    else if (!strcmp(argv[1], "sub_min_one")) mode = 5;
    else if (!strcmp(argv[1], "mul_max_two")) mode = 6;
    else if (!strcmp(argv[1], "div_zero")) mode = 7;
    else if (!strcmp(argv[1], "mod_zero")) mode = 8;
    else return 2;

    asm_reset();
    s1_reset();
    cell start = asm_here();
    switch (mode) {
    case 1: asm_lit((cell)INT64_MIN); asm_host(HOST_NEG); break;
    case 2: asm_lit((cell)INT64_MIN); asm_lit((cell)-1); asm_host(HOST_DIV); break;
    case 3: asm_lit((cell)INT64_MIN); asm_lit((cell)-1); asm_host(HOST_MOD); break;
    case 4: asm_lit((cell)INT64_MAX); asm_lit((cell)1); asm_host(HOST_ADD); break;
    case 5: asm_lit((cell)INT64_MIN); asm_lit((cell)1); asm_host(HOST_SUB); break;
    case 6: asm_lit((cell)INT64_MAX); asm_lit((cell)2); asm_host(HOST_MUL); break;
    case 7: asm_lit((cell)1); asm_lit((cell)0); asm_host(HOST_DIV); break;
    case 8: asm_lit((cell)1); asm_lit((cell)0); asm_host(HOST_MOD); break;
    }
    asm_host(HOST_PRINT);
    asm_halt();
    s1_run(start);
    return 0;
}

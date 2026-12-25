/* diff_driver.c - programs on two backends of one executable: frozen S1 and s1_run (the
 * translated blocks).  What is left behind must be equal: all of M, what was printed, and
 * how it ended: HALT, an unknown opcode, or a signal (its number, and M at that moment).
 *
 *   diff_driver make SEED COUNT KIND   prints programs (KIND 0: any, 1: ones that change their code)
 *   diff_driver FILE                   runs them; the last line is the counts
 *
 * Every program runs three times in one process: as it is; after C has put the next
 * program's code where its own was, as the assembler does; and with its own code back,
 * except for one cell. */
#define _GNU_SOURCE
#include "s1.h"
#include <signal.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

extern cell M[MEM_CELLS];
void s1_run_frozen(cell start);
extern long s1_aot_entered __attribute__((weak));
int s1_frozen_turn(void) __attribute__((weak));

enum { FUEL = 20000, CODE = 256, CODE_TOP = 1024, STACK = 16384, RUNS = 3 };
struct result { int runs, signal, endless; uint64_t memory[RUNS], without_ip, printed; cell ip, sp; long entered; };
static struct result *shared;
static cell image[MEM_CELLS], next_code[CODE_TOP], start_at;
static uint64_t seed;
static uint64_t rnd(void) { seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17; return seed * 0x2545F4914F6CDD1Dull; }
static int below(int n) { return (int)((rnd() >> 33) % (uint64_t)n); }
static uint64_t hash(const void *p, size_t n) {
    uint64_t h = 1469598103934665603ull;
    const unsigned char *c = p;
    for (; n >= 8; n -= 8, c += 8) { uint64_t w; memcpy(&w, c, 8); h = (h ^ w) * 1099511628211ull; h ^= h >> 29; }
    for (; n; n--, c++) h = (h ^ *c) * 1099511628211ull;
    return h;
}

static int out;
static void leave(int sig) {
    static char text[1 << 16];
    fflush(stdout); fflush(stderr);
    lseek(out, 0, SEEK_SET);
    ssize_t n = read(out, text, sizeof text);
    shared->signal = sig;
    if (sig) { shared->memory[shared->runs] = hash(M, sizeof M); shared->without_ip = hash(M + 1, sizeof M - sizeof *M); }
    shared->printed = hash(text, n > 0 ? (size_t)n : 0);
    shared->ip = M[0]; shared->sp = M[1];
    if (&s1_aot_entered) shared->entered = s1_aot_entered;
    _exit(0);
}

/* the frozen loop one turn at a time, to find the programs that do not end */
static int turns;
static void counted(cell start) {
    M[0] = start;
    for (turns = 0; turns < FUEL && s1_frozen_turn(); turns++) { }
}

/* skip: the runs that do not end, as bits */
static struct result run(void (*machine)(cell), int skip) {
    memset(shared, 0, sizeof *shared);
    fflush(stdout);
    pid_t p = fork();
    if (!p) {
        static char stack[65536];
        stack_t ss = { .ss_sp = stack, .ss_size = sizeof stack };
        sigaltstack(&ss, 0);
        struct sigaction sa = { .sa_handler = leave, .sa_flags = SA_ONSTACK };
        int sigs[] = { SIGSEGV, SIGFPE, SIGBUS, SIGILL, SIGABRT, SIGALRM };
        for (int i = 0; i < 6; i++) sigaction(sigs[i], &sa, 0);
        alarm(2);
        out = memfd_create("out", 0);
        dup2(out, 1); dup2(out, 2);
        for (int r = 0; r < RUNS; r++) {
            memcpy(M, image, sizeof M);
            if (r == 1) memcpy(M + CODE, next_code + CODE, sizeof(cell) * (CODE_TOP - CODE));
            if (r == 2) M[CODE + (int)(((uint64_t)next_code[CODE + 1] + 7) % 60)] ^= 1;
            if (!(skip >> r & 1)) machine(start_at);
            if (machine == counted && turns >= FUEL) shared->endless |= 1 << r;
            shared->memory[r] = hash(M, sizeof M);
            shared->runs = r + 1;
        }
        leave(0);
    }
    waitpid(p, 0, 0);
    return *shared;
}

/* ---- programs ---- */
static cell address(void) {
    switch (below(12)) {
    case 0: case 1: return below(2);
    case 2: return 2 + below(2);
    case 3: return below(12);
    case 4: return CODE + below(100);
    case 5: return MEM_CELLS - 3 + below(6);
    case 6: return -below(4);
    case 7: return (cell[]){ INTPTR_MIN, INTPTR_MAX, (cell)(1LL << 40), (cell)-(1LL << 40) }[below(4)];
    case 8: return image[1] - 4 + below(8);
    default: return STACK - below(20);
    }
}
static cell value(void) {
    switch (below(8)) {
    case 0: return address();
    case 1: return (cell[]){ INTPTR_MIN, INTPTR_MAX, -1, 0, 1 }[below(5)];
    case 2: return CODE + below(100);
    case 3: return below(8);
    default: return below(60) - 10;
    }
}
static int at;
static void put(cell a) { image[at++] = a; }
static void two(cell a, cell b) { put(a); put(b); }

/* A loop of 2 to 5 rounds, counted in cell 20, whose body changes cells of itself: an
 * operand, an opcode, or the instruction right behind the store. */
static void make_changing(void) {
    image[1] = below(8) ? STACK - below(6) : CODE + below(CODE_TOP - CODE);     /* or the stack in the code */
    image[20] = 2 + below(4);
    at = CODE;
    for (int i = below(8); i--; ) two(OP_LIT, value());
    int loop = at, n = 3 + below(12);
    while (n--) {
        int k = below(20);
        if (k < 4) two(OP_LIT, value());
        else if (k < 6) { two(OP_LIT, below(60)); two(OP_LIT, below(60)); two(OP_HOST, below(12)); }
        else if (k < 7) put(OP_DUP);
        else if (k < 8) put(OP_DROP);
        else if (k < 9) { two(OP_LIT, value()); two(OP_HOST, 14 + below(2)); }
        else if (k < 10) { two(OP_LIT, 0); two(OP_ZBRANCH, at + 2 + below(5)); }
        else if (k < 11) { two(OP_LIT, loop + below(80)); put(OP_FETCH); }
        else if (k < 13) {                              /* the stack into the code, pushes, and back */
            two(OP_LIT, loop + below(at - loop + 40)); two(OP_LIT, 1); put(OP_STORE);
            for (int i = 1 + below(5); i--; ) two(OP_LIT, below(8));
            two(OP_LIT, STACK - below(6)); two(OP_LIT, 1); put(OP_STORE);
        }
        else {                                          /* v a ! into the code */
            if (below(3)) two(OP_LIT, below(3) ? below(8) : value());
            else { two(OP_LIT, 20); put(OP_FETCH); }
            int near_ = at + 3 + below(8);
            two(OP_LIT, below(2) ? near_ : loop + below(at - loop + 30));
            put(OP_STORE);
        }
    }
    two(OP_LIT, 20); put(OP_FETCH); two(OP_LIT, 1); two(OP_HOST, 1); put(OP_DUP);
    two(OP_LIT, 20); put(OP_STORE);
    two(OP_ZBRANCH, at + 7); two(OP_LIT, loop); two(OP_LIT, 0); put(OP_STORE);
    for (int i = 0; i < 8; i++) put(OP_HALT);
    start_at = CODE;
}

static void make_any(void) {
    int wild = below(3);
    image[1] = wild == 1 ? below(12) : wild == 2 && below(3) == 0 ? address() : wild == 2 && below(3) == 0 ? CODE + below(500) : STACK - below(6);
    for (int i = 0; i < 20; i++) image[STACK - 6 + i] = value();
    if (wild) for (int i = 4; i < 20; i++) image[i] = below(3) ? below(8) : value();
    int n = 4 + below(60);
    at = CODE;
    while (n--) {
        int k = below(40);
        if (k < 12)      two(OP_LIT, value());
        else if (k < 15) put(OP_DUP);
        else if (k < 17) put(OP_DROP);
        else if (k < 20) { two(OP_LIT, address()); put(OP_FETCH); }
        else if (k < 24) { two(OP_LIT, address()); put(OP_STORE); }
        else if (k < 25 && below(2)) {                  /* a store over a value that is taken afterwards */
            for (int i = 2 + below(4); i--; ) two(OP_LIT, value());
            two(OP_LIT, image[1] - 8 + below(9)); put(OP_STORE);
            for (int i = 1 + below(3); i--; ) two(OP_HOST, below(12));
        }
        else if (k < 25) put(below(2) ? OP_FETCH : OP_STORE);
        else if (k < 28) two(OP_ZBRANCH, below(4) ? CODE + below(130) : address());
        else if (k < 30) { two(OP_LIT, CODE + below(130)); two(OP_LIT, 0); put(OP_STORE); }
        else if (k < 39) two(OP_HOST, below(20) ? below(16) : value());
        else if (!below(6)) put(value());
    }
    for (int i = 0; i < 6; i++) put(OP_HALT);
    start_at = wild && !below(8) ? below(12) : CODE;
}

/* ---- */
static cell (*all)[CODE_TOP];                   /* the code of every program */
int main(int argc, char **argv) {
    if (argc > 4 && !strcmp(argv[1], "make")) {
        seed = strtoull(argv[2], 0, 0) * 0x9E3779B97F4A7C15ull | 1;
        for (long i = 0, n = atol(argv[3]); i < n; i++) {
            memset(image, 0, sizeof image);
            image[2] = 24576; image[3] = 32768;
            atoi(argv[4]) ? make_changing() : make_any();
            printf("P %ld %ld\n", i, (long)start_at);
            for (int k = 0; k < MEM_CELLS; k++) if (image[k]) printf("%d %ld\n", k, (long)image[k]);
            puts("E");
        }
        return 0;
    }
    shared = mmap(0, sizeof *shared, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    long id = 0, compared = 0, endless = 0, bad = 0, traps = 0, outside = 0, count = 0, entered = 0;
    char line[128];
    for (int pass = 0; pass < 2; pass++) {
        FILE *f = fopen(argv[1], "r");
        long i = 0;
        while (fgets(line, sizeof line, f)) {
            long long a, v;
            if (line[0] == 'P') { long s; sscanf(line, "P %ld %ld", &id, &s); start_at = s; memset(image, 0, sizeof image); }
            else if (line[0] != 'E') { sscanf(line, "%lld %lld", &a, &v); image[a] = v; }
            else if (!pass) count++;
            else {
                memcpy(all[i], image, sizeof *all); i++;
            }
        }
        fclose(f);
        if (!pass) all = calloc((size_t)count + 1, sizeof *all);
    }
    FILE *f = fopen(argv[1], "r");
    for (long i = 0; fgets(line, sizeof line, f); ) {
        long long a, v;
        if (line[0] == 'P') { long s; sscanf(line, "P %ld %ld", &id, &s); start_at = s; memset(image, 0, sizeof image); continue; }
        if (line[0] != 'E') { sscanf(line, "%lld %lld", &a, &v); image[a] = v; continue; }
        memcpy(next_code, all[++i % count], sizeof next_code);
        int skip = run(counted, 0).endless;
        endless += __builtin_popcount((unsigned)skip); compared += RUNS - __builtin_popcount((unsigned)skip);
        struct result b = run(s1_run_frozen, skip), c = run(s1_run, skip);
        traps += b.signal != 0; entered += c.entered;
        int same = b.runs == c.runs && b.signal == c.signal && b.printed == c.printed;
        if (same && !memcmp(b.memory, c.memory, sizeof b.memory)) continue;
        /* An access outside M that the system refused: whether M[0] is counted up before it
         * is the C compiler's choice, in frozen S1 too.  All other cells must be equal. */
        if (same && b.signal == SIGSEGV && b.without_ip == c.without_ip
            && !memcmp(b.memory, c.memory, sizeof(uint64_t) * (size_t)b.runs)) { outside++; continue; }
        bad++;
        printf("DIFFERENT program %ld: frozen run %d signal %d IP %ld SP %ld, native run %d signal %d IP %ld SP %ld%s%s\n", id,
            b.runs, b.signal, (long)b.ip, (long)b.sp, c.runs, c.signal, (long)c.ip, (long)c.sp,
            memcmp(b.memory, c.memory, sizeof b.memory) ? " memory" : "", b.printed != c.printed ? " output" : "");
    }
    printf("counts %ld %ld %ld %ld %ld %ld\n", compared, endless, traps, outside, entered, bad);
    return bad != 0;
}

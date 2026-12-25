/* state_diff.c - the same random program and memory on the frozen s1_run and on the
 * fast one; everything left behind must be equal: all of M, what was printed, and how it
 * ended, by HALT, by an unknown opcode or by a signal (its number, and M at that moment).
 *
 * state_diff SEED COUNT          exits 1 on a difference
 * state_diff SEED COUNT images   prints the programs instead, for the Lean model's runner
 *
 * Aimed at the places where the backends could differ: IP and SP at and around the
 * registers' own cells and the ends of M, fetches and stores of M[0..3], code that
 * writes over itself, HOST ids and opcodes that do not exist, division by 0 and -1.
 * Each run is a process of its own, because some of them die.  Programs that do not
 * end within FUEL instructions are not compared. */
#define _GNU_SOURCE
#include "s1_fast.c"
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

enum { FUEL = 20000, ENDED = 1, ENDLESS = 2 };
struct result { int how, signal; uint64_t memory, printed; cell ip, sp; long turns; };
static struct result *shared;
static cell image[MEM_CELLS];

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
static void leave(int how, int sig) {
    static char text[1 << 16];
    fflush(stdout); fflush(stderr);
    lseek(out, 0, SEEK_SET);
    ssize_t n = read(out, text, sizeof text);
    *shared = (struct result){ how, sig, hash(M, sizeof M), hash(text, n > 0 ? (size_t)n : 0), M[0], M[1], shared->turns };
    _exit(0);
}
static void died(int sig) { leave(ENDED, sig); }

/* which: 0 counted frozen turns, 1 the frozen s1_run, 2 the fast one */
static struct result run(int which, cell start) {
    memset(shared, 0, sizeof *shared);
    fflush(stdout); fflush(stderr);
    pid_t p = fork();
    if (!p) {
        static char stack[65536];
        stack_t ss = { .ss_sp = stack, .ss_size = sizeof stack };
        sigaltstack(&ss, 0);
        struct sigaction sa = { .sa_handler = died, .sa_flags = SA_ONSTACK };
        int sigs[] = { SIGSEGV, SIGFPE, SIGBUS, SIGILL, SIGABRT, SIGALRM };
        for (int i = 0; i < 6; i++) sigaction(sigs[i], &sa, 0);
        alarm(2);                       /* the counted run ended, so these must too */
        out = memfd_create("out", 0);
        dup2(out, 1); dup2(out, 2);
        memcpy(M, image, sizeof M);
        if (which == 0) {
            IP = start;
            while (step_frozen()) if (++shared->turns >= FUEL) leave(ENDLESS, 0);
        } else if (which == 1) s1_run_frozen(start);
        else s1_run(start);
        leave(ENDED, 0);
    }
    waitpid(p, 0, 0);
    return *shared;
}

static cell address(void) {
    switch (below(12)) {
    case 0: case 1: return below(2);                    /* IP, SP */
    case 2: return 2 + below(2);                        /* RP, HP */
    case 3: return below(12);
    case 4: return 256 + below(100);                    /* the code */
    case 5: return MEM_CELLS - 3 + below(6);            /* the end of M */
    case 6: return -below(4);
    case 7: return (cell[]){ INTPTR_MIN, INTPTR_MAX, (cell)1 << 40, -((cell)1 << 40) }[below(4)];
    case 8: return image[1] - 4 + below(8);             /* the stack itself */
    default: return DS_INIT - below(20);
    }
}
static cell value(void) {
    switch (below(8)) {
    case 0: return address();
    case 1: return (cell[]){ INTPTR_MIN, INTPTR_MAX, -1, 0, 1 }[below(5)];
    case 2: return 256 + below(100);
    case 3: return below(8);
    default: return below(60) - 10;
    }
}

static cell make(void) {
    memset(image, 0, sizeof image);
    int wild = below(3);                                /* 0: a tame machine */
    image[1] = wild == 1 ? below(12) : wild == 2 && below(3) == 0 ? address() : DS_INIT - below(6);
    image[2] = RS_INIT; image[3] = HEAP_BASE;
    for (int i = 0; i < 20; i++) image[DS_INIT - 6 + i] = value();
    if (wild) for (int i = 4; i < 20; i++) image[i] = below(3) ? below(8) : value();
    int at = 256, n = 4 + below(60);
    while (n--) {
        int k = below(40);
        if (k < 12)      { image[at++] = OP_LIT; image[at++] = value(); }
        else if (k < 15) image[at++] = OP_DUP;
        else if (k < 17) image[at++] = OP_DROP;
        else if (k < 20) { image[at++] = OP_LIT; image[at++] = address(); image[at++] = OP_FETCH; }
        else if (k < 24) { image[at++] = OP_LIT; image[at++] = address(); image[at++] = OP_STORE; }
        else if (k < 25) image[at++] = below(2) ? OP_FETCH : OP_STORE;
        else if (k < 28) { image[at++] = OP_ZBRANCH; image[at++] = below(4) ? 256 + below(130) : address(); }
        else if (k < 30) { image[at++] = OP_LIT; image[at++] = 256 + below(130); image[at++] = OP_LIT; image[at++] = 0; image[at++] = OP_STORE; }
        else if (k < 39) { image[at++] = OP_HOST; image[at++] = below(20) ? below(16) : value(); }
        else if (!below(6)) image[at++] = value();      /* mostly no opcode at all */
    }
    for (int i = 0; i < 6; i++) image[at + i] = OP_HALT;
    return wild && !below(8) ? below(12) : 256;
}

int main(int argc, char **argv) {
    seed = (argc > 1 ? strtoull(argv[1], 0, 0) : 1) * 0x9E3779B97F4A7C15ull | 1;
    long count = argc > 2 ? atol(argv[2]) : 10000, bad = 0, endless = 0, traps = 0, low = 0, turns = 0, compared = 0;
    if (argc < 4) setvbuf(stdout, 0, _IOLBF, 0);
    shared = mmap(0, sizeof *shared, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    for (long i = 0; i < count; i++) {
        uint64_t was = seed;
        cell start = make();
        if (argc > 3) {
            printf("P %ld %ld\n", i, (long)start);
            for (int k = 0; k < MEM_CELLS; k++) if (image[k]) printf("%d %ld\n", k, (long)image[k]);
            puts("E");
            continue;
        }
        struct result a = run(0, start);
        /* by the count: a wild store can hit this program's own variables before leave() */
        if (a.how == ENDLESS || a.turns >= FUEL) { endless++; continue; }
        struct result b = run(1, start), c = run(2, start);
        if (b.signal == SIGALRM && c.signal == SIGALRM) { endless++; continue; }    /* it overwrote the count */
        compared++; turns += a.turns; traps += b.signal != 0; low += image[1] < 12 || start < 12;
        if (b.how != c.how || b.signal != c.signal || b.memory != c.memory || b.printed != c.printed) {
            if (bad++ < 8) printf("DIFFERENT program %ld (state %#llx): frozen signal %d IP %ld SP %ld, fast signal %d IP %ld SP %ld, turns %ld%s%s\n", i, (unsigned long long)was,
                b.signal, (long)b.ip, (long)b.sp, c.signal, (long)c.ip, (long)c.sp, a.turns, b.memory != c.memory ? " memory" : "", b.printed != c.printed ? " output" : "");
        }
    }
    if (argc > 3) return 0;
    printf("state_diff seed %s: %ld programs, %ld compared (%ld instructions; %ld began in the low cells, %ld ended by a signal), %ld endless, %ld DIFFERENT\n",
           argc > 1 ? argv[1] : "1", count, compared, turns, low, traps, endless, bad);
    return bad != 0;
}

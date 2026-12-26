/* s1_aot.c - EXPERIMENTAL third backend for S1: native code made ahead of time.
 *
 * It includes the fast interpreter (s1_fast.c, there called s1_run_fast), which includes
 * the frozen s1.c (s1_run_frozen).  Both stay as they are and both stay callable.
 * translate.py makes the file named by S1_AOT_BLOCKS from S1 code that was in memory.
 *
 * The one rule about translated code: block n may run only while the cells it was made
 * from hold what they held then.  native[address] is n exactly while that is so:
 *
 *   - s1_run begins by comparing the code region with what it was when last looked at,
 *     because C (the assembler, masm, a loader) writes there between runs;
 *   - inside a run nothing writes below CODE_END except careful(), which looks at the
 *     cells it wrote.  Native code and the interpreter here refuse such stores and any
 *     stack that reaches so low, and hand the instruction to careful();
 *   - careful() returns to `enter`, never into the block it came from.
 *
 * What is not translated, or no longer matches, runs in the interpreter below, which is
 * the fast one's text with those checks.  Everything README.md of s1-fast lists as equal
 * is equal here, and all of M with it: every cell S1 writes is written ("strict").
 */
#define S1_FAST_RUN s1_run_fast
#include "../s1-fast/s1_fast.c"
#include <string.h>

/* What translate.py writes in the first part of its file:
 *   CODE_END   the first cell behind all translated code
 *   BLOCKS     how many blocks; they are numbered from 1
 *   block[n]   where it starts, its length, where its cells are in was[], and in which
 *              images it was found, as bits
 *   image[]    IMAGES of them: the evaluator, which ends at EVALUATOR_END, then the applications
 *   S1_AOT_ID  a hash of the file's own text, without this hash */
struct s1_block { int at, cells, was; unsigned images; };
#define S1_AOT_TABLES
#include S1_AOT_BLOCKS
#undef S1_AOT_TABLES

/* prove-blocks.sh checks that no block asks for more than 4,096 cells of stack */
_Static_assert(CODE_BASE == 256 && BLOCKS <= 65535, "FORMAL.md, and the 16 bits of native[] and covered[]");
_Static_assert(CODE_END >= CODE_BASE && CODE_END + 4096 <= MEM_CELLS, "no room for a stack above the code");

static unsigned short native[CODE_END];         /* the live block that starts here, or 0 */
static unsigned short covered[CODE_END];        /* how many live blocks hold this cell */
static cell seen[CODE_END];                     /* the code region when last compared */

static void look_again(void) {
    memcpy(seen + CODE_BASE, M + CODE_BASE, sizeof(cell) * (CODE_END - CODE_BASE));
    memset(native, 0, sizeof native);
    memset(covered, 0, sizeof covered);
    for (int n = 1; n <= BLOCKS; n++) {
        const struct s1_block *b = &block[n];
        if (memcmp(M + b->at, was + b->was, sizeof(cell) * (size_t)b->cells)) continue;
        native[b->at] = (unsigned short)n;
        for (int i = 0; i < b->cells; i++) covered[b->at + i]++;
    }
}

#ifndef S1_AOT_NO_REPORT
static int dropped;                             /* blocks a program's own stores ended */
#define COUNT_DROPPED dropped++
#else
#define COUNT_DROPPED (void)0
#endif

/* The cell a may have been written: drop the blocks it no longer agrees with. */
static void wrote(cell a) {
    if ((ucell)a >= CODE_END || !covered[a]) return;
    for (int n = 1; n <= BLOCKS; n++) {
        const struct s1_block *b = &block[n];
        if (a < b->at || a >= b->at + b->cells || native[b->at] != n) continue;
        if (M[a] == was[b->was + (a - b->at)]) continue;
        native[b->at] = 0;
        COUNT_DROPPED;
        for (int i = 0; i < b->cells; i++) covered[b->at + i]--;
    }
}

/* One frozen turn from the state in M, and whatever it did to translated code. */
static int careful(void) {
    cell sp = SP;
    if ((ucell)sp - LOW >= (ucell)MEM_CELLS - LOW) {    /* the stack is in the registers, or nowhere */
        int more = step_frozen();
        look_again();
        return more;
    }
    cell a = M[sp];                                     /* where a store would go */
    int more = step_frozen();
    wrote(a);
    if (sp <= CODE_END) { wrote(sp - 1); wrote(sp); wrote(sp + 1); }
    return more;
}

/* ---- is the translation still that of the code in M?  README.md, "Stale translations" ---- */
#ifndef S1_AOT_NO_REPORT
#include <stdlib.h>
#include "s1_aot.h"

static const char marked[] = "s1-aot-id:" S1_AOT_ID;     /* aot.py finds it in the program's file */

const char *s1_aot_status(struct s1_aot_status *s) {
    memset(s, 0, sizeof *s);
    s->id = strchr(marked, ':') + 1;
    s->dropped = dropped;
    int best = 0, differ_best = 0, live_best = -1, blocks_best = 0;
    for (int i = 0; i < IMAGES; i++) {
        int live = 0, differ = 0, blocks = 0;
        for (int n = 1; n <= BLOCKS; n++) {
            const struct s1_block *b = &block[n];
            int own = i ? b->at + b->cells > EVALUATOR_END : 1;     /* an application is what lies behind the evaluator */
            if (!(b->images >> i & 1) || !own) continue;
            blocks++;
            if (!memcmp(M + b->at, was + b->was, sizeof(cell) * (size_t)b->cells)) live++;
            else if (b->at + b->cells <= here) differ++;            /* there is code there, and it is other code */
        }
        if (!i) { s->evaluator_blocks = blocks; s->evaluator_live = live; }
        else if (live_best < 0 || live - differ > live_best - differ_best) { best = i; live_best = live; differ_best = differ; blocks_best = blocks; }
    }
    s->masm_cells = here > EVALUATOR_END ? (int)here - EVALUATOR_END : 0;
    if (best) {
        s->application = image[best].name;
        s->application_blocks = blocks_best; s->application_live = live_best; s->application_differ = differ_best;
        s->behind_cells = here > image[best].end ? (int)here - image[best].end : 0;
    }
    if (s->evaluator_live < s->evaluator_blocks)
        return s->verdict = "STALE: Glon's evaluator is not the one that was translated";
    if (IMAGES > 1 && s->application_differ)
        return s->verdict = "STALE: the application's masm is not what was translated";
    if (IMAGES > 1 && s->masm_cells && s->behind_cells)
        return s->verdict = "INCOMPLETE: some masm was loaded that was not translated";
    return s->verdict = "current";
}

void s1_aot_report(FILE *f) {
    struct s1_aot_status s;
    s1_aot_status(&s);
    fprintf(f, "s1-aot: %s (translation %s)\n", s.verdict, s.id);
    fprintf(f, "s1-aot:   evaluator: %d of %d blocks in use\n", s.evaluator_live, s.evaluator_blocks);
    if (s.application)
        fprintf(f, "s1-aot:   masm: %d cells; nearest to %s: %d of its %d blocks in use, %d differ, %d cells behind it\n",
                s.masm_cells, s.application, s.application_live, s.application_blocks, s.application_differ, s.behind_cells);
    else if (s.masm_cells) fprintf(f, "s1-aot:   masm: %d cells, none translated\n", s.masm_cells);
    if (s.dropped) fprintf(f, "s1-aot:   the program changed %d blocks itself\n", s.dropped);
    if (s.verdict[0] != 'c') fprintf(f, "s1-aot:   what does not match is interpreted: right, but slower.  Make the translation again (aot.py).\n");
}

/* At the end of the program.  S1_AOT_REPORT in the environment: unset, a report only if it is
 * stale; 0, none; 1, always.  S1_AOT_LOG names a file to add it to, for programs without a
 * standard error. */
static void at_the_end(void) {
    const char *say = getenv("S1_AOT_REPORT"), *log = getenv("S1_AOT_LOG");
    struct s1_aot_status s;
    if (!IMAGES || (say && *say == '0')) return;
    s1_aot_status(&s);
    int missing = s.evaluator_blocks - s.evaluator_live + s.application_differ;
    if (!(say && *say) && (s.verdict[0] == 'c' || (missing && missing <= dropped))) return;
    FILE *f = log && *log ? fopen(log, "a") : stderr;
    if (!f) return;
    s1_aot_report(f);
    if (f != stderr) fclose(f);
}
#define REPORT_LATER  atexit(at_the_end)
#else
#define REPORT_LATER  (void)0
#endif

/* cells that may be stored to without a look: 2..255, and all behind the code */
#define FREE(a)     ((ucell)(a) - CODE_END < (ucell)MEM_CELLS - CODE_END || (ucell)(a) - 2 < CODE_BASE - 2)
#define HAS_CODE(a) ((ucell)(a) < CODE_END && native[a])

/* The interpreter here keeps two more promises than the fast one, so that an access outside
 * M finds M[0] and M[1] right: both cells an instruction may take from the stack, and both
 * cells of the instruction, are inside M.  What is not goes to careful(). */
#define STACKED(s) ((ucell)(s) - CODE_END <= (ucell)MEM_CELLS - 2 - CODE_END)
#undef NEXT
#ifdef THREADED
#define NEXT do { cell op_; if (ip > MEM_CELLS - 2 || (ucell)(op_ = M[ip]) > OP_HALT) goto slow; ip++; goto *ops[op_]; } while (0)
#else
#define NEXT goto next
#endif
#define POPPED do { if (ODD(sp > MEM_CELLS - 2)) { SYNC(ip, sp); goto enter; } NEXT; } while (0)
#undef BINARY
#define BINARY(name, expr) \
    HOSTED(name): { cell b = M[sp], a = M[sp + 1]; sp++; M[sp] = (expr); POPPED; }

/* arithmetic as the machine does it, whatever flags the C compiler has */
#define W_ADD(a, b) ((cell)((ucell)(a) + (ucell)(b)))
#define W_SUB(a, b) ((cell)((ucell)(a) - (ucell)(b)))
#define W_MUL(a, b) ((cell)((ucell)(a) * (ucell)(b)))
#define ODD(x)      __builtin_expect(!!(x), 0)

/* In a block: enough stack for `up` pushes above the code and `down` cells inside M?
 * An instruction for careful(), at `a`, with the stack `off` from the block's start.
 * A jump to an address with one translation, and to any address. */
#ifdef S1_AOT_COUNT                             /* for tests: how many blocks ran */
long s1_aot_entered;
int s1_frozen_turn(void) { return step_frozen(); }
#define ENTERED s1_aot_entered++
#else
#define ENTERED (void)0
#endif
#define BEGIN(n, a, up, down) B##n: ENTERED; \
    if (ODD((ucell)sp - (CODE_END + (up)) > (ucell)(MEM_CELLS - CODE_END - (up) - (down)))) { ip = (a); goto slow; }
#define HAND_OVER(a, off)     do { ip = (a); sp += (off); goto slow; } while (0)
#define GO(n, a)              do { if (native[a] == (n)) goto B##n; ip = (a); goto enter_synced; } while (0)
#define GO_ANY(a)             do { ip = (a); goto jump; } while (0)

void s1_run(cell start) {
#ifdef THREADED
    static const void *const ops[] = {
        [OP_LIT] = &&L_LIT, [OP_DUP] = &&L_DUP, [OP_DROP] = &&L_DROP, [OP_FETCH] = &&L_FETCH,
        [OP_STORE] = &&L_STORE, [OP_ZBRANCH] = &&L_ZBRANCH, [OP_HOST] = &&L_HOST, [OP_HALT] = &&L_HALT };
    static const void *const hosts[] = {
        [HOST_ADD] = &&H_ADD, [HOST_SUB] = &&H_SUB, [HOST_MUL] = &&H_MUL, [HOST_DIV] = &&H_DIV,
        [HOST_MOD] = &&H_MOD, [HOST_NEG] = &&H_NEG, [HOST_EQ] = &&H_EQ, [HOST_NE] = &&H_NE,
        [HOST_LT] = &&H_LT, [HOST_GT] = &&H_GT, [HOST_LE] = &&H_LE, [HOST_GE] = &&H_GE,
        [HOST_ALLOC] = &&slow_operand_1, [HOST_PUTCHAR] = &&slow_operand_1,
        [HOST_PRINT] = &&slow_operand_1, [HOST_DUMP] = &&slow_operand_1 };
#endif
    static int looked;
    cell ip, sp;
    if (!looked) { looked = 1; REPORT_LATER; look_again(); }
    else if (memcmp(seen + CODE_BASE, M + CODE_BASE, sizeof(cell) * (CODE_END - CODE_BASE))) look_again();
    IP = start;

    /* M[0] and M[1] are right here */
enter:
    while (!CLEAR(IP) || !STACKED(SP))
        if (!careful()) return;
    ip = IP;
    sp = SP;
jump:
    if (HAS_CODE(ip)) switch (native[ip]) {
#include S1_AOT_BLOCKS
    }
enter_synced:
    if (!CLEAR(ip) || !STACKED(sp)) { SYNC(ip, sp); goto enter; }
    NEXT;

slow_operand_1:
    ip--;
slow_operand:
    ip--;
slow:
    SYNC(ip, sp);
    if (!careful()) return;
    goto enter;

    /* ---- the interpreter, for code without a live block ---- */
#ifndef THREADED
next: {
    cell op_;
    if (ip > MEM_CELLS - 2 || (ucell)(op_ = M[ip]) > OP_HALT) goto slow;
    ip++;
    switch (op_) {
#endif

    OPCODE(LIT): {
        cell v = M[ip++];
        if (sp <= CODE_END) { ip -= 2; goto slow; }
        M[--sp] = v;
        NEXT;
    }
    OPCODE(DUP): {
        cell v = M[sp];
        if (sp <= CODE_END) { ip--; goto slow; }
        M[--sp] = v;
        NEXT;
    }
    OPCODE(DROP):
        sp++;
        POPPED;
    OPCODE(FETCH): {
        cell a = M[sp];
        if (!PLAIN(a)) { ip--; goto slow; }
        M[sp] = M[a];
        NEXT;
    }
    OPCODE(STORE): {
        cell a = M[sp];
        if (!FREE(a)) {
            if (a != REG_IP) { ip--; goto slow; }
            ip = M[sp + 1];
            sp += 2;
            goto jump;
        }
        M[a] = M[sp + 1];
        sp += 2;
        POPPED;
    }
    OPCODE(ZBRANCH): {
        cell f = M[sp++], t = M[ip++];
        if (f == 0) { ip = t; goto jump; }
        POPPED;
    }
    OPCODE(HOST):
        NEXT_HOST;
    OPCODE(HALT):
        SYNC(ip, sp);
        return;

#ifndef THREADED
    }
    goto slow;
next_host: ;
    cell id_ = M[ip];
    if ((ucell)id_ > HOST_GE) goto slow_operand;
    ip++;
    switch (id_) {
#endif

    BINARY(ADD, W_ADD(a, b))
    BINARY(SUB, W_SUB(a, b))
    BINARY(MUL, W_MUL(a, b))
    BINARY(EQ, a == b ? 1 : 0)
    BINARY(NE, a != b ? 1 : 0)
    BINARY(LT, a <  b ? 1 : 0)
    BINARY(GT, a >  b ? 1 : 0)
    BINARY(LE, a <= b ? 1 : 0)
    BINARY(GE, a >= b ? 1 : 0)
    HOSTED(NEG): M[sp] = W_SUB(0, M[sp]); NEXT;
    HOSTED(DIV): {
        cell b = M[sp];
        if ((ucell)b + 1 <= 1) goto slow_operand_1;
        sp++;
        M[sp] = M[sp] / b;
        POPPED;
    }
    HOSTED(MOD): {
        cell b = M[sp];
        if ((ucell)b + 1 <= 1) goto slow_operand_1;
        sp++;
        M[sp] = M[sp] % b;
        POPPED;
    }

#ifndef THREADED
    }
    goto slow_operand_1;
}
#endif
}

/* s1_fast.c - EXPERIMENTAL second backend for S1.  Not a replacement.
 *
 * The frozen s1.c stays the authoritative S1.  This file includes it, unchanged,
 * under another name for its s1_run (s1_run_frozen), and adds a faster s1_run.
 * Memory, assembler, host() and layout are the frozen ones, so a program links
 * this file in place of s1.c (or of a profile's generated s1_profile.c: define
 * S1_FROZEN_SOURCE) and nothing else changes.
 *
 * What is different: IP and SP live in local variables while the machine runs,
 * and every instruction ends in a jump of its own.  What must not be: anything a
 * program, a host function or the caller can see.  The rules (README.md):
 *
 *   1. M[0] and M[1] are brought up to date before anything that can read them:
 *      a fetch from either, every host function that is not plain arithmetic, a
 *      fault, and the return from s1_run.  A store to either is obeyed at once.
 *   2. The fast code runs only while SP >= 4 and IP >= 4, so no stack access and
 *      no instruction can be in the registers' own cells.  Otherwise, and for every
 *      address outside M, division by 0 or -1, unknown opcode or host id, one
 *      instruction at a time runs through step_frozen, the frozen text.
 *   3. Nothing of the program is remembered: opcodes and operands are read from M
 *      each time, so code may change itself.
 */
#ifndef S1_FROZEN_SOURCE
#define S1_FROZEN_SOURCE "s1.c"
#endif
#define s1_run s1_run_frozen
#include S1_FROZEN_SOURCE
#undef s1_run
#ifndef S1_FAST_RUN                             /* ../s1-aot gives it another name */
#define S1_FAST_RUN s1_run
#endif
void S1_FAST_RUN(cell start);

typedef uintptr_t ucell;

enum { LOW = 4 };       /* the first cell that is not a register */

/* One turn of the frozen loop, word for word (check-step.py compares them).
 * Answers 0 where the frozen s1_run returns. */
static int step_frozen(void) {
        cell op = M[IP++];
        switch (op) {
        case OP_LIT:     push(M[IP++]); break;
        case OP_DUP:    { cell v = M[SP]; push(v); break; }
        case OP_DROP:    SP++; break;
        case OP_FETCH:  { cell a = pop(); cell v = M[a]; push(v); break; }
        case OP_STORE:  { cell a = pop(); cell v = pop(); M[a] = v; break; }
        case OP_ZBRANCH:{ cell f = pop(); cell t = M[IP++]; if (f == 0) IP = t; break; }
        case OP_HOST:    host(M[IP++]); break;
        case OP_HALT:    return 0;
        default:
            fprintf(stderr, "s1: bad opcode %ld at %ld\n", (long)op, (long)(IP - 1));
            return 0;
        }
    return 1;
}

/* Is a an address in M that is not IP's or SP's cell? */
#define PLAIN(a)  ((ucell)(a) - 2 < (ucell)MEM_CELLS - 2)
/* May the fast code run with this IP or SP? */
#define CLEAR(r)  ((ucell)(r) - LOW < (ucell)MEM_CELLS - LOW)

#define SYNC(i, s) do { IP = (i); SP = (s); } while (0)

#if defined(__GNUC__) && !defined(__wasm__) && !defined(S1_FAST_SWITCH)
#define THREADED 1
#endif

#ifdef THREADED
#define OPCODE(name)  L_##name
#define HOSTED(name)  H_##name
#define NEXT do { cell op_ = M[ip]; if ((ucell)op_ > OP_HALT) goto slow; ip++; goto *ops[op_]; } while (0)
#define NEXT_HOST do { cell id_ = M[ip]; if ((ucell)id_ > HOST_DUMP) goto slow_operand; ip++; goto *hosts[id_]; } while (0)
#else
#define OPCODE(name)  case OP_##name
#define HOSTED(name)  case HOST_##name
#define NEXT          goto next
#define NEXT_HOST     goto next_host
#endif

/* ( a b -- r ) */
#define BINARY(name, expr) \
    HOSTED(name): { cell b = M[sp], a = M[sp + 1]; sp++; M[sp] = (expr); NEXT; }

void S1_FAST_RUN(cell start) {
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
    cell ip, sp;
    IP = start;

    /* M[0] and M[1] are right here.  Frozen turns until the fast code may run. */
enter:
    while (!CLEAR(IP) || !CLEAR(SP))
        if (!step_frozen()) return;
    ip = IP;
    sp = SP;
    NEXT;

    /* ip is at the instruction that needs a frozen turn; sp is as it found it */
slow_operand_1:
    ip--;                                       /* back from behind HOST's operand */
slow_operand:
    ip--;                                       /* back from HOST's operand */
slow:
    SYNC(ip, sp);
    if (!step_frozen()) return;
    goto enter;

#ifndef THREADED
next: {
    cell op_ = M[ip];
    if ((ucell)op_ > OP_HALT) goto slow;
    ip++;
    switch (op_) {
#endif

    OPCODE(LIT): {
        cell v = M[ip++];
        if (sp <= LOW) goto low_literal;
        M[--sp] = v;
        NEXT;
    }
    OPCODE(DUP): {
        cell v = M[sp];
        if (sp <= LOW) goto low_dup;
        M[--sp] = v;
        NEXT;
    }
    OPCODE(DROP):
        sp++;
        NEXT;
    OPCODE(FETCH): {
        cell a = M[sp];
        if (!PLAIN(a)) { ip--; goto slow; }
        M[sp] = M[a];
        NEXT;
    }
    OPCODE(STORE): {
        cell a = M[sp];
        if (!PLAIN(a)) {
            if (a != REG_IP) { ip--; goto slow; }
            /* a jump: BRANCH, CALL and EXIT all end in one */
            ip = M[sp + 1];
            sp += 2;
            if (CLEAR(ip)) NEXT;
            SYNC(ip, sp);
            goto enter;
        }
        M[a] = M[sp + 1];
        sp += 2;
        NEXT;
    }
    OPCODE(ZBRANCH): {
        cell f = M[sp++], t = M[ip++];
        if (f == 0) {
            ip = t;
            if (!CLEAR(ip)) { SYNC(ip, sp); goto enter; }
        }
        NEXT;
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

    BINARY(ADD, a + b)
    BINARY(SUB, a - b)
    BINARY(MUL, a * b)
    BINARY(EQ, a == b ? 1 : 0)
    BINARY(NE, a != b ? 1 : 0)
    BINARY(LT, a <  b ? 1 : 0)
    BINARY(GT, a >  b ? 1 : 0)
    BINARY(LE, a <= b ? 1 : 0)
    BINARY(GE, a >= b ? 1 : 0)
    HOSTED(NEG): M[sp] = -M[sp]; NEXT;
    HOSTED(DIV): {
        cell b = M[sp];
        if ((ucell)b + 1 <= 1) goto slow_operand_1;     /* 0 and -1 can trap */
        sp++;
        M[sp] = M[sp] / b;
        NEXT;
    }
    HOSTED(MOD): {
        cell b = M[sp];
        if ((ucell)b + 1 <= 1) goto slow_operand_1;
        sp++;
        M[sp] = M[sp] % b;
        NEXT;
    }

#ifndef THREADED
    }
    goto slow_operand_1;
}
#endif

low_literal:                                    /* the push would reach a register */
    ip--;
low_dup:
    ip--;
    goto slow;
}

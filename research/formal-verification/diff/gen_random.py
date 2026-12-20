#!/usr/bin/env python3
"""Seeded random S1 memory images for differential testing (P/E blocks).

Programs start at CODE_BASE 256 with s1_reset's registers (SP 16384, RP 24576,
HP 32768), optionally a few values already on the data stack. Operands favour
addresses and values where S1 is delicate: registers, scratch cells, stack
edges, code addresses and integer boundaries. Many programs fault in the model;
only those the model runs to HALT or an unknown opcode are given to C.
Usage: gen_random.py SEED COUNT"""
import random, sys

MIN, MAX = -(1 << 63), (1 << 63) - 1
OPS = [(0, 30), (1, 8), (2, 6), (3, 8), (4, 8), (5, 6), (6, 18), (7, 5), (99, 1)]  # (opcode, weight)

def pick_weighted(r, pairs):
    total = sum(w for _, w in pairs)
    x = r.uniform(0, total)
    for v, w in pairs:
        x -= w
        if x <= 0:
            return v
    return pairs[-1][0]

def operand(r, code_lo, code_hi, sp):
    kind = r.randrange(12)
    if kind == 0: return r.randrange(0, 4)                      # registers
    if kind == 1: return r.choice([8, 9])                       # SWAP scratch
    if kind == 2: return sp + r.randrange(-6, 4)                # data-stack cells
    if kind == 3: return 24576 + r.randrange(-6, 2)             # return-stack cells
    if kind == 4: return r.randrange(code_lo, code_hi + 1)      # code addresses
    if kind == 5: return r.choice([MIN, MAX, MIN + 1, MAX - 1, 1 << 31, -(1 << 31), (1 << 59) - 1])
    if kind == 6: return 32768 + r.randrange(0, 8)              # heap
    return r.randrange(-4, 40)                                  # small values

def program(r, pid):
    n = r.randrange(4, 48)
    code_lo = 256
    cells = []
    sp = 16384
    pre = {}
    if r.random() < 0.5:
        k = r.randrange(1, 5)
        sp -= k
        for i in range(k):
            pre[sp + i] = r.randrange(-5, 50)
    code_hi = code_lo + 2 * n
    for _ in range(n):
        op = pick_weighted(r, OPS)
        cells.append(op)
        if op == 0:
            cells.append(operand(r, code_lo, code_hi, sp))
        elif op == 5:
            cells.append(r.randrange(code_lo, code_hi + 1))
        elif op == 6:
            cells.append(r.randrange(0, 16) if r.random() < 0.97 else r.choice([16, -1, 99]))
    cells.append(7)
    mem = {1: sp, 2: 24576, 3: 32768}
    mem.update(pre)
    for i, v in enumerate(cells):
        mem[code_lo + i] = v
    out = [f"P {pid} {code_lo}"]
    out += [f"{a} {v}" for a, v in sorted(mem.items()) if v != 0]
    out.append("E")
    return "\n".join(out)

def main():
    seed, count = int(sys.argv[1]), int(sys.argv[2])
    r = random.Random(seed)
    for pid in range(count):
        print(program(r, pid))

if __name__ == "__main__":
    main()

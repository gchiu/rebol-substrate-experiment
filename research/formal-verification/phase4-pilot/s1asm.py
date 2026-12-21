"""GL-FV2 Phase 4 pilot: assemble S1 code, disassemble listings, and run the executable model.

Cell sequences are exactly those of the Lean definitions (S1/Derived.lean, Scaling/K*.lean);
build.py cross-checks them against `#eval` output (evalcodes.out) before freezing.
"""
import subprocess, os

TOR = [0, 2, 3, 0, 1, 6, 1, 0, 2, 4, 0, 2, 3, 4]
FROMR = [0, 2, 3, 3, 0, 2, 3, 0, 1, 6, 0, 0, 2, 4]
EXIT = [0, 2, 3, 3, 0, 2, 3, 0, 1, 6, 0, 0, 2, 4, 0, 0, 4]
SWAP = [0, 9, 4, 0, 8, 4, 0, 9, 3, 0, 8, 3]
HALT = [7]
MAXC = 2 ** 63 - 1
SP0, RP0 = 30000, 40000          # data and return stack pointers used for every run

def call(p, callee):
    return [0, p + 21] + TOR + [0, callee, 0, 0, 4]

def family(k, dmax, base):
    """Code of W(k,0..dmax) placed from `base`: {d: (addr, cells)}; and F(k,d)."""
    out, F, addr = {}, {}, base
    for d in range(dmax + 1):
        if d == 0:
            cells, F[d] = [0, 1, 6, 0] + EXIT, 1
        else:
            cells = []
            for j in range(k):
                cells += call(addr + 21 * j, out[d - 1][0])
            cells += [0, 1, 6, 0] + EXIT
            F[d] = k * F[d - 1] + 1
        out[d] = (addr, cells)
        addr += len(cells)
    return out, F, addr

def candidate(addr, targets):
    """A word made of CALLs to the given addresses, then EXIT."""
    cells = []
    for j, t in enumerate(targets):
        cells += call(addr + 21 * j, t)
    return cells + EXIT

def image(pid, start, cells_at, extra):
    lines = [f"P {pid} {start}"]
    mem = {}
    for a, cells in cells_at:
        for i, v in enumerate(cells):
            mem[a + i] = v
    mem.update(extra)
    lines += [f"{a} {v}" for a, v in sorted(mem.items()) if v != 0]
    return "\n".join(lines + ["E"]) + "\n"

def run_model(images, model, fuel=5_000_000):
    """Run image blocks through s1model; return {id: (status, steps, {addr: value})}."""
    r = subprocess.run([model, str(fuel)], input="".join(images), capture_output=True,
                       text=True, check=True)
    res, cur = {}, None
    for line in r.stdout.split("\n"):
        w = line.split()
        if not w:
            continue
        if w[0] == "R":
            cur = w[1]; res[cur] = [w[2], int(w[3]), {}]
        elif w[0] in ("O", "X"):
            continue
        elif w[0] == "E":
            cur = None
        elif cur is not None and len(w) == 2:
            res[cur][2][int(w[0])] = int(w[1])
    return res

# ---- listings (source condition) -------------------------------------------------------
HOSTS = {0: "ADD", 1: "SUB", 2: "MUL", 3: "DIV", 4: "MOD", 5: "NEG", 6: "EQ", 7: "NE",
         8: "LT", 9: "GT", 10: "LE", 11: "GE", 12: "ALLOC", 13: "PUTCHAR", 14: "PRINT", 15: "DUMP"}

def disasm(cells, base, names=None):
    """Instruction listing with macro sequences named (>R, R>, SWAP, EXIT, CALL, BRANCH)."""
    names = names or {}
    out, i = [], 0
    while i < len(cells):
        a = base + i
        rest = cells[i:]
        if rest[:17] == EXIT:
            out.append(f"{a}: EXIT"); i += 17; continue
        if rest[:2] and rest[0] == 0 and rest[2:16] == TOR and rest[16:17] == [0] and rest[18:21] == [0, 0, 4] \
                and rest[1] == a + 21:
            tgt = rest[17]
            out.append(f"{a}: CALL {names.get(tgt, tgt)}"); i += 21; continue
        if rest[:14] == TOR:
            out.append(f"{a}: >R"); i += 14; continue
        if rest[:14] == FROMR:
            out.append(f"{a}: R>"); i += 14; continue
        if rest[:12] == SWAP:
            out.append(f"{a}: SWAP"); i += 12; continue
        if len(rest) >= 5 and rest[0] == 0 and rest[2:5] == [0, 0, 4]:
            out.append(f"{a}: BRANCH {rest[1]}"); i += 5; continue
        op = rest[0]
        if op == 0:
            out.append(f"{a}: LIT {rest[1]}"); i += 2
        elif op == 5:
            out.append(f"{a}: 0BRANCH {rest[1]}"); i += 2
        elif op == 6:
            out.append(f"{a}: HOST {HOSTS.get(rest[1], rest[1])}"); i += 2
        else:
            out.append(f"{a}: " + {1: "DUP", 2: "DROP", 3: "@", 4: "!", 7: "HALT"}.get(op, f"?{op}"))
            i += 1
    return out

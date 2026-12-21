"""Build the GL-FV2 Phase 1-2 witness images (lean/S1/Witness2.lean) as P blocks,
one per witness, each with HALT (7) after the word's code. The code comes from
the dump of the checked Lean definitions (diff/WitnessDump.lean), not from a
second copy. Usage: witness_fv2.py DUMP_FILE > IMAGE"""
import sys
code = {}
for line in open(sys.argv[1]):
    k, *v = line.split()
    code[k] = [int(x) for x in v]
minC = code.pop("minC")[0]
# id: (name, registers and stack cells, [(address, code)])
W = [
    (1, "max", {0: 256, 1: 16382, 16382: 7, 16383: 3}, [(256, code["max"])]),
    (2, "abs", {0: 256, 1: 16382, 16382: -5}, [(256, code["abs"])]),
    (3, "abs-minC", {0: 256, 1: 16382, 16382: minC}, [(256, code["abs"])]),
    (4, "clamp", {0: 256, 1: 16381, 2: 24576, 16381: 10, 16382: 0, 16383: 15},
     [(256, code["clamp"])]),
    (5, "sum", {0: 256, 1: 16383, 2: 24576, 16383: 4}, [(256, code["sum"])]),
    (6, "sumsqs", {0: 256, 1: 16383, 2: 24576, 16383: 3},
     [(256, code["sqloop"]), (400, code["sq"])]),
    (7, "countdown", {0: 256, 1: 16383, 16383: 3}, [(256, code["cd"])]),
]
for pid, name, regs, places in W:
    cells = dict(regs)
    for a, xs in places:
        for i, v in enumerate(xs): cells[a + i] = v
    a0, xs0 = places[0]
    cells[a0 + len(xs0)] = 7                       # HALT after the word (not in the theorem)
    print(f"P {pid} 256")
    for a in sorted(cells): print(a, cells[a])
    print("E")

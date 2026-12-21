"""Build the GL-FV2 witness images (lean/S1/Witness2.lean, Witness3.lean) as P blocks, with
the model expectations the theorems imply. The code comes from the dump of the checked Lean
definitions (diff/WitnessDump.lean), not from a second copy.
Usage: witness_fv2.py DUMP_FILE IMAGE_OUT EXPECT_OUT

Halting images get HALT (7) after the word's code, so the run takes the theorem's step count
plus 1. Fault images (GL-FV2-R, FaultsExact.lean) need no HALT: the model's step count is the
exact fault step the theorem gives (FaultsExactlyAt k: the fault is step k + 1), and the
expectation names the faulting instruction's address through the theorem's j."""
import sys
code = {}
for line in open(sys.argv[1]):
    k, *v = line.split()
    code[k] = [int(x) for x in v]
minC = code.pop("minC")[0]
maxC = code.pop("maxC")[0]
S, R = 16383, 24576
# id: (name, cells, [(address, code)], halt?, expectation tokens)
W = [
    (1, "max", {0: 256, 1: 16382, 16382: 7, 16383: 3}, [(256, code["max"])], True,
     ["halt", "steps=30", "cell=16383:7"]),
    (2, "abs", {0: 256, 1: 16382, 16382: -5}, [(256, code["abs"])], True,
     ["halt", "steps=6", "cell=16382:5"]),
    (3, "abs-minC", {0: 256, 1: 16382, 16382: minC}, [(256, code["abs"])], True,
     ["fault:overflow", "steps=5", "cause=NEG"]),
    (4, "clamp", {0: 256, 1: 16381, 2: R, 16381: 10, 16382: 0, 16383: 15},
     [(256, code["clamp"])], True, ["halt", "steps=69", "cell=16383:10"]),
    (5, "sum", {0: 256, 1: S, 2: R, S: 4}, [(256, code["sum"])], True,
     ["halt", "steps=121", "cell=16383:10"]),
    (6, "sumsqs", {0: 256, 1: S, 2: R, S: 3}, [(256, code["sqloop"]), (400, code["sq"])], True,
     ["halt", "steps=196", "cell=16383:14"]),
    (7, "countdown", {0: 256, 1: S, S: 3}, [(256, code["cd"])], True,
     ["halt", "steps=31", "out=330a320a310a"]),
    # GL-FV2-R witnesses (Witness3.lean)
    (8, "min", {0: 256, 1: 16382, 16382: 7, 16383: 3}, [(256, code["min"])], True,
     ["halt", "steps=22", "cell=16383:3"]),
    (9, "sel-eq", {0: 256, 1: 16382, 16382: 5, 16383: 5}, [(256, code["seleq"])], True,
     ["halt", "steps=30", "cell=16383:5"]),
    (10, "sumprint", {0: 256, 1: S, 2: R, S: 4}, [(256, code["sumprint"])], True,
     ["halt", "steps=122", "out=31300a"]),
    # exact faults: step = (1+8) + (27j + 12) + 1 (ADD) or + 23 + 1 (SUB), j from the theorem
    (11, "sum-maxC", {0: 256, 1: S, 2: R, S: maxC}, [(256, code["sum"])], False,
     ["fault:overflow", "steps=49", "cause=ADD"]),                     # j = 1, ADD
    (12, "sum-minC", {0: 256, 1: S, 2: R, S: minC}, [(256, code["sum"])], False,
     ["fault:overflow", "steps=33", "cause=SUB"]),                     # j = 0, SUB
    (13, "sum-minC+1", {0: 256, 1: S, 2: R, S: minC + 1}, [(256, code["sum"])], False,
     ["fault:overflow", "steps=49", "cause=ADD"]),                     # j = 1, ADD
    # SUMSQS: (1+8) + (61j + 17) + 1 (MUL in SQ) or 61j + 46 + 1 (ADD)
    (14, "sumsqs-2^32", {0: 256, 1: S, 2: R, S: 1 << 32},
     [(256, code["sqloop"]), (400, code["sq"])], False,
     ["fault:overflow", "steps=27", "cause=MUL"]),                     # j = 0, MUL
    (15, "sumsqs-3037000499", {0: 256, 1: S, 2: R, S: 3037000499},
     [(256, code["sqloop"]), (400, code["sq"])], False,
     ["fault:overflow", "steps=117", "cause=ADD"]),                    # j = 1, ADD
    (16, "sumsqs-minC", {0: 256, 1: S, 2: R, S: minC},
     [(256, code["sqloop"]), (400, code["sq"])], False,
     ["fault:overflow", "steps=27", "cause=MUL"]),                     # j = 0, MUL
]
with open(sys.argv[2], "w") as img, open(sys.argv[3], "w") as exp:
    for pid, name, regs, places, halt, e in W:
        cells = dict(regs)
        for a, xs in places:
            for i, v in enumerate(xs): cells[a + i] = v
        if halt:
            a0, xs0 = places[0]
            cells[a0 + len(xs0)] = 7                   # HALT after the word (not in the theorem)
        img.write(f"P {pid} 256\n")
        for a in sorted(cells):
            if cells[a] != 0: img.write(f"{a} {cells[a]}\n")
        img.write("E\n")
        cls = "defined" if e[0] == "halt" else "ub"
        exp.write(" ".join([str(pid), e[0], "class=" + cls] + [t for t in e[1:] if not t.startswith("cause=")]
                           + [t for t in e[1:] if t.startswith("cause=")]) + f" name={name}\n")

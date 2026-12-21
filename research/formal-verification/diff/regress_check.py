#!/usr/bin/env python3
"""Check the model's results on the regression corpus against the expectations
written by regress_corpus.py. Usage: regress_check.py EXPECT MODEL_RES
Prints one line per image and exits non-zero on any mismatch."""
import sys

def blocks(path):
    out, cur = {}, None
    for line in open(path):
        line = line.rstrip("\n")
        if line.startswith("R "):
            _, pid, status, steps = line.split(" ")
            cur = {"status": status, "steps": steps, "O": "", "X": "", "mem": {}}
            out[pid] = cur
        elif line.startswith("O"):
            cur["O"] = line[2:]
        elif line.startswith("X"):
            cur["X"] = line[2:]
        elif line == "E":
            cur = None
        elif cur is not None:
            a, v = line.split()
            cur["mem"][int(a)] = int(v)
    return out

res = blocks(sys.argv[2])
bad = 0
for line in open(sys.argv[1]):
    f = line.split()
    pid, status, cls, checks = f[0], f[1], f[2], f[3:]
    r = res.get(pid)
    errs = []
    if r is None:
        errs.append("no result")
    else:
        if r["status"] != status:
            errs.append(f"status {r['status']} != {status}")
        for c in checks:
            k, v = c.split("=", 1)
            if k == "cell":
                a, val = v.split(":")
                got = r["mem"].get(int(a), 0)
                if got != int(val):
                    errs.append(f"M[{a}] = {got}, expected {val}")
            elif k == "steps" and r["steps"] != v:
                errs.append(f"steps {r['steps']} != {v}")
            elif k == "out" and r["O"] != v:
                errs.append(f"stdout {r['O']} != {v}")
            elif k in ("cause", "name"):
                pass                                  # informational; cause checked on C
            elif k == "err" and r["X"] != v:
                errs.append(f"stderr {r['X']} != {v}")
    bad += bool(errs)
    print(f"{pid} {cls[6:]:9} {'ok' if not errs else 'FAIL: ' + '; '.join(errs)}")
print(f"model expectations: {'all pass' if not bad else f'{bad} FAILED'}")
sys.exit(1 if bad else 0)

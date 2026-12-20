"""Compare the frozen assembler's output (encodings.c) with the Lean code lists.
Usage: check_encodings.py ENCODINGS_OUTPUT LEAN_DIR"""
import re, sys
out = dict(l.split(" ", 1) for l in open(sys.argv[1]).read().strip().split("\n"))
base = int(out.pop("base"))
src = open(sys.argv[2] + "/S1/Derived.lean").read() + open(sys.argv[2] + "/S1/Compose.lean").read()
def lst(name):
    m = re.search(r"^def " + name + r"\b[^:]*:[^=]*:=\s*(.*?)\n(?:\n|/-|theorem)", src, re.S | re.M)
    return m.group(1).replace("\n", " ")
env = {}
def ev(expr, **kw):
    py = expr.replace("++", "+")
    # Lean application `callCode A B` -> Python call `callCode(A, B)`
    arg = r"(\([^()]*\)|[A-Za-z0-9_]+)"
    py = re.sub(r"\bcallCode " + arg + " " + arg, r"callCode(\1, \2)", py)
    return eval(py, {}, {**env, **kw})
for n in ["swapCode", "toRCode", "fromRCode", "fetchRCode", "exitCode"]:
    env[n] = ev(lst(n))
env["callCode"] = lambda p, callee: ev(lst("callCode"), p=p, callee=callee)
env["branchCode"] = lambda t: ev(lst("branchCode"), t=t)
env["sqCode"] = ev(lst("sqCode"))
env["sumsqCode"] = lambda p, q: ev(lst("sumsqCode"), p=p, q=q)
want = {"swap": env["swapCode"], "toR": env["toRCode"], "fromR": env["fromRCode"],
        "fetchR": env["fetchRCode"], "exit": env["exitCode"], "branch@777": env["branchCode"](777),
        "call@777": env["callCode"](base, 777), "sq": env["sqCode"], "sumsq@999": env["sumsqCode"](base, 999)}
bad = 0
for k, v in want.items():
    got = [int(x) for x in out[k].split()]
    ok = got == v
    bad += not ok
    print(f"{'match' if ok else 'MISMATCH':8} {k:11} {len(got):3} cells" + ("" if ok else f"\n  C:    {got}\n  Lean: {v}"))
sys.exit(1 if bad else 0)

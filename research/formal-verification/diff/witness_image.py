"""Print the SUMSQ witness image of lean/S1/Witness.lean as a P block, followed by
HALT at 312, so the model and the C can run it. Usage: witness_image.py LEAN_DIR"""
import re, sys
src = open(sys.argv[1] + "/S1/Derived.lean").read() + open(sys.argv[1] + "/S1/Compose.lean").read()
def lst(name):
    m = re.search(r"^def " + name + r"\b[^:]*:[^=]*:=\s*(.*?)\n(?:\n|/-|theorem)", src, re.S | re.M)
    return m.group(1).replace("\n", " ")
env = {}
def ev(expr, **kw):
    py = expr.replace("++", "+")
    arg = r"(\([^()]*\)|[A-Za-z0-9_]+)"
    py = re.sub(r"\bcallCode " + arg + " " + arg, r"callCode(\1, \2)", py)
    return eval(py, {}, {**env, **kw})
for n in ["swapCode", "toRCode", "exitCode"]:
    env[n] = ev(lst(n))
env["callCode"] = lambda p, callee: ev(lst("callCode"), p=p, callee=callee)
env["sqCode"] = ev(lst("sqCode"))
sumsq = ev(lst("sumsqCode"), p=256, q=400)
cells = {0: 256, 1: 16382, 2: 24576, 16382: 4, 16383: 3}
for i, v in enumerate(sumsq): cells[256 + i] = v
cells[256 + len(sumsq)] = 7                      # HALT after SUMSQ (not part of the theorem)
for i, v in enumerate(env["sqCode"]): cells[400 + i] = v
print("P 1 256")
for a in sorted(cells): print(a, cells[a])
print("E")

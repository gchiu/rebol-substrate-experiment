"""GL-FV2 Phase 3 measurements from the generated sources and the run logs.
Usage (from lean/): python3 scaling/measure.py > OUT.md

Per word W(k,d):
  - check time and peak memory of its module (two runs: contract-run.log, contract-run-2.log);
  - spec size: characters of the contract statement (`k{k}d{d}_spec`, up to ':= by');
  - proof size: non-blank lines of the site lemma and contract proof (the keep lemma and
    definitions are counted separately as 'defs');
  - contract context: characters a prover must read to prove W(k,d) from contracts = own code
    definition + own Lib definition + the callee's contract statement + the statements of the
    primitive contracts used (call_spec, lit_spec, add_spec, exit_spec) + scFp;
  - expansion context: the code of every word W(k,0..d) as cells, plus the definitions of
    callCode/toRCode/exitCode and the model's step semantics (S1/Model.lean), which is what an
    instruction-level proof must unfold.
Characters are exact; tokens ~ characters / 4 (no tokenizer; GL-FV2 plan decision 5).
"""
import re, statistics

def runs(path):
    out = {}
    for line in open(path):
        m = re.match(r"(Scaling/\S+\.lean) (\S+) ([0-9.]+) (\d+)", line)
        if m:
            out[m.group(1)] = (m.group(2), float(m.group(3)), int(m.group(4)))
    return out

def stmt(src, name):
    m = re.search(r"^theorem " + re.escape(name) + r"\b.*?:= by", src, re.S | re.M)
    return m.group(0)[:-len(":= by")].rstrip() if m else ""

def block(src, start):
    """Text of the top-level declaration starting with `start` (up to the next column-0 line)."""
    lines, out, on = src.split("\n"), [], False
    for l in lines:
        if l.startswith(start):
            on = True; out.append(l); continue
        if on:
            if l and not l[0].isspace():
                break
            out.append(l)
    return "\n".join(out)

def proof_lines(src, name):
    b = block(src, "theorem " + name + " ")
    if ":= by" not in b:
        return 0
    return sum(1 for l in b.split(":= by", 1)[1].split("\n") if l.strip() and not l.strip().startswith("--"))

lib = {f: open(f).read() for f in ["S1/Derived.lean", "S1/Compose.lean", "S1/Model.lean"]}
prim = sum(len(stmt(lib["S1/Derived.lean"], n)) for n in ["call_spec", "lit_spec", "exit_spec"]) + \
       len(stmt(lib["S1/Compose.lean"], "add_spec"))
base = open("Scaling/Base.lean").read()
scfp = len(block(base, "def scFp"))
codedefs = sum(len(block(lib["S1/Derived.lean"], "def " + n)) for n in ["callCode", "toRCode", "exitCode"])
model = len(lib["S1/Model.lean"])

r1, r2 = runs("scaling/contract-run.log"), runs("scaling/contract-run-2.log")
rx = runs("scaling/expansion-run.log")
lay = {}
for k in (1, 2, 3, 4):
    try:
        for l in open(f"scaling/layout-k{k}.txt"):
            kk, d, _, q, _, ln, _, F, _, S = l.split()
            lay[(int(kk), int(d))] = (int(q), int(ln), int(F), int(S))
    except FileNotFoundError:
        pass

print("| k | d | steps | code cells (own / all) | spec chars | proof lines (site + spec) | "
      "contract context chars (~tokens) | expansion context chars (~tokens) | check s (run 1 / 2) | peak MB (1 / 2) | expansion |")
print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
for (k, d) in sorted(lay):
    f = f"Scaling/K{k}D{d}.lean"
    src = open(f).read()
    q, ln, F, S = lay[(k, d)]
    allcells = sum(lay[(k, i)][1] for i in range(d + 1))
    sp = stmt(src, f"k{k}d{d}_spec")
    pl = proof_lines(src, f"k{k}d{d}_site") + proof_lines(src, f"k{k}d{d}_spec")
    own = len(block(src, f"def k{k}d{d}Code")) + len(block(src, f"def k{k}d{d}Lib"))
    callee = len(stmt(open(f"Scaling/K{k}D{d - 1}.lean").read(), f"k{k}d{d - 1}_spec")) if d else 0
    cctx = own + callee + prim + scfp
    allcode = sum(len(block(open(f"Scaling/K{k}D{i}.lean").read(), f"def k{k}d{i}Code")) +
                  len(block(open(f"Scaling/K{k}D{i}.lean").read(), f"def k{k}d{i}Lib")) for i in range(d + 1))
    xctx = allcode + codedefs + model + len(sp)
    a, b = r1.get(f), r2.get(f)
    t = f"{a[1]:.2f} / {b[1]:.2f}" if a and b else "-"
    m = f"{a[2]} / {b[2]}" if a and b else "-"
    x = rx.get(f"Scaling/X/K{k}D{d}.lean")
    xs = f"{x[0]}, {x[1]:.1f} s, {x[2]} MB" if x else ("= K1D0 (identical leaf)" if d == 0 and k > 1 else "untested")
    print(f"| {k} | {d} | {S} | {ln} / {allcells} | {len(sp)} | {pl} | {cctx} (~{cctx // 4}) | "
          f"{xctx} (~{xctx // 4}) | {t} | {m} | {xs} |")

print()
print(f"Primitive contract statements (call, lit, add, exit): {prim} chars; scFp: {scfp} chars; "
      f"callCode/toRCode/exitCode definitions: {codedefs} chars; S1/Model.lean: {model} chars.")
b1 = r1.get("Scaling/Base.lean")
print(f"One-time infrastructure: Scaling/Base.lean {sum(1 for l in base.split(chr(10)) if l.strip())} non-blank lines, "
      f"checked in {b1[1]:.2f} s / {b1[2]} MB; generator scaling/gen.py "
      f"{sum(1 for l in open('scaling/gen.py') if l.strip())} non-blank lines.")
ts = {k: [r1[f"Scaling/K{k}D{d}.lean"][1] for d in range(1, 17) if f"Scaling/K{k}D{d}.lean" in r1] +
         [r2[f"Scaling/K{k}D{d}.lean"][1] for d in range(1, 17) if f"Scaling/K{k}D{d}.lean" in r2]
      for k in (1, 2, 3, 4)}
for k, v in ts.items():
    if v:
        print(f"k={k}, d>=1: per-word check time median {statistics.median(v):.2f} s, "
              f"min {min(v):.2f}, max {max(v):.2f} (n={len(v)})")

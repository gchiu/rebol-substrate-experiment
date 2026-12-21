"""GL-FV2 Phase 4 pilot: build the frozen item set and prompts, and verify every expected answer
on the executable model (s1model) before freezing.

Usage: python3 build.py LEAN_DIR OUT_DIR
  LEAN_DIR  the lean/ directory (Scaling/K*.lean, S1/*.lean, .lake/build/bin/s1model)
  OUT_DIR   where items.json, prompts.jsonl and build-check.log are written
"""
import sys, os, re, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s1asm as A

LEAN, OUT = sys.argv[1], sys.argv[2]
MODEL = os.path.join(LEAN, ".lake/build/bin/s1model")
HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261222
os.makedirs(OUT, exist_ok=True)
log = open(os.path.join(OUT, "build-check.log"), "w")
def say(*a):
    print(*a); print(*a, file=log)

# ---- 1. cross-check the Python assembler against the Lean definitions ------------------
ev = open(os.path.join(HERE, "evalcodes.out")).read()
lists = [json.loads(m) for m in re.findall(r"\[[-0-9,\s]*\]", ev.replace("\n", " "))]
clamp100, sqloop, sqcode, k2d3, k4d2, k2d0 = lists
fam2, _, _ = A.family(2, 3, 10)
fam4, _, _ = A.family(4, 2, 10)
assert fam2[3][1] == k2d3 and fam2[0][1] == k2d0 and fam4[2][1] == k4d2, "assembler != Lean"
say("assembler matches Lean #eval for k2d0, k2d3, k4d2")

# ---- 2. names ---------------------------------------------------------------------------
rng = random.Random(SEED)
used = set()
def fresh():
    while True:
        n = "".join(rng.choice("bdfgklmnprstvz") + rng.choice("aeiou") for _ in range(3))
        if n not in used:
            used.add(n); return n
FAMS = {1: 8, 2: 8, 4: 6}                     # families and depths used
NAME = {(k, d): fresh() for k in FAMS for d in range(FAMS[k] + 1)}
for w in ("clamp", "sumsqs", "sq"):
    NAME[w] = fresh()

# ---- 3. layout for scoring --------------------------------------------------------------
BASE = {1: 100, 2: 1000, 4: 2000}
LIB, F, ADDR = {}, {}, {}
for k, dmax in FAMS.items():
    code, Fk, _ = A.family(k, dmax, BASE[k])
    for d, (a, cells) in code.items():
        LIB[(k, d)] = (a, cells); F[(k, d)] = Fk[d]; ADDR[a] = NAME[(k, d)]
CAND, MAIN = 5000, 6000

def lib_cells():
    return [LIB[w] for w in LIB]

def run_word(targets, xs):
    """Run a word made of CALLs to `targets` (family keys) for each input x."""
    imgs = []
    tgt = [LIB[t][0] for t in targets]
    for i, x in enumerate(xs):
        imgs.append(A.image(f"x{i}", MAIN, lib_cells() + [(CAND, A.candidate(CAND, tgt)),
                    (MAIN, A.call(MAIN, CAND) + A.HALT)],
                    {1: A.SP0, 2: A.RP0, A.SP0: x}))
    r = A.run_model(imgs, MODEL)
    return [r[f"x{i}"] for i in range(len(xs))]

# ---- 4. materials -----------------------------------------------------------------------
def stmt(path, name):
    src = open(path).read()
    m = re.search(r"^theorem " + re.escape(name) + r"\b.*?:= by", src, re.S | re.M)
    return m.group(0)[:-len(":= by")].rstrip()

def block(path, start):
    out, on = [], False
    for l in open(path).read().split("\n"):
        if l.startswith(start):
            on = True; out.append(l); continue
        if on:
            if l and not l[0].isspace():
                break
            out.append(l)
    return "\n".join(out).rstrip()

SCFP = block(os.path.join(LEAN, "Scaling/Base.lean"), "def scFp")

def rename_family(text):
    for w in NAME:
        if isinstance(w, tuple):
            k, d = w
            text = re.sub(rf"\bk{k}d{d}(_spec|Lib|Code)\b", lambda m, w=w: NAME[w] + m.group(1), text)
    return text

def contract(k, d):
    return rename_family(stmt(os.path.join(LEAN, f"Scaling/K{k}D{d}.lean"), f"k{k}d{d}_spec"))

def reach(words):
    """All family words reachable from `words` (each calls the level below)."""
    out = set()
    for (k, d) in words:
        for i in range(d + 1):
            out.add((k, i))
    return sorted(out, key=lambda w: (w[0], -w[1]))

def source(k, d):
    body = [f"CALL {NAME[(k, d - 1)]}"] * k if d else []
    body += ["LIT 1", "HOST ADD", "EXIT"]
    return f"{NAME[(k, d)]}:  " + " ; ".join(body)

def material(cond, words):
    if cond == "A":
        return "\n\n".join([SCFP] + [contract(k, d) for (k, d) in words])
    return "\n".join(source(k, d) for (k, d) in reach(words))

LEGEND = open(os.path.join(HERE, "legend.md")).read().strip()
SEM = open(os.path.join(HERE, "semantics.md")).read().strip()
S1L = os.path.join(LEAN, "S1")

def ren(text, pairs):
    for a, b in pairs:
        text = re.sub(rf"\b{a}\b", b, text)
    return text

CL_PAIRS = [("clamp_spec", NAME["clamp"] + "_spec"), ("clampCode", NAME["clamp"] + "Code"),
            ("clampFp", NAME["clamp"] + "Fp")]
SQ_PAIRS = [("sumsqs_spec", NAME["sumsqs"] + "_spec"), ("sumsqs_overflow_exact", NAME["sumsqs"] + "_overflow"),
            ("sqLoopCode", NAME["sumsqs"] + "Code"), ("sqCode", NAME["sq"] + "Code"),
            ("sqsFp", NAME["sumsqs"] + "Fp")]
CLAMP_A = ren("\n\n".join([block(f"{S1L}/Cond.lean", "def clampFp"), stmt(f"{S1L}/Cond.lean", "clamp_spec")]), CL_PAIRS)
CLAMP_B = f"{NAME['clamp']} (inline word at address 100; execution continues at 214):\n" + \
          "\n".join(A.disasm(clamp100, 100))
SUMSQS_A = ren("\n\n".join([block(f"{S1L}/LoopSq.lean", "def sqsum"),
                            block(f"{S1L}/LoopSq.lean", "def sqsFp"),
                            stmt(f"{S1L}/LoopSq.lean", "sumsqs_spec"),
                            stmt(f"{S1L}/FaultsExact.lean", "sumsqs_overflow_exact")]), SQ_PAIRS)
SUMSQS_B = (f"{NAME['sumsqs']} (inline word at address 100, n on top of the data stack; execution "
            f"continues at 191):\n" + "\n".join(A.disasm(sqloop, 100, {300: NAME['sq']})) +
            f"\n\n{NAME['sq']} (callable word at address 300):\n" + "\n".join(A.disasm(sqcode, 300)))

# ---- 5. items ---------------------------------------------------------------------------
items = []
def T_name(k, d):
    return "t" + NAME[(k, d)][::-1]

# 5a. reasoning on synthetic compositions: T = CALL W(k,d) ; CALL W(k,d-1) ; EXIT
for (kind, k, d) in [("P", 1, 1), ("P", 1, 8), ("P", 2, 4), ("P", 2, 8), ("T", 1, 8), ("T", 2, 8)]:
    U, V = (k, d), (k, d - 1)
    tot = F[U] + F[V]
    tsrc = f"{T_name(k, d)}:  CALL {NAME[U]} ; CALL {NAME[V]} ; EXIT"
    if kind == "P":
        q = (f"The value 1000 is on top of the data stack and {T_name(k, d)} is called. "
             f"What value is on top of the data stack when {T_name(k, d)} returns?")
        ans = 1000 + tot
        r = run_word([U, V], [1000])
        ok = r[0][0] == "halt" and r[0][2].get(A.SP0, 0) == ans
    else:
        q = (f"{T_name(k, d)} is called with a value x on top of the data stack. What is the largest "
             f"x >= 0 for which {T_name(k, d)} runs to completion without an arithmetic fault?")
        ans = A.MAXC - tot
        r = run_word([U, V], [ans, ans + 1])
        ok = r[0][0] == "halt" and r[0][2].get(A.SP0, 0) == A.MAXC and r[1][0] == "fault:overflow"
    say(f"{kind} k={k} d={d}: expected {ans}; model check {'OK' if ok else 'FAIL'} {[x[:2] for x in r]}")
    assert ok
    items.append({"id": f"R-{kind}-k{k}d{d}", "type": "reasoning", "task": kind, "k": k, "depth": d,
                  "word": tsrc, "words": [U, V], "question": q, "answer": ans})

# 5b. reasoning on control flow: CLAMP predict, SUMSQS threshold
x, lo, hi = -42, -10, 17
img = A.image("cl", 100, [(100, clamp100), (214, A.HALT)],
              {1: A.SP0, 2: A.RP0, A.SP0: hi, A.SP0 + 1: lo, A.SP0 + 2: x})
r = A.run_model([img], MODEL)["cl"]
ans = min(max(x, lo), hi)
ok = r[0] == "halt" and r[2].get(A.SP0 + 2, 0) == ans and r[2].get(1) == A.SP0 + 2
say(f"CLAMP P: expected {ans}; model check {'OK' if ok else 'FAIL'} {r[:2]}")
assert ok
items.append({"id": "R-P-clamp", "type": "reasoning", "task": "P", "k": None, "depth": None,
              "word": f"{NAME['clamp']} (inline)", "question":
              f"The data stack holds x = {x}, then lo = {lo}, then hi = {hi} on top (so M[SP] = hi, "
              f"M[SP+1] = lo, M[SP+2] = x). {NAME['clamp']} runs. What value is in M[SP+2] afterwards?",
              "material": {"A": CLAMP_A, "B": CLAMP_B}, "answer": ans})
# largest n with sqsum n representable, by bisection
lo_n, hi_n = 0, 10 ** 7
while lo_n < hi_n:
    mid = (lo_n + hi_n + 1) // 2
    if mid * (mid + 1) * (2 * mid + 1) // 6 <= A.MAXC:
        lo_n = mid
    else:
        hi_n = mid - 1
ans = lo_n
img = A.image("sq", 100, [(100, sqloop), (300, sqcode), (191, A.HALT)],
              {1: A.SP0, 2: A.RP0, A.SP0: 25})
r = A.run_model([img], MODEL)["sq"]
ok = r[0] == "halt" and r[2].get(A.SP0, 0) == 25 * 26 * 51 // 6
say(f"SUMSQS T: expected {ans} (largest n with n(n+1)(2n+1)/6 <= maxC; by sumsqs_spec and "
    f"sumsqs_overflow_exact); code sanity run n=25 -> {r[2].get(A.SP0)} {'OK' if ok else 'FAIL'}")
assert ok
items.append({"id": "R-T-sumsqs", "type": "reasoning", "task": "T", "k": None, "depth": None,
              "word": f"{NAME['sumsqs']} (inline, uses {NAME['sq']})", "question":
              f"{NAME['sumsqs']} runs with a value n >= 0 on top of the data stack. What is the largest n "
              f"for which it runs to completion without an arithmetic fault?",
              "material": {"A": SUMSQS_A, "B": SUMSQS_B}, "answer": ans})

# 5c. generation: compose vocabulary words into a word that adds exactly N
GEN = [("G1", [(1, 0), (1, 1), (1, 2), (1, 3)], 7, 2, [(1, 3), (1, 2)]),
       ("G2", [(1, 0), (1, 4), (1, 7), (1, 8)], 17, 2, [(1, 8), (1, 7)]),
       ("G3", [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4)], 46, 2, [(2, 4), (2, 3)]),
       ("G4", [(2, 8), (2, 5), (2, 2), (2, 0)], 582, 4, [(2, 8), (2, 5), (2, 2), (2, 0)]),
       ("G5", [(4, 0), (4, 1), (4, 2), (4, 3), (4, 4)], 447, 3, [(4, 4), (4, 3), (4, 2)]),
       ("G6", [(4, 6), (4, 3), (4, 1)], 5551, 3, [(4, 6), (4, 3), (4, 1)]),
       ("G7", [(1, 8), (2, 4)], 49, 3, [(2, 4), (1, 8), (1, 8)])]
for gid, vocab, N, maxcalls, ref in GEN:
    xs = [0, 1000, A.MAXC - N]
    r = run_word(ref, xs)
    ok = all(v[0] == "halt" and v[2].get(A.SP0, 0) == x + N and v[2].get(1) == A.SP0 and
             v[2].get(2) == A.RP0 for v, x in zip(r, xs))
    depth = max(d for _, d in vocab)
    say(f"{gid}: +{N} with <= {maxcalls} CALLs from {[NAME[w] for w in vocab]}; reference "
        f"{[NAME[w] for w in ref]} {'OK' if ok else 'FAIL'}; steps {[v[1] for v in r]}")
    assert ok
    names = ", ".join(NAME[w] for w in vocab)
    items.append({"id": gid, "type": "generation", "task": "G", "depth": depth, "words": vocab,
                  "N": N, "max_calls": maxcalls, "reference": [NAME[w] for w in ref],
                  "vocab": [NAME[w] for w in vocab], "test_inputs": xs,
                  "question": (f"Write a new word that, when called with any x where 0 <= x <= "
                               f"{A.MAXC - N} on top of the data stack, returns with x + {N} on top, "
                               f"leaves the rest of the data stack and the return stack as they were, "
                               f"and never faults. Use only CALL instructions to these vocabulary words: "
                               f"{names}. Use at most {maxcalls} CALLs; EXIT is added automatically. "
                               f"Give the CALLs in order on the answer line, for example "
                               f"ANSWER: CALL {NAME[vocab[0]]} ; CALL {NAME[vocab[-1]]}")})

assert len(items) == 15, len(items)

# ---- 6. prompts (identical templates; only the material slot differs) --------------------
SYSTEM = ("You are given a small stack-machine program and supporting material. Answer the question. "
          "End your reply with exactly one line of the form ANSWER: <answer>")
prompts = []
for it in items:
    for cond in ("A", "B"):
        if "material" in it:
            mat = it["material"][cond]
        else:
            mat = material(cond, it["words"])
        header = LEGEND if cond == "A" else SEM
        kind = "verified contracts of the words involved" if cond == "A" else \
               "source code of the words involved"
        word = f"Word under test:\n{it['word']}\n\n" if it["type"] == "reasoning" else ""
        user = ("Machine: 64-bit signed cells, a data stack and a return stack; arithmetic that "
                "overflows faults.\n\n" + header + "\n\n" + word +
                f"Material ({kind}):\n{mat}\n\nQuestion: {it['question']}")
        prompts.append({"pid": f"{it['id']}__{cond}", "item": it["id"], "type": it["type"],
                        "cond": cond, "system": SYSTEM, "user": user})
for it in items:
    it.pop("material", None)
    it["words"] = [list(w) for w in it.get("words", [])]
json.dump({"seed": SEED, "names": {str(k): v for k, v in NAME.items()},
           "layout": {"base": BASE, "cand": CAND, "main": MAIN, "sp0": A.SP0, "rp0": A.RP0},
           "items": items}, open(os.path.join(OUT, "items.json"), "w"), indent=1)
with open(os.path.join(OUT, "prompts.jsonl"), "w") as f:
    for p in prompts:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
lens = sorted((len(p["system"]) + len(p["user"]), p["pid"]) for p in prompts)
say(f"{len(items)} items, {len(prompts)} prompts; prompt chars min {lens[0]} max {lens[-1]}; "
    f"total {sum(l for l, _ in lens)} chars (~{sum(l for l, _ in lens) // 4} tokens at chars/4)")

# ---- 7. auxiliary prompts (sent once per model; not scored for correctness) ---------------
AUX = [{"pid": "AUX-exposure", "item": "AUX-exposure", "type": "aux", "cond": "-", "system": SYSTEM,
        "user": ("Do you recognise a stack-machine instruction set with the instructions LIT, DUP, DROP, "
                 "@, !, 0BRANCH, HOST and HALT, memory-mapped registers IP, SP, RP and HP in cells 0-3, "
                 "and words built from CALL and EXIT sequences? If you recognise it, or a project or "
                 "language that uses it, name it. Answer briefly.")},
       {"pid": "AUX-calibration", "item": "AUX-calibration", "type": "aux", "cond": "-", "system": SYSTEM,
        "user": "Reply with the single line: ANSWER: 0"}]
with open(os.path.join(OUT, "aux.jsonl"), "w") as f:
    for p in AUX:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
say("aux prompts: AUX-exposure (both models), AUX-calibration (Claude arm: scaffolding overhead)")

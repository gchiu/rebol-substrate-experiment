"""GL-FV2 Phase 1-2 proof-effort measurements, from the checked sources.
Usage (from lean/): python3 expansion/measure.py > OUT.md

1. Per theorem: proof lines (non-blank, after ':= by'), split by the comment
   tags [layout] / [algo] (a tag applies until the next tag; lines before any
   tag count as 'untagged'). The tags were assigned by hand while writing the
   proofs; they are a reviewable classification, not an automatic one.
2. Per theorem: hypotheses by class, from their names:
   layout (address bounds, code placement), state (register and stack values),
   arithmetic (representability, sign, non-zero).
3. Contract context: total characters of the statements of the library
   theorems a proof invokes (what a reader needs instead of their code), and
   the instruction cells those theorems cover.
Character counts are exact; 'approx tokens' = characters / 4 is a rough
conversion only, since no tokenizer was used (GL-FV2 plan decision 5)."""
import re, glob
FILES = ["S1/Cond.lean", "S1/Faults.lean", "S1/Loop.lean", "S1/LoopSq.lean", "S1/Out.lean"]
ALL = sorted(glob.glob("S1/*.lean"))
LAYOUT = {"hp", "hps", "hsr", "hrN", "hsN", "hpq", "hqs", "hL", "hcode", "hsq"}
STATE = {"hip", "hsp", "hrp", "htop", "hsec", "hx", "hb", "ha", "hhi", "hlo", "hh", "hv",
         "hr", "hacc", "hone", "hn'"}
ARITH = {"hfit", "hfa", "hfn", "hfsq", "hn", "hneg", "hnf", "hfit'"}

def theorems(path):
    """Top-level blocks that start with 'theorem' and have a tactic proof.
    Blocks are separated by lines that start in column 0."""
    lines = open(path).read().split("\n")
    out, i = {}, 0
    while i < len(lines):
        if lines[i].startswith("theorem "):
            j = i + 1
            while j < len(lines) and (lines[j] == "" or lines[j][0] in " \t"):
                j += 1
            blk = "\n".join(lines[i:j])
            name = lines[i].split()[1]
            if ":= by" in blk:
                stmt, proof = blk.split(":= by", 1)
                out[name] = (stmt, proof)
            i = j
        else:
            i += 1
    return out

stmts = {}
for p in ALL:
    src = open(p).read()
    for m in re.finditer(r"^theorem (\S+)(.*?):=", src, re.S | re.M):
        stmts[m.group(1)] = m.group(0)

# Automatic proxy for layout work, independent of the hand tags: characters of
# proof text that are (a) side goals closed by omega, (b) frame rewrites
# `f3 _ (by ...)`, (c) the rest of a line from a `..._keep` call (its arguments).
LAY = [r"\(by (?:[^()]|\([^()]*\))*?omega\)", r"\b[fg]\d+ _ \((?:[^()]|\([^()]*\))*\)",
       r"\b\w*keep\b[^\n]*"]
def layout_chars(proof):
    spans = set()
    for pat in LAY:
        for m in re.finditer(pat, proof):
            spans.update(range(m.start(), m.end()))
    return len(spans)
print("| Theorem | proof lines | [layout] | [algo] | untagged | proof chars | layout chars (auto) | omega calls | layout hyps | state hyps | arith hyps | contract context (chars) | ~tokens | contracts used |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for p in FILES:
    for name, (stmt, proof) in theorems(p).items():
        tag, cnt = "untagged", {"layout": 0, "algo": 0, "untagged": 0}
        for line in proof.split("\n"):
            if "[layout]" in line: tag = "layout"
            if "[algo]" in line: tag = "algo"
            if line.strip() and not line.strip().startswith("--"): cnt[tag] += 1
        hyps = re.findall(r"\((\S+?) : ", stmt)
        hl = sum(h in LAYOUT for h in hyps); hs = sum(h in STATE for h in hyps)
        ha = sum(h in ARITH for h in hyps)
        used = sorted({u for u in re.findall(r"\b([a-zA-Z_.]+_spec|sum_\w+|sq_\w+|tail_\w+|cd_\w+|over_spec|sel_spec)\b", proof)
                       if u in stmts and u != name})
        ctx = sum(len(stmts[u]) for u in used)
        total = sum(cnt.values())
        if total >= 4:
            body = "\n".join(l.strip() for l in proof.split("\n")
                              if l.strip() and not l.strip().startswith("--"))
            pc = len(body); lc = layout_chars(body)
            print(f"| `{name}` | {total} | {cnt['layout']} | {cnt['algo']} | {cnt['untagged']} | {pc} | {lc} ({100*lc//max(pc,1)}%) | {body.count('omega')} | {hl} | {hs} | {ha} | {ctx} | {ctx//4} | {len(used)} |")

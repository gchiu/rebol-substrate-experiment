"""GL-FV2 Phase 4 pilot: score replies against the frozen items (no human judgement).

Usage: python3 score.py LEAN_DIR ITEMS_JSON RESULTS_JSONL > scored.jsonl
       python3 score.py LEAN_DIR ITEMS_JSON RESULTS_JSONL --summary

Each results line: {"pid", "item", "cond", "model", "rep", "reply", "usage": {...},
                    "elapsed_s", "billed_usd", "notional_usd"}
Rules (fixed before any run):
  - Only the LAST line starting with "ANSWER:" counts; none, or unparseable -> wrong.
  - Reasoning: the answer must be one integer (commas, spaces and underscores inside it are
    ignored) equal to the expected value.
  - Generation: the answer must be a sequence of "CALL <name>" separated by ';', ',' or
    whitespace; every name must be in the item's vocabulary; at most max_calls CALLs; the word
    (CALLs then EXIT) is assembled and run on s1model for each test input x and must HALT
    with x+N on top, SP and RP unchanged. Any fault, wrong value or bad syntax -> wrong.
"""
import sys, os, re, json, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s1asm as A

def last_answer(reply):
    lines = [l.strip() for l in (reply or "").split("\n") if l.strip().upper().startswith("ANSWER:")]
    return lines[-1].split(":", 1)[1].strip() if lines else None

def parse_int(s):
    t = re.sub(r"[,_\s]", "", s.strip().strip("`*."))
    return int(t) if re.fullmatch(r"[-+]?\d+", t) else None

def parse_calls(s):
    toks = [t for t in re.split(r"[;,\s]+", s.strip().strip("`*.")) if t]
    if not toks or len(toks) % 2:
        return None
    out = []
    for i in range(0, len(toks), 2):
        if toks[i].upper() != "CALL":
            return None
        out.append(toks[i + 1])
    return out

class Scorer:
    def __init__(self, lean, items_path):
        d = json.load(open(items_path))
        self.items = {it["id"]: it for it in d["items"]}
        self.model = os.path.join(lean, ".lake/build/bin/s1model")
        names = d["names"]
        lay = d["layout"]
        self.lib, self.addr = [], {}
        for k in (1, 2, 4):
            dmax = max(int(key.strip("()").split(",")[1]) for key in names
                       if key.startswith(f"({k},"))
            code, _, _ = A.family(k, dmax, int(lay["base"][str(k)]))
            for dd, (a, cells) in code.items():
                self.lib.append((a, cells))
                self.addr[names[f"({k}, {dd})"]] = a
        self.cand, self.main = lay["cand"], lay["main"]

    def score(self, item_id, reply):
        it = self.items[item_id]
        ans = last_answer(reply)
        if ans is None:
            return False, "no ANSWER line"
        if it["type"] == "reasoning":
            v = parse_int(ans)
            if v is None:
                return False, f"not an integer: {ans[:60]}"
            return v == it["answer"], f"got {v}"
        calls = parse_calls(ans)
        if calls is None:
            return False, f"bad syntax: {ans[:80]}"
        if len(calls) > it["max_calls"]:
            return False, f"{len(calls)} CALLs > {it['max_calls']}"
        if any(c not in it["vocab"] for c in calls):
            return False, f"name outside vocabulary: {calls}"
        tgt = [self.addr[c] for c in calls]
        imgs = [A.image(f"x{i}", self.main, self.lib + [(self.cand, A.candidate(self.cand, tgt)),
                        (self.main, A.call(self.main, self.cand) + A.HALT)],
                        {1: A.SP0, 2: A.RP0, A.SP0: x}) for i, x in enumerate(it["test_inputs"])]
        r = A.run_model(imgs, self.model)
        for i, x in enumerate(it["test_inputs"]):
            st, _, mem = r[f"x{i}"]
            if st != "halt":
                return False, f"x={x}: {st}"
            if mem.get(A.SP0, 0) != x + it["N"] or mem.get(1) != A.SP0 or mem.get(2) != A.RP0:
                return False, f"x={x}: top {mem.get(A.SP0, 0)}, SP {mem.get(1)}, RP {mem.get(2)}"
        return True, f"accepted {calls}"

def summary(rows):
    """Per model x task type x condition: correctness, tokens, elapsed, cost per correct."""
    out = {}
    for r in rows:
        key = (r["model"], r["type"], r["cond"])
        out.setdefault(key, []).append(r)
    lines = ["| model | task type | cond | correct / n | median input tok | median output tok | "
             "median elapsed s | billed USD | notional USD | billed per correct | notional per correct |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for key in sorted(out):
        rs = out[key]
        ok = sum(r["correct"] for r in rs)
        ti = statistics.median(sum(r["usage"].get(k, 0) or 0 for k in ("input_tokens",
                               "cache_read_input_tokens", "cache_creation_input_tokens")) for r in rs)
        to = statistics.median(r["usage"].get("output_tokens", 0) for r in rs)
        el = statistics.median(r["elapsed_s"] for r in rs)
        b = sum(r.get("billed_usd", 0.0) for r in rs)
        n_ = sum(r.get("notional_usd", 0.0) for r in rs)
        per = lambda c: f"{c / ok:.4f}" if ok else "n/a"
        lines.append(f"| {key[0]} | {key[1]} | {key[2]} | {ok} / {len(rs)} | {ti:.0f} | {to:.0f} | "
                     f"{el:.1f} | {b:.4f} | {n_:.4f} | {per(b)} | {per(n_)} |")
    return "\n".join(lines)

if __name__ == "__main__":
    lean, items, results = sys.argv[1:4]
    sc = Scorer(lean, items)
    rows = []
    for line in open(results):
        r = json.loads(line)
        if "pid" not in r:                      # balance records and other metadata
            continue
        ok, why = sc.score(r["item"], r.get("reply", ""))
        r.update({"correct": ok, "why": why, "type": sc.items[r["item"]]["type"]})
        rows.append(r)
    if "--summary" in sys.argv:
        print(summary(rows))
    else:
        for r in rows:
            print(json.dumps({k: r[k] for k in ("pid", "model", "rep", "correct", "why")}))

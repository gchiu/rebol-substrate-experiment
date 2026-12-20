#!/usr/bin/env python3
"""Compare model results with C results (R blocks). Usage:
  compare.py MODEL_RES C_RES [--select-out FILE IMG]
Prints a category table. With --select-out, writes the P blocks of IMG whose
model status is C-defined (halt/badop) to FILE, for the C run."""
import sys, collections

def blocks(path):
    out, cur = {}, None
    for line in open(path):
        line = line.rstrip("\n")
        if line.startswith("R "):
            _, pid, status, steps = line.split(" ")
            cur = {"status": status, "steps": steps, "O": "", "X": "", "mem": []}
            out[pid] = cur
        elif line.startswith("O ") or line == "O":
            cur["O"] = line[2:]
        elif line.startswith("X ") or line == "X":
            cur["X"] = line[2:]
        elif line == "E":
            cur = None
        elif cur is not None:
            cur["mem"].append(line)
    return out

def img_blocks(path):
    out, cur, pid = {}, [], None
    for line in open(path):
        if line.startswith("P "):
            pid = line.split()[1]; cur = [line]
        else:
            cur.append(line)
            if line.strip() == "E":
                out[pid] = "".join(cur)
    return out

def main():
    model = blocks(sys.argv[1])
    if len(sys.argv) > 3 and sys.argv[2] == "--select-out":
        imgs = img_blocks(sys.argv[4])
        n = 0
        with open(sys.argv[3], "w") as f:
            for pid, m in model.items():
                if m["status"] in ("halt", "badop"):
                    f.write(imgs[pid]); n += 1
        cats = collections.Counter(m["status"] for m in model.values())
        for k, v in sorted(cats.items()): print(f"model {k:22} {v}")
        print(f"selected for C: {n}")
        return
    cres = blocks(sys.argv[2])
    cats = collections.Counter()
    bad = []
    for pid, c in cres.items():
        m = model.get(pid)
        if m is None:
            cats["missing in model"] += 1; bad.append(pid); continue
        if m["status"] in ("halt", "badop"):
            same = (m["status"], m["O"], m["X"], m["mem"]) == (c["status"], c["O"], c["X"], c["mem"])
            key = f"agree ({m['status']})" if same else f"DISAGREE (model {m['status']}, C {c['status']})"
            cats[key] += 1
            if not same: bad.append(pid)
        else:
            cats[f"model {m['status']}; C {c['status']}"] += 1
    for k, v in sorted(cats.items()): print(f"{k:45} {v}")
    if bad: print("first disagreements:", " ".join(bad[:10]))
    sys.exit(1 if any(k.startswith("DISAGREE") or k.startswith("missing") for k in cats) else 0)

if __name__ == "__main__":
    main()

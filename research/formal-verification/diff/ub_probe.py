#!/usr/bin/env python3
"""For programs the MODEL classifies as faulting, run the sanitizer build of
the frozen C (one process per program) and record what actually happens.
Evidence about the model's UB classification; not a proof.
Usage: ub_probe.py MODEL_RES IMG SAN_BINARY PER_KIND"""
import collections, os, subprocess, sys, tempfile

def model_status(path):
    st = {}
    for line in open(path):
        if line.startswith("R "):
            _, pid, status, _ = line.split()
            st[pid] = status
    return st

def images(path):
    out, cur, pid = {}, [], None
    for line in open(path):
        if line.startswith("P "):
            pid = line.split()[1]; cur = [line]
        else:
            cur.append(line)
            if line.strip() == "E": out[pid] = "".join(cur)
    return out

def classify(proc, logdir):
    err = proc.stderr + "".join(open(os.path.join(logdir, f)).read() for f in os.listdir(logdir))
    if "runtime error:" in err:
        what = err.split("runtime error:", 1)[1].strip().split("\n")[0]
        for key in ("signed integer overflow", "division by zero", "out of bounds", "negation of",
                    "not representable"):
            if key in what: return "UBSan: " + key
        return "UBSan: other"
    if "AddressSanitizer" in err:
        for key in ("global-buffer-overflow", "SEGV", "unknown-crash", "stack-buffer-overflow"):
            if key in err: return "ASan: " + key
        return "ASan: other"
    if proc.returncode < 0: return f"signal {-proc.returncode}"
    if proc.returncode != 0: return f"exit {proc.returncode}"
    return "no report (ran to completion)"

def main():
    st, imgs, san, per = model_status(sys.argv[1]), images(sys.argv[2]), sys.argv[3], int(sys.argv[4])
    by_kind = collections.defaultdict(list)
    for pid, s in st.items():
        if s.startswith("fault:"): by_kind[s].append(pid)
    table = collections.Counter()
    for kind, pids in sorted(by_kind.items()):
        for pid in pids[:per]:
            with tempfile.TemporaryDirectory() as logdir:
                log = os.path.join(logdir, "san")
                env = dict(os.environ, S1_RES="/dev/null", S1_IMG="/dev/null",
                           ASAN_OPTIONS=f"detect_leaks=0:log_path={log}",
                           UBSAN_OPTIONS=f"print_stacktrace=0:log_path={log}")
                try:
                    p = subprocess.run([san], input=imgs[pid], capture_output=True, text=True,
                                       errors="replace", env=env, timeout=20)
                    table[(kind, classify(p, logdir))] += 1
                except subprocess.TimeoutExpired:
                    # C continues after an unknown host id; such a program may never halt
                    table[(kind, "timeout (C still running after 20 s)")] += 1
    for (kind, what), n in sorted(table.items()):
        print(f"{kind:20} {what:45} {n}")

if __name__ == "__main__":
    main()

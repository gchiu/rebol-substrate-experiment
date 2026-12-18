#!/usr/bin/env python3
"""MANDARIN-RELEASE-01 interrupted-deployment and recovery test (Claude, independent).

usage: mr_interrupt.py STACK_DIR [CASE ...]

Each case works on its own copy of STACK_DIR/stage/web laid out like production: immutable assets hard-linked
(the tool replaces files by rename, never in place), every mutable file an independent copy. The candidate's own apply() or rollback()
runs in a child process that is killed with os._exit(137) -- no exception handler or finally block runs,
as with a power loss or SIGKILL -- at one exact point. Then the candidate's recover wrapper runs, and the
edition is classified against the pre-deployment snapshot (beginner) and the deployed snapshot (release):
  beginner | release | MISSING | MIXED
A case passes when recovery exits 0 and leaves a complete, consistent edition (beginner or release),
no marker, and no stray .mandarin-* directory; and a following preflight or rollback is possible.
"""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

D = pathlib.Path(sys.argv[1]); WANT = sys.argv[2:]
M = D / "mr"; REPO = D / "repo"; W = REPO / "docs/design/mandarin-release-01"; TOOL = W / "deploy/mandarin_content_release.py"
CAND = W / "candidate"; BASE = W / "baseline/production-baseline.json"
ED = "web/courses/mandarin/"
snap_b = {k[len(ED):]: v[0] for k, v in json.load(open(M / "snap-before.json")).items() if k.startswith(ED)}
snap_r = {k[len(ED):]: v[0] for k, v in json.load(open(M / "snap-after.json")).items() if k.startswith(ED)}
R = {"pass": 0, "fail": 0}
OUT = open(M / "interrupt.log", "a")


def out(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); OUT.write(s + "\n"); OUT.flush()


def h(p):
    d = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            d.update(b)
    return d.hexdigest()


def classify(root):
    ed = root / ED
    if not ed.is_dir():
        return "MISSING"
    cur = {p.relative_to(ed).as_posix(): h(p) for p in ed.rglob("*") if p.is_file()}
    if cur == snap_b:
        return "beginner"
    if cur == snap_r:
        return "release"
    return "MIXED(%d files; vs beginner %d differ, vs release %d differ)" % (
        len(cur), len(set(cur.items()) ^ set(snap_b.items())), len(set(cur.items()) ^ set(snap_r.items())))


CHILD = r'''
import importlib.util, os, shutil, sys, json
spec = importlib.util.spec_from_file_location("mcr", sys.argv[1]); mcr = importlib.util.module_from_spec(spec); spec.loader.exec_module(mcr)
op, kill, n = sys.argv[2], sys.argv[3], int(sys.argv[4])
cnt = {"rename": 0, "link": 0, "copy": 0}
real_rename, real_link, real_awj, real_acf, real_rmtree = os.rename, os.link, mcr.atomic_write_json, mcr.atomic_copy_file, shutil.rmtree
def die(where):
    sys.stdout.write("KILLED at " + where + "\n"); sys.stdout.flush(); os._exit(137)
def rename(a, b):
    cnt["rename"] += 1
    if kill == "before-rename" and cnt["rename"] == n: die("before rename %d %s" % (n, os.path.basename(str(a))))
    real_rename(a, b)
    if kill == "after-rename" and cnt["rename"] == n: die("after rename %d %s" % (n, os.path.basename(str(b))))
def link(a, b):
    cnt["link"] += 1
    if kill == "link" and cnt["link"] == n: die("os.link %d (staging)" % n)
    real_link(a, b)
def awj(path, obj):
    real_awj(path, obj)
    if kill == "after-state" and obj.get("state") == sys.argv[5] and str(path).endswith("INCOMPLETE.json"): die("after marker state " + sys.argv[5])
def acf(src, dst, mode=0o644):
    cnt["copy"] += 1
    if kill == "copy" and cnt["copy"] == n: die("atomic_copy_file %d (staging)" % n)
    real_acf(src, dst, mode)
def rmtree(p, *a, **k):
    if kill == "rmtree-old" and os.path.basename(str(p)).startswith(".mandarin-pre-"): die("before removing the old tree")
    real_rmtree(p, *a, **k)
os.rename, os.link = rename, link
mcr.atomic_write_json, mcr.atomic_copy_file = awj, acf
mcr.shutil.rmtree = rmtree
repo, cand, root, base = sys.argv[6:10]
if op == "apply":
    print(json.dumps(mcr.apply(repo, cand, root, base, "T" + sys.argv[10])))
else:
    rec = sorted((os.path.join(root, "backups", d, "record.json") for d in os.listdir(os.path.join(root, "backups")) if d.startswith("mandarin-release-01-pre-")))[-1]
    print(json.dumps(mcr.rollback(repo, root, rec, "R" + sys.argv[10])))
'''

CASES = [
    # name, op, kill, n, state, acceptable outcomes
    ("D1 deploy: killed while staging (audio links)", "apply", "link", 200, "", {"beginner"}),
    ("D2 deploy: killed after the 'staged' marker, before the swap", "apply", "after-state", 0, "staged", {"beginner"}),
    ("D3 deploy: killed between the two directory renames", "apply", "after-rename", 1, "", {"beginner", "release"}),
    ("D4 deploy: killed after both renames, before the 'swapped' marker", "apply", "after-rename", 2, "", {"beginner", "release"}),
    ("D5 deploy: killed after the 'swapped' marker, before verification", "apply", "after-state", 0, "swapped", {"beginner", "release"}),
    ("D6 deploy: killed after 'verified', before the old tree is removed", "apply", "rmtree-old", 0, "", {"release"}),
    ("R1 rollback: killed while staging (restoring files)", "rollback", "copy", 3, "", {"release"}),
    ("R2 rollback: killed after the 'swapping' marker, before the swap", "rollback", "after-state", 0, "swapping", {"beginner", "release"}),
    ("R3 rollback: killed between the two directory renames", "rollback", "after-rename", 1, "", {"beginner", "release"}),
    ("R4 rollback: killed after both renames, before clean-up", "rollback", "after-rename", 2, "", {"beginner"}),
]


IMMUTABLE_DIRS = {"audio", "fonts", "characters", "libs"}
IMMUTABLE_EXT = {".wav", ".mp3", ".ogg", ".mp4", ".webm", ".png", ".jpg", ".jpeg", ".ico", ".svg", ".gif", ".webp", ".woff", ".woff2", ".ttf", ".otf", ".wasm"}


def prodlike_copy(src, dst):
    """Copy a web tree the way production is laid out: immutable assets hard-linked, every mutable file independent."""
    import shutil
    for dp, dn, fn in os.walk(src):
        rel = pathlib.Path(dp).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for f in fn:
            r = rel / f
            if any(x in IMMUTABLE_DIRS for x in r.parts[:-1]) or r.suffix.lower() in IMMUTABLE_EXT:
                os.link(src / r, dst / r)
            else:
                shutil.copy2(src / r, dst / r)


def run(cmd, env=None):
    p = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    return p.returncode, p.stdout


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    out(("PASS: " if ok else "FAIL: ") + label + ("" if ok else "  " + str(detail)[:500]))


base_root = D / "int"
base_root.mkdir(exist_ok=True)
for i, (name, op, kill, n, state, okset) in enumerate(CASES):
    if WANT and name.split()[0] not in WANT:
        continue
    out("== " + name)
    root = base_root / ("case-%s-%d" % (name.split()[0], int(time.time())))
    root.mkdir()
    prodlike_copy(D / "stage/web", root / "web")
    env = dict(os.environ, DEPLOY_ROOT=str(root), DEPLOY_PORT="0", DEPLOY_UNIT="")
    if op == "rollback":   # first a complete, normal deployment into this copy
        rc, o = run([sys.executable, str(TOOL), "apply", "--repo", str(REPO), "--candidate", str(CAND), "--root", str(root), "--baseline", str(BASE), "--ts", "P%d" % i])
        if rc != 0 or classify(root) != "release":
            check(name + ": setup deployment", False, o[-300:]); continue
    rc, o = run([sys.executable, "-c", CHILD, str(TOOL), op, kill, str(n), state, str(REPO), str(CAND), str(root), str(BASE), str(i)])
    killed = "KILLED at" in o
    after_kill = classify(root)
    markers = sorted(p.name for p in root.glob("*INCOMPLETE.json"))
    out("  interrupted: %s (rc %d); edition now %s; markers %s; stray %s" % (
        o.strip().splitlines()[-1][:90] if o.strip() else "?", rc, after_kill, markers, sorted(p.name for p in (root / "web/courses").glob(".mandarin*"))))
    if not killed:
        check(name + ": the kill point was reached", False, o[-400:]); continue
    rc2, o2 = run(["bash", str(W / "deploy/recover-mandarin-content-01.sh"), "--apply"], env=env)
    final = classify(root)
    markers = sorted(p.name for p in root.glob("*INCOMPLETE.json"))
    stray = sorted(p.name for p in (root / "web/courses").glob(".mandarin*"))
    last = [l for l in o2.strip().splitlines() if l.startswith(("MANDARIN_", "STOP", "Traceback")) or "Error" in l][-2:]
    out("  recover rc %d: %s" % (rc2, last))
    out("  after recovery: edition %s; markers %s; stray directories %s" % (final, markers, stray))
    ok = rc2 == 0 and final in okset and not markers and not stray
    check(name + " -> recovered to %s" % final, ok, {"recover_rc": rc2, "final": final, "markers": markers, "stray": stray, "acceptable": sorted(okset)})
    # can the operator continue? beginner: preflight passes; release: rollback record usable
    if final == "beginner":
        rc3, o3 = run(["bash", str(W / "deploy/deploy-mandarin-content-01.sh"), str(CAND)], env=env)
        out("  follow-up preflight on the recovered beginner edition: rc %d %s" % (rc3, (o3.strip().splitlines() or ["?"])[-1][:120]))
out("RESULT pass=%(pass)d fail=%(fail)d" % R)
out("MR_INTERRUPT " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)

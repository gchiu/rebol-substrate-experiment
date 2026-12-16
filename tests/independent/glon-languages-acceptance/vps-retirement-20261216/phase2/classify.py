#!/usr/bin/env python3
"""Classify every file of a retiring tree: git / retained-copy / dropped-throwaway / archive."""
import hashlib, json, os, subprocess, sys
target, out = sys.argv[1], sys.argv[2]
REPO = "/home/graham/repos/glon-acct-r"
S = "/var/tmp/glon-card-accounts-stage"
RETAINED = [S + "/web", S + "/web.pre-pilot11-20261215T212126Z", S + "/web.pre-pilot10-20261214T080718Z",
            S + "/web.pre-srs9-20261210T125312Z", "/var/tmp/glon-class-enrolment-01-preview",
            "/var/tmp/glon-fsi-mandarin-01-preview", "/var/tmp/glon-pilot12-fixtures"]
cache = {}
def sha(p):
    st = os.stat(p); k = (st.st_dev, st.st_ino)
    if k not in cache:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
        cache[k] = h.hexdigest()
    return cache[k], k
retained_sha, retained_ino = set(), set()
for r in RETAINED:
    for dp, dn, fn in os.walk(r):
        for n in fn:
            p = os.path.join(dp, n)
            if os.path.islink(p) or not os.path.isfile(p): continue
            h, k = sha(p); retained_sha.add(h); retained_ino.add(k)
files = []
for dp, dn, fn in os.walk(target):
    for n in fn:
        p = os.path.join(dp, n)
        if os.path.islink(p): files.append((p, None)); continue
        files.append((p, sha(p)))
paths = [p for p, s in files if s]
gh = subprocess.run(["git", "-C", REPO, "hash-object", "--no-filters", "--stdin-paths"], input="\n".join(paths) + "\n", capture_output=True, text=True, check=True).stdout.split()
chk = subprocess.run(["git", "-C", REPO, "cat-file", "--batch-check"], input="\n".join(gh) + "\n", capture_output=True, text=True, check=True).stdout.splitlines()
ingit = {p: ("missing" not in c) for p, c in zip(paths, chk)}
THROW = ("candidate.key", "private-candidate-teacher.txt", "private-teacher.txt", "caddy.pid", "backend.pid")
rows, keep, size = [], [], {"archive": 0, "retained-copy": 0, "git": 0, "dropped-throwaway": 0, "symlink": 0}
for p, s in sorted(files):
    rel = os.path.relpath(p, target)
    if s is None: cls, h = "symlink", "-"
    else:
        h, k = s
        base = os.path.basename(rel)
        if base in THROW or rel.startswith("caddy-data/data/caddy/") or base.endswith(".pid"): cls = "dropped-throwaway"
        elif k in retained_ino or h in retained_sha: cls = "retained-copy"
        elif ingit[p]: cls = "git"
        else: cls = "archive"; keep.append(rel)
    sz = os.lstat(p).st_size; size[cls] += sz
    rows.append("%s %d %s %s" % (h, sz, cls, rel))
open(out + ".manifest.txt", "w").write("\n".join(rows) + "\n")
open(out + ".keep.txt", "w").write("\n".join(keep) + ("\n" if keep else ""))
counts = {c: sum(1 for r in rows if r.split()[2] == c) for c in size}
print(json.dumps({"target": target, "files": len(rows), "counts": counts, "bytes": size}))

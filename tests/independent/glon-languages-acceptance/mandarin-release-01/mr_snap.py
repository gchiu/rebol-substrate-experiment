#!/usr/bin/env python3
"""MANDARIN-RELEASE-01 tree snapshot and comparison (Claude, independent).

usage: mr_snap.py snap ROOT OUT.json          every file under ROOT/web plus the app and database:
                                              sha256, size, inode, link count
       mr_snap.py compare BEFORE AFTER        what changed; exit 1 if anything outside web/courses/mandarin/
                                              changed, or if any pre-existing file outside the edition gained or
                                              lost a link other than through the edition's shared audio
"""
import hashlib
import json
import os
import pathlib
import sys

ED = "web/courses/mandarin/"


def h(p):
    d = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            d.update(b)
    return d.hexdigest()


def snap(root, out):
    root = pathlib.Path(root)
    files = {}
    for dp, dn, fn in os.walk(root / "web"):
        for n in fn:
            p = pathlib.Path(dp) / n
            st = p.lstat()
            files[p.relative_to(root).as_posix()] = [h(p), st.st_size, st.st_ino, st.st_nlink]
    for rel in ("app9457.glon", "private-card-accounts/accounts.db"):
        p = root / rel
        st = p.stat()
        files[rel] = [h(p), st.st_size, st.st_ino, st.st_nlink]
    json.dump(files, open(out, "w"))
    print("snapshot %s: %d files" % (out, len(files)))


def compare(bf, af):
    b, a = json.load(open(bf)), json.load(open(af))
    bad = 0
    changed = sorted(k for k in b if k in a and b[k][0] != a[k][0])
    added = sorted(set(a) - set(b))
    removed = sorted(set(b) - set(a))
    out_changed = [k for k in changed + added + removed if not k.startswith(ED)]
    inode_moved = [k for k in b if k in a and not k.startswith(ED) and b[k][2] != a[k][2]]
    print("changed %d, added %d, removed %d (all paths)" % (len(changed), len(added), len(removed)))
    print("inside the edition: changed %d, added %d, removed %d" % (
        sum(k.startswith(ED) for k in changed), sum(k.startswith(ED) for k in added), sum(k.startswith(ED) for k in removed)))
    if out_changed:
        bad += 1; print("OUTSIDE THE EDITION changed/added/removed:", out_changed[:20])
    if inode_moved:
        bad += 1; print("OUTSIDE THE EDITION inode replaced:", inode_moved[:20])
    # link-count changes outside the edition must be root audio files newly shared with the edition
    ed_inodes = {v[2] for k, v in a.items() if k.startswith(ED)}
    nl = [k for k in b if k in a and not k.startswith(ED) and b[k][3] != a[k][3]]
    unexplained = [k for k in nl if not (k.startswith("web/audio/") and a[k][2] in ed_inodes)]
    print("outside-edition files whose link count changed: %d (all root audio now shared with the edition: %s)" % (len(nl), not unexplained))
    if unexplained:
        bad += 1; print("UNEXPLAINED link-count changes:", unexplained[:20])
    print("SNAP_COMPARE " + ("OK" if not bad else "FAIL"))
    return 1 if bad else 0


if sys.argv[1] == "snap":
    snap(sys.argv[2], sys.argv[3])
else:
    sys.exit(compare(sys.argv[2], sys.argv[3]))

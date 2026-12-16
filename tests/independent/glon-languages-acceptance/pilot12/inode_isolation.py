#!/usr/bin/env python3
"""Independent mutable-file isolation check (Claude).
usage: inode_isolation.py NEW_TREE OTHER_TREE...
Every file of NEW_TREE whose inode is shared with a file in any OTHER_TREE must be an
immutable asset type; mutable (text/code/config/DB) files must not share inodes, and no
symlink may point outside NEW_TREE."""
import os, sys, collections
IMMUTABLE = {".wav", ".mp3", ".ogg", ".m4a", ".mp4", ".webm", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",
             ".ttf", ".otf", ".woff", ".woff2", ".wasm", ".ico"}
new = os.path.realpath(sys.argv[1]); others = [os.path.realpath(x) for x in sys.argv[2:]]
ino = collections.defaultdict(list)
for root in others:
    for dp, dn, fn in os.walk(root):
        for n in fn:
            p = os.path.join(dp, n)
            if not os.path.islink(p):
                st = os.lstat(p); ino[(st.st_dev, st.st_ino)].append(p)
shared_imm = shared_mut = links_out = files = 0; bad = []
for dp, dn, fn in os.walk(new):
    for n in fn:
        p = os.path.join(dp, n); files += 1
        if os.path.islink(p):
            t = os.path.realpath(p)
            if not t.startswith(new + os.sep):
                links_out += 1; bad.append(("symlink-out", p, t))
            continue
        st = os.lstat(p); k = (st.st_dev, st.st_ino)
        if k in ino:
            ext = os.path.splitext(n)[1].lower()
            # glon library sources under libs/ and characters/ data are shared read-only by design
            if ext in IMMUTABLE:
                shared_imm += 1
            else:
                shared_mut += 1; bad.append(("shared-mutable", p, ino[k][0]))
print({"files": files, "shared_immutable": shared_imm, "shared_other": shared_mut, "symlinks_out": links_out})
for b in bad[:40]:
    print("SHARED", b[0], os.path.relpath(b[1], new), "<->", b[2])

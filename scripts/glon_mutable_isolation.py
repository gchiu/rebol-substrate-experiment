#!/usr/bin/env python3
"""Enforce the Glon preview/deployment mutable-inode isolation rule.

Rule: share immutable assets only. Mutable application scripts, configuration
files and databases must have independent inodes (st_nlink == 1 and not shared
with another tree) before they are modified.

Usage:
  python3 scripts/glon_mutable_isolation.py check ROOT [--compare OTHER ...]
  python3 scripts/glon_mutable_isolation.py ensure ROOT [--compare OTHER ...]

Immutable assets are the shared binary/static asset trees/extensions:
audio/, fonts/, characters/, libs/ directories, and .wav/.mp3/.ogg/.mp4/.webm,
.png/.jpg/.jpeg/.ico/.svg/.gif/.webp, .woff/.woff2/.ttf/.otf and .wasm files.
Everything else (HTML/JS/CSS/JSON/webmanifest/glon/Caddyfile/config/databases
and unknown files) is treated as mutable unless it is a symlink to an
immutable asset. Mutable symlinks are therefore rejected.
"""
import argparse
import os
import pathlib
import shutil
import stat
import sys
import tempfile

IMMUTABLE_DIRS = {"audio", "fonts", "characters", "libs"}
IMMUTABLE_EXT = {
    ".wav", ".mp3", ".ogg", ".mp4", ".webm",
    ".png", ".jpg", ".jpeg", ".ico", ".svg", ".gif", ".webp",
    ".woff", ".woff2", ".ttf", ".otf", ".wasm",
}


def is_immutable(rel: pathlib.PurePosixPath) -> bool:
    if any(part in IMMUTABLE_DIRS for part in rel.parts[:-1]):
        return True
    return rel.suffix.lower() in IMMUTABLE_EXT


def walk_files(root: pathlib.Path):
    for base, dirs, files in os.walk(root, followlinks=False):
        # Do not descend into symlinked directories; treat them as entries.
        bpath = pathlib.Path(base)
        for d in list(dirs):
            dp = bpath / d
            if dp.is_symlink():
                yield dp, dp.relative_to(root), False
                dirs.remove(d)
        for f in files:
            p = bpath / f
            yield p, p.relative_to(root), True


def mutable_inode_set(root: pathlib.Path):
    out = {}
    if not root.exists():
        return out
    for p, rel, is_file in walk_files(root):
        pr = pathlib.PurePosixPath(*rel.parts)
        if is_immutable(pr):
            continue
        try:
            st = p.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISREG(st.st_mode):
            out[(st.st_dev, st.st_ino)] = str(root / rel)
    return out


def check(root: pathlib.Path, compares):
    root = root.resolve()
    problems = []
    mutable = 0
    immutable = 0
    shared_immutable = 0
    compare_inodes = {}
    for c in compares:
        compare_inodes.update(mutable_inode_set(c.resolve()))
    for p, rel, is_file in walk_files(root):
        pr = pathlib.PurePosixPath(*rel.parts)
        rels = str(rel)
        if is_immutable(pr):
            immutable += 1
            try:
                st = p.lstat()
                if stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
                    shared_immutable += 1
            except FileNotFoundError:
                pass
            continue
        mutable += 1
        try:
            st = p.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(st.st_mode):
            problems.append(f"mutable path is a symlink: {rels}")
            continue
        if not stat.S_ISREG(st.st_mode):
            problems.append(f"mutable path is not a regular file: {rels}")
            continue
        if st.st_nlink != 1:
            problems.append(f"mutable path has shared inode (nlink={st.st_nlink}): {rels}")
        key = (st.st_dev, st.st_ino)
        if key in compare_inodes:
            problems.append(f"mutable path shares inode with {compare_inodes[key]}: {rels}")
    return {"root": str(root), "mutable": mutable, "immutable": immutable,
            "sharedImmutable": shared_immutable, "problems": problems}


def atomic_independent_copy(p: pathlib.Path):
    st = p.stat()
    fd, tmp = tempfile.mkstemp(prefix=".isolate-", dir=str(p.parent))
    try:
        with os.fdopen(fd, "wb") as out, open(p, "rb") as src:
            shutil.copyfileobj(src, out)
        os.chmod(tmp, stat.S_IMODE(st.st_mode))
        try:
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
        except OSError:
            pass
        os.replace(tmp, p)
        return True
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def ensure(root: pathlib.Path, compares):
    root = root.resolve()
    changed = 0
    for p, rel, is_file in walk_files(root):
        pr = pathlib.PurePosixPath(*rel.parts)
        if is_immutable(pr):
            continue
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise SystemExit(f"STOP: mutable path is a symlink (cannot ensure safely): {rel}")
        if not stat.S_ISREG(st.st_mode):
            raise SystemExit(f"STOP: mutable path is not a regular file: {rel}")
        if st.st_nlink != 1:
            atomic_independent_copy(p)
            changed += 1
    result = check(root, compares)
    result["fixed"] = changed
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["check", "ensure"])
    ap.add_argument("root")
    ap.add_argument("--compare", action="append", default=[])
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    if not root.is_dir():
        print(f"STOP: not a directory: {root}", file=sys.stderr)
        return 2
    if args.command == "ensure":
        res = ensure(root, [pathlib.Path(c) for c in args.compare])
    else:
        res = check(root, [pathlib.Path(c) for c in args.compare])
    import json
    print(json.dumps(res, sort_keys=True))
    if res["problems"]:
        for problem in res["problems"]:
            print("FAIL:", problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

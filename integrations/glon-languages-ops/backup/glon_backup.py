#!/usr/bin/env python3
"""GL-LANG-OPS-JAN27 consistent backups of the Glon Languages classroom.

One run makes one backup set:

  <dest>/sets/<STAMP>/            local set (mode 0700), for fast on-server restore
      accounts.db                 SQLite online-backup snapshot of the live database
      files/<group>/...           recordings, review metadata and recovery config
      MANIFEST.json               sha256 + size of every file, database integrity and
                                  row counts, source paths, tool version
  <dest>/outbox/<STAMP>.tar.zst.cms       the set plus secrets, compressed and
                                          encrypted (CMS AuthEnvelopedData, AES-256-GCM)
                                          to the recipient certificate; only the holder
                                          of the matching private key can read it
  <dest>/outbox/<STAMP>.manifest.json     plaintext summary for the pull client:
                                          archive sha256/size, counts; no secrets
  <dest>/state/status.json        last success/failure, used by monitoring

Safety:
  * reads the live database through the backup API (WAL: no writer is blocked);
  * never writes outside <dest>; one run at a time (flock);
  * refuses to start unless free space >= estimated need + reserve;
  * retention removes only names it created (STAMP pattern) inside <dest>.

  glon_backup.py [--config FILE] [--dest DIR] [--no-encrypt] [--label TEXT]
Exit 0 on success; 1 on any failure (recorded in status.json).
"""
import argparse, datetime as dt, fcntl, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, tarfile, time

VERSION = "glon-backup 1.0 (GL-LANG-OPS-JAN27)"
HOME = os.path.expanduser("~")
DEFAULT = {
    "dest": f"{HOME}/glon-backups",
    "db": "/var/tmp/glon-card-accounts-stage/private-card-accounts/accounts.db",
    "recipient": f"{HOME}/.config/glon-ops/backup-recipient.pem",
    # group name -> list of paths (files or directories, copied recursively);
    # "glob:" expands a pattern; a leading "?" marks a path that may not exist yet
    "groups": {
        "seyip-recordings": [f"{HOME}/glon-seyip-recorder/data", f"{HOME}/glon-seyip-recorder/app/queue.json"],
        "cantonese-teacher-recordings": [
            "/var/tmp/glon-fsi-vocab-01-preview/pronunciation-review/recordings.json",
            "/var/tmp/glon-fsi-vocab-01-preview/pronunciation-review/drafts",
            "?/var/tmp/glon-fsi-vocab-01-preview/pronunciation-review/decisions.json",
            "/var/tmp/glon-fsi-vocab-01-preview/pronunciation-review/selection.json",
            "?/var/tmp/glon-fsi-vocab-01-preview/pronunciation-decisions.json",
            "/var/tmp/glon-fsi-vocab-01-preview/lexicon.json",
            "/var/tmp/glon-fsi-vocab-01-preview/audio/manifest.json",
            "glob:/var/tmp/glon-fsi-vocab-01-preview/audio/word-teacher-*.wav",
        ],
        "classroom-config": [
            "/var/tmp/glon-card-accounts-stage/app9457.glon",
            "/var/tmp/glon-card-accounts-stage/Caddyfile",
            "glob:/var/tmp/glon-card-accounts-stage/LAST-*",
            "glob:/var/tmp/glon-card-accounts-stage/RUNTIME-DEPLOY-*.json",
            "/var/tmp/glon-card-accounts-stage/web/version.js",
            "/var/tmp/glon-card-accounts-stage/web/deploy-meta.json",
            "/var/tmp/glon-card-accounts-stage/edge",
            f"{HOME}/.config/systemd/user",
            f"?{HOME}/.config/glon-ops/backup.json",
        ],
        "preview-config": [
            "/var/tmp/glon-fsi-vocab-01-preview/Caddyfile",
            "/var/tmp/glon-fsi-mandarin-01-preview/Caddyfile",
            f"{HOME}/glon-seyip-recorder/app",
        ],
    },
    # Copied only into the encrypted archive, never into the local plaintext set.
    "secrets": [
        f"{HOME}/glon-languages/private",
        f"{HOME}/.config/glon-languages",
        "/home/graham/repos/glon-acct-r/tests/https-g1/.cert",
    ],
    "retention": {"daily": 7, "weekly": 4, "outbox_days": 14},
    "reserve_bytes": 2 * 1024 ** 3,
}
STAMP_RE = re.compile(r"^\d{8}T\d{6}Z(-[a-z0-9-]{1,24})?$")
EXCLUDE = re.compile(r"(\.tmp$|~$|/__pycache__/|\.pyc$)")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def expand(paths):
    import glob
    out = []
    for p in paths:
        p = p.lstrip("?")
        if p.startswith("glob:"):
            out += sorted(glob.glob(p[5:]))
        elif os.path.exists(p):
            out.append(p)
    return out


def tree_size(paths):
    n = 0
    for p in expand(paths):
        if os.path.isdir(p):
            for dp, _, fn in os.walk(p):
                n += sum(os.path.getsize(os.path.join(dp, f)) for f in fn if os.path.isfile(os.path.join(dp, f)))
        elif os.path.isfile(p):
            n += os.path.getsize(p)
    return n


def copy_group(paths, dst_root):
    """Copy files/dirs under dst_root, keeping the absolute path below it. Returns missing paths."""
    missing = []
    for p in paths:
        hits = expand([p])
        if not hits and not p.startswith("?"):   # "?path": optional, may not exist yet
            missing.append(p)
        for src in hits:
            dst = os.path.join(dst_root, src.lstrip("/"))
            if os.path.isdir(src):
                shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True,
                                ignore=lambda d, names: [n for n in names if EXCLUDE.search(os.path.join(d, n))])
                record_symlinks(dst, src)
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
    return missing


def record_symlinks(dst, src):
    """Symlinks (e.g. systemd 'enabled' links) are listed in SYMLINKS.json beside
    the copy and not stored as links, so archives extract safely anywhere."""
    links = {}
    for dp, dn, fn in os.walk(dst):
        for n in dn + fn:
            p = os.path.join(dp, n)
            if os.path.islink(p):
                links[os.path.join(src, os.path.relpath(p, dst))] = os.readlink(p)
                os.unlink(p)          # our own copy in the work directory
    if links:
        json.dump(links, open(os.path.join(dst, "SYMLINKS.json"), "w"), indent=1)


def snapshot_db(src, dst):
    t = time.time()
    s = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=30)
    d = sqlite3.connect(dst)
    s.backup(d, pages=256, sleep=0.01)
    s.close()
    integrity = d.execute("PRAGMA integrity_check").fetchone()[0]
    tables = [r[0] for r in d.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    counts = {t_: d.execute(f'SELECT COUNT(*) FROM "{t_}"').fetchone()[0] for t_ in tables}
    extra = {}
    if "students" in tables:
        extra["students_by_status"] = dict(d.execute("SELECT status, COUNT(*) FROM students GROUP BY status").fetchall())
    if "student_lessons" in tables:
        extra["latest_progress_update"] = d.execute("SELECT MAX(updated_at) FROM student_lessons").fetchone()[0]
    d.close()
    return {"integrity": integrity, "tables": counts, **extra, "seconds": round(time.time() - t, 2)}


def manifest_of(root):
    files = {}
    for dp, _, fn in os.walk(root):
        for f in sorted(fn):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root)
            if rel == "MANIFEST.json" or os.path.islink(p):
                continue
            files[rel] = {"sha256": sha256(p), "bytes": os.path.getsize(p)}
    return files


def write_status(dest, **kw):
    path = os.path.join(dest, "state", "status.json")
    st = {}
    if os.path.exists(path):
        try:
            st = json.load(open(path))
        except Exception:  # noqa: BLE001
            st = {}
    st.update(kw)
    tmp = path + ".tmp"
    json.dump(st, open(tmp, "w"), indent=1)
    os.replace(tmp, path)


def prune(dest, retention, log):
    """Keep the newest `daily` sets, plus the newest set of each of the last `weekly` ISO weeks;
    outbox archives for `outbox_days`. Only STAMP-named entries are ever removed."""
    sets_dir = os.path.join(dest, "sets")
    names = sorted((n for n in os.listdir(sets_dir) if STAMP_RE.match(n)), reverse=True)
    keep = set(names[:retention["daily"]])
    weeks = {}
    for n in names:
        d = dt.datetime.strptime(n[:16], "%Y%m%dT%H%M%SZ")
        weeks.setdefault(d.isocalendar()[:2], n)
    keep |= set(sorted(weeks.values(), reverse=True)[:retention["weekly"]])
    for n in names:
        if n not in keep:
            shutil.rmtree(os.path.join(sets_dir, n))
            log(f"retention: removed set {n}")
    out = os.path.join(dest, "outbox")
    cutoff = time.time() - retention["outbox_days"] * 86400
    for n in os.listdir(out):
        stem = n.split(".", 1)[0]
        if STAMP_RE.match(stem) and (n.endswith(".tar.zst.cms") or n.endswith(".manifest.json")):
            if os.path.getmtime(os.path.join(out, n)) < cutoff:
                os.remove(os.path.join(out, n))
                log(f"retention: removed outbox {n}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--dest")
    ap.add_argument("--no-encrypt", action="store_true", help="local set only (no off-server archive)")
    ap.add_argument("--label", default="", help="short label appended to the stamp, e.g. pre-deploy")
    a = ap.parse_args()
    cfg = json.loads(json.dumps(DEFAULT))
    if a.config:
        user = json.load(open(a.config))
        for k, v in user.items():
            cfg[k] = v
    if a.dest:
        cfg["dest"] = a.dest
    dest = cfg["dest"]
    os.umask(0o077)
    for d in ("sets", "outbox", "state", "tmp"):
        os.makedirs(os.path.join(dest, d), exist_ok=True)
    os.chmod(dest, 0o700)
    logf = open(os.path.join(dest, "state", "backup.log"), "a")

    def log(msg):
        line = f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ} {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    lock = open(os.path.join(dest, "state", "backup.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("another backup is running; exiting")
        return 1
    label = re.sub(r"[^a-z0-9-]", "", a.label.lower())[:24]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + (f"-{label}" if label else "")
    t0 = time.time()
    try:
        # Disk guard: a set and an archive of roughly the same size, plus the reserve.
        need = 2 * (os.path.getsize(cfg["db"]) + sum(tree_size(v) for v in cfg["groups"].values()) + tree_size(cfg["secrets"]))
        free = shutil.disk_usage(dest).free
        if free < need + cfg["reserve_bytes"]:
            raise RuntimeError(f"disk guard: {free} bytes free, need {need} + reserve {cfg['reserve_bytes']}")
        work = os.path.join(dest, "tmp", stamp)
        os.makedirs(work)
        db_info = snapshot_db(cfg["db"], os.path.join(work, "accounts.db"))
        if db_info["integrity"] != "ok":
            raise RuntimeError(f"snapshot integrity_check: {db_info['integrity']}")
        log(f"{stamp}: database snapshot ok in {db_info['seconds']} s; tables {db_info['tables']}")
        missing = {}
        for g, paths in cfg["groups"].items():
            m = copy_group(paths, os.path.join(work, "files", g))
            if m:
                missing[g] = m
        files = manifest_of(work)
        man = {"stamp": stamp, "tool": VERSION, "host": os.uname().nodename, "created": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "database": {"source": cfg["db"], **db_info}, "groups": cfg["groups"], "missing": missing,
               "files": files, "file_count": len(files), "bytes": sum(f["bytes"] for f in files.values())}
        json.dump(man, open(os.path.join(work, "MANIFEST.json"), "w"), indent=1, ensure_ascii=False)
        final = os.path.join(dest, "sets", stamp)
        os.replace(work, final)
        log(f"{stamp}: local set {man['file_count']} files, {man['bytes']} bytes; missing {missing or 'none'}")
        archive = None
        if not a.no_encrypt:
            if not os.path.exists(cfg["recipient"]):
                raise RuntimeError(f"recipient certificate missing: {cfg['recipient']}")
            tar_path = os.path.join(dest, "tmp", stamp + ".tar")
            with tarfile.open(tar_path, "w") as tf:
                tf.add(final, arcname=stamp)
                for s in expand(cfg["secrets"]):
                    tf.add(s, arcname=f"{stamp}-secrets/" + s.lstrip("/"))
            subprocess.run(["zstd", "-q", "-19", "--rm", "-f", tar_path], check=True)
            zst = tar_path + ".zst"
            inner = sha256(zst)
            cms = os.path.join(dest, "outbox", stamp + ".tar.zst.cms")
            subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-gcm", "-outform", "DER",
                            "-in", zst, "-out", cms + ".part", cfg["recipient"]], check=True)
            os.remove(zst)
            os.replace(cms + ".part", cms)
            archive = {"name": os.path.basename(cms), "sha256": sha256(cms), "bytes": os.path.getsize(cms),
                       "inner_tar_zst_sha256": inner}
            pub = {"stamp": stamp, "tool": VERSION, "archive": archive, "database": db_info,
                   "file_count": man["file_count"], "bytes": man["bytes"], "missing": missing,
                   "set_manifest_sha256": sha256(os.path.join(final, "MANIFEST.json"))}
            json.dump(pub, open(os.path.join(dest, "outbox", stamp + ".manifest.json"), "w"), indent=1)
            log(f"{stamp}: encrypted archive {archive['bytes']} bytes sha256 {archive['sha256'][:16]}")
        prune(dest, cfg["retention"], log)
        secs = round(time.time() - t0, 1)
        write_status(dest, last_success=stamp, last_success_at=int(time.time()), last_seconds=secs,
                     last_db=db_info, last_archive=archive, last_error=None, missing=missing)
        log(f"{stamp}: done in {secs} s")
        return 0
    except Exception as e:  # noqa: BLE001 - every failure is recorded for monitoring
        write_status(dest, last_error=f"{stamp}: {e}", last_error_at=int(time.time()))
        log(f"{stamp}: FAILED: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

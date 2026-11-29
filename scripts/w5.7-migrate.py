#!/usr/bin/env python3
"""W5.7 Phase A — groups / membership / media / invitation schema migration.

This is a deployment-time migration tool.  It does not add group APIs or UI.
It is idempotent, transactional where SQLite supports it, and writes a
consistent backup before changing the database.  Existing users, passwords,
sessions, invitations, rate limits, messages and media are preserved.

Schema added (schema_version = w5.7a):

  meta(key, value)                       migration/schema metadata
  groups(id, slug, name, description, created_at, archived_at, created_by)
  group_members(group_id, user_id, role, joined_at, added_by)
  media_groups(media_id, group_id, created_at, added_by)
  auth_invites.group_id                  nullable; NULL means legacy/general
                                         until W5.8 assigns a group

Seed: the existing `general` group and a `member` row for every current user.
Images already on disk and image ids referenced by messages are mapped to
`general`.  Messages.ndjson and media files are never rewritten.

Administrator migration is explicit: pass both
  --admin-user NAME --approve-admin
to promote an existing active user.  Without both flags no role is changed.
"""

import argparse
import datetime as _dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import stat
import sys

SCHEMA_VERSION = "w5.7a"
GENERAL_SLUG = "general"
GENERAL_NAME = "general"
GENERAL_DESCRIPTION = "Default group"
GENERAL_CREATED = "2026-01-01T00:00:00+00:00"
MEDIA_RE = re.compile(r"^[0-9a-f]{32}$")


def log(*a):
    print(*a, flush=True)


def die(msg, code=2):
    print("FAIL:", msg, file=sys.stderr, flush=True)
    raise SystemExit(code)


def now_iso():
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def stamp():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d%H%M%S")


def table_exists(conn, name):
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def column_exists(conn, table, column):
    return any(row[1] == column for row in conn.execute("PRAGMA table_info(%s)" % table))


def meta_get(conn, key):
    if not table_exists(conn, "meta"):
        return None
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def meta_set(conn, key, value):
    conn.execute(
        "INSERT INTO meta(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)),
    )


def sqlite_ok(path):
    try:
        conn = sqlite3.connect(str(path))
        try:
            return conn.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        finally:
            conn.close()
    except sqlite3.Error:
        return False


def copy_owner(src, dst):
    """Preserve mode and, when root, ownership of the database we are protecting."""
    st = src.stat()
    os.chmod(dst, stat.S_IMODE(st.st_mode))
    if os.geteuid() == 0:
        try:
            os.chown(dst, st.st_uid, st.st_gid)
        except OSError:
            pass


def backup_db(db, dest):
    """Consistent SQLite backup (works with a live WAL, though stop the service)."""
    dest = pathlib.Path(dest)
    if dest.exists():
        die("backup already exists: %s" % dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    src = sqlite3.connect(str(db))
    dst = None
    try:
        dst = sqlite3.connect(str(tmp))
        src.backup(dst)
    finally:
        if dst is not None:
            dst.close()
        src.close()
    if not sqlite_ok(tmp):
        tmp.unlink(missing_ok=True)
        die("backup did not pass SQLite quick_check")
    os.replace(tmp, dest)
    copy_owner(db, dest)
    return dest


def default_backup(db):
    base = db.with_name(db.name + ".w5.7a-backup-" + stamp())
    if not base.exists():
        return base
    i = 1
    while True:
        p = base.with_name(base.name + "-%d" % i)
        if not p.exists():
            return p
        i += 1


def scan_media(media_dir, messages):
    ids = set()
    files = 0
    if media_dir.is_dir():
        for p in media_dir.iterdir():
            if p.is_file() and MEDIA_RE.match(p.name):
                ids.add(p.name)
                files += 1
    referenced = 0
    malformed = 0
    no_group = 0
    lines = 0
    if messages.is_file():
        with messages.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                lines += 1
                try:
                    m = json.loads(line)
                except ValueError:
                    malformed += 1
                    continue
                if not isinstance(m, dict):
                    malformed += 1
                    continue
                if not m.get("group"):
                    no_group += 1
                img = m.get("image")
                if isinstance(img, dict) and isinstance(img.get("id"), str) and MEDIA_RE.match(img["id"]):
                    ids.add(img["id"])
                    referenced += 1
                prev = m.get("preview")
                if isinstance(prev, dict) and isinstance(prev.get("id"), str) and MEDIA_RE.match(prev["id"]):
                    ids.add(prev["id"])
                    referenced += 1
                if isinstance(prev, dict) and isinstance(prev.get("image"), str) and MEDIA_RE.match(prev["image"]):
                    ids.add(prev["image"])
                    referenced += 1
    return ids, {"media_files": files, "media_ids": len(ids), "messages_lines": lines,
                 "messages_no_group": no_group, "messages_malformed": malformed,
                 "referenced_media": referenced}


def validate_schema(conn):
    missing = []
    for t in ("meta", "groups", "group_members", "media_groups"):
        if not table_exists(conn, t):
            missing.append(t)
    if missing:
        die("schema version is %s but tables are missing: %s" % (SCHEMA_VERSION, ", ".join(missing)))
    if not column_exists(conn, "groups", "slug"):
        die("groups.slug missing")
    if table_exists(conn, "auth_invites") and not column_exists(conn, "auth_invites", "group_id"):
        die("auth_invites.group_id missing")


def bootstrap_admin(conn):
    """Promote the earliest active user only when no administrator exists."""
    admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
    if admins:
        meta_set(conn, "admin_migration", "existing")
        log("administrator already established (%d admin); bootstrap is a no-op" % admins)
        return "existing"
    users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    active = conn.execute("SELECT COUNT(*) FROM users WHERE status='active'").fetchone()[0]
    row = conn.execute(
        "SELECT id,username,created_at FROM users WHERE status='active' "
        "ORDER BY id ASC LIMIT 1"
    ).fetchone()
    if row is None:
        die("no active user available for the bootstrap administrator")
    uid, username, created = row
    if users < 1 or active < 1:
        die("bootstrap verification failed: users=%d active=%d" % (users, active))
    conn.execute("UPDATE users SET role='admin' WHERE id=? AND role <> 'admin'", (uid,))
    meta_set(conn, "admin_migration", "bootstrap")
    meta_set(conn, "admin_user", username)
    meta_set(conn, "admin_bootstrapped_at", now_iso())
    meta_set(conn, "admin_bootstrap_user_id", uid)
    log("bootstrap administrator: %s (id %d, earliest active; users=%d active=%d)"
        % (username, uid, users, active))
    return "bootstrap"


def apply_admin(conn, username, explicit):
    row = conn.execute(
        "SELECT id, role, status FROM users WHERE username=? COLLATE NOCASE", (username,)
    ).fetchone()
    if row is None:
        die("admin user not found: %s" % username)
    uid, role, status = row
    if status != "active":
        die("admin user is not active: %s" % username)
    if explicit:
        conn.execute("UPDATE users SET role='admin' WHERE id=?", (uid,))
        meta_set(conn, "admin_migration", "explicit")
        meta_set(conn, "admin_user", username)
        log("explicit admin migration: %s (id %d) -> admin" % (username, uid))
        return "explicit"
    admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
    state = "existing" if admins else "pending"
    meta_set(conn, "admin_migration", state)
    log("admin migration state: %s (no role changed)" % state)
    return state


def migrate(args):
    db = pathlib.Path(args.db) if args.db else pathlib.Path(args.io_root) / "users.db"
    media_dir = pathlib.Path(args.media_dir) if args.media_dir else pathlib.Path(args.io_root) / "media"
    messages = pathlib.Path(args.messages) if args.messages else pathlib.Path(args.io_root) / "messages.ndjson"
    if not db.is_file():
        die("database not found: %s" % db)
    if not sqlite_ok(db):
        die("not a healthy SQLite database: %s" % db)
    if args.bootstrap_admin:
        if args.admin_user:
            die("--bootstrap-admin and --admin-user are mutually exclusive")
        if not args.approve_admin:
            die("--bootstrap-admin requires --approve-admin")
    elif bool(args.admin_user) != bool(args.approve_admin):
        die("--admin-user and --approve-admin must be used together")

    conn = sqlite3.connect(str(db), isolation_level=None)
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        if not table_exists(conn, "users"):
            die("users table missing; start the pre-W5.7 app once to create the base schema")
        version = meta_get(conn, "schema_version")
        if version == SCHEMA_VERSION:
            validate_schema(conn)
            if args.bootstrap_admin:
                admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
                if admins:
                    log("already at %s; administrator exists (%d); bootstrap no-op"
                        % (SCHEMA_VERSION, admins))
                    return 0
                bak = backup_db(db, default_backup(db))
                log("backup before bootstrap: %s" % bak)
                conn.execute("BEGIN IMMEDIATE")
                try:
                    state = bootstrap_admin(conn)
                    conn.execute("COMMIT")
                except BaseException:
                    conn.execute("ROLLBACK")
                    raise
                log("bootstrap state: %s" % state)
                return 0
            if args.admin_user:
                bak = backup_db(db, default_backup(db))
                log("backup before admin migration: %s" % bak)
                conn.execute("BEGIN IMMEDIATE")
                try:
                    apply_admin(conn, args.admin_user, True)
                    conn.execute("COMMIT")
                except Exception:
                    conn.execute("ROLLBACK")
                    raise
            else:
                admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
                log("already at %s; no changes (admins=%d)" % (SCHEMA_VERSION, admins))
            return 0
        if version not in (None, ""):
            die("unknown existing schema_version: %r" % version)
        if table_exists(conn, "groups"):
            die("groups table exists without a schema_version; refusing a partial/unknown migration")

        media_ids, stats = scan_media(media_dir, messages)
        mhash = hashlib.sha256(messages.read_bytes()).hexdigest() if messages.is_file() else ""
        backup = pathlib.Path(args.backup) if args.backup else default_backup(db)
        backup = backup_db(db, backup)
        log("backup: %s" % backup)

        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS groups("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "slug TEXT NOT NULL UNIQUE COLLATE NOCASE,"
                "name TEXT NOT NULL,"
                "description TEXT NOT NULL DEFAULT '',"
                "created_at TEXT NOT NULL,"
                "archived_at TEXT,"
                "created_by INTEGER,"
                "FOREIGN KEY(created_by) REFERENCES users(id))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS group_members("
                "group_id INTEGER NOT NULL,"
                "user_id INTEGER NOT NULL,"
                "role TEXT NOT NULL DEFAULT 'member',"
                "joined_at TEXT NOT NULL,"
                "added_by INTEGER,"
                "PRIMARY KEY(group_id,user_id),"
                "FOREIGN KEY(group_id) REFERENCES groups(id),"
                "FOREIGN KEY(user_id) REFERENCES users(id))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS media_groups("
                "media_id TEXT PRIMARY KEY,"
                "group_id INTEGER NOT NULL,"
                "created_at TEXT NOT NULL,"
                "added_by INTEGER,"
                "FOREIGN KEY(group_id) REFERENCES groups(id))"
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_group_members_user ON group_members(user_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_group_members_group ON group_members(group_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_media_groups_group ON media_groups(group_id)")

            if table_exists(conn, "auth_invites") and not column_exists(conn, "auth_invites", "group_id"):
                conn.execute(
                    "ALTER TABLE auth_invites ADD COLUMN group_id INTEGER REFERENCES groups(id)"
                )
                invites_col = "added"
            elif table_exists(conn, "auth_invites"):
                invites_col = "present"
            else:
                invites_col = "absent"

            conn.execute(
                "INSERT INTO groups(slug,name,description,created_at,created_by) "
                "SELECT ?,?,?,?,NULL WHERE NOT EXISTS "
                "(SELECT 1 FROM groups WHERE slug=? COLLATE NOCASE)",
                (GENERAL_SLUG, GENERAL_NAME, GENERAL_DESCRIPTION, GENERAL_CREATED, GENERAL_SLUG),
            )
            gid = conn.execute(
                "SELECT id FROM groups WHERE slug=? COLLATE NOCASE", (GENERAL_SLUG,)
            ).fetchone()[0]
            conn.execute(
                "INSERT OR IGNORE INTO group_members(group_id,user_id,role,joined_at,added_by) "
                "SELECT ?,id,'member',created_at,NULL FROM users",
                (gid,),
            )
            mapped = 0
            for mid in sorted(media_ids):
                cur = conn.execute(
                    "INSERT OR IGNORE INTO media_groups(media_id,group_id,created_at,added_by) "
                    "VALUES(?,?,?,NULL)",
                    (mid, gid, now_iso()),
                )
                mapped += cur.rowcount if cur.rowcount > 0 else 0

            if args.bootstrap_admin:
                admin_state = bootstrap_admin(conn)
            elif args.admin_user:
                admin_state = apply_admin(conn, args.admin_user, True)
            else:
                admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
                admin_state = "existing" if admins else "pending"
                meta_set(conn, "admin_migration", admin_state)

            meta_set(conn, "schema_version", SCHEMA_VERSION)
            meta_set(conn, "migrated_at", now_iso())
            meta_set(conn, "general_group_id", gid)
            meta_set(conn, "invites_group_column", invites_col)
            meta_set(conn, "media_mapped", mapped)
            meta_set(conn, "messages_sha256", mhash)
            for k, v in stats.items():
                meta_set(conn, k, v)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        members = conn.execute("SELECT COUNT(*) FROM group_members").fetchone()[0]
        media = conn.execute("SELECT COUNT(*) FROM media_groups").fetchone()[0]
        admins = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
        log("migration %s complete" % SCHEMA_VERSION)
        log("  general group id=%d, users=%d members=%d media=%d admins=%d"
            % (gid, users, members, media, admins))
        log("  messages %s (%s lines, %s without group, %s malformed)"
            % (mhash[:16] if mhash else "absent", stats["messages_lines"],
               stats["messages_no_group"], stats["messages_malformed"]))
        log("  admin migration: %s" % admin_state)
        log("  rollback: %s --rollback %s" % (sys.argv[0], backup))
        return 0
    finally:
        conn.close()


def rollback(args):
    db = pathlib.Path(args.db) if args.db else pathlib.Path(args.io_root) / "users.db"
    if args.rollback in (None, ""):
        die("--rollback needs a backup path or an empty value for newest")
    if args.rollback == "__newest__":
        candidates = sorted(db.parent.glob(db.name + ".w5.7a-backup-*"))
        if not candidates:
            die("no w5.7a backup found beside %s" % db)
        backup = candidates[-1]
    else:
        backup = pathlib.Path(args.rollback)
    if not backup.is_file():
        die("backup not found: %s" % backup)
    if not sqlite_ok(backup):
        die("backup is not a healthy SQLite database: %s" % backup)
    if db.exists():
        safety = db.with_name(db.name + ".pre-rollback-" + stamp())
        backup_db(db, safety)
        log("safety copy of current database: %s" % safety)
    tmp = db.with_name(db.name + ".rollback-tmp")
    shutil.copy2(backup, tmp)
    os.replace(tmp, db)
    for suffix in ("-wal", "-shm"):
        p = db.with_name(db.name + suffix)
        if p.exists():
            p.unlink()
    if not sqlite_ok(db):
        die("restored database failed quick_check")
    log("rollback complete: %s restored from %s" % (db, backup))
    return 0


def check(args):
    db = pathlib.Path(args.db) if args.db else pathlib.Path(args.io_root) / "users.db"
    if not db.is_file():
        die("database not found: %s" % db)
    conn = sqlite3.connect(str(db))
    conn.execute("PRAGMA query_only=ON")
    try:
        version = meta_get(conn, "schema_version")
        log("db: %s" % db)
        log("schema_version: %s" % (version or "none"))
        for t in ("meta", "groups", "group_members", "media_groups"):
            log("  %-14s %s" % (t, "yes" if table_exists(conn, t) else "no"))
        if table_exists(conn, "auth_invites"):
            log("  auth_invites.group_id %s" % ("yes" if column_exists(conn, "auth_invites", "group_id") else "no"))
        if table_exists(conn, "groups"):
            rows = conn.execute("SELECT id,slug,name,archived_at FROM groups ORDER BY id").fetchall()
            log("groups: %r" % (rows,))
        if table_exists(conn, "group_members"):
            log("group_members: %d" % conn.execute("SELECT COUNT(*) FROM group_members").fetchone()[0])
        if table_exists(conn, "media_groups"):
            log("media_groups: %d" % conn.execute("SELECT COUNT(*) FROM media_groups").fetchone()[0])
        if table_exists(conn, "users"):
            n = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            a = conn.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]
            log("users: %d, admins: %d" % (n, a))
            if a == 0 and n:
                cand = conn.execute(
                    "SELECT id,username FROM users WHERE status='active' ORDER BY id ASC LIMIT 1"
                ).fetchone()
                log("bootstrap candidate: %r" % (cand,))
        if table_exists(conn, "meta"):
            for k, v in conn.execute("SELECT key,value FROM meta ORDER BY key"):
                log("  meta[%s] = %s" % (k, v))
        return 0 if version == SCHEMA_VERSION else 1
    finally:
        conn.close()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--io-root", default=".", help="directory containing users.db, media/ and messages.ndjson")
    p.add_argument("--db", help="users.db path (default: <io-root>/users.db)")
    p.add_argument("--media-dir", help="media directory (default: <io-root>/media)")
    p.add_argument("--messages", help="messages.ndjson path (default: <io-root>/messages.ndjson)")
    p.add_argument("--backup", help="backup path (default: beside users.db with .w5.7a-backup-<timestamp>)")
    p.add_argument("--admin-user", help="existing active user to promote, with --approve-admin")
    p.add_argument("--bootstrap-admin", action="store_true",
                   help="promote the earliest active user when no administrator exists (with --approve-admin)")
    p.add_argument("--approve-admin", action="store_true", help="explicit operator approval for the admin migration")
    p.add_argument("--rollback", nargs="?", const="__newest__", help="restore a backup (newest if no path)")
    p.add_argument("--check", action="store_true", help="report schema/data state without changing anything")
    args = p.parse_args(argv)

    if args.rollback is not None:
        if args.admin_user or args.approve_admin or args.bootstrap_admin:
            die("--rollback cannot be combined with admin migration flags")
        return rollback(args)
    if args.check:
        return check(args)
    if args.bootstrap_admin:
        if args.admin_user:
            die("--bootstrap-admin and --admin-user are mutually exclusive")
        if not args.approve_admin:
            die("--bootstrap-admin requires --approve-admin")
    elif bool(args.admin_user) != bool(args.approve_admin):
        die("--admin-user and --approve-admin must be used together")
    return migrate(args)


if __name__ == "__main__":
    sys.exit(main())

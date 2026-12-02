#!/usr/bin/env python3
"""W5.7 Phase E — migrate messages.ndjson into the SQLite message store.

The NDJSON file is never modified.  The migration is repeatable: it backs up
users.db, recreates the messages table inside one transaction, validates IDs,
counts and the source checksum, and writes a marker used by the application to
skip the legacy startup scan.

  scripts/w5.7e-messages.py --io-root DIR
  scripts/w5.7e-messages.py --io-root DIR --check
  scripts/w5.7e-messages.py --io-root DIR --rollback [BACKUP]
"""

import argparse
import hashlib
import json
import pathlib
import shutil
import sqlite3
import sys
import time

MARKER = "messages.sqlite"  # legacy Phase E marker; Phase F uses meta


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--io-root", default=".")
    ap.add_argument("--db")
    ap.add_argument("--messages")
    ap.add_argument("--backup")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--rollback", nargs="?", const="")
    args = ap.parse_args()

    io = pathlib.Path(args.io_root)
    db = pathlib.Path(args.db) if args.db else io / "users.db"
    msgs = pathlib.Path(args.messages) if args.messages else io / "messages.ndjson"
    if not db.is_file():
        fail(f"users.db not found: {db}")

    if args.rollback is not None:
        if args.rollback:
            backup = pathlib.Path(args.rollback)
        else:
            backups = sorted(db.parent.glob(db.name + ".w5.7e-backup-*"))
            if not backups:
                fail("no w5.7e backup found")
            # Rollback means "undo the migration".  A rerun backs up the
            # already-migrated database, so the newest backup may itself
            # contain the messages table.  The oldest backup is the only
            # snapshot guaranteed to predate migration; use it by default
            # and require an explicit path to restore any other backup.
            backup = backups[0]
        shutil.copy2(backup, db)
        marker = io / MARKER
        if marker.exists():
            marker.unlink()
        print(f"restored: {backup} -> {db}")
        return

    conn = sqlite3.connect(str(db))
    try:
        has_meta = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'").fetchone()
        if not has_meta:
            fail("Phase A schema missing (meta table); run w5.7-migrate.py first")

        if args.check:
            try:
                row = conn.execute(
                    "SELECT COUNT(*),COALESCE(MAX(id),0),COALESCE(SUM(LENGTH(line)),0) "
                    "FROM messages").fetchone()
                print(f"messages: rows={row[0]} max_id={row[1]} bytes={row[2]}")
            except sqlite3.Error as exc:
                print(f"messages: absent ({exc})")
            try:
                value = conn.execute(
                    "SELECT value FROM meta WHERE key='messages_migrated'").fetchone()
                print(f"meta[messages_migrated]: {value[0] if value else None}")
            except sqlite3.Error:
                print("meta: absent")
            print(f"legacy marker: {(io / MARKER).is_file()}")
            return

        if not msgs.is_file():
            raw_lines = []
            digest = hashlib.sha256()
        else:
            data = msgs.read_bytes()
            digest = hashlib.sha256(data)
            raw_lines = data.split(b"\n")
            if raw_lines and raw_lines[-1] == b"":
                raw_lines.pop()

        records = []
        seen = set()
        for n, raw in enumerate(raw_lines, 1):
            if not raw:
                continue
            try:
                text = raw.decode("utf-8")
                obj = json.loads(text)
            except (UnicodeDecodeError, ValueError):
                fail(f"malformed JSON at source line {n}")
            if not isinstance(obj, dict):
                fail(f"non-object record at source line {n}")
            mid = obj.get("id")
            if not isinstance(mid, int) or mid <= 0:
                fail(f"invalid id at source line {n}")
            if mid in seen:
                fail(f"duplicate id {mid} at source line {n}")
            seen.add(mid)
            if len(raw) > 7168:
                fail(f"record {mid} exceeds the 7168-byte store bound")
            group = obj.get("group")
            if not isinstance(group, str) or not group:
                group = "general"
            author = obj.get("author") if isinstance(obj.get("author"), str) else ""
            uid = obj.get("user_id") if isinstance(obj.get("user_id"), int) else 0
            created = obj.get("created_at") if isinstance(obj.get("created_at"), str) else ""
            body = obj.get("text") if isinstance(obj.get("text"), str) else ""
            image = obj.get("image")
            image_id = image.get("id") if isinstance(image, dict) and isinstance(image.get("id"), str) else None
            reply = obj.get("reply")
            reply_to = reply.get("id") if isinstance(reply, dict) and isinstance(reply.get("id"), int) else None
            records.append((mid, group, author, uid, created, body, image_id, reply_to, text))
        records.sort(key=lambda r: r[0])

        backup = pathlib.Path(args.backup) if args.backup else db.with_name(
            db.name + ".w5.7e-backup-" + time.strftime("%Y%m%d%H%M%S"))
        shutil.copy2(db, backup)
        print(f"backup: {backup}")

        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY,
            group_slug TEXT NOT NULL,
            author TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            text TEXT NOT NULL,
            image TEXT,
            reply_to INTEGER,
            line TEXT NOT NULL
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS messages_group_id ON messages(group_slug,id)")
        conn.execute("DELETE FROM messages")
        conn.executemany(
            "INSERT INTO messages(id,group_slug,author,user_id,created_at,text,image,reply_to,line) "
            "VALUES(?,?,?,?,?,?,?,?,?)", records)
        count = len(records)
        max_id = records[-1][0] if records else 0
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('messages_migrated','w5.7e')",)
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('messages_sqlite',?)",
                     (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),))
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('messages_count',?)", (str(count),))
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('messages_max_id',?)", (str(max_id),))
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('messages_sha256',?)", (digest.hexdigest(),))
        conn.commit()
        row = conn.execute("SELECT COUNT(*),COALESCE(MAX(id),0) FROM messages").fetchone()
        if row[0] != count or row[1] != max_id:
            fail(f"verification mismatch: rows={row[0]} max={row[1]}")
        # Phase F state is in meta; remove the old external marker if present.
        if (io / MARKER).exists():
            (io / MARKER).unlink()
        print(f"migrated: {count} messages, max id {max_id}, sha256 {digest.hexdigest()}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

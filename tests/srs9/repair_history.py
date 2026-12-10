#!/usr/bin/env python3
"""Split oversized pre-SRS9 history rows into the SRS9 bounded rows.

This is an offline maintenance tool.  It never runs from the server and it
does not change any other row.  Splitting preserves every event; the original
oversized row is deleted only with --apply, after the new rows have been
verified to contain the same event count.

Usage:
    python3 repair_history.py DB [--student USER] [--apply] [--backup PATH]

Without --apply the tool only reports what it would do.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

PREFIX = "__srs_h_"
LIMIT = 14336
CHUNK_EVENTS = 40
CHUNK_BYTES = 7000


def fnv1a(text: str, seed: int) -> str:
    h = seed & 0xFFFFFFFF
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return f"{h:08x}"


def srs_hash(text: str) -> str:
    return fnv1a(text, 2166136261) + fnv1a(text, 3339675911)


def row_for(key_hash: str, event: dict, occurrence: int = 0) -> str:
    if event.get("id"):
        bucket = srs_hash(str(event["id"]))[:2]
        return f"{PREFIX}{key_hash}_legacy_{bucket}_{occurrence}"
    sig = json.dumps(event, separators=(",", ":"), ensure_ascii=False)
    return f"{PREFIX}{key_hash}_legacy_{srs_hash(sig)}_{occurrence}"


def split_row(state: dict) -> dict[str, dict]:
    events = state.get("history") or []
    groups: dict[str, list[dict]] = defaultdict(list)
    for event in events:
        key = str(event.get("itemKey") or "")
        groups[srs_hash(key)].append(event)
    out: dict[str, dict] = {}
    for key_hash, group in groups.items():
        # Id-less events keep one row per occurrence, matching cloud.js.
        idless = [e for e in group if not e.get("id")]
        seen: dict[str, int] = {}
        for event in idless:
            sig = json.dumps(event, separators=(",", ":"), ensure_ascii=False)
            seen[sig] = seen.get(sig, 0) + 1
            out[row_for(key_hash, event, seen[sig])] = {"items": {}, "history": [event]}
        # Events with ids are bucketed and chunked exactly as cloud.js does.
        buckets: dict[str, list[dict]] = defaultdict(list)
        for event in group:
            if event.get("id"):
                buckets[srs_hash(str(event["id"]))[:2]].append(event)
        for bucket, bucket_events in buckets.items():
            bucket_events.sort(key=lambda e: str(e.get("id")))
            chunk: list[dict] = []
            size = 0
            index = 0

            def flush() -> None:
                nonlocal chunk, size, index
                if not chunk:
                    return
                rid = f"{PREFIX}{key_hash}_legacy_{bucket}_{index}"
                out[rid] = {"items": {}, "history": chunk}
                index += 1
                chunk = []
                size = 0

            for event in bucket_events:
                n = len(json.dumps(event, separators=(",", ":"), ensure_ascii=False).encode()) + 1
                if chunk and (len(chunk) >= CHUNK_EVENTS or size + n > CHUNK_BYTES):
                    flush()
                chunk.append(event)
                size += n
            flush()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("db", type=Path)
    ap.add_argument("--student", default="")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--backup", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=LIMIT)
    args = ap.parse_args()

    if not args.db.exists():
        print(f"missing database {args.db}", file=sys.stderr)
        return 2
    if args.apply and not args.backup:
        print("--apply requires --backup", file=sys.stderr)
        return 2
    if args.backup:
        src = sqlite3.connect(args.db)
        dst = sqlite3.connect(args.backup)
        with dst:
            src.backup(dst)
        dst.close()
        src.close()
        print(f"backup {args.backup}")

    db = sqlite3.connect(args.db)
    where = "lesson_id LIKE '__srs_h_%' AND length(state_json) > ?"
    params: list[object] = [args.limit]
    if args.student:
        where += " AND student_id=(SELECT id FROM students WHERE username=?)"
        params.append(args.student)
    rows = db.execute(
        "SELECT student_id,course_id,lesson_id,state_json FROM student_lessons WHERE " + where,
        params,
    ).fetchall()
    print(f"oversized rows: {len(rows)}")
    total_events = 0
    for sid, course, lesson, state_json in rows:
        state = json.loads(state_json)
        events = state.get("history") or []
        total_events += len(events)
        new_rows = split_row(state)
        new_count = sum(len(s["history"]) for s in new_rows.values())
        print(json.dumps({
            "student": sid, "lesson": lesson, "bytes": len(state_json),
            "events": len(events), "new_rows": len(new_rows), "new_events": new_count,
            "preserved": new_count == len(events),
        }, ensure_ascii=False))
        if new_count != len(events):
            print("refusing to apply: event count changed", file=sys.stderr)
            return 3
        if args.apply:
            with db:
                for rid, new_state in new_rows.items():
                    db.execute(
                        "INSERT INTO student_lessons(student_id,course_id,lesson_id,started,completed,last_slide,version,state_json,updated_at) "
                        "VALUES (?,?,?,0,0,0,1,?,strftime('%s','now')) "
                        "ON CONFLICT(student_id,course_id,lesson_id) DO UPDATE SET "
                        "state_json=json_set(student_lessons.state_json,'$.history',"
                        "(SELECT json_group_array(json(value)) FROM (SELECT value FROM json_each(student_lessons.state_json,'$.history') "
                        "UNION SELECT value FROM json_each(excluded.state_json,'$.history')))),version=student_lessons.version+1",
                        (sid, course, rid, json.dumps(new_state, separators=(",", ":"), ensure_ascii=False)),
                    )
                db.execute(
                    "DELETE FROM student_lessons WHERE student_id=? AND course_id=? AND lesson_id=?",
                    (sid, course, lesson),
                )
    print(f"total events in oversized rows: {total_events}")
    if args.apply:
        print("applied")
    else:
        print("dry run (pass --apply with --backup to write)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

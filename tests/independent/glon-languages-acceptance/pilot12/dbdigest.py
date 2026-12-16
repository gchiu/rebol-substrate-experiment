#!/usr/bin/env python3
"""Per-table row count and SHA-256 digest of a SQLite DB (read-only). usage: dbdigest.py DB [TABLE...]"""
import hashlib, sqlite3, sys
c = sqlite3.connect("file:%s?mode=ro" % sys.argv[1], uri=True)
tables = sys.argv[2:] or [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
for t in tables:
    try:
        rows = c.execute('SELECT * FROM "%s" ORDER BY 1' % t).fetchall()
    except sqlite3.Error as e:
        print(t, "absent"); continue
    print(t, len(rows), hashlib.sha256(repr(rows).encode()).hexdigest()[:16])
print("triggers", [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' ORDER BY 1")])

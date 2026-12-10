"""Encoded size of every stored lesson row, as glon_sqlite.c encode_row would send it (read-only).
usage: GLA_DB=/path/accounts.db python3 row_sizes.py"""
import collections, os, sqlite3
c = sqlite3.connect("file:" + os.environ["GLA_DB"] + "?mode=ro", uri=True)
def enc(v):
    if v is None: return 1
    if isinstance(v, int): return 9
    if isinstance(v, float): return 5 + len("%.17g" % v)
    return 5 + len(v.encode() if isinstance(v, str) else v)
cols = [r[1] for r in c.execute("pragma table_info(student_lessons)")]
rows = c.execute("select u.username, u.status, u.created_at, l.* from student_lessons l join students u on u.id=l.student_id").fetchall()
big = []
for r in rows:
    user, status, created = r[0], r[1], r[2]
    vals = r[3:]
    full = 1 + sum(enc(v) for v in vals)
    st = len(vals[cols.index("state_json")].encode())
    if full > 7000: big.append((full, st, user, status, vals[cols.index("lesson_id")][:40]))
print("rows", len(rows), "students", c.execute("select count(*) from students").fetchone()[0])
print("encoded size if all columns selected: max", max(1 + sum(enc(v) for v in r[3:]) for r in rows))
for b in sorted(big, reverse=True)[:25]: print(" ", b)
print("rows over 16,384 (all columns):", sum(1 for b in big if b[0] > 16384), "| state_json over 16,378:", sum(1 for b in big if b[1] > 16378))

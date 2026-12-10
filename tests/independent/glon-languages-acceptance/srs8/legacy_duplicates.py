#!/usr/bin/env python3
"""P2 reproducer (analysis half): count history events stored more than once, by device row family.

usage: legacy_duplicates.py WORK USER [USER ...]

Run it on an account seeded by the unchanged baseline ../srs7/growth.py, which writes
pre-SRS8 event ids (ev-<uuid>), as earlier app versions did.  SRS8's srsRows treats
every id not starting with "ev-learner-" as this device's own, so each returning
device re-uploads that history under its own row id (__srs_h_<hash>_<device>_<n>).

Measured on SRS8 (20261210-srs8-06): 2,000 seeded reviews were stored as 3,799 events
(1,773 ids twice, one copy per device); 5,000 as 9,861 (4,857 twice).  The same runs
with SRS8-format ids (growth_s8ids.py) reconcile exactly.

Exit status 1 when any id is stored more than once.
"""
import collections, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import gl

work, users = sys.argv[1], sys.argv[2:]
acc = gl.accounts(work)
bad = 0
for u in users:
    s = gl.Student(u, acc[u]); s.login(); _, rows = s.sync()
    fam = collections.Counter(); where = collections.defaultdict(set)
    for r in rows:
        m = re.match(r"__srs_h_([0-9a-f]+)_(.*)$", r["lesson"])
        if not m:
            continue
        suffix = m.group(2)
        kind = "legacy-numeric-chunk" if suffix.isdigit() else "device:" + suffix.split("_")[0]
        for h in r["state"].get("history", []):
            fam[kind] += 1
            where[h.get("id")].add(kind)
    dup = {i: k for i, k in where.items() if i and len(k) > 1}
    total = sum(fam.values())
    print(f"{u}: {total} stored events, {len(where)} distinct ids, {len(dup)} ids in more than one device family")
    for k, n in fam.most_common():
        print(f"   {k:28} {n}")
    pairs = collections.Counter(tuple(sorted(k)) for k in dup.values())
    for p, n in pairs.most_common(4):
        print("   duplicated across", " + ".join(p), n)
    bad += bool(dup)
print("RESULT P2 REPRODUCED" if bad else "RESULT no cross-device duplicates")
sys.exit(1 if bad else 0)

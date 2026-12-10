#!/usr/bin/env python3
"""Scan the Caddy access log, all rotations, for secrets.

usage: logscan.py       (runs on the staging host; read-only)
Environment: GLA_ACCESS_LOG (glob of the access log and its rotations).
Exit status 1 if any session cookie, CSRF token, Authorization header, password,
salt or hash appears.
"""
import collections, glob, gzip, os, sys
pat = os.environ.get("GLA_ACCESS_LOG") or sys.exit("set GLA_ACCESS_LOG")
hits = collections.Counter(); n = 0
for f in sorted(glob.glob(pat)):
    op = gzip.open if f.endswith(".gz") else open
    for line in op(f, "rt", errors="replace"):
        n += 1; low = line.lower()
        for p in ("glsa_session=", "x-csrf-token", "authorization", "set-cookie", "password=", '"csrf"', '"salt"', '"hash"', "cookie"):
            if p in low:
                hits[p] += 1
print("access-log lines scanned:", n, "sensitive hits:", dict(hits))
sys.exit(1 if hits else 0)

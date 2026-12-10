#!/usr/bin/env python3
"""Look for given client-side request times in the Caddy JSON access log.

usage: hangs.py YYYY-MM-DD HH:MM:SS [HH:MM:SS ...]   (runs on the staging host; read-only)
Environment: GLA_ACCESS_LOG (glob of the Caddy access log and its rotations).

For each time, reports access-log entries that started within 1 s and lasted over
30 s.  "no matching access-log entry" means the request never reached Caddy's
HTTP layer (network path or TLS handshake), not an application stall.
"""
import datetime, glob, gzip, json, os, sys
pat = os.environ.get("GLA_ACCESS_LOG") or sys.exit("set GLA_ACCESS_LOG")
day = sys.argv[1]; targets = sys.argv[2:]
rows = []
for f in sorted(glob.glob(pat)):
    op = gzip.open if f.endswith(".gz") else open
    for l in op(f, "rt", errors="replace"):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        rows.append((d.get("ts", 0), d.get("duration", 0), d.get("status"), d.get("request", {}).get("uri", "")[:60]))
for tgt in targets:
    t0 = datetime.datetime.fromisoformat(f"{day}T{tgt}+00:00").timestamp()
    near = [r for r in rows if t0 - 1 <= r[0] <= t0 + 62 and r[1] > 30]
    print(tgt, "->", [(round(r[1], 1), r[2], r[3]) for r in near] or "no matching access-log entry")

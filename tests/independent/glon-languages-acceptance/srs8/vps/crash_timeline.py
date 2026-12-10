#!/usr/bin/env python3
"""Match every run in the glon server log to its systemd start and exit, and list the crashes.

usage: crash_timeline.py       (runs on the staging host; read-only)
Environment: GLA_UNIT (systemd --user unit), GLA_SERVER_LOG (the server's stdout/stderr log).

The server log has no timestamps; each "http: listening" line starts a run.  The
newest runs are aligned with the newest journal "Started" entries (the log may
reach back further than the journal).  A run is a crash when it logged
"** halted" (machine fail-stop) or "service drain failed".
"""
import os, re, subprocess, sys
unit = os.environ.get("GLA_UNIT") or sys.exit("set GLA_UNIT")
logf = os.environ.get("GLA_SERVER_LOG") or sys.exit("set GLA_SERVER_LOG")
j = subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "short-iso"],
                   capture_output=True, text=True).stdout.splitlines()
ev = []
for l in j:
    t = l[:19]
    if ": Started " in l:
        m = re.search(r"exec (\S+) .*?(\S+web\.glon) (\S+\.glon)", l)
        ev.append((t, "start", m.group(1) if m else "?"))
    elif "Main process exited" in l:
        ev.append((t, "exit " + l.split("Main process exited, ")[1].strip(), ""))
    elif ": Stopping " in l:
        ev.append((t, "stop", ""))
starts = [(i, e) for i, e in enumerate(ev) if e[1] == "start"]
runs, cur = [], None
for l in open(logf, errors="replace").read().splitlines():
    if "http: listening" in l:
        cur = []; runs.append(cur)
    elif cur is not None:
        cur.append(l)
runs = runs[len(runs) - len(starts):] if len(runs) > len(starts) else runs
starts = starts[len(starts) - len(runs):]
halts = drains = 0
print("start (UTC)          end (UTC)            how             halted  drain  rejected-field-bytes  binary")
for (i, (t, _, binary)), r in zip(starts, runs):
    end = next((e for e in ev[i + 1:] if e[1] != "start"), ("-", "running", ""))
    h = any("halted" in x for x in r); d = any("drain failed" in x for x in r)
    big = sorted({m.group(1) for x in r for m in [re.search(r"field \d+ is (\d+) bytes", x)] if m})
    halts += h; drains += d
    if h or d or end[1].startswith("exit"):
        print(f"{t}  {end[0]}  {end[1][:14]:14}  {str(h):6}  {str(d):5}  {','.join(big):20}  {binary}")
print(f"runs {len(runs)}; runs that halted {halts}; runs with a failed drain {drains}")

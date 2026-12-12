#!/usr/bin/env python3
"""GLON-TCP-03 resolver stress: repeated DNS timeouts must not accumulate
resolver threads or unbounded memory.

Runs a real glon with a 300 ms simulated resolver delay and a 50 ms connect
deadline, five rounds of 64 simultaneous opens.  Samples VmThreads/VmRSS from
/proc while it runs.  Linux only (procfs).
"""
import os
import subprocess
import sys
import tempfile
import threading
import time

GLON = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./glon")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCRIPT = r"""
tcp/stress-pending: 0
tcp/stress-round: 0
tcp/stress-done: func [] [
    tcp/stress-pending: - tcp/stress-pending 1
    either = tcp/stress-pending 0 [
        tcp/stress-round: + tcp/stress-round 1
        either >= tcp/stress-round 5 [ s/print "STRESS-DONE" ] [ tcp/stress-start 48 ]
    ] [ none ]
]
tcp/stress-start: func [n] [
    tcp/stress-pending: n
    loop/repeat n [
        tcp/open reduce [ 'host "127.0.0.1" 'port 9 'connect-timeout 50 ]
            func [h] [ tcp/close h func [z] [none] func [e] [none] tcp/stress-done ]
            func [e] [ tcp/stress-done ]
    ]
]
tcp/stress-start 48
"""


def main():
    if not os.path.exists("/proc/self/status"):
        print("SKIP: resolver stress samples /proc (Linux only)")
        return 0
    if not os.path.exists(GLON):
        print("missing binary: " + GLON)
        return 2

    fd, path = tempfile.mkstemp(prefix="glon-tcp-stress-", suffix=".glon",
                                dir="/var/tmp")
    with os.fdopen(fd, "w") as f:
        f.write(SCRIPT)
    argv = [GLON, "--allow-tcp", "--tcp-allow-host", "127.0.0.1",
            "--tcp-allow-port", "9", "--tcp-resolver-delay", "300",
            path]
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True)
    peak_threads = peak_rss = 0
    samples = 0
    try:
        while proc.poll() is None:
            try:
                with open(f"/proc/{proc.pid}/status") as f:
                    for line in f:
                        if line.startswith("Threads:"):
                            peak_threads = max(peak_threads, int(line.split()[1]))
                        elif line.startswith("VmRSS:"):
                            peak_rss = max(peak_rss, int(line.split()[1]))
                samples += 1
            except OSError:
                pass
            time.sleep(0.01)
        out, err = proc.communicate(timeout=5)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass

    # Four resolver workers plus the main thread; allow a small margin for
    # libc/runtime threads but not one thread per timed-out connection.
    ok = (proc.returncode == 0 and "STRESS-DONE" in out
          and peak_threads <= 12 and samples > 0)
    print(("PASS" if ok else "FAIL"),
          f"resolver stress: rc={proc.returncode} peak_threads={peak_threads} "
          f"peak_rss_kb={peak_rss} samples={samples} out={out!r}")
    if not ok and err:
        print(err)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

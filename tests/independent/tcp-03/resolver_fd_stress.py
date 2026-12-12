import os, subprocess, sys, tempfile, time
GLON, ROUNDS, DELAY = sys.argv[1], int(sys.argv[2]), sys.argv[3]
SCRIPT = r"""
tcp/stress-pending: 0
tcp/stress-round: 0
tcp/stress-errs: 0
tcp/stress-done: func [] [
    tcp/stress-pending: - tcp/stress-pending 1
    either = tcp/stress-pending 0 [
        tcp/stress-round: + tcp/stress-round 1
        either >= tcp/stress-round ROUNDS [ s/print s/+ "STRESS-DONE errs " s/from-int tcp/stress-errs ] [ tcp/stress-start 48 ]
    ] [ none ]
]
tcp/stress-start: func [n] [
    tcp/stress-pending: n
    loop/repeat n [
        tcp/open reduce [ 'host "127.0.0.1" 'port 9 'connect-timeout 50 ]
            func [h] [ tcp/close h func [z] [none] func [e] [none] tcp/stress-done ]
            func [e] [ tcp/stress-errs: + tcp/stress-errs 1  tcp/stress-done ]
    ]
]
tcp/stress-start 48
""".replace("ROUNDS", str(ROUNDS))
fd, path = tempfile.mkstemp(suffix=".glon", dir=os.path.dirname(GLON)); os.write(fd, SCRIPT.encode()); os.close(fd)
p = subprocess.Popen([GLON, "--allow-tcp", "--tcp-allow-host", "127.0.0.1", "--tcp-allow-port", "9", "--tcp-resolver-delay", DELAY, "--tcp-report", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
peak_fd = peak_thr = 0; t0 = time.time()
while p.poll() is None:
    try:
        peak_fd = max(peak_fd, len(os.listdir(f"/proc/{p.pid}/fd")))
        for l in open(f"/proc/{p.pid}/status"):
            if l.startswith("Threads:"): peak_thr = max(peak_thr, int(l.split()[1]))
    except (FileNotFoundError, PermissionError, ProcessLookupError): pass
    time.sleep(0.01)
    if time.time() - t0 > 300: p.kill()
out, err = p.communicate()
print(f"rounds={ROUNDS} delay={DELAY} rc={p.returncode} elapsed={time.time()-t0:.1f}s peak_fds={peak_fd} peak_threads={peak_thr}")
print("out:", out.strip()[-200:]); print("err:", err.strip()[-300:])

# N1: requests lost before Caddy (unresolved)

Status: **open, not reproduced in GL-LANG-OPS-JAN27.** Recorded first in
`docs/design/GL-SRS9-R1-N1-AND-PUBLIC-LIMITATIONS.md`.

## What is known
- During the first `srs7/run_all.sh` run (Dec 2026) a few client requests timed
  out and never appear in Caddy's access log. A rerun of 1,000 requests had 0
  timeouts. Cause not established; the request is lost (or stalled) before
  Caddy logs it: in the client, the network path, the kernel's TCP/TLS
  accept path, or Caddy before logging.
- Clients retry (cloud.js keeps pending changes and backs off 1–30 s), so no
  data was lost.

## What GL-LANG-OPS-JAN27 observed
- The 65-minute 30-student load test (see LOADTEST-REPORT.md) counts every
  transport error (status -1) separately from HTTP errors, outside the planned
  interruptions. Those counts are the current best bound on N1's frequency on
  the loopback path. They do **not** exercise the public path (client → internet
  → root Caddy on 443), which is where a classroom would see N1.

## Evidence needed (requires root on the VPS; Graham)
1. A rotating packet capture on 443 limited to headers, run during a real
   lesson or a public-path test:
   ```
   sudo tcpdump -i any -nn -s 128 -C 50 -W 10 -w /var/tmp/n1-%Y%m%d%H%M.pcap 'tcp port 443 and (tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0)'
   ```
   (SYN/FIN/RST only: small, contains no request content.)
2. At the same time, root Caddy access log with request timing, and the
   client-side log of timed-out requests (time, URL, source address).
3. `ss -s` and `nstat -az | grep -E 'ListenOverflows|ListenDrops|TCPBacklogDrop|TCPTimeouts'`
   before and after, to see accept-queue overflows or drops.
4. `sysctl net.core.somaxconn net.ipv4.tcp_max_syn_backlog` and the provider's
   firewall/DDoS settings (SiliconKiwi) for connection-rate limits.

Correlate each client timeout with: SYN seen? SYN-ACK sent? RST? A missing SYN
means loss before the VPS (network or provider filtering); SYN without
SYN-ACK points to accept-queue/backlog; a completed handshake without an
access-log line points to TLS or Caddy.

## Classroom impact
Low: clients retry and progress is kept. Teachers may see "Cloud save pending"
briefly. Not a release blocker for supervised classes; a blocker for an
unsupervised public service until explained.

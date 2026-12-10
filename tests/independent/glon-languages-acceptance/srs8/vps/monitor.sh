#!/bin/sh
# Read-only host monitor for acceptance runs: glon process identity and memory,
# Caddy memory, host memory, swap, disk and the kernel OOM-kill counter, every 10 s.
#
# Runs on the staging host.  Environment:
#   GLA_UNIT      systemd --user unit of the glon server (required)
#   GLA_CADDYFILE path fragment identifying the staging Caddy process (optional)
#   OUT           log file (default ./monitor.log)
# Stop it with kill; it writes nothing else.
: "${GLA_UNIT:?set GLA_UNIT to the glon server's systemd --user unit}"
OUT=${OUT:-./monitor.log}
while :; do
  P=$(systemctl --user show -p MainPID --value "$GLA_UNIT")
  R=$(systemctl --user show -p NRestarts --value "$GLA_UNIT")
  M=$(awk '/VmRSS|VmHWM/{printf "%s%s ",$1,$2}' /proc/$P/status 2>/dev/null)
  C=""
  [ -n "${GLA_CADDYFILE:-}" ] && C=$(ps -o rss= -p "$(pgrep -f "$GLA_CADDYFILE" | head -1)" 2>/dev/null | tr -d ' ')
  H=$(awk '/MemAvailable|SwapFree/{printf "%s%s ",$1,int($2/1024)"M"}' /proc/meminfo)
  D=$(df -Pm / /tmp | awk 'NR>1{printf "%s:%sM ",$6,$4}')
  O=$(awk '/^oom_kill /{print $2}' /proc/vmstat)
  echo "$(date -u +%H:%M:%S) pid=$P restarts=$R $M caddyRSS:${C}k $H free $D oom_kill=$O" >> "$OUT"
  sleep 10
done

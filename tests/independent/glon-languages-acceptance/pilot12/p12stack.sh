#!/usr/bin/env bash
# Independent Pilot-12 acceptance stack (VPS, disk-backed, synthetic data only).
#
#   p12stack.sh setup  DIR COMMIT     build DIR/repo from COMMIT, stage = copy of live pilot-11
#                                     app+web, synthetic pilot-10 DB migrated by pilot-11
#   p12stack.sh start  DIR            start backend (from DIR/stage app) and Caddy edge
#   p12stack.sh stop   DIR            stop both (exact PIDs from DIR/*.pid)
#   p12stack.sh deploy DIR [--apply]  run the candidate's deploy script against DIR/stage
#   p12stack.sh rollback DIR TS [flags...]  run the candidate's rollback script against DIR/stage
#
# Live files are only read (cp -a); the live database is never opened. The edge
# mirrors the live learn.tungjung.nz block: strip X-Glon-Teacher, basic auth on
# /classroom/* /api/teacher/* /author/*, then set X-Glon-Teacher: 1.
set -euo pipefail
CMD=${1:?usage}; D=${2:?dir}
LIVE=/var/tmp/glon-card-accounts-stage
GLON=/var/tmp/glon-srs9-runtime/glon-o2
WEBGLON=/var/tmp/glon-srs9-runtime/web.glon
CERT=/home/graham/repos/glon-acct-r/tests/https-g1/.cert/server.pem
CADDY=/home/graham/.local/bin/caddy
HERE=$(cd "$(dirname "$0")" && pwd)
# launch DIR LOG CMD... : start CMD detached (new session, stdin /dev/null) and print its real PID
launch() { python3 -I -c 'import subprocess,sys;cwd,log=sys.argv[1],sys.argv[2];p=subprocess.Popen(sys.argv[3:],cwd=cwd,stdin=subprocess.DEVNULL,stdout=open(log,"ab"),stderr=subprocess.STDOUT,start_new_session=True);print(p.pid)' "$@"; }
free_port() { python3 -I -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])'; }

case "$CMD" in
setup)
  COMMIT=${3:?commit}; SRCREPO=${SRCREPO:-/home/graham/repos/glon-acct-r}
  mkdir -p "$D/repo" "$D/stage/private-card-accounts" "$D/w/p10" "$D/synth"; chmod 700 "$D"
  git -C "$SRCREPO" archive "$COMMIT" | tar -x -C "$D/repo"
  echo "$COMMIT $(git -C "$SRCREPO" rev-parse "$COMMIT^{tree}")" > "$D/repo.commit"
  # stage: real copies of the live pilot-11 app and web tree (never hard links)
  cp -p "$LIVE/app9457.glon" "$D/stage/app9457.glon"
  cp -a "$LIVE/web" "$D/stage/web"
  # synthetic pilot-10 DB built by the published pilot-10 app (rollback copy)
  cp "$LIVE/app9457.glon.pre-pilot11-20261215T212126Z" "$D/w/p10/app.glon"
  mkdir -p "$D/w/tests/https-g1/.cert"; cp "$CERT" "$D/w/tests/https-g1/.cert/server.pem"
  ln -s "$D/repo/integrations" "$D/w/integrations"
  python3 -I "$HERE/../account-management-01/mksynth_pilot10.py" "$D/w" "$D/synth/io"
  cp "$D/synth/io/accounts.db" "$D/stage/private-card-accounts/accounts.db"
  # edge credentials: random teacher password, private to this stack
  python3 -I -c 'import secrets;print("teacher");print("T-"+secrets.token_urlsafe(18))' > "$D/stack.priv"; chmod 600 "$D/stack.priv"
  echo "setup ok: $(cat "$D/repo.commit")"
  ;;
start)
  # STACK_BP: optional fixed backend port (deploy smoke tests address the backend directly)
  BP=${STACK_BP:-$(free_port)}; EP=$(free_port); echo "$BP" > "$D/backend.port"; echo "$EP" > "$D/edge.port"
  src="$D/stage/app9457.glon"; [ "$(grep -c 'http/listen 9455' "$src")" = 1 ] || { echo "app does not listen on 9455"; exit 1; }
  sed "s#http/listen 9455#http/listen $BP#" "$src" > "$D/app-run.glon"
  launch "$D/stage" "$D/server.log" "$GLON" --http-bridge --host-bridge native --http-cert "$CERT" --http-bind 127.0.0.1 \
     --http-max-body 12288 --http-root "$D/stage/web" --io-root "$D/stage/private-card-accounts" \
     --allow-file-read --allow-file-write "$WEBGLON" "$D/app-run.glon" > "$D/backend.pid"
  H=$("$CADDY" hash-password --plaintext "$(sed -n 2p "$D/stack.priv")")
  cat > "$D/Caddyfile" <<EOF
{
    admin off
    auto_https disable_redirects
    storage file_system $D/caddy-data
}
https://127.0.0.1:$EP {
    tls internal
    log {
        output file $D/access.log
    }
    request_header -X-Glon-Teacher
    @teacher path /classroom/* /api/teacher/* /author/*
    handle @teacher {
        basic_auth bcrypt {
            teacher $H
        }
        request_header X-Glon-Teacher 1
        reverse_proxy https://127.0.0.1:$BP {
            transport http {
                tls_insecure_skip_verify
            }
        }
    }
    handle {
        reverse_proxy https://127.0.0.1:$BP {
            transport http {
                tls_insecure_skip_verify
            }
        }
    }
}
EOF
  XDG_DATA_HOME="$D/caddy-data" XDG_CONFIG_HOME="$D/caddy-data" launch "$D" "$D/caddy.log" "$CADDY" run --config "$D/Caddyfile" --adapter caddyfile > "$D/edge.pid"
  for i in $(seq 1 60); do curl -sk -o /dev/null --max-time 2 "https://127.0.0.1:$EP/version.js" && break; sleep 0.5; done
  echo "started backend $BP (pid $(cat "$D/backend.pid")) edge $EP (pid $(cat "$D/edge.pid")) build $(curl -sk "https://127.0.0.1:$EP/version.js" | grep -o '2026[0-9a-z-]*' | head -1)"
  ;;
stop)
  for f in edge backend; do
    [ -f "$D/$f.pid" ] || continue; p=$(cat "$D/$f.pid")
    if [ -d "/proc/$p" ] && tr '\0' ' ' < "/proc/$p/cmdline" | grep -q -- "$D"; then kill -TERM "$p"; fi
    for i in $(seq 1 40); do [ -d "/proc/$p" ] || break; sleep 0.25; done
    [ -d "/proc/$p" ] && { echo "$f $p did not exit"; exit 1; }
    mv "$D/$f.pid" "$D/$f.pid.stopped"
  done
  # nothing of this stack may survive (full-cmdline match on this stack's directory)
  for p in $(pgrep -f -- "$D/" || true); do tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null | grep -q -- "$D/app-run.glon\|$D/Caddyfile" && { echo "stray $p still running"; exit 1; }; done
  echo "stopped"
  ;;
deploy)
  DEPLOY_ROOT="$D/stage" DEPLOY_UNIT='' bash "$D/repo/docs/design/class-enrolment-01/deploy/deploy-class-enrolment-01.sh" "$D/repo/docs/design/class-enrolment-01" ${3:-}
  ;;
rollback)
  TS=${3:?ts}; shift 3
  DEPLOY_ROOT="$D/stage" DEPLOY_UNIT='' bash "$D/repo/docs/design/class-enrolment-01/deploy/rollback-class-enrolment-01.sh" "$TS" "$@"
  ;;
*) echo "unknown command $CMD"; exit 1 ;;
esac

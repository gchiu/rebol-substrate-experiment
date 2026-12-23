#!/usr/bin/env bash
# GL-LANG-OPS-JAN27: build an isolated replica of the live Glon Languages classroom.
#
# The replica runs the production runtime, application and web tree behind
# the same two-proxy chain as production (edge Caddy -> accounts Caddy -> Glon
# app), on loopback ports only, with its own Caddy local CA and data.
#
#   setup_replica.sh DIR [--db fresh|copy] [--base PORT] [--app FILE] [--trusted-proxies]
#
#   DIR                new directory (must not exist); mode 0700
#   --db fresh         empty database created by the app at start (default;
#                      synthetic accounts only)
#   --db copy          consistent online copy of the live accounts.db (SQLite
#                      backup API). Contains genuine accounts: use only for
#                      backup, restore and migration rehearsals, and retire
#                      the replica afterwards.
#   --base PORT        edge PORT, accounts Caddy PORT+1, app PORT+2 (default 9611)
#   --app FILE         application source to run instead of the live one
#   --trusted-proxies  accounts Caddy trusts 127.0.0.1 as a proxy (login fix)
#   --edge-trust-xff   test only: the edge accepts X-Forwarded-For from the
#                      loopback test client, so tests can simulate the client
#                      addresses the real edge sees (classrooms, attackers)
#
# Nothing in production is written. The live tree is read and hard-linked
# (web assets only; the application never writes to its web root).
# Start/stop with replica_ctl.sh. Requires: caddy, python3, systemd --user.
set -euo pipefail
LIVE=${GLON_LIVE_ROOT:-/var/tmp/glon-card-accounts-stage}
RT=${GLON_LIVE_RUNTIME:-/var/tmp/glon-srs9-runtime}
CADDY=${CADDY:-$HOME/.local/bin/caddy}
DIR=${1:?usage: setup_replica.sh DIR [--db fresh|copy] [--base PORT] [--app FILE] [--trusted-proxies]}
shift
DB=fresh BASE=9611 APP_SRC=$LIVE/app9457.glon TRUST=0 EDGE_XFF=0
while [ $# -gt 0 ]; do
  case $1 in
    --db) DB=$2; shift 2 ;;
    --base) BASE=$2; shift 2 ;;
    --app) APP_SRC=$2; shift 2 ;;
    --trusted-proxies) TRUST=1; shift ;;
    --edge-trust-xff) EDGE_XFF=1; shift ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
P_EDGE=$BASE P_ACC=$((BASE+1)) P_APP=$((BASE+2))
for p in $P_EDGE $P_ACC $P_APP; do
  if ss -ltn | grep -q ":$p "; then echo "port $p is in use" >&2; exit 1; fi
done
[ ! -e "$DIR" ] || { echo "$DIR exists" >&2; exit 1; }
umask 077
mkdir -p "$DIR"/{rt,io,private,caddy-acc,caddy-edge,logs}
DIR=$(cd "$DIR" && pwd)

# Runtime: copied (small), so a later change to the live runtime cannot affect a run.
cp -a "$RT"/glon-o2 "$DIR"/rt/
cp -a "$RT"/web.glon "$DIR"/rt/
cp -a "$RT"/glon-lib "$DIR"/rt/ 2>/dev/null || true

# Application: the given source with its listen port moved to the replica port.
grep -q "http/listen 9455 " "$APP_SRC" || { echo "app does not listen on 9455" >&2; exit 1; }
sed "s/http\/listen 9455 /http\/listen $P_APP /" "$APP_SRC" > "$DIR"/app.glon

# Web: hard links to the live files (same filesystem, read-only use).
cp -al "$LIVE"/web "$DIR"/web

# Database.
case $DB in
  fresh) : ;;
  copy)
    python3 - "$LIVE/private-card-accounts/accounts.db" "$DIR/io/accounts.db" <<'EOF'
import sqlite3, sys
src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
print("copy integrity:", dst.execute("PRAGMA integrity_check").fetchone()[0])
dst.close(); src.close()
EOF
    ;;
  *) echo "--db fresh|copy" >&2; exit 2 ;;
esac

# Synthetic teacher login for this replica only.
python3 -c "import secrets,string; a=string.ascii_letters+string.digits; print(''.join(secrets.choice(a) for _ in range(24)), end='')" > "$DIR"/private/teacher.pass
HASH=$("$CADDY" hash-password < "$DIR"/private/teacher.pass)

# Accounts Caddy: the live config with ports, paths and the teacher hash replaced.
python3 - "$LIVE/Caddyfile" "$DIR/caddy-acc/Caddyfile" "$P_ACC" "$P_APP" "$DIR" "$HASH" "$TRUST" <<'EOF'
import re, sys
src, dst, pacc, papp, d, h, trust = sys.argv[1:]
s = open(src).read()
s = s.replace(":9456", ":" + pacc).replace("127.0.0.1:9455", "127.0.0.1:" + papp)
# The /author/ route goes to the live authoring worker; point it at a closed port.
s = s.replace("127.0.0.1:9447", "127.0.0.1:9")
s = s.replace("/var/tmp/glon-card-accounts-stage/access.log", d + "/logs/acc-access.log")
s = re.sub(r"\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}", lambda m: h, s)
if trust == "1":
    s = s.replace("    servers {\n", "    servers {\n        trusted_proxies static 127.0.0.1/32 ::1/128\n", 1)
# Log the learn site too, so request outcomes can be measured.
s = s.replace("https://learn.tungjung.nz:" + pacc + " {\n",
              "https://learn.tungjung.nz:" + pacc + " {\n    log {\n        output file " + d + "/logs/learn-access.log\n        format filter {\n            wrap json\n            fields {\n                request>headers>Cookie delete\n                request>headers>Authorization delete\n                resp_headers>Set-Cookie delete\n            }\n        }\n    }\n", 1)
open(dst, "w").write(s)
EOF

# Edge Caddy: stands in for the root edge (learn.tungjung.nz block).
EDGE_SERVERS=""
[ "$EDGE_XFF" = 1 ] && EDGE_SERVERS="    servers {
        trusted_proxies static 127.0.0.1/32 ::1/128
    }"
cat > "$DIR"/caddy-edge/Caddyfile <<EOF
{
    admin off
    auto_https disable_redirects
$EDGE_SERVERS
}
https://learn.tungjung.nz:$P_EDGE {
    tls internal
    encode gzip
    reverse_proxy https://127.0.0.1:$P_ACC {
        header_up Host learn.tungjung.nz
        transport http {
            tls_insecure_skip_verify
        }
    }
}
EOF
for c in acc edge; do
  XDG_DATA_HOME="$DIR/caddy-$c/data" XDG_CONFIG_HOME="$DIR/caddy-$c/config" \
    "$CADDY" validate --config "$DIR/caddy-$c/Caddyfile" --adapter caddyfile >/dev/null 2>&1 \
    || { echo "caddy $c config invalid" >&2; exit 1; }
done
cat > "$DIR"/replica.env <<EOF
REPLICA_DIR=$DIR
P_EDGE=$P_EDGE
P_ACC=$P_ACC
P_APP=$P_APP
DB_MODE=$DB
APP_SHA256=$(sha256sum "$APP_SRC" | cut -d' ' -f1)
TRUSTED_PROXIES=$TRUST
EDGE_TRUST_XFF=$EDGE_XFF
EOF
echo "replica ready: $DIR (edge $P_EDGE, accounts $P_ACC, app $P_APP, db $DB)"

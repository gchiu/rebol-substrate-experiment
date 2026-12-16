# GL-LANGUAGES-MANDARIN-01 — operator root Caddy activation runbook

> **Update 2026-12-16 — GL-LANGUAGES-MANDARIN-02:** the preview root now holds
> four lessons and build `20261216-mandarin-02`; the root Caddy route itself is
> unchanged and was not reloaded for the content update. Where §4 asserts one
> lesson, the current check expects four lessons (`mandarin-01-day-01` through
> `mandarin-04-day-01`); see `docs/design/GL-LANGUAGES-MANDARIN-02.md`.


Date: 2026-12-15
Build: `20261215-mandarin-01`
Target: `https://preview.canto.tungjung.nz/experimental/mandarin-01/`
(trusted HTTPS 443; redirects to `/student/`).

Standing policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md` §1.1 (trusted
preview path, no raw IP/non-standard-port user URLs; `learn.tungjung.nz` is
production-only) and §10.8 (root Caddy runs with `admin off`; graceful reload
is `SIGUSR1` to the `glon-languages-caddy.service` `MainPID`, never a restart).
The live English/shared preview, vocabulary preview and production must remain
untouched.

## 0. Ensure the isolated loopback backend is running

The backend listens only on `https://127.0.0.1:9483` and serves
`/var/tmp/glon-fsi-mandarin-01-preview`. It is independent of shared preview
`9466` and vocabulary preview `9481/9482`. If it is not running:

```sh
ss -ltnp | grep -E '127\.0\.0\.1:9483\b' || true
cd /var/tmp
setsid nohup /home/graham/.local/bin/caddy run \
  --config /var/tmp/glon-fsi-mandarin-01-preview/Caddyfile \
  --adapter caddyfile \
  > /var/tmp/glon-fsi-mandarin-01-preview-caddy.log 2>&1 < /dev/null &
sleep 1
curl -sk -u canto:test -o /dev/null -w 'mandarin loopback %{http_code}\n' \
  https://127.0.0.1:9483/student/
```

Expected `200`. Ports `9483` and the local test fixture `9484` are internal
loopback backends only; they are never browser-facing user URLs.

## 1. Back up and inspect `/etc/caddy/Caddyfile`

```sh
REPO=/home/graham/repos/glon-acct-r
BASE=https://preview.canto.tungjung.nz
EXP="$BASE/experimental/mandarin-01"
SNIPPET="$REPO/integrations/glon-languages-card-lessons/mandarin/evaluation/preview.canto.tungjung.nz.caddy"
HELPER="$REPO/integrations/glon-languages-card-lessons/tools/prepare-mandarin-caddy-route.py"
CADDY=/home/graham/.local/bin/caddy
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP="/etc/caddy/Caddyfile.pre-mandarin-path-$STAMP"

EXP_STUDENT_AUTH='canto:test'
EXP_TEACHER_AUTH="teacher:$(cat /home/graham/glon-languages/private/.preview-teacher-password)"
SHARED_PREVIEW_AUTH='<existing-shared-preview-user:password>'

sudo cp -a /etc/caddy/Caddyfile "$BACKUP"
sudo sha256sum /etc/caddy/Caddyfile "$BACKUP"
sudo stat -c '%U:%G %a %n' /etc/caddy/Caddyfile "$BACKUP"
echo "Backup: $BACKUP"
```

The snippet reuses the existing experimental-preview `canto`/`teacher` bcrypt
hashes. If the operator has rotated the teacher hash in the root config, update
the committed snippet and `/var/tmp/glon-fsi-mandarin-01-preview/Caddyfile`
together, reload loopback backend Caddy with `SIGUSR1`, and activate with the
operator commands below.

## 2. Prepare and validate the candidate Caddyfile

The helper inserts the marked Mandarin block before the first existing
`handle`/`route` in the `preview.canto.tungjung.nz` site block, preserving the
existing vocabulary experimental handles and the shared catch-all. It never
edits the input file.

```sh
sudo python3 "$HELPER" \
  --input /etc/caddy/Caddyfile \
  --snippet "$SNIPPET" \
  --output /etc/caddy/Caddyfile.new

sudo diff -u /etc/caddy/Caddyfile /etc/caddy/Caddyfile.new || true
sudo "$CADDY" validate --config /etc/caddy/Caddyfile.new --adapter caddyfile
```

Do not continue unless `validate` prints `Valid configuration`. Review the diff
to ensure the existing `/experimental/vocabulary-01/` and shared-preview
handlers are unchanged.

## 3. Install and reload root Caddy gracefully

```sh
BEFORE_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
BEFORE_RESTARTS=$(systemctl show glon-languages-caddy.service -p NRestarts --value)

sudo install -o root -g root -m 0600 /etc/caddy/Caddyfile.new /etc/caddy/Caddyfile
sudo rm -f /etc/caddy/Caddyfile.new

# admin off: SIGUSR1 is the standard graceful reload, never restart.
sudo kill -USR1 "$BEFORE_PID"
sleep 1

AFTER_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
AFTER_RESTARTS=$(systemctl show glon-languages-caddy.service -p NRestarts --value)
echo "Caddy MainPID $BEFORE_PID -> $AFTER_PID; NRestarts $BEFORE_RESTARTS -> $AFTER_RESTARTS"
[ "$BEFORE_PID" = "$AFTER_PID" ] && echo "MainPID preserved"
sudo systemctl is-active glon-languages-caddy.service
```

Do not restart the root Caddy. If `SIGUSR1` fails, the previous active config
remains loaded; inspect service status/logs before retrying.

## 4. Verify exact trusted URLs and isolation

Use `curl` without `-k` for the public hostname; this verifies the publicly
trusted certificate chain.

```sh
check_code() {
  expected=$1; auth=$2; url=$3
  if [ "$auth" = "-" ]; then
    code=$(curl -sS -o /dev/null -w '%{http_code}' "$url")
  else
    code=$(curl -sS -u "$auth" -o /dev/null -w '%{http_code}' "$url")
  fi
  printf '%-4s (expected %s) %s\n' "$code" "$expected" "$url"
  [ "$code" = "$expected" ] || return 1
}

check_code 401 - "$EXP/"
check_code 200 "$EXP_STUDENT_AUTH" -L "$EXP/"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/student/"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/student/curriculum.json"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/lexicon.json"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/audio/manifest.json"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/audio/fsi-01-01-1.wav"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/bundles/mandarin-01-day-01.glon"

curl -sS -u "$EXP_STUDENT_AUTH" "$EXP/student/curriculum.json" |
  python3 -c 'import sys,json; d=json.load(sys.stdin); assert d["course"]["id"]=="yue-for-mandarin-01"; assert len(d["units"][0]["lessons"])==4; assert [x["id"] for x in d["units"][0]["lessons"]]==["mandarin-01-day-01","mandarin-02-day-01","mandarin-03-day-01","mandarin-04-day-01"]; print("mandarin curriculum OK")'

# Existing vocabulary preview, shared preview and production must remain healthy.
check_code 200 "$EXP_STUDENT_AUTH" "$BASE/experimental/vocabulary-01/student/"
curl -sS -L -u "$SHARED_PREVIEW_AUTH" -o /dev/null -w 'shared / -> %{http_code}\n' "$BASE/"
curl -sS -o /dev/null -w 'production /student/ -> %{http_code}\n' https://learn.tungjung.nz/student/
curl -sS -o /dev/null -w 'production TLS verify -> %{ssl_verify_result}\n' https://learn.tungjung.nz/student/

systemctl show glon-languages-caddy.service -p ActiveState -p NRestarts -p MainPID
ss -ltnp | grep -E ':(9466|9481|9482|9483|9484|9470|9476)\b'
```

Expected: exact URL works on trusted HTTPS; shared preview/vocabulary/production
remain unchanged; root Caddy same `MainPID`, `NRestarts` unchanged, active.

## 5. Run the public browser acceptance test after activation

```sh
REPO=/home/graham/repos/glon-acct-r
cd "$REPO"
env GLON_MANDARIN_BASE=https://preview.canto.tungjung.nz/experimental/mandarin-01 \
  GLON_MANDARIN_EVIDENCE=/tmp/mandarin-01-public-evidence \
  GLON_MANDARIN_RESULT=/tmp/mandarin-01-public-evidence/results.json \
  LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
  NODE_PATH=/var/tmp/pw/node_modules \
  node integrations/glon-languages-card-lessons/tools/test_mandarin_preview.js
```

Do not set `GLON_MANDARIN_FIXTURE` for the public run. Expected
`MANDARIN_ACCEPT_OK`, `fixture: false`, and service-worker scope
`https://preview.canto.tungjung.nz/experimental/mandarin-01/`. The test uses the
existing preview credentials (`canto:test`) by default; the operator may adjust
the test credential if it has been rotated.

## 6. Rollback

```sh
BACKUP=$(ls -1t /etc/caddy/Caddyfile.pre-mandarin-path-* | head -1)
echo "Rolling back to: $BACKUP"

sudo "$CADDY" validate --config "$BACKUP" --adapter caddyfile
sudo install -o root -g root -m 0600 "$BACKUP" /etc/caddy/Caddyfile
sudo rm -f /etc/caddy/Caddyfile.new

ROLLBACK_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
sudo kill -USR1 "$ROLLBACK_PID"
sleep 1
[ "$(systemctl show glon-languages-caddy.service -p MainPID --value)" = "$ROLLBACK_PID" ] && echo 'MainPID preserved'
systemctl show glon-languages-caddy.service -p ActiveState -p NRestarts -p MainPID
! sudo grep -q 'BEGIN GL-LANGUAGES-MANDARIN-01 EXPERIMENTAL PATH' /etc/caddy/Caddyfile && echo 'mandarin route removed from Caddyfile'

# Re-check shared preview, vocabulary preview and production.
curl -sS -u canto:test -o /dev/null -w 'vocab %{http_code}\n' https://preview.canto.tungjung.nz/experimental/vocabulary-01/student/
curl -sS -o /dev/null -w 'production %{http_code}\n' https://learn.tungjung.nz/student/
```

The Mandarin loopback backend can be left running independently or stopped
with its PID from `ss -ltnp`; stop only the process using
`/var/tmp/glon-fsi-mandarin-01-preview/Caddyfile`, never shared/vocabulary
Caddy processes.

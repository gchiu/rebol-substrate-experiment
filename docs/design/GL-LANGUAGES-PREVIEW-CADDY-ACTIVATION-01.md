# GL-LANGUAGES-PREVIEW-CADDY-ACTIVATION-01 — operator runbook

Date: 2026-12-14 (updated 2026-12-15 for SIGUSR1 reload and teacher credential rotation)
Branch: `vocabulary-01`
Committed route snippet:
`integrations/glon-languages-card-lessons/vocabulary/evaluation/preview.canto.tungjung.nz.caddy`

Safe procedure to activate the committed experimental
`/experimental/vocabulary-01/` route on the operator-owned root Caddy for
`preview.canto.tungjung.nz` (trusted HTTPS 443), preserving the existing shared
preview and production classroom.

Standing policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md` §1.1. All
browser-facing development/evaluation URLs use only
`https://preview.canto.tungjung.nz/...`; no raw IP addresses or non-standard
ports; `learn.tungjung.nz` is production-only.

Set these variables once in your shell first. Replace `SHARED_PREVIEW_AUTH`
with the existing root preview credential; `EXP_STUDENT_AUTH` /
`EXP_TEACHER_AUTH` uses the rotated preview teacher credential stored in the
mode-0600 file `/home/graham/glon-languages/private/.preview-teacher-password`
(not in Git); the old temporary `teacher:test` credential is retired. The
committed snippet contains the matching bcrypt hash. `EXP_STUDENT_AUTH` remains
the preview student credential `canto:test`. If you rotate the teacher hash,
update the snippet and `/var/tmp/glon-fsi-vocab-01-preview/Caddyfile` together,
reload the loopback backend with `kill -USR1` on its PID, and activate the root
hash with the operator commands below.

```sh
REPO=/home/graham/repos/glon-acct-r
BASE=https://preview.canto.tungjung.nz
EXP="$BASE/experimental/vocabulary-01"
SNIPPET="$REPO/integrations/glon-languages-card-lessons/vocabulary/evaluation/preview.canto.tungjung.nz.caddy"
HELPER="$REPO/integrations/glon-languages-card-lessons/tools/prepare-preview-caddy-route.py"
CADDY=/home/graham/.local/bin/caddy
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP="/etc/caddy/Caddyfile.pre-vocab-path-$STAMP"

EXP_STUDENT_AUTH='canto:test'
EXP_TEACHER_AUTH="teacher:$(cat /home/graham/glon-languages/private/.preview-teacher-password)"
SHARED_PREVIEW_AUTH='<existing-preview-user:password>'
```

## 1. Back up and inspect `/etc/caddy/Caddyfile`

```sh
sudo cp -a /etc/caddy/Caddyfile "$BACKUP"
sudo sha256sum /etc/caddy/Caddyfile "$BACKUP"
sudo stat -c '%U:%G %a %n' /etc/caddy/Caddyfile "$BACKUP"
echo "Backup: $BACKUP"

# Inspect the existing preview site block first.
sudo awk '
  /^[[:space:]]*(https?:\/\/)?preview\.canto\.tungjung\.nz[[:space:]]*\{/ {f=1}
  f {print}
  f && /^}$/ {exit}
' /etc/caddy/Caddyfile
```

## 2. Prepare the candidate Caddyfile (does not modify `/etc/caddy/Caddyfile`)

The committed helper finds the existing `preview.canto.tungjung.nz` block,
inserts the marked experimental route, and for the historical simple block
moves the shared `basic_auth` / `root` / `file_server` / redirect configuration
into a final catch-all `handle { ... }` so existing shared preview behaviour
and auth are preserved.

```sh
sudo python3 "$HELPER" \
  --input /etc/caddy/Caddyfile \
  --snippet "$SNIPPET" \
  --output /etc/caddy/Caddyfile.new

# Review the proposed diff and candidate.
sudo diff -u /etc/caddy/Caddyfile /etc/caddy/Caddyfile.new || true
sudo less /etc/caddy/Caddyfile.new
```

If the helper refuses because the preview block already has a custom layout,
move the existing shared-preview `basic_auth` / `root` / `file_server` into a
final catch-all `handle { ... }`, then insert the snippet body before that
catch-all handle.

## 3. Validate the candidate

```sh
sudo "$CADDY" validate --config /etc/caddy/Caddyfile.new --adapter caddyfile
sudo systemctl is-active glon-languages-caddy.service
ss -ltnp | grep -E '127\.0\.0\.1:(9481|9482)\b'
```

Do not continue unless `validate` prints `Valid configuration` and both loopback
backends are listening.

## 4. Install and reload Caddy gracefully

```sh
BEFORE_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
BEFORE_RESTARTS=$(systemctl show glon-languages-caddy.service -p NRestarts --value)

sudo install -o root -g root -m 0600 /etc/caddy/Caddyfile.new /etc/caddy/Caddyfile
sudo rm -f /etc/caddy/Caddyfile.new

# Standard graceful reload for this admin-off Caddy: SIGUSR1, preserving PID.
sudo kill -USR1 "$BEFORE_PID"
sleep 1

AFTER_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
AFTER_RESTARTS=$(systemctl show glon-languages-caddy.service -p NRestarts --value)
echo "Caddy MainPID $BEFORE_PID -> $AFTER_PID; NRestarts $BEFORE_RESTARTS -> $AFTER_RESTARTS"
[ "$BEFORE_PID" = "$AFTER_PID" ] && echo "MainPID preserved"
sudo systemctl is-active glon-languages-caddy.service
```

Root Caddy v2.11.9 runs with `admin off`; `systemctl reload` / `caddy reload`
calls the disabled admin API and fails with status 1. The standard graceful
reload is `SIGUSR1` to `MainPID`, preserving PID and `admin off`. Do not restart
Caddy. A proposed `ExecReload=/bin/kill -USR1 $MAINPID` unit correction for
operator approval is at
`integrations/glon-languages-card-lessons/vocabulary/evaluation/glon-languages-caddy.service.sigusr1`
(install only after operator approval). If SIGUSR1 fails, the active config
remains loaded; inspect the service status and Caddy logs before retrying.

## 5. Verify domain URLs, authentication and microphone access

Use `curl` without `-k`; this also verifies the public certificate chain.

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

# Trusted certificate + no raw IP/non-standard port shown to users.
echo | openssl s_client -connect preview.canto.tungjung.nz:443 \
  -servername preview.canto.tungjung.nz 2>/dev/null |
  openssl x509 -noout -subject -issuer -dates
check_code 401 - "$BASE/student/"

# Redirect to the evaluation landing page.
curl -sS -o /dev/null -w 'redirect: %{http_code} -> %{redirect_url}\n' "$EXP"

# Unauthenticated access must be refused.
check_code 401 - "$EXP/evaluation/"
check_code 401 - "$EXP/pronunciation-review/"
check_code 401 - "$EXP/pronunciation-review/record.html"
check_code 401 - "$EXP/pronunciation-review/api/recording/state"

# Student/preview credential.
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/evaluation/"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/student/?lesson=fsi-original-25-day-01&track=normal"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/student/?lesson=fsi-original-25-day-01&track=fast"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/pronunciation-review/"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/pronunciation-review/api/state"
check_code 200 "$EXP_STUDENT_AUTH" "$EXP/audio/manifest.json"
check_code 401 "$EXP_STUDENT_AUTH" "$EXP/pronunciation-review/record.html"
check_code 401 "$EXP_STUDENT_AUTH" "$EXP/pronunciation-review/api/recording/state"

# Teacher credential.
check_code 200 "$EXP_TEACHER_AUTH" "$EXP/pronunciation-review/record.html"
check_code 200 "$EXP_TEACHER_AUTH" "$EXP/pronunciation-review/api/recording/state"
check_code 200 "$EXP_TEACHER_AUTH" "$EXP/evaluation/"
check_code 200 "$EXP_TEACHER_AUTH" "$EXP/pronunciation-review/"

# Clean queue and no raw IP/high-port URLs in delivered pages.
curl -fsS -u "$EXP_TEACHER_AUTH" "$EXP/pronunciation-review/api/recording/state" |
  python3 -c 'import sys,json; d=json.load(sys.stdin); s=d["stats"]; print(s); assert s["scopeTotal"]==22 and s["missing"]==8 and s["drafts"]==0 and s["approved"]==0'
! curl -fsS -u "$EXP_STUDENT_AUTH" "$EXP/evaluation/" | grep -Eq '160\.30\.240\.168|:9481|:9466' && echo 'no raw IP/high-port URLs in evaluation page'
```

### Automated trusted-HTTPS microphone check

This uses real certificate verification (no `ignoreHTTPSErrors`) and Chromium
fake microphone for the capture pipeline:

```sh
LD_LIBRARY_PATH=/var/tmp/acct-r4-browser-libs/root/usr/lib/x86_64-linux-gnu \
NODE_PATH=/var/tmp/pw/node_modules \
node - <<'NODE'
const { chromium } = require('playwright');
const assert = require('assert');
(async () => {
  const browser = await chromium.launch({ headless: true, args: [
    '--use-fake-ui-for-media-stream',
    '--use-fake-device-for-media-stream',
    '--autoplay-policy=no-user-gesture-required'
  ]});
  // No ignoreHTTPSErrors: this must pass the trusted certificate check.
  const ctx = await browser.newContext({
    httpCredentials: { username: 'teacher', password: 'test' },
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true
  });
  const page = await ctx.newPage();
  await page.goto('https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/record.html', { waitUntil: 'networkidle' });
  await page.waitForFunction(() => document.getElementById('current-han').textContent.trim().length > 0, null, { timeout: 15000 });
  assert(await page.evaluate(() => window.isSecureContext), 'secure context');
  assert(await page.evaluate(() => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia)), 'getUserMedia available');
  const note = await page.locator('#security-note').innerText();
  assert(/Secure HTTPS context detected/.test(note), note);
  await page.locator('#btn-record').tap();
  await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording'), null, { timeout: 5000 });
  await page.waitForTimeout(800);
  await page.locator('#btn-stop').tap();
  await page.waitForFunction(() => document.getElementById('rec-status').textContent.includes('Recording ready'), null, { timeout: 8000 });
  console.log('LIVE_TRUSTED_RECORDING_OK:', await page.locator('#record-meta').innerText());
  await browser.close();
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });
NODE
```

Also perform one real-device check on teacher iPhone/Android and desktop:

1. Open `https://preview.canto.tungjung.nz/experimental/vocabulary-01/pronunciation-review/record.html`.
2. Confirm no certificate warning and the page reports `Secure HTTPS context detected`.
3. Tap **Record**, grant microphone permission, speak, tap **Stop**, then **Listen**.
4. Do not leave a test recording saved; if saved, use **Discard draft**.

## 6. Verify existing shared preview and production classroom remain operational

```sh
# Existing shared preview (root paths preserved; use existing preview credential).
curl -sS -L -u "$SHARED_PREVIEW_AUTH" -o /dev/null -w 'shared / -> %{http_code}\n' "$BASE/"
curl -sS -u "$SHARED_PREVIEW_AUTH" -o /dev/null -w 'shared /student/ -> %{http_code}\n' "$BASE/student/"
curl -sS -u "$SHARED_PREVIEW_AUTH" -o /dev/null -w 'shared /version.js -> %{http_code}\n' "$BASE/version.js"
curl -sS -u "$SHARED_PREVIEW_AUTH" "$BASE/student/curriculum.json" |
  python3 -c 'import sys,json; d=json.load(sys.stdin); n=sum(len(u.get("lessons",[])) for u in d.get("units",[])); print("shared lessons:", n); assert n>=50'
curl -sS -u "$SHARED_PREVIEW_AUTH" -o /dev/null -w 'shared /audio/manifest.json -> %{http_code}\n' "$BASE/audio/manifest.json"

# Production hostname remains healthy and production-only.
curl -sS -o /dev/null -w 'production /student/ -> %{http_code}\n' https://learn.tungjung.nz/student/
curl -sS -o /dev/null -w 'production /version.js -> %{http_code}\n' https://learn.tungjung.nz/version.js
curl -sS -o /dev/null -w 'production TLS verify -> %{ssl_verify_result}\n' https://learn.tungjung.nz/student/

# Services and logs.
systemctl show glon-languages-caddy.service -p ActiveState -p NRestarts -p MainPID
ss -ltnp | grep -E ':(9466|9470|9476|9481|9482)\b'
sudo journalctl -u glon-languages-caddy.service --since '10 minutes ago' --no-pager |
  grep -Ei 'error|fail|panic|tls' | tail -40 || true
```

Expected: shared preview remains `200` (curriculum preserved; current shared
root has 70 lessons), production `200`, TLS verify result `0`, Caddy active,
same `MainPID` and unchanged `NRestarts`, and the loopback preview/API
listeners remain running.

## Rollback

```sh
BACKUP=$(ls -1t /etc/caddy/Caddyfile.pre-vocab-path-* | head -1)
echo "Rolling back to: $BACKUP"

sudo "$CADDY" validate --config "$BACKUP" --adapter caddyfile
sudo install -o root -g root -m 0600 "$BACKUP" /etc/caddy/Caddyfile
sudo rm -f /etc/caddy/Caddyfile.new

ROLLBACK_PID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
sudo kill -USR1 "$ROLLBACK_PID"
sleep 1

[ "$(systemctl show glon-languages-caddy.service -p MainPID --value)" = "$ROLLBACK_PID" ] && echo 'MainPID preserved'
systemctl show glon-languages-caddy.service -p ActiveState -p NRestarts -p MainPID
! sudo grep -q 'BEGIN GL-LANGUAGES-VOCABULARY-01 EXPERIMENTAL PATH' /etc/caddy/Caddyfile && echo 'experimental route removed from Caddyfile'

# Re-check shared preview and production after rollback.
curl -sS -L -u "$SHARED_PREVIEW_AUTH" -o /dev/null -w 'shared / -> %{http_code}\n' "$BASE/"
curl -sS -o /dev/null -w 'production /student/ -> %{http_code}\n' https://learn.tungjung.nz/student/
```

If a rollback reload fails, the previous active configuration remains loaded;
inspect `sudo journalctl -u glon-languages-caddy -n 100 --no-pager` before
taking any restart action.

## Root teacher credential hash activation (rotation)

The preview teacher credential was rotated out of band: the new random secret
is stored in mode-0600
`/home/graham/glon-languages/private/.preview-teacher-password` (not in Git),
the committed snippet/backend contain its bcrypt hash, and the isolated
loopback Caddy was reloaded with `SIGUSR1` (old `teacher:test` is rejected at
the backend). The root Caddyfile still contains the retired temporary hash
until the operator runs the following commands (root Caddyfile is mode 0600
root-owned):

```sh
OLD_HASH='$2a$14$9r5iGJWq56mZvUqRYvuvVe7oH2uDe7TBi1jwSNW9yRkfPeu7nKdJ2'
NEW_HASH=$(sed -n 's/^[[:space:]]*teacher \(\$2a\$[^ ]*\)$/\1/p' "$SNIPPET" | head -1)
test -n "$NEW_HASH" && test "$OLD_HASH" != "$NEW_HASH"

sudo python3 - "$OLD_HASH" "$NEW_HASH" <<'PY'
import os, stat, sys
from pathlib import Path
old, new = sys.argv[1:3]
p = Path('/etc/caddy/Caddyfile')
s = p.read_text(encoding='utf-8')
if old not in s:
    raise SystemExit('old temporary preview teacher hash not found; inspect Caddyfile')
n = s.count(old)
out = Path('/etc/caddy/Caddyfile.new')
out.write_text(s.replace(old, new), encoding='utf-8')
os.chmod(out, stat.S_IMODE(p.stat().st_mode))
print('will replace', n, 'temporary teacher hash occurrence(s)')
PY

sudo "$CADDY" validate --config /etc/caddy/Caddyfile.new --adapter caddyfile
sudo install -o root -g root -m 0600 /etc/caddy/Caddyfile.new /etc/caddy/Caddyfile
sudo rm -f /etc/caddy/Caddyfile.new
MAINPID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
sudo kill -USR1 "$MAINPID"
sleep 1
[ "$(systemctl show glon-languages-caddy.service -p MainPID --value)" = "$MAINPID" ] && echo 'MainPID preserved'

# Verify old temporary credential is rejected and new credential works.
check_code 401 'teacher:test' "$EXP/pronunciation-review/record.html"
check_code 200 "$EXP_TEACHER_AUTH" "$EXP/pronunciation-review/record.html"
check_code 200 "$EXP_TEACHER_AUTH" "$EXP/pronunciation-review/api/recording/state"
```

## Proposed systemd ExecReload correction (operator approval)

The current `/etc/systemd/system/glon-languages-caddy.service` uses
`ExecReload=/home/graham/.local/bin/caddy reload ...`, which fails because
root Caddy runs with `admin off` (observed exit status 1 on 2026-12-14). The
prepared replacement is:

```text
integrations/glon-languages-card-lessons/vocabulary/evaluation/glon-languages-caddy.service.sigusr1
```

It changes only `ExecReload` to `/bin/kill -USR1 $MAINPID`. After operator
review/approval, install without restarting Caddy:

```sh
UNIT=/home/graham/repos/glon-acct-r/integrations/glon-languages-card-lessons/vocabulary/evaluation/glon-languages-caddy.service.sigusr1
sudo systemd-analyze verify "$UNIT"
sudo install -o root -g root -m 0644 "$UNIT" /etc/systemd/system/glon-languages-caddy.service
sudo systemctl daemon-reload
# No restart. A subsequent `systemctl reload` should now use SIGUSR1.
MAINPID=$(systemctl show glon-languages-caddy.service -p MainPID --value)
sudo systemctl reload glon-languages-caddy.service
sleep 1
[ "$(systemctl show glon-languages-caddy.service -p MainPID --value)" = "$MAINPID" ] && echo 'ExecReload via SIGUSR1 preserved MainPID'
```

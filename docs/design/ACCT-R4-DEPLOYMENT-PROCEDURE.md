# ACCT-R4 deployment procedure — preserve the Cantonese site and data

Status: **procedure only. Nothing below has been run against production.**
Use the tested integration at `d8b4f35` (canonical runtime `7979586a`).
No runtime or Glon Languages rebuild is part of this procedure.

Target site: `/home/graham/glon-languages`
Target host: the existing development VPS
Production Caddy: v2.11.9 with `admin off`, `/etc/caddy/Caddyfile`,
`glon-languages-caddy.service`
Production Glon: `glon-languages.service`, loopback `127.0.0.1:8443`

---

## 1. Preconditions

- Explicit approval to deploy.
- Maintenance window agreed; the Glon backend restart causes a short outage.
- Free space for backups: at least the size of `data/` + `web/` + `bin/`
  (currently about 322 MB).
- Repository checkout at `/home/graham/repos/glon-acct-r` contains the
  tested integration: `git merge-base --is-ancestor d8b4f35 HEAD` succeeds and
  the integration files match `d8b4f35`.
- Staging checks from the canonical integration have passed:
  - Caddy teacher isolation and path tests;
  - browser login, lesson completion, daily review, logout and second-browser
    restore;
  - `ACCT_R4 PASS`.
- No production change is made before the backup and staging release are
  verified.

---

## 2. Record the current state

Use a single timestamp for the whole deployment:

```sh
TS=$(date -u +%Y%m%dT%H%M%SZ)
APP=/home/graham/glon-languages
REPO=/home/graham/repos/glon-acct-r
BK="$APP/backups/acct-r4-$TS"
```

Record:

```sh
cd "$APP"
sha256sum server.glon bin/glon web/version.js web/sw.js \
  deploy/Caddyfile.template glon-languages.service > /tmp/acct-r4-before.sha
sudo sha256sum /etc/caddy/Caddyfile \
  /etc/systemd/system/glon-languages.service \
  /etc/systemd/system/glon-languages-caddy.service \
  >> /tmp/acct-r4-before.sha
systemctl is-active glon-languages.service glon-languages-caddy.service glon-authoring.service
curl -s -o /dev/null -w 'authoring health %{http_code}\n' \
  http://127.0.0.1:8444/api/authoring/health
find data/publishing/lessons -type f | wc -l
sha256sum data/publishing/release.json data/authoring/usage.json
```

If an account database already exists, record its integrity with Python's
SQLite module (the host may not have the `sqlite3` CLI):

```sh
[ -f "$APP/private/accounts.db" ] && python3 - "$APP/private/accounts.db" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
print(c.execute("PRAGMA integrity_check").fetchone()[0])
c.close()
PY
```

---

## 3. Backup before any change

Create a protected backup directory owned by `graham`:

```sh
install -d -m 0700 "$BK"
```

### 3.1 Application data — authoritative content and authoring

This is the data that must not be lost:

```sh
tar -C "$APP" -czf "$BK/data.tar.gz" data
```

This includes `data/publishing` (curriculum, lesson drafts/revisions,
published bundles, audio manifest), `data/authoring`, and the existing TLS
files. Keep the backup private: it contains TLS private-key material.

### 3.2 Web tree and old runtime

```sh
tar -C "$APP" -czf "$BK/web.tar.gz" web
tar -C "$APP" -czf "$BK/bin.tar.gz" bin server.glon run-test.sh
tar -C "$APP" -czf "$BK/deploy.tar.gz" deploy/Caddyfile.template \
  deploy/setup-caddy.sh deploy/rollback-caddy.sh \
  deploy/glon-languages-caddy.service deploy/glon-authoring.service
```

`web.tar.gz` contains the published static site as it is now. Do not include
the `web.bak-*` directories.

### 3.3 Account database, if it already exists

If `private/accounts.db` exists, back it up consistently before touching the
service. Use Python's SQLite backup API (the host may not have the `sqlite3`
CLI):

```sh
if [ -f "$APP/private/accounts.db" ]; then
  install -d -m 0700 "$BK/private"
  python3 - "$APP/private/accounts.db" "$BK/private/accounts.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1])
dst = sqlite3.connect(sys.argv[2])
with dst:
    src.backup(dst)
src.close(); dst.close()
PY
  sha256sum "$BK/private/accounts.db"
fi
```

### 3.4 Caddy and systemd operator files

```sh
sudo cp -a /etc/caddy/Caddyfile "$BK/Caddyfile.system"
sudo cp -a /etc/systemd/system/glon-languages.service "$BK/"
sudo cp -a /etc/systemd/system/glon-languages-caddy.service "$BK/"
sudo cp -a /etc/systemd/system/glon-authoring.service "$BK/"
sudo cp -a "$APP/.env.authoring" "$BK/.env.authoring"
sudo chown graham:graham "$BK/Caddyfile.system" \
  "$BK/glon-languages.service" "$BK/glon-languages-caddy.service" \
  "$BK/glon-authoring.service" "$BK/.env.authoring"
```

Do not copy `.caddy-password` or `.caddy-teacher-password` into the release or
repository. `setup-caddy.sh` reuses them in place. Keep `.env.authoring` only
in the protected backup; it contains the authoring worker's credentials.

### 3.5 Verify backups

```sh
cd "$BK"
sha256sum ./*.tar.gz > SHA256SUMS
tar -tzf data.tar.gz >/dev/null
tar -tzf web.tar.gz >/dev/null
tar -tzf bin.tar.gz >/dev/null
tar -tzf deploy.tar.gz >/dev/null
chmod 600 ./*.tar.gz SHA256SUMS Caddyfile.system \
  glon-languages.service glon-languages-caddy.service \
  glon-authoring.service .env.authoring
```

Confirm `data/publishing/content/student/curriculum.json`,
`data/publishing/content/audio/`, and `data/publishing/lessons/` are present
in the archive.

---

## 4. Build and stage the release — production untouched

Do this in the existing repository checkout; do not create another clone or
worktree.

```sh
cd "$REPO"
git merge-base --is-ancestor d8b4f35 HEAD   # must succeed
make glon MODULES=http,sec,sqlite,loop MEM_PROFILE=server
make acct-r4-test
```

If SQLite is not in the default system prefix, pass `SQLITE_CFLAGS` and
`SQLITE_LIBS` to both make commands.

### 4.1 Build the staging tree that must pass the checks

Build a staging web tree from the current published tree. This reads production
`web/` but writes only to `/var/tmp`:

```sh
STAGE="/var/tmp/glon-languages-acct-r4-$TS"
sh integrations/glon-languages/install-staging.sh "$APP" "$STAGE"
```

### 4.2 Create the release directory

Create the runtime and deployment part of the release:

```sh
REL="$APP/releases/acct-r4-$TS"
install -d -m 0755 "$REL/bin" "$REL/deploy" "$REL/evidence"
cp glon "$REL/bin/glon"
cp -a glon-lib "$REL/bin/glon-lib"
cp modules/web.glon "$REL/bin/glon-lib/web.glon"
cp apps/glon-languages-accounts/app.glon "$REL/accounts.glon"
cp integrations/glon-languages/patches/Caddyfile.template.patch "$REL/deploy/"
cp integrations/glon-languages/patches/sw.js.patch "$REL/deploy/"
cp integrations/glon-languages/patches/index.html.patch "$REL/deploy/"
cp integrations/glon-languages/patches/app.js.patch "$REL/deploy/"
cp integrations/glon-languages/patches/classroom-index.html.patch "$REL/deploy/"
cp "$APP/deploy/Caddyfile.template" "$REL/deploy/Caddyfile.template"
patch -p1 -d "$REL" < "$REL/deploy/Caddyfile.template.patch"
```

### 4.3 Build the final static release tree

The patches do not create `cloud.js` or `classroom/progress.html`; both are new
files and must be copied into the final tree. Build the static tree in the same
order as `install-staging.sh`:

```sh
cp -a "$APP/web" "$REL/web.live"
cp integrations/glon-languages/student/cloud.js \
  "$REL/web.live/student/cloud.js"
cp integrations/glon-languages/classroom/progress.html \
  "$REL/web.live/classroom/progress.html"
patch -p1 -d "$REL/web.live" < "$REL/deploy/index.html.patch"
patch -p1 -d "$REL/web.live" < "$REL/deploy/app.js.patch"
patch -p1 -d "$REL/web.live" < "$REL/deploy/classroom-index.html.patch"
patch -p1 -d "$REL/web.live" < "$REL/deploy/sw.js.patch"
```

Before the build version is bumped, the release tree must be byte-identical to
the staging tree that passed the checks:

```sh
diff -qr "$STAGE/web" "$REL/web.live"   # must print nothing
```

Confirm the integration files are actually present in the final tree:

```sh
test -f "$REL/web.live/student/cloud.js"
test -f "$REL/web.live/classroom/progress.html"
grep -q 'startsWith("/api/")' "$REL/web.live/sw.js"
grep -q 'window.Cloud' "$REL/web.live/student/app.js"
grep -q 'cloud.js' "$REL/web.live/student/index.html"
```

### 4.4 Bump the static build version

The service worker caches `app.js` and other versioned assets. Bump the build
version so existing browsers fetch the patched `app.js`, `cloud.js` and
`sw.js`:

```sh
NEW="20261207-acct-r4"
find "$REL/web.live" -type f \( -name '*.html' -o -name '*.js' \) -print0 |
  xargs -0 sed -i "s/20261204-54/$NEW/g"
# Explicitly version the new adapter in the release index:
sed -i 's#<script src="cloud.js"></script>#<script src="cloud.js?v='"$NEW"'"></script>#' \
  "$REL/web.live/student/index.html"
```

Verify the version bump and non-JavaScript content:

```sh
grep -R "20261204-54" "$REL/web.live" --include='*.html' --include='*.js' | head
grep -R "cloud.js?v=$NEW" "$REL/web.live/student/index.html"
grep -n "__GLON_BUILD__" "$REL/web.live/version.js"
grep -n "const VERSION" "$REL/web.live/sw.js"
# Curriculum, bundles, audio and other non-HTML/JS files must be unchanged:
diff -qr --exclude='*.html' --exclude='*.js' "$APP/web" "$REL/web.live"
```

`style.css` may still contain the old font query (`?v=20261204-54`). The font
file itself is unchanged, and `style.css` is not part of the HTML/JS install,
so this is harmless.

The final installed tree is `$REL/web.live`; there is no separate `$REL/web`
tree.

### 4.5 Run the staging checks

Run the staging Caddy/browser checks against the final package: backend
`$REL/accounts.glon`, web root `$REL/web.live`, and the rendered
`$REL/deploy/Caddyfile.template`, with a fresh staging database. Retain the
logs in `$REL/evidence/`. The checks must include the browser
login/lesson/review/logout/restore flow and the authoring checks in section 7.
If an earlier browser run used `$STAGE/web`, repeat the flow once against
`$REL/web.live` so the version-bumped tree is the one that was exercised.

For a high-port staging run, copy `$REL/accounts.glon` to a temporary file and
change `http/listen 8443` to the staging port, and render the Caddy template
with the same staging backend URL. Do not edit the release files themselves.

**Do not copy the staging tree wholesale over production.** Production contains
current published content.

---

## 5. Prepare the new service unit — production untouched

Save the unit shown below as `$REL/glon-languages.service`; do not install it
yet.

Install the new app as a **separate file**, keeping `server.glon` intact for
rollback:

```text
$APP/accounts.glon       new account/progress application
$APP/bin/glon            new canonical binary
$APP/bin/glon-lib/       new libraries, including web.glon
$APP/private/            accounts.db and backups, mode 0700
```

Draft service unit (do not install until approval):

```ini
[Unit]
Description=Glon Languages accounts and progress
After=network.target

[Service]
Type=simple
User=graham
WorkingDirectory=/home/graham/glon-languages/private
UMask=0077
ExecStart=/home/graham/glon-languages/bin/glon \
  --http-bridge --host-bridge native \
  --http-cert /home/graham/glon-languages/data/combined.pem \
  --http-root /home/graham/glon-languages/web \
  --http-bind 127.0.0.1 \
  --http-max-body 65536 \
  --io-root /home/graham/glon-languages/private \
  --allow-file-read --allow-file-write \
  /home/graham/glon-languages/bin/glon-lib/web.glon \
  /home/graham/glon-languages/accounts.glon
Restart=on-failure
RestartSec=2

[Install]
WantedBy=multi-user.target
```

Create the private directory with restrictive permissions:

```sh
install -d -m 0700 -o graham -g graham "$APP/private"
```

`server.glon`, the old `bin/glon` and old `bin/glon-lib` stay in place until
rollback is no longer needed.

---

## 6. Deploy, only after explicit approval

### 6.1 Install runtime and service

```sh
# Keep old files backed up; install new ones atomically.
cp "$REL/bin/glon" "$APP/bin/glon.new"
chmod 755 "$APP/bin/glon.new"
mv "$APP/bin/glon.new" "$APP/bin/glon"
cp -a "$REL/bin/glon-lib/." "$APP/bin/glon-lib/"
cp "$REL/accounts.glon" "$APP/accounts.glon"
sudo install -m 0644 "$REL/glon-languages.service" \
  /etc/systemd/system/glon-languages.service
sudo systemctl daemon-reload
sudo systemctl restart glon-languages.service
systemctl is-active glon-languages.service
```

The backend must remain loopback-only. Do not expose port 8443.

### 6.2 Install static integration and preserve content

Copy only HTML and JavaScript from the release copy; this includes the patched
app, `cloud.js`, `classroom/progress.html`, the patched service worker and the
version bumps. It deliberately excludes `curriculum.json`, bundles, audio,
authoring content and publishing data. This host has no `rsync`, so use `tar`
with a file list:

```sh
cd "$REL/web.live"
find . -type f \( -name '*.html' -o -name '*.js' \) -print0 |
  tar --null -cf - -T - | tar -C "$APP/web" -xf -
```

Then confirm the two new files are installed and the integration is active:

```sh
test -f "$APP/web/student/cloud.js"
test -f "$APP/web/classroom/progress.html"
grep -q 'startsWith("/api/")' "$APP/web/sw.js"
grep -q 'window.Cloud' "$APP/web/student/app.js"
grep -q 'cloud.js?v=' "$APP/web/student/index.html"
```

Do not copy `curriculum.json`, `bundles/`, `audio/`, `authoring/` or
`data/publishing/`.

Then run the existing GL-OPS-1 overlay; `data/publishing` remains
authoritative:

```sh
cd "$APP"
python3 tools/sync-content.py
```

Verify `web/deploy-meta.json` and `data/publishing/sync-status.json` show
`status: synced`.

### 6.3 Install the Caddy teacher route

Install the prepared template and render it. `setup-caddy.sh` reuses the
existing password files and writes `/etc/caddy/Caddyfile`:

```sh
# Keep the old template already in $BK/deploy.tar.gz.
cp "$REL/deploy/Caddyfile.template" "$APP/deploy/Caddyfile.template"
sudo ./deploy/setup-caddy.sh
```

The template sets `admin off`. Therefore `caddy reload` (and the service unit's
`ExecReload`) cannot reach an admin endpoint and `systemctl reload` will fail.
`setup-caddy.sh` also uses `systemctl enable --now`, which does not restart an
already-running Caddy. A validated **restart** is required.

Validate the newly rendered configuration before replacing the running
process. If it is invalid, restore the previous file and restart with it, then
stop the deployment:

```sh
if ! sudo /home/graham/.local/bin/caddy validate \
    --config /etc/caddy/Caddyfile --adapter caddyfile; then
  echo "new Caddyfile is invalid; restoring previous configuration" >&2
  sudo cp -a "$BK/Caddyfile.system" /etc/caddy/Caddyfile
  sudo systemctl restart glon-languages-caddy.service
  exit 1
fi
```

Restart, then check the unit is active:

```sh
sudo systemctl restart glon-languages-caddy.service
systemctl is-active glon-languages-caddy.service
```

If the restart fails, restore the previous configuration and restart again:

```sh
if ! systemctl is-active --quiet glon-languages-caddy.service; then
  sudo cp -a "$BK/Caddyfile.system" /etc/caddy/Caddyfile
  sudo systemctl restart glon-languages-caddy.service
  systemctl is-active glon-languages-caddy.service
fi
```

The template contains:

```caddy
request_header -X-Glon-Teacher
...
handle /api/teacher/* {
    basic_auth bcrypt { ... teacher ... }
    reverse_proxy https://127.0.0.1:8443 {
        header_up X-Glon-Teacher "1"
        header_up -X-Forwarded-For
        transport http {
            tls_insecure_skip_verify
        }
    }
}
```

Do not run `rollback-caddy.sh` for this deployment; it removes Caddy rather
than restoring the previous configuration.

---

## 7. Post-deploy verification

1. Health:

```sh
curl -sk -u canto:PASSWORD https://canto.tungjung.nz/student/ -o /dev/null -w '%{http_code}\n'
curl -sk -u canto:PASSWORD https://canto.tungjung.nz/student/curriculum.json -o /dev/null -w '%{http_code}\n'
curl -sk -u canto:PASSWORD https://canto.tungjung.nz/bundles/progressive-cur-routine.glon -o /dev/null -w '%{http_code}\n'
curl -sk -u canto:PASSWORD https://canto.tungjung.nz/audio/canto-first-greeting-1.wav -o /dev/null -w '%{http_code}\n'
```

2. Teacher isolation:

```sh
# all must be 401
curl -sk -u canto:PASSWORD -H 'X-Glon-Teacher: 1' \
  https://canto.tungjung.nz/api/teacher/progress -o /dev/null -w '%{http_code}\n'
curl -sk -H 'X-Glon-Teacher: 1' \
  https://canto.tungjung.nz/api/teacher/progress -o /dev/null -w '%{http_code}\n'
for p in /api//teacher/progress /API/teacher/progress \
         /api/teacher%2Fprogress /api/x/../teacher/progress \
         /api/teacher/progress/ /student/../api/teacher/progress; do
  curl -sk -u canto:PASSWORD -H 'X-Glon-Teacher: 1' \
    "https://canto.tungjung.nz$p" -o /dev/null -w "$p %{http_code}\n"
done
# teacher only: 200
curl -sk -u teacher:PASSWORD \
  https://canto.tungjung.nz/api/teacher/progress -o /dev/null -w '%{http_code}\n'
```

3. Authoring API and teacher interface (read-only):

```sh
# Teacher must get 200 with the real worker's JSON.
curl -sk -u teacher:PASSWORD -o /tmp/authoring-health.json -w '%{http_code}\n' \
  https://canto.tungjung.nz/api/authoring/health
curl -sk -u teacher:PASSWORD -o /tmp/authoring-lessons.json -w '%{http_code}\n' \
  https://canto.tungjung.nz/api/authoring/lessons
curl -sk -u teacher:PASSWORD -o /dev/null -w '%{http_code}\n' \
  https://canto.tungjung.nz/api/authoring/units
# Student must get 401 on the API and on the authoring page.
curl -sk -u canto:PASSWORD -o /dev/null -w '%{http_code}\n' \
  https://canto.tungjung.nz/api/authoring/health
curl -sk -u teacher:PASSWORD -o /dev/null -w '%{http_code}\n' \
  https://canto.tungjung.nz/author/
curl -sk -u canto:PASSWORD -o /dev/null -w '%{http_code}\n' \
  https://canto.tungjung.nz/author/
python3 - <<'PY'
import json
h = json.load(open("/tmp/authoring-health.json"))
assert h.get("ok") is True and h.get("service") == "glon-authoring", h
l = json.load(open("/tmp/authoring-lessons.json"))
assert isinstance(l.get("lessons"), list), l
print("authoring API OK:", len(l["lessons"]), "lessons")
PY
```

Expected: health/lessons/units **200** for the teacher and **401** for the
student; `/author/` **200** for the teacher and **401** for the student.

Prove that the accounts application does not intercept the authoring API and
that the worker remains protected:

```sh
# Direct loopback to the accounts app: it must not own /api/authoring/*.
curl -sk -o /dev/null -w '%{http_code}\n' \
  https://127.0.0.1:8443/api/authoring/health       # expect 404

# Direct loopback to the worker without Caddy's internal header: expect 403.
curl -s -o /dev/null -w '%{http_code}\n' \
  http://127.0.0.1:8444/api/authoring/lessons
```

`/api/authoring/*` is matched by Caddy before the generic Glon handler and is
proxied directly to the unchanged `glon-authoring.service` on port 8444;
`accounts.glon` only handles the account/session/progress routes. `/author/`
is served as a static file by the Glon `--http-root`, not by an accounts route.
Do not run lesson generation or publish during acceptance; that would change
authoring data.

4. Actual application:
   - log in with a pilot student account;
   - complete one real Cantonese lesson;
   - perform one daily review;
   - log in in a second browser and confirm lesson completion, position, SRS
     items and review history;
   - open `/classroom/progress.html` with the teacher account and confirm the
     student's completion.

5. Data:

```sh
cd "$APP"
python3 tools/sync-content.py    # idempotent overlay; no content replacement
sha256sum data/publishing/content/student/curriculum.json
find data/publishing/content/audio -type f | wc -l
find data/publishing/lessons -type f | wc -l
sha256sum data/publishing/release.json data/authoring/usage.json
```

Compare against the pre-deployment values recorded before the change. The
`sync-content.py` overlay reads `data/publishing` and writes `web/`; it does not
replace curriculum, lessons, audio, bundles or authoring data.

---

## 8. Rollback

Rollback is for a failed deployment, not for normal content publishing.

1. Stop the new backend and proxy:

```sh
sudo systemctl stop glon-languages.service glon-languages-caddy.service
```

2. Restore old runtime and service unit:

```sh
cd "$APP"
# old bin and server.glon are in $BK/bin.tar.gz
tar -xzf "$BK/bin.tar.gz" -C "$APP"
sudo cp -a "$BK/glon-languages.service" \
  /etc/systemd/system/glon-languages.service
sudo systemctl daemon-reload
sudo systemctl start glon-languages.service
systemctl is-active glon-languages.service
```

3. Restore old static files from `web.tar.gz` only if the web deployment must
   be undone. Do not restore over `data/` or `data/publishing` if teacher
   authoring changed after the deployment; restore only runtime/static files.
   The archive restores the old files but does not delete files added by the
   release, so remove the two integration-only files explicitly:

   ```sh
   tar -xzf "$BK/web.tar.gz" -C "$APP"
   rm -f "$APP/web/student/cloud.js" "$APP/web/classroom/progress.html"
   ```

   After restoring `web`, re-run the authoritative content overlay:

   ```sh
   python3 tools/sync-content.py
   ```

4. Restore the previous deploy template and Caddyfile, validate, then restart
   (the template sets `admin off`, so reload is not available):

```sh
tar -xzf "$BK/deploy.tar.gz" -C "$APP"
sudo cp -a "$BK/Caddyfile.system" /etc/caddy/Caddyfile
sudo /home/graham/.local/bin/caddy validate \
  --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl restart glon-languages-caddy.service
systemctl is-active glon-languages-caddy.service
```

If validation fails, stop and inspect the restored file; do not restart.

5. Keep `$APP/private/accounts.db` and its backup. Do not delete student
   account data during rollback; it may be needed for retry or audit.

6. Verify old site and authoring service:

```sh
curl -sk -u canto:PASSWORD https://canto.tungjung.nz/student/ -o /dev/null -w '%{http_code}\n'
curl -sk -u teacher:PASSWORD https://canto.tungjung.nz/author/ -o /dev/null -w '%{http_code}\n'
curl -sk -u teacher:PASSWORD https://canto.tungjung.nz/api/authoring/health -o /dev/null -w '%{http_code}\n'
curl -sk -u canto:PASSWORD https://canto.tungjung.nz/audio/canto-first-greeting-1.wav -o /dev/null -w '%{http_code}\n'
systemctl is-active glon-languages.service glon-languages-caddy.service glon-authoring.service
```

Expected: student and teacher pages **200**, authoring health **200** with the
teacher account, audio **200**, and all three services active.

If the rollback needs to remove Caddy entirely and return to SSH-tunnel-only
access, use `deploy/rollback-caddy.sh`; that is a separate, more drastic
rollback and is not required for an application rollback.

---

## 9. What must not be lost

- `data/publishing/content/student/curriculum.json`
- `data/publishing/content/bundles/`
- `data/publishing/content/audio/`
- `data/publishing/lessons/` and teacher drafts/revisions
- `data/authoring/`
- `glon-authoring.service` and `.env.authoring`
- existing web lessons, audio, classroom and authoring assets
- existing browser-local learner profiles and spaced-repetition state
- existing account database, if one has already been created

Backups are the recovery path. No production data is deleted or overwritten
by the deployment procedure itself.

---

## 10. Verification performed for this procedure

Date: 2026-12-07. All checks were run in `/var/tmp` staging on high ports
`9445`/`9446`; production was not restarted, modified or deployed.

- **Release package.** A release built with the commands above was
  byte-identical to a fresh `install-staging.sh` tree before the build-version
  bump (`diff -qr` printed nothing). After the bump, only HTML/JS files
  differed; `curriculum.json`, bundles, audio and all other non-HTML/JS files
  were identical. The release contains `web.live/student/cloud.js` and
  `web.live/classroom/progress.html`.
- **Content.** `student/curriculum.json` hash `0a6db3d8…c9b99`, lesson bundle
  hash `581608d0…be22`, and 486 audio files were unchanged.
- **Caddy.** `caddy reload` against the running staging instance failed with
  `dial tcp [::1]:2019: connect: connection refused`, confirming `admin off`
  makes reload invalid. `caddy validate` plus `systemctl`-equivalent restart
  served the site correctly.
- **Teacher isolation.** Student + `X-Glon-Teacher: 1`, anonymous + header, and
  all tested path variants returned `401`; teacher credentials returned `200`.
- **Browser, final bumped package.** UI login/first-profile migration, real
  lesson completion, daily review rating, SQLite persistence, logout,
  second-browser completion/position/SRS/history restore, teacher progress
  page, and no page errors: all passed.
- **Authoring.** Through Caddy as teacher: `/api/authoring/health`,
  `/api/authoring/lessons`, and `/api/authoring/units` returned `200` with real
  JSON; `/author/` returned `200`. As student: the API and page returned `401`.
  Direct loopback to the accounts app returned `404` for
  `/api/authoring/health`; direct loopback to the worker without
  `X-Glon-Authoring` returned `403`.
- **Rollback rehearsal.** Backups were created and listed; the old runtime and
  web tree were restored; the restored web tree was identical to the current
  published tree; the old Glon binary and `server.glon` hashes matched; the
  previous Caddyfile validated and restarted. Old `/student/`,
  `/author/`, curriculum, bundle, audio, and `/api/authoring/health` all
  returned `200` with the correct account. The account database was retained.

These results describe the staging rehearsal. Production verification in
section 7 is still required after an approved deployment.

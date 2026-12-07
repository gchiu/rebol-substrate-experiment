# ACCT-R4 deployment procedure — preserve the Cantonese site and data

Status: **procedure only. Nothing below has been run against production.**
Use the tested integration at `d8b4f35` (canonical runtime `7979586a`).
No runtime or Glon Languages rebuild is part of this procedure.

Target site: `/home/graham/glon-languages`
Target host: the existing development VPS
Production Caddy: v2.11.9, `/etc/caddy/Caddyfile`, `glon-languages-caddy.service`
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
systemctl is-active glon-languages.service glon-languages-caddy.service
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
sudo chown graham:graham "$BK/Caddyfile.system" \
  "$BK/glon-languages.service" "$BK/glon-languages-caddy.service"
```

Do not copy `.caddy-password` or `.caddy-teacher-password` into the release or
repository. `setup-caddy.sh` reuses them in place.

### 3.5 Verify backups

```sh
cd "$BK"
sha256sum ./*.tar.gz > SHA256SUMS
tar -tzf data.tar.gz >/dev/null
tar -tzf web.tar.gz >/dev/null
tar -tzf bin.tar.gz >/dev/null
tar -tzf deploy.tar.gz >/dev/null
chmod 600 ./*.tar.gz SHA256SUMS Caddyfile.system \
  glon-languages.service glon-languages-caddy.service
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

Create a release directory under the application:

```sh
REL="$APP/releases/acct-r4-$TS"
install -d -m 0755 "$REL/bin" "$REL/web/student" "$REL/web/classroom" "$REL/deploy"
cp glon "$REL/bin/glon"
cp -a glon-lib "$REL/bin/glon-lib"
cp modules/web.glon "$REL/bin/glon-lib/web.glon"
cp apps/glon-languages-accounts/app.glon "$REL/accounts.glon"
cp integrations/glon-languages/student/cloud.js "$REL/web/student/cloud.js"
cp integrations/glon-languages/classroom/progress.html "$REL/web/classroom/progress.html"
cp integrations/glon-languages/patches/Caddyfile.template.patch "$REL/deploy/"
cp integrations/glon-languages/patches/sw.js.patch "$REL/deploy/"
cp integrations/glon-languages/patches/index.html.patch "$REL/deploy/"
cp integrations/glon-languages/patches/app.js.patch "$REL/deploy/"
cp integrations/glon-languages/patches/classroom-index.html.patch "$REL/deploy/"
cp "$APP/deploy/Caddyfile.template" "$REL/deploy/Caddyfile.template"
patch -p1 -d "$REL" < "$REL/deploy/Caddyfile.template.patch"
```

Build a staging web tree from the current published tree and apply the
integration. This reads production `web/` but writes only to `/var/tmp`:

```sh
sh integrations/glon-languages/install-staging.sh \
  "$APP" "/var/tmp/glon-languages-acct-r4-$TS"
```

Run the staging Caddy/browser checks against that tree, with a fresh staging
database, and retain the logs in `$REL/evidence/`.

**Do not copy the staging tree wholesale over production.** Production
contains current published content.

### 4.1 Apply the integration to a release copy of the current web tree

```sh
cp -a "$APP/web" "$REL/web.live"
patch -p1 -d "$REL/web.live" < "$REL/deploy/index.html.patch"
patch -p1 -d "$REL/web.live" < "$REL/deploy/app.js.patch"
patch -p1 -d "$REL/web.live" < "$REL/deploy/classroom-index.html.patch"
patch -p1 -d "$REL/web.live" < "$REL/deploy/sw.js.patch"
```

Check the release copy changed only expected static files:

```sh
diff -qr "$APP/web" "$REL/web.live" | sed -n '1,120p'
```

Confirm curriculum, bundles, audio and authoring paths did not change.

### 4.2 Bump the static build version

The service worker caches `app.js` and other versioned assets. Bump the build
version so existing browsers fetch the patched `app.js` and `cloud.js`:

```sh
NEW="20261207-acct-r4"
find "$REL/web.live" -type f \( -name '*.html' -o -name '*.js' \) -print0 |
  xargs -0 sed -i "s/20261204-54/$NEW/g"
# Explicitly version the new adapter in the release index:
sed -i 's#<script src="cloud.js"></script>#<script src="cloud.js?v='"$NEW"'"></script>#' \
  "$REL/web.live/student/index.html"
```

Verify:

```sh
grep -R "20261204-54" "$REL/web.live" | head
grep -R "cloud.js?v=$NEW" "$REL/web.live/student/index.html"
grep -n "__GLON_BUILD__" "$REL/web.live/version.js"
grep -n "const VERSION" "$REL/web.live/sw.js"
```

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

Copy only HTML and JavaScript from the release copy; this includes the
patched app, cloud adapter, service worker and version bumps. It deliberately
excludes `curriculum.json`, bundles, audio, authoring content and publishing
data:

```sh
rsync -a --include='*/' --include='*.html' --include='*.js' --exclude='*' \
  "$REL/web.live/" "$APP/web/"
```

If `rsync` is unavailable, copy the files reported by
`diff -qr "$APP/web" "$REL/web.live"` that end in `.html` or `.js`.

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

Install the prepared template, then render/reload it:

```sh
# Keep the old template already in $BK/deploy.tar.gz.
cp "$REL/deploy/Caddyfile.template" "$APP/deploy/Caddyfile.template"
sudo ./deploy/setup-caddy.sh
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload glon-languages-caddy.service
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

Validate before reloading. If your Caddy unit has no reload action, use:

```sh
sudo /home/graham/.local/bin/caddy reload \
  --config /etc/caddy/Caddyfile --adapter caddyfile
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

3. Actual application:
   - log in with a pilot student account;
   - complete one real Cantonese lesson;
   - perform one daily review;
   - log in in a second browser and confirm lesson completion, position, SRS
     items and review history;
   - open `/classroom/progress.html` with the teacher account and confirm the
     student's completion.

4. Data:

```sh
cd "$APP"
python3 tools/sync-content.py    # idempotent overlay; no content replacement
sha256sum data/publishing/content/student/curriculum.json
find data/publishing/content/audio -type f | wc -l
```

Compare against the pre-deployment values recorded before the change.

---

## 8. Rollback

Rollback is for a failed deployment, not for normal content publishing.

1. Stop the new backend:

```sh
sudo systemctl stop glon-languages.service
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
   After restoring `web`, re-run the authoritative content overlay:

   ```sh
   python3 tools/sync-content.py
   ```

4. Restore the previous deploy template and Caddyfile, then reload:

```sh
tar -xzf "$BK/deploy.tar.gz" -C "$APP"
sudo cp -a "$BK/Caddyfile.system" /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload glon-languages-caddy.service
```

5. Keep `$APP/private/accounts.db` and its backup. Do not delete student
   account data during rollback; it may be needed for retry or audit.

6. Verify old site:

```sh
curl -sk -u canto:PASSWORD https://canto.tungjung.nz/student/ -o /dev/null -w '%{http_code}\n'
curl -sk -u teacher:PASSWORD https://canto.tungjung.nz/author/ -o /dev/null -w '%{http_code}\n'
```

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
- existing web lessons, audio, classroom and authoring assets
- existing browser-local learner profiles and spaced-repetition state
- existing account database, if one has already been created

Backups are the recovery path. No production data is deleted or overwritten
by the deployment procedure itself.

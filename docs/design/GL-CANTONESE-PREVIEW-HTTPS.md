# GL-CANTONESE-PREVIEW-HTTPS — trusted preview hosting

Date: 2026-12-08
Status: **investigation and proposal only.** No production Caddy configuration
was changed.

Current preview: **https://160.30.240.168:9466/student/** (self-signed,
basic auth `canto` / `test`).
Production: **https://canto.tungjung.nz/** (trusted Let's Encrypt certificate).
Accounts staging: **https://160.30.240.168:9456/** (untouched).

---

## 1. Inspection findings

### Production TLS and DNS

- `canto.tungjung.nz` resolves to `160.30.240.168`.
- The certificate is issued by Let's Encrypt (`YE1`) and is valid until
  2027-03-03.
- Its SAN contains **only** `canto.tungjung.nz`; it does not cover a subdomain.
- DNS is hosted at `ns1.hosts.net.nz` / `ns2.hosts.net.nz`.
- `preview.canto.tungjung.nz` currently has no A/AAAA record.
- Caddy listens on `:80` and `:443`; HTTP redirects to HTTPS, so HTTP-01
  issuance is available.

The production Caddy configuration is `/etc/caddy/Caddyfile`, mode `600
root:root`, run by `glon-languages-caddy.service`. It could not be read as the
normal user. The proposal below is an **additive site block** and must be
reviewed against the actual file before applying.

### Current preview

- `glon-fsi-preview.service` runs a separate Caddy process on `:9466`.
- Root: `/var/tmp/glon-fsi-intermediate-preview-web`.
- Authentication: Caddy basic auth, user `canto`, password `test`.
- All checked resources return 200: student page, `app.js`, `learner.js`,
  `scheduler.js`, curriculum, `version.js`, `register-sw.js`, `sw.js`,
  `style.css`, `host.js`, `preview.html`, lexicon, language profiles,
  script map, audio manifest, a lesson bundle, a character file, the font and
  `glon.wasm`.
- The preview student app does **not** load `cloud.js`; it is a static local
  app with no `/api` calls.

### Why path-based hosting at `/preview/student/` is not safe

`https://canto.tungjung.nz/preview/student/` is the **same origin** as
production. The application assumes origin-root hosting in several places:

| Mechanism | Current behaviour | Same-origin path problem |
|---|---|---|
| Service worker | `register-sw.js` registers `/sw.js` with scope `/` | A preview page would register the production SW and control production pages; cache keys are root-based |
| CacheStorage | `glon-static-<build>` | Same origin cache namespace as production |
| localStorage | `glon-l3-profiles-v1`, `glon-l3-active-v1`, cloud keys | Preview and production would overwrite each other's learner profiles |
| sessionStorage | lesson meta keys | Same origin |
| Cookies | Cloud session cookie is origin/path-scoped | Preview and production sessions would collide if cloud is added |
| API | client uses absolute `/api/...` | Would call the production accounts API |
| Assets | `../version.js`, `../lexicon.json`, `/sw.js` | Some resolve under `/preview/`, some at origin root |

Making this safe would require a configurable base path, an API prefix,
namespaced storage keys, path-scoped cookies, a preview-only service-worker
scope/cache name and changes to the lesson/asset URL construction. That is a
substantial application change for a hosting task.

**Recommendation: use a separate subdomain, not a same-origin path.**

## 2. Recommended URL

```text
https://preview.canto.tungjung.nz/student/
```

The subdomain is a separate origin, so localStorage, sessionStorage, cookies,
IndexedDB, service workers and CacheStorage are isolated automatically. The
preview app needs no code change; `/student/` is its existing root-relative
layout.

The `/preview/` path suffix is unnecessary on a dedicated preview subdomain.
If a link with `/preview/student/` must keep working, add a redirect on the
subdomain:

```caddyfile
redir /preview/student/ /student/ permanent
```

## 3. Certificate

The exact existing certificate cannot be reused for a new hostname because its
SAN is only `canto.tungjung.nz`. Caddy will obtain a **separate trusted
Let's Encrypt certificate** for `preview.canto.tungjung.nz` using the same
automatic HTTPS mechanism and issuer. This is the normal Caddy behaviour and
requires no manual certbot commands.

If the requirement is literally the same certificate file, the only options
are:

1. reissue the certificate with `preview.canto.tungjung.nz` in its SAN (or a
   wildcard `*.canto.tungjung.nz`, which normally needs a DNS-01 challenge); or
2. keep the preview on a distinct **port** origin, for example
   `https://canto.tungjung.nz:9466/student/`, which reuses the exact
   `canto.tungjung.nz` certificate and isolates storage by port.

The subdomain is the cleaner long-term option.

## 4. DNS change (Graham)

At the Hosts.net.nz DNS control panel for `tungjung.nz`, add:

```text
Type:  A
Name:  preview.canto
Value: 160.30.240.168
TTL:   300
```

Some panels expect the name as `preview.canto.tungjung.nz` with the zone
`tungjung.nz`; use the form the panel shows. Do not proxy the record through a
third-party CDN unless HTTP-01 is disabled and DNS-01 is configured.

Verify from the server:

```sh
dig +short A preview.canto.tungjung.nz
# expected: 160.30.240.168
```

## 5. Exact Caddy change (after approval)

Inspect the root-only production Caddyfile first:

```sh
sudo sed -n '1,260p' /etc/caddy/Caddyfile
```

Back it up:

```sh
sudo cp -a /etc/caddy/Caddyfile \
  "/etc/caddy/Caddyfile.pre-preview-$(date -u +%Y%m%dT%H%M%SZ)"
```

Append this site block at the end of `/etc/caddy/Caddyfile`:

```caddyfile

preview.canto.tungjung.nz {
    encode gzip

    basic_auth {
        canto $2a$14$tvkB1ryN9vmLgFeBAP/V0.0OLrSGOHzSBhQDQS/t6HoGndGremLf6
    }

    root * /var/tmp/glon-fsi-intermediate-preview-web
    file_server
}
```

The bcrypt value is the existing `canto` / `test` credential used by the
preview. If the password must be different, generate a new hash with:

```sh
/home/graham/.local/bin/caddy hash-password --plaintext 'new-password'
```

Use a root-owned copy of the preview tree if `/var/tmp` cleanup is a concern.
The current preview root is used as-is to avoid duplicating the application.

Validate before reloading:

```sh
sudo /home/graham/.local/bin/caddy validate \
  --config /etc/caddy/Caddyfile --adapter caddyfile
```

Reload the existing production Caddy process (this does not restart the
accounts Caddy on 9456):

```sh
sudo systemctl reload glon-languages-caddy
```

If reload is unavailable:

```sh
sudo systemctl restart glon-languages-caddy
```

Caddy will obtain the trusted certificate for the new hostname after DNS
resolves and port 80 is reachable.

## 6. Verification

```sh
# unauthenticated: 401
curl -I https://preview.canto.tungjung.nz/student/

# authenticated: 200
curl -I -u canto:test https://preview.canto.tungjung.nz/student/

# certificate trust and SAN
echo | openssl s_client \
  -connect preview.canto.tungjung.nz:443 \
  -servername preview.canto.tungjung.nz 2>/dev/null |
  openssl x509 -noout -issuer -subject -ext subjectAltName

# key resources
for p in student/ student/app.js student/learner.js student/curriculum.json \
         version.js register-sw.js sw.js style.css host.js preview.html \
         lexicon.json language-profiles.json script-map.json \
         audio/manifest.json bundles/fsi-01-day-01.glon \
         characters/data/4F60.json fonts/VF-Canto-Large_monochrome.ttf \
         glon.wasm; do
  printf '%s ' "$p"
  curl -sk -u canto:test -o /dev/null -w '%{http_code}\n' \
    "https://preview.canto.tungjung.nz/$p"
done

# production and accounts staging must remain healthy
curl -I https://canto.tungjung.nz/student/
curl -I -u canto:test https://160.30.240.168:9456/student/
```

Browser isolation check:

```js
// On https://canto.tungjung.nz/student/
localStorage.getItem("glon-l3-profiles-v1")

// On https://preview.canto.tungjung.nz/student/
localStorage.getItem("glon-l3-profiles-v1")
```

The values are separate. The preview service worker registers `/sw.js` on the
preview origin only; production keeps its own service worker and cache.

## 7. Rollback

```sh
sudo cp -a /etc/caddy/Caddyfile.pre-preview-<timestamp> /etc/caddy/Caddyfile
sudo systemctl reload glon-languages-caddy
```

Use `sudo journalctl -u glon-languages-caddy -n 100 --no-pager` if certificate
issuance or validation fails.

## 8. What is not changed

- No production Caddy configuration was edited or reloaded during this
  investigation.
- The production site and accounts staging on 9456 were not touched.
- The existing preview on 9466 remains available with its self-signed
  certificate until the subdomain is approved and verified.
- No application code was changed.

---

## Authoritative preview root (2026-12-09)

The trusted hostname and the port-9466 preview now share one authoritative
document root:

```text
/var/tmp/glon-fsi-preview-current -> /var/tmp/glon-fsi-preview-releases/<build>
/var/tmp/glon-fsi-intermediate-preview-web -> /var/tmp/glon-fsi-preview-current
/var/tmp/glon-fsi-fsi28-preview-web -> /var/tmp/glon-fsi-preview-current
```

Caddy on 9466 now serves `/var/tmp/glon-fsi-preview-current`. The trusted
hostname's existing root path is a symlink to the same release, so it follows
deployments automatically without changing its authentication.

Deploy a prepared web tree with:

```sh
integrations/glon-languages-card-lessons/tools/deploy-educational-preview.sh \
  /path/to/prepared/web
```

The script atomically creates a release, repoints the shared root, keeps the
last three releases, and verifies the served build identifier, resource
hashes, curriculum lesson count (50) and key lesson/narration resources on
9466. If `PREVIEW_TRUST_AUTH=user:password` is supplied it performs the same
checks through the trusted hostname. The trusted hostname's Basic Auth is not
modified by the script.

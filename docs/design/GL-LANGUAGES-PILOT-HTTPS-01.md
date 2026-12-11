# GL-LANGUAGES-PILOT-HTTPS-01 — learn.tungjung.nz public edge

Date: 2026-12-11
Status: **PASS — public HTTPS operational at learn.tungjung.nz; certificate,
student access, teacher access and upstream TLS verification verified**
Policy: `docs/GLON-LANGUAGES-RELEASE-POLICY.md` (G10 public TLS)
Live classroom upstream: `20261210-srs9-pilot-04` on `127.0.0.1:9456`
Candidate pilot-06: isolated on `9467`; **not promoted**

## 1. DNS and current edge

```text
learn.tungjung.nz  A  160.30.240.168
```

`getent ahosts learn.tungjung.nz` resolves to `160.30.240.168`. Ports 80 and
443 are held by the root edge Caddy:

```text
PID 1181096 root /home/graham/.local/bin/caddy run --config /etc/caddy/Caddyfile
```

`/etc/caddy/Caddyfile` is mode 0600 root:root and cannot be read or changed by
the deployment account. The root Caddy has no admin listener on 2019; it
reloads with `SIGUSR1` (verified on a temporary Caddy with the same signal).
Existing sites (`canto.tungjung.nz`, `preview.canto.tungjung.nz`) present
public Let’s Encrypt certificates, so automatic HTTPS is active.

`https://learn.tungjung.nz/` is now live with a publicly trusted Let’s
Encrypt certificate. Port 80 redirects to HTTPS. The live root edge includes
the Host-header correction described in §2; without it Caddy 2.11.9 rewrites
the upstream Host and the staging site returns 401 for students.

## 2. Prepared edge block

`edge/learn.tungjung.nz.caddy`:

```caddy
# GLON-LEARN-PILOT-EDGE
learn.tungjung.nz {
    encode gzip
    reverse_proxy https://127.0.0.1:9456 {
        header_up Host learn.tungjung.nz
        transport http {
            tls_trusted_ca_certs /etc/caddy/glon-staging-root-ca.crt
            tls_server_name learn.tungjung.nz
        }
    }
}
```

Caddy 2.11.9 rewrites the upstream `Host` to the proxy address. The staging
site uses the Host to select the learn-host route (student paths without the
shared basic auth). `header_up Host learn.tungjung.nz` preserves the original
hostname and is required for the student 200 result. This is a routing/header
fix, not an authentication relaxation.

This **preserves upstream TLS verification**:

- the staging Caddy on 9456 presents a `learn.tungjung.nz` certificate signed
  by the Caddy local CA;
- the root edge trusts that CA only for this upstream;
- `tls_server_name learn.tungjung.nz` verifies the hostname;
- there is no `tls_insecure_skip_verify`.

Live results after the root install and Host correction:

| Check | Result |
|---|---:|
| Public certificate issuer | Let’s Encrypt (`CN=YE1`) |
| Certificate subject / validity | `CN=learn.tungjung.nz`, 2026-12-11 → 2027-03-11 |
| Student, no auth | 200 |
| Teacher page, no auth | 401 |
| Teacher API, no auth | 401 |
| Teacher page, teacher auth | 200 |
| Teacher API, teacher auth | 200 |
| Teacher API with student credential | 401 |
| Build behind the edge | `20261210-srs9-pilot-04` |

Transport verification on the temporary edge remains:

| Test | Result |
|---|---:|
| Trusted staging CA | 200 |
| No staging CA (default trust) | 502, `certificate signed by unknown authority` |

Evidence: `edge-test-results.json` and the live verifier output.

## 3. Canonical sudo install command (reinstall/rollback reference)

The operation is complete. This script remains the canonical way to reinstall
or repair the block; it backs up the root Caddyfile, installs the staging CA,
refuses an existing unmarked `learn.tungjung.nz` block, validates the complete
prospective config, installs it, and sends `SIGUSR1`:

```sh
sudo /var/tmp/glon-card-accounts-stage/edge/install-learn-edge.sh
```

It prints the root Caddyfile backup path and the reloaded PID. It does not
restart the service or touch any other site.

## 4. Exact manual sudo sequence

Use this if the script cannot be run directly. Run the steps in order.

```sh
TS=$(date -u +%Y%m%dT%H%M%SZ)

# 1. Preserve the current root configuration.
sudo install -m 600 /etc/caddy/Caddyfile \
  "/etc/caddy/Caddyfile.pre-glon-learn-${TS}"

# 2. Install the staging CA used only by this upstream transport.
sudo install -m 644 \
  /var/tmp/glon-card-accounts-stage/edge/glon-staging-root-ca.crt \
  /etc/caddy/glon-staging-root-ca.crt

# 3. Build a candidate complete config.
sudo cp /etc/caddy/Caddyfile "/tmp/Caddyfile.glon-learn-${TS}"

# 4. Stop if a learn block already exists without our marker.
sudo grep -n 'learn\.tungjung\.nz' "/tmp/Caddyfile.glon-learn-${TS}" || true

# 5. If and only if there is no existing learn block, append the prepared block.
sudo sh -c "cat /var/tmp/glon-card-accounts-stage/edge/learn.tungjung.nz.caddy \
  >> /tmp/Caddyfile.glon-learn-${TS}"

# 6. Validate the complete prospective config before installing it.
sudo /home/graham/.local/bin/caddy validate \
  --config "/tmp/Caddyfile.glon-learn-${TS}" --adapter caddyfile

# 7. Install the validated config atomically.
sudo install -m 600 "/tmp/Caddyfile.glon-learn-${TS}" /etc/caddy/Caddyfile

# 8. Graceful reload; the root Caddy has no admin endpoint.
sudo pkill -USR1 -f '^/home/graham/.local/bin/caddy run --config /etc/caddy/Caddyfile'
```

If step 4 prints an existing `learn.tungjung.nz` block, do **not** append.
Inspect the block with `sudo sed -n` around that line and replace it with the
prepared block, then continue at step 6. This preserves all other sites.

`caddy validate` may print a deprecation warning for
`tls_trusted_ca_certs`; it remains supported in Caddy 2.11 and the transport
test above verifies its behaviour. A validation error aborts before the live
config is replaced.

## 5. Post-install verification (passed)

The root edge obtained the public certificate through ACME. Issuer check:

```sh
echo | openssl s_client -connect learn.tungjung.nz:443 \
  -servername learn.tungjung.nz 2>/dev/null \
  | openssl x509 -noout -issuer -dates
```

The issuer must be a public CA (for example Let’s Encrypt), **not** “Caddy
Local Authority”. Then run the access verifier (public trust only, reads the
teacher credential privately, does not print it):

```sh
/var/tmp/glon-card-accounts-stage/edge/verify-learn-https.sh
```

Actual result: **all six checks pass**.

```text
student 200
teacher no auth 401
teacher api no auth 401
teacher auth 200
teacher api auth 200
student on teacher api 401
```

The student host does not show the shared staging basic-auth prompt. The
teacher dashboard remains behind the teacher credential.

Current classroom build behind the edge is `20261210-srs9-pilot-04`. It will
change to pilot-06 only after Claude’s final tutorial capture and the gated
deployment; the edge block itself does not change because it always targets
9456.

## 6. Rollback

```sh
sudo install -m 600 /etc/caddy/Caddyfile.pre-glon-learn-<TS> /etc/caddy/Caddyfile
sudo pkill -USR1 -f '^/home/graham/.local/bin/caddy run --config /etc/caddy/Caddyfile'
```

The CA file can remain installed; removing the site block and reloading
restores the previous edge. Existing sites are never rewritten by the normal
install path.

## 7. Pilot-06 coordination

- Public edge target: `127.0.0.1:9456`, the live classroom pilot-04.
- Candidate: `20261211-srs9-pilot-06` on `9467`, isolated; **not promoted**.
- Do not point the public edge at 9467.
- Claude’s final tutorial capture against pilot-06 is still pending. The edge
  work does not alter the candidate, classroom accounts, persistence,
  scheduler or runtime.

## 8. Current status

| Item | Status |
|---|---|
| DNS | PASS — A 160.30.240.168 |
| Prepared block | PASS — syntax/transport tested |
| Upstream TLS verification | PASS — trusted 200, untrusted 502 |
| Student/teacher edge behaviour | PASS on temporary edge |
| Root Caddy install | **PASS** |
| Public 443 certificate | **PASS — Let’s Encrypt** |
| Public access verification | **PASS — six checks** |
| Existing sites | **PASS — canto/preview certificates and redirects intact** |
| Pilot-06 promotion | PENDING tutorial/G13; not changed |

## 9. Records

- Git: this document and `docs/design/pilot-https-01/`.
- OpenViking: `glon-languages/pilot-https-01.md`.
- Root operation remains the only unexecuted step because this account has no
  passwordless sudo.

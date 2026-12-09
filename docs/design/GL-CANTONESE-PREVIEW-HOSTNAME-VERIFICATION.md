# Educational preview hostname verification

Date: 2026-12-09
Trusted hostname: **https://preview.canto.tungjung.nz/student/**
Port preview: **https://160.30.240.168:9466/student/**

---

## 1. DNS and certificate

```text
preview.canto.tungjung.nz → 160.30.240.168
Issuer:  Let's Encrypt (YE1)
Subject: CN=preview.canto.tungjung.nz
SAN:     DNS:preview.canto.tungjung.nz
Valid:   2026-12-09 → 2027-03-09
```

Trusted HTTPS is working.

## 2. Build and content comparison

The trusted hostname's document root was:

```text
/var/tmp/glon-fsi-intermediate-preview-web
```

It was serving the older build **`20261208-srs5`**. It has been replaced with
the latest preview tree and the old root was backed up to:

```text
/var/tmp/glon-fsi-intermediate-preview-web.bak-20261209T093459Z
```

The trusted root and the port-9466 root are now byte-identical:

```text
diff -qr /var/tmp/glon-fsi-fsi28-preview-web \
         /var/tmp/glon-fsi-intermediate-preview-web
(no differences)
```

Key hashes match both roots and the authenticated 9466 response:

```text
version.js                         97f22c80…faca5b
sw.js                              995067cf…2af266
student/curriculum.json            2138e7e6…271b5f
bundles/fsi-original-25-day-01.glon a612b12a…c5ac82c
narration/fsi-original-25-day-01.json 0a30470a…41d06f03
```

Build: **`20261208-fsi25-reference-01`**

## 3. Curriculum and lessons

The trusted root and 9466 both contain:

```text
units    10
lessons  50
default  unit-narration-pilot
```

All 50 lesson bundles returned HTTP 200 on the authenticated port-9466
preview. The trusted root contains the identical bundles.

FSI 25 Session 1:

```text
lesson       fsi-original-25-day-01
cards        40
narration    40 cards
English Han  0
```

New bilingual narration and the four oral modes are present.

## 4. Service worker and manifests

On 9466 with the service worker active:

```text
active cache       glon-static-20261208-fsi25-reference-01
other cache keys   none
controller         /sw.js
curriculum         10 units / 50 lessons
default unit       unit-narration-pilot
```

No stale service-worker cache or outdated curriculum manifest was found on
9466.

## 5. Authentication blocker on the trusted hostname

The trusted hostname currently returns **401** for the documented preview
credential:

```text
curl -I -u canto:test https://preview.canto.tungjung.nz/student/
HTTP/2 401
```

The port-9466 preview accepts `canto:test`. The trusted hostname therefore uses
a different Basic Auth credential or a different Caddy auth configuration.
Because of that, an authenticated HTTP/browser check through the hostname could
not be completed.

The document root is correct and byte-identical, but the root Caddy auth must
be aligned with the preview credential before the hostname can be verified end
to end.

## 6. Status

- Trusted DNS and certificate: **working**.
- Content/build under the trusted root: **latest**.
- 9466 content and all 50 lessons: **verified**.
- Stale service worker/curriculum on 9466: **none**.
- Trusted-hostname authenticated verification: **blocked by 401 auth mismatch**.

Production was not deployed or modified.

Future educational preview reports should use:

```text
https://preview.canto.tungjung.nz/student/
```

---

## Follow-up: shared authoritative root

The preview roots are now symlinks to one release:

```text
/var/tmp/glon-fsi-preview-current -> /var/tmp/glon-fsi-preview-releases/<build>
/var/tmp/glon-fsi-intermediate-preview-web -> /var/tmp/glon-fsi-preview-current
/var/tmp/glon-fsi-fsi28-preview-web -> /var/tmp/glon-fsi-preview-current
```

Future deployments use:

```sh
integrations/glon-languages-card-lessons/tools/deploy-educational-preview.sh \
  /path/to/prepared/web
```

The script repoints the shared root and verifies the served build identifier,
resource hashes and 50-lesson curriculum on 9466. The trusted hostname's
authentication is unchanged. Its 401 response for the documented `canto:test`
credential remains the only unresolved verification item; supply
`PREVIEW_TRUST_AUTH=user:password` to verify through the trusted hostname.

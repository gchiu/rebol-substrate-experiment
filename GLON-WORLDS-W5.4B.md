# Glon Worlds W5.4B — webpage metadata previews

Date: 2026-11-28
Branch: `integration/glon-worlds-w5.1`
Base: local W5.4A/CSRF fixes (`2c398d8`); feature commit is recorded after the
local W5.4B commit.
Status: **implemented and tested locally; not deployed**. Screenshot rendering is
designed but not implemented; it requires the separate isolated renderer VPS.

## 1. Scope and decision

This milestone implements the metadata-only portion of W5.4B:

- title;
- description;
- Open Graph image (stored through the W5.4A media service);
- original URL and hostname;
- compact inline preview beneath the message;
- persistent preview metadata in the message record;
- a host-side cache for successful previews.

Actual rendered screenshots are deliberately deferred. The production 1 GB VPS
does not run Chromium, and the new development VPS/isolated renderer is not yet
available. The preview JSON therefore carries `"screenshot": null`; the UI
ignores it. The interface for a future external renderer is specified below.

## 2. Architecture

`MODULES=file,http,sqlite,sec,task,preview` adds `glon_preview.c` to the native
host. It uses libcurl and OpenSSL, not a browser. The ordinary HTTP request path
is unchanged.

1. The browser extracts the first HTTP/HTTPS URL from the message text and calls
   `POST /api/preview?url=<encoded>` on the same origin. The route is
   authenticated by the existing session check (action 1); preview generation is
   read-only and does not require a CSRF token.
2. Glon validates the session and responds with the host-only headers
   `X-Glon-Preview: 1` and `X-Glon-Media-User: <id>`. It does not receive or
   parse the remote page.
3. In the HTTP worker, the host extracts the URL from the bounded query string,
   checks the cache, fetches the page with a bounded libcurl handle, parses a
   small set of HTML metadata tags, optionally fetches the OG image, and returns
   a bounded JSON object.
4. The browser sends that object with `POST /api/messages`. Glon revalidates the
   preview shape and lengths, then stores only the preview object in the NDJSON
   message record. Remote HTML never enters the message body.
5. History and polling carry the preview object unchanged. The browser renders
   it with text nodes and a safe clickable anchor.

No new Glon language syntax, S1 primitive or host-call ID is introduced.

## 3. Metadata extraction and caching

The parser recognizes:

- `<title>...</title>`;
- `<meta name="description" content="...">`;
- `<meta property="og:description">`;
- `<meta property="og:title">` when no `<title>` is present;
- `<meta property="og:image">` and `twitter:image`.

Entity decoding covers the common named entities and ignores non-text tags.
Metadata strings and the returned JSON are bounded. The original normalized URL
and hostname are returned; relative OG-image URLs are resolved against the final
redirected page URL.

Successful JSON responses are cached under:

```text
<io-root>/media/previews/<sha256(url)>.json
```

Cache files are written atomically, expire after 7 days, are capped at 512
entries (oldest removed first), and do not count toward the W5.4A media quota
(they are small metadata; the directory is separate).
Repeated URLs return the cached preview without another page/image fetch.
Failed previews are not cached, and the browser retains the normal text link.

## 4. Security

- Only `http://` and `https://` are accepted in production.
- Only default ports 80/443 are accepted in production.
- URLs containing userinfo (`user:pass@host`) are rejected.
- The host resolves every hop with `getaddrinfo`, rejects private, loopback,
  link-local, CGNAT, multicast, documentation and other non-public addresses,
  then pins the validated address with libcurl `CURLOPT_RESOLVE` to defeat DNS
  rebinding.
- Redirects are followed manually (maximum 3) and the new URL is resolved and
  validated again on every hop. Protocols are restricted to HTTP/HTTPS.
- No cookies, credentials, netrc, proxy or browser session are sent to any
  remote site. The User-Agent and Accept headers are fixed.
- TLS peer and hostname verification are enabled (libcurl defaults).
- Total page body: 256 KiB; OG image: 2 MiB; title 200 bytes; description 400
  bytes; preview URL 1,024 bytes; total request timeout: 5 seconds;
  connect timeout: 3 seconds; redirects: 3.
- No JavaScript is executed in Glon. There is no browser process.
- OG images are passed to `glon_media_store_bytes`, which applies the same W5.4A
  magic/structure validation, disk quota, atomic media publication and
  authenticated `/media/<id>` serving as user uploads.
- Preview generation is limited to 2 active jobs globally, 1 per user and 10
  fetches/minute/user. Cache hits do not start a fetch.
- `--preview-test-allow-loopback` is a test-only CLI flag used by the local
  fixture server. It is not used in production.
- The ordinary 4 KiB JSON request limit and 64 KiB buffered response limit are
  unchanged.

## 5. User interface

The W5.3 compact layout is preserved. A preview is a flex row beneath the
message text (and below an attached image when both exist):

- optional small OG image, lazily loaded;
- title, hostname and two-line description;
- the whole card is an HTTPS/HTTP link with `noopener noreferrer`;
- no `innerHTML`; all remote strings use `textContent`;
- URL text remains clickable even when preview generation fails;
- mobile wrapping and desktop width are bounded;
- polling, pagination and message ordering are unchanged.

## 6. Screenshot interface (future)

Screenshots are not generated by Glon or by the 1 GB production VPS. The
future interface is an isolated renderer service reachable only through an
authenticated internal channel:

```text
POST /screenshot
  {"url": "...", "width": 1200, "height": 800, "timeout_ms": 10000}
  -> {"ok": true, "image_id": "<32-hex W5.4A media id>",
      "width": 1200, "height": 800}
```

The renderer must run in a container or separate host with no host credentials,
no shared session cookies and network isolation; it must apply the same URL,
DNS/IP, redirect, size and timeout policy. It should return an image through the
existing W5.4A validation/quota path, never a path or raw bytes. Glon would add
`screenshot` metadata only after validating the returned id. Until that service
exists, `screenshot` remains `null`.

## 6a. Pre-deployment audit (2026-11-28)

### Fixed blockers

1. **Long preview metadata could push a message over 4 KiB.** The host now caps
   stored title at 200 bytes, description at 400 bytes and preview URL at 1,024
   bytes; the app applies the same caps. A fixture with 900/3,000-byte title/
   description confirms the message still reaches the ordinary `/api/messages`
   route successfully. The 4 KiB JSON limit is unchanged.
2. **Preview cache growth was unbounded.** The cache now retains at most 512
   JSON entries, removing the oldest entries before writing, under the cache
   lock and with atomic temp/rename. Concurrent cache misses for the same URL
   are tested for consistent responses and cache integrity.

### Verified protections

- Two slow previews from different users occupy at most the two configured
  preview slots; ordinary `/api/groups` traffic still responds in under two
  seconds on the test worker pool. Preview fetches run in CivetWeb workers, not
  in the Glon evaluator.
- Per-user preview concurrency, global preview concurrency, rate limits and
  cache writes are mutex-protected and were exercised with concurrent requests.
- Private, loopback, link-local, documentation, credential-bearing, non-HTTP
  and malformed URLs are rejected. Redirects are re-resolved and revalidated;
  private redirects are rejected. Source inspection confirms non-default ports
  are rejected in production and every DNS result is checked and pinned.
- Cache hits avoid refetching; cache expiry is 7 days; concurrent same-URL
  requests produce consistent metadata/image ids.
- OG images use W5.4A validation/quota and authenticated `/media/<id>` serving.
- Malformed HTML, oversized metadata, slow pages, unreachable sites and
  unauthenticated previews are contained.

### Non-blocking limitations

- A slow preview still occupies one CivetWeb worker; the deployment keeps
  `--http-threads 6`, leaving workers for messages. With one worker a slow
  preview would delay unrelated requests. This is a configuration requirement,
  not an evaluator block.
- Preview rate/active counters are in-memory and reset on restart.
- Cache contents are trusted server-written metadata; local tampering is outside
  the remote threat model.
- Authenticated users can fetch any known media id; ids are unguessable and the
  existing W5.4A access model is unchanged.
- The module uses libcurl and is POSIX-only in this milestone.

## 7. Tests

`tests/glon-worlds-w5.4/preview.py` uses a loopback fixture server and temporary
state on a non-production port. It covers:

- title, description, hostname and OG image;
- OG image retrieval through authenticated `/media/<id>`;
- repeated URL cache hit without a second page fetch;
- redirects, missing metadata and malformed HTML;
- private, loopback, link-local, credential, non-HTTP and non-HTTPS URLs;
- redirect-to-private rejection;
- slow-page timeout;
- oversized metadata bounded below the ordinary message-body limit;
- two slow previews without blocking unrelated traffic;
- concurrent cache-miss requests for the same URL;
- unauthenticated preview rejection;
- preview persistence in messages and across restart;
- safe compact UI markers and no `innerHTML`;
- ordinary 5000-byte JSON rejection (413).

Build/test locally with libcurl development headers (or unpacked
`libcurl4-openssl-dev` headers):

```sh
make glon MODULES=file,http,sqlite,sec,task,preview MEM_PROFILE=server-https \
  CURL_CFLAGS=-I/path/to/curl/include CURL_LIBS='-l:libcurl.so.4'
make w5.4b-preview-test \
  CURL_CFLAGS=-I/path/to/curl/include CURL_LIBS='-l:libcurl.so.4'
```

Runtime needs `libcurl.so.4` (installed on the VPS); building needs the libcurl
development headers or the unpacked package as used by the existing
`experiments/glon-links-native` workflow. The module is optional and does not
change default/minimal builds.

## 8. Deployment and rollback

Not deployed. Deployment requires the W5.4A media root and a build with the
`preview` module; the service needs outbound HTTP/HTTPS egress. No Caddy change
is required. The cache directory under `<io-root>/media/previews` is created by
the host. Rollback installs the previous binary/server and leaves messages,
media and cache intact; old clients simply ignore preview objects.

Remaining limitations: no screenshots (external renderer not available);
metadata parser is intentionally small; cache is capped at 512 entries and
7-day expiry; preview OG images consume the W5.4A media quota;
production is still on the previously deployed W5.4A build and must be updated
only after a separately approved deployment.

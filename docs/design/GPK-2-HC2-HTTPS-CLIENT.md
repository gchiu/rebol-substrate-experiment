# GPK-2 HC2: an HTTPS client capability (`net`) for Glon

Status: **accepted** (2026-12-04) on the GitHub Ubuntu runner at commit
e839e6ed, run 47403220904: gpk2-net 101/101, gpk2-linux 18/18 (section 7.2).
Linux only, GET only. STATUS=provisional in the catalogue; in no preset or
validated set until the owner reviews the GPK-2 release candidate.

[M] marks measured figures (with their environment), [D] decisions.

## 1. Decisions (2026-12-04, owner, after HC1)

HC1 (the reconnaissance; viking://resources/glon/engineering-memory/
gpk-2-hc1-https-client-reconnaissance.md) measured that CivetWeb's client
connects to wrong-host, self-signed and untrusted servers. It proposed
either its own OpenSSL client (A) or libcurl (B).

- [D] **libcurl (option B)**, behind a small Glon host binding. The HTTPS
  client is independent of the HTTPS server (`http`).
- [D] The **system's shared libcurl**. Nothing is bundled, and its
  dependency tree is not built into Glon. The Ubuntu figure of 17.8 MB for
  libcurl and everything it pulls in is installed-package size, not
  executable overhead. Section 7 gives the measured executable, library and
  memory costs.
- [D] Frozen S1 and the existing default builds are preserved; client
  support is optional (`MODULES=net`).
- [D] HC2 scope: GET and structured responses only. POST, PUT and other
  methods follow once the core is verified.
- [D] Linux only. Windows and macOS trust decisions are deferred to platform
  integration. The preference recorded for then:
  - use the operating system's trust store through libcurl: Schannel or a
    verified native-CA setting on Windows, Apple SecTrust on macOS, the
    system CA bundle on Linux;
  - keep `--net-ca-file` as an explicit override;
  - do not require OpenSSL 3.2 just for the store;
  - do not ship a pinned CA bundle by default;
  - verify chain and hostname validation, including the failure cases, on
    each platform in the matrix.

  Windows and WASM are to be investigated separately. No portability is
  claimed until it is tested.
- [D] Defaults accepted from HC1:
  - plain http only to loopback;
  - redirects for GET, at most 5;
  - body cap 64 KiB by default; the host cap is 128 KiB, raisable with
    `--net-max-body`.
- [D] `net/download` is **deferred** (section 8).

## 2. What was built

| Part | File |
|---|---|
| libcurl binding: URL policy, TLS settings, redirects, limits, error mapping, worker thread | `glon_net.c`, `glon_net.h` |
| CLI driver: options, `net/take-request`, reply built with the host value builder, drained alongside the file queue | `glon.c` (`GLON_MODULE_NET`) |
| Glon vocabulary | `modules/net.glon` (staged as `glon-lib/net.glon`) |
| Build | `MODULES=net` (needs `loop`); `CURL_CFLAGS`/`CURL_LIBS`; `-lcurl` |
| Catalogue | `config/options/net.option`, `config/libraries/net.library`, `config/deps/libcurl.dep`, help texts, `native-cli` target |
| Tests | `tests/config/net_test.sh` (`make config-net-test`; its own workflow job `gpk2-net`, GPK2_SUITE=net), `tests/net-hc2/`, validator cases in `tests/config/check_tests.sh` |

There is no S1 change, no new HOST id, no parser or evaluator change, and no
CivetWeb in a build without `http`. The architecture is the file module's:
1. Glon queues one request.
2. Between evaluations the CLI takes it, validates it and runs it on a
   worker thread.
3. It then calls `net/reply`, which runs the caller's success or failure
   closure.

The reply is built with the R3 host value builder, so bodies are
binary-safe and no source text is formatted.

## 3. The Glon API (`modules/net.glon`)

```glon
net/get url success failure
net/request spec success failure
;; spec, e.g.
;;   reduce [ 'url "https://example.org/data.json"
;;            'headers reduce [ "Accept" "application/json" ]
;;            'timeout 5000 'connect-timeout 2000 'max-body 65536 'redirects 5 ]
```

- **Keys:**
  - `method`: only `"GET"`;
  - `url`: required;
  - `headers`: `none` or alternating name/value strings;
  - `timeout`: ms, overall, across redirects; default 30,000, at most 300,000;
  - `connect-timeout`: ms; default 10,000;
  - `max-body`: bytes; default 65,536, at most the host cap;
  - `redirects`: default 5, at most 10.
- **Success** receives a response record.
  - Accessors: `net/status`, `net/url` (the final URL), `net/headers`
    (alternating strings, lower-case names), `net/header r name` (matches
    the name in any case; `none` if absent), `net/body` (a STRING! of
    bytes), `net/response?`.
  - 4xx and 5xx are responses.
- **Failure** receives `SIN! 'net ID URL`. The IDs:

  | ID | When |
  |---|---|
  | `denied` | the policy refuses the request |
  | `bad-url` | the URL is malformed or not allowed |
  | `bad-spec` | the spec or a header is invalid |
  | `dns`, `connect` | the host cannot be resolved or reached |
  | `timeout` | the connect or overall deadline passed |
  | `tls-verify` | the certificate chain or hostname failed verification |
  | `tls` | the TLS handshake failed |
  | `protocol` | the response is malformed or truncated |
  | `too-large` | the body or the response headers exceed their caps |
  | `redirects` | more redirects than allowed |
- **Raised at once:**
  - `busy`;
  - `bad-url` (the url is not a string);
  - `bad-spec` (the spec is not a block, has odd length or an unknown key,
    or a limit is not an integer);
  - `unsupported` (a method other than GET, or a request from inside an
    `http` handler).
- One request is outstanding at a time; a callback may issue the next one.

## 4. Security policy (none of it can be switched off)

- **TLS:**
  - certificate-chain verification and hostname verification (VERIFYPEER,
    VERIFYHOST 2), TLS 1.2 or later;
  - trust from libcurl's default bundle, or `--net-ca-file`;
  - there is no "insecure" switch.
- **Schemes:**
  - `https`;
  - `http` only to a loopback host (`localhost`, 127.0.0.0/8 dotted quad,
    `[::1]`);
  - credentials in URLs are refused, as are bytes outside 0x21–0x7e.
- **Grants:**
  - every request is denied unless `--allow-net` is given;
  - `--net-allow-host H` (repeatable) restricts requests to the named hosts;
  - both are checked before a thread or socket exists.
- **Redirects:** followed by glon, not libcurl.
  - The scheme and host policy is checked again for every hop.
  - https → http is refused.
  - Authorization, Cookie and Proxy-Authorization are dropped once a hop
    leaves the original origin.
  - The overall deadline spans all hops.
- **Limits:**
  - the body cap is enforced while receiving (CURLOPT_MAXFILESIZE, and the
    write callback for chunked or unannounced lengths), before any Glon
    allocation;
  - response headers are capped at 64 headers and 16 KiB;
  - a response that does not fit the profile's loader heap is refused as
    `too-large`, not a machine stop;
  - request headers: at most 32, token names, no CR, LF or NUL in values;
    framing headers (Content-Length, Transfer-Encoding, Connection, Upgrade,
    TE, Expect) are refused.
- **Framing of HTTPS bodies** [D] (2026-12-05, after runner run
  47391085594):
  - an HTTP/1.x response over HTTPS whose body is delimited only by the
    connection closing is refused as `protocol`. That covers no
    Content-Length and no chunking, and a Transfer-Encoding whose last
    coding is not chunked.
  - Why: libcurl does not report whether close_notify arrived. libcurl 7.81
    fails a bare TCP close (curl 56); libcurl 8.5.0 on the runner accepted
    it as a complete 200. A truncated body would then be delivered as data.
  - The check applies to the final response after redirects. A followed
    redirect's own body is discarded, so its framing does not matter.
  - Content-Length and chunked bodies are accepted, as are bodyless
    responses whatever their headers: 1xx, 204, 304, and HEAD once methods
    other than GET exist.
  - HTTP/2 and HTTP/3 frame every body and are not affected. HC2 asks for
    HTTP/1.1.
  - Plain http to loopback is unchanged; close-delimited bodies are
    accepted there.
  - The failure carries no body. `--net-report` gives the detail "no
    Content-Length or chunked framing".
- **libcurl settings:**
  - proxies are ignored (`CURLOPT_PROXY ""`, so `*_proxy` variables have no
    effect);
  - no cookies, no netrc, no content decoding;
  - HTTP/1.1 only;
  - `CURLOPT_NOSIGNAL`.

## 5. Profiles and limits

- **Profiles:** the option requires `MANAGED_CELLS>=262144`. The 64K map,
  with 7,232 managed cells, cannot hold useful bodies. Allowed: general,
  large, server, server-https, desktop-1m and desktop-4m.
- **Delivery:** a body becomes one managed cell per byte, and is delivered
  through the loader heap.
- [M] On general (200,000 loader cells), a 131,072-byte body is delivered.
  A 300,000-byte body (`--net-max-body 1048576`) is refused as `too-large`
  with "does not fit this profile's loader heap" (WSL2, 2026-12-04).
- **Catalogue cost** of `net.glon` [M], from the budget probe on general:
  - 31 code cells (the `net/block?` masm predicate);
  - 1,933 loader cells;
  - 24 globals, 93 symbols, 16 function sites.
  - Standard + net on general leaves 1,083 code cells free.

## 6. Interaction with other capabilities

- **file:** with `file`, a queued network request starts first, and the file
  queue is drained while it is in flight.
  - [M] A file read that takes 1,268 ms alone (`--io-delay-ms 300`),
    together with a 2 s request: both finished in 2,055 ms, where running
    them one after the other would take 3,268 ms or more (WSL2).
- **http:** a request made before `http/listen` completes before the
  listener starts. Inside a handler, `net/request` raises
  `SIN! 'net 'unsupported`, because the listener's single worker cannot wait
  for a client reply.
- **JSON and file:** they stay independent. `net/body` is a string, so
  `json/decode net/body r` and `file/write` compose without coupling.

## 7. Results

### 7.1 Local (WSL2 Ubuntu 22.04, libcurl 7.81.0 / OpenSSL 3.0.2, -O0)

Functional sections of `make config-net-test`, run with HC2_SKIP_BUILDS=1
(development mode): 70 of 70 checks; with the framing rule in section 4,
83 of 83 (2026-12-05).

| Measurement [M] | Value |
|---|---|
| wrong host, self-signed, expired, untrusted issuer | all `tls-verify` (curl 60); no request reached those servers |
| TLS 1.0/1.1-only server | `tls` (curl 35, protocol version alert) |
| overall deadline 1,000 ms | 1,008 ms |
| deadline on a slow body, 1,500 ms | 1,502 ms |
| connect deadline 1,000 ms (full backlog) | 1,002 ms |
| deadline across 3 × 800 ms redirects, 2,000 ms | 2,001 ms |
| max RSS (file+loop+net, general, -O0): idle / 64 KiB / 128 KiB body | 10,612 / 13,856 / 14,920 KB |

### 7.2 GitHub Ubuntu runner (Ubuntu 24.04, libcurl 8.5.0, OpenSSL 3.0.13)

**Acceptance: run 47403220904, commit e839e6ed** (2026-12-04). Both jobs ran
on this commit.
- **gpk2-net:** 101 of 101 checks (`make config-net-test`) and frozen S1.
- **gpk2-linux (full suite):** 18 of 18 steps:
  - frozen, core, build-default, build-minimal;
  - config, config-build, config-check, config-costs, config-date;
  - lib1, config-stdlib, config-general, config-string-parse,
    config-block-parse, config-menu;
  - wasm-validation, config-manifest, config-parity.

| Measurement [M] | Value |
|---|---|
| TLS: wrong host, self-signed, expired, untrusted issuer | all `tls-verify` (curl 60); no request reached those servers; the system store does not trust the test CA |
| TLS 1.0/1.1-only server | `tls` (curl 35) |
| framing (section 4) | 16 of 16; an abrupt TLS close is now `protocol` |
| redirects | 5 followed, 6 refused; https → http denied; credentials dropped cross-origin |
| deadlines: overall / slow body / connect / across redirects | 1,003 / 1,502 / 1,002 / 2,002 ms (settings 1,000 / 1,500 / 1,000 / 2,000) |
| existing builds (default, file+http, file+loop general) | byte-identical to 3b1f29b9 |
| code (.text), -O2 general, file+loop → file+loop+net | 109,097 → 121,556 bytes (+12,459; target ≤ 40 KiB) |
| executable file size | 166,152 → 189,136 bytes (+22,984) |
| shared libraries | 3 → 33; the 30 extra come with the system libcurl (OpenSSL, GnuTLS, Kerberos, LDAP, libssh, nghttp2, brotli, zstd and others), 17,267 KiB, installed rather than bundled; the default build does not link libcurl |
| direct vs CONFIG build | identical glon (0b34d840) |
| manifest | `dep: ["libcurl" "8.5.0"]`; a second build gives an identical manifest |
| budget, standard + net on general | code_free 1,083; loader 32,174/200,000 |
| budget, net alone on general | code_free 2,875; no CivetWeb linked |
| http + net | builds; a request inside a handler raises `SIN! 'net 'unsupported` |
| no blocking | file read 1,216 ms alone; together with a 2 s request, both done in 2,016 ms |
| max RSS (-O0): idle / 64 KiB / 128 KiB body | 11,112 / 14,092 / 15,104 KB |

**Earlier run 47391085594, commit cbc3aca2:**
- gpk2-net: 87 of 88. The failure was the truncation case: libcurl 8.5.0
  accepted an HTTPS body cut off without close_notify as a complete 200.
  It was fixed by the framing rule in e839e6ed.
- gpk2-linux: 18 of 18.

## 8. Planned follow-up: `net/download` (not in HC2)

Recorded at the owner's request (2026-12-04):
- stream from libcurl straight to a file, never through the Glon managed
  heap;
- require the file capability and its write grant, independently of the
  network grant;
- write to a temporary file and rename it atomically on success;
- enforce a configurable download-size limit;
- leave an existing destination file untouched when a transfer fails;
- remove the temporary file on every error path.

Also later:
- POST, PUT and other methods, with request bodies;
- more than one outstanding request;
- the platform matrix, with the trust decisions in section 1;
- a WASM backend over fetch() (the browser does TLS and CORS).

## 9. Known limits

- GET only. Linux only. One outstanding request.
- `getaddrinfo` runs in the worker. The deadline still applies to the whole
  request: libcurl's threaded resolver is used when the system libcurl has
  one, which Ubuntu's has.
- The host allowlist matches names. It does not check which addresses a
  name resolves to (no DNS-rebinding defence).
- Bodies are limited by the profile's heaps; large downloads need
  `net/download`.

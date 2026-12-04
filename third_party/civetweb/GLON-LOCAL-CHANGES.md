# Local changes to the vendored CivetWeb 1.16

The vendored CivetWeb is upstream 1.16 except for the changes listed here.
Each is marked in `civetweb.c` with a `GLON local change` comment and covered
by a regression test.

## GLON-HTTPS-DIRREDIR-1: relative directory redirect (2026-12-04)

**Where.** `handle_request`, step 12 ("Directory uris should end with a
slash").

**Defect.** A directory URI without a trailing slash, served natively by
CivetWeb, was redirected with an absolute URL built by
`mg_get_request_link()` / `mg_construct_local_link()`:
- with `enable_auth_domain_check=yes` (the default), the authority is
  `authentication_domain` (default `mydomain.com`), so the redirect went to
  `https://mydomain.com:8443/<path>/`;
- with the check off, it is the listener's own socket address (for example
  `127.0.0.1:8443`).

Neither is the public host, and behind a reverse proxy neither can be. No
CivetWeb option yields a correct link without hard-coding a deployment's
hostname or trusting request headers. Observed live on Glon Languages
(advisory, 2026-12-04); latent in every Glon HTTPS build.

**Change.** The redirect target is the relative reference
`./<last path segment>/`, plus `?` and the query string when there is one.
- The segment is percent-encoded as `mg_construct_local_link()` encodes the
  path (`mg_url_encode`; lower-case hex), and the query string is unchanged.
- The client resolves the reference against the URL it requested. That also
  works behind a proxy that maps a path prefix, where an absolute path
  would not.
- No host is emitted, and `Host`, `Forwarded` and `X-Forwarded-Host` are
  never consulted.

**Unchanged:**
- `authentication_domain` and `enable_auth_domain_check`, with their
  defaults;
- digest authentication's realm;
- domain selection;
- the refusal of absolute-form request targets that do not name
  `authentication_domain`;
- every other redirect.

**Test.** `make https-dirredir-test` (`tests/https-dirredir/`). It covers:
- direct, nested, percent-encoded and `:` segments, with the query kept;
- hostile `Host`, `X-Forwarded-Host` and `Forwarded` headers;
- absolute-form targets;
- a TLS reverse proxy with a path prefix;
- a Glon Languages-style `begin_request` hand-off;
- digest authentication;
- a control build of the pristine source, which must reproduce the
  `mydomain.com` redirect.

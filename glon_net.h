/* glon_net.h - GPK-2 HC2: the optional HTTPS client capability (`net`).
 *
 * A small host binding over the system libcurl.  It owns sockets, TLS,
 * redirects and limits; Glon owns the request description and what happens
 * with the response (modules/net.glon).  It adds no S1 primitive and no HOST
 * id: like the file module, Glon queues one request, the CLI takes it between
 * evaluations, runs it on a worker thread and calls `net/reply` with the
 * result.
 *
 * HC2 scope: GET only, Linux only.  Security defaults, none of which can be
 * switched off:
 *   - certificate-chain verification (VERIFYPEER) and hostname verification
 *     (VERIFYHOST 2) on every request, TLS 1.2 minimum;
 *   - trust from libcurl's default CA bundle, or --net-ca-file FILE;
 *   - schemes https, and http only to a loopback host (localhost, 127.0.0.0/8,
 *     ::1), for local tests;
 *   - redirects followed by this host, not by libcurl: GET only, at most the
 *     request's limit (default 5, at most 10), every hop re-checked against
 *     the scheme and host policy, https -> http refused, Authorization /
 *     Cookie / Proxy-Authorization dropped on a cross-origin hop;
 *   - a connect deadline and an overall deadline across all hops;
 *   - a body cap (default 64 KiB, hard cap --net-max-body, at most
 *     GLON_NET_BODY_ABS) enforced while receiving, before any Glon
 *     allocation, and caps on response headers;
 *   - no proxies (environment proxy variables are ignored), no cookies, no
 *     netrc, no content decoding, HTTP/1.1.
 * Network access is denied unless --allow-net is given; --net-allow-host H
 * (repeatable) restricts it to the named hosts.
 */
#ifndef GLON_NET_H
#define GLON_NET_H

#include <stddef.h>
#include <stdint.h>

/* request limits (Glon side validates types; the host validates ranges) */
#define GLON_NET_MAX_URL            2048u
#define GLON_NET_MAX_REQ_HEADERS    32u
#define GLON_NET_MAX_REQ_HEADER     1024u     /* bytes of one name + value */
#define GLON_NET_TIMEOUT_DEFAULT    30000u    /* ms, overall, across redirects */
#define GLON_NET_TIMEOUT_MAX        300000u
#define GLON_NET_CONNECT_DEFAULT    10000u    /* ms, per connection */
#define GLON_NET_REDIRECTS_DEFAULT  5u
#define GLON_NET_REDIRECTS_MAX      10u
#define GLON_NET_BODY_DEFAULT       65536u    /* bytes, the request's default cap */
#define GLON_NET_BODY_HARD_DEFAULT  131072u   /* bytes, the host's default hard cap */
#define GLON_NET_BODY_ABS           1048576u  /* bytes, the largest --net-max-body */
/* response header limits (the final response; interim and redirect
 * responses are bounded the same way) */
#define GLON_NET_MAX_RESP_HEADERS   64u
#define GLON_NET_MAX_RESP_HEADER_BYTES 16384u
#define GLON_NET_MAX_ALLOW_HOSTS    16u

/* outcome codes; glon_net_status_word gives the Glon word ('ok, or the id of
 * the SIN! 'net failure) */
enum {
    GLON_NET_OK = 0,
    GLON_NET_DENIED,      /* no --allow-net, host not allowed, plain http off loopback, downgrade */
    GLON_NET_BAD_URL,     /* unparsable, not http(s), credentials in the URL, too long */
    GLON_NET_BAD_SPEC,    /* a limit out of range, a bad request header */
    GLON_NET_DNS,
    GLON_NET_CONNECT,
    GLON_NET_TIMEOUT,
    GLON_NET_TLS_VERIFY,  /* certificate chain or hostname verification failed */
    GLON_NET_TLS,         /* handshake failure (e.g. no common protocol version) */
    GLON_NET_PROTOCOL,    /* malformed or truncated HTTP, other transfer errors */
    GLON_NET_TOO_LARGE,   /* body over max-body, or response headers over their caps */
    GLON_NET_REDIRECTS,   /* more redirects than allowed */
    GLON_NET_STATUS_COUNT
};

typedef struct {
    int allow;                                   /* --allow-net */
    const char *hosts[GLON_NET_MAX_ALLOW_HOSTS]; /* --net-allow-host (empty: any) */
    unsigned nhosts;
    const char *ca_file;                         /* --net-ca-file, or NULL */
    unsigned max_body_hard;                      /* --net-max-body */
    int report;                                  /* --net-report: details on stderr */
} glon_net_policy;

typedef struct {
    uint32_t id;
    char url[GLON_NET_MAX_URL + 1];
    unsigned nheaders;
    char *headers[GLON_NET_MAX_REQ_HEADERS];     /* "Name: value" (or "Name;"), owned */
    char *names[GLON_NET_MAX_REQ_HEADERS];       /* name alone, owned */
    unsigned timeout_ms, connect_timeout_ms, max_body, redirects;
} glon_net_request;

typedef struct {
    int status;                 /* GLON_NET_OK or a failure code */
    long code;                  /* HTTP status of the final response */
    char *final_url;            /* after redirects */
    unsigned nheaders;
    unsigned char *hname[GLON_NET_MAX_RESP_HEADERS];   /* lower-cased */
    size_t hname_len[GLON_NET_MAX_RESP_HEADERS];
    unsigned char *hvalue[GLON_NET_MAX_RESP_HEADERS];  /* surrounding white space trimmed */
    size_t hvalue_len[GLON_NET_MAX_RESP_HEADERS];
    size_t header_bytes;
    unsigned char *body;
    size_t body_len, body_cap;
    unsigned redirects_followed;
    char detail[256];           /* a human-readable reason for a failure */
} glon_net_response;

void glon_net_policy_default(glon_net_policy *p);
/* curl_global_init; call once on the main thread before any request */
int  glon_net_global_init(char *err, size_t errcap);
void glon_net_global_cleanup(void);

/* Request construction.  glon_net_request_init sets the defaults (from the
 * policy for max_body); glon_net_request_add_header validates a header
 * (token name, no CR/LF/NUL in the value, size and count caps) and returns
 * GLON_NET_OK or GLON_NET_BAD_SPEC; glon_net_request_check validates the
 * limits.  glon_net_request_free releases the headers. */
void glon_net_request_init(glon_net_request *q, const glon_net_policy *p);
int  glon_net_request_add_header(glon_net_request *q,
                                 const unsigned char *name, size_t nlen,
                                 const unsigned char *value, size_t vlen,
                                 char *detail, size_t detcap);
int  glon_net_request_check(const glon_net_request *q, const glon_net_policy *p,
                            char *detail, size_t detcap);
void glon_net_request_free(glon_net_request *q);

/* The policy check of one URL (each hop): grant, scheme, loopback rule, host
 * allowlist, credentials.  Returns GLON_NET_OK or a failure code. */
int  glon_net_check_url(const glon_net_policy *p, const char *url,
                        char *detail, size_t detcap);

/* Perform the request (blocking; run it on a worker thread).  Always fills r;
 * the caller frees it with glon_net_response_free. */
void glon_net_perform(const glon_net_policy *p, const glon_net_request *q,
                      glon_net_response *r);
void glon_net_response_free(glon_net_response *r);

const char *glon_net_status_word(int status);
/* libcurl's version and its TLS backend, for --net-report and manifests */
const char *glon_net_version(void);

/* ---- the CLI's asynchronous worker (one outstanding request) ------------ */
typedef struct glon_net_worker glon_net_worker;
int  glon_net_worker_start(glon_net_worker **w, const glon_net_policy *p,
                           glon_net_request *q, char *err, size_t errcap);
/* wait for the worker; *r is then owned by the caller; q is freed */
void glon_net_worker_wait(glon_net_worker *w, glon_net_response *r);

#endif

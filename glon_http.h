/* glon_http.h - optional native HTTPS listener for the Glon CLI.
 *
 * This module lives beside the frozen S1 substrate and the evaluator, like the
 * optional file module.  CivetWeb owns listening sockets, TLS, HTTP parsing,
 * connection lifetime and protocol limits.  The Glon session owns application
 * semantics: the handler closure, request dispatch and response generation.
 *
 * The bridge is the existing persistent-session request/reply pattern:
 *
 *   host -> Glon   [ http/dispatch <id> <method> <path> <query> <body> <headers>
 *                                  <peer> <client> ]
 *   Glon -> host   [ http/take-response ]
 *                  => [id status ctype headers body] | NONE
 *
 * Request `body` is a STRING! of at most --http-max-body bytes.  Request
 * `headers` is a block of alternating STRING! name/value pairs (bounded).
 * Response `headers` is NONE or the same alternating-block shape.  A response
 * body may be a STRING! or a nested block of STRING!/BLOCK! parts; the host
 * flattens it in order into one bounded transport buffer.  The host adds
 * Content-Type, Content-Length and Connection itself.
 *
 * WF-2 (GLON-WEB-FOUNDATION-01): `peer` is the transport address; `client` is
 * the right-most X-Forwarded-For entry when the peer is a --http-trusted-proxy,
 * otherwise the peer.  Forwarded and X-Glon-* request headers from untrusted
 * peers are removed before Glon sees them.  State-changing requests from
 * another origin get 403 before Glon runs.  Every response carries
 * X-Content-Type-Options: nosniff, X-Frame-Options, Referrer-Policy and (Glon
 * responses) Cache-Control: no-store; an application may only tighten them,
 * and its Set-Cookie headers gain Secure and SameSite=Lax when missing.
 *
 * No new S1 primitive, HOST id, parser/evaluator change or parallel error
 * system is introduced.  The request id is an opaque integer; native pointers
 * never cross the boundary.  The Glon evaluator is never entered concurrently.
 *
 * Two ways to run a request (both on the same CivetWeb worker pool):
 *
 *   default        the worker that read the request takes the server lock and
 *                  runs http/dispatch and http/take-response itself; queued
 *                  file/sec/SQLite work runs after the response is taken
 *                  (GL-OPS-1, 0035e86f).
 *   --http-bridge  ACCT-R R2 (from Glon Worlds W5.10 H2A): the worker places
 *                  the request in a bounded slot and waits; the main thread
 *                  (the interpreter owner) runs http/dispatch, then drains
 *                  file/sec/SQLite work until none remains, so a callback can
 *                  still call http/respond for the request, then takes the
 *                  response.  The worker writes it after the lock is
 *                  released.  A request still queued when its
 *                  --http-timeout-ms expires gets 503 and never enters Glon.
 *                  A sec/SQLite callback that raises an uncaught SIN! fails
 *                  only its own request (500 unless it already responded);
 *                  any other evaluator failure still stops the server.
 *
 * The source-form bridge (without --host-bridge native) writes each request
 * string as a literal, which the parser limits to GLON_HTTP_SOURCE_STRING_MAX
 * bytes: a longer path, query or header is refused with 414/431 and a longer
 * body with 413 before Glon is entered.
 */
#ifndef GLON_HTTP_H
#define GLON_HTTP_H

#include <stddef.h>

#define GLON_HTTP_RESPONSE_CAP (64u * 1024u) /* one Glon-generated response body */
#define GLON_HTTP_REQUEST_BODY_DEFAULT 2048u
/* I/O worker threads.  A connection that sends no request (a proxy's spare
 * upstream connection, a preconnect) holds its worker until the request
 * timeout; with a single worker every other connection waited behind it
 * (GL-OPS-1 stall: p95 71 s).  Glon evaluation stays serialised by the
 * server lock whatever the worker count. */
#define GLON_HTTP_THREADS_DEFAULT 32u
#define GLON_HTTP_THREADS_MAX     64u
/* Request body ceiling (--http-max-body may lower it; the default is 2,048).
 * The 64K map's managed heap is only 7,232 cells; a profile with a managed
 * heap of 1,048,576 cells or more (general, large, server, server-https,
 * desktop-4m) accepts bodies up to 64 KiB, which need --host-bridge native.
 * The managed heap is [32,768, R0S1_HEAP_BASE): the force-included profile
 * header defines R0S1_HEAP_BASE for a profiled build. */
#if defined(R0S1_HEAP_BASE) && (R0S1_HEAP_BASE - 32768L) >= 1048576L
#define GLON_HTTP_REQUEST_BODY_HARD    65536u
#else
#define GLON_HTTP_REQUEST_BODY_HARD    4096u
#endif
/* The longest request string the source-form bridge can pass: a literal block
 * of more values is refused by the parser. */
#define GLON_HTTP_SOURCE_STRING_MAX 511u
#define GLON_HTTP_ROOT_CAP   1024u  /* resolved --http-root path */
#define GLON_HTTP_TYPE_CAP   128u
#define GLON_HTTP_URI_CAP    2048u
#define GLON_HTTP_QUERY_CAP  2048u
#define GLON_HTTP_METHOD_CAP 32u
#define GLON_HTTP_MAX_HEADERS 8u
#define GLON_HTTP_HEADER_NAME_CAP 64u
#define GLON_HTTP_HEADER_VALUE_CAP 256u
/* Request headers passed to Glon; more are dropped.  A browser's ordinary
 * headers plus cookies and X-CSRF-Token exceeded 16 (ACCT-R browser test). */
#define GLON_HTTP_MAX_REQUEST_HEADERS 32u
/* Entries per WF-2 policy list (--http-trusted-origin, --http-cross-origin-path,
 * --http-trusted-proxy). */
#define GLON_HTTP_POLICY_MAX 8u
#define GLON_HTTP_ORIGIN_CAP 256u
#define GLON_HTTP_ADDR_CAP   64u

typedef struct {
    const char *bind;              /* listening address; default 127.0.0.1 */
    const char *cert;              /* combined PEM certificate + private key */
    unsigned max_requests;         /* 0 = run until signal / http/stop */
    unsigned request_timeout_ms;   /* per-connection idle timeout */
    unsigned max_request_size;     /* CivetWeb header/request bound */
    unsigned max_body;             /* request body cap; 1..GLON_HTTP_REQUEST_BODY_HARD,
                                    * default 2048 */
    int keep_alive;                /* 0 = close after each response */
    unsigned threads;              /* CivetWeb I/O workers, 1..GLON_HTTP_THREADS_MAX;
                                    * Glon evaluation is serialised regardless */
    const char *stop_event;        /* Windows named event for orderly stop */
    int host_bridge_native;        /* GPK-1 R3: 1 = build the http/dispatch program
                                    * natively (R0S1_HOST_VALUES); 0 = source (default) */
    int bridge;                    /* ACCT-R R2: --http-bridge (see above) */
    const char *root;              /* ACCT-R R3: --http-root DIR; NULL = no static files */
    /* WF-2 request policy (GLON-WEB-FOUNDATION-01).  State-changing requests
     * (any method but GET/HEAD/OPTIONS) from another origin are refused with
     * 403 before Glon runs; there is no global opt-out. */
    const char *origin;            /* --http-origin https://host[:port]; NULL =
                                    * https:// + the request Host header */
    const char *trusted_origins[GLON_HTTP_POLICY_MAX];   /* --http-trusted-origin */
    unsigned trusted_origin_count;
    const char *cross_origin_paths[GLON_HTTP_POLICY_MAX]; /* --http-cross-origin-path */
    unsigned cross_origin_path_count;
    /* Forwarded headers (Forwarded, X-Forwarded-*, X-Real-IP, X-Glon-*) reach
     * Glon only from these peers; from any other peer they are removed. */
    const char *trusted_proxies[GLON_HTTP_POLICY_MAX];   /* --http-trusted-proxy */
    unsigned trusted_proxy_count;
    unsigned hsts;                 /* --http-hsts SECONDS; 0 = no HSTS header */
    /* --http-static-cache revalidate (WF-5): --http-root files under one of
     * the --http-static-public prefixes carry "Cache-Control: no-cache"
     * (storable, revalidated) instead of the no-store opt-out; other static
     * files and every Glon response keep no-store. */
    unsigned static_revalidate;
    const char *static_public[GLON_HTTP_POLICY_MAX];      /* --http-static-public */
    unsigned static_public_count;
    /* --http-bridge: drains sec/SQLite work before the response is taken;
     * returns 1 if it ran a callback, 0 if none was queued, -1 on failure.
     * The pump passed to glon_http_run then drains file work only. */
    int (*pre_pump)(void *user);
    void *pre_pump_user;
} glon_http_config;

void glon_http_config_default(glon_http_config *cfg);

/* Read the listener configuration the application registered with
 * `http/listen`.  Returns 1 and writes the port when configured, 0 when the
 * application did not start a listener, -1 on a session error. */
int glon_http_take_listen(int *port, char *err, size_t errcap);

/* Run the listener.  Returns 0 after a clean stop (including "no listener was
 * configured"), -1 on a startup/runtime failure.  A configured listener with a
 * missing or unusable certificate is a failure: there is no insecure fallback.
 * `report` prints request/GC counters at shutdown. */
typedef int (*glon_http_pump_fn)(void *user);

int glon_http_run(const glon_http_config *cfg, int report,
                  glon_http_pump_fn pump, void *pump_user,
                  char *err, size_t errcap);

#endif /* GLON_HTTP_H */

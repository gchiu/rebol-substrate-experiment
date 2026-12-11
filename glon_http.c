/* glon_http.c - optional native HTTPS listener for the Glon CLI.
 *
 * CivetWeb (MIT, vendored in third_party/civetweb) provides the networking,
 * TLS, HTTP parsing, request-size limits and connection cleanup.  This file
 * only bridges a completed HTTP request into the persistent Glon session and
 * transports the response bytes back.  It contains no application HTML and no
 * routing policy.
 *
 * See glon_http.h for the boundary and docs/design/GLON-HTTPS-SERVER-G1.md for
 * the design and limitations.
 */

#define _GNU_SOURCE
#include "glon_http.h"
#include "r0_s1.h"
#include "m1_layout.h"

#include "civetweb.h"

#ifdef _WIN32
#include "glon_win_compat.h"
#else
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#endif
#include <ctype.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define GLON_HTTP_SRC_CAP 65536
#define GLON_HTTP_CTYPE_CAP ((size_t)GLON_HTTP_TYPE_CAP)

typedef struct {
    int status;
    char ctype[GLON_HTTP_TYPE_CAP];
    unsigned header_count;
    char header_names[GLON_HTTP_MAX_HEADERS][GLON_HTTP_HEADER_NAME_CAP];
    char header_values[GLON_HTTP_MAX_HEADERS][GLON_HTTP_HEADER_VALUE_CAP];
    size_t body_len;
    unsigned char body[GLON_HTTP_RESPONSE_CAP];
} http_response;

/* --http-bridge (ACCT-R R2): one slot per CivetWeb worker.  The request data
 * stay on the waiting worker's stack (it cannot return while its slot is
 * QUEUED or PROCESSING); the main thread writes the response into *resp. */
enum { BRIDGE_EMPTY = 0, BRIDGE_QUEUED, BRIDGE_PROCESSING, BRIDGE_DONE };

typedef struct {
    int state;
    unsigned long id;
    const char *method, *path, *query;
    const unsigned char *body;
    size_t body_len;
    const struct mg_request_info *ri;
    http_response *resp;
    int counted;                      /* a Glon response (completed++) */
    int stopping;                     /* the application asked to stop */
    unsigned long long deadline;      /* ms: still QUEUED then -> 503 */
} http_bridge_slot;

typedef struct {
    glon_http_config cfg;
    glon_http_pump_fn pump;
    void *pump_user;
    pthread_mutex_t lock;
    volatile int stop_requested;      /* read by the main polling loop */
    volatile int fatal;               /* read by the main polling loop */
    volatile unsigned long completed; /* read by the main polling loop */
    int stopping;                     /* under lock: no further dispatch (http/stop) */
    unsigned long inflight;           /* under lock: dispatched, response not yet written */
    unsigned long next_id;
    unsigned long requests;
    unsigned long errors;
    unsigned long write_failures;
    unsigned long rejected;
    unsigned long cross_origin_refused;   /* WF-2 gate (403) */
    unsigned long weakened;               /* app header values replaced by defaults */
    char origin[GLON_HTTP_ORIGIN_CAP];    /* normalised --http-origin; "" = from Host */
    char trusted_origin[GLON_HTTP_POLICY_MAX][GLON_HTTP_ORIGIN_CAP];
    char static_headers[512];             /* CivetWeb additional_header */
    pthread_cond_t cond;              /* --http-bridge: slot state changed */
    char root[GLON_HTTP_ROOT_CAP];    /* --http-root, resolved; "" = off */
    http_bridge_slot slot[GLON_HTTP_THREADS_MAX];
} http_state;

static http_state http;

static volatile sig_atomic_t signal_stop_flag;

/* ---- source builder ------------------------------------------------------ */

typedef struct {
    char *out;
    size_t len;
    size_t cap;
    int overflow;
} http_src;

static void hs_byte(http_src *b, char c) {
    if (b->len + 1 >= b->cap) { b->overflow = 1; return; }
    b->out[b->len++] = c;
}

static void hs_text(http_src *b, const char *s) {
    while (*s) hs_byte(b, *s++);
}

static void hs_uint(http_src *b, unsigned long v) {
    char tmp[32];
    int n = 0;
    do { tmp[n++] = (char)('0' + (int)(v % 10)); v /= 10; } while (v);
    while (n) hs_byte(b, tmp[--n]);
}

/* Emit one ordinary Glon managed string from raw host bytes.  This is the same
 * technique the optional file module uses for reply bytes. */
static void hs_string(http_src *b, const unsigned char *bytes, size_t n) {
    hs_text(b, "mk-string [");
    for (size_t i = 0; i < n; i++) {
        hs_byte(b, ' ');
        hs_uint(b, (unsigned long)bytes[i]);
    }
    hs_text(b, " ]");
}

/* ---- one session turn ---------------------------------------------------- */

static int http_run_expression(const char *src, r0_s1_outcome *oc) {
    cell save_lhp = M[GC_LOADER_HP];
    int perr = 0;
    cell prog = r0_s1_parse(src, &perr);
    if (perr) {
        r0_s1_session_parse_error(oc);
        M[GC_LOADER_HP] = save_lhp;
        return -1;
    }
    int r = r0_s1_session_run_block(prog, oc);
    M[GC_LOADER_HP] = save_lhp;
    return r;
}

static void http_outcome_text(const r0_s1_outcome *oc, char *err, size_t errcap) {
    switch (oc->status) {
    case R0S1_OUT_OK:
        snprintf(err, errcap, "ok");
        break;
    case R0S1_OUT_PARSE_ERROR:
        snprintf(err, errcap, "parse error (%s)",
                 r0_s1_outcome_detail_name(oc->detail));
        break;
    case R0S1_OUT_RESOURCE_ERROR:
        snprintf(err, errcap, "resource error (%s)",
                 r0_s1_outcome_detail_name(oc->detail));
        break;
    case R0S1_OUT_UNCAUGHT_SIN:
        snprintf(err, errcap, "uncaught SIN! (%s)",
                 r0_s1_outcome_status_name(oc->status));
        break;
    case R0S1_OUT_HALT:
        snprintf(err, errcap, "machine halt (%s)",
                 r0_s1_outcome_detail_name(oc->detail));
        break;
    default:
        snprintf(err, errcap, "unknown session outcome %d", oc->status);
        break;
    }
}

/* ---- Glon-side listener configuration ----------------------------------- */

int glon_http_take_listen(int *port, char *err, size_t errcap) {
    r0_s1_outcome oc;
    if (http_run_expression("[ http/take-listen ]", &oc) != 0 ||
        oc.status != R0S1_OUT_OK) {
        http_outcome_text(&oc, err, errcap);
        return -1;
    }
    if (oc.count <= 0 ||
        (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE)) {
        return 0;
    }
    if (oc.count != 1) {
        snprintf(err, errcap, "http/take-listen returned %d values", oc.count);
        return -1;
    }
    cell v = r0_s1_result(0, oc.count);
    if (r0_tag(v) != T_BLOCK) {
        snprintf(err, errcap, "http/take-listen did not return a BLOCK or NONE");
        return -1;
    }
    cell p = r0_untag(v);
    if (M[p] != 2) {
        snprintf(err, errcap, "http/take-listen block shape");
        return -1;
    }
    cell pv = M[p + BLK_DATA + 1];
    if (r0_tag(pv) != T_INT) {
        snprintf(err, errcap, "http/take-listen port is not an integer");
        return -1;
    }
    long n = (long)int_val(pv);
    if (n < 1 || n > 65535) {
        snprintf(err, errcap, "http/take-listen port %ld is out of range", n);
        return -1;
    }
    *port = (int)n;
    return 1;
}

/* ---- WF-2 request policy (GLON-WEB-FOUNDATION-01) ------------------------ */

static int http_ci_prefix(const char *s, const char *p) {
    return strncasecmp(s, p, strlen(p)) == 0;
}

/* Normalise an origin "scheme://host[:port]" (scheme https or http, host
 * lower-cased, the scheme's default port dropped, one trailing "/" allowed in
 * configuration).  Path, query, fragment and user info are refused.  0 on
 * success. */
static int http_origin_normalise(const char *in, char *out, size_t cap) {
    const char *scheme, *p;
    unsigned long defport;
    if (http_ci_prefix(in, "https://")) { scheme = "https"; p = in + 8; defport = 443; }
    else if (http_ci_prefix(in, "http://")) { scheme = "http"; p = in + 7; defport = 80; }
    else return -1;
    size_t n = strlen(p);
    if (n && p[n - 1] == '/') n--;
    if (n == 0 || n >= GLON_HTTP_ORIGIN_CAP) return -1;
    char host[GLON_HTTP_ORIGIN_CAP];
    size_t hl = n;
    const char *port = NULL;
    if (p[0] == '[') {                              /* [IPv6] */
        const char *rb = memchr(p, ']', n);
        if (!rb) return -1;
        hl = (size_t)(rb - p) + 1;
        if (hl < n) {
            if (p[hl] != ':') return -1;
            port = p + hl + 1;
        }
        for (size_t i = 1; i + 1 < hl; i++)
            if (!isxdigit((unsigned char)p[i]) && p[i] != ':' && p[i] != '.') return -1;
    } else {
        const char *c = memchr(p, ':', n);
        if (c) { hl = (size_t)(c - p); port = c + 1; }
        for (size_t i = 0; i < hl; i++)
            if (!isalnum((unsigned char)p[i]) && p[i] != '.' && p[i] != '-') return -1;
    }
    if (hl == 0) return -1;
    for (size_t i = 0; i < hl; i++) host[i] = (char)tolower((unsigned char)p[i]);
    host[hl] = 0;
    unsigned long pv = defport;
    if (port) {
        size_t pl = n - (size_t)(port - p);
        if (pl == 0 || pl > 5) return -1;
        pv = 0;
        for (size_t i = 0; i < pl; i++) {
            if (port[i] < '0' || port[i] > '9') return -1;
            pv = pv * 10 + (unsigned long)(port[i] - '0');
        }
        if (pv == 0 || pv > 65535) return -1;
    }
    int w = pv == defport ? snprintf(out, cap, "%s://%s", scheme, host)
                          : snprintf(out, cap, "%s://%s:%lu", scheme, host, pv);
    return (w < 0 || (size_t)w >= cap) ? -1 : 0;
}

/* The value of request header `name` (the last occurrence) and how many times
 * it occurs.  Scans every parsed header, not only those passed to Glon. */
static const char *http_req_header(const struct mg_request_info *ri,
                                   const char *name, int *count) {
    const char *v = NULL;
    int c = 0;
    for (int i = 0; ri && i < ri->num_headers; i++) {
        const char *hn = ri->http_headers[i].name;
        if (hn && strcasecmp(hn, name) == 0) {
            v = ri->http_headers[i].value ? ri->http_headers[i].value : "";
            c++;
        }
    }
    if (count) *count = c;
    return v;
}

/* Forwarded and proxy-identity headers: passed to Glon only from a trusted
 * proxy. */
static int http_forwarded_header(const char *name) {
    return strcasecmp(name, "Forwarded") == 0
        || strcasecmp(name, "X-Real-IP") == 0
        || http_ci_prefix(name, "X-Forwarded-")
        || http_ci_prefix(name, "X-Glon-");
}

static void http_addr_norm(const char *in, char *out, size_t cap) {
    if (strncasecmp(in, "::ffff:", 7) == 0 && strchr(in + 7, '.')) in += 7;
    size_t i = 0;
    for (; in[i] && i + 1 < cap; i++) out[i] = (char)tolower((unsigned char)in[i]);
    out[i] = 0;
}

static int http_addr_trusted(const char *addr) {
    char a[GLON_HTTP_ADDR_CAP], t[GLON_HTTP_ADDR_CAP];
    http_addr_norm(addr, a, sizeof a);
    for (unsigned i = 0; i < http.cfg.trusted_proxy_count; i++) {
        http_addr_norm(http.cfg.trusted_proxies[i], t, sizeof t);
        if (strcmp(a, t) == 0) return 1;
    }
    return 0;
}

static int http_peer_trusted(const struct mg_request_info *ri) {
    return ri && http.cfg.trusted_proxy_count && http_addr_trusted(ri->remote_addr);
}

/* One X-Forwarded-For entry, trimmed, copied to out if it is a well-formed
 * IPv4/IPv6 literal (hex digits, ':' and '.', at least one digit).  1 = ok. */
static int http_xff_entry(const char *s, size_t n, char *out, size_t cap) {
    while (n && (*s == ' ' || *s == '\t')) { s++; n--; }
    while (n && (s[n - 1] == ' ' || s[n - 1] == '\t')) n--;
    if (n == 0 || n >= GLON_HTTP_ADDR_CAP || n >= cap) return 0;
    int sep = 0;
    for (size_t i = 0; i < n; i++) {
        if (s[i] == ':' || s[i] == '.') sep = 1;
        else if (!isxdigit((unsigned char)s[i])) return 0;
    }
    if (!sep) return 0;
    char tmp[GLON_HTTP_ADDR_CAP];
    memcpy(tmp, s, n);
    tmp[n] = 0;
    http_addr_norm(tmp, out, cap);
    return 1;
}

/* The resolved client address.  From an untrusted peer: the peer.  From a
 * --http-trusted-proxy: X-Forwarded-For (every occurrence, joined in order)
 * is read right to left, skipping entries that are themselves trusted
 * proxies; the first other entry is the client.  A malformed entry stops the
 * walk and the nearest trusted hop is used instead.  Forwarded and X-Real-IP
 * are never used to resolve the client. */
static void http_client_addr(const struct mg_request_info *ri, int trusted,
                             char *out, size_t cap) {
    http_addr_norm(ri ? ri->remote_addr : "", out, cap);
    if (!trusted) return;
    enum { MAXE = 32 };
    const char *es[MAXE];
    size_t el[MAXE];
    int ne = 0;
    for (int i = 0; i < ri->num_headers; i++) {
        const char *hn = ri->http_headers[i].name, *v = ri->http_headers[i].value;
        if (!hn || !v || strcasecmp(hn, "X-Forwarded-For") != 0) continue;
        for (;;) {
            const char *c = strchr(v, ',');
            size_t n = c ? (size_t)(c - v) : strlen(v);
            if (ne == MAXE) {                     /* keep the right-most MAXE */
                memmove(es, es + 1, sizeof es[0] * (MAXE - 1));
                memmove(el, el + 1, sizeof el[0] * (MAXE - 1));
                ne--;
            }
            es[ne] = v; el[ne] = n; ne++;
            if (!c) break;
            v = c + 1;
        }
    }
    char e[GLON_HTTP_ADDR_CAP];
    for (int k = ne - 1; k >= 0; k--) {
        if (!http_xff_entry(es[k], el[k], e, sizeof e)) return;   /* nearest trusted hop */
        snprintf(out, cap, "%s", e);
        if (!http_addr_trusted(e)) return;
    }
}

static int http_safe_method(const char *m) {
    return strcmp(m, "GET") == 0 || strcmp(m, "HEAD") == 0 || strcmp(m, "OPTIONS") == 0;
}

/* PREFIX covers PREFIX itself and PREFIX/...; a PREFIX ending in / covers
 * everything below it.  /hook never covers /hooks or /hook-admin. */
static int http_path_in(const char *path, const char *const *list, unsigned count) {
    for (unsigned i = 0; i < count; i++) {
        const char *p = list[i];
        size_t n = strlen(p);
        if (n && strncmp(path, p, n) == 0 &&
            (path[n] == 0 || path[n] == '/' || p[n - 1] == '/'))
            return 1;
    }
    return 0;
}

static int http_path_excepted(const char *path) {
    return http_path_in(path, http.cfg.cross_origin_paths, http.cfg.cross_origin_path_count);
}

/* WF-5: --http-static-cache revalidate applies only to these paths. */
static int http_static_public(const char *path) {
    return http_path_in(path, http.cfg.static_public, http.cfg.static_public_count);
}

/* 1 = the public origin, 2 = a --http-trusted-origin exception, 0 = neither. */
static int http_origin_kind(const char *norm, const struct mg_request_info *ri) {
    if (http.origin[0]) {
        if (strcmp(norm, http.origin) == 0) return 1;
    } else {
        const char *host = http_req_header(ri, "Host", NULL);
        char own[GLON_HTTP_ORIGIN_CAP + 8], ownn[GLON_HTTP_ORIGIN_CAP];
        if (host && snprintf(own, sizeof own, "https://%s", host) < (int)sizeof own &&
            http_origin_normalise(own, ownn, sizeof ownn) == 0 &&
            strcmp(norm, ownn) == 0)
            return 1;
    }
    for (unsigned i = 0; i < http.cfg.trusted_origin_count; i++)
        if (strcmp(norm, http.trusted_origin[i]) == 0) return 2;
    return 0;
}

/* NULL lets the request through; otherwise the reason it is refused (403).
 * Requests without Origin and Sec-Fetch-Site (non-browser clients) pass: the
 * gate stops browsers from carrying a user's ambient credentials across
 * origins and is never a substitute for authentication or CSRF tokens. */
static const char *http_cross_origin_refusal(const struct mg_request_info *ri,
                                             const char *method, const char *path) {
    if (http_safe_method(method) || http_path_excepted(path)) return NULL;
    int no = 0, ns = 0;
    const char *origin = http_req_header(ri, "Origin", &no);
    const char *site = http_req_header(ri, "Sec-Fetch-Site", &ns);
    if (no > 1 || ns > 1) return "duplicate Origin or Sec-Fetch-Site header";
    int kind = 0;
    if (origin) {
        char norm[GLON_HTTP_ORIGIN_CAP];
        if (strcmp(origin, "null") == 0 ||
            http_origin_normalise(origin, norm, sizeof norm) != 0)
            return "opaque or malformed Origin";
        kind = http_origin_kind(norm, ri);
        if (!kind) return "Origin not allowed";
    }
    if (site) {
        if (strcasecmp(site, "same-origin") == 0 || strcasecmp(site, "none") == 0)
            return NULL;
        if (strcasecmp(site, "same-site") == 0 || strcasecmp(site, "cross-site") == 0)
            return kind == 2 ? NULL : "cross-origin request";
        return "unknown Sec-Fetch-Site";
    }
    return NULL;
}

/* An application Set-Cookie value with Secure and SameSite=Lax added when
 * missing (the server is TLS-only). */
static void http_cookie_harden(const char *v, char *out, size_t cap) {
    int secure = 0, samesite = 0;
    const char *s = strchr(v, ';');
    while (s) {
        s++;
        while (*s == ' ' || *s == '\t') s++;
        const char *e = strchr(s, ';');
        size_t n = e ? (size_t)(e - s) : strlen(s);
        while (n && (s[n - 1] == ' ' || s[n - 1] == '\t')) n--;
        if (n == 6 && strncasecmp(s, "secure", 6) == 0) secure = 1;
        if (n > 8 && strncasecmp(s, "samesite=", 9) == 0) samesite = 1;
        s = e;
    }
    snprintf(out, cap, "%s%s%s", v, secure ? "" : "; Secure",
             samesite ? "" : "; SameSite=Lax");
}

static int http_value_in(const char *v, const char *const *set) {
    for (; *set; set++)
        if (strcasecmp(v, *set) == 0) return 1;
    return 0;
}

/* ---- request dispatch and response extraction --------------------------- */

#ifdef R0S1_HOST_VALUES
/* GPK-1 R3: the http/dispatch program built natively -- the program the
 * source path parses, [ http/dispatch ID mk-string [M] mk-string [P]
 * mk-string [Q] mk-string [BODY] reduce [ mk-string [NAME] mk-string [VALUE]
 * ... ] ], with each field's bytes one block of any length (the parser
 * refuses a literal of more than 511 values). */
static cell hv_text(r0_s1_hv *h, cell *e, int *n, const unsigned char *bytes, size_t len) {
    e[(*n)++] = r0_s1_hv_word(h, "mk-string");
    return e[(*n)++] = r0_s1_hv_bytes(h, bytes, len);
}
static int http_dispatch_native(unsigned long id, const char *method,
                                const char *path, const char *query,
                                const unsigned char *body, size_t body_len,
                                const struct mg_request_info *ri,
                                char *err, size_t errcap) {
    r0_s1_hv h;
    r0_s1_hv_begin(&h);
    cell e[16], hs[4 * GLON_HTTP_MAX_REQUEST_HEADERS];
    int n = 0, nh = 0;
    int trusted = http_peer_trusted(ri);
    char peer[GLON_HTTP_ADDR_CAP], client[GLON_HTTP_ADDR_CAP];
    http_addr_norm(ri ? ri->remote_addr : "", peer, sizeof peer);
    http_client_addr(ri, trusted, client, sizeof client);
    e[n++] = r0_s1_hv_word(&h, "http/dispatch");
    e[n++] = r0_s1_hv_int(&h, (long long)id);
    hv_text(&h, e, &n, (const unsigned char *)method, strlen(method));
    hv_text(&h, e, &n, (const unsigned char *)path, strlen(path));
    hv_text(&h, e, &n, (const unsigned char *)query, strlen(query));
    hv_text(&h, e, &n, body, body_len);
    e[n++] = r0_s1_hv_word(&h, "reduce");
    unsigned count = ri ? (unsigned)ri->num_headers : 0, passed = 0;
    for (unsigned i = 0; i < count && passed < GLON_HTTP_MAX_REQUEST_HEADERS; i++) {
        const char *name = ri->http_headers[i].name ? ri->http_headers[i].name : "";
        const char *value = ri->http_headers[i].value ? ri->http_headers[i].value : "";
        if (!trusted && http_forwarded_header(name)) continue;
        hv_text(&h, hs, &nh, (const unsigned char *)name, strlen(name));
        hv_text(&h, hs, &nh, (const unsigned char *)value, strlen(value));
        passed++;
    }
    e[n++] = r0_s1_hv_block(&h, hs, (size_t)nh);
    hv_text(&h, e, &n, (const unsigned char *)peer, strlen(peer));
    hv_text(&h, e, &n, (const unsigned char *)client, strlen(client));
    cell prog = r0_s1_hv_block(&h, e, (size_t)n);
    r0_s1_outcome oc;
    int kind = r0_s1_hv_failed(&h);
    if (kind) {
        r0_s1_hv_abort(&h);
        r0_s1_session_load_error(kind, &oc);
        http_outcome_text(&oc, err, errcap);
        return -1;
    }
    r0_s1_session_run_block(prog, &oc);
    r0_s1_hv_end(&h);
    if (oc.status != R0S1_OUT_OK) {
        http_outcome_text(&oc, err, errcap);
        return -1;
    }
    return 0;
}
#endif

static int http_dispatch(unsigned long id, const char *method,
                         const char *path, const char *query,
                         const unsigned char *body, size_t body_len,
                         const struct mg_request_info *ri,
                         char *err, size_t errcap) {
#ifdef R0S1_HOST_VALUES
    if (http.cfg.host_bridge_native)
        return http_dispatch_native(id, method, path, query, body, body_len, ri, err, errcap);
#endif
    char src[GLON_HTTP_SRC_CAP];
    http_src b = { src, 0, sizeof src, 0 };

    hs_text(&b, "[ http/dispatch ");
    hs_uint(&b, id);
    hs_byte(&b, ' ');
    hs_string(&b, (const unsigned char *)method, strlen(method));
    hs_byte(&b, ' ');
    hs_string(&b, (const unsigned char *)path, strlen(path));
    hs_byte(&b, ' ');
    hs_string(&b, (const unsigned char *)query, strlen(query));
    hs_byte(&b, ' ');
    hs_string(&b, body, body_len);
    hs_byte(&b, ' ');
    hs_text(&b, "reduce [");
    int trusted = http_peer_trusted(ri);
    unsigned nh = ri ? (unsigned)ri->num_headers : 0, passed = 0;
    for (unsigned i = 0; i < nh && passed < GLON_HTTP_MAX_REQUEST_HEADERS; i++) {
        const char *name = ri->http_headers[i].name ? ri->http_headers[i].name : "";
        const char *value = ri->http_headers[i].value ? ri->http_headers[i].value : "";
        if (!trusted && http_forwarded_header(name)) continue;
        hs_byte(&b, ' ');
        hs_string(&b, (const unsigned char *)name, strlen(name));
        hs_byte(&b, ' ');
        hs_string(&b, (const unsigned char *)value, strlen(value));
        passed++;
    }
    char peer[GLON_HTTP_ADDR_CAP], client[GLON_HTTP_ADDR_CAP];
    http_addr_norm(ri ? ri->remote_addr : "", peer, sizeof peer);
    http_client_addr(ri, trusted, client, sizeof client);
    hs_text(&b, " ] ");
    hs_string(&b, (const unsigned char *)peer, strlen(peer));
    hs_byte(&b, ' ');
    hs_string(&b, (const unsigned char *)client, strlen(client));
    hs_text(&b, " ]");
    if (b.overflow || b.len + 1 >= b.cap) {
        /* Nothing reached Glon: refuse this request only (413). */
        snprintf(err, errcap, "dispatch source is too large");
        return -2;
    }
    src[b.len] = 0;

    r0_s1_outcome oc;
    if (http_run_expression(src, &oc) != 0 || oc.status != R0S1_OUT_OK) {
        http_outcome_text(&oc, err, errcap);
        return -1;
    }
    return 0;
}

static int copy_glon_string(cell v, unsigned char *out, size_t cap,
                            size_t *out_len, char *err, size_t errcap) {
    if (r0_tag(v) != T_STRING) {
        snprintf(err, errcap, "response field is not a STRING!");
        return -1;
    }
    cell p = r0_untag(v);
    cell n = M[p];
    if (n < 0 || (size_t)n > cap) {
        snprintf(err, errcap, "response field is too large");
        return -1;
    }
    for (cell i = 0; i < n; i++) out[i] = (unsigned char)M[p + 1 + i];
    *out_len = (size_t)n;
    return 0;
}

/* A response body may be a STRING! or a nested block of STRING!/BLOCK!
 * parts.  The host flattens it in order into one bounded transport buffer, so
 * an application can compose a long page without repeated string copying. */
static int http_copy_body_part(cell v, unsigned char *out, size_t cap,
                               size_t *used, int depth,
                               char *err, size_t errcap) {
    if (depth > 256) {
        snprintf(err, errcap, "response body nesting is too deep");
        return -1;
    }
    if (r0_tag(v) == T_STRING) {
        cell p = r0_untag(v);
        cell n = M[p];
        if (n < 0 || (size_t)n > cap - *used) {
            snprintf(err, errcap, "response body is too large");
            return -1;
        }
        for (cell i = 0; i < n; i++) out[*used + (size_t)i] = (unsigned char)M[p + 1 + i];
        *used += (size_t)n;
        return 0;
    }
    if (r0_tag(v) == T_BLOCK) {
        cell p = r0_untag(v);
        cell n = M[p];
        for (cell i = 0; i < n; i++) {
            if (http_copy_body_part(M[p + BLK_DATA + i], out, cap, used,
                                    depth + 1, err, errcap) != 0)
                return -1;
        }
        return 0;
    }
    snprintf(err, errcap, "response body part is not a STRING! or BLOCK!");
    return -1;
}

static int http_take_body(cell bv, http_response *out, char *err, size_t errcap) {
    out->body_len = 0;
    return http_copy_body_part(bv, out->body, sizeof out->body,
                               &out->body_len, 0, err, errcap);
}

static int copy_header_string(cell v, char *out, size_t cap,
                              char *err, size_t errcap) {
    size_t n = 0;
    if (copy_glon_string(v, (unsigned char *)out, cap - 1, &n, err, errcap) != 0)
        return -1;
    out[n] = 0;
    return 0;
}

/* `headers` is NONE or an alternating block of STRING! name/value pairs.  The
 * host owns Content-Type, Content-Length and Connection; those names are
 * filtered when the response is written. */
static int http_take_headers(cell hv, http_response *out,
                             char *err, size_t errcap) {
    out->header_count = 0;
    if (hv == R0_NONE) return 0;
    if (r0_tag(hv) != T_BLOCK) {
        snprintf(err, errcap, "response headers are not a BLOCK or NONE");
        return -1;
    }
    cell hp = r0_untag(hv);
    cell n = M[hp];
    if (n < 0 || (n % 2) != 0) {
        snprintf(err, errcap, "response headers need name/value pairs");
        return -1;
    }
    unsigned pairs = (unsigned)(n / 2);
    if (pairs > GLON_HTTP_MAX_HEADERS) {
        snprintf(err, errcap, "too many response headers");
        return -1;
    }
    for (unsigned i = 0; i < pairs; i++) {
        cell nv = M[hp + BLK_DATA + i * 2];
        cell vv = M[hp + BLK_DATA + i * 2 + 1];
        char *name = out->header_names[out->header_count];
        char *value = out->header_values[out->header_count];
        if (copy_header_string(nv, name, GLON_HTTP_HEADER_NAME_CAP,
                               err, errcap) != 0) return -1;
        if (name[0] == 0) {
            snprintf(err, errcap, "empty response header name");
            return -1;
        }
        if (copy_header_string(vv, value, GLON_HTTP_HEADER_VALUE_CAP,
                               err, errcap) != 0) return -1;
        out->header_count++;
    }
    return 0;
}

/* GL-RUNTIME-REQUEST-ISOLATION: once the response is known to belong to the
 * active request (a 5-item BLOCK whose id matches), a bad status, content
 * type, header or body is that response's fault: *rejected is set and the
 * caller answers the request with a 500 and keeps serving.  A malformed
 * envelope or a mismatched id remains fatal (the session's request
 * bookkeeping can no longer be trusted). */
static int http_take_response(unsigned long expected, http_response *out,
                              int *have, int *rejected,
                              char *err, size_t errcap) {
    r0_s1_outcome oc;
    *have = 0;
    *rejected = 0;
    if (http_run_expression("[ http/take-response ]", &oc) != 0 ||
        oc.status != R0S1_OUT_OK) {
        http_outcome_text(&oc, err, errcap);
        return -1;
    }
    if (oc.count <= 0 ||
        (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE)) {
        return 0;
    }
    if (oc.count != 1) {
        snprintf(err, errcap, "http/take-response returned %d values", oc.count);
        return -1;
    }
    cell v = r0_s1_result(0, oc.count);
    if (r0_tag(v) != T_BLOCK) {
        snprintf(err, errcap, "http/take-response did not return a BLOCK or NONE");
        return -1;
    }
    cell p = r0_untag(v);
    if (M[p] != 5) {
        snprintf(err, errcap, "http/take-response block shape");
        return -1;
    }
    cell idv = M[p + BLK_DATA];
    cell sv = M[p + BLK_DATA + 1];
    cell tv = M[p + BLK_DATA + 2];
    cell hv = M[p + BLK_DATA + 3];
    cell bv = M[p + BLK_DATA + 4];
    if (r0_tag(idv) != T_INT || r0_tag(sv) != T_INT) {
        snprintf(err, errcap, "response id/status are not integers");
        return -1;
    }
    if ((unsigned long)int_val(idv) != expected) {
        snprintf(err, errcap, "response id does not match the active request");
        return -1;
    }
    long status = (long)int_val(sv);
    if (status < 100 || status > 599) {
        snprintf(err, errcap, "response status %ld is out of range", status);
        *rejected = 1;
        return 0;
    }
    out->status = (int)status;
    size_t tlen = 0;
    if (copy_glon_string(tv, (unsigned char *)out->ctype,
                         GLON_HTTP_CTYPE_CAP - 1, &tlen, err, errcap) != 0) {
        *rejected = 1;
        return 0;
    }
    out->ctype[tlen] = 0;
    if (http_take_headers(hv, out, err, errcap) != 0 ||
        http_take_body(bv, out, err, errcap) != 0) {
        *rejected = 1;
        return 0;
    }
    *have = 1;
    return 0;
}

static int http_app_stopped(void) {
    r0_s1_outcome oc;
    if (http_run_expression("[ http/stopped? ]", &oc) != 0 ||
        oc.status != R0S1_OUT_OK || oc.count != 1) {
        return 0;
    }
    cell v = r0_s1_result(0, oc.count);
    if (r0_tag(v) != T_INT) return 0;
    return int_val(v) != 0;
}

/* ---- HTTP transport ------------------------------------------------------ */

/* Headers the host always writes itself; an application value is dropped. */
static int http_header_managed(const char *name) {
    return strcasecmp(name, "Content-Type") == 0
        || strcasecmp(name, "Content-Length") == 0
        || strcasecmp(name, "Connection") == 0
        || strcasecmp(name, "Transfer-Encoding") == 0
        || strcasecmp(name, "Cache-Control") == 0
        || strcasecmp(name, "X-Content-Type-Options") == 0
        || strcasecmp(name, "Strict-Transport-Security") == 0;
}

/* WF-2 defaults an application may only tighten. */
static const char *const http_xfo_strict[] = { "DENY", "SAMEORIGIN", NULL };
static const char *const http_referrer_strict[] = {
    "no-referrer", "same-origin", "strict-origin",
    "strict-origin-when-cross-origin", NULL };

static int http_send_response(struct mg_connection *conn,
                              const http_response *r) {
    char len[32];
    snprintf(len, sizeof len, "%lu", (unsigned long)r->body_len);
    const char *xfo = "DENY", *referrer = "same-origin";
    unsigned weakened = 0;
    if (mg_response_header_start(conn, r->status) < 0) return -1;
    if (mg_response_header_add(conn, "Content-Type", r->ctype, -1) < 0) return -1;
    if (mg_response_header_add(conn, "Content-Length", len, -1) < 0) return -1;
    if (!http.cfg.keep_alive &&
        mg_response_header_add(conn, "Connection", "close", -1) < 0) return -1;
    for (unsigned i = 0; i < r->header_count; i++) {
        const char *name = r->header_names[i], *value = r->header_values[i];
        if (http_header_managed(name)) {
            if ((strcasecmp(name, "Cache-Control") == 0 && strcasecmp(value, "no-store") != 0) ||
                (strcasecmp(name, "X-Content-Type-Options") == 0 && strcasecmp(value, "nosniff") != 0) ||
                strcasecmp(name, "Strict-Transport-Security") == 0)
                weakened++;
            continue;
        }
        if (strcasecmp(name, "X-Frame-Options") == 0) {
            if (http_value_in(value, http_xfo_strict)) xfo = value; else weakened++;
            continue;
        }
        if (strcasecmp(name, "Referrer-Policy") == 0) {
            if (http_value_in(value, http_referrer_strict)) referrer = value; else weakened++;
            continue;
        }
        if (strcasecmp(name, "Set-Cookie") == 0) {
            char cookie[GLON_HTTP_HEADER_VALUE_CAP + 32];
            http_cookie_harden(value, cookie, sizeof cookie);
            if (mg_response_header_add(conn, name, cookie, -1) < 0) return -1;
            continue;
        }
        if (mg_response_header_add(conn, name, value, -1) < 0) return -1;
    }
    if (mg_response_header_add(conn, "Cache-Control", "no-store", -1) < 0 ||
        mg_response_header_add(conn, "X-Content-Type-Options", "nosniff", -1) < 0 ||
        mg_response_header_add(conn, "X-Frame-Options", xfo, -1) < 0 ||
        mg_response_header_add(conn, "Referrer-Policy", referrer, -1) < 0)
        return -1;
    if (http.cfg.hsts) {
        char hsts[48];
        snprintf(hsts, sizeof hsts, "max-age=%u", http.cfg.hsts);
        if (mg_response_header_add(conn, "Strict-Transport-Security", hsts, -1) < 0) return -1;
    }
    if (weakened) {
        pthread_mutex_lock(&http.lock);
        http.weakened += weakened;
        pthread_mutex_unlock(&http.lock);
    }
    if (mg_response_header_send(conn) < 0) return -1;
    if (r->body_len > 0) {
        int n = mg_write(conn, r->body, r->body_len);
        if (n < 0 || (size_t)n != r->body_len) return -1;
    }
    return 0;
}

static void http_fill_text(http_response *r, int status,
                           const char *ctype, const char *text) {
    size_t n = strlen(text);
    if (n > sizeof r->body) n = sizeof r->body;
    memset(r, 0, offsetof(http_response, body));
    r->status = status;
    snprintf(r->ctype, sizeof r->ctype, "%s", ctype);
    r->body_len = n;
    memcpy(r->body, text, n);
}

static int http_send_text(struct mg_connection *conn, int status,
                          const char *ctype, const char *text) {
    http_response r;
    http_fill_text(&r, status, ctype, text);
    return http_send_response(conn, &r);
}

/* Counters shared by the worker threads are updated under the server lock. */
static void http_count(unsigned long *counter) {
    pthread_mutex_lock(&http.lock);
    (*counter)++;
    pthread_mutex_unlock(&http.lock);
}

/* --http-bridge: drain sec/SQLite (pre_pump) and file (pump) work until none
 * remains; a callback of one may queue work for the other.  -1 on failure. */
static int http_drain_services(void) {
    for (int round = 0; round < 100000; round++) {
        int pre = 0;
        if (http.cfg.pre_pump) {
            pre = http.cfg.pre_pump(http.cfg.pre_pump_user);
            if (pre < 0) return -1;
        }
        if (http.pump && http.pump(http.pump_user) != 0) return -1;
        if (pre == 0) {
            if (http.cfg.pre_pump) {
                pre = http.cfg.pre_pump(http.cfg.pre_pump_user);
                if (pre < 0) return -1;
                if (pre > 0) continue;
            }
            return 0;
        }
    }
    return -1;
}

/* What one Glon turn did; the caller applies it to `http` under http.lock. */
typedef struct {
    int counted;                      /* a Glon response (completed++) */
    int stopping;                     /* the application asked to stop */
    int error;                        /* http.errors++ */
    int fatal;                        /* the session can no longer serve */
} http_turn;

static void http_turn_apply(const http_turn *t) {
    if (t->error) http.errors++;
    if (t->fatal) http.fatal = 1;
    if (t->stopping) http.stopping = 1;
}

/* One Glon turn for request `id`: http/dispatch, then (with --http-bridge)
 * the drain, then http/take-response into *r.  Only the thread that may enter
 * Glon calls it (the lock holder; with --http-bridge, the main thread), and it
 * touches no shared server state: the outcome goes to *t. */
static void http_serve(unsigned long id, const char *method, const char *path,
                       const char *query, const unsigned char *body,
                       size_t body_len, const struct mg_request_info *ri,
                       http_response *r, http_turn *t) {
    char err[256];
    memset(t, 0, sizeof *t);
    int dr = http_dispatch(id, method, path, query, body, body_len, ri,
                           err, sizeof err);
    if (dr == -2) {
        fprintf(stderr, "glon: http: request %lu rejected: %s\n", id, err);
        t->error = 1;
        http_fill_text(r, 413, "text/plain; charset=utf-8", "request too large");
    } else if (dr != 0) {
        fprintf(stderr, "glon: http: dispatch %lu: %s\n", id, err);
        t->error = t->fatal = 1;
        http_fill_text(r, 500, "text/plain; charset=utf-8", "Glon dispatch failed");
    } else if (http.cfg.bridge && http_drain_services() != 0) {
        fprintf(stderr, "glon: http: request %lu: service drain failed\n", id);
        t->error = t->fatal = 1;
        http_fill_text(r, 500, "text/plain; charset=utf-8", "Glon service drain failed");
    } else {
        int have = 0, rejected = 0;
        if (http_take_response(id, r, &have, &rejected, err, sizeof err) != 0) {
            fprintf(stderr, "glon: http: response %lu: %s\n", id, err);
            t->error = t->fatal = 1;
            http_fill_text(r, 500, "text/plain; charset=utf-8", "Glon response failed");
        } else if (rejected) {
            fprintf(stderr, "glon: http: response %lu rejected: %s\n", id, err);
            t->error = 1;
            http_fill_text(r, 500, "text/plain; charset=utf-8", "invalid response");
        } else if (!have) {
            t->error = 1;
            http_fill_text(r, 500, "text/plain; charset=utf-8", "no response");
        } else {
            t->counted = 1;
        }
    }
    if (!t->fatal && http_app_stopped()) t->stopping = 1;
}

static unsigned long long http_now_ms(void) {
#ifdef _WIN32
    return (unsigned long long)GetTickCount64();
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (unsigned long long)ts.tv_sec * 1000ull
         + (unsigned long long)ts.tv_nsec / 1000000ull;
#endif
}

/* Wait (http.lock held) until a slot changes or `ms` pass. */
static void http_bridge_wait(unsigned long long ms) {
#ifdef _WIN32
    SleepConditionVariableCS(&http.cond, &http.lock, (DWORD)ms);
#else
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    ts.tv_sec += (time_t)(ms / 1000ull);
    ts.tv_nsec += (long)(ms % 1000ull) * 1000000L;
    if (ts.tv_nsec >= 1000000000L) { ts.tv_sec++; ts.tv_nsec -= 1000000000L; }
    pthread_cond_timedwait(&http.cond, &http.lock, &ts);
#endif
}

/* Main thread, http.lock held on entry and return: run the oldest queued
 * request.  Returns 1 if one ran.  One per call, so the caller checks for a
 * stop between requests.  The lock is released while Glon runs, so workers
 * keep queueing (and timing out) meanwhile; only this thread enters Glon. */
static int http_bridge_run(void) {
    /* A worker cannot take the lock to time itself out while Glon runs, so
     * the owner expires overdue requests before choosing one. */
    unsigned long long now = http_now_ms();
    for (unsigned i = 0; i < GLON_HTTP_THREADS_MAX; i++) {
        http_bridge_slot *q = &http.slot[i];
        if (q->state != BRIDGE_QUEUED || now < q->deadline) continue;
        http.rejected++;
        http_fill_text(q->resp, 503, "text/plain; charset=utf-8",
                       "timed out waiting for the Glon evaluator");
        q->counted = q->stopping = 0;
        q->state = BRIDGE_DONE;
        pthread_cond_broadcast(&http.cond);
    }
    http_bridge_slot *s = NULL;
    for (unsigned i = 0; i < GLON_HTTP_THREADS_MAX; i++) {
        if (http.slot[i].state == BRIDGE_QUEUED && (!s || http.slot[i].id < s->id))
            s = &http.slot[i];
    }
    if (!s) return 0;
    s->state = BRIDGE_PROCESSING;
    if (http.stopping || http.fatal) {
        /* an earlier request asked to stop: this one never enters Glon */
        http.rejected++;
        http_fill_text(s->resp, 503, "text/plain; charset=utf-8", "server stopping");
        s->counted = s->stopping = 0;
    } else {
        /* the slot is PROCESSING: its worker waits and no one else uses it */
        http_turn t;
        pthread_mutex_unlock(&http.lock);
        http_serve(s->id, s->method, s->path, s->query, s->body, s->body_len,
                   s->ri, s->resp, &t);
        pthread_mutex_lock(&http.lock);
        http_turn_apply(&t);
        s->counted = t.counted;
        s->stopping = t.stopping;
    }
    s->state = BRIDGE_DONE;
    pthread_cond_broadcast(&http.cond);
    return 1;
}

/* Main thread at shutdown, http.lock held: queued requests get 503. */
static void http_bridge_cancel_queued(void) {
    for (unsigned i = 0; i < GLON_HTTP_THREADS_MAX; i++) {
        http_bridge_slot *s = &http.slot[i];
        if (s->state != BRIDGE_QUEUED) continue;
        http.rejected++;
        http_fill_text(s->resp, 503, "text/plain; charset=utf-8", "server stopping");
        s->counted = s->stopping = 0;
        s->state = BRIDGE_DONE;
    }
    pthread_cond_broadcast(&http.cond);
}

/* Worker: queue the request for the main thread, wait for its response and
 * write it after the lock is released. */
static int http_bridge_request(struct mg_connection *conn, const char *method,
                               const char *path, const char *query,
                               const unsigned char *body, size_t body_len,
                               const struct mg_request_info *ri) {
    http_response r;
    pthread_mutex_lock(&http.lock);
    if (http.stopping || http.fatal ||
        (http.cfg.max_requests &&
         http.completed + http.inflight >= http.cfg.max_requests)) {
        http.rejected++;
        pthread_mutex_unlock(&http.lock);
        return http_send_text(conn, 503, "text/plain; charset=utf-8",
                              "server stopping") == 0 ? 503 : 500;
    }
    http_bridge_slot *s = NULL;
    for (unsigned i = 0; i < GLON_HTTP_THREADS_MAX; i++)
        if (http.slot[i].state == BRIDGE_EMPTY) { s = &http.slot[i]; break; }
    if (!s) {                           /* more workers than slots: not configured */
        http.rejected++;
        pthread_mutex_unlock(&http.lock);
        return http_send_text(conn, 503, "text/plain; charset=utf-8",
                              "server busy") == 0 ? 503 : 500;
    }
    unsigned long id = ++http.next_id;
    if (id == 0) id = ++http.next_id;   /* ids are opaque; skip 0 */
    s->state = BRIDGE_QUEUED;
    s->id = id;
    s->method = method; s->path = path; s->query = query;
    s->body = body; s->body_len = body_len; s->ri = ri;
    s->resp = &r;
    s->counted = s->stopping = 0;
    http.requests++;
    http.inflight++;
    unsigned long long deadline = http_now_ms() + http.cfg.request_timeout_ms;
    s->deadline = deadline;
    pthread_cond_broadcast(&http.cond);
    while (s->state != BRIDGE_DONE) {
        if (s->state == BRIDGE_QUEUED) {
            unsigned long long now = http_now_ms();
            if (now >= deadline) {
                /* never entered Glon: give the slot back */
                s->state = BRIDGE_EMPTY;
                http.rejected++;
                http.inflight--;
                pthread_mutex_unlock(&http.lock);
                return http_send_text(conn, 503, "text/plain; charset=utf-8",
                                      "timed out waiting for the Glon evaluator") == 0 ? 503 : 500;
            }
            http_bridge_wait(deadline - now < 1000ull ? deadline - now : 1000ull);
        } else {
            http_bridge_wait(1000ull);  /* PROCESSING: Glon work is not interrupted */
        }
    }
    int counted = s->counted, stopping = s->stopping;
    s->state = BRIDGE_EMPTY;
    pthread_mutex_unlock(&http.lock);

    int reply_status = r.status;
    int send_failed = http_send_response(conn, &r) != 0;

    pthread_mutex_lock(&http.lock);
    if (send_failed && counted) http.write_failures++;   /* usually a client disconnect */
    if (counted) http.completed++;
    http.inflight--;
    if (stopping) http.stop_requested = 1;
    pthread_mutex_unlock(&http.lock);
    return reply_status;
}

/* ---- --http-root static files (ACCT-R R3) -------------------------------- */
/* From the production L4A patch: a GET or HEAD for an existing file under the
 * root is served by CivetWeb without entering Glon; anything else (other
 * methods, missing files, API routes) goes to the Glon handler as before.
 * Hardened: off unless --http-root is given; regular files only; no
 * directory listing; no "." / ".." / dot-file components; the resolved path
 * (symlinks followed) must stay under the resolved root.  A directory with
 * an index.html is redirected to its slash form and serves that file. */

/* Resolve `in` to a canonical absolute path (symlinks followed); 0 on
 * success.  *is_dir / *is_reg describe what it names. */
static int http_resolve(const char *in, char *out, size_t cap,
                        int *is_dir, int *is_reg) {
#ifdef _WIN32
    HANDLE h = CreateFileA(in, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                           NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
    if (h == INVALID_HANDLE_VALUE) return -1;
    char buf[MAX_PATH * 2];
    DWORD n = GetFinalPathNameByHandleA(h, buf, (DWORD)sizeof buf,
                                        FILE_NAME_NORMALIZED | VOLUME_NAME_DOS);
    BY_HANDLE_FILE_INFORMATION fi;
    int got = GetFileInformationByHandle(h, &fi) != 0;
    DWORD type = GetFileType(h);
    CloseHandle(h);
    if (n == 0 || n >= sizeof buf || !got) return -1;
    const char *b = buf;
    if (!strncmp(b, "\\\\?\\UNC\\", 8)) return -1;   /* no network roots */
    if (!strncmp(b, "\\\\?\\", 4)) b += 4;
    if (strlen(b) >= cap) return -1;
    strcpy(out, b);
    *is_dir = (fi.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
    *is_reg = !*is_dir && type == FILE_TYPE_DISK;
    return 0;
#else
    char buf[PATH_MAX];
    struct stat st;
    if (!realpath(in, buf) || strlen(buf) >= cap || stat(buf, &st) != 0) return -1;
    strcpy(out, buf);
    *is_dir = S_ISDIR(st.st_mode) != 0;
    *is_reg = S_ISREG(st.st_mode) != 0;
    return 0;
#endif
}

#ifdef _WIN32
#define HTTP_SEP '\\'
#define http_prefix_eq _strnicmp
#else
#define HTTP_SEP '/'
#define http_prefix_eq strncmp
#endif

/* Is the canonical `p` strictly inside the resolved root? */
static int http_under_root(const char *p) {
    size_t n = strlen(http.root);
    if (n == 0 || http_prefix_eq(p, http.root, n) != 0) return 0;
    if (http.root[n - 1] == HTTP_SEP) return p[n] != 0;    /* a drive or / root */
    return p[n] == HTTP_SEP && p[n + 1] != 0;
}

/* `path` names no hidden or parent component and nothing the file system
 * could read as something else. */
static int http_static_name_ok(const char *path) {
    if (path[0] != '/') return 0;
    for (const char *c = path; *c; c++) {
        unsigned char u = (unsigned char)*c;
        if (u < 0x20 || u == 0x7f || u == '\\' || u == ':') return 0;
        if (u == '/' && (c[1] == '.' || c[1] == '/')) return 0;
    }
    return 1;
}

/* Serve `path` from --http-root if it names a regular file (or a directory
 * with index.html).  Returns the status sent, or 0 to pass to Glon. */
static int http_try_static(struct mg_connection *conn, const char *method,
                           const char *path, const char *query) {
    if (!http.root[0]) return 0;
    if (strcmp(method, "GET") != 0 && strcmp(method, "HEAD") != 0) return 0;
    if (!http_static_name_ok(path)) return 0;
    size_t pl = strlen(path);
    int slash = path[pl - 1] == '/';
    char cand[GLON_HTTP_ROOT_CAP + GLON_HTTP_URI_CAP + 16];
    char real[GLON_HTTP_ROOT_CAP + GLON_HTTP_URI_CAP + 16];
    int is_dir = 0, is_reg = 0;
    int n = snprintf(cand, sizeof cand, "%s%s%s", http.root, path, slash ? "index.html" : "");
    if (n < 0 || (size_t)n >= sizeof cand) return 0;
    if (http_resolve(cand, real, sizeof real, &is_dir, &is_reg) != 0 ||
        !http_under_root(real))
        return 0;
    if (is_reg) {
        mg_send_file(conn, real);
        return 200;
    }
    if (!is_dir || slash) return 0;
    /* a directory without the slash: redirect when it has an index */
    char idx[sizeof cand + 16], ireal[sizeof real];
    int dd = 0, ir = 0;
    n = snprintf(idx, sizeof idx, "%s/index.html", cand);
    if (n < 0 || (size_t)n >= sizeof idx ||
        http_resolve(idx, ireal, sizeof ireal, &dd, &ir) != 0 ||
        !ir || !http_under_root(ireal))
        return 0;
    char loc[GLON_HTTP_URI_CAP + GLON_HTTP_QUERY_CAP + 4];
    n = snprintf(loc, sizeof loc, "%s/%s%s", path, query[0] ? "?" : "", query);
    if (n < 0 || (size_t)n >= sizeof loc) return 0;
    for (const char *c = loc; *c; c++)          /* no header injection */
        if ((unsigned char)*c < 0x20) return 0;
    mg_printf(conn, "HTTP/1.1 301 Moved Permanently\r\n"
                    "Location: %s\r\nContent-Length: 0\r\n%s"
                    "Connection: close\r\n\r\n", loc, http.static_headers);
    return 301;
}

static int http_begin_request(struct mg_connection *conn) {
    const struct mg_request_info *ri = mg_get_request_info(conn);
    if (!ri) return 0;

    const char *method = ri->request_method ? ri->request_method : "GET";
    const char *path = ri->local_uri ? ri->local_uri
                      : (ri->request_uri ? ri->request_uri : "/");
    /* CivetWeb parses the query separately; Glon receives it raw (not
     * URL-decoded) and the path is the decoded local URI. */
    const char *query = ri->query_string ? ri->query_string : "";
    if (strlen(method) >= GLON_HTTP_METHOD_CAP ||
        strlen(path) >= GLON_HTTP_URI_CAP ||
        strlen(query) >= GLON_HTTP_QUERY_CAP) {
        http_count(&http.rejected);
        return http_send_text(conn, 414, "text/plain; charset=utf-8",
                              "URI or query too long") == 0 ? 414 : 500;
    }
    const char *refusal = http_cross_origin_refusal(ri, method, path);
    if (refusal) {
        pthread_mutex_lock(&http.lock);
        http.cross_origin_refused++;
        pthread_mutex_unlock(&http.lock);
        return http_send_text(conn, 403, "text/plain; charset=utf-8",
                              "cross-origin request refused") == 0 ? 403 : 500;
    }
    int st = http_try_static(conn, method, path, query);
    if (st) return st;
    /* The source-form bridge writes each string as a literal of at most
     * GLON_HTTP_SOURCE_STRING_MAX values; a longer one would fail dispatch
     * (and stop the server), so it is refused here. */
#ifdef R0S1_HOST_VALUES
    int source_form = !http.cfg.host_bridge_native;
#else
    int source_form = 1;
#endif
    if (source_form) {
        if (strlen(path) > GLON_HTTP_SOURCE_STRING_MAX ||
            strlen(query) > GLON_HTTP_SOURCE_STRING_MAX) {
            http_count(&http.rejected);
            return http_send_text(conn, 414, "text/plain; charset=utf-8",
                                  "URI or query too long for the source bridge (use --host-bridge native)") == 0 ? 414 : 500;
        }
        unsigned nh = (unsigned)ri->num_headers;
        if (nh > GLON_HTTP_MAX_REQUEST_HEADERS) nh = GLON_HTTP_MAX_REQUEST_HEADERS;
        for (unsigned i = 0; i < nh; i++) {
            const char *hn = ri->http_headers[i].name, *hv = ri->http_headers[i].value;
            if ((hn && strlen(hn) > GLON_HTTP_SOURCE_STRING_MAX) ||
                (hv && strlen(hv) > GLON_HTTP_SOURCE_STRING_MAX)) {
                http_count(&http.rejected);
                return http_send_text(conn, 431, "text/plain; charset=utf-8",
                                      "request header too long for the source bridge (use --host-bridge native)") == 0 ? 431 : 500;
            }
        }
    }
    long long declared = ri->content_length;
    int may_have_body = strcasecmp(method, "POST") == 0
                     || strcasecmp(method, "PUT") == 0
                     || strcasecmp(method, "PATCH") == 0;
    if (declared < 0) {
        if (may_have_body) {
            http_count(&http.rejected);
            return http_send_text(conn, 411, "text/plain; charset=utf-8",
                                  "Content-Length required") == 0 ? 411 : 500;
        }
        declared = 0;
    }
    if ((unsigned long long)declared > http.cfg.max_body ||
        (unsigned long long)declared > GLON_HTTP_REQUEST_BODY_HARD) {
        http_count(&http.rejected);
        return http_send_text(conn, 413, "text/plain; charset=utf-8",
                              "request body too large") == 0 ? 413 : 500;
    }
    if (source_form && (unsigned long long)declared > GLON_HTTP_SOURCE_STRING_MAX) {
        http_count(&http.rejected);
        return http_send_text(conn, 413, "text/plain; charset=utf-8",
                              "request body too large for the source bridge (use --host-bridge native)") == 0 ? 413 : 500;
    }

    unsigned char body[GLON_HTTP_REQUEST_BODY_HARD];
    size_t body_len = 0;
    while (body_len < (size_t)declared) {
        int n = mg_read(conn, body + body_len,
                        (size_t)declared - body_len);
        if (n <= 0) {
            http_count(&http.rejected);
            return http_send_text(conn, 400, "text/plain; charset=utf-8",
                                  "incomplete request body") == 0 ? 400 : 500;
        }
        body_len += (size_t)n;
    }

    if (http.cfg.bridge)
        return http_bridge_request(conn, method, path, query, body, body_len, ri);

    /* One Glon evaluation at a time: dispatch, response capture and the host
     * pump run under the lock.  The response is a self-contained copy
     * (http_response), sent after the lock is released, so a slow reader
     * never holds up evaluation for the other workers. */
    http_response r;
    int counted = 0;                    /* a Glon response (completed++) */
    int stopping = 0;
    pthread_mutex_lock(&http.lock);
    /* With several workers a request can arrive after the application asked
     * to stop, or past --http-max-requests: it is refused (503) and never
     * enters Glon, as a single worker guaranteed by construction. */
    if (http.stopping || http.fatal ||
        (http.cfg.max_requests &&
         http.completed + http.inflight >= http.cfg.max_requests)) {
        http.rejected++;
        pthread_mutex_unlock(&http.lock);
        return http_send_text(conn, 503, "text/plain; charset=utf-8",
                              "server stopping") == 0 ? 503 : 500;
    }
    unsigned long id = ++http.next_id;
    if (id == 0) id = ++http.next_id;   /* ids are opaque; skip 0 */
    http.requests++;
    http_turn t;
    http_serve(id, method, path, query, body, body_len, ri, &r, &t);
    http_turn_apply(&t);
    counted = t.counted;
    stopping = t.stopping;
    http.inflight++;

    /* Optional host pump (the file module's asynchronous request queue).  It
     * runs after the dispatch turn, under the same lock, so it never enters
     * the Glon evaluator concurrently with another worker. */
    if (http.pump && http.pump(http.pump_user) != 0) {
        http.errors++;
        http.fatal = 1;
    }
    pthread_mutex_unlock(&http.lock);

    int reply_status = r.status;
    int send_failed = http_send_response(conn, &r) != 0;

    /* completed and stop_requested end the main loop (max_requests,
     * http/stop): set them only once this response has been written. */
    pthread_mutex_lock(&http.lock);
    if (send_failed && counted) http.write_failures++;   /* usually a client disconnect */
    if (counted) http.completed++;
    http.inflight--;
    if (stopping) http.stop_requested = 1;
    pthread_mutex_unlock(&http.lock);

    return reply_status;
}

static void http_signal_handler(int sig) {
    (void)sig;
    signal_stop_flag = 1;
}

#ifdef _WIN32
/* A named event gives the Windows test driver and an embedding host an orderly
 * shutdown path that SIGTERM cannot provide (Windows maps SIGTERM to process
 * termination).  The name is UTF-8 on the Glon command line. */
static HANDLE http_open_stop_event(const char *name) {
    WCHAR wname[512];
    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, name, -1,
                                wname, (int)(sizeof wname / sizeof wname[0]));
    if (n <= 0) return NULL;
    return OpenEventW(SYNCHRONIZE | EVENT_MODIFY_STATE, FALSE, wname);
}
#endif

void glon_http_config_default(glon_http_config *cfg) {
    memset(cfg, 0, sizeof *cfg);
    cfg->bind = "127.0.0.1";
    cfg->max_requests = 0;
    cfg->request_timeout_ms = 10000;
    cfg->max_request_size = 8192;
    cfg->max_body = GLON_HTTP_REQUEST_BODY_DEFAULT;
    cfg->keep_alive = 0;
    cfg->threads = GLON_HTTP_THREADS_DEFAULT;
}

int glon_http_run(const glon_http_config *cfg, int report,
                  glon_http_pump_fn pump, void *pump_user,
                  char *err, size_t errcap) {
    int port = 0;
    int lr = glon_http_take_listen(&port, err, errcap);
    if (lr < 0) return -1;
    if (lr == 0) return 0;                 /* application did not listen */

    if (!cfg->cert || !cfg->cert[0]) {
        snprintf(err, errcap,
                 "the application configured a listener but --http-cert was not supplied");
        return -1;
    }

    memset(&http, 0, sizeof http);
    if (cfg->root) {                    /* --http-root: an existing directory */
        int is_dir = 0, is_reg = 0;
        if (http_resolve(cfg->root, http.root, sizeof http.root, &is_dir, &is_reg) != 0 ||
            !is_dir) {
            snprintf(err, errcap, "--http-root %s is not an accessible directory", cfg->root);
            return -1;
        }
    }
    /* WF-2 request policy: validate and normalise before anything listens. */
    http.origin[0] = 0;
    if (cfg->origin && http_origin_normalise(cfg->origin, http.origin, sizeof http.origin) != 0) {
        snprintf(err, errcap, "--http-origin %s is not scheme://host[:port]", cfg->origin);
        return -1;
    }
    for (unsigned i = 0; i < cfg->trusted_origin_count; i++) {
        if (http_origin_normalise(cfg->trusted_origins[i], http.trusted_origin[i],
                                  sizeof http.trusted_origin[i]) != 0) {
            snprintf(err, errcap, "--http-trusted-origin %s is not scheme://host[:port]",
                     cfg->trusted_origins[i]);
            return -1;
        }
        fprintf(stderr, "glon: http: cross-origin exception: origin %s\n", http.trusted_origin[i]);
    }
    for (unsigned i = 0; i < cfg->cross_origin_path_count; i++) {
        if (cfg->cross_origin_paths[i][0] != '/') {
            snprintf(err, errcap, "--http-cross-origin-path %s must start with /",
                     cfg->cross_origin_paths[i]);
            return -1;
        }
        fprintf(stderr, "glon: http: cross-origin exception: path %s\n", cfg->cross_origin_paths[i]);
    }
    {
        extern int (*mg_glon_static_public)(const char *);   /* third_party/civetweb */
        if (cfg->static_revalidate && cfg->static_public_count == 0) {
            snprintf(err, errcap, "--http-static-cache revalidate needs at least one "
                     "--http-static-public PREFIX (the public, non-personal files)");
            return -1;
        }
        if (cfg->static_public_count && !cfg->static_revalidate) {
            snprintf(err, errcap, "--http-static-public needs --http-static-cache revalidate");
            return -1;
        }
        for (unsigned i = 0; i < cfg->static_public_count; i++) {
            if (cfg->static_public[i][0] != '/') {
                snprintf(err, errcap, "--http-static-public %s must start with /",
                         cfg->static_public[i]);
                return -1;
            }
            fprintf(stderr, "glon: http: static files under %s: Cache-Control: no-cache (revalidate)\n",
                    cfg->static_public[i]);
        }
        mg_glon_static_public = cfg->static_revalidate ? http_static_public : NULL;
    }
    snprintf(http.static_headers, sizeof http.static_headers,
             "X-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\n"
             "Referrer-Policy: same-origin\r\n");
    char hsts_age[16];
    snprintf(hsts_age, sizeof hsts_age, "%u", cfg->hsts);
    if (cfg->hsts) {
        size_t sl = strlen(http.static_headers);
        snprintf(http.static_headers + sl, sizeof http.static_headers - sl,
                 "Strict-Transport-Security: max-age=%u\r\n", cfg->hsts);
    }
    http.cross_origin_refused = 0;
    http.weakened = 0;
    http.cfg = *cfg;
    http.pump = pump;
    http.pump_user = pump_user;
    pthread_mutex_init(&http.lock, NULL);
    pthread_cond_init(&http.cond, NULL);
#ifdef _WIN32
    HANDLE stop_event = NULL;
    if (cfg->stop_event && cfg->stop_event[0]) {
        stop_event = http_open_stop_event(cfg->stop_event);
        if (!stop_event) {
            snprintf(err, errcap, "cannot open shutdown event (win32 %lu)",
                     (unsigned long)GetLastError());
            pthread_mutex_destroy(&http.lock);
            pthread_cond_destroy(&http.cond);
            return -1;
        }
    }
#endif

    char ports[256];
    snprintf(ports, sizeof ports, "%s:%d%s", cfg->bind, port, "s");

    char timeout[32], maxreq[32];
    snprintf(timeout, sizeof timeout, "%u", cfg->request_timeout_ms);
    snprintf(maxreq, sizeof maxreq, "%u", cfg->max_request_size);
    int keep_alive = cfg->keep_alive;
    char threads[16];
    unsigned nthreads = cfg->threads ? cfg->threads : GLON_HTTP_THREADS_DEFAULT;
    if (nthreads > GLON_HTTP_THREADS_MAX) nthreads = GLON_HTTP_THREADS_MAX;
    snprintf(threads, sizeof threads, "%u", nthreads);

    const char *options[] = {
        "listening_ports", ports,
        /* I/O workers: TLS handshakes, request reads, static files and
         * response writes proceed in parallel; Glon evaluation is
         * serialised by http.lock in http_begin_request */
        "num_threads", threads,
        "enable_keep_alive", keep_alive ? "yes" : "no",
        "request_timeout_ms", timeout,
        "max_request_size", maxreq,
        "ssl_certificate", cfg->cert,
        "document_root", ".",
        "decode_url", "yes",
        /* --http-root: never list a directory; types CivetWeb lacks or
         * gives a legacy name (checked before its built-in table) */
        "enable_directory_listing", "no",
        "extra_mime_types",
        ".wasm=application/wasm,.mjs=text/javascript,.woff=font/woff,"
        ".woff2=font/woff2,.ttf=font/ttf,.otf=font/otf,.opus=audio/ogg,"
        ".m4a=audio/mp4,.aac=audio/aac,.wav=audio/wav,.webp=image/webp,"
        ".avif=image/avif,.vtt=text/vtt,.webmanifest=application/manifest+json",
        /* WF-2 defaults on CivetWeb's own responses (static files, errors) */
        "additional_header", "X-Content-Type-Options: nosniff\r\n"
                             "X-Frame-Options: DENY\r\nReferrer-Policy: same-origin",
        cfg->hsts ? "strict_transport_security_max_age" : NULL, hsts_age,
        NULL
    };

    struct mg_callbacks callbacks;
    memset(&callbacks, 0, sizeof callbacks);
    callbacks.begin_request = http_begin_request;

#ifdef _WIN32
    signal(SIGINT, http_signal_handler);
    signal(SIGTERM, http_signal_handler);
    signal_stop_flag = 0;
#else
    struct sigaction sa, old_int, old_term;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = http_signal_handler;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, &old_int);
    sigaction(SIGTERM, &sa, &old_term);
    signal_stop_flag = 0;
#endif

    /* Results the CLI printed while loading the program (a final function
     * value prints "#[func]") sit in stdout's buffer when it is redirected;
     * write them now so a log shows them in order with the server's stderr
     * diagnostics, not after them at exit (GL-RUNTIME-REQUEST-ISOLATION). */
    fflush(stdout);
    struct mg_context *ctx = mg_start(&callbacks, NULL, options);
    if (!ctx) {
        snprintf(err, errcap,
                 "HTTPS listener could not start (bind/TLS configuration failed); "
                 "no insecure fallback was attempted");
#ifdef _WIN32
        signal(SIGINT, SIG_DFL);
        signal(SIGTERM, SIG_DFL);
#else
        sigaction(SIGINT, &old_int, NULL);
        sigaction(SIGTERM, &old_term, NULL);
#endif
#ifdef _WIN32
        if (stop_event) CloseHandle(stop_event);
#endif
        pthread_mutex_destroy(&http.lock);
        pthread_cond_destroy(&http.cond);
        return -1;
    }
    fprintf(stderr, "glon: http: listening on https://%s:%d\n", cfg->bind, port);

    /* The workers update these under http.lock; read them under it too.
     * With --http-bridge this thread is the interpreter owner: it runs the
     * queued requests between the checks. */
    for (;;) {
        pthread_mutex_lock(&http.lock);
#ifdef _WIN32
        if (stop_event && WaitForSingleObject(stop_event, 0) == WAIT_OBJECT_0)
            http.stop_requested = 1;
#endif
        int done = signal_stop_flag || http.stop_requested || http.fatal ||
                   (cfg->max_requests && http.completed >= cfg->max_requests);
        if (done) {
            if (http.cfg.bridge) {      /* later arrivals and queued requests: 503 */
                http.stopping = 1;
                http_bridge_cancel_queued();
            }
            pthread_mutex_unlock(&http.lock);
            /* mg_stop fails the workers' writes: with --http-bridge first let
             * them deliver the answers already made (bounded by the request
             * timeout, which also bounds each write). */
            if (http.cfg.bridge) {
                unsigned long long until = http_now_ms() + http.cfg.request_timeout_ms;
                for (;;) {
                    pthread_mutex_lock(&http.lock);
                    unsigned long left = http.inflight;
                    pthread_mutex_unlock(&http.lock);
                    if (left == 0 || http_now_ms() >= until) break;
                    usleep(5000);
                }
            }
            break;
        }
        if (http.cfg.bridge) {
            if (!http_bridge_run()) http_bridge_wait(10);
            pthread_mutex_unlock(&http.lock);
        } else {
            pthread_mutex_unlock(&http.lock);
            usleep(10000);
        }
    }

    mg_stop(ctx);
#ifdef _WIN32
    if (stop_event) CloseHandle(stop_event);
#endif
#ifdef _WIN32
    signal(SIGINT, SIG_DFL);
    signal(SIGTERM, SIG_DFL);
#else
    sigaction(SIGINT, &old_int, NULL);
    sigaction(SIGTERM, &old_term, NULL);
#endif
    if (http.cfg.bridge ? http_drain_services() != 0
                        : (pump && pump(pump_user) != 0)) {
        http.errors++;
        http.fatal = 1;
    }
    pthread_mutex_destroy(&http.lock);
    pthread_cond_destroy(&http.cond);

    if (report) {
        fprintf(stderr,
                "glon: http: requests=%lu completed=%lu errors=%lu "
                "rejected=%lu write_failures=%lu gc=%ld live_cells=%ld "
                "live_objs=%ld heap_high=%ld free_cells=%ld "
                "cross_origin_refused=%lu weakened=%lu\n",
                http.requests, http.completed, http.errors, http.rejected,
                http.write_failures, r0_s1_gc_count(),
                r0_s1_gc_live_cells(), r0_s1_gc_live_objs(),
                r0_s1_heap_high(), r0_s1_gc_free_cells(),
                http.cross_origin_refused, http.weakened);
    }

    snprintf(err, errcap, "stopped");
    return http.fatal ? -1 : 0;
}

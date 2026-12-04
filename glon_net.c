/* glon_net.c - GPK-2 HC2: the `net` capability's libcurl binding.
 *
 * See glon_net.h for the policy.  This file knows nothing of the Glon runtime:
 * glon.c takes a request from net.glon, fills a glon_net_request, runs
 * glon_net_perform on a worker thread and builds the net/reply program from
 * the glon_net_response.
 */
#define _GNU_SOURCE
#include "glon_net.h"

#include <curl/curl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <time.h>

static const char *const status_words[GLON_NET_STATUS_COUNT] = {
    "ok", "denied", "bad-url", "bad-spec", "dns", "connect", "timeout",
    "tls-verify", "tls", "protocol", "too-large", "redirects"
};

const char *glon_net_status_word(int status) {
    return (status >= 0 && status < GLON_NET_STATUS_COUNT) ? status_words[status] : "protocol";
}

void glon_net_policy_default(glon_net_policy *p) {
    memset(p, 0, sizeof *p);
    p->max_body_hard = GLON_NET_BODY_HARD_DEFAULT;
}

int glon_net_global_init(char *err, size_t errcap) {
    CURLcode rc = curl_global_init(CURL_GLOBAL_DEFAULT);
    if (rc != CURLE_OK) {
        snprintf(err, errcap, "curl_global_init: %s", curl_easy_strerror(rc));
        return -1;
    }
    const curl_version_info_data *v = curl_version_info(CURLVERSION_NOW);
    if (!v || !(v->features & CURL_VERSION_SSL)) {
        snprintf(err, errcap, "libcurl has no TLS support");
        return -1;
    }
    return 0;
}

void glon_net_global_cleanup(void) { curl_global_cleanup(); }

const char *glon_net_version(void) {
    static char buf[128];
    const curl_version_info_data *v = curl_version_info(CURLVERSION_NOW);
    snprintf(buf, sizeof buf, "libcurl %s (%s)", v && v->version ? v->version : "?",
             v && v->ssl_version ? v->ssl_version : "no TLS");
    return buf;
}

/* ---- requests ------------------------------------------------------------ */

void glon_net_request_init(glon_net_request *q, const glon_net_policy *p) {
    memset(q, 0, sizeof *q);
    q->timeout_ms = GLON_NET_TIMEOUT_DEFAULT;
    q->connect_timeout_ms = GLON_NET_CONNECT_DEFAULT;
    q->redirects = GLON_NET_REDIRECTS_DEFAULT;
    q->max_body = GLON_NET_BODY_DEFAULT < p->max_body_hard ? GLON_NET_BODY_DEFAULT : p->max_body_hard;
}

static int is_tchar(unsigned char c) {
    if ((c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')) return 1;
    return c && strchr("!#$%&'*+-.^_`|~", c) != NULL;
}

int glon_net_request_add_header(glon_net_request *q,
                                const unsigned char *name, size_t nlen,
                                const unsigned char *value, size_t vlen,
                                char *detail, size_t detcap) {
    if (q->nheaders >= GLON_NET_MAX_REQ_HEADERS) {
        snprintf(detail, detcap, "more than %u request headers", GLON_NET_MAX_REQ_HEADERS);
        return GLON_NET_BAD_SPEC;
    }
    if (nlen == 0 || nlen + vlen > GLON_NET_MAX_REQ_HEADER) {
        snprintf(detail, detcap, "request header name empty or header over %u bytes", GLON_NET_MAX_REQ_HEADER);
        return GLON_NET_BAD_SPEC;
    }
    for (size_t i = 0; i < nlen; i++)
        if (!is_tchar(name[i])) {
            snprintf(detail, detcap, "request header name has byte %u", name[i]);
            return GLON_NET_BAD_SPEC;
        }
    for (size_t i = 0; i < vlen; i++)
        if (value[i] == '\r' || value[i] == '\n' || value[i] == 0) {
            snprintf(detail, detcap, "request header value has a CR, LF or NUL byte");
            return GLON_NET_BAD_SPEC;
        }
    /* the host owns framing: a GET has no body */
    static const char *const owned[] = { "content-length", "transfer-encoding", "connection",
                                         "upgrade", "te", "expect" };
    for (size_t k = 0; k < sizeof owned / sizeof owned[0]; k++)
        if (strlen(owned[k]) == nlen && !strncasecmp(owned[k], (const char *)name, nlen)) {
            snprintf(detail, detcap, "request header %s is set by the host", owned[k]);
            return GLON_NET_BAD_SPEC;
        }
    char *h = malloc(nlen + vlen + 3), *n = malloc(nlen + 1);
    if (!h || !n) { free(h); free(n); snprintf(detail, detcap, "out of memory"); return GLON_NET_BAD_SPEC; }
    memcpy(n, name, nlen); n[nlen] = 0;
    memcpy(h, name, nlen);
    if (vlen == 0) {            /* libcurl sends "Name;" as an empty header */
        h[nlen] = ';'; h[nlen + 1] = 0;
    } else {
        h[nlen] = ':'; h[nlen + 1] = ' ';
        memcpy(h + nlen + 2, value, vlen); h[nlen + 2 + vlen] = 0;
    }
    q->headers[q->nheaders] = h;
    q->names[q->nheaders] = n;
    q->nheaders++;
    return GLON_NET_OK;
}

int glon_net_request_check(const glon_net_request *q, const glon_net_policy *p,
                           char *detail, size_t detcap) {
    if (q->timeout_ms < 1 || q->timeout_ms > GLON_NET_TIMEOUT_MAX) {
        snprintf(detail, detcap, "timeout %u ms outside 1..%u", q->timeout_ms, GLON_NET_TIMEOUT_MAX);
        return GLON_NET_BAD_SPEC;
    }
    if (q->connect_timeout_ms < 1 || q->connect_timeout_ms > GLON_NET_TIMEOUT_MAX) {
        snprintf(detail, detcap, "connect-timeout %u ms outside 1..%u", q->connect_timeout_ms, GLON_NET_TIMEOUT_MAX);
        return GLON_NET_BAD_SPEC;
    }
    if (q->max_body > p->max_body_hard) {
        snprintf(detail, detcap, "max-body %u over the host's cap %u", q->max_body, p->max_body_hard);
        return GLON_NET_BAD_SPEC;
    }
    if (q->redirects > GLON_NET_REDIRECTS_MAX) {
        snprintf(detail, detcap, "redirects %u over %u", q->redirects, GLON_NET_REDIRECTS_MAX);
        return GLON_NET_BAD_SPEC;
    }
    return GLON_NET_OK;
}

void glon_net_request_free(glon_net_request *q) {
    for (unsigned i = 0; i < q->nheaders; i++) { free(q->headers[i]); free(q->names[i]); }
    q->nheaders = 0;
}

/* ---- URL policy ---------------------------------------------------------- */

typedef struct {
    char scheme[8];
    char host[256];   /* lower-case; IPv6 in brackets, as libcurl gives it */
    char port[8];
} origin;

static int is_loopback_host(const char *h) {
    if (!strcmp(h, "localhost") || !strcmp(h, "[::1]")) return 1;
    /* strict dotted quad 127.a.b.c */
    unsigned a, b, c, d; char tail;
    if (sscanf(h, "%3u.%3u.%3u.%3u%c", &a, &b, &c, &d, &tail) == 4 &&
        a == 127 && b < 256 && c < 256 && d < 256) {
        for (const char *s = h; *s; s++) if (!((*s >= '0' && *s <= '9') || *s == '.')) return 0;
        return 1;
    }
    return 0;
}

static int parse_origin(const char *url, origin *o, char *detail, size_t detcap) {
    memset(o, 0, sizeof *o);
    if (strlen(url) > GLON_NET_MAX_URL) {
        snprintf(detail, detcap, "URL over %u bytes", GLON_NET_MAX_URL);
        return GLON_NET_BAD_URL;
    }
    for (const unsigned char *s = (const unsigned char *)url; *s; s++)
        if (*s <= 0x20 || *s >= 0x7f) {
            snprintf(detail, detcap, "URL has byte %u (percent-encode it)", *s);
            return GLON_NET_BAD_URL;
        }
    CURLU *u = curl_url();
    if (!u) { snprintf(detail, detcap, "out of memory"); return GLON_NET_BAD_URL; }
    int st = GLON_NET_OK;
    char *scheme = NULL, *host = NULL, *port = NULL, *user = NULL, *pass = NULL;
    if (curl_url_set(u, CURLUPART_URL, url, 0) != CURLUE_OK ||
        curl_url_get(u, CURLUPART_SCHEME, &scheme, 0) != CURLUE_OK ||
        curl_url_get(u, CURLUPART_HOST, &host, 0) != CURLUE_OK ||
        curl_url_get(u, CURLUPART_PORT, &port, CURLU_DEFAULT_PORT) != CURLUE_OK) {
        snprintf(detail, detcap, "not an absolute http(s) URL");
        st = GLON_NET_BAD_URL;
    } else if (curl_url_get(u, CURLUPART_USER, &user, 0) == CURLUE_OK ||
               curl_url_get(u, CURLUPART_PASSWORD, &pass, 0) == CURLUE_OK) {
        snprintf(detail, detcap, "credentials in the URL are refused (use an Authorization header)");
        st = GLON_NET_BAD_URL;
    } else if (strlen(scheme) >= sizeof o->scheme || strlen(host) >= sizeof o->host ||
               strlen(port) >= sizeof o->port || !host[0]) {
        snprintf(detail, detcap, "URL scheme, host or port too long or empty");
        st = GLON_NET_BAD_URL;
    } else {
        for (size_t i = 0; scheme[i]; i++) o->scheme[i] = (char)(scheme[i] | 0x20);
        for (size_t i = 0; host[i]; i++)
            o->host[i] = (host[i] >= 'A' && host[i] <= 'Z') ? (char)(host[i] | 0x20) : host[i];
        strcpy(o->port, port);
        if (strcmp(o->scheme, "https") && strcmp(o->scheme, "http")) {
            snprintf(detail, detcap, "scheme %s is not supported (https only)", o->scheme);
            st = GLON_NET_BAD_URL;
        }
    }
    curl_free(scheme); curl_free(host); curl_free(port); curl_free(user); curl_free(pass);
    curl_url_cleanup(u);
    return st;
}

static int check_origin(const glon_net_policy *p, const origin *o, char *detail, size_t detcap) {
    if (!p->allow) {
        snprintf(detail, detcap, "network access is not granted (--allow-net)");
        return GLON_NET_DENIED;
    }
    if (!strcmp(o->scheme, "http") && !is_loopback_host(o->host)) {
        snprintf(detail, detcap, "plain http is allowed only to a loopback host, not %s", o->host);
        return GLON_NET_DENIED;
    }
    if (p->nhosts) {
        unsigned k;
        for (k = 0; k < p->nhosts; k++) if (!strcasecmp(p->hosts[k], o->host)) break;
        if (k == p->nhosts) {
            snprintf(detail, detcap, "host %s is not in --net-allow-host", o->host);
            return GLON_NET_DENIED;
        }
    }
    return GLON_NET_OK;
}

int glon_net_check_url(const glon_net_policy *p, const char *url, char *detail, size_t detcap) {
    origin o;
    if (!p->allow) {            /* denied before anything else is looked at */
        snprintf(detail, detcap, "network access is not granted (--allow-net)");
        return GLON_NET_DENIED;
    }
    int st = parse_origin(url, &o, detail, detcap);
    return st != GLON_NET_OK ? st : check_origin(p, &o, detail, detcap);
}

/* ---- the transfer -------------------------------------------------------- */

typedef struct {
    glon_net_response *r;
    size_t max_body;
    int too_large, malformed;
    /* framing of the current response, taken when its header block ends
       (so chunked trailers cannot change it) */
    int framing_known, has_length, has_te, te_chunked;
} xfer;

/* The last coding of a Transfer-Encoding value, compared with "chunked". */
static int last_coding_chunked(const unsigned char *v, size_t n) {
    while (n && (v[n - 1] == ' ' || v[n - 1] == '\t')) n--;
    size_t i = n;
    while (i && v[i - 1] != ',') i--;
    while (i < n && (v[i] == ' ' || v[i] == '\t')) i++;
    return n - i == 7 && !strncasecmp((const char *)v + i, "chunked", 7);
}

static void note_framing(xfer *x) {
    const glon_net_response *r = x->r;
    x->has_length = x->has_te = x->te_chunked = 0;
    for (unsigned i = 0; i < r->nheaders; i++) {
        if (r->hname_len[i] == 14 && !memcmp(r->hname[i], "content-length", 14))
            x->has_length = 1;
        else if (r->hname_len[i] == 17 && !memcmp(r->hname[i], "transfer-encoding", 17)) {
            x->has_te = 1;   /* the last Transfer-Encoding field decides */
            x->te_chunked = last_coding_chunked(r->hvalue[i], r->hvalue_len[i]);
        }
    }
    x->framing_known = 1;
}

/* RFC 9112 6.3: responses to HEAD, and 1xx, 204 and 304 responses, end at
   their header block whatever their header fields say. */
static int bodyless(long code, int head) {
    return head || (code >= 100 && code < 200) || code == 204 || code == 304;
}

/* An HTTP/1.x response whose body ends only when the connection closes.
   Over TLS libcurl does not tell whether close_notify arrived (libcurl 8.x
   accepts a bare TCP close), so such a body cannot be told from a truncated
   one; HC2 refuses it as 'protocol.  A Transfer-Encoding whose last coding
   is not chunked is close-delimited too (RFC 9112 6.3 rule 4). */
static int close_delimited(const xfer *x, long code, int head) {
    if (bodyless(code, head)) return 0;
    if (!x->framing_known) return 1;
    if (x->has_te) return !x->te_chunked;
    return !x->has_length;
}

static void clear_headers(glon_net_response *r) {
    for (unsigned i = 0; i < r->nheaders; i++) { free(r->hname[i]); free(r->hvalue[i]); }
    r->nheaders = 0;
    r->header_bytes = 0;
}

static size_t on_header(char *data, size_t size, size_t nitems, void *user) {
    xfer *x = user;
    glon_net_response *r = x->r;
    size_t n = size * nitems;
    if (n >= 5 && !memcmp(data, "HTTP/", 5)) {   /* a new (interim, redirect or final) response */
        clear_headers(r);
        x->framing_known = 0;
        return n;
    }
    r->header_bytes += n;
    if (r->header_bytes > GLON_NET_MAX_RESP_HEADER_BYTES) { x->too_large = 2; return 0; }
    size_t len = n;
    while (len && (data[len - 1] == '\n' || data[len - 1] == '\r')) len--;
    if (len == 0) {                               /* end of the header block (or trailers) */
        if (!x->framing_known) note_framing(x);
        return n;
    }
    if (data[0] == ' ' || data[0] == '\t') { x->malformed = 1; return 0; }  /* obsolete folding */
    char *colon = memchr(data, ':', len);
    if (!colon || colon == data) { x->malformed = 1; return 0; }
    for (char *s = data; s < colon; s++) if (!is_tchar((unsigned char)*s)) { x->malformed = 1; return 0; }
    if (r->nheaders >= GLON_NET_MAX_RESP_HEADERS) { x->too_large = 2; return 0; }
    size_t nl = (size_t)(colon - data);
    const char *v = colon + 1, *ve = data + len;
    while (v < ve && (*v == ' ' || *v == '\t')) v++;
    while (ve > v && (ve[-1] == ' ' || ve[-1] == '\t')) ve--;
    size_t vl = (size_t)(ve - v);
    unsigned char *hn = malloc(nl ? nl : 1), *hv = malloc(vl ? vl : 1);
    if (!hn || !hv) { free(hn); free(hv); x->malformed = 1; return 0; }
    for (size_t i = 0; i < nl; i++) {
        unsigned char c = (unsigned char)data[i];
        hn[i] = (c >= 'A' && c <= 'Z') ? (unsigned char)(c | 0x20) : c;
    }
    memcpy(hv, v, vl);
    r->hname[r->nheaders] = hn; r->hname_len[r->nheaders] = nl;
    r->hvalue[r->nheaders] = hv; r->hvalue_len[r->nheaders] = vl;
    r->nheaders++;
    return n;
}

static size_t on_body(char *data, size_t size, size_t nmemb, void *user) {
    xfer *x = user;
    glon_net_response *r = x->r;
    size_t n = size * nmemb;
    if (n > x->max_body - r->body_len) { x->too_large = 1; return 0; }
    if (r->body_len + n > r->body_cap) {
        size_t cap = r->body_cap ? r->body_cap : 4096;
        while (cap < r->body_len + n) cap *= 2;
        if (cap > x->max_body) cap = x->max_body;
        unsigned char *b = realloc(r->body, cap);
        if (!b) { x->too_large = 1; return 0; }
        r->body = b; r->body_cap = cap;
    }
    memcpy(r->body + r->body_len, data, n);
    r->body_len += n;
    return n;
}

static long long now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

static int map_curl(CURLcode rc, const xfer *x) {
    if (x->too_large) return GLON_NET_TOO_LARGE;
    if (x->malformed) return GLON_NET_PROTOCOL;
    switch (rc) {
    case CURLE_UNSUPPORTED_PROTOCOL: return GLON_NET_DENIED;
    case CURLE_URL_MALFORMAT: return GLON_NET_BAD_URL;
    case CURLE_COULDNT_RESOLVE_HOST: return GLON_NET_DNS;
    case CURLE_COULDNT_CONNECT: return GLON_NET_CONNECT;
    case CURLE_OPERATION_TIMEDOUT: return GLON_NET_TIMEOUT;
    case CURLE_PEER_FAILED_VERIFICATION: return GLON_NET_TLS_VERIFY;
#if defined(CURLE_SSL_CACERT) && CURLE_SSL_CACERT != CURLE_PEER_FAILED_VERIFICATION
    case CURLE_SSL_CACERT: return GLON_NET_TLS_VERIFY;
#endif
    case CURLE_SSL_CONNECT_ERROR:
    case CURLE_SSL_CERTPROBLEM:
    case CURLE_SSL_CIPHER:
    case CURLE_SSL_CACERT_BADFILE:
    case CURLE_SSL_ENGINE_NOTFOUND:
    case CURLE_SSL_ENGINE_SETFAILED:
    case CURLE_USE_SSL_FAILED:
        return GLON_NET_TLS;
    case CURLE_FILESIZE_EXCEEDED: return GLON_NET_TOO_LARGE;
    default: return GLON_NET_PROTOCOL;
    }
}

static int same_origin(const origin *a, const origin *b) {
    return !strcmp(a->scheme, b->scheme) && !strcmp(a->host, b->host) && !strcmp(a->port, b->port);
}

static int is_credential_header(const char *name) {
    return !strcasecmp(name, "authorization") || !strcasecmp(name, "cookie") ||
           !strcasecmp(name, "proxy-authorization");
}

void glon_net_perform(const glon_net_policy *p, const glon_net_request *q, glon_net_response *r) {
    memset(r, 0, sizeof *r);
    long long start = now_ms();
    char url[GLON_NET_MAX_URL + 1];
    snprintf(url, sizeof url, "%s", q->url);
    origin first, cur;
    r->status = parse_origin(url, &first, r->detail, sizeof r->detail);
    if (r->status == GLON_NET_OK) r->status = check_origin(p, &first, r->detail, sizeof r->detail);
    if (r->status != GLON_NET_OK) return;
    cur = first;
    int cross_origin = 0;   /* once set, credential headers stay dropped */

    for (unsigned hop = 0;; hop++) {
        long long left = (long long)q->timeout_ms - (now_ms() - start);
        if (left <= 0) {
            r->status = GLON_NET_TIMEOUT;
            snprintf(r->detail, sizeof r->detail, "deadline of %u ms reached after %u redirect(s)", q->timeout_ms, hop);
            return;
        }
        CURL *c = curl_easy_init();
        if (!c) { r->status = GLON_NET_PROTOCOL; snprintf(r->detail, sizeof r->detail, "curl_easy_init failed"); return; }
        struct curl_slist *hl = NULL;
        for (unsigned i = 0; i < q->nheaders; i++) {
            if (cross_origin && is_credential_header(q->names[i])) continue;
            struct curl_slist *t = curl_slist_append(hl, q->headers[i]);
            if (!t) break;
            hl = t;
        }
        xfer x = { r, q->max_body, 0, 0, 0, 0, 0, 0 };
        char errbuf[CURL_ERROR_SIZE];
        errbuf[0] = 0;
        r->body_len = 0;
        clear_headers(r);
        long cto = (long)q->connect_timeout_ms < left ? (long)q->connect_timeout_ms : (long)left;

        curl_easy_setopt(c, CURLOPT_URL, url);
#if LIBCURL_VERSION_NUM >= 0x075500
        curl_easy_setopt(c, CURLOPT_PROTOCOLS_STR, "http,https");
        curl_easy_setopt(c, CURLOPT_REDIR_PROTOCOLS_STR, "https");
#else
        curl_easy_setopt(c, CURLOPT_PROTOCOLS, (long)(CURLPROTO_HTTP | CURLPROTO_HTTPS));
        curl_easy_setopt(c, CURLOPT_REDIR_PROTOCOLS, (long)CURLPROTO_HTTPS);
#endif
        curl_easy_setopt(c, CURLOPT_HTTPGET, 1L);
        curl_easy_setopt(c, CURLOPT_FOLLOWLOCATION, 0L);
        curl_easy_setopt(c, CURLOPT_NOSIGNAL, 1L);
        curl_easy_setopt(c, CURLOPT_SSL_VERIFYPEER, 1L);
        curl_easy_setopt(c, CURLOPT_SSL_VERIFYHOST, 2L);
        curl_easy_setopt(c, CURLOPT_SSLVERSION, (long)CURL_SSLVERSION_TLSv1_2);
        if (p->ca_file) curl_easy_setopt(c, CURLOPT_CAINFO, p->ca_file);
        curl_easy_setopt(c, CURLOPT_PROXY, "");            /* ignore *_proxy variables */
        curl_easy_setopt(c, CURLOPT_HTTP_VERSION, (long)CURL_HTTP_VERSION_1_1);
        curl_easy_setopt(c, CURLOPT_USERAGENT, "glon-net/1");
        curl_easy_setopt(c, CURLOPT_CONNECTTIMEOUT_MS, cto);
        curl_easy_setopt(c, CURLOPT_TIMEOUT_MS, (long)left);
        curl_easy_setopt(c, CURLOPT_MAXFILESIZE_LARGE, (curl_off_t)q->max_body);
        curl_easy_setopt(c, CURLOPT_WRITEFUNCTION, on_body);
        curl_easy_setopt(c, CURLOPT_WRITEDATA, &x);
        curl_easy_setopt(c, CURLOPT_HEADERFUNCTION, on_header);
        curl_easy_setopt(c, CURLOPT_HEADERDATA, &x);
        curl_easy_setopt(c, CURLOPT_ERRORBUFFER, errbuf);
        if (hl) curl_easy_setopt(c, CURLOPT_HTTPHEADER, hl);

        CURLcode rc = curl_easy_perform(c);
        if (rc != CURLE_OK) {
            r->status = map_curl(rc, &x);
            if (x.too_large == 2)
                snprintf(r->detail, sizeof r->detail, "response headers over %u headers or %u bytes",
                         GLON_NET_MAX_RESP_HEADERS, GLON_NET_MAX_RESP_HEADER_BYTES);
            else if (r->status == GLON_NET_TOO_LARGE)
                snprintf(r->detail, sizeof r->detail, "body over max-body %u bytes", q->max_body);
            else if (x.malformed)
                snprintf(r->detail, sizeof r->detail, "malformed response header");
            else
                snprintf(r->detail, sizeof r->detail, "curl %d: %s", (int)rc,
                         errbuf[0] ? errbuf : curl_easy_strerror(rc));
            curl_slist_free_all(hl);
            curl_easy_cleanup(c);
            clear_headers(r);
            return;
        }
        long code = 0;
        char *loc = NULL, *eff = NULL;
        curl_easy_getinfo(c, CURLINFO_RESPONSE_CODE, &code);
        curl_easy_getinfo(c, CURLINFO_REDIRECT_URL, &loc);
        curl_easy_getinfo(c, CURLINFO_EFFECTIVE_URL, &eff);
        int redirect = (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) &&
                       loc && q->redirects > 0;
        if (!redirect) {
            long hv = 0;
#if LIBCURL_VERSION_NUM >= 0x073200
            curl_easy_getinfo(c, CURLINFO_HTTP_VERSION, &hv);
#endif
            /* HTTP/2 and HTTP/3 frame every body; HC2 asks for HTTP/1.1, and
               0 (unknown, older libcurl) is treated as HTTP/1.x */
            int h1 = hv == 0 || hv == CURL_HTTP_VERSION_1_0 || hv == CURL_HTTP_VERSION_1_1;
            int head = 0;   /* GET only in HC2; a HEAD response would carry no body */
            if (h1 && !strcmp(cur.scheme, "https") && close_delimited(&x, code, head)) {
                r->status = GLON_NET_PROTOCOL;
                snprintf(r->detail, sizeof r->detail,
                         "HTTPS response %ld has no Content-Length or chunked framing "
                         "(a close-delimited body cannot be told from a truncated one)", code);
                free(r->body);
                r->body = NULL;
                r->body_len = r->body_cap = 0;
                curl_slist_free_all(hl);
                curl_easy_cleanup(c);
                clear_headers(r);
                return;
            }
            r->status = GLON_NET_OK;
            r->code = code;
            r->final_url = strdup(eff ? eff : url);
            r->redirects_followed = hop;
            curl_slist_free_all(hl);
            curl_easy_cleanup(c);
            return;
        }
        if (hop >= q->redirects) {
            r->status = GLON_NET_REDIRECTS;
            snprintf(r->detail, sizeof r->detail, "more than %u redirect(s)", q->redirects);
        } else {
            origin next;
            char nurl[GLON_NET_MAX_URL + 1];
            if (strlen(loc) > GLON_NET_MAX_URL) {
                r->status = GLON_NET_BAD_URL;
                snprintf(r->detail, sizeof r->detail, "redirect URL over %u bytes", GLON_NET_MAX_URL);
            } else {
                snprintf(nurl, sizeof nurl, "%s", loc);
                r->status = parse_origin(nurl, &next, r->detail, sizeof r->detail);
                if (r->status == GLON_NET_OK && !strcmp(cur.scheme, "https") && !strcmp(next.scheme, "http")) {
                    r->status = GLON_NET_DENIED;
                    snprintf(r->detail, sizeof r->detail, "redirect from https to http refused");
                }
                if (r->status == GLON_NET_OK)
                    r->status = check_origin(p, &next, r->detail, sizeof r->detail);
                if (r->status == GLON_NET_OK) {
                    if (!same_origin(&first, &next)) cross_origin = 1;
                    cur = next;
                    snprintf(url, sizeof url, "%s", nurl);
                }
            }
        }
        curl_slist_free_all(hl);
        curl_easy_cleanup(c);
        if (r->status != GLON_NET_OK) { clear_headers(r); return; }
    }
}

void glon_net_response_free(glon_net_response *r) {
    clear_headers(r);
    free(r->final_url);
    free(r->body);
    memset(r, 0, sizeof *r);
}

/* ---- worker -------------------------------------------------------------- */

struct glon_net_worker {
    pthread_t thread;
    const glon_net_policy *policy;
    glon_net_request req;
    glon_net_response resp;
};

static void *worker_main(void *arg) {
    glon_net_worker *w = arg;
    glon_net_perform(w->policy, &w->req, &w->resp);
    return NULL;
}

int glon_net_worker_start(glon_net_worker **out, const glon_net_policy *p,
                          glon_net_request *q, char *err, size_t errcap) {
    glon_net_worker *w = calloc(1, sizeof *w);
    if (!w) { snprintf(err, errcap, "out of memory"); return -1; }
    w->policy = p;
    w->req = *q;                 /* the worker now owns the header strings */
    q->nheaders = 0;
    if (pthread_create(&w->thread, NULL, worker_main, w) != 0) {
        glon_net_request_free(&w->req);
        free(w);
        snprintf(err, errcap, "cannot start the network worker thread");
        return -1;
    }
    *out = w;
    return 0;
}

void glon_net_worker_wait(glon_net_worker *w, glon_net_response *r) {
    pthread_join(w->thread, NULL);
    *r = w->resp;
    glon_net_request_free(&w->req);
    free(w);
}

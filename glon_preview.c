/* glon_preview.c - bounded webpage metadata fetch and cached OG image storage.
 *
 * POSIX + libcurl.  The service is optional (MODULES=...,preview), treats every
 * remote page as hostile, and never runs JavaScript or a browser.
 */
#define _GNU_SOURCE
#include "glon_preview.h"
#include "glon_media.h"

#include <curl/curl.h>
#include <openssl/sha.h>

#include <arpa/inet.h>
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

#define PREVIEW_PATH_CAP 4096
#define PREVIEW_JSON_CAP 8192
#define PREVIEW_CACHE_TTL 604800
#define PREVIEW_RATE_SLOTS 64
#define PREVIEW_ACTIVE_USERS 32
#define PREVIEW_CACHE_MAX_ENTRIES 512u

typedef struct {
    char scheme[8];
    char host[256];
    char authority[320];
    int port;
    char path[2048];
    char url[GLON_PREVIEW_MAX_URL + 1];
} preview_url;

typedef struct {
    char *p;
    size_t n, cap;
    int too_large;
} preview_buf;

typedef struct {
    char location[GLON_PREVIEW_MAX_URL + 1];
    char content_type[128];
} preview_headers;

static char preview_root[PREVIEW_PATH_CAP];
static char preview_cache[PREVIEW_PATH_CAP];
static int preview_ready;
static int preview_allow_loopback;
static pthread_mutex_t preview_lock;
static pthread_mutex_t preview_cache_lock;
static unsigned preview_active;
static struct {
    unsigned long long user;
    unsigned count;
} preview_users[PREVIEW_ACTIVE_USERS];
static struct {
    unsigned long long user;
    time_t start;
    unsigned count;
} preview_rates[PREVIEW_RATE_SLOTS];

static int is_ws(unsigned char c) {
    return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}

static int ci_prefix(const char *s, const char *p) {
    while (*p) {
        if (!*s || tolower((unsigned char)*s) != tolower((unsigned char)*p))
            return 0;
        s++;
        p++;
    }
    return 1;
}

static char *skip_ws(char *p) {
    while (*p && is_ws((unsigned char)*p)) p++;
    return p;
}


static void json_escape_append(char *out, size_t cap, size_t *used,
                               const char *s) {
    if (*used >= cap) return;
    out[(*used)++] = '"';
    for (const unsigned char *p = (const unsigned char *)s; *p && *used + 8 < cap;
         p++) {
        unsigned char c = *p;
        if (c == '"' || c == '\\') {
            out[(*used)++] = '\\';
            out[(*used)++] = c;
        } else if (c < 32 || c == 127) {
            out[(*used)++] = ' ';
        } else {
            out[(*used)++] = (char)c;
        }
    }
    if (*used < cap) out[(*used)++] = '"';
    out[*used < cap ? *used : cap - 1] = 0;
}

static void json_error(char *body, size_t cap, const char *message) {
    size_t n = 0;
    snprintf(body, cap, "{\"ok\":false,\"error\":");
    n = strlen(body);
    json_escape_append(body, cap, &n, message ? message : "preview failed");
    if (n + 2 < cap) {
        body[n++] = '}';
        body[n] = 0;
    }
}

/* ---- URL parsing and SSRF policy ---------------------------------------- */

static int ipv4_forbidden(uint32_t ip_be) {
    uint32_t ip = ntohl(ip_be);
    if ((ip >> 24) == 0 || (ip >> 24) == 10 || (ip >> 24) == 127) return 1;
    if ((ip & 0xFFC00000u) == 0x64400000u) return 1;      /* 100.64/10 */
    if ((ip & 0xFFF00000u) == 0xAC100000u) return 1;      /* 172.16/12 */
    if ((ip & 0xFFFF0000u) == 0xC0A80000u) return 1;      /* 192.168/16 */
    if ((ip & 0xFFFF0000u) == 0xA9FE0000u) return 1;      /* 169.254/16 */
    if ((ip & 0xFFFFFF00u) == 0xC0000000u) return 1;      /* 192.0.0/24 */
    if ((ip & 0xFFFFFF00u) == 0xC0000200u) return 1;      /* 192.0.2/24 */
    if ((ip & 0xFFFE0000u) == 0xC6120000u) return 1;      /* 198.18/15 */
    if ((ip & 0xFFFFFF00u) == 0xC6336400u) return 1;      /* 198.51.100/24 */
    if ((ip & 0xFFFFFF00u) == 0xCB007100u) return 1;      /* 203.0.113/24 */
    if ((ip >> 24) >= 224) return 1;                      /* multicast/reserved */
    return 0;
}

static int ipv4_loopback(uint32_t ip_be) {
    return (ntohl(ip_be) >> 24) == 127;
}

static int ipv6_forbidden(const struct in6_addr *a, int *loopback) {
    static const unsigned char zero[16] = {0};
    *loopback = 0;
    if (memcmp(a, zero, 16) == 0) return 1;
    if (IN6_IS_ADDR_LOOPBACK(a)) { *loopback = 1; return 1; }
    if (IN6_IS_ADDR_V4MAPPED(a)) {
        uint32_t v4;
        memcpy(&v4, &a->s6_addr[12], 4);
        *loopback = ipv4_loopback(v4);
        return ipv4_forbidden(v4);
    }
    if ((a->s6_addr[0] & 0xFE) == 0xFC) return 1;         /* fc00::/7 */
    if (a->s6_addr[0] == 0xFE && (a->s6_addr[1] & 0xC0) == 0x80) return 1;
    if (a->s6_addr[0] == 0xFF) return 1;                  /* multicast */
    if (a->s6_addr[0] == 0x20 && a->s6_addr[1] == 0x01 &&
        a->s6_addr[2] == 0x0D && a->s6_addr[3] == 0xB8) return 1;
    return 0;
}

static int resolve_public(const char *host, int port, int allow_loopback,
                          char *ip, size_t ipcap, char *err, size_t errcap) {
    struct addrinfo hints, *res = NULL;
    memset(&hints, 0, sizeof hints);
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    char service[16];
    snprintf(service, sizeof service, "%d", port);
    int gr = getaddrinfo(host, service, &hints, &res);
    if (gr != 0) {
        snprintf(err, errcap, "dns: %s", gai_strerror(gr));
        return -1;
    }
    int found = 0;
    for (struct addrinfo *a = res; a; a = a->ai_next) {
        int bad = 0, loop = 0;
        char num[NI_MAXHOST];
        if (a->ai_family == AF_INET) {
            uint32_t v = ((struct sockaddr_in *)a->ai_addr)->sin_addr.s_addr;
            bad = ipv4_forbidden(v);
            loop = ipv4_loopback(v);
        } else if (a->ai_family == AF_INET6) {
            const struct in6_addr *v =
                &((struct sockaddr_in6 *)a->ai_addr)->sin6_addr;
            bad = ipv6_forbidden(v, &loop);
        } else {
            continue;
        }
        if (bad && !(allow_loopback && loop)) {
            snprintf(err, errcap, "target address is not public");
            freeaddrinfo(res);
            return -1;
        }
        if (!found) {
            if (getnameinfo(a->ai_addr, a->ai_addrlen, num, sizeof num,
                            NULL, 0, NI_NUMERICHOST) != 0) {
                continue;
            }
            snprintf(ip, ipcap, "%s", num);
            found = 1;
        }
    }
    freeaddrinfo(res);
    if (!found) {
        snprintf(err, errcap, "no usable public address");
        return -1;
    }
    return 0;
}

static int parse_url(const char *in, preview_url *u, char *err, size_t errcap) {
    const char *p = in;
    size_t len = strlen(in);
    if (len == 0 || len > GLON_PREVIEW_MAX_URL) {
        snprintf(err, errcap, "URL length invalid");
        return -1;
    }
    for (size_t i = 0; i < len; i++) {
        unsigned char c = (unsigned char)in[i];
        if (c <= 32 || c == 127) {
            snprintf(err, errcap, "URL contains control/space");
            return -1;
        }
    }
    if (ci_prefix(p, "http://")) {
        snprintf(u->scheme, sizeof u->scheme, "http");
        u->port = 80;
        p += 7;
    } else if (ci_prefix(p, "https://")) {
        snprintf(u->scheme, sizeof u->scheme, "https");
        u->port = 443;
        p += 8;
    } else {
        snprintf(err, errcap, "only http and https are allowed");
        return -1;
    }
    const char *authority = p;
    while (*p && *p != '/' && *p != '?' && *p != '#') p++;
    size_t alen = (size_t)(p - authority);
    if (alen == 0 || alen >= 300 || memchr(authority, '@', alen)) {
        snprintf(err, errcap, "invalid URL authority");
        return -1;
    }
    const char *host = authority;
    size_t hostlen = alen;
    const char *colon = NULL;
    if (*authority == '[') {
        const char *close = memchr(authority, ']', alen);
        if (!close) {
            snprintf(err, errcap, "invalid IPv6 authority");
            return -1;
        }
        host = authority + 1;
        hostlen = (size_t)(close - host);
        if (close + 1 < authority + alen && close[1] == ':')
            colon = close + 1;
        else if (close + 1 != authority + alen) {
            snprintf(err, errcap, "invalid IPv6 authority");
            return -1;
        }
    } else {
        colon = memchr(authority, ':', alen);
        if (colon) hostlen = (size_t)(colon - authority);
    }
    if (hostlen == 0 || hostlen >= sizeof u->host ||
        hostlen >= sizeof u->host) {
        snprintf(err, errcap, "invalid host");
        return -1;
    }
    snprintf(u->host, sizeof u->host, "%.*s", (int)hostlen, host);
    for (char *h = u->host; *h; h++) *h = (char)tolower((unsigned char)*h);
    if (colon) {
        long port = 0;
        const char *q = colon + 1;
        if (!*q) { snprintf(err, errcap, "empty port"); return -1; }
        while (*q && *q != '/' && *q != '?' && *q != '#') {
            if (!isdigit((unsigned char)*q) || port > 65535) {
                snprintf(err, errcap, "invalid port");
                return -1;
            }
            port = port * 10 + (*q - '0');
            q++;
        }
        if (!preview_allow_loopback &&
            ((!strcmp(u->scheme, "http") && port != 80) ||
             (!strcmp(u->scheme, "https") && port != 443))) {
            snprintf(err, errcap, "non-default port is not allowed");
            return -1;
        }
        u->port = (int)port;
    }
    const char *path = p;
    if (!*path) path = "/";
    size_t pathlen = 0;
    while (path[pathlen] && path[pathlen] != '#') pathlen++;
    if (pathlen == 0 || pathlen >= sizeof u->path) {
        snprintf(err, errcap, "invalid URL path");
        return -1;
    }
    if (path[0] == '?') {
        if (pathlen + 2 >= sizeof u->path) {
            snprintf(err, errcap, "URL path too long");
            return -1;
        }
        u->path[0] = '/';
        memcpy(u->path + 1, path, pathlen);
        u->path[pathlen + 1] = 0;
    } else {
        memcpy(u->path, path, pathlen);
        u->path[pathlen] = 0;
    }
    snprintf(u->authority, sizeof u->authority, "%.*s", (int)alen,
             authority);
    int n = snprintf(u->url, sizeof u->url, "%s://%s%s",
                     u->scheme, u->authority, u->path);
    if (n < 0 || (size_t)n >= sizeof u->url) {
        snprintf(err, errcap, "URL too long");
        return -1;
    }
    return 0;
}

static int resolve_location(const preview_url *base, const char *loc,
                            preview_url *out, char *err, size_t errcap) {
    char joined[GLON_PREVIEW_MAX_URL * 2 + 32];
    if (!loc || !*loc) {
        snprintf(err, errcap, "empty redirect");
        return -1;
    }
    if (ci_prefix(loc, "http://") || ci_prefix(loc, "https://")) {
        snprintf(joined, sizeof joined, "%s", loc);
    } else if (loc[0] == '/' && loc[1] == '/') {
        snprintf(joined, sizeof joined, "%s:%s", base->scheme, loc);
    } else if (loc[0] == '/') {
        snprintf(joined, sizeof joined, "%s://%s%s", base->scheme,
                 base->authority, loc);
    } else {
        const char *slash = strrchr(base->path, '/');
        size_t dirlen = slash ? (size_t)(slash - base->path + 1) : 1;
        if (dirlen >= sizeof joined) {
            snprintf(err, errcap, "redirect too long");
            return -1;
        }
        memcpy(joined, base->path, dirlen);
        joined[dirlen] = 0;
        if (strlen(joined) + strlen(loc) >= sizeof joined) {
            snprintf(err, errcap, "redirect too long");
            return -1;
        }
        strcat(joined, loc);
        /* Worst case is scheme + "://" + authority + the joined buffer;
         * size it so the compiler can see the copy cannot truncate.  parse_url
         * still rejects a result longer than GLON_PREVIEW_MAX_URL. */
        char full[GLON_PREVIEW_MAX_URL * 2 + 512];
        snprintf(full, sizeof full, "%s://%s%s", base->scheme,
                 base->authority, joined);
        size_t flen = strlen(full);
        if (flen >= sizeof joined) {
            snprintf(err, errcap, "redirect too long");
            return -1;
        }
        memcpy(joined, full, flen + 1);
    }
    return parse_url(joined, out, err, errcap);
}

/* ---- HTTP fetch ---------------------------------------------------------- */

static size_t on_body(char *data, size_t size, size_t nmemb, void *user) {
    preview_buf *b = user;
    size_t n = size * nmemb;
    if (b->too_large || b->n + n > b->cap) {
        b->too_large = 1;
        return 0;
    }
    if (b->n + n + 1 > b->cap) {
        size_t nc = b->cap ? b->cap : 8192;
        while (nc < b->n + n + 1) nc *= 2;
        if (nc > b->cap) b->cap = nc;
        char *p = realloc(b->p, b->cap);
        if (!p) return 0;
        b->p = p;
    }
    memcpy(b->p + b->n, data, n);
    b->n += n;
    b->p[b->n] = 0;
    return n;
}

static size_t on_header(char *data, size_t size, size_t nmemb, void *user) {
    preview_headers *h = user;
    size_t n = size * nmemb;
    if (n >= 2 && data[n - 2] == '\r' && data[n - 1] == '\n') {
        if (ci_prefix(data, "location:")) {
            char *v = skip_ws(data + 9);
            char *e = v;
            while (*e && *e != '\r' && *e != '\n') e++;
            size_t l = (size_t)(e - v);
            if (l < sizeof h->location) {
                memcpy(h->location, v, l);
                h->location[l] = 0;
            }
        } else if (ci_prefix(data, "content-type:")) {
            char *v = skip_ws(data + 13);
            char *e = v;
            while (*e && *e != '\r' && *e != '\n') e++;
            size_t l = (size_t)(e - v);
            if (l < sizeof h->content_type) {
                memcpy(h->content_type, v, l);
                h->content_type[l] = 0;
            }
        }
    }
    return n;
}

/* 0 success, 1 redirect (location set), -1 failure */
static int fetch_once(const preview_url *u, int allow_loopback,
                      size_t max_body, preview_buf *body,
                      preview_headers *headers, char *err, size_t errcap) {
    char ip[NI_MAXHOST];
    if (resolve_public(u->host, u->port, allow_loopback, ip, sizeof ip,
                       err, errcap) != 0)
        return -1;
    char pin[2048];
    if (strchr(ip, ':'))
        snprintf(pin, sizeof pin, "%s:%d:[%s]", u->host, u->port, ip);
    else
        snprintf(pin, sizeof pin, "%s:%d:%s", u->host, u->port, ip);

    CURL *c = curl_easy_init();
    if (!c) {
        snprintf(err, errcap, "curl init failed");
        return -1;
    }
    struct curl_slist *resolve = NULL;
    struct curl_slist *rh = NULL;
    char cerr[CURL_ERROR_SIZE] = "";
    body->p = NULL;
    body->n = 0;
    body->cap = max_body;
    body->too_large = 0;
    body->p = malloc(max_body + 1);
    if (!body->p) {
        curl_easy_cleanup(c);
        snprintf(err, errcap, "out of memory");
        return -1;
    }
    body->p[0] = 0;
    memset(headers, 0, sizeof *headers);
    resolve = curl_slist_append(resolve, pin);
    rh = curl_slist_append(rh, "Accept: text/html,application/xhtml+xml");
    rh = curl_slist_append(rh, "Accept-Language: en");
    curl_easy_setopt(c, CURLOPT_URL, u->url);
    curl_easy_setopt(c, CURLOPT_RESOLVE, resolve);
    curl_easy_setopt(c, CURLOPT_PROXY, "");
    curl_easy_setopt(c, CURLOPT_NOPROXY, "*");
    curl_easy_setopt(c, CURLOPT_NETRC, (long)CURL_NETRC_IGNORED);
    curl_easy_setopt(c, CURLOPT_HTTPAUTH, (long)CURLAUTH_NONE);
    curl_easy_setopt(c, CURLOPT_FOLLOWLOCATION, 0L);
    curl_easy_setopt(c, CURLOPT_MAXREDIRS, 0L);
#if LIBCURL_VERSION_NUM >= 0x075500
    curl_easy_setopt(c, CURLOPT_PROTOCOLS_STR, "http,https");
    curl_easy_setopt(c, CURLOPT_REDIR_PROTOCOLS_STR, "http,https");
#else
    curl_easy_setopt(c, CURLOPT_PROTOCOLS, (long)(CURLPROTO_HTTP | CURLPROTO_HTTPS));
    curl_easy_setopt(c, CURLOPT_REDIR_PROTOCOLS, (long)(CURLPROTO_HTTP | CURLPROTO_HTTPS));
#endif
    curl_easy_setopt(c, CURLOPT_USERAGENT,
                     "GlonWorldsPreview/1.0 (+https://example.invalid/glon-worlds)");
    curl_easy_setopt(c, CURLOPT_CONNECTTIMEOUT, 3L);
    curl_easy_setopt(c, CURLOPT_TIMEOUT, (long)GLON_PREVIEW_TIMEOUT_SEC);
    curl_easy_setopt(c, CURLOPT_LOW_SPEED_LIMIT, 256L);
    curl_easy_setopt(c, CURLOPT_LOW_SPEED_TIME, 3L);
    curl_easy_setopt(c, CURLOPT_NOSIGNAL, 1L);
    curl_easy_setopt(c, CURLOPT_SSL_VERIFYPEER, 1L);
    curl_easy_setopt(c, CURLOPT_SSL_VERIFYHOST, 2L);
    curl_easy_setopt(c, CURLOPT_ACCEPT_ENCODING, "");
    curl_easy_setopt(c, CURLOPT_MAXFILESIZE_LARGE, (curl_off_t)max_body);
    curl_easy_setopt(c, CURLOPT_WRITEFUNCTION, on_body);
    curl_easy_setopt(c, CURLOPT_WRITEDATA, body);
    curl_easy_setopt(c, CURLOPT_HEADERFUNCTION, on_header);
    curl_easy_setopt(c, CURLOPT_HEADERDATA, headers);
    curl_easy_setopt(c, CURLOPT_HTTPHEADER, rh);
    curl_easy_setopt(c, CURLOPT_ERRORBUFFER, cerr);
    CURLcode rc = curl_easy_perform(c);
    long status = 0;
    curl_easy_getinfo(c, CURLINFO_RESPONSE_CODE, &status);
    curl_slist_free_all(resolve);
    curl_slist_free_all(rh);
    curl_easy_cleanup(c);
    if (rc != CURLE_OK) {
        snprintf(err, errcap, "%s", cerr[0] ? cerr : curl_easy_strerror(rc));
        free(body->p);
        body->p = NULL;
        return -1;
    }
    if (status == 301 || status == 302 || status == 303 || status == 307 ||
        status == 308) {
        if (!headers->location[0]) {
            snprintf(err, errcap, "redirect without location");
            free(body->p);
            body->p = NULL;
            return -1;
        }
        free(body->p);
        body->p = NULL;
        return 1;
    }
    if (status < 200 || status >= 300) {
        snprintf(err, errcap, "HTTP %ld", status);
        free(body->p);
        body->p = NULL;
        return -1;
    }
    return 0;
}

static int fetch_url(const char *in, int allow_loopback, size_t max_body,
                     preview_buf *body, preview_url *final,
                     char *content_type, size_t ctcap,
                     char *err, size_t errcap) {
    preview_url u;
    if (parse_url(in, &u, err, errcap) != 0) return -1;
    preview_buf b;
    preview_headers h;
    memset(&b, 0, sizeof b);
    for (int redirects = 0; redirects <= GLON_PREVIEW_MAX_REDIRECTS; redirects++) {
        int r = fetch_once(&u, allow_loopback, max_body, &b, &h, err, errcap);
        if (r < 0) return -1;
        if (r == 1) {
            if (redirects == GLON_PREVIEW_MAX_REDIRECTS) {
                snprintf(err, errcap, "too many redirects");
                return -1;
            }
            preview_url next;
            if (resolve_location(&u, h.location, &next, err, errcap) != 0)
                return -1;
            u = next;
            continue;
        }
        *final = u;
        snprintf(content_type, ctcap, "%s", h.content_type);
        *body = b;
        return 0;
    }
    snprintf(err, errcap, "too many redirects");
    return -1;
}

/* ---- HTML metadata ------------------------------------------------------- */

static void clean_text(const char *in, size_t len, char *out, size_t cap) {
    size_t n = 0;
    int space = 1;
    for (size_t i = 0; i < len && n + 1 < cap; i++) {
        unsigned char c = (unsigned char)in[i];
        if (c == '<') {
            while (i < len && in[i] != '>') i++;
            space = 1;
            continue;
        }
        if (is_ws(c)) {
            if (!space && n + 1 < cap) {
                out[n++] = ' ';
                space = 1;
            }
            continue;
        }
        if (c < 32 || c == 127) continue;
        if (c == '&') {
            const char *entity = NULL;
            size_t elen = 0;
            char decoded = 0;
            if (i + 4 < len && !memcmp(in + i + 1, "amp;", 4)) {
                entity = "amp;"; elen = 4; decoded = '&';
            } else if (i + 3 < len && !memcmp(in + i + 1, "lt;", 3)) {
                entity = "lt;"; elen = 3; decoded = '<';
            } else if (i + 3 < len && !memcmp(in + i + 1, "gt;", 3)) {
                entity = "gt;"; elen = 3; decoded = '>';
            } else if (i + 5 < len && !memcmp(in + i + 1, "quot;", 5)) {
                entity = "quot;"; elen = 5; decoded = '"';
            } else if (i + 5 < len && !memcmp(in + i + 1, "apos;", 5)) {
                entity = "apos;"; elen = 5; decoded = '\'';
            }
            if (entity) {
                if (n + 1 >= cap) break;
                out[n++] = decoded;
                i += elen;
                space = 0;
                continue;
            }
        }
        out[n++] = (char)c;
        space = 0;
    }
    while (n && out[n - 1] == ' ') n--;
    out[n] = 0;
}

static char *find_ci(const char *hay, size_t hlen, const char *needle) {
    size_t nlen = strlen(needle);
    if (!nlen || hlen < nlen) return NULL;
    for (size_t i = 0; i + nlen <= hlen; i++) {
        size_t j = 0;
        while (j < nlen && tolower((unsigned char)hay[i + j]) ==
                           tolower((unsigned char)needle[j]))
            j++;
        if (j == nlen) return (char *)hay + i;
    }
    return NULL;
}

static int meta_attr(const char *tag, size_t len, const char *want,
                     char *out, size_t cap) {
    const char *p = tag, *end = tag + len;
    while (p < end) {
        while (p < end && is_ws((unsigned char)*p)) p++;
        const char *name = p;
        while (p < end && (isalnum((unsigned char)*p) || *p == '-' || *p == '_'))
            p++;
        size_t nlen = (size_t)(p - name);
        while (p < end && is_ws((unsigned char)*p)) p++;
        if (p >= end || *p != '=') {
            while (p < end && *p != ' ' && *p != '\t' && *p != '>') p++;
            continue;
        }
        p++;
        while (p < end && is_ws((unsigned char)*p)) p++;
        char quote = 0;
        if (p < end && (*p == '"' || *p == '\'')) quote = *p++;
        const char *val = p;
        while (p < end) {
            if (quote && *p == quote) break;
            if (!quote && (*p == ' ' || *p == '\t' || *p == '>')) break;
            p++;
        }
        size_t vlen = (size_t)(p - val);
        if (quote && p < end) p++;
        int match = (nlen == strlen(want));
        for (size_t i = 0; match && i < nlen; i++)
            if (tolower((unsigned char)name[i]) !=
                tolower((unsigned char)want[i])) match = 0;
        if (match) {
            if (vlen >= cap) vlen = cap - 1;
            memcpy(out, val, vlen);
            out[vlen] = 0;
            return 1;
        }
    }
    return 0;
}

static void parse_html(const char *html, size_t len, char *title, size_t tcap,
                       char *desc, size_t dcap, char *image, size_t icap) {
    title[0] = desc[0] = image[0] = 0;
    char *t = find_ci(html, len, "<title");
    if (t) {
        char *gt = memchr(t, '>', (size_t)(html + len - t));
        char *close = gt ? find_ci(gt + 1, (size_t)(html + len - gt - 1),
                                   "</title") : NULL;
        if (gt && close) clean_text(gt + 1, (size_t)(close - gt - 1), title, tcap);
    }
    char *p = (char *)html;
    while (p && (size_t)(p - html) < len) {
        char *m = find_ci(p, (size_t)(html + len - p), "<meta");
        if (!m) break;
        char *gt = memchr(m, '>', (size_t)(html + len - m));
        if (!gt) break;
        char name[128] = {0}, prop[128] = {0}, content[1024] = {0};
        meta_attr(m, (size_t)(gt - m), "name", name, sizeof name);
        meta_attr(m, (size_t)(gt - m), "property", prop, sizeof prop);
        meta_attr(m, (size_t)(gt - m), "content", content, sizeof content);
        int is_desc = ci_prefix(name, "description") || strcmp(name, "description") == 0 ||
                      ci_prefix(prop, "og:description");
        int is_title = ci_prefix(prop, "og:title");
        int is_image = ci_prefix(prop, "og:image") || ci_prefix(name, "twitter:image");
        if (is_desc && desc[0] == 0) clean_text(content, strlen(content), desc, dcap);
        if (is_title && title[0] == 0) clean_text(content, strlen(content), title, tcap);
        if (is_image && image[0] == 0) clean_text(content, strlen(content), image, icap);
        p = gt + 1;
    }
}

/* ---- cache and limits ---------------------------------------------------- */

static int ensure_dir(const char *path, char *err, size_t errcap) {
    struct stat st;
    if (stat(path, &st) == 0) {
        if (S_ISDIR(st.st_mode)) return 0;
        snprintf(err, errcap, "preview cache path is not a directory");
        return -1;
    }
    if (mkdir(path, 0700) != 0 && errno != EEXIST) {
        snprintf(err, errcap, "cannot create preview cache: %s", strerror(errno));
        return -1;
    }
    return 0;
}

static void cache_key(const char *url, char out[65]) {
    unsigned char md[SHA256_DIGEST_LENGTH];
    SHA256((const unsigned char *)url, strlen(url), md);
    static const char hex[] = "0123456789abcdef";
    for (unsigned i = 0; i < sizeof md; i++) {
        out[i * 2] = hex[md[i] >> 4];
        out[i * 2 + 1] = hex[md[i] & 15];
    }
    out[64] = 0;
}

static int cache_read(const char *url, char *body, size_t cap) {
    char key[65], path[PREVIEW_PATH_CAP];
    cache_key(url, key);
    if (snprintf(path, sizeof path, "%s/%s.json", preview_cache, key) >=
        (int)sizeof path) return -1;
    struct stat st;
    if (stat(path, &st) != 0 || !S_ISREG(st.st_mode) ||
        time(NULL) - st.st_mtime > PREVIEW_CACHE_TTL ||
        st.st_size <= 0 || (size_t)st.st_size >= cap) return -1;
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    size_t n = fread(body, 1, cap - 1, f);
    int bad = ferror(f);
    fclose(f);
    if (bad) return -1;
    body[n] = 0;
    return 0;
}

/* Keep the metadata cache bounded.  Remove the oldest JSON entries before a
 * new write.  Cache files are tiny, but an authenticated user can introduce
 * many distinct URLs over time. */
static void cache_trim_locked(void) {
    for (;;) {
        DIR *d = opendir(preview_cache);
        if (!d) return;
        unsigned count = 0;
        char oldest[PREVIEW_PATH_CAP] = "";
        time_t oldest_t = 0;
        struct dirent *e;
        while ((e = readdir(d)) != NULL) {
            size_t n = strlen(e->d_name);
            if (n < 6 || strcmp(e->d_name + n - 5, ".json") != 0) continue;
            char path[PREVIEW_PATH_CAP];
            if (snprintf(path, sizeof path, "%s/%s", preview_cache, e->d_name) >=
                (int)sizeof path) continue;
            struct stat st;
            if (stat(path, &st) != 0 || !S_ISREG(st.st_mode)) continue;
            count++;
            if (oldest[0] == 0 || st.st_mtime < oldest_t) {
                oldest_t = st.st_mtime;
                snprintf(oldest, sizeof oldest, "%s", path);
            }
        }
        closedir(d);
        if (count < PREVIEW_CACHE_MAX_ENTRIES || oldest[0] == 0) return;
        if (unlink(oldest) != 0) return;
    }
}

static void cache_write(const char *url, const char *body) {
    char key[65], path[PREVIEW_PATH_CAP], tmp[PREVIEW_PATH_CAP];
    cache_key(url, key);
    if (snprintf(path, sizeof path, "%s/%s.json", preview_cache, key) >=
        (int)sizeof path) return;
    if (snprintf(tmp, sizeof tmp, "%s.tmp", path) >= (int)sizeof tmp) return;
    pthread_mutex_lock(&preview_cache_lock);
    cache_trim_locked();
    (void)unlink(tmp);
    int fd = open(tmp, O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW, 0600);
    if (fd >= 0) {
        size_t n = strlen(body), off = 0;
        while (off < n) {
            ssize_t w = write(fd, body + off, n - off);
            if (w <= 0) break;
            off += (size_t)w;
        }
        close(fd);
        if (off == n && rename(tmp, path) == 0) { /* cached */ }
        else (void)unlink(tmp);
    }
    pthread_mutex_unlock(&preview_cache_lock);
}

static int preview_begin(unsigned long long user, char *err, size_t errcap) {
    time_t now = time(NULL);
    pthread_mutex_lock(&preview_lock);
    if (preview_active >= GLON_PREVIEW_MAX_ACTIVE) {
        pthread_mutex_unlock(&preview_lock);
        snprintf(err, errcap, "preview service busy");
        return 429;
    }
    unsigned user_active = 0;
    for (unsigned i = 0; i < PREVIEW_ACTIVE_USERS; i++)
        if (preview_users[i].user == user) user_active = preview_users[i].count;
    if (user_active >= GLON_PREVIEW_MAX_ACTIVE_USER) {
        pthread_mutex_unlock(&preview_lock);
        snprintf(err, errcap, "too many concurrent previews");
        return 429;
    }
    unsigned slot = PREVIEW_RATE_SLOTS, oldest = 0;
    time_t oldest_t = now;
    for (unsigned i = 0; i < PREVIEW_RATE_SLOTS; i++) {
        if (preview_rates[i].user == user && now - preview_rates[i].start < 60) {
            slot = i; break;
        }
        if (preview_rates[i].user == 0) { slot = i; break; }
        if (preview_rates[i].start < oldest_t) {
            oldest_t = preview_rates[i].start; oldest = i;
        }
    }
    if (slot == PREVIEW_RATE_SLOTS) slot = oldest;
    if (preview_rates[slot].user != user ||
        now - preview_rates[slot].start >= 60) {
        preview_rates[slot].user = user;
        preview_rates[slot].start = now;
        preview_rates[slot].count = 0;
    }
    if (preview_rates[slot].count >= GLON_PREVIEW_PER_MIN) {
        pthread_mutex_unlock(&preview_lock);
        snprintf(err, errcap, "preview rate limit");
        return 429;
    }
    preview_rates[slot].count++;
    int placed = 0;
    for (unsigned i = 0; i < PREVIEW_ACTIVE_USERS; i++)
        if (preview_users[i].user == user) {
            preview_users[i].count++; placed = 1; break;
        }
    if (!placed)
        for (unsigned i = 0; i < PREVIEW_ACTIVE_USERS; i++)
            if (preview_users[i].user == 0) {
                preview_users[i].user = user;
                preview_users[i].count = 1;
                placed = 1;
                break;
            }
    if (!placed) {
        pthread_mutex_unlock(&preview_lock);
        snprintf(err, errcap, "preview user table full");
        return 429;
    }
    preview_active++;
    pthread_mutex_unlock(&preview_lock);
    return 0;
}

static void preview_end(unsigned long long user) {
    pthread_mutex_lock(&preview_lock);
    if (preview_active) preview_active--;
    for (unsigned i = 0; i < PREVIEW_ACTIVE_USERS; i++)
        if (preview_users[i].user == user && preview_users[i].count) {
            preview_users[i].count--;
            if (!preview_users[i].count) preview_users[i].user = 0;
            break;
        }
    pthread_mutex_unlock(&preview_lock);
}

int glon_preview_init(const char *media_root, int allow_loopback,
                      char *err, size_t errcap) {
    if (!media_root || !media_root[0]) {
        snprintf(err, errcap, "preview requires a media root");
        return -1;
    }
    if (strlen(media_root) >= sizeof preview_root) {
        snprintf(err, errcap, "preview media root too long");
        return -1;
    }
    snprintf(preview_root, sizeof preview_root, "%s", media_root);
    if (snprintf(preview_cache, sizeof preview_cache, "%s/previews", preview_root) >=
        (int)sizeof preview_cache) {
        snprintf(err, errcap, "preview cache path too long");
        return -1;
    }
    if (ensure_dir(preview_cache, err, errcap) != 0) return -1;
    if (curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) {
        snprintf(err, errcap, "libcurl global init failed");
        return -1;
    }
    pthread_mutex_init(&preview_lock, NULL);
    pthread_mutex_init(&preview_cache_lock, NULL);
    preview_allow_loopback = allow_loopback;
    preview_active = 0;
    memset(preview_users, 0, sizeof preview_users);
    memset(preview_rates, 0, sizeof preview_rates);
    preview_ready = 1;
    return 0;
}

void glon_preview_shutdown(void) {
    if (!preview_ready) return;
    preview_ready = 0;
    curl_global_cleanup();
    pthread_mutex_destroy(&preview_cache_lock);
    pthread_mutex_destroy(&preview_lock);
}

/* ---- public fetch -------------------------------------------------------- */

int glon_preview_fetch(const char *url, const char *user_id,
                       int *status, char *body, size_t body_cap,
                       char *err, size_t errcap) {
    *status = 500;
    body[0] = 0;
    if (!preview_ready) {
        snprintf(err, errcap, "preview service unavailable");
        *status = 503;
        json_error(body, body_cap, err);
        return -1;
    }
    if (!user_id || !*user_id) {
        snprintf(err, errcap, "invalid preview user");
        *status = 400;
        json_error(body, body_cap, err);
        return -1;
    }
    unsigned long long uid = 0;
    for (const char *p = user_id; *p; p++) {
        if (!isdigit((unsigned char)*p) || uid > 1000000000ULL) {
            snprintf(err, errcap, "invalid preview user");
            *status = 400;
            json_error(body, body_cap, err);
            return -1;
        }
        uid = uid * 10 + (unsigned)(*p - '0');
    }
    if (uid == 0) {
        snprintf(err, errcap, "invalid preview user");
        *status = 400;
        json_error(body, body_cap, err);
        return -1;
    }
    preview_url start;
    if (parse_url(url, &start, err, errcap) != 0) {
        *status = 400;
        json_error(body, body_cap, err);
        return -1;
    }
    if (cache_read(start.url, body, body_cap) == 0) {
        *status = 200;
        return 0;
    }
    int pst = preview_begin(uid, err, errcap);
    if (pst != 0) {
        *status = pst;
        json_error(body, body_cap, err);
        return -1;
    }
    preview_buf page;
    preview_url final;
    char ctype[128];
    int fr = fetch_url(start.url, preview_allow_loopback, GLON_PREVIEW_MAX_HTML,
                       &page, &final, ctype, sizeof ctype, err, errcap);
    if (fr != 0) {
        preview_end(uid);
        *status = 502;
        json_error(body, body_cap, err);
        return -1;
    }
    if (page.too_large) {
        free(page.p);
        preview_end(uid);
        snprintf(err, errcap, "page too large");
        *status = 413;
        json_error(body, body_cap, err);
        return -1;
    }
    char title[200], desc[400], image_url[GLON_PREVIEW_MAX_URL + 1];
    parse_html(page.p ? page.p : "", page.n, title, sizeof title,
               desc, sizeof desc, image_url, sizeof image_url);
    char image_id[33] = "";
    if (image_url[0]) {
        preview_url img;
        if (resolve_location(&final, image_url, &img, err, errcap) == 0) {
            preview_buf ib;
            memset(&ib, 0, sizeof ib);
            preview_url ifinal;
            char ict[128];
            if (fetch_url(img.url, preview_allow_loopback, GLON_PREVIEW_MAX_IMAGE,
                          &ib, &ifinal, ict, sizeof ict, err, errcap) == 0 &&
                !ib.too_large && ib.p) {
                (void)glon_media_store_bytes((const unsigned char *)ib.p, ib.n,
                                             image_id, sizeof image_id,
                                             NULL, 0, err, errcap);
            }
            free(ib.p);
        }
    }
    free(page.p);
    preview_end(uid);

    size_t n = 0;
    char out[PREVIEW_JSON_CAP];
    out[0] = 0;
    snprintf(out, sizeof out, "{\"ok\":true,\"url\":");
    n = strlen(out);
    json_escape_append(out, sizeof out, &n, start.url);
    n = strlen(out);
    snprintf(out + n, sizeof out - n, ",\"host\":");
    n = strlen(out);
    json_escape_append(out, sizeof out, &n, start.host);
    n = strlen(out);
    snprintf(out + n, sizeof out - n, ",\"title\":");
    n = strlen(out);
    json_escape_append(out, sizeof out, &n, title);
    n = strlen(out);
    snprintf(out + n, sizeof out - n, ",\"description\":");
    n = strlen(out);
    json_escape_append(out, sizeof out, &n, desc);
    n = strlen(out);
    if (image_id[0]) {
        snprintf(out + n, sizeof out - n, ",\"image\":");
        n = strlen(out);
        json_escape_append(out, sizeof out, &n, image_id);
        n = strlen(out);
        snprintf(out + n, sizeof out - n, ",\"screenshot\":null}");
    } else {
        snprintf(out + n, sizeof out - n, ",\"image\":null,\"screenshot\":null}");
    }
    if (strlen(out) >= body_cap) {
        snprintf(err, errcap, "preview JSON too large");
        *status = 500;
        json_error(body, body_cap, err);
        return -1;
    }
    snprintf(body, body_cap, "%s", out);
    cache_write(start.url, body);
    *status = 200;
    return 0;
}

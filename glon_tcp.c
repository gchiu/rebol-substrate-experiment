/* glon_tcp.c - optional native TCP transport for the Glon CLI.
 *
 * Single-threaded, non-blocking service.  Sockets are O_NONBLOCK; the CLI
 * polls the service between Glon evaluations/callbacks.  All payloads are
 * byte buffers copied across the host boundary; no native pointer reaches
 * Glon.  Protocol framing belongs to the Glon module, not this file.
 */
#if !defined(_WIN32)
#define _POSIX_C_SOURCE 200809L
#endif

#include "glon_tcp.h"

#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

#if defined(__linux__)
#include <netinet/tcp.h>
#endif

#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif

#define TCP_DONE_CAP (GLON_TCP_MAX_CONNS)

typedef struct {
    int used;
    int fd;
    uint32_t generation;
    int state;                 /* 1 connecting, 2 open, 3 eof */
    unsigned busy_op;
    unsigned busy_id;
    size_t read_max;
    unsigned char *wbuf;
    size_t wlen;
    unsigned timeout_ms;
    uint64_t deadline_ms;
} tcp_conn;

struct glon_tcp_service {
    glon_tcp_config cfg;
    tcp_conn conns[GLON_TCP_MAX_CONNS];
    uint32_t next_generation;
    glon_tcp_result done[TCP_DONE_CAP];
    unsigned done_head, done_tail, done_count;
};

void glon_tcp_config_default(glon_tcp_config *cfg) {
    memset(cfg, 0, sizeof *cfg);
    cfg->max_conns = GLON_TCP_MAX_CONNS;
    cfg->max_read = GLON_TCP_MAX_READ;
    cfg->max_write = GLON_TCP_MAX_WRITE;
    cfg->connect_timeout_ms = GLON_TCP_CONNECT_TIMEOUT;
    cfg->io_timeout_ms = GLON_TCP_IO_TIMEOUT;
}

const char *glon_tcp_status_word(int status) {
    switch (status) {
    case GLON_TCP_OK: return "ok";
    case GLON_TCP_DENIED: return "denied";
    case GLON_TCP_BAD_SPEC: return "bad-spec";
    case GLON_TCP_DNS: return "dns";
    case GLON_TCP_CONNECT: return "connect";
    case GLON_TCP_TIMEOUT: return "timeout";
    case GLON_TCP_CLOSED: return "closed";
    case GLON_TCP_RESET: return "reset";
    case GLON_TCP_LIMIT: return "limit";
    case GLON_TCP_INVALID_HANDLE: return "invalid-handle";
    case GLON_TCP_STALE_HANDLE: return "stale-handle";
    case GLON_TCP_CANCELLED: return "cancelled";
    case GLON_TCP_TOO_LARGE: return "too-large";
    case GLON_TCP_BUSY: return "busy";
    case GLON_TCP_IO: return "io";
    default: return "error";
    }
}

static uint64_t now_ms(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) return 0;
    return (uint64_t)ts.tv_sec * 1000u + (uint64_t)ts.tv_nsec / 1000000u;
}

static void set_error(glon_tcp_result *r, int status, const char *msg) {
    r->status = status;
    r->len = 0;
    r->count = 0;
    snprintf(r->error, sizeof r->error, "%s", msg ? msg : glon_tcp_status_word(status));
}

static void pack_handle(unsigned char out[16], unsigned slot, uint32_t gen) {
    static const char hex[] = "0123456789abcdef";
    for (int i = 0; i < 8; i++) {
        out[i] = (unsigned char)hex[(slot >> ((7 - i) * 4)) & 0xf];
        out[8 + i] = (unsigned char)hex[(gen >> ((7 - i) * 4)) & 0xf];
    }
}

static int hexval(unsigned char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int parse_handle(const unsigned char in[16], unsigned *slot, uint32_t *gen) {
    uint32_t s = 0, g = 0;
    for (int i = 0; i < 8; i++) {
        int v = hexval(in[i]);
        if (v < 0) return -1;
        s = (s << 4) | (uint32_t)v;
    }
    for (int i = 0; i < 8; i++) {
        int v = hexval(in[8 + i]);
        if (v < 0) return -1;
        g = (g << 4) | (uint32_t)v;
    }
    *slot = s;
    *gen = g;
    return 0;
}

static int host_allowed(const glon_tcp_config *cfg, const char *host) {
    if (!cfg->allow) return 0;
    if (cfg->nhosts == 0) return 1;
    for (unsigned i = 0; i < cfg->nhosts; i++) {
        if (strcasecmp(cfg->hosts[i], host) == 0) return 1;
    }
    return 0;
}

static int port_allowed(const glon_tcp_config *cfg, unsigned port) {
    if (cfg->nports == 0) return 1;
    for (unsigned i = 0; i < cfg->nports; i++) {
        if (cfg->ports[i] == port) return 1;
    }
    return 0;
}

static uint32_t next_generation(glon_tcp_service *svc) {
    svc->next_generation++;
    if (svc->next_generation == 0) svc->next_generation++;
    return svc->next_generation;
}

static int conn_index_for(glon_tcp_service *svc, const unsigned char handle[16],
                          tcp_conn **out, glon_tcp_result *r) {
    unsigned slot;
    uint32_t gen;
    if (parse_handle(handle, &slot, &gen) != 0 || slot >= GLON_TCP_MAX_CONNS) {
        set_error(r, GLON_TCP_INVALID_HANDLE, "invalid handle");
        return -1;
    }
    tcp_conn *c = &svc->conns[slot];
    if (!c->used) {
        set_error(r, GLON_TCP_STALE_HANDLE, "stale handle");
        return -1;
    }
    if (c->generation != gen) {
        set_error(r, GLON_TCP_STALE_HANDLE, "stale handle");
        return -1;
    }
    *out = c;
    return 0;
}

static const char *state_word(const tcp_conn *c) {
    if (!c || !c->used) return "closed";
    if (c->state == 1) return "connecting";
    if (c->state == 3) return "eof";
    return "open";
}

static void close_conn(tcp_conn *c) {
    if (!c) return;
    if (c->fd >= 0) close(c->fd);
    free(c->wbuf);
    memset(c, 0, sizeof *c);
    c->fd = -1;
}

static int done_push(glon_tcp_service *svc, const glon_tcp_result *r) {
    if (svc->done_count >= TCP_DONE_CAP) return -1;
    svc->done[svc->done_tail] = *r;
    svc->done_tail = (svc->done_tail + 1) % TCP_DONE_CAP;
    svc->done_count++;
    return 0;
}

static tcp_conn *alloc_conn(glon_tcp_service *svc) {
    for (unsigned i = 0; i < svc->cfg.max_conns && i < GLON_TCP_MAX_CONNS; i++) {
        if (!svc->conns[i].used) {
            tcp_conn *c = &svc->conns[i];
            memset(c, 0, sizeof *c);
            c->used = 1;
            c->fd = -1;
            c->generation = next_generation(svc);
            c->timeout_ms = svc->cfg.io_timeout_ms;
            return c;
        }
    }
    return NULL;
}

static unsigned conn_slot(glon_tcp_service *svc, const tcp_conn *c) {
    return (unsigned)(c - svc->conns);
}

static int finish_open_ok(glon_tcp_service *svc, tcp_conn *c, unsigned id) {
    glon_tcp_result r;
    memset(&r, 0, sizeof r);
    r.id = id;
    r.op = GLON_TCP_OP_OPEN;
    r.status = GLON_TCP_OK;
    pack_handle(r.handle, conn_slot(svc, c), c->generation);
    snprintf(r.state, sizeof r.state, "open");
    return done_push(svc, &r);
}

static void apply_socket_flags(tcp_conn *c, const glon_tcp_request *q) {
    int one = 1;
#if defined(__linux__)
    if (q->nodelay) (void)setsockopt(c->fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
#else
    (void)q;
#endif
#if defined(SO_KEEPALIVE)
    if (q->keepalive) (void)setsockopt(c->fd, SOL_SOCKET, SO_KEEPALIVE, &one, sizeof one);
#endif
}

static int open_conn(glon_tcp_service *svc, const glon_tcp_request *q,
                     glon_tcp_result *out) {
    if (!host_allowed(&svc->cfg, q->host)) {
        set_error(out, GLON_TCP_DENIED, "host denied (use --allow-tcp/--tcp-allow-host)");
        return 1;
    }
    if (q->port == 0 || q->port > 65535 || !port_allowed(&svc->cfg, q->port)) {
        set_error(out, GLON_TCP_DENIED, "port denied");
        return 1;
    }
    tcp_conn *c = alloc_conn(svc);
    if (!c) {
        set_error(out, GLON_TCP_LIMIT, "connection limit");
        return 1;
    }

    char port[16];
    snprintf(port, sizeof port, "%u", q->port);
    struct addrinfo hints;
    memset(&hints, 0, sizeof hints);
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_protocol = IPPROTO_TCP;
    struct addrinfo *ai = NULL;
    int gr = getaddrinfo(q->host, port, &hints, &ai);
    if (gr != 0 || !ai) {
        close_conn(c);
        set_error(out, GLON_TCP_DNS, gai_strerror(gr));
        return 1;
    }

    int fd = -1, rc = -1, last_errno = 0;
    for (struct addrinfo *p = ai; p; p = p->ai_next) {
        fd = socket(p->ai_family, p->ai_socktype, p->ai_protocol);
        if (fd < 0) { last_errno = errno; continue; }
        int flags = fcntl(fd, F_GETFL, 0);
        if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0) {
            last_errno = errno;
            close(fd);
            fd = -1;
            continue;
        }
        rc = connect(fd, p->ai_addr, p->ai_addrlen);
        if (rc == 0) break;
        last_errno = errno;
        if (errno == EINPROGRESS) break;
        close(fd);
        fd = -1;
    }
    freeaddrinfo(ai);

    if (fd < 0) {
        close_conn(c);
        set_error(out, GLON_TCP_CONNECT, strerror(last_errno));
        return 1;
    }
    c->fd = fd;
    apply_socket_flags(c, q);
    c->timeout_ms = q->timeout_ms ? q->timeout_ms : svc->cfg.io_timeout_ms;
    if (rc == 0) {
        c->state = 2;
        glon_tcp_result r;
        memset(&r, 0, sizeof r);
        r.id = q->id;
        r.op = GLON_TCP_OP_OPEN;
        r.status = GLON_TCP_OK;
        pack_handle(r.handle, conn_slot(svc, c), c->generation);
        snprintf(r.state, sizeof r.state, "open");
        *out = r;
        return 1;
    }
    c->state = 1;
    c->busy_op = GLON_TCP_OP_OPEN;
    c->busy_id = q->id;
    c->deadline_ms = now_ms() + (q->connect_timeout_ms ? q->connect_timeout_ms : svc->cfg.connect_timeout_ms);
    return 0;
}

static int start_read(glon_tcp_service *svc, tcp_conn *c, const glon_tcp_request *q,
                      glon_tcp_result *out) {
    (void)svc;
    if (c->state == 3) {
        memset(out, 0, sizeof *out);
        out->id = q->id;
        out->status = GLON_TCP_OK;
        out->len = 0;
        snprintf(out->state, sizeof out->state, "eof");
        return 1;
    }
    if (c->state != 2) { set_error(out, GLON_TCP_CLOSED, "connection not open"); return 1; }
    if (q->max_read == 0 || q->max_read > svc->cfg.max_read) {
        set_error(out, GLON_TCP_TOO_LARGE, "read size out of range");
        return 1;
    }
    if (c->busy_op) { set_error(out, GLON_TCP_BUSY, "connection busy"); return 1; }
    c->busy_op = GLON_TCP_OP_READ;
    c->busy_id = q->id;
    c->read_max = q->max_read;
    c->deadline_ms = now_ms() + c->timeout_ms;
    return 0;
}

static int start_write(glon_tcp_service *svc, tcp_conn *c, const glon_tcp_request *q,
                       glon_tcp_result *out) {
    (void)svc;
    if (c->state != 2) { set_error(out, GLON_TCP_CLOSED, "connection not open"); return 1; }
    if (q->bytes_len > svc->cfg.max_write) {
        set_error(out, GLON_TCP_TOO_LARGE, "write size out of range");
        return 1;
    }
    if (c->busy_op) { set_error(out, GLON_TCP_BUSY, "connection busy"); return 1; }
    if (q->bytes_len == 0) {
        memset(out, 0, sizeof *out);
        out->id = q->id;
        out->status = GLON_TCP_OK;
        out->count = 0;
        snprintf(out->state, sizeof out->state, "open");
        return 1;
    }
    c->wbuf = malloc(q->bytes_len);
    if (!c->wbuf) { set_error(out, GLON_TCP_IO, "out of memory"); return 1; }
    memcpy(c->wbuf, q->bytes, q->bytes_len);
    c->wlen = q->bytes_len;
    c->busy_op = GLON_TCP_OP_WRITE;
    c->busy_id = q->id;
    c->deadline_ms = now_ms() + c->timeout_ms;
    return 0;
}

int glon_tcp_init(glon_tcp_service **out, const glon_tcp_config *cfg,
                  char *err, size_t errcap) {
    glon_tcp_service *svc = calloc(1, sizeof *svc);
    if (!svc) { snprintf(err, errcap, "out of memory"); return -1; }
    svc->cfg = *cfg;
    if (svc->cfg.max_conns == 0 || svc->cfg.max_conns > GLON_TCP_MAX_CONNS)
        svc->cfg.max_conns = GLON_TCP_MAX_CONNS;
    if (svc->cfg.max_read == 0 || svc->cfg.max_read > GLON_TCP_MAX_READ)
        svc->cfg.max_read = GLON_TCP_MAX_READ;
    if (svc->cfg.max_write == 0 || svc->cfg.max_write > GLON_TCP_MAX_WRITE)
        svc->cfg.max_write = GLON_TCP_MAX_WRITE;
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) svc->conns[i].fd = -1;
    *out = svc;
    return 0;
}

void glon_tcp_destroy(glon_tcp_service *svc, unsigned *closed, unsigned *cancelled) {
    unsigned nc = 0, nx = 0;
    if (!svc) return;
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) {
        tcp_conn *c = &svc->conns[i];
        if (!c->used) continue;
        if (c->busy_op) nx++;
        close_conn(c);
        nc++;
    }
    if (closed) *closed = nc;
    if (cancelled) *cancelled = nx;
    free(svc);
}

unsigned glon_tcp_connections(const glon_tcp_service *svc) {
    unsigned n = 0;
    if (!svc) return 0;
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) if (svc->conns[i].used) n++;
    return n;
}

unsigned glon_tcp_pending(const glon_tcp_service *svc) {
    unsigned n = 0;
    if (!svc) return 0;
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) if (svc->conns[i].busy_op) n++;
    return n;
}

int glon_tcp_busy(const glon_tcp_service *svc) {
    return glon_tcp_pending(svc) != 0;
}

int glon_tcp_execute(glon_tcp_service *svc, const glon_tcp_request *q,
                     glon_tcp_result *out, char *err, size_t errcap) {
    (void)err;
    (void)errcap;
    memset(out, 0, sizeof *out);
    out->id = q->id;
    out->op = q->op;
    out->status = GLON_TCP_OK;

    if (q->op == GLON_TCP_OP_OPEN) return open_conn(svc, q, out) ? 1 : 0;

    tcp_conn *c = NULL;
    if (conn_index_for(svc, q->handle, &c, out) != 0) return 1;

    switch (q->op) {
    case GLON_TCP_OP_READ:
        return start_read(svc, c, q, out) ? 1 : 0;
    case GLON_TCP_OP_WRITE:
        return start_write(svc, c, q, out) ? 1 : 0;
    case GLON_TCP_OP_STATE:
        out->status = GLON_TCP_OK;
        snprintf(out->state, sizeof out->state, "%s", state_word(c));
        return 1;
    case GLON_TCP_OP_SET_TIMEOUT:
        c->timeout_ms = q->timeout_ms ? q->timeout_ms : svc->cfg.io_timeout_ms;
        if (c->busy_op) c->deadline_ms = now_ms() + c->timeout_ms;
        return 1;
    case GLON_TCP_OP_CANCEL:
        if (c->busy_op) {
            glon_tcp_result pending;
            memset(&pending, 0, sizeof pending);
            pending.id = c->busy_id;
            pending.op = c->busy_op;
            pending.status = GLON_TCP_CANCELLED;
            snprintf(pending.error, sizeof pending.error, "cancelled");
            snprintf(pending.state, sizeof pending.state, "%s", state_word(c));
            if (done_push(svc, &pending) != 0) { set_error(out, GLON_TCP_LIMIT, "result queue full"); return 1; }
            c->busy_op = 0;
            c->busy_id = 0;
            free(c->wbuf);
            c->wbuf = NULL;
            c->wlen = 0;
            c->deadline_ms = 0;
        }
        return 1;
    case GLON_TCP_OP_CLOSE:
        if (c->busy_op) {
            glon_tcp_result pending;
            memset(&pending, 0, sizeof pending);
            pending.id = c->busy_id;
            pending.op = c->busy_op;
            pending.status = GLON_TCP_CANCELLED;
            snprintf(pending.error, sizeof pending.error, "connection closed");
            snprintf(pending.state, sizeof pending.state, "closed");
            if (done_push(svc, &pending) != 0) { set_error(out, GLON_TCP_LIMIT, "result queue full"); return 1; }
        }
        close_conn(c);
        return 1;
    default:
        set_error(out, GLON_TCP_BAD_SPEC, "unknown operation");
        return 1;
    }
}

int glon_tcp_step(glon_tcp_service *svc, int timeout_ms, char *err, size_t errcap) {
    (void)err;
    (void)errcap;
    if (svc->done_count >= TCP_DONE_CAP) return 0;

    struct pollfd pfds[GLON_TCP_MAX_CONNS];
    tcp_conn *map[GLON_TCP_MAX_CONNS];
    unsigned n = 0;
    uint64_t now = now_ms();
    int wait = timeout_ms;
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) {
        tcp_conn *c = &svc->conns[i];
        if (!c->used || !c->busy_op) continue;
        short ev = 0;
        if (c->busy_op == GLON_TCP_OP_OPEN || c->busy_op == GLON_TCP_OP_WRITE) ev = POLLOUT;
        else if (c->busy_op == GLON_TCP_OP_READ) ev = POLLIN;
        else continue;
        pfds[n].fd = c->fd;
        pfds[n].events = ev;
        pfds[n].revents = 0;
        map[n] = c;
        n++;
        if (c->deadline_ms) {
            int d = c->deadline_ms > now ? (int)(c->deadline_ms - now) : 0;
            if (wait < 0 || d < wait) wait = d;
        }
    }
    if (n == 0) return 0;
    if (wait < 0) wait = 1000;

    int pr = poll(pfds, n, wait);
    if (pr < 0) {
        if (errno == EINTR) return 0;
        snprintf(err, errcap, "poll: %s", strerror(errno));
        return -1;
    }
    now = now_ms();
    int completed = 0;

    for (unsigned i = 0; i < n; i++) {
        tcp_conn *c = map[i];
        if (!c->used || !c->busy_op) continue;
        unsigned id = c->busy_id;
        int ready = pfds[i].revents != 0;

        if (!ready && c->deadline_ms && now >= c->deadline_ms) {
            if (c->busy_op == GLON_TCP_OP_OPEN) {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = GLON_TCP_TIMEOUT;
                snprintf(r.error, sizeof r.error, "connect timeout");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push(svc, &r);
                close_conn(c);
            } else {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = GLON_TCP_TIMEOUT;
                snprintf(r.error, sizeof r.error, "operation timeout");
                snprintf(r.state, sizeof r.state, "%s", state_word(c));
                (void)done_push(svc, &r);
                free(c->wbuf); c->wbuf = NULL; c->wlen = 0;
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
            }
            completed++;
            continue;
        }
        if (!ready) continue;

        if ((pfds[i].revents & (POLLERR | POLLNVAL)) ||
            ((pfds[i].revents & POLLHUP) && c->busy_op != GLON_TCP_OP_READ)) {
            int soerr = 0;
            socklen_t sl = sizeof soerr;
            (void)getsockopt(c->fd, SOL_SOCKET, SO_ERROR, &soerr, &sl);
            if (c->busy_op == GLON_TCP_OP_OPEN) {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = GLON_TCP_CONNECT;
                snprintf(r.error, sizeof r.error, "%s", soerr ? strerror(soerr) : "connect failed");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push(svc, &r);
                close_conn(c);
            } else {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = (pfds[i].revents & POLLHUP) ? GLON_TCP_CLOSED : GLON_TCP_RESET;
                snprintf(r.error, sizeof r.error, "%s", soerr ? strerror(soerr) : "peer disconnected");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push(svc, &r);
                close_conn(c);
            }
            completed++;
            continue;
        }

        if (c->busy_op == GLON_TCP_OP_OPEN) {
            int soerr = 0;
            socklen_t sl = sizeof soerr;
            if (getsockopt(c->fd, SOL_SOCKET, SO_ERROR, &soerr, &sl) != 0 || soerr != 0) {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = GLON_TCP_CONNECT;
                snprintf(r.error, sizeof r.error, "%s", soerr ? strerror(soerr) : "connect failed");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push(svc, &r);
                close_conn(c);
            } else {
                c->state = 2;
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                (void)finish_open_ok(svc, c, id);
            }
            completed++;
        } else if (c->busy_op == GLON_TCP_OP_READ) {
            glon_tcp_result r;
            memset(&r, 0, sizeof r);
            r.id = id;
            r.op = c->busy_op;
            ssize_t got = recv(c->fd, r.data, c->read_max, 0);
            if (got > 0) {
                r.status = GLON_TCP_OK;
                r.len = (size_t)got;
                snprintf(r.state, sizeof r.state, "%s", state_word(c));
                (void)done_push(svc, &r);
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                completed++;
            } else if (got == 0) {
                c->state = 3;
                r.status = GLON_TCP_OK;
                r.len = 0;
                snprintf(r.state, sizeof r.state, "eof");
                (void)done_push(svc, &r);
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                completed++;
            } else if (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) {
                r.status = GLON_TCP_RESET;
                snprintf(r.error, sizeof r.error, "%s", strerror(errno));
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push(svc, &r);
                close_conn(c);
                completed++;
            }
        } else if (c->busy_op == GLON_TCP_OP_WRITE) {
            glon_tcp_result r;
            memset(&r, 0, sizeof r);
            r.id = id;
            r.op = c->busy_op;
            size_t chunk = c->wlen;
            if (svc->cfg.short_write && chunk > svc->cfg.short_write)
                chunk = svc->cfg.short_write;
            ssize_t sent = send(c->fd, c->wbuf, chunk, MSG_NOSIGNAL);
            if (sent > 0) {
                r.status = GLON_TCP_OK;
                r.count = (size_t)sent;
                snprintf(r.state, sizeof r.state, "%s", state_word(c));
                (void)done_push(svc, &r);
                free(c->wbuf); c->wbuf = NULL; c->wlen = 0;
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                completed++;
            } else if (sent == 0) {
                r.status = GLON_TCP_CLOSED;
                snprintf(r.error, sizeof r.error, "peer closed");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push(svc, &r);
                close_conn(c);
                completed++;
            } else if (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) {
                r.status = GLON_TCP_RESET;
                snprintf(r.error, sizeof r.error, "%s", strerror(errno));
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push(svc, &r);
                close_conn(c);
                completed++;
            }
        }
    }
    return completed;
}

int glon_tcp_pop(glon_tcp_service *svc, glon_tcp_result *out) {
    if (!svc || svc->done_count == 0) return 0;
    *out = svc->done[svc->done_head];
    svc->done_head = (svc->done_head + 1) % TCP_DONE_CAP;
    svc->done_count--;
    return 1;
}

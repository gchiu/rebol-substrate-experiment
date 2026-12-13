/* glon_tcp_windows.c - Winsock implementation of the optional Glon TCP
 * transport (GLON-TCP-03).  Separate from glon_tcp.c (POSIX) so the accepted
 * Linux/macOS source is untouched.  Same public glon_tcp.h API, limits,
 * opaque handles, authority model and bounded four-worker resolver pool.
 *
 * Windows has no poll(2) or pipe(2): readiness uses WSAPoll, and the resolver
 * signal uses a loopback socket pair.  There is no SIGPIPE; a failed send is
 * an ordinary WSA error.
 */
#define WIN32_LEAN_AND_MEAN
#include "glon_tcp.h"

#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif

/* Winsock errors are not errno values; see tcp_lasterr(). */
#define TCP_POLLIN    POLLRDNORM
#define TCP_POLLOUT   POLLWRNORM

typedef SOCKET tcp_sock;
#define TCP_INVALID INVALID_SOCKET

/* pthread-compatible mutex/condition shims for the resolver pool. */
typedef CRITICAL_SECTION pthread_mutex_t;
static int pthread_mutex_init(pthread_mutex_t *m, const void *a) {
    (void)a; InitializeCriticalSection(m); return 0;
}
#define pthread_mutex_lock(m) EnterCriticalSection(m)
#define pthread_mutex_unlock(m) LeaveCriticalSection(m)
#define pthread_mutex_destroy(m) DeleteCriticalSection(m)

typedef CONDITION_VARIABLE pthread_cond_t;
static int pthread_cond_init(pthread_cond_t *c, const void *a) {
    (void)a; InitializeConditionVariable(c); return 0;
}
static int pthread_cond_wait(pthread_cond_t *c, pthread_mutex_t *m) {
    SleepConditionVariableCS(c, m, INFINITE);
    return 0;
}
#define pthread_cond_signal(c) WakeConditionVariable(c)
#define pthread_cond_broadcast(c) WakeAllConditionVariable(c)
#define pthread_cond_destroy(c) ((void)0)

#define TCP_DONE_CAP (GLON_TCP_MAX_CONNS)

/* Asynchronous DNS job.  The resolver thread calls getaddrinfo and publishes
 * its result under `lock', then writes one byte to the pipe.  The service
 * never joins a resolver: on timeout/cancel/close it marks the job abandoned
 * and the thread frees its own result. */
typedef struct resolver_job {
    char host[GLON_TCP_HOST_CAP + 1];
    char port[16];
    tcp_sock write_fd;
    struct addrinfo *ai;
    int err;
    pthread_mutex_t lock;
    int abandoned;
    int refs;                  /* service + worker; freed at zero */
    unsigned delay_ms;         /* test hook: simulated resolver latency */
    struct resolver_job *next;
} resolver_job;

#define RESOLVER_WORKERS 4u

/* Fixed resolver pool: a bounded FIFO of jobs and four detached workers.  A
 * timeout never increases the thread count; expired jobs are skipped before
 * getaddrinfo.  The pool is reference counted by the service and its workers,
 * so service destruction cannot free memory a worker still uses. */
typedef struct resolver_pool {
    resolver_job *head, *tail;
    pthread_mutex_t lock;
    pthread_cond_t cond;
    int stop;
    int refs;
    unsigned workers;
} resolver_pool;

typedef struct {
    int used;
    tcp_sock fd;
    uint32_t generation;
    int state;                 /* 1 connecting, 2 open, 3 eof */
    unsigned busy_op;
    unsigned busy_id;
    size_t read_max;
    unsigned char *wbuf;
    size_t wlen;
    unsigned timeout_ms;
    unsigned connect_timeout_ms;
    int nodelay;
    int keepalive;
    uint64_t deadline_ms;
    uint64_t last_used_ms;     /* T1: idle reclaim */
    unsigned idle_ms;
    int resolving;             /* busy OPEN resolving DNS */
    tcp_sock res_pipe[2];      /* resolver -> service readiness pipe */
    resolver_job *resolver;
} tcp_conn;

struct glon_tcp_service {
    glon_tcp_config cfg;
    resolver_pool *pool;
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

void glon_tcp_result_free(glon_tcp_result *r) {
    if (!r) return;
    free(r->data);
    r->data = NULL;
    r->data_cap = 0;
    r->len = 0;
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
    return (uint64_t)GetTickCount64();
}

static int tcp_lasterr(void) { return WSAGetLastError(); }

static const char *win_error(int e) {
    static char buf[128];
    DWORD n = FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,
                             NULL, (DWORD)e, 0, buf, (DWORD)sizeof buf, NULL);
    if (!n) snprintf(buf, sizeof buf, "WSA error %d", e);
    return buf;
}

static const char *win_gai(int e) {
    static char buf[128];
    snprintf(buf, sizeof buf, "resolver error %d", e);
    return buf;
}

static void set_nonblock(tcp_sock fd) {
    u_long one = 1;
    (void)ioctlsocket(fd, FIONBIO, &one);
}

static int res_pipe_open(tcp_sock p[2]) {
    p[0] = p[1] = TCP_INVALID;
    SOCKET ls = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (ls == INVALID_SOCKET) return -1;
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof addr);
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = 0;
    if (bind(ls, (struct sockaddr *)&addr, sizeof addr) != 0) {
        closesocket(ls); return -1;
    }
    if (listen(ls, 1) != 0) { closesocket(ls); return -1; }
    int alen = (int)sizeof addr;
    if (getsockname(ls, (struct sockaddr *)&addr, &alen) != 0) {
        closesocket(ls); return -1;
    }
    SOCKET c = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (c == INVALID_SOCKET) { closesocket(ls); return -1; }
    if (connect(c, (struct sockaddr *)&addr, (int)sizeof addr) != 0) {
        closesocket(c); closesocket(ls); return -1;
    }
    SOCKET a = accept(ls, NULL, NULL);
    closesocket(ls);
    if (a == INVALID_SOCKET) { closesocket(c); return -1; }
    set_nonblock(a);
    p[0] = a;
    p[1] = c;
    return 0;
}

static void res_pipe_close(tcp_sock fd) {
    if (fd != TCP_INVALID) closesocket(fd);
}

static int res_pipe_read(tcp_sock fd, void *buf, size_t n) {
    return recv(fd, (char *)buf, (int)n, 0);
}

static int res_pipe_write(tcp_sock fd, const void *buf, size_t n) {
    return send(fd, (const char *)buf, (int)n, 0);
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
        if (_stricmp(cfg->hosts[i], host) == 0) return 1;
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

static void job_unref(resolver_job *j) {
    if (!j) return;
    pthread_mutex_lock(&j->lock);
    int n = --j->refs;
    pthread_mutex_unlock(&j->lock);
    if (n > 0) return;
    if (j->ai) freeaddrinfo(j->ai);
    res_pipe_close(j->write_fd);
    pthread_mutex_destroy(&j->lock);
    free(j);
}

static void pool_unref(resolver_pool *p) {
    if (!p) return;
    pthread_mutex_lock(&p->lock);
    int n = --p->refs;
    pthread_mutex_unlock(&p->lock);
    if (n > 0) return;
    pthread_cond_destroy(&p->cond);
    pthread_mutex_destroy(&p->lock);
    free(p);
}

static DWORD WINAPI resolver_worker(LPVOID arg) {
    resolver_pool *p = (resolver_pool *)arg;

    for (;;) {
        pthread_mutex_lock(&p->lock);
        while (!p->stop && !p->head) pthread_cond_wait(&p->cond, &p->lock);
        if (!p->head) {
            pthread_mutex_unlock(&p->lock);
            break;
        }
        resolver_job *j = p->head;
        p->head = j->next;
        if (!p->head) p->tail = NULL;
        pthread_mutex_unlock(&p->lock);

        pthread_mutex_lock(&j->lock);
        int skip = j->abandoned;
        pthread_mutex_unlock(&j->lock);
        if (!skip) {
            if (j->delay_ms) Sleep(j->delay_ms);
            struct addrinfo hints;
            memset(&hints, 0, sizeof hints);
            hints.ai_family = AF_UNSPEC;
            hints.ai_socktype = SOCK_STREAM;
            hints.ai_protocol = IPPROTO_TCP;
            struct addrinfo *ai = NULL;
            int gr = getaddrinfo(j->host, j->port, &hints, &ai);

            pthread_mutex_lock(&j->lock);
            if (j->abandoned) {
                pthread_mutex_unlock(&j->lock);
                if (ai) freeaddrinfo(ai);
            } else {
                j->ai = ai;
                j->err = gr;
                pthread_mutex_unlock(&j->lock);
                if (res_pipe_write(j->write_fd, "x", 1) != 1) {
                    pthread_mutex_lock(&j->lock);
                    j->abandoned = 1;
                    struct addrinfo *lost = j->ai;
                    j->ai = NULL;
                    pthread_mutex_unlock(&j->lock);
                    if (lost) freeaddrinfo(lost);
                }
            }
        }
        job_unref(j);
    }
    pool_unref(p);
    return 0;
}

static resolver_pool *pool_new(char *err, size_t errcap) {
    resolver_pool *p = calloc(1, sizeof *p);
    if (!p) { snprintf(err, errcap, "out of memory"); return NULL; }
    if (pthread_mutex_init(&p->lock, NULL) != 0) {
        free(p); snprintf(err, errcap, "resolver mutex"); return NULL;
    }
    if (pthread_cond_init(&p->cond, NULL) != 0) {
        pthread_mutex_destroy(&p->lock);
        free(p); snprintf(err, errcap, "resolver cond"); return NULL;
    }
    p->refs = 1;                        /* the service */
    for (unsigned i = 0; i < RESOLVER_WORKERS; i++) {
        p->refs++;                      /* the worker, even if create fails */
        HANDLE th = CreateThread(NULL, 0, resolver_worker, p, 0, NULL);
        if (th) {
            CloseHandle(th);            /* detached equivalent */
            p->workers++;
        } else {
            p->refs--;
        }
    }
    if (p->workers == 0) {
        pthread_cond_destroy(&p->cond);
        pthread_mutex_destroy(&p->lock);
        free(p);
        snprintf(err, errcap, "resolver workers could not start");
        return NULL;
    }
    return p;
}

static int pool_enqueue(resolver_pool *p, resolver_job *j) {
    if (!p) return 0;
    pthread_mutex_lock(&p->lock);
    if (p->stop) {
        pthread_mutex_unlock(&p->lock);
        return 0;
    }
    j->next = NULL;
    if (p->tail) p->tail->next = j;
    else p->head = j;
    p->tail = j;
    pthread_cond_signal(&p->cond);
    pthread_mutex_unlock(&p->lock);
    return 1;
}

static void pool_stop(resolver_pool *p) {
    if (!p) return;
    pthread_mutex_lock(&p->lock);
    p->stop = 1;
    pthread_cond_broadcast(&p->cond);
    pthread_mutex_unlock(&p->lock);
}

static void abandon_resolver(tcp_conn *c) {
    if (!c->resolving) return;
    resolver_job *j = c->resolver;
    if (j) {
        pthread_mutex_lock(&j->lock);
        j->abandoned = 1;
        pthread_mutex_unlock(&j->lock);
    }
    res_pipe_close(c->res_pipe[0]);
    /* The write end belongs to the job; a worker may still be about to send.
     * job_unref closes it when the last owner drops the job. */
    c->res_pipe[0] = c->res_pipe[1] = TCP_INVALID;
    c->resolving = 0;
    c->resolver = NULL;
    if (j) job_unref(j);
}

static const char *state_word(const tcp_conn *c) {
    if (!c || !c->used) return "closed";
    if (c->state == 1) return "connecting";
    if (c->state == 3) return "eof";
    return "open";
}

static void close_conn(tcp_conn *c) {
    if (!c) return;
    abandon_resolver(c);
    if (c->fd != TCP_INVALID) closesocket(c->fd);
    free(c->wbuf);
    memset(c, 0, sizeof *c);
    c->fd = TCP_INVALID;
    c->res_pipe[0] = c->res_pipe[1] = TCP_INVALID;
}

static int done_push(glon_tcp_service *svc, const glon_tcp_result *r) {
    if (svc->done_count >= TCP_DONE_CAP) return -1;
    svc->done[svc->done_tail] = *r;
    svc->done_tail = (svc->done_tail + 1) % TCP_DONE_CAP;
    svc->done_count++;
    return 0;
}

int glon_tcp_close_handle(glon_tcp_service *svc, const unsigned char handle[16]) {
    if (!svc || !handle) return -1;
    unsigned slot;
    uint32_t gen;
    if (parse_handle(handle, &slot, &gen) != 0 || slot >= GLON_TCP_MAX_CONNS)
        return -1;
    tcp_conn *c = &svc->conns[slot];
    if (!c->used || c->generation != gen) return -1;
    close_conn(c);
    return 0;
}

void glon_tcp_sweep_idle(glon_tcp_service *svc) {
    if (!svc) return;
    uint64_t now = now_ms();
    uint64_t ceiling = svc->cfg.idle_timeout_ms ? svc->cfg.idle_timeout_ms
                                                : svc->cfg.io_timeout_ms;
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) {
        tcp_conn *c = &svc->conns[i];
        if (!c->used || c->busy_op || c->resolving) continue;
        uint64_t limit = c->idle_ms ? c->idle_ms : c->timeout_ms;
        if (!limit || limit > ceiling) limit = ceiling;
        if (c->last_used_ms && now - c->last_used_ms > limit)
            close_conn(c);
    }
}

static unsigned conn_slot(glon_tcp_service *svc, const tcp_conn *c);

static int done_push_conn(glon_tcp_service *svc, tcp_conn *c,
                          glon_tcp_result *r) {
    pack_handle(r->handle, conn_slot(svc, c), c->generation);
    return done_push(svc, r);
}

static tcp_conn *alloc_conn(glon_tcp_service *svc) {
    for (unsigned i = 0; i < svc->cfg.max_conns && i < GLON_TCP_MAX_CONNS; i++) {
        if (!svc->conns[i].used) {
            tcp_conn *c = &svc->conns[i];
            memset(c, 0, sizeof *c);
            c->used = 1;
            c->fd = TCP_INVALID;
            c->res_pipe[0] = c->res_pipe[1] = TCP_INVALID;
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
    return done_push_conn(svc, c, &r);
}

static void apply_socket_flags(tcp_conn *c) {
    int one = 1;
#if defined(__linux__)
    if (c->nodelay) (void)setsockopt(c->fd, IPPROTO_TCP, TCP_NODELAY, (const char *)&one, sizeof one);
#endif
#if defined(SO_KEEPALIVE)
    if (c->keepalive) (void)setsockopt(c->fd, SOL_SOCKET, SO_KEEPALIVE, (const char *)&one, sizeof one);
#endif
#if defined(SO_NOSIGPIPE)
    /* macOS has no MSG_NOSIGNAL; suppress SIGPIPE per socket. */
    (void)setsockopt(c->fd, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
#endif
}

static int begin_connect(glon_tcp_service *svc, tcp_conn *c,
                         struct addrinfo *ai, unsigned id,
                         glon_tcp_result *out) {
    tcp_sock fd = TCP_INVALID;
    int rc = -1, last_errno = 0;
    for (struct addrinfo *p = ai; p; p = p->ai_next) {
        fd = socket(p->ai_family, p->ai_socktype, p->ai_protocol);
        if (fd == TCP_INVALID) { last_errno = tcp_lasterr(); continue; }
        set_nonblock(fd);
        rc = connect(fd, p->ai_addr, p->ai_addrlen);
        if (rc == 0) break;
        last_errno = tcp_lasterr();
        if (last_errno == WSAEWOULDBLOCK || last_errno == WSAEINPROGRESS) break;
        closesocket(fd);
        fd = TCP_INVALID;
    }
    if (fd == TCP_INVALID) {
        close_conn(c);
        set_error(out, GLON_TCP_CONNECT, win_error(last_errno));
        return 1;
    }
    c->fd = fd;
    apply_socket_flags(c);
    c->last_used_ms = now_ms();
    if (rc == 0) {
        c->state = 2;
        glon_tcp_result r;
        memset(&r, 0, sizeof r);
        r.id = id;
        r.op = GLON_TCP_OP_OPEN;
        r.status = GLON_TCP_OK;
        pack_handle(r.handle, conn_slot(svc, c), c->generation);
        snprintf(r.state, sizeof r.state, "open");
        *out = r;
        c->busy_op = 0;
        c->busy_id = 0;
        c->deadline_ms = 0;
        return 1;
    }
    c->state = 1;
    c->busy_op = GLON_TCP_OP_OPEN;
    c->busy_id = id;
    return 0;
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
    c->nodelay = q->nodelay;
    c->keepalive = q->keepalive;
    c->connect_timeout_ms = q->connect_timeout_ms ? q->connect_timeout_ms
                                                  : svc->cfg.connect_timeout_ms;
    c->timeout_ms = q->timeout_ms ? q->timeout_ms : svc->cfg.io_timeout_ms;
    c->idle_ms = q->idle_ms;
    c->state = 1;
    c->busy_op = GLON_TCP_OP_OPEN;
    c->busy_id = q->id;
    c->deadline_ms = now_ms() + c->connect_timeout_ms;

    if (res_pipe_open(c->res_pipe) != 0) {
        close_conn(c);
        set_error(out, GLON_TCP_IO, "socket pair failed");
        return 1;
    }

    resolver_job *j = calloc(1, sizeof *j);
    if (!j) {
        res_pipe_close(c->res_pipe[0]);
        res_pipe_close(c->res_pipe[1]);
        c->res_pipe[0] = c->res_pipe[1] = TCP_INVALID;
        close_conn(c);
        set_error(out, GLON_TCP_IO, "out of memory");
        return 1;
    }
    snprintf(j->host, sizeof j->host, "%s", q->host);
    snprintf(j->port, sizeof j->port, "%u", q->port);
    j->write_fd = c->res_pipe[1];
    j->delay_ms = svc->cfg.resolver_delay_ms;
    j->refs = 2;
    pthread_mutex_init(&j->lock, NULL);
    c->resolver = j;
    c->resolving = 1;

    if (!pool_enqueue(svc->pool, j)) {
        /* Service is stopping: drop the worker reference, then let
         * close_conn/abandon_resolver drop the service reference. */
        job_unref(j);
        close_conn(c);
        set_error(out, GLON_TCP_IO, "resolver unavailable");
        return 1;
    }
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
    c->last_used_ms = now_ms();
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
    c->last_used_ms = now_ms();
    c->deadline_ms = now_ms() + c->timeout_ms;
    return 0;
}

int glon_tcp_init(glon_tcp_service **out, const glon_tcp_config *cfg,
                  char *err, size_t errcap) {
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        snprintf(err, errcap, "WSAStartup failed");
        return -1;
    }
    glon_tcp_service *svc = calloc(1, sizeof *svc);
    if (!svc) { WSACleanup(); snprintf(err, errcap, "out of memory"); return -1; }
    svc->cfg = *cfg;
    if (svc->cfg.max_conns == 0 || svc->cfg.max_conns > GLON_TCP_MAX_CONNS)
        svc->cfg.max_conns = GLON_TCP_MAX_CONNS;
    if (svc->cfg.max_read == 0 || svc->cfg.max_read > GLON_TCP_MAX_READ)
        svc->cfg.max_read = GLON_TCP_MAX_READ;
    if (svc->cfg.max_write == 0 || svc->cfg.max_write > GLON_TCP_MAX_WRITE)
        svc->cfg.max_write = GLON_TCP_MAX_WRITE;
    svc->pool = pool_new(err, errcap);
    if (!svc->pool) { free(svc); return -1; }
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) svc->conns[i].fd = TCP_INVALID;
    *out = svc;
    return 0;
}

void glon_tcp_destroy(glon_tcp_service *svc, unsigned *closed, unsigned *cancelled) {
    unsigned nc = 0, nx = 0;
    if (!svc) return;
    for (unsigned i = 0; i < TCP_DONE_CAP; i++)
        glon_tcp_result_free(&svc->done[i]);
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) {
        tcp_conn *c = &svc->conns[i];
        if (!c->used) continue;
        if (c->busy_op) nx++;
        close_conn(c);
        nc++;
    }
    if (svc->pool) {
        resolver_pool *p = svc->pool;
        svc->pool = NULL;
        pool_stop(p);
        pool_unref(p);              /* workers keep it alive until they exit */
    }
    if (closed) *closed = nc;
    if (cancelled) *cancelled = nx;
    free(svc);
    /* Do not WSACleanup here: detached resolver workers may still be in
     * getaddrinfo.  The process exit reclaims Winsock; a future pool-owned
     * cleanup can run after the last worker exits. */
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
    pack_handle(out->handle, conn_slot(svc, c), c->generation);

    switch (q->op) {
    case GLON_TCP_OP_READ:
        return start_read(svc, c, q, out) ? 1 : 0;
    case GLON_TCP_OP_WRITE:
        return start_write(svc, c, q, out) ? 1 : 0;
    case GLON_TCP_OP_STATE:
        out->status = GLON_TCP_OK;
        c->last_used_ms = now_ms();
        snprintf(out->state, sizeof out->state, "%s", state_word(c));
        return 1;
    case GLON_TCP_OP_SET_TIMEOUT:
        c->timeout_ms = q->timeout_ms ? q->timeout_ms : svc->cfg.io_timeout_ms;
        c->last_used_ms = now_ms();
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
            if (done_push_conn(svc, c, &pending) != 0) { set_error(out, GLON_TCP_LIMIT, "result queue full"); return 1; }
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
            if (done_push_conn(svc, c, &pending) != 0) { set_error(out, GLON_TCP_LIMIT, "result queue full"); return 1; }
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

    WSAPOLLFD pfds[GLON_TCP_MAX_CONNS];
    tcp_conn *map[GLON_TCP_MAX_CONNS];
    unsigned n = 0;
    uint64_t now = now_ms();
    int wait = timeout_ms;
    for (unsigned i = 0; i < GLON_TCP_MAX_CONNS; i++) {
        tcp_conn *c = &svc->conns[i];
        if (!c->used || !c->busy_op) continue;
        short ev = 0;
        tcp_sock pfd = c->fd;
        if (c->resolving) { ev = TCP_POLLIN; pfd = c->res_pipe[0]; }
        else if (c->busy_op == GLON_TCP_OP_OPEN || c->busy_op == GLON_TCP_OP_WRITE) ev = TCP_POLLOUT;
        else if (c->busy_op == GLON_TCP_OP_READ) ev = TCP_POLLIN;
        else continue;
        pfds[n].fd = pfd;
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

    int pr = WSAPoll(pfds, n, wait);
    if (pr < 0) {
        if (tcp_lasterr() == WSAEINTR) return 0;
        snprintf(err, errcap, "poll: %s", win_error(tcp_lasterr()));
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
                (void)done_push_conn(svc, c, &r);
                close_conn(c);
            } else {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = GLON_TCP_TIMEOUT;
                snprintf(r.error, sizeof r.error, "operation timeout");
                snprintf(r.state, sizeof r.state, "%s", state_word(c));
                (void)done_push_conn(svc, c, &r);
                free(c->wbuf); c->wbuf = NULL; c->wlen = 0;
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
            }
            completed++;
            continue;
        }
        if (c->resolving) {
            if (!(pfds[i].revents & (POLLIN | POLLHUP | POLLERR | POLLNVAL)))
                continue;
            char scratch[32];
            while (res_pipe_read(c->res_pipe[0], scratch, sizeof scratch) > 0) { }
            resolver_job *j = c->resolver;
            struct addrinfo *ai = NULL;
            int gr = 0;
            if (j) {
                pthread_mutex_lock(&j->lock);
                ai = j->ai;
                gr = j->err;
                j->ai = NULL;
                pthread_mutex_unlock(&j->lock);
            }
            res_pipe_close(c->res_pipe[0]);
            c->res_pipe[0] = c->res_pipe[1] = TCP_INVALID;
            c->resolving = 0;
            c->resolver = NULL;
            if (j) job_unref(j);

            glon_tcp_result r;
            memset(&r, 0, sizeof r);
            r.id = id;
            r.op = GLON_TCP_OP_OPEN;
            if (gr != 0 || !ai) {
                r.status = GLON_TCP_DNS;
                snprintf(r.error, sizeof r.error, "%s",
                         gr ? win_gai(gr) : "resolver failed");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push_conn(svc, c, &r);
                close_conn(c);
                completed++;
            } else {
                int ready2 = begin_connect(svc, c, ai, id, &r);
                freeaddrinfo(ai);
                if (ready2) {
                    (void)done_push_conn(svc, c, &r);
                    completed++;
                }
            }
            continue;
        }

        if (!ready) continue;

        if ((pfds[i].revents & (POLLERR | POLLNVAL)) ||
            ((pfds[i].revents & POLLHUP) && c->busy_op != GLON_TCP_OP_READ)) {
            int soerr = 0;
            socklen_t sl = sizeof soerr;
            (void)getsockopt(c->fd, SOL_SOCKET, SO_ERROR, (char *)&soerr, &sl);
            if (c->busy_op == GLON_TCP_OP_OPEN) {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = GLON_TCP_CONNECT;
                snprintf(r.error, sizeof r.error, "%s", soerr ? win_error(soerr) : "connect failed");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push_conn(svc, c, &r);
                close_conn(c);
            } else {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = (pfds[i].revents & POLLHUP) ? GLON_TCP_CLOSED : GLON_TCP_RESET;
                snprintf(r.error, sizeof r.error, "%s", soerr ? win_error(soerr) : "peer disconnected");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push_conn(svc, c, &r);
                close_conn(c);
            }
            completed++;
            continue;
        }

        if (c->busy_op == GLON_TCP_OP_OPEN) {
            int soerr = 0;
            socklen_t sl = sizeof soerr;
            if (getsockopt(c->fd, SOL_SOCKET, SO_ERROR, (char *)&soerr, &sl) != 0 || soerr != 0) {
                glon_tcp_result r;
                memset(&r, 0, sizeof r);
                r.id = id; r.op = c->busy_op; r.status = GLON_TCP_CONNECT;
                snprintf(r.error, sizeof r.error, "%s", soerr ? win_error(soerr) : "connect failed");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push_conn(svc, c, &r);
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
            unsigned char *buf = malloc(c->read_max ? c->read_max : 1);
            if (!buf) {
                r.status = GLON_TCP_IO;
                snprintf(r.error, sizeof r.error, "out of memory");
                snprintf(r.state, sizeof r.state, "%s", state_word(c));
                (void)done_push_conn(svc, c, &r);
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                completed++;
                continue;
            }
            ssize_t got = recv(c->fd, (char *)buf, (int)c->read_max, 0);
            if (got > 0) {
                r.status = GLON_TCP_OK;
                r.data = buf;
                r.data_cap = c->read_max;
                r.len = (size_t)got;
                snprintf(r.state, sizeof r.state, "%s", state_word(c));
                c->last_used_ms = now_ms();
                if (done_push_conn(svc, c, &r) != 0) glon_tcp_result_free(&r);
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                completed++;
            } else if (got == 0) {
                free(buf);
                c->state = 3;
                r.status = GLON_TCP_OK;
                r.len = 0;
                snprintf(r.state, sizeof r.state, "eof");
                (void)done_push_conn(svc, c, &r);
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                completed++;
            } else if (tcp_lasterr() != WSAEWOULDBLOCK && tcp_lasterr() != WSAEINTR) {
                free(buf);
                r.status = GLON_TCP_RESET;
                snprintf(r.error, sizeof r.error, "%s", win_error(tcp_lasterr()));
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push_conn(svc, c, &r);
                close_conn(c);
                completed++;
            } else {
                free(buf);
            }
        } else if (c->busy_op == GLON_TCP_OP_WRITE) {
            glon_tcp_result r;
            memset(&r, 0, sizeof r);
            r.id = id;
            r.op = c->busy_op;
            size_t chunk = c->wlen;
            if (svc->cfg.short_write && chunk > svc->cfg.short_write)
                chunk = svc->cfg.short_write;
            ssize_t sent = send(c->fd, (const char *)c->wbuf, (int)chunk, MSG_NOSIGNAL);
            if (sent > 0) {
                r.status = GLON_TCP_OK;
                r.count = (size_t)sent;
                snprintf(r.state, sizeof r.state, "%s", state_word(c));
                (void)done_push_conn(svc, c, &r);
                free(c->wbuf); c->wbuf = NULL; c->wlen = 0;
                c->busy_op = 0; c->busy_id = 0; c->deadline_ms = 0;
                completed++;
            } else if (sent == 0) {
                r.status = GLON_TCP_CLOSED;
                snprintf(r.error, sizeof r.error, "peer closed");
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push_conn(svc, c, &r);
                close_conn(c);
                completed++;
            } else if (tcp_lasterr() != WSAEWOULDBLOCK && tcp_lasterr() != WSAEINTR) {
                r.status = GLON_TCP_RESET;
                snprintf(r.error, sizeof r.error, "%s", win_error(tcp_lasterr()));
                snprintf(r.state, sizeof r.state, "closed");
                (void)done_push_conn(svc, c, &r);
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
    memset(&svc->done[svc->done_head], 0, sizeof svc->done[0]);
    svc->done_head = (svc->done_head + 1) % TCP_DONE_CAP;
    svc->done_count--;
    return 1;
}

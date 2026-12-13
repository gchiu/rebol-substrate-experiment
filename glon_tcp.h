/* glon_tcp.h - optional native TCP transport capability for the Glon CLI.
 *
 * This is a transport, not a protocol.  The host owns non-blocking sockets and
 * delivers byte buffers to Glon; all framing/parsing stays in Glon modules.
 *
 * One outstanding operation per connection.  The host service polls all busy
 * connections, completes at most a bounded batch, and never exposes a native
 * pointer to Glon: handles are 16-byte lowercase hex tokens carrying a slot and
 * a generation.
 *
 * No authority is granted by loading this module.  --allow-tcp is required and
 * --tcp-allow-host/--tcp-allow-port optionally restrict it.
 */
#ifndef GLON_TCP_H
#define GLON_TCP_H

#include <stddef.h>
#include <stdint.h>

#define GLON_TCP_MAX_CONNS        64u
#define GLON_TCP_MAX_ALLOW_HOSTS  16u
#define GLON_TCP_MAX_ALLOW_PORTS  16u
#define GLON_TCP_HOST_CAP         256u
#define GLON_TCP_MAX_READ         65536u
#define GLON_TCP_MAX_WRITE        65536u
#define GLON_TCP_CONNECT_TIMEOUT  10000u
#define GLON_TCP_IO_TIMEOUT       30000u
#define GLON_TCP_TIMEOUT_MAX      300000u
/* GLON-IO-HARDENING-01 (F1): idle reclamation is separate from the I/O
 * timeout, so a pooled connection may stay open between requests.  The
 * operator ceiling (--tcp-idle-timeout, 0 = the I/O timeout) bounds the
 * per-connection 'idle value an application asks for. */
#define GLON_TCP_IDLE_MAX         3600000u
#define GLON_TCP_RESULT_CAP       (GLON_TCP_MAX_READ + 1u)

enum {
    GLON_TCP_OP_OPEN = 1,
    GLON_TCP_OP_READ = 2,
    GLON_TCP_OP_WRITE = 3,
    GLON_TCP_OP_CLOSE = 4,
    GLON_TCP_OP_CANCEL = 5,
    GLON_TCP_OP_STATE = 6,
    GLON_TCP_OP_SET_TIMEOUT = 7
};

enum {
    GLON_TCP_OK = 0,
    GLON_TCP_DENIED,
    GLON_TCP_BAD_SPEC,
    GLON_TCP_DNS,
    GLON_TCP_CONNECT,
    GLON_TCP_TIMEOUT,
    GLON_TCP_CLOSED,
    GLON_TCP_RESET,
    GLON_TCP_LIMIT,
    GLON_TCP_INVALID_HANDLE,
    GLON_TCP_STALE_HANDLE,
    GLON_TCP_CANCELLED,
    GLON_TCP_TOO_LARGE,
    GLON_TCP_BUSY,
    GLON_TCP_IO,
    GLON_TCP_UNSUPPORTED
};

typedef struct {
    int allow;                                      /* --allow-tcp */
    const char *hosts[GLON_TCP_MAX_ALLOW_HOSTS];    /* empty: any host */
    unsigned nhosts;
    unsigned ports[GLON_TCP_MAX_ALLOW_PORTS];       /* empty: any port */
    unsigned nports;
    unsigned max_conns;
    unsigned max_read;
    unsigned max_write;
    unsigned short_write;       /* test hook: cap one send, 0 = no cap */
    unsigned resolver_delay_ms; /* test hook: simulated DNS latency */
    unsigned connect_timeout_ms;
    unsigned io_timeout_ms;
    unsigned idle_timeout_ms;   /* ceiling for idle reclaim; 0 = io_timeout_ms */
    int report;
} glon_tcp_config;

typedef struct {
    unsigned op;
    unsigned id;
    unsigned char handle[16];
    char host[GLON_TCP_HOST_CAP + 1];
    unsigned port;
    unsigned timeout_ms;
    unsigned connect_timeout_ms;
    unsigned idle_ms;             /* OPEN: idle reclaim, 0 = use timeout_ms */
    unsigned max_read;
    int nodelay;
    int keepalive;
    unsigned char payload[GLON_TCP_MAX_WRITE]; /* WRITE payload */
    const unsigned char *bytes;   /* WRITE payload */
    size_t bytes_len;
} glon_tcp_request;

typedef struct {
    unsigned id;
    unsigned op;
    int status;
    char error[256];
    unsigned char *data;          /* owned read bytes, freed by result_free */
    size_t data_cap;
    size_t len;                   /* READ bytes or WRITE count (in count) */
    size_t count;                 /* WRITE bytes accepted */
    char state[16];               /* state/read/eof/closed/connecting */
    unsigned char handle[16];     /* OPEN result */
} glon_tcp_result;

void glon_tcp_config_default(glon_tcp_config *cfg);
const char *glon_tcp_status_word(int status);
void glon_tcp_result_free(glon_tcp_result *r);

typedef struct glon_tcp_service glon_tcp_service;

int  glon_tcp_init(glon_tcp_service **out, const glon_tcp_config *cfg,
                   char *err, size_t errcap);
void glon_tcp_destroy(glon_tcp_service *svc, unsigned *closed,
                      unsigned *cancelled);
int  glon_tcp_execute(glon_tcp_service *svc, const glon_tcp_request *req,
                      glon_tcp_result *out, char *err, size_t errcap);
/* Poll busy connections.  timeout_ms < 0: wait until an event/deadline;
 * 0: non-blocking.  Returns the number of completions queued. */
int  glon_tcp_step(glon_tcp_service *svc, int timeout_ms,
                   char *err, size_t errcap);
int  glon_tcp_pop(glon_tcp_service *svc, glon_tcp_result *out);
int  glon_tcp_busy(const glon_tcp_service *svc);
/* Close a connection identified by an opaque handle (used when a completion
 * callback fails after losing ownership).  A stale handle is ignored. */
int  glon_tcp_close_handle(glon_tcp_service *svc, const unsigned char handle[16]);
/* Close connections with no outstanding operation that have been idle longer
 * than min(per-connection idle (or timeout), the idle ceiling). */
void glon_tcp_sweep_idle(glon_tcp_service *svc);
unsigned glon_tcp_connections(const glon_tcp_service *svc);
unsigned glon_tcp_pending(const glon_tcp_service *svc);

#endif /* GLON_TCP_H */

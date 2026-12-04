/* tests/https-dirredir/dirredir_server.c -- GLON-HTTPS-DIRREDIR-1 test server.
 *
 * The vendored CivetWeb with the options glon_http.c passes (TLS listener,
 * one worker, decode_url, request timeout, max request size), serving a
 * document root natively so that CivetWeb's own directory redirect (handle_
 * request step 12) is reached.  The core glon never hands a request to
 * CivetWeb (its begin_request answers every request), so this server is how
 * the shared HTTPS layer's redirect is exercised.
 *
 *   dirredir_server CERT PORT DOCROOT MODE [AUTHFILE]
 *
 * MODE
 *   plain   CivetWeb serves everything under DOCROOT (no callback)
 *   handoff a begin_request callback as in the Glon Languages static patch
 *           (GL-L4A): an existing path under DOCROOT -- a directory included,
 *           as fopen() opens one on Linux -- is handed to CivetWeb (return 0);
 *           anything else is answered by the callback itself ("app")
 *   auth    plain, with digest authentication from AUTHFILE (global_auth_file)
 *
 * It prints "ready", the effective authentication_domain and
 * enable_auth_domain_check (the defaults, unchanged), then serves until
 * SIGTERM/SIGINT. */
#define _POSIX_C_SOURCE 200809L
#include "civetweb.h"
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>

static volatile sig_atomic_t stop_flag;
static const char *docroot;

static void on_signal(int sig) { (void)sig; stop_flag = 1; }

static int handoff_begin_request(struct mg_connection *conn) {
    const struct mg_request_info *ri = mg_get_request_info(conn);
    if (!ri) return 0;
    const char *p = ri->local_uri ? ri->local_uri : "/";
    while (*p == '/') p++;
    char full[4096];
    struct stat st;
    if (!strstr(p, "..")) {
        snprintf(full, sizeof full, "%s/%s", docroot, *p ? p : "index.html");
        if (stat(full, &st) == 0) return 0;       /* CivetWeb serves it */
    }
    mg_printf(conn, "HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n"
                    "Content-Length: 3\r\nConnection: close\r\n\r\napp");
    return 200;
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: dirredir_server CERT PORT DOCROOT plain|handoff|auth [AUTHFILE]\n");
        return 2;
    }
    const char *cert = argv[1], *mode = argv[4];
    docroot = argv[3];
    char ports[64];
    snprintf(ports, sizeof ports, "127.0.0.1:%ss", argv[2]);
    const char *opts[24];
    int n = 0;
    opts[n++] = "listening_ports";   opts[n++] = ports;
    opts[n++] = "num_threads";       opts[n++] = "1";
    opts[n++] = "enable_keep_alive"; opts[n++] = "no";
    opts[n++] = "request_timeout_ms"; opts[n++] = "30000";
    opts[n++] = "max_request_size";  opts[n++] = "8192";
    opts[n++] = "ssl_certificate";   opts[n++] = cert;
    opts[n++] = "document_root";     opts[n++] = docroot;
    opts[n++] = "decode_url";        opts[n++] = "yes";
    if (!strcmp(mode, "auth")) {
        if (argc < 6) { fprintf(stderr, "auth mode needs AUTHFILE\n"); return 2; }
        opts[n++] = "global_auth_file"; opts[n++] = argv[5];
    }
    opts[n] = NULL;

    struct mg_callbacks cb;
    memset(&cb, 0, sizeof cb);
    if (!strcmp(mode, "handoff")) cb.begin_request = handoff_begin_request;

    mg_init_library(MG_FEATURES_TLS);
    struct mg_context *ctx = mg_start(&cb, NULL, opts);
    if (!ctx) { fprintf(stderr, "mg_start failed\n"); return 1; }
    signal(SIGTERM, on_signal);
    signal(SIGINT, on_signal);
    printf("ready\nauthentication_domain=%s\nenable_auth_domain_check=%s\n",
           mg_get_option(ctx, "authentication_domain"),
           mg_get_option(ctx, "enable_auth_domain_check"));
    fflush(stdout);
    struct timespec tick = { 0, 20000000L };
    while (!stop_flag) nanosleep(&tick, NULL);
    mg_stop(ctx);
    mg_exit_library();
    return 0;
}

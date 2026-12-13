/* glon.c - the native Glon command-line runner.
 *
 * A thin host around the existing persistent-session facade (r0_s1_session_run
 * / r0_s1_session_run_block): it initialises ONE runtime, loads the shipped
 * core libraries, then runs each FILE in that same session so definitions
 * persist across files. It adds no language semantics and no parser/evaluator
 * code; every outcome is classified by the runtime's own structured state.
 *
 * Usage:
 *   glon FILE...
 *
 * A FILE is ordinary Glon source (a top-level sequence, optionally wrapped in
 * one outer [ ... ]; `;;` line comments are allowed), exactly the source form
 * the native session host and the WASM glon_load accept.
 *
 * The core libraries are located beside the executable in glon-lib/:
 *   glon-lib/prelude.glon   the smallest ordinary core vocabulary
 *   glon-lib/binding.glon   set: explicit assignment of a global (GLON-VOCAB-1)
 *   glon-lib/strings.glon   immutable STRING! operations (s/+ s/= s/length s/print)
 * They are ordinary Glon source, parsed and run by the existing loader; they
 * are not compiled into the binary.
 *
 * Exit status: 0 all files clean; 1 a Glon parse/SIN!/resource/machine error;
 * 2 usage, IO or library failure.
 */

#define _GNU_SOURCE
#include "r0_s1.h"
#include "m1_layout.h"
#ifdef GLON_MODULE_FILE
#include "glon_io_file.h"
#include "glon_io_file_cli.h"
#endif
#ifdef GLON_MODULE_HTTP
#include "glon_http.h"
#endif
#ifdef GLON_MODULE_NET
#include "glon_net.h"
#include <stdarg.h>
#include <time.h>
#endif
#ifdef GLON_MODULE_SQLITE
#include "glon_sqlite.h"
#endif
#ifdef GLON_MODULE_TCP
#include "glon_tcp.h"
#endif
#ifdef GLON_MODULE_FIREBIRD
#include "glon_fb_crypto.h"
#endif
#ifdef GLON_MODULE_SEC
#include "glon_sec.h"
#include <openssl/crypto.h>
#endif
#if defined(GLON_MODULE_FILE) || defined(GLON_MODULE_HTTP) || defined(GLON_MODULE_NET) || defined(GLON_MODULE_SQLITE) || defined(GLON_MODULE_SEC) || defined(GLON_MODULE_TCP) || defined(GLON_MODULE_FIREBIRD)
#define GLON_MODULE_OPTIONS 1
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#include <direct.h>
#include <fcntl.h>
#include <io.h>
#elif defined(__APPLE__)
#include <unistd.h>
#include <mach-o/dyld.h>
#else
#include <unistd.h>
#endif

#define MAX_SOURCE (1u << 20)

/* ---- source files -------------------------------------------------------- */

static char *read_source(const char *path, char *err, size_t errcap) {
    FILE *f = fopen(path, "rb");
    if (!f) { snprintf(err, errcap, "cannot open"); return NULL; }
    if (fseek(f, 0, SEEK_END) != 0) {
        fclose(f); snprintf(err, errcap, "cannot seek"); return NULL;
    }
    long n = ftell(f);
    if (n < 0) { fclose(f); snprintf(err, errcap, "cannot measure"); return NULL; }
    if ((unsigned long)n > MAX_SOURCE) {
        fclose(f);
        snprintf(err, errcap, "source is larger than %u bytes", (unsigned)MAX_SOURCE);
        return NULL;
    }
    rewind(f);
    char *buf = malloc((size_t)n + 1);
    if (!buf) { fclose(f); snprintf(err, errcap, "out of memory"); return NULL; }
    size_t got = fread(buf, 1, (size_t)n, f);
    fclose(f);
    if (got != (size_t)n) { free(buf); snprintf(err, errcap, "cannot read"); return NULL; }
    buf[got] = 0;
    return buf;
}

/* strip `;;` line comments, exactly as the native host and WASM loader do */
static void strip_comments(char *s) {
    char *r = s, *w = s;
    while (*r) {
        if (r[0] == ';' && r[1] == ';') { while (*r && *r != '\n') r++; continue; }
        *w++ = *r++;
    }
    *w = 0;
}

/* ---- library discovery --------------------------------------------------- */

static char exe_dir[2048];

static int find_exe_dir(void) {
#ifdef _WIN32
    DWORD n = GetModuleFileNameA(NULL, exe_dir, (DWORD)sizeof exe_dir);
    if (n == 0 || n >= sizeof exe_dir) return -1;
    exe_dir[n] = 0;
    char *slash = strrchr(exe_dir, '\\');
    if (!slash) slash = strrchr(exe_dir, '/');
    if (slash) *slash = 0; else strcpy(exe_dir, ".");
    return 0;
#elif defined(__APPLE__)
    char raw[sizeof exe_dir];
    uint32_t size = (uint32_t)sizeof raw;
    if (_NSGetExecutablePath(raw, &size) != 0) return -1;
    if (!realpath(raw, exe_dir)) {
        if (strlen(raw) >= sizeof exe_dir) return -1;
        strcpy(exe_dir, raw);
    }
    char *slash = strrchr(exe_dir, '/');
    if (slash) *slash = 0; else strcpy(exe_dir, ".");
    return 0;
#else
    ssize_t n = readlink("/proc/self/exe", exe_dir, sizeof exe_dir - 1);
    if (n <= 0) return -1;
    exe_dir[n] = 0;
    char *slash = strrchr(exe_dir, '/');
    if (slash) *slash = 0; else strcpy(exe_dir, ".");
    return 0;
#endif
}

static int load_library(const char *path) {
    char err[512];
    char *src = read_source(path, err, sizeof err);
    if (!src) { fprintf(stderr, "glon: %s: %s\n", path, err); return -1; }

    strip_comments(src);
    int perr = 0;
    cell prog = r0_s1_parse(src, &perr);
    free(src);

    r0_s1_outcome oc;
    if (perr) r0_s1_session_parse_error(&oc);
    else r0_s1_session_run_block(prog, &oc);
    if (oc.status != R0S1_OUT_OK) {
        fprintf(stderr, "glon: %s: library did not load\n", path);
        return -1;
    }
    return 0;
}

static int load_default_libraries(void) {
    if (find_exe_dir() != 0) {
        fprintf(stderr, "glon: cannot locate the executable directory\n");
        return -1;
    }
    static const char *names[] = { "prelude.glon", "binding.glon", "strings.glon" };
    char path[4096];
    for (unsigned k = 0; k < sizeof names / sizeof names[0]; k++) {
        snprintf(path, sizeof path, "%s/glon-lib/%s", exe_dir, names[k]);
        /* binding.glon (set for a computed name) is optional: a glon-lib
         * without it (an older copy) still runs; set 'name is the loader's */
        if (k == 1) { FILE *f = fopen(path, "r"); if (!f) continue; fclose(f); }
        if (load_library(path) != 0) return -1;
    }
#if defined(GLON_MODULE_FILE) || defined(GLON_MODULE_HTTP) || defined(GLON_MODULE_TASK) || defined(GLON_MODULE_NET) || defined(GLON_MODULE_SQLITE) || defined(GLON_MODULE_SEC) || defined(GLON_MODULE_TCP) || defined(GLON_MODULE_FIREBIRD)
    /* strings-ext supplies s/from-int, used by the HTTP status JSON and by
     * file.glon's write loop.  It is staged for every build but loaded only
     * when an optional module needs it (GLON-C3-2: the task module too, as in
     * W5.1). */
    snprintf(path, sizeof path, "%s/glon-lib/strings-ext.glon", exe_dir);
    if (load_library(path) != 0) return -1;
#endif
#ifdef GLON_MODULE_FILE
    /* Ordinary Glon libraries; the minimal binary never loads them. */
    static const char *module_names[] = { "file.glon", "file-stream.glon" };
    for (unsigned k = 0; k < sizeof module_names / sizeof module_names[0]; k++) {
        snprintf(path, sizeof path, "%s/glon-lib/%s", exe_dir, module_names[k]);
        if (load_library(path) != 0) return -1;
    }
#endif
#ifdef GLON_MODULE_HTTP
    /* Ordinary Glon over the host request/reply boundary; never loaded by the
     * minimal binary. */
    snprintf(path, sizeof path, "%s/glon-lib/http.glon", exe_dir);
    if (load_library(path) != 0) return -1;
#endif
#ifdef GLON_MODULE_LOOP
    /* TASK-ITER-1: loop/while, loop/repeat, loop/range (ordinary Glon over the
     * evaluator's RUN-BLOCK); needs no other library. */
    snprintf(path, sizeof path, "%s/glon-lib/loop.glon", exe_dir);
    if (load_library(path) != 0) return -1;
#endif
#ifdef GLON_MODULE_NET
    /* GPK-2 HC2: the HTTPS client vocabulary; needs strings-ext and loop
     * (the net capability REQUIRES loop) */
    snprintf(path, sizeof path, "%s/glon-lib/net.glon", exe_dir);
    if (load_library(path) != 0) return -1;
#endif
    return 0;
}

/* ACCT-R R1: sec.glon and sqlite.glon are loaded when a source names them
 * (sec/... or sqlite/...), as in Glon Worlds W5.10, so a build with the
 * capability spends no loader space on programs that do not use it. */
#ifdef GLON_MODULE_SQLITE
static int sqlite_loaded;
static int load_sqlite_library(void) {
    char path[4096];
    snprintf(path, sizeof path, "%s/glon-lib/sqlite.glon", exe_dir);
    if (load_library(path) != 0) return -1;
    sqlite_loaded = 1;
    return 0;
}
#endif
#ifdef GLON_MODULE_SEC
static int sec_loaded;
static int load_sec_library(void) {
    char path[4096];
    snprintf(path, sizeof path, "%s/glon-lib/sec.glon", exe_dir);
    if (load_library(path) != 0) return -1;
    sec_loaded = 1;
    return 0;
}
#endif
#ifdef GLON_MODULE_TCP
static int tcp_loaded;
static int load_tcp_library(void) {
    char path[4096];
    snprintf(path, sizeof path, "%s/glon-lib/tcp.glon", exe_dir);
    if (load_library(path) != 0) return -1;
    tcp_loaded = 1;
    return 0;
}
#endif
#ifdef GLON_MODULE_FIREBIRD
static int fb_loaded;
static int load_fb_library(void) {
    char path[4096];
    snprintf(path, sizeof path, "%s/glon-lib/fb.glon", exe_dir);
    if (load_library(path) != 0) return -1;
    fb_loaded = 1;
    return 0;
}
#endif

/* ---- outcome reporting --------------------------------------------------- */

static void report_outcome(const r0_s1_outcome *out, const char *path) {
    switch (out->status) {
    case R0S1_OUT_OK:
        if (out->count <= 0) return;
        if (out->count == 1 && r0_s1_result(0, 1) == R0_NONE) return;
        {
            char buf[4096];
            for (int i = 0; i < out->count; i++) {
                if (i) putchar(' ');
                r0_s1_mold(r0_s1_result(i, out->count), buf, (int)sizeof buf);
                fputs(buf, stdout);
            }
            putchar('\n');
        }
        return;
    case R0S1_OUT_PARSE_ERROR:
        fprintf(stderr, "glon: %s: ** parse error", path);
        if (out->detail != R0S1_DETAIL_NONE)
            fprintf(stderr, ": %s", r0_s1_outcome_detail_name(out->detail));
        fputc('\n', stderr);
        return;
    case R0S1_OUT_RESOURCE_ERROR:
        fprintf(stderr, "glon: %s: ** resource error: %s\n",
                path, r0_s1_outcome_detail_name(out->detail));
        return;
    case R0S1_OUT_UNCAUGHT_SIN: {
        char t[1024], i[1024], a[1024];
        r0_s1_mold(out->sin_type, t, sizeof t);
        r0_s1_mold(out->sin_id, i, sizeof i);
        r0_s1_mold(out->sin_arg, a, sizeof a);
        fprintf(stderr, "glon: %s: ** uncaught #[SIN! %s %s %s]\n", path, t, i, a);
        return;
    }
    case R0S1_OUT_HALT:
        if (out->detail == R0S1_DETAIL_CONTEXT_FULL)
            fprintf(stderr, "glon: %s: ** halted: context full (no SIN!: a machine-level fail-stop)\n", path);
        else
            fprintf(stderr, "glon: %s: ** halted (no SIN!: a machine-level fail-stop)\n", path);
        return;
    default:
        fprintf(stderr, "glon: %s: ** unknown session outcome\n", path);
        return;
    }
}

#ifdef GLON_MODULE_OPTIONS
/* ---- optional module options -------------------------------------------- */

#ifdef R0S1_HOST_VALUES
/* GPK-1 R3: how host data reaches Glon.  Source (the default throughout R3)
 * formats each reply/request as Glon source and parses it; native builds the
 * same program with the host value builder (r0_s1_hv_*). */
static int host_bridge_native;
#endif

typedef struct {
#ifdef GLON_MODULE_FILE
    glon_io_policy io_policy;
    const char *io_progress;
    int io_report;
    int io_gc_report;
    int io_cancel;
#endif
#ifdef GLON_MODULE_HTTP
    glon_http_config http;
    int http_report;
#endif
#ifdef GLON_MODULE_NET
    glon_net_policy net;
#endif
#ifdef GLON_MODULE_SQLITE
    glon_sqlite_config sqlite;
    int sqlite_report;
#endif
#ifdef GLON_MODULE_TCP
    glon_tcp_config tcp;
    int tcp_report;
#endif
#ifdef GLON_MODULE_FIREBIRD
    glon_fb_config fb;
#endif
} module_options;

#ifdef GLON_MODULE_SQLITE
static glon_sqlite_service sqlite_service;
#endif
#ifdef GLON_MODULE_TCP
static glon_tcp_service *tcp_service;
#endif
#ifdef GLON_MODULE_FIREBIRD
static glon_fb_service *fb_service;
#endif

#if defined(GLON_MODULE_FILE) || defined(GLON_MODULE_HTTP) || defined(GLON_MODULE_NET) || defined(GLON_MODULE_TCP) || defined(GLON_MODULE_FIREBIRD)
static int parse_uint_opt(const char *s, unsigned *out) {
    char *end = NULL;
    unsigned long v = strtoul(s, &end, 10);
    if (!s[0] || !end || *end || v > 0x7ffffffful) return -1;
    *out = (unsigned)v;
    return 0;
}
#endif

#ifdef GLON_MODULE_FIREBIRD
static int parse_u64_opt(const char *s, uint64_t *out) {
    char *end = NULL;
    unsigned long long v = strtoull(s, &end, 10);
    if (!s[0] || !end || *end) return -1;
    *out = (uint64_t)v;
    return 0;
}

static int parse_hex_bytes(const char *s, unsigned char *out, size_t cap, size_t *n) {
    size_t len = strlen(s);
    if (len == 0 || (len & 1) || len / 2 > cap) return -1;
    for (size_t i = 0; i < len / 2; i++) {
        int hi, lo;
        unsigned char a = (unsigned char)s[2 * i], b = (unsigned char)s[2 * i + 1];
        if (a >= '0' && a <= '9') hi = a - '0';
        else if (a >= 'a' && a <= 'f') hi = a - 'a' + 10;
        else if (a >= 'A' && a <= 'F') hi = a - 'A' + 10;
        else return -1;
        if (b >= '0' && b <= '9') lo = b - '0';
        else if (b >= 'a' && b <= 'f') lo = b - 'a' + 10;
        else if (b >= 'A' && b <= 'F') lo = b - 'A' + 10;
        else return -1;
        out[i] = (unsigned char)((hi << 4) | lo);
    }
    *n = len / 2;
    return 0;
}
#endif

static void module_options_init(module_options *o) {
    memset(o, 0, sizeof *o);
#ifdef GLON_MODULE_FILE
    glon_io_policy_default(&o->io_policy);
#endif
#ifdef GLON_MODULE_HTTP
    glon_http_config_default(&o->http);
#endif
#ifdef GLON_MODULE_NET
    glon_net_policy_default(&o->net);
#endif
#ifdef GLON_MODULE_SQLITE
    glon_sqlite_config_default(&o->sqlite);
#endif
#ifdef GLON_MODULE_TCP
    glon_tcp_config_default(&o->tcp);
#endif
#ifdef GLON_MODULE_FIREBIRD
    glon_fb_config_default(&o->fb);
#endif
}

static void module_usage(void) {
    fprintf(stderr, "usage: glon");
#ifdef GLON_MODULE_FILE
    fprintf(stderr,
        " [--io-root DIR] [--allow-file-read] [--allow-file-write]\n"
        "            [--io-max-handles N] [--io-max-file BYTES]\n"
        "            [--io-delay-ms N] [--io-short N] [--io-progress FILE]\n"
        "            [--io-fail-close] [--io-fail-rename]\n"
        "            [--io-report] [--gc-report] [--io-cancel-before-reply]");
#endif
#ifdef GLON_MODULE_HTTP
    fprintf(stderr,
        " [--http-cert FILE] [--http-bind ADDR] [--http-max-requests N]\n"
        "            [--http-timeout-ms N] [--http-max-request-size N]\n"
        "            [--http-max-body N] [--http-keep-alive] [--http-threads N] [--http-report]\n"
        "            [--http-stop-event NAME] [--http-bridge] [--http-root DIR]");
#endif
#ifdef GLON_MODULE_NET
    fprintf(stderr,
        " [--allow-net] [--net-allow-host HOST]... [--net-ca-file FILE]\n"
        "            [--net-max-body BYTES] [--net-report]");
#endif
#ifdef GLON_MODULE_SQLITE
#ifndef GLON_MODULE_FILE
    fprintf(stderr,
        " [--io-root DIR] [--allow-file-read] [--allow-file-write]");
#endif
    fprintf(stderr, " [--sqlite-report]");
#endif
#ifdef GLON_MODULE_TCP
    fprintf(stderr,
        " [--allow-tcp] [--tcp-allow-host HOST]... [--tcp-allow-port PORT]...\n"
        "            [--tcp-max-conns N] [--tcp-max-read BYTES] [--tcp-connect-timeout MS]\n"
        "            [--tcp-io-timeout MS] [--tcp-short-write BYTES] [--tcp-resolver-delay MS] [--tcp-report]");
#endif
#ifdef GLON_MODULE_FIREBIRD
    fprintf(stderr, " [--fb-report]");
#endif
#ifdef R0S1_HOST_VALUES
    fprintf(stderr, " [--host-bridge source|native]");
#endif
    fprintf(stderr, " FILE...\n");
}

static int parse_module_options(int argc, char **argv, int *first_file,
                                module_options *o) {
    (void)o;            /* a sec-only build has no module options */
    int i = 1;
    while (i < argc && argv[i][0] == '-' && argv[i][1] == '-') {
        const char *a = argv[i];
        if (!strcmp(a, "--")) { i++; break; }
#ifdef GLON_MODULE_FILE
        else if (!strcmp(a, "--io-root")) {
            if (++i >= argc) return -1;
            o->io_policy.root = argv[i];
        } else if (!strcmp(a, "--allow-file-read")) {
            o->io_policy.allow_read = 1;
        } else if (!strcmp(a, "--allow-file-write")) {
            o->io_policy.allow_write = 1;
        } else if (!strcmp(a, "--io-max-handles")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v)) return -1;
            o->io_policy.max_handles = v;
        } else if (!strcmp(a, "--io-max-file")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0) return -1;
            o->io_policy.max_file = v;
        } else if (!strcmp(a, "--io-delay-ms")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v)) return -1;
            o->io_policy.delay_ms = v;
        } else if (!strcmp(a, "--io-short")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0) return -1;
            o->io_policy.short_io = v;
        } else if (!strcmp(a, "--io-fail-close")) {
            o->io_policy.fail_close = 1;
        } else if (!strcmp(a, "--io-fail-rename")) {
            o->io_policy.fail_rename = 1;
        } else if (!strcmp(a, "--io-progress")) {
            if (++i >= argc) return -1;
            o->io_progress = argv[i];
        } else if (!strcmp(a, "--io-report")) {
            o->io_report = 1;
        } else if (!strcmp(a, "--gc-report")) {
            o->io_gc_report = 1;
        } else if (!strcmp(a, "--io-cancel-before-reply")) {
            o->io_cancel = 1;
        }
#endif
#ifdef GLON_MODULE_HTTP
        else if (!strcmp(a, "--http-cert")) {
            if (++i >= argc) return -1;
            o->http.cert = argv[i];
        } else if (!strcmp(a, "--http-bind")) {
            if (++i >= argc || !argv[i][0]) return -1;
            o->http.bind = argv[i];
        } else if (!strcmp(a, "--http-max-requests")) {
            if (++i >= argc || parse_uint_opt(argv[i], &o->http.max_requests)) return -1;
        } else if (!strcmp(a, "--http-timeout-ms")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0) return -1;
            o->http.request_timeout_ms = v;
        } else if (!strcmp(a, "--http-max-request-size")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0) return -1;
            o->http.max_request_size = v;
        } else if (!strcmp(a, "--http-max-body")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) ||
                           v == 0 || v > GLON_HTTP_REQUEST_BODY_HARD) return -1;
            o->http.max_body = v;
        } else if (!strcmp(a, "--http-keep-alive")) {
            o->http.keep_alive = 1;
        } else if (!strcmp(a, "--http-bridge")) {
            o->http.bridge = 1;
        } else if (!strcmp(a, "--http-root")) {
            if (++i >= argc) return -1;
            o->http.root = argv[i];
        } else if (!strcmp(a, "--http-threads")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) ||
                           v == 0 || v > GLON_HTTP_THREADS_MAX) return -1;
            o->http.threads = v;
        } else if (!strcmp(a, "--http-report")) {
            o->http_report = 1;
        } else if (!strcmp(a, "--http-stop-event")) {
            if (++i >= argc || !argv[i][0]) return -1;
            o->http.stop_event = argv[i];
        }
#endif
#ifdef GLON_MODULE_NET
        else if (!strcmp(a, "--allow-net")) {
            o->net.allow = 1;
        } else if (!strcmp(a, "--net-allow-host")) {
            if (++i >= argc || !argv[i][0] || o->net.nhosts >= GLON_NET_MAX_ALLOW_HOSTS) return -1;
            o->net.hosts[o->net.nhosts++] = argv[i];
        } else if (!strcmp(a, "--net-ca-file")) {
            if (++i >= argc || !argv[i][0]) return -1;
            o->net.ca_file = argv[i];
        } else if (!strcmp(a, "--net-max-body")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v > GLON_NET_BODY_ABS) return -1;
            o->net.max_body_hard = v;
        } else if (!strcmp(a, "--net-report")) {
            o->net.report = 1;
        }
#endif
#ifdef GLON_MODULE_TCP
        else if (!strcmp(a, "--allow-tcp")) {
            o->tcp.allow = 1;
        } else if (!strcmp(a, "--tcp-allow-host")) {
            if (++i >= argc || !argv[i][0] || o->tcp.nhosts >= GLON_TCP_MAX_ALLOW_HOSTS) return -1;
            o->tcp.hosts[o->tcp.nhosts++] = argv[i];
        } else if (!strcmp(a, "--tcp-allow-port")) {
            unsigned v;
            if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0 || v > 65535 ||
                o->tcp.nports >= GLON_TCP_MAX_ALLOW_PORTS) return -1;
            o->tcp.ports[o->tcp.nports++] = v;
        } else if (!strcmp(a, "--tcp-max-conns")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0) return -1;
            o->tcp.max_conns = v;
        } else if (!strcmp(a, "--tcp-max-read")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0) return -1;
            o->tcp.max_read = v;
        } else if (!strcmp(a, "--tcp-connect-timeout")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v > GLON_TCP_TIMEOUT_MAX) return -1;
            o->tcp.connect_timeout_ms = v;
        } else if (!strcmp(a, "--tcp-io-timeout")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v > GLON_TCP_TIMEOUT_MAX) return -1;
            o->tcp.io_timeout_ms = v;
        } else if (!strcmp(a, "--tcp-short-write")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v == 0) return -1;
            o->tcp.short_write = v;
        } else if (!strcmp(a, "--tcp-resolver-delay")) {
            unsigned v; if (++i >= argc || parse_uint_opt(argv[i], &v) || v > GLON_TCP_TIMEOUT_MAX) return -1;
            o->tcp.resolver_delay_ms = v;
        } else if (!strcmp(a, "--tcp-report")) {
            o->tcp_report = 1;
        }
#endif
#ifdef GLON_MODULE_FIREBIRD
        else if (!strcmp(a, "--fb-report")) {
            o->fb.report = 1;
        } else if (!strcmp(a, "--fb-test-a")) {
            if (++i >= argc ||
                parse_hex_bytes(argv[i], o->fb.test_a, sizeof o->fb.test_a,
                                &o->fb.test_a_len) != 0)
                return -1;
            o->fb.test_a_set = 1;
        } else if (!strcmp(a, "--fb-test-k")) {
            size_t n = 0;
            if (++i >= argc ||
                parse_hex_bytes(argv[i], o->fb.test_k, sizeof o->fb.test_k, &n) != 0 ||
                n != 32)
                return -1;
            o->fb.test_k_set = 1;
        } else if (!strcmp(a, "--fb-test-counter")) {
            uint64_t v;
            if (++i >= argc || parse_u64_opt(argv[i], &v)) return -1;
            o->fb.test_counter = v;
            o->fb.test_counter_set = 1;
        }
#endif
#if defined(GLON_MODULE_SQLITE) && !defined(GLON_MODULE_FILE)
        /* without the file module the database grant is SQLite's own */
        else if (!strcmp(a, "--io-root")) {
            if (++i >= argc) return -1;
            o->sqlite.root = argv[i];
        } else if (!strcmp(a, "--allow-file-read")) {
            o->sqlite.allow_read = 1;
        } else if (!strcmp(a, "--allow-file-write")) {
            o->sqlite.allow_write = 1;
        }
#endif
#ifdef GLON_MODULE_SQLITE
        else if (!strcmp(a, "--sqlite-report")) {
            o->sqlite_report = 1;
        }
#endif
#ifdef R0S1_HOST_VALUES
        else if (!strcmp(a, "--host-bridge")) {
            if (++i >= argc) return -1;
            if (!strcmp(argv[i], "native")) host_bridge_native = 1;
            else if (!strcmp(argv[i], "source")) host_bridge_native = 0;
            else return -1;
#ifdef GLON_MODULE_HTTP
            o->http.host_bridge_native = host_bridge_native;
#endif
        }
#endif
        else {
            return -1;
        }
        i++;
    }
    *first_file = i;
    return 0;
}
#endif /* GLON_MODULE_OPTIONS */

#ifdef GLON_MODULE_FILE
/* ---- optional native file module driver --------------------------------- */

#define IO_REPLY_SRC_CAP 32768

static int run_expression(const char *src, r0_s1_outcome *oc) {
    /* Reply/take sources are transient host-built expressions.  Reclaim their
     * loader blocks after the turn so sustained streaming does not exhaust the
     * loader heap.  The generated source only calls existing library functions
     * and builds managed strings; it does not define persistent closures. */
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

static int take_request(uint8_t *buf, size_t cap, size_t *len, int *pending,
                        char *err, size_t errcap) {
    static const char expr[] = "[ io/take-request ]";
    r0_s1_outcome oc;
    (void)run_expression(expr, &oc);
    if (oc.status != R0S1_OUT_OK) {
        snprintf(err, errcap, "io/take-request failed (status %d)", oc.status);
        return -1;
    }
    if (oc.count <= 0 ||
        (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE)) {
        *pending = 0;
        return 0;
    }
    if (oc.count != 1 || r0_tag(r0_s1_result(0, oc.count)) != T_BLOCK) {
        snprintf(err, errcap, "io/take-request did not return a BLOCK or NONE");
        return -1;
    }

    cell p = r0_untag(r0_s1_result(0, oc.count));
    if (M[p] != 3) {
        snprintf(err, errcap, "io/take-request block shape");
        return -1;
    }
    cell idv = M[p + BLK_DATA];
    cell opv = M[p + BLK_DATA + 1];
    cell fields = M[p + BLK_DATA + 2];
    if (r0_tag(idv) != T_INT || r0_tag(opv) != T_INT ||
        r0_tag(fields) != T_BLOCK) {
        snprintf(err, errcap, "io/take-request field types");
        return -1;
    }
    uint32_t id = (uint32_t)int_val(idv);
    unsigned op = (unsigned)int_val(opv);
    if (id == 0 || op < GLON_IO_OP_OPEN || op > GLON_IO_OP_DISCARD) {
        snprintf(err, errcap, "io/take-request id/op");
        return -1;
    }
    cell fp = r0_untag(fields);
    cell nf = M[fp];
    if (nf > GLON_IO_MAX_FIELDS) {
        snprintf(err, errcap, "io/take-request too many fields");
        return -1;
    }
    size_t off = 0;
    if (cap < 7) { snprintf(err, errcap, "request buffer too small"); return -1; }
    buf[off++] = GLON_IO_REQUEST_MAGIC;
    buf[off++] = (uint8_t)op;
    glon_io_put_u32(buf + off, id); off += 4;
    buf[off++] = (uint8_t)nf;
    for (cell i = 0; i < nf; i++) {
        cell sv = M[fp + BLK_DATA + i];
        if (r0_tag(sv) != T_STRING) {
            snprintf(err, errcap, "io/take-request field is not a STRING!");
            return -1;
        }
        cell sp = r0_untag(sv);
        cell sl = M[sp];
        if (sl < 0 || (size_t)sl > GLON_IO_MAX_FRAME ||
            off + 4 + (size_t)sl > cap) {
            snprintf(err, errcap, "io/take-request frame overflows");
            return -1;
        }
        glon_io_put_u32(buf + off, (uint32_t)sl); off += 4;
        for (cell j = 0; j < sl; j++) buf[off++] = (uint8_t)M[sp + 1 + j];
    }
    *len = off;
    *pending = 1;
    return 0;
}

static int reply_field(const uint8_t *frame, size_t len, unsigned index,
                       const uint8_t **bytes, uint32_t *flen) {
    if (len < 7 || frame[0] != GLON_IO_REPLY_MAGIC) return -1;
    unsigned count = frame[6];
    if (count > 2 || index >= count) return -1;
    size_t off = 7;
    for (unsigned i = 0; i < count; i++) {
        if (off + 4 > len) return -1;
        uint32_t n = glon_io_get_u32(frame + off);
        off += 4;
        if (off + n > len) return -1;
        if (i == index) { *bytes = frame + off; *flen = n; return 0; }
        off += n;
    }
    return -1;
}

#ifdef R0S1_HOST_VALUES
/* GPK-1 R3: the io/reply program built natively.  The same program as the
 * source path's text -- [ io/reply ID 'STATUS A B ] -- except that a read
 * reply's bytes are one mk-string block instead of a chain of <=400-byte
 * blocks joined with s/+ (the parser's block-literal limit does not apply to
 * the builder): the same STRING! value. */
static int run_io_reply_native(const uint8_t *frame, size_t len, uint32_t id,
                               unsigned status, uint8_t op, char *err, size_t errcap) {
    r0_s1_hv h;
    r0_s1_hv_begin(&h);
    cell e[6];
    int n = 0;
    e[n++] = r0_s1_hv_word(&h, "io/reply");
    e[n++] = r0_s1_hv_int(&h, (long long)id);
    e[n++] = r0_s1_hv_lit(&h, glon_io_status_word(status));
    if (status == GLON_IO_OK && (op == GLON_IO_OP_OPEN || op == GLON_IO_OP_TEMP_OPEN)) {
        const uint8_t *a, *b; uint32_t al, bl;
        if (reply_field(frame, len, 0, &a, &al) || reply_field(frame, len, 1, &b, &bl) ||
            al != 4 || bl != 4) {
            r0_s1_hv_abort(&h);
            snprintf(err, errcap, "malformed open reply");
            return -1;
        }
        e[n++] = r0_s1_hv_int(&h, (long long)glon_io_get_u32(a));
        e[n++] = r0_s1_hv_int(&h, (long long)glon_io_get_u32(b));
    } else if (status == GLON_IO_OK && op == GLON_IO_OP_READ) {
        const uint8_t *a; uint32_t al;
        if (reply_field(frame, len, 0, &a, &al) || al > GLON_IO_MAX_CHUNK) {
            r0_s1_hv_abort(&h);
            snprintf(err, errcap, "malformed/oversized read reply");
            return -1;
        }
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, a, al);
        e[n++] = r0_s1_hv_int(&h, 0);
    } else if (status == GLON_IO_OK && op == GLON_IO_OP_WRITE) {
        const uint8_t *a; uint32_t al;
        if (reply_field(frame, len, 0, &a, &al) || al != 4) {
            r0_s1_hv_abort(&h);
            snprintf(err, errcap, "malformed write reply");
            return -1;
        }
        e[n++] = r0_s1_hv_int(&h, (long long)glon_io_get_u32(a));
        e[n++] = r0_s1_hv_int(&h, 0);
    } else {
        e[n++] = r0_s1_hv_int(&h, 0);
        e[n++] = r0_s1_hv_int(&h, 0);
    }
    cell prog = r0_s1_hv_block(&h, e, (size_t)n);
    r0_s1_outcome oc;
    int kind = r0_s1_hv_failed(&h);
    if (kind) {
        r0_s1_hv_abort(&h);
        r0_s1_session_load_error(kind, &oc);
    } else {
        r0_s1_session_run_block(prog, &oc);
        r0_s1_hv_end(&h);
    }
    if (oc.status != R0S1_OUT_OK) {
        report_outcome(&oc, "io/reply");
        snprintf(err, errcap, "io/reply callback failed (status %d)", oc.status);
        return -1;
    }
    return 0;
}
#endif

static int run_io_reply(const uint8_t *frame, size_t len, uint32_t expected_id,
                        uint8_t op, char *err, size_t errcap) {
    if (len < 7 || frame[0] != GLON_IO_REPLY_MAGIC) {
        snprintf(err, errcap, "bad reply magic/length");
        return -1;
    }
    uint32_t id = glon_io_get_u32(frame + 1);
    unsigned status = frame[5];
    if (status > GLON_IO_STALE) {
        snprintf(err, errcap, "unknown reply status %u", status);
        return -1;
    }
    if (id != expected_id) {
        snprintf(err, errcap, "reply id %u does not match request %u", id, expected_id);
        return -1;
    }

#ifdef R0S1_HOST_VALUES
    if (host_bridge_native) return run_io_reply_native(frame, len, id, status, op, err, errcap);
#endif
    char src[IO_REPLY_SRC_CAP];
    int n = snprintf(src, sizeof src, "[ io/reply %u '%s ",
                     id, glon_io_status_word(status));
    if (n < 0 || (size_t)n >= sizeof src) return -1;

    if (status == GLON_IO_OK && (op == GLON_IO_OP_OPEN || op == GLON_IO_OP_TEMP_OPEN)) {
        const uint8_t *a, *b; uint32_t al, bl;
        if (reply_field(frame, len, 0, &a, &al) || reply_field(frame, len, 1, &b, &bl) ||
            al != 4 || bl != 4) {
            snprintf(err, errcap, "malformed open reply");
            return -1;
        }
        n += snprintf(src + n, sizeof src - (size_t)n, "%u %u ]",
                      glon_io_get_u32(a), glon_io_get_u32(b));
    } else if (status == GLON_IO_OK && op == GLON_IO_OP_READ) {
        const uint8_t *a; uint32_t al;
        if (reply_field(frame, len, 0, &a, &al) || al > GLON_IO_MAX_CHUNK) {
            snprintf(err, errcap, "malformed/oversized read reply");
            return -1;
        }
        /* The loader parser has a 512-value block-literal limit, so a large
         * read reply is emitted as a chain of <=400-byte mk-string blocks. */
        const uint32_t chunk = 400;
        uint32_t chunks = al ? (al + chunk - 1) / chunk : 0;
        for (uint32_t c = 1; c < chunks; c++)
            n += snprintf(src + n, sizeof src - (size_t)n, "s/+ ");
        if (chunks == 0) {
            n += snprintf(src + n, sizeof src - (size_t)n, "mk-string [ ]");
        } else {
            for (uint32_t c = 0; c < chunks; c++) {
                uint32_t start = c * chunk;
                uint32_t end = start + chunk;
                if (end > al) end = al;
                n += snprintf(src + n, sizeof src - (size_t)n, "mk-string [");
                for (uint32_t i = start; i < end && (size_t)n + 6 < sizeof src; i++)
                    n += snprintf(src + n, sizeof src - (size_t)n, " %u", a[i]);
                n += snprintf(src + n, sizeof src - (size_t)n, " ]");
            }
        }
        n += snprintf(src + n, sizeof src - (size_t)n, " 0 ]");
    } else if (status == GLON_IO_OK && op == GLON_IO_OP_WRITE) {
        const uint8_t *a; uint32_t al;
        if (reply_field(frame, len, 0, &a, &al) || al != 4) {
            snprintf(err, errcap, "malformed write reply");
            return -1;
        }
        n += snprintf(src + n, sizeof src - (size_t)n, "%u 0 ]",
                      glon_io_get_u32(a));
    } else {
        n += snprintf(src + n, sizeof src - (size_t)n, "0 0 ]");
    }
    if (n < 0 || (size_t)n >= sizeof src) {
        snprintf(err, errcap, "reply source too large");
        return -1;
    }

    r0_s1_outcome oc;
    (void)run_expression(src, &oc);
    if (oc.status != R0S1_OUT_OK) {
        report_outcome(&oc, "io/reply");
        snprintf(err, errcap, "io/reply callback failed (status %d)", oc.status);
        return -1;
    }
    return 0;
}

static int run_source(const char *path) {
    char err[512];
    char *src = read_source(path, err, sizeof err);
    if (!src) { fprintf(stderr, "glon: %s: %s\n", path, err); return -1; }
    strip_comments(src);
    int perr = 0;
    cell prog = r0_s1_parse(src, &perr);
    free(src);
    r0_s1_outcome oc;
    if (perr) r0_s1_session_parse_error(&oc);
    else r0_s1_session_run_block(prog, &oc);
    report_outcome(&oc, path);
    return oc.status == R0S1_OUT_OK ? 0 : -1;
}

static void gc_report(const char *tag) {
    fprintf(stderr,
            "glon: gc: %s collect=%ld live_cells=%ld live_objs=%ld "
            "free_cells=%ld free_blocks=%ld heap_high=%ld reclaimed=%ld\n",
            tag, r0_s1_gc_count(), r0_s1_gc_live_cells(),
            r0_s1_gc_live_objs(), r0_s1_gc_free_cells(),
            r0_s1_gc_free_blocks(), r0_s1_heap_high(),
            r0_s1_gc_reclaimed());
}

static int drain_io(glon_io_cli *io, const char *progress,
                    int *progress_done, int report, int gc_report_enabled,
                    int cancel_before_reply) {
    long requests = 0;
    for (;;) {
        uint8_t req[GLON_IO_MAX_FRAME], rep[GLON_IO_MAX_FRAME];
        size_t req_len = 0, rep_len = 0;
        int pending = 0;
        char err[512];

        if (take_request(req, sizeof req, &req_len, &pending, err, sizeof err) != 0) {
            fprintf(stderr, "glon: io: %s\n", err);
            return -1;
        }
        if (!pending) {
            if (gc_report_enabled) gc_report("job-end");
            return 0;
        }
        requests++;
        if (gc_report_enabled && requests % 100 == 0) gc_report("stream");

        glon_io_request q;
        if (glon_io_decode_request(req, req_len, &q, err, sizeof err) != 0) {
            fprintf(stderr, "glon: io: %s\n", err);
            return -1;
        }
        int st = glon_io_cli_submit(io, req, req_len, err, sizeof err);
        if (st != GLON_IO_OK) {
            fprintf(stderr, "glon: io: submit: %s\n", err);
            return -1;
        }

        if (progress && !*progress_done) {
            *progress_done = 1;
            if (run_source(progress) != 0) {
                fprintf(stderr, "glon: io: progress job failed\n");
                glon_io_cli_cancel(io);
                (void)glon_io_cli_wait(io, rep, sizeof rep, &rep_len, err, sizeof err);
                return -1;
            }
            fprintf(stderr, "glon: io: progress job completed while request %u was pending\n",
                    q.request_id);
        }

        if (cancel_before_reply) {
            fprintf(stderr, "glon: io: cancelling request %u before reply\n", q.request_id);
            glon_io_cli_cancel(io);
            (void)glon_io_cli_wait(io, rep, sizeof rep, &rep_len, err, sizeof err);
            return -1;
        }

        if (glon_io_cli_wait(io, rep, sizeof rep, &rep_len, err, sizeof err) != 0) {
            fprintf(stderr, "glon: io: wait: %s\n", err);
            return -1;
        }
        if (report)
            fprintf(stderr, "glon: io: reply %u status %u\n", q.request_id, rep[5]);
        if (run_io_reply(rep, rep_len, q.request_id, q.op, err, sizeof err) != 0) {
            if (gc_report_enabled) gc_report("failure");
            fprintf(stderr, "glon: io: %s\n", err);
            return -1;
        }
    }
}

static void report_io(glon_io_cli *io) {
    unsigned failed = 0;
    unsigned open = glon_io_cli_open_handles(io);
    unsigned closed = glon_io_cli_cleanup(io, &failed);
    fprintf(stderr, "glon: io: handles_open=%u cleanup_closed=%u close_failed=%u\n",
            open, closed, failed);
}

/* Host pump for the HTTP worker: drain pending asynchronous file requests only
 * after an HTTP dispatch turn has completed. */
static int pump_file_io(void *user) {
    int progress_done = 1;
    return drain_io((glon_io_cli *)user, NULL, &progress_done, 0, 0, 0);
}
#endif /* GLON_MODULE_FILE */

#ifdef GLON_MODULE_NET
/* ---- optional HTTPS client driver (GPK-2 HC2) ---------------------------- */
/* net.glon queues one request; after each evaluation the CLI takes it with
 * [ net/take-request ], validates it, and runs it on a worker thread
 * (glon_net.c, libcurl).  While it is in flight the file queue is drained, so
 * a file job finishes without waiting for the network.  The reply is built
 * with the host value builder (binary-safe, no source text):
 *   [ net/reply ID 'ok CODE mk-string [url] reduce [ mk-string [name] mk-string [value] ... ] mk-string [body] ]
 *   [ net/reply ID 'FAILURE 0 none none none ]
 * A reply too large for the loader heap is delivered as 'too-large. */

static int net_run_expression(const char *src, r0_s1_outcome *oc) {
    cell save_lhp = M[GC_LOADER_HP];
    int perr = 0;
    cell prog = r0_s1_parse(src, &perr);
    if (perr) { r0_s1_session_parse_error(oc); M[GC_LOADER_HP] = save_lhp; return -1; }
    int r = r0_s1_session_run_block(prog, oc);
    M[GC_LOADER_HP] = save_lhp;
    return r;
}

/* a STRING! cell as a C buffer (NUL-terminated copy for text fields) */
static int net_string(cell v, unsigned char *buf, size_t cap, size_t *len) {
    if (r0_tag(v) != T_STRING) return -1;
    cell p = r0_untag(v);
    cell n = M[p];
    if (n < 0 || (size_t)n >= cap) return -1;
    for (cell j = 0; j < n; j++) buf[j] = (unsigned char)M[p + 1 + j];
    buf[n] = 0;
    *len = (size_t)n;
    return 0;
}

/* an optional limit: NONE keeps the default */
static int net_limit(cell v, unsigned *out, const char *key, char *detail, size_t detcap) {
    if (v == R0_NONE) return 0;
    if (r0_tag(v) != T_INT || int_val(v) < 0 || int_val(v) > 0x7fffffff) {
        snprintf(detail, detcap, "%s must be a non-negative integer", key);
        return -1;
    }
    *out = (unsigned)int_val(v);
    return 0;
}

static void net_report(const glon_net_policy *p, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
static void net_report(const glon_net_policy *p, const char *fmt, ...) {
    if (!p->report) return;
    va_list ap;
    va_start(ap, fmt);
    fputs("glon: net: ", stderr);
    vfprintf(stderr, fmt, ap);
    fputc('\n', stderr);
    va_end(ap);
}

static int net_deliver(const glon_net_policy *pol, uint32_t id, glon_net_response *r,
                       char *err, size_t errcap) {
    for (int attempt = 0; attempt < 2; attempt++) {
        r0_s1_hv h;
        r0_s1_hv_begin(&h);
        cell e[12];
        int n = 0;
        e[n++] = r0_s1_hv_word(&h, "net/reply");
        e[n++] = r0_s1_hv_int(&h, (long long)id);
        e[n++] = r0_s1_hv_lit(&h, glon_net_status_word(r->status));
        if (r->status == GLON_NET_OK) {
            static cell he[4 * GLON_NET_MAX_RESP_HEADERS + 1];
            int hn = 0;
            cell mk = r0_s1_hv_word(&h, "mk-string");
            for (unsigned i = 0; i < r->nheaders; i++) {
                he[hn++] = mk;
                he[hn++] = r0_s1_hv_bytes(&h, r->hname[i], r->hname_len[i]);
                he[hn++] = mk;
                he[hn++] = r0_s1_hv_bytes(&h, r->hvalue[i], r->hvalue_len[i]);
            }
            e[n++] = r0_s1_hv_int(&h, r->code);
            e[n++] = mk;
            e[n++] = r0_s1_hv_bytes(&h, (const unsigned char *)r->final_url, strlen(r->final_url));
            e[n++] = r0_s1_hv_word(&h, "reduce");
            e[n++] = r0_s1_hv_block(&h, he, (size_t)hn);
            e[n++] = mk;
            e[n++] = r0_s1_hv_bytes(&h, r->body, r->body_len);
        } else {
            e[n++] = r0_s1_hv_int(&h, 0);
            e[n++] = r0_s1_hv_word(&h, "none");
            e[n++] = r0_s1_hv_word(&h, "none");
            e[n++] = r0_s1_hv_word(&h, "none");
        }
        cell prog = r0_s1_hv_block(&h, e, (size_t)n);
        int kind = r0_s1_hv_failed(&h);
        if (kind) {
            r0_s1_hv_abort(&h);
            if (attempt == 0 && r->status == GLON_NET_OK && kind == R0S1_PARSE_LOADER_EXHAUSTED) {
                /* the response does not fit the loader heap: refuse it */
                r->status = GLON_NET_TOO_LARGE;
                snprintf(r->detail, sizeof r->detail,
                         "a %zu-byte response does not fit this profile's loader heap", r->body_len);
                net_report(pol, "request %u: too-large: %s", id, r->detail);
                continue;
            }
            snprintf(err, errcap, "net/reply could not be built (kind %d)", kind);
            return -1;
        }
        r0_s1_outcome oc;
        r0_s1_session_run_block(prog, &oc);
        r0_s1_hv_end(&h);
        if (oc.status != R0S1_OUT_OK) {
            report_outcome(&oc, "net/reply");
            snprintf(err, errcap, "net/reply callback failed (status %d)", oc.status);
            return -1;
        }
        return 0;
    }
    snprintf(err, errcap, "net/reply could not be built");
    return -1;
}

/* Take the queued request.  Returns 0 none pending, 1 worker started (*w,
 * *id), 2 a failure was delivered at once (validation), -1 a driver error. */
static int net_take(const glon_net_policy *pol, glon_net_worker **w, uint32_t *idp,
                    long long *t0, char *err, size_t errcap) {
    r0_s1_outcome oc;
    (void)net_run_expression("[ net/take-request ]", &oc);
    if (oc.status != R0S1_OUT_OK) { snprintf(err, errcap, "net/take-request failed (status %d)", oc.status); return -1; }
    if (oc.count <= 0 || (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE)) return 0;
    cell v = r0_s1_result(0, oc.count);
    if (oc.count != 1 || r0_tag(v) != T_BLOCK || M[r0_untag(v)] != 7) {
        snprintf(err, errcap, "net/take-request did not return a 7-value block");
        return -1;
    }
    cell p = r0_untag(v) + BLK_DATA;
    if (r0_tag(M[p]) != T_INT || int_val(M[p]) <= 0) { snprintf(err, errcap, "net/take-request id"); return -1; }
    uint32_t id = (uint32_t)int_val(M[p]);
    static glon_net_request q;
    static glon_net_response r;
    glon_net_request_init(&q, pol);
    memset(&r, 0, sizeof r);
    q.id = id;
    size_t len;
    int st = GLON_NET_OK;
    if (net_string(M[p + 1], (unsigned char *)q.url, sizeof q.url, &len) != 0 || strlen(q.url) != len) {
        st = GLON_NET_BAD_URL;
        snprintf(r.detail, sizeof r.detail, "url is not a string of at most %u bytes without NUL", GLON_NET_MAX_URL);
    }
    cell hv = M[p + 2];
    if (st == GLON_NET_OK && hv != R0_NONE) {
        cell hp = r0_tag(hv) == T_BLOCK ? r0_untag(hv) : 0;
        cell hc = hp ? M[hp] : 0;
        if (!hp || hc % 2) {
            st = GLON_NET_BAD_SPEC;
            snprintf(r.detail, sizeof r.detail, "headers must be an alternating name/value block");
        }
        for (cell i = 0; st == GLON_NET_OK && i < hc; i += 2) {
            static unsigned char nb[GLON_NET_MAX_REQ_HEADER + 1], vb[GLON_NET_MAX_REQ_HEADER + 1];
            size_t nl, vl;
            if (net_string(M[hp + BLK_DATA + i], nb, sizeof nb, &nl) != 0 ||
                net_string(M[hp + BLK_DATA + i + 1], vb, sizeof vb, &vl) != 0) {
                st = GLON_NET_BAD_SPEC;
                snprintf(r.detail, sizeof r.detail, "header %ld: name and value must be strings of at most %u bytes",
                         (long)(i / 2), GLON_NET_MAX_REQ_HEADER);
            } else {
                st = glon_net_request_add_header(&q, nb, nl, vb, vl, r.detail, sizeof r.detail);
            }
        }
    }
    if (st == GLON_NET_OK &&
        (net_limit(M[p + 3], &q.timeout_ms, "timeout", r.detail, sizeof r.detail) ||
         net_limit(M[p + 4], &q.connect_timeout_ms, "connect-timeout", r.detail, sizeof r.detail) ||
         net_limit(M[p + 5], &q.max_body, "max-body", r.detail, sizeof r.detail) ||
         net_limit(M[p + 6], &q.redirects, "redirects", r.detail, sizeof r.detail)))
        st = GLON_NET_BAD_SPEC;
    if (st == GLON_NET_OK) st = glon_net_request_check(&q, pol, r.detail, sizeof r.detail);
    /* the grant and URL policy are checked before a thread or socket exists */
    if (st == GLON_NET_OK) st = glon_net_check_url(pol, q.url, r.detail, sizeof r.detail);
    if (st != GLON_NET_OK) {
        glon_net_request_free(&q);
        r.status = st;
        net_report(pol, "request %u: %s: %s", id, glon_net_status_word(st), r.detail);
        int rc = net_deliver(pol, id, &r, err, errcap);
        return rc ? -1 : 2;
    }
    net_report(pol, "request %u: GET %s (timeout %u ms, connect %u ms, max-body %u, redirects %u)",
               id, q.url, q.timeout_ms, q.connect_timeout_ms, q.max_body, q.redirects);
    *t0 = 0;
    {
        struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
        *t0 = (long long)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
    }
    if (glon_net_worker_start(w, pol, &q, err, errcap) != 0) return -1;
    *idp = id;
    return 1;
}

static int net_finish(const glon_net_policy *pol, glon_net_worker *w, uint32_t id,
                      long long t0, char *err, size_t errcap) {
    glon_net_response r;
    glon_net_worker_wait(w, &r);
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    long long ms = (long long)ts.tv_sec * 1000 + ts.tv_nsec / 1000000 - t0;
    if (r.status == GLON_NET_OK)
        net_report(pol, "request %u: ok %ld, %zu body bytes, %u headers, %u redirect(s), %lld ms, %s",
                   id, r.code, r.body_len, r.nheaders, r.redirects_followed, ms, r.final_url);
    else
        net_report(pol, "request %u: %s after %lld ms: %s", id, glon_net_status_word(r.status), ms, r.detail);
    int rc = net_deliver(pol, id, &r, err, errcap);
    glon_net_response_free(&r);
    return rc;
}

/* Drain the network queue (and the file queue alongside it) until neither has
 * a request.  Callbacks may queue further requests of either kind. */
static int drain_net(const glon_net_policy *pol, void *io_user, int *progress_done,
                     int io_report, int io_gc, int io_cancel) {
    char err[512];
    int idle = 0;
    (void)io_user; (void)progress_done; (void)io_report; (void)io_gc; (void)io_cancel;
    for (;;) {
        glon_net_worker *w = NULL;
        uint32_t id = 0;
        long long t0 = 0;
        int r = net_take(pol, &w, &id, &t0, err, sizeof err);
        if (r < 0) { fprintf(stderr, "glon: net: %s\n", err); return -1; }
        if (r == 0 && idle) return 0;
        idle = (r == 0);
        if (r == 2) continue;
#ifdef GLON_MODULE_FILE
        {
            if (drain_io((glon_io_cli *)io_user, NULL, progress_done, io_report, io_gc, io_cancel) != 0) {
                if (w) { glon_net_response rr; glon_net_worker_wait(w, &rr); glon_net_response_free(&rr); }
                return -1;
            }
        }
#endif
        if (r == 1 && net_finish(pol, w, id, t0, err, sizeof err) != 0) {
            fprintf(stderr, "glon: net: %s\n", err);
            return -1;
        }
    }
}
#endif /* GLON_MODULE_NET */

/* ---- ACCT-R R1: sec and sqlite host drivers ------------------------------ */
/* Ported from Glon Worlds W5.10 (development/glon-worlds-w5.10 f9a4bb10,
 * glon.c) without change to the protocol: each library queues requests, the
 * CLI takes them with [ sec/take-request ] / [ sqlite/take-request ], runs
 * them (glon_sec.c over OpenSSL, glon_sqlite.c over the system SQLite) and
 * delivers [ sec/reply ... ] / [ sqlite/reply ... ] until both queues are
 * empty.  Replies use the host value builder with --host-bridge native and
 * Glon source otherwise (the source form cannot carry a value of 512 bytes
 * or more: the parser's block limit). */
#if (defined(GLON_MODULE_SQLITE) || defined(GLON_MODULE_SEC) || defined(GLON_MODULE_TCP) || defined(GLON_MODULE_FIREBIRD)) && !defined(GLON_MODULE_FILE)
/* builds without the file module have no shared runner */
static int run_expression(const char *src, r0_s1_outcome *oc) {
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
#endif

#if defined(GLON_MODULE_SQLITE) || defined(GLON_MODULE_SEC) || defined(GLON_MODULE_TCP) || defined(GLON_MODULE_FIREBIRD)
/* ACCT-R R2: with --http-bridge a sec/SQLite callback that raises an uncaught
 * SIN! fails only its own request: it is reported and the drain goes on
 * (sqlite/reply and sec/reply finish their bookkeeping before the callback
 * runs).  Any other failed outcome, and every failure without the bridge,
 * still stops the CLI. */
static int contain_callback_sin;
static int callback_contained;
static int callback_outcome(const r0_s1_outcome *oc, const char *what,
                            char *err, size_t errcap) {
    if (oc->status == R0S1_OUT_OK) return 0;
    report_outcome(oc, what);
    if (contain_callback_sin && oc->status == R0S1_OUT_UNCAUGHT_SIN) {
        fprintf(stderr, "glon: %s: callback error contained; the server continues\n", what);
        callback_contained = 1;
        return 0;
    }
    snprintf(err, errcap, "%s callback failed (status %d)", what, oc->status);
    return -1;
}

/* Run a natively built reply program exactly where run_expression would run
 * the equivalent parsed source, then restore the loader frontier. */
static int run_hv_program(r0_s1_hv *h, cell prog, const char *what,
                          char *err, size_t errcap) {
    int kind = r0_s1_hv_failed(h);
    if (kind) {
        r0_s1_hv_abort(h);
        snprintf(err, errcap, "%s: host value build failed (kind %d)", what, kind);
        return -1;
    }
    r0_s1_outcome oc;
    (void)r0_s1_session_run_block(prog, &oc);
    r0_s1_hv_end(h);
    return callback_outcome(&oc, what, err, errcap);
}
#endif

#ifdef GLON_MODULE_SQLITE
/* ---- optional SQLite host driver ---------------------------------------- */

#define SQLITE_REPLY_SRC_CAP 65536

static int sqlite_append_bytes_expr(char *src, size_t cap, int *used,
                                    const unsigned char *bytes, size_t len) {
    int n = *used;
    if (n < 0 || (size_t)n >= cap) return -1;
    n += snprintf(src + n, cap - (size_t)n, "mk-string [");
    if (n < 0 || (size_t)n >= cap) return -1;
    for (size_t i = 0; i < len; i++) {
        n += snprintf(src + n, cap - (size_t)n, " %u", (unsigned)bytes[i]);
        if (n < 0 || (size_t)n >= cap) return -1;
    }
    n += snprintf(src + n, cap - (size_t)n, " ]");
    if (n < 0 || (size_t)n >= cap) return -1;
    *used = n;
    return 0;
}

static int sqlite_append_row_expr(char *src, size_t cap, int *used,
                                  const unsigned char *row, size_t len) {
    if (len < 1) return -1;
    unsigned ncols = row[0];
    size_t pos = 1;
    int n = *used;
    n += snprintf(src + n, cap - (size_t)n, "reduce [");
    if (n < 0 || (size_t)n >= cap) return -1;
    for (unsigned col = 0; col < ncols; col++) {
        if (pos >= len) return -1;
        unsigned type = row[pos++];
        n += snprintf(src + n, cap - (size_t)n, " ");
        if (type == 0) {
            n += snprintf(src + n, cap - (size_t)n, "none");
        } else if (type == 1) {
            if (pos + 8 > len) return -1;
            uint64_t u = 0;
            for (int i = 0; i < 8; i++) u = (u << 8) | row[pos + (size_t)i];
            pos += 8;
            long long v = (long long)u;
            /* Glon native integers are about +-2^59 (WASM is smaller).  Keep
             * SQLite's full int64 range representable without feeding an
             * out-of-range source literal to the parser. */
            if (v > 576460752303423487LL || v < -576460752303423488LL) {
                char dec[32];
                int dn = snprintf(dec, sizeof dec, "%lld", v);
                if (dn < 0 || (size_t)dn >= sizeof dec) return -1;
                n += snprintf(src + n, cap - (size_t)n, "reduce [ 'big-int ");
                if (n < 0 || (size_t)n >= cap) return -1;
                if (sqlite_append_bytes_expr(src, cap, &n,
                                              (const unsigned char *)dec,
                                              (size_t)dn) != 0) return -1;
                n += snprintf(src + n, cap - (size_t)n, " ]");
                if (n < 0 || (size_t)n >= cap) return -1;
            } else {
                n += snprintf(src + n, cap - (size_t)n, "%lld", v);
            }
        } else if (type == 2 || type == 3 || type == 4) {
            if (pos + 4 > len) return -1;
            uint32_t blen = ((uint32_t)row[pos] << 24) |
                            ((uint32_t)row[pos + 1] << 16) |
                            ((uint32_t)row[pos + 2] << 8) |
                            (uint32_t)row[pos + 3];
            pos += 4;
            if (blen > len - pos) return -1;
            if (type == 2) {
                if (sqlite_append_bytes_expr(src, cap, &n, row + pos, blen) != 0)
                    return -1;
            } else {
                n += snprintf(src + n, cap - (size_t)n, "reduce [ '%s ",
                              type == 3 ? "blob" : "real");
                if (n < 0 || (size_t)n >= cap) return -1;
                if (sqlite_append_bytes_expr(src, cap, &n, row + pos, blen) != 0)
                    return -1;
                n += snprintf(src + n, cap - (size_t)n, " ]");
            }
            pos += blen;
        } else {
            return -1;
        }
        if (n < 0 || (size_t)n >= cap) return -1;
    }
    n += snprintf(src + n, cap - (size_t)n, " ]");
    if (n < 0 || (size_t)n >= cap) return -1;
    *used = n;
    return 0;
}

static int take_sqlite_request(glon_sqlite_request *req, uint32_t *id,
                               int *pending, char *err, size_t errcap) {
    static const char expr[] = "[ sqlite/take-request ]";
    r0_s1_outcome oc;
    (void)run_expression(expr, &oc);
    *pending = 0;
    if (oc.status != R0S1_OUT_OK) {
        snprintf(err, errcap, "sqlite/take-request failed (status %d)", oc.status);
        return -1;
    }
    if (oc.count <= 0 ||
        (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE))
        return 0;
    if (oc.count != 1 || r0_tag(r0_s1_result(0, oc.count)) != T_BLOCK) {
        snprintf(err, errcap, "sqlite/take-request did not return a BLOCK or NONE");
        return -1;
    }
    cell p = r0_untag(r0_s1_result(0, oc.count));
    if (M[p] != 3) {
        snprintf(err, errcap, "sqlite/take-request block shape");
        return -1;
    }
    cell idv = M[p + BLK_DATA];
    cell opv = M[p + BLK_DATA + 1];
    cell fields = M[p + BLK_DATA + 2];
    if (r0_tag(idv) != T_INT || r0_tag(opv) != T_INT ||
        r0_tag(fields) != T_BLOCK) {
        snprintf(err, errcap, "sqlite/take-request field types");
        return -1;
    }
    uint32_t rid = (uint32_t)int_val(idv);
    unsigned op = (unsigned)int_val(opv);
    if (rid == 0 || op < GLON_SQLITE_OP_OPEN || op > GLON_SQLITE_OP_CLOSE) {
        snprintf(err, errcap, "sqlite/take-request id/op");
        return -1;
    }
    cell fp = r0_untag(fields);
    cell nf = M[fp];
    if (nf < 0 || nf > GLON_SQLITE_MAX_FIELDS) {
        snprintf(err, errcap, "sqlite/take-request too many fields");
        return -1;
    }
    memset(req, 0, sizeof *req);
    req->op = op;
    req->nfields = (unsigned)nf;
    for (cell i = 0; i < nf; i++) {
        cell sv = M[fp + BLK_DATA + i];
        if (r0_tag(sv) != T_STRING) {
            snprintf(err, errcap, "sqlite field is not a STRING!");
            return -1;
        }
        cell sp = r0_untag(sv);
        cell sl = M[sp];
        if (sl < 0 || (size_t)sl > GLON_SQLITE_FIELD_CAP) {
            snprintf(err, errcap, "sqlite field is too large");
            return -1;
        }
        req->field_len[i] = (size_t)sl;
        for (cell j = 0; j < sl; j++)
            req->fields[i][j] = (unsigned char)M[sp + 1 + j];
    }
    *id = rid;
    *pending = 1;
    return 0;
}

/* GLON-HOST-1: the native form of sqlite_append_row_expr.  A row is
 * [ncols][type][payload]...; each column becomes, in the row's reduce block:
 *   0 null  : none
 *   1 int64 : the integer, or reduce [ 'big-int mk-string <decimal> ] when it
 *             is outside the native range (as the source form does)
 *   2 text  : mk-string <bytes>
 *   3 blob  : reduce [ 'blob mk-string <bytes> ]
 *   4 real  : reduce [ 'real mk-string <bytes> ]
 * Values of any length up to GLON_SQLITE_MAX_ROW are delivered (the source
 * form fails at 512 bytes: the reader's block limit). */
static cell sqlite_tagged_native(r0_s1_hv *h, const char *tag,
                                 const unsigned char *bytes, size_t n) {
    cell t[3];
    t[0] = r0_s1_hv_lit(h, tag);
    t[1] = r0_s1_hv_word(h, "mk-string");
    t[2] = r0_s1_hv_bytes(h, bytes, n);
    return r0_s1_hv_block(h, t, 3);
}

static int sqlite_row_native(r0_s1_hv *h, const unsigned char *row, size_t len,
                             cell *out_word, cell *out_block) {
    if (len < 1) return -1;
    unsigned ncols = row[0];
    if (ncols > GLON_SQLITE_MAX_COLUMNS) return -1;
    cell cols[2 * GLON_SQLITE_MAX_COLUMNS];
    size_t n = 0, pos = 1;
    for (unsigned col = 0; col < ncols; col++) {
        if (pos >= len) return -1;
        unsigned type = row[pos++];
        if (type == 0) {
            cols[n++] = R0_NONE;
        } else if (type == 1) {
            if (pos + 8 > len) return -1;
            uint64_t u = 0;
            for (int i = 0; i < 8; i++) u = (u << 8) | row[pos + (size_t)i];
            pos += 8;
            long long v = (long long)u;
            if (v > 576460752303423487LL || v < -576460752303423488LL) {
                char dec[32];
                int dn = snprintf(dec, sizeof dec, "%lld", v);
                if (dn < 0 || (size_t)dn >= sizeof dec) return -1;
                cols[n++] = r0_s1_hv_word(h, "reduce");
                cols[n++] = sqlite_tagged_native(h, "big-int",
                                                 (const unsigned char *)dec, (size_t)dn);
            } else {
                cols[n++] = r0_s1_hv_int(h, v);
            }
        } else if (type == 2 || type == 3 || type == 4) {
            if (pos + 4 > len) return -1;
            uint32_t blen = ((uint32_t)row[pos] << 24) | ((uint32_t)row[pos + 1] << 16) |
                            ((uint32_t)row[pos + 2] << 8) | (uint32_t)row[pos + 3];
            pos += 4;
            if (blen > len - pos) return -1;
            if (type == 2) {
                cols[n++] = r0_s1_hv_word(h, "mk-string");
                cols[n++] = r0_s1_hv_bytes(h, row + pos, blen);
            } else {
                cols[n++] = r0_s1_hv_word(h, "reduce");
                cols[n++] = sqlite_tagged_native(h, type == 3 ? "blob" : "real",
                                                 row + pos, blen);
            }
            pos += blen;
        } else {
            return -1;
        }
    }
    *out_word = r0_s1_hv_word(h, "reduce");
    *out_block = r0_s1_hv_block(h, cols, n);
    return 0;
}

static int run_sqlite_reply_native(uint32_t id, const glon_sqlite_result *result,
                                   char *err, size_t errcap) {
    r0_s1_hv h;
    r0_s1_hv_begin(&h);
    cell e[7];
    size_t n = 0;
    e[n++] = r0_s1_hv_word(&h, "sqlite/reply");
    e[n++] = r0_s1_hv_int(&h, (long long)id);
    e[n++] = r0_s1_hv_lit(&h, glon_sqlite_status_word(result->status));
    if (result->status == GLON_SQLITE_ROW) {
        if (sqlite_row_native(&h, result->data, result->len, &e[n], &e[n + 1]) != 0) {
            r0_s1_hv_abort(&h);
            snprintf(err, errcap, "malformed sqlite row");
            return -1;
        }
        n += 2;
    } else {
        const unsigned char *b = NULL;
        size_t bl = 0;
        if (result->status == GLON_SQLITE_OK) { b = result->data; bl = result->len; }
        else if (result->status != GLON_SQLITE_DONE) {
            b = (const unsigned char *)result->error; bl = strlen(result->error);
        }
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, b, bl);
    }
    e[n++] = r0_s1_hv_word(&h, "mk-string");
    e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    cell prog = r0_s1_hv_block(&h, e, n);
    return run_hv_program(&h, prog, "sqlite/reply", err, errcap);
}

static int run_sqlite_reply(uint32_t id, int op,
                            const glon_sqlite_result *result,
                            char *err, size_t errcap) {
    if (host_bridge_native) {
        (void)op;
        return run_sqlite_reply_native(id, result, err, errcap);
    }
    char src[SQLITE_REPLY_SRC_CAP];
    const char *word = glon_sqlite_status_word(result->status);
    int n = snprintf(src, sizeof src, "[ sqlite/reply %u '%s ", id, word);
    if (n < 0 || (size_t)n >= sizeof src) return -1;
    if (result->status == GLON_SQLITE_ROW) {
        if (sqlite_append_row_expr(src, sizeof src, &n, result->data, result->len) != 0)
            return -1;
    } else if (result->status == GLON_SQLITE_OK) {
        if (sqlite_append_bytes_expr(src, sizeof src, &n, result->data, result->len) != 0)
            return -1;
    } else if (result->status == GLON_SQLITE_DONE) {
        if (sqlite_append_bytes_expr(src, sizeof src, &n, NULL, 0) != 0) return -1;
    } else {
        if (sqlite_append_bytes_expr(src, sizeof src, &n,
                                     (const unsigned char *)result->error,
                                     strlen(result->error)) != 0) return -1;
    }
    n += snprintf(src + n, sizeof src - (size_t)n, " mk-string [ ] ]");
    if (n < 0 || (size_t)n >= sizeof src) return -1;
    (void)op;
    r0_s1_outcome oc;
    (void)run_expression(src, &oc);
    return callback_outcome(&oc, "sqlite/reply", err, errcap);
}

static int drain_sqlite(glon_sqlite_service *svc, char *err, size_t errcap) {
    int processed = 0;
    for (;;) {
        glon_sqlite_request req;
        glon_sqlite_result result;
        uint32_t id = 0;
        int pending = 0;
        if (take_sqlite_request(&req, &id, &pending, err, errcap) != 0)
            return -1;
        if (!pending)
            return processed;
        (void)glon_sqlite_execute(svc, &req, &result, err, errcap);
        if (run_sqlite_reply(id, req.op, &result, err, errcap) != 0)
            return -1;
        processed = 1;
    }
}
#endif /* GLON_MODULE_SQLITE */

#ifdef GLON_MODULE_SEC
/* ---- optional security host driver -------------------------------------- */

#define SEC_REPLY_SRC_CAP 16384

static int append_bytes_expr(char *src, size_t cap, int *used,
                             const unsigned char *bytes, size_t len) {
    int n = *used;
    if (n < 0 || (size_t)n >= cap) return -1;
    n += snprintf(src + n, cap - (size_t)n, "mk-string [");
    if (n < 0 || (size_t)n >= cap) return -1;
    for (size_t i = 0; i < len; i++) {
        n += snprintf(src + n, cap - (size_t)n, " %u", (unsigned)bytes[i]);
        if (n < 0 || (size_t)n >= cap) return -1;
    }
    n += snprintf(src + n, cap - (size_t)n, " ]");
    if (n < 0 || (size_t)n >= cap) return -1;
    *used = n;
    return 0;
}

static int take_sec_request(glon_sec_request *req, uint32_t *id, int *pending,
                            char *err, size_t errcap) {
    static const char expr[] = "[ sec/take-request ]";
    r0_s1_outcome oc;
    (void)run_expression(expr, &oc);
    *pending = 0;
    if (oc.status != R0S1_OUT_OK) {
        snprintf(err, errcap, "sec/take-request failed (status %d)", oc.status);
        return -1;
    }
    if (oc.count <= 0 ||
        (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE))
        return 0;
    if (oc.count != 1 || r0_tag(r0_s1_result(0, oc.count)) != T_BLOCK) {
        snprintf(err, errcap, "sec/take-request did not return a BLOCK or NONE");
        return -1;
    }
    cell p = r0_untag(r0_s1_result(0, oc.count));
    if (M[p] != 3) {
        snprintf(err, errcap, "sec/take-request block shape");
        return -1;
    }
    cell idv = M[p + BLK_DATA];
    cell opv = M[p + BLK_DATA + 1];
    cell fields = M[p + BLK_DATA + 2];
    if (r0_tag(idv) != T_INT || r0_tag(opv) != T_INT ||
        r0_tag(fields) != T_BLOCK) {
        snprintf(err, errcap, "sec/take-request field types");
        return -1;
    }
    uint32_t rid = (uint32_t)int_val(idv);
    unsigned op = (unsigned)int_val(opv);
    if (rid == 0 || op < GLON_SEC_OP_RANDOM || op > GLON_SEC_OP_TIME) {
        snprintf(err, errcap, "sec/take-request id/op");
        return -1;
    }
    cell fp = r0_untag(fields);
    cell nf = M[fp];
    if (nf < 0 || nf > GLON_SEC_MAX_FIELDS) {
        snprintf(err, errcap, "sec/take-request too many fields");
        return -1;
    }
    memset(req, 0, sizeof *req);
    req->op = op;
    req->nfields = (unsigned)nf;
    for (cell i = 0; i < nf; i++) {
        cell sv = M[fp + BLK_DATA + i];
        if (r0_tag(sv) != T_STRING) {
            snprintf(err, errcap, "sec field is not a STRING!");
            return -1;
        }
        cell sp = r0_untag(sv);
        cell sl = M[sp];
        if (sl < 0 || (size_t)sl > GLON_SEC_FIELD_CAP) {
            snprintf(err, errcap, "sec field is too large");
            return -1;
        }
        req->field_len[i] = (size_t)sl;
        for (cell j = 0; j < sl; j++)
            req->fields[i][j] = (unsigned char)M[sp + 1 + j];
    }
    *id = rid;
    *pending = 1;
    return 0;
}

/* GLON-HOST-1B: the native form of run_sec_reply's source:
 *   [ sec/reply id 'ok|'error mk-string <v1 bytes> mk-string <v2 bytes> ] */
static int run_sec_reply_native(uint32_t id, int ok,
                                const unsigned char *v1, size_t v1len,
                                const unsigned char *v2, size_t v2len,
                                char *err, size_t errcap) {
    r0_s1_hv h;
    r0_s1_hv_begin(&h);
    cell e[] = {
        r0_s1_hv_word(&h, "sec/reply"), r0_s1_hv_int(&h, (long long)id),
        r0_s1_hv_lit(&h, ok ? "ok" : "error"),
        r0_s1_hv_word(&h, "mk-string"), r0_s1_hv_bytes(&h, v1, v1len),
        r0_s1_hv_word(&h, "mk-string"), r0_s1_hv_bytes(&h, v2, v2len) };
    cell prog = r0_s1_hv_block(&h, e, sizeof e / sizeof e[0]);
    return run_hv_program(&h, prog, "sec/reply", err, errcap);
}

static int run_sec_reply(uint32_t id, int ok,
                         const unsigned char *v1, size_t v1len,
                         const unsigned char *v2, size_t v2len,
                         char *err, size_t errcap) {
    if (host_bridge_native)
        return run_sec_reply_native(id, ok, v1, v1len, v2, v2len, err, errcap);
    char src[SEC_REPLY_SRC_CAP];
    int n = snprintf(src, sizeof src, "[ sec/reply %u '%s ",
                     id, ok ? "ok" : "error");
    if (n < 0 || (size_t)n >= sizeof src) {
        snprintf(err, errcap, "sec reply source too large");
        return -1;
    }
    if (append_bytes_expr(src, sizeof src, &n, v1, v1len) != 0 ||
        (n += snprintf(src + n, sizeof src - (size_t)n, " "), n < 0) ||
        append_bytes_expr(src, sizeof src, &n, v2, v2len) != 0) {
        snprintf(err, errcap, "sec reply source too large");
        return -1;
    }
    n += snprintf(src + n, sizeof src - (size_t)n, " ]");
    if (n < 0 || (size_t)n >= sizeof src) {
        snprintf(err, errcap, "sec reply source too large");
        return -1;
    }
    r0_s1_outcome oc;
    (void)run_expression(src, &oc);
    return callback_outcome(&oc, "sec/reply", err, errcap);
}

/* Returns -1 on an error, 0 when no request was pending, and 1 after at least
 * one request/reply turn was completed.  The caller may loop until 0. */
static int drain_sec(char *err, size_t errcap) {
    int processed = 0;
    for (;;) {
        glon_sec_request req;
        uint32_t id = 0;
        int pending = 0;
        if (take_sec_request(&req, &id, &pending, err, errcap) != 0)
            return -1;
        if (!pending)
            return processed;
        unsigned char out1[GLON_SEC_OUT_CAP];
        unsigned char out2[GLON_SEC_OUT_CAP];
        size_t out1_len = 0, out2_len = 0;
        char op_err[128] = {0};
        int ok = glon_sec_execute(&req, out1, &out1_len, out2, &out2_len,
                                  op_err, sizeof op_err) == 0;
        OPENSSL_cleanse(&req, sizeof req);
        int rr = ok
            ? run_sec_reply(id, 1, out1, out1_len, out2, out2_len, err, errcap)
            : run_sec_reply(id, 0, (const unsigned char *)op_err,
                            strlen(op_err), NULL, 0, err, errcap);
        OPENSSL_cleanse(out1, sizeof out1);
        OPENSSL_cleanse(out2, sizeof out2);
        if (rr != 0)
            return -1;
        processed = 1;
    }
}

#endif /* GLON_MODULE_SEC */

#ifdef GLON_MODULE_TCP
/* ---- optional TCP transport host driver --------------------------------- */

#define TCP_MAX_FIELDS 7
#define TCP_REPLY_SRC_CAP 8192

static int tcp_cell_len(cell v, size_t *n, char *err, size_t errcap, const char *what) {
    if (r0_tag(v) != T_STRING) {
        snprintf(err, errcap, "tcp %s is not a STRING!", what);
        return -1;
    }
    cell sp = r0_untag(v);
    cell sl = M[sp];
    if (sl < 0) {
        snprintf(err, errcap, "tcp %s length", what);
        return -1;
    }
    *n = (size_t)sl;
    return 0;
}

static int tcp_cell_copy(cell v, unsigned char *dst, size_t cap, size_t *out,
                         char *err, size_t errcap, const char *what) {
    size_t n = 0;
    if (tcp_cell_len(v, &n, err, errcap, what) != 0) return -1;
    if (n > cap) {
        snprintf(err, errcap, "tcp %s too large", what);
        return -1;
    }
    cell sp = r0_untag(v);
    for (size_t i = 0; i < n; i++) dst[i] = (unsigned char)M[sp + 1 + i];
    *out = n;
    return 0;
}

static int tcp_cell_u32(cell v, unsigned *out, char *err, size_t errcap,
                        const char *what) {
    size_t n = 0;
    if (tcp_cell_len(v, &n, err, errcap, what) != 0) return -1;
    if (n == 0 || n > 10) {
        snprintf(err, errcap, "tcp %s integer", what);
        return -1;
    }
    cell sp = r0_untag(v);
    unsigned long vv = 0;
    for (size_t i = 0; i < n; i++) {
        unsigned c = (unsigned)M[sp + 1 + i];
        if (c < '0' || c > '9') {
            snprintf(err, errcap, "tcp %s integer", what);
            return -1;
        }
        vv = vv * 10u + (c - '0');
        if (vv > 0xfffffffful) {
            snprintf(err, errcap, "tcp %s integer", what);
            return -1;
        }
    }
    *out = (unsigned)vv;
    return 0;
}

static int tcp_copy_handle(glon_tcp_request *req, cell v, char *err, size_t errcap) {
    size_t n = 0;
    if (tcp_cell_copy(v, req->handle, 16, &n, err, errcap, "handle") != 0) return -1;
    if (n != 16) {
        snprintf(err, errcap, "tcp handle must be 16 hex bytes");
        return -1;
    }
    return 0;
}

static int take_tcp_request(glon_tcp_request *req, unsigned *id,
                            int *pending, char *err, size_t errcap) {
    static const char expr[] = "[ tcp/take-request ]";
    r0_s1_outcome oc;
    (void)run_expression(expr, &oc);
    *pending = 0;
    if (oc.status != R0S1_OUT_OK) {
        snprintf(err, errcap, "tcp/take-request failed (status %d)", oc.status);
        return -1;
    }
    if (oc.count <= 0 ||
        (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE))
        return 0;
    if (oc.count != 1 || r0_tag(r0_s1_result(0, oc.count)) != T_BLOCK) {
        snprintf(err, errcap, "tcp/take-request did not return a BLOCK or NONE");
        return -1;
    }
    cell p = r0_untag(r0_s1_result(0, oc.count));
    if (M[p] != 3) {
        snprintf(err, errcap, "tcp/take-request block shape");
        return -1;
    }
    cell idv = M[p + BLK_DATA];
    cell opv = M[p + BLK_DATA + 1];
    cell fields = M[p + BLK_DATA + 2];
    if (r0_tag(idv) != T_INT || r0_tag(opv) != T_INT || r0_tag(fields) != T_BLOCK) {
        snprintf(err, errcap, "tcp/take-request field types");
        return -1;
    }
    uint32_t rid = (uint32_t)int_val(idv);
    unsigned op = (unsigned)int_val(opv);
    if (rid == 0 || op < GLON_TCP_OP_OPEN || op > GLON_TCP_OP_SET_TIMEOUT) {
        snprintf(err, errcap, "tcp/take-request id/op");
        return -1;
    }
    cell fp = r0_untag(fields);
    cell nf = M[fp];
    if (nf < 0 || nf > TCP_MAX_FIELDS) {
        snprintf(err, errcap, "tcp/take-request too many fields");
        return -1;
    }
    memset(req, 0, sizeof *req);
    req->op = op;
    req->id = rid;
    unsigned v = 0;
    switch (op) {
    case GLON_TCP_OP_OPEN: {
        if (nf != 7) { snprintf(err, errcap, "tcp/open field count"); return -1; }
        size_t hn = 0;
        if (tcp_cell_copy(M[fp + BLK_DATA], (unsigned char *)req->host,
                          GLON_TCP_HOST_CAP, &hn, err, errcap, "host") != 0)
            return -1;
        if (hn == 0) { snprintf(err, errcap, "tcp/open host"); return -1; }
        for (size_t i = 0; i < hn; i++)
            if (req->host[i] == 0) { snprintf(err, errcap, "tcp/open host"); return -1; }
        req->host[hn] = 0;
        if (tcp_cell_u32(M[fp + BLK_DATA + 1], &v, err, errcap, "port") ||
            v == 0 || v > 65535) {
            snprintf(err, errcap, "tcp/open port"); return -1;
        }
        req->port = v;
        if (tcp_cell_u32(M[fp + BLK_DATA + 2], &v, err, errcap, "timeout") ||
            v > GLON_TCP_TIMEOUT_MAX) {
            snprintf(err, errcap, "tcp/open timeout"); return -1;
        }
        req->timeout_ms = v;
        if (tcp_cell_u32(M[fp + BLK_DATA + 3], &v, err, errcap, "connect-timeout") ||
            v > GLON_TCP_TIMEOUT_MAX) {
            snprintf(err, errcap, "tcp/open connect-timeout"); return -1;
        }
        req->connect_timeout_ms = v;
        if (tcp_cell_u32(M[fp + BLK_DATA + 4], &v, err, errcap, "max-read") || v == 0) {
            snprintf(err, errcap, "tcp/open max-read"); return -1;
        }
        req->max_read = v;
        if (tcp_cell_u32(M[fp + BLK_DATA + 5], &v, err, errcap, "nodelay") || v > 1) {
            snprintf(err, errcap, "tcp/open nodelay"); return -1;
        }
        req->nodelay = (int)v;
        if (tcp_cell_u32(M[fp + BLK_DATA + 6], &v, err, errcap, "keepalive") || v > 1) {
            snprintf(err, errcap, "tcp/open keepalive"); return -1;
        }
        req->keepalive = (int)v;
        break;
    }
    case GLON_TCP_OP_READ:
        if (nf != 2) { snprintf(err, errcap, "tcp/read field count"); return -1; }
        if (tcp_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        if (tcp_cell_u32(M[fp + BLK_DATA + 1], &v, err, errcap, "max") || v == 0) {
            snprintf(err, errcap, "tcp/read max"); return -1;
        }
        req->max_read = v;
        break;
    case GLON_TCP_OP_WRITE: {
        if (nf != 2) { snprintf(err, errcap, "tcp/write field count"); return -1; }
        if (tcp_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        size_t bn = 0;
        if (tcp_cell_copy(M[fp + BLK_DATA + 1], req->payload, GLON_TCP_MAX_WRITE,
                          &bn, err, errcap, "write payload") != 0)
            return -1;
        req->bytes = req->payload;
        req->bytes_len = bn;
        break;
    }
    case GLON_TCP_OP_CLOSE:
    case GLON_TCP_OP_CANCEL:
    case GLON_TCP_OP_STATE:
        if (nf != 1) { snprintf(err, errcap, "tcp handle field count"); return -1; }
        if (tcp_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        break;
    case GLON_TCP_OP_SET_TIMEOUT:
        if (nf != 2) { snprintf(err, errcap, "tcp/set-timeout field count"); return -1; }
        if (tcp_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        if (tcp_cell_u32(M[fp + BLK_DATA + 1], &v, err, errcap, "ms") ||
            v > GLON_TCP_TIMEOUT_MAX) {
            snprintf(err, errcap, "tcp/set-timeout ms"); return -1;
        }
        req->timeout_ms = v;
        break;
    default:
        snprintf(err, errcap, "tcp unknown op");
        return -1;
    }
    *id = rid;
    *pending = 1;
    return 0;
}

static int tcp_append_bytes_expr(char *src, size_t cap, int *used,
                                 const unsigned char *bytes, size_t len) {
    int n = *used;
    if (n < 0 || (size_t)n >= cap) return -1;
    n += snprintf(src + n, cap - (size_t)n, "mk-string [");
    if (n < 0 || (size_t)n >= cap) return -1;
    for (size_t i = 0; i < len; i++) {
        n += snprintf(src + n, cap - (size_t)n, " %u", (unsigned)bytes[i]);
        if (n < 0 || (size_t)n >= cap) return -1;
    }
    n += snprintf(src + n, cap - (size_t)n, " ]");
    if (n < 0 || (size_t)n >= cap) return -1;
    *used = n;
    return 0;
}

#ifdef R0S1_HOST_VALUES
static int run_tcp_reply_native(unsigned id, int op, const glon_tcp_result *r,
                                char *err, size_t errcap) {
    r0_s1_hv h;
    r0_s1_hv_begin(&h);
    cell e[7];
    size_t n = 0;
    e[n++] = r0_s1_hv_word(&h, "tcp/reply");
    e[n++] = r0_s1_hv_int(&h, (long long)id);
    e[n++] = r0_s1_hv_lit(&h, glon_tcp_status_word(r->status));
    if (r->status == GLON_TCP_OK && op == GLON_TCP_OP_OPEN) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, r->handle, 16);
        e[n++] = r0_s1_hv_lit(&h, "open");
    } else if (r->status == GLON_TCP_OK && op == GLON_TCP_OP_READ) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, r->data, r->len);
        e[n++] = r0_s1_hv_lit(&h, r->state[0] ? r->state : "open");
    } else if (r->status == GLON_TCP_OK && op == GLON_TCP_OP_WRITE) {
        e[n++] = r0_s1_hv_int(&h, (long long)r->count);
        e[n++] = r0_s1_hv_lit(&h, r->state[0] ? r->state : "open");
    } else if (r->status == GLON_TCP_OK && op == GLON_TCP_OP_STATE) {
        e[n++] = r0_s1_hv_lit(&h, r->state[0] ? r->state : "closed");
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    } else if (r->status == GLON_TCP_OK) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    } else {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, (const unsigned char *)r->error, strlen(r->error));
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    }
    cell prog = r0_s1_hv_block(&h, e, n);
    return run_hv_program(&h, prog, "tcp/reply", err, errcap);
}
#endif

static int run_tcp_reply(unsigned id, int op, const glon_tcp_result *r,
                         char *err, size_t errcap) {
#ifdef R0S1_HOST_VALUES
    /* TCP is binary-safe by default: never route arbitrary payloads through
     * the source parser's block limit. */
    return run_tcp_reply_native(id, op, r, err, errcap);
#endif
    char src[TCP_REPLY_SRC_CAP];
    int n = snprintf(src, sizeof src, "[ tcp/reply %u '%s ",
                     id, glon_tcp_status_word(r->status));
    if (n < 0 || (size_t)n >= sizeof src) return -1;
    if (r->status != GLON_TCP_OK) {
        if (r->len > 480 || strlen(r->error) > 480) return -1;
        if (tcp_append_bytes_expr(src, sizeof src, &n, (const unsigned char *)r->error,
                                  strlen(r->error)) != 0) return -1;
        n += snprintf(src + n, sizeof src - (size_t)n, " mk-string [ ]");
    } else if (op == GLON_TCP_OP_OPEN) {
        if (tcp_append_bytes_expr(src, sizeof src, &n, r->handle, 16) != 0) return -1;
        n += snprintf(src + n, sizeof src - (size_t)n, " 'open");
    } else if (op == GLON_TCP_OP_READ) {
        if (r->len > 480) {
            snprintf(err, errcap, "tcp read over 480 bytes needs --host-bridge native");
            return -1;
        }
        if (tcp_append_bytes_expr(src, sizeof src, &n, r->data, r->len) != 0) return -1;
        n += snprintf(src + n, sizeof src - (size_t)n, " '%s", r->state[0] ? r->state : "open");
    } else if (op == GLON_TCP_OP_WRITE) {
        n += snprintf(src + n, sizeof src - (size_t)n, " %zu '%s",
                      r->count, r->state[0] ? r->state : "open");
    } else if (op == GLON_TCP_OP_STATE) {
        n += snprintf(src + n, sizeof src - (size_t)n, " '%s mk-string [ ]",
                      r->state[0] ? r->state : "closed");
    } else {
        n += snprintf(src + n, sizeof src - (size_t)n, " mk-string [ ] mk-string [ ]");
    }
    if (n < 0 || (size_t)n >= sizeof src) return -1;
    n += snprintf(src + n, sizeof src - (size_t)n, " ]");
    if (n < 0 || (size_t)n >= sizeof src) return -1;
    r0_s1_outcome oc;
    (void)run_expression(src, &oc);
    return callback_outcome(&oc, "tcp/reply", err, errcap);
}

static int tcp_reply_result(glon_tcp_service *svc, glon_tcp_result *r,
                            char *err, size_t errcap) {
    callback_contained = 0;
    int rr = run_tcp_reply(r->id, r->op, r, err, errcap);
    if (callback_contained && r->handle[0])
        (void)glon_tcp_close_handle(svc, r->handle);
    return rr;
}

/* One operation at a time.  The Glon module queues requests; a callback may
 * queue the next one, which this loop picks up after replying. */
static int drain_tcp(glon_tcp_service *svc, int report, char *err, size_t errcap) {
    int processed = 0;
    glon_tcp_sweep_idle(svc);
    for (;;) {
        int submitted = 0;
        glon_tcp_result r;
        /* Submit every request the callbacks have queued.  This is what lets a
         * cancel/close overtake a pending read on the same connection and lets
         * several connections be opened before any one completes. */
        for (;;) {
            glon_tcp_request req;
            unsigned id = 0;
            int pending = 0;
            if (take_tcp_request(&req, &id, &pending, err, errcap) != 0)
                return -1;
            if (!pending) break;
            submitted = 1;
            int ready = glon_tcp_execute(svc, &req, &r, err, errcap);
            if (ready < 0) return -1;
            if (ready) {
                int rr = tcp_reply_result(svc, &r, err, errcap);
                glon_tcp_result_free(&r);
                if (rr != 0) return -1;
                processed = 1;
            }
        }
        /* Deliver completions already queued (cancel/close or immediate ops). */
        while (glon_tcp_pop(svc, &r)) {
            int rr = tcp_reply_result(svc, &r, err, errcap);
            glon_tcp_result_free(&r);
            if (rr != 0) return -1;
            processed = 1;
        }
        if (!glon_tcp_busy(svc)) {
            glon_tcp_sweep_idle(svc);
            if (report && processed)
                fprintf(stderr, "glon: tcp: connections=%u pending=%u\n",
                        glon_tcp_connections(svc), glon_tcp_pending(svc));
            return processed;
        }
        if (!submitted) {
            int n = glon_tcp_step(svc, -1, err, errcap);
            if (n < 0) return -1;
            if (n == 0 && !glon_tcp_busy(svc) && !glon_tcp_pending(svc)) {
                /* deadline handling may have queued nothing; loop to pop. */
                continue;
            }
        }
        while (glon_tcp_pop(svc, &r)) {
            int rr = tcp_reply_result(svc, &r, err, errcap);
            glon_tcp_result_free(&r);
            if (rr != 0) return -1;
            processed = 1;
        }
    }
}
#endif /* GLON_MODULE_TCP */

#ifdef GLON_MODULE_FIREBIRD
/* ---- optional Firebird crypto primitives host driver -------------------- */
#ifndef R0S1_HOST_VALUES
#error "the firebird module needs R0S1_HOST_VALUES for binary-safe replies"
#endif

static int fb_cell_copy(cell v, unsigned char *dst, size_t cap, size_t *out,
                        char *err, size_t errcap, const char *what) {
    if (r0_tag(v) != T_STRING) {
        snprintf(err, errcap, "fb %s is not a STRING!", what);
        return -1;
    }
    cell sp = r0_untag(v);
    cell sl = M[sp];
    if (sl < 0) { snprintf(err, errcap, "fb %s length", what); return -1; }
    size_t n = (size_t)sl;
    if (n > cap) { snprintf(err, errcap, "fb %s too large", what); return -1; }
    for (size_t i = 0; i < n; i++) dst[i] = (unsigned char)M[sp + 1 + i];
    *out = n;
    return 0;
}

static int fb_copy_text(cell v, char *dst, size_t cap, char *err, size_t errcap,
                        const char *what) {
    size_t n = 0;
    if (fb_cell_copy(v, (unsigned char *)dst, cap, &n, err, errcap, what) != 0)
        return -1;
    for (size_t i = 0; i < n; i++) {
        if (dst[i] == 0) { snprintf(err, errcap, "fb %s has NUL", what); return -1; }
    }
    dst[n] = 0;
    return 0;
}

static int fb_copy_handle(glon_fb_request *req, cell v, char *err, size_t errcap) {
    size_t n = 0;
    if (fb_cell_copy(v, req->handle, 16, &n, err, errcap, "handle") != 0) return -1;
    if (n != 16) { snprintf(err, errcap, "fb handle must be 16 hex bytes"); return -1; }
    return 0;
}

static int take_fb_request(glon_fb_request *req, unsigned *id,
                           int *pending, char *err, size_t errcap) {
    static const char expr[] = "[ fb/take-request ]";
    r0_s1_outcome oc;
    (void)run_expression(expr, &oc);
    *pending = 0;
    if (oc.status != R0S1_OUT_OK) {
        snprintf(err, errcap, "fb/take-request failed (status %d)", oc.status);
        return -1;
    }
    if (oc.count <= 0 ||
        (oc.count == 1 && r0_s1_result(0, oc.count) == R0_NONE))
        return 0;
    if (oc.count != 1 || r0_tag(r0_s1_result(0, oc.count)) != T_BLOCK) {
        snprintf(err, errcap, "fb/take-request did not return a BLOCK or NONE");
        return -1;
    }
    cell p = r0_untag(r0_s1_result(0, oc.count));
    if (M[p] != 3) { snprintf(err, errcap, "fb/take-request block shape"); return -1; }
    cell idv = M[p + BLK_DATA], opv = M[p + BLK_DATA + 1], fields = M[p + BLK_DATA + 2];
    if (r0_tag(idv) != T_INT || r0_tag(opv) != T_INT || r0_tag(fields) != T_BLOCK) {
        snprintf(err, errcap, "fb/take-request field types");
        return -1;
    }
    uint32_t rid = (uint32_t)int_val(idv);
    unsigned op = (unsigned)int_val(opv);
    if (rid == 0 || op < GLON_FB_OP_SRP_BEGIN || op > GLON_FB_OP_CHACHA_CRYPT) {
        snprintf(err, errcap, "fb/take-request id/op");
        return -1;
    }
    cell fp = r0_untag(fields);
    cell nf = M[fp];
    memset(req, 0, sizeof *req);
    req->op = op;
    req->id = rid;
    switch (op) {
    case GLON_FB_OP_SRP_BEGIN: {
        if (nf != 2) { snprintf(err, errcap, "fb/srp-begin field count"); return -1; }
        if (fb_copy_text(M[fp + BLK_DATA], req->user, GLON_FB_MAX_USER,
                         err, errcap, "user") != 0) return -1;
        size_t pn = 0;
        if (fb_cell_copy(M[fp + BLK_DATA + 1], (unsigned char *)req->password,
                         GLON_FB_MAX_PASSWORD, &pn, err, errcap, "password") != 0)
            return -1;
        req->password_len = pn;
        req->password[pn] = 0;
        break;
    }
    case GLON_FB_OP_SRP_PROOF:
        if (nf != 3) { snprintf(err, errcap, "fb/srp-proof field count"); return -1; }
        if (fb_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        if (fb_copy_text(M[fp + BLK_DATA + 1], req->salt, GLON_FB_MAX_SALT,
                         err, errcap, "salt") != 0) return -1;
        if (fb_copy_text(M[fp + BLK_DATA + 2], req->bhex, GLON_FB_MAX_BHEX,
                         err, errcap, "b") != 0) return -1;
        break;
    case GLON_FB_OP_CLOSE:
        if (nf != 1) { snprintf(err, errcap, "fb/close field count"); return -1; }
        if (fb_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        break;
    case GLON_FB_OP_CHACHA_OPEN:
        if (nf != 3) { snprintf(err, errcap, "fb/chacha-open field count"); return -1; }
        if (fb_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        if (fb_copy_text(M[fp + BLK_DATA + 1], req->plugin, GLON_FB_MAX_PLUGIN,
                         err, errcap, "plugin") != 0) return -1;
        if (fb_copy_text(M[fp + BLK_DATA + 2], req->ivhex, GLON_FB_MAX_IVHEX,
                         err, errcap, "iv") != 0) return -1;
        break;
    case GLON_FB_OP_CHACHA_CRYPT: {
        if (nf != 3) { snprintf(err, errcap, "fb/chacha-crypt field count"); return -1; }
        if (fb_copy_handle(req, M[fp + BLK_DATA], err, errcap) != 0) return -1;
        if (fb_copy_text(M[fp + BLK_DATA + 1], req->direction, sizeof req->direction - 1,
                         err, errcap, "direction") != 0) return -1;
        size_t bn = 0;
        if (fb_cell_copy(M[fp + BLK_DATA + 2], req->payload, GLON_FB_MAX_DATA,
                         &bn, err, errcap, "bytes") != 0) return -1;
        req->bytes = req->payload;
        req->bytes_len = bn;
        break;
    }
    default:
        snprintf(err, errcap, "fb unknown op");
        return -1;
    }
    *id = rid;
    *pending = 1;
    return 0;
}

static int run_fb_reply(unsigned id, int op, const glon_fb_result *r,
                        char *err, size_t errcap) {
    r0_s1_hv h;
    r0_s1_hv_begin(&h);
    cell e[9];
    size_t n = 0;
    e[n++] = r0_s1_hv_word(&h, "fb/reply");
    e[n++] = r0_s1_hv_int(&h, (long long)id);
    e[n++] = r0_s1_hv_lit(&h, glon_fb_status_word(r->status));
    if (r->status != GLON_FB_OK) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, (const unsigned char *)r->error, strlen(r->error));
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    } else if (op == GLON_FB_OP_SRP_BEGIN) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, r->handle, 16);
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, (const unsigned char *)r->hex, strlen(r->hex));
    } else if (op == GLON_FB_OP_SRP_PROOF) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, (const unsigned char *)r->hex, strlen(r->hex));
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, r->handle, 16);
    } else if (op == GLON_FB_OP_CHACHA_OPEN) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, r->handle, 16);
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    } else if (op == GLON_FB_OP_CHACHA_CRYPT) {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, r->data, r->len);
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    } else {
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
        e[n++] = r0_s1_hv_word(&h, "mk-string");
        e[n++] = r0_s1_hv_bytes(&h, NULL, 0);
    }
    cell prog = r0_s1_hv_block(&h, e, n);
    return run_hv_program(&h, prog, "fb/reply", err, errcap);
}

static void fb_wipe(void *p, size_t n) {
    volatile unsigned char *v = (volatile unsigned char *)p;
    while (n--) *v++ = 0;
}

static int drain_fb(glon_fb_service *svc, int report,
                    char *err, size_t errcap) {
    int processed = 0;
    for (;;) {
        glon_fb_request req;
        unsigned id = 0;
        int pending = 0;
        if (take_fb_request(&req, &id, &pending, err, errcap) != 0) return -1;
        if (!pending) break;
        glon_fb_result r;
        if (glon_fb_execute(svc, &req, &r, err, errcap) != 1) return -1;
        int rr = run_fb_reply(id, req.op, &r, err, errcap);
        glon_fb_result_free(&r);
        fb_wipe(req.password, sizeof req.password);
        if (req.bytes_len) fb_wipe(req.payload, req.bytes_len);
        if (rr != 0) return -1;
        processed++;
    }
    if (report && processed) {
        fprintf(stderr, "glon: fb: handles=%u wipes=%u\n",
                glon_fb_open_handles(svc), glon_fb_wipes(svc));
    }
    return processed;
}
#endif /* GLON_MODULE_FIREBIRD */

#if defined(GLON_MODULE_HTTP) && (defined(GLON_MODULE_FILE) || defined(GLON_MODULE_TCP))
/* --http-bridge pump: alternate file and TCP until a TCP drain reports no
 * progress.  File requests can queue TCP work and vice versa; sec/SQLite are
 * drained by pre_pump around this call, and the listener loops while that
 * reports progress.  Returns 0 on success, -1 on failure (the listener then
 * fails the request rather than waiting forever). */
static int pump_async(void *user) {
    (void)user;
    for (int round = 0; round < 100000; round++) {
        int did = 0;
#ifdef GLON_MODULE_FILE
        if (pump_file_io(user) != 0) return -1;
#endif
#ifdef GLON_MODULE_TCP
        if (tcp_service) {
            char err[256];
            int r = drain_tcp(tcp_service, 0, err, sizeof err);
            if (r < 0) {
                fprintf(stderr, "glon: tcp: %s\n", err);
                return -1;
            }
            if (r > 0) did = 1;
        }
#endif
#ifndef GLON_MODULE_TCP
        return 0;
#else
        if (!did) return 0;
#endif
    }
    fprintf(stderr, "glon: async pump did not settle\n");
    return -1;
}
#endif

#if defined(GLON_MODULE_SEC) || defined(GLON_MODULE_SQLITE)
/* Drain every pre-response service until all queues are empty.  A callback may
 * enqueue another service, so both are polled again after each turn. */
static int drain_pre(char *err, size_t errcap) {
    int any = 0;
    for (;;) {
        int did = 0;
#ifdef GLON_MODULE_SEC
        if (sec_loaded) {
            int r = drain_sec(err, errcap);
            if (r < 0) return -1;
            if (r > 0) { did = 1; any = 1; }
        }
#endif
#ifdef GLON_MODULE_SQLITE
        if (sqlite_loaded) {
            int q = drain_sqlite(&sqlite_service, err, errcap);
            if (q < 0) return -1;
            if (q > 0) { did = 1; any = 1; }
        }
#endif
        if (!did) return any;
    }
}
#endif

#ifdef GLON_MODULE_FILE
/* Drain file, SQLite and security work until none remains.  W5.7's startup
 * chain interleaves them (SQLite open -> legacy file scan -> SQLite schema),
 * so one file pass followed by one service pass is not enough. */
static int drain_runtime(glon_io_cli *io, const module_options *opts,
                         int *progress_done, char *err, size_t errcap) {
    for (int round = 0; round < 100000; round++) {
        int pre = 0;
#if defined(GLON_MODULE_SEC) || defined(GLON_MODULE_SQLITE)
        pre = drain_pre(err, errcap);
        if (pre < 0) return -1;
#endif
        if (drain_io(io, opts->io_progress, progress_done, opts->io_report,
                     opts->io_gc_report, opts->io_cancel) != 0) {
            snprintf(err, errcap, "file drain failed");
            return -1;
        }
        if (pre == 0) {
#if defined(GLON_MODULE_SEC) || defined(GLON_MODULE_SQLITE)
            pre = drain_pre(err, errcap);
            if (pre < 0) return -1;
            if (pre > 0) continue;
#endif
            return 0;
        }
    }
    snprintf(err, errcap, "service drain did not settle");
    return -1;
}
#endif


#if defined(GLON_MODULE_HTTP) && (defined(GLON_MODULE_SEC) || defined(GLON_MODULE_SQLITE))
/* R1: the HTTP host pump also drains sec/SQLite work a handler queued (after
 * the response was taken, under the server lock, as the file pump runs).  A
 * handler that must wait for a reply before it responds needs the R2 bridge. */
static int pump_services(void *user) {
    char err[512];
    if (drain_pre(err, sizeof err) < 0) {
        fprintf(stderr, "glon: sec/sqlite: %s\n", err);
        return -1;
    }
#ifdef GLON_MODULE_FILE
    return pump_file_io(user);
#else
    (void)user;
    return 0;
#endif
}

/* R2 (--http-bridge): the pre-response drain of sec/SQLite work, reporting
 * progress (1 ran a callback, 0 nothing queued, -1 failure) so the listener
 * can alternate it with the file pump until both are empty. */
static int pump_pre(void *user) {
    (void)user;
    char err[512];
    int r = drain_pre(err, sizeof err);
    if (r < 0) fprintf(stderr, "glon: sec/sqlite: %s\n", err);
    return r;
}
#endif

#ifdef GLON_MODULE_TASK
/* ---- optional cooperative-task module (GLON-C3-2) ------------------------ */
/* task.glon is ordinary Glon over the RAW/S1 task records (the M2 loadable
 * form of the M1 prototype, with M4 slot generations; ported from Glon Worlds
 * Native W5.1).  The CLI loads it when a source names a task word, so a
 * combined binary spends no global bindings on programs without tasks, and
 * runs spawned tasks to completion after the files have loaded.
 *
 * Deviation from W5.1: the pump's two fixed expressions are parsed once, when
 * the library loads, and re-run, instead of being parsed per turn through the
 * file module's reclaiming run_expression.  Task bodies run inside the pump
 * turn, so a loader reclaim after it could free loader objects a task created
 * and still references; parsing once also keeps the loader from growing per
 * turn.  Waking tasks from file/sec/SQLite replies (task-wait) arrives with
 * those modules' C3 stages; here a waiting task is woken only by Glon code. */
#if M1_MAX_TASKS > 16
#error "task.glon handles carry the slot in 4 bits: M1_MAX_TASKS must be <= 16"
#endif
static int task_loaded;
static cell task_run_prog, task_pending_prog;

static int load_task_library(void) {
    char path[4096];
    snprintf(path, sizeof path, "%s/glon-lib/task.glon", exe_dir);
    if (load_library(path) != 0) return -1;
    int perr = 0;
    task_run_prog = r0_s1_parse("[ run-tasks ]", &perr);
    if (!perr) task_pending_prog = r0_s1_parse("[ tasks/pending? ]", &perr);
    if (perr) {
        fprintf(stderr, "glon: task: the scheduler expressions did not parse\n");
        return -1;
    }
    task_loaded = 1;
    return 0;
}

static int source_names_task_word(const char *src) {
    /* W5.1's heuristic, unchanged */
    return strstr(src, "spawn") || strstr(src, "run-tasks") ||
           strstr(src, "task-wait") || strstr(src, "tasks/");
}

static int tasks_pending(void) {
    r0_s1_outcome oc;
    r0_s1_session_run_block(task_pending_prog, &oc);
    if (oc.status != R0S1_OUT_OK || oc.count != 1) return 0;
    cell v = r0_s1_result(0, oc.count);
    return (r0_tag(v) == T_INT && int_val(v) != 0) ? 1 : 0;
}

/* Run the round-robin scheduler; run-tasks returns when no task is runnable
 * and unblocked.  A task blocked on task-wait with no Glon waker stays
 * pending (as in W5.1). */
static int pump_tasks(char *err, size_t errcap) {
    r0_s1_outcome oc;
    r0_s1_session_run_block(task_run_prog, &oc);
    if (oc.status == R0S1_OUT_OK) return 0;
    if (oc.status == R0S1_OUT_HALT)
        snprintf(err, errcap, "run-tasks halted (reason %d)", r0_s1_halt_reason());
    else
        snprintf(err, errcap, "run-tasks failed (status %d)", oc.status);
    return -1;
}
#endif /* GLON_MODULE_TASK */

/* ---- main ---------------------------------------------------------------- */

int main(int argc, char **argv) {
#ifdef _WIN32
    /* Glon strings and files are byte sequences.  Keep stdout/stderr in binary
     * mode so the CLI's output is byte-identical to POSIX, without CRLF
     * translation by the CRT. */
    (void)_setmode(_fileno(stdout), _O_BINARY);
    (void)_setmode(_fileno(stderr), _O_BINARY);
#endif
#ifdef GLON_MODULE_OPTIONS
    module_options opts;
    module_options_init(&opts);
    int first_file = 1;
    if (parse_module_options(argc, argv, &first_file, &opts) != 0) {
        module_usage();
        return 2;
    }
#else
    int first_file = 1;
#endif
    if (first_file >= argc) {
        fprintf(stderr, "usage: glon FILE...\n");
        return 2;
    }

    cell main_entry = r0_s1_init();
    M[M1_MAIN_ENTRY_CELL] = main_entry;
    M[M1_CURSOR] = 0;
    M[M1_STRESS_CNT] = 0;
    for (int i = 0; i < M1_MAX_TASKS; i++) {
        M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_STATE] = TASK_EMPTY;
        M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_BLOCKED] = 0;   /* GLON-C3-2 */
        M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_GEN] = 0;
        M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_RESP] = R0_NONE;
    }

    if (load_default_libraries() != 0) return 2;

#ifdef GLON_MODULE_NET
    {
        char net_err[256];
        if (glon_net_global_init(net_err, sizeof net_err) != 0) {
            fprintf(stderr, "glon: net: %s\n", net_err);
            return 2;
        }
        if (opts.net.report)
            fprintf(stderr, "glon: net: %s; network %s%s\n", glon_net_version(),
                    opts.net.allow ? "allowed" : "denied (no --allow-net)",
                    opts.net.nhosts ? " to the listed hosts" : "");
    }
#endif

#ifdef GLON_MODULE_FILE
    if (opts.io_gc_report) gc_report("start");
    glon_io_cli *io = NULL;
    char io_err[512];
    if (glon_io_cli_init(&io, &opts.io_policy, io_err, sizeof io_err) != 0) {
        fprintf(stderr, "glon: io: %s\n", io_err);
        return 2;
    }
#endif

#ifdef GLON_MODULE_SQLITE
#ifdef GLON_MODULE_FILE
    /* The file and SQLite modules share one --io-root/capability policy. */
    opts.sqlite.root = opts.io_policy.root;
    opts.sqlite.allow_read = opts.io_policy.allow_read;
    opts.sqlite.allow_write = opts.io_policy.allow_write;
#endif
    {
        char sqlite_err[512];
        if (glon_sqlite_init(&sqlite_service, &opts.sqlite,
                             sqlite_err, sizeof sqlite_err) != 0) {
            fprintf(stderr, "glon: sqlite: %s\n", sqlite_err);
            return 2;
        }
    }
#endif
#ifdef GLON_MODULE_TCP
    {
        char tcp_err[256];
        if (glon_tcp_init(&tcp_service, &opts.tcp, tcp_err, sizeof tcp_err) != 0) {
            fprintf(stderr, "glon: tcp: %s\n", tcp_err);
            return 2;
        }
        if (opts.tcp_report)
            fprintf(stderr, "glon: tcp: %s; max_conns=%u max_read=%u\n",
                    opts.tcp.allow ? "allowed" : "denied (no --allow-tcp)",
                    opts.tcp.max_conns, opts.tcp.max_read);
    }
#endif
#ifdef GLON_MODULE_FIREBIRD
    {
        char fb_err[256];
        if (glon_fb_init(&fb_service, &opts.fb, fb_err, sizeof fb_err) != 0) {
            fprintf(stderr, "glon: fb: %s\n", fb_err);
            return 2;
        }
    }
#endif

    int rc = 0;
#ifdef GLON_MODULE_FILE
    int io_reported = 0;
#endif
    for (int i = first_file; i < argc; i++) {
        char err[512];
        char *src = read_source(argv[i], err, sizeof err);
        if (!src) { fprintf(stderr, "glon: %s: %s\n", argv[i], err); rc = 2; break; }

#ifdef GLON_MODULE_SQLITE
        if (!sqlite_loaded && strstr(src, "sqlite/")) {
            if (load_sqlite_library() != 0) { free(src); rc = 2; break; }
        }
#endif
#ifdef GLON_MODULE_SEC
        if (!sec_loaded && strstr(src, "sec/")) {
            if (load_sec_library() != 0) { free(src); rc = 2; break; }
        }
#endif
#ifdef GLON_MODULE_TCP
        if (!tcp_loaded && strstr(src, "tcp/")) {
            if (load_tcp_library() != 0) { free(src); rc = 2; break; }
        }
#endif
#ifdef GLON_MODULE_FIREBIRD
        if (!fb_loaded && strstr(src, "fb/")) {
            if (load_fb_library() != 0) { free(src); rc = 2; break; }
        }
#endif
        strip_comments(src);
#ifdef GLON_MODULE_TASK
        if (!task_loaded && source_names_task_word(src) && load_task_library() != 0) {
            free(src);
            rc = 2;
            break;
        }
#endif
        int perr = 0;
        cell prog = r0_s1_parse(src, &perr);
        free(src);

        r0_s1_outcome oc;
        if (perr) r0_s1_session_parse_error(&oc);
        else r0_s1_session_run_block(prog, &oc);

        report_outcome(&oc, argv[i]);
        if (oc.status != R0S1_OUT_OK) { rc = 1; break; }

#ifdef GLON_MODULE_FILE
        int progress_done = 0;
#ifdef GLON_MODULE_NET
        /* HC2: start a queued network request first, so the file queue is
         * drained while it is in flight */
        if (drain_net(&opts.net, io, &progress_done, opts.io_report,
                      opts.io_gc_report, opts.io_cancel) != 0) {
            rc = 1; break;
        }
#endif
#if defined(GLON_MODULE_SEC) || defined(GLON_MODULE_SQLITE)
        {   /* file, sec and SQLite work interleave until none remains */
            char se[512];
            if (drain_runtime(io, &opts, &progress_done, se, sizeof se) != 0) {
                fprintf(stderr, "glon: services: %s\n", se);
                rc = 1; break;
            }
        }
#else
        if (drain_io(io, opts.io_progress, &progress_done, opts.io_report,
                     opts.io_gc_report, opts.io_cancel) != 0) {
            rc = 1; break;
        }
#endif
        if (opts.io_report) { report_io(io); io_reported = 1; }
        else (void)glon_io_cli_cleanup(io, NULL);
#else
        /* minimal build: no file module, no request/reply driver */
#endif
#if defined(GLON_MODULE_NET) && !defined(GLON_MODULE_FILE)
        if (drain_net(&opts.net, NULL, NULL, 0, 0, 0) != 0) { rc = 1; break; }
#endif
#if (defined(GLON_MODULE_SQLITE) || defined(GLON_MODULE_SEC)) && !defined(GLON_MODULE_FILE)
        {
            char se[512];
            if (drain_pre(se, sizeof se) < 0) {
                fprintf(stderr, "glon: sec/sqlite: %s\n", se);
                rc = 1; break;
            }
        }
#endif
#ifdef GLON_MODULE_TCP
        if (tcp_loaded) {
            char te[512];
            if (drain_tcp(tcp_service, opts.tcp_report, te, sizeof te) < 0) {
                fprintf(stderr, "glon: tcp: %s\n", te);
                rc = 1; break;
            }
        }
#endif
#ifdef GLON_MODULE_FIREBIRD
        if (fb_loaded && fb_service) {
            char fe[512];
            if (drain_fb(fb_service, opts.fb.report, fe, sizeof fe) < 0) {
                fprintf(stderr, "glon: fb: %s\n", fe);
                rc = 1; break;
            }
        }
#endif
#if defined(GLON_MODULE_FIREBIRD) && defined(GLON_MODULE_TCP)
        /* A crypto callback may queue TCP work (and a TCP callback may queue
         * cryptography); alternate until neither service makes progress. */
        if (fb_loaded && tcp_loaded) {
            for (int round = 0; round < 100000; round++) {
                int did = 0;
                char ce[512];
                if (fb_service) {
                    int r = drain_fb(fb_service, opts.fb.report, ce, sizeof ce);
                    if (r < 0) { fprintf(stderr, "glon: fb: %s\n", ce); rc = 1; break; }
                    if (r > 0) did = 1;
                }
                if (tcp_service) {
                    int r = drain_tcp(tcp_service, opts.tcp_report, ce, sizeof ce);
                    if (r < 0) { fprintf(stderr, "glon: tcp: %s\n", ce); rc = 1; break; }
                    if (r > 0) did = 1;
                }
                if (!did) break;
            }
            if (rc) break;
        }
#endif
    }

#ifdef GLON_MODULE_TASK
    /* Run spawned cooperative tasks after every file has loaded. */
    if (rc == 0 && task_loaded && tasks_pending()) {
        char terr[512];
        if (pump_tasks(terr, sizeof terr) != 0) {
            fprintf(stderr, "glon: task: %s\n", terr);
            rc = 1;
        }
    }
#endif

#ifdef GLON_MODULE_HTTP
    /* Start only after every source file has been loaded, and only if the
     * application actually called http/listen.  The native listener owns the
     * sockets/TLS/HTTP parser; the loaded Glon handler owns the response. */
    if (rc == 0) {
        char http_err[512];
#ifdef GLON_MODULE_NET
        {   /* HC2: the listener's single worker cannot wait for a client
             * reply; net/request refuses inside handlers */
            r0_s1_outcome noc;
            (void)net_run_expression("[ net/serving: 1 ]", &noc);
        }
#endif
#if defined(GLON_MODULE_TCP) || defined(GLON_MODULE_SEC) || defined(GLON_MODULE_SQLITE)
        if (opts.http.bridge) contain_callback_sin = 1;
#endif
#if defined(GLON_MODULE_SEC) || defined(GLON_MODULE_SQLITE)
        if (opts.http.bridge) {         /* R2: sec/SQLite drain before the response */
            opts.http.pre_pump = pump_pre;
            opts.http.pre_pump_user = NULL;
        }
#if defined(GLON_MODULE_FILE)
        int hr = glon_http_run(&opts.http, opts.http_report,
                               opts.http.bridge ? pump_async : pump_services,
                               io, http_err, sizeof http_err);
#elif defined(GLON_MODULE_TCP)
        int hr = glon_http_run(&opts.http, opts.http_report,
                               opts.http.bridge ? pump_async : pump_services,
                               NULL, http_err, sizeof http_err);
#else
        int hr = glon_http_run(&opts.http, opts.http_report,
                               opts.http.bridge ? NULL : pump_services, NULL,
                               http_err, sizeof http_err);
#endif
#elif defined(GLON_MODULE_FILE)
        int hr = glon_http_run(&opts.http, opts.http_report,
                               pump_async, io, http_err, sizeof http_err);
#elif defined(GLON_MODULE_TCP)
        int hr = glon_http_run(&opts.http, opts.http_report,
                               pump_async, NULL, http_err, sizeof http_err);
#else
        int hr = glon_http_run(&opts.http, opts.http_report,
                               NULL, NULL, http_err, sizeof http_err);
#endif
        if (hr != 0) {
            fprintf(stderr, "glon: http: %s\n", http_err);
            rc = 2;
        }
    }
#endif

#ifdef GLON_MODULE_FILE
    /* Early errors can leave handles from a job that never reached its
     * per-file report.  Always reclaim them; report only when requested. */
    {
        unsigned failed = 0;
        unsigned open = glon_io_cli_open_handles(io);
        unsigned closed = glon_io_cli_cleanup(io, &failed);
        if (opts.io_report && !io_reported)
            fprintf(stderr, "glon: io: handles_open=%u cleanup_closed=%u close_failed=%u\n",
                    open, closed, failed);
    }
    glon_io_cli_destroy(io);
#endif
#ifdef GLON_MODULE_NET
    glon_net_global_cleanup();
#endif
#ifdef GLON_MODULE_SQLITE
    {
        unsigned dbs = 0, stmts = 0;
        glon_sqlite_destroy(&sqlite_service, &dbs, &stmts);
        if (opts.sqlite_report)
            fprintf(stderr, "glon: sqlite: closed_dbs=%u finalized_stmts=%u\n",
                    dbs, stmts);
    }
#endif
#ifdef GLON_MODULE_TCP
    {
        unsigned closed = 0, cancelled = 0;
        glon_tcp_destroy(tcp_service, &closed, &cancelled);
        if (opts.tcp_report)
            fprintf(stderr, "glon: tcp: closed=%u cancelled=%u\n", closed, cancelled);
    }
#endif
#ifdef GLON_MODULE_FIREBIRD
    if (fb_service) {
        unsigned open = glon_fb_open_handles(fb_service);
        unsigned wipes = glon_fb_wipes(fb_service);
        glon_fb_destroy(fb_service);
        fb_service = NULL;
        if (opts.fb.report)
            fprintf(stderr, "glon: fb: closed_handles=%u wipes=%u\n", open, wipes);
    }
#endif

    return rc;
}

/* tests/host-values/dispatch_diff.c - GPK-1 R3.3: the G1A and GLON_LIVE
 * dispatch programs, built natively against formatted as source.
 *
 *   dispatch_diff native|source        (run from the source tree's root)
 *
 * Loads the Live Translate application (demo/shop/common.glon, strings.glon,
 * live.glon) and drives one fixed sequence through the plain G1A entry points
 * (r0_s1_g1a_route / _event / _event_value) and the GLON_LIVE ones
 * (r0_s1_g1a_live_event / _event_bytes).  Every supported case prints one line
 * to stdout -- return code, rendered length, FNV-1a hash of the HTML,
 * recorded host calls -- and the two transcripts must be identical
 * (make host-bridge-test).  Supported: G1A values up to 200 bytes (the cap
 * of the WASM host's glon_event_value) and all 255 non-NUL byte values;
 * GLON_LIVE values of 0..12,000 bytes (LIVE_MAX_BYTES; 12,001 is refused by
 * both) including NUL bytes.  1,000 repeated dispatches on each path must
 * leave the loader frontier where it was.  G1A values beyond the source
 * form's 1,200-byte buffer are reported on stderr only: there the source
 * form fails and the native form delivers.
 * Build: -DR0S1_HOST_VALUES, linking r0_s1_g1a.c and r0_s1_g1a_live.c. */
#include "r0_s1.h"
#include "r0_s1_g1a.h"
#include "r0_s1_g1a_live.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char outbuf[65536];
static char calls[4096];
static int ncalls_len;

static void record_host_call(const char *op, int opn, const char *arg, int argn, void *u) {
    (void)u; (void)arg;
    ncalls_len += snprintf(calls + ncalls_len, sizeof calls - (size_t)ncalls_len, "[%.*s:%d]", opn, op, argn);
}
static unsigned long long fnv(const unsigned char *p, int n) {
    unsigned long long h = 1469598103934665603ULL;
    for (int i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h;
}
static int load_file(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    static char buf[200000], wrap[200010];
    size_t n = fread(buf, 1, sizeof buf - 1, f);
    fclose(f);
    buf[n] = 0;
    int q = 0;
    for (char *c = buf; *c; c++) {
        if (*c == '"') q = !q;
        else if (!q && *c == ';') { while (*c && *c != '\n') *c++ = ' '; if (!*c) break; }
    }
    char *s = buf; while (*s == ' ' || *s == '\n' || *s == '\r' || *s == '\t') s++;
    const char *src = s;
    if (*s != '[') { snprintf(wrap, sizeof wrap, "[ %s ]", s); src = wrap; }
    int perr = 0;
    cell prog = r0_s1_parse(src, &perr);
    if (perr) return -1;
    return r0_s1_run_persistent(prog) >= 0 ? 0 : -1;
}
static void step(FILE *o, const char *label, int rc, int len) {
    fprintf(o, "%-32s rc=%d len=%d hash=%016llx calls=%s\n", label, rc, len,
            len > 0 ? fnv((const unsigned char *)outbuf, len) : 0ULL, calls);
    ncalls_len = 0; calls[0] = 0;
}

int main(int argc, char **argv) {
    if (argc < 2 || (strcmp(argv[1], "native") && strcmp(argv[1], "source"))) {
        fprintf(stderr, "usage: dispatch_diff native|source\n"); return 2;
    }
    int native = strcmp(argv[1], "native") == 0;
    r0_s1_g1a_set_host_bridge(native);
    r0_s1_g1a_live_set_host_bridge(native);
    r0_s1_init();
    if (load_file("demo/shop/common.glon") || load_file("demo/shop/strings.glon") ||
        load_file("demo/shop/live.glon")) { printf("LOAD FAIL\n"); return 2; }
    r0_s1_g1a_live_set_host_call(record_host_call, 0);
    int len, rc;
    char label[64];
    static char v[16000];

    /* ---- G1A ---- */
    len = 0; rc = r0_s1_g1a_route("home", outbuf, (int)sizeof outbuf, &len); step(stdout, "g1a route home", rc, len);
    len = 0; rc = r0_s1_g1a_event("start", outbuf, (int)sizeof outbuf, &len); step(stdout, "g1a event start", rc, len);
    int g1a_sizes[] = { 0, 1, 199, 200 };
    for (size_t i = 0; i < sizeof g1a_sizes / sizeof g1a_sizes[0]; i++) {
        int n = g1a_sizes[i];
        for (int k = 0; k < n; k++) v[k] = (char)('A' + (k * 7 + n) % 26);
        v[n] = 0;
        len = 0; rc = r0_s1_g1a_event_value("qwen-error", v, outbuf, (int)sizeof outbuf, &len);
        snprintf(label, sizeof label, "g1a qwen-error %d", n); step(stdout, label, rc, len);
        len = 0; rc = r0_s1_g1a_event_value("qwen-status", v, outbuf, (int)sizeof outbuf, &len);
        snprintf(label, sizeof label, "g1a qwen-status %d", n); step(stdout, label, rc, len);
    }
    for (int k = 0; k < 255; k++) v[k] = (char)(k + 1);
    v[255] = 0;
    len = 0; rc = r0_s1_g1a_event_value("qwen-error", v, outbuf, (int)sizeof outbuf, &len);
    step(stdout, "g1a bytes 1..255", rc, len);
    for (int k = 0; k < 150; k++) v[k] = (char)('a' + k % 26);
    v[150] = 0;
    cell lhp = M[GC_LOADER_HP];
    int moved = 0, bad = 0;
    for (int it = 0; it < 1000; it++) {
        len = 0;
        if (r0_s1_g1a_event_value("qwen-status", v, outbuf, (int)sizeof outbuf, &len) < 0) bad++;
        if (M[GC_LOADER_HP] != lhp) moved++;
    }
    printf("g1a repeat-1000 failures=%d loader_moved=%d\n", bad, moved);
    int big[] = { 300, 400, 1000 };
    for (size_t i = 0; i < sizeof big / sizeof big[0]; i++) {
        int n = big[i];
        for (int k = 0; k < n; k++) v[k] = (char)(200 + k % 50);
        v[n] = 0;
        len = 0; rc = r0_s1_g1a_event_value("qwen-error", v, outbuf, (int)sizeof outbuf, &len);
        snprintf(label, sizeof label, "INFO g1a beyond-buffer %d", n); step(stderr, label, rc, len);
    }

    /* ---- GLON_LIVE ---- */
    len = 0; rc = r0_s1_g1a_live_event("start", outbuf, (int)sizeof outbuf, &len); step(stdout, "live start", rc, len);
    size_t sizes[] = { 0, 1, 399, 400, 401, 4000, 12000, 12001 };
    for (size_t i = 0; i < sizeof sizes / sizeof sizes[0]; i++) {
        size_t n = sizes[i];
        for (size_t k = 0; k < n; k++) v[k] = (char)('A' + (k * 7 + n) % 26);
        len = 0; rc = r0_s1_g1a_live_event_bytes("qwen-error", (unsigned char *)v, (unsigned)n, outbuf, (int)sizeof outbuf, &len);
        snprintf(label, sizeof label, "live qwen-error %zu", n); step(stdout, label, rc, len);
        len = 0; rc = r0_s1_g1a_live_event_bytes("qwen-status", (unsigned char *)v, (unsigned)n, outbuf, (int)sizeof outbuf, &len);
        snprintf(label, sizeof label, "live qwen-status %zu", n); step(stdout, label, rc, len);
    }
    for (size_t k = 0; k < 600; k++) v[k] = (char)(k % 256);     /* includes NUL */
    len = 0; rc = r0_s1_g1a_live_event_bytes("qwen-error", (unsigned char *)v, 600, outbuf, (int)sizeof outbuf, &len);
    step(stdout, "live binary 600 (with NUL)", rc, len);
    lhp = M[GC_LOADER_HP]; moved = 0; bad = 0;
    for (int it = 0; it < 1000; it++) {
        len = 0;
        if (r0_s1_g1a_live_event_bytes("qwen-status", (unsigned char *)v + 1, 300, outbuf, (int)sizeof outbuf, &len) < 0) bad++;
        if (M[GC_LOADER_HP] != lhp) moved++;
    }
    printf("live repeat-1000 failures=%d loader_moved=%d\n", bad, moved);
    ncalls_len = 0; calls[0] = 0;
    len = 0; rc = r0_s1_g1a_live_event("stop", outbuf, (int)sizeof outbuf, &len); step(stdout, "live stop", rc, len);
    return 0;
}

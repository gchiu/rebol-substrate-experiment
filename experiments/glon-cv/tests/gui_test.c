/* tests/gui_test.c -- drive the contour application through the unmodified
 * host as a user does: load, press the buttons, read the fields; time each.
 *
 *   gui_test ROOT APP IMAGE.pgm [PNG_PREFIX]      (APP: build/contour_test.glon)
 *
 * Prints "GUI name value" lines for tests/parity.py and TIME lines.  SDL's
 * dummy driver unless SDL_VIDEODRIVER is set.  Test program only. */
#define _POSIX_C_SOURCE 200809L
#include "gv_glon_host.h"
#include "gv_view.h"
#include "gv_backend.h"
#include "r0_s1.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif

static gv_view *v;
static gv_backend *b;
static gv_glon_host *h;
#ifdef _WIN32
static double ms(void) { LARGE_INTEGER f, c; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&c); return c.QuadPart * 1e3 / f.QuadPart; }
static long peak_kb(void) { PROCESS_MEMORY_COUNTERS u; K32GetProcessMemoryInfo(GetCurrentProcess(), &u, sizeof u); return (long)(u.PeakWorkingSetSize / 1024); }
static void no_display(void) { if (!getenv("SDL_VIDEODRIVER")) _putenv_s("SDL_VIDEODRIVER", "dummy"); }
#else
static double ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static long peak_kb(void) { struct rusage u; getrusage(RUSAGE_SELF, &u); return u.ru_maxrss; }
static void no_display(void) { setenv("SDL_VIDEODRIVER", "dummy", 0); }
#endif
static int render(void) {
    const gv_display_list *dl = gv_glon_host_display(h);
    return !dl || b->begin_frame(b) != 0 || b->draw(b, dl) != 0 || b->end_frame(b) != 0 ? -1 : 0;
}
static int pump(void) {
    gv_event e; int rc = 0;
    while (b->poll_event(b, &e) > 0) if (gv_glon_host_dispatch(h, &e) != 0) rc = -1;
    return rc;
}
static int click(const char *caption) {
    for (int i = 1; i <= v->count; i++) {
        gv_node *n = gv_view_node(v, i);
        gv_rect r;
        if (!n || n->type != GV_NODE_TEXT || !n->text || strcmp(n->text, caption)) continue;
        if (v->layout_dirty) gv_view_layout(v);
        if (gv_view_visible_rect(v, i, &r) != 0) continue;
        SDL_Event e; memset(&e, 0, sizeof e);
        e.type = SDL_MOUSEMOTION; e.motion.x = r.x + r.w / 2; e.motion.y = r.y + r.h / 2; SDL_PushEvent(&e);
        memset(&e, 0, sizeof e);
        e.type = SDL_MOUSEBUTTONDOWN; e.button.button = SDL_BUTTON_LEFT; e.button.state = SDL_PRESSED;
        e.button.x = r.x + r.w / 2; e.button.y = r.y + r.h / 2; SDL_PushEvent(&e);
        e.type = SDL_MOUSEBUTTONUP; e.button.state = SDL_RELEASED; SDL_PushEvent(&e);
        double t0 = ms(); int rc = pump(); double t1 = ms(); rc |= render();
        printf("TIME %s %.1f draw %.1f\n", caption, t1 - t0, ms() - t1);
        return rc;
    }
    printf("FAIL no button %s\n", caption);
    return -1;
}
static void show(const char *mode) {
    static const char *names[] = { "source", "surface", "perimeter", "tl", "tr", "bl", "br", "code", "status", "fg", "inner", "hash", "codehash" };
    static char s[70000]; char expr[160];
    for (size_t i = 0; i < sizeof names / sizeof *names; i++) {
        snprintf(expr, sizeof expr, "face/value ui/face '%s", names[i]);
        if (!strcmp(names[i], "status")) snprintf(expr, sizeof expr, "face/text ui/face 'status");
        if (!strcmp(names[i], "hash")) snprintf(expr, sizeof expr, "test/r: s/from-int test/hash cv/border-list test/inner");
        if (!strcmp(names[i], "inner")) snprintf(expr, sizeof expr, "test/r: s/from-int test/inner");
        if (!strcmp(names[i], "codehash")) snprintf(expr, sizeof expr, "test/r: s/from-int test/hash cv/codes cv/perimeter");
        if (!strncmp(expr, "test/r:", 7)) {           /* worked out in a run, then read */
            if (gv_glon_host_run(h, expr) != 0) printf("FAIL %s\n", expr);
            snprintf(expr, sizeof expr, "test/r");
        }
        s[0] = 0;
        if (gv_glon_host_text(h, expr, s, sizeof s) != 0) printf("FAIL %s\n", expr);
        printf("GUI %s %s %s\n", mode, names[i], s);
    }
}
/* a step of the model: the best of 5 runs */
static void step(const char *name, const char *expr) {
    double best = 1e30;
    for (int i = 0; i < 5; i++) {
        double t = ms();
        if (gv_glon_host_run(h, expr) != 0) { printf("FAIL %s\n", expr); return; }
        t = ms() - t; if (t < best) best = t;
    }
    printf("STEP %s %.2f\n", name, best);
}
static int other_foreground(const char *fg, const char *mode) {   /* as the drop-down does */
    char e[200]; snprintf(e, sizeof e, "face/set-value ui/face 'fg \"%s\" ui/fg: %s ui/process widget/flush", fg, fg);
    int rc = gv_glon_host_run(h, e) | gv_glon_host_deliver(h) | click("Freeman Chain Code");
    show(mode);
    return rc;
}
static void png(const char *prefix, const char *name) {
    char p[1024]; snprintf(p, sizeof p, "%s-%s.png", prefix, name);
    if (gv_backend_sdl_save_png(b, p) != 0) printf("FAIL cannot write %s\n", p);
}
int main(int argc, char **argv) {
    if (argc < 4) return 2;
    const char *prefix = argc > 4 ? argv[4] : NULL;
    no_display();
    double t0 = ms();
    v = gv_view_new(840, 610);
    gv_backend_config c; memset(&c, 0, sizeof c); c.width = 840; c.height = 610; c.title = "contour"; c.headless = 1;
    b = gv_backend_sdl();
    if (!v || !b || b->init(b, &c) != 0 || b->create_window(b, 840, 610, c.title) != 0) { printf("FAIL no window\n"); return 1; }
    h = gv_glon_host_new(v, b);
    if (!h || gv_glon_host_load_vocab_vid_app(h, argv[1], argv[2]) != 0 || gv_glon_host_build_app(h, NULL) != 0 ||
        gv_glon_host_bind(h) != 0 || render() != 0) { printf("FAIL the application did not start\n"); return 1; }
    printf("TIME start %.1f\n", ms() - t0);
    printf("CODE_FREE %ld\n", (long)R0S1_CODE_LIMIT - (long)(M[RV_DSLIM] - R0S1_DS_GUARD));
    char expr[1200];
    snprintf(expr, sizeof expr, "face/set-text ui/face 'file \"%s\" widget/flush", argv[3]);
    int rc = gv_glon_host_run(h, expr) | gv_glon_host_deliver(h);
    rc |= click("Load");                    /* white on black, foreground 1, as RedCV's Load */
    rc |= click("Freeman Chain Code"); show("WB1"); if (prefix) png(prefix, "wb");
    rc |= other_foreground("0", "WB0");
    rc |= click("B&W");
    rc |= click("Freeman Chain Code"); show("BW0"); if (prefix) png(prefix, "bw");
    rc |= other_foreground("1", "BW1");
    rc |= click("W&B");
    step("convert", "cv/convert 1");
    step("binary-and-count", "cv/threshold cv/bw cv/bin cv/n 0 1 0");
    step("left", "cv/left-pixel cv/bin cv/w cv/h 1");
    step("right", "cv/right-pixel cv/bin cv/w cv/h 1");
    step("up", "cv/up-pixel cv/bin cv/w cv/h 1");
    step("down", "cv/down-pixel cv/bin cv/w cv/h 1");
    step("border", "cv/border cv/bin cv/w cv/h 1 cv/border-list");
    step("trace", "cv/codes!");
    for (int i = 0; i < 2; i++) { rc |= click("W&B"); rc |= click("Freeman Chain Code"); }
    show("WB1");
    printf("MAXRSS_KB %ld\n", peak_kb());
    printf("%s\n", rc ? "FAIL an event failed" : "DONE");
    return rc != 0;
}

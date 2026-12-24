/* tests/gui.h -- drive an application through the unmodified host as a user
 * does, and time it: shared by gui_test.c and hough_test.c.  SDL's dummy
 * driver unless SDL_VIDEODRIVER is set.  Test programs only. */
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
/* the window's clock, until the application has no work left: the program's own
 * loop (view/tests/glon_demo.c) without its waiting */
static double longest_turn;
static int no_settle, is_hough;
static int settle(void) {
    if (no_settle) return 0;
    char s[32]; int rc = 0;
    for (;;) {
        s[0] = '0'; s[1] = 0;
        if (gv_glon_host_text(h, "s/from-int ui/busy", s, sizeof s) != 0 || !atoi(s)) return rc;
        double t = ms();
        rc |= gv_glon_host_tick(h);
        t = ms() - t; if (t > longest_turn) longest_turn = t;
        rc |= pump();
    }
}
/* a click on a button, for the next pump */
static int push(const char *caption) {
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
        return 0;
    }
    printf("FAIL no button %s\n", caption);
    return -1;
}
static int click(const char *caption) {
    if (push(caption) != 0) return -1;
    double t0 = ms(); int rc = pump(); rc |= settle(); double t1 = ms(); rc |= render();
    printf("TIME %s %.1f draw %.1f\n", caption, t1 - t0, ms() - t1);
    return rc;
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
static void png(const char *prefix, const char *name) {
    char p[1024]; snprintf(p, sizeof p, "%s-%s.png", prefix, name);
    if (gv_backend_sdl_save_png(b, p) != 0) printf("FAIL cannot write %s\n", p);
}
static int start(const char *root, const char *app, int w, int hh) {
    no_display();
    double t0 = ms();
    v = gv_view_new(w, hh);
    gv_backend_config c; memset(&c, 0, sizeof c); c.width = w; c.height = hh; c.title = "RedCV"; c.headless = 1;
    b = gv_backend_sdl();
    if (!v || !b || b->init(b, &c) != 0 || b->create_window(b, w, hh, c.title) != 0) { printf("FAIL no window\n"); return 1; }
    h = gv_glon_host_new(v, b);
    if (!h || gv_glon_host_load_vocab_vid_app(h, root, app) != 0 || gv_glon_host_build_app(h, NULL) != 0 ||
        gv_glon_host_bind(h) != 0 || render() != 0 || settle() != 0) { printf("FAIL the application did not start\n"); return 1; }
    printf("TIME start %.1f\n", ms() - t0);
    printf("CODE_FREE %ld\n", (long)R0S1_CODE_LIMIT - (long)(M[RV_DSLIM] - R0S1_DS_GUARD));
    return 0;
}

/* eval_test.c -- drive an application in the unmodified host, from commands on
 * standard input.  A test program only.
 *
 *     eval_test ROOT APP WIDTH HEIGHT < commands
 *
 *   run EXPR      evaluate, then draw        text EXPR   print its text
 *   button TEXT   a real mouse click on the item with that text
 *   mouse X Y     the same at a place        tick        the window's clock
 *   sleep MS                                 shot FILE   save the window
 *   time EXPR     evaluate once and print the milliseconds
 *   peak          print the peak memory, KB */
#define _POSIX_C_SOURCE 200809L
#include "gv_glon_host.h"
#include "gv_view.h"
#include "gv_backend.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>

static gv_view *v; static gv_backend *b; static gv_glon_host *h;
static double ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static void render(void) {
    const gv_display_list *dl = gv_glon_host_display(h);
    if (!dl || b->begin_frame(b) != 0 || b->draw(b, dl) != 0 || b->end_frame(b) != 0) puts("FAIL render");
}
static void mouse(int x, int y) {
    SDL_Event e; memset(&e, 0, sizeof e);
    e.type = SDL_MOUSEMOTION; e.motion.x = x; e.motion.y = y; SDL_PushEvent(&e);
    memset(&e, 0, sizeof e);
    e.type = SDL_MOUSEBUTTONDOWN; e.button.button = SDL_BUTTON_LEFT; e.button.state = SDL_PRESSED;
    e.button.x = x; e.button.y = y; SDL_PushEvent(&e);
    e.type = SDL_MOUSEBUTTONUP; e.button.state = SDL_RELEASED; SDL_PushEvent(&e);
    gv_event g;
    while (b->poll_event(b, &g) > 0) if (gv_glon_host_dispatch(h, &g) != 0) puts("FAIL event");
    render();
}
static void button(const char *t) {
    for (int i = 1; i <= v->count; i++) {
        gv_node *n = gv_view_node(v, i); gv_rect r;
        if (!n || n->type != GV_NODE_TEXT || !n->text || strcmp(n->text, t)) continue;
        if (v->layout_dirty) gv_view_layout(v);
        if (gv_view_visible_rect(v, i, &r) == 0) { mouse(r.x + r.w / 2, r.y + r.h / 2); return; }
    }
    printf("FAIL no item %s\n", t);
}
int main(int argc, char **argv) {
    if (argc < 5) return 2;
    setenv("SDL_VIDEODRIVER", "dummy", 0);
    int w = atoi(argv[3]), ht = atoi(argv[4]);
    double t0 = ms();
    v = gv_view_new(w, ht); b = gv_backend_sdl();
    gv_backend_config c; memset(&c, 0, sizeof c); c.width = w; c.height = ht; c.title = "test";
    if (!v || !b || b->init(b, &c) || b->create_window(b, w, ht, "test")) return puts("FAIL window"), 1;
    h = gv_glon_host_new(v, b);
    if (!h || gv_glon_host_load_vocab_vid_app(h, argv[1], argv[2]) || gv_glon_host_build_app(h, NULL) || gv_glon_host_bind(h))
        return puts("FAIL start"), 1;
    render();
    fprintf(stderr, "started in %.0f ms\n", ms() - t0);
    static char s[1 << 16], out[1 << 16];
    while (fgets(s, sizeof s, stdin)) {
        s[strcspn(s, "\r\n")] = 0;
        char *a = strchr(s, ' '); if (a) *a++ = 0; else a = "";
        if (!strcmp(s, "run")) { if (gv_glon_host_run(h, a) || gv_glon_host_deliver(h)) printf("FAIL %s\n", a); render(); }
        else if (!strcmp(s, "text")) { out[0] = 0; puts(gv_glon_host_text(h, a, out, sizeof out) ? "FAIL text" : out); }
        else if (!strcmp(s, "time")) { double t = ms(); int rc = gv_glon_host_run(h, a); printf("%s%.2f\n", rc ? "FAIL " : "", ms() - t); }
        else if (!strcmp(s, "button")) button(a);
        else if (!strcmp(s, "mouse")) { int x = 0, y = 0; sscanf(a, "%d %d", &x, &y); mouse(x, y); }
        else if (!strcmp(s, "tick")) { if (gv_glon_host_tick(h)) puts("FAIL tick"); render(); }
        else if (!strcmp(s, "sleep")) SDL_Delay((Uint32)atoi(a));
        else if (!strcmp(s, "shot")) { render(); if (gv_backend_sdl_save_png(b, a)) puts("FAIL shot"); }
        else if (!strcmp(s, "peak")) { struct rusage u; getrusage(RUSAGE_SELF, &u); printf("%ld\n", u.ru_maxrss); }
        fflush(stdout);
    }
    return 0;
}

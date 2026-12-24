/* tests/turns_test.c -- does the window answer while an application works?
 *
 *   turns_test ROOT APP IMAGE.pgm      (APP: build/hough_test.glon or build/contour_test.glon)
 *
 * Runs the program's own loop (view/tests/glon_demo.c: events, view-tick at
 * most every 500 ms, redraw, 10 ms rest) and prints how long the work takes
 * by the clock and the longest time between two looks at the mouse.  Then it
 * presses buttons in the middle of the work and checks that the end is the
 * same as when they are pressed one after the other.  Test program only. */
#include "gui.h"

static double last_tick, last_look, longest, began;
static int text(const char *expr, char *s, int cap) { s[0] = 0; return gv_glon_host_text(h, expr, s, (size_t)cap); }
static int busy(void) { char s[32]; return text("s/from-int ui/busy", s, sizeof s) == 0 && atoi(s); }
static int once(void) {                             /* one round of the program's loop */
    double t = ms();
    if (last_look && t - last_look > longest) longest = t - last_look;
    last_look = t;
    int rc = pump();
    if (ms() - last_tick >= 500) { last_tick = ms(); rc |= gv_glon_host_tick(h); }
    rc |= render();
    SDL_Delay(10);
    return rc;
}
/* rounds until the work ends, or for so many ms */
static int run(const char *what, double limit) {
    double t0 = ms(); int rc = 0;
    while (busy() && (!limit || ms() - t0 < limit)) rc |= once();
    if (last_look && ms() - last_look > longest) longest = ms() - last_look;    /* the last round's */
    if (what) printf("TURNS %s: %.0f ms by the clock, at most %.0f ms without a look at the mouse\n", what, ms() - began, longest);
    return rc;
}
static int press(const char *caption) {
    longest = 0; last_look = began = ms();
    int rc = push(caption) | pump() | render();
    if (ms() - last_look > longest) longest = ms() - last_look;
    return rc | once();
}
static void state(char *s, int cap) {
    /* what is on show: every field, and a hash of the drawing commands and pixels */
    static const char *hough[] = { "file", "thresh", "count", "contrast", 0 }, *contour[] = { "source", "surface", "perimeter", "tl", "br", 0 };
    char e[80], t[400]; int n = 0;
    s[0] = 0;
    for (const char **f = is_hough ? hough : contour; *f; f++) {
        snprintf(e, sizeof e, "face/value ui/face '%s", *f);
        text(e, t, sizeof t);
        n += snprintf(s + n, (size_t)(cap - n), "%s|", t);
    }
    for (int i = 1; i <= v->count; i++) {
        gv_node *d = gv_view_node(v, i);
        if (!d || d->type != GV_NODE_CUSTOM || !d->draw_list.count) continue;
        unsigned hash = 5381;
        for (int k = 0; k < (int)d->draw_list.count; k++) {
            const gv_cmd *c = &d->draw_list.cmds[k];
            hash = hash * 33 + (unsigned)c->rect.x; hash = hash * 33 + (unsigned)c->rect.y;
            hash = hash * 33 + (unsigned)c->rect.w; hash = hash * 33 + (unsigned)c->rect.h;
            hash = hash * 33 + c->color.r; hash = hash * 33 + c->color.g;
        }
        int w = 0, hh = 0;
        const uint32_t *p = gv_view_surface(v, i, &w, &hh);
        for (long k = 0; k < (long)w * hh; k++) hash = hash * 33 + p[k];
        n += snprintf(s + n, (size_t)(cap - n), " %d:%d:%x", i, (int)d->draw_list.count, hash);
    }
}
static int set(int thresh) {
    char e[200];
    snprintf(e, sizeof e, "face/set-text ui/face 'thresh \"%d\" ui/thresh: %d face/set-text ui/face 'contrast \"1\" ui/contrast: 1 widget/flush", thresh, thresh);
    return gv_glon_host_run(h, e) | gv_glon_host_deliver(h);
}
static char want[4000], got[4000];
static int same(const char *what) {
    state(got, sizeof got);
    int ok = !strcmp(want, got);
    printf("%s %s\n", ok ? "ok  " : "FAIL", what);
    if (!ok) printf("  wanted %.600s\n  got    %.600s\n", want, got);
    return !ok;
}
int main(int argc, char **argv) {
    if (argc < 4) return 2;
    is_hough = strstr(argv[2], "hough") != NULL;
    no_settle = 1;
    setvbuf(stdout, NULL, _IOLBF, 0);
    if (start(argv[1], argv[2], 930, 610)) return 1;
    began = ms();
    int rc = run("the first image", 0);
    char e[1200];
    snprintf(e, sizeof e, "face/set-text ui/face 'file \"%s\" widget/flush", argv[3]);
    rc |= gv_glon_host_run(h, e) | gv_glon_host_deliver(h);
    rc |= press("Load"); rc |= run("Load", 0);
    if (is_hough) {
        rc |= press("Get Lines"); rc |= run("Get Lines at 32", 0);
        rc |= set(52); rc |= press("+8"); rc |= run("Get Lines at 60", 0);
        rc |= press("+5"); rc |= run("contrast", 0);
        state(want, sizeof want);
        printf("  %.200s\n", want);
        for (int part = 300; part <= 2700; part *= 3) {
            rc |= set(52);
            rc |= press("Load"); rc |= run(NULL, part);
            rc |= press("+8"); rc |= press("+5"); rc |= press("Get Lines"); rc |= run(NULL, part); rc |= press("Get Lines"); rc |= run(NULL, 0);
            char what[80]; snprintf(what, sizeof what, "pressed %d ms into a load", part);
            /* before the votes are in there is nothing to find lines in */
            char c[40]; text("face/value ui/face 'count", c, sizeof c);
            if (!c[0]) { rc |= press("Get Lines"); rc |= run(NULL, 0); }
            rc |= same(what);
        }
        for (int part = 100; part <= 300; part *= 3) {
            rc |= press("-8"); rc |= run(NULL, part);
            rc |= press("-5"); rc |= run(NULL, part);
            rc |= press("+8"); rc |= press("+5"); rc |= run(NULL, 0);
            char what[80]; snprintf(what, sizeof what, "pressed %d ms into finding lines", part);
            rc |= same(what);
        }
    } else {
        rc |= press("Freeman Chain Code"); rc |= run("Freeman Chain Code", 0);
        state(want, sizeof want);
        for (int part = 20; part <= 1000; part *= 3) {
            rc |= press("Load"); rc |= run(NULL, part);
            rc |= press("Freeman Chain Code"); rc |= run(NULL, part);
            rc |= press("W&B"); rc |= press("Freeman Chain Code"); rc |= run(NULL, 0);
            char what[80]; snprintf(what, sizeof what, "pressed %d ms into a load", part);
            rc |= same(what);
        }
    }
    printf("%s\n", rc ? "FAIL" : "DONE");
    return rc != 0;
}

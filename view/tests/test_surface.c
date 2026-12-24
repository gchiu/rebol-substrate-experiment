/* tests/test_surface.c -- pixel surfaces (PIXEL-SURFACE.md): transfer, formats,
 * bounds, refusals, broken batches, lifetime, the collector and drawing,
 * through the host, the desktop libraries and the SDL backend (dummy driver).
 *
 *   test_surface ROOT */
#define _POSIX_C_SOURCE 200809L
#include "gv_glon_host.h"
#include "gv_view.h"
#include "gv_backend.h"
#include "r0_s1.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures, checks;
#define CHECK(c) do { checks++; if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } } while (0)

static gv_view *v;
static gv_backend *b;
static gv_glon_host *h;
static gv_node_id node;                 /* the View node of Glon's n */
static int errors(void) { int t, c, e; gv_glon_host_f1b_stats(h, &t, &c, &e); return e; }
/* run, and give the host the batch; answers what the application then heard */
static const char *heard;
static int run(const char *s) {
    static char said[64];
    int rc = gv_glon_host_run(h, "said: \"\"") | gv_glon_host_run(h, s) | gv_glon_host_run(h, "widget/flush") | gv_glon_host_deliver(h);
    rc |= gv_glon_host_tick(h);
    said[0] = 0;
    gv_glon_host_text(h, "said", said, sizeof said);
    heard = said;
    return rc;
}
static uint32_t at(int x, int y) {
    int w = 0, hh = 0;
    uint32_t *p = gv_view_surface(v, node, &w, &hh);
    return p && x < w && y < hh ? p[y * w + x] : 0xDEADBEEF;
}
static int all(uint32_t want) {
    int w = 0, hh = 0;
    uint32_t *p = gv_view_surface(v, node, &w, &hh);
    for (long i = 0; p && i < (long)w * hh; i++) if (p[i] != want) return 0;
    return p != NULL;
}
/* a transfer that must be refused for a reason and change nothing */
static void refused(const char *args, const char *why) {
    char s[400], want[64];
    CHECK(run("view/surface n 4 3 view/pixels n 0 0 4 3 2 mk-string [ 7 ] 0 0 0 \"\"") == 0 && all(0xFF070707));
    snprintf(s, sizeof s, "view/pixels %s", args);
    CHECK(run(s) == 0);
    snprintf(want, sizeof want, "|%s", why);
    if (!strstr(heard, want)) { failures++; fprintf(stderr, "FAIL %s: heard \"%s\", not %s\n", args, heard, why); }
    checks++;
    CHECK(all(0xFF070707));
}
static uint32_t *shot; static int shot_w, shot_h;
static int draw(void) {                 /* what the window shows */
    char p[1024], err[200];
    const char *dir = getenv("TMPDIR") ? getenv("TMPDIR") : getenv("TEMP") ? getenv("TEMP") : "/tmp";
    snprintf(p, sizeof p, "%.900s/test_surface.png", dir);
    free(shot); shot = NULL;
    uint8_t *px = NULL;
    if (b->begin_frame(b) || b->draw(b, gv_glon_host_display(h)) || b->end_frame(b) || gv_backend_sdl_save_png(b, p) ||
        b->decode_image(b, p, &px, &shot_w, &shot_h, err, sizeof err)) return -1;
    remove(p);
    shot = (uint32_t *)(void *)px;
    return 0;
}
static uint32_t screen(int x, int y) {
    gv_rect r;
    if (gv_view_screen_rect(v, node, &r) != 0 || !shot) return 0xDEADBEEF;
    return shot[(r.y + y) * shot_w + r.x + x];
}

int main(int argc, char **argv) {
    const char *root = argc > 1 ? argv[1] : "..";
#ifdef _WIN32
    if (!getenv("SDL_VIDEODRIVER")) _putenv_s("SDL_VIDEODRIVER", "dummy");
#else
    setenv("SDL_VIDEODRIVER", "dummy", 0);
#endif
    v = gv_view_new(300, 200);
    gv_backend_config c; memset(&c, 0, sizeof c); c.width = 300; c.height = 200; c.title = "surface"; c.headless = 1;
    b = gv_backend_sdl();
    if (b->init(b, &c) || b->create_window(b, 300, 200, c.title)) return 1;
    h = gv_glon_host_new(v, b);
    if (gv_glon_host_load_vocab_vid_app(h, root, "view/tests/fixtures/surface_app.glon") || gv_glon_host_build_app(h, NULL) ||
        gv_glon_host_bind(h)) { fprintf(stderr, "FAIL the application did not start\n"); return 1; }
    for (int i = 1; i <= v->count; i++) if (gv_view_node(v, i) && gv_view_node(v, i)->type == GV_NODE_CUSTOM) node = i;
    CHECK(node != 0);

    /* a new surface is transparent; the order of commands and transfers is kept */
    CHECK(run("view/surface n 4 3") == 0 && all(0));
    CHECK(run("view/surface n 2 2 view/pixels n 0 0 2 2 2 mk-string [ 1 2 3 4 ] 0 1 2 \"\"") == 0);
    CHECK(at(0, 0) == 0xFF010101 && at(1, 0) == 0xFF020202 && at(0, 1) == 0xFF030303 && at(1, 1) == 0xFF040404 && !heard[0]);
    CHECK(run("view/pixels n 0 0 2 2 2 mk-string [ 9 9 9 9 ] 0 1 2 \"\" view/surface n 2 2") == 0 && all(0));
    CHECK(run("view/pixels n 0 0 1 1 2 mk-string [ 5 ] 0 1 1 \"\" view/pixels n 0 0 1 1 2 mk-string [ 6 ] 0 1 1 \"\"") == 0 && at(0, 0) == 0xFF060606);
    /* formats; alpha is multiplied in, and replaces */
    CHECK(run("view/pixels n 0 0 2 2 1 mk-string [ 4278255360 2164195328 4294967295 0 ] 0 1 2 \"\"") == 0);
    CHECK(at(0, 0) == 0xFF00FF00 && at(1, 0) == 0x80800000 && at(0, 1) == 0xFFFFFFFF && at(1, 1) == 0);
    CHECK(run("view/pixels n 0 0 2 2 3 mk-string [ 0 1 2 0 ] 0 1 2 mk-string [ 0 4278190335 4294901760 ]") == 0);
    CHECK(at(0, 0) == 0 && at(1, 0) == 0xFF0000FF && at(0, 1) == 0xFFFF0000 && at(1, 1) == 0);
    /* a part, transposed, mirrored, every second one, one cell for all */
    CHECK(run("view/surface n 3 2 m: mk-string [ 1 2 3 4 5 6 ] view/pixels n 1 1 2 1 2 m 4 1 3 \"\"") == 0);
    CHECK(at(0, 0) == 0 && at(0, 1) == 0 && at(1, 1) == 0xFF050505 && at(2, 1) == 0xFF060606);
    CHECK(run("view/surface n 2 3 view/pixels n 0 0 2 3 2 m 0 3 1 \"\"") == 0);
    CHECK(at(0, 0) == 0xFF010101 && at(1, 0) == 0xFF040404 && at(0, 2) == 0xFF030303 && at(1, 2) == 0xFF060606);
    CHECK(run("view/surface n 3 2 view/pixels n 0 0 3 2 2 m 5 -1 -3 \"\"") == 0);
    CHECK(at(0, 0) == 0xFF060606 && at(2, 0) == 0xFF040404 && at(2, 1) == 0xFF010101);
    CHECK(run("view/surface n 3 1 view/pixels n 0 0 3 1 2 m 0 2 0 \"\"") == 0 && at(1, 0) == 0xFF030303 && at(2, 0) == 0xFF050505);

    /* refused whole */
    refused("n 0 0 4 3 2 mk-string [ 1 2 3 ] 0 1 4 \"\"", "outside-cells");
    refused("n 0 0 2 1 2 mk-string [ 1 2 3 ] 2 1 1 \"\"", "outside-cells");
    refused("n 0 0 2 1 2 mk-string [ 1 2 3 ] 0 -1 1 \"\"", "outside-cells");
    refused("n 0 0 1 1 2 mk-string [ 1 2 3 ] -1 1 1 \"\"", "outside-cells");
    refused("n 0 0 1 1 2 \"\" 0 1 1 \"\"", "outside-cells");
    refused("n 0 0 4 3 2 mk-string [ 1 2 3 ] 0 288230376151711743 288230376151711743 \"\"", "outside-cells");
    refused("n 0 0 4 3 2 mk-string [ 1 2 3 ] 288230376151711743 1 1 \"\"", "outside-cells");
    refused("n 1 0 4 1 2 mk-string [ 1 ] 0 0 0 \"\"", "outside-surface");
    refused("n -1 0 1 1 2 mk-string [ 1 ] 0 0 0 \"\"", "outside-surface");
    refused("n 0 3 1 1 2 mk-string [ 1 ] 0 0 0 \"\"", "outside-surface");
    refused("n 288230376151711743 0 1 1 2 mk-string [ 1 ] 0 0 0 \"\"", "outside-surface");
    refused("n 0 0 288230376151711743 1 2 mk-string [ 1 ] 0 0 0 \"\"", "outside-surface");
    refused("n 0 0 0 1 2 mk-string [ 1 ] 0 0 0 \"\"", "bad-size");
    refused("n 0 0 1 -1 2 mk-string [ 1 ] 0 0 0 \"\"", "bad-size");
    refused("n 0 0 1 1 4 mk-string [ 1 ] 0 0 0 \"\"", "bad-format");
    refused("n 0 0 1 1 3 mk-string [ 0 ] 0 0 0 \"\"", "bad-format");
    refused("n 0 0 1 1 2 mk-string [ 0 ] 0 0 0 \"x\"", "bad-format");
    refused("n 0 0 3 1 2 mk-string [ 1 2 256 ] 0 1 0 \"\"", "bad-value");
    refused("n 0 0 3 1 2 mk-string [ 1 2 -1 ] 0 1 0 \"\"", "bad-value");
    refused("n 0 0 3 1 1 mk-string [ 1 2 4294967296 ] 0 1 0 \"\"", "bad-value");
    refused("n 0 0 3 1 3 mk-string [ 0 1 2 ] 0 1 0 mk-string [ 1 2 ]", "bad-value");
    refused("n 0 0 2 1 3 mk-string [ 0 0 ] 0 1 0 mk-string [ 1 -2 ]", "bad-value");
    refused("99999 0 0 1 1 2 mk-string [ 1 ] 0 0 0 \"\"", "no-surface");
    refused("-1 0 0 1 1 2 mk-string [ 1 ] 0 0 0 \"\"", "no-surface");
    refused("box-node 0 0 1 1 2 mk-string [ 1 ] 0 0 0 \"\"", "no-surface");
    /* surfaces that cannot be: the one there stays; the rest of the batch goes on, the first refusal is heard */
    CHECK(run("view/surface n 8193 1 view/surface n 3 0") == 0 && strstr(heard, "|too-large") && all(0xFF070707));
    CHECK(run("view/surface n 3 0 view/pixels n 0 0 1 1 2 mk-string [ 8 ] 0 0 0 \"\"") == 0 && strstr(heard, "|bad-size") && at(0, 0) == 0xFF080808);
    CHECK(run("view/surface n 4097 4096") == 0 && strstr(heard, "|too-large"));
    CHECK(run("view/surface box-node 1 1") == 0 && strstr(heard, "|no-surface"));
    CHECK(errors() == 0);

    /* the collector: nothing but the batch holds these strings */
    CHECK(run("view/surface n 100 100 view/pixels n 0 0 100 100 3 grown 10000 0 1 100 mk-string [ 1 4278190335 ] junk 300") == 0);
    CHECK(all(0xFF0000FF) && r0_s1_gc_count() > 0);

    /* drawing: exact squares, in order, and without a surface nothing */
    CHECK(run("view/draw-clear n view/draw-rect n 0 0 60 40 255 255 255 255 view/surface n 3 2"
              " view/pixels n 0 0 3 2 3 mk-string [ 0 1 2 1 2 0 ] 0 1 3 mk-string [ 0 4278190335 4294901760 ]"
              " view/draw-surface n 6 4 48 32 view/draw-rect n 30 10 4 4 0 0 0 255") == 0 && draw() == 0);
    uint32_t want[3] = { 0xFFFFFFFF, 0xFF0000FF, 0xFFFF0000 }; int cells[6] = { 0, 1, 2, 1, 2, 0 }, wrong = 0;
    for (int y = 0; y < 40; y++) for (int x = 0; x < 60; x++) {
        uint32_t w = want[0];
        if (x >= 6 && x < 54 && y >= 4 && y < 36) w = want[cells[(y - 4) / 16 * 3 + (x - 6) / 16]];
        if (x >= 30 && x < 34 && y >= 10 && y < 14) w = 0xFF000000;
        wrong += screen(x, y) != w;
    }
    CHECK(wrong == 0);
    CHECK(run("view/pixels n 1 1 1 1 2 mk-string [ 0 ] 0 0 0 \"\"") == 0 && draw() == 0 && screen(24, 24) == 0xFF000000);
    CHECK(run("view/surface n 0 0") == 0 && !gv_view_surface(v, node, NULL, NULL) && draw() == 0 && screen(24, 24) == 0xFFFFFFFF && screen(31, 11) == 0xFF000000);
    CHECK(run("view/surface n 2 2 view/draw-clear n view/pixels n 0 0 1 1 2 mk-string [ 9 ] 0 0 0 \"\"") == 0 && at(0, 0) == 0xFF090909);

    /* lifetime: with the node */
    CHECK(v->surface_pixels == 4);
    CHECK(run("view/destroy n") == 0 && v->surface_pixels == 0 && draw() == 0);
    CHECK(run("view/create n box-node 9 0 0 60 40 1 1 0 0 view/surface n 5 5 view/surface n 6 6") == 0 && v->surface_pixels == 36);

    /* a chunk that is neither a string nor a transfer: the whole batch goes */
    const char *broken[] = {
        "[ ]", "[ 1 2 3 ]", "reduce [ 2 n 0 0 1 1 2 \"a\" 0 0 0 \"\" ]", "reduce [ 1 n 0 0 1 1 2 7 0 0 0 \"\" ]",
        "reduce [ 1 n 0 0 1 1 2 \"a\" 0 0 0 0 ]", "reduce [ 1 n 0 \"0\" 1 1 2 \"a\" 0 0 0 \"\" ]", "reduce [ 1 n 0 0 1 1 2 \"a\" 0 0 0 \"\" 0 ]", "5" };
    for (int i = 0; i < 8; i++) {
        char s[300];
        snprintf(s, sizeof s, "view/surface n 1 1 view/draw-clear n v/sealed: reduce [ %s v/sealed ]", broken[i]);
        CHECK(gv_glon_host_run(h, s) == 0 && gv_glon_host_run(h, "widget/flush") == 0 && gv_glon_host_deliver(h) != 0);
        CHECK(errors() == i + 1 && v->surface_pixels == 36);
    }
    gv_glon_host_free(h);
    gv_view_free(v);
    free(shot);
    b->destroy(b);
    printf("%s: pixel surfaces, %d checks, %d failed\n", failures ? "FAILED" : "PASS", checks, failures);
    return failures != 0;
}

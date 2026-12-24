/* tests/gui_test.c -- drive the contour application through the unmodified
 * host as a user does: load, press the buttons, read the fields; time each.
 *
 *   gui_test ROOT APP IMAGE.pgm [PNG_PREFIX]      (APP: build/contour_test.glon)
 *
 * Prints "GUI name value" lines for tests/parity.py and TIME lines.
 * Test program only. */
#include "gui.h"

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
static int other_foreground(const char *fg, const char *mode) {   /* as the drop-down does */
    char e[200]; snprintf(e, sizeof e, "face/set-value ui/face 'fg \"%s\" ui/fg: %s ui/process widget/flush", fg, fg);
    int rc = gv_glon_host_run(h, e) | gv_glon_host_deliver(h) | click("Freeman Chain Code");
    show(mode);
    return rc;
}
int main(int argc, char **argv) {
    if (argc < 4) return 2;
    const char *prefix = argc > 4 ? argv[4] : NULL;
    if (start(argv[1], argv[2], 840, 610)) return 1;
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

/* tests/hough_test.c -- drive the line detection application through the
 * unmodified host as a user does, and time it.
 *
 *   hough_test ROOT APP IMAGE.pgm [PNG_PREFIX]     (APP: build/hough_test.glon)
 *
 * Prints "GUI name value" lines for tests/hough_parity.py.  Test program only. */
#include "gui.h"

static void say(const char *name, const char *expr) {
    static char s[400000];
    if (gv_glon_host_run(h, expr) != 0) { printf("FAIL %s\n", expr); return; }
    s[0] = 0;
    if (gv_glon_host_text(h, "test/r", s, sizeof s) != 0) printf("FAIL %s\n", name);
    printf("GUI %s %s\n", name, s);
}
static int lines(const char *limit) {
    char e[200]; static char s[400];
    snprintf(e, sizeof e, "face/set-text ui/face 'thresh \"%s\" ui/thresh: %s widget/flush", limit, limit);
    int rc = gv_glon_host_run(h, e) | gv_glon_host_deliver(h) | click("Get Lines");
    gv_glon_host_text(h, "face/value ui/face 'count", s, sizeof s);
    int n = atoi(s);
    printf("GUI lines %s %d", limit, n);
    for (int i = 0; i < 4 * n; i += 40) {              /* 40 numbers a time: the host reads short strings */
        static char t[8000];
        snprintf(e, sizeof e, "test/r: \"\" loop/for %d %d func [i] [ test/r: s/+ test/r s/+ \" \" s/from-int cv/at cv/ends i ]",
                 i, i + 40 < 4 * n ? i + 40 : 4 * n);
        t[0] = 0;
        rc |= gv_glon_host_run(h, e);
        rc |= gv_glon_host_text(h, "test/r", t, sizeof t);
        printf("%s", t);
    }
    printf("\n");
    return rc;
}
int main(int argc, char **argv) {
    if (argc < 4) return 2;
    const char *prefix = argc > 4 ? argv[4] : NULL;
    if (start(argv[1], argv[2], 930, 480)) return 1;
    char e[1200];
    snprintf(e, sizeof e, "face/set-text ui/face 'file \"%s\" widget/flush", argv[3]);
    int rc = gv_glon_host_run(h, e) | gv_glon_host_deliver(h);
    rc |= click("Load");
    say("edges", "test/r: s/from-int test/hash cv/edge cv/n");
    say("bw", "test/r: s/from-int test/hash cv/bw cv/n");
    say("size", "test/r: s/+ \"180 \" s/from-int cv/rows");
    say("max", "test/r: s/from-int cv/top");
    say("acc", "test/r: s/from-int test/hash cv/accu cv/cells");
    say("space 1", "test/r: s/from-int test/hash cv/space cv/cells");
    rc |= click("+5");
    if (prefix) { rc |= lines("100"); png(prefix, "100"); }
    say("space 6", "test/r: s/from-int test/hash cv/space cv/cells");
    rc |= lines("60"); rc |= lines("100"); rc |= lines("32");
    if (prefix) { rc |= render(); png(prefix, "32"); }
    step("read", "cv/pgm-row \"1 2 3 \" 0 6 cv/edge 0 3");
    step("convolve", "cv/edges!");
    step("bw", "cv/bw!");
    step("largest", "cv/largest cv/accu cv/cells");
    step("space", "cv/space! 1");
    step("find lines 60", "cv/lines! 60");
    step("transform", "cv/votes!");
    printf("MAXRSS_KB %ld\n", peak_kb());
    printf("%s\n", rc ? "FAIL an event failed" : "DONE");
    return rc != 0;
}

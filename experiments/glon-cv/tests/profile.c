/* tests/profile.c -- where the time of a load and a Get Lines (or of a load
 * and a chain code) goes, event by event, in the unmodified host.
 *
 *   profile ROOT APP IMAGE.pgm BUTTON [FIELD VALUE]...
 *
 * The host is included, not changed: only its call into Glon is wrapped, so
 * that an event's evaluation and the host's own work on the commands it sent
 * are timed apart.  PROFILE_LONG=1 lists the long ones.  Test program only. */
#include "r0_s1_g1a_live.h"
static int timed_event(const char *token, const unsigned char *data, unsigned int n, char *out, int cap, int *len);
#define r0_s1_g1a_live_event_bytes timed_event
#include "../../../view/src/gv_glon_host.c"
#undef r0_s1_g1a_live_event_bytes
#include "gui.h"

typedef struct { char name[40]; int n; double glon, host, longest; } row;
static row rows[64];
static int nrows, open_row = -1, reading;
static double t_open;
static int hough;                                   /* the application has stages */
static row *row_of(const char *name) {
    for (int i = 0; i < nrows; i++) if (!strcmp(rows[i].name, name)) return &rows[i];
    snprintf(rows[nrows].name, sizeof rows[0].name, "%s", name);
    return &rows[nrows++];
}
static void close_row(void) {                       /* the host's part ends here */
    if (open_row >= 0) rows[open_row].host += ms() - t_open;
    open_row = -1;
}
static int number(const char *word) {
    char s[64] = "0";
    reading = 1; gv_glon_host_text(h, word, s, sizeof s); reading = 0;
    return atoi(s);
}
static int timed_event(const char *token, const unsigned char *data, unsigned int n, char *out, int cap, int *len) {
    char name[40];
    close_row();
    snprintf(name, sizeof name, "%s", token);
    /* a step: the stage it works on, or starts */
    int step = h && (!strcmp(token, "next") || (!strcmp(token, "view-tick") && number("ui/busy")));
    if (step && !hough)
        snprintf(name, sizeof name, number("ui/y") < number("cv/h") ? "drawing lines" : "drawing border");
    if (step && hough) {
        int stage = number("ui/stage"), i = number("ui/i"), end = number("ui/end");
        if (i < end) snprintf(name, sizeof name, "stage %d drawing", stage); else snprintf(name, sizeof name, "stage %d", stage + 1);
    }
    row *r = row_of(name);
    long gcs = r0_s1_gc_count();
    double t = ms();
    int rc = r0_s1_g1a_live_event_bytes(token, data, n, out, cap, len);
    double d = ms() - t;
    if (getenv("PROFILE_LONG") && d > 40) printf("  %.0f ms, %ld collections: %s %.12s\n", d, r0_s1_gc_count() - gcs, name, data ? (const char *)data : "");
    r->n++; r->glon += d; if (d > r->longest) r->longest = d;
    open_row = (int)(r - rows); t_open = ms();
    return rc;
}
static void report(const char *what, double total) {
    close_row();
    printf("%s: %.0f ms\n  %-22s %6s %10s %10s %10s\n", what, total, "event", "n", "Glon ms", "host ms", "longest");
    for (int i = 0; i < nrows; i++)
        printf("  %-22s %6d %10.1f %10.1f %10.1f\n", rows[i].name, rows[i].n, rows[i].glon, rows[i].host, rows[i].longest);
    memset(rows, 0, sizeof rows); nrows = 0;
}
int main(int argc, char **argv) {
    if (argc < 5) return 2;
    hough = strstr(argv[2], "hough") != NULL;
    double t = ms();
    if (start(argv[1], argv[2], 930, 610)) return 1;
    report("start", ms() - t);
    char e[1200];
    snprintf(e, sizeof e, "face/set-text ui/face 'file \"%s\" widget/flush", argv[3]);
    int rc = gv_glon_host_run(h, e) | gv_glon_host_deliver(h);
    memset(rows, 0, sizeof rows); nrows = 0; open_row = -1;
    t = ms(); rc |= click("Load"); report("Load", ms() - t);
    for (int i = 5; i + 1 < argc; i += 2) {
        snprintf(e, sizeof e, "face/set-text ui/face '%s \"%s\" ui/%s: %s widget/flush", argv[i], argv[i + 1], argv[i], argv[i + 1]);
        rc |= gv_glon_host_run(h, e) | gv_glon_host_deliver(h);
    }
    memset(rows, 0, sizeof rows); nrows = 0; open_row = -1;
    t = ms(); rc |= click(argv[4]); report(argv[4], ms() - t);
    for (int i = 1; i <= v->count; i++) {
        gv_node *n = gv_view_node(v, i);
        if (n && n->draw_list.count > 100) printf("node %d: %d drawing commands\n", i, (int)n->draw_list.count);
    }
    t = ms(); rc |= render(); printf("redraw: %.1f ms\n", ms() - t);
    return rc != 0;
}

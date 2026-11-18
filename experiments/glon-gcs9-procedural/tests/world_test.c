/* GCS-9 Phase A verifier.
 *
 * Loads the ordinary prelude and the Glon world vocabulary, runs the single
 * high-level grid command for 1, 10 and 100 rooms, and validates the emitted
 * generic descriptor.  This is a test harness, not a production host: the
 * descriptor is read only after the command returns.
 */
#define _POSIX_C_SOURCE 200809L
#include "r0_s1.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/stat.h>

#define H_MAGIC 0
#define H_VERSION 1
#define H_UNITS 2
#define H_NROOMS 3
#define H_NCONN 4
#define H_NCOMP 5
#define H_SPAWN_ROOM 6
#define H_SPAWN_X 7
#define H_SPAWN_Y 8
#define H_SPAWN_Z 9
#define H_SPAWN_YAW 10
#define HEADER_CELLS 11
#define ROOM_CELLS 7
#define CONN_CELLS 7
#define COMP_CELLS 9
#define MAGIC 4609
#define VERSION 1

static char *read_file(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(2); }
    if (fseek(f, 0, SEEK_END) != 0) exit(2);
    long n = ftell(f);
    if (n < 0) exit(2);
    rewind(f);
    char *buf = malloc((size_t)n + 1);
    if (!buf) exit(2);
    size_t got = fread(buf, 1, (size_t)n, f);
    fclose(f);
    buf[got] = 0;
    *len = got;
    return buf;
}

static void strip_comments(char *src) {
    int in_string = 0;
    for (char *p = src; *p; p++) {
        if (*p == '"') in_string = !in_string;
        if (!in_string && p[0] == ';' && p[1] == ';') {
            while (*p && *p != '\n') *p++ = ' ';
        }
    }
}

static void load_file(const char *path) {
    size_t len = 0;
    char *src = read_file(path, &len);
    strip_comments(src);
    int err = 0;
    cell b = r0_s1_parse(src, &err);
    free(src);
    if (err) {
        fprintf(stderr, "parse error %d in %s\n", err, path);
        exit(2);
    }
    int n = r0_s1_run_persistent(b);
    (void)n; /* a source file may leave its last definition/value on the stack */
    if (!r0_s1_ran_cleanly()) {
        fprintf(stderr, "load failed %s: n=%d halt=%d\n", path, n, r0_s1_halt_reason());
        exit(2);
    }
}

static cell parse_block(const char *src) {
    int err = 0;
    cell b = r0_s1_parse(src, &err);
    if (err) {
        fprintf(stderr, "parse error %d for %s\n", err, src);
        exit(2);
    }
    return b;
}

static unsigned long long hash_block(cell block) {
    if (r0_tag(block) != T_BLOCK) {
        fprintf(stderr, "result is not a block: tag=%d\n", r0_tag(block));
        exit(2);
    }
    cell p = r0_untag(block);
    cell n = M[p + BLK_COUNT];
    unsigned long long h = 1469598103934665603ULL;
    for (cell i = 0; i < n; i++) {
        unsigned long long v = (unsigned long long)M[p + BLK_DATA + i];
        h ^= v;
        h *= 1099511628211ULL;
    }
    return h;
}

static int get_header(cell block, int field) {
    cell p = r0_untag(block);
    return (int)int_val(M[p + BLK_DATA + field]);
}

static int get_record(cell block, int base, int field) {
    cell p = r0_untag(block);
    return (int)int_val(M[p + BLK_DATA + base + field]);
}

static void check_case(const char *name, int rows, int cols, int seed,
                       cell block, int expect_rooms, int expect_conns) {
    cell p = r0_untag(block);
    int cells = (int)M[p + BLK_COUNT];
    int nr = get_header(block, H_NROOMS);
    int nc = get_header(block, H_NCONN);
    int nk = get_header(block, H_NCOMP);
    int fails = 0;
    (void)rows; (void)cols; (void)seed;
    if (get_header(block, H_MAGIC) != MAGIC) { printf("FAIL %s magic\n", name); fails++; }
    if (get_header(block, H_VERSION) != VERSION) { printf("FAIL %s version\n", name); fails++; }
    if (get_header(block, H_UNITS) != 1000) { printf("FAIL %s units\n", name); fails++; }
    if (nr != expect_rooms) { printf("FAIL %s rooms=%d expected=%d\n", name, nr, expect_rooms); fails++; }
    if (nc != expect_conns) { printf("FAIL %s conns=%d expected=%d\n", name, nc, expect_conns); fails++; }
    if (nk != expect_rooms) { printf("FAIL %s comps=%d expected=%d\n", name, nk, expect_rooms); fails++; }
    if (get_header(block, H_SPAWN_ROOM) != 0) { printf("FAIL %s spawn room\n", name); fails++; }
    if (cells != HEADER_CELLS + nr * ROOM_CELLS + nc * CONN_CELLS + nk * COMP_CELLS) {
        printf("FAIL %s descriptor size=%d\n", name, cells);
        fails++;
    }

    int room_base = HEADER_CELLS;
    int conn_base = room_base + nr * ROOM_CELLS;
    int comp_base = conn_base + nc * CONN_CELLS;
    for (int i = 0; i < nr; i++) {
        int b = room_base + i * ROOM_CELLS;
        if (get_record(block, b, 0) != i) { printf("FAIL %s room id %d\n", name, i); fails++; }
        if (get_record(block, b, 3) < 8000 || get_record(block, b, 3) > 10000) {
            printf("FAIL %s room width %d\n", name, i); fails++;
        }
        if (get_record(block, b, 4) < 8000 || get_record(block, b, 4) > 10000) {
            printf("FAIL %s room depth %d\n", name, i); fails++;
        }
        if (get_record(block, b, 5) < 4000 || get_record(block, b, 5) > 5000) {
            printf("FAIL %s room height %d\n", name, i); fails++;
        }
        if (get_record(block, b, 6) < 0 || get_record(block, b, 6) > 2) {
            printf("FAIL %s room palette %d\n", name, i); fails++;
        }
    }
    for (int i = 0; i < nc; i++) {
        int b = conn_base + i * CONN_CELLS;
        int a = get_record(block, b, 1);
        int c = get_record(block, b, 2);
        int wa = get_record(block, b, 3);
        int wb = get_record(block, b, 4);
        int width = get_record(block, b, 5);
        if (get_record(block, b, 0) != i) { printf("FAIL %s conn id %d\n", name, i); fails++; }
        if (a < 0 || a >= nr || c < 0 || c >= nr || a == c) {
            printf("FAIL %s conn refs %d\n", name, i); fails++;
        }
        if (wa < 0 || wa > 3 || wb < 0 || wb > 3 || width <= 0) {
            printf("FAIL %s conn fields %d\n", name, i); fails++;
        }
        if (get_record(block, b, 6) != 0) { printf("FAIL %s conn kind %d\n", name, i); fails++; }
    }
    for (int i = 0; i < nk; i++) {
        int b = comp_base + i * COMP_CELLS;
        if (get_record(block, b, 0) != i) { printf("FAIL %s comp id %d\n", name, i); fails++; }
        if (get_record(block, b, 1) != 2) { printf("FAIL %s comp type %d\n", name, i); fails++; }
        if (get_record(block, b, 2) < 0 || get_record(block, b, 2) >= nr) {
            printf("FAIL %s comp room %d\n", name, i); fails++;
        }
        if (get_record(block, b, 7) != 2200) { printf("FAIL %s comp width %d\n", name, i); fails++; }
    }

    int *seen = calloc((size_t)(nr ? nr : 1), sizeof *seen);
    int *queue = calloc((size_t)(nr ? nr : 1), sizeof *queue);
    if (!seen || !queue) exit(2);
    int qh = 0, qt = 0;
    queue[qt++] = get_header(block, H_SPAWN_ROOM);
    seen[0] = 1;
    while (qh < qt) {
        int r = queue[qh++];
        for (int i = 0; i < nc; i++) {
            int b = conn_base + i * CONN_CELLS;
            int a = get_record(block, b, 1);
            int c = get_record(block, b, 2);
            int o = a == r ? c : (c == r ? a : -1);
            if (o >= 0 && !seen[o]) { seen[o] = 1; queue[qt++] = o; }
        }
    }
    for (int i = 0; i < nr; i++) if (!seen[i]) { printf("FAIL %s unreachable room %d\n", name, i); fails++; }
    free(seen);
    free(queue);
    if (fails) {
        printf("WORLD %s FAIL (%d)\n", name, fails);
        exit(1);
    }
    printf("WORLD %s PASS rooms=%d conns=%d comps=%d cells=%d hash=%016llx\n",
           name, nr, nc, nk, cells, hash_block(block));
}

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1e6;
}

static cell run_build(cell command) {
    int n = r0_s1_run_persistent(command);
    if (!r0_s1_ran_cleanly() || n != 1) {
        cell t = 0, i = 0, a = 0;
        int unc = r0_s1_uncaught_error(&t, &i, &a);
        fprintf(stderr, "build failed: n=%d halt=%d sentry=%d unc=%d type=%s id=%s arg=%s\n",
                n, r0_s1_halt_reason(), r0_s1_stack_sentry_fired(), unc,
                r0_s1_sym_name(t) ? r0_s1_sym_name(t) : "?",
                r0_s1_sym_name(i) ? r0_s1_sym_name(i) : "?",
                r0_s1_sym_name(a) ? r0_s1_sym_name(a) : "?");
        exit(2);
    }
    return r0_s1_result(0, n);
}

static void measure_case(const char *name, int rows, int cols, int seed,
                         int expect_rooms, int expect_conns) {
    char src[128];
    snprintf(src, sizeof src, "[ world/build-grid %d %d %d ]", rows, cols, seed);
    cell command = parse_block(src);
    long loader0 = (long)M[GC_LOADER_HP];
    long heap0 = r0_s1_heap_high();
    long gc0 = r0_s1_gc_count();
    double t0 = now_ms();
    cell block = run_build(command);
    double t1 = now_ms();
    unsigned long long h1 = hash_block(block);
    long loader1 = (long)M[GC_LOADER_HP];
    long heap1 = r0_s1_heap_high();
    long gc1 = r0_s1_gc_count();
    check_case(name, rows, cols, seed, block, expect_rooms, expect_conns);

    cell block2 = run_build(command);
    unsigned long long h2 = hash_block(block2);
    if (h1 != h2) {
        printf("FAIL %s same-seed determinism %016llx != %016llx\n", name, h1, h2);
        exit(1);
    }
    printf("WORLD %s repeat PASS hash=%016llx\n", name, h2);

    char src2[128];
    snprintf(src2, sizeof src2, "[ world/build-grid %d %d %d ]", rows, cols, seed + 1);
    cell command2 = parse_block(src2);
    cell block3 = run_build(command2);
    unsigned long long h3 = hash_block(block3);
    if (h1 == h3) {
        printf("FAIL %s different-seed variation\n", name);
        exit(1);
    }
    printf("WORLD %s variation PASS hash=%016llx\n", name, h3);

    /* The descriptor result is no longer rooted after the next run.  Collect
     * explicitly and report whether the construction-time block is reclaimed. */
    long free_before = r0_s1_gc_free_cells();
    cell collect_cmd = parse_block("[ world/collect ]");
    int n = r0_s1_run_persistent(collect_cmd);
    if (!r0_s1_ran_cleanly() || n != 0) {
        printf("FAIL %s collect\n", name);
        exit(1);
    }
    long free_after = r0_s1_gc_free_cells();
    long reclaimed = r0_s1_gc_reclaimed();
    long heap_after = r0_s1_heap_high();
    printf("WORLD %s metrics build_ms=%.3f loader=%ld->%ld heap_high=%ld->%ld->%ld gc=%ld->%ld free=%ld->%ld reclaimed=%ld\n",
           name, t1 - t0, loader0, loader1, heap0, heap1, heap_after,
           gc0, gc1, free_before, free_after, reclaimed);
    printf("WORLD %s reclaimed_after_host_copy=%s\n", name,
           reclaimed > 0 ? "PASS" : "NO-RECLAIM");
}

int main(int argc, char **argv) {
    const char *root = argc > 1 ? argv[1] : "../..";
    char prelude[4096], world[4096];
    snprintf(prelude, sizeof prelude, "%s/jupyter/prelude.glon", root);
    snprintf(world, sizeof world, "%s/experiments/glon-gcs9-procedural/world.glon", root);

    struct stat st;
    if (stat(world, &st) != 0) {
        fprintf(stderr, "cannot stat %s\n", world);
        return 2;
    }
    printf("WORLD source=%s bytes=%ld\n", world, (long)st.st_size);

    r0_s1_init();
    long loader_base = (long)M[GC_LOADER_HP];
    load_file(prelude);
    long loader_prelude = (long)M[GC_LOADER_HP];
    load_file(world);
    long loader_world = (long)M[GC_LOADER_HP];
    printf("WORLD loader base=%ld prelude=%ld world=%ld\n",
           loader_base, loader_prelude, loader_world);
    printf("WORLD heap initial high=%ld gc=%ld live=%ld free=%ld\n",
           r0_s1_heap_high(), r0_s1_gc_count(), r0_s1_gc_live_cells(), r0_s1_gc_free_cells());

    measure_case("1", 1, 1, 42, 1, 0);
    measure_case("10", 2, 5, 42, 10, 13);
    measure_case("100", 10, 10, 42, 100, 180);
    printf("WORLD ALL PASS\n");
    return 0;
}

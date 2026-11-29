/* test_platform.c -- GV-PORT-1 Phase 2: the host's operating-system services
 * (include/gv_platform.h) on this platform: the application path rule,
 * replacing an existing file (the membership save), UTF-8 file names and the
 * monotonic clock. */
#if !defined(_WIN32) && !defined(__APPLE__) && !defined(_POSIX_C_SOURCE)
#define _POSIX_C_SOURCE 200809L      /* setenv / unsetenv / dup under -std=c17 (glibc) */
#endif
#include "gv_platform.h"
#include "gv_test_port.h"

#include <stdio.h>
#include <string.h>

static int failures;
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); failures++; } } while (0)

static void write_text(const char *path, const char *text) {
    FILE *f = gv_platform_fopen(path, "wb");
    CHECK(f != NULL);
    if (f) { fputs(text, f); fclose(f); }
}
static int file_is(const char *path, const char *text) {
    char buf[256];
    FILE *f = gv_platform_fopen(path, "rb");
    if (!f) return 0;
    size_t n = fread(buf, 1, sizeof buf - 1, f);
    fclose(f);
    buf[n] = 0;
    return !strcmp(buf, text);
}

static void test_path_rule(void) {
    const char *ok[] = { "members.tsv", "view/build/intent6/members.tsv", "a/b/c.txt", "console.txt", "com10",
                         "nul2.txt", "lpt0", "Grüße/漢字.txt", "a b/c d.txt", ".hidden", "a.b.c" };
    const char *bad[] = { "", "/etc/passwd", "/", "\\Windows\\system.ini", "\\\\server\\share\\x", "//server/share/x",
                          "C:\\x.txt", "C:/x.txt", "C:x.txt", "a\\b.txt", "../x", "a/../b", "a/..", "..", "a..b",
                          "file.txt:stream", "con", "CON", "Con.txt", "a/nul/b", "aux.log", "prn", "com1", "COM9.txt",
                          "lpt1", "a/LPT9.dat", "line\nbreak", "tab\there", "del\x7f" };
    for (size_t i = 0; i < sizeof ok / sizeof ok[0]; i++)
        if (!gv_platform_rel_path_ok(ok[i])) { fprintf(stderr, "  wrongly refused: \"%s\"\n", ok[i]); failures++; }
    for (size_t i = 0; i < sizeof bad / sizeof bad[0]; i++)
        if (gv_platform_rel_path_ok(bad[i])) { fprintf(stderr, "  wrongly allowed: \"%s\"\n", bad[i]); failures++; }
    char longp[1000];
    memset(longp, 'a', 900); longp[900] = 0;
    CHECK(gv_platform_rel_path_ok(longp) == 1);
    longp[900] = 'a'; longp[901] = 0;
    CHECK(gv_platform_rel_path_ok(longp) == 0);
    CHECK(gv_platform_rel_path_ok(NULL) == 0);
}

static void test_replace(void) {
    char dst[1024], tmp[1100];
    gvt_tmp_path(dst, sizeof dst, "gv-platform-save", ".tsv");
    snprintf(tmp, sizeof tmp, "%s.tmp", dst);
    /* the first save: TO does not exist yet */
    write_text(tmp, "first\n");
    CHECK(gv_platform_replace_file(tmp, dst) == 0);
    CHECK(file_is(dst, "first\n"));
    CHECK(gv_platform_fopen(tmp, "rb") == NULL);
    /* the second and third saves replace an existing file (rename() alone
     * fails here on Windows) */
    write_text(tmp, "second\n");
    CHECK(gv_platform_replace_file(tmp, dst) == 0 && file_is(dst, "second\n"));
    write_text(tmp, "third\n");
    CHECK(gv_platform_replace_file(tmp, dst) == 0 && file_is(dst, "third\n"));
    /* a missing source fails and leaves TO as it was */
    CHECK(gv_platform_replace_file(tmp, dst) != 0 && file_is(dst, "third\n"));
    remove(dst);
}

static void test_utf8_names(void) {
    char path[1024];
    gvt_tmp_path(path, sizeof path, "gv-platform-Grüße-漢字", ".txt");
    write_text(path, "unicode name\n");
    CHECK(file_is(path, "unicode name\n"));
    char dst[1100];
    snprintf(dst, sizeof dst, "%s.moved-ü", path);
    CHECK(gv_platform_replace_file(path, dst) == 0 && file_is(dst, "unicode name\n"));
    remove(dst);
    CHECK(gv_platform_fopen("", "rb") == NULL);
}

static void test_clock(void) {
    double a = gv_platform_now_ms(), b = gv_platform_now_ms();
    CHECK(a > 0 && b >= a);
}

/* GV-PORT-1 Phase 3: absolute paths are not joined to the root */
static void test_absolute(void) {
    CHECK(gv_platform_path_is_absolute("/home/x/app.glon") == 1);
    CHECK(gv_platform_path_is_absolute("\\\\server\\share\\a") == 1);
    CHECK(gv_platform_path_is_absolute("view/glon/app.glon") == 0);
    CHECK(gv_platform_path_is_absolute("") == 0 && gv_platform_path_is_absolute(NULL) == 0);
#ifdef _WIN32
    CHECK(gv_platform_path_is_absolute("D:/a/repo/view/glon/app.glon") == 1);
    CHECK(gv_platform_path_is_absolute("c:\\x") == 1);
#else
    CHECK(gv_platform_path_is_absolute("D:/a") == 0);     /* an ordinary relative name on POSIX */
#endif
}

int main(void) {
    test_absolute();
    test_path_rule();
    test_replace();
    test_utf8_names();
    test_clock();
    if (failures) { printf("FAIL: GV-PORT-1 platform tests (%d)\n", failures); return 1; }
    printf("PASS: GV-PORT-1 platform tests (absolute paths, path rule, replace, UTF-8 names, clock)\n");
    return 0;
}

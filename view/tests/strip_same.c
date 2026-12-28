/* strip_same.c -- GL-ANDROID-SIZE: does Glon's own reader take two sources for
 * the same?  strip_same DIR: DIR/N.a (as written) and DIR/N.b (as packaged),
 * N from 0.  Each is read as the host reads a file -- its ;; comments cut, then
 * r0_s1_parse -- in a fresh process; the whole memory (blocks, words, code,
 * sites) and the parser's verdict must be equal. */
#include "r0_s1.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

typedef struct { uint64_t sum; int err, kind; char mold[4096]; } result;

static char *slurp(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f);
    char *s = calloc(1, (size_t)n + 1);
    if (fread(s, 1, (size_t)n, f) != (size_t)n) exit(2);
    fclose(f);
    return s;
}
static void cut(char *s) {                  /* gv_strip_comments of gv_glon_host.c */
    char *r = s, *w = s;
    while (*r) {
        if (r[0] == ';' && r[1] == ';') { while (*r && *r != '\n') r++; continue; }
        *w++ = *r++;
    }
    *w = 0;
}
static int take(const char *path, result *out) {
    int fd[2];
    char *src = slurp(path);
    if (!src || pipe(fd)) return -1;
    pid_t p = fork();
    if (!p) {
        result r; memset(&r, 0, sizeof r);
        cut(src);
        cell b = r0_s1_parse(src, &r.err);
        r.kind = r0_s1_parse_error_kind();
        r.sum = 14695981039346656037u;
        for (long i = 0; i < MEM_CELLS; i++) r.sum = (r.sum ^ (uint64_t)M[i]) * 1099511628211u;
        if (!r.err) r0_s1_mold(b, r.mold, sizeof r.mold);
        _exit(write(fd[1], &r, sizeof r) != sizeof r);
    }
    close(fd[1]); free(src);
    size_t n = 0; ssize_t k;
    while (n < sizeof *out && (k = read(fd[0], (char *)out + n, sizeof *out - n)) > 0) n += (size_t)k;
    close(fd[0]);
    int st; waitpid(p, &st, 0);
    return n == sizeof *out && st == 0 ? 0 : -1;
}
int main(int argc, char **argv) {
    static result a, b;
    int n = 0, read_ok = 0, bad = 0;
    if (argc < 2) return 2;
    r0_s1_init();
    for (;; n++) {
        char pa[1024], pb[1024];
        snprintf(pa, sizeof pa, "%s/%d.a", argv[1], n);
        snprintf(pb, sizeof pb, "%s/%d.b", argv[1], n);
        if (access(pa, R_OK)) break;
        if (take(pa, &a) || take(pb, &b)) { printf("FAIL %d: not read\n", n); bad++; continue; }
        if (a.sum != b.sum || a.err != b.err || a.kind != b.kind || strcmp(a.mold, b.mold)) {
            printf("FAIL %d: different (error %d %d, kind %d %d)\n", n, a.err, b.err, a.kind, b.kind); bad++;
        } else read_ok += !a.err;
    }
    printf("strip_same: %d sources, %d read without error, %d different\n", n, read_ok, bad);
    return n == 0 || bad;
}

/* gv_platform.c -- operating-system services for the View host, Win32 and
 * POSIX (GV-PORT-1 Phase 2; interface in include/gv_platform.h). */

#if !defined(_WIN32) && !defined(__APPLE__) && !defined(_POSIX_C_SOURCE)
#define _POSIX_C_SOURCE 200809L      /* clock_gettime under -std=c17 (glibc) */
#endif

#include "gv_platform.h"

#include <ctype.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <windows.h>
#include <wchar.h>
#else
#include <stdio.h>
#include <time.h>
#endif

double gv_platform_now_ms(void) {
#ifdef _WIN32
    static LARGE_INTEGER freq;
    LARGE_INTEGER now;
    if (!freq.QuadPart) QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&now);
    return (double)now.QuadPart * 1000.0 / (double)freq.QuadPart;
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1e3 + ts.tv_nsec / 1e6;
#endif
}

#ifdef _WIN32
/* a UTF-8 string as a newly allocated UTF-16 one (NULL: invalid or no memory) */
static wchar_t *gv_platform_wide(const char *s) {
    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, -1, NULL, 0);
    if (n <= 0) return NULL;
    wchar_t *w = (wchar_t *)malloc((size_t)n * sizeof *w);
    if (!w) return NULL;
    if (MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, s, -1, w, n) != n) { free(w); return NULL; }
    return w;
}
#endif

FILE *gv_platform_fopen(const char *path, const char *mode) {
    if (!path || !mode) return NULL;
#ifdef _WIN32
    wchar_t *wp = gv_platform_wide(path), *wm = gv_platform_wide(mode);
    FILE *f = (wp && wm) ? _wfopen(wp, wm) : NULL;
    free(wp);
    free(wm);
    return f;
#else
    return fopen(path, mode);
#endif
}

int gv_platform_replace_file(const char *from, const char *to) {
    if (!from || !to) return -1;
#ifdef _WIN32
    wchar_t *wf = gv_platform_wide(from), *wt = gv_platform_wide(to);
    int ok = wf && wt && MoveFileExW(wf, wt, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
    free(wf);
    free(wt);
    return ok ? 0 : -1;
#else
    return rename(from, to) == 0 ? 0 : -1;
#endif
}

/* a path component [s, s+n) that Windows treats as a device: CON PRN AUX NUL,
 * COM1-9, LPT1-9, in any case, alone or before an extension */
static int gv_platform_device_name(const char *s, size_t n) {
    size_t stem = 0;
    while (stem < n && s[stem] != '.') stem++;
    char u[5] = { 0 };
    if (stem != 3 && stem != 4) return 0;
    for (size_t i = 0; i < stem; i++) u[i] = (char)toupper((unsigned char)s[i]);
    if (stem == 3) return !strcmp(u, "CON") || !strcmp(u, "PRN") || !strcmp(u, "AUX") || !strcmp(u, "NUL");
    return (!strncmp(u, "COM", 3) || !strncmp(u, "LPT", 3)) && u[3] >= '1' && u[3] <= '9';
}

int gv_platform_path_is_absolute(const char *path) {
    if (!path || !path[0]) return 0;
    if (path[0] == '/' || path[0] == '\\') return 1;
#ifdef _WIN32
    if (((path[0] >= 'A' && path[0] <= 'Z') || (path[0] >= 'a' && path[0] <= 'z')) && path[1] == ':') return 1;
#endif
    return 0;
}

int gv_platform_rel_path_ok(const char *rel) {
    if (!rel || !rel[0]) return 0;
    size_t len = strlen(rel);
    if (len > 900) return 0;
    if (rel[0] == '/' || rel[0] == '\\') return 0;       /* absolute, root-relative, UNC */
    if (strchr(rel, '\\') || strchr(rel, ':')) return 0;  /* Windows separator; drive or stream */
    if (strstr(rel, "..")) return 0;                      /* traversal */
    for (size_t i = 0; i < len; i++)
        if ((unsigned char)rel[i] < 0x20 || rel[i] == 0x7f) return 0;
    for (const char *c = rel; *c;) {                      /* every component */
        const char *e = strchr(c, '/');
        size_t n = e ? (size_t)(e - c) : strlen(c);
        if (gv_platform_device_name(c, n)) return 0;
        if (!e) break;
        c = e + 1;
    }
    return 1;
}

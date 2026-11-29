#ifndef GV_TEST_PORT_H
#define GV_TEST_PORT_H

/* gv_test_port.h -- the operating-system services the View test harnesses
 * use, portable to Windows (MinGW), Linux and macOS (GV-PORT-1 Phase 2).
 * Every helper is static inline, so a harness that uses only some of them
 * compiles without unused-function warnings. */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <direct.h>
#include <io.h>
#include <process.h>
#else
#include <unistd.h>
#endif

/* glibc declares setenv / unsetenv only with _POSIX_C_SOURCE >= 200112L (the
 * including file defines it before any system header); a harness that
 * needs neither includes this header without it */
#if defined(_WIN32) || defined(__APPLE__) || (defined(_POSIX_C_SOURCE) && _POSIX_C_SOURCE >= 200112L)
/* set / really remove an environment variable (the host tests getenv() for
 * NULL, so an empty value is not "unset"; _putenv_s(name, "") removes it) */
static inline int gvt_setenv(const char *name, const char *value) {
#ifdef _WIN32
    return _putenv_s(name, value);
#else
    return setenv(name, value, 1);
#endif
}
static inline int gvt_unsetenv(const char *name) {
#ifdef _WIN32
    return _putenv_s(name, "");
#else
    return unsetenv(name);
#endif
}
#endif

static inline int gvt_pid(void) {
#ifdef _WIN32
    return _getpid();
#else
    return (int)getpid();
#endif
}

/* the directory for temporary files: TMPDIR, TEMP or TMP, else /tmp (POSIX)
 * or the current directory (Windows) */
static inline const char *gvt_tmpdir(void) {
    const char *names[] = { "TMPDIR", "TEMP", "TMP" };
    for (int i = 0; i < 3; i++) {
        const char *d = getenv(names[i]);
        if (d && d[0]) return d;
    }
#ifdef _WIN32
    return ".";
#else
    return "/tmp";
#endif
}

/* a temporary path unique to this process and call: DIR/STEM-PID-N EXT */
static inline void gvt_tmp_path(char *out, size_t cap, const char *stem, const char *ext) {
    static unsigned seq;
    snprintf(out, cap, "%s/%s-%d-%u%s", gvt_tmpdir(), stem, gvt_pid(), seq++, ext ? ext : "");
}

/* create a new temporary file (never an existing one) and open it for
 * writing; its path in OUT.  The descriptor, or -1 */
static inline int gvt_create_temp(char *out, size_t cap, const char *stem) {
    for (int tries = 0; tries < 100; tries++) {
        gvt_tmp_path(out, cap, stem, ".txt");
#ifdef _WIN32
        int fd = _open(out, _O_CREAT | _O_EXCL | _O_WRONLY | _O_BINARY, _S_IREAD | _S_IWRITE);
#else
        int fd = open(out, O_CREAT | O_EXCL | O_WRONLY, 0600);
#endif
        if (fd >= 0) return fd;
    }
    return -1;
}

static inline int gvt_mkdir(const char *path) {
#ifdef _WIN32
    return _mkdir(path);
#else
    return mkdir(path, 0777);
#endif
}

static inline int gvt_dup(int fd) {
#ifdef _WIN32
    return _dup(fd);
#else
    return dup(fd);
#endif
}
static inline int gvt_dup2(int fd, int to) {
#ifdef _WIN32
    return _dup2(fd, to);
#else
    return dup2(fd, to);
#endif
}
static inline int gvt_close(int fd) {
#ifdef _WIN32
    return _close(fd);
#else
    return close(fd);
#endif
}

/* the whole of a (small) file into BUF, NUL-terminated; bytes read or -1 */
static inline long gvt_read_file(const char *path, char *buf, size_t cap) {
    FILE *f = fopen(path, "rb");
    if (!f || cap == 0) { if (f) fclose(f); return -1; }
    size_t n = fread(buf, 1, cap - 1, f);
    fclose(f);
    buf[n] = 0;
    return (long)n;
}

#endif

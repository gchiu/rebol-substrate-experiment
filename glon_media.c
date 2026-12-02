/* glon_media.c - bounded binary image uploads and streaming downloads.
 *
 * See glon_media.h for the boundary.  This file owns media paths, file
 * descriptors, image validation and quotas.  It never constructs a Glon value
 * from an upload body, so a 2 MiB image cannot consume the managed heap.
 */
#define _GNU_SOURCE
#include "glon_media.h"
#include "civetweb.h"

#include <openssl/rand.h>

#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifdef _WIN32
#include "glon_win_compat.h"
#include <direct.h>
#include <io.h>
#include <sys/stat.h>
#define media_mkdir(p) _mkdir(p)
#define media_open_excl(p) _open((p), _O_CREAT | _O_EXCL | _O_WRONLY | _O_BINARY, \
                                 _S_IREAD | _S_IWRITE)
#define media_close(fd) _close(fd)
#define media_write(fd, b, n) _write((fd), (b), (unsigned)(n))
#define media_unlink(p) _unlink(p)
#define media_rename(a, b) (remove(b), rename((a), (b)))
#define MEDIA_STAT _stat64
typedef struct _stat64 media_stat_t;
#define MEDIA_ISDIR(m) (((m) & _S_IFMT) == _S_IFDIR)
#define MEDIA_ISREG(m) (((m) & _S_IFMT) == _S_IFREG)
#else
#include <fcntl.h>
#include <dirent.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#define media_mkdir(p) mkdir((p), 0700)
#define media_open_excl(p) open((p), O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW, 0600)
#define media_close(fd) close(fd)
#define media_write(fd, b, n) write((fd), (b), (n))
#define media_unlink(p) unlink(p)
#define media_rename(a, b) rename((a), (b))
#define MEDIA_STAT stat
typedef struct stat media_stat_t;
#define MEDIA_ISDIR(m) (((m) & S_IFMT) == S_IFDIR)
#define MEDIA_ISREG(m) (((m) & S_IFMT) == S_IFREG)
#endif

#define MEDIA_PATH_CAP 4096
#define MEDIA_READ_BUF 16384
#define MEDIA_ACTIVE_USERS 64
#define MEDIA_RATE_SLOTS 128

static char media_root[MEDIA_PATH_CAP];
static unsigned long long media_quota = GLON_MEDIA_DEFAULT_QUOTA;
static unsigned long long media_used;
static int media_ready;
static pthread_mutex_t media_lock;
static unsigned media_active_total;
static struct {
    unsigned long long user;
    unsigned count;
} media_active_users[MEDIA_ACTIVE_USERS];
static struct {
    unsigned long long user;
    time_t start;
    unsigned prepare;
    unsigned upload;
} media_rates[MEDIA_RATE_SLOTS];

static int media_path(char *out, size_t cap, const char *name) {
    int n = snprintf(out, cap, "%s/%s", media_root, name);
    return (n > 0 && (size_t)n < cap) ? 0 : -1;
}

static int media_join(char *out, size_t cap, const char *sub, const char *name) {
    int n = snprintf(out, cap, "%s/%s/%s", media_root, sub, name);
    return (n > 0 && (size_t)n < cap) ? 0 : -1;
}

static int is_hex(const char *s, size_t want) {
    if (!s) return 0;
    size_t n = strlen(s);
    if (n != want) return 0;
    for (size_t i = 0; i < n; i++)
        if (!((s[i] >= '0' && s[i] <= '9') || (s[i] >= 'a' && s[i] <= 'f')))
            return 0;
    return 1;
}

static int is_digits(const char *s, size_t max) {
    if (!s) return 0;
    size_t n = strlen(s);
    if (n == 0 || n > max) return 0;
    for (size_t i = 0; i < n; i++)
        if (s[i] < '0' || s[i] > '9') return 0;
    return 1;
}

int glon_media_valid_id(const char *id) {
    return is_hex(id, 32);
}

static unsigned long long parse_u64(const char *s) {
    unsigned long long v = 0;
    while (*s >= '0' && *s <= '9') {
        v = v * 10 + (unsigned)(*s - '0');
        s++;
    }
    return v;
}

static int ensure_dir(const char *path, char *err, size_t errcap) {
    media_stat_t st;
    if (MEDIA_STAT(path, &st) == 0) {
        if (MEDIA_ISDIR(st.st_mode)) return 0;
        snprintf(err, errcap, "media path is not a directory: %s", path);
        return -1;
    }
    if (media_mkdir(path) != 0) {
        if (errno == EEXIST && MEDIA_STAT(path, &st) == 0 &&
            MEDIA_ISDIR(st.st_mode))
            return 0;
        snprintf(err, errcap, "cannot create media directory %s: %s",
                 path, strerror(errno));
        return -1;
    }
    return 0;
}

static int read_small(const char *path, char *buf, size_t cap, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    size_t n = fread(buf, 1, cap - 1, f);
    int bad = ferror(f);
    fclose(f);
    if (bad) return -1;
    buf[n] = 0;
    if (out_len) *out_len = n;
    return 0;
}

static int write_all_fd(int fd, const unsigned char *buf, size_t n) {
    size_t off = 0;
    while (off < n) {
        int w = media_write(fd, buf + off, n - off);
        if (w <= 0) return -1;
        off += (size_t)w;
    }
    return 0;
}

/* Replace path atomically with data.  Used for pending and metadata files. */
static int write_atomic(const char *path, const char *data, size_t len) {
    char tmp[MEDIA_PATH_CAP];
    if (snprintf(tmp, sizeof tmp, "%s.tmp", path) >= (int)sizeof tmp) return -1;
    (void)media_unlink(tmp);
    int fd = media_open_excl(tmp);
    if (fd < 0) return -1;
    int wr = write_all_fd(fd, (const unsigned char *)data, len);
    int cl = media_close(fd);
    if (wr != 0 || cl != 0) {
        media_unlink(tmp);
        return -1;
    }
    if (media_rename(tmp, path) != 0) {
        media_unlink(tmp);
        return -1;
    }
    return 0;
}

/* ---- directory cleanup and quota accounting ----------------------------- */

#ifdef _WIN32
static int file_mtime(const char *path, time_t *out) {
    media_stat_t st;
    if (MEDIA_STAT(path, &st) != 0) return -1;
    *out = (time_t)st.st_mtime;
    return 0;
}
static void sweep_dir(const char *dir, int pending, time_t now) {
    char pattern[MEDIA_PATH_CAP];
    snprintf(pattern, sizeof pattern, "%s/*", dir);
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        char path[MEDIA_PATH_CAP];
        if (snprintf(path, sizeof path, "%s/%s", dir, fd.cFileName) >=
            (int)sizeof path) continue;
        if (!pending) {
            DeleteFileA(path);
        } else {
            time_t mt;
            if (file_mtime(path, &mt) == 0 && now - mt > GLON_MEDIA_PENDING_TTL_SEC)
                DeleteFileA(path);
        }
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}
static unsigned long long scan_used(void) {
    char pattern[MEDIA_PATH_CAP];
    snprintf(pattern, sizeof pattern, "%s/*", media_root);
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA(pattern, &fd);
    unsigned long long used = 0;
    if (h == INVALID_HANDLE_VALUE) return 0;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        used += ((unsigned long long)fd.nFileSizeHigh << 32) | fd.nFileSizeLow;
    } while (FindNextFileA(h, &fd));
    FindClose(h);
    return used;
}
#else
static void sweep_dir(const char *dir, int pending, time_t now) {
    DIR *d = opendir(dir);
    if (!d) return;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (e->d_name[0] == '.') continue;
        char path[MEDIA_PATH_CAP];
        if (snprintf(path, sizeof path, "%s/%s", dir, e->d_name) >=
            (int)sizeof path) continue;
        struct stat st;
        if (lstat(path, &st) != 0 || !MEDIA_ISREG(st.st_mode)) continue;
        if (!pending || now - st.st_mtime > GLON_MEDIA_PENDING_TTL_SEC)
            unlink(path);
    }
    closedir(d);
}
static unsigned long long scan_used(void) {
    DIR *d = opendir(media_root);
    if (!d) return 0;
    unsigned long long used = 0;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (e->d_name[0] == '.') continue;
        char path[MEDIA_PATH_CAP];
        if (snprintf(path, sizeof path, "%s/%s", media_root, e->d_name) >=
            (int)sizeof path) continue;
        struct stat st;
        if (lstat(path, &st) != 0 || !MEDIA_ISREG(st.st_mode)) continue;
        used += (unsigned long long)st.st_size;
    }
    closedir(d);
    return used;
}
#endif

/* Startup/shutdown may discard all temporary files: no upload can be active.
 * Prepare must never do this; it runs while other workers may be streaming
 * into media/tmp. */
static void sweep_all_locked(void) {
    time_t now = time(NULL);
    char dir[MEDIA_PATH_CAP];
    if (media_path(dir, sizeof dir, "tmp") == 0) sweep_dir(dir, 0, now);
    if (media_path(dir, sizeof dir, "pending") == 0) sweep_dir(dir, 1, now);
    media_used = scan_used();
}

static void sweep_pending_locked(void) {
    char dir[MEDIA_PATH_CAP];
    if (media_path(dir, sizeof dir, "pending") == 0)
        sweep_dir(dir, 1, time(NULL));
}

int glon_media_init(const char *root, unsigned long long quota,
                    char *err, size_t errcap) {
    if (!root || !root[0]) {
        snprintf(err, errcap, "media root is empty");
        return -1;
    }
    if (strlen(root) >= sizeof media_root) {
        snprintf(err, errcap, "media root is too long");
        return -1;
    }
    snprintf(media_root, sizeof media_root, "%s", root);
    if (ensure_dir(media_root, err, errcap) != 0) return -1;
    char sub[MEDIA_PATH_CAP];
    if (media_path(sub, sizeof sub, "tmp") != 0 ||
        ensure_dir(sub, err, errcap) != 0) return -1;
    if (media_path(sub, sizeof sub, "pending") != 0 ||
        ensure_dir(sub, err, errcap) != 0) return -1;
    media_quota = quota ? quota : GLON_MEDIA_DEFAULT_QUOTA;
    pthread_mutex_init(&media_lock, NULL);
    pthread_mutex_lock(&media_lock);
    sweep_all_locked();
    media_active_total = 0;
    memset(media_active_users, 0, sizeof media_active_users);
    memset(media_rates, 0, sizeof media_rates);
    media_ready = 1;
    pthread_mutex_unlock(&media_lock);
    return 0;
}

void glon_media_shutdown(void) {
    if (!media_ready) return;
    pthread_mutex_lock(&media_lock);
    char dir[MEDIA_PATH_CAP];
    if (media_path(dir, sizeof dir, "tmp") == 0) sweep_dir(dir, 0, time(NULL));
    media_ready = 0;
    pthread_mutex_unlock(&media_lock);
    pthread_mutex_destroy(&media_lock);
}

/* ---- rate and concurrency state ----------------------------------------- */

static int rate_add_locked(unsigned long long user, int upload) {
    time_t now = time(NULL);
    unsigned slot = MEDIA_RATE_SLOTS;
    unsigned oldest = 0;
    time_t oldest_t = now;
    for (unsigned i = 0; i < MEDIA_RATE_SLOTS; i++) {
        if (media_rates[i].user == user &&
            now - media_rates[i].start < 60) {
            slot = i;
            break;
        }
        if (media_rates[i].user == 0) {
            slot = i;
            break;
        }
        if (media_rates[i].start < oldest_t) {
            oldest_t = media_rates[i].start;
            oldest = i;
        }
    }
    if (slot == MEDIA_RATE_SLOTS) slot = oldest;
    if (media_rates[slot].user != user || now - media_rates[slot].start >= 60) {
        media_rates[slot].user = user;
        media_rates[slot].start = now;
        media_rates[slot].prepare = 0;
        media_rates[slot].upload = 0;
    }
    unsigned *counter = upload ? &media_rates[slot].upload
                               : &media_rates[slot].prepare;
    unsigned limit = upload ? GLON_MEDIA_UPLOAD_PER_MIN
                            : GLON_MEDIA_PREPARE_PER_MIN;
    if (*counter >= limit) return 0;
    (*counter)++;
    return 1;
}

static int active_begin_locked(unsigned long long user) {
    if (media_active_total >= GLON_MEDIA_MAX_ACTIVE) return 0;
    for (unsigned i = 0; i < MEDIA_ACTIVE_USERS; i++) {
        if (media_active_users[i].user == user) {
            if (media_active_users[i].count >= GLON_MEDIA_MAX_ACTIVE_USER)
                return 0;
            media_active_users[i].count++;
            media_active_total++;
            return 1;
        }
    }
    for (unsigned i = 0; i < MEDIA_ACTIVE_USERS; i++) {
        if (media_active_users[i].user == 0) {
            media_active_users[i].user = user;
            media_active_users[i].count = 1;
            media_active_total++;
            return 1;
        }
    }
    return 0;
}

static void active_end_locked(unsigned long long user) {
    for (unsigned i = 0; i < MEDIA_ACTIVE_USERS; i++) {
        if (media_active_users[i].user == user && media_active_users[i].count) {
            media_active_users[i].count--;
            if (media_active_users[i].count == 0)
                media_active_users[i].user = 0;
            if (media_active_total) media_active_total--;
            return;
        }
    }
}

static int pending_stats_locked(unsigned long long user, unsigned *total,
                                unsigned *mine) {
    *total = 0;
    *mine = 0;
    char dir[MEDIA_PATH_CAP];
    if (media_path(dir, sizeof dir, "pending") != 0) return 0;
#ifdef _WIN32
    char pattern[MEDIA_PATH_CAP];
    snprintf(pattern, sizeof pattern, "%s/*", dir);
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) return 0;
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        char path[MEDIA_PATH_CAP];
        if (snprintf(path, sizeof path, "%s/%s", dir, fd.cFileName) >=
            (int)sizeof path) continue;
        char buf[256];
        size_t n;
        if (read_small(path, buf, sizeof buf, &n) != 0) continue;
        char *nl = strchr(buf, '\n');
        if (!nl) continue;
        char *u = nl + 1;
        char *nl2 = strchr(u, '\n');
        if (!nl2) continue;
        *nl2 = 0;
        if (!is_digits(u, 20)) continue;
        (*total)++;
        if (parse_u64(u) == user) (*mine)++;
    } while (FindNextFileA(h, &fd));
    FindClose(h);
#else
    DIR *d = opendir(dir);
    if (!d) return 0;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (e->d_name[0] == '.') continue;
        char path[MEDIA_PATH_CAP];
        if (snprintf(path, sizeof path, "%s/%s", dir, e->d_name) >=
            (int)sizeof path) continue;
        char buf[256];
        size_t n;
        if (read_small(path, buf, sizeof buf, &n) != 0) continue;
        char *nl = strchr(buf, '\n');
        if (!nl) continue;
        char *u = nl + 1;
        char *nl2 = strchr(u, '\n');
        if (!nl2) continue;
        *nl2 = 0;
        if (!is_digits(u, 20)) continue;
        (*total)++;
        if (parse_u64(u) == user) (*mine)++;
    }
    closedir(d);
#endif
    return 0;
}

/* ---- HTTP helpers -------------------------------------------------------- */

static int media_send_headers(struct mg_connection *conn, int status,
                              const char *ctype, unsigned long long len,
                              const char *extra_name, const char *extra_value) {
    char clen[32];
    snprintf(clen, sizeof clen, "%llu", len);
    if (mg_response_header_start(conn, status) < 0) return -1;
    if (mg_response_header_add(conn, "Content-Type", ctype, -1) < 0) return -1;
    if (mg_response_header_add(conn, "Content-Length", clen, -1) < 0) return -1;
    if (mg_response_header_add(conn, "Connection", "close", -1) < 0) return -1;
    if (extra_name && extra_value &&
        mg_response_header_add(conn, extra_name, extra_value, -1) < 0) return -1;
    return mg_response_header_send(conn);
}

static int media_send_text(struct mg_connection *conn, int status,
                           const char *text) {
    size_t n = strlen(text);
    if (media_send_headers(conn, status, "text/plain; charset=utf-8", n,
                           "Cache-Control", "no-store") != 0)
        return 500;
    if (n && mg_write(conn, text, n) != (int)n) return 500;
    return status;
}

static int media_send_json(struct mg_connection *conn, int status,
                           const char *json) {
    size_t n = strlen(json);
    if (media_send_headers(conn, status, "application/json; charset=utf-8", n,
                           "Cache-Control", "no-store") != 0)
        return 500;
    if (n && mg_write(conn, json, n) != (int)n) return 500;
    return status;
}

static int header_ci_equal(const char *a, const char *b) {
    while (*a && *b) {
        if (tolower((unsigned char)*a) != tolower((unsigned char)*b)) return 0;
        a++;
        b++;
    }
    return *a == 0 && *b == 0;
}

static int header_ci_prefix(const char *a, const char *prefix) {
    while (*prefix) {
        if (!*a || tolower((unsigned char)*a) != tolower((unsigned char)*prefix))
            return 0;
        a++;
        prefix++;
    }
    return 1;
}

static int text_ci_contains(const char *a, const char *needle) {
    size_t n = strlen(needle);
    for (; *a; a++)
        if (header_ci_prefix(a, needle)) return 1;
    return n == 0;
}

/* ---- image structure validation ----------------------------------------- */

static unsigned be16(const unsigned char *p) {
    return ((unsigned)p[0] << 8) | p[1];
}
static unsigned be32(const unsigned char *p) {
    return ((unsigned)p[0] << 24) | ((unsigned)p[1] << 16) |
           ((unsigned)p[2] << 8) | p[3];
}
static unsigned le16(const unsigned char *p) {
    return p[0] | ((unsigned)p[1] << 8);
}
static unsigned le32(const unsigned char *p) {
    return p[0] | ((unsigned)p[1] << 8) | ((unsigned)p[2] << 16) |
           ((unsigned)p[3] << 24);
}
static unsigned le24(const unsigned char *p) {
    return p[0] | ((unsigned)p[1] << 8) | ((unsigned)p[2] << 16);
}

static int validate_png(const unsigned char *b, size_t n,
                        unsigned *w, unsigned *h) {
    static const unsigned char sig[8] = { 137, 80, 78, 71, 13, 10, 26, 10 };
    if (n < 8 || memcmp(b, sig, 8) != 0) return 0;
    size_t i = 8;
    int first = 1, iend = 0;
    while (i + 12 <= n) {
        unsigned len = be32(b + i);
        const unsigned char *type = b + i + 4;
        if (len > n - i - 12) return 0;
        if (first) {
            if (len != 13 || memcmp(type, "IHDR", 4) != 0) return 0;
            *w = be32(b + i + 8);
            *h = be32(b + i + 12);
            if (!*w || !*h || *w > 100000 || *h > 100000) return 0;
            unsigned depth = b[i + 16], color = b[i + 17];
            if (!(depth == 1 || depth == 2 || depth == 4 || depth == 8 ||
                  depth == 16)) return 0;
            if (!(color == 0 || color == 2 || color == 3 || color == 4 ||
                  color == 6)) return 0;
            first = 0;
        } else if (memcmp(type, "IHDR", 4) == 0) {
            return 0;
        }
        i += 12 + len;
        if (memcmp(type, "IEND", 4) == 0) {
            if (len != 0) return 0;
            iend = 1;
            break;
        }
    }
    return iend && !first && i == n;
}

static int validate_jpeg(const unsigned char *b, size_t n,
                         unsigned *w, unsigned *h) {
    if (n < 4 || b[0] != 0xFF || b[1] != 0xD8) return 0;
    size_t i = 2;
    int sof = 0;
    while (i < n) {
        if (b[i] != 0xFF) return 0;
        while (i < n && b[i] == 0xFF) i++;
        if (i >= n) return 0;
        unsigned m = b[i++];
        if (m == 0xD9)
            return sof && i == n;
        if (m == 0xD8 || m == 0x01 || (m >= 0xD0 && m <= 0xD7)) continue;
        if (i + 2 > n) return 0;
        unsigned seg = be16(b + i);
        if (seg < 2 || i + seg > n) return 0;
        if (m >= 0xC0 && m <= 0xCF && m != 0xC4 && m != 0xC8 && m != 0xCC) {
            if (seg < 7) return 0;
            *h = be16(b + i + 3);
            *w = be16(b + i + 5);
            if (!*w || !*h) return 0;
            sof = 1;
        }
        if (m == 0xDA) {
            if (n < 2 || b[n - 2] != 0xFF || b[n - 1] != 0xD9) return 0;
            return sof;
        }
        i += seg;
    }
    return 0;
}

static int validate_gif(const unsigned char *b, size_t n,
                        unsigned *w, unsigned *h) {
    if (n < 13) return 0;
    if (memcmp(b, "GIF87a", 6) != 0 && memcmp(b, "GIF89a", 6) != 0) return 0;
    *w = le16(b + 6);
    *h = le16(b + 8);
    if (!*w || !*h) return 0;
    size_t i = 13;
    if (b[10] & 0x80) {
        unsigned table = 3u * (1u << ((b[10] & 7) + 1));
        if (i + table > n) return 0;
        i += table;
    }
    unsigned images = 0;
    while (i < n) {
        unsigned c = b[i++];
        if (c == 0x3B) return images > 0 && i == n;
        if (c == 0x2C) {
            if (i + 9 > n) return 0;
            unsigned packed = b[i + 8];
            i += 9;
            if (packed & 0x80) {
                unsigned table = 3u * (1u << ((packed & 7) + 1));
                if (i + table > n) return 0;
                i += table;
            }
            if (i >= n) return 0;
            i++; /* LZW minimum code size */
            for (;;) {
                if (i >= n) return 0;
                unsigned sz = b[i++];
                if (sz == 0) break;
                if (i + sz > n) return 0;
                i += sz;
            }
            images++;
        } else if (c == 0x21) {
            if (i >= n) return 0;
            i++; /* extension label */
            for (;;) {
                if (i >= n) return 0;
                unsigned sz = b[i++];
                if (sz == 0) break;
                if (i + sz > n) return 0;
                i += sz;
            }
        } else {
            return 0;
        }
    }
    return 0;
}

static int validate_webp(const unsigned char *b, size_t n,
                         unsigned *w, unsigned *h) {
    if (n < 12 || memcmp(b, "RIFF", 4) != 0 ||
        memcmp(b + 8, "WEBP", 4) != 0) return 0;
    if ((unsigned long long)le32(b + 4) + 8 != n) return 0;
    size_t i = 12;
    int image = 0;
    while (i + 8 <= n) {
        const unsigned char *cc = b + i;
        unsigned sz = le32(b + i + 4);
        if (sz > n - i - 8) return 0;
        const unsigned char *p = b + i + 8;
        if (memcmp(cc, "VP8X", 4) == 0) {
            if (sz < 10) return 0;
            *w = 1 + le24(p + 4);
            *h = 1 + le24(p + 7);
            if (!*w || !*h) return 0;
            image = 1;
        } else if (memcmp(cc, "VP8 ", 4) == 0) {
            if (sz < 10 || p[3] != 0x9D || p[4] != 0x01 || p[5] != 0x2A)
                return 0;
            *w = le16(p + 6) & 0x3FFF;
            *h = le16(p + 8) & 0x3FFF;
            if (!*w || !*h) return 0;
            image = 1;
        } else if (memcmp(cc, "VP8L", 4) == 0) {
            if (sz < 5 || p[0] != 0x2F) return 0;
            unsigned bits = le32(p + 1);
            *w = 1 + (bits & 0x3FFF);
            *h = 1 + ((bits >> 14) & 0x3FFF);
            image = 1;
        }
        i += 8 + sz + (sz & 1);
    }
    return image && i == n;
}

static int validate_image_file(const char *path, const char **ctype,
                               unsigned *w, unsigned *h) {
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return 0; }
    long sz = ftell(f);
    if (sz <= 0 || (unsigned long long)sz > GLON_MEDIA_MAX_UPLOAD) {
        fclose(f);
        return 0;
    }
    if (fseek(f, 0, SEEK_SET) != 0) { fclose(f); return 0; }
    unsigned char *buf = malloc((size_t)sz);
    if (!buf) { fclose(f); return 0; }
    size_t got = fread(buf, 1, (size_t)sz, f);
    fclose(f);
    if (got != (size_t)sz) { free(buf); return 0; }
    int ok = 0;
    *ctype = NULL;
    if (validate_png(buf, got, w, h)) {
        *ctype = "image/png";
        ok = 1;
    } else if (validate_jpeg(buf, got, w, h)) {
        *ctype = "image/jpeg";
        ok = 1;
    } else if (validate_gif(buf, got, w, h)) {
        *ctype = "image/gif";
        ok = 1;
    } else if (validate_webp(buf, got, w, h)) {
        *ctype = "image/webp";
        ok = 1;
    }
    free(buf);
    return ok;
}

/* ---- pending prepare ----------------------------------------------------- */

int glon_media_prepare(const char *token, const char *user_id,
                       const char *csrf, char *err, size_t errcap) {
    if (!media_ready) {
        snprintf(err, errcap, "image media service is unavailable");
        return 503;
    }
    if (!is_hex(token, 64) || !is_digits(user_id, 20) ||
        !csrf || !csrf[0] || strlen(csrf) > 128 ||
        strchr(csrf, '\n') || strchr(csrf, '\r')) {
        snprintf(err, errcap, "invalid upload preparation");
        return 400;
    }
    unsigned long long uid = parse_u64(user_id);
    if (uid == 0) {
        snprintf(err, errcap, "invalid upload preparation");
        return 400;
    }
    char path[MEDIA_PATH_CAP];
    if (media_join(path, sizeof path, "pending", token) != 0) {
        snprintf(err, errcap, "media path too long");
        return 500;
    }
    time_t now = time(NULL);
    char data[256];
    int dlen = snprintf(data, sizeof data, "%s\n%llu\n%lld\n",
                        csrf, uid, (long long)now);
    if (dlen <= 0 || (size_t)dlen >= sizeof data) {
        snprintf(err, errcap, "upload metadata too long");
        return 400;
    }
    pthread_mutex_lock(&media_lock);
    sweep_pending_locked();
    unsigned total = 0, mine = 0;
    pending_stats_locked(uid, &total, &mine);
    if (total >= GLON_MEDIA_MAX_PENDING ||
        mine >= GLON_MEDIA_MAX_PENDING_USER) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "too many pending uploads");
        return 503;
    }
    if (!rate_add_locked(uid, 0)) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "upload preparation rate limit");
        return 429;
    }
    int wr = write_atomic(path, data, (size_t)dlen);
    pthread_mutex_unlock(&media_lock);
    if (wr != 0) {
        snprintf(err, errcap, "cannot store upload preparation");
        return 500;
    }
    return 0;
}

/* ---- upload receive ------------------------------------------------------ */

static int claim_pending(const char *token, const char *csrf,
                         unsigned long long *uid, char *active_path,
                         size_t active_cap, char *err, size_t errcap) {
    char path[MEDIA_PATH_CAP];
    if (media_join(path, sizeof path, "pending", token) != 0) {
        snprintf(err, errcap, "media path too long");
        return 500;
    }
    char data[256];
    size_t n = 0;
    pthread_mutex_lock(&media_lock);
    if (read_small(path, data, sizeof data, &n) != 0) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "unknown or used upload token");
        return 403;
    }
    char *nl = strchr(data, '\n');
    if (!nl) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "invalid upload token state");
        return 403;
    }
    *nl = 0;
    if (strcmp(data, csrf) != 0) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "csrf token required");
        return 403;
    }
    char *u = nl + 1;
    char *nl2 = strchr(u, '\n');
    if (!nl2) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "invalid upload token state");
        return 403;
    }
    *nl2 = 0;
    if (!is_digits(u, 20)) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "invalid upload token state");
        return 403;
    }
    unsigned long long parsed = parse_u64(u);
    if (parsed == 0) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "invalid upload token state");
        return 403;
    }
    char *created = nl2 + 1;
    char *nl3 = strchr(created, '\n');
    if (nl3) *nl3 = 0;
    if (!is_digits(created, 20) ||
        time(NULL) - (time_t)parse_u64(created) > GLON_MEDIA_PENDING_TTL_SEC) {
        (void)media_unlink(path);
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "upload token expired");
        return 403;
    }
    if (!active_begin_locked(parsed)) {
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "too many simultaneous uploads");
        return 429;
    }
    if (!rate_add_locked(parsed, 1)) {
        active_end_locked(parsed);
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "upload rate limit");
        return 429;
    }
    if (snprintf(active_path, active_cap, "%s.active", path) >=
        (int)active_cap) {
        active_end_locked(parsed);
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "media path too long");
        return 500;
    }
    (void)media_unlink(active_path);
    if (media_rename(path, active_path) != 0) {
        active_end_locked(parsed);
        pthread_mutex_unlock(&media_lock);
        snprintf(err, errcap, "upload token already in use");
        return 409;
    }
    *uid = parsed;
    pthread_mutex_unlock(&media_lock);
    return 0;
}

int glon_media_upload_path(const char *path) {
    static const char prefix[] = "/api/images/upload/";
    return path && strncmp(path, prefix, sizeof prefix - 1) == 0;
}

int glon_media_handle_upload(struct mg_connection *conn,
                             const char *method, const char *path) {
    if (!media_ready) return media_send_text(conn, 503, "image service unavailable");
    if (strcasecmp(method, "PUT") != 0 && strcasecmp(method, "POST") != 0)
        return media_send_text(conn, 405, "method not allowed");
    static const char prefix[] = "/api/images/upload/";
    if (strncmp(path, prefix, sizeof prefix - 1) != 0)
        return media_send_text(conn, 404, "not found");
    const char *token = path + sizeof prefix - 1;
    if (!is_hex(token, 64))
        return media_send_text(conn, 403, "invalid upload token");

    const char *ce = mg_get_header(conn, "Content-Encoding");
    if (ce && !header_ci_equal(ce, "identity"))
        return media_send_text(conn, 415, "content encoding not supported");
    const char *ct = mg_get_header(conn, "Content-Type");
    if (!ct || (!header_ci_prefix(ct, "image/") &&
                !header_ci_equal(ct, "application/octet-stream")))
        return media_send_text(conn, 415, "unsupported content type");
    const char *csrf = mg_get_header(conn, "X-CSRF-Token");
    if (!csrf || !csrf[0])
        return media_send_text(conn, 403, "csrf token required");

    /* Reject ambiguous or impossible framing before claiming the one-time
     * token.  A client cannot make the host disagree with the proxy about
     * which length governs the body. */
    const struct mg_request_info *ri = mg_get_request_info(conn);
    long long declared = ri ? ri->content_length : -1;
    const char *te = mg_get_header(conn, "Transfer-Encoding");
    const char *clh = mg_get_header(conn, "Content-Length");
    int chunked = te && text_ci_contains(te, "chunked");
    if (chunked && ((clh && clh[0]) || declared >= 0))
        return media_send_text(conn, 400, "ambiguous body framing");
    if (declared == 0)
        return media_send_text(conn, 400, "empty image upload");
    if (declared > (long long)GLON_MEDIA_MAX_UPLOAD)
        return media_send_text(conn, 413, "image too large");
    if (declared < 0 && !chunked)
        return media_send_text(conn, 411, "Content-Length required");

    char err[128];
    char active[MEDIA_PATH_CAP];
    unsigned long long uid = 0;
    int claim = claim_pending(token, csrf, &uid, active, sizeof active,
                              err, sizeof err);
    if (claim != 0) return media_send_text(conn, claim, err);

    char tmp[MEDIA_PATH_CAP];
    char tmp_name[128];
    snprintf(tmp_name, sizeof tmp_name, "%s.part", token);
    if (media_join(tmp, sizeof tmp, "tmp", tmp_name) != 0) {
        pthread_mutex_lock(&media_lock);
        active_end_locked(uid);
        pthread_mutex_unlock(&media_lock);
        (void)media_unlink(active);
        return media_send_text(conn, 500, "media path too long");
    }
    (void)media_unlink(tmp);
    int fd = media_open_excl(tmp);
    if (fd < 0) {
        pthread_mutex_lock(&media_lock);
        active_end_locked(uid);
        pthread_mutex_unlock(&media_lock);
        (void)media_unlink(active);
        return media_send_text(conn, 500, "cannot create upload file");
    }

    unsigned char buf[MEDIA_READ_BUF];
    unsigned long long received = 0;
    int fail = 0;
    const char *failmsg = "upload failed";
    time_t started = time(NULL);
    for (;;) {
        size_t want = sizeof buf;
        if (declared >= 0) {
            unsigned long long remaining = (unsigned long long)declared - received;
            if (remaining == 0) break;
            if (want > remaining) want = (size_t)remaining;
        }
        int n = mg_read(conn, buf, want);
        if (n <= 0) {
            if (declared >= 0) {
                fail = 400;
                failmsg = "incomplete image upload";
            }
            break;
        }
        if (received + (unsigned long long)n > GLON_MEDIA_MAX_UPLOAD) {
            fail = 413;
            failmsg = "image too large";
            break;
        }
        if (time(NULL) - started > GLON_MEDIA_UPLOAD_TIMEOUT_SEC) {
            fail = 408;
            failmsg = "upload timeout";
            break;
        }
        if (write_all_fd(fd, buf, (size_t)n) != 0) {
            fail = 500;
            failmsg = "cannot store upload";
            break;
        }
        received += (unsigned long long)n;
    }
    if (media_close(fd) != 0 && !fail) {
        fail = 500;
        failmsg = "cannot close upload";
    }
    if (!fail && received == 0) {
        fail = 400;
        failmsg = "empty image upload";
    }
    const char *ctype = NULL;
    unsigned iw = 0, ih = 0;
    if (!fail && !validate_image_file(tmp, &ctype, &iw, &ih)) {
        fail = 415;
        failmsg = "unsupported or malformed image";
    }

    char final[MEDIA_PATH_CAP];
    char meta[MEDIA_PATH_CAP];
    char meta_tmp[MEDIA_PATH_CAP];
    char id[33];
    if (!fail) {
        unsigned char raw[16];
        if (RAND_bytes(raw, sizeof raw) != 1) {
            fail = 500;
            failmsg = "cannot generate attachment id";
        } else {
            static const char hex[] = "0123456789abcdef";
            for (unsigned i = 0; i < sizeof raw; i++) {
                id[i * 2] = hex[raw[i] >> 4];
                id[i * 2 + 1] = hex[raw[i] & 15];
            }
            id[32] = 0;
            if (media_path(final, sizeof final, id) != 0 ||
                snprintf(meta, sizeof meta, "%s.meta", final) >= (int)sizeof meta ||
                snprintf(meta_tmp, sizeof meta_tmp, "%s.tmp", meta) >=
                    (int)sizeof meta_tmp) {
                fail = 500;
                failmsg = "media path too long";
            }
        }
    }

    char meta_data[160];
    int meta_len = 0;
    if (!fail) {
        meta_len = snprintf(meta_data, sizeof meta_data, "%s\n%u\n%u\n%llu\n",
                            ctype, iw, ih, received);
        if (meta_len <= 0 || (size_t)meta_len >= sizeof meta_data) {
            fail = 500;
            failmsg = "metadata too long";
        }
    }

    if (!fail) {
        pthread_mutex_lock(&media_lock);
        unsigned long long add = received + (unsigned long long)meta_len;
        if (media_used + add > media_quota) {
            pthread_mutex_unlock(&media_lock);
            fail = 507;
            failmsg = "image storage quota exceeded";
        } else {
            (void)media_unlink(meta_tmp);
            int fd_meta = media_open_excl(meta_tmp);
            int ok = fd_meta >= 0 &&
                     write_all_fd(fd_meta, (const unsigned char *)meta_data,
                                  (size_t)meta_len) == 0 &&
                     media_close(fd_meta) == 0;
            if (ok && media_rename(tmp, final) != 0) ok = 0;
            if (ok && media_rename(meta_tmp, meta) != 0) {
                (void)media_unlink(final);
                ok = 0;
            }
            if (!ok) {
                (void)media_unlink(meta_tmp);
                (void)media_unlink(final);
                pthread_mutex_unlock(&media_lock);
                fail = 500;
                failmsg = "cannot commit image";
            } else {
                media_used += add;
                pthread_mutex_unlock(&media_lock);
            }
        }
    }

    /* The token is single-use on every terminal path. */
    (void)media_unlink(active);
    (void)media_unlink(tmp);
    pthread_mutex_lock(&media_lock);
    active_end_locked(uid);
    pthread_mutex_unlock(&media_lock);

    if (fail) return media_send_text(conn, fail, failmsg);

    char body[256];
    snprintf(body, sizeof body,
             "{\"id\":\"%s\",\"url\":\"/media/%s\","
             "\"content_type\":\"%s\",\"width\":%u,\"height\":%u,"
             "\"bytes\":%llu}",
             id, id, ctype, iw, ih, received);
    return media_send_json(conn, 201, body);
}

/* Store host-fetched bytes through the same validation/quota path as uploads.
 * This is used by the optional preview service for Open Graph images. */
int glon_media_store_bytes(const unsigned char *data, size_t len,
                           char *id_out, size_t id_cap,
                           char *ctype_out, size_t ctype_cap,
                           char *err, size_t errcap) {
    if (!media_ready) {
        snprintf(err, errcap, "media service unavailable");
        return -1;
    }
    if (!data || len == 0 || len > GLON_MEDIA_MAX_UPLOAD) {
        snprintf(err, errcap, "invalid image size");
        return -1;
    }
    unsigned char raw[16];
    if (RAND_bytes(raw, sizeof raw) != 1) {
        snprintf(err, errcap, "cannot generate temporary media id");
        return -1;
    }
    static const char hex[] = "0123456789abcdef";
    char temp_name[33];   /* 16 random bytes -> exactly 32 lowercase hex + NUL */
    for (unsigned i = 0; i < sizeof raw; i++) {
        temp_name[i * 2] = hex[raw[i] >> 4];
        temp_name[i * 2 + 1] = hex[raw[i] & 15];
    }
    temp_name[32] = 0;
    char tmp[MEDIA_PATH_CAP];
    char tmp_name[128];
    snprintf(tmp_name, sizeof tmp_name, "%s.part", temp_name);
    if (media_join(tmp, sizeof tmp, "tmp", tmp_name) != 0) {
        snprintf(err, errcap, "media path too long");
        return -1;
    }
    int fd = media_open_excl(tmp);
    if (fd < 0) {
        snprintf(err, errcap, "cannot create preview image");
        return -1;
    }
    int wr = write_all_fd(fd, data, len);
    int cl = media_close(fd);
    if (wr != 0 || cl != 0) {
        (void)media_unlink(tmp);
        snprintf(err, errcap, "cannot write preview image");
        return -1;
    }

    const char *ctype = NULL;
    unsigned iw = 0, ih = 0;
    if (!validate_image_file(tmp, &ctype, &iw, &ih)) {
        (void)media_unlink(tmp);
        snprintf(err, errcap, "unsupported image");
        return -1;
    }

    char id[33];
    char final[MEDIA_PATH_CAP];
    char meta[MEDIA_PATH_CAP];
    char meta_tmp[MEDIA_PATH_CAP];
    snprintf(id, sizeof id, "%s", temp_name);
    if (media_path(final, sizeof final, id) != 0 ||
        snprintf(meta, sizeof meta, "%s.meta", final) >= (int)sizeof meta ||
        snprintf(meta_tmp, sizeof meta_tmp, "%s.tmp", meta) >=
            (int)sizeof meta_tmp) {
        (void)media_unlink(tmp);
        snprintf(err, errcap, "media path too long");
        return -1;
    }
    char meta_data[160];
    int meta_len = snprintf(meta_data, sizeof meta_data, "%s\n%u\n%u\n%llu\n",
                            ctype, iw, ih, (unsigned long long)len);
    if (meta_len <= 0 || (size_t)meta_len >= sizeof meta_data) {
        (void)media_unlink(tmp);
        snprintf(err, errcap, "metadata too long");
        return -1;
    }

    int ok = 0;
    pthread_mutex_lock(&media_lock);
    unsigned long long add = (unsigned long long)len + (unsigned long long)meta_len;
    if (media_used + add <= media_quota) {
        (void)media_unlink(meta_tmp);
        int mfd = media_open_excl(meta_tmp);
        ok = mfd >= 0 &&
             write_all_fd(mfd, (const unsigned char *)meta_data,
                          (size_t)meta_len) == 0 &&
             media_close(mfd) == 0;
        if (ok && media_rename(tmp, final) != 0) ok = 0;
        if (ok && media_rename(meta_tmp, meta) != 0) {
            (void)media_unlink(final);
            ok = 0;
        }
        if (ok) media_used += add;
    }
    pthread_mutex_unlock(&media_lock);
    if (!ok) {
        (void)media_unlink(tmp);
        (void)media_unlink(meta_tmp);
        snprintf(err, errcap, "image storage quota or commit failed");
        return -1;
    }
    if (id_out && id_cap) snprintf(id_out, id_cap, "%s", id);
    if (ctype_out && ctype_cap) snprintf(ctype_out, ctype_cap, "%s", ctype);
    return 0;
}

/* ---- streaming download -------------------------------------------------- */

int glon_media_serve(struct mg_connection *conn, const char *id) {
    if (!media_ready || !glon_media_valid_id(id))
        return media_send_text(conn, 404, "not found");
    char path[MEDIA_PATH_CAP];
    char meta[MEDIA_PATH_CAP];
    if (media_path(path, sizeof path, id) != 0 ||
        snprintf(meta, sizeof meta, "%s.meta", path) >= (int)sizeof meta)
        return media_send_text(conn, 404, "not found");

    FILE *mf = fopen(meta, "rb");
    if (!mf) return media_send_text(conn, 404, "not found");
    char ctype[64] = {0}, width[32] = {0}, height[32] = {0}, bytes[32] = {0};
    char *ok = fgets(ctype, sizeof ctype, mf);
    ok = ok ? fgets(width, sizeof width, mf) : NULL;
    ok = ok ? fgets(height, sizeof height, mf) : NULL;
    ok = ok ? fgets(bytes, sizeof bytes, mf) : NULL;
    fclose(mf);
    if (!ok) return media_send_text(conn, 404, "not found");
    ctype[strcspn(ctype, "\r\n")] = 0;
    width[strcspn(width, "\r\n")] = 0;
    height[strcspn(height, "\r\n")] = 0;
    bytes[strcspn(bytes, "\r\n")] = 0;
    if (!(strcmp(ctype, "image/png") == 0 ||
          strcmp(ctype, "image/jpeg") == 0 ||
          strcmp(ctype, "image/gif") == 0 ||
          strcmp(ctype, "image/webp") == 0))
        return media_send_text(conn, 404, "not found");
    if (!is_digits(bytes, 20)) return media_send_text(conn, 404, "not found");
    unsigned long long len = parse_u64(bytes);
    if (len == 0 || len > GLON_MEDIA_MAX_UPLOAD)
        return media_send_text(conn, 404, "not found");

    media_stat_t st;
    if (MEDIA_STAT(path, &st) != 0 || !MEDIA_ISREG(st.st_mode) ||
        (unsigned long long)st.st_size != len)
        return media_send_text(conn, 404, "not found");

    FILE *f = fopen(path, "rb");
    if (!f) return media_send_text(conn, 404, "not found");
    char clen[32];
    char disp[96];
    snprintf(clen, sizeof clen, "%llu", len);
    snprintf(disp, sizeof disp, "inline; filename=\"%s\"", id);
    int bad = mg_response_header_start(conn, 200) < 0 ||
              mg_response_header_add(conn, "Content-Type", ctype, -1) < 0 ||
              mg_response_header_add(conn, "Content-Length", clen, -1) < 0 ||
              mg_response_header_add(conn, "Connection", "close", -1) < 0 ||
              mg_response_header_add(conn, "Cache-Control", "private, max-age=86400, immutable", -1) < 0 ||
              mg_response_header_add(conn, "X-Content-Type-Options", "nosniff", -1) < 0 ||
              mg_response_header_add(conn, "Content-Disposition", disp, -1) < 0 ||
              mg_response_header_add(conn, "Cross-Origin-Resource-Policy", "same-origin", -1) < 0 ||
              mg_response_header_add(conn, "Referrer-Policy", "no-referrer", -1) < 0 ||
              mg_response_header_send(conn) < 0;
    if (bad) { fclose(f); return -1; }
    unsigned char buf[MEDIA_READ_BUF];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (mg_write(conn, buf, (int)n) != (int)n) { fclose(f); return -1; }
    }
    int err = ferror(f);
    fclose(f);
    return err ? -1 : 0;
}

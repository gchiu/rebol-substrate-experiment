/* glon_win_compat.h - small MSVC compatibility shim for the optional HTTP
 * module.  It maps the POSIX primitives used by glon_http.c onto Win32.
 * This file is a host portability layer; it changes no Glon semantics. */
#ifndef GLON_WIN_COMPAT_H
#define GLON_WIN_COMPAT_H
#include <windows.h>
#include <signal.h>
#include <string.h>
#include <time.h>

typedef CRITICAL_SECTION pthread_mutex_t;
#define PTHREAD_MUTEX_INITIALIZER {0}
#define pthread_mutex_init(m, a) InitializeCriticalSection(m)
#define pthread_mutex_lock(m) EnterCriticalSection(m)
#define pthread_mutex_unlock(m) LeaveCriticalSection(m)
#define pthread_mutex_destroy(m) DeleteCriticalSection(m)

typedef CONDITION_VARIABLE pthread_cond_t;
#define pthread_cond_init(c, a) InitializeConditionVariable(c)
#define pthread_cond_destroy(c) ((void)(c))
#define pthread_cond_signal(c) WakeConditionVariable(c)
#define pthread_cond_broadcast(c) WakeAllConditionVariable(c)
#define pthread_cond_wait(c, m) (SleepConditionVariableCS((c), (m), INFINITE) ? 0 : -1)

/* glon_http passes an absolute CLOCK_REALTIME deadline.  Convert it to the
 * relative millisecond timeout that the Win32 condition variable takes. */
static __inline int glon_win_cond_timedwait(pthread_cond_t *c,
                                            pthread_mutex_t *m,
                                            const struct timespec *deadline) {
    FILETIME ft;
    ULARGE_INTEGER ticks;
    GetSystemTimeAsFileTime(&ft);
    ticks.LowPart = ft.dwLowDateTime;
    ticks.HighPart = ft.dwHighDateTime;
    /* FILETIME is 100ns ticks since 1601; convert to the Unix epoch. */
    long long now_ns100 = (long long)ticks.QuadPart - 116444736000000000LL;
    long long now_sec = now_ns100 / 10000000LL;
    long long now_nsec = (now_ns100 % 10000000LL) * 100LL;
    long long ms = (deadline->tv_sec - now_sec) * 1000LL
                 + (deadline->tv_nsec - now_nsec) / 1000000LL;
    if (ms < 0) ms = 0;
    if (ms > 0x7fffffffLL) ms = 0x7fffffffLL;
    return SleepConditionVariableCS(c, m, (DWORD)ms) ? 0 : -1;
}
#define pthread_cond_timedwait(c, m, t) glon_win_cond_timedwait((c), (m), (t))

#define strcasecmp _stricmp
#ifndef usleep
#define usleep(us) Sleep((DWORD)((us) / 1000))
#endif
#endif /* GLON_WIN_COMPAT_H */

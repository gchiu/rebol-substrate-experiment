/* The benchmarks' clock_gettime where the C library has none (Windows, zig). */
#include <time.h>
#ifndef CLOCK_MONOTONIC
#define CLOCK_MONOTONIC 1
__declspec(dllimport) int __stdcall QueryPerformanceCounter(long long *);
__declspec(dllimport) int __stdcall QueryPerformanceFrequency(long long *);
static inline int clock_gettime(int id, struct timespec *t) {
    long long n, f;
    (void)id;
    QueryPerformanceCounter(&n); QueryPerformanceFrequency(&f);
    t->tv_sec = n / f; t->tv_nsec = (long)(n % f * 1000000000 / f);
    return 0;
}
#endif

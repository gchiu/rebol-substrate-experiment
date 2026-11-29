#ifndef GV_PLATFORM_H
#define GV_PLATFORM_H

/* gv_platform.h -- the few operating-system services the View host needs,
 * one portable interface (GV-PORT-1 Phase 2).  Implemented in
 * src/gv_platform.c for Win32 and POSIX (Linux, macOS).  Paths are UTF-8 on
 * every platform. */

#include <stdio.h>

/* a monotonic clock in milliseconds (timing only; its origin is arbitrary) */
double gv_platform_now_ms(void);

/* fopen with a UTF-8 path (Windows: converted to UTF-16 for _wfopen; NULL
 * for a path that is not valid UTF-8) */
FILE *gv_platform_fopen(const char *path, const char *mode);

/* move FROM over TO, replacing TO if it exists, as one step where the system
 * allows it (POSIX rename; Windows MoveFileExW with REPLACE_EXISTING and
 * WRITE_THROUGH -- plain rename() fails on Windows when TO exists).
 * 0 on success */
int gv_platform_replace_file(const char *from, const char *to);

/* 1 if REL is a safe path below an application root, on any platform:
 * not empty, at most 900 bytes, relative ('/' or '\' first is refused:
 * absolute, root-relative and UNC paths), no '\' at all, no ':' (a drive
 * "C:", a drive-relative "C:x", an NTFS stream "x:y"), no ".." anywhere
 * (traversal; as before, also inside a name), no control characters, and no
 * component that is a Windows device name (CON, PRN, AUX, NUL, COM1-9,
 * LPT1-9, with or without an extension).  0 otherwise. */
int gv_platform_rel_path_ok(const char *rel);

/* 1 if PATH is absolute and must not be joined to the application root:
 * '/' or '\' first on every platform; on Windows also a drive prefix
 * ("C:/x", "C:\x", and the drive-relative "C:x").  0 otherwise
 * (GV-PORT-1 Phase 3: the host joined "D:/..." to its root). */
int gv_platform_path_is_absolute(const char *path);

#endif

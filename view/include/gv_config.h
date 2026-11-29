#ifndef GV_CONFIG_H
#define GV_CONFIG_H

/* gv_config.h -- optional, platform-specific View components (GV-PORT-1).
 *
 * The portable View core (View, the SDL2 + Cairo + Pango backend, native SDL
 * windows, VID widgets, Intent, tables) builds on every platform.  Two
 * foreign-component providers and the WSLg window diagnostics are Linux /
 * X11 only and are optional:
 *
 *   GV_HAVE_X11     the x11-edit provider (FOREIGN-1, gv_host_x11.c), the
 *                   X11 window id as the native parent of hosted components,
 *                   and the WSLg/X11 window diagnostics in gv_backend_sdl.c.
 *                   Needs the X11 headers at compile time; libX11 itself is
 *                   loaded at run time (dlopen).
 *   GV_HAVE_WEBKIT  the browser provider (FOREIGN-2, gv_host_webkit.c):
 *                   WebKitGTK loaded at run time and embedded with XEmbed, so
 *                   it also needs GV_HAVE_X11.
 *
 * Defaults: both on for Linux (and other non-Apple Unix with X11), both off
 * for Windows and macOS.  Either can be set explicitly with -D (view/Makefile:
 * GV_X11=0|1, GV_WEBKIT=0|1).  When a provider is not built, its kind is not
 * registered: an application that asks for it gets the host's ordinary
 * "failed" event ("no provider of kind ..."), exactly as for any unknown kind.
 */

#ifndef GV_HAVE_X11
#  if defined(_WIN32) || defined(__APPLE__)
#    define GV_HAVE_X11 0
#  elif defined(__linux__) || defined(__unix__)
#    define GV_HAVE_X11 1
#  else
#    define GV_HAVE_X11 0
#  endif
#endif

#ifndef GV_HAVE_WEBKIT
#  define GV_HAVE_WEBKIT GV_HAVE_X11
#endif

#if GV_HAVE_WEBKIT && !GV_HAVE_X11
#  error "GV_HAVE_WEBKIT needs GV_HAVE_X11 (the browser is embedded with XEmbed)"
#endif

#endif

/* glon_preview.h - optional bounded webpage metadata fetch for Glon Worlds.
 *
 * This host service is compiled only for MODULES=...,preview.  It fetches an
 * HTTP/HTTPS page with an isolated libcurl handle, rejects non-public network
 * targets and unsafe redirects, parses a small set of metadata tags, and can
 * fetch an Open Graph image through glon_media_store_bytes() so preview images
 * obey the W5.4A validation and storage quota.
 *
 * The Glon application never receives a socket, URL body or remote image
 * bytes; it receives a bounded JSON preview object.  Screenshots are a future
 * external-renderer interface; this module never runs a browser.
 */
#ifndef GLON_PREVIEW_H
#define GLON_PREVIEW_H

#include <stddef.h>

#define GLON_PREVIEW_MAX_URL 2048u
#define GLON_PREVIEW_MAX_HTML (256u * 1024u)
#define GLON_PREVIEW_MAX_IMAGE (2u * 1024u * 1024u)
#define GLON_PREVIEW_MAX_REDIRECTS 3
#define GLON_PREVIEW_TIMEOUT_SEC 5
#define GLON_PREVIEW_MAX_ACTIVE 2u
#define GLON_PREVIEW_MAX_ACTIVE_USER 1u
#define GLON_PREVIEW_PER_MIN 10u

/* media_root must already be initialized by glon_media_init().  allow_loopback
 * is a test-only relaxation used by the local fixture server; production must
 * leave it zero. */
int glon_preview_init(const char *media_root, int allow_loopback,
                      char *err, size_t errcap);
void glon_preview_shutdown(void);

/* Fetch metadata for one URL.  On return *status is an HTTP-like status and
 * body contains a bounded JSON object.  The URL is supplied decoded. */
int glon_preview_fetch(const char *url, const char *user_id,
                       int *status, char *body, size_t body_cap,
                       char *err, size_t errcap);

#endif /* GLON_PREVIEW_H */

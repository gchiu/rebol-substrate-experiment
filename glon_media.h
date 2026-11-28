/* glon_media.h - bounded binary image upload/storage for the optional HTTPS host.
 *
 * This is deliberately separate from the ordinary HTTP request body path.  A
 * normal request body remains capped at GLON_HTTP_REQUEST_BODY_HARD (4096
 * bytes); only the dedicated /api/images/upload/<token> route uses this
 * streaming service, and only after Glon has authenticated the user, checked
 * CSRF and asked the host to create a one-time pending upload token.
 *
 * Binary data never enters the Glon managed heap.  The host streams it to a
 * temporary file, validates the image structure, and atomically renames it to
 * an immutable server-generated id under the media root.  Glon stores only the
 * attachment id in the message record; downloads are streamed by the host.
 */
#ifndef GLON_MEDIA_H
#define GLON_MEDIA_H

#include <stddef.h>

struct mg_connection;

#define GLON_MEDIA_MAX_UPLOAD        (2u * 1024u * 1024u)
#define GLON_MEDIA_DEFAULT_QUOTA     (1024ull * 1024ull * 1024ull)
#define GLON_MEDIA_MAX_ACTIVE        4u
#define GLON_MEDIA_MAX_ACTIVE_USER   1u
#define GLON_MEDIA_MAX_PENDING       64u
#define GLON_MEDIA_MAX_PENDING_USER  8u
#define GLON_MEDIA_PENDING_TTL_SEC   600
#define GLON_MEDIA_PREPARE_PER_MIN   60u
#define GLON_MEDIA_UPLOAD_PER_MIN    30u
#define GLON_MEDIA_UPLOAD_TIMEOUT_SEC 30

/* Create media/, media/tmp and media/pending underneath root and discard stale
 * temporary/pending files.  quota == 0 selects the default. */
int glon_media_init(const char *root, unsigned long long quota,
                    char *err, size_t errcap);
void glon_media_shutdown(void);

/* True for the exact upload prefix; the caller must dispatch the request to
 * glon_media_handle_upload before applying the ordinary 4096-byte body cap. */
int glon_media_upload_path(const char *path);

/* Handle one PUT/POST upload.  Sends the HTTP response itself and returns the
 * response status.  The request body is streamed and bounded; no Glon string is
 * created for it. */
int glon_media_handle_upload(struct mg_connection *conn,
                             const char *method, const char *path);

/* Called after a successful authenticated /api/images/prepare response.  The
 * host owns the pending file; Glon supplies the random token, its user id and
 * the CSRF token it validated.  Returns 0 on success or an HTTP status code. */
int glon_media_prepare(const char *token, const char *user_id,
                       const char *csrf, char *err, size_t errcap);

/* Stream one stored image by its 32-hex attachment id.  Sends the response
 * itself (including a 404) and returns 0, or -1 if writing failed. */
int glon_media_serve(struct mg_connection *conn, const char *id);

/* Strict 32-lowercase-hex attachment id. */
int glon_media_valid_id(const char *id);

/* Validate and atomically store host-fetched image bytes using the same
 * W5.4A validation, quota and media layout as uploads.  Returns 0 and a
 * 32-hex id/content type, or -1 with an error.  Used by the preview host. */
int glon_media_store_bytes(const unsigned char *data, size_t len,
                           char *id_out, size_t id_cap,
                           char *ctype_out, size_t ctype_cap,
                           char *err, size_t errcap);

#endif /* GLON_MEDIA_H */

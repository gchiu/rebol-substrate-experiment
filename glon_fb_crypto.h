/* glon_fb_crypto.h - optional Firebird crypto primitives for the Glon CLI.
 *
 * SRP256 authentication and ChaCha/ChaCha64 wire encryption.  This is a
 * primitive service only: packets and protocol state stay in Glon.
 *
 * Secrets never cross this boundary: SRP handles own password/private values,
 * session handles own K, cipher handles own the stretched key.  All are
 * generation-checked opaque 16-byte hex tokens.
 */
#ifndef GLON_FB_CRYPTO_H
#define GLON_FB_CRYPTO_H

#include <stddef.h>
#include <stdint.h>

#define GLON_FB_MAX_HANDLES  32u
#define GLON_FB_MAX_USER     63u
#define GLON_FB_MAX_PASSWORD 255u
#define GLON_FB_MAX_SALT     256u
#define GLON_FB_MAX_BHEX     512u
#define GLON_FB_MAX_IVHEX    64u
#define GLON_FB_MAX_PLUGIN   16u
#define GLON_FB_MAX_DATA     65536u

enum {
    GLON_FB_OP_SRP_BEGIN = 1,
    GLON_FB_OP_SRP_PROOF = 2,
    GLON_FB_OP_CLOSE = 3,
    GLON_FB_OP_CHACHA_OPEN = 4,
    GLON_FB_OP_CHACHA_CRYPT = 5
};

enum {
    GLON_FB_OK = 0,
    GLON_FB_BAD_SPEC,
    GLON_FB_INVALID_HANDLE,
    GLON_FB_STALE_HANDLE,
    GLON_FB_LIMIT,
    GLON_FB_UNSUPPORTED,
    GLON_FB_AUTH,
    GLON_FB_RANGE,
    GLON_FB_MEMORY,
    GLON_FB_IO,
    GLON_FB_OVERFLOW,
    GLON_FB_USED
};

typedef struct {
    int report;
    /* Explicit KAT hooks; never production arguments. */
    int test_a_set;
    unsigned char test_a[128];
    size_t test_a_len;
    int test_k_set;              /* already-stretched 32-byte ChaCha key */
    unsigned char test_k[32];
    int test_counter_set;
    uint64_t test_counter;
} glon_fb_config;

typedef struct {
    unsigned op;
    unsigned id;
    unsigned char handle[16];
    char user[GLON_FB_MAX_USER + 1];
    char password[GLON_FB_MAX_PASSWORD + 1];
    size_t password_len;
    char salt[GLON_FB_MAX_SALT + 1];
    char bhex[GLON_FB_MAX_BHEX + 1];
    char plugin[GLON_FB_MAX_PLUGIN + 1];
    char ivhex[GLON_FB_MAX_IVHEX + 1];
    char direction[8];
    unsigned char payload[GLON_FB_MAX_DATA];
    const unsigned char *bytes;
    size_t bytes_len;
} glon_fb_request;

typedef struct {
    unsigned id;
    unsigned op;
    int status;
    char error[256];
    unsigned char handle[16];
    char hex[320];
    unsigned char *data;          /* owned cipher output, freed by result_free */
    size_t len;
} glon_fb_result;

typedef struct glon_fb_service glon_fb_service;

void glon_fb_config_default(glon_fb_config *cfg);
const char *glon_fb_status_word(int status);
void glon_fb_result_free(glon_fb_result *r);

int  glon_fb_init(glon_fb_service **out, const glon_fb_config *cfg,
                  char *err, size_t errcap);
/* Always returns 1: primitives are immediate and never block the evaluator. */
int  glon_fb_execute(glon_fb_service *svc, const glon_fb_request *req,
                     glon_fb_result *out, char *err, size_t errcap);
unsigned glon_fb_open_handles(const glon_fb_service *svc);
unsigned glon_fb_wipes(const glon_fb_service *svc);
void glon_fb_destroy(glon_fb_service *svc);

#endif /* GLON_FB_CRYPTO_H */

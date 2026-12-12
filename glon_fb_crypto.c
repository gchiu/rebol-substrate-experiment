/* glon_fb_crypto.c - Firebird SRP256 and ChaCha wire primitives.
 *
 * OpenSSL supplies the 1024-bit group arithmetic, SHA-1/SHA-256 and
 * cryptographically secure randomness.  libsodium supplies both ChaCha20
 * variants (12-byte nonce/32-bit counter and 8-byte nonce/64-bit counter)
 * and guarded secret memory.  Nothing here parses or builds Firebird packets.
 */
#include "glon_fb_crypto.h"

#include <openssl/bn.h>
#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <openssl/rand.h>
#include <sodium.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

typedef struct {
    int used;
    uint32_t gen;
    int type;                     /* 1 SRP, 2 session key, 3 cipher */
    union {
        struct {
            char user[GLON_FB_MAX_USER + 1];
            size_t user_len;
            unsigned char *password;
            size_t password_len;
            BIGNUM *a;
            BIGNUM *A;
            int proved;
        } srp;
        struct {
            unsigned char *k;      /* 20-byte SHA-1 SRP session key */
        } session;
        struct {
            unsigned char *key;    /* 32-byte stretched ChaCha key */
            unsigned char nonce[12];
            size_t nonce_len;      /* 12 for ChaCha, 8 for ChaCha64 */
            int plugin;            /* 1 ChaCha, 2 ChaCha64 */
            uint64_t enc_ctr;
            uint64_t dec_ctr;
            unsigned char ks[2][64]; /* per-direction keystream block */
            size_t ks_pos[2];        /* 64 = no buffered block */
        } cipher;
    } u;
} fb_handle;

struct glon_fb_service {
    glon_fb_config cfg;
    BIGNUM *N;
    BIGNUM *g;
    BIGNUM *k;
    BN_CTX *ctx;
    fb_handle h[GLON_FB_MAX_HANDLES];
    uint32_t next_gen;
    unsigned wipes;
};

static const char *N_HEX =
    "E67D2E994B2F900C3F41F08F5BB2627ED0D49EE1FE767A52EFCD565C"
    "D6E768812C3E1E9CE8F0A8BEA6CB13CD29DDEBF7A96D4A93B55D488D"
    "F099A15C89DCB0640738EB2CBDD9A8F7BAB561AB1B0DC1C6CDABF303"
    "264A08D1BCA932D1F1EE428B619D970F342ABA9A65793B8B2F041AE5"
    "364350C16F735F56ECBCA87BD57B29E7";
static const char *K_DEC =
    "1277432915985975349439481660349303019122249719989";

void glon_fb_config_default(glon_fb_config *cfg) {
    memset(cfg, 0, sizeof *cfg);
}

const char *glon_fb_status_word(int status) {
    switch (status) {
    case GLON_FB_OK: return "ok";
    case GLON_FB_BAD_SPEC: return "bad-spec";
    case GLON_FB_INVALID_HANDLE: return "invalid-handle";
    case GLON_FB_STALE_HANDLE: return "stale-handle";
    case GLON_FB_LIMIT: return "limit";
    case GLON_FB_UNSUPPORTED: return "unsupported";
    case GLON_FB_AUTH: return "auth";
    case GLON_FB_RANGE: return "range";
    case GLON_FB_MEMORY: return "memory";
    case GLON_FB_IO: return "io";
    case GLON_FB_OVERFLOW: return "overflow";
    case GLON_FB_USED: return "used";
    default: return "error";
    }
}

static void set_error(glon_fb_result *r, int status, const char *msg) {
    r->status = status;
    snprintf(r->error, sizeof r->error, "%s", msg ? msg : glon_fb_status_word(status));
}

void glon_fb_result_free(glon_fb_result *r) {
    if (!r) return;
    if (r->data && r->len) sodium_memzero(r->data, r->len);
    free(r->data);
    r->data = NULL;
    r->len = 0;
}

/* ---- handles ------------------------------------------------------------ */

static void hex_pack(unsigned char out[16], unsigned slot, uint32_t gen) {
    static const char hex[] = "0123456789abcdef";
    for (int i = 0; i < 8; i++) {
        out[i] = (unsigned char)hex[(slot >> ((7 - i) * 4)) & 0xf];
        out[8 + i] = (unsigned char)hex[(gen >> ((7 - i) * 4)) & 0xf];
    }
}

static int hexval(unsigned char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static int hex_unpack(const unsigned char in[16], unsigned *slot, uint32_t *gen) {
    uint32_t s = 0, g = 0;
    for (int i = 0; i < 8; i++) {
        int v = hexval(in[i]);
        if (v < 0) return -1;
        s = (s << 4) | (uint32_t)v;
    }
    for (int i = 0; i < 8; i++) {
        int v = hexval(in[8 + i]);
        if (v < 0) return -1;
        g = (g << 4) | (uint32_t)v;
    }
    *slot = s;
    *gen = g;
    return 0;
}

static int hex_decode(const char *s, unsigned char *out, size_t outcap, size_t *outlen) {
    size_t n = strlen(s);
    if ((n & 1) || n / 2 > outcap) return -1;
    for (size_t i = 0; i < n / 2; i++) {
        int hi = hexval((unsigned char)s[2 * i]);
        int lo = hexval((unsigned char)s[2 * i + 1]);
        if (hi < 0 || lo < 0) return -1;
        out[i] = (unsigned char)((hi << 4) | lo);
    }
    *outlen = n / 2;
    return 0;
}

static void hex_encode(const unsigned char *in, size_t n, char *out, size_t cap) {
    static const char hex[] = "0123456789abcdef";
    size_t i;
    for (i = 0; i < n && 2 * i + 2 < cap; i++) {
        out[2 * i] = hex[in[i] >> 4];
        out[2 * i + 1] = hex[in[i] & 15];
    }
    out[2 * i] = 0;
}

static void secret_free(unsigned char **p, size_t n) {
    if (*p) {
        sodium_memzero(*p, n);
        sodium_free(*p);
        *p = NULL;
    }
}

static void handle_clear(glon_fb_service *svc, fb_handle *h) {
    if (!h->used) return;
    switch (h->type) {
    case 1:
        secret_free(&h->u.srp.password, h->u.srp.password_len);
        BN_clear_free(h->u.srp.a);
        BN_free(h->u.srp.A);
        sodium_memzero(h->u.srp.user, sizeof h->u.srp.user);
        break;
    case 2:
        secret_free(&h->u.session.k, 20);
        break;
    case 3:
        secret_free(&h->u.cipher.key, 32);
        break;
    default:
        break;
    }
    sodium_memzero(h, sizeof *h);
    svc->wipes++;
}

static fb_handle *handle_new(glon_fb_service *svc, int type, glon_fb_result *r,
                             unsigned char token[16]) {
    for (unsigned i = 0; i < GLON_FB_MAX_HANDLES; i++) {
        if (!svc->h[i].used) {
            fb_handle *h = &svc->h[i];
            memset(h, 0, sizeof *h);
            h->used = 1;
            h->type = type;
            svc->next_gen++;
            if (svc->next_gen == 0) svc->next_gen++;
            h->gen = svc->next_gen;
            hex_pack(token, i, h->gen);
            return h;
        }
    }
    set_error(r, GLON_FB_LIMIT, "handle limit");
    return NULL;
}

static int handle_find(glon_fb_service *svc, const unsigned char token[16],
                       int type, fb_handle **out, glon_fb_result *r) {
    unsigned slot;
    uint32_t gen;
    if (hex_unpack(token, &slot, &gen) != 0 || slot >= GLON_FB_MAX_HANDLES) {
        set_error(r, GLON_FB_INVALID_HANDLE, "invalid handle");
        return -1;
    }
    fb_handle *h = &svc->h[slot];
    if (!h->used) { set_error(r, GLON_FB_STALE_HANDLE, "stale handle"); return -1; }
    if (h->gen != gen) { set_error(r, GLON_FB_STALE_HANDLE, "stale handle"); return -1; }
    if (type && h->type != type) {
        set_error(r, GLON_FB_INVALID_HANDLE, "wrong handle type");
        return -1;
    }
    *out = h;
    return 0;
}

/* ---- hashing and bignums ------------------------------------------------ */

typedef struct { const unsigned char *p; size_t n; } span;

static int hash_spans(const EVP_MD *md, const span *s, unsigned count,
                      unsigned char *out, unsigned *outlen) {
    EVP_MD_CTX *ctx = EVP_MD_CTX_new();
    if (!ctx) return -1;
    int ok = EVP_DigestInit_ex(ctx, md, NULL);
    for (unsigned i = 0; ok && i < count; i++)
        ok = EVP_DigestUpdate(ctx, s[i].p, s[i].n);
    if (ok) ok = EVP_DigestFinal_ex(ctx, out, outlen);
    EVP_MD_CTX_free(ctx);
    return ok ? 0 : -1;
}

static BIGNUM *bn_from_bytes(const unsigned char *p, size_t n) {
    return BN_bin2bn(p, (int)n, NULL);
}

static int bn_min_bytes(const BIGNUM *b, unsigned char *out, size_t cap, size_t *n) {
    int len = BN_num_bytes(b);
    if (len < 0 || (size_t)len > cap) return -1;
    if (len == 0) { *n = 0; return 0; }
    if (BN_bn2bin(b, out) != len) return -1;
    *n = (size_t)len;
    return 0;
}

static int bn_to_hex_lower(const BIGNUM *b, char *out, size_t cap) {
    unsigned char buf[512];
    size_t n;
    if (bn_min_bytes(b, buf, sizeof buf, &n) != 0) return -1;
    if (n == 0) {
        if (cap < 2) return -1;
        out[0] = '0'; out[1] = 0;
        return 0;
    }
    if (2 * n + 1 > cap) return -1;
    hex_encode(buf, n, out, cap);
    sodium_memzero(buf, sizeof buf);
    return 0;
}

/* Firebird's dpbItemUpper: uppercase only when every character is
 * [A-Za-z0-9_$]; otherwise the name is used verbatim.  Quoted-name
 * unquoting happens before this layer. */
static int firebird_user_upper(char *s, size_t n) {
    if (n == 0) return -1;
    int simple = 1;
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == 0) return -1;
        if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
              (c >= '0' && c <= '9') || c == '_' || c == '$') ||
            (i == 0 && c >= '0' && c <= '9')) {
            simple = 0;
        }
    }
    if (!simple) return 0;
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c >= 'a' && c <= 'z') s[i] = (char)(c - 'a' + 'A');
    }
    return 0;
}

static int valid_hex_text(const char *s, size_t max) {
    size_t n = strlen(s);
    if (n == 0 || n > max) return 0;
    for (size_t i = 0; i < n; i++)
        if (hexval((unsigned char)s[i]) < 0) return 0;
    return 1;
}

/* k = SHA1(N_min || zero_pad(N_len - g_len) || g_min) */
static BIGNUM *compute_k(const BIGNUM *N, const BIGNUM *g, int *ok) {
    unsigned char nb[256], gb[16], buf[300], out[20];
    size_t nn, gn;
    unsigned outlen = 0;
    *ok = 0;
    if (bn_min_bytes(N, nb, sizeof nb, &nn) != 0) return NULL;
    if (bn_min_bytes(g, gb, sizeof gb, &gn) != 0) return NULL;
    if (nn == 0 || gn == 0 || nn + (nn - gn) + gn > sizeof buf) return NULL;
    memcpy(buf, nb, nn);
    memset(buf + nn, 0, nn - gn);
    memcpy(buf + nn + (nn - gn), gb, gn);
    span s = { buf, nn + (nn - gn) + gn };
    if (hash_spans(EVP_sha1(), &s, 1, out, &outlen) != 0 || outlen != 20) return NULL;
    *ok = 1;
    return bn_from_bytes(out, 20);
}

/* ---- SRP ---------------------------------------------------------------- */

static int srp_begin(glon_fb_service *svc, const glon_fb_request *q,
                     glon_fb_result *r) {
    size_t ulen = strlen(q->user);
    if (ulen == 0 || ulen > GLON_FB_MAX_USER) {
        set_error(r, GLON_FB_BAD_SPEC, "user length");
        return 1;
    }
    if (q->password_len == 0 || q->password_len > GLON_FB_MAX_PASSWORD) {
        set_error(r, GLON_FB_BAD_SPEC, "password length");
        return 1;
    }
    if (memchr(q->user, 0, ulen) || memchr(q->password, 0, q->password_len)) {
        set_error(r, GLON_FB_BAD_SPEC, "NUL in credential");
        return 1;
    }

    fb_handle *h = NULL;
    unsigned char token[16];
    h = handle_new(svc, 1, r, token);
    if (!h) return 1;

    snprintf(h->u.srp.user, sizeof h->u.srp.user, "%s", q->user);
    h->u.srp.user_len = ulen;
    if (firebird_user_upper(h->u.srp.user, ulen) != 0) {
        set_error(r, GLON_FB_BAD_SPEC, "user encoding");
        handle_clear(svc, h);
        return 1;
    }

    h->u.srp.password = sodium_malloc(q->password_len ? q->password_len : 1);
    if (!h->u.srp.password) {
        set_error(r, GLON_FB_MEMORY, "password allocation");
        handle_clear(svc, h);
        return 1;
    }
    memcpy(h->u.srp.password, q->password, q->password_len);
    h->u.srp.password_len = q->password_len;

    h->u.srp.a = BN_new();
    h->u.srp.A = BN_new();
    if (!h->u.srp.a || !h->u.srp.A) {
        set_error(r, GLON_FB_MEMORY, "bignum allocation");
        handle_clear(svc, h);
        return 1;
    }

    int ok = 0;
    if (svc->cfg.test_a_set) {
        BIGNUM *ta = BN_bin2bn(svc->cfg.test_a, (int)svc->cfg.test_a_len, NULL);
        if (ta) {
            if (BN_cmp(ta, svc->N) < 0 && !BN_is_zero(ta)) {
                BN_copy(h->u.srp.a, ta);
                ok = 1;
            }
            BN_clear_free(ta);
        }
    } else {
        unsigned char rnd[128];
        if (RAND_bytes(rnd, sizeof rnd) == 1) {
            BIGNUM *tr = BN_bin2bn(rnd, sizeof rnd, NULL);
            if (tr) {
                BN_nnmod(h->u.srp.a, tr, svc->N, svc->ctx);
                BN_clear_free(tr);
                ok = 1;
            }
        }
        sodium_memzero(rnd, sizeof rnd);
    }
    if (!ok || BN_is_zero(h->u.srp.a)) {
        set_error(r, GLON_FB_IO, "random private key");
        handle_clear(svc, h);
        return 1;
    }

    for (int attempt = 0; attempt < 8; attempt++) {
        if (!BN_mod_exp_mont_consttime(h->u.srp.A, svc->g, h->u.srp.a,
                                       svc->N, svc->ctx, NULL)) {
            set_error(r, GLON_FB_IO, "public key");
            handle_clear(svc, h);
            return 1;
        }
        if (!BN_is_one(h->u.srp.A) && BN_cmp(h->u.srp.A, svc->N) < 0) break;
        if (svc->cfg.test_a_set) {
            set_error(r, GLON_FB_AUTH, "trivial public key");
            handle_clear(svc, h);
            return 1;
        }
        /* A <= 1: generate a fresh exponent. */
        unsigned char rnd[128];
        if (RAND_bytes(rnd, sizeof rnd) != 1) {
            set_error(r, GLON_FB_IO, "random private key");
            handle_clear(svc, h);
            return 1;
        }
        BIGNUM *tr = BN_bin2bn(rnd, sizeof rnd, NULL);
        sodium_memzero(rnd, sizeof rnd);
        if (!tr) {
            set_error(r, GLON_FB_MEMORY, "bignum allocation");
            handle_clear(svc, h);
            return 1;
        }
        BN_nnmod(h->u.srp.a, tr, svc->N, svc->ctx);
        BN_clear_free(tr);
    }
    if (BN_is_one(h->u.srp.A) || BN_is_zero(h->u.srp.A)) {
        set_error(r, GLON_FB_IO, "trivial public key after retries");
        handle_clear(svc, h);
        return 1;
    }

    char ahex[300];
    if (bn_to_hex_lower(h->u.srp.A, ahex, sizeof ahex) != 0) {
        set_error(r, GLON_FB_IO, "public key text");
        handle_clear(svc, h);
        return 1;
    }
    memcpy(r->handle, token, 16);
    snprintf(r->hex, sizeof r->hex, "%s", ahex);
    return 1;
}

static int srp_proof(glon_fb_service *svc, const glon_fb_request *q,
                     glon_fb_result *r) {
    fb_handle *h = NULL;
    if (handle_find(svc, q->handle, 1, &h, r) != 0) return 1;
    if (h->u.srp.proved) {
        set_error(r, GLON_FB_USED, "SRP handle already proved");
        return 1;
    }
    if (!valid_hex_text(q->salt, GLON_FB_MAX_SALT) ||
        !valid_hex_text(q->bhex, GLON_FB_MAX_BHEX)) {
        set_error(r, GLON_FB_BAD_SPEC, "salt/B hex");
        return 1;
    }

    BIGNUM *B = NULL, *u = NULL, *x = NULL, *gx = NULL, *kgx = NULL;
    BIGNUM *diff = NULL, *ux = NULL, *aux = NULL, *S = NULL;
    BIGNUM *HN = NULL, *Hg = NULL, *n3 = NULL;
    unsigned char *Kbuf = NULL;
    unsigned char *session_k = NULL;
    unsigned char ubuf[20];
    unsigned char smin[256], kraw[20];

    B = BN_new(); u = BN_new(); x = BN_new(); gx = BN_new(); kgx = BN_new();
    diff = BN_new(); ux = BN_new(); aux = BN_new(); S = BN_new();
    HN = BN_new(); Hg = BN_new(); n3 = BN_new();
    if (!B || !u || !x || !gx || !kgx || !diff || !ux || !aux || !S ||
        !HN || !Hg || !n3) {
        set_error(r, GLON_FB_MEMORY, "bignum allocation");
        goto done;
    }
    if (!BN_hex2bn(&B, q->bhex)) {
        set_error(r, GLON_FB_BAD_SPEC, "B is not hex");
        goto done;
    }
    if (BN_cmp(B, svc->N) >= 0 || BN_cmp(B, BN_value_one()) <= 0) {
        set_error(r, GLON_FB_AUTH, "trivial server public key");
        goto done;
    }

    unsigned char abuf[256], bbuf[256];
    size_t alen, blen;
    unsigned hlen = 0;
    if (bn_min_bytes(h->u.srp.A, abuf, sizeof abuf, &alen) != 0 ||
        bn_min_bytes(B, bbuf, sizeof bbuf, &blen) != 0) {
        set_error(r, GLON_FB_IO, "public key bytes");
        goto done;
    }

    /* u = SHA1(min(A) || min(B)) */
    {
        span sp[2] = { { abuf, alen }, { bbuf, blen } };
        if (hash_spans(EVP_sha1(), sp, 2, ubuf, &hlen) != 0 || hlen != 20) {
            set_error(r, GLON_FB_IO, "u hash");
            goto done;
        }
        if (!BN_bin2bn(ubuf, 20, u) || BN_is_zero(u)) {
            set_error(r, GLON_FB_AUTH, "zero scramble");
            goto done;
        }
    }

    /* h1 = SHA1(user || ':' || password); x = SHA1(salt || h1) */
    {
        unsigned char h1[20], xb[20];
        span s1[3] = {
            { (const unsigned char *)h->u.srp.user, h->u.srp.user_len },
            { (const unsigned char *)":", 1 },
            { h->u.srp.password, h->u.srp.password_len }
        };
        if (hash_spans(EVP_sha1(), s1, 3, h1, &hlen) != 0 || hlen != 20) {
            set_error(r, GLON_FB_IO, "user hash");
            goto done;
        }
        span s2[2] = {
            { (const unsigned char *)q->salt, strlen(q->salt) },
            { h1, 20 }
        };
        if (hash_spans(EVP_sha1(), s2, 2, xb, &hlen) != 0 || hlen != 20) {
            set_error(r, GLON_FB_IO, "salt hash");
            goto done;
        }
        if (!BN_bin2bn(xb, 20, x)) {
            set_error(r, GLON_FB_MEMORY, "x allocation");
            goto done;
        }
        sodium_memzero(h1, sizeof h1);
        sodium_memzero(xb, sizeof xb);
    }

    /* gx = g^x; kgx = k*gx mod N; diff = B - kgx mod N */
    if (!BN_mod_exp_mont_consttime(gx, svc->g, x, svc->N, svc->ctx, NULL) ||
        !BN_mod_mul(kgx, svc->k, gx, svc->N, svc->ctx) ||
        !BN_mod_sub(diff, B, kgx, svc->N, svc->ctx)) {
        set_error(r, GLON_FB_IO, "diff");
        goto done;
    }
    if (BN_is_negative(diff)) {
        if (!BN_add(diff, diff, svc->N)) {
            set_error(r, GLON_FB_IO, "diff normalise");
            goto done;
        }
    }
    if (!BN_mod_mul(ux, u, x, svc->N, svc->ctx) ||
        !BN_mod_add(aux, h->u.srp.a, ux, svc->N, svc->ctx) ||
        !BN_mod_exp_mont_consttime(S, diff, aux, svc->N, svc->ctx, NULL)) {
        set_error(r, GLON_FB_IO, "session secret");
        goto done;
    }

    /* K = SHA1(min(S)) */
    {
        size_t slen;
        if (bn_min_bytes(S, smin, sizeof smin, &slen) != 0) {
            set_error(r, GLON_FB_IO, "session secret bytes");
            goto done;
        }
        span sp = { smin, slen };
        if (hash_spans(EVP_sha1(), &sp, 1, kraw, &hlen) != 0 || hlen != 20) {
            set_error(r, GLON_FB_IO, "session key");
            goto done;
        }
        Kbuf = sodium_malloc(20);
        if (!Kbuf) {
            set_error(r, GLON_FB_MEMORY, "session key allocation");
            goto done;
        }
        memcpy(Kbuf, kraw, 20);
    }

    /* n3 = H1(N)^H1(g) mod N (Firebird's modPow, not XOR) */
    {
        unsigned char nb[256], gb[16], h1[20], h2[20];
        size_t nn, gn;
        if (bn_min_bytes(svc->N, nb, sizeof nb, &nn) != 0 ||
            bn_min_bytes(svc->g, gb, sizeof gb, &gn) != 0) {
            set_error(r, GLON_FB_IO, "group bytes");
            goto done;
        }
        span s1 = { nb, nn }, s2 = { gb, gn };
        if (hash_spans(EVP_sha1(), &s1, 1, h1, &hlen) != 0 || hlen != 20 ||
            hash_spans(EVP_sha1(), &s2, 1, h2, &hlen) != 0 || hlen != 20) {
            set_error(r, GLON_FB_IO, "group hash");
            goto done;
        }
        BN_free(HN); BN_free(Hg);
        HN = BN_bin2bn(h1, 20, NULL);
        Hg = BN_bin2bn(h2, 20, NULL);
        if (!HN || !Hg ||
            !BN_mod_exp(n3, HN, Hg, svc->N, svc->ctx)) {
            set_error(r, GLON_FB_IO, "group mix");
            goto done;
        }
        sodium_memzero(h1, sizeof h1);
        sodium_memzero(h2, sizeof h2);
    }

    /* M1 = SHA256(min(n3) || SHA1(user) || salt || min(A) || min(B) || K) */
    {
        unsigned char n3b[256], hub[20], proof[32];
        size_t n3len;
        if (bn_min_bytes(n3, n3b, sizeof n3b, &n3len) != 0) {
            set_error(r, GLON_FB_IO, "proof field");
            goto done;
        }
        span uh = { (const unsigned char *)h->u.srp.user, h->u.srp.user_len };
        if (hash_spans(EVP_sha1(), &uh, 1, hub, &hlen) != 0 || hlen != 20) {
            set_error(r, GLON_FB_IO, "user proof hash");
            goto done;
        }
        /* H(I) is a BigInteger in Firebird: leading zero bytes are stripped. */
        BIGNUM *hubn = BN_bin2bn(hub, 20, NULL);
        unsigned char humin[20];
        size_t huminlen = 0;
        if (!hubn || bn_min_bytes(hubn, humin, sizeof humin, &huminlen) != 0) {
            BN_free(hubn);
            set_error(r, GLON_FB_IO, "user proof bytes");
            goto done;
        }
        BN_free(hubn);
        span parts[6] = {
            { n3b, n3len },
            { humin, huminlen },
            { (const unsigned char *)q->salt, strlen(q->salt) },
            { abuf, alen },
            { bbuf, blen },
            { Kbuf, 20 }
        };
        unsigned plen = 0;
        if (hash_spans(EVP_sha256(), parts, 6, proof, &plen) != 0 || plen != 32) {
            set_error(r, GLON_FB_IO, "client proof");
            goto done;
        }
        hex_encode(proof, 32, r->hex, sizeof r->hex);
        sodium_memzero(proof, sizeof proof);
        sodium_memzero(n3b, sizeof n3b);
        sodium_memzero(hub, sizeof hub);
        sodium_memzero(humin, sizeof humin);
    }

    {
        unsigned char session_token[16];
        fb_handle *sh = handle_new(svc, 2, r, session_token);
        if (!sh) goto done;
        session_k = Kbuf;
        Kbuf = NULL;
        sh->u.session.k = session_k;
        session_k = NULL;
        memcpy(r->handle, session_token, 16);
    }

    h->u.srp.proved = 1;
    secret_free(&h->u.srp.password, h->u.srp.password_len);
    h->u.srp.password_len = 0;
    BN_clear_free(h->u.srp.a);
    h->u.srp.a = NULL;

done:
    sodium_memzero(ubuf, sizeof ubuf);
    sodium_memzero(smin, sizeof smin);
    sodium_memzero(kraw, sizeof kraw);
    if (B) BN_free(B);
    BN_clear_free(u); BN_clear_free(x); BN_clear_free(gx); BN_clear_free(kgx);
    BN_clear_free(diff); BN_clear_free(ux); BN_clear_free(aux); BN_clear_free(S);
    BN_free(HN); BN_free(Hg); BN_free(n3);
    secret_free(&Kbuf, 20);
    secret_free(&session_k, 20);
    return 1;
}

/* ---- ChaCha ------------------------------------------------------------- */

static int chacha_open(glon_fb_service *svc, const glon_fb_request *q,
                       glon_fb_result *r) {
    int plugin;
    if (!strcmp(q->plugin, "ChaCha")) plugin = 1;
    else if (!strcmp(q->plugin, "ChaCha64")) plugin = 2;
    else {
        set_error(r, GLON_FB_UNSUPPORTED, "only ChaCha/ChaCha64");
        return 1;
    }
    size_t ivlen = 0;
    unsigned char iv[256];
    if (hex_decode(q->ivhex, iv, sizeof iv, &ivlen) != 0) {
        set_error(r, GLON_FB_BAD_SPEC, "IV hex");
        return 1;
    }
    if ((plugin == 1 && ivlen != 16) || (plugin == 2 && ivlen != 8)) {
        set_error(r, GLON_FB_BAD_SPEC, "IV length");
        return 1;
    }

    unsigned char key[32];
    if (svc->cfg.test_k_set) {
        memcpy(key, svc->cfg.test_k, 32);
    } else {
        fb_handle *sh = NULL;
        if (handle_find(svc, q->handle, 2, &sh, r) != 0) return 1;
        unsigned char kh[32];
        unsigned klen = 0;
        span sp = { sh->u.session.k, 20 };
        if (hash_spans(EVP_sha256(), &sp, 1, kh, &klen) != 0 || klen != 32) {
            set_error(r, GLON_FB_IO, "key stretch");
            return 1;
        }
        memcpy(key, kh, 32);
        sodium_memzero(kh, sizeof kh);
    }

    unsigned char token[16];
    fb_handle *h = handle_new(svc, 3, r, token);
    if (!h) { sodium_memzero(key, sizeof key); return 1; }
    h->u.cipher.key = sodium_malloc(32);
    if (!h->u.cipher.key) {
        set_error(r, GLON_FB_MEMORY, "cipher key allocation");
        sodium_memzero(key, sizeof key);
        handle_clear(svc, h);
        return 1;
    }
    memcpy(h->u.cipher.key, key, 32);
    sodium_memzero(key, sizeof key);
    h->u.cipher.plugin = plugin;
    if (plugin == 1) {
        memcpy(h->u.cipher.nonce, iv, 12);
        h->u.cipher.nonce_len = 12;
        h->u.cipher.enc_ctr = ((uint64_t)iv[12] << 24) | ((uint64_t)iv[13] << 16) |
                              ((uint64_t)iv[14] << 8) | (uint64_t)iv[15];
    } else {
        memcpy(h->u.cipher.nonce, iv, 8);
        h->u.cipher.nonce_len = 8;
        h->u.cipher.enc_ctr = 0;
    }
    if (svc->cfg.test_counter_set) h->u.cipher.enc_ctr = svc->cfg.test_counter;
    h->u.cipher.dec_ctr = h->u.cipher.enc_ctr;
    h->u.cipher.ks_pos[0] = 64;
    h->u.cipher.ks_pos[1] = 64;
    memcpy(r->handle, token, 16);
    return 1;
}

static int chacha_crypt(glon_fb_service *svc, const glon_fb_request *q,
                        glon_fb_result *r) {
    fb_handle *h = NULL;
    if (handle_find(svc, q->handle, 3, &h, r) != 0) return 1;
    int enc;
    if (!strcmp(q->direction, "enc")) enc = 1;
    else if (!strcmp(q->direction, "dec")) enc = 0;
    else { set_error(r, GLON_FB_BAD_SPEC, "direction"); return 1; }
    if (q->bytes_len > GLON_FB_MAX_DATA) {
        set_error(r, GLON_FB_RANGE, "crypt length");
        return 1;
    }

    int dir = enc ? 0 : 1;
    uint64_t *ctr = enc ? &h->u.cipher.enc_ctr : &h->u.cipher.dec_ctr;
    size_t n = q->bytes_len;
    unsigned char *out = malloc(n ? n : 1);
    if (!out) { set_error(r, GLON_FB_MEMORY, "crypt output"); return 1; }

    const unsigned char *in = q->bytes;
    size_t off = 0;
    while (off < n) {
        if (h->u.cipher.ks_pos[dir] == 64) {
            if (h->u.cipher.plugin == 1 && *ctr >= 0xffffffffULL) {
                free(out);
                set_error(r, GLON_FB_OVERFLOW, "chacha counter");
                return 1;
            }
            if (h->u.cipher.plugin == 2 && *ctr == UINT64_MAX) {
                free(out);
                set_error(r, GLON_FB_OVERFLOW, "chacha64 counter");
                return 1;
            }
            unsigned char zeros[64];
            memset(zeros, 0, sizeof zeros);
            int rc;
            if (h->u.cipher.plugin == 1) {
                rc = crypto_stream_chacha20_ietf_xor_ic(
                    h->u.cipher.ks[dir], zeros, 64,
                    h->u.cipher.nonce, (uint32_t)*ctr, h->u.cipher.key);
            } else {
                rc = crypto_stream_chacha20_xor_ic(
                    h->u.cipher.ks[dir], zeros, 64,
                    h->u.cipher.nonce, *ctr, h->u.cipher.key);
            }
            sodium_memzero(zeros, sizeof zeros);
            if (rc != 0) {
                free(out);
                set_error(r, GLON_FB_IO, "chacha keystream");
                return 1;
            }
            (*ctr)++;
            h->u.cipher.ks_pos[dir] = 0;
        }
        size_t take = 64 - h->u.cipher.ks_pos[dir];
        if (take > n - off) take = n - off;
        for (size_t i = 0; i < take; i++)
            out[off + i] = in[off + i] ^ h->u.cipher.ks[dir][h->u.cipher.ks_pos[dir] + i];
        h->u.cipher.ks_pos[dir] += take;
        off += take;
    }
    r->data = out;
    r->len = n;
    return 1;
}

/* ---- service ------------------------------------------------------------ */

int glon_fb_init(glon_fb_service **out, const glon_fb_config *cfg,
                 char *err, size_t errcap) {
    if (sodium_init() < 0) {
        snprintf(err, errcap, "libsodium init");
        return -1;
    }
    glon_fb_service *svc = calloc(1, sizeof *svc);
    if (!svc) { snprintf(err, errcap, "out of memory"); return -1; }
    svc->cfg = *cfg;
    svc->ctx = BN_CTX_new();
    svc->N = BN_new();
    svc->g = BN_new();
    if (!svc->ctx || !svc->N || !svc->g ||
        !BN_hex2bn(&svc->N, N_HEX) || !BN_set_word(svc->g, 2)) {
        snprintf(err, errcap, "group allocation");
        goto fail;
    }
    int ok = 0;
    svc->k = compute_k(svc->N, svc->g, &ok);
    if (!svc->k || !ok) {
        snprintf(err, errcap, "k derivation");
        goto fail;
    }
    char *kdec = BN_bn2dec(svc->k);
    if (!kdec || strcmp(kdec, K_DEC) != 0) {
        OPENSSL_free(kdec);
        snprintf(err, errcap, "unexpected SRP multiplier");
        goto fail;
    }
    OPENSSL_free(kdec);
    *out = svc;
    return 0;

fail:
    if (svc) {
        BN_clear_free(svc->k);
        BN_free(svc->N);
        BN_free(svc->g);
        BN_CTX_free(svc->ctx);
        free(svc);
    }
    return -1;
}

int glon_fb_execute(glon_fb_service *svc, const glon_fb_request *q,
                    glon_fb_result *out, char *err, size_t errcap) {
    (void)err;
    (void)errcap;
    memset(out, 0, sizeof *out);
    out->id = q->id;
    out->op = q->op;
    out->status = GLON_FB_OK;
    switch (q->op) {
    case GLON_FB_OP_SRP_BEGIN:
        return srp_begin(svc, q, out);
    case GLON_FB_OP_SRP_PROOF:
        return srp_proof(svc, q, out);
    case GLON_FB_OP_CHACHA_OPEN:
        return chacha_open(svc, q, out);
    case GLON_FB_OP_CHACHA_CRYPT:
        return chacha_crypt(svc, q, out);
    case GLON_FB_OP_CLOSE: {
        fb_handle *h = NULL;
        if (handle_find(svc, q->handle, 0, &h, out) != 0) return 1;
        handle_clear(svc, h);
        return 1;
    }
    default:
        set_error(out, GLON_FB_BAD_SPEC, "unknown operation");
        return 1;
    }
}

unsigned glon_fb_open_handles(const glon_fb_service *svc) {
    unsigned n = 0;
    if (!svc) return 0;
    for (unsigned i = 0; i < GLON_FB_MAX_HANDLES; i++) if (svc->h[i].used) n++;
    return n;
}

unsigned glon_fb_wipes(const glon_fb_service *svc) {
    return svc ? svc->wipes : 0;
}

void glon_fb_destroy(glon_fb_service *svc) {
    if (!svc) return;
    for (unsigned i = 0; i < GLON_FB_MAX_HANDLES; i++)
        handle_clear(svc, &svc->h[i]);
    BN_clear_free(svc->k);
    BN_clear_free(svc->N);
    BN_free(svc->g);
    BN_CTX_free(svc->ctx);
    sodium_memzero(&svc->cfg, sizeof svc->cfg);
    free(svc);
}

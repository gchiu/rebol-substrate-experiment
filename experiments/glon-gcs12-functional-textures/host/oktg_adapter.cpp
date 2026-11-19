#include "oktg_adapter.h"
#include "gentexture.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <vector>

namespace {

constexpr int kMaxSize = OKTG_TEX_SIZE;
constexpr size_t kPixelBytes = sizeof(Pixel);
constexpr size_t kMaxLive = OKTG_MAX_LIVE_BYTES;

static void seterr(char *err, size_t cap, const char *msg) {
    if (err && cap) {
        std::snprintf(err, cap, "%s", msg);
    }
}

static bool ref_ok(int ref, int at) { return ref >= 0 && ref < at; }

static void pixel_from_rgb(Pixel &p, const unsigned char rgb[3], unsigned char a) {
    p.Init(rgb[0], rgb[1], rgb[2], a);
}

static void pixel_from_rgba(Pixel &p, const unsigned char rgba[4]) {
    p.Init(rgba[0], rgba[1], rgba[2], rgba[3]);
}

static void mat_identity(Matrix44 &m) {
    std::memset(m, 0, sizeof(Matrix44));
    m[0][0] = 1.0f;
    m[1][1] = 1.0f;
    m[2][2] = 1.0f;
    m[3][3] = 1.0f;
}

static void mat_transform(Matrix44 &m, const OktgNode &n) {
    // Maps normalized output coordinates to normalized input coordinates.
    const float c = 0.5f;
    const float sx = n.sx == 0.0f ? 1.0f : n.sx;
    const float sy = n.sy == 0.0f ? 1.0f : n.sy;
    const float a = n.rotation * 0.017453292519943295f;
    const float cs = std::cos(a);
    const float sn = std::sin(a);
    mat_identity(m);
    m[0][0] = cs / sx;
    m[0][1] = -sn / sx;
    m[1][0] = sn / sy;
    m[1][1] = cs / sy;
    m[0][3] = c - m[0][0] * c - m[0][1] * c + n.tx;
    m[1][3] = c - m[1][0] * c - m[1][1] * c + n.ty;
}

static void mat_tile(Matrix44 &m, const OktgNode &n) {
    mat_identity(m);
    m[0][0] = (float)n.nx;
    m[1][1] = (float)n.ny;
    m[0][3] = 0.5f * (1.0f - (float)n.nx);
    m[1][3] = 0.5f * (1.0f - (float)n.ny);
}

static void glyph_mask(GenTexture &out, int ch, int scale, int size) {
    static const unsigned char glyph_g[8] = {
        0x3c, 0x42, 0x40, 0x5e, 0x42, 0x42, 0x3e, 0x02
    };
    static const unsigned char glyph_R[8] = {
        0x7c, 0x42, 0x42, 0x7c, 0x48, 0x44, 0x42, 0x42
    };
    const unsigned char *rows = ch == 'R' ? glyph_R : glyph_g;
    if (scale < 1) scale = 1;
    int gw = 8 * scale;
    int ox = (size - gw) / 2;
    int oy = (size - gw) / 2;
    for (int y = 0; y < size; y++) {
        for (int x = 0; x < size; x++) {
            int gx = x - ox, gy = y - oy;
            int on = gx >= 0 && gy >= 0 && gx < gw && gy < gw &&
                     (rows[gy / scale] & (1 << (7 - (gx / scale))));
            Pixel &p = out.Data[y * size + x];
            p.Init(on ? 255 : 0, on ? 255 : 0, on ? 255 : 0, 255);
        }
    }
}

static GenTexture *new_image(int size) { return new GenTexture(size, size); }

static bool validate(const OktgGraph *g, char *err, size_t cap) {
    if (!g) { seterr(err, cap, "null graph"); return false; }
    if (g->size < 32 || g->size > kMaxSize || (g->size & (g->size - 1)) != 0) {
        seterr(err, cap, "texture size must be a power of two from 32 to 256"); return false;
    }
    if (g->nnode < 1 || g->nnode > OKTG_MAX_NODES) {
        seterr(err, cap, "node count out of range"); return false;
    }
    if (g->output < 0 || g->output >= g->nnode) {
        seterr(err, cap, "invalid output node"); return false;
    }
    if (g->name[0] == '\0') { seterr(err, cap, "empty graph name"); return false; }
    for (int i = 0; i < g->nnode; i++) {
        const OktgNode &n = g->node[i];
        if (n.id != i) { seterr(err, cap, "node ids must be ordered 0..n-1"); return false; }
        if (n.op < OKTG_FLAT || n.op > OKTG_GLOWRECT) {
            seterr(err, cap, "unsupported operation"); return false;
        }
        if (n.input >= 0 && !ref_ok(n.input, i)) { seterr(err, cap, "invalid input reference"); return false; }
        if (n.a >= 0 && !ref_ok(n.a, i)) { seterr(err, cap, "invalid a reference"); return false; }
        if (n.b >= 0 && !ref_ok(n.b, i)) { seterr(err, cap, "invalid b reference"); return false; }

        switch (n.op) {
        case OKTG_FLAT:
            break;
        case OKTG_GRADIENT:
            break;
        case OKTG_NOISE:
            if (n.freq_x < 0 || n.freq_x > 7 || n.freq_y < 0 || n.freq_y > 7 ||
                n.octaves < 1 || n.octaves > 8 || n.fadeoff < 0.1f ||
                n.fadeoff > 1.5f || n.seed < 0) {
                seterr(err, cap, "invalid noise parameters"); return false;
            }
            break;
        case OKTG_CELLS:
            if (n.count < 1 || n.count > 128 || n.seed < 0 ||
                (n.mode != OKTG_CELL_INNER && n.mode != OKTG_CELL_OUTER)) {
                seterr(err, cap, "invalid cells parameters"); return false;
            }
            break;
        case OKTG_GLYPH:
            if (n.ch != 'g' && n.ch != 'R') { seterr(err, cap, "unsupported glyph"); return false; }
            if (n.sx < 1.0f || n.sx > 16.0f) { seterr(err, cap, "glyph scale out of range"); return false; }
            break;
        case OKTG_TRANSFORM:
            if (!ref_ok(n.input, i) || n.sx == 0.0f || n.sy == 0.0f ||
                std::fabs(n.sx) > 16.0f || std::fabs(n.sy) > 16.0f ||
                std::fabs(n.rotation) > 360.0f || std::fabs(n.tx) > 2.0f ||
                std::fabs(n.ty) > 2.0f) {
                seterr(err, cap, "invalid transform parameters"); return false;
            }
            break;
        case OKTG_TILE:
            if (!ref_ok(n.input, i) || n.nx < 1 || n.nx > 64 || n.ny < 1 || n.ny > 64) {
                seterr(err, cap, "invalid tile parameters"); return false;
            }
            break;
        case OKTG_BLEND:
            if (!ref_ok(n.a, i) || !ref_ok(n.b, i) || n.mode < 0 || n.mode > 3 ||
                n.amount < 0.0f || n.amount > 1.0f) {
                seterr(err, cap, "invalid blend parameters"); return false;
            }
            break;
        case OKTG_BLUR:
            if (!ref_ok(n.input, i) || n.size_x < 0.0f || n.size_x > 0.5f ||
                n.size_y < 0.0f || n.size_y > 0.5f || n.order < 1 || n.order > 4) {
                seterr(err, cap, "invalid blur parameters"); return false;
            }
            break;
        case OKTG_DISTORT:
            if (!ref_ok(n.input, i) || !ref_ok(n.a, i) ||
                std::fabs(n.strength) > 0.5f) {
                seterr(err, cap, "invalid distort parameters"); return false;
            }
            break;
        case OKTG_NORMALS:
            if (!ref_ok(n.input, i) || n.strength < 0.0f || n.strength > 8.0f) {
                seterr(err, cap, "invalid normals parameters"); return false;
            }
            break;
        case OKTG_BUMP:
            if (!ref_ok(n.input, i) || !ref_ok(n.a, i)) {
                seterr(err, cap, "invalid bump parameters"); return false;
            }
            break;
        case OKTG_COLOURISE:
            if (!ref_ok(n.input, i)) { seterr(err, cap, "invalid colourise input"); return false; }
            break;
        case OKTG_GLOWRECT:
            if (!ref_ok(n.input, i) || n.nx < 1 || n.nx > 8 || n.ny < 1 || n.ny > 8 ||
                n.size_x <= 0.0f || n.size_x > 1.0f || n.size_y <= 0.0f || n.size_y > 1.0f) {
                seterr(err, cap, "invalid glowrect parameters"); return false;
            }
            break;
        default:
            seterr(err, cap, "unsupported operation"); return false;
        }
    }
    return true;
}

static bool budget(const OktgGraph *g, char *err, size_t cap,
                   size_t *peak_out, size_t *scratch_out) {
    int last[OKTG_MAX_NODES];
    for (int i = 0; i < g->nnode; i++) last[i] = -1;
    for (int i = 0; i < g->nnode; i++) {
        const OktgNode &n = g->node[i];
        if (n.input >= 0) last[n.input] = std::max(last[n.input], i);
        if (n.a >= 0) last[n.a] = std::max(last[n.a], i);
        if (n.b >= 0) last[n.b] = std::max(last[n.b], i);
    }
    last[g->output] = std::max(last[g->output], g->nnode - 1);

    const size_t image_bytes = (size_t)g->size * (size_t)g->size * kPixelBytes;
    size_t live = 0, peak = 0, scratch = 0;
    for (int i = 0; i < g->nnode; i++) {
        const OktgNode &n = g->node[i];
        size_t op_scratch = 0;
        if (n.op == OKTG_BLUR) op_scratch = 2u * (size_t)g->size * kPixelBytes;
        if (n.op == OKTG_CELLS) op_scratch = (size_t)n.count * sizeof(CellCenter);
        scratch = std::max(scratch, op_scratch);
        live++;
        if (op_scratch + 4096u > kMaxLive ||
            live > (kMaxLive - op_scratch - 4096u) / image_bytes) {
            seterr(err, cap, "live image memory budget exceeded"); return false;
        }
        size_t need = live * image_bytes + op_scratch + 4096u;
        if (need > kMaxLive) { seterr(err, cap, "live image memory budget exceeded"); return false; }
        peak = std::max(peak, need);
        for (int j = 0; j < i; j++) if (last[j] == i) live--;
    }
    if (peak_out) *peak_out = peak;
    if (scratch_out) *scratch_out = scratch;
    return true;
}

static uint32_t hash_rgba8(const unsigned char *p, size_t n) {
    uint32_t h = 2166136261u;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

} // namespace

extern "C" const char *oktg_backend_id(void) { return OKTG_BACKEND_ID; }
extern "C" const char *oktg_backend_version(void) { return OKTG_BACKEND_VERSION; }

extern "C" int oktg_validate(const OktgGraph *graph, char *err, size_t cap) {
    size_t peak = 0, scratch = 0;
    if (!validate(graph, err, cap)) return -1;
    if (!budget(graph, err, cap, &peak, &scratch)) return -1;
    if (err && cap) err[0] = 0;
    return 0;
}

extern "C" int oktg_generate(const OktgGraph *graph, unsigned char *rgba, uint32_t *hash,
                             char *err, size_t errcap, int *peak_bytes, int *scratch_bytes) {
    static std::once_flag once;
    std::call_once(once, InitTexgen);

    size_t peak = 0, scratch = 0;
    if (!validate(graph, err, errcap)) return -1;
    if (!budget(graph, err, errcap, &peak, &scratch)) return -1;
    if (peak_bytes) *peak_bytes = (int)peak;
    if (scratch_bytes) *scratch_bytes = (int)scratch;

    const int size = graph->size;
    std::vector<std::unique_ptr<GenTexture>> img((size_t)graph->nnode);
    auto fail = [&](const char *m) { seterr(err, errcap, m); return -1; };
    try {
        for (int i = 0; i < graph->nnode; i++) {
            const OktgNode &n = graph->node[i];
            std::unique_ptr<GenTexture> out(new_image(size));
            switch (n.op) {
            case OKTG_FLAT: {
                Pixel p; pixel_from_rgba(p, n.colour);
                out->LinearCombine(p, 1.0f, nullptr, 0);
                break;
            }
            case OKTG_GRADIENT: {
                GenTexture grad(2, 1);
                Pixel a, b;
                pixel_from_rgb(a, n.low, 255);
                pixel_from_rgb(b, n.high, 255);
                grad.Data[0] = a;
                grad.Data[1] = b;
                Pixel black;
                black.Init(0, 0, 0, 255);
                out->LinearCombine(black, 1.0f, nullptr, 0);
                out->Paste(*out, grad, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 1.0f,
                           GenTexture::CombineOver, 0);
                break;
            }
            case OKTG_NOISE: {
                GenTexture grad(2, 1);
                Pixel a, b;
                pixel_from_rgb(a, n.low, 255);
                pixel_from_rgb(b, n.high, 255);
                grad.Data[0] = a;
                grad.Data[1] = b;
                out->Noise(grad, n.freq_x, n.freq_y, n.octaves, n.fadeoff, n.seed, n.mode);
                break;
            }
            case OKTG_CELLS: {
                GenTexture grad(2, 1);
                Pixel a, b;
                pixel_from_rgb(a, n.low, 255);
                pixel_from_rgb(b, n.high, 255);
                grad.Data[0] = a;
                grad.Data[1] = b;
                std::vector<CellCenter> centers((size_t)n.count);
                uint32_t s = (uint32_t)n.seed * 1664525u + 1013904223u;
                for (int k = 0; k < n.count; k++) {
                    s = s * 1664525u + 1013904223u;
                    centers[(size_t)k].x = (float)((s >> 8) & 0xffff) / 65535.0f;
                    s = s * 1664525u + 1013904223u;
                    centers[(size_t)k].y = (float)((s >> 8) & 0xffff) / 65535.0f;
                    centers[(size_t)k].color.Init(255, 255, 255, 255);
                }
                out->Cells(grad, centers.data(), n.count, n.amount, n.mode);
                break;
            }
            case OKTG_GLYPH:
                glyph_mask(*out, n.ch, (int)n.sx, size);
                break;
            case OKTG_TRANSFORM: {
                if (!img[(size_t)n.input]) return fail("transform input missing");
                Matrix44 m; mat_transform(m, n);
                out->CoordMatrixTransform(*img[(size_t)n.input], m,
                                           GenTexture::WrapU | GenTexture::WrapV |
                                           GenTexture::FilterBilinear);
                break;
            }
            case OKTG_TILE: {
                if (!img[(size_t)n.input]) return fail("tile input missing");
                Matrix44 m; mat_tile(m, n);
                out->CoordMatrixTransform(*img[(size_t)n.input], m,
                                           GenTexture::WrapU | GenTexture::WrapV |
                                           GenTexture::FilterBilinear);
                break;
            }
            case OKTG_BLEND: {
                if (!img[(size_t)n.a] || !img[(size_t)n.b]) return fail("blend input missing");
                GenTexture::CombineOp op = GenTexture::CombineMultiply;
                if (n.mode == OKTG_BLEND_ADD) op = GenTexture::CombineAdd;
                else if (n.mode == OKTG_BLEND_SCREEN) op = GenTexture::CombineScreen;
                else if (n.mode == OKTG_BLEND_OVER) op = GenTexture::CombineOver;
                out->Paste(*img[(size_t)n.a], *img[(size_t)n.b], 0.0f, 0.0f,
                           1.0f, 0.0f, 0.0f, 1.0f, op, 0);
                if (n.amount < 0.999f) {
                    std::unique_ptr<GenTexture> mixed(new_image(size));
                    LinearInput in[2];
                    in[0].Tex = img[(size_t)n.a].get();
                    in[0].Weight = 1.0f - n.amount;
                    in[0].UShift = in[0].VShift = 0.0f;
                    in[0].FilterMode = GenTexture::WrapU | GenTexture::WrapV | GenTexture::FilterNearest;
                    in[1].Tex = out.get();
                    in[1].Weight = n.amount;
                    in[1].UShift = in[1].VShift = 0.0f;
                    in[1].FilterMode = GenTexture::WrapU | GenTexture::WrapV | GenTexture::FilterNearest;
                    mixed->LinearCombine(Pixel(), 0.0f, in, 2);
                    out.swap(mixed);
                }
                break;
            }
            case OKTG_BLUR: {
                if (!img[(size_t)n.input]) return fail("blur input missing");
                out->Blur(*img[(size_t)n.input], n.size_x, n.size_y, n.order,
                          GenTexture::WrapU | GenTexture::WrapV);
                break;
            }
            case OKTG_DISTORT: {
                if (!img[(size_t)n.input] || !img[(size_t)n.a]) return fail("distort input missing");
                out->CoordRemap(*img[(size_t)n.input], *img[(size_t)n.a],
                                n.strength, n.strength,
                                GenTexture::WrapU | GenTexture::WrapV |
                                GenTexture::FilterBilinear);
                break;
            }
            case OKTG_NORMALS: {
                if (!img[(size_t)n.input]) return fail("normals input missing");
                out->Derive(*img[(size_t)n.input], GenTexture::DeriveNormals, n.strength);
                break;
            }
            case OKTG_BUMP: {
                if (!img[(size_t)n.input] || !img[(size_t)n.a]) return fail("bump input missing");
                Pixel amb, diff;
                pixel_from_rgb(amb, n.low, 255);
                pixel_from_rgb(diff, n.high, 255);
                out->Bump(*img[(size_t)n.input], *img[(size_t)n.a], nullptr, nullptr,
                          n.px, n.py, n.pz, n.dx, n.dy, n.dz, amb, diff, true);
                break;
            }
            case OKTG_COLOURISE: {
                if (!img[(size_t)n.input]) return fail("colourise input missing");
                Matrix44 m;
                mat_identity(m);
                m[0][0] = (n.high[0] - n.low[0]) / 255.0f;
                m[1][1] = (n.high[1] - n.low[1]) / 255.0f;
                m[2][2] = (n.high[2] - n.low[2]) / 255.0f;
                m[0][3] = n.low[0] / 255.0f;
                m[1][3] = n.low[1] / 255.0f;
                m[2][3] = n.low[2] / 255.0f;
                out->ColorMatrixTransform(*img[(size_t)n.input], m, true);
                break;
            }
            case OKTG_GLOWRECT: {
                if (!img[(size_t)n.input]) return fail("glowrect input missing");
                GenTexture grad(2, 1);
                Pixel a, b;
                pixel_from_rgb(a, n.low, 255);
                pixel_from_rgb(b, n.high, 255);
                grad.Data[0] = a;
                grad.Data[1] = b;
                *out = *img[(size_t)n.input];
                for (int gy = 0; gy < n.ny; gy++) {
                    for (int gx = 0; gx < n.nx; gx++) {
                        float cx = ((float)gx + 0.5f) / (float)n.nx;
                        float cy = ((float)gy + 0.5f) / (float)n.ny;
                        float hw = 0.45f * n.size_x / (float)n.nx;
                        float hh = 0.45f * n.size_y / (float)n.ny;
                        out->GlowRect(*out, grad, cx, cy, hw, 0.0f, 0.0f, hh,
                                      0.78f, 0.78f);
                    }
                }
                break;
            }
            default:
                return fail("unsupported operation");
            }
            img[(size_t)i] = std::move(out);
            for (int j = 0; j < i; j++) {
                bool used = false;
                for (int k = i + 1; k < graph->nnode; k++) {
                    const OktgNode &future = graph->node[k];
                    if (future.input == j || future.a == j || future.b == j) used = true;
                }
                if (!used && j != graph->output) img[(size_t)j].reset();
            }
        }
        GenTexture *result = img[(size_t)graph->output].get();
        if (!result) return fail("output not generated");
        for (int i = 0; i < size * size; i++) {
            const Pixel &p = result->Data[i];
            rgba[(size_t)i * 4 + 0] = (unsigned char)(p.r >> 8);
            rgba[(size_t)i * 4 + 1] = (unsigned char)(p.g >> 8);
            rgba[(size_t)i * 4 + 2] = (unsigned char)(p.b >> 8);
            rgba[(size_t)i * 4 + 3] = (unsigned char)(p.a >> 8);
        }
        if (hash) *hash = hash_rgba8(rgba, (size_t)size * size * 4);
    } catch (const std::bad_alloc &) {
        return fail("allocation failed");
    } catch (...) {
        return fail("generation failed");
    }
    return 0;
}

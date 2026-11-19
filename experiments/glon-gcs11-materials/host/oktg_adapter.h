#ifndef OKTG_ADAPTER_H
#define OKTG_ADAPTER_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define OKTG_BACKEND_ID "openktg"
#define OKTG_BACKEND_VERSION "8c8f82c2ae01133370e649bbc05916e7aceecadd"
#define OKTG_TEX_SIZE 256
#define OKTG_MAX_GRAPHS 11
#define OKTG_MAX_NODES 32
#define OKTG_NAME_MAX 64
#define OKTG_MAX_LIVE_BYTES (8u * 1024u * 1024u)
#define OKTG_MAX_FINAL_BYTES (11u * 256u * 256u * 4u)

enum {
    OKTG_FLAT = 0,
    OKTG_GRADIENT,
    OKTG_NOISE,
    OKTG_CELLS,
    OKTG_GLYPH,
    OKTG_TRANSFORM,
    OKTG_TILE,
    OKTG_BLEND,
    OKTG_BLUR,
    OKTG_DISTORT,
    OKTG_NORMALS,
    OKTG_BUMP,
    OKTG_COLOURISE,
    OKTG_GLOWRECT
};

enum {
    OKTG_NOISE_WHITE = 0,
    OKTG_NOISE_BANDLIMIT = 4,
    OKTG_NOISE_ABS = 1,
    OKTG_NOISE_NORMALIZE = 2
};

enum {
    OKTG_CELL_INNER = 0,
    OKTG_CELL_OUTER = 1
};

enum {
    OKTG_BLEND_MULTIPLY = 0,
    OKTG_BLEND_ADD = 1,
    OKTG_BLEND_SCREEN = 2,
    OKTG_BLEND_OVER = 3
};

typedef struct {
    int id;
    int op;
    int input;
    int a;
    int b;
    int ch;
    int seed;
    int freq_x;
    int freq_y;
    int octaves;
    int mode;
    int nx;
    int ny;
    int order;
    int count;
    float fadeoff;
    float sx;
    float sy;
    float rotation;
    float tx;
    float ty;
    float amount;
    float strength;
    float size_x;
    float size_y;
    float px;
    float py;
    float pz;
    float dx;
    float dy;
    float dz;
    unsigned char colour[4];
    unsigned char low[3];
    unsigned char high[3];
} OktgNode;

typedef struct {
    char name[OKTG_NAME_MAX];
    int size;
    int nnode;
    int output;
    OktgNode node[OKTG_MAX_NODES];
} OktgGraph;

const char *oktg_backend_id(void);
const char *oktg_backend_version(void);
int oktg_generate(const OktgGraph *graph, unsigned char *rgba, uint32_t *hash,
                  char *err, size_t errcap, int *peak_bytes, int *scratch_bytes);
int oktg_validate(const OktgGraph *graph, char *err, size_t errcap);

#ifdef __cplusplus
}
#endif
#endif

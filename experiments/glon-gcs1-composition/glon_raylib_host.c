/* Glon + raylib first 3D host POC.
 *
 * Glon owns the automatic door state machine, transition timing and
 * obstruction response. raylib owns rendering, input, camera and native
 * spatial queries (distance + collision). The host never mirrors the Glon
 * state machine.
 */
#define _GNU_SOURCE
#include "r0_s1.h"
#include "r0_s1_g1a_live.h"
#include "m1_layout.h"
#include "raylib.h"
#include "raymath.h"

#include <ctype.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define DOOR_COUNT 7
#define SWITCH_COUNT 2
#define LIGHT_COUNT 2
#define SCENE_MAX_COMP 16
#define SCENE_MAX_LINKS 8
#define OPEN_MAX 64
#define TICK_HZ 60
#define PLAYER_RADIUS 0.35f
#define ROOM_X 10.0f
#define ROOM_Z 7.0f
#define CORR_X 2.0f
#define CORR_END (-12.0f)
#define DOOR_Z (-7.0f)
#define DOOR_W 4.0f
#define DOOR_H 3.2f
#define WALL_H 4.2f

typedef struct { float x, z, w; } DoorSpec;
static const DoorSpec doors[DOOR_COUNT] = {
    { 0.0f, DOOR_Z, 4.0f },
    {-9.0f, DOOR_Z, 3.0f },
    {-6.0f, DOOR_Z, 3.0f },
    {-3.0f, DOOR_Z, 3.0f },
    { 3.0f, DOOR_Z, 3.0f },
    { 6.0f, DOOR_Z, 3.0f },
    { 9.0f, DOOR_Z, 3.0f },
};

typedef struct {
    Vector3 pos;
    float yaw, pitch;
} Player;

static Player player = {{0.0f, 1.7f, 3.5f}, 0.0f, -5.0f};
static int door_open[DOOR_COUNT];
static int door_target[DOOR_COUNT];
static int door_timer[DOOR_COUNT];
static int switch_state[SWITCH_COUNT];
static int light_state[LIGHT_COUNT];
static int door_count = 1;
typedef struct {
    int type, id, init;
    char host[32];
} SceneComponent;

typedef struct {
    int switch_id, light_id;
} SceneLink;

typedef struct {
    SceneComponent comp[SCENE_MAX_COMP];
    int ncomp;
    SceneLink link[SCENE_MAX_LINKS];
    int nlink;
} SceneConfig;

static SceneConfig scene_cfg;

static cell tick_block1, tick_block7, status_block, reset_block;
static int last_near[DOOR_COUNT], last_blocked[DOOR_COUNT];
static const char *root_dir = "../..";
static int glon_errors = 0;
static double last_glon_ms = 0.0;
static double last_event_ms = 0.0, last_tick_ms = 0.0, last_status_ms = 0.0;
static int last_event_count = 0;
static long last_loader = 0;

static int64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

static void fail(const char *msg) {
    fprintf(stderr, "glon-raylib: %s\n", msg);
    exit(2);
}

static char *read_source(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return NULL; }
    long n = ftell(f);
    if (n < 0) { fclose(f); return NULL; }
    rewind(f);
    char *buf = malloc((size_t)n + 1);
    if (!buf) { fclose(f); return NULL; }
    size_t got = fread(buf, 1, (size_t)n, f);
    fclose(f);
    buf[got] = 0;
    *len = got;
    return buf;
}

static void strip_comments(char *src) {
    int in_string = 0;
    for (char *p = src; *p; p++) {
        if (*p == '"') in_string = !in_string;
        if (!in_string && p[0] == ';' && p[1] == ';') {
            while (*p && *p != '\n') *p++ = ' ';
        }
    }
}

static cell parse_source(const char *src, const char *label) {
    int err = 0;
    cell b = r0_s1_parse(src, &err);
    if (err) {
        fprintf(stderr, "glon-raylib: %s: parse error (%d)\n", label, err);
        exit(2);
    }
    return b;
}

static int run_block(cell b, const char *label) {
    r0_s1_outcome out;
    r0_s1_session_run_block(b, &out);
    if (out.status != R0S1_OUT_OK) {
        fprintf(stderr, "glon-raylib: %s: %s (%s) halt=%d\n", label,
                r0_s1_outcome_status_name(out.status),
                r0_s1_outcome_detail_name(out.detail), r0_s1_halt_reason());
        glon_errors++;
        return -1;
    }
    return 0;
}

static void load_file(const char *path) {
    size_t n = 0;
    char *src = read_source(path, &n);
    if (!src) { fprintf(stderr, "glon-raylib: cannot read %s\n", path); exit(2); }
    strip_comments(src);
    cell b = parse_source(src, path);
    free(src);
    if (run_block(b, path) != 0) exit(2);
}

static void init_runtime(void) {
    cell main_entry = r0_s1_init();
    M[M1_MAIN_ENTRY_CELL] = main_entry;
    M[M1_CURSOR] = 0;
    M[M1_STRESS_CNT] = 0;
    for (int i = 0; i < M1_MAX_TASKS; i++)
        M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_STATE] = TASK_EMPTY;
}

static int scene_type(const char *name) {
    if (!strcmp(name, "door")) return 0;
    if (!strcmp(name, "switch")) return 1;
    if (!strcmp(name, "light")) return 2;
    return -1;
}

static int scene_host_ok(int type, int id, const char *host) {
    char want[32];
    if (type == 0 && id >= 0 && id < DOOR_COUNT) {
        snprintf(want, sizeof want, "door.%d", id);
        return !strcmp(host, want);
    }
    if (type == 1 && id >= 0 && id < SWITCH_COUNT) {
        if (id == 1) return !strcmp(host, "none");
        snprintf(want, sizeof want, "switch.%d", id);
        return !strcmp(host, want);
    }
    if (type == 2 && id >= 0 && id < LIGHT_COUNT) {
        snprintf(want, sizeof want, "light.%d", id);
        return !strcmp(host, want);
    }
    return 0;
}

static SceneComponent *scene_find(SceneConfig *cfg, int type, int id) {
    for (int i = 0; i < cfg->ncomp; i++)
        if (cfg->comp[i].type == type && cfg->comp[i].id == id) return &cfg->comp[i];
    return NULL;
}

static int scene_parse(const char *path, SceneConfig *cfg) {
    memset(cfg, 0, sizeof *cfg);
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    char line[256];
    while (fgets(line, sizeof line, f)) {
        char *p = line;
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p || *p == '#') continue;
        char type_name[16], host[64];
        int id, init;
        if (sscanf(p, "component %15s %d host=%63s init=%d",
                   type_name, &id, host, &init) == 4) {
            int type = scene_type(type_name);
            if (type < 0 || !scene_host_ok(type, id, host) ||
                (init != 0 && init != 1) || cfg->ncomp >= SCENE_MAX_COMP ||
                scene_find(cfg, type, id)) { fclose(f); return -1; }
            SceneComponent *c = &cfg->comp[cfg->ncomp++];
            c->type = type; c->id = id; c->init = init;
            snprintf(c->host, sizeof c->host, "%s", host);
            continue;
        }
        int sid, lid;
        if (sscanf(p, "link switch %d light %d", &sid, &lid) == 2) {
            if (sid < 0 || sid >= SWITCH_COUNT || lid < 0 || lid >= LIGHT_COUNT ||
                cfg->nlink >= SCENE_MAX_LINKS) { fclose(f); return -1; }
            for (int i = 0; i < cfg->nlink; i++)
                if (cfg->link[i].light_id == lid) { fclose(f); return -1; }
            cfg->link[cfg->nlink].switch_id = sid;
            cfg->link[cfg->nlink].light_id = lid;
            cfg->nlink++;
            continue;
        }
        fclose(f);
        return -1; /* malformed line */
    }
    fclose(f);
    if (cfg->ncomp != 7 + SWITCH_COUNT + LIGHT_COUNT) return -1;
    for (int i = 0; i < DOOR_COUNT; i++) if (!scene_find(cfg, 0, i)) return -1;
    for (int i = 0; i < SWITCH_COUNT; i++) if (!scene_find(cfg, 1, i)) return -1;
    for (int i = 0; i < LIGHT_COUNT; i++) if (!scene_find(cfg, 2, i)) return -1;
    return 0;
}

static int scene_save(const char *path, const SceneConfig *cfg) {
    FILE *f = fopen(path, "w");
    if (!f) return -1;
    fprintf(f, "# GCS-1 medical bay component description\n");
    fprintf(f, "# type id host-object initial-state\n");
    for (int i = 0; i < cfg->ncomp; i++) {
        const SceneComponent *c = &cfg->comp[i];
        const char *type = c->type == 0 ? "door" : (c->type == 1 ? "switch" : "light");
        fprintf(f, "component %s %d host=%s init=%d\n", type, c->id, c->host, c->init);
    }
    for (int i = 0; i < cfg->nlink; i++)
        fprintf(f, "link switch %d light %d\n", cfg->link[i].switch_id, cfg->link[i].light_id);
    fclose(f);
    return 0;
}

static int scene_inject(const SceneConfig *cfg) {
    char src[2048];
    size_t used = 0;
    used += (size_t)snprintf(src + used, sizeof src - used, "[ host/door-init: [ ");
    for (int i = 0; i < DOOR_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)cfg, 0, i);
        used += (size_t)snprintf(src + used, sizeof src - used, "%d ", c ? c->init : 0);
    }
    used += (size_t)snprintf(src + used, sizeof src - used, "] host/switch-init: [ ");
    for (int i = 0; i < SWITCH_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)cfg, 1, i);
        used += (size_t)snprintf(src + used, sizeof src - used, "%d ", c ? c->init : 0);
    }
    used += (size_t)snprintf(src + used, sizeof src - used, "] host/light-init: [ ");
    for (int i = 0; i < LIGHT_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)cfg, 2, i);
        used += (size_t)snprintf(src + used, sizeof src - used, "%d ", c ? c->init : 0);
    }
    used += (size_t)snprintf(src + used, sizeof src - used, "] host/light-link: [ ");
    for (int i = 0; i < LIGHT_COUNT; i++) {
        int link = -1;
        for (int k = 0; k < cfg->nlink; k++)
            if (cfg->link[k].light_id == i) link = cfg->link[k].switch_id;
        used += (size_t)snprintf(src + used, sizeof src - used, "%d ", link);
    }
    used += (size_t)snprintf(src + used, sizeof src - used, "] ]");
    cell b = parse_source(src, "scene configuration");
    return run_block(b, "scene configuration");
}

static void load_session_with_config(const SceneConfig *cfg) {
    char path[4096];
    init_runtime();
    snprintf(path, sizeof path, "%s/jupyter/prelude.glon", root_dir);
    load_file(path);
    snprintf(path, sizeof path, "%s/experiments/glon-gcs1-composition/host-components.glon", root_dir);
    load_file(path);
    if (scene_inject(cfg) != 0) fail("scene configuration injection");

    tick_block1 = parse_source("[ host/tick-1 ]", "component tick 1");
    tick_block7 = parse_source("[ host/tick ]", "component tick 7");
    reset_block = parse_source("[ host/reset ]", "component reset");

    char src[2048];
    size_t used = 0;
    used += (size_t)snprintf(src + used, sizeof src - used, "[ values [ ");
    for (int i = 0; i < DOOR_COUNT; i++) {
        used += (size_t)snprintf(src + used, sizeof src - used,
            "block-at host/open %d block-at host/target %d block-at host/timer %d ",
            i, i, i);
    }
    for (int i = 0; i < SWITCH_COUNT; i++)
        used += (size_t)snprintf(src + used, sizeof src - used, "block-at host/switch %d ", i);
    for (int i = 0; i < LIGHT_COUNT; i++)
        used += (size_t)snprintf(src + used, sizeof src - used, "block-at host/light %d ", i);
    used += (size_t)snprintf(src + used, sizeof src - used, "] ]");
    status_block = parse_source(src, "component status");
    for (int i = 0; i < DOOR_COUNT; i++) { last_near[i] = -1; last_blocked[i] = -1; }
}

static void load_session(void) {
    char path[4096];
    const char *env = getenv("GCS_CONFIG");
    if (env && *env) snprintf(path, sizeof path, "%s", env);
    else snprintf(path, sizeof path, "%s/experiments/glon-gcs1-composition/scene.gcs", root_dir);
    if (scene_parse(path, &scene_cfg) != 0) {
        fprintf(stderr, "glon-gcs1: cannot load scene config %s\n", path);
        exit(2);
    }
    load_session_with_config(&scene_cfg);
}

static int reload_from_config(const char *path) {
    SceneConfig cfg;
    if (scene_parse(path, &cfg) != 0) return -1;
    scene_cfg = cfg;
    load_session_with_config(&cfg);
    return 0;
}

static int get_door_status(void) {
    int expected = DOOR_COUNT * 3 + SWITCH_COUNT + LIGHT_COUNT;
    int n = r0_s1_run_persistent(status_block);
    if (!r0_s1_ran_cleanly() || n != expected) {
        fprintf(stderr, "glon-gcs1: component status: n=%d clean=%d halt=%d\n",
                n, r0_s1_ran_cleanly(), r0_s1_halt_reason());
        glon_errors++;
        return -1;
    }
    int base = 0;
    for (int i = 0; i < DOOR_COUNT; i++) {
        door_open[i] = (int)int_val(r0_s1_result(base++, n));
        door_target[i] = (int)int_val(r0_s1_result(base++, n));
        door_timer[i] = (int)int_val(r0_s1_result(base++, n));
    }
    for (int i = 0; i < SWITCH_COUNT; i++)
        switch_state[i] = (int)int_val(r0_s1_result(base++, n));
    for (int i = 0; i < LIGHT_COUNT; i++)
        light_state[i] = (int)int_val(r0_s1_result(base++, n));
    return 0;
}

static int dispatch_event(const char *token) {
    char out[8];
    int out_len = 0;
    if (r0_s1_g1a_live_event(token, out, (int)sizeof out, &out_len) != 0) {
        fprintf(stderr, "glon-raylib: event %s failed\n", token);
        glon_errors++;
        return -1;
    }
    return 0;
}

static int player_near_door(int i) {
    return Vector2Distance((Vector2){player.pos.x, player.pos.z},
                           (Vector2){doors[i].x, doors[i].z}) < 2.8f;
}

static const Vector2 switch_pos = {3.6f, -6.35f};

static int player_near_switch(void) {
    return Vector2Distance((Vector2){player.pos.x, player.pos.z}, switch_pos) < 2.2f;
}

static int use_switch(void) {
    if (!player_near_switch()) return 0;
    return dispatch_event("use-s0");
}

static int player_blocks_door(int i) {
    if (door_open[i] >= OPEN_MAX) return 0;
    return fabsf(player.pos.z - doors[i].z) < 0.65f &&
           fabsf(player.pos.x - doors[i].x) < doors[i].w * 0.5f + PLAYER_RADIUS;
}

static int glon_update(void) {
    int64_t t0 = now_ns();
    int events = 0;
    for (int i = 0; i < door_count; i++) {
        int near = player_near_door(i);
        int blocked = player_blocks_door(i);
        if (near != last_near[i] || blocked != last_blocked[i]) {
            char token[32];
            snprintf(token, sizeof token, "in%d-%d", i, (near ? 1 : 0) + (blocked ? 2 : 0));
            if (dispatch_event(token) != 0) return -1;
            last_near[i] = near;
            last_blocked[i] = blocked;
            events++;
        }
    }
    int64_t t1 = now_ns();
    if (run_block(door_count == 1 ? tick_block1 : tick_block7, "component tick") != 0) return -1;
    int64_t t2 = now_ns();
    if (get_door_status() != 0) return -1;
    int64_t t3 = now_ns();
    last_event_ms = (double)(t1 - t0) / 1e6;
    last_tick_ms = (double)(t2 - t1) / 1e6;
    last_status_ms = (double)(t3 - t2) / 1e6;
    last_glon_ms = (double)(t3 - t0) / 1e6;
    last_event_count = events;
    last_loader = (long)M[GC_LOADER_HP];
    return 0;
}

static int glon_reset(void) {
    if (run_block(reset_block, "component reset") != 0) return -1;
    for (int i = 0; i < DOOR_COUNT; i++) { last_near[i] = -1; last_blocked[i] = -1; }
    return get_door_status();
}

static int point_in_walkable(float x, float z) {
    int room = fabsf(x) < ROOM_X - PLAYER_RADIUS && fabsf(z) < ROOM_Z - PLAYER_RADIUS;
    int corr = fabsf(x) < CORR_X - PLAYER_RADIUS && z < -ROOM_Z + PLAYER_RADIUS && z > CORR_END + PLAYER_RADIUS;
    return room || corr;
}

static Rectangle bed_rect(int i) {
    float sx = (i < 3) ? -5.6f : 5.6f;
    float z = -3.0f + (float)(i % 3) * 3.0f;
    return (Rectangle){ sx - 1.0f, z - 0.9f, 2.0f, 1.8f };
}

static int bed_collision(float x, float z) {
    Vector2 p = {x, z};
    for (int i = 0; i < 6; i++) {
        if (CheckCollisionCircleRec(p, PLAYER_RADIUS, bed_rect(i))) return 1;
    }
    return 0;
}

static int door_leaf_collision(float x, float z) {
    float travel = (doors[0].w * 0.5f) * (float)door_open[0] / (float)OPEN_MAX;
    Rectangle left = {doors[0].x - doors[0].w * 0.5f, doors[0].z - 0.12f,
                      doors[0].w * 0.5f - travel, 0.24f};
    Rectangle right = {doors[0].x + travel, doors[0].z - 0.12f,
                       doors[0].w * 0.5f - travel, 0.24f};
    Vector2 p = {x, z};
    if (left.width > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, left)) return 1;
    if (right.width > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, right)) return 1;
    Rectangle frame_l = {doors[0].x - doors[0].w * 0.5f - 0.25f, doors[0].z - 0.2f, 0.25f, 0.4f};
    Rectangle frame_r = {doors[0].x + doors[0].w * 0.5f, doors[0].z - 0.2f, 0.25f, 0.4f};
    if (CheckCollisionCircleRec(p, PLAYER_RADIUS, frame_l)) return 1;
    if (CheckCollisionCircleRec(p, PLAYER_RADIUS, frame_r)) return 1;
    return 0;
}

static int try_move(float dx, float dz) {
    float nx = player.pos.x + dx;
    float nz = player.pos.z + dz;
    if (point_in_walkable(nx, player.pos.z) && !bed_collision(nx, player.pos.z) &&
        !door_leaf_collision(nx, player.pos.z)) player.pos.x = nx;
    if (point_in_walkable(player.pos.x, nz) && !bed_collision(player.pos.x, nz) &&
        !door_leaf_collision(player.pos.x, nz)) player.pos.z = nz;
    return 0;
}

static void draw_box(float x, float y, float z, float w, float h, float d, Color c) {
    DrawCube((Vector3){x, y, z}, w, h, d, c);
}

static void draw_room(void) {
    DrawPlane((Vector3){0, 0, 0}, (Vector2){ROOM_X * 2, ROOM_Z * 2}, (Color){42, 48, 52, 255});
    DrawPlane((Vector3){0, WALL_H, 0}, (Vector2){ROOM_X * 2, ROOM_Z * 2}, (Color){28, 32, 38, 255});
    /* Room walls, leaving the main doorway open. */
    draw_box(0, WALL_H / 2, ROOM_Z, ROOM_X * 2, WALL_H, 0.3f, (Color){66, 75, 82, 255});
    draw_box(-ROOM_X, WALL_H / 2, 0, 0.3f, WALL_H, ROOM_Z * 2, (Color){58, 66, 73, 255});
    draw_box(ROOM_X, WALL_H / 2, 0, 0.3f, WALL_H, ROOM_Z * 2, (Color){58, 66, 73, 255});
    draw_box(-6, WALL_H / 2, -ROOM_Z, 8, WALL_H, 0.3f, (Color){62, 70, 77, 255});
    draw_box(6, WALL_H / 2, -ROOM_Z, 8, WALL_H, 0.3f, (Color){62, 70, 77, 255});
    /* Corridor. */
    DrawPlane((Vector3){0, 0, -9.5f}, (Vector2){CORR_X * 2, 5}, (Color){35, 41, 45, 255});
    DrawPlane((Vector3){0, WALL_H, -9.5f}, (Vector2){CORR_X * 2, 5}, (Color){24, 29, 33, 255});
    draw_box(-CORR_X, WALL_H / 2, -9.5f, 0.25f, WALL_H, 5, (Color){53, 62, 68, 255});
    draw_box(CORR_X, WALL_H / 2, -9.5f, 0.25f, WALL_H, 5, (Color){53, 62, 68, 255});
    draw_box(0, WALL_H / 2, CORR_END, CORR_X * 2, WALL_H, 0.25f, (Color){48, 57, 62, 255});
    /* Ceiling light strips. */
    draw_box(0, WALL_H - 0.08f, 0, 9.0f, 0.08f, 0.22f, (Color){185, 205, 215, 255});
    draw_box(0, WALL_H - 0.08f, -5.5f, 2.4f, 0.08f, 0.22f, (Color){155, 185, 200, 255});
    draw_box(0, WALL_H - 0.08f, -9.5f, 2.0f, 0.08f, 0.22f, (Color){130, 165, 185, 255});
}

static void draw_bed(int i) {
    Rectangle r = bed_rect(i);
    float cx = r.x + r.width * 0.5f;
    float cz = r.y + r.height * 0.5f;
    draw_box(cx, 0.28f, cz, 1.8f, 0.28f, 1.55f, (Color){52, 60, 68, 255});
    draw_box(cx, 0.55f, cz, 1.65f, 0.22f, 1.4f, (Color){178, 192, 198, 255});
    draw_box(cx, 0.68f, cz - 0.52f, 1.3f, 0.12f, 0.28f, (Color){220, 225, 222, 255});
    draw_box(cx, 0.95f, cz + 0.72f, 1.7f, 0.55f, 0.12f, (Color){78, 88, 94, 255});
    /* Diagnostic column at the head. */
    draw_box(cx + 1.05f, 1.1f, cz + 0.55f, 0.18f, 2.2f, 0.18f, (Color){82, 96, 102, 255});
    draw_box(cx + 1.05f, 1.8f, cz + 0.55f, 0.42f, 0.28f, 0.12f, (Color){55, 105, 115, 255});
}

static void draw_door(int i) {
    float x = doors[i].x, z = doors[i].z, w = doors[i].w;
    float open = (float)door_open[i] / (float)OPEN_MAX;
    float travel = (w * 0.5f) * open;
    Color frame = (Color){91, 100, 106, 255};
    Color leaf = (Color){112, 121, 125, 255};
    Color lamp = (door_target[i] == 0 && door_open[i] == 0) ? (Color){210, 66, 48, 255}
                : (door_open[i] == OPEN_MAX ? (Color){70, 205, 100, 255} : (Color){225, 160, 60, 255});
    draw_box(x - w * 0.5f - 0.15f, DOOR_H * 0.5f, z, 0.3f, DOOR_H, 0.35f, frame);
    draw_box(x + w * 0.5f + 0.15f, DOOR_H * 0.5f, z, 0.3f, DOOR_H, 0.35f, frame);
    draw_box(x, DOOR_H + 0.12f, z, w + 0.6f, 0.24f, 0.35f, frame);
    float lw = w * 0.5f - travel;
    if (lw > 0.01f) {
        draw_box(x - (w * 0.25f + travel * 0.5f), DOOR_H * 0.5f, z, lw, DOOR_H, 0.12f, leaf);
        draw_box(x + (w * 0.25f + travel * 0.5f), DOOR_H * 0.5f, z, lw, DOOR_H, 0.12f, leaf);
    }
    draw_box(x, 3.0f, z + 0.22f, 0.22f, 0.22f, 0.06f, lamp);
}

static void draw_switch(void) {
    float x = switch_pos.x, z = switch_pos.y;
    Color plate = {135, 145, 148, 255};
    Color lever = switch_state[0] ? (Color){245, 205, 90, 255} : (Color){90, 95, 96, 255};
    /* Raised wall station with a contrasting bezel, so it reads at room scale. */
    draw_box(x, 1.50f, z - 0.50f, 0.95f, 1.10f, 0.22f, (Color){28, 34, 38, 255});
    draw_box(x, 1.50f, z - 0.38f, 0.78f, 0.92f, 0.12f, plate);
    draw_box(x, 1.50f, z - 0.28f, 0.48f, 0.62f, 0.10f, (Color){42, 50, 54, 255});
    draw_box(x, switch_state[0] ? 1.62f : 1.40f, z - 0.20f, 0.18f, 0.30f, 0.12f, lever);
    draw_box(x, 2.08f, z - 0.32f, 0.70f, 0.16f, 0.10f, (Color){20, 24, 28, 255});
    draw_box(x, 2.08f, z - 0.22f, 0.52f, 0.08f, 0.02f,
             switch_state[0] ? (Color){120, 235, 130, 255} : (Color){205, 80, 60, 255});
    DrawSphere((Vector3){x, 2.08f, z - 0.12f}, 0.10f,
               switch_state[0] ? (Color){255, 220, 110, 255} : (Color){80, 88, 92, 255});
}

static void draw_light(int i) {
    float x = (i == 0) ? 0.0f : 6.0f;
    float z = (i == 0) ? -2.0f : 2.0f;
    int on = light_state[i] != 0;
    Color fixture = on ? (Color){255, 226, 150, 255} : (Color){50, 55, 58, 255};
    Color glow = on ? (Color){255, 218, 125, 255} : (Color){30, 34, 37, 255};
    draw_box(x, WALL_H - 0.12f, z, 2.6f, 0.12f, 0.5f, (Color){48, 54, 58, 255});
    draw_box(x, WALL_H - 0.22f, z, 2.2f, 0.08f, 0.34f, fixture);
    DrawSphere((Vector3){x, WALL_H - 0.42f, z}, on ? 0.55f : 0.28f, glow);
    if (on) {
        draw_box(x, 0.02f, z, 2.4f, 0.02f, 0.55f, (Color){105, 90, 52, 255});
    }
}

static void draw_scene(Camera3D camera) {
    BeginMode3D(camera);
    draw_room();
    for (int i = 0; i < 6; i++) draw_bed(i);
    for (int i = 0; i < door_count; i++) draw_door(i);
    draw_switch();
    for (int i = 0; i < LIGHT_COUNT; i++) draw_light(i);
    EndMode3D();
}

static Camera3D camera_from_player(float aspect) {
    float yaw = player.yaw * DEG2RAD;
    float pitch = player.pitch * DEG2RAD;
    Vector3 dir = {sinf(yaw) * cosf(pitch), sinf(pitch), -cosf(yaw) * cosf(pitch)};
    Camera3D c = {0};
    c.position = player.pos;
    c.target = (Vector3){player.pos.x + dir.x, player.pos.y + dir.y, player.pos.z + dir.z};
    c.up = (Vector3){0, 1, 0};
    c.fovy = 70.0f;
    c.projection = CAMERA_PERSPECTIVE;
    (void)aspect;
    return c;
}

static void update_camera_input(float dt) {
    float speed = 3.6f * dt;
    Vector2 md = GetMouseDelta();
    player.yaw += md.x * 0.12f;
    player.pitch -= md.y * 0.12f;
    if (player.pitch > 75.0f) player.pitch = 75.0f;
    if (player.pitch < -75.0f) player.pitch = -75.0f;
    float yaw = player.yaw * DEG2RAD;
    float fx = sinf(yaw), fz = -cosf(yaw);
    float rx = cosf(yaw), rz = sinf(yaw);
    float dx = 0, dz = 0;
    if (IsKeyDown(KEY_W)) { dx += fx; dz += fz; }
    if (IsKeyDown(KEY_S)) { dx -= fx; dz -= fz; }
    if (IsKeyDown(KEY_D)) { dx += rx; dz += rz; }
    if (IsKeyDown(KEY_A)) { dx -= rx; dz -= rz; }
    float len = sqrtf(dx * dx + dz * dz);
    if (len > 0.001f) {
        dx = dx / len * speed;
        dz = dz / len * speed;
        try_move(dx, dz);
    }
}

static int host_test(void) {
    load_session();
    if (glon_reset() != 0) return 2;
    int fails = 0;
    int v;
    printf("TEST initial closed\n");
    if (door_open[0] != 0 || door_target[0] != 0) { printf("FAIL initial state\n"); fails++; }
    else printf("PASS initial closed\n");

    /* About 2 seconds of proximity: Glon must open fully. */
    player.pos = (Vector3){0, 1.7f, -4.5f};
    for (int i = 0; i < 40; i++) if (glon_update() != 0) return 2;
    printf("TEST near open: open=%d target=%d\n", door_open[0], door_target[0]);
    if (door_open[0] != OPEN_MAX || door_target[0] != OPEN_MAX) { printf("FAIL near open\n"); fails++; }
    else printf("PASS near open\n");

    /* Native distance query must agree with the activation zone. */
    player.pos = (Vector3){0, 1.7f, -4.5f};
    if (!player_near_door(0)) { printf("FAIL native near distance\n"); fails++; }
    else printf("PASS native near distance\n");
    player.pos = (Vector3){0, 1.7f, 4.0f};
    if (player_near_door(0)) { printf("FAIL native far distance\n"); fails++; }
    else printf("PASS native far distance\n");

    /* Native collision must block a closed door. */
    int closed_blocked;
    if (glon_reset() != 0) return 2;
    closed_blocked = door_leaf_collision(0, -6.9f);
    if (!closed_blocked) { printf("FAIL closed collision\n"); fails++; }
    else printf("PASS closed collision blocked\n");
    player.pos = (Vector3){0, 1.7f, -7.6f};
    for (int i = 0; i < 20; i++) try_move(0, 0.08f);
    if (player.pos.z > -6.9f) { printf("FAIL closed walk-through\n"); fails++; }
    else printf("PASS closed door blocks movement\n");

    /* Glon opens; native collision must allow the same path. */
    player.pos = (Vector3){0, 1.7f, -4.5f};
    for (int i = 0; i < 40; i++) if (glon_update() != 0) return 2;
    if (door_leaf_collision(0, -6.9f)) { printf("FAIL open collision\n"); fails++; }
    else printf("PASS open collision clear\n");
    player.pos = (Vector3){0, 1.7f, -7.6f};
    for (int i = 0; i < 30; i++) {
        try_move(0, 0.08f);
        if (glon_update() != 0) return 2;
    }
    printf("TEST walk-through z=%.3f\n", player.pos.z);
    if (player.pos.z < -6.8f) { printf("FAIL walk-through\n"); fails++; }
    else printf("PASS walk-through\n");

    /* Leaving closes after the Glon-owned delay. */
    player.pos = (Vector3){0, 1.7f, 2.5f};
    for (int i = 0; i < 130; i++) if (glon_update() != 0) return 2;
    printf("TEST far close: open=%d target=%d timer=%d\n", door_open[0], door_target[0], door_timer[0]);
    if (door_open[0] != 0 || door_target[0] != 0) { printf("FAIL far close\n"); fails++; }
    else printf("PASS far close\n");

    /* Obstruction: hold the doorway while closing; Glon must reverse. */
    player.pos = (Vector3){0, 1.7f, -6.9f};
    for (int i = 0; i < 3; i++) if (glon_update() != 0) return 2;
    if (door_target[0] != OPEN_MAX) { printf("FAIL obstruction target\n"); fails++; }
    else printf("PASS obstruction reverse\n");

    /* Invalid component/state tokens must be ignored, never fall back to C. */
    if (glon_reset() != 0) return 2;
    int before = door_open[0];
    if (dispatch_event("in7-0") != 0) { printf("FAIL invalid id event\n"); fails++; }
    if (get_door_status() != 0) return 2;
    if (door_open[0] != before) { printf("FAIL invalid id changed state\n"); fails++; }
    else printf("PASS invalid component id ignored\n");
    if (dispatch_event("in0-4") != 0) { printf("FAIL invalid state event\n"); fails++; }
    if (get_door_status() != 0) return 2;
    if (door_open[0] != before) { printf("FAIL invalid state changed state\n"); fails++; }
    else printf("PASS invalid component state ignored\n");

    /* Switch -> light composition. Glon owns switch, light and the link. */
    if (glon_reset() != 0) return 2;
    player.pos = (Vector3){switch_pos.x, 1.7f, switch_pos.y + 1.7f};
    if (!player_near_switch()) { printf("FAIL switch native distance\n"); fails++; }
    if (use_switch() != 0 || run_block(tick_block7, "switch tick") != 0 ||
        get_door_status() != 0) return 2;
    if (switch_state[0] != 1 || light_state[0] != 1 || light_state[1] != 0) {
        printf("FAIL switch on state sw=%d l0=%d l1=%d\n",
               switch_state[0], light_state[0], light_state[1]);
        fails++;
    } else printf("PASS switch controls linked light\n");
    if (use_switch() != 0 || run_block(tick_block7, "switch toggle") != 0 ||
        get_door_status() != 0) return 2;
    if (switch_state[0] != 0 || light_state[0] != 0) {
        printf("FAIL switch off state\n"); fails++;
    } else printf("PASS switch toggles light off\n");

    /* Unlinked switch/light must not affect each other. */
    if (glon_reset() != 0) return 2;
    if (dispatch_event("use-s1") != 0 || run_block(tick_block7, "unlinked tick") != 0 ||
        get_door_status() != 0) return 2;
    if (switch_state[1] != 1 || light_state[1] != 0 || light_state[0] != 0) {
        printf("FAIL unlinked switch state\n"); fails++;
    } else printf("PASS unlinked switch leaves light off\n");

    /* Multiple events before one tick: both switches, only light 0 follows. */
    if (glon_reset() != 0) return 2;
    if (dispatch_event("use-s0") != 0 || dispatch_event("use-s1") != 0 ||
        run_block(tick_block7, "multi-event tick") != 0 || get_door_status() != 0) return 2;
    if (switch_state[0] != 1 || switch_state[1] != 1 ||
        light_state[0] != 1 || light_state[1] != 0) {
        printf("FAIL multi-event composition\n"); fails++;
    } else printf("PASS multiple events ordered in one update\n");

    /* Switch operation must not disturb the door. */
    if (glon_reset() != 0) return 2;
    player.pos = (Vector3){0, 1.7f, -4.5f};
    for (int i = 0; i < 40; i++) if (glon_update() != 0) return 2;
    int door_before = door_open[0];
    if (dispatch_event("use-s0") != 0 || run_block(tick_block7, "independence tick") != 0 ||
        get_door_status() != 0) return 2;
    if (door_open[0] != door_before) { printf("FAIL switch moved door\n"); fails++; }
    else printf("PASS switch and door independence\n");

    /* Invalid switch id is ignored. */
    int switch_before = switch_state[0];
    if (dispatch_event("use-s2") != 0 || run_block(tick_block7, "invalid switch tick") != 0 ||
        get_door_status() != 0) return 2;
    if (switch_state[0] != switch_before) { printf("FAIL invalid switch changed state\n"); fails++; }
    else printf("PASS invalid switch id ignored\n");

    /* Save and reload the component description into a fresh session. */
    if (glon_reset() != 0) return 2;
    if (scene_save("/tmp/gcs1-scene.gcs", &scene_cfg) != 0) {
        printf("FAIL save scene config\n"); fails++;
    } else if (reload_from_config("/tmp/gcs1-scene.gcs") != 0) {
        printf("FAIL reload scene config\n"); fails++;
    } else {
        if (glon_reset() != 0) return 2;
        if (switch_state[0] != 0 || light_state[0] != 0) {
            printf("FAIL reload initial state\n"); fails++;
        } else if (dispatch_event("use-s0") != 0 ||
                   run_block(tick_block7, "reload switch tick") != 0 ||
                   get_door_status() != 0) return 2;
        else if (switch_state[0] != 1 || light_state[0] != 1) {
            printf("FAIL reload composition\n"); fails++;
        } else printf("PASS save/reload config and composition\n");
    }
    FILE *bad = fopen("/tmp/gcs1-bad.gcs", "w");
    if (bad) {
        fputs("component door 0 host=wrong.0 init=0\n", bad);
        fclose(bad);
        SceneConfig bad_cfg;
        if (scene_parse("/tmp/gcs1-bad.gcs", &bad_cfg) == 0) {
            printf("FAIL malformed config accepted\n"); fails++;
        } else printf("PASS malformed config rejected\n");
    } else { printf("FAIL malformed config setup\n"); fails++; }
    if (reload_from_config("/tmp/gcs1-scene.gcs") != 0 || glon_reset() != 0) return 2;

    /* Event ordering: inputs for two instances arrive before one tick. */
    door_count = 7;
    if (glon_reset() != 0) return 2;
    if (dispatch_event("in1-1") != 0 || dispatch_event("in2-1") != 0) return 2;
    if (run_block(tick_block7, "event-order tick") != 0 || get_door_status() != 0) return 2;
    if (door_target[1] != OPEN_MAX || door_target[2] != OPEN_MAX ||
        door_target[0] != 0 || door_target[3] != 0) {
        printf("FAIL event ordering targets=%d,%d,%d,%d\n",
               door_target[0], door_target[1], door_target[2], door_target[3]);
        fails++;
    } else printf("PASS event ordering\n");
    door_count = 1;
    if (glon_reset() != 0) return 2;

    /* Repeated operations must not re-parse or grow the loader. */
    long loader0 = (long)M[GC_LOADER_HP];
    for (int i = 0; i < 1000; i++) {
        player.pos = (i & 1) ? (Vector3){0, 1.7f, -4.5f} : (Vector3){0, 1.7f, 2.5f};
        if (glon_update() != 0) return 2;
    }
    long loader1 = (long)M[GC_LOADER_HP];
    printf("TEST repeated updates loader=%ld->%ld\n", loader0, loader1);
    if (loader0 != loader1) { printf("FAIL loader growth\n"); fails++; }
    else printf("PASS repeated updates loader stable\n");

    /* Seven independent Glon door states: open one at a time, then close all. */
    door_count = 7;
    if (glon_reset() != 0) return 2;
    for (int i = 0; i < DOOR_COUNT; i++) {
        if (glon_reset() != 0) return 2;
        player.pos = (Vector3){doors[i].x, 1.7f, doors[i].z + 1.5f};
        for (int k = 0; k < 20; k++) if (glon_update() != 0) return 2;
        int others = 0;
        for (int j = 0; j < DOOR_COUNT; j++) if (j != i && door_open[j] != 0) others++;
        if (door_open[i] != OPEN_MAX || others != 0) {
            printf("FAIL seven-door independence i=%d open=%d others=%d\n", i, door_open[i], others);
            fails++;
        }
    }
    if (!fails) printf("PASS seven-door independent activation\n");
    player.pos = (Vector3){0, 1.7f, 4.0f};
    for (int k = 0; k < 140; k++) if (glon_update() != 0) return 2;
    int still_open = 0;
    for (int i = 0; i < DOOR_COUNT; i++) if (door_open[i] != 0) still_open++;
    if (still_open) { printf("FAIL seven-door close all open=%d\n", still_open); fails++; }
    else printf("PASS seven-door close all\n");

    /* Seven-door Glon timing (headless). */
    glon_reset();
    int64_t t0 = now_ns();
    for (int i = 0; i < 1000; i++) {
        player.pos.x = (float)((i % 7) - 3) * 3.0f;
        player.pos.z = -4.5f;
        if (glon_update() != 0) return 2;
    }
    int64_t t1 = now_ns();
    printf("BENCH glon-7doors %.3f ms/update loader=%ld\n",
           (double)(t1 - t0) / 1e6 / 1000.0, (long)M[GC_LOADER_HP]);
    door_count = 1;
    glon_reset();
    t0 = now_ns();
    for (int i = 0; i < 1000; i++) {
        player.pos = (Vector3){0, 1.7f, (i & 1) ? -4.5f : 2.5f};
        if (glon_update() != 0) return 2;
    }
    t1 = now_ns();
    printf("BENCH glon-1door %.3f ms/update loader=%ld\n",
           (double)(t1 - t0) / 1e6 / 1000.0, (long)M[GC_LOADER_HP]);
    v = door_open[0] >= 0;
    (void)v;
    printf("RESULT %s glon_errors=%d\n", fails ? "FAILED" : "PASSED", glon_errors);
    return fails ? 1 : 0;
}

static int write_shots(const char *dir) {
    char path[4096];
    load_session();
    door_count = 1;
    if (glon_reset() != 0) return 2;
    if (chdir(dir) != 0) { fprintf(stderr, "glon-gcs1: cannot chdir %s\n", dir); return 2; }
    SetConfigFlags(FLAG_MSAA_4X_HINT | FLAG_WINDOW_RESIZABLE);
    InitWindow(1280, 720, "Glon GCS-1 medical bay");
    SetTargetFPS(60);
    DisableCursor();

    /* 00: room overview, switch and light off. */
    player.pos = (Vector3){0, 1.7f, 6.0f};
    player.yaw = 0.0f; player.pitch = -6.0f;
    BeginDrawing(); ClearBackground((Color){12, 16, 20, 255});
    Camera3D c = camera_from_player(1280.0f / 720.0f);
    draw_scene(c);
    DrawText("GCS-1 MED BAY - door, switch, light OFF", 28, 28, 24, (Color){220, 230, 235, 255});
    EndDrawing();
    snprintf(path, sizeof path, "00-medbay-beds.png");
    TakeScreenshot(path);

    /* 01: switch and light off. */
    player.pos = (Vector3){2.0f, 1.7f, 3.2f};
    player.yaw = 0.0f; player.pitch = -4.0f;
    BeginDrawing(); ClearBackground((Color){12, 16, 20, 255});
    c = camera_from_player(1280.0f / 720.0f);
    draw_scene(c);
    DrawText("LIGHT OFF - wall switch OFF", 28, 28, 24, (Color){220, 230, 235, 255});
    EndDrawing();
    snprintf(path, sizeof path, "01-light-off.png");
    TakeScreenshot(path);

    /* 02: Glon toggles switch 0; linked light 0 turns on. */
    player.pos = (Vector3){switch_pos.x, 1.7f, switch_pos.y + 1.7f};
    if (use_switch() != 0) return 2;
    if (glon_update() != 0) return 2;
    player.pos = (Vector3){0, 1.7f, 3.2f};
    player.yaw = 0.0f; player.pitch = -4.0f;
    BeginDrawing(); ClearBackground((Color){18, 22, 26, 255});
    c = camera_from_player(1280.0f / 720.0f);
    draw_scene(c);
    DrawText("LIGHT ON - Glon switch/light composition", 28, 28, 24, (Color){235, 225, 175, 255});
    EndDrawing();
    snprintf(path, sizeof path, "02-light-on.png");
    TakeScreenshot(path);

    /* 03: reset light off, open door through Glon proximity. */
    if (glon_reset() != 0) return 2;
    player.pos = (Vector3){0, 1.7f, -4.5f};
    for (int i = 0; i < 40; i++) if (glon_update() != 0) break;
    player.pos = (Vector3){0, 1.7f, 4.0f};
    player.yaw = 0.0f; player.pitch = -4.0f;
    BeginDrawing(); ClearBackground((Color){12, 16, 20, 255});
    c = camera_from_player(1280.0f / 720.0f);
    draw_scene(c);
    DrawText("DOOR OPEN - light OFF (independent)", 28, 28, 24, (Color){220, 230, 235, 255});
    EndDrawing();
    snprintf(path, sizeof path, "03-door-open-light-off.png");
    TakeScreenshot(path);

    /* 04: save and reload the component configuration in a fresh session. */
    if (scene_save("scene-saved.gcs", &scene_cfg) != 0) return 2;
    if (reload_from_config("scene-saved.gcs") != 0) return 2;
    if (glon_reset() != 0) return 2;
    player.pos = (Vector3){2.0f, 1.7f, 3.2f};
    player.yaw = 0.0f; player.pitch = -4.0f;
    BeginDrawing(); ClearBackground((Color){12, 16, 20, 255});
    c = camera_from_player(1280.0f / 720.0f);
    draw_scene(c);
    DrawText("RELOADED COMPONENT CONFIG - initial state", 28, 28, 24, (Color){200, 220, 230, 255});
    EndDrawing();
    snprintf(path, sizeof path, "04-reloaded.png");
    TakeScreenshot(path);

    CloseWindow();
    printf("shots written to %s\n", dir);
    return 0;
}

static int bench_mode(int frames, int n_doors) {
    door_count = n_doors;
    load_session();
    if (glon_reset() != 0) return 2;
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "Glon raylib benchmark");
    SetTargetFPS(0);
    DisableCursor();
    double *ft = malloc((size_t)frames * sizeof *ft);
    int n = 0;
    double glon_total = 0.0;
    long total_events = 0;
    double total_event_ms = 0.0, total_tick_ms = 0.0, total_status_ms = 0.0;
    double total_draw_ms = 0.0;
    for (int i = 0; i < frames; i++) {
        int64_t a = now_ns();
        /* Scripted deterministic camera sweep through the doorway and back. */
        float t = (float)i / (float)frames;
        player.pos.x = sinf(t * 6.2831853f) * 4.0f;
        player.pos.z = (t < 0.5f) ? (4.0f - t * 18.0f) : (-5.0f + (t - 0.5f) * 18.0f);
        if (glon_update() != 0) break;
        int64_t draw0 = now_ns();
        BeginDrawing();
        ClearBackground((Color){10, 14, 18, 255});
        Camera3D c = camera_from_player(1280.0f / 720.0f);
        draw_scene(c);
        DrawText(TextFormat("GLON RAYLIB  %.1f FPS  doors=%d  glon=%.3f ms",
                            GetFPS(), n_doors, last_glon_ms), 20, 20, 20,
                 (Color){220, 230, 235, 255});
        EndDrawing();
        int64_t draw1 = now_ns();
        total_draw_ms += (double)(draw1 - draw0) / 1e6;
        int64_t b = now_ns();
        ft[n++] = (double)(b - a) / 1e6;
        glon_total += last_glon_ms;
        total_events += last_event_count;
        total_event_ms += last_event_ms;
        total_tick_ms += last_tick_ms;
        total_status_ms += last_status_ms;
    }
    CloseWindow();
    for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) if (ft[j] < ft[i]) {
        double tmp = ft[i]; ft[i] = ft[j]; ft[j] = tmp;
    }
    double sum = 0; for (int i = 0; i < n; i++) sum += ft[i];
    double p95 = n ? ft[(int)(n * 0.95)] : 0;
    printf("BENCH frame n=%d avg=%.3f ms p95=%.3f ms fps=%.1f glon=%.3f ms events=%ld event_avg=%.4f tick_avg=%.4f status_avg=%.4f loader=%ld\n",
           n, n ? sum / n : 0, p95, n && sum > 0 ? 1000.0 * n / sum : 0,
           n ? glon_total / n : 0, total_events,
           n ? total_event_ms / n : 0, n ? total_tick_ms / n : 0,
           n ? total_status_ms / n : 0, (long)M[GC_LOADER_HP]);
    printf("BENCH draw_avg=%.3f ms\n", n ? total_draw_ms / n : 0);
    free(ft);
    return 0;
}

static int interactive(void) {
    load_session();
    if (glon_reset() != 0) return 2;
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "Glon raylib medical bay");
    SetTargetFPS(60);
    DisableCursor();
    const char *env = getenv("GLON_DOORS");
    if (env) { int n = atoi(env); if (n >= 1 && n <= DOOR_COUNT) door_count = n; }
    int64_t prev = now_ns();
    while (!WindowShouldClose()) {
        int64_t now = now_ns();
        float dt = (float)(now - prev) / 1e9f;
        prev = now;
        if (dt > 0.1f) dt = 0.1f;
        update_camera_input(dt);
        if (IsKeyPressed(KEY_E) && use_switch() != 0) break;
        if (glon_update() != 0) break;
        BeginDrawing();
        ClearBackground((Color){10, 14, 18, 255});
        Camera3D c = camera_from_player(1280.0f / 720.0f);
        draw_scene(c);
        DrawText("GLON RAYLIB - MED BAY / AUTOMATIC DOOR", 20, 20, 20, (Color){220, 230, 235, 255});
        DrawText(TextFormat("WASD move  mouse look  E switch  ESC exit | door %d/64  switch %d  light %d  Glon %.3f ms",
                            door_open[0], switch_state[0], light_state[0], last_glon_ms), 20, 48, 18,
                 (Color){170, 190, 200, 255});
        if (player_near_switch())
            DrawText("E  TOGGLE WALL SWITCH", 20, 74, 18, (Color){235, 220, 150, 255});
        EndDrawing();
    }
    CloseWindow();
    return 0;
}

int main(int argc, char **argv) {
    const char *root = getenv("GLON_ROOT");
    if (root && *root) root_dir = root;
    if (argc > 1 && strcmp(argv[1], "--test") == 0) return host_test();
    if (argc > 2 && strcmp(argv[1], "--shots") == 0) return write_shots(argv[2]);
    if (argc > 1 && strcmp(argv[1], "--bench") == 0) {
        int frames = argc > 2 ? atoi(argv[2]) : 600;
        return bench_mode(frames, 1);
    }
    if (argc > 1 && strcmp(argv[1], "--bench7") == 0) {
        int frames = argc > 2 ? atoi(argv[2]) : 600;
        return bench_mode(frames, 7);
    }
    return interactive();
}

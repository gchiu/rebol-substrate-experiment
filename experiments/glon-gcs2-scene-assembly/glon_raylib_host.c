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
#define OPEN_MAX 64
#define TICK_HZ 60
#define PLAYER_RADIUS 0.35f
#define DOOR_H 3.2f
#define SCENE_MAX_PROPS 6

typedef struct {
    int type, id, init;
    char host[32];
    float x, y, z;
    int rot;
    float width;
    int placed;
} SceneComponent;

typedef struct {
    int switch_id, light_id;
} SceneLink;

typedef struct {
    float x, z, rot;
} SceneProp;

typedef struct {
    char id[64];
    float room_w, room_d, room_h;
    float spawn_x, spawn_y, spawn_z;
    int spawn_yaw;
    float corridor_w, corridor_d;
    SceneComponent comp[SCENE_MAX_COMP];
    int ncomp;
    SceneLink link[SCENE_MAX_LINKS];
    int nlink;
    SceneProp bed[SCENE_MAX_PROPS];
    int nbeds;
    int door_count, switch_count, light_count;
} SceneConfig;

typedef struct {
    Vector3 pos;
    float yaw, pitch;
} Player;

typedef struct {
    float x, z, w;
} DoorSpec;

static SceneConfig scene_cfg;
static DoorSpec door0 = {0,0,0};
static DoorSpec doors[DOOR_COUNT];
static float switch_pos_x[SWITCH_COUNT], switch_pos_y[SWITCH_COUNT], switch_pos_z[SWITCH_COUNT];
static int switch_rot[SWITCH_COUNT], switch_visible[SWITCH_COUNT];
static float light_pos_x[LIGHT_COUNT], light_pos_y[LIGHT_COUNT], light_pos_z[LIGHT_COUNT];
static int light_rot[LIGHT_COUNT], light_visible[LIGHT_COUNT];
static SceneProp bed_specs[SCENE_MAX_PROPS];
static int bed_count;
static float room_w = 20.0f, room_d = 14.0f, room_h = 4.2f;
static float corridor_w = 4.0f, corridor_d = 5.0f;
static float spawn_x = 0.0f, spawn_y = 1.7f, spawn_z = 3.5f;
static int spawn_yaw = 0;

static Player player = {{0.0f, 1.7f, 3.5f}, 0.0f, -5.0f};
static int door_open[DOOR_COUNT];
static int door_target[DOOR_COUNT];
static int door_timer[DOOR_COUNT];
static int switch_state[SWITCH_COUNT];
static int light_state[LIGHT_COUNT];
static int door_count = 1;
static int switch_count = 1;
static int light_count = 1;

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

static SceneComponent *scene_find(SceneConfig *cfg, int type, int id) {
    for (int i = 0; i < cfg->ncomp; i++)
        if (cfg->comp[i].type == type && cfg->comp[i].id == id) return &cfg->comp[i];
    return NULL;
}

static int scene_parse(const char *path, SceneConfig *cfg) {
    memset(cfg, 0, sizeof *cfg);
    cfg->spawn_x = 0; cfg->spawn_y = 1.7f; cfg->spawn_z = 0; cfg->spawn_yaw = 0;
    cfg->corridor_w = 0; cfg->corridor_d = 0;
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    char line[256];
    while (fgets(line, sizeof line, f)) {
        char *p = line;
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p || *p == '#') continue;
        char a[24], b[24], host[64];
        int id, rot, init;
        float x, y, z, w, d, h, width;
        if (sscanf(p, "scene %63s", a) == 1) {
            snprintf(cfg->id, sizeof cfg->id, "%s", a);
            continue;
        }
        if (sscanf(p, "room width=%f depth=%f height=%f", &w, &d, &h) == 3) {
            cfg->room_w = w; cfg->room_d = d; cfg->room_h = h;
            continue;
        }
        if (sscanf(p, "spawn x=%f y=%f z=%f yaw=%d", &x, &y, &z, &rot) == 4) {
            cfg->spawn_x = x; cfg->spawn_y = y; cfg->spawn_z = z; cfg->spawn_yaw = rot;
            continue;
        }
        if (sscanf(p, "corridor width=%f depth=%f", &w, &d) == 2) {
            cfg->corridor_w = w; cfg->corridor_d = d;
            continue;
        }
        if (sscanf(p, "component %15s %d host=%63s init=%d",
                   a, &id, host, &init) == 4) {
            int type = scene_type(a);
            if (type < 0 || id < 0 || id >= (type == 0 ? DOOR_COUNT : (type == 1 ? SWITCH_COUNT : LIGHT_COUNT)) ||
                (init != 0 && init != 1) || cfg->ncomp >= SCENE_MAX_COMP ||
                scene_find(cfg, type, id)) { fclose(f); return -1; }
            SceneComponent *c = &cfg->comp[cfg->ncomp++];
            c->type = type; c->id = id; c->init = init;
            snprintf(c->host, sizeof c->host, "%s", host);
            continue;
        }
        if (sscanf(p, "place %15s %d x=%f y=%f z=%f rotation=%d width=%f",
                   a, &id, &x, &y, &z, &rot, &width) == 7) {
            int type = scene_type(a);
            SceneComponent *c = (type >= 0) ? scene_find(cfg, type, id) : NULL;
            if (!c || c->placed) { fclose(f); return -1; }
            c->placed = 1; c->x = x; c->y = y; c->z = z;
            c->rot = rot; c->width = width;
            continue;
        }
        if (sscanf(p, "prop bed %d x=%f y=%f z=%f rotation=%d",
                   &id, &x, &y, &z, &rot) == 5) {
            if (id < 0 || id >= SCENE_MAX_PROPS || cfg->nbeds >= SCENE_MAX_PROPS ||
                (rot != 0 && rot != 180)) { fclose(f); return -1; }
            cfg->bed[cfg->nbeds].x = x;
            cfg->bed[cfg->nbeds].z = z;
            cfg->bed[cfg->nbeds].rot = rot;
            cfg->nbeds++;
            continue;
        }
        if (sscanf(p, "link switch %d light %d", &id, &rot) == 2) {
            if (id < 0 || id >= SWITCH_COUNT || rot < 0 || rot >= LIGHT_COUNT ||
                cfg->nlink >= SCENE_MAX_LINKS) { fclose(f); return -1; }
            for (int i = 0; i < cfg->nlink; i++)
                if (cfg->link[i].light_id == rot) { fclose(f); return -1; }
            cfg->link[cfg->nlink].switch_id = id;
            cfg->link[cfg->nlink].light_id = rot;
            cfg->nlink++;
            continue;
        }
        fclose(f);
        return -1;
    }
    fclose(f);
    if (!cfg->id[0] || cfg->room_w <= 1 || cfg->room_d <= 1 || cfg->room_h <= 1) return -1;
    if (cfg->spawn_x < -cfg->room_w * 0.5f || cfg->spawn_x > cfg->room_w * 0.5f ||
        cfg->spawn_z < -cfg->room_d * 0.5f || cfg->spawn_z > cfg->room_d * 0.5f ||
        cfg->spawn_y < 0 || cfg->spawn_y > cfg->room_h) return -1;

    int maxid = -1;
    for (int i = 0; i < cfg->ncomp; i++) if (cfg->comp[i].type == 0 && cfg->comp[i].id > maxid) maxid = cfg->comp[i].id;
    if (maxid < 0) return -1;
    cfg->door_count = maxid + 1;
    for (int i = 0; i < cfg->door_count; i++) if (!scene_find(cfg, 0, i)) return -1;
    maxid = -1;
    for (int i = 0; i < cfg->ncomp; i++) if (cfg->comp[i].type == 1 && cfg->comp[i].id > maxid) maxid = cfg->comp[i].id;
    if (maxid < 0) return -1;
    cfg->switch_count = maxid + 1;
    for (int i = 0; i < cfg->switch_count; i++) if (!scene_find(cfg, 1, i)) return -1;
    maxid = -1;
    for (int i = 0; i < cfg->ncomp; i++) if (cfg->comp[i].type == 2 && cfg->comp[i].id > maxid) maxid = cfg->comp[i].id;
    if (maxid < 0) return -1;
    cfg->light_count = maxid + 1;
    for (int i = 0; i < cfg->light_count; i++) if (!scene_find(cfg, 2, i)) return -1;

    SceneComponent *d0 = scene_find(cfg, 0, 0);
    if (!d0 || !d0->placed || d0->rot != 0 || d0->width <= 0.2f) return -1;
    if (fabsf(d0->z - (-cfg->room_d * 0.5f)) > 0.02f) return -1;
    if (fabsf(d0->x) + d0->width * 0.5f > cfg->room_w * 0.5f) return -1;
    if (strcmp(d0->host, "door.0")) return -1;
    for (int i = 1; i < cfg->door_count; i++) {
        SceneComponent *c = scene_find(cfg, 0, i);
        if (strcmp(c->host, "none")) return -1;
        if (c->placed &&
            (c->rot != 0 || c->width <= 0.2f ||
             fabsf(c->z - (-cfg->room_d * 0.5f)) > 0.02f ||
             fabsf(c->x) + c->width * 0.5f > cfg->room_w * 0.5f)) return -1;
    }
    for (int i = 0; i < cfg->switch_count; i++) {
        SceneComponent *c = scene_find(cfg, 1, i);
        if (!strcmp(c->host, "none")) { if (c->placed) return -1; }
        else {
            char want[16]; snprintf(want, sizeof want, "switch.%d", i);
            if (strcmp(c->host, want) || !c->placed || c->rot < 0 || c->rot % 90) return -1;
        }
        if (c->placed && (c->x < -cfg->room_w*0.5f || c->x > cfg->room_w*0.5f ||
                          c->z < -cfg->room_d*0.5f || c->z > cfg->room_d*0.5f ||
                          c->y < 0 || c->y > cfg->room_h)) return -1;
    }
    for (int i = 0; i < cfg->light_count; i++) {
        SceneComponent *c = scene_find(cfg, 2, i);
        char want[16]; snprintf(want, sizeof want, "light.%d", i);
        if (strcmp(c->host, want) || !c->placed || c->rot < 0 || c->rot % 90) return -1;
        if (c->x < -cfg->room_w*0.5f || c->x > cfg->room_w*0.5f ||
            c->z < -cfg->room_d*0.5f || c->z > cfg->room_d*0.5f ||
            c->y < 0 || c->y > cfg->room_h) return -1;
    }
    for (int i = 0; i < cfg->nbeds; i++)
        if (fabsf(cfg->bed[i].x) > cfg->room_w*0.5f || fabsf(cfg->bed[i].z) > cfg->room_d*0.5f) return -1;
    if (cfg->corridor_d > 0) {
        if (cfg->corridor_w <= 0 || cfg->corridor_w > d0->width) return -1;
    } else {
        cfg->corridor_w = 0;
    }
    for (int i = 0; i < cfg->nlink; i++)
        if (cfg->link[i].switch_id >= cfg->switch_count ||
            cfg->link[i].light_id >= cfg->light_count) return -1;
    return 0;
}

static int scene_save(const char *path, const SceneConfig *cfg) {
    FILE *f = fopen(path, "w");
    if (!f) return -1;
    fprintf(f, "# GCS-2 scene description\n");
    fprintf(f, "scene %s\n", cfg->id);
    fprintf(f, "room width=%.3f depth=%.3f height=%.3f\n", cfg->room_w, cfg->room_d, cfg->room_h);
    fprintf(f, "spawn x=%.3f y=%.3f z=%.3f yaw=%d\n", cfg->spawn_x, cfg->spawn_y, cfg->spawn_z, cfg->spawn_yaw);
    if (cfg->corridor_d > 0) fprintf(f, "corridor width=%.3f depth=%.3f\n", cfg->corridor_w, cfg->corridor_d);
    for (int i = 0; i < cfg->ncomp; i++) {
        const SceneComponent *c = &cfg->comp[i];
        const char *type = c->type == 0 ? "door" : (c->type == 1 ? "switch" : "light");
        fprintf(f, "component %s %d host=%s init=%d\n", type, c->id, c->host, c->init);
        if (c->placed)
            fprintf(f, "place %s %d x=%.3f y=%.3f z=%.3f rotation=%d width=%.3f\n",
                    type, c->id, c->x, c->y, c->z, c->rot, c->width);
    }
    for (int i = 0; i < cfg->nbeds; i++)
        fprintf(f, "prop bed %d x=%.3f y=0.000 z=%.3f rotation=0\n",
                i, cfg->bed[i].x, cfg->bed[i].z);
    for (int i = 0; i < cfg->nlink; i++)
        fprintf(f, "link switch %d light %d\n", cfg->link[i].switch_id, cfg->link[i].light_id);
    fclose(f);
    return 0;
}

static void scene_apply(const SceneConfig *cfg) {
    room_w = cfg->room_w; room_d = cfg->room_d; room_h = cfg->room_h;
    corridor_w = cfg->corridor_w; corridor_d = cfg->corridor_d;
    spawn_x = cfg->spawn_x; spawn_y = cfg->spawn_y; spawn_z = cfg->spawn_z; spawn_yaw = cfg->spawn_yaw;
    door_count = cfg->door_count; switch_count = cfg->switch_count; light_count = cfg->light_count;
    SceneComponent *d0 = (SceneComponent *)scene_find((SceneConfig *)cfg, 0, 0);
    door0.x = d0->x; door0.z = d0->z; door0.w = d0->width;
    for (int i = 0; i < DOOR_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)cfg, 0, i);
        if (c) { doors[i].x = c->x; doors[i].z = c->z; doors[i].w = c->width; }
        else { doors[i].x = door0.x; doors[i].z = door0.z; doors[i].w = 0; }
    }
    for (int i = 0; i < SWITCH_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)cfg, 1, i);
        switch_visible[i] = c && c->placed;
        switch_pos_x[i] = c ? c->x : 0; switch_pos_y[i] = c ? c->y : 1.5f; switch_pos_z[i] = c ? c->z : 0;
        switch_rot[i] = c ? c->rot : 0;
    }
    for (int i = 0; i < LIGHT_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)cfg, 2, i);
        light_visible[i] = c && c->placed;
        light_pos_x[i] = c ? c->x : 0; light_pos_y[i] = c ? c->y : room_h - 0.3f; light_pos_z[i] = c ? c->z : 0;
        light_rot[i] = c ? c->rot : 0;
    }
    bed_count = cfg->nbeds;
    for (int i = 0; i < bed_count; i++) bed_specs[i] = cfg->bed[i];
    player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
    player.yaw = (float)spawn_yaw;
}

static int scene_inject(const SceneConfig *cfg) {
    char src[2048];
    size_t used = 0;
    used += (size_t)snprintf(src + used, sizeof src - used, "[ host/door-count: %d host/switch-count: %d host/light-count: %d ",
                             cfg->door_count, cfg->switch_count, cfg->light_count);
    used += (size_t)snprintf(src + used, sizeof src - used, "host/door-init: [ ");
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
    scene_apply(cfg);
    init_runtime();
    snprintf(path, sizeof path, "%s/jupyter/prelude.glon", root_dir);
    load_file(path);
    snprintf(path, sizeof path, "%s/experiments/glon-gcs2-scene-assembly/host-components.glon", root_dir);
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
    else snprintf(path, sizeof path, "%s/experiments/glon-gcs2-scene-assembly/scene.gcs", root_dir);
    if (scene_parse(path, &scene_cfg) != 0) {
        fprintf(stderr, "glon-gcs2: cannot load scene config %s\n", path);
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

static int player_near_switch(int i) {
    if (i >= switch_count || !switch_visible[i]) return 0;
    return Vector2Distance((Vector2){player.pos.x, player.pos.z},
                           (Vector2){switch_pos_x[i], switch_pos_z[i]}) < 2.2f;
}

static int nearest_switch(void) {
    int best = -1;
    float bestd = 2.2f;
    for (int i = 0; i < switch_count; i++) {
        if (!switch_visible[i]) continue;
        float d = Vector2Distance((Vector2){player.pos.x, player.pos.z},
                                  (Vector2){switch_pos_x[i], switch_pos_z[i]});
        if (d < bestd) { bestd = d; best = i; }
    }
    return best;
}

static int use_switch(void) {
    int i = nearest_switch();
    if (i < 0) return 0;
    char token[32];
    snprintf(token, sizeof token, "use-s%d", i);
    return dispatch_event(token);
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
    int room = fabsf(x) < room_w * 0.5f - PLAYER_RADIUS &&
               fabsf(z) < room_d * 0.5f - PLAYER_RADIUS;
    int corr = corridor_d > 0 &&
               fabsf(x - door0.x) < corridor_w * 0.5f - PLAYER_RADIUS &&
               z < -room_d * 0.5f + PLAYER_RADIUS &&
               z > -room_d * 0.5f - corridor_d + PLAYER_RADIUS;
    return room || corr;
}

static Rectangle bed_rect(int i) {
    return (Rectangle){ bed_specs[i].x - 1.0f, bed_specs[i].z - 0.9f, 2.0f, 1.8f };
}

static int bed_collision(float x, float z) {
    Vector2 p = {x, z};
    for (int i = 0; i < bed_count; i++) {
        if (CheckCollisionCircleRec(p, PLAYER_RADIUS, bed_rect(i))) return 1;
    }
    return 0;
}

static int door_leaf_collision(float x, float z) {
    float travel = (door0.w * 0.5f) * (float)door_open[0] / (float)OPEN_MAX;
    Rectangle left = {door0.x - door0.w * 0.5f, door0.z - 0.12f,
                      door0.w * 0.5f - travel, 0.24f};
    Rectangle right = {door0.x + travel, door0.z - 0.12f,
                       door0.w * 0.5f - travel, 0.24f};
    Vector2 p = {x, z};
    if (left.width > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, left)) return 1;
    if (right.width > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, right)) return 1;
    Rectangle frame_l = {door0.x - door0.w * 0.5f - 0.25f, door0.z - 0.2f, 0.25f, 0.4f};
    Rectangle frame_r = {door0.x + door0.w * 0.5f, door0.z - 0.2f, 0.25f, 0.4f};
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
    float w = room_w, d = room_d, h = room_h;
    DrawPlane((Vector3){0, 0, 0}, (Vector2){w, d}, (Color){42, 48, 52, 255});
    DrawPlane((Vector3){0, h, 0}, (Vector2){w, d}, (Color){28, 32, 38, 255});
    draw_box(0, h / 2, d * 0.5f, w, h, 0.3f, (Color){66, 75, 82, 255});
    draw_box(-w * 0.5f, h / 2, 0, 0.3f, h, d, (Color){58, 66, 73, 255});
    draw_box(w * 0.5f, h / 2, 0, 0.3f, h, d, (Color){58, 66, 73, 255});
    /* Back wall with the door opening from data. */
    float bx = door0.x, bw = door0.w;
    float left_w = (bx - bw * 0.5f) - (-w * 0.5f);
    float right_w = (w * 0.5f) - (bx + bw * 0.5f);
    if (left_w > 0.01f)
        draw_box(-w * 0.5f + left_w * 0.5f, h / 2, -d * 0.5f, left_w, h, 0.3f, (Color){62, 70, 77, 255});
    if (right_w > 0.01f)
        draw_box(bx + bw * 0.5f + right_w * 0.5f, h / 2, -d * 0.5f, right_w, h, 0.3f, (Color){62, 70, 77, 255});
    if (bw > 0) {
        draw_box(bx, h + 0.12f, -d * 0.5f, bw + 0.6f, 0.24f, 0.35f, (Color){62, 70, 77, 255});
    }
    if (corridor_d > 0) {
        float cz = -d * 0.5f - corridor_d * 0.5f;
        DrawPlane((Vector3){bx, 0, cz}, (Vector2){corridor_w, corridor_d}, (Color){35, 41, 45, 255});
        DrawPlane((Vector3){bx, h, cz}, (Vector2){corridor_w, corridor_d}, (Color){24, 29, 33, 255});
        draw_box(bx - corridor_w * 0.5f, h / 2, cz, 0.25f, h, corridor_d, (Color){53, 62, 68, 255});
        draw_box(bx + corridor_w * 0.5f, h / 2, cz, 0.25f, h, corridor_d, (Color){53, 62, 68, 255});
        draw_box(bx, h / 2, -d * 0.5f - corridor_d, corridor_w, h, 0.25f, (Color){48, 57, 62, 255});
    }
    /* Neutral ceiling strips. */
    draw_box(0, h - 0.08f, 0, w * 0.45f, 0.08f, 0.22f, (Color){185, 205, 215, 255});
    if (corridor_d > 0) draw_box(bx, h - 0.08f, -d * 0.5f - corridor_d * 0.5f, corridor_w * 0.6f, 0.08f, 0.22f, (Color){130, 165, 185, 255});
}

static void draw_bed(int i) {
    Rectangle r = bed_rect(i);
    float cx = r.x + r.width * 0.5f;
    float cz = r.y + r.height * 0.5f;
    draw_box(cx, 0.28f, cz, 1.8f, 0.28f, 1.55f, (Color){52, 60, 68, 255});
    draw_box(cx, 0.55f, cz, 1.65f, 0.22f, 1.4f, (Color){178, 192, 198, 255});
    draw_box(cx, 0.68f, cz - 0.52f, 1.3f, 0.12f, 0.28f, (Color){220, 225, 222, 255});
    draw_box(cx, 0.95f, cz + 0.72f, 1.7f, 0.55f, 0.12f, (Color){78, 88, 94, 255});
    draw_box(cx + 1.05f, 1.1f, cz + 0.55f, 0.18f, 2.2f, 0.18f, (Color){82, 96, 102, 255});
    draw_box(cx + 1.05f, 1.8f, cz + 0.55f, 0.42f, 0.28f, 0.12f, (Color){55, 105, 115, 255});
}

static void draw_door(int i) {
    if (i != 0 || doors[i].w <= 0.01f) return;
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

static void draw_switch(int i) {
    if (!switch_visible[i]) return;
    float x = switch_pos_x[i], y = switch_pos_y[i], z = switch_pos_z[i];
    int side = (switch_rot[i] / 90) % 2;
    float pw = side ? 0.95f : 0.95f, ph = 1.10f;
    Color plate = {135, 145, 148, 255};
    Color lever = switch_state[i] ? (Color){245, 205, 90, 255} : (Color){90, 95, 96, 255};
    draw_box(x, y, z, pw, ph, 0.22f, (Color){28, 34, 38, 255});
    draw_box(x, y, z + 0.12f, 0.78f, 0.92f, 0.12f, plate);
    draw_box(x, y, z + 0.22f, 0.48f, 0.62f, 0.10f, (Color){42, 50, 54, 255});
    draw_box(x, switch_state[i] ? y + 0.12f : y - 0.10f, z + 0.30f, 0.18f, 0.30f, 0.12f, lever);
    draw_box(x, y + 0.58f, z + 0.18f, 0.70f, 0.16f, 0.10f, (Color){20, 24, 28, 255});
    draw_box(x, y + 0.58f, z + 0.24f, 0.52f, 0.08f, 0.02f,
             switch_state[i] ? (Color){120, 235, 130, 255} : (Color){205, 80, 60, 255});
    DrawSphere((Vector3){x, y + 0.58f, z + 0.30f}, 0.10f,
               switch_state[i] ? (Color){255, 220, 110, 255} : (Color){80, 88, 92, 255});
}

static void draw_light(int i) {
    if (!light_visible[i]) return;
    float x = light_pos_x[i], y = light_pos_y[i], z = light_pos_z[i];
    int on = light_state[i] != 0;
    Color fixture = on ? (Color){255, 226, 150, 255} : (Color){50, 55, 58, 255};
    Color glow = on ? (Color){255, 218, 125, 255} : (Color){30, 34, 37, 255};
    draw_box(x, y + 0.18f, z, 2.6f, 0.12f, 0.5f, (Color){48, 54, 58, 255});
    draw_box(x, y + 0.08f, z, 2.2f, 0.08f, 0.34f, fixture);
    DrawSphere((Vector3){x, y - 0.12f, z}, on ? 0.55f : 0.28f, glow);
}

static void draw_scene(Camera3D camera) {
    BeginMode3D(camera);
    draw_room();
    for (int i = 0; i < bed_count; i++) draw_bed(i);
    for (int i = 0; i < door_count; i++) draw_door(i);
    for (int i = 0; i < switch_count; i++) draw_switch(i);
    for (int i = 0; i < light_count; i++) draw_light(i);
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

static int tick_current(void) {
    return run_block(door_count == 1 ? tick_block1 : tick_block7, "component tick");
}

static int scene_test(const char *path) {
    SceneConfig cfg;
    if (scene_parse(path, &cfg) != 0) {
        printf("SCENE %s FAILED: parse/validation\n", path);
        return 1;
    }
    scene_cfg = cfg;
    load_session_with_config(&cfg);
    if (glon_reset() != 0) return 2;
    int fails = 0;
    printf("SCENE %s room=%.1fx%.1fx%.1f doors=%d switches=%d lights=%d\n",
           cfg.id, cfg.room_w, cfg.room_d, cfg.room_h, cfg.door_count,
           cfg.switch_count, cfg.light_count);
    if (door_count != cfg.door_count || switch_count != cfg.switch_count ||
        light_count != cfg.light_count) { printf("FAIL counts\n"); fails++; }

    /* Closed door blocks at the data-driven portal. */
    if (!door_leaf_collision(door0.x, door0.z + 0.4f)) {
        printf("FAIL closed door collision\n"); fails++;
    } else printf("PASS closed door collision\n");

    /* Switch 0 controls only its configured light. */
    if (switch_visible[0]) {
        player.pos = (Vector3){switch_pos_x[0], 1.7f, switch_pos_z[0] + 1.5f};
        if (use_switch() != 0 || tick_current() != 0 || get_door_status() != 0) return 2;
        if (switch_state[0] != 1 || light_state[0] != 1) {
            printf("FAIL switch0/light0\n"); fails++;
        } else printf("PASS switch0 controls linked light0\n");
        if (switch_count > 1 && light_count > 1) {
            if (switch_state[1] != 0 || light_state[1] != 0) {
                printf("FAIL switch0 affected light1\n"); fails++;
            } else printf("PASS switch0 leaves unrelated light1 off\n");
        }
    }

    /* Switch 1 controls only light 1 in the control room. */
    if (switch_count > 1) {
        if (glon_reset() != 0) return 2;
        player.pos = (Vector3){switch_pos_x[1], 1.7f, switch_pos_z[1] + 1.5f};
        if (use_switch() != 0 || tick_current() != 0 || get_door_status() != 0) return 2;
        if (switch_state[1] != 1 || light_state[1] != 1 || light_state[0] != 0) {
            printf("FAIL switch1/light1 composition\n"); fails++;
        } else printf("PASS switch1 controls linked light1 only\n");
    }

    /* Door opens from native proximity after reset. */
    if (glon_reset() != 0) return 2;
    player.pos = (Vector3){door0.x, 1.7f, door0.z + 1.5f};
    for (int i = 0; i < 40; i++) if (glon_update() != 0) return 2;
    if (door_open[0] != OPEN_MAX) { printf("FAIL door open\n"); fails++; }
    else printf("PASS door opens from proximity\n");

    /* Save and reload this scene into a fresh session. */
    char savepath[256];
    snprintf(savepath, sizeof savepath, "/tmp/gcs2-%s-saved.gcs", cfg.id);
    if (scene_save(savepath, &cfg) != 0 || reload_from_config(savepath) != 0) {
        printf("FAIL scene save/reload\n"); fails++;
    } else {
        if (glon_reset() != 0) return 2;
        if (switch_state[0] != 0 || light_state[0] != 0 || door_open[0] != 0) {
            printf("FAIL reload initial state\n"); fails++;
        } else {
            player.pos = (Vector3){switch_pos_x[0], 1.7f, switch_pos_z[0] + 1.5f};
            if (use_switch() != 0 || tick_current() != 0 || get_door_status() != 0) return 2;
            if (switch_state[0] != 1 || light_state[0] != 1) {
                printf("FAIL reload composition\n"); fails++;
            } else printf("PASS save/reload scene\n");
        }
    }

    /* Repeated updates must not grow loader or halt. */
    long loader0 = (long)M[GC_LOADER_HP];
    for (int i = 0; i < 1000; i++) {
        player.pos = (Vector3){door0.x, 1.7f, (i & 1) ? door0.z + 1.5f : room_d * 0.25f};
        if (glon_update() != 0) return 2;
    }
    long loader1 = (long)M[GC_LOADER_HP];
    printf("SCENE loader=%ld->%ld\n", loader0, loader1);
    if (loader0 != loader1) { printf("FAIL loader growth\n"); fails++; }
    else printf("PASS scene loader stable\n");

    printf("SCENE %s %s\n", cfg.id, fails ? "FAILED" : "PASSED");
    return fails ? 1 : 0;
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
    player.pos = (Vector3){switch_pos_x[0], 1.7f, switch_pos_z[0] + 1.7f};
    if (!player_near_switch(0)) { printf("FAIL switch native distance\n"); fails++; }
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

static void shot_frame(const char *name, const char *title) {
    BeginDrawing();
    ClearBackground((Color){12, 16, 20, 255});
    Camera3D c = camera_from_player(1280.0f / 720.0f);
    draw_scene(c);
    DrawText(title, 28, 28, 24, (Color){220, 230, 235, 255});
    EndDrawing();
    TakeScreenshot(name);
}

static int write_shots(const char *dir) {
    load_session();
    if (glon_reset() != 0) return 2;
    if (chdir(dir) != 0) { fprintf(stderr, "glon-gcs2: cannot chdir %s\n", dir); return 2; }
    SetConfigFlags(FLAG_MSAA_4X_HINT | FLAG_WINDOW_RESIZABLE);
    InitWindow(1280, 720, "Glon GCS-2 scene assembly");
    SetTargetFPS(60);
    DisableCursor();

    char title[256];
    snprintf(title, sizeof title, "%s - components initial", scene_cfg.id);
    shot_frame("00-initial.png", title);

    if (switch_count > 0 && switch_visible[0]) {
        player.pos = (Vector3){switch_pos_x[0], 1.7f, switch_pos_z[0] + 1.5f};
        if (use_switch() != 0) return 2;
        if (glon_update() != 0) return 2;
        player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
        player.yaw = (float)spawn_yaw; player.pitch = -4.0f;
        snprintf(title, sizeof title, "%s - switch 0 / linked light ON", scene_cfg.id);
        shot_frame("01-switch0.png", title);
    }
    if (switch_count > 1 && switch_visible[1]) {
        if (glon_reset() != 0) return 2;
        player.pos = (Vector3){switch_pos_x[1], 1.7f, switch_pos_z[1] + 1.5f};
        if (use_switch() != 0) return 2;
        if (glon_update() != 0) return 2;
        player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
        player.yaw = (float)spawn_yaw; player.pitch = -4.0f;
        snprintf(title, sizeof title, "%s - switch 1 / linked light ON", scene_cfg.id);
        shot_frame("02-switch1.png", title);
    }

    if (glon_reset() != 0) return 2;
    player.pos = (Vector3){door0.x, 1.7f, door0.z + 1.5f};
    for (int i = 0; i < 40; i++) if (glon_update() != 0) break;
    player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
    player.yaw = (float)spawn_yaw; player.pitch = -4.0f;
    snprintf(title, sizeof title, "%s - door open, lights off", scene_cfg.id);
    shot_frame("03-door-open.png", title);

    if (scene_save("scene-saved.gcs", &scene_cfg) != 0) return 2;
    if (reload_from_config("scene-saved.gcs") != 0 || glon_reset() != 0) return 2;
    player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
    player.yaw = (float)spawn_yaw; player.pitch = -4.0f;
    snprintf(title, sizeof title, "%s - reloaded configuration", scene_cfg.id);
    shot_frame("04-reloaded.png", title);

    CloseWindow();
    printf("shots written to %s for %s\n", dir, scene_cfg.id);
    return 0;
}

static int bench_mode(int frames, int n_doors) {
    int64_t load0 = now_ns();
    load_session();
    int64_t load1 = now_ns();
    door_count = n_doors;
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
    printf("BENCH draw_avg=%.3f ms scene_load=%.3f ms config_bytes=%zu\n",
           n ? total_draw_ms / n : 0,
           (double)(load1 - load0) / 1e6, sizeof(SceneConfig));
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
        if (player_near_switch(0))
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
    if (argc > 2 && strcmp(argv[1], "--scene-test") == 0) return scene_test(argv[2]);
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

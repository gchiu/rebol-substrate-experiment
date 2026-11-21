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
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOGDI
#endif
#include "raylib.h"
#include "rlgl.h"
#include "raymath.h"
#include "oktg_adapter.h"
#ifdef _WIN32
#ifndef APIENTRY
#define APIENTRY __stdcall
#endif
#ifndef WINGDIAPI
#define WINGDIAPI __declspec(dllimport)
#endif
#endif
#include <GL/gl.h>

#include <ctype.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#include <direct.h>
#define chdir _chdir
#ifdef DrawText
#undef DrawText
#endif
#ifdef DrawTextA
#undef DrawTextA
#endif
#else
#include <unistd.h>
#endif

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
#define MAX_MATERIALS 32
#define MAX_GRAPHS 4
#define MAX_IMAGE_TEXTURES 32
#define MAX_PALETTES 8
#define MAX_NODES 16
#define MAT_TEX_SIZE 256
#define MAT_CACHE_MAX 8

typedef struct {
    int type, id, init;
    char host[32];
    float x, y, z;
    int rot;
    float width;
    int placed;
    int room;
} SceneComponent;

typedef struct {
    int switch_id, light_id;
} SceneLink;

typedef struct {
    float x, z, rot;
    int room;
} SceneProp;

typedef enum { MAT_BRUSHED = 0, MAT_FLOOR = 1, MAT_PANEL = 2, MAT_GRAPH = 3, MAT_OKTG = 4, MAT_IMAGE = 5 } MatType;

typedef enum {
    GOP_SOLID = 0, GOP_NOISE, GOP_GRADIENT, GOP_GLYPH,
    GOP_TRANSFORM, GOP_TILE, GOP_BLEND, GOP_COLOURISE, GOP_EMBOSS
} GraphOp;

typedef struct {
    int id, op;
    int input, a, b;
    int ch;
    float sx, sy, rotation, tx, ty;
    int nx, ny;
    unsigned char colour[4], low[3], high[3];
    float amount, strength;
    int seed, frequency, mode, dir;
} GraphNode;

typedef struct {
    int id, size, nnode, output;
    GraphNode node[MAX_NODES];
} TextureGraph;

typedef struct {
    int id, type, seed;
    unsigned char base[3], indicator[3];
    int grain;              /* 0 horizontal, 1 vertical */
    int frequency, scratches;
    float strength;
    float plate, seam, wear;
    float grid, density, glow;
    int graph_id;
    float repeat, repeat_x, repeat_y;
    unsigned char tint[3];
    float emissive;
    float uv_offset_x, uv_offset_y;
    char oktg_graph[OKTG_NAME_MAX];
    char oktg_normal[OKTG_NAME_MAX];
    char image_path[512];
} MaterialDef;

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
    MaterialDef material[MAX_MATERIALS];
    int nmaterial;
    TextureGraph graph[MAX_GRAPHS];
    int ngraph;
    int active_graph;
    OktgGraph oktg[OKTG_MAX_GRAPHS];
    int noktg;
    int active_oktg;
    int surf_wall, surf_floor, surf_ceiling, surf_door, surf_bed, surf_panel;
    int surf_trim, surf_vent;
    int surf_set;
    int pal_present[MAX_PALETTES];
    int pal_wall[MAX_PALETTES], pal_panel[MAX_PALETTES], pal_ceiling[MAX_PALETTES];
    int pal_floor[MAX_PALETTES], pal_door[MAX_PALETTES], pal_trim[MAX_PALETTES];
    int pal_vent[MAX_PALETTES], pal_bed[MAX_PALETTES];
    int pal_machinery[MAX_PALETTES], pal_rack[MAX_PALETTES], pal_control[MAX_PALETTES];
    int pal_container[MAX_PALETTES], pal_hazard[MAX_PALETTES];
    int pal_screen[MAX_PALETTES], pal_light[MAX_PALETTES], pal_indicator[MAX_PALETTES];
    int pal_industrial[MAX_PALETTES];
} SceneConfig;

typedef struct {
    Vector3 pos;
    float yaw, pitch;
} Player;

typedef struct {
    float x, z, w;
} DoorSpec;

static SceneConfig scene_cfg;

#define MAX_ROOMS 4
#define MAX_CONNECTIONS 6
typedef struct { int id; float x, z, w, d, h; } MultiRoom;
typedef struct { int a, b, wa, wb, door; float width; int axis; float x, z, lo, hi; } MultiConn;
typedef struct {
    char id[64];
    int nrooms, nconn;
    MultiRoom room[MAX_ROOMS];
    MultiConn conn[MAX_CONNECTIONS];
    SceneConfig base;
    int spawn_room;
    float spawn_x, spawn_y, spawn_z;
    int spawn_yaw;
} MultiScene;
static MultiScene multi_cfg;
static int multi_mode;

/* ---- GCS-9/GCS-10 procedural world, GCS-11 surfaces -------------------- */
typedef struct {
    int id;
    float x, z, w, d, h;
    int palette;
} WorldRoom;

typedef struct {
    int id, a, b, wa, wb;
    float width;
    int kind;
    int axis;
    float x, z, lo, hi;
} WorldConn;

typedef struct {
    int id, type, room;
    float x, y, z;
    int rot;
    float width;
    int init;
} WorldComp;

typedef struct {
    int id, type, room;
    float x, y, z;
    int rot;
    float scale;
    int material;
    int flags;
} WorldObject;

typedef struct {
    int nrooms, nconn, ncomp, nobj;
    WorldRoom *rooms;
    WorldConn *conns;
    WorldComp *comps;
    WorldObject *objects;
    int spawn_room;
    float spawn_x, spawn_y, spawn_z;
    int spawn_yaw;
} World;

static World world;
static int world_mode;
static int gva_mode;
static cell gva_tick_block, gva_status_block, gva_reset_block;
#define GVA_STATUS_COUNT 60
enum {
    GVA_S_HEALTH = 0, GVA_S_AMMO, GVA_S_HAS_WEAPON, GVA_S_PICKUP,
    GVA_S_ALIEN_HEALTH, GVA_S_ALIEN_STATE, GVA_S_RESULT, GVA_S_SWITCH,
    GVA_S_DOOR_OPEN, GVA_S_DOOR_TARGET, GVA_S_ATTACK_EVENT, GVA_S_HIT_EVENT,
    GVA_S_FIRE_EVENT, GVA_S_MOVE_MODE, GVA_S_OBJECTIVE,
    GVA_S_AWARENESS, GVA_S_REASON, GVA_S_SCANNER_DETECTED,
    GVA_S_DETECT_RANGE, GVA_S_DETECT_FOV, GVA_S_HEAR_RANGE, GVA_S_SCANNER_RANGE,
    GVA_S_ACTOR_BASE = 22, GVA_S_ACTOR_STRIDE = 4,
    GVA_S_C0_STATE = 42, GVA_S_C0_HEALTH, GVA_S_C1_STATE, GVA_S_C1_HEALTH,
    GVA_S_C0_TIMER = 46, GVA_S_C1_TIMER, GVA_S_MUSIC = 48,
    GVA_S_ITEM0_TAKEN = 49, GVA_S_ITEM1_TAKEN, GVA_S_ITEM2_TAKEN,
    GVA_S_HEALTH_PACKS = 52, GVA_S_AMMO_PACKS, GVA_S_MED_USES,
    GVA_S_MAX_HEALTH = 55, GVA_S_AMMO_CAP, GVA_S_HEALTH_PACK_AMOUNT,
    GVA_S_AMMO_PICKUP_AMOUNT, GVA_S_MED_AMOUNT
};
#define GVA_S_A_H(i) (GVA_S_ACTOR_BASE + (i) * GVA_S_ACTOR_STRIDE)
#define GVA_S_A_S(i) (GVA_S_A_H(i) + 1)
#define GVA_S_A_W(i) (GVA_S_A_H(i) + 2)
#define GVA_S_A_ACTIVE(i) (GVA_S_A_H(i) + 3)
static int gva_status[GVA_STATUS_COUNT];
typedef struct {
    Vector3 pos;
    float heading;
    Vector3 last_known;
    int have_last_known;
    Vector3 patrol[4];
    int patrol_i;
} GvaActor;
#define GVA_ACTOR_COUNT 5
static GvaActor gva_actors[GVA_ACTOR_COUNT];
#define gva_alien gva_actors[0].pos
#define gva_alien_heading gva_actors[0].heading
static Vector3 gva_spawn_alien = {-1.0f, 0.0f, -1.0f};
static Vector3 gva_spawn_scuttler[4] = {
    {12.5f, 0.0f, -14.5f}, {15.5f, 0.0f, -15.5f},
    {12.0f, 0.0f, -16.8f}, {16.0f, 0.0f, -14.2f}
};
static Vector3 gva_spawn_cocoon[2] = {{11.8f, 0.0f, -16.3f}, {16.2f, 0.0f, -13.7f}};
enum { GK_ITEM_HEALTH = 0, GK_ITEM_AMMO = 1, GK_ITEM_MED = 2, GK_ITEM_COUNT = 3 };
typedef struct { Vector3 pos; int kind; float radius; } GkItemSpec;
static GkItemSpec gk_items[GK_ITEM_COUNT] = {
    {{-4.0f, 0.0f, -4.0f}, GK_ITEM_HEALTH, 1.8f},
    {{2.0f, 0.0f, -12.0f}, GK_ITEM_AMMO, 1.8f},
    {{12.0f, 0.0f, -13.0f}, GK_ITEM_MED, 2.0f}
};
static Vector3 gva_patrol_pts[4];
static int gva_patrol_i;
static Vector3 gva_weapon_pickup = {0};
static int gva_has_weapon, gva_pickup_visible = 1;
static int gva_prev_ammo = -1, gva_prev_player_health = -1;
static int gva_prev_alien_health = -1, gva_prev_alien_state = -1;
static int gva_prev_result = -1;
static Texture2D gva_alien_tex[7];
static Texture2D gva_alien_mirror[2];
enum { GVA_SCUT_FRONT_N = 8, GVA_SCUT_THREEQ_N = 8, GVA_SCUT_SIDE_N = 8,
       GVA_SCUT_REAR_N = 8, GVA_SCUT_ATTACK_N = 6, GVA_SCUT_HIT_N = 4,
       GVA_SCUT_DYING_N = 6 };
static Texture2D gva_scut_front[GVA_SCUT_FRONT_N], gva_scut_threeq[GVA_SCUT_THREEQ_N];
static Texture2D gva_scut_side[GVA_SCUT_SIDE_N], gva_scut_rear[GVA_SCUT_REAR_N];
static Texture2D gva_scut_attack[GVA_SCUT_ATTACK_N], gva_scut_hit[GVA_SCUT_HIT_N];
static Texture2D gva_scut_dying[GVA_SCUT_DYING_N], gva_scut_dead;
static Texture2D gva_scut_threeq_mirror[GVA_SCUT_THREEQ_N], gva_scut_side_mirror[GVA_SCUT_SIDE_N];
static Texture2D gva_cocoon_dormant, gva_cocoon_pulse[4], gva_cocoon_hatch[8];
static Texture2D gva_cocoon_hatched, gva_cocoon_destroyed, gva_cocoon_collapse[3], gva_cocoon_alert;
static Music gva_music;
static int gva_music_ready, gva_music_playing;
static float gva_music_volume = 1.80f;
static char gva_music_path[4096];
static int gva_music_diag_once;
static float gva_cocoon_flash[2];
static int gva_last_hit_target = -1;
static int gva_last_hit_damage;
static int gva_music_user_off;
static int gva_audio_trace;
static Texture2D gva_weapon_tex;
static Font gva_credits_font;
static int gva_credits_font_ready;
static float gva_credits_scroll;
static int gva_assets_ready;
static float gva_flash_timer;
static float gva_hitmarker_timer;
enum GvaAction {
    GK_ACT_FORWARD, GK_ACT_BACK, GK_ACT_LEFT, GK_ACT_RIGHT,
    GK_ACT_TURN_LEFT, GK_ACT_TURN_RIGHT, GK_ACT_LOOK_UP, GK_ACT_LOOK_DOWN,
    GK_ACT_PRIMARY_FIRE, GK_ACT_ALT_FIRE, GK_ACT_INTERACT,
    GK_ACT_RESTART, GK_ACT_CREDITS, GK_ACT_MUSIC, GK_ACT_DIAG, GK_ACT_EXIT,
    GK_ACT_COUNT
};
typedef struct { int key; int mouse; } GkBinding;
/* One configurable table: gameplay code asks for actions, never keys. */
static const GkBinding gk_bindings[GK_ACT_COUNT] = {
    [GK_ACT_FORWARD]      = {KEY_W, -1},
    [GK_ACT_BACK]         = {KEY_S, -1},
    [GK_ACT_LEFT]         = {KEY_A, -1},
    [GK_ACT_RIGHT]        = {KEY_D, -1},
    [GK_ACT_TURN_LEFT]    = {KEY_LEFT, -1},
    [GK_ACT_TURN_RIGHT]   = {KEY_RIGHT, -1},
    [GK_ACT_LOOK_UP]      = {KEY_UP, -1},
    [GK_ACT_LOOK_DOWN]    = {KEY_DOWN, -1},
    [GK_ACT_PRIMARY_FIRE] = {KEY_SPACE, -1},
    [GK_ACT_ALT_FIRE]     = {-1, MOUSE_BUTTON_LEFT},
    [GK_ACT_INTERACT]     = {KEY_E, -1},
    [GK_ACT_RESTART]      = {KEY_R, -1},
    [GK_ACT_CREDITS]      = {KEY_C, -1},
    [GK_ACT_MUSIC]        = {KEY_M, -1},
    [GK_ACT_DIAG]         = {KEY_F3, -1},
    [GK_ACT_EXIT]         = {KEY_ESCAPE, -1}
};
static float gk_turn_speed_deg_s = 110.0f;
static float gk_look_speed_deg_s = 80.0f;
static void gk_load_settings(void) {
    const char *v = getenv("GVA_TURN_SPEED");
    if (v && atof(v) > 1.0) gk_turn_speed_deg_s = (float)atof(v);
    v = getenv("GVA_LOOK_SPEED");
    if (v && atof(v) > 1.0) gk_look_speed_deg_s = (float)atof(v);
}
static int gk_action_down(int action) {
    if (action < 0 || action >= GK_ACT_COUNT) return 0;
    const GkBinding *b = &gk_bindings[action];
    return (b->key >= 0 && IsKeyDown(b->key)) || (b->mouse >= 0 && IsMouseButtonDown(b->mouse));
}
static int gk_action_pressed(int action) {
    if (action < 0 || action >= GK_ACT_COUNT) return 0;
    const GkBinding *b = &gk_bindings[action];
    return (b->key >= 0 && IsKeyPressed(b->key)) || (b->mouse >= 0 && IsMouseButtonPressed(b->mouse));
}

static int gva_credits_on;
static const char *const gva_credits[] = {
    "CONCEPT AND DIRECTION GRAHAM CHIU",
    "EXECUTION LANGUAGE GLON",
    "AI-ASSISTED DEVELOPMENT DEEPSEEK / OPENCODE",
    "ADDITIONAL ENGINEERING CHATGPT",
    "GRAPHICS SUPPLIED ART / PYTHON PILLOW",
    "AUDIO FREESOUND CONTRIBUTORS",
    "TOMMASO MOTTERAN / KENT / MASTERSOUND",
    "HERETIC4522 / F.M.AUDIO / RICKPLAYER / SDL2",
    "",
    "MUSIC",
    "ALIEN SPACESHIP INTERIOR AMBIENCE 04 SCI-FI ENGINE HUM & ELECTRONICS",
    "TOMMASO MOTTERAN - FREESOUND 873687",
    "CC BY 4.0 - FREESOUND.ORG/PEOPLE/TOMMASOMOTTERAN/SOUNDS/873687/",
    "",
    "ASSET ATTRIBUTIONS",
    "QUOD TEXTURES - DAVID ST-LOUIS (DAIVUK), CC0 1.0",
    "SCUTTLER / COCOON SOURCE ART SUPPLIED TO THE AVP PROJECT",
    "RAYLIB - ZLIB; OPENKTG - SEE PACKAGED LICENCES"
};
#define GVA_CREDIT_COUNT ((int)(sizeof gva_credits / sizeof gva_credits[0]))
#define GVA_WEAPON_NATIVE_W 768.0f
#define GVA_WEAPON_NATIVE_H 406.0f
#define GVA_MUZZLE_PX 188.0f
#define GVA_MUZZLE_PY 96.0f
#define GVA_MUZZLE_U (GVA_MUZZLE_PX / GVA_WEAPON_NATIVE_W)
#define GVA_MUZZLE_V (GVA_MUZZLE_PY / GVA_WEAPON_NATIVE_H)
typedef struct {
    int valid, sphere_hit, los, range_ok, blocked_reason;
    float distance, intersect_distance, blocked_t;
    Vector3 ray_pos, ray_dir, intersect, blocked_point;
    int damage;
    const char *result;
} GvaShotInfo;
static GvaShotInfo gva_shot = {.result = "NONE"};
static int gva_shot_target = -1; /* 0..4 actor, 10..11 cocoon, -1 miss */
static int gva_diag_on;
static Sound gva_snd_rifle, gva_snd_impact, gva_snd_shriek, gva_snd_thud;
static Sound gva_snd_door_open, gva_snd_door_close;
static int gva_audio_ready;
#define GVA_MAX_INTERACT 8
enum { GVA_INTERACT_PICKUP = 1, GVA_INTERACT_DOOR = 2, GVA_INTERACT_ITEM = 3 };
typedef struct {
    int type, id, axis, face;
    Vector3 pos;
    float radius;
} GvaInteraction;
static GvaInteraction gva_interactions[GVA_MAX_INTERACT];
static int gva_ninteractions;
static int gva_door_conn = -1;
static int world_glon_ready;
static SceneConfig world_mat_cfg;
static double world_build_ms, world_ingest_ms, world_geom_ms, world_material_ms, world_total_ms;
static double world_object_build_ms, world_object_ingest_ms;
static size_t world_host_bytes;
static int world_stat_boxes, world_stat_triangles;
static int world_stat_object_parts, world_stat_objects;
static int world_new_surfaces; /* GCS-11 palette has trim/vent materials */
static int world_objects_enabled = 1;
static char world_route[256]; /* room IDs along the BFS path */
static int world_route_len;

typedef struct {
    int used;
    MaterialDef def;
    Image image;
    Texture2D texture;
    int uploaded;
    uint32_t hash;
    int cpu_bytes;
} MaterialCache;

typedef struct {
    int used;
    TextureGraph def;
    Image image;
    Texture2D texture;
    int uploaded;
    uint32_t hash;
    int cpu_bytes;
} GraphCache;

typedef struct {
    int used;
    OktgGraph def;
    Image image;
    Texture2D texture;
    int uploaded;
    uint32_t hash;
    int cpu_bytes;
    int peak_bytes;
    int scratch_bytes;
} OktgCache;

static GraphCache graph_cache[MAT_CACHE_MAX];
static int graph_cache_n;
static int graph_slot[MAX_GRAPHS];
static int graph_hits, graph_misses;
static double last_graph_prepare_ms, last_graph_gen_ms;

static MaterialCache mat_cache[MAT_CACHE_MAX];
static int mat_cache_n;
static int mat_slot[MAX_MATERIALS];
static int mat_graph_slot[MAX_MATERIALS];
static int mat_oktg_slot[MAX_MATERIALS];
static int mat_oktg_normal_slot[MAX_MATERIALS];
static OktgCache oktg_cache[OKTG_MAX_GRAPHS * 2];
static int oktg_cache_n;
static int oktg_hits, oktg_misses;
static int oktg_graph_slot[OKTG_MAX_GRAPHS];
static double last_oktg_prepare_ms, last_oktg_gen_ms;
static int oktg_peak_bytes, oktg_scratch_bytes;
typedef struct {
    int used;
    char path[512];
    Image image;
    Texture2D texture;
    int uploaded;
    int cpu_bytes;
} ImageCache;
static ImageCache image_cache[MAX_IMAGE_TEXTURES];
static int image_cache_n;
static int mat_image_slot[MAX_MATERIALS];
static int mat_hits, mat_misses;
static double last_material_prepare_ms, last_material_gen_ms;
static int active_surf_wall = -1, active_surf_floor = -1, active_surf_ceiling = -1;
static int active_surf_door = -1, active_surf_bed = -1, active_surf_panel = -1;
static int active_surf_trim = -1, active_surf_vent = -1;
static float active_rep_wall = 4, active_rep_floor = 4, active_rep_ceiling = 4;
static float active_rep_door = 4, active_rep_bed = 4, active_rep_panel = 4;
static float active_rep_trim = 4, active_rep_vent = 4;
static int active_surf_machinery = -1, active_surf_rack = -1, active_surf_control = -1;
static int active_surf_container = -1, active_surf_hazard = -1;
static int active_surf_screen = -1, active_surf_light = -1, active_surf_indicator = -1;
static float active_rep_machinery = 4, active_rep_rack = 4, active_rep_control = 4;
static float active_rep_container = 4, active_rep_hazard = 4;
static float active_rep_screen = 4, active_rep_light = 4, active_rep_indicator = 4;
static Color active_floor_tint = {255, 255, 255, 255};
static float mat_repeat[MAX_MATERIALS], mat_repeat_x[MAX_MATERIALS], mat_repeat_y[MAX_MATERIALS];
static unsigned char mat_tint[MAX_MATERIALS][3];
static float mat_emissive[MAX_MATERIALS];
static float mat_uv_offset_x[MAX_MATERIALS], mat_uv_offset_y[MAX_MATERIALS];
static Mesh mat_unit_cube;
static int mat_unit_cube_ready;

static int door_axis[DOOR_COUNT];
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
#ifdef _WIN32
    struct timespec ts;
    timespec_get(&ts, TIME_UTC);
    return (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec;
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec;
#endif
}

static void fail(const char *msg) {
    fprintf(stderr, "glon-raylib: %s\n", msg);
    exit(2);
}

static void oktg_error(const char *where, const char *msg) {
    fprintf(stderr, "openktg: %s: %s\n", where, msg ? msg : "unknown error");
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

static int parse_rgb(const char *s, unsigned char out[3]) {
    int r, g, b;
    if (sscanf(s, "%d,%d,%d", &r, &g, &b) != 3) return -1;
    if (r < 0 || r > 255 || g < 0 || g > 255 || b < 0 || b > 255) return -1;
    out[0] = (unsigned char)r; out[1] = (unsigned char)g; out[2] = (unsigned char)b;
    return 0;
}

static int parse_key_int(const char *line, const char *key, int *out) {
    const char *p = strstr(line, key);
    if (!p) return -1;
    p += strlen(key);
    char *end;
    long v = strtol(p, &end, 10);
    if (end == p) return -1;
    *out = (int)v;
    return 0;
}

static int parse_key_float(const char *line, const char *key, float *out) {
    const char *p = strstr(line, key);
    if (!p) return -1;
    p += strlen(key);
    char *end;
    double v = strtod(p, &end);
    if (end == p) return -1;
    *out = (float)v;
    return 0;
}

static int parse_key_rgb(const char *line, const char *key, unsigned char out[3]) {
    const char *p = strstr(line, key);
    if (!p) return -1;
    return parse_rgb(p + strlen(key), out);
}

/* Built-in 8x8 glyph subset. Original project data, no external font dependency. */
static const unsigned char glyph_g[8] = {
    0x3c, 0x42, 0x40, 0x5e, 0x42, 0x42, 0x3e, 0x02
};
static const unsigned char glyph_R[8] = {
    0x7c, 0x42, 0x42, 0x7c, 0x48, 0x44, 0x42, 0x42
};

static const unsigned char *glyph_rows(int ch) {
    if (ch == 'g') return glyph_g;
    if (ch == 'R') return glyph_R;
    return NULL;
}


static int parse_key_token(const char *line, const char *key, char *out, size_t cap) {
    const char *p = strstr(line, key);
    if (!p) return -1;
    p += strlen(key);
    size_t n = 0;
    while (*p && !isspace((unsigned char)*p) && n + 1 < cap) out[n++] = *p++;
    out[n] = 0;
    return n ? 0 : -1;
}

static int valid_graph_name(const char *name) {
    if (!name || !name[0] || strlen(name) >= OKTG_NAME_MAX) return 0;
    for (const char *p = name; *p; p++)
        if (!isalnum((unsigned char)*p) && *p != '_' && *p != '-') return 0;
    return 1;
}

static OktgGraph *oktg_find(SceneConfig *cfg, const char *name) {
    for (int i = 0; i < cfg->noktg; i++)
        if (!strcmp(cfg->oktg[i].name, name)) return &cfg->oktg[i];
    return NULL;
}

static int oktg_graph_line(SceneConfig *cfg, const char *line) {
    char name[OKTG_NAME_MAX];
    int size;
    if (sscanf(line, "openktg %63s size=%d", name, &size) != 2 ||
        !valid_graph_name(name) || size < 32 || size > OKTG_TEX_SIZE ||
        (size & (size - 1)) != 0 ||
        cfg->noktg >= OKTG_MAX_GRAPHS || oktg_find(cfg, name)) return -1;
    OktgGraph *g = &cfg->oktg[cfg->noktg++];
    memset(g, 0, sizeof *g);
    strncpy(g->name, name, OKTG_NAME_MAX - 1);
    g->size = size; g->output = -1;
    cfg->active_oktg = cfg->noktg - 1;
    return 0;
}

static int oktg_node_line(SceneConfig *cfg, const char *line) {
    int id;
    if (sscanf(line, "oktg_node %d", &id) != 1 || cfg->active_oktg < 0 ||
        cfg->active_oktg >= cfg->noktg) return -1;
    OktgGraph *g = &cfg->oktg[cfg->active_oktg];
    if (id != g->nnode || g->nnode >= OKTG_MAX_NODES) return -1;
    OktgNode d;
    memset(&d, 0, sizeof d);
    d.id = id; d.op = -1; d.input = d.a = d.b = -1;
    d.ch = 'g'; d.seed = 0; d.freq_x = 4; d.freq_y = 4; d.octaves = 4;
    d.fadeoff = 0.5f; d.mode = OKTG_NOISE_BANDLIMIT | OKTG_NOISE_NORMALIZE;
    d.nx = 1; d.ny = 1; d.order = 1; d.count = 32;
    d.sx = 1; d.sy = 1; d.rotation = 0; d.tx = 0; d.ty = 0;
    d.amount = 1; d.strength = 1; d.size_x = 0.01f; d.size_y = 0.01f;
    d.px = 0.1f; d.py = 0.2f; d.pz = 0.4f;
    d.dx = -1; d.dy = 0.3f; d.dz = -1.5f;
    d.colour[0] = d.colour[1] = d.colour[2] = d.colour[3] = 255;
    d.low[0] = d.low[1] = d.low[2] = 0;
    d.high[0] = d.high[1] = d.high[2] = 255;
    const char *op = strstr(line, "op=");
    if (!op) return -1;
    if (!strncmp(op + 3, "flat", 4)) d.op = OKTG_FLAT;
    else if (!strncmp(op + 3, "gradient", 8)) d.op = OKTG_GRADIENT;
    else if (!strncmp(op + 3, "noise", 5)) d.op = OKTG_NOISE;
    else if (!strncmp(op + 3, "cells", 5)) d.op = OKTG_CELLS;
    else if (!strncmp(op + 3, "glyph", 5)) d.op = OKTG_GLYPH;
    else if (!strncmp(op + 3, "transform", 9)) d.op = OKTG_TRANSFORM;
    else if (!strncmp(op + 3, "tile", 4)) d.op = OKTG_TILE;
    else if (!strncmp(op + 3, "blend", 5)) d.op = OKTG_BLEND;
    else if (!strncmp(op + 3, "blur", 4)) d.op = OKTG_BLUR;
    else if (!strncmp(op + 3, "distort", 7)) d.op = OKTG_DISTORT;
    else if (!strncmp(op + 3, "normals", 7)) d.op = OKTG_NORMALS;
    else if (!strncmp(op + 3, "bump", 4)) d.op = OKTG_BUMP;
    else if (!strncmp(op + 3, "colourise", 9) || !strncmp(op + 3, "colorize", 8)) d.op = OKTG_COLOURISE;
    else if (!strncmp(op + 3, "glowrect", 8)) d.op = OKTG_GLOWRECT;
    else return -1;
    if (strstr(line, "input=") && parse_key_int(line, "input=", &d.input) != 0) return -1;
    if (strstr(line, "a=") && parse_key_int(line, "a=", &d.a) != 0) return -1;
    if (strstr(line, "b=") && parse_key_int(line, "b=", &d.b) != 0) return -1;
    if (strstr(line, "seed=") && parse_key_int(line, "seed=", &d.seed) != 0) return -1;
    if (strstr(line, "freq_x=") && parse_key_int(line, "freq_x=", &d.freq_x) != 0) return -1;
    if (strstr(line, "freq_y=") && parse_key_int(line, "freq_y=", &d.freq_y) != 0) return -1;
    if (strstr(line, "octaves=") && parse_key_int(line, "octaves=", &d.octaves) != 0) return -1;
    if (strstr(line, "nx=") && parse_key_int(line, "nx=", &d.nx) != 0) return -1;
    if (strstr(line, "ny=") && parse_key_int(line, "ny=", &d.ny) != 0) return -1;
    if (strstr(line, "order=") && parse_key_int(line, "order=", &d.order) != 0) return -1;
    if (strstr(line, "count=") && parse_key_int(line, "count=", &d.count) != 0) return -1;
    if (strstr(line, "fadeoff=") && parse_key_float(line, "fadeoff=", &d.fadeoff) != 0) return -1;
    if (strstr(line, "sx=") && parse_key_float(line, "sx=", &d.sx) != 0) return -1;
    if (strstr(line, "sy=") && parse_key_float(line, "sy=", &d.sy) != 0) return -1;
    if (strstr(line, "scale=") && parse_key_float(line, "scale=", &d.sx) != 0) return -1;
    if (strstr(line, "rotation=") && parse_key_float(line, "rotation=", &d.rotation) != 0) return -1;
    if (strstr(line, "tx=") && parse_key_float(line, "tx=", &d.tx) != 0) return -1;
    if (strstr(line, "ty=") && parse_key_float(line, "ty=", &d.ty) != 0) return -1;
    if (strstr(line, "amount=") && parse_key_float(line, "amount=", &d.amount) != 0) return -1;
    if (strstr(line, "strength=") && parse_key_float(line, "strength=", &d.strength) != 0) return -1;
    if (strstr(line, "size_x=") && parse_key_float(line, "size_x=", &d.size_x) != 0) return -1;
    if (strstr(line, "size_y=") && parse_key_float(line, "size_y=", &d.size_y) != 0) return -1;
    if (strstr(line, "px=") && parse_key_float(line, "px=", &d.px) != 0) return -1;
    if (strstr(line, "py=") && parse_key_float(line, "py=", &d.py) != 0) return -1;
    if (strstr(line, "pz=") && parse_key_float(line, "pz=", &d.pz) != 0) return -1;
    if (strstr(line, "dx=") && parse_key_float(line, "dx=", &d.dx) != 0) return -1;
    if (strstr(line, "dy=") && parse_key_float(line, "dy=", &d.dy) != 0) return -1;
    if (strstr(line, "dz=") && parse_key_float(line, "dz=", &d.dz) != 0) return -1;
    const char *ch = strstr(line, "char=");
    if (ch) d.ch = ch[5];
    if (strstr(line, "low=") && parse_key_rgb(line, "low=", d.low) != 0) return -1;
    if (strstr(line, "high=") && parse_key_rgb(line, "high=", d.high) != 0) return -1;
    if (strstr(line, "colour=") || strstr(line, "color=")) {
        const char *cp = strstr(line, "colour=");
        if (!cp) cp = strstr(line, "color=");
        const char *eq = strchr(cp, '=');
        int r, g, b, a = 255;
        int n = eq ? sscanf(eq + 1, "%d,%d,%d,%d", &r, &g, &b, &a) : 0;
        if (n < 3 || r < 0 || r > 255 || g < 0 || g > 255 || b < 0 || b > 255 ||
            a < 0 || a > 255) return -1;
        d.colour[0] = (unsigned char)r; d.colour[1] = (unsigned char)g;
        d.colour[2] = (unsigned char)b; d.colour[3] = (unsigned char)a;
    }
    const char *mode = strstr(line, "mode=");
    if (mode) {
        if (d.op == OKTG_BLEND) {
            if (!strncmp(mode + 5, "multiply", 8)) d.mode = OKTG_BLEND_MULTIPLY;
            else if (!strncmp(mode + 5, "add", 3)) d.mode = OKTG_BLEND_ADD;
            else if (!strncmp(mode + 5, "screen", 6)) d.mode = OKTG_BLEND_SCREEN;
            else if (!strncmp(mode + 5, "over", 4)) d.mode = OKTG_BLEND_OVER;
            else return -1;
        } else if (d.op == OKTG_CELLS) {
            if (!strncmp(mode + 5, "inner", 5)) d.mode = OKTG_CELL_INNER;
            else if (!strncmp(mode + 5, "outer", 5)) d.mode = OKTG_CELL_OUTER;
            else return -1;
        } else if (d.op == OKTG_NOISE) {
            d.mode = 0;
            if (strstr(mode, "bandlimit")) d.mode |= OKTG_NOISE_BANDLIMIT;
            if (strstr(mode, "abs")) d.mode |= OKTG_NOISE_ABS;
            if (strstr(mode, "normalize")) d.mode |= OKTG_NOISE_NORMALIZE;
        } else return -1;
    }
    if (d.op == OKTG_GLYPH && (d.ch != 'g' && d.ch != 'R')) return -1;
    g->node[g->nnode++] = d;
    return 0;
}

static int oktg_output_line(SceneConfig *cfg, const char *line) {
    int id;
    if (sscanf(line, "oktg_output node=%d", &id) != 1 || cfg->active_oktg < 0 ||
        cfg->active_oktg >= cfg->noktg) return -1;
    OktgGraph *g = &cfg->oktg[cfg->active_oktg];
    if (g->output >= 0 || id < 0 || id >= g->nnode) return -1;
    g->output = id;
    return 0;
}

static int oktg_validate_graphs(const SceneConfig *cfg) {
    char err[128];
    for (int i = 0; i < cfg->noktg; i++) {
        if (oktg_validate(&cfg->oktg[i], err, sizeof err) != 0) {
            oktg_error(cfg->oktg[i].name, err);
            return -1;
        }
    }
    return 0;
}

static TextureGraph *graph_find(SceneConfig *cfg, int id) {
    for (int i = 0; i < cfg->ngraph; i++) if (cfg->graph[i].id == id) return &cfg->graph[i];
    return NULL;
}

static GraphNode *node_find(TextureGraph *g, int id) {
    for (int i = 0; i < g->nnode; i++) if (g->node[i].id == id) return &g->node[i];
    return NULL;
}

static int graph_texture_line(SceneConfig *cfg, const char *line) {
    int id, size;
    if (sscanf(line, "texture %d size=%d", &id, &size) != 2 ||
        id < 0 || id >= MAX_GRAPHS || cfg->ngraph >= MAX_GRAPHS ||
        size < 64 || size > 256 || graph_find(cfg, id)) return -1;
    TextureGraph *g = &cfg->graph[cfg->ngraph++];
    memset(g, 0, sizeof *g);
    g->id = id; g->size = size; g->output = -1;
    cfg->active_graph = id;
    return 0;
}

static int graph_node_line(SceneConfig *cfg, const char *line) {
    int id;
    if (sscanf(line, "node %d", &id) != 1) return -1;
    TextureGraph *g = graph_find(cfg, cfg->active_graph);
    if (!g || id < 0 || id >= MAX_NODES || g->nnode >= MAX_NODES || node_find(g, id)) return -1;
    GraphNode d;
    memset(&d, 0, sizeof d);
    d.id = id; d.op = -1; d.input = d.a = d.b = -1;
    d.sx = 1; d.sy = 1; d.rotation = 0; d.tx = 0; d.ty = 0;
    d.nx = 1; d.ny = 1; d.amount = 1; d.strength = 0.5f;
    d.mode = 0; d.dir = 0; d.ch = 'g';
    const char *op = strstr(line, "op=");
    if (!op) return -1;
    if (!strncmp(op+3, "solid", 5)) d.op = GOP_SOLID;
    else if (!strncmp(op+3, "noise", 5)) d.op = GOP_NOISE;
    else if (!strncmp(op+3, "gradient", 8)) d.op = GOP_GRADIENT;
    else if (!strncmp(op+3, "glyph", 5)) d.op = GOP_GLYPH;
    else if (!strncmp(op+3, "transform", 9)) d.op = GOP_TRANSFORM;
    else if (!strncmp(op+3, "tile", 4)) d.op = GOP_TILE;
    else if (!strncmp(op+3, "blend", 5)) d.op = GOP_BLEND;
    else if (!strncmp(op+3, "colourise", 9) || !strncmp(op+3, "colorize", 8)) d.op = GOP_COLOURISE;
    else if (!strncmp(op+3, "emboss", 6)) d.op = GOP_EMBOSS;
    else return -1;
    if (strstr(line, "input=") && parse_key_int(line, "input=", &d.input) != 0) return -1;
    if (strstr(line, "a=") && parse_key_int(line, "a=", &d.a) != 0) return -1;
    if (strstr(line, "b=") && parse_key_int(line, "b=", &d.b) != 0) return -1;
    if (strstr(line, "sx=") && parse_key_float(line, "sx=", &d.sx) != 0) return -1;
    if (strstr(line, "sy=") && parse_key_float(line, "sy=", &d.sy) != 0) return -1;
    if (strstr(line, "rotation=") && parse_key_float(line, "rotation=", &d.rotation) != 0) return -1;
    if (strstr(line, "tx=") && parse_key_float(line, "tx=", &d.tx) != 0) return -1;
    if (strstr(line, "ty=") && parse_key_float(line, "ty=", &d.ty) != 0) return -1;
    if (strstr(line, "scale=") && parse_key_float(line, "scale=", &d.sx) != 0) return -1;
    if (strstr(line, "nx=") && parse_key_int(line, "nx=", &d.nx) != 0) return -1;
    if (strstr(line, "ny=") && parse_key_int(line, "ny=", &d.ny) != 0) return -1;
    if (strstr(line, "amount=") && parse_key_float(line, "amount=", &d.amount) != 0) return -1;
    if (strstr(line, "strength=") && parse_key_float(line, "strength=", &d.strength) != 0) return -1;
    if (strstr(line, "seed=") && parse_key_int(line, "seed=", &d.seed) != 0) return -1;
    if (strstr(line, "frequency=") && parse_key_int(line, "frequency=", &d.frequency) != 0) return -1;
    const char *ch = strstr(line, "char=");
    if (ch) d.ch = ch[5];
    const char *mode = strstr(line, "mode=");
    if (mode) {
        if (!strncmp(mode+5, "add", 3)) d.mode = 1;
        else if (!strncmp(mode+5, "screen", 6)) d.mode = 2;
        else if (!strncmp(mode+5, "multiply", 8)) d.mode = 0;
        else return -1;
    }
    const char *dir = strstr(line, "dir=");
    if (dir) {
        if (dir[4] == 'x') d.dir = 0;
        else if (dir[4] == 'y') d.dir = 1;
        else if (dir[4] == 'd') d.dir = 2;
        else return -1;
    }
    if (strstr(line, "colour=") || strstr(line, "color=")) {
        const char *cp = strstr(line, "colour=");
        if (!cp) cp = strstr(line, "color=");
        const char *eq = strchr(cp, '=');
        int r,g,b,a=255;
        int n = eq ? sscanf(eq + 1, "%d,%d,%d,%d", &r,&g,&b,&a) : 0;
        if (n < 3 || r<0||r>255||g<0||g>255||b<0||b>255||a<0||a>255) return -1;
        d.colour[0]=r; d.colour[1]=g; d.colour[2]=b; d.colour[3]=a;
    }
    if (strstr(line, "low=") && parse_key_rgb(line, "low=", d.low) != 0) return -1;
    if (strstr(line, "high=") && parse_key_rgb(line, "high=", d.high) != 0) return -1;
    if (d.op == GOP_GLYPH && !glyph_rows(d.ch)) return -1;
    if (d.op == GOP_NOISE && (d.seed < 0 || d.frequency < 1 || d.frequency > 64)) return -1;
    if (d.op == GOP_SOLID && d.colour[3] == 0) d.colour[3] = 255;
    if (d.op == GOP_TRANSFORM && (d.sx == 0 || d.sy == 0 || fabsf(d.sx)>16 || fabsf(d.sy)>16 ||
        fabsf(d.rotation)>360 || fabsf(d.tx)>256 || fabsf(d.ty)>256)) return -1;
    if (d.op == GOP_TILE && (d.nx < 1 || d.nx > 64 || d.ny < 1 || d.ny > 64)) return -1;
    if (d.op == GOP_BLEND && (d.amount < 0 || d.amount > 1)) return -1;
    if (d.op == GOP_EMBOSS && (d.strength < 0 || d.strength > 2)) return -1;
    if (d.op == GOP_GRADIENT && d.dir < 0) return -1;
    g->node[g->nnode++] = d;
    return 0;
}

static int graph_output_line(SceneConfig *cfg, const char *line) {
    int id;
    if (sscanf(line, "output node=%d", &id) != 1) return -1;
    TextureGraph *g = graph_find(cfg, cfg->active_graph);
    if (!g || g->output >= 0 || !node_find(g, id)) return -1;
    g->output = id;
    return 0;
}

static int graph_validate(const SceneConfig *cfg) {
    for (int gi = 0; gi < cfg->ngraph; gi++) {
        const TextureGraph *g = &cfg->graph[gi];
        if (g->size < 64 || g->size > 256 || g->nnode < 1 || g->nnode > MAX_NODES ||
            g->output < 0 || g->output >= g->nnode) return -1;
        for (int i = 0; i < g->nnode; i++) {
            const GraphNode *n = &g->node[i];
            if (n->id != i) return -1; /* explicit topological order */
            if (n->op < 0 || n->op > GOP_EMBOSS) return -1;
            int refs[3] = {n->input, n->a, n->b};
            for (int k = 0; k < 3; k++) if (refs[k] >= 0 && refs[k] >= i) return -1;
            if (n->op == GOP_TRANSFORM && n->input < 0) return -1;
            if (n->op == GOP_TILE && n->input < 0) return -1;
            if (n->op == GOP_BLEND && (n->a < 0 || n->b < 0)) return -1;
            if (n->op == GOP_COLOURISE && n->input < 0) return -1;
            if (n->op == GOP_EMBOSS && n->input < 0) return -1;
            if (n->op == GOP_GLYPH && !glyph_rows(n->ch)) return -1;
            if (n->sx == 0 || n->sy == 0 || fabsf(n->sx) > 16 || fabsf(n->sy) > 16 ||
                fabsf(n->rotation) > 360 || fabsf(n->tx) > 256 || fabsf(n->ty) > 256) return -1;
            if (n->nx < 1 || n->nx > 64 || n->ny < 1 || n->ny > 64) return -1;
            if (n->amount < 0 || n->amount > 1 || n->strength < 0 || n->strength > 2) return -1;
            if (n->op == GOP_NOISE && (n->seed < 0 || n->frequency < 1 || n->frequency > 64)) return -1;
            if (n->op == GOP_GRADIENT && (n->dir < 0 || n->dir > 2)) return -1;
        }
    }
    return 0;
}

static int palette_parse_line(SceneConfig *cfg, const char *line) {
    int id;
    if (sscanf(line, "palette %d", &id) != 1 || id < 0 || id >= MAX_PALETTES) return -1;
    if (cfg->pal_present[id]) return -1;
    int values[17]; /* wall,panel,ceiling,floor,door,trim,vent,bed,machinery,rack,control,container,hazard,screen,light,indicator,industrial */
    for (int i = 0; i < 17; i++) values[i] = -1;
    const char *keys[16] = {"wall=", "panel=", "ceiling=", "floor=", "door=",
                            "trim=", "vent=", "bed=", "machinery=", "rack=",
                            "control=", "container=", "hazard=", "screen=",
                            "light=", "indicator="};
    for (int i = 0; i < 16; i++) {
        const char *p = strstr(line, keys[i]);
        if (p) {
            int v = -1;
            if (sscanf(p + strlen(keys[i]), "%d", &v) != 1 || v < 0 || v >= MAX_MATERIALS) return -1;
            values[i] = v;
        }
    }
    if (strstr(line, "lighting=industrial")) values[16] = 1;
    cfg->pal_present[id] = 1;
    cfg->pal_wall[id] = values[0]; cfg->pal_panel[id] = values[1];
    cfg->pal_ceiling[id] = values[2]; cfg->pal_floor[id] = values[3];
    cfg->pal_door[id] = values[4]; cfg->pal_trim[id] = values[5];
    cfg->pal_vent[id] = values[6]; cfg->pal_bed[id] = values[7];
    cfg->pal_machinery[id] = values[8]; cfg->pal_rack[id] = values[9];
    cfg->pal_control[id] = values[10]; cfg->pal_container[id] = values[11];
    cfg->pal_hazard[id] = values[12];
    cfg->pal_screen[id] = values[13];
    cfg->pal_light[id] = values[14];
    cfg->pal_indicator[id] = values[15];
    cfg->pal_industrial[id] = values[16] == 1;
    return 0;
}

static int material_parse_line(SceneConfig *cfg, const char *line) {
    int id;
    if (sscanf(line, "material %d", &id) != 1 || id < 0 || id >= MAX_MATERIALS ||
        cfg->nmaterial >= MAX_MATERIALS) return -1;
    for (int i = 0; i < cfg->nmaterial; i++) if (cfg->material[i].id == id) return -1;
    MaterialDef d;
    memset(&d, 0, sizeof d);
    d.id = id; d.seed = 0; d.grain = 0; d.frequency = 8; d.strength = 0.2f;
    d.scratches = 0; d.plate = 4; d.seam = 0.08f; d.wear = 0.1f;
    d.grid = 16; d.density = 0.2f; d.glow = 1.0f;
    d.graph_id = -1; d.repeat = 4.0f; d.repeat_x = 0; d.repeat_y = 0;
    d.emissive = 0.0f;
    d.uv_offset_x = d.uv_offset_y = 0.0f;
    d.tint[0] = d.tint[1] = d.tint[2] = 255;
    d.oktg_graph[0] = 0; d.oktg_normal[0] = 0;
    d.base[0] = 128; d.base[1] = 128; d.base[2] = 128;
    d.indicator[0] = 0; d.indicator[1] = 220; d.indicator[2] = 180;
    const char *type = strstr(line, "type=");
    const char *backend = strstr(line, "backend=");
    char backend_name[32] = "";
    int otg = 0;
    if (backend && parse_key_token(line, "backend=", backend_name, sizeof backend_name) != 0) return -1;
    if (backend_name[0] && strcmp(backend_name, "gcs5") && strcmp(backend_name, "openktg")) return -1;
    if (backend_name[0] && !strcmp(backend_name, "openktg")) otg = 1;
    if (type) {
        if (!strncmp(type + 5, "brushed-metal", 13)) d.type = MAT_BRUSHED;
        else if (!strncmp(type + 5, "floor-plate", 11)) d.type = MAT_FLOOR;
        else if (!strncmp(type + 5, "control-panel", 13)) d.type = MAT_PANEL;
        else if (!strncmp(type + 5, "graph", 5)) d.type = MAT_GRAPH;
        else if (!strncmp(type + 5, "openktg", 7)) { d.type = MAT_OKTG; otg = 1; }
        else if (!strncmp(type + 5, "image", 5) || !strncmp(type + 5, "png", 3)) d.type = MAT_IMAGE;
        else return -1;
    } else if (!otg) return -1;
    else d.type = MAT_OKTG;
    if (d.type == MAT_GRAPH && otg) d.type = MAT_OKTG;
    if (otg && d.type != MAT_OKTG) return -1;
    if (d.type == MAT_IMAGE) {
        const char *f = strstr(line, "file=");
        if (!f) f = strstr(line, "path=");
        if (!f) return -1;
        const char *eq = strchr(f, '=');
        if (!eq) return -1;
        int n = sscanf(eq + 1, "%511s", d.image_path);
        if (n != 1 || !d.image_path[0]) return -1;
    }
    if (strstr(line, "seed=") && parse_key_int(line, "seed=", &d.seed) != 0) return -1;
    if (d.type == MAT_GRAPH || d.type == MAT_OKTG) {
        if (d.type == MAT_GRAPH) {
            if (parse_key_int(line, "texture=", &d.graph_id) != 0 ||
                d.graph_id < 0 || d.graph_id >= MAX_GRAPHS) return -1;
        } else {
            if (parse_key_token(line, "graph=", d.oktg_graph, sizeof d.oktg_graph) != 0 ||
                !valid_graph_name(d.oktg_graph)) return -1;
            if (strstr(line, "normal=") &&
                (parse_key_token(line, "normal=", d.oktg_normal, sizeof d.oktg_normal) != 0 ||
                 !valid_graph_name(d.oktg_normal))) return -1;
        }
    } else if (d.type != MAT_IMAGE && parse_key_rgb(line, "base=", d.base) != 0) return -1;
    if (strstr(line, "repeat=") && parse_key_float(line, "repeat=", &d.repeat) != 0) return -1;
    if (strstr(line, "repeat_x=") && parse_key_float(line, "repeat_x=", &d.repeat_x) != 0) return -1;
    if (strstr(line, "repeat_y=") && parse_key_float(line, "repeat_y=", &d.repeat_y) != 0) return -1;
    if (strstr(line, "tint=") && parse_key_rgb(line, "tint=", d.tint) != 0) return -1;
    if (strstr(line, "emissive=") && parse_key_float(line, "emissive=", &d.emissive) != 0) return -1;
    if (strstr(line, "uv_offset_x=") && parse_key_float(line, "uv_offset_x=", &d.uv_offset_x) != 0) return -1;
    if (strstr(line, "uv_offset_y=") && parse_key_float(line, "uv_offset_y=", &d.uv_offset_y) != 0) return -1;
    if (d.repeat < 0.05f || d.repeat > 16.0f ||
        (d.repeat_x != 0 && (d.repeat_x < 0.05f || d.repeat_x > 16.0f)) ||
        (d.repeat_y != 0 && (d.repeat_y < 0.05f || d.repeat_y > 16.0f)) ||
        d.emissive < 0 || d.emissive > 4.0f ||
        d.uv_offset_x < 0 || d.uv_offset_x >= 1 || d.uv_offset_y < 0 || d.uv_offset_y >= 1) return -1;
    const char *grain = strstr(line, "grain=");
    if (grain) {
        if (!strncmp(grain + 6, "horizontal", 10)) d.grain = 0;
        else if (!strncmp(grain + 6, "vertical", 8)) d.grain = 1;
        else return -1;
    }
    if (strstr(line, "frequency=") && parse_key_int(line, "frequency=", &d.frequency) != 0) return -1;
    if (strstr(line, "strength=") && parse_key_float(line, "strength=", &d.strength) != 0) return -1;
    if (strstr(line, "scratches=") && parse_key_int(line, "scratches=", &d.scratches) != 0) return -1;
    if (strstr(line, "plate=")) {
        float plate_f;
        if (parse_key_float(line, "plate=", &plate_f) != 0) return -1;
        d.plate = plate_f;
    }
    if (strstr(line, "seam=") && parse_key_float(line, "seam=", &d.seam) != 0) return -1;
    if (strstr(line, "wear=") && parse_key_float(line, "wear=", &d.wear) != 0) return -1;
    if (strstr(line, "grid=") && parse_key_float(line, "grid=", &d.grid) != 0) return -1;
    if (strstr(line, "density=") && parse_key_float(line, "density=", &d.density) != 0) return -1;
    if (strstr(line, "glow=") && parse_key_float(line, "glow=", &d.glow) != 0) return -1;
    if (strstr(line, "indicator=") && parse_key_rgb(line, "indicator=", d.indicator) != 0) return -1;
    if (d.seed < 0 || d.frequency < 1 || d.frequency > 64 ||
        d.strength < 0 || d.strength > 1 || d.scratches < 0 || d.scratches > 1 ||
        d.plate < 1 || d.plate > 64 || d.seam < 0 || d.seam > 0.5f ||
        d.wear < 0 || d.wear > 1 || d.grid < 2 || d.grid > 64 ||
        d.density < 0 || d.density > 1 || d.glow < 0 || d.glow > 4) return -1;
    /* plate is stored as a float but must be integral for deterministic cells. */
    if (d.type == MAT_FLOOR && (int)d.plate != d.plate) return -1;
    cfg->material[cfg->nmaterial++] = d;
    return 0;
}

static int surface_parse_line(SceneConfig *cfg, const char *line) {
    int id, slot;
    char name[24];
    if (sscanf(line, "surface %23s material=%d", name, &id) != 2) return -1;
    if (!strcmp(name, "wall")) slot = 0;
    else if (!strcmp(name, "floor")) slot = 1;
    else if (!strcmp(name, "ceiling")) slot = 2;
    else if (!strcmp(name, "door")) slot = 3;
    else if (!strcmp(name, "bed")) slot = 4;
    else if (!strcmp(name, "panel")) slot = 5;
    else if (!strcmp(name, "trim")) slot = 6;
    else if (!strcmp(name, "vent")) slot = 7;
    else return -1;
    if (cfg->surf_set & (1 << slot)) return -1;
    cfg->surf_set |= 1 << slot;
    switch (slot) {
        case 0: cfg->surf_wall = id; break;
        case 1: cfg->surf_floor = id; break;
        case 2: cfg->surf_ceiling = id; break;
        case 3: cfg->surf_door = id; break;
        case 4: cfg->surf_bed = id; break;
        case 5: cfg->surf_panel = id; break;
        case 6: cfg->surf_trim = id; break;
        case 7: cfg->surf_vent = id; break;
    }
    return 0;
}

static int material_validate(const SceneConfig *cfg) {
    if (cfg->nmaterial > MAX_MATERIALS) return -1;
    int refs[8] = {cfg->surf_wall, cfg->surf_floor, cfg->surf_ceiling,
                   cfg->surf_door, cfg->surf_bed, cfg->surf_panel,
                   cfg->surf_trim, cfg->surf_vent};
    for (int i = 0; i < 8; i++) {
        if (refs[i] < 0) continue;
        int found = 0;
        for (int j = 0; j < cfg->nmaterial; j++) if (cfg->material[j].id == refs[i]) found = 1;
        if (!found) { fprintf(stderr, "mv: surface ref %d id %d not found\n", i, refs[i]); return -1; }
    }
    for (int i = 0; i < cfg->nmaterial; i++) {
        const MaterialDef *d = &cfg->material[i];
        if (d->type == MAT_GRAPH) {
            int found = 0;
            for (int j = 0; j < cfg->ngraph; j++) if (cfg->graph[j].id == d->graph_id) found = 1;
            if (!found) return -1;
        } else if (d->type == MAT_OKTG) {
            if (!oktg_find((SceneConfig *)cfg, d->oktg_graph)) { fprintf(stderr, "mv: graph %s missing\n", d->oktg_graph); return -1; }
            if (d->oktg_normal[0] && !oktg_find((SceneConfig *)cfg, d->oktg_normal)) { fprintf(stderr, "mv: normal %s missing\n", d->oktg_normal); return -1; }
        } else if (d->type == MAT_IMAGE) {
            if (!d->image_path[0]) { fprintf(stderr, "mv: image material missing path\n"); return -1; }
        }
        if (d->type != MAT_IMAGE && d->type != MAT_OKTG && d->type != MAT_GRAPH) {
            /* legacy material type */
        }
    }
    for (int p = 0; p < MAX_PALETTES; p++) {
        if (!cfg->pal_present[p]) continue;
        int refs[16] = {cfg->pal_wall[p], cfg->pal_panel[p], cfg->pal_ceiling[p],
                        cfg->pal_floor[p], cfg->pal_door[p], cfg->pal_trim[p],
                        cfg->pal_vent[p], cfg->pal_bed[p], cfg->pal_machinery[p],
                        cfg->pal_rack[p], cfg->pal_control[p], cfg->pal_container[p],
                        cfg->pal_hazard[p], cfg->pal_screen[p], cfg->pal_light[p],
                        cfg->pal_indicator[p]};
        for (int i = 0; i < 16; i++) {
            if (refs[i] < 0) continue;
            int found = 0;
            for (int j = 0; j < cfg->nmaterial; j++) if (cfg->material[j].id == refs[i]) found = 1;
            if (!found) { fprintf(stderr, "mv: palette %d ref %d missing\n", p, refs[i]); return -1; }
        }
    }
    if (graph_validate(cfg) != 0) { fprintf(stderr, "mv: graph_validate failed\n"); return -1; }
    if (oktg_validate_graphs(cfg) != 0) { fprintf(stderr, "mv: oktg_validate failed\n"); return -1; }
    return 0;
}

static uint32_t mat_hash32(uint32_t x) {
    x ^= x >> 16; x *= 0x7feb352dU;
    x ^= x >> 15; x *= 0x846ca68bU;
    x ^= x >> 16;
    return x;
}

static int mat_clamp(int v) { return v < 0 ? 0 : (v > 255 ? 255 : v); }

static uint32_t mat_pixel_hash(const MaterialDef *d, int x, int y) {
    return mat_hash32((uint32_t)d->seed ^ (uint32_t)(x * 374761393) ^
                      (uint32_t)(y * 668265263) ^ (uint32_t)(d->type * 2246822519U));
}

static void material_generate(const MaterialDef *d, Image *img) {
    img->width = MAT_TEX_SIZE; img->height = MAT_TEX_SIZE;
    img->mipmaps = 1; img->format = PIXELFORMAT_UNCOMPRESSED_R8G8B8A8;
    img->data = MemAlloc((unsigned int)(MAT_TEX_SIZE * MAT_TEX_SIZE * 4));
    unsigned char *p = (unsigned char *)img->data;
    for (int y = 0; y < MAT_TEX_SIZE; y++) {
        for (int x = 0; x < MAT_TEX_SIZE; x++) {
            uint32_t h = mat_pixel_hash(d, x, y);
            int noise = (int)((h >> 24) & 255) - 128;
            int r = d->base[0], g = d->base[1], b = d->base[2];
            if (d->type == MAT_BRUSHED) {
                int along = d->grain ? y : x;
                int phase = (along * d->frequency) & 255;
                int tri = phase < 128 ? phase : 255 - phase;
                int n = (int)((float)noise * d->strength) + (tri - 64) / 3;
                r += n; g += n; b += n;
                if (d->scratches && (h % 997) < 3) { r += 35; g += 35; b += 35; }
            } else if (d->type == MAT_FLOOR) {
                int plate = (int)d->plate;
                int fx = x % plate, fy = y % plate;
                int sw = (int)(d->seam * plate);
                int seam = fx < sw || fy < sw || fx >= plate - sw || fy >= plate - sw;
                int cell = (int)(mat_hash32((uint32_t)(x / plate) * 17U +
                                            (uint32_t)(y / plate) * 31U + (uint32_t)d->seed) & 31) - 16;
                int n = (int)((float)noise * d->wear) + cell;
                if (seam) n -= 45;
                r += n; g += n; b += n;
            } else {
                int grid = (int)d->grid;
                int gx = x % grid, gy = y % grid;
                int line = gx == 0 || gy == 0;
                int level = (int)((mat_hash32((uint32_t)(x / grid) * 73U +
                                              (uint32_t)(y / grid) * 151U + (uint32_t)d->seed) & 255));
                int on = level < (int)(d->density * 255.0f) &&
                         gx > 1 && gy > 1 && gx < grid - 1 && gy < grid - 1;
                if (line) { r -= 10; g -= 10; b -= 10; }
                if (on) {
                    r = mat_clamp((int)(d->indicator[0] * d->glow));
                    g = mat_clamp((int)(d->indicator[1] * d->glow));
                    b = mat_clamp((int)(d->indicator[2] * d->glow));
                } else {
                    int n = (int)((float)noise * 0.12f);
                    r += n; g += n; b += n;
                }
            }
            p[(y * MAT_TEX_SIZE + x) * 4 + 0] = (unsigned char)mat_clamp(r);
            p[(y * MAT_TEX_SIZE + x) * 4 + 1] = (unsigned char)mat_clamp(g);
            p[(y * MAT_TEX_SIZE + x) * 4 + 2] = (unsigned char)mat_clamp(b);
            p[(y * MAT_TEX_SIZE + x) * 4 + 3] = 255;
        }
    }
}

static int material_def_equal(const MaterialDef *a, const MaterialDef *b) {
    MaterialDef aa = *a, bb = *b;
    aa.id = bb.id = 0; /* recipe identity does not include instance ID */
    return memcmp(&aa, &bb, sizeof aa) == 0;
}

static unsigned char *graph_px(Image *im, int x, int y) {
    return (unsigned char *)im->data + (y * im->width + x) * 4;
}

static uint32_t graph_fnv(const Image *im) {
    uint32_t h = 2166136261U;
    const unsigned char *p = (const unsigned char *)im->data;
    int n = im->width * im->height * 4;
    for (int i = 0; i < n; i++) { h ^= p[i]; h *= 16777619U; }
    return h;
}

static int graph_generate(const TextureGraph *g, Image *out) {
    Image img[MAX_NODES];
    memset(img, 0, sizeof img);
    int size = g->size;
    for (int ni = 0; ni < g->nnode; ni++) {
        const GraphNode *n = &g->node[ni];
        Image *o = &img[ni];
        o->width = size; o->height = size; o->mipmaps = 1;
        o->format = PIXELFORMAT_UNCOMPRESSED_R8G8B8A8;
        o->data = MemAlloc((unsigned int)(size * size * 4));
        unsigned char *p = (unsigned char *)o->data;
        for (int y = 0; y < size; y++) {
            for (int x = 0; x < size; x++) {
                int r=0, gg=0, b=0, a=255;
                if (n->op == GOP_SOLID) {
                    r=n->colour[0]; gg=n->colour[1]; b=n->colour[2]; a=n->colour[3];
                } else if (n->op == GOP_NOISE) {
                    int f = n->frequency < 1 ? 1 : n->frequency;
                    uint32_t h = mat_hash32((uint32_t)n->seed ^ (uint32_t)((x/f)*374761393) ^ (uint32_t)((y/f)*668265263));
                    r=gg=b=(int)(h & 255);
                } else if (n->op == GOP_GRADIENT) {
                    int v = n->dir == 0 ? (size > 1 ? x * 255 / (size - 1) : 0) :
                            (n->dir == 1 ? (size > 1 ? y * 255 / (size - 1) : 0) :
                             (size > 1 ? (x + y) * 255 / (2 * (size - 1)) : 0));
                    r=gg=b=v;
                } else if (n->op == GOP_GLYPH) {
                    const unsigned char *rows = glyph_rows(n->ch);
                    int scale = (int)(n->sx < 1 ? 1 : n->sx);
                    int gw = 8 * scale, ox = (size - gw) / 2, oy = (size - gw) / 2;
                    int gx = x - ox, gy = y - oy;
                    if (rows && gx >= 0 && gy >= 0 && gx < gw && gy < gw &&
                        (rows[gy / scale] & (1 << (7 - (gx / scale))))) r=gg=b=255;
                } else if (n->op == GOP_TRANSFORM || n->op == GOP_TILE ||
                           n->op == GOP_BLEND || n->op == GOP_COLOURISE || n->op == GOP_EMBOSS) {
                    Image *in = (n->input >= 0 && n->input < ni) ? &img[n->input] : NULL;
                    if (n->op == GOP_TRANSFORM && in) {
                        float c = size * 0.5f;
                        float dx = x - c - n->tx, dy = y - c - n->ty;
                        float rad = -n->rotation * 0.01745329252f;
                        float rx = dx * cosf(rad) - dy * sinf(rad);
                        float ry = dx * sinf(rad) + dy * cosf(rad);
                        int sx = (int)(c + rx / n->sx + 0.5f);
                        int sy = (int)(c + ry / n->sy + 0.5f);
                        if (sx >= 0 && sy >= 0 && sx < size && sy < size) {
                            unsigned char *q = graph_px(in, sx, sy);
                            r=q[0]; gg=q[1]; b=q[2]; a=q[3];
                        }
                    } else if (n->op == GOP_TILE && in) {
                        int sx = (x * n->nx) % size;
                        int sy = (y * n->ny) % size;
                        unsigned char *q = graph_px(in, sx, sy);
                        r=q[0]; gg=q[1]; b=q[2]; a=q[3];
                    } else if (n->op == GOP_BLEND) {
                        Image *ia = (n->a >= 0 && n->a < ni) ? &img[n->a] : NULL;
                        Image *ib = (n->b >= 0 && n->b < ni) ? &img[n->b] : NULL;
                        if (ia && ib) {
                            unsigned char *pa = graph_px(ia, x, y), *pb = graph_px(ib, x, y);
                            int a0 = ia->width == size ? pa[0] : 0;
                            int b0 = ib->width == size ? pb[0] : 0;
                            int v = n->mode == 0 ? (a0 * b0 / 255) :
                                    (n->mode == 1 ? (a0 + b0) : 255 - ((255 - a0) * (255 - b0) / 255));
                            v = (int)(a0 * (1.0f - n->amount) + v * n->amount);
                            r=gg=b= v < 0 ? 0 : (v > 255 ? 255 : v); a = pa[3];
                        }
                    } else if (n->op == GOP_COLOURISE && in) {
                        unsigned char *q = graph_px(in, x, y);
                        int v = (q[0] + q[1] + q[2]) / 3;
                        r = n->low[0] + (n->high[0] - n->low[0]) * v / 255;
                        gg = n->low[1] + (n->high[1] - n->low[1]) * v / 255;
                        b = n->low[2] + (n->high[2] - n->low[2]) * v / 255;
                        a = q[3];
                    } else if (n->op == GOP_EMBOSS && in) {
                        unsigned char *q = graph_px(in, x, y);
                        int dx = n->dir == 0 || n->dir == 2 ? 1 : 0;
                        int dy = n->dir == 1 || n->dir == 2 ? 1 : 0;
                        int nx = x + dx < size ? x + dx : x;
                        int ny = y + dy < size ? y + dy : y;
                        unsigned char *qn = graph_px(in, nx, ny);
                        int v = q[0] + (int)((q[0] - qn[0]) * n->strength);
                        r=gg=b = v < 0 ? 0 : (v > 255 ? 255 : v); a = q[3];
                    }
                }
                p[(y * size + x) * 4 + 0] = (unsigned char)mat_clamp(r);
                p[(y * size + x) * 4 + 1] = (unsigned char)mat_clamp(gg);
                p[(y * size + x) * 4 + 2] = (unsigned char)mat_clamp(b);
                p[(y * size + x) * 4 + 3] = (unsigned char)mat_clamp(a);
            }
        }
    }
    if (g->output < 0 || g->output >= g->nnode) return -1;
    *out = img[g->output];
    for (int i = 0; i < g->nnode; i++) {
        if (i != g->output && img[i].data) UnloadImage(img[i]);
    }
    return 0;
}

static int graph_def_equal(const TextureGraph *a, const TextureGraph *b) {
    TextureGraph aa = *a, bb = *b;
    aa.id = bb.id = 0; /* graph identity does not include texture instance ID */
    return memcmp(&aa, &bb, sizeof aa) == 0;
}

static void graph_cleanup(void) {
    for (int i = 0; i < graph_cache_n; i++) {
        if (graph_cache[i].uploaded) UnloadTexture(graph_cache[i].texture);
        if (graph_cache[i].image.data) UnloadImage(graph_cache[i].image);
    }
    memset(graph_cache, 0, sizeof graph_cache);
    graph_cache_n = 0;
    for (int i = 0; i < MAX_GRAPHS; i++) graph_slot[i] = -1;
}

static int graph_prepare(const SceneConfig *cfg) {
    int64_t t0 = now_ns();
    last_graph_gen_ms = 0;
    graph_cleanup();
    for (int i = 0; i < cfg->ngraph; i++) {
        const TextureGraph *g = &cfg->graph[i];
        int slot = -1;
        for (int j = 0; j < graph_cache_n; j++)
            if (graph_def_equal(g, &graph_cache[j].def)) { slot = j; graph_hits++; break; }
        if (slot < 0) {
            if (graph_cache_n >= MAT_CACHE_MAX) return -1;
            slot = graph_cache_n++;
            graph_misses++;
            graph_cache[slot].used = 1;
            graph_cache[slot].def = *g;
            int64_t g0 = now_ns();
            if (graph_generate(g, &graph_cache[slot].image) != 0) return -1;
            last_graph_gen_ms += (double)(now_ns() - g0) / 1e6;
            graph_cache[slot].cpu_bytes = g->size * g->size * 4;
            graph_cache[slot].hash = graph_fnv(&graph_cache[slot].image);
        }
        if (g->id >= 0 && g->id < MAX_GRAPHS) graph_slot[g->id] = slot;
    }
    last_graph_prepare_ms = (double)(now_ns() - t0) / 1e6;
    return 0;
}

static int graph_upload_all(void) {
    for (int i = 0; i < graph_cache_n; i++) {
        if (!graph_cache[i].uploaded) {
            graph_cache[i].texture = LoadTextureFromImage(graph_cache[i].image);
            if (graph_cache[i].texture.id == 0) return -1;
            SetTextureWrap(graph_cache[i].texture, TEXTURE_WRAP_REPEAT);
            GenTextureMipmaps(&graph_cache[i].texture);
            SetTextureFilter(graph_cache[i].texture, TEXTURE_FILTER_TRILINEAR);
            graph_cache[i].uploaded = 1;
        }
    }
    return 0;
}

static int oktg_def_equal(const OktgGraph *a, const OktgGraph *b) {
    OktgGraph aa = *a, bb = *b;
    memset(aa.name, 0, sizeof aa.name);
    memset(bb.name, 0, sizeof bb.name);
    return memcmp(&aa, &bb, sizeof aa) == 0;
}

static void oktg_cleanup(void) {
    for (int i = 0; i < oktg_cache_n; i++) {
        if (oktg_cache[i].uploaded) UnloadTexture(oktg_cache[i].texture);
        if (oktg_cache[i].image.data) UnloadImage(oktg_cache[i].image);
    }
    memset(oktg_cache, 0, sizeof oktg_cache);
    oktg_cache_n = 0;
    oktg_hits = oktg_misses = 0;
    for (int i = 0; i < OKTG_MAX_GRAPHS; i++) oktg_graph_slot[i] = -1;
    last_oktg_prepare_ms = last_oktg_gen_ms = 0;
    oktg_peak_bytes = oktg_scratch_bytes = 0;
    for (int i = 0; i < MAX_MATERIALS; i++) { mat_oktg_slot[i] = -1; mat_oktg_normal_slot[i] = -1; }
}

static size_t oktg_retained_bytes(void) {
    size_t n = 0;
    for (int i = 0; i < oktg_cache_n; i++) n += (size_t)oktg_cache[i].cpu_bytes;
    return n;
}

static int oktg_prepare(const SceneConfig *cfg) {
    int64_t t0 = now_ns();
    last_oktg_gen_ms = 0;
    oktg_cleanup();
    for (int i = 0; i < cfg->noktg; i++) {
        const OktgGraph *g = &cfg->oktg[i];
        int slot = -1;
        for (int j = 0; j < oktg_cache_n; j++)
            if (oktg_def_equal(g, &oktg_cache[j].def)) { slot = j; oktg_hits++; break; }
        if (slot < 0) {
            if (oktg_cache_n >= (int)(sizeof oktg_cache / sizeof oktg_cache[0])) return -1;
            slot = oktg_cache_n++;
            oktg_misses++;
            oktg_cache[slot].used = 1;
            oktg_cache[slot].def = *g;
            size_t bytes = (size_t)g->size * (size_t)g->size * 4u;
            if (bytes > OKTG_MAX_FINAL_BYTES || oktg_retained_bytes() + bytes > OKTG_MAX_FINAL_BYTES) {
                fprintf(stderr, "openktg: final texture memory budget exceeded\n");
                return -1;
            }
            oktg_cache[slot].image.width = g->size;
            oktg_cache[slot].image.height = g->size;
            oktg_cache[slot].image.mipmaps = 1;
            oktg_cache[slot].image.format = PIXELFORMAT_UNCOMPRESSED_R8G8B8A8;
            oktg_cache[slot].image.data = MemAlloc((unsigned int)bytes);
            if (!oktg_cache[slot].image.data) return -1;
            char err[128] = "";
            int peak = 0, scratch = 0;
            int64_t g0 = now_ns();
            if (oktg_generate(g, (unsigned char *)oktg_cache[slot].image.data,
                              &oktg_cache[slot].hash, err, sizeof err, &peak, &scratch) != 0) {
                oktg_error(g->name, err[0] ? err : "generation failed");
                return -1;
            }
            last_oktg_gen_ms += (double)(now_ns() - g0) / 1e6;
            oktg_cache[slot].cpu_bytes = (int)bytes;
            oktg_cache[slot].peak_bytes = peak;
            oktg_cache[slot].scratch_bytes = scratch;
            if (peak > oktg_peak_bytes) oktg_peak_bytes = peak;
            if (scratch > oktg_scratch_bytes) oktg_scratch_bytes = scratch;
        }
        if (i >= 0 && i < OKTG_MAX_GRAPHS) oktg_graph_slot[i] = slot;
    }
    last_oktg_prepare_ms = (double)(now_ns() - t0) / 1e6;
    return 0;
}

static int oktg_upload_all(void) {
    for (int i = 0; i < oktg_cache_n; i++) {
        if (!oktg_cache[i].uploaded) {
            oktg_cache[i].texture = LoadTextureFromImage(oktg_cache[i].image);
            if (oktg_cache[i].texture.id == 0) return -1;
            SetTextureWrap(oktg_cache[i].texture, TEXTURE_WRAP_REPEAT);
            GenTextureMipmaps(&oktg_cache[i].texture);
            SetTextureFilter(oktg_cache[i].texture, TEXTURE_FILTER_TRILINEAR);
            oktg_cache[i].uploaded = 1;
        }
    }
    return 0;
}

static int oktg_find_slot(const SceneConfig *cfg, const char *name) {
    for (int i = 0; i < cfg->noktg; i++)
        if (!strcmp(cfg->oktg[i].name, name))
            return (i < OKTG_MAX_GRAPHS) ? oktg_graph_slot[i] : -1;
    return -1;
}

static void image_cleanup(void) {
    for (int i = 0; i < image_cache_n; i++) {
        if (image_cache[i].uploaded) UnloadTexture(image_cache[i].texture);
        if (image_cache[i].image.data) UnloadImage(image_cache[i].image);
    }
    memset(image_cache, 0, sizeof image_cache);
    image_cache_n = 0;
}

static int image_find(const char *path) {
    for (int i = 0; i < image_cache_n; i++)
        if (!strcmp(image_cache[i].path, path)) return i;
    return -1;
}

static int image_prepare(const SceneConfig *cfg) {
    image_cleanup();
    for (int i = 0; i < cfg->nmaterial; i++) {
        const MaterialDef *d = &cfg->material[i];
        if (d->type != MAT_IMAGE) continue;
        char full[1024];
        if (d->image_path[0] == '/' || (d->image_path[0] && d->image_path[1] == ':'))
            snprintf(full, sizeof full, "%s", d->image_path);
        else
            snprintf(full, sizeof full, "%s/%s", root_dir, d->image_path);
        int slot = image_find(full);
        if (slot < 0) {
            if (image_cache_n >= MAX_IMAGE_TEXTURES) return -1;
            slot = image_cache_n++;
            snprintf(image_cache[slot].path, sizeof image_cache[slot].path, "%s", full);
            image_cache[slot].image = LoadImage(full);
            if (image_cache[slot].image.data == NULL) {
                fprintf(stderr, "image: cannot load %s\n", full);
                return -1;
            }
            image_cache[slot].cpu_bytes = image_cache[slot].image.width *
                                          image_cache[slot].image.height * 4;
        }
        if (d->id >= 0 && d->id < MAX_MATERIALS) mat_image_slot[d->id] = slot;
    }
    return 0;
}

static int image_upload_all(void) {
    for (int i = 0; i < image_cache_n; i++) {
        if (!image_cache[i].uploaded) {
            image_cache[i].texture = LoadTextureFromImage(image_cache[i].image);
            if (image_cache[i].texture.id == 0) return -1;
            SetTextureWrap(image_cache[i].texture, TEXTURE_WRAP_REPEAT);
            GenTextureMipmaps(&image_cache[i].texture);
            SetTextureFilter(image_cache[i].texture, TEXTURE_FILTER_TRILINEAR);
            image_cache[i].uploaded = 1;
        }
    }
    return 0;
}

static void material_cleanup(void) {
    graph_cleanup();
    oktg_cleanup();
    image_cleanup();
    if (mat_unit_cube_ready) { UnloadMesh(mat_unit_cube); mat_unit_cube_ready = 0; }
    for (int i = 0; i < mat_cache_n; i++) {
        if (mat_cache[i].uploaded) UnloadTexture(mat_cache[i].texture);
        if (mat_cache[i].image.data) UnloadImage(mat_cache[i].image);
    }
    memset(mat_cache, 0, sizeof mat_cache);
    mat_cache_n = 0;
    for (int i = 0; i < MAX_MATERIALS; i++) {
        mat_slot[i] = -1; mat_graph_slot[i] = -1; mat_image_slot[i] = -1;
        mat_tint[i][0] = mat_tint[i][1] = mat_tint[i][2] = 255;
        mat_repeat_x[i] = mat_repeat_y[i] = 0;
        mat_uv_offset_x[i] = mat_uv_offset_y[i] = 0;
        mat_emissive[i] = 0;
    }
    active_surf_wall = active_surf_floor = active_surf_ceiling = -1;
    active_surf_door = active_surf_bed = active_surf_panel = -1;
    active_surf_trim = active_surf_vent = -1;
    active_rep_wall = active_rep_floor = active_rep_ceiling = active_rep_door = active_rep_bed = active_rep_panel = 4.0f;
    active_rep_trim = active_rep_vent = 4.0f;
}

static int material_prepare(const SceneConfig *cfg) {
    int64_t tstart = now_ns();
    last_material_gen_ms = 0;
    material_cleanup();
    if (graph_prepare(cfg) != 0) return -1;
    if (oktg_prepare(cfg) != 0) { material_cleanup(); return -1; }
    for (int i = 0; i < MAX_MATERIALS; i++) {
        mat_slot[i] = -1; mat_graph_slot[i] = -1;
        mat_oktg_slot[i] = -1; mat_oktg_normal_slot[i] = -1;
        mat_image_slot[i] = -1;
    }
    if (image_prepare(cfg) != 0) { material_cleanup(); return -1; }
    active_surf_wall = cfg->surf_wall; active_surf_floor = cfg->surf_floor;
    active_surf_ceiling = cfg->surf_ceiling; active_surf_door = cfg->surf_door;
    active_surf_bed = cfg->surf_bed; active_surf_panel = cfg->surf_panel;
    active_surf_trim = cfg->surf_trim; active_surf_vent = cfg->surf_vent;
    active_rep_wall = active_rep_floor = active_rep_ceiling = active_rep_door = active_rep_bed = active_rep_panel = 4.0f;
    active_rep_trim = active_rep_vent = 4.0f;
    for (int i = 0; i < cfg->nmaterial; i++) {
        const MaterialDef *d = &cfg->material[i];
        if (d->id < 0 || d->id >= MAX_MATERIALS) continue;
        mat_repeat[d->id] = d->repeat;
        mat_repeat_x[d->id] = d->repeat_x > 0 ? d->repeat_x : d->repeat;
        mat_repeat_y[d->id] = d->repeat_y > 0 ? d->repeat_y : d->repeat;
        mat_tint[d->id][0] = d->tint[0]; mat_tint[d->id][1] = d->tint[1]; mat_tint[d->id][2] = d->tint[2];
        mat_emissive[d->id] = d->emissive;
        mat_uv_offset_x[d->id] = d->uv_offset_x;
        mat_uv_offset_y[d->id] = d->uv_offset_y;
        if (d->id == cfg->surf_wall) active_rep_wall = d->repeat;
        if (d->id == cfg->surf_floor) active_rep_floor = d->repeat;
        if (d->id == cfg->surf_ceiling) active_rep_ceiling = d->repeat;
        if (d->id == cfg->surf_door) active_rep_door = d->repeat;
        if (d->id == cfg->surf_bed) active_rep_bed = d->repeat;
        if (d->id == cfg->surf_panel) active_rep_panel = d->repeat;
        if (d->id == cfg->surf_trim) active_rep_trim = d->repeat;
        if (d->id == cfg->surf_vent) active_rep_vent = d->repeat;
    }
    for (int i = 0; i < cfg->nmaterial; i++) {
        const MaterialDef *d = &cfg->material[i];
        if (d->type == MAT_IMAGE) {
            if (d->id >= 0 && d->id < MAX_MATERIALS && mat_image_slot[d->id] < 0) return -1;
            continue;
        }
        if (d->type == MAT_GRAPH) {
            int gs = (d->graph_id >= 0 && d->graph_id < MAX_GRAPHS) ? graph_slot[d->graph_id] : -1;
            if (gs < 0) return -1;
            if (d->id >= 0 && d->id < MAX_MATERIALS) mat_graph_slot[d->id] = gs;
            continue;
        }
        if (d->type == MAT_OKTG) {
            int gs = oktg_find_slot(cfg, d->oktg_graph);
            if (gs < 0) return -1;
            if (d->id >= 0 && d->id < MAX_MATERIALS) mat_oktg_slot[d->id] = gs;
            if (d->oktg_normal[0]) {
                int ns = oktg_find_slot(cfg, d->oktg_normal);
                if (ns < 0) return -1;
                if (d->id >= 0 && d->id < MAX_MATERIALS) mat_oktg_normal_slot[d->id] = ns;
            }
            continue;
        }
        int slot = -1;
        for (int j = 0; j < mat_cache_n; j++) {
            if (material_def_equal(d, &mat_cache[j].def)) { slot = j; mat_hits++; break; }
        }
        if (slot < 0) {
            if (mat_cache_n >= MAT_CACHE_MAX) return -1;
            slot = mat_cache_n++;
            mat_misses++;
            mat_cache[slot].used = 1;
            mat_cache[slot].def = *d;
            int64_t g0 = now_ns();
            material_generate(d, &mat_cache[slot].image);
            last_material_gen_ms += (double)(now_ns() - g0) / 1e6;
            mat_cache[slot].cpu_bytes = MAT_TEX_SIZE * MAT_TEX_SIZE * 4;
            uint32_t hash = 2166136261U;
            const unsigned char *p = (const unsigned char *)mat_cache[slot].image.data;
            for (int k = 0; k < mat_cache[slot].cpu_bytes; k++) {
                hash ^= p[k]; hash *= 16777619U;
            }
            mat_cache[slot].hash = hash;
        }
        if (d->id >= 0 && d->id < MAX_MATERIALS) mat_slot[d->id] = slot;
    }
    last_material_prepare_ms = (double)(now_ns() - tstart) / 1e6;
    return 0;
}

static int material_upload_all(void) {
    if (graph_upload_all() != 0) return -1;
    if (oktg_upload_all() != 0) return -1;
    if (image_upload_all() != 0) return -1;
    if (!mat_unit_cube_ready) {
        mat_unit_cube = GenMeshCube(1.0f, 1.0f, 1.0f);
        UploadMesh(&mat_unit_cube, false);
        mat_unit_cube_ready = 1;
    }
    for (int i = 0; i < mat_cache_n; i++) {
        if (!mat_cache[i].uploaded) {
            mat_cache[i].texture = LoadTextureFromImage(mat_cache[i].image);
            if (mat_cache[i].texture.id == 0) return -1;
            SetTextureWrap(mat_cache[i].texture, TEXTURE_WRAP_REPEAT);
            mat_cache[i].uploaded = 1;
        }
    }
    return 0;
}

static Texture2D *material_texture(int material_id) {
    if (material_id < 0 || material_id >= MAX_MATERIALS) return NULL;
    if (mat_oktg_slot[material_id] >= 0) {
        int os = mat_oktg_slot[material_id];
        if (os >= oktg_cache_n || !oktg_cache[os].uploaded) return NULL;
        return &oktg_cache[os].texture;
    }
    if (mat_image_slot[material_id] >= 0) {
        int is = mat_image_slot[material_id];
        if (is >= image_cache_n || !image_cache[is].uploaded) return NULL;
        return &image_cache[is].texture;
    }
    if (mat_graph_slot[material_id] >= 0) {
        int gs = mat_graph_slot[material_id];
        if (gs >= graph_cache_n || !graph_cache[gs].uploaded) return NULL;
        return &graph_cache[gs].texture;
    }
    int slot = mat_slot[material_id];
    if (slot < 0 || slot >= mat_cache_n || !mat_cache[slot].uploaded) return NULL;
    return &mat_cache[slot].texture;
}

static float material_surface_repeat(int which);

static int material_surface_id(int which) {
    switch (which) {
        case 0: return active_surf_wall;
        case 1: return active_surf_floor;
        case 2: return active_surf_ceiling;
        case 3: return active_surf_door;
        case 4: return active_surf_bed;
        case 5: return active_surf_panel;
        case 6: return active_surf_trim;
        case 7: return active_surf_vent;
        case 8: return active_surf_machinery;
        case 9: return active_surf_rack;
        case 10: return active_surf_control;
        case 11: return active_surf_container;
        case 12: return active_surf_hazard;
        case 13: return active_surf_screen;
        case 14: return active_surf_light;
        case 15: return active_surf_indicator;
    }
    return -1;
}

static float material_surface_repeat_x(int which) {
    int id = material_surface_id(which);
    if (id < 0) return material_surface_repeat(which);
    return mat_repeat_x[id] > 0.0f ? mat_repeat_x[id] : mat_repeat[id];
}

static float material_surface_repeat_y(int which) {
    int id = material_surface_id(which);
    if (id < 0) return material_surface_repeat(which);
    return mat_repeat_y[id] > 0.0f ? mat_repeat_y[id] : mat_repeat[id];
}

static Color material_surface_tint(int which) {
    int id = material_surface_id(which);
    if (id < 0) return (Color){255,255,255,255};
    if (mat_tint[id][0] == 0 && mat_tint[id][1] == 0 && mat_tint[id][2] == 0)
        return (Color){255,255,255,255};
    return (Color){mat_tint[id][0], mat_tint[id][1], mat_tint[id][2], 255};
}

static float material_surface_emissive(int which) {
    int id = material_surface_id(which);
    return id >= 0 ? mat_emissive[id] : 0.0f;
}

static float material_surface_uv_offset_x(int which) {
    int id = material_surface_id(which);
    return id >= 0 ? mat_uv_offset_x[id] : 0.0f;
}

static float material_surface_uv_offset_y(int which) {
    int id = material_surface_id(which);
    return id >= 0 ? mat_uv_offset_y[id] : 0.0f;
}

static float material_surface_repeat(int which) {
    switch (which) {
        case 0: return active_rep_wall;
        case 1: return active_rep_floor;
        case 2: return active_rep_ceiling;
        case 3: return active_rep_door;
        case 4: return active_rep_bed;
        case 5: return active_rep_panel;
        case 6: return active_rep_trim;
        case 7: return active_rep_vent;
        case 8: return active_rep_machinery;
        case 9: return active_rep_rack;
        case 10: return active_rep_control;
        case 11: return active_rep_container;
        case 12: return active_rep_hazard;
        case 13: return active_rep_screen;
        case 14: return active_rep_light;
        case 15: return active_rep_indicator;
    }
    return 4.0f;
}

static Texture2D *material_surface_texture(int which) {
    int id = -1;
    switch (which) {
        case 0: id = active_surf_wall; break;
        case 1: id = active_surf_floor; break;
        case 2: id = active_surf_ceiling; break;
        case 3: id = active_surf_door; break;
        case 4: id = active_surf_bed; break;
        case 5: id = active_surf_panel; break;
        case 6: id = active_surf_trim; break;
        case 7: id = active_surf_vent; break;
        case 8: id = active_surf_machinery; break;
        case 9: id = active_surf_rack; break;
        case 10: id = active_surf_control; break;
        case 11: id = active_surf_container; break;
        case 12: id = active_surf_hazard; break;
        case 13: id = active_surf_screen; break;
        case 14: id = active_surf_light; break;
        case 15: id = active_surf_indicator; break;
    }
    return material_texture(id);
}

static int scene_parse(const char *path, SceneConfig *cfg) {
    memset(cfg, 0, sizeof *cfg);
    cfg->surf_wall = cfg->surf_floor = cfg->surf_ceiling = -1;
    cfg->surf_door = cfg->surf_bed = cfg->surf_panel = -1;
    cfg->surf_trim = cfg->surf_vent = -1;
    cfg->active_graph = -1;
    cfg->active_oktg = -1;
    for (int i = 0; i < MAX_PALETTES; i++) {
        cfg->pal_wall[i] = cfg->pal_panel[i] = cfg->pal_ceiling[i] = -1;
        cfg->pal_floor[i] = cfg->pal_door[i] = cfg->pal_trim[i] = -1;
        cfg->pal_vent[i] = cfg->pal_bed[i] = -1;
        cfg->pal_machinery[i] = cfg->pal_rack[i] = cfg->pal_control[i] = -1;
        cfg->pal_container[i] = cfg->pal_hazard[i] = -1;
        cfg->pal_screen[i] = cfg->pal_light[i] = cfg->pal_indicator[i] = -1;
    }
    cfg->spawn_x = 0; cfg->spawn_y = 1.7f; cfg->spawn_z = 0; cfg->spawn_yaw = 0;
    cfg->corridor_w = 0; cfg->corridor_d = 0;
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    char line[256];
    while (fgets(line, sizeof line, f)) {
        char *p = line;
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p || *p == '#') continue;
        char a[64], b[64], host[64];
        int id, rot, init;
        float x, y, z, w, d, h, width;
        if (sscanf(p, "scene %63s", a) == 1) {
            snprintf(cfg->id, sizeof cfg->id, "%s", a);
            continue;
        }
        if (!strncmp(p, "texture ", 8)) {
            if (graph_texture_line(cfg, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "openktg ", 8)) {
            if (oktg_graph_line(cfg, p) != 0) { fprintf(stderr, "parse fail graph: %s", p); fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "oktg_node ", 10)) {
            if (oktg_node_line(cfg, p) != 0) { fprintf(stderr, "parse fail node: %s", p); fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "oktg_output ", 11)) {
            if (oktg_output_line(cfg, p) != 0) { fprintf(stderr, "parse fail output: %s", p); fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "node ", 5)) {
            if (graph_node_line(cfg, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "output ", 7)) {
            if (graph_output_line(cfg, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "palette ", 8)) {
            if (palette_parse_line(cfg, p) != 0) { fprintf(stderr, "parse fail palette: %s", p); fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "material ", 9)) {
            if (material_parse_line(cfg, p) != 0) { fprintf(stderr, "parse fail material: %s", p); fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "surface ", 8)) {
            if (surface_parse_line(cfg, p) != 0) { fprintf(stderr, "parse fail surface: %s", p); fclose(f); return -1; }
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
            cfg->bed[cfg->nbeds].room = 0;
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
    if (material_validate(cfg) != 0) return -1;
    return 0;
}

static const char *graph_op_name(int op) {
    static const char *names[] = {"solid","noise","gradient","glyph","transform","tile","blend","colourise","emboss"};
    return (op >= 0 && op < 9) ? names[op] : "unknown";
}

static const char *oktg_op_name(int op) {
    static const char *names[] = {"flat","gradient","noise","cells","glyph","transform",
                                  "tile","blend","blur","distort","normals","bump","colourise","glowrect"};
    return (op >= 0 && op < 14) ? names[op] : "unknown";
}

static void oktg_save_lines(FILE *f, const SceneConfig *cfg) {
    for (int gi = 0; gi < cfg->noktg; gi++) {
        const OktgGraph *g = &cfg->oktg[gi];
        fprintf(f, "openktg %s size=%d\n", g->name, g->size);
        for (int i = 0; i < g->nnode; i++) {
            const OktgNode *n = &g->node[i];
            fprintf(f, "oktg_node %d op=%s", n->id, oktg_op_name(n->op));
            if (n->input >= 0) fprintf(f, " input=%d", n->input);
            if (n->a >= 0) fprintf(f, " a=%d", n->a);
            if (n->b >= 0) fprintf(f, " b=%d", n->b);
            switch (n->op) {
            case OKTG_FLAT:
                fprintf(f, " colour=%d,%d,%d,%d", n->colour[0], n->colour[1], n->colour[2], n->colour[3]);
                break;
            case OKTG_GRADIENT:
            case OKTG_COLOURISE:
                fprintf(f, " low=%d,%d,%d high=%d,%d,%d", n->low[0], n->low[1], n->low[2], n->high[0], n->high[1], n->high[2]);
                break;
            case OKTG_NOISE:
                fprintf(f, " freq_x=%d freq_y=%d octaves=%d fadeoff=%.3f seed=%d mode=%s%s%s",
                        n->freq_x, n->freq_y, n->octaves, n->fadeoff, n->seed,
                        (n->mode & OKTG_NOISE_BANDLIMIT) ? "bandlimit" : "white",
                        (n->mode & OKTG_NOISE_ABS) ? ",abs" : "",
                        (n->mode & OKTG_NOISE_NORMALIZE) ? ",normalize" : "");
                fprintf(f, " low=%d,%d,%d high=%d,%d,%d", n->low[0], n->low[1], n->low[2], n->high[0], n->high[1], n->high[2]);
                break;
            case OKTG_CELLS:
                fprintf(f, " count=%d seed=%d mode=%s low=%d,%d,%d high=%d,%d,%d",
                        n->count, n->seed, n->mode == OKTG_CELL_OUTER ? "outer" : "inner",
                        n->low[0], n->low[1], n->low[2], n->high[0], n->high[1], n->high[2]);
                break;
            case OKTG_GLYPH:
                fprintf(f, " char=%c scale=%.3f", n->ch, n->sx);
                break;
            case OKTG_TRANSFORM:
                fprintf(f, " sx=%.3f sy=%.3f rotation=%.3f tx=%.3f ty=%.3f",
                        n->sx, n->sy, n->rotation, n->tx, n->ty);
                break;
            case OKTG_TILE:
                fprintf(f, " nx=%d ny=%d", n->nx, n->ny);
                break;
            case OKTG_BLEND:
                fprintf(f, " mode=%s amount=%.3f",
                        n->mode == OKTG_BLEND_ADD ? "add" :
                        (n->mode == OKTG_BLEND_SCREEN ? "screen" :
                         (n->mode == OKTG_BLEND_OVER ? "over" : "multiply")), n->amount);
                break;
            case OKTG_BLUR:
                fprintf(f, " size_x=%.3f size_y=%.3f order=%d", n->size_x, n->size_y, n->order);
                break;
            case OKTG_DISTORT:
                fprintf(f, " strength=%.3f", n->strength);
                break;
            case OKTG_NORMALS:
                fprintf(f, " strength=%.3f", n->strength);
                break;
            case OKTG_BUMP:
                fprintf(f, " px=%.3f py=%.3f pz=%.3f dx=%.3f dy=%.3f dz=%.3f low=%d,%d,%d high=%d,%d,%d",
                        n->px, n->py, n->pz, n->dx, n->dy, n->dz,
                        n->low[0], n->low[1], n->low[2], n->high[0], n->high[1], n->high[2]);
                break;
            case OKTG_GLOWRECT:
                fprintf(f, " nx=%d ny=%d size_x=%.3f size_y=%.3f low=%d,%d,%d high=%d,%d,%d",
                        n->nx, n->ny, n->size_x, n->size_y,
                        n->low[0], n->low[1], n->low[2], n->high[0], n->high[1], n->high[2]);
                break;
            }
            fprintf(f, "\n");
        }
        if (g->output >= 0) fprintf(f, "oktg_output node=%d\n", g->output);
    }
}

static void graph_save_lines(FILE *f, const SceneConfig *cfg) {
    for (int gi = 0; gi < cfg->ngraph; gi++) {
        const TextureGraph *g = &cfg->graph[gi];
        fprintf(f, "texture %d size=%d\n", g->id, g->size);
        for (int i = 0; i < g->nnode; i++) {
            const GraphNode *n = &g->node[i];
            fprintf(f, "node %d op=%s", n->id, graph_op_name(n->op));
            if (n->input >= 0) fprintf(f, " input=%d", n->input);
            if (n->a >= 0) fprintf(f, " a=%d", n->a);
            if (n->b >= 0) fprintf(f, " b=%d", n->b);
            if (n->op == GOP_SOLID)
                fprintf(f, " colour=%d,%d,%d,%d", n->colour[0],n->colour[1],n->colour[2],n->colour[3]);
            if (n->op == GOP_NOISE) fprintf(f, " seed=%d frequency=%d", n->seed,n->frequency);
            if (n->op == GOP_GRADIENT) fprintf(f, " dir=%s", n->dir==0?"x":(n->dir==1?"y":"diag"));
            if (n->op == GOP_GLYPH) fprintf(f, " char=%c scale=%.3f", n->ch,n->sx);
            if (n->op == GOP_TRANSFORM)
                fprintf(f, " sx=%.3f sy=%.3f rotation=%.3f tx=%.3f ty=%.3f",n->sx,n->sy,n->rotation,n->tx,n->ty);
            if (n->op == GOP_TILE) fprintf(f, " nx=%d ny=%d", n->nx,n->ny);
            if (n->op == GOP_BLEND)
                fprintf(f, " mode=%s amount=%.3f", n->mode==0?"multiply":(n->mode==1?"add":"screen"),n->amount);
            if (n->op == GOP_COLOURISE)
                fprintf(f, " low=%d,%d,%d high=%d,%d,%d",n->low[0],n->low[1],n->low[2],n->high[0],n->high[1],n->high[2]);
            if (n->op == GOP_EMBOSS)
                fprintf(f, " strength=%.3f dir=%s",n->strength,n->dir==0?"x":(n->dir==1?"y":"diag"));
            fprintf(f, "\n");
        }
        if (g->output >= 0) fprintf(f, "output node=%d\n", g->output);
    }
    oktg_save_lines(f, cfg);
}

static void material_save_lines(FILE *f, const SceneConfig *cfg) {
    for (int i = 0; i < cfg->nmaterial; i++) {
        const MaterialDef *d = &cfg->material[i];
        if (d->type == MAT_GRAPH) {
            fprintf(f, "material %d type=graph texture=%d repeat=%.3f\n",
                    d->id, d->graph_id, d->repeat);
            continue;
        }
        if (d->type == MAT_OKTG) {
            fprintf(f, "material %d type=openktg graph=%s", d->id, d->oktg_graph);
            if (d->oktg_normal[0]) fprintf(f, " normal=%s", d->oktg_normal);
            fprintf(f, " repeat=%.3f\n", d->repeat);
            continue;
        }
        const char *type = d->type == MAT_BRUSHED ? "brushed-metal" :
                           (d->type == MAT_FLOOR ? "floor-plate" : "control-panel");
        fprintf(f, "material %d type=%s seed=%d base=%d,%d,%d grain=%s frequency=%d strength=%.3f scratches=%d plate=%.3f seam=%.3f wear=%.3f grid=%.3f density=%.3f glow=%.3f indicator=%d,%d,%d repeat=%.3f\n",
                d->id, type, d->seed, d->base[0], d->base[1], d->base[2],
                d->grain ? "vertical" : "horizontal", d->frequency, d->strength,
                d->scratches, d->plate, d->seam, d->wear, d->grid,
                d->density, d->glow, d->indicator[0], d->indicator[1], d->indicator[2], d->repeat);
    }
    static const char *sn[8] = {"wall","floor","ceiling","door","bed","panel","trim","vent"};
    int ids[8] = {cfg->surf_wall, cfg->surf_floor, cfg->surf_ceiling,
                  cfg->surf_door, cfg->surf_bed, cfg->surf_panel,
                  cfg->surf_trim, cfg->surf_vent};
    for (int i = 0; i < 8; i++) if (ids[i] >= 0)
        fprintf(f, "surface %s material=%d\n", sn[i], ids[i]);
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
    graph_save_lines(f, cfg);
    material_save_lines(f, cfg);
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

static int multi_is_scene(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    char line[256];
    int found = 0;
    while (fgets(line, sizeof line, f)) {
        char *p = line;
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p || *p == '#') continue;
        int id;
        if (sscanf(p, "room %d", &id) == 1 ||
            !strncmp(p, "connect ", 8)) { found = 1; break; }
    }
    fclose(f);
    return found;
}

static int wall_id(const char *w) {
    if (!strcmp(w, "back")) return 0;
    if (!strcmp(w, "front")) return 1;
    if (!strcmp(w, "left")) return 2;
    if (!strcmp(w, "right")) return 3;
    return -1;
}

static int multi_parse(const char *path, MultiScene *m) {
    memset(m, 0, sizeof *m);
    m->base.surf_wall = m->base.surf_floor = m->base.surf_ceiling = -1;
    m->base.surf_door = m->base.surf_bed = m->base.surf_panel = -1;
    m->base.surf_trim = m->base.surf_vent = -1;
    m->base.active_graph = -1;
    m->base.active_oktg = -1;
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    char line[256];
    while (fgets(line, sizeof line, f)) {
        char *p = line;
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p || *p == '#') continue;
        char a[64], wall_a[16], wall_b[16], host[64];
        int id, x, y, z, rot, init, room, other, door;
        float fx, fy, fz, w, d, h;
        if (sscanf(p, "scene %63s", a) == 1) { snprintf(m->id, sizeof m->id, "%s", a); continue; }
        if (!strncmp(p, "texture ", 8)) {
            if (graph_texture_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "openktg ", 8)) {
            if (oktg_graph_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "oktg_node ", 10)) {
            if (oktg_node_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "oktg_output ", 11)) {
            if (oktg_output_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "node ", 5)) {
            if (graph_node_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "output ", 7)) {
            if (graph_output_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "palette ", 8)) {
            if (palette_parse_line(&m->base, p) != 0) { fprintf(stderr, "parse fail palette: %s", p); fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "material ", 9)) {
            if (material_parse_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (!strncmp(p, "surface ", 8)) {
            if (surface_parse_line(&m->base, p) != 0) { fclose(f); return -1; }
            continue;
        }
        if (sscanf(p, "room %d x=%f z=%f width=%f depth=%f height=%f",
                   &id, &fx, &fz, &w, &d, &h) == 6) {
            if (id < 0 || id >= MAX_ROOMS || m->nrooms >= MAX_ROOMS) { fclose(f); return -1; }
            for (int i = 0; i < m->nrooms; i++) if (m->room[i].id == id) { fclose(f); return -1; }
            MultiRoom *r = &m->room[m->nrooms++];
            r->id = id; r->x = fx; r->z = fz; r->w = w; r->d = d; r->h = h;
            continue;
        }
        if (sscanf(p, "connect room=%d wall=%15s to=%d wall=%15s door=%d width=%f",
                   &room, wall_a, &other, wall_b, &door, &w) == 6) {
            if (m->nconn >= MAX_CONNECTIONS) { fclose(f); return -1; }
            MultiConn *c = &m->conn[m->nconn++];
            c->a = room; c->b = other; c->wa = wall_id(wall_a); c->wb = wall_id(wall_b);
            c->door = door; c->width = w;
            if (c->wa < 0 || c->wb < 0) { fclose(f); return -1; }
            continue;
        }
        if (sscanf(p, "spawn room=%d x=%f y=%f z=%f yaw=%d",
                   &room, &fx, &fy, &fz, &rot) == 5) {
            m->spawn_room = room; m->spawn_x = fx; m->spawn_y = fy; m->spawn_z = fz; m->spawn_yaw = rot;
            continue;
        }
        if (sscanf(p, "component %15s %d host=%63s init=%d",
                   a, &id, host, &init) == 4) {
            int type = scene_type(a);
            if (type < 0 || id < 0 || id >= (type == 0 ? DOOR_COUNT : (type == 1 ? SWITCH_COUNT : LIGHT_COUNT)) ||
                (init != 0 && init != 1) || m->base.ncomp >= SCENE_MAX_COMP ||
                scene_find(&m->base, type, id)) { fclose(f); return -1; }
            SceneComponent *c = &m->base.comp[m->base.ncomp++];
            c->type = type; c->id = id; c->init = init;
            snprintf(c->host, sizeof c->host, "%s", host);
            continue;
        }
        if (sscanf(p, "place %15s %d room=%d x=%f y=%f z=%f rotation=%d width=%f",
                   a, &id, &room, &fx, &fy, &fz, &rot, &w) == 8) {
            int type = scene_type(a);
            SceneComponent *c = (type >= 0) ? scene_find(&m->base, type, id) : NULL;
            if (!c || c->placed || type == 0) { fclose(f); return -1; }
            c->placed = 1; c->room = room; c->x = fx; c->y = fy; c->z = fz; c->rot = rot; c->width = w;
            continue;
        }
        if (sscanf(p, "prop bed %d room=%d x=%f y=%f z=%f rotation=%d",
                   &id, &room, &fx, &fy, &fz, &rot) == 6) {
            if (id < 0 || id >= SCENE_MAX_PROPS || m->base.nbeds >= SCENE_MAX_PROPS ||
                (rot != 0 && rot != 180)) { fclose(f); return -1; }
            m->base.bed[m->base.nbeds].x = fx;
            m->base.bed[m->base.nbeds].z = fz;
            m->base.bed[m->base.nbeds].rot = rot;
            m->base.bed[m->base.nbeds].room = room;
            m->base.nbeds++;
            continue;
        }
        if (sscanf(p, "link switch %d light %d", &id, &other) == 2) {
            if (id < 0 || id >= SWITCH_COUNT || other < 0 || other >= LIGHT_COUNT ||
                m->base.nlink >= SCENE_MAX_LINKS) { fclose(f); return -1; }
            for (int i = 0; i < m->base.nlink; i++)
                if (m->base.link[i].light_id == other) { fclose(f); return -1; }
            m->base.link[m->base.nlink].switch_id = id;
            m->base.link[m->base.nlink].light_id = other;
            m->base.nlink++;
            continue;
        }
        fclose(f); return -1;
    }
    fclose(f);

    if (!m->id[0] || m->nrooms < 1 || m->nrooms > MAX_ROOMS || m->nconn < 1 ||
        m->spawn_room < 0 || m->spawn_room >= m->nrooms) return -1;
    for (int i = 0; i < m->nrooms; i++) {
        MultiRoom *r = &m->room[i];
        if (r->id != i || r->w <= 1 || r->d <= 1 || r->h <= 1) return -1;
        for (int j = 0; j < i; j++) {
            MultiRoom *q = &m->room[j];
            if (fabsf(r->x - q->x) < (r->w + q->w) * 0.5f &&
                fabsf(r->z - q->z) < (r->d + q->d) * 0.5f) return -1;
        }
    }
    for (int i = 0; i < m->base.ncomp; i++) {
        SceneComponent *c = &m->base.comp[i];
        if (c->type == 0) {
            char want[16]; snprintf(want, sizeof want, "door.%d", c->id);
            if (strcmp(c->host, want) || c->placed) return -1;
        }
    }
    int maxid = -1;
    for (int i = 0; i < m->base.ncomp; i++) if (m->base.comp[i].type == 0 && m->base.comp[i].id > maxid) maxid = m->base.comp[i].id;
    if (maxid < 0) return -1;
    m->base.door_count = maxid + 1;
    for (int i = 0; i < m->base.door_count; i++) if (!scene_find(&m->base, 0, i)) return -1;
    maxid = -1;
    for (int i = 0; i < m->base.ncomp; i++) if (m->base.comp[i].type == 1 && m->base.comp[i].id > maxid) maxid = m->base.comp[i].id;
    if (maxid < 0) return -1;
    m->base.switch_count = maxid + 1;
    for (int i = 0; i < m->base.switch_count; i++) if (!scene_find(&m->base, 1, i)) return -1;
    maxid = -1;
    for (int i = 0; i < m->base.ncomp; i++) if (m->base.comp[i].type == 2 && m->base.comp[i].id > maxid) maxid = m->base.comp[i].id;
    if (maxid < 0) return -1;
    m->base.light_count = maxid + 1;
    for (int i = 0; i < m->base.light_count; i++) if (!scene_find(&m->base, 2, i)) return -1;
    if (m->base.door_count != m->nconn) return -1;
    if (m->base.switch_count > SWITCH_COUNT || m->base.light_count > LIGHT_COUNT) return -1;

    int used_wall[MAX_ROOMS][4];
    memset(used_wall, 0, sizeof used_wall);
    int used_door[DOOR_COUNT];
    memset(used_door, 0, sizeof used_door);
    for (int i = 0; i < m->nconn; i++) {
        MultiConn *c = &m->conn[i];
        if (c->a < 0 || c->a >= m->nrooms || c->b < 0 || c->b >= m->nrooms || c->a == c->b ||
            c->door < 0 || c->door >= m->base.door_count || used_door[c->door] ||
            c->width <= 0.2f) return -1;
        if (used_wall[c->a][c->wa] || used_wall[c->b][c->wb]) return -1;
        used_wall[c->a][c->wa] = used_wall[c->b][c->wb] = 1;
        used_door[c->door] = 1;
        MultiRoom *ra = &m->room[c->a], *rb = &m->room[c->b];
        if ((c->wa <= 1) != (c->wb <= 1)) return -1;
        if (c->wa <= 1) {
            if (fabsf(ra->x - rb->x) > 0.02f) return -1;
            float za = ra->z + (c->wa == 0 ? -ra->d * 0.5f : ra->d * 0.5f);
            float zb = rb->z + (c->wb == 0 ? -rb->d * 0.5f : rb->d * 0.5f);
            if (za < zb) {
                if (c->wa != 1 || c->wb != 0) return -1;
            } else if (za > zb) {
                if (c->wa != 0 || c->wb != 1) return -1;
            } else return -1;
            c->axis = 0; c->x = ra->x; c->z = (za + zb) * 0.5f;
            c->lo = za < zb ? za : zb; c->hi = za < zb ? zb : za;
        } else {
            if (fabsf(ra->z - rb->z) > 0.02f) return -1;
            float xa = ra->x + (c->wa == 2 ? -ra->w * 0.5f : ra->w * 0.5f);
            float xb = rb->x + (c->wb == 2 ? -rb->w * 0.5f : rb->w * 0.5f);
            if (xa < xb) {
                if (c->wa != 3 || c->wb != 2) return -1;
            } else if (xa > xb) {
                if (c->wa != 2 || c->wb != 3) return -1;
            } else return -1;
            c->axis = 1; c->z = ra->z; c->x = (xa + xb) * 0.5f;
            c->lo = xa < xb ? xa : xb; c->hi = xa < xb ? xb : xa;
        }
        if (c->width > ra->w * 0.9f || c->width > ra->d * 0.9f) return -1;
        /* Corridor is the rectangle between the two openings. Ensure it does
         * not overlap any room interior or another corridor. */
        for (int k = 0; k < m->nrooms; k++) {
            MultiRoom *r = &m->room[k];
            float rx0 = r->x - r->w * 0.5f, rx1 = r->x + r->w * 0.5f;
            float rz0 = r->z - r->d * 0.5f, rz1 = r->z + r->d * 0.5f;
            if (c->axis == 0) {
                float cx0 = c->x - c->width * 0.5f, cx1 = c->x + c->width * 0.5f;
                if (c->lo < rz1 && c->hi > rz0 && cx0 < rx1 && cx1 > rx0) {
                    int endpoint = (k == c->a || k == c->b) &&
                        (fabsf(c->lo - rz0) < 0.02f || fabsf(c->hi - rz1) < 0.02f ||
                         fabsf(c->lo - rz1) < 0.02f || fabsf(c->hi - rz0) < 0.02f);
                    if (!endpoint) return -1;
                }
            } else {
                float cz0 = c->z - c->width * 0.5f, cz1 = c->z + c->width * 0.5f;
                if (c->lo < rx1 && c->hi > rx0 && cz0 < rz1 && cz1 > rz0) {
                    int endpoint = (k == c->a || k == c->b) &&
                        (fabsf(c->lo - rx0) < 0.02f || fabsf(c->hi - rx1) < 0.02f ||
                         fabsf(c->lo - rx1) < 0.02f || fabsf(c->hi - rx0) < 0.02f);
                    if (!endpoint) return -1;
                }
            }
        }
    }
    for (int i = 0; i < m->nconn; i++) {
        for (int j = 0; j < i; j++) {
            MultiConn *a = &m->conn[i], *b = &m->conn[j];
            if (a->axis == b->axis) {
                if (a->axis == 0 && fabsf(a->x - b->x) < (a->width + b->width) * 0.5f &&
                    a->lo < b->hi && a->hi > b->lo) return -1;
                if (a->axis == 1 && fabsf(a->z - b->z) < (a->width + b->width) * 0.5f &&
                    a->lo < b->hi && a->hi > b->lo) return -1;
            } else {
                float ax0 = a->axis == 0 ? a->x - a->width*0.5f : a->lo;
                float ax1 = a->axis == 0 ? a->x + a->width*0.5f : a->hi;
                float az0 = a->axis == 0 ? a->lo : a->z - a->width*0.5f;
                float az1 = a->axis == 0 ? a->hi : a->z + a->width*0.5f;
                float bx0 = b->axis == 0 ? b->x - b->width*0.5f : b->lo;
                float bx1 = b->axis == 0 ? b->x + b->width*0.5f : b->hi;
                float bz0 = b->axis == 0 ? b->lo : b->z - b->width*0.5f;
                float bz1 = b->axis == 0 ? b->hi : b->z + b->width*0.5f;
                if (ax0 < bx1 && ax1 > bx0 && az0 < bz1 && az1 > bz0) return -1;
            }
        }
    }
    for (int i = 0; i < m->base.door_count; i++) if (!used_door[i]) return -1;
    for (int i = 0; i < m->base.ncomp; i++) {
        SceneComponent *c = &m->base.comp[i];
        if (c->type == 0) continue;
        char want[32];
        if (c->type == 1) snprintf(want, sizeof want, "switch.%d", c->id);
        else snprintf(want, sizeof want, "light.%d", c->id);
        if (!strcmp(c->host, "none")) {
            if (c->placed) return -1;
            continue;
        }
        if (strcmp(c->host, want) || !c->placed || c->room < 0 || c->room >= m->nrooms ||
            c->rot < 0 || c->rot % 90) return -1;
        MultiRoom *r = &m->room[c->room];
        if (c->x < -r->w*0.5f || c->x > r->w*0.5f ||
            c->z < -r->d*0.5f || c->z > r->d*0.5f ||
            c->y < 0 || c->y > r->h) return -1;
    }
    for (int i = 0; i < m->base.nbeds; i++) {
        SceneProp *b = &m->base.bed[i];
        if (b->room < 0 || b->room >= m->nrooms) return -1;
        MultiRoom *r = &m->room[b->room];
        if (b->x < -r->w*0.5f || b->x > r->w*0.5f ||
            b->z < -r->d*0.5f || b->z > r->d*0.5f) return -1;
    }
    MultiRoom *sr = &m->room[m->spawn_room];
    if (m->spawn_x < -sr->w*0.5f || m->spawn_x > sr->w*0.5f ||
        m->spawn_z < -sr->d*0.5f || m->spawn_z > sr->d*0.5f ||
        m->spawn_y < 0 || m->spawn_y > sr->h) return -1;
    for (int i = 0; i < m->base.nlink; i++)
        if (m->base.link[i].switch_id >= m->base.switch_count ||
            m->base.link[i].light_id >= m->base.light_count) return -1;
    /* Graph reachability from spawn room. */
    int seen[MAX_ROOMS] = {0};
    int queue[MAX_ROOMS], qh = 0, qt = 0;
    queue[qt++] = m->spawn_room; seen[m->spawn_room] = 1;
    while (qh < qt) {
        int r = queue[qh++];
        for (int i = 0; i < m->nconn; i++) {
            int o = -1;
            if (m->conn[i].a == r) o = m->conn[i].b;
            else if (m->conn[i].b == r) o = m->conn[i].a;
            if (o >= 0 && !seen[o]) { seen[o] = 1; queue[qt++] = o; }
        }
    }
    for (int i = 0; i < m->nrooms; i++) if (!seen[i]) return -1;
    if (material_validate(&m->base) != 0) return -1;
    return 0;
}

static int multi_save(const char *path, const MultiScene *m) {
    FILE *f = fopen(path, "w");
    if (!f) return -1;
    fprintf(f, "# GCS-3 multi-room scene\nscene %s\n", m->id);
    for (int i = 0; i < m->nrooms; i++)
        fprintf(f, "room %d x=%.3f z=%.3f width=%.3f depth=%.3f height=%.3f\n",
                m->room[i].id, m->room[i].x, m->room[i].z, m->room[i].w, m->room[i].d, m->room[i].h);
    for (int i = 0; i < m->nconn; i++) {
        static const char *wn[] = {"back","front","left","right"};
        fprintf(f, "connect room=%d wall=%s to=%d wall=%s door=%d width=%.3f\n",
                m->conn[i].a, wn[m->conn[i].wa], m->conn[i].b, wn[m->conn[i].wb],
                m->conn[i].door, m->conn[i].width);
    }
    fprintf(f, "spawn room=%d x=%.3f y=%.3f z=%.3f yaw=%d\n",
            m->spawn_room, m->spawn_x, m->spawn_y, m->spawn_z, m->spawn_yaw);
    for (int i = 0; i < m->base.ncomp; i++) {
        const SceneComponent *c = &m->base.comp[i];
        const char *type = c->type == 0 ? "door" : (c->type == 1 ? "switch" : "light");
        fprintf(f, "component %s %d host=%s init=%d\n", type, c->id, c->host, c->init);
        if (c->placed)
            fprintf(f, "place %s %d room=%d x=%.3f y=%.3f z=%.3f rotation=%d width=%.3f\n",
                    type, c->id, c->room, c->x, c->y, c->z, c->rot, c->width);
    }
    for (int i = 0; i < m->base.nbeds; i++)
        fprintf(f, "prop bed %d room=%d x=%.3f y=0.0 z=%.3f rotation=0\n",
                i, m->base.bed[i].room, m->base.bed[i].x, m->base.bed[i].z);
    for (int i = 0; i < m->base.nlink; i++)
        fprintf(f, "link switch %d light %d\n", m->base.link[i].switch_id, m->base.link[i].light_id);
    graph_save_lines(f, &m->base);
    material_save_lines(f, &m->base);
    fclose(f);
    return 0;
}

static void multi_apply(const MultiScene *m) {
    multi_cfg = *m;
    multi_mode = 1;
    door_count = m->base.door_count; switch_count = m->base.switch_count; light_count = m->base.light_count;
    for (int i = 0; i < DOOR_COUNT; i++) { doors[i].w = 0; door_axis[i] = 0; }
    for (int i = 0; i < m->nconn; i++) {
        MultiConn *c = &m->conn[i];
        doors[c->door].x = c->x; doors[c->door].z = c->z; doors[c->door].w = c->width;
        door_axis[c->door] = c->axis;
    }
    door0 = doors[0];
    for (int i = 0; i < SWITCH_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)&m->base, 1, i);
        switch_visible[i] = c && c->placed;
        switch_pos_x[i] = c ? m->room[c->room].x + c->x : 0;
        switch_pos_y[i] = c ? c->y : 1.5f;
        switch_pos_z[i] = c ? m->room[c->room].z + c->z : 0;
        switch_rot[i] = c ? c->rot : 0;
    }
    for (int i = 0; i < LIGHT_COUNT; i++) {
        SceneComponent *c = (SceneComponent *)scene_find((SceneConfig *)&m->base, 2, i);
        light_visible[i] = c && c->placed;
        light_pos_x[i] = c ? m->room[c->room].x + c->x : 0;
        light_pos_y[i] = c ? c->y : 3.5f;
        light_pos_z[i] = c ? m->room[c->room].z + c->z : 0;
        light_rot[i] = c ? c->rot : 0;
    }
    bed_count = m->base.nbeds;
    for (int i = 0; i < bed_count; i++) {
        int r = m->base.bed[i].room;
        if (r < 0 || r >= m->nrooms) r = m->spawn_room;
        bed_specs[i].x = m->room[r].x + m->base.bed[i].x;
        bed_specs[i].z = m->room[r].z + m->base.bed[i].z;
        bed_specs[i].rot = m->base.bed[i].rot;
    }
    spawn_x = m->room[m->spawn_room].x + m->spawn_x;
    spawn_y = m->spawn_y;
    spawn_z = m->room[m->spawn_room].z + m->spawn_z;
    spawn_yaw = m->spawn_yaw;
    player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
    player.yaw = (float)spawn_yaw;
}

/* ---- GCS-9/GCS-10 descriptor ingestion ---------------------------------- */
static cell world_collect_block;

static void world_free(void) {
    free(world.rooms); free(world.conns); free(world.comps); free(world.objects);
    memset(&world, 0, sizeof world);
    world_host_bytes = 0;
}

static int world_ingest(cell block) {
    int64_t t0 = now_ns();
    if (r0_tag(block) != T_BLOCK) {
        fprintf(stderr, "world: descriptor result is not a block\n");
        return -1;
    }
    cell p = r0_untag(block);
    int cells = (int)M[p + BLK_COUNT];
    if (cells < 11) { fprintf(stderr, "world: descriptor too short\n"); return -1; }
    cell *d = &M[p + BLK_DATA];
    int magic = (int)int_val(d[0]);
    int version = (int)int_val(d[1]);
    int units = (int)int_val(d[2]);
    int nr = (int)int_val(d[3]);
    int nc = (int)int_val(d[4]);
    int nk = (int)int_val(d[5]);
    int spawn_room = (int)int_val(d[6]);
    if (magic != 4609 || version != 1 || units != 1000) {
        fprintf(stderr, "world: bad header magic/version/units\n"); return -1;
    }
    if (nr < 1 || nc < 0 || nk < 0 || nr > 65535 || nc > 65535 || nk > 65535) {
        fprintf(stderr, "world: bad record counts\n"); return -1;
    }
    size_t need = 11u + (size_t)nr * 7u + (size_t)nc * 7u + (size_t)nk * 9u;
    if (need > (size_t)cells) { fprintf(stderr, "world: truncated descriptor\n"); return -1; }

    World w;
    memset(&w, 0, sizeof w);
    w.nrooms = nr; w.nconn = nc; w.ncomp = nk;
    w.rooms = (WorldRoom *)calloc((size_t)nr, sizeof *w.rooms);
    w.conns = (WorldConn *)calloc((size_t)(nc ? nc : 1), sizeof *w.conns);
    w.comps = (WorldComp *)calloc((size_t)(nk ? nk : 1), sizeof *w.comps);
    if (!w.rooms || !w.conns || !w.comps) { free(w.rooms); free(w.conns); free(w.comps); return -1; }

    int base = 11;
    for (int i = 0; i < nr; i++) {
        WorldRoom *r = &w.rooms[i];
        r->id = (int)int_val(d[base + 0]);
        r->x = (float)int_val(d[base + 1]) / 1000.0f;
        r->z = (float)int_val(d[base + 2]) / 1000.0f;
        r->w = (float)int_val(d[base + 3]) / 1000.0f;
        r->d = (float)int_val(d[base + 4]) / 1000.0f;
        r->h = (float)int_val(d[base + 5]) / 1000.0f;
        r->palette = (int)int_val(d[base + 6]);
        if (r->id != i || !isfinite(r->x) || !isfinite(r->z) ||
            !(r->w > 1.0f) || !(r->d > 1.0f) || !(r->h > 1.0f) ||
            r->palette < 0 || r->palette >= MAX_PALETTES) {
            fprintf(stderr, "world: invalid room %d\n", i);
            free(w.rooms); free(w.conns); free(w.comps); return -1;
        }
        base += 7;
    }
    int conn_base = base;
    for (int i = 0; i < nc; i++) {
        WorldConn *c = &w.conns[i];
        c->id = (int)int_val(d[base + 0]);
        c->a = (int)int_val(d[base + 1]);
        c->b = (int)int_val(d[base + 2]);
        c->wa = (int)int_val(d[base + 3]);
        c->wb = (int)int_val(d[base + 4]);
        c->width = (float)int_val(d[base + 5]) / 1000.0f;
        c->kind = (int)int_val(d[base + 6]);
        if (c->id != i || c->a < 0 || c->a >= nr || c->b < 0 || c->b >= nr ||
            c->a == c->b || c->width <= 0.1f || c->kind < 0 || c->kind > 1 ||
            !(((c->wa <= 1 && c->wb <= 1) || (c->wa >= 2 && c->wb >= 2)) && c->wa != c->wb)) {
            fprintf(stderr, "world: invalid connection %d\n", i);
            free(w.rooms); free(w.conns); free(w.comps); return -1;
        }
        base += 7;
    }
    for (int i = 0; i < nk; i++) {
        WorldComp *k = &w.comps[i];
        k->id = (int)int_val(d[base + 0]);
        k->type = (int)int_val(d[base + 1]);
        k->room = (int)int_val(d[base + 2]);
        k->x = (float)int_val(d[base + 3]) / 1000.0f;
        k->y = (float)int_val(d[base + 4]) / 1000.0f;
        k->z = (float)int_val(d[base + 5]) / 1000.0f;
        k->rot = (int)int_val(d[base + 6]);
        k->width = (float)int_val(d[base + 7]) / 1000.0f;
        k->init = (int)int_val(d[base + 8]);
        if (k->id != i || (k->type != 1 && k->type != 2) ||
            k->room < 0 || k->room >= nr || !isfinite(k->x) || !isfinite(k->y) ||
            !isfinite(k->z) || k->width <= 0.0f || k->init < 0 || k->init > 1) {
            fprintf(stderr, "world: invalid component %d\n", i);
            free(w.rooms); free(w.conns); free(w.comps); return -1;
        }
        WorldRoom *r = &w.rooms[k->room];
        if (k->x < -r->w * 0.5f || k->x > r->w * 0.5f ||
            k->z < -r->d * 0.5f || k->z > r->d * 0.5f ||
            k->y < 0.0f || k->y > r->h) {
            fprintf(stderr, "world: component %d outside room\n", i);
            free(w.rooms); free(w.conns); free(w.comps); return -1;
        }
        base += 9;
    }
    int64_t t1 = now_ns();

    /* Derive corridor geometry from room records; the host has no grid rule. */
    for (int i = 0; i < nc; i++) {
        WorldConn *c = &w.conns[i];
        WorldRoom *ra = &w.rooms[c->a], *rb = &w.rooms[c->b];
        if (c->wa <= 1) {
            if (fabsf(ra->x - rb->x) > 0.02f) goto bad_geom;
            float za = ra->z + (c->wa == 0 ? -ra->d * 0.5f : ra->d * 0.5f);
            float zb = rb->z + (c->wb == 0 ? -rb->d * 0.5f : rb->d * 0.5f);
            float lo = za < zb ? za : zb;
            float hi = za < zb ? zb : za;
            if (hi < lo || c->width > ra->w * 0.9f || c->width > ra->d * 0.9f ||
                c->width > rb->w * 0.9f || c->width > rb->d * 0.9f) goto bad_geom;
            c->axis = 0; c->x = ra->x; c->z = (za + zb) * 0.5f; c->lo = lo; c->hi = hi;
        } else {
            if (fabsf(ra->z - rb->z) > 0.02f) goto bad_geom;
            float xa = ra->x + (c->wa == 2 ? -ra->w * 0.5f : ra->w * 0.5f);
            float xb = rb->x + (c->wb == 2 ? -rb->w * 0.5f : rb->w * 0.5f);
            float lo = xa < xb ? xa : xb;
            float hi = xa < xb ? xb : xa;
            if (hi < lo || c->width > ra->w * 0.9f || c->width > ra->d * 0.9f ||
                c->width > rb->w * 0.9f || c->width > rb->d * 0.9f) goto bad_geom;
            c->axis = 1; c->z = ra->z; c->x = (xa + xb) * 0.5f; c->lo = lo; c->hi = hi;
        }
    }
    if (spawn_room < 0 || spawn_room >= nr) goto bad_geom;
    {
        WorldRoom *r = &w.rooms[spawn_room];
        float sx = (float)int_val(d[7]) / 1000.0f;
        float sy = (float)int_val(d[8]) / 1000.0f;
        float sz = (float)int_val(d[9]) / 1000.0f;
        int yaw = (int)int_val(d[10]);
        if (!isfinite(sx) || !isfinite(sy) || !isfinite(sz) ||
            sx < -r->w * 0.5f || sx > r->w * 0.5f ||
            sz < -r->d * 0.5f || sz > r->d * 0.5f ||
            sy < 0.0f || sy > r->h) goto bad_geom;
        w.spawn_room = spawn_room;
        w.spawn_x = sx; w.spawn_y = sy; w.spawn_z = sz; w.spawn_yaw = yaw;
    }
    {
        char *seen = (char *)calloc((size_t)nr, 1);
        int *queue = (int *)malloc((size_t)nr * sizeof *queue);
        if (!seen || !queue) { free(seen); free(queue); goto bad_geom; }
        int qh = 0, qt = 0;
        queue[qt++] = w.spawn_room; seen[w.spawn_room] = 1;
        while (qh < qt) {
            int r = queue[qh++];
            for (int i = 0; i < nc; i++) {
                int o = w.conns[i].a == r ? w.conns[i].b :
                        (w.conns[i].b == r ? w.conns[i].a : -1);
                if (o >= 0 && !seen[o]) { seen[o] = 1; queue[qt++] = o; }
            }
        }
        int reachable = 1;
        for (int i = 0; i < nr; i++) if (!seen[i]) reachable = 0;
        free(seen); free(queue);
        if (!reachable) goto bad_geom;
    }
    int64_t t2 = now_ns();

    world_free();
    world = w;
    world_mode = 1;
    world_host_bytes = sizeof(World) + (size_t)nr * sizeof(WorldRoom) +
                       (size_t)nc * sizeof(WorldConn) + (size_t)nk * sizeof(WorldComp);
    world_ingest_ms = (double)(t1 - t0) / 1e6;
    world_geom_ms = (double)(t2 - t1) / 1e6;
    (void)conn_base;
    return 0;

bad_geom:
    fprintf(stderr, "world: invalid geometry/reachability/spawn\n");
    free(w.rooms); free(w.conns); free(w.comps);
    return -1;
}

#define OBJECT_MAGIC 4711
#define OBJECT_VERSION 1
#define OBJECT_HEADER_CELLS 4
#define OBJECT_CELLS 10
#define OBJECT_MAX 4096

static int world_ingest_objects(cell block) {
    int64_t t0 = now_ns();
    if (r0_tag(block) != T_BLOCK) {
        fprintf(stderr, "world: object descriptor is not a block\n");
        return -1;
    }
    if (world.nrooms < 1) {
        fprintf(stderr, "world: objects require ingested architecture\n");
        return -1;
    }
    cell p = r0_untag(block);
    cell cells = M[p + BLK_COUNT];
    if (cells < OBJECT_HEADER_CELLS) return -1;
    cell *d = &M[p + BLK_DATA];
    int magic = (int)int_val(d[0]);
    int version = (int)int_val(d[1]);
    int units = (int)int_val(d[2]);
    int n = (int)int_val(d[3]);
    if (magic != OBJECT_MAGIC || version != OBJECT_VERSION || units != 1000 ||
        n < 0 || n > OBJECT_MAX) {
        fprintf(stderr, "world: bad object header magic/version/units/count\n");
        return -1;
    }
    if ((size_t)OBJECT_HEADER_CELLS + (size_t)n * OBJECT_CELLS > (size_t)cells) {
        fprintf(stderr, "world: truncated object descriptor\n");
        return -1;
    }
    WorldObject *objs = (WorldObject *)calloc((size_t)(n ? n : 1), sizeof *objs);
    if (!objs) return -1;

    int64_t t1 = now_ns();
    for (int i = 0; i < n; i++) {
        int base = OBJECT_HEADER_CELLS + i * OBJECT_CELLS;
        WorldObject *o = &objs[i];
        o->id = (int)int_val(d[base + 0]);
        o->type = (int)int_val(d[base + 1]);
        o->room = (int)int_val(d[base + 2]);
        o->x = (float)int_val(d[base + 3]) / 1000.0f;
        o->y = (float)int_val(d[base + 4]) / 1000.0f;
        o->z = (float)int_val(d[base + 5]) / 1000.0f;
        o->rot = (int)int_val(d[base + 6]);
        o->scale = (float)int_val(d[base + 7]) / 100.0f;
        o->material = (int)int_val(d[base + 8]);
        o->flags = (int)int_val(d[base + 9]);
        if (o->id != i || o->type < 0 || o->type > 18 ||
            o->room < 0 || o->room >= world.nrooms ||
            (o->rot != 0 && o->rot != 90 && o->rot != 180 && o->rot != 270) ||
            o->scale < 0.5f || o->scale > 2.0f ||
            o->material < 0 || o->material > 9 ||
            o->flags < 0 || o->flags > 7) {
            fprintf(stderr, "world: invalid object %d\n", i);
            free(objs);
            return -1;
        }
        WorldRoom *r = &world.rooms[o->room];
        if (!isfinite(o->x) || !isfinite(o->y) || !isfinite(o->z) ||
            fabsf(o->x) > r->w * 0.5f || fabsf(o->z) > r->d * 0.5f ||
            o->y < 0.0f || o->y > r->h) {
            fprintf(stderr, "world: object %d outside room\n", i);
            free(objs);
            return -1;
        }
    }
    if (world.objects) {
        size_t old_bytes = (size_t)world.nobj * sizeof(WorldObject);
        world_host_bytes = world_host_bytes > old_bytes ? world_host_bytes - old_bytes : 0;
    }
    free(world.objects);
    world.objects = objs;
    world.nobj = n;
    world_host_bytes += (size_t)n * sizeof(WorldObject);
    world_object_ingest_ms = (double)(now_ns() - t1) / 1e6;
    (void)t0;
    return 0;
}

static cell world_make_block(cell command) {
    int n = r0_s1_run_persistent(command);
    if (!r0_s1_ran_cleanly() || n != 1) {
        fprintf(stderr, "world: Glon build failed n=%d halt=%d\n", n, r0_s1_halt_reason());
        return R0_NONE;
    }
    return r0_s1_result(0, n);
}

static int world_build(cell command) {
    int64_t t0 = now_ns();
    cell block = world_make_block(command);
    world_build_ms = (double)(now_ns() - t0) / 1e6;
    if (block == R0_NONE) return -1;
    int rc = world_ingest(block);
    /* The descriptor is copied into host arrays; it is now reclaimable. */
    if (world_collect_block != 0) run_block(world_collect_block, "world collect");
    return rc;
}

static void world_load_glon(void) {
    char path[4096];
    init_runtime();
    snprintf(path, sizeof path, "%s/jupyter/prelude.glon", root_dir);
    load_file(path);
    snprintf(path, sizeof path, "%s/experiments/glon-gcs11-materials/world.glon", root_dir);
    load_file(path);
    snprintf(path, sizeof path, "%s/experiments/glon-gcs11-materials/arch.glon", root_dir);
    load_file(path);
    world_collect_block = parse_source("[ world/collect ]", "world collect");
    world_glon_ready = 1;
}

static const char *world_material_path(void) {
    const char *env = getenv("GCS9_MATERIALS");
    static char path[4096];
    if (env && *env) return env;
    snprintf(path, sizeof path, "%s/experiments/glon-gcs11-materials/scenes/spacecraft.gcs", root_dir);
    return path;
}

static void world_compute_route(void) {
    world_route_len = 0;
    int nr = world.nrooms;
    if (nr < 1 || nr > 255) return;
    int *parent = (int *)malloc((size_t)nr * sizeof *parent);
    int *queue = (int *)malloc((size_t)nr * sizeof *queue);
    if (!parent || !queue) { free(parent); free(queue); return; }
    for (int i = 0; i < nr; i++) parent[i] = -1;
    int qh = 0, qt = 0, farthest = world.spawn_room;
    parent[world.spawn_room] = world.spawn_room;
    queue[qt++] = world.spawn_room;
    while (qh < qt) {
        int r = queue[qh++];
        farthest = r;
        for (int i = 0; i < world.nconn; i++) {
            int o = world.conns[i].a == r ? world.conns[i].b :
                    (world.conns[i].b == r ? world.conns[i].a : -1);
            if (o >= 0 && parent[o] < 0) { parent[o] = r; queue[qt++] = o; }
        }
    }
    int n = 0;
    for (int r = farthest; r != world.spawn_room && n < 255; r = parent[r]) {
        world_route[n++] = (char)r;
    }
    world_route[n++] = (char)world.spawn_room;
    for (int i = 0; i < n / 2; i++) {
        char t = world_route[i]; world_route[i] = world_route[n - 1 - i]; world_route[n - 1 - i] = t;
    }
    world_route_len = n;
    free(parent); free(queue);
}

static void world_apply(void) {
    multi_mode = 0;
    world_mode = 1;
    door_count = 0; switch_count = 0; light_count = 0; bed_count = 0;
    if (gva_mode) {
        /* One data-driven bridge/laboratory door and a bridge switch. */
        for (int i = 0; i < world.nconn; i++) {
            WorldConn *c = &world.conns[i];
            if ((c->a == 0 && c->b == 3) || (c->a == 3 && c->b == 0)) {
                door_count = 1;
                doors[0].x = c->x; doors[0].z = c->z; doors[0].w = c->width;
                door_axis[0] = c->axis; door0 = doors[0]; gva_door_conn = i;
                break;
            }
        }
        for (int i = 0; i < DOOR_COUNT; i++) { door_open[i] = 0; door_target[i] = 0; door_timer[i] = 0; }
        for (int i = 0; i < switch_count; i++) switch_state[i] = 0;
        if (world.nrooms > 0) {
            gva_weapon_pickup = (Vector3){world.rooms[0].x + 4.6f, 1.0f, world.rooms[0].z - 2.4f};
        }
        for (int i = 0; i < world.nrooms; i++) {
            if (world.rooms[i].id == 5) {
                gva_spawn_alien = (Vector3){world.rooms[i].x, 0.0f, world.rooms[i].z};
                gva_patrol_pts[0] = (Vector3){gva_spawn_alien.x - 1.8f, 0.0f, gva_spawn_alien.z + 1.5f};
                gva_patrol_pts[1] = (Vector3){gva_spawn_alien.x + 1.8f, 0.0f, gva_spawn_alien.z + 1.5f};
                gva_patrol_pts[2] = (Vector3){gva_spawn_alien.x + 1.8f, 0.0f, gva_spawn_alien.z - 1.5f};
                gva_patrol_pts[3] = (Vector3){gva_spawn_alien.x - 1.8f, 0.0f, gva_spawn_alien.z - 1.5f};
                gva_patrol_i = 0;
                gva_alien = gva_spawn_alien;
                break;
            }
        }
    }
    if (world.spawn_room >= 0 && world.spawn_room < world.nrooms) {
        WorldRoom *r = &world.rooms[world.spawn_room];
        spawn_x = r->x + world.spawn_x;
        spawn_y = world.spawn_y;
        spawn_z = r->z + world.spawn_z;
        spawn_yaw = world.spawn_yaw;
        player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
        player.yaw = (float)spawn_yaw;
        player.pitch = -4.0f;
    }
    world_compute_route();
}

static int world_prepare(int rows, int cols, int seed) {
    if (!world_glon_ready) world_load_glon();
    if (scene_parse(world_material_path(), &world_mat_cfg) != 0) {
        fprintf(stderr, "world: cannot parse material scene %s\n", world_material_path());
        return -1;
    }
    world_new_surfaces = world_mat_cfg.surf_trim >= 0 && world_mat_cfg.surf_vent >= 0;
    char src[128];
    snprintf(src, sizeof src, "[ world/build-grid %d %d %d ]", rows, cols, seed);
    cell command = parse_source(src, "world build command");
    int64_t t0 = now_ns();
    if (world_build(command) != 0) return -1;
    int64_t t1 = now_ns();
    if (material_prepare(&world_mat_cfg) != 0) return -1;
    world_material_ms = (double)(now_ns() - t1) / 1e6;
    world_apply();
    fprintf(stderr, "WORLD startup rooms=%d connections=%d components=%d build=%.3f ms ingest=%.3f ms geom=%.3f ms material=%.3f ms host_bytes=%zu loader=%ld heap=%ld gc=%ld\n",
            world.nrooms, world.nconn, world.ncomp, world_build_ms,
            world_ingest_ms, world_geom_ms, world_material_ms,
            world_host_bytes, (long)M[GC_LOADER_HP], r0_s1_heap_high(),
            r0_s1_gc_count());
    (void)t0;
    return 0;
}

static void glon_load_common(const SceneConfig *base) {
    char path[4096];
    init_runtime();
    snprintf(path, sizeof path, "%s/jupyter/prelude.glon", root_dir);
    load_file(path);
    snprintf(path, sizeof path, "%s/experiments/glon-gcs5-texture-graphs/host-components.glon", root_dir);
    load_file(path);
    if (scene_inject(base) != 0) fail("scene configuration injection");
    if (material_prepare(base) != 0) fail("material preparation");
    tick_block1 = parse_source("[ host/tick-1 ]", "component tick 1");
    tick_block7 = parse_source("[ host/tick ]", "component tick 7");
    reset_block = parse_source("[ host/reset ]", "component reset");
    char src[2048];
    size_t used = 0;
    used += (size_t)snprintf(src + used, sizeof src - used, "[ values [ ");
    for (int i = 0; i < DOOR_COUNT; i++)
        used += (size_t)snprintf(src + used, sizeof src - used,
            "block-at host/open %d block-at host/target %d block-at host/timer %d ", i, i, i);
    for (int i = 0; i < SWITCH_COUNT; i++)
        used += (size_t)snprintf(src + used, sizeof src - used, "block-at host/switch %d ", i);
    for (int i = 0; i < LIGHT_COUNT; i++)
        used += (size_t)snprintf(src + used, sizeof src - used, "block-at host/light %d ", i);
    used += (size_t)snprintf(src + used, sizeof src - used, "] ]");
    status_block = parse_source(src, "component status");
    for (int i = 0; i < DOOR_COUNT; i++) { last_near[i] = -1; last_blocked[i] = -1; }
}

static void load_session_with_config(const SceneConfig *cfg) {
    multi_mode = 0;
    scene_apply(cfg);
    glon_load_common(cfg);
}

static void load_multi_session(const MultiScene *m) {
    multi_mode = 1;
    multi_apply(m);
    glon_load_common(&m->base);
}

static void load_session(void) {
    char path[4096];
    const char *env = getenv("GCS_CONFIG");
    if (env && *env) snprintf(path, sizeof path, "%s", env);
    else snprintf(path, sizeof path, "%s/experiments/glon-gcs5-texture-graphs/scene.gcs", root_dir);
    if (multi_is_scene(path)) {
        if (multi_parse(path, &multi_cfg) != 0) {
            fprintf(stderr, "glon-gcs5: cannot load multi-room config %s\n", path);
            exit(2);
        }
        load_multi_session(&multi_cfg);
    } else {
        if (scene_parse(path, &scene_cfg) != 0) {
            fprintf(stderr, "glon-gcs5: cannot load scene config %s\n", path);
            exit(2);
        }
        load_session_with_config(&scene_cfg);
    }
}

static int reload_from_config(const char *path) {
    SceneConfig cfg;
    if (scene_parse(path, &cfg) != 0) return -1;
    scene_cfg = cfg;
    load_session_with_config(&cfg);
    return 0;
}

static int reload_from_multi(const char *path) {
    MultiScene m;
    if (multi_parse(path, &m) != 0) return -1;
    multi_cfg = m;
    load_multi_session(&m);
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

static int world_point_in_walkable(float x, float z);
static int world_object_collision(float x, float z);
static int door_leaf_collision(float x, float z);
static int world_room_at(float x, float z);

static void gva_build_interactions(void);

static int gva_read_status(void) {
    int n = r0_s1_run_persistent(gva_status_block);
    if (!r0_s1_ran_cleanly() || n != GVA_STATUS_COUNT) {
        fprintf(stderr, "gva: status n=%d clean=%d halt=%d\n", n, r0_s1_ran_cleanly(), r0_s1_halt_reason());
        glon_errors++;
        return -1;
    }
    int old_has = gva_has_weapon, old_pickup = gva_pickup_visible;
    for (int i = 0; i < GVA_STATUS_COUNT; i++) gva_status[i] = (int)int_val(r0_s1_result(i, n));
    gva_has_weapon = gva_status[2];
    gva_pickup_visible = gva_status[3];
    (void)old_has; (void)old_pickup;
    if (door_count > 0) {
        door_open[0] = gva_status[8];
        door_target[0] = gva_status[9];
    }
    if (switch_count > 0) switch_state[0] = gva_status[7];
    return 0;
}

static int gva_tick(void) {
    if (run_block(gva_tick_block, "gva tick") != 0) return -1;
    return gva_read_status();
}

static void gva_build_interactions(void);

static int gva_load(void) {
    char path[4096];
    snprintf(path, sizeof path, "%s/experiments/gva-playable-encounter/gameplay.glon", root_dir);
    load_file(path);
    gva_tick_block = parse_source("[ gva/tick ]", "gva tick block");
    gva_reset_block = parse_source("[ gva/reset ]", "gva reset block");
    gva_status_block = parse_source("[ values [ gva/player-health gva/ammo gva/has-weapon gva/pickup-visible gva/alien-health gva/alien-state gva/result gva/switch gva/door-open gva/door-target gva/attack-event gva/hit-event gva/fire-event gva/move-mode gva/objective gva/awareness gva/detect-reason gva/scanner-detected gva/detect-range gva/detect-fov gva/hearing-range gva/scanner-range block-at gva/a-health 0 block-at gva/a-state 0 block-at gva/a-aware 0 block-at gva/a-active 0 block-at gva/a-health 1 block-at gva/a-state 1 block-at gva/a-aware 1 block-at gva/a-active 1 block-at gva/a-health 2 block-at gva/a-state 2 block-at gva/a-aware 2 block-at gva/a-active 2 block-at gva/a-health 3 block-at gva/a-state 3 block-at gva/a-aware 3 block-at gva/a-active 3 block-at gva/a-health 4 block-at gva/a-state 4 block-at gva/a-aware 4 block-at gva/a-active 4 block-at gva/c-state 0 block-at gva/c-health 0 block-at gva/c-state 1 block-at gva/c-health 1 block-at gva/c-timer 0 block-at gva/c-timer 1 gva/music-on block-at gva/item-taken 0 block-at gva/item-taken 1 block-at gva/item-taken 2 gva/health-packs gva/ammo-packs gva/med-uses gva/max-health gva/ammo-cap gva/health-pack-amount gva/ammo-pickup-amount gva/med-station-amount ] ]", "gva status block");
    if (run_block(gva_reset_block, "gva reset") != 0) return -1;
    if (gva_read_status() != 0) return -1;
    gva_build_interactions();
    return 0;
}

static float gva_distance2(float ax, float az, float bx, float bz) {
    float dx = ax - bx, dz = az - bz;
    return dx * dx + dz * dz;
}

static int gva_point_blocked(float x, float z) {
    if (!world_point_in_walkable(x, z)) return 1;
    if (world_object_collision(x, z)) return 1;
    if (door_count > 0 && door_leaf_collision(x, z)) return 1;
    return 0;
}

static int gva_object_ray_point_blocked(float x, float y, float z);
static int gva_ray_point_blocked(float x, float y, float z, int *why) {
    if (!world_point_in_walkable(x, z)) { *why = 1; return 1; }
    if (door_count > 0 && y < DOOR_H) {
        for (int i = 0; i < door_count; i++) {
            if (doors[i].w <= 0.01f) continue;
            float travel = (doors[i].w * 0.5f) * (float)door_open[i] / (float)OPEN_MAX;
            Rectangle parts[4];
            if (door_axis[i] == 0) {
                parts[0] = (Rectangle){doors[i].x - doors[i].w*0.5f, doors[i].z - 0.12f,
                                       doors[i].w*0.5f - travel, 0.24f};
                parts[1] = (Rectangle){doors[i].x + travel, doors[i].z - 0.12f,
                                       doors[i].w*0.5f - travel, 0.24f};
                parts[2] = (Rectangle){doors[i].x - doors[i].w*0.5f - 0.25f, doors[i].z - 0.2f, 0.25f, 0.4f};
                parts[3] = (Rectangle){doors[i].x + doors[i].w*0.5f, doors[i].z - 0.2f, 0.25f, 0.4f};
            } else {
                parts[0] = (Rectangle){doors[i].x - 0.12f, doors[i].z - doors[i].w*0.5f,
                                       0.24f, doors[i].w*0.5f - travel};
                parts[1] = (Rectangle){doors[i].x - 0.12f, doors[i].z + travel,
                                       0.24f, doors[i].w*0.5f - travel};
                parts[2] = (Rectangle){doors[i].x - 0.2f, doors[i].z - doors[i].w*0.5f - 0.25f, 0.4f, 0.25f};
                parts[3] = (Rectangle){doors[i].x - 0.2f, doors[i].z + doors[i].w*0.5f, 0.4f, 0.25f};
            }
            for (int k = 0; k < 4; k++) {
                if (parts[k].width > 0.01f && parts[k].height > 0.01f &&
                    x >= parts[k].x && x <= parts[k].x + parts[k].width &&
                    z >= parts[k].y && z <= parts[k].y + parts[k].height) {
                    *why = 3; return 1;
                }
            }
        }
    }
    if (world_mode && gva_object_ray_point_blocked(x, y, z)) {
        *why = 2; return 1;
    }
    return 0;
}

static int gva_los_detail3(Vector3 from, Vector3 to, float *block_t,
                           int *reason, Vector3 *block_point) {
    float dx = to.x - from.x, dy = to.y - from.y, dz = to.z - from.z;
    float len = sqrtf(dx*dx + dy*dy + dz*dz);
    if (block_t) *block_t = -1.0f;
    if (reason) *reason = 0;
    if (len < 0.05f) return 1;
    int steps = (int)(len / 0.10f);
    if (steps < 4) steps = 4;
    if (steps > 160) steps = 160;
    for (int i = 1; i < steps; i++) {
        float t = (float)i / (float)steps;
        float x = from.x + dx*t, y = from.y + dy*t, z = from.z + dz*t;
        int why = 0;
        if (gva_ray_point_blocked(x, y, z, &why)) {
            if (block_t) *block_t = t;
            if (reason) *reason = why;
            if (block_point) *block_point = (Vector3){x, y, z};
            return 0;
        }
    }
    return 1;
}

static int gva_los(float ax, float az, float bx, float bz) {
    return gva_los_detail3((Vector3){ax, 1.7f, az}, (Vector3){bx, 1.0f, bz},
                           NULL, NULL, NULL);
}

static int gva_actor_active(int i);
static Vector3 gva_cocoon_pos[2];

static int gva_target_aabb(int target, float *cx, float *cz, float *hx, float *hz,
                           float *y0, float *y1) {
    if (target >= 0 && target < GVA_ACTOR_COUNT) {
        *cx = gva_actors[target].pos.x; *cz = gva_actors[target].pos.z;
        if (target == 0) { *hx = 0.65f; *hz = 0.65f; *y0 = 0.05f; *y1 = 1.85f; }
        else { *hx = 0.45f; *hz = 0.45f; *y0 = 0.02f; *y1 = 0.50f; }
        return 1;
    }
    if (target >= 10 && target < 12) {
        *cx = gva_cocoon_pos[target-10].x; *cz = gva_cocoon_pos[target-10].z;
        *hx = *hz = 0.70f; *y0 = 0.02f; *y1 = 1.40f; return 1;
    }
    return 0;
}

static int gva_ray_target_aabb(Ray ray, int target, float max_distance, float *out_distance) {
    float cx, cz, hx, hz, y0, y1;
    if (!gva_target_aabb(target, &cx, &cz, &hx, &hz, &y0, &y1)) return 0;
    float mn[3] = {cx - hx, y0, cz - hz};
    float mx[3] = {cx + hx, y1, cz + hz};
    float p[3] = {ray.position.x, ray.position.y, ray.position.z};
    float d[3] = {ray.direction.x, ray.direction.y, ray.direction.z};
    float tmin = 0.0f, tmax = max_distance;
    for (int i = 0; i < 3; i++) {
        if (fabsf(d[i]) < 1e-6f) {
            if (p[i] < mn[i] || p[i] > mx[i]) return 0;
            continue;
        }
        float t1 = (mn[i] - p[i]) / d[i];
        float t2 = (mx[i] - p[i]) / d[i];
        if (t1 > t2) { float t = t1; t1 = t2; t2 = t; }
        if (t1 > tmin) tmin = t1;
        if (t2 < tmax) tmax = t2;
        if (tmin > tmax) return 0;
    }
    if (tmin < 0.05f) tmin = 0.05f;
    if (tmin > max_distance) return 0;
    *out_distance = tmin;
    return 1;
}

static int gva_hit_alien(void) {
    GvaShotInfo *d = &gva_shot;
    gva_shot_target = -1;
    d->valid = 1; d->sphere_hit = 0; d->los = 0; d->range_ok = 0;
    d->distance = 0.0f; d->intersect_distance = 0.0f; d->blocked_t = -1.0f;
    d->blocked_reason = 0; d->damage = 0; d->result = "MISS";
    d->ray_pos = player.pos;
    float yaw = player.yaw * DEG2RAD;
    float pitch = player.pitch * DEG2RAD;
    Vector3 dir = {sinf(yaw) * cosf(pitch), sinf(pitch), -cosf(yaw) * cosf(pitch)};
    d->ray_dir = dir;
    d->intersect = (Vector3){player.pos.x + dir.x * 60.0f,
                             player.pos.y + dir.y * 60.0f,
                             player.pos.z + dir.z * 60.0f};
    Ray ray = {player.pos, dir};
    int best = -1;
    float best_t = 1.0e9f;
    for (int i = 0; i < GVA_ACTOR_COUNT + 2; i++) {
        int target = i < GVA_ACTOR_COUNT ? i : (10 + (i - GVA_ACTOR_COUNT));
        if (i < GVA_ACTOR_COUNT) {
            if (!gva_actor_active(i)) continue;
        } else {
            if (gva_status[GVA_S_C0_STATE + (i-GVA_ACTOR_COUNT)*2] >= 3) continue;
        }
        float t;
        if (!gva_ray_target_aabb(ray, target, 60.0f, &t)) continue;
        float cx, cz, hx, hz, y0, y1;
        gva_target_aabb(target, &cx, &cz, &hx, &hz, &y0, &y1);
        Vector3 c = {cx, (y0+y1)*0.5f, cz};
        if (!gva_los_detail3(player.pos, c, NULL, NULL, NULL)) continue;
        if (t < best_t) { best_t = t; best = target; }
    }
    if (best >= 0) {
        gva_shot_target = best;
        d->sphere_hit = 1; d->los = 1; d->range_ok = 1;
        d->intersect_distance = best_t;
        d->intersect = (Vector3){player.pos.x + dir.x * best_t,
                                 player.pos.y + dir.y * best_t,
                                 player.pos.z + dir.z * best_t};
        if (best < GVA_ACTOR_COUNT) {
            d->distance = sqrtf(gva_distance2(player.pos.x, player.pos.z,
                                              gva_actors[best].pos.x, gva_actors[best].pos.z));
            if (best == 0) gva_shot.distance = d->distance;
        }
        d->result = "HIT";
    } else {
        d->result = "MISS";
    }
    return best >= 0;
}
static int gva_near_weapon(void) {
    float d2 = gva_distance2(player.pos.x, player.pos.z, gva_weapon_pickup.x, gva_weapon_pickup.z);
    return d2 < 3.24f;
}

static int gva_near_switch(void) {
    if (switch_count <= 0) return 0;
    float d2 = gva_distance2(player.pos.x, player.pos.z, switch_pos_x[0], switch_pos_z[0]);
    return d2 < 4.84f;
}

static int gva_last_visible = -1, gva_last_scan = -1;
static int gva_vis_visible, gva_vis_in_range, gva_vis_in_fov, gva_vis_los;
static float gva_vis_distance, gva_vis_angle, gva_vis_fov_half;
static float gva_scan_side, gva_scan_depth;
static int gva_scan_door_blocked;
static Vector3 gva_last_known;
static int gva_have_last_known;
static int gva_actor_visible[GVA_ACTOR_COUNT];
static int gva_actor_in_range[GVA_ACTOR_COUNT], gva_actor_in_fov[GVA_ACTOR_COUNT], gva_actor_los[GVA_ACTOR_COUNT];
static float gva_actor_distance[GVA_ACTOR_COUNT], gva_actor_angle[GVA_ACTOR_COUNT];
static int gva_actor_heard[GVA_ACTOR_COUNT];
static int gva_last_actor_visible[GVA_ACTOR_COUNT];
static int gva_cocoon_active[2], gva_cocoon_los[2];
static int gva_last_cocoon_near[2];
static int gva_last_attack_actor[GVA_ACTOR_COUNT];
static int gva_actor_attack[GVA_ACTOR_COUNT];
static float gva_scan_side_actor[GVA_ACTOR_COUNT], gva_scan_depth_actor[GVA_ACTOR_COUNT];
static int gva_scan_contact[GVA_ACTOR_COUNT];

static int gva_actor_active(int i) {
    return i >= 0 && i < GVA_ACTOR_COUNT &&
           gva_status[GVA_S_A_ACTIVE(i)] && gva_status[GVA_S_A_H(i)] > 0;
}
static float gva_actor_eye_y(int i) { return i == 0 ? 1.50f : 0.35f; }
static float gva_actor_attack_range2(int i) { return i == 0 ? 4.84f : 0.5625f; }
static float gva_actor_speed(int i) { return i == 0 ? 2.2f : 3.75f; }
static int gva_target_health(int target) {
    if (target >= 0 && target < GVA_ACTOR_COUNT) return gva_status[GVA_S_A_H(target)];
    if (target >= 10 && target < 12) return gva_status[GVA_S_C0_HEALTH + (target-10)*2];
    return 0;
}

static int gva_next_waypoint_for(int i, float tx, float tz, float *wx, float *wz) {
    int ar = world_room_at(gva_actors[i].pos.x, gva_actors[i].pos.z);
    int pr = world_room_at(tx, tz);
    if (ar < 0 || pr < 0) { *wx = tx; *wz = tz; return 1; }
    if (ar == pr) { *wx = tx; *wz = tz; return 1; }
    int nr = world.nrooms;
    int *parent = (int *)malloc((size_t)nr * sizeof *parent);
    int *queue = (int *)malloc((size_t)nr * sizeof *queue);
    if (!parent || !queue) { free(parent); free(queue); return 0; }
    for (int k = 0; k < nr; k++) parent[k] = -1;
    int qh = 0, qt = 0;
    parent[ar] = ar; queue[qt++] = ar;
    while (qh < qt) {
        int r = queue[qh++];
        for (int k = 0; k < world.nconn; k++) {
            int o = world.conns[k].a == r ? world.conns[k].b :
                    (world.conns[k].b == r ? world.conns[k].a : -1);
            if (o >= 0 && parent[o] < 0) { parent[o] = r; queue[qt++] = o; }
        }
    }
    int ok = parent[pr] >= 0;
    if (ok) {
        int r = pr;
        while (parent[r] != ar && parent[r] >= 0) r = parent[r];
        WorldConn *c = NULL;
        for (int k = 0; k < world.nconn; k++) {
            WorldConn *q = &world.conns[k];
            if ((q->a == ar && q->b == r) || (q->a == r && q->b == ar)) { c = q; break; }
        }
        if (c) { *wx = c->x; *wz = c->z; }
        else ok = 0;
    }
    free(parent); free(queue);
    return ok;
}

static int gva_next_waypoint_to(float tx, float tz, float *wx, float *wz) {
    return gva_next_waypoint_for(0, tx, tz, wx, wz);
}

static void gva_move_actor(int i, float dt) {
    if (i < 0 || i >= GVA_ACTOR_COUNT) return;
    int state = gva_status[GVA_S_A_S(i)];
    if (!gva_actor_active(i) || state == 4) return;
    GvaActor *a = &gva_actors[i];
    if (state == 2) {
        a->heading = atan2f(player.pos.x - a->pos.x, -(player.pos.z - a->pos.z)) * RAD2DEG;
        return;
    }
    float tx = 0, tz = 0;
    if (state == 6) {
        tx = a->patrol[a->patrol_i].x;
        tz = a->patrol[a->patrol_i].z;
        if (gva_distance2(a->pos.x, a->pos.z, tx, tz) < 0.36f) {
            a->patrol_i = (a->patrol_i + 1) & 3;
            tx = a->patrol[a->patrol_i].x;
            tz = a->patrol[a->patrol_i].z;
        }
    } else if (state == 1) {
        int awareness = gva_status[GVA_S_A_W(i)];
        int have_target = a->have_last_known;
        float target_x = a->last_known.x, target_z = a->last_known.z;
        if (gva_actor_visible[i] && awareness >= 2) {
            target_x = player.pos.x; target_z = player.pos.z; have_target = 1;
        }
        if (!have_target) return;
        if (!gva_actor_visible[i] &&
            gva_distance2(a->pos.x, a->pos.z, target_x, target_z) < 0.36f) {
            char ev[40];
            snprintf(ev, sizeof ev, "gva-ad%d-done", i);
            dispatch_event(ev);
            return;
        }
        if (!gva_next_waypoint_for(i, target_x, target_z, &tx, &tz)) return;
    } else {
        return;
    }
    float dx = tx - a->pos.x, dz = tz - a->pos.z;
    float len = sqrtf(dx * dx + dz * dz);
    if (len < 0.02f) return;
    a->heading = atan2f(dx, -dz) * RAD2DEG;
    float step = (state == 6 ? (i == 0 ? 1.2f : 2.1f) : gva_actor_speed(i)) * dt;
    if (step > len) step = len;
    dx = dx / len * step; dz = dz / len * step;
    if (!gva_point_blocked(a->pos.x + dx, a->pos.z)) a->pos.x += dx;
    if (!gva_point_blocked(a->pos.x, a->pos.z + dz)) a->pos.z += dz;
}

static void gva_move_alien(float dt) {
    for (int i = 0; i < GVA_ACTOR_COUNT; i++) gva_move_actor(i, dt);
}

static int gva_last_door_blocked = -1;

static void gva_reset_scene_positions(void) {
    gva_last_door_blocked = -1;
    player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
    player.yaw = (float)spawn_yaw;
    player.pitch = -4.0f;
    gva_last_visible = -1; gva_last_scan = -1;
    gva_vis_visible = gva_vis_in_range = gva_vis_in_fov = gva_vis_los = 0;
    gva_vis_distance = 0.0f; gva_vis_angle = 0.0f; gva_vis_fov_half = 0.0f;
    gva_scan_side = gva_scan_depth = 0.0f; gva_scan_door_blocked = 0;
    gva_last_known = (Vector3){0}; gva_have_last_known = 0;
    for (int i = 0; i < GVA_ACTOR_COUNT; i++) {
        gva_actors[i].pos = i == 0 ? gva_spawn_alien : gva_spawn_scuttler[i-1];
        gva_actors[i].heading = i == 0 ? 0.0f : 180.0f;
        gva_actors[i].last_known = (Vector3){0};
        gva_actors[i].have_last_known = 0;
        gva_actors[i].patrol_i = 0;
        for (int k = 0; k < 4; k++) {
            float ox = (k == 0 || k == 3) ? -1.2f : 1.2f;
            float oz = (k < 2) ? -1.1f : 1.1f;
            gva_actors[i].patrol[k] = (Vector3){gva_actors[i].pos.x + ox, 0.0f,
                                                gva_actors[i].pos.z + oz};
        }
        gva_actor_visible[i] = 0;
        gva_actor_in_range[i] = gva_actor_in_fov[i] = gva_actor_los[i] = 0;
        gva_actor_heard[i] = gva_actor_attack[i] = 0;
        gva_last_actor_visible[i] = -1;
        gva_last_attack_actor[i] = -1;
        gva_scan_contact[i] = 0;
        gva_scan_side_actor[i] = gva_scan_depth_actor[i] = 0.0f;
    }
    gva_cocoon_pos[0] = gva_spawn_cocoon[0];
    gva_cocoon_pos[1] = gva_spawn_cocoon[1];
    gva_cocoon_active[0] = gva_cocoon_active[1] = 1;
    gva_cocoon_los[0] = gva_cocoon_los[1] = 0;
    gva_last_cocoon_near[0] = gva_last_cocoon_near[1] = -1;
    gva_patrol_i = 0;
    if (door_count > 0) { door_open[0] = 0; door_target[0] = 0; }
    if (switch_count > 0) switch_state[0] = 0;
}

static void gva_build_interactions(void) {
    gva_ninteractions = 0;
    if (gva_pickup_visible && !gva_has_weapon && gva_ninteractions < GVA_MAX_INTERACT) {
        GvaInteraction *it = &gva_interactions[gva_ninteractions++];
        it->type = GVA_INTERACT_PICKUP; it->id = 0; it->axis = 0; it->face = 0;
        it->pos = gva_weapon_pickup; it->pos.y = 1.0f; it->radius = 1.8f;
    }
    for (int i = 0; i < GK_ITEM_COUNT; i++) {
        int taken = gva_status[GVA_S_ITEM0_TAKEN + i];
        int full = i == GK_ITEM_AMMO
            ? gva_status[1] >= gva_status[GVA_S_AMMO_CAP]
            : gva_status[0] >= gva_status[GVA_S_MAX_HEALTH];
        if (i != GK_ITEM_MED && taken) continue;
        if (full) continue;
        if (gva_ninteractions >= GVA_MAX_INTERACT) break;
        GvaInteraction *it = &gva_interactions[gva_ninteractions++];
        it->type = GVA_INTERACT_ITEM; it->id = i; it->axis = 0; it->face = 0;
        it->pos = gk_items[i].pos; it->pos.y = 1.0f; it->radius = gk_items[i].radius;
    }
    if (door_count < 1 || doors[0].w <= 0.01f || gva_door_conn < 0) return;
    WorldConn *c = &world.conns[gva_door_conn];
    float px = doors[0].x, pz = doors[0].z, w = doors[0].w;
    if (door_axis[0] == 0) {
        int faces[2] = {1, -1};
        for (int side = 0; side < 2; side++) {
            if (gva_ninteractions >= GVA_MAX_INTERACT) return;
            GvaInteraction *it = &gva_interactions[gva_ninteractions++];
            it->type = GVA_INTERACT_DOOR; it->id = 0; it->axis = 1; it->face = faces[side];
            /* Mounted on the inside face of the door jamb, one side per approach. */
            it->pos = (Vector3){px + (side == 0 ? 1.0f : -1.0f) * (w * 0.5f - 0.04f), 1.35f,
                                pz + (float)faces[side] * 0.22f};
            it->radius = 2.0f;
        }
    } else {
        int faces[2] = {1, -1};
        for (int side = 0; side < 2; side++) {
            if (gva_ninteractions >= GVA_MAX_INTERACT) return;
            GvaInteraction *it = &gva_interactions[gva_ninteractions++];
            it->type = GVA_INTERACT_DOOR; it->id = 0; it->axis = 0; it->face = faces[side];
            it->pos = (Vector3){px + (float)faces[side] * 0.22f, 1.35f,
                                pz + (side == 0 ? 1.0f : -1.0f) * (w * 0.5f - 0.04f)};
            it->radius = 2.0f;
        }
    }
}

static int gva_nearest_interaction(float *dist) {
    int best = -1;
    float bestd = 1.0e9f;
    for (int i = 0; i < gva_ninteractions; i++) {
        GvaInteraction *it = &gva_interactions[i];
        if (it->type == GVA_INTERACT_PICKUP && (!gva_pickup_visible || gva_has_weapon)) continue;
        if (it->type == GVA_INTERACT_ITEM) {
            int id = it->id;
            if (id != GK_ITEM_MED && gva_status[GVA_S_ITEM0_TAKEN + id]) continue;
            int full = id == GK_ITEM_AMMO
                ? gva_status[1] >= gva_status[GVA_S_AMMO_CAP]
                : gva_status[0] >= gva_status[GVA_S_MAX_HEALTH];
            if (full) continue;
        }
        float d = gva_distance2(player.pos.x, player.pos.z, it->pos.x, it->pos.z);
        if (d <= it->radius * it->radius && d < bestd) { bestd = d; best = i; }
    }
    if (dist) *dist = best >= 0 ? sqrtf(bestd) : -1.0f;
    return best;
}

static int gva_player_in_doorway(void) {
    if (door_count < 1 || doors[0].w <= 0.01f) return 0;
    float dx = player.pos.x - doors[0].x;
    float dz = player.pos.z - doors[0].z;
    if (door_axis[0] == 0)
        return fabsf(dx) < doors[0].w * 0.5f + 0.30f && fabsf(dz) < 0.65f;
    return fabsf(dz) < doors[0].w * 0.5f + 0.30f && fabsf(dx) < 0.65f;
}

static int gva_last_near = -1, gva_last_los = -1, gva_last_attack = -1;

static void gva_dispatch_actor(int i, const char *suffix) {
    char ev[48];
    snprintf(ev, sizeof ev, "gva-a%d-%s", i, suffix);
    dispatch_event(ev);
}
static void gva_dispatch_cocoon(int i, const char *suffix) {
    char ev[48];
    snprintf(ev, sizeof ev, "gva-c%d-%s", i, suffix);
    dispatch_event(ev);
}

static void gva_update_conditions(int fire, int hit, int use, int restart) {
    float detect_range = (float)gva_status[GVA_S_DETECT_RANGE] / 100.0f;
    float hear_range = (float)gva_status[GVA_S_HEAR_RANGE] / 100.0f;
    float scanner_range = (float)gva_status[GVA_S_SCANNER_RANGE] / 100.0f;
    int any_contact = 0;
    gva_scan_door_blocked = 0;
    for (int i = 0; i < GVA_ACTOR_COUNT; i++) {
        gva_actor_heard[i] = 0;
        gva_actor_attack[i] = 0;
        gva_scan_contact[i] = 0;
        gva_scan_side_actor[i] = gva_scan_depth_actor[i] = 0.0f;
        if (!gva_actor_active(i)) { gva_actor_visible[i] = 0; continue; }
        float d2 = gva_distance2(player.pos.x, player.pos.z, gva_actors[i].pos.x, gva_actors[i].pos.z);
        float distance = sqrtf(d2);
        float bearing = atan2f(player.pos.x - gva_actors[i].pos.x,
                               -(player.pos.z - gva_actors[i].pos.z)) * RAD2DEG;
        float diff = bearing - gva_actors[i].heading;
        while (diff > 180.0f) diff -= 360.0f;
        while (diff < -180.0f) diff += 360.0f;
        gva_actor_distance[i] = distance;
        gva_actor_angle[i] = diff;
        gva_actor_in_range[i] = distance <= detect_range;
        gva_actor_in_fov[i] = fabsf(diff) <= (float)gva_status[GVA_S_DETECT_FOV] * 0.5f;
        Vector3 eye = {gva_actors[i].pos.x, gva_actor_eye_y(i), gva_actors[i].pos.z};
        Vector3 chest = {player.pos.x, 1.00f, player.pos.z};
        gva_actor_los[i] = gva_los_detail3(eye, chest, NULL, NULL, NULL);
        int visible = gva_actor_in_range[i] && gva_actor_in_fov[i] && gva_actor_los[i];
        gva_actor_visible[i] = visible;
        if (visible != gva_last_actor_visible[i]) {
            gva_dispatch_actor(i, visible ? "visible" : "unseen");
            gva_last_actor_visible[i] = visible;
        }
        if (visible) {
            gva_actors[i].last_known = player.pos;
            gva_actors[i].have_last_known = 1;
        }
        int heard = fire && distance <= hear_range;
        if (heard) {
            gva_dispatch_actor(i, "heard");
            gva_actor_heard[i] = 1;
            gva_actors[i].last_known = player.pos;
            gva_actors[i].have_last_known = 1;
        }
        if (hit && gva_shot_target == i) {
            gva_dispatch_actor(i, "damaged");
            gva_actors[i].last_known = player.pos;
            gva_actors[i].have_last_known = 1;
        }
        int attack = visible && d2 < gva_actor_attack_range2(i);
        gva_actor_attack[i] = attack;
        if (attack != gva_last_attack_actor[i]) {
            gva_dispatch_actor(i, attack ? "attack" : "noattack");
            gva_last_attack_actor[i] = attack;
        }
        if (distance <= scanner_range) {
            gva_scan_contact[i] = 1;
            any_contact = 1;
            float yaw = player.yaw * DEG2RAD;
            float fx = sinf(yaw), fz = -cosf(yaw);
            float rx = cosf(yaw), rz = sinf(yaw);
            float adx = gva_actors[i].pos.x - player.pos.x;
            float adz = gva_actors[i].pos.z - player.pos.z;
            gva_scan_side_actor[i] = adx * rx + adz * rz;
            gva_scan_depth_actor[i] = adx * fx + adz * fz;
            if (door_count > 0 && door_open[0] < 64) {
                int blocked = door_axis[0] == 0
                    ? (player.pos.z > doors[0].z) != (gva_actors[i].pos.z > doors[0].z)
                    : (player.pos.x > doors[0].x) != (gva_actors[i].pos.x > doors[0].x);
                if (blocked) gva_scan_door_blocked = 1;
            }
        }
        if (i == 0) {
            gva_scan_side = gva_scan_side_actor[i];
            gva_scan_depth = gva_scan_depth_actor[i];
            gva_vis_distance = distance;
            gva_vis_angle = diff;
            gva_vis_fov_half = (float)gva_status[GVA_S_DETECT_FOV] * 0.5f;
            gva_vis_in_range = gva_actor_in_range[i];
            gva_vis_in_fov = gva_actor_in_fov[i];
            gva_vis_los = gva_actor_los[i];
            gva_vis_visible = visible;
            gva_last_known = gva_actors[i].last_known;
            gva_have_last_known = gva_actors[i].have_last_known;
        }
    }
    if (any_contact != gva_last_scan) {
        dispatch_event(any_contact ? "gva-scan-contact" : "gva-scan-none");
        gva_last_scan = any_contact;
    }
    for (int i = 0; i < 2; i++) {
        int near = 0;
        if (gva_status[GVA_S_C0_STATE + i*2] < 4) {
            float d2 = gva_distance2(player.pos.x, player.pos.z,
                                     gva_cocoon_pos[i].x, gva_cocoon_pos[i].z);
            if (d2 < 9.0f) {
                near = gva_los_detail3(player.pos,
                    (Vector3){gva_cocoon_pos[i].x, 0.7f, gva_cocoon_pos[i].z},
                    NULL, NULL, NULL);
            }
        }
        if (near != gva_last_cocoon_near[i]) {
            gva_dispatch_cocoon(i, near ? "near" : "far");
            gva_last_cocoon_near[i] = near;
        }
        if (hit && gva_shot_target == 10 + i)
            gva_dispatch_cocoon(i, "damaged");
    }
    if (fire) {
        dispatch_event("gva-fire");
        if (hit) dispatch_event("gva-hit");
    }
    int blocked = gva_player_in_doorway();
    if (blocked != gva_last_door_blocked) {
        dispatch_event(blocked ? "gva-door-blocked" : "gva-door-clear");
        gva_last_door_blocked = blocked;
    }
    if (use) {
        int nearest = gva_nearest_interaction(NULL);
        if (nearest >= 0 && gva_interactions[nearest].type == GVA_INTERACT_PICKUP)
            dispatch_event("gva-pickup");
        else if (nearest >= 0 && gva_interactions[nearest].type == GVA_INTERACT_DOOR)
            dispatch_event("gva-door-toggle");
        else if (nearest >= 0 && gva_interactions[nearest].type == GVA_INTERACT_ITEM) {
            char ev[32];
            snprintf(ev, sizeof ev, "gva-item%d-use", gva_interactions[nearest].id);
            dispatch_event(ev);
        }
    }
    if (restart) {
        dispatch_event("gva-restart");
        gva_reset_scene_positions();
        gva_build_interactions();
        gva_last_door_blocked = -1;
        gva_last_scan = -1;
    }
    gva_build_interactions();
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
    if (i >= 0 && i < DOOR_COUNT && door_axis[i] == 1)
        return fabsf(player.pos.x - doors[i].x) < 0.65f &&
               fabsf(player.pos.z - doors[i].z) < doors[i].w * 0.5f + PLAYER_RADIUS;
    return fabsf(player.pos.z - doors[i].z) < 0.65f &&
           fabsf(player.pos.x - doors[i].x) < doors[i].w * 0.5f + PLAYER_RADIUS;
}

static int glon_update(void) {
    if (world_mode) { last_glon_ms = 0.0; return 0; }
    int64_t t0 = now_ns();
    int events = 0;
    for (int i = 0; i < door_count; i++) {
        int is_near = player_near_door(i);
        int blocked = player_blocks_door(i);
        if (is_near != last_near[i] || blocked != last_blocked[i]) {
            char token[32];
            snprintf(token, sizeof token, "in%d-%d", i, (is_near ? 1 : 0) + (blocked ? 2 : 0));
            if (dispatch_event(token) != 0) return -1;
            last_near[i] = is_near;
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
    if (world_mode) return 0;
    if (run_block(reset_block, "component reset") != 0) return -1;
    for (int i = 0; i < DOOR_COUNT; i++) { last_near[i] = -1; last_blocked[i] = -1; }
    return get_door_status();
}

static int multi_in_room(int r, float x, float z) {
    if (r < 0 || r >= multi_cfg.nrooms) return 0;
    MultiRoom *rr = &multi_cfg.room[r];
    return fabsf(x - rr->x) < rr->w * 0.5f - PLAYER_RADIUS &&
           fabsf(z - rr->z) < rr->d * 0.5f - PLAYER_RADIUS;
}

static int multi_in_corridor(int ci, float x, float z) {
    if (ci < 0 || ci >= multi_cfg.nconn) return 0;
    MultiConn *c = &multi_cfg.conn[ci];
    if (c->hi - c->lo < 0.01f) return 0;
    if (c->axis == 0)
        return fabsf(x - c->x) < c->width * 0.5f - PLAYER_RADIUS &&
               z > c->lo - PLAYER_RADIUS && z < c->hi + PLAYER_RADIUS;
    return fabsf(z - c->z) < c->width * 0.5f - PLAYER_RADIUS &&
           x > c->lo - PLAYER_RADIUS && x < c->hi + PLAYER_RADIUS;
}

static int world_in_room(int r, float x, float z) {
    if (r < 0 || r >= world.nrooms) return 0;
    WorldRoom *rr = &world.rooms[r];
    return fabsf(x - rr->x) < rr->w * 0.5f - PLAYER_RADIUS &&
           fabsf(z - rr->z) < rr->d * 0.5f - PLAYER_RADIUS;
}

static int world_in_corridor(int ci, float x, float z) {
    if (ci < 0 || ci >= world.nconn) return 0;
    WorldConn *c = &world.conns[ci];
    if (c->hi - c->lo < 0.01f) return 0;
    if (c->axis == 0)
        return fabsf(x - c->x) < c->width * 0.5f - PLAYER_RADIUS &&
               z > c->lo - PLAYER_RADIUS && z < c->hi + PLAYER_RADIUS;
    return fabsf(z - c->z) < c->width * 0.5f - PLAYER_RADIUS &&
           x > c->lo - PLAYER_RADIUS && x < c->hi + PLAYER_RADIUS;
}

static int world_point_in_walkable(float x, float z) {
    for (int i = 0; i < world.nrooms; i++) if (world_in_room(i, x, z)) return 1;
    for (int i = 0; i < world.nconn; i++) if (world_in_corridor(i, x, z)) return 1;
    return 0;
}

static int multi_door_leaf_collision(float x, float z) {
    Vector2 p = {x, z};
    for (int i = 0; i < door_count; i++) {
        if (doors[i].w <= 0.01f) continue;
        float travel = (doors[i].w * 0.5f) * (float)door_open[i] / (float)OPEN_MAX;
        if (door_axis[i] == 0) {
            Rectangle l = {doors[i].x - doors[i].w*0.5f, doors[i].z - 0.12f,
                           doors[i].w*0.5f - travel, 0.24f};
            Rectangle r = {doors[i].x + travel, doors[i].z - 0.12f,
                           doors[i].w*0.5f - travel, 0.24f};
            if (l.width > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, l)) return 1;
            if (r.width > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, r)) return 1;
            Rectangle fl = {doors[i].x - doors[i].w*0.5f - 0.25f, doors[i].z - 0.2f, 0.25f, 0.4f};
            Rectangle fr = {doors[i].x + doors[i].w*0.5f, doors[i].z - 0.2f, 0.25f, 0.4f};
            if (CheckCollisionCircleRec(p, PLAYER_RADIUS, fl)) return 1;
            if (CheckCollisionCircleRec(p, PLAYER_RADIUS, fr)) return 1;
        } else {
            Rectangle l = {doors[i].x - 0.12f, doors[i].z - doors[i].w*0.5f,
                           0.24f, doors[i].w*0.5f - travel};
            Rectangle r = {doors[i].x - 0.12f, doors[i].z + travel,
                           0.24f, doors[i].w*0.5f - travel};
            if (l.height > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, l)) return 1;
            if (r.height > 0.01f && CheckCollisionCircleRec(p, PLAYER_RADIUS, r)) return 1;
            Rectangle fl = {doors[i].x - 0.2f, doors[i].z - doors[i].w*0.5f - 0.25f, 0.4f, 0.25f};
            Rectangle fr = {doors[i].x - 0.2f, doors[i].z + doors[i].w*0.5f, 0.4f, 0.25f};
            if (CheckCollisionCircleRec(p, PLAYER_RADIUS, fl)) return 1;
            if (CheckCollisionCircleRec(p, PLAYER_RADIUS, fr)) return 1;
        }
    }
    return 0;
}

static int point_in_walkable(float x, float z) {
    if (world_mode) return world_point_in_walkable(x, z);
    if (multi_mode) {
        for (int i = 0; i < multi_cfg.nrooms; i++) if (multi_in_room(i, x, z)) return 1;
        for (int i = 0; i < multi_cfg.nconn; i++) if (multi_in_corridor(i, x, z)) return 1;
        return 0;
    }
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
    if (world_mode || multi_mode) return multi_door_leaf_collision(x, z);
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

static int world_object_collision(float x, float z);

static int gva_circle_blocks(float x, float z, float cx, float cz, float r2) {
    float dx = x - cx, dz = z - cz;
    if (dx * dx + dz * dz >= r2) return 0;
    /* If the player is already overlapping this volume, let them escape.
       Enemy movement does not currently resolve against the player, so an
       overlapping live actor must not pin every WASD direction forever. */
    float px = player.pos.x - cx, pz = player.pos.z - cz;
    if (px * px + pz * pz < r2) return 0;
    return 1;
}

static int gva_actor_collision(float x, float z) {
    if (!gva_mode) return 0;
    for (int i = 0; i < GVA_ACTOR_COUNT; i++) {
        if (!gva_actor_active(i) || gva_status[GVA_S_A_S(i)] == 4) continue;
        float r2 = i == 0 ? 0.42f : 0.16f;
        if (gva_circle_blocks(x, z, gva_actors[i].pos.x, gva_actors[i].pos.z, r2)) return 1;
    }
    return 0;
}

static int gva_cocoon_collision(float x, float z) {
    if (!gva_mode) return 0;
    for (int i = 0; i < 2; i++) {
        if (gva_status[GVA_S_C0_STATE + i*2] >= 4) continue;
        if (gva_circle_blocks(x, z, gva_cocoon_pos[i].x, gva_cocoon_pos[i].z, 0.36f)) return 1;
    }
    return 0;
}

static int gva_player_actor_collision(float x, float z) {
    if (!gva_mode) return 0;
    return gva_actor_collision(x, z) || gva_cocoon_collision(x, z);
}

static unsigned gva_move_block_mask(float x, float z) {
    unsigned mask = 0;
    if (!point_in_walkable(x, z)) mask |= 1u;
    if (bed_collision(x, z)) mask |= 2u;
    if (door_leaf_collision(x, z)) mask |= 4u;
    if (gva_actor_collision(x, z)) mask |= 8u;
    if (world_object_collision(x, z)) mask |= 16u;
    if (gva_cocoon_collision(x, z)) mask |= 32u;
    return mask;
}

static int try_move(float dx, float dz) {
    float nx = player.pos.x + dx;
    float nz = player.pos.z + dz;
    if (!gva_move_block_mask(nx, player.pos.z)) player.pos.x = nx;
    if (!gva_move_block_mask(player.pos.x, nz)) player.pos.z = nz;
    return 0;
}

static void draw_box(float x, float y, float z, float w, float h, float d, Color c) {
    world_stat_boxes++; world_stat_triangles += 12;
    DrawCube((Vector3){x, y, z}, w, h, d, c);
}

static void draw_box_s(float x, float y, float z, float w, float h, float d,
                       Color c, int surface) {
    world_stat_boxes++; world_stat_triangles += 12;
    Texture2D *tex = material_surface_texture(surface);
    if (!tex) { DrawCube((Vector3){x, y, z}, w, h, d, c); return; }
    float repx = material_surface_repeat_x(surface);
    float repy = material_surface_repeat_y(surface);
    if (repx < 0.05f) repx = 0.05f;
    if (repy < 0.05f) repy = 0.05f;
    float x0=x-w*0.5f, x1=x+w*0.5f, y0=y-h*0.5f, y1=y+h*0.5f;
    float z0=z-d*0.5f, z1=z+d*0.5f;
    float ux=w/repx, uy=d/repx, uz=h/repy;
    float vx=w/repx, vy=d/repy, vz=h/repy;
    float ox=material_surface_uv_offset_x(surface);
    float oy=material_surface_uv_offset_y(surface);
    rlSetTexture(tex->id);
    rlDisableBackfaceCulling();
    rlBegin(RL_QUADS);
    rlColor4ub(255,255,255,255);
    /* bottom/top */
    rlTexCoord2f(ox,oy); rlVertex3f(x0,y0,z0);
    rlTexCoord2f(ox+vx,oy); rlVertex3f(x1,y0,z0);
    rlTexCoord2f(ox+vx,oy+vy); rlVertex3f(x1,y0,z1);
    rlTexCoord2f(ox,oy+vy); rlVertex3f(x0,y0,z1);
    rlTexCoord2f(ox,oy); rlVertex3f(x0,y1,z1);
    rlTexCoord2f(ox+vx,oy); rlVertex3f(x1,y1,z1);
    rlTexCoord2f(ox+vx,oy+vy); rlVertex3f(x1,y1,z0);
    rlTexCoord2f(ox,oy+vy); rlVertex3f(x0,y1,z0);
    /* back/front */
    rlTexCoord2f(ox,oy); rlVertex3f(x0,y0,z0);
    rlTexCoord2f(ox+vx,oy); rlVertex3f(x1,y0,z0);
    rlTexCoord2f(ox+vx,oy+vz); rlVertex3f(x1,y1,z0);
    rlTexCoord2f(ox,oy+vz); rlVertex3f(x0,y1,z0);
    rlTexCoord2f(ox,oy); rlVertex3f(x1,y0,z1);
    rlTexCoord2f(ox+vx,oy); rlVertex3f(x0,y0,z1);
    rlTexCoord2f(ox+vx,oy+vz); rlVertex3f(x0,y1,z1);
    rlTexCoord2f(ox,oy+vz); rlVertex3f(x1,y1,z1);
    /* left/right */
    rlTexCoord2f(oy,ox); rlVertex3f(x0,y0,z1);
    rlTexCoord2f(oy+uy,ox); rlVertex3f(x0,y0,z0);
    rlTexCoord2f(oy+uy,ox+vz); rlVertex3f(x0,y1,z0);
    rlTexCoord2f(oy,ox+vz); rlVertex3f(x0,y1,z1);
    rlTexCoord2f(oy,ox); rlVertex3f(x1,y0,z0);
    rlTexCoord2f(oy+uy,ox); rlVertex3f(x1,y0,z1);
    rlTexCoord2f(oy+uy,ox+vz); rlVertex3f(x1,y1,z1);
    rlTexCoord2f(oy,ox+vz); rlVertex3f(x1,y1,z0);
    rlEnd();
    rlEnableBackfaceCulling();
    rlSetTexture(0);
}

static void draw_box_emissive(Texture2D *tex, float x, float y, float z,
                               float w, float h, float d, Color tint,
                               float repx, float repy) {
    world_stat_boxes++; world_stat_triangles += 12;
    if (!tex) return;
    if (repx < 0.05f) repx = 0.05f;
    if (repy < 0.05f) repy = 0.05f;
    float x0=x-w*0.5f, x1=x+w*0.5f, y0=y-h*0.5f, y1=y+h*0.5f;
    float z0=z-d*0.5f, z1=z+d*0.5f;
    float ux=w/repx, uy=d/repx, uz=h/repy;
    float vx=w/repx, vy=d/repy, vz=h/repy;
    rlSetTexture(tex->id);
    rlDisableBackfaceCulling();
    rlBegin(RL_QUADS);
    rlColor4ub(tint.r, tint.g, tint.b, tint.a);
    rlTexCoord2f(0,0); rlVertex3f(x0,y0,z0);
    rlTexCoord2f(vx,0); rlVertex3f(x1,y0,z0);
    rlTexCoord2f(vx,vy); rlVertex3f(x1,y0,z1);
    rlTexCoord2f(0,vy); rlVertex3f(x0,y0,z1);
    rlTexCoord2f(0,0); rlVertex3f(x0,y1,z1);
    rlTexCoord2f(vx,0); rlVertex3f(x1,y1,z1);
    rlTexCoord2f(vx,vy); rlVertex3f(x1,y1,z0);
    rlTexCoord2f(0,vy); rlVertex3f(x0,y1,z0);
    rlTexCoord2f(0,0); rlVertex3f(x0,y0,z0);
    rlTexCoord2f(vx,0); rlVertex3f(x1,y0,z0);
    rlTexCoord2f(vx,vz); rlVertex3f(x1,y1,z0);
    rlTexCoord2f(0,vz); rlVertex3f(x0,y1,z0);
    rlTexCoord2f(0,0); rlVertex3f(x1,y0,z1);
    rlTexCoord2f(vx,0); rlVertex3f(x0,y0,z1);
    rlTexCoord2f(vx,vz); rlVertex3f(x0,y1,z1);
    rlTexCoord2f(0,vz); rlVertex3f(x1,y1,z1);
    rlTexCoord2f(0,0); rlVertex3f(x0,y0,z1);
    rlTexCoord2f(uy,0); rlVertex3f(x0,y0,z0);
    rlTexCoord2f(uy,vz); rlVertex3f(x0,y1,z0);
    rlTexCoord2f(0,vz); rlVertex3f(x0,y1,z1);
    rlTexCoord2f(0,0); rlVertex3f(x1,y0,z0);
    rlTexCoord2f(uy,0); rlVertex3f(x1,y0,z1);
    rlTexCoord2f(uy,vz); rlVertex3f(x1,y1,z1);
    rlTexCoord2f(0,vz); rlVertex3f(x1,y1,z0);
    rlEnd();
    rlEnableBackfaceCulling();
    rlSetTexture(0);
}

static void draw_plane_s(float x, float z, float w, float d, float y,
                          Color c, int surface) {
    draw_box_s(x, y, z, w, 0.04f, d, c, surface);
}

static void draw_room(void) {
    float w = room_w, d = room_d, h = room_h;
    draw_plane_s(0, 0, w, d, -0.02f, (Color){42,48,52,255}, 1);
    draw_plane_s(0, 0, w, d, h + 0.02f, (Color){28,32,38,255}, 2);
    draw_box_s(0, h/2, d*0.5f, w, h, 0.3f, (Color){66,75,82,255}, 0);
    draw_box_s(-w*0.5f, h/2, 0, 0.3f, h, d, (Color){58,66,73,255}, 0);
    draw_box_s(w*0.5f, h/2, 0, 0.3f, h, d, (Color){58,66,73,255}, 0);
    float bx = door0.x, bw = door0.w;
    float left_w = (bx - bw*0.5f) - (-w*0.5f);
    float right_w = (w*0.5f) - (bx + bw*0.5f);
    if (left_w > 0.01f)
        draw_box_s(-w*0.5f + left_w*0.5f, h/2, -d*0.5f, left_w, h, 0.3f, (Color){62,70,77,255}, 0);
    if (right_w > 0.01f)
        draw_box_s(bx + bw*0.5f + right_w*0.5f, h/2, -d*0.5f, right_w, h, 0.3f, (Color){62,70,77,255}, 0);
    if (bw > 0)
        draw_box_s(bx, h + 0.12f, -d*0.5f, bw + 0.6f, 0.24f, 0.35f, (Color){62,70,77,255}, 0);
    if (corridor_d > 0) {
        float cz = -d*0.5f - corridor_d*0.5f;
        draw_plane_s(bx, cz, corridor_w, corridor_d, -0.02f, (Color){35,41,45,255}, 1);
        draw_plane_s(bx, cz, corridor_w, corridor_d, h + 0.02f, (Color){24,29,33,255}, 2);
        draw_box_s(bx - corridor_w*0.5f, h/2, cz, 0.25f, h, corridor_d, (Color){53,62,68,255}, 0);
        draw_box_s(bx + corridor_w*0.5f, h/2, cz, 0.25f, h, corridor_d, (Color){53,62,68,255}, 0);
        draw_box_s(bx, h/2, -d*0.5f - corridor_d, corridor_w, h, 0.25f, (Color){48,57,62,255}, 0);
    }
    draw_box(0, h - 0.08f, 0, w*0.45f, 0.08f, 0.22f, (Color){185,205,215,255});
    if (corridor_d > 0) draw_box(bx, h - 0.08f, -d*0.5f - corridor_d*0.5f, corridor_w*0.6f, 0.08f, 0.22f, (Color){130,165,185,255});
}

static void draw_bed(int i) {
    Rectangle r = bed_rect(i);
    float cx = r.x + r.width * 0.5f;
    float cz = r.y + r.height * 0.5f;
    draw_box_s(cx, 0.28f, cz, 1.8f, 0.28f, 1.55f, (Color){52,60,68,255}, 4);
    draw_box_s(cx, 0.55f, cz, 1.65f, 0.22f, 1.4f, (Color){178,192,198,255}, 4);
    draw_box_s(cx, 0.68f, cz - 0.52f, 1.3f, 0.12f, 0.28f, (Color){220,225,222,255}, 4);
    draw_box_s(cx, 0.95f, cz + 0.72f, 1.7f, 0.55f, 0.12f, (Color){78,88,94,255}, 4);
    draw_box_s(cx + 1.05f, 1.1f, cz + 0.55f, 0.18f, 2.2f, 0.18f, (Color){82,96,102,255}, 4);
    draw_box(cx + 1.05f, 1.8f, cz + 0.55f, 0.42f, 0.28f, 0.12f, (Color){55,105,115,255});
}

static void draw_door(int i) {
    if (i < 0 || i >= door_count || doors[i].w <= 0.01f) return;
    float x = doors[i].x, z = doors[i].z, w = doors[i].w;
    float open = (float)door_open[i] / (float)OPEN_MAX;
    float travel = (w * 0.5f) * open;
    Color frame = (Color){91, 100, 106, 255};
    Color leaf = (Color){112, 121, 125, 255};
    Color lamp = (door_target[i] == 0 && door_open[i] == 0) ? (Color){210, 66, 48, 255}
                : (door_open[i] == OPEN_MAX ? (Color){70, 205, 100, 255} : (Color){225, 160, 60, 255});
    if (door_axis[i] == 0) {
        draw_box_s(x - w*0.5f - 0.15f, DOOR_H*0.5f, z, 0.3f, DOOR_H, 0.35f, frame, 3);
        draw_box_s(x + w*0.5f + 0.15f, DOOR_H*0.5f, z, 0.3f, DOOR_H, 0.35f, frame, 3);
        draw_box_s(x, DOOR_H + 0.12f, z, w + 0.6f, 0.24f, 0.35f, frame, 3);
        float lw = w * 0.5f - travel;
        if (lw > 0.01f) {
            draw_box_s(x - (w*0.25f + travel*0.5f), DOOR_H*0.5f, z, lw, DOOR_H, 0.12f, leaf, 3);
            draw_box_s(x + (w*0.25f + travel*0.5f), DOOR_H*0.5f, z, lw, DOOR_H, 0.12f, leaf, 3);
        }
        if (!gva_mode) draw_box(x, 3.0f, z + 0.22f, 0.22f, 0.22f, 0.06f, lamp);
    } else {
        draw_box_s(x, DOOR_H*0.5f, z - w*0.5f - 0.15f, 0.35f, DOOR_H, 0.3f, frame, 3);
        draw_box_s(x, DOOR_H*0.5f, z + w*0.5f + 0.15f, 0.35f, DOOR_H, 0.3f, frame, 3);
        draw_box_s(x, DOOR_H + 0.12f, z, 0.35f, 0.24f, w + 0.6f, frame, 3);
        float lw = w * 0.5f - travel;
        if (lw > 0.01f) {
            draw_box_s(x, DOOR_H*0.5f, z - (w*0.25f + travel*0.5f), 0.12f, DOOR_H, lw, leaf, 3);
            draw_box_s(x, DOOR_H*0.5f, z + (w*0.25f + travel*0.5f), 0.12f, DOOR_H, lw, leaf, 3);
        }
        if (!gva_mode) draw_box(x + 0.22f, 3.0f, z, 0.06f, 0.22f, 0.22f, lamp);
    }
}

static MultiConn *conn_for_wall(int room, int wall) {
    for (int i = 0; i < multi_cfg.nconn; i++) {
        MultiConn *c = &multi_cfg.conn[i];
        if ((c->a == room && c->wa == wall) || (c->b == room && c->wb == wall)) return c;
    }
    return NULL;
}

static void draw_multi_space(void) {
    for (int i = 0; i < multi_cfg.nrooms; i++) {
        MultiRoom *r = &multi_cfg.room[i];
        draw_plane_s(r->x, r->z, r->w, r->d, -0.02f, (Color){42,48,52,255}, 1);
        draw_plane_s(r->x, r->z, r->w, r->d, r->h + 0.02f, (Color){28,32,38,255}, 2);
        /* Back/front walls, split around openings. */
        for (int wall = 0; wall < 2; wall++) {
            float wz = r->z + (wall == 0 ? -r->d*0.5f : r->d*0.5f);
            MultiConn *c = conn_for_wall(i, wall);
            float gap = c ? c->width : 0;
            float gx = c ? c->x : 0;
            float x0 = r->x - r->w*0.5f, x1 = r->x + r->w*0.5f;
            if (gap > 0) {
                if (gx - gap*0.5f > x0) draw_box_s((x0 + gx - gap*0.5f)*0.5f, r->h*0.5f, wz,
                                                 gx - gap*0.5f - x0, r->h, 0.3f, (Color){62,70,77,255}, 0);
                if (x1 > gx + gap*0.5f) draw_box_s((gx + gap*0.5f + x1)*0.5f, r->h*0.5f, wz,
                                                 x1 - gx - gap*0.5f, r->h, 0.3f, (Color){62,70,77,255}, 0);
            } else draw_box_s(r->x, r->h*0.5f, wz, r->w, r->h, 0.3f, (Color){62,70,77,255}, 0);
        }
        /* Left/right walls. */
        for (int wall = 2; wall < 4; wall++) {
            float wx = r->x + (wall == 2 ? -r->w*0.5f : r->w*0.5f);
            MultiConn *c = conn_for_wall(i, wall);
            float gap = c ? c->width : 0;
            float gz = c ? c->z : 0;
            float z0 = r->z - r->d*0.5f, z1 = r->z + r->d*0.5f;
            if (gap > 0) {
                if (gz - gap*0.5f > z0) draw_box_s(wx, r->h*0.5f, (z0 + gz - gap*0.5f)*0.5f,
                                                 0.3f, r->h, gz - gap*0.5f - z0, (Color){58,66,73,255}, 0);
                if (z1 > gz + gap*0.5f) draw_box_s(wx, r->h*0.5f, (gz + gap*0.5f + z1)*0.5f,
                                                 0.3f, r->h, z1 - gz - gap*0.5f, (Color){58,66,73,255}, 0);
            } else draw_box_s(wx, r->h*0.5f, r->z, 0.3f, r->h, r->d, (Color){58,66,73,255}, 0);
        }
    }
    /* Corridors between room openings. */
    for (int i = 0; i < multi_cfg.nconn; i++) {
        MultiConn *c = &multi_cfg.conn[i];
        if (c->hi - c->lo < 0.01f) continue;
        float len = c->hi - c->lo, mid = (c->hi + c->lo) * 0.5f;
        if (c->axis == 0) {
            draw_plane_s(c->x, mid, c->width, len, -0.02f, (Color){35,41,45,255}, 1);
            draw_plane_s(c->x, mid, c->width, len, multi_cfg.room[c->a].h + 0.02f, (Color){24,29,33,255}, 2);
            draw_box_s(c->x - c->width*0.5f, multi_cfg.room[c->a].h*0.5f, mid, 0.25f, multi_cfg.room[c->a].h, len, (Color){53,62,68,255}, 0);
            draw_box_s(c->x + c->width*0.5f, multi_cfg.room[c->a].h*0.5f, mid, 0.25f, multi_cfg.room[c->a].h, len, (Color){53,62,68,255}, 0);
        } else {
            draw_plane_s(mid, c->z, len, c->width, -0.02f, (Color){35,41,45,255}, 1);
            draw_plane_s(mid, c->z, len, c->width, multi_cfg.room[c->a].h + 0.02f, (Color){24,29,33,255}, 2);
            draw_box_s(mid, multi_cfg.room[c->a].h*0.5f, c->z - c->width*0.5f, len, multi_cfg.room[c->a].h, 0.25f, (Color){53,62,68,255}, 0);
            draw_box_s(mid, multi_cfg.room[c->a].h*0.5f, c->z + c->width*0.5f, len, multi_cfg.room[c->a].h, 0.25f, (Color){53,62,68,255}, 0);
        }
    }
}

static WorldConn *world_conn_for_wall(int room, int wall) {
    for (int i = 0; i < world.nconn; i++) {
        WorldConn *c = &world.conns[i];
        if ((c->a == room && c->wa == wall) || (c->b == room && c->wb == wall)) return c;
    }
    return NULL;
}

static int gcs11_industrial_materials_enabled(void);

static void world_set_palette(int p) {
    if (p < 0 || p >= MAX_PALETTES) p = 0;
    active_floor_tint = (Color){255, 255, 255, 255};
    active_surf_machinery = active_surf_rack = active_surf_control = -1;
    active_surf_container = active_surf_hazard = -1;
    active_surf_screen = active_surf_light = active_surf_indicator = -1;
    active_rep_machinery = active_rep_rack = active_rep_control = 4;
    active_rep_container = active_rep_hazard = 4;
    if (p >= 0 && p < MAX_PALETTES && world_mat_cfg.pal_present[p]) {
        int ids[16] = {world_mat_cfg.pal_wall[p], world_mat_cfg.pal_panel[p],
                       world_mat_cfg.pal_ceiling[p], world_mat_cfg.pal_floor[p],
                       world_mat_cfg.pal_door[p], world_mat_cfg.pal_trim[p],
                       world_mat_cfg.pal_vent[p], world_mat_cfg.pal_bed[p],
                       world_mat_cfg.pal_machinery[p], world_mat_cfg.pal_rack[p],
                       world_mat_cfg.pal_control[p], world_mat_cfg.pal_container[p],
                       world_mat_cfg.pal_hazard[p], world_mat_cfg.pal_screen[p],
                       world_mat_cfg.pal_light[p], world_mat_cfg.pal_indicator[p]};
        active_surf_wall = ids[0]; active_surf_panel = ids[1]; active_surf_ceiling = ids[2];
        active_surf_floor = ids[3]; active_surf_door = ids[4]; active_surf_trim = ids[5];
        active_surf_vent = ids[6]; active_surf_bed = ids[7];
        active_surf_machinery = ids[8]; active_surf_rack = ids[9];
        active_surf_control = ids[10]; active_surf_container = ids[11];
        active_surf_hazard = ids[12]; active_surf_screen = ids[13];
        active_surf_light = ids[14]; active_surf_indicator = ids[15];
        active_rep_wall = active_surf_wall >= 0 ? mat_repeat[active_surf_wall] : 4;
        active_rep_panel = active_surf_panel >= 0 ? mat_repeat[active_surf_panel] : 4;
        active_rep_ceiling = active_surf_ceiling >= 0 ? mat_repeat[active_surf_ceiling] : 4;
        active_rep_floor = active_surf_floor >= 0 ? mat_repeat[active_surf_floor] : 4;
        active_rep_door = active_surf_door >= 0 ? mat_repeat[active_surf_door] : 4;
        active_rep_trim = active_surf_trim >= 0 ? mat_repeat[active_surf_trim] : 4;
        active_rep_vent = active_surf_vent >= 0 ? mat_repeat[active_surf_vent] : 4;
        active_rep_bed = active_surf_bed >= 0 ? mat_repeat[active_surf_bed] : 4;
        active_rep_machinery = active_surf_machinery >= 0 ? mat_repeat[active_surf_machinery] : 4;
        active_rep_rack = active_surf_rack >= 0 ? mat_repeat[active_surf_rack] : 4;
        active_rep_control = active_surf_control >= 0 ? mat_repeat[active_surf_control] : 4;
        active_rep_container = active_surf_container >= 0 ? mat_repeat[active_surf_container] : 4;
        active_rep_hazard = active_surf_hazard >= 0 ? mat_repeat[active_surf_hazard] : 4;
        active_rep_screen = active_surf_screen >= 0 ? mat_repeat[active_surf_screen] : 4;
        active_rep_light = active_surf_light >= 0 ? mat_repeat[active_surf_light] : 4;
        active_rep_indicator = active_surf_indicator >= 0 ? mat_repeat[active_surf_indicator] : 4;
        return;
    }
    if (p > 3) p = 0;
    if (world_new_surfaces) {
        if (p == 3 && gcs11_industrial_materials_enabled()) {
            /* Expanded industrial palette: bulkhead / deck / brushed steel. */
            active_surf_wall = 8;
            active_surf_panel = 8;
            active_surf_ceiling = 8;
            active_surf_floor = 9;
            active_surf_door = 10;
            active_surf_trim = 10;
            active_surf_vent = 6;
            active_surf_bed = -1;
            active_floor_tint = (Color){148, 160, 172, 255};
        } else {
            /* Clean palettes 0-2; palette 3 remap for the accepted 8-graph
               comparison baseline. */
            static const int wall[4] = {0, 1, 2, 7};
            static const int panel[4] = {1, 0, 2, 5};
            static const int ceiling[4] = {4, 4, 4, 7};
            active_surf_wall = wall[p];
            active_surf_panel = panel[p];
            active_surf_ceiling = ceiling[p];
            active_surf_floor = 3;
            active_surf_door = 7;
            active_surf_trim = 5;
            active_surf_vent = 6;
            active_surf_bed = -1;
        }
    } else {
        /* Accepted GCS-10 palette, retained for the older material scenes. */
        if (p > 2) p = 2;
        static const int wall[3] = {0, 3, 5};
        static const int panel[3] = {3, 0, 5};
        static const int ceiling[3] = {4, 2, 1};
        active_surf_wall = wall[p];
        active_surf_panel = panel[p];
        active_surf_ceiling = ceiling[p];
        active_surf_floor = 1;
        active_surf_door = 2;
        active_surf_bed = 5;
        active_surf_trim = active_surf_panel;
        active_surf_vent = active_surf_ceiling;
    }
    active_rep_wall = mat_repeat[active_surf_wall];
    active_rep_panel = mat_repeat[active_surf_panel];
    active_rep_ceiling = mat_repeat[active_surf_ceiling];
    active_rep_floor = mat_repeat[active_surf_floor];
    active_rep_door = mat_repeat[active_surf_door];
    active_rep_bed = active_surf_bed >= 0 ? mat_repeat[active_surf_bed] : 4.0f;
    active_rep_trim = mat_repeat[active_surf_trim];
    active_rep_vent = mat_repeat[active_surf_vent];
}

#define GCS11_SEAM 0.028f
#define GCS11_PORTAL_H 2.80f

typedef struct {
    int body, trim, accent;
    Color pad, dark, screen_on, screen_off, light;
} ObjectFinish;

static const ObjectFinish gcs11_finishes[10] = {
    {5, 6, 7, {72,82,92,255}, {28,31,35,255}, {104,190,204,255}, {30,42,48,255}, {255,228,170,255}},
    {0, 6, 7, {58,68,78,255}, {24,28,32,255}, {108,196,212,255}, {26,36,44,255}, {255,236,190,255}},
    {5, 6, 0, {196,208,208,255}, {36,40,42,255}, {138,216,218,255}, {40,50,52,255}, {255,240,210,255}},
    {5, 6, 7, {58,62,66,255}, {26,29,32,255}, {216,164,84,255}, {44,36,24,255}, {255,206,120,255}},
    {7, 6, 3, {58,58,56,255}, {24,26,28,255}, {172,190,116,255}, {34,38,28,255}, {255,220,150,255}},
    {0, 6, 5, {82,96,110,255}, {26,30,34,255}, {112,210,170,255}, {28,44,38,255}, {255,232,170,255}},
    {8, 7, 12, {58,64,68,255}, {20,24,26,255}, {100,220,190,255}, {26,38,34,255}, {255,210,130,255}},
    {11, 6, 8, {120,80,40,255}, {24,26,28,255}, {216,164,84,255}, {44,36,24,255}, {255,220,150,255}},
    {10, 6, 7, {24,30,36,255}, {12,16,20,255}, {80,230,160,255}, {22,34,30,255}, {255,200,120,255}},
    {10, 6, 7, {22,28,34,255}, {10,12,16,255}, {90,240,200,255}, {20,32,30,255}, {255,210,140,255}}
};

/* Structure finish is separate to keep the five added object finish roles
   readable; index 10 is treated as structure by cargo authoring. */
static const ObjectFinish gcs11_finish_structure =
    {0, 12, 8, {70,60,38,255}, {20,18,14,255}, {216,164,84,255}, {44,36,24,255}, {255,220,150,255}};

#define GCS11_MAX_LIGHTS 8
#define GCS11_MAX_OCCLUDERS 24

typedef struct {
    float x0, y0, z0, x1, y1, z1;
} WorldLightOccluder;

typedef struct {
    int n;
    Vector3 p[GCS11_MAX_LIGHTS];
    Color col[GCS11_MAX_LIGHTS];
    float radius[GCS11_MAX_LIGHTS];
    float intensity[GCS11_MAX_LIGHTS];
    float ambient_r, ambient_g, ambient_b;
    float spec;
    int industry;
    int fixture_lights;
    int occluder_count;
    WorldLightOccluder occ[GCS11_MAX_OCCLUDERS];
} WorldLightSet;

static void world_light_build_occluders(const WorldRoom *r, WorldLightSet *ls);
static int world_point_in_walkable(float x, float z);
static int world_object_collision(float x, float z);
static int door_leaf_collision(float x, float z);
static int world_room_at(float x, float z);
static int gva_load(void);
static int gva_tick(void);
static int gva_read_status(void);
static void gva_update_conditions(int fire, int hit, int use, int restart);
static void gva_reset_scene_positions(void);
static void gva_draw_world(Camera3D camera);
static void gva_draw_hud(void);
static void gva_panel_approach(int idx, float *x, float *z);
static void gva_load_assets(void);
static void gva_unload_assets(void);
static int gva_interactive(const char *arch);
static void gva_build_interactions(void);
static int gva_nearest_interaction(float *dist);
static int gva_player_in_doorway(void);

static float gcs11_clamp(float v, float lo, float hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

static int gcs11_env_flag(const char *name, int def) {
    const char *e = getenv(name);
    if (!e || !*e) return def;
    return atoi(e) != 0;
}

static int gcs11_industrial_materials_enabled(void) {
    static int v = -1;
    if (v < 0) v = gcs11_env_flag("GCS11_INDUSTRIAL_MATERIALS", 1);
    return v;
}

static int gcs11_industrial_lighting_enabled(void) {
    static int v = -1;
    if (v < 0) v = gcs11_env_flag("GCS11_INDUSTRIAL_LIGHTING", 1);
    return v;
}

static void room_light_set(const WorldRoom *r, WorldLightSet *ls) {
    memset(ls, 0, sizeof *ls);
    ls->ambient_r = 0.64f;
    ls->ambient_g = 0.63f;
    ls->ambient_b = 0.60f;
    int industrial = (r->palette == 3 ||
        (r->palette >= 0 && r->palette < MAX_PALETTES && world_mat_cfg.pal_industrial[r->palette])) &&
        gcs11_industrial_lighting_enabled();
    if (industrial) {
        ls->industry = 1;
        ls->ambient_r = 0.32f;
        ls->ambient_g = 0.34f;
        ls->ambient_b = 0.38f;
        ls->spec = 0.16f;
        for (int i = 0; i < world.nobj; i++) {
            const WorldObject *o = &world.objects[i];
            if (o->room != r->id || o->type != 15) continue;
            if (ls->n >= GCS11_MAX_LIGHTS) break;
            int n = ls->n++;
            ls->p[n] = (Vector3){r->x + o->x, o->y + 0.02f, r->z + o->z};
            int f = o->material;
            if (f < 0 || f > 9) f = 3;
            ls->col[n] = gcs11_finishes[f].light;
            ls->radius[n] = 4.20f * o->scale;
            ls->intensity[n] = 1.00f * o->scale;
            ls->fixture_lights++;
        }
        if (ls->n == 0) {
            int n = (r->w > r->d ? r->w : r->d) > 9.5f ? 3 : 2;
            for (int i = 0; i < n; i++) {
                float t = n == 1 ? 0.0f :
                          ((float)i / (float)(n - 1) - 0.5f) * 0.54f;
                ls->p[i] = r->w >= r->d
                    ? (Vector3){r->x + t * r->w, r->h - 0.30f, r->z}
                    : (Vector3){r->x, r->h - 0.30f, r->z + t * r->d};
                ls->col[i] = (Color){255, 236, 200, 255};
                ls->radius[i] = 4.2f;
                ls->intensity[i] = 1.00f;
            }
            ls->n = n;
        }
        return;
    }
    ls->industry = 0;
    ls->spec = 0.0f;
    int n = (r->w > r->d ? r->w : r->d) > 9.5f ? 3 : 2;
    ls->n = n;
    for (int i = 0; i < n; i++) {
        float t = n == 1 ? 0.0f : ((float)i / (float)(n - 1) - 0.5f) * 0.54f;
        if (r->w >= r->d) ls->p[i] = (Vector3){r->x + t * r->w, r->h - 0.30f, r->z};
        else ls->p[i] = (Vector3){r->x, r->h - 0.30f, r->z + t * r->d};
        ls->col[i] = (Color){255, 242, 219, 255};
        ls->radius[i] = 4.0f;
        ls->intensity[i] = 1.0f;
    }
}

static void corridor_light_set(const WorldConn *c, const WorldRoom *ra, WorldLightSet *ls) {
    memset(ls, 0, sizeof *ls);
    ls->ambient_r = 0.64f;
    ls->ambient_g = 0.63f;
    ls->ambient_b = 0.60f;
    float len = c->hi - c->lo;
    int n = len > 6.0f ? 2 : 1;
    ls->n = n;
    for (int i = 0; i < n; i++) {
        float t = n == 1 ? 0.5f : 0.25f + 0.5f * (float)i;
        float a = c->lo + len * t;
        if (c->axis == 0) ls->p[i] = (Vector3){c->x, ra->h - 0.30f, a};
        else ls->p[i] = (Vector3){a, ra->h - 0.30f, c->z};
        ls->col[i] = (Color){255, 242, 219, 255};
        ls->radius[i] = 4.0f;
        ls->intensity[i] = 1.0f;
    }
}

static int light_ray_blocked(Vector3 p, Vector3 l, const WorldLightOccluder *o) {
    const float e = 0.012f;
    if (p.x > o->x0 - e && p.x < o->x1 + e &&
        p.z > o->z0 - e && p.z < o->z1 + e &&
        p.y > o->y0 + 0.10f && p.y < o->y1 + e) return 0;
    float tmin = 0.0f, tmax = 1.0f;
    float pa[3] = {p.x, p.y, p.z};
    float la[3] = {l.x, l.y, l.z};
    float mn[3] = {o->x0, o->y0, o->z0};
    float mx[3] = {o->x1, o->y1, o->z1};
    for (int i = 0; i < 3; i++) {
        float d = la[i] - pa[i];
        if (fabsf(d) < 1e-6f) {
            if (pa[i] < mn[i] || pa[i] > mx[i]) return 0;
            continue;
        }
        float t1 = (mn[i] - pa[i]) / d;
        float t2 = (mx[i] - pa[i]) / d;
        if (t1 > t2) { float t = t1; t1 = t2; t2 = t; }
        if (t1 > tmin) tmin = t1;
        if (t2 < tmax) tmax = t2;
        if (tmin > tmax) return 0;
    }
    return 1;
}

static void light_shade(const WorldLightSet *ls, float x, float y, float z,
                        float nx, float ny, float nz,
                        unsigned char br, unsigned char bg, unsigned char bb,
                        unsigned char *out) {
    if (!ls->industry) {
        float rr = 0.64f, gg = 0.63f, bl = 0.60f;
        if (ny < -0.6f) {
            for (int i = 0; i < ls->n; i++) {
                float dx = x - ls->p[i].x, dz = z - ls->p[i].z;
                float prox = expf(-(dx * dx + dz * dz) * 0.055f);
                rr += 0.22f * prox;
                gg += 0.21f * prox;
                bl += 0.18f * prox;
            }
        } else {
            for (int i = 0; i < ls->n; i++) {
                float dx = ls->p[i].x - x, dy = ls->p[i].y - y, dz = ls->p[i].z - z;
                float d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < 0.0001f) continue;
                float inv = 1.0f / sqrtf(d2);
                float ndl = nx * dx * inv + ny * dy * inv + nz * dz * inv;
                if (ndl <= 0.0f) continue;
                float att = 1.0f / (1.0f + 0.10f * d2);
                float c = ndl * att * 1.90f;
                rr += c;
                gg += c * 0.95f;
                bl += c * 0.86f;
            }
            if (fabsf(ny) < 0.5f) {
                float fb = 0.06f * (1.0f - gcs11_clamp(y * 0.22f, 0.0f, 1.0f));
                rr += fb;
                gg += fb * 1.02f;
                bl += fb * 1.06f;
            }
        }
        rr = gcs11_clamp(rr, 0.30f, 1.38f);
        gg = gcs11_clamp(gg, 0.30f, 1.38f);
        bl = gcs11_clamp(bl, 0.30f, 1.38f);
        int r = (int)((float)br * rr + 0.5f);
        int g = (int)((float)bg * gg + 0.5f);
        int b = (int)((float)bb * bl + 0.5f);
        out[0] = (unsigned char)(r < 0 ? 0 : (r > 255 ? 255 : r));
        out[1] = (unsigned char)(g < 0 ? 0 : (g > 255 ? 255 : g));
        out[2] = (unsigned char)(b < 0 ? 0 : (b > 255 ? 255 : b));
        return;
    }

    float rr = ls->ambient_r, gg = ls->ambient_g, bl = ls->ambient_b;
    Vector3 P = {x, y, z};
    Vector3 N = {nx, ny, nz};
    Vector3 V = Vector3Normalize(Vector3Subtract(player.pos, P));
    if (ny < -0.6f) {
        for (int i = 0; i < ls->n; i++) {
            float dx = x - ls->p[i].x, dz = z - ls->p[i].z;
            float prox = expf(-(dx * dx + dz * dz) * 0.075f);
            float w = 0.18f * prox * ls->intensity[i];
            rr += w * (float)ls->col[i].r / 255.0f;
            gg += w * (float)ls->col[i].g / 255.0f;
            bl += w * (float)ls->col[i].b / 255.0f;
        }
    } else {
        for (int i = 0; i < ls->n; i++) {
            Vector3 Lv = Vector3Subtract(ls->p[i], P);
            float d2 = Vector3DotProduct(Lv, Lv);
            if (d2 < 1e-5f) continue;
            Vector3 L = Vector3Normalize(Lv);
            float ndl = Vector3DotProduct(N, L);
            if (ndl <= 0.0f) continue;
            float r2 = ls->radius[i] * ls->radius[i];
            float att = 1.0f / (1.0f + d2 / r2);
            float shadow = 1.0f;
            if (ls->occluder_count && y < 3.6f) {
                for (int k = 0; k < ls->occluder_count; k++) {
                    if (light_ray_blocked(P, ls->p[i], &ls->occ[k])) {
                        shadow = 0.16f;
                        break;
                    }
                }
            }
            float c = ndl * att * 2.10f * ls->intensity[i] * shadow;
            float lr = (float)ls->col[i].r / 255.0f;
            float lg = (float)ls->col[i].g / 255.0f;
            float lb = (float)ls->col[i].b / 255.0f;
            rr += c * lr;
            gg += c * lg;
            bl += c * lb;
            if (ls->spec > 0.0f) {
                Vector3 H = Vector3Normalize(Vector3Add(L, V));
                float nh = Vector3DotProduct(N, H);
                if (nh > 0.0f) {
                    float sp = powf(nh, 32.0f) * ls->spec * att *
                               ls->intensity[i] * shadow;
                    rr += sp * (0.65f + 0.35f * lr);
                    gg += sp * (0.65f + 0.35f * lg);
                    bl += sp * (0.65f + 0.35f * lb);
                }
            }
        }
        if (fabsf(ny) < 0.5f) {
            float fb = 0.04f * (1.0f - gcs11_clamp(y * 0.22f, 0.0f, 1.0f));
            rr += fb * 0.85f;
            gg += fb * 0.92f;
            bl += fb;
        }
    }
    rr = gcs11_clamp(rr, 0.14f, 1.60f);
    gg = gcs11_clamp(gg, 0.14f, 1.60f);
    bl = gcs11_clamp(bl, 0.14f, 1.60f);
    int r = (int)((float)br * rr + 0.5f);
    int g = (int)((float)bg * gg + 0.5f);
    int b = (int)((float)bb * bl + 0.5f);
    out[0] = (unsigned char)(r < 0 ? 0 : (r > 255 ? 255 : r));
    out[1] = (unsigned char)(g < 0 ? 0 : (g > 255 ? 255 : g));
    out[2] = (unsigned char)(b < 0 ? 0 : (b > 255 ? 255 : b));
}

static void lit_quad(const WorldLightSet *ls,
                     float ax, float ay, float az, float bx, float by, float bz,
                     float cx, float cy, float cz, float dx, float dy, float dz,
                     float nx, float ny, float nz,
                     unsigned char br, unsigned char bg, unsigned char bb,
                     float u0, float v0, float u1, float v1) {
    unsigned char c0[3], c1[3], c2[3], c3[3];
    light_shade(ls, ax, ay, az, nx, ny, nz, br, bg, bb, c0);
    light_shade(ls, bx, by, bz, nx, ny, nz, br, bg, bb, c1);
    light_shade(ls, cx, cy, cz, nx, ny, nz, br, bg, bb, c2);
    light_shade(ls, dx, dy, dz, nx, ny, nz, br, bg, bb, c3);
    rlNormal3f(nx, ny, nz);
    rlTexCoord2f(u0, v0); rlColor4ub(c0[0], c0[1], c0[2], 255); rlVertex3f(ax, ay, az);
    rlTexCoord2f(u1, v0); rlColor4ub(c1[0], c1[1], c1[2], 255); rlVertex3f(bx, by, bz);
    rlTexCoord2f(u1, v1); rlColor4ub(c2[0], c2[1], c2[2], 255); rlVertex3f(cx, cy, cz);
    rlTexCoord2f(u0, v1); rlColor4ub(c3[0], c3[1], c3[2], 255); rlVertex3f(dx, dy, dz);
}

static void draw_box_lit_rep_uv(const WorldLightSet *ls, float x, float y, float z,
                                float w, float h, float d, Color base, int surface,
                                float rep_override, float repx, float repy) {
    world_stat_boxes++;
    world_stat_triangles += 12;
    Texture2D *tex = surface >= 0 ? material_surface_texture(surface) : NULL;
    float rx = repx > 0.0f ? repx :
               (rep_override > 0.0f ? rep_override :
                (surface >= 0 ? material_surface_repeat_x(surface) : 2.0f));
    float ry = repy > 0.0f ? repy :
               (rep_override > 0.0f ? rep_override :
                (surface >= 0 ? material_surface_repeat_y(surface) : 2.0f));
    if (rx < 0.05f) rx = 0.05f;
    if (ry < 0.05f) ry = 0.05f;
    float x0 = x - w * 0.5f, x1 = x + w * 0.5f;
    float y0 = y - h * 0.5f, y1 = y + h * 0.5f;
    float z0 = z - d * 0.5f, z1 = z + d * 0.5f;
    float ux = w / rx, uy = d / rx, uz = h / ry;
    float vx = w / rx, vy = d / ry, vz = h / ry;
    float ox = surface >= 0 ? material_surface_uv_offset_x(surface) : 0.0f;
    float oy = surface >= 0 ? material_surface_uv_offset_y(surface) : 0.0f;
    int use_tint = rep_override > 0.0f;
    Color mt = surface >= 0 ? material_surface_tint(surface) : (Color){255,255,255,255};
    unsigned char br = (tex && !use_tint) ? mt.r : base.r;
    unsigned char bg = (tex && !use_tint) ? mt.g : base.g;
    unsigned char bb = (tex && !use_tint) ? mt.b : base.b;
    rlSetTexture(tex ? tex->id : 0);
    rlDisableBackfaceCulling();
    rlBegin(RL_QUADS);
    lit_quad(ls, x0, y0, z0, x1, y0, z0, x1, y0, z1, x0, y0, z1,
             0, -1, 0, br, bg, bb, ox, oy, ox + vx, oy + vy);
    lit_quad(ls, x0, y1, z1, x1, y1, z1, x1, y1, z0, x0, y1, z0,
             0, 1, 0, br, bg, bb, ox, oy, ox + vx, oy + vy);
    lit_quad(ls, x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0,
             0, 0, -1, br, bg, bb, ox, oy, ox + vx, oy + vz);
    lit_quad(ls, x1, y0, z1, x0, y0, z1, x0, y1, z1, x1, y1, z1,
             0, 0, 1, br, bg, bb, ox, oy, ox + vx, oy + vz);
    lit_quad(ls, x0, y0, z1, x0, y0, z0, x0, y1, z0, x0, y1, z1,
             -1, 0, 0, br, bg, bb, oy, ox, oy + uy, ox + vz);
    lit_quad(ls, x1, y0, z0, x1, y0, z1, x1, y1, z1, x1, y1, z0,
             1, 0, 0, br, bg, bb, oy, ox, oy + uy, ox + vz);
    rlEnd();
    rlEnableBackfaceCulling();
    rlSetTexture(0);
}

static void draw_box_lit_rep(const WorldLightSet *ls, float x, float y, float z,
                             float w, float h, float d, Color base, int surface,
                             float rep_override) {
    draw_box_lit_rep_uv(ls, x, y, z, w, h, d, base, surface, rep_override, 0, 0);
}

static void draw_box_lit(const WorldLightSet *ls, float x, float y, float z,
                         float w, float h, float d, Color base, int surface) {
    draw_box_lit_rep_uv(ls, x, y, z, w, h, d, base, surface, 0.0f, 0, 0);
}

static void wall_inward(int wall, float *ix, float *iz) {
    *ix = wall == 2 ? 1.0f : (wall == 3 ? -1.0f : 0.0f);
    *iz = wall == 0 ? 1.0f : (wall == 1 ? -1.0f : 0.0f);
}

static void wall_box_side(const WorldLightSet *ls, int wall, float fixed,
                          float a0, float a1, float y0, float y1,
                          float thickness, float offset, Color base,
                          int surface, int side) {
    float ix, iz;
    wall_inward(wall, &ix, &iz);
    float ac = (a0 + a1) * 0.5f;
    float off = (float)side * (offset + thickness * 0.5f);
    float cx = fixed + ix * off;
    float cz = fixed + iz * off;
    float yc = (y0 + y1) * 0.5f;
    if (wall < 2)
        draw_box_lit(ls, ac, yc, cz, a1 - a0, y1 - y0, thickness, base, surface);
    else
        draw_box_lit(ls, cx, yc, ac, thickness, y1 - y0, a1 - a0, base, surface);
}

static void wall_box(const WorldLightSet *ls, int wall, float fixed,
                     float a0, float a1, float y0, float y1,
                     float thickness, float offset, Color base, int surface) {
    wall_box_side(ls, wall, fixed, a0, a1, y0, y1, thickness, offset,
                  base, surface, 1);
}

static void wall_trim_span(const WorldLightSet *ls, int wall, float fixed,
                           float a0, float a1, float y, int surface) {
    if (a1 - a0 < 0.02f) return;
    wall_box(ls, wall, fixed, a0, a1, y - 0.025f, y + 0.025f,
             0.030f, 0.050f, (Color){255,255,255,255}, surface);
}

static void draw_access_panel(const WorldLightSet *ls, int wall, float fixed,
                              float a0, float a1, float y0, float y1) {
    wall_box(ls, wall, fixed, a0, a1, y0, y1, 0.020f, 0.005f,
             (Color){26,29,32,255}, -1);
    float ins = 0.035f;
    wall_box(ls, wall, fixed, a0 + ins, a1 - ins, y0 + ins, y1 - ins,
             0.030f, 0.018f, (Color){255,255,255,255}, 5);
    float fw = 0.035f;
    wall_box(ls, wall, fixed, a0, a1, y0, y0 + fw, 0.030f, 0.052f,
             (Color){255,255,255,255}, 6);
    wall_box(ls, wall, fixed, a0, a1, y1 - fw, y1, 0.030f, 0.052f,
             (Color){255,255,255,255}, 6);
    wall_box(ls, wall, fixed, a0, a0 + fw, y0, y1, 0.030f, 0.052f,
             (Color){255,255,255,255}, 6);
    wall_box(ls, wall, fixed, a1 - fw, a1, y0, y1, 0.030f, 0.052f,
             (Color){255,255,255,255}, 6);
    float ca = (a0 + a1) * 0.5f, cy = (y0 + y1) * 0.5f;
    float da = (a1 - a0) * 0.28f, dy = (y1 - y0) * 0.28f;
    for (int sy = -1; sy <= 1; sy += 2) {
        for (int sa = -1; sa <= 1; sa += 2) {
            float fa = ca + (float)sa * da;
            float fy = cy + (float)sy * dy;
            wall_box(ls, wall, fixed, fa - 0.022f, fa + 0.022f,
                     fy - 0.022f, fy + 0.022f, 0.016f, 0.076f,
                     (Color){255,255,255,255}, 6);
        }
    }
}

static void draw_wall_vent(const WorldLightSet *ls, int wall, float fixed,
                           float ac, float yc) {
    float aw = 0.86f, ah = 0.50f;
    wall_box(ls, wall, fixed, ac - aw * 0.5f, ac + aw * 0.5f,
             yc - ah * 0.5f, yc + ah * 0.5f, 0.020f, 0.062f,
             (Color){255,255,255,255}, 6);
    wall_box(ls, wall, fixed, ac - 0.38f, ac + 0.38f,
             yc - 0.20f, yc + 0.20f, 0.012f, 0.080f,
             (Color){255,255,255,255}, 7);
    for (int i = 0; i < 5; i++) {
        float sy = yc - 0.16f + 0.08f * (float)i;
        wall_box(ls, wall, fixed, ac - 0.34f, ac + 0.34f,
                 sy - 0.009f, sy + 0.009f, 0.012f, 0.091f,
                 (Color){28,31,34,255}, -1);
    }
}

static void wall_segment(const WorldLightSet *ls, int wall, float fixed,
                         float a0, float a1, float y0, float y1,
                         int allow_access) {
    if (a1 - a0 < 0.10f || y1 - y0 < 0.12f) return;
    wall_box(ls, wall, fixed, a0, a1, y0 - 0.08f, y1 + 0.08f,
             0.040f, -0.020f, (Color){30,33,36,255}, -1);
    float mid = (y0 + y1) * 0.5f;
    float ry0[2] = {y0, mid + GCS11_SEAM * 0.5f};
    float ry1[2] = {mid - GCS11_SEAM * 0.5f, y1};
    int rows = (ry1[0] - ry0[0] >= 0.12f) ? 2 : 1;
    if (rows == 1) { ry0[0] = y0; ry1[0] = y1; }
    int n = (int)((a1 - a0) / 1.75f + 0.5f);
    if (n < 1) n = 1;
    float seg = (a1 - a0) / (float)n;
    int acc_i = -1;
    if (allow_access && n >= 2) {
        acc_i = (int)((float)n * 0.36f);
        if (acc_i >= n) acc_i = n - 1;
    }
    for (int row = 0; row < rows; row++) {
        for (int i = 0; i < n; i++) {
            float pa0 = a0 + (float)i * seg + GCS11_SEAM * 0.5f;
            float pa1 = a0 + (float)(i + 1) * seg - GCS11_SEAM * 0.5f;
            if (pa1 - pa0 < 0.08f) continue;
            if (row == 0 && i == acc_i)
                draw_access_panel(ls, wall, fixed, pa0, pa1, ry0[row], ry1[row]);
            else
                wall_box(ls, wall, fixed, pa0, pa1, ry0[row], ry1[row],
                         0.050f, 0.020f, (Color){255,255,255,255}, 5);
        }
    }
    wall_trim_span(ls, wall, fixed, a0, a1, y0 - 0.04f, 6);
    wall_trim_span(ls, wall, fixed, a0, a1, y1 + 0.04f, 6);
}

static void draw_header_back(const WorldLightSet *ls, int wall, float fixed,
                             float a0, float a1, float y0, float y1) {
    if (a1 - a0 < 0.10f || y1 - y0 < 0.12f) return;
    wall_box_side(ls, wall, fixed, a0, a1, y0 - 0.08f, y1 + 0.08f,
                  0.040f, -0.020f, (Color){30,33,36,255}, -1, -1);
    int n = (int)((a1 - a0) / 1.75f + 0.5f);
    if (n < 1) n = 1;
    float mid = (y0 + y1) * 0.5f;
    float ry0[2] = {y0, mid + GCS11_SEAM * 0.5f};
    float ry1[2] = {mid - GCS11_SEAM * 0.5f, y1};
    int rows = (ry1[0] - ry0[0] >= 0.12f) ? 2 : 1;
    if (rows == 1) { ry0[0] = y0; ry1[0] = y1; }
    float seg = (a1 - a0) / (float)n;
    for (int row = 0; row < rows; row++) {
        for (int i = 0; i < n; i++) {
            float pa0 = a0 + (float)i * seg + GCS11_SEAM * 0.5f;
            float pa1 = a0 + (float)(i + 1) * seg - GCS11_SEAM * 0.5f;
            if (pa1 - pa0 < 0.08f) continue;
            wall_box_side(ls, wall, fixed, pa0, pa1, ry0[row], ry1[row],
                          0.050f, 0.020f, (Color){255,255,255,255}, 5, -1);
        }
    }
    wall_box_side(ls, wall, fixed, a0, a1, y0 - 0.065f, y0 - 0.015f,
                  0.030f, 0.050f, (Color){255,255,255,255}, 6, -1);
    wall_box_side(ls, wall, fixed, a0, a1, y1 + 0.015f, y1 + 0.065f,
                  0.030f, 0.050f, (Color){255,255,255,255}, 6, -1);
}

static void draw_light_strip(const WorldLightSet *ls, float cx, float cz,
                             float length, float y, int along_x) {
    if (length < 0.5f) return;
    Color housing = {54, 58, 62, 255};
    Color lamp = {255, 236, 198, 255};
    Color inner = {255, 248, 228, 255};
    Texture2D *lt = material_surface_texture(14);
    int emissive = lt && material_surface_emissive(14) > 0.0f;
    if (along_x) {
        draw_box_lit(ls, cx, y, cz, length, 0.070f, 0.32f, housing, -1);
        if (emissive)
            draw_box_emissive(lt, cx, y - 0.047f, cz, length - 0.10f, 0.026f, 0.24f,
                              lamp, material_surface_repeat_x(14),
                              material_surface_repeat_y(14));
        else
            draw_box(cx, y - 0.047f, cz, length - 0.10f, 0.026f, 0.24f, lamp);
        draw_box(cx, y - 0.062f, cz, length - 0.24f, 0.010f, 0.16f, inner);
    } else {
        draw_box_lit(ls, cx, y, cz, 0.32f, 0.070f, length, housing, -1);
        if (emissive)
            draw_box_emissive(lt, cx, y - 0.047f, cz, 0.24f, 0.026f, length - 0.10f,
                              lamp, material_surface_repeat_x(14),
                              material_surface_repeat_y(14));
        else
            draw_box(cx, y - 0.047f, cz, 0.24f, 0.026f, length - 0.10f, lamp);
        draw_box(cx, y - 0.062f, cz, 0.16f, 0.010f, length - 0.24f, inner);
    }
}

static void draw_ceiling_field(const WorldLightSet *ls, float cx, float cz,
                               float w, float d, float h) {
    draw_box_lit(ls, cx, h + 0.035f, cz, w, 0.070f, d,
                 (Color){28,31,34,255}, -1);
    int nx = (int)(w / 3.2f + 0.5f);
    int nz = (int)(d / 3.2f + 0.5f);
    if (nx < 1) nx = 1;
    if (nz < 1) nz = 1;
    float sw = w / (float)nx, sd = d / (float)nz;
    for (int ix = 0; ix < nx; ix++) {
        for (int iz = 0; iz < nz; iz++) {
            float px = cx - w * 0.5f + sw * ((float)ix + 0.5f);
            float pz = cz - d * 0.5f + sd * ((float)iz + 0.5f);
            draw_box_lit(ls, px, h + 0.005f, pz,
                         sw - GCS11_SEAM, 0.030f, sd - GCS11_SEAM,
                         (Color){255,255,255,255}, 2);
        }
    }
    draw_box_lit(ls, cx, h - 0.020f, cz - d * 0.5f + 0.025f,
                 w, 0.025f, 0.05f, (Color){255,255,255,255}, 6);
    draw_box_lit(ls, cx, h - 0.020f, cz + d * 0.5f - 0.025f,
                 w, 0.025f, 0.05f, (Color){255,255,255,255}, 6);
    draw_box_lit(ls, cx - w * 0.5f + 0.025f, h - 0.020f, cz,
                 0.05f, 0.025f, d, (Color){255,255,255,255}, 6);
    draw_box_lit(ls, cx + w * 0.5f - 0.025f, h - 0.020f, cz,
                 0.05f, 0.025f, d, (Color){255,255,255,255}, 6);
}

static void draw_portal_frame(const WorldLightSet *ls, int wall, float fixed,
                              float centre, float gap) {
    float y1 = GCS11_PORTAL_H + 0.10f;
    for (int side = -1; side <= 1; side += 2) {
        float a = centre + (float)side * (gap * 0.5f + 0.050f);
        wall_box(ls, wall, fixed, a - 0.050f, a + 0.050f, 0.0f, y1,
                 0.060f, 0.020f, (Color){255,255,255,255}, 6);
    }
    wall_box(ls, wall, fixed, centre - gap * 0.5f - 0.10f,
             centre + gap * 0.5f + 0.10f, GCS11_PORTAL_H - 0.025f,
             GCS11_PORTAL_H + 0.10f, 0.060f, 0.020f,
             (Color){255,255,255,255}, 6);
}

static void draw_floor_grid(const WorldLightSet *ls, float cx, float cz,
                            float w, float d, int nx, int nz, int surface) {
    Texture2D *tex = material_surface_texture(surface);
    float repx = material_surface_repeat_x(surface);
    float repy = material_surface_repeat_y(surface);
    if (repx < 0.05f) repx = 0.05f;
    if (repy < 0.05f) repy = 0.05f;
    float uox = material_surface_uv_offset_x(surface);
    float uoy = material_surface_uv_offset_y(surface);
    float x0 = cx - w * 0.5f;
    float z0 = cz - d * 0.5f;
    float sw = w / (float)nx;
    float sd = d / (float)nz;
    rlSetTexture(tex ? tex->id : 0);
    rlDisableBackfaceCulling();
    rlBegin(RL_QUADS);
    for (int ix = 0; ix < nx; ix++) {
        float ax = x0 + sw * (float)ix;
        float bx = ax + sw;
        for (int iz = 0; iz < nz; iz++) {
            float az = z0 + sd * (float)iz;
            float bz = az + sd;
            lit_quad(ls, ax, 0.002f, bz, bx, 0.002f, bz,
                     bx, 0.002f, az, ax, 0.002f, az,
                     0, 1, 0, active_floor_tint.r, active_floor_tint.g,
                     active_floor_tint.b,
                     uox + (ax - x0) / repx, uoy + (bz - z0) / repy,
                     uox + (bx - x0) / repx, uoy + (az - z0) / repy);
        }
    }
    rlEnd();
    rlEnableBackfaceCulling();
    rlSetTexture(0);
    world_stat_boxes++;
    world_stat_triangles += nx * nz * 2;
}

static void draw_room_surfaces(int idx) {
    WorldRoom *r = &world.rooms[idx];
    world_set_palette(r->palette);
    WorldLightSet ls;
    room_light_set(r, &ls);
    world_light_build_occluders(r, &ls);
    int custom_floor = r->palette >= 0 && r->palette < MAX_PALETTES &&
                       world_mat_cfg.pal_present[r->palette] && active_surf_floor >= 0;
    if ((r->palette == 3 || (r->palette < MAX_PALETTES && world_mat_cfg.pal_industrial[r->palette])) &&
        gcs11_industrial_lighting_enabled()) {
        draw_box_lit(&ls, r->x, -0.030f, r->z, r->w, 0.050f, r->d,
                     (Color){26,29,32,255}, -1);
        draw_floor_grid(&ls, r->x, r->z, r->w, r->d, 12, 12, 1);
    } else if (custom_floor) {
        draw_box_lit_rep_uv(&ls, r->x, -0.02f, r->z, r->w, 0.04f, r->d,
                            active_floor_tint, 1, 0.0f,
                            material_surface_repeat_x(1), material_surface_repeat_y(1));
    } else if (r->palette == 3 && gcs11_industrial_materials_enabled()) {
        draw_box_lit_rep_uv(&ls, r->x, -0.02f, r->z, r->w, 0.04f, r->d,
                            active_floor_tint, 1, 0.0f,
                            material_surface_repeat_x(1), material_surface_repeat_y(1));
    } else {
        draw_box_lit(&ls, r->x, -0.02f, r->z, r->w, 0.04f, r->d,
                     (Color){42,45,48,255}, 1);
    }
    draw_box_lit(&ls, r->x, 0.010f, r->z - r->d * 0.5f + 0.035f,
                 r->w, 0.020f, 0.07f, (Color){255,255,255,255}, 6);
    draw_box_lit(&ls, r->x, 0.010f, r->z + r->d * 0.5f - 0.035f,
                 r->w, 0.020f, 0.07f, (Color){255,255,255,255}, 6);
    draw_box_lit(&ls, r->x - r->w * 0.5f + 0.035f, 0.010f, r->z,
                 0.07f, 0.020f, r->d, (Color){255,255,255,255}, 6);
    draw_box_lit(&ls, r->x + r->w * 0.5f - 0.035f, 0.010f, r->z,
                 0.07f, 0.020f, r->d, (Color){255,255,255,255}, 6);

    draw_ceiling_field(&ls, r->x, r->z, r->w, r->d, r->h);

    int along_x = r->w >= r->d;
    float longdim = along_x ? r->w : r->d;
    float shortdim = along_x ? r->d : r->w;
    float strip_len = longdim - 1.6f;
    if (strip_len < 1.0f) strip_len = longdim * 0.6f;
    float strip_off = shortdim * 0.18f;
    if (strip_off < 0.9f) strip_off = 0.9f;
    int strips = shortdim > 6.0f ? 2 : 1;
    int industrial_fixture =
        r->palette == 3 && gcs11_industrial_lighting_enabled() &&
        ls.fixture_lights > 0;
    if (!industrial_fixture) {
        for (int i = 0; i < strips; i++) {
            float perp = strips == 1 ? 0.0f : (i ? strip_off : -strip_off);
            if (along_x)
                draw_light_strip(&ls, r->x, r->z + perp, strip_len, r->h - 0.10f, 1);
            else
                draw_light_strip(&ls, r->x + perp, r->z, strip_len, r->h - 0.10f, 0);
        }
    }

    int access_wall = (r->id + 1) % 4;
    int vent_wall = -1;
    for (int w = 0; w < 4; w++)
        if (!world_conn_for_wall(idx, w)) { vent_wall = w; break; }

    for (int wall = 0; wall < 4; wall++) {
        float fixed, a0, a1;
        if (wall < 2) {
            fixed = r->z + (wall == 0 ? -r->d * 0.5f : r->d * 0.5f);
            a0 = r->x - r->w * 0.5f;
            a1 = r->x + r->w * 0.5f;
        } else {
            fixed = r->x + (wall == 2 ? -r->w * 0.5f : r->w * 0.5f);
            a0 = r->z - r->d * 0.5f;
            a1 = r->z + r->d * 0.5f;
        }
        WorldConn *c = world_conn_for_wall(idx, wall);
        float gap = c ? c->width : 0.0f;
        float gc = c ? (wall < 2 ? c->x : c->z) : 0.0f;
        if (gap > 0.0f && gc - gap * 0.5f > a0 && gc + gap * 0.5f < a1) {
            float l0 = a0, l1 = gc - gap * 0.5f;
            float r0 = gc + gap * 0.5f, r1 = a1;
            int allow_left = wall == access_wall && (l1 - l0) >= (r1 - r0);
            int allow_right = wall == access_wall && !allow_left;
            wall_segment(&ls, wall, fixed, l0, l1, 0.10f, r->h - 0.10f, allow_left);
            wall_segment(&ls, wall, fixed, r0, r1, 0.10f, r->h - 0.10f, allow_right);
            wall_segment(&ls, wall, fixed, gc - gap * 0.5f, gc + gap * 0.5f,
                         GCS11_PORTAL_H + 0.06f, r->h - 0.10f, 0);
            draw_header_back(&ls, wall, fixed, gc - gap * 0.5f,
                             gc + gap * 0.5f, GCS11_PORTAL_H + 0.06f,
                             r->h - 0.10f);
            draw_portal_frame(&ls, wall, fixed, gc, gap);
        } else {
            wall_segment(&ls, wall, fixed, a0, a1, 0.10f, r->h - 0.10f,
                         wall == access_wall);
        }
        if (wall == vent_wall &&
            (r->palette == 2 || (r->id % 3) == 0))
            draw_wall_vent(&ls, wall, fixed, a0 + (a1 - a0) * 0.55f,
                           r->h * 0.70f);
    }
}

static void draw_corridor_surfaces(int ci) {
    WorldConn *c = &world.conns[ci];
    if (c->hi - c->lo < 0.01f) return;
    WorldRoom *ra = &world.rooms[c->a];
    world_set_palette(ra->palette);
    WorldLightSet ls;
    corridor_light_set(c, ra, &ls);
    float len = c->hi - c->lo;
    float mid = (c->hi + c->lo) * 0.5f;
    float h = ra->h;
    float cx = c->axis == 0 ? c->x : mid;
    float cz = c->axis == 0 ? mid : c->z;
    float cw = c->axis == 0 ? c->width : len;
    float cd = c->axis == 0 ? len : c->width;

    draw_box_lit(&ls, cx, -0.02f, cz, cw, 0.04f, cd, (Color){42,45,48,255}, 1);
    draw_ceiling_field(&ls, cx, cz, cw, cd, h);
    draw_light_strip(&ls, cx, cz, (c->axis == 0 ? len : len) - 0.25f,
                     h - 0.10f, c->axis == 0 ? 0 : 1);

    if (c->axis == 0) {
        wall_segment(&ls, 2, c->x - c->width * 0.5f, c->lo, c->hi,
                     0.10f, h - 0.10f, 0);
        wall_segment(&ls, 3, c->x + c->width * 0.5f, c->lo, c->hi,
                     0.10f, h - 0.10f, 0);
    } else {
        wall_segment(&ls, 0, c->z - c->width * 0.5f, c->lo, c->hi,
                     0.10f, h - 0.10f, 0);
        wall_segment(&ls, 1, c->z + c->width * 0.5f, c->lo, c->hi,
                     0.10f, h - 0.10f, 0);
    }
}

typedef struct {
    float w, d, h;
    float cx, cz;
} ObjectDef;

#define GCS11_OBJECT_DEFS 19
#define GCS11_OBJECT_UV_REPEAT 0.45f

static const ObjectDef gcs11_object_defs[GCS11_OBJECT_DEFS] = {
    {1.30f, 0.75f, 1.30f, 0.70f, 0.44f},
    {1.20f, 0.10f, 0.72f, 0.62f, 0.08f},
    {0.62f, 0.62f, 1.05f, 0.33f, 0.33f},
    {1.80f, 0.80f, 0.76f, 0.92f, 0.42f},
    {1.05f, 2.10f, 0.75f, 0.55f, 1.08f},
    {0.80f, 0.55f, 1.95f, 0.42f, 0.30f},
    {0.90f, 0.70f, 0.75f, 0.47f, 0.37f},
    {0.90f, 2.05f, 0.95f, 0.47f, 1.05f},
    {1.10f, 0.55f, 1.80f, 0.57f, 0.30f},
    {1.40f, 0.90f, 1.70f, 0.72f, 0.47f},
    {1.30f, 1.00f, 0.87f, 0.65f, 0.50f},
    {2.40f, 0.22f, 0.24f, 1.20f, 0.12f},
    {0.22f, 0.24f, 2.80f, 0.12f, 0.13f},
    {2.00f, 0.40f, 0.50f, 1.00f, 0.20f},
    {2.00f, 0.40f, 0.40f, 1.00f, 0.20f},
    {1.20f, 0.28f, 0.14f, 0.60f, 0.14f},
    {1.60f, 0.60f, 2.00f, 0.80f, 0.30f},
    {1.20f, 0.40f, 0.02f, 0.60f, 0.20f},
    {1.20f, 0.80f, 0.03f, 0.60f, 0.40f}
};

enum { OR_BODY = 0, OR_TRIM, OR_ACCENT, OR_PAD, OR_DARK, OR_SCREEN, OR_LIGHT, OR_UI, OR_HAZARD };

static int gva_object_ray_point_blocked(float x, float y, float z) {
    if (!world_mode) return 0;
    for (int i = 0; i < world.nobj; i++) {
        WorldObject *o = &world.objects[i];
        if (o->type < 0 || o->type > 18 || o->room < 0 || o->room >= world.nrooms) continue;
        const ObjectDef *d = &gcs11_object_defs[o->type];
        WorldRoom *r = &world.rooms[o->room];
        float hx = d->cx * o->scale, hz = d->cz * o->scale;
        if (o->rot == 90 || o->rot == 270) { float t = hx; hx = hz; hz = t; }
        float cx = r->x + o->x, cz = r->z + o->z;
        float y0 = o->y, y1 = o->y + d->h * o->scale;
        if (x > cx - hx && x < cx + hx && z > cz - hz && z < cz + hz &&
            y > y0 && y < y1) return 1;
    }
    return 0;
}

static const Color gcs11_body_tint[10] = {
    {235,238,240,255}, {228,238,248,255}, {238,246,244,255},
    {228,230,232,255}, {220,215,205,255}, {228,242,235,255},
    {235,235,232,255}, {235,235,232,255}, {230,235,235,255}, {230,235,235,255}
};
static const Color gcs11_trim_tint[10] = {
    {220,226,230,255}, {220,226,230,255}, {220,226,230,255},
    {220,226,230,255}, {220,226,230,255}, {220,226,230,255},
    {225,225,222,255}, {225,225,222,255}, {225,225,222,255}, {225,225,222,255}
};
static const Color gcs11_accent_tint[10] = {
    {210,216,220,255}, {210,220,230,255}, {225,235,235,255},
    {205,208,210,255}, {200,195,185,255}, {215,230,222,255},
    {225,225,222,255}, {225,225,222,255}, {225,225,222,255}, {225,225,222,255}
};
static const int gcs11_screen_surface[10] =
    {-1, -1, -1, -1, -1, -1, 13, -1, 13, 13};
static const int gcs11_light_surface[10] =
    {-1, -1, -1, -1, -1, 14, 14, -1, 14, 14};
static const int gcs11_ui_surface[10] =
    {-1, -1, -1, -1, -1, -1, 15, -1, 15, 15};

typedef struct {
    const WorldLightSet *ls;
    float ox, oy, oz, scale;
    float c, s;
    int rot, finish, power, type, simple;
} ObjCtx;

typedef struct {
    int kind, role, surface;
    float minx, maxx, miny, maxy, minz, maxz;
} ObjAuditPart;

#define OBJ_AUDIT_MAX 64
static ObjAuditPart obj_audit_parts[OBJ_AUDIT_MAX];
static int obj_audit_count;
static int obj_audit_enabled;
static int obj_audit_dry;
static int obj_audit_total_coplanar;

static void obj_audit_record(int kind, int role, int surface,
                             float minx, float maxx, float miny, float maxy,
                             float minz, float maxz) {
    if (obj_audit_count >= OBJ_AUDIT_MAX) return;
    ObjAuditPart *p = &obj_audit_parts[obj_audit_count++];
    p->kind = kind;
    p->role = role;
    p->surface = surface;
    p->minx = minx; p->maxx = maxx;
    p->miny = miny; p->maxy = maxy;
    p->minz = minz; p->maxz = maxz;
}

static float obj_overlap(float a0, float a1, float b0, float b1) {
    float lo = a0 > b0 ? a0 : b0;
    float hi = a1 < b1 ? a1 : b1;
    return hi > lo ? hi - lo : 0.0f;
}

static void object_audit_report(int type) {
    int hits = 0;
    for (int i = 0; i < obj_audit_count; i++) {
        for (int j = i + 1; j < obj_audit_count; j++) {
            ObjAuditPart *a = &obj_audit_parts[i];
            ObjAuditPart *b = &obj_audit_parts[j];
            if (a->kind != 0 || b->kind != 0) continue;
            float amin[3] = {a->minx, a->miny, a->minz};
            float amax[3] = {a->maxx, a->maxy, a->maxz};
            float bmin[3] = {b->minx, b->miny, b->minz};
            float bmax[3] = {b->maxx, b->maxy, b->maxz};
            for (int axis = 0; axis < 3; axis++) {
                int o1 = (axis + 1) % 3;
                int o2 = (axis + 2) % 3;
                float pa[2] = {amin[axis], amax[axis]};
                float pb[2] = {bmin[axis], bmax[axis]};
                for (int pi = 0; pi < 2; pi++) {
                    for (int pj = 0; pj < 2; pj++) {
                        if (fabsf(pa[pi] - pb[pj]) > 0.0005f) continue;
                        float oa = obj_overlap(amin[o1], amax[o1], bmin[o1], bmax[o1]);
                        float ob = obj_overlap(amin[o2], amax[o2], bmin[o2], bmax[o2]);
                        float area = oa * ob;
                        if (area < 0.0025f) continue;
                        if (area > 0.05f || a->role != b->role ||
                            a->surface != b->surface) {
                            if (hits < 20)
                                printf("AUDIT_COPLANAR type=%d partA=%d partB=%d axis=%c plane=%.3f area=%.4f roleA=%d roleB=%d surfA=%d surfB=%d\n",
                                       type, i, j, axis == 0 ? 'x' : (axis == 1 ? 'y' : 'z'),
                                       pa[pi], area, a->role, b->role,
                                       a->surface, b->surface);
                            hits++;
                        }
                    }
                }
            }
        }
    }
    obj_audit_total_coplanar += hits;
    printf("AUDIT type=%d parts=%d coplanar=%d\n", type, obj_audit_count, hits);
}

static Color obj_role_color(const ObjCtx *o, int role) {
    const ObjectFinish *f = &gcs11_finishes[o->finish];
    if (role == OR_PAD) return f->pad;
    if (role == OR_DARK) return f->dark;
    if (role == OR_SCREEN) return o->power ? f->screen_on : f->screen_off;
    if (role == OR_LIGHT) return f->light;
    if (role == OR_UI) return (Color){18,26,30,255};
    if (role == OR_HAZARD) return (Color){218,170,32,255};
    return f->pad;
}

static void obj_transform(const ObjCtx *o, float lx, float ly, float lz,
                          float *wx, float *wy, float *wz) {
    float x = lx * o->scale;
    float z = lz * o->scale;
    *wx = o->ox + x * o->c + z * o->s;
    *wz = o->oz - x * o->s + z * o->c;
    *wy = o->oy + ly * o->scale;
}

static void obj_box(ObjCtx *o, float x, float y, float z,
                    float w, float h, float d, int role) {
    float wx, wy, wz;
    obj_transform(o, x, y, z, &wx, &wy, &wz);
    float sw = w * o->scale, sh = h * o->scale, sd = d * o->scale;
    if (o->rot == 90 || o->rot == 270) {
        float t = sw; sw = sd; sd = t;
    }
    int surface = -1;
    if (role != OR_SCREEN && role != OR_LIGHT && role != OR_UI) {
        const ObjectFinish *f = &gcs11_finishes[o->finish];
        surface = role == OR_BODY ? f->body :
                  (role == OR_TRIM ? f->trim : f->accent);
    }
    if (obj_audit_enabled)
        obj_audit_record(0, role, surface, wx - sw * 0.5f, wx + sw * 0.5f,
                         wy - sh * 0.5f, wy + sh * 0.5f,
                         wz - sd * 0.5f, wz + sd * 0.5f);
    if (obj_audit_dry) return;
    world_stat_object_parts++;
    if (role == OR_SCREEN || role == OR_LIGHT || role == OR_UI) {
        int esurf = role == OR_SCREEN ? gcs11_screen_surface[o->finish] :
                    (role == OR_LIGHT ? gcs11_light_surface[o->finish] :
                     gcs11_ui_surface[o->finish]);
        Texture2D *etex = esurf >= 0 ? material_surface_texture(esurf) : NULL;
        if (etex && esurf >= 0 && material_surface_emissive(esurf) > 0.0f) {
            float em = material_surface_emissive(esurf);
            if (em > 1.0f) em = 1.0f;
            unsigned char v = o->power ? (unsigned char)(55 + 200.0f * em) : 55;
            Color tint = {v, v, v, 255};
            draw_box_emissive(etex, wx, wy, wz, sw, sh, sd, tint,
                              material_surface_repeat_x(esurf),
                              material_surface_repeat_y(esurf));
            return;
        }
        draw_box(wx, wy, wz, sw, sh, sd, obj_role_color(o, role));
        return;
    }
    if (role == OR_PAD || role == OR_DARK || role == OR_HAZARD) {
        draw_box_lit(o->ls, wx, wy, wz, sw, sh, sd, obj_role_color(o, role), -1);
        return;
    }
    Color tint = role == OR_BODY ? gcs11_body_tint[o->finish] :
                 (role == OR_TRIM ? gcs11_trim_tint[o->finish] :
                  gcs11_accent_tint[o->finish]);
    draw_box_lit_rep(o->ls, wx, wy, wz, sw, sh, sd, tint, surface,
                     GCS11_OBJECT_UV_REPEAT);
}

static void obj_cyl(ObjCtx *o, float x0, float y0, float z0,
                    float x1, float y1, float z1, float r, int role) {
    float ax, ay, az, bx, by, bz;
    obj_transform(o, x0, y0, z0, &ax, &ay, &az);
    obj_transform(o, x1, y1, z1, &bx, &by, &bz);
    float rr = r * o->scale;
    if (obj_audit_enabled)
        obj_audit_record(1, role, -1,
                         (ax < bx ? ax : bx) - rr, (ax > bx ? ax : bx) + rr,
                         (ay < by ? ay : by) - rr, (ay > by ? ay : by) + rr,
                         (az < bz ? az : bz) - rr, (az > bz ? az : bz) + rr);
    if (obj_audit_dry) return;
    world_stat_object_parts++;
    Color base = obj_role_color(o, role);
    Color c = base;
    if (role != OR_SCREEN && role != OR_LIGHT) {
        unsigned char rgb[3];
        light_shade(o->ls, ax, ay, az, 0.0f, 1.0f, 0.0f,
                    base.r, base.g, base.b, rgb);
        c = (Color){rgb[0], rgb[1], rgb[2], 255};
    }
    DrawCylinderEx((Vector3){ax, ay, az}, (Vector3){bx, by, bz},
                   r * o->scale, r * o->scale, 10, c);
}

static void obj_sphere(ObjCtx *o, float x, float y, float z, float r, int role) {
    float wx, wy, wz;
    obj_transform(o, x, y, z, &wx, &wy, &wz);
    float rr = r * o->scale;
    if (obj_audit_enabled)
        obj_audit_record(2, role, -1, wx - rr, wx + rr, wy - rr, wy + rr,
                         wz - rr, wz + rr);
    if (obj_audit_dry) return;
    world_stat_object_parts++;
    Color base = obj_role_color(o, role);
    unsigned char rgb[3];
    light_shade(o->ls, wx, wy, wz, 0.0f, 1.0f, 0.0f,
                base.r, base.g, base.b, rgb);
    DrawSphere((Vector3){wx, wy, wz}, r * o->scale,
               (Color){rgb[0], rgb[1], rgb[2], 255});
}

static void obj_screen(ObjCtx *o, float x, float y, float z,
                       float w, float h) {
    obj_box(o, x, y, z, w, h, 0.08f, OR_DARK);
    obj_box(o, x, y, z + 0.045f, w - 0.10f, h - 0.10f, 0.02f, OR_SCREEN);
    if (o->power) {
        obj_box(o, x, y + 0.10f, z + 0.064f, w - 0.22f, 0.018f, 0.008f, OR_UI);
        obj_box(o, x, y - 0.01f, z + 0.064f, (w - 0.22f) * 0.62f, 0.014f, 0.008f, OR_UI);
        obj_box(o, x, y + 0.19f, z + 0.064f, (w - 0.22f) * 0.34f, 0.012f, 0.008f, OR_UI);
        obj_box(o, x + w * 0.5f - 0.09f, y - h * 0.5f + 0.05f, z + 0.064f,
                0.022f, 0.022f, 0.008f, OR_LIGHT);
    }
}

static void draw_simple_cabinet_parts(ObjCtx *o) {
    float W = 1.10f, D = 0.55f, H = 1.80f;
    obj_box(o, 0, (H + 0.07f) * 0.5f, 0, W, H - 0.07f, D, OR_BODY);
    obj_box(o, 0, 0.04f, 0, W + 0.04f, 0.08f, D + 0.04f, OR_DARK);
    obj_box(o, 0, H * 0.54f, D * 0.5f + 0.025f, W - 0.12f, H - 0.34f, 0.03f, OR_ACCENT);
    obj_box(o, 0, H * 0.54f, D * 0.5f + 0.045f, W - 0.30f, H - 0.64f, 0.015f, OR_SCREEN);
    obj_box(o, W * 0.5f - 0.12f, H * 0.54f, D * 0.5f + 0.055f, 0.04f, 0.18f, 0.02f, OR_TRIM);
}

static void draw_simple_machine_parts(ObjCtx *o) {
    float W = 1.40f, D = 0.90f, H = 1.40f;
    obj_box(o, 0, 0.08f, 0, W + 0.10f, 0.16f, D + 0.10f, OR_DARK);
    obj_box(o, 0, 0.78f, 0, W, H, D, OR_BODY);
    obj_box(o, 0, 1.55f, -0.03f, W - 0.10f, 0.30f, D - 0.10f, OR_TRIM);
    obj_box(o, 0.42f, 1.05f, D * 0.5f + 0.025f, 0.40f, 0.30f, 0.03f, OR_ACCENT);
    obj_box(o, 0.42f, 1.05f, D * 0.5f + 0.045f, 0.30f, 0.20f, 0.015f, OR_SCREEN);
    obj_box(o, -0.45f, 1.10f, D * 0.5f + 0.03f, 0.16f, 0.46f, 0.03f, OR_TRIM);
}

static void draw_simple_console_parts(ObjCtx *o) {
    float W = 1.30f, D = 0.75f, H = 1.35f;
    obj_box(o, 0, H * 0.5f, 0, W, H, D, OR_BODY);
    obj_box(o, 0, 0.72f, D * 0.5f + 0.02f, W - 0.14f, 0.30f, 0.03f, OR_ACCENT);
    obj_box(o, 0, 1.12f, D * 0.5f + 0.035f, W - 0.28f, 0.30f, 0.02f, OR_SCREEN);
    obj_box(o, 0, 0.72f, D * 0.5f + 0.045f, W - 0.34f, 0.16f, 0.015f, OR_UI);
    obj_box(o, 0, 0.18f, D * 0.5f + 0.02f, W - 0.40f, 0.06f, 0.02f, OR_TRIM);
}

static void draw_console_parts(ObjCtx *o) {
    float W = 1.30f, D = 0.75f;
    obj_box(o, 0, 0.38f, -0.02f, W, 0.76f, D - 0.06f, OR_BODY);
    obj_box(o, 0, 0.76f, -0.02f, W + 0.06f, 0.06f, D + 0.06f, OR_TRIM);
    obj_box(o, 0, 0.42f, 0.32f, W - 0.16f, 0.42f, 0.04f, OR_ACCENT);
    obj_box(o, 0, 1.02f, -0.27f, W - 0.10f, 0.50f, 0.10f, OR_BODY);
    obj_box(o, 0, 1.10f, -0.20f, W - 0.22f, 0.42f, 0.06f, OR_DARK);
    obj_box(o, 0, 1.10f, -0.165f, W - 0.32f, 0.34f, 0.02f, OR_SCREEN);
    obj_box(o, 0, 1.18f, -0.147f, W - 0.50f, 0.018f, 0.008f, OR_UI);
    obj_box(o, 0, 1.08f, -0.147f, (W - 0.50f) * 0.60f, 0.014f, 0.008f, OR_UI);
    obj_box(o, 0, 0.99f, -0.147f, (W - 0.50f) * 0.36f, 0.012f, 0.008f, OR_UI);
    obj_box(o, 0, 0.80f, 0.20f, 0.72f, 0.04f, 0.26f, OR_DARK);
    obj_box(o, -0.42f, 0.84f, 0.22f, 0.22f, 0.05f, 0.16f, OR_TRIM);
    obj_box(o, 0, 0.10f, 0.34f, W - 0.20f, 0.12f, 0.04f, OR_ACCENT);
    obj_box(o, 0, 1.35f, -0.24f, W - 0.16f, 0.06f, 0.26f, OR_TRIM);
    obj_box(o, -W * 0.5f + 0.11f, 1.05f, -0.20f, 0.06f, 0.50f, 0.08f, OR_TRIM);
    obj_box(o, W * 0.5f - 0.11f, 1.05f, -0.20f, 0.06f, 0.50f, 0.08f, OR_TRIM);
    for (int i = 0; i < 3; i++)
        obj_box(o, 0, 0.24f + 0.07f * (float)i, 0.345f,
                0.50f, 0.025f, 0.020f, OR_DARK);
    obj_box(o, 0, 0.20f, -D * 0.5f - 0.035f, W - 0.24f, 0.10f, 0.06f, OR_DARK);
    obj_box(o, -W * 0.5f + 0.01f, 0.46f, 0, 0.06f, 0.88f, 0.06f, OR_TRIM);
    obj_box(o, W * 0.5f - 0.01f, 0.46f, 0, 0.06f, 0.88f, 0.06f, OR_TRIM);
    obj_box(o, W * 0.5f - 0.14f, 0.82f, 0.34f, 0.04f, 0.02f, 0.012f, OR_LIGHT);
}

static void draw_screen_parts(ObjCtx *o) {
    float W = 1.20f, H = 0.72f;
    obj_screen(o, 0, H * 0.5f, 0, W, H);
    obj_box(o, 0, 0.06f, -0.06f, W + 0.04f, 0.10f, 0.10f, OR_TRIM);
    obj_box(o, 0, H * 0.5f, -0.06f, 0.30f, 0.30f, 0.08f, OR_TRIM);
}

static void draw_chair_parts(ObjCtx *o) {
    obj_cyl(o, 0, 0.04f, 0, 0, 0.10f, 0, 0.070f, OR_DARK);
    obj_box(o, 0, 0.06f, 0, 0.50f, 0.04f, 0.06f, OR_TRIM);
    obj_box(o, 0, 0.06f, 0, 0.06f, 0.04f, 0.50f, OR_TRIM);
    obj_sphere(o, -0.24f, 0.035f, 0.00f, 0.035f, OR_DARK);
    obj_sphere(o, 0.24f, 0.035f, 0.00f, 0.035f, OR_DARK);
    obj_sphere(o, 0.00f, 0.035f, -0.24f, 0.035f, OR_DARK);
    obj_sphere(o, 0.00f, 0.035f, 0.24f, 0.035f, OR_DARK);
    obj_cyl(o, 0, 0.08f, 0, 0, 0.42f, 0, 0.045f, OR_TRIM);
    obj_box(o, 0, 0.48f, 0, 0.58f, 0.10f, 0.56f, OR_PAD);
    obj_box(o, 0, 0.78f, -0.25f, 0.56f, 0.56f, 0.10f, OR_PAD);
    obj_box(o, -0.30f, 0.64f, -0.02f, 0.06f, 0.06f, 0.42f, OR_TRIM);
    obj_box(o, 0.30f, 0.64f, -0.02f, 0.06f, 0.06f, 0.42f, OR_TRIM);
    obj_box(o, 0, 1.07f, -0.25f, 0.30f, 0.08f, 0.08f, OR_TRIM);
}

static void draw_desk_parts(ObjCtx *o) {
    float W = 1.80f, D = 0.80f;
    obj_box(o, 0, 0.72f, 0, W, 0.08f, D, OR_BODY);
    obj_box(o, -W * 0.5f + 0.05f, 0.36f, 0, 0.06f, 0.72f, D - 0.06f, OR_BODY);
    obj_box(o, W * 0.5f - 0.05f, 0.36f, 0, 0.06f, 0.72f, D - 0.06f, OR_BODY);
    obj_box(o, 0, 0.47f, -D * 0.5f + 0.03f, W - 0.20f, 0.38f, 0.05f, OR_BODY);
    obj_box(o, 0.45f, 0.30f, 0.04f, 0.45f, 0.52f, 0.60f, OR_ACCENT);
    for (int i = 0; i < 3; i++) {
        obj_box(o, 0.45f, 0.16f + 0.14f * (float)i, 0.345f,
                0.36f, 0.02f, 0.02f, OR_TRIM);
        obj_box(o, 0.45f, 0.19f + 0.14f * (float)i, 0.372f,
                0.18f, 0.018f, 0.018f, OR_TRIM);
    }
    obj_box(o, 0, 0.04f, 0, W - 0.20f, 0.08f, D - 0.10f, OR_DARK);
    obj_box(o, -0.40f, 0.767f, -0.20f, 0.12f, 0.010f, 0.10f, OR_DARK);
    obj_box(o, 0, 0.95f, -D * 0.5f + 0.12f, W - 0.30f, 0.05f, 0.20f, OR_BODY);
    obj_box(o, -W * 0.5f + 0.25f, 0.82f, -D * 0.5f + 0.12f,
            0.05f, 0.30f, 0.05f, OR_TRIM);
    obj_box(o, W * 0.5f - 0.25f, 0.82f, -D * 0.5f + 0.12f,
            0.05f, 0.30f, 0.05f, OR_TRIM);
    obj_box(o, -W * 0.5f, 0.76f, 0, 0.04f, 0.04f, D, OR_TRIM);
    obj_box(o, W * 0.5f, 0.76f, 0, 0.04f, 0.04f, D, OR_TRIM);
}

static void draw_bed_parts(ObjCtx *o) {
    float W = 1.05f, D = 2.10f;
    obj_box(o, 0, 0.20f, 0, W, 0.26f, D, OR_BODY);
    for (int sx = -1; sx <= 1; sx += 2)
        for (int sz = -1; sz <= 1; sz += 2)
            obj_box(o, (float)sx * (W * 0.5f - 0.08f), 0.10f,
                    (float)sz * (D * 0.5f - 0.12f), 0.06f, 0.20f, 0.06f, OR_TRIM);
    obj_box(o, 0, 0.42f, 0.05f, W - 0.05f, 0.20f, D - 0.12f, OR_PAD);
    obj_box(o, 0, 0.535f, 0.35f, W - 0.10f, 0.05f, D - 0.90f, OR_ACCENT);
    obj_box(o, 0, 0.575f, -0.72f, 0.55f, 0.13f, 0.34f, OR_PAD);
    obj_box(o, 0, 0.72f, -D * 0.5f + 0.05f, W, 0.60f, 0.10f, OR_BODY);
    obj_box(o, 0, 0.55f, D * 0.5f - 0.035f, W, 0.35f, 0.08f, OR_BODY);
    obj_box(o, 0, 0.12f, 0.20f, W - 0.30f, 0.16f, 0.60f, OR_DARK);
    obj_box(o, -W * 0.5f + 0.02f, 0.42f, -0.10f, 0.04f, 0.04f, D - 0.30f, OR_TRIM);
    obj_box(o, W * 0.5f - 0.02f, 0.42f, -0.10f, 0.04f, 0.04f, D - 0.30f, OR_TRIM);
}

static void draw_locker_parts(ObjCtx *o) {
    float W = 0.80f, D = 0.55f, H = 1.95f;
    obj_box(o, 0, (H + 0.07f) * 0.5f, 0, W, H - 0.07f, D, OR_BODY);
    obj_box(o, 0, 0.04f, 0, W + 0.04f, 0.08f, D + 0.04f, OR_DARK);
    obj_box(o, 0, 0.99f, D * 0.5f + 0.025f,
            W - 0.06f, 1.84f, 0.04f, OR_ACCENT);
    obj_box(o, 0.24f, 1.00f, D * 0.5f + 0.05f, 0.05f, 0.18f, 0.05f, OR_TRIM);
    obj_box(o, 0, 1.70f, D * 0.5f + 0.045f, W - 0.20f, 0.05f, 0.02f, OR_DARK);
    for (int i = 0; i < 3; i++)
        obj_box(o, 0, 1.48f + 0.06f * (float)i, D * 0.5f + 0.045f,
                W - 0.24f, 0.025f, 0.02f, OR_DARK);
    obj_box(o, 0, H - 0.01f, 0, W + 0.02f, 0.04f, D + 0.02f, OR_TRIM);
}

static void draw_crate_parts(ObjCtx *o) {
    float W = 0.90f, D = 0.70f, H = 0.75f;
    obj_box(o, 0, H * 0.5f, 0, W, H, D, OR_BODY);
    for (int sx = -1; sx <= 1; sx += 2)
        for (int sz = -1; sz <= 1; sz += 2)
            obj_box(o, (float)sx * (W * 0.5f - 0.04f), H * 0.5f,
                    (float)sz * (D * 0.5f - 0.04f), 0.09f, H + 0.02f, 0.09f, OR_TRIM);
    obj_box(o, 0, 0.05f, D * 0.5f + 0.01f, W - 0.10f, 0.08f, 0.03f, OR_TRIM);
    obj_box(o, 0, H - 0.05f, D * 0.5f + 0.01f, W - 0.10f, 0.08f, 0.03f, OR_TRIM);
    obj_box(o, 0, H * 0.5f, D * 0.5f + 0.02f, W - 0.22f, 0.03f, 0.01f, OR_DARK);
    obj_box(o, 0, H * 0.5f, -D * 0.5f - 0.02f, W - 0.22f, 0.03f, 0.01f, OR_DARK);
    obj_box(o, -0.20f, 0.55f, D * 0.5f + 0.025f, 0.28f, 0.12f, 0.01f, OR_TRIM);
}

static void draw_medtable_parts(ObjCtx *o) {
    float W = 0.90f, D = 2.05f;
    obj_box(o, 0, 0.35f, 0, 0.55f, 0.66f, 1.35f, OR_BODY);
    obj_box(o, 0, 0.05f, 0, 0.75f, 0.10f, 1.50f, OR_DARK);
    obj_box(o, 0, 0.68f, 0, W, 0.10f, D, OR_BODY);
    obj_box(o, 0, 0.81f, 0.02f, W - 0.05f, 0.12f, D - 0.12f, OR_PAD);
    obj_box(o, 0, 0.90f, -0.70f, 0.60f, 0.07f, 0.34f, OR_PAD);
    obj_box(o, -0.48f, 0.88f, -0.10f, 0.05f, 0.05f, D - 0.40f, OR_TRIM);
    obj_box(o, 0.48f, 0.88f, -0.10f, 0.05f, 0.05f, D - 0.40f, OR_TRIM);
    obj_box(o, 0, 0.42f, 0.58f, 0.50f, 0.22f, 0.55f, OR_ACCENT);
    obj_box(o, 0.30f, 0.65f, 0.55f, 0.25f, 0.18f, 0.04f, OR_ACCENT);
    obj_cyl(o, 0.42f, 0.00f, -0.95f, 0.42f, 1.75f, -0.95f, 0.025f, OR_TRIM);
    obj_box(o, 0.42f, 1.75f, -0.95f, 0.22f, 0.04f, 0.04f, OR_TRIM);
}

static void draw_cabinet_parts(ObjCtx *o) {
    float W = 1.10f, D = 0.55f, H = 1.80f;
    obj_box(o, 0, (H + 0.07f) * 0.5f, 0, W, H - 0.07f, D, OR_BODY);
    obj_box(o, 0, 0.04f, 0, W + 0.04f, 0.08f, D + 0.04f, OR_DARK);
    obj_box(o, -W * 0.25f, 0.92f, D * 0.5f + 0.025f,
            W * 0.5f - 0.04f, 1.64f, 0.04f, OR_ACCENT);
    obj_box(o, W * 0.25f, 0.92f, D * 0.5f + 0.025f,
            W * 0.5f - 0.04f, 1.64f, 0.04f, OR_ACCENT);
    obj_box(o, -0.04f, 1.00f, D * 0.5f + 0.06f, 0.05f, 0.20f, 0.05f, OR_TRIM);
    obj_box(o, 0.04f, 1.00f, D * 0.5f + 0.06f, 0.05f, 0.20f, 0.05f, OR_TRIM);
    obj_box(o, 0, H - 0.12f, D * 0.5f + 0.040f, W - 0.20f, 0.10f, 0.02f, OR_DARK);
    obj_box(o, 0, H - 0.30f, D * 0.5f + 0.045f, W - 0.25f, 0.03f, 0.01f, OR_SCREEN);
    obj_box(o, 0, H - 0.01f, 0, W + 0.02f, 0.04f, D + 0.02f, OR_TRIM);
}

static void draw_machine_parts(ObjCtx *o) {
    float W = 1.40f, D = 0.90f, H = 1.40f;
    obj_box(o, 0, 0.08f, 0, W + 0.10f, 0.16f, D + 0.10f, OR_DARK);
    obj_box(o, 0, 0.78f, 0, W, H, D, OR_BODY);
    obj_box(o, 0, 1.55f, -0.03f, W - 0.10f, 0.30f, D - 0.10f, OR_TRIM);
    for (int i = 0; i < 4; i++)
        obj_box(o, 0, 0.45f + 0.12f * (float)i, D * 0.5f + 0.020f,
                W - 0.30f, 0.05f, 0.03f, OR_DARK);
    obj_box(o, 0.42f, 1.05f, D * 0.5f + 0.03f, 0.38f, 0.28f, 0.04f, OR_DARK);
    obj_box(o, 0.42f, 1.05f, D * 0.5f + 0.055f, 0.30f, 0.20f, 0.02f, OR_SCREEN);
    obj_box(o, -0.48f, 1.12f, D * 0.5f + 0.03f, 0.12f, 0.40f, 0.05f, OR_TRIM);
    obj_cyl(o, -0.45f, 1.62f, -0.30f, -0.45f, 2.10f, -0.30f, 0.06f, OR_TRIM);
    obj_cyl(o, 0.00f, 1.62f, -0.30f, 0.00f, 2.20f, -0.30f, 0.05f, OR_TRIM);
    obj_cyl(o, 0.45f, 1.62f, -0.30f, 0.45f, 2.05f, -0.30f, 0.06f, OR_TRIM);
    obj_cyl(o, -W * 0.5f - 0.12f, 0.35f, 0, -W * 0.5f - 0.12f, 1.35f, 0,
            0.16f, OR_ACCENT);
    obj_sphere(o, -W * 0.5f - 0.12f, 1.35f, 0, 0.16f, OR_ACCENT);
}

static Model gcs11_imported_console;
static int gcs11_imported_ready;
static BoundingBox gcs11_imported_bbox;
static float gcs11_imported_norm_scale = 1.0f;
static double gcs11_imported_load_ms;
static int gcs11_imported_vertices, gcs11_imported_triangles;
static int gcs11_imported_texture_bytes;
static long world_stat_imported_instances;
static int gcs11_imported_force;

static int world_has_imported_object(void) {
    for (int i = 0; i < world.nobj; i++)
        if (world.objects[i].type == 10) return 1;
    return 0;
}

static float world_imported_yaw_offset(void) {
    const char *e = getenv("GCS11_MODEL_YAW");
    if (e && *e) return (float)atof(e);
    return 0.0f;
}

static Color world_imported_tint(int finish) {
    static const Color tint[6] = {
        {210,215,225,255}, {190,200,215,255}, {205,220,220,255},
        {210,205,195,255}, {200,195,185,255}, {200,220,210,255}
    };
    if (finish < 0 || finish > 5) finish = 0;
    return tint[finish];
}

static const char *world_imported_path(void) {
    static char path[4096];
    snprintf(path, sizeof path,
             "%s/experiments/glon-gcs11-materials/assets/kenney-space-station/computer-system.glb",
             root_dir);
    return path;
}

static int world_imported_prepare(void) {
    if (gcs11_imported_ready) return 0;
    if (!gcs11_imported_force && !world_has_imported_object()) return 0;
    if (!IsWindowReady()) return -1;
    const char *path = world_imported_path();
    if (!FileExists(path)) {
        fprintf(stderr, "imported model: missing %s\n", path);
        return -1;
    }
    int64_t t0 = now_ns();
    gcs11_imported_console = LoadModel(path);
    gcs11_imported_load_ms = (double)(now_ns() - t0) / 1e6;
    if (gcs11_imported_console.meshCount < 1) {
        fprintf(stderr, "imported model: no meshes in %s\n", path);
        return -1;
    }
    gcs11_imported_bbox = GetModelBoundingBox(gcs11_imported_console);
    float w = gcs11_imported_bbox.max.x - gcs11_imported_bbox.min.x;
    if (w <= 0.0001f) return -1;
    gcs11_imported_norm_scale = 1.30f / w;
    gcs11_imported_vertices = gcs11_imported_triangles = 0;
    for (int i = 0; i < gcs11_imported_console.meshCount; i++) {
        gcs11_imported_vertices += gcs11_imported_console.meshes[i].vertexCount;
        gcs11_imported_triangles += gcs11_imported_console.meshes[i].triangleCount;
    }
    int seen[16] = {0};
    int seen_n = 0;
    gcs11_imported_texture_bytes = 0;
    for (int i = 0; i < gcs11_imported_console.materialCount; i++) {
        Texture2D t = gcs11_imported_console.materials[i].maps[MATERIAL_MAP_DIFFUSE].texture;
        if (t.id == 0) continue;
        int dup = 0;
        for (int j = 0; j < seen_n; j++) if (seen[j] == (int)t.id) dup = 1;
        if (!dup && seen_n < 16) {
            seen[seen_n++] = (int)t.id;
            gcs11_imported_texture_bytes += t.width * t.height * 4;
        }
    }
    gcs11_imported_ready = 1;
    printf("IMPORTED_MODEL path=%s load_ms=%.3f vertices=%d triangles=%d texture_bytes=%d bbox=[%.3f,%.3f,%.3f]-[%.3f,%.3f,%.3f] normalize_scale=%.3f\n",
           path, gcs11_imported_load_ms, gcs11_imported_vertices,
           gcs11_imported_triangles, gcs11_imported_texture_bytes,
           gcs11_imported_bbox.min.x, gcs11_imported_bbox.min.y,
           gcs11_imported_bbox.min.z, gcs11_imported_bbox.max.x,
           gcs11_imported_bbox.max.y, gcs11_imported_bbox.max.z,
           gcs11_imported_norm_scale);
    return 0;
}

static void world_imported_cleanup(void) {
    if (!gcs11_imported_ready) return;
    UnloadModel(gcs11_imported_console);
    memset(&gcs11_imported_console, 0, sizeof gcs11_imported_console);
    gcs11_imported_ready = 0;
    gcs11_imported_texture_bytes = 0;
}

static void world_imported_draw(const WorldObject *o, const WorldRoom *r) {
    if (!gcs11_imported_ready) {
        WorldLightSet ls;
        room_light_set(r, &ls);
        world_light_build_occluders(r, &ls);
        ObjCtx ctx;
        ctx.ls = &ls;
        ctx.ox = r->x + o->x;
        ctx.oy = o->y;
        ctx.oz = r->z + o->z;
        ctx.scale = o->scale;
        ctx.rot = o->rot;
        ctx.c = cosf((float)o->rot * DEG2RAD);
        ctx.s = sinf((float)o->rot * DEG2RAD);
        ctx.finish = o->material;
        ctx.power = (o->flags >> 1) & 1;
        ctx.type = 0;
        draw_console_parts(&ctx);
        return;
    }
    float s = o->scale * gcs11_imported_norm_scale;
    float lx = -(gcs11_imported_bbox.min.x + gcs11_imported_bbox.max.x) * 0.5f * s;
    float lz = -(gcs11_imported_bbox.min.z + gcs11_imported_bbox.max.z) * 0.5f * s;
    float ly = -gcs11_imported_bbox.min.y * s;
    float rad = (float)o->rot * DEG2RAD;
    float c = cosf(rad), sn = sinf(rad);
    float wx = r->x + o->x + lx * c + lz * sn;
    float wz = r->z + o->z - lx * sn + lz * c;
    float wy = o->y + ly;
    DrawModelEx(gcs11_imported_console, (Vector3){wx, wy, wz},
                (Vector3){0, 1, 0}, (float)o->rot + world_imported_yaw_offset(),
                (Vector3){s, s, s}, world_imported_tint(o->material));
    world_stat_object_parts++;
    world_stat_imported_instances++;
    world_stat_triangles += gcs11_imported_triangles;
}

static void draw_structural_beam_parts(ObjCtx *o) {
    float W = 2.40f, D = 0.22f, H = 0.24f;
    obj_box(o, 0, 0.20f, 0, W, 0.05f, D, OR_BODY);
    obj_box(o, 0, 0.04f, 0, W, 0.05f, D, OR_BODY);
    obj_box(o, 0, 0.12f, 0, W - 0.10f, 0.14f, 0.21f, OR_TRIM);
    obj_box(o, -W * 0.5f - 0.03f, 0.12f, 0, 0.08f, H + 0.02f, D + 0.04f, OR_TRIM);
    obj_box(o, W * 0.5f + 0.03f, 0.12f, 0, 0.08f, H + 0.02f, D + 0.04f, OR_TRIM);
    for (int i = -1; i <= 1; i++)
        obj_box(o, (float)i * 0.80f, 0.12f, D * 0.5f + 0.02f,
                0.08f, 0.08f, 0.02f, OR_DARK);
}

static void draw_structural_rib_parts(ObjCtx *o) {
    float W = 0.22f, D = 0.24f, H = 2.80f;
    obj_box(o, 0, 1.40f, 0, 0.08f, 2.70f, 0.21f, OR_TRIM);
    obj_box(o, 0, 1.41f, D * 0.5f - 0.025f, W, 2.78f, 0.05f, OR_BODY);
    obj_box(o, 0, 1.41f, -D * 0.5f + 0.025f, W, 2.78f, 0.05f, OR_BODY);
    obj_box(o, 0, 0.05f, 0, W + 0.04f, 0.10f, D + 0.04f, OR_TRIM);
    obj_box(o, 0, H - 0.03f, 0, W + 0.04f, 0.10f, D + 0.04f, OR_TRIM);
    for (int i = 0; i < 4; i++)
        obj_box(o, 0, 0.50f + 0.60f * (float)i, D * 0.5f + 0.02f,
                0.06f, 0.08f, 0.02f, OR_DARK);
}

static void draw_pipe_run_parts(ObjCtx *o) {
    obj_cyl(o, -0.90f, 0.12f, 0, 0.90f, 0.12f, 0, 0.060f, OR_TRIM);
    obj_cyl(o, -0.90f, 0.26f, 0, 0.90f, 0.26f, 0, 0.050f, OR_ACCENT);
    obj_cyl(o, -0.90f, 0.40f, 0, 0.90f, 0.40f, 0, 0.070f, OR_TRIM);
    for (int i = -1; i <= 1; i++) {
        float x = (float)i * 0.70f;
        obj_box(o, x, 0.25f, -0.10f, 0.08f, 0.50f, 0.12f, OR_TRIM);
        obj_box(o, x, 0.40f, 0, 0.08f, 0.10f, 0.14f, OR_TRIM);
    }
    obj_cyl(o, -1.00f, 0.40f, 0, -0.94f, 0.40f, 0, 0.100f, OR_ACCENT);
    obj_cyl(o, 0.94f, 0.40f, 0, 1.00f, 0.40f, 0, 0.100f, OR_ACCENT);
    obj_sphere(o, 0.75f, 0.40f, 0, 0.100f, OR_HAZARD);
    obj_box(o, 0, 0.25f, 0.02f, 0.70f, 0.07f, 0.02f, OR_HAZARD);
}

static void draw_vent_duct_parts(ObjCtx *o) {
    float L = 2.00f, D = 0.40f;
    obj_box(o, 0, 0.20f, 0, L, 0.36f, 0.36f, OR_BODY);
    obj_box(o, -0.99f, 0.20f, 0, 0.06f, 0.44f, 0.44f, OR_TRIM);
    obj_box(o, 0.99f, 0.20f, 0, 0.06f, 0.44f, 0.44f, OR_TRIM);
    for (int i = -1; i <= 1; i++)
        obj_box(o, (float)i * 0.60f, 0.40f, 0, 0.06f, 0.10f, 0.30f, OR_TRIM);
    obj_box(o, 0, 0.015f, 0, 1.20f, 0.020f, 0.30f, OR_DARK);
    for (int i = 0; i < 5; i++)
        obj_box(o, 0, 0.028f, -0.12f + 0.06f * (float)i,
                1.10f, 0.010f, 0.03f, OR_TRIM);
    (void)D;
}

static void draw_industrial_light_parts(ObjCtx *o) {
    float L = 1.20f;
    obj_box(o, 0, 0.06f, 0, L, 0.08f, 0.28f, OR_DARK);
    obj_box(o, 0, 0.020f, 0, L - 0.12f, 0.030f, 0.20f, OR_LIGHT);
    obj_box(o, 0, 0.012f, 0, L - 0.24f, 0.008f, 0.14f, OR_LIGHT);
    obj_box(o, -0.61f, 0.06f, 0, 0.06f, 0.10f, 0.28f, OR_TRIM);
    obj_box(o, 0.61f, 0.06f, 0, 0.06f, 0.10f, 0.28f, OR_TRIM);
    obj_cyl(o, -0.30f, 0.10f, 0, -0.30f, 0.18f, 0, 0.03f, OR_DARK);
    obj_cyl(o, 0.30f, 0.10f, 0, 0.30f, 0.18f, 0, 0.03f, OR_DARK);
}

static void draw_storage_rack_parts(ObjCtx *o) {
    float W = 1.60f, D = 0.60f, H = 2.00f;
    for (int sx = -1; sx <= 1; sx += 2)
        for (int sz = -1; sz <= 1; sz += 2)
            obj_box(o, (float)sx * (W * 0.5f - 0.03f),
                    (H + 0.06f) * 0.5f, (float)sz * (D * 0.5f - 0.03f),
                    0.06f, H - 0.06f, 0.06f, OR_TRIM);
    for (int i = 0; i < 3; i++)
        obj_box(o, 0, 0.40f + 0.60f * (float)i, 0,
                W - 0.14f, 0.04f, D - 0.14f, OR_BODY);
    for (int sx = -1; sx <= 1; sx += 2)
        for (int sz = -1; sz <= 1; sz += 2)
            obj_box(o, (float)sx * (W * 0.5f - 0.08f), 0.04f,
                    (float)sz * (D * 0.5f - 0.08f), 0.12f, 0.08f, 0.12f, OR_DARK);
    obj_box(o, 0, 0.90f, -D * 0.5f + 0.08f, 0.05f, 1.60f, 0.03f, OR_ACCENT);
    obj_box(o, 0, 0.70f, -D * 0.5f + 0.08f, W - 0.20f, 0.04f, 0.03f, OR_ACCENT);
    obj_box(o, 0, 1.30f, D * 0.5f - 0.02f, 0.40f, 0.12f, 0.02f, OR_HAZARD);
}

static void draw_hazard_marker_parts(ObjCtx *o) {
    obj_box(o, 0, 0.010f, 0, 1.20f, 0.020f, 0.40f, OR_DARK);
    for (int i = 0; i < 4; i++)
        obj_box(o, -0.45f + 0.30f * (float)i, 0.022f, 0,
                0.16f, 0.006f, 0.34f, OR_HAZARD);
}

static void draw_floor_grate_parts(ObjCtx *o) {
    float W = 1.20f, D = 0.80f;
    obj_box(o, 0, 0.005f, 0, W, 0.010f, D, OR_DARK);
    for (int i = 0; i < 8; i++)
        obj_box(o, 0, 0.030f, -D * 0.5f + 0.08f + 0.09f * (float)i,
                W - 0.08f, 0.012f, 0.05f, OR_ACCENT);
    obj_box(o, -W * 0.5f + 0.03f, 0.020f, 0, 0.04f, 0.030f, D - 0.04f, OR_TRIM);
    obj_box(o, W * 0.5f - 0.03f, 0.020f, 0, 0.04f, 0.030f, D - 0.04f, OR_TRIM);
}

static void world_light_build_occluders(const WorldRoom *r, WorldLightSet *ls) {
    ls->occluder_count = 0;
    if (!ls->industry) return;
    for (int i = 0; i < world.nobj; i++) {
        const WorldObject *o = &world.objects[i];
        if (o->room != r->id || (o->flags & 1)) continue;
        int t = o->type;
        if (!(t == 0 || t == 3 || t == 5 || t == 6 || t == 8 || t == 9 || t == 16))
            continue;
        const ObjectDef *d = &gcs11_object_defs[t];
        float w = d->w * o->scale;
        float dd = d->d * o->scale;
        float h = d->h * o->scale;
        if (o->rot == 90 || o->rot == 270) {
            float tmp = w; w = dd; dd = tmp;
        }
        if (ls->occluder_count >= GCS11_MAX_OCCLUDERS) break;
        float cx = r->x + o->x;
        float cz = r->z + o->z;
        WorldLightOccluder *q = &ls->occ[ls->occluder_count++];
        q->x0 = cx - w * 0.5f;
        q->x1 = cx + w * 0.5f;
        q->y0 = o->y;
        q->y1 = o->y + h;
        q->z0 = cz - dd * 0.5f;
        q->z1 = cz + dd * 0.5f;
    }
}

static void draw_object_parts(ObjCtx *o) {
    switch (o->type) {
    case 0: if (o->simple) draw_simple_console_parts(o); else draw_console_parts(o); break;
    case 1: draw_screen_parts(o); break;
    case 2: draw_chair_parts(o); break;
    case 3: draw_desk_parts(o); break;
    case 4: draw_bed_parts(o); break;
    case 5: draw_locker_parts(o); break;
    case 6: draw_crate_parts(o); break;
    case 7: draw_medtable_parts(o); break;
    case 8: if (o->simple) draw_simple_cabinet_parts(o); else draw_cabinet_parts(o); break;
    case 9: if (o->simple) draw_simple_machine_parts(o); else draw_machine_parts(o); break;
    case 11: draw_structural_beam_parts(o); break;
    case 12: draw_structural_rib_parts(o); break;
    case 13: draw_pipe_run_parts(o); break;
    case 14: draw_vent_duct_parts(o); break;
    case 15: draw_industrial_light_parts(o); break;
    case 16: draw_storage_rack_parts(o); break;
    case 17: draw_hazard_marker_parts(o); break;
    case 18: draw_floor_grate_parts(o); break;
    default: break;
    }
}

static void object_audit_all(void) {
    WorldLightSet ls;
    memset(&ls, 0, sizeof ls);
    ls.n = 1;
    ls.p[0] = (Vector3){0.0f, 3.0f, 0.0f};
    obj_audit_total_coplanar = 0;
    int audited = 0;
    for (int type = 0; type <= 18; type++) {
        if (type == 10) continue;
        obj_audit_count = 0;
        obj_audit_enabled = 1;
        obj_audit_dry = 1;
        ObjCtx ctx = {&ls, 0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 0.0f,
                      0, 0, 1, type};
        draw_object_parts(&ctx);
        obj_audit_enabled = 0;
        obj_audit_dry = 0;
        object_audit_report(type);
        audited++;
    }
    printf("AUDIT_METHOD box_faces_only=1 curved_primitive_aabb_contacts_ignored=1\n");
    printf("AUDIT_SUMMARY procedural_types=%d coplanar_total=%d\n",
           audited, obj_audit_total_coplanar);
}

static void draw_world_objects_filter(int industrial) {
    for (int i = 0; i < world.nobj; i++) {
        WorldObject *obj = &world.objects[i];
        if (obj->room < 0 || obj->room >= world.nrooms) continue;
        WorldRoom *r = &world.rooms[obj->room];
        if ((r->palette == 3) != industrial) continue;
        world_set_palette(r->palette);
        WorldLightSet ls;
        room_light_set(r, &ls);
        ObjCtx ctx;
        ctx.ls = &ls;
        ctx.ox = r->x + obj->x;
        ctx.oy = obj->y;
        ctx.oz = r->z + obj->z;
        ctx.scale = obj->scale;
        ctx.rot = obj->rot;
        ctx.c = cosf((float)obj->rot * DEG2RAD);
        ctx.s = sinf((float)obj->rot * DEG2RAD);
        ctx.finish = obj->material;
        ctx.power = (obj->flags >> 1) & 1;
        ctx.simple = (obj->flags >> 2) & 1;
        ctx.type = obj->type;
        world_stat_objects++;
        if (obj->type == 10) {
            world_set_palette(r->palette);
            world_imported_draw(obj, r);
        } else {
            draw_object_parts(&ctx);
        }
    }
}

static int world_object_collision(float x, float z) {
    if (!world_mode) return 0;
    for (int i = 0; i < world.nobj; i++) {
        WorldObject *o = &world.objects[i];
        if (o->flags & 1) continue;
        if (o->type < 0 || o->type > 18) continue;
        if (o->room < 0 || o->room >= world.nrooms) continue;
        const ObjectDef *d = &gcs11_object_defs[o->type];
        WorldRoom *r = &world.rooms[o->room];
        float cx = r->x + o->x;
        float cz = r->z + o->z;
        float hx = d->cx * o->scale;
        float hz = d->cz * o->scale;
        if (o->rot == 90 || o->rot == 270) {
            float t = hx; hx = hz; hz = t;
        }
        if (fabsf(x - cx) < hx + PLAYER_RADIUS &&
            fabsf(z - cz) < hz + PLAYER_RADIUS) return 1;
    }
    return 0;
}

static int gcs11_unique_object_types(void) {
    int mask = 0;
    for (int i = 0; i < world.nobj; i++) {
        int t = world.objects[i].type;
        if (t >= 0 && t < 32) mask |= 1 << t;
    }
    int n = 0;
    while (mask) { n += mask & 1; mask >>= 1; }
    return n;
}

static void draw_world_space(void) {
    /* Draw clean rooms/objects first, reset model-render state left by the
       imported comparison console, then render the industrial palette. */
    for (int i = 0; i < world.nrooms; i++)
        if (world.rooms[i].palette != 3) draw_room_surfaces(i);
    for (int i = 0; i < world.nconn; i++) draw_corridor_surfaces(i);
    draw_world_objects_filter(0);
    rlDisableShader();
    rlSetTexture(0);
    rlColor4ub(255, 255, 255, 255);
    for (int i = 0; i < world.nrooms; i++)
        if (world.rooms[i].palette == 3) draw_room_surfaces(i);
    draw_world_objects_filter(1);
}

static void draw_switch(int i) {
    if (!switch_visible[i]) return;
    float x = switch_pos_x[i], y = switch_pos_y[i], z = switch_pos_z[i];
    int side = (switch_rot[i] / 90) % 2;
    float pw = side ? 0.95f : 0.95f, ph = 1.10f;
    Color plate = {135, 145, 148, 255};
    Color lever = switch_state[i] ? (Color){245, 205, 90, 255} : (Color){90, 95, 96, 255};
    draw_box_s(x, y, z, pw, ph, 0.22f, (Color){28,34,38,255}, 5);
    draw_box_s(x, y, z + 0.12f, 0.78f, 0.92f, 0.12f, plate, 5);
    draw_box_s(x, y, z + 0.22f, 0.48f, 0.62f, 0.10f, (Color){42,50,54,255}, 5);
    draw_box_s(x, switch_state[i] ? y + 0.12f : y - 0.10f, z + 0.30f, 0.18f, 0.30f, 0.12f, lever, 5);
    draw_box_s(x, y + 0.58f, z + 0.18f, 0.70f, 0.16f, 0.10f, (Color){20,24,28,255}, 5);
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

#define GCS11_PROJECTION_NEAR 0.05f
#define GCS11_PROJECTION_FAR 300.0f

static void begin_precise_mode3d(Camera3D camera) {
    BeginMode3D(camera);
    float aspect = (float)GetScreenWidth() / (float)GetScreenHeight();
    if (aspect <= 0.0f) aspect = 16.0f / 9.0f;
    rlSetMatrixProjection(MatrixPerspective(camera.fovy * DEG2RAD, aspect,
                                            GCS11_PROJECTION_NEAR,
                                            GCS11_PROJECTION_FAR));
}

static void draw_scene(Camera3D camera) {
    begin_precise_mode3d(camera);
    if (world_mode) draw_world_space();
    else if (multi_mode) draw_multi_space(); else draw_room();
    for (int i = 0; i < bed_count; i++) draw_bed(i);
    for (int i = 0; i < door_count; i++) draw_door(i);
    for (int i = 0; i < switch_count; i++) draw_switch(i);
    for (int i = 0; i < light_count; i++) draw_light(i);
    if (gva_mode) gva_draw_world(camera);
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

static void gva_apply_look(float *yaw, float *pitch, float dt,
                           int turn_left, int turn_right, int look_up, int look_down,
                           float mouse_dx, float mouse_dy, int mouse_active) {
    float turn = (turn_right ? 1.0f : 0.0f) - (turn_left ? 1.0f : 0.0f);
    float look = (look_up ? 1.0f : 0.0f) - (look_down ? 1.0f : 0.0f);
    *yaw += turn * gk_turn_speed_deg_s * dt;
    *pitch += look * gk_look_speed_deg_s * dt;
    if (mouse_active) {
        if (fabsf(mouse_dx) < 0.75f) mouse_dx = 0.0f;
        if (fabsf(mouse_dy) < 0.75f) mouse_dy = 0.0f;
        if (mouse_dx > 35.0f) mouse_dx = 35.0f;
        if (mouse_dx < -35.0f) mouse_dx = -35.0f;
        if (mouse_dy > 35.0f) mouse_dy = 35.0f;
        if (mouse_dy < -35.0f) mouse_dy = -35.0f;
        *yaw += mouse_dx * 0.12f;
        *pitch -= mouse_dy * 0.12f;
    }
    if (*pitch > 75.0f) *pitch = 75.0f;
    if (*pitch < -75.0f) *pitch = -75.0f;
}

static void gva_move_vector(float yaw_deg, int forward, int backward,
                            int left, int right, float *dx, float *dz) {
    float yaw = yaw_deg * DEG2RAD;
    float fx = sinf(yaw), fz = -cosf(yaw);
    float rx = cosf(yaw), rz = sinf(yaw);
    float x = 0.0f, z = 0.0f;
    if (forward) { x += fx; z += fz; }
    if (backward) { x -= fx; z -= fz; }
    if (right) { x += rx; z += rz; }
    if (left) { x -= rx; z -= rz; }
    float len = sqrtf(x * x + z * z);
    if (len > 0.001f) { x /= len; z /= len; }
    *dx = x; *dz = z;
}

static void update_camera_input(float dt) {
    int turn_left = gk_action_down(GK_ACT_TURN_LEFT);
    int turn_right = gk_action_down(GK_ACT_TURN_RIGHT);
    int look_up = gk_action_down(GK_ACT_LOOK_UP);
    int look_down = gk_action_down(GK_ACT_LOOK_DOWN);
    int keyboard_look = turn_left || turn_right || look_up || look_down;
    Vector2 md = GetMouseDelta();
    gva_apply_look(&player.yaw, &player.pitch, dt, turn_left, turn_right,
                   look_up, look_down, md.x, md.y, !keyboard_look);
    float dx, dz;
    gva_move_vector(player.yaw, gk_action_down(GK_ACT_FORWARD),
                    gk_action_down(GK_ACT_BACK), gk_action_down(GK_ACT_LEFT),
                    gk_action_down(GK_ACT_RIGHT), &dx, &dz);
    if (fabsf(dx) > 0.001f || fabsf(dz) > 0.001f) {
        float speed = 3.6f * dt;
        try_move(dx * speed, dz * speed);
    }
}

static int tick_current(void) {
    return run_block(door_count == 1 ? tick_block1 : tick_block7, "component tick");
}

static int graph_dump(const char *path, const char *dir) {
    SceneConfig cfg;
    if (multi_is_scene(path)) {
        MultiScene m;
        if (multi_parse(path, &m) != 0) return 1;
        cfg = m.base;
    } else if (scene_parse(path, &cfg) != 0) return 1;
    if (material_prepare(&cfg) != 0) return 1;
    for (int i = 0; i < graph_cache_n; i++) {
        char out[4096];
        snprintf(out, sizeof out, "%s/graph-%d.png", dir, graph_cache[i].def.id);
        ExportImage(graph_cache[i].image, out);
        printf("GRAPH id=%d hash=%08x file=%s\n",
               graph_cache[i].def.id, graph_cache[i].hash, out);
    }
    material_cleanup();
    return 0;
}

static int oktg_dump(const char *path, const char *dir) {
    SceneConfig cfg;
    if (multi_is_scene(path)) {
        MultiScene m;
        if (multi_parse(path, &m) != 0) return 1;
        cfg = m.base;
    } else if (scene_parse(path, &cfg) != 0) return 1;
    if (material_prepare(&cfg) != 0) return 1;
    for (int i = 0; i < oktg_cache_n; i++) {
        char out[4096];
        snprintf(out, sizeof out, "%s/oktg-%s.png", dir, oktg_cache[i].def.name);
        ExportImage(oktg_cache[i].image, out);
        printf("OKTG graph=%s hash=%08x bytes=%d peak=%d scratch=%d file=%s\n",
               oktg_cache[i].def.name, oktg_cache[i].hash,
               oktg_cache[i].cpu_bytes, oktg_cache[i].peak_bytes,
               oktg_cache[i].scratch_bytes, out);
    }
    printf("OKTG_DUMP backend=%s version=%s graphs=%d hits=%d misses=%d peak=%d scratch=%d prepare_ms=%.3f generation_ms=%.3f\n",
           oktg_backend_id(), oktg_backend_version(), oktg_cache_n,
           oktg_hits, oktg_misses, oktg_peak_bytes, oktg_scratch_bytes,
           last_oktg_prepare_ms, last_oktg_gen_ms);
    material_cleanup();
    return 0;
}

static int oktg_pixel_test(void) {
    static const unsigned char colours[3][4] = {
        {0, 0, 0, 255}, {128, 128, 128, 255}, {255, 255, 255, 255}
    };
    unsigned char rgb[OKTG_TEX_SIZE * OKTG_TEX_SIZE * 4];
    for (int c = 0; c < 3; c++) {
        OktgGraph g;
        memset(&g, 0, sizeof g);
        snprintf(g.name, sizeof g.name, "pixel-%d", c);
        g.size = OKTG_TEX_SIZE; g.nnode = 1; g.output = 0;
        g.node[0].id = 0; g.node[0].op = OKTG_FLAT;
        g.node[0].input = g.node[0].a = g.node[0].b = -1;
        g.node[0].colour[0] = colours[c][0];
        g.node[0].colour[1] = colours[c][1];
        g.node[0].colour[2] = colours[c][2];
        g.node[0].colour[3] = colours[c][3];
        char err[128] = "";
        uint32_t hash = 0;
        if (oktg_generate(&g, rgb, &hash, err, sizeof err, NULL, NULL) != 0) {
            printf("OKTG pixel %d FAILED: %s\n", c, err); return 1;
        }
        for (int i = 0; i < OKTG_TEX_SIZE * OKTG_TEX_SIZE; i++) {
            if (rgb[i*4] != colours[c][0] || rgb[i*4+1] != colours[c][1] ||
                rgb[i*4+2] != colours[c][2] || rgb[i*4+3] != colours[c][3]) {
                printf("OKTG pixel %d FAILED at %d: %u,%u,%u,%u\n", c, i,
                       rgb[i*4], rgb[i*4+1], rgb[i*4+2], rgb[i*4+3]);
                return 1;
            }
        }
        printf("OKTG pixel %d value=%u,%u,%u,%u hash=%08x PASS\n",
               c, rgb[0], rgb[1], rgb[2], rgb[3], hash);
    }
    printf("OKTG pixel conversion PASSED\n");
    return 0;
}

static int oktg_test(const char *path) {
    SceneConfig cfg;
    if (multi_is_scene(path)) {
        MultiScene m;
        if (multi_parse(path, &m) != 0) { printf("OKTG %s FAILED parse\n", path); return 1; }
        cfg = m.base;
    } else if (scene_parse(path, &cfg) != 0) {
        printf("OKTG %s FAILED parse\n", path); return 1;
    }
    if (material_prepare(&cfg) != 0) { printf("OKTG %s FAILED prepare\n", path); return 1; }
    printf("OKTG backend=%s version=%s scene=%s graphs=%d cache=%d hits=%d misses=%d\n",
           oktg_backend_id(), oktg_backend_version(), cfg.id, cfg.noktg,
           oktg_cache_n, oktg_hits, oktg_misses);
    uint32_t h0 = 0;
    for (int i = 0; i < oktg_cache_n; i++) {
        printf("OKTG graph=%s hash=%08x bytes=%d peak=%d scratch=%d\n",
               oktg_cache[i].def.name, oktg_cache[i].hash,
               oktg_cache[i].cpu_bytes, oktg_cache[i].peak_bytes,
               oktg_cache[i].scratch_bytes);
        if (i == 0) h0 = oktg_cache[i].hash;
    }
    printf("OKTG memory final_cpu=%zu peak=%d scratch=%d prepare_ms=%.3f generation_ms=%.3f\n",
           oktg_retained_bytes(), oktg_peak_bytes, oktg_scratch_bytes,
           last_oktg_prepare_ms, last_oktg_gen_ms);
    material_cleanup();
    if (material_prepare(&cfg) != 0) return 1;
    uint32_t h1 = oktg_cache_n ? oktg_cache[0].hash : 0;
    printf("OKTG repeated=%s hits=%d misses=%d\n",
           h0 && h0 == h1 ? "identical" : "DIFFERENT", oktg_hits, oktg_misses);
    int ok = h0 != 0 && h0 == h1 && cfg.noktg > 0;
    material_cleanup();
    printf("OKTG %s\n", ok ? "PASSED" : "FAILED");
    return ok ? 0 : 1;
}

static int material_test(const char *path) {
    SceneConfig cfg;
    int is_multi = multi_is_scene(path);
    if (is_multi) {
        MultiScene m;
        if (multi_parse(path, &m) != 0) { printf("MATERIAL %s FAILED parse\n", path); return 1; }
        cfg = m.base;
    } else if (scene_parse(path, &cfg) != 0) {
        printf("MATERIAL %s FAILED parse\n", path); return 1;
    }
    if (material_prepare(&cfg) != 0) { printf("MATERIAL %s FAILED prepare\n", path); return 1; }
    printf("MATERIAL %s materials=%d cache=%d hits=%d misses=%d\n",
           path, cfg.nmaterial, mat_cache_n, mat_hits, mat_misses);
    int cpu = 0;
    for (int i = 0; i < mat_cache_n; i++) {
        printf("MATERIAL id=%d type=%d hash=%08x bytes=%d\n",
               mat_cache[i].def.id, mat_cache[i].def.type,
               mat_cache[i].hash, mat_cache[i].cpu_bytes);
        cpu += mat_cache[i].cpu_bytes;
    }
    for (int gi = 0; gi < graph_cache_n; gi++)
        cpu += graph_cache[gi].cpu_bytes;
    int image_cpu = 0;
    for (int ii = 0; ii < image_cache_n; ii++)
        image_cpu += image_cache[ii].cpu_bytes;
    cpu += image_cpu;
    for (int ii = 0; ii < image_cache_n; ii++) {
        int amin = 255, amax = 0;
        const unsigned char *pix = (const unsigned char *)image_cache[ii].image.data;
        if (pix && image_cache[ii].image.format == PIXELFORMAT_UNCOMPRESSED_R8G8B8A8) {
            for (int k = 3; k < image_cache[ii].image.width * image_cache[ii].image.height * 4; k += 4) {
                if (pix[k] < amin) amin = pix[k];
                if (pix[k] > amax) amax = pix[k];
            }
        }
        printf("MATERIAL image path=%s dimensions=%dx%d format=%d bytes=%d alpha_min=%d alpha_max=%d\n",
               image_cache[ii].path, image_cache[ii].image.width,
               image_cache[ii].image.height, image_cache[ii].image.format,
               image_cache[ii].cpu_bytes, amin, amax);
    }
    printf("MATERIAL images=%d image_cpu_bytes=%d\n", image_cache_n, image_cpu);
    int emissive = 0, emissive_missing = 0;
    for (int i = 0; i < MAX_MATERIALS; i++) {
        if (mat_emissive[i] > 0.0f) {
            emissive++;
            int has_provider = mat_oktg_slot[i] >= 0 || mat_image_slot[i] >= 0 ||
                               mat_graph_slot[i] >= 0 || mat_slot[i] >= 0;
            if (!has_provider) emissive_missing++;
        }
    }
    printf("MATERIAL emissive=%d missing_textures=%d\n", emissive, emissive_missing);
    for (int i = 0; i < cfg.nmaterial; i++) {
        const MaterialDef *d = &cfg.material[i];
        if (d->repeat_x > 0 || d->repeat_y > 0 || d->emissive > 0 ||
            d->uv_offset_x > 0 || d->uv_offset_y > 0)
            printf("MATERIAL UV id=%d rx=%.3f ry=%.3f ox=%.3f oy=%.3f emissive=%.3f tint=%d,%d,%d\n",
                   d->id, d->repeat_x > 0 ? d->repeat_x : d->repeat,
                   d->repeat_y > 0 ? d->repeat_y : d->repeat,
                   d->uv_offset_x, d->uv_offset_y, d->emissive,
                   d->tint[0], d->tint[1], d->tint[2]);
    }
    printf("MATERIAL cpu_bytes=%d gpu_estimate=%d prepare_ms=%.3f generation_ms=%.3f\n",
           cpu, cpu, last_material_prepare_ms, last_material_gen_ms);
    for (int gi = 0; gi < graph_cache_n; gi++)
        printf("MATERIAL graph id=%d hash=%08x bytes=%d\n",
               graph_cache[gi].def.id, graph_cache[gi].hash, graph_cache[gi].cpu_bytes);
    printf("MATERIAL graph_cache=%d graph_hits=%d graph_misses=%d graph_prepare_ms=%.3f graph_generation_ms=%.3f\n",
           graph_cache_n, graph_hits, graph_misses, last_graph_prepare_ms, last_graph_gen_ms);
    uint32_t h0 = graph_cache_n ? graph_cache[0].hash : (mat_cache_n ? mat_cache[0].hash : 0);
    material_cleanup();
    if (material_prepare(&cfg) != 0) return 1;
    uint32_t h1 = graph_cache_n ? graph_cache[0].hash : (mat_cache_n ? mat_cache[0].hash : 0);
    printf("MATERIAL repeated_hash=%s hits=%d misses=%d graph_hits=%d graph_misses=%d\n",
           h0 == h1 ? "identical" : "DIFFERENT", mat_hits, mat_misses,
           graph_hits, graph_misses);
    int ok = h0 == h1 && cfg.nmaterial > 0;
    material_cleanup();
    printf("MATERIAL %s\n", ok ? "PASSED" : "FAILED");
    return ok ? 0 : 1;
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

static int multi_test(const char *path) {
    MultiScene m;
    if (multi_parse(path, &m) != 0) { printf("MULTI %s FAILED: parse\n", path); return 1; }
    multi_cfg = m;
    load_multi_session(&m);
    if (glon_reset() != 0) return 2;
    int fails = 0;
    printf("MULTI %s rooms=%d connections=%d doors=%d switches=%d lights=%d\n",
           m.id, m.nrooms, m.nconn, m.base.door_count, m.base.switch_count, m.base.light_count);
    if (m.nrooms < 2 || m.nconn < 1) { printf("FAIL room graph\n"); fails++; }
    else printf("PASS room graph loaded\n");
    int room_ok = m.nrooms >= 2;
    for (int i = 0; i < m.nrooms; i++)
        if (m.room[i].w <= 1 || m.room[i].d <= 1 || m.room[i].h <= 1) room_ok = 0;
    if (!room_ok) { printf("FAIL room dimensions/positions\n"); fails++; }
    else printf("PASS room dimensions and positions from data\n");

    /* Closed door blocks the doorway; open permits through without changing Glon. */
    MultiConn *c = &m.conn[0];
    float side = c->axis == 0 ? (c->lo + c->hi) * 0.5f : 0;
    if (c->axis == 0) {
        if (multi_door_leaf_collision(c->x, c->z + 0.2f)) { printf("PASS closed door collision\n"); }
        else { printf("FAIL closed door collision\n"); fails++; }
        player.pos = (Vector3){c->x, 1.7f, c->z - 1.2f};
        for (int i = 0; i < 20; i++) try_move(0, 0.08f);
        if (player.pos.z > c->z) { printf("FAIL closed door passage\n"); fails++; }
        else printf("PASS closed door blocks movement\n");
        player.pos = (Vector3){c->x, 1.7f, c->z - 1.5f};
        for (int i = 0; i < 40; i++) if (glon_update() != 0) return 2;
        player.pos = (Vector3){c->x, 1.7f, c->z - 1.2f};
        for (int i = 0; i < 70; i++) {
            try_move(0, 0.08f);
            if (glon_update() != 0) return 2;
        }
        if (player.pos.z <= m.room[1].z - m.room[1].d*0.5f + 0.2f) {
            printf("FAIL open door passage z=%.2f\n", player.pos.z); fails++;
        } else printf("PASS open door permits movement between rooms\n");
    }
    (void)side;

    /* Every connection door independently closes/opens and blocks/permits. */
    for (int k = 0; k < m.nconn; k++) {
        MultiConn *cc = &m.conn[k];
        if (glon_reset() != 0) return 2;
        if (cc->axis == 0) {
            if (!multi_door_leaf_collision(cc->x, cc->z + 0.2f)) {
                printf("FAIL conn %d closed collision\n", k); fails++;
            }
            player.pos = (Vector3){cc->x, 1.7f, cc->z - 1.5f};
        } else {
            if (!multi_door_leaf_collision(cc->x + 0.2f, cc->z)) {
                printf("FAIL conn %d closed collision\n", k); fails++;
            }
            player.pos = (Vector3){cc->x - 1.5f, 1.7f, cc->z};
        }
        for (int i = 0; i < 40; i++) if (glon_update() != 0) return 2;
        if (door_open[cc->door] != OPEN_MAX) {
            printf("FAIL conn %d door did not open\n", k); fails++;
        } else printf("PASS conn %d door opens independently\n", k);
    }
    if (glon_reset() != 0) return 2;

    /* Switches in both rooms operate their own lights, independent of player room. */
    if (glon_reset() != 0) return 2;
    for (int i = 0; i < m.base.switch_count; i++) {
        if (!switch_visible[i]) continue;
        player.pos = (Vector3){switch_pos_x[i], 1.7f, switch_pos_z[i] + 1.5f};
        if (use_switch() != 0 || tick_current() != 0 || get_door_status() != 0) return 2;
        if (switch_state[i] != 1 || light_state[i] != 1) {
            printf("FAIL switch %d/light %d\n", i, i); fails++;
        } else printf("PASS switch %d controls linked light %d\n", i, i);
    }
    int door_before = door_open[0];
    if (dispatch_event("use-s0") != 0 || tick_current() != 0 || get_door_status() != 0) return 2;
    if (door_open[0] != door_before) { printf("FAIL switch changed door\n"); fails++; }
    else printf("PASS switch and door independence\n");

    /* Save/reload the multi-room graph into a fresh session. */
    char savepath[256];
    snprintf(savepath, sizeof savepath, "/tmp/gcs3-%s-saved.gcs", m.id);
    if (multi_save(savepath, &m) != 0 || reload_from_multi(savepath) != 0) {
        printf("FAIL multi save/reload\n"); fails++;
    } else {
        if (glon_reset() != 0) return 2;
        if (switch_state[0] != 0 || light_state[0] != 0 || door_open[0] != 0) {
            printf("FAIL multi reload initial state\n"); fails++;
        } else printf("PASS multi save/reload\n");
    }

    long loader0 = (long)M[GC_LOADER_HP];
    for (int i = 0; i < 1000; i++) {
        player.pos = (Vector3){m.room[0].x, 1.7f, (i & 1) ? m.room[0].z + 1.0f : m.room[1].z - 1.0f};
        if (glon_update() != 0) return 2;
    }
    long loader1 = (long)M[GC_LOADER_HP];
    printf("MULTI loader=%ld->%ld\n", loader0, loader1);
    if (loader0 != loader1) { printf("FAIL loader growth\n"); fails++; }
    else printf("PASS multi loader stable\n");
    int64_t c0 = now_ns();
    long chits = 0;
    for (int i = 0; i < 200000; i++) {
        float px = multi_cfg.room[0].x + (float)(i % 17) * 0.05f;
        float pz = multi_cfg.room[0].z + (float)(i % 13) * 0.05f;
        chits += point_in_walkable(px, pz);
        chits += multi_door_leaf_collision(px, pz);
    }
    int64_t c1 = now_ns();
    printf("MULTI collision ns/query=%.1f hits=%ld config_bytes=%zu\n",
           (double)(c1 - c0) / 400000.0, chits, sizeof(MultiScene));
    printf("MULTI %s %s\n", m.id, fails ? "FAILED" : "PASSED");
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
    for (int pass = 0; pass < 2; pass++) {
        BeginDrawing();
        ClearBackground((Color){12, 16, 20, 255});
        Camera3D c = camera_from_player(1280.0f / 720.0f);
        draw_scene(c);
        DrawText(title, 28, 28, 24, (Color){220, 230, 235, 255});
        EndDrawing();
    }
    TakeScreenshot(name);
}

static int write_multi_shots(const char *dir) {
    if (glon_reset() != 0) return 2;
    if (chdir(dir) != 0) { fprintf(stderr, "glon-gcs5: cannot chdir %s\n", dir); return 2; }
    SetConfigFlags(FLAG_MSAA_4X_HINT | FLAG_WINDOW_RESIZABLE);
    InitWindow(1280, 720, "Glon GCS-6 OpenKTG textures");
    if (material_upload_all() != 0) return 2;
    SetTargetFPS(60);
    DisableCursor();
    MultiConn *c = &multi_cfg.conn[0];
    MultiRoom *ra = &multi_cfg.room[c->a];
    MultiRoom *rb = &multi_cfg.room[c->b];
    float side = c->axis == 0 ? (ra->z < rb->z ? 1.0f : -1.0f)
                              : (ra->x < rb->x ? 1.0f : -1.0f);
    /* 00 Room A at its spawn. */
    player.pos = (Vector3){ra->x, 1.7f, ra->z - 2.0f};
    player.yaw = 180.0f; player.pitch = -4.0f;
    shot_frame("00-room-a.png", "Room A - medical treatment");

    /* 01 door closed, viewed from Room A. */
    if (c->axis == 0) {
        player.pos = (Vector3){c->x, 1.7f, c->z - side * 2.2f};
        player.yaw = side > 0 ? 180.0f : 0.0f;
    } else {
        player.pos = (Vector3){c->x - side * 2.2f, 1.7f, c->z};
        player.yaw = side > 0 ? 90.0f : 270.0f;
    }
    player.pitch = -3.0f;
    shot_frame("01-door-closed.png", "Room A -> Room B - door CLOSED");

    /* 02 door open from Room A. */
    player.pos = (Vector3){c->x, 1.7f, c->z - side * 1.5f};
    for (int i = 0; i < 40; i++) if (glon_update() != 0) break;
    if (c->axis == 0) {
        player.pos = (Vector3){c->x, 1.7f, c->z - side * 2.2f};
        player.yaw = side > 0 ? 180.0f : 0.0f;
    } else {
        player.pos = (Vector3){c->x - side * 2.2f, 1.7f, c->z};
        player.yaw = side > 0 ? 90.0f : 270.0f;
    }
    player.pitch = -3.0f;
    shot_frame("02-door-open.png", "Room A -> Room B - door OPEN");

    /* 03 Room B with its lights off. */
    player.pos = (Vector3){rb->x, 1.7f, rb->z + 2.0f};
    player.yaw = 0.0f; player.pitch = -4.0f;
    shot_frame("03-room-b.png", "Room B - control room, lights OFF");

    /* 04 Room B switch 1 controls light 1. */
    if (switch_count > 1 && switch_visible[1]) {
        player.pos = (Vector3){switch_pos_x[1], 1.7f, switch_pos_z[1] + 1.5f};
        if (use_switch() != 0) return 2;
        if (glon_update() != 0) return 2;
        player.pos = (Vector3){rb->x, 1.7f, rb->z + 2.0f};
        player.yaw = 0.0f; player.pitch = -4.0f;
        shot_frame("04-room-b-light.png", "Room B - switch 1 / light 1 ON");
    }

    /* 10..12 material close-ups in Room A. */
    player.pos = (Vector3){ra->x + ra->w * 0.5f - 1.0f, 1.7f, ra->z};
    player.yaw = 90.0f; player.pitch = 0.0f;
    shot_frame("10-wall-close.png", "wall material close-up");
    player.pos = (Vector3){ra->x, 1.2f, ra->z};
    player.yaw = 0.0f; player.pitch = -70.0f;
    shot_frame("11-floor-close.png", "floor material close-up");
    if (switch_count > 0 && switch_visible[0]) {
        player.pos = (Vector3){switch_pos_x[0], 1.35f, switch_pos_z[0] + 1.2f};
        player.yaw = 0.0f; player.pitch = -5.0f;
        shot_frame("12-panel-close.png", "panel material close-up");
    }

    /* 05 save/reload the multi-room graph. */
    if (multi_save("scene-saved.gcs", &multi_cfg) != 0) return 2;
    if (reload_from_multi("scene-saved.gcs") != 0 || glon_reset() != 0) return 2;
    if (material_upload_all() != 0) return 2;
    player.pos = (Vector3){ra->x, 1.7f, ra->z - 2.0f};
    player.yaw = 180.0f; player.pitch = -4.0f;
    shot_frame("05-reloaded.png", "Reloaded multi-room configuration");

    material_cleanup();
    CloseWindow();
    printf("multi shots written to %s\n", dir);
    return 0;
}

static int write_shots(const char *dir) {
    load_session();
    if (multi_mode) return write_multi_shots(dir);
    if (glon_reset() != 0) return 2;
    if (chdir(dir) != 0) { fprintf(stderr, "glon-gcs2: cannot chdir %s\n", dir); return 2; }
    SetConfigFlags(FLAG_MSAA_4X_HINT | FLAG_WINDOW_RESIZABLE);
    InitWindow(1280, 720, "Glon GCS-6 OpenKTG textures");
    if (material_upload_all() != 0) return 2;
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

    /* Material close-ups. */
    player.pos = (Vector3){room_w * 0.20f, 1.7f, -room_d * 0.5f + 1.2f};
    player.yaw = 0.0f; player.pitch = 0.0f;
    shot_frame("10-wall-close.png", "wall material close-up");
    player.pos = (Vector3){0.0f, 1.2f, 0.0f};
    player.yaw = 0.0f; player.pitch = -70.0f;
    shot_frame("11-floor-close.png", "floor material close-up");
    if (switch_count > 0 && switch_visible[0]) {
        player.pos = (Vector3){switch_pos_x[0], 1.35f, switch_pos_z[0] + 1.2f};
        player.yaw = 0.0f; player.pitch = -5.0f;
        shot_frame("12-panel-close.png", "panel material close-up");
    }
    if (scene_save("scene-saved.gcs", &scene_cfg) != 0) return 2;
    if (reload_from_config("scene-saved.gcs") != 0 || glon_reset() != 0) return 2;
    if (material_upload_all() != 0) return 2;
    player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
    player.yaw = (float)spawn_yaw; player.pitch = -4.0f;
    snprintf(title, sizeof title, "%s - reloaded configuration", scene_cfg.id);
    shot_frame("04-reloaded.png", title);

    material_cleanup();
    CloseWindow();
    printf("shots written to %s for %s\n", dir, scene_cfg.id);
    return 0;
}

static int bench_mode(int frames, int n_doors) {
    int64_t load0 = now_ns();
    load_session();
    int64_t load1 = now_ns();
    if (!multi_mode) door_count = n_doors;
    if (glon_reset() != 0) return 2;
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "Glon GCS-6 OpenKTG benchmark");
    if (material_upload_all() != 0) return 2;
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
    material_cleanup();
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
           (double)(load1 - load0) / 1e6,
           multi_mode ? sizeof(MultiScene) : sizeof(SceneConfig));
    free(ft);
    return 0;
}

static int world_room_at(float x, float z) {
    for (int i = 0; i < world.nrooms; i++) {
        WorldRoom *r = &world.rooms[i];
        if (fabsf(x - r->x) < r->w * 0.5f && fabsf(z - r->z) < r->d * 0.5f) return i;
    }
    return -1;
}

static WorldConn *world_conn_between(int a, int b) {
    for (int i = 0; i < world.nconn; i++) {
        WorldConn *c = &world.conns[i];
        if ((c->a == a && c->b == b) || (c->a == b && c->b == a)) return c;
    }
    return NULL;
}

static int world_route_points(Vector3 *out, int cap) {
    int n = 0;
    for (int i = 0; i < world_route_len && n < cap; i++) {
        int id = (unsigned char)world_route[i];
        WorldRoom *r = &world.rooms[id];
        out[n++] = (Vector3){r->x, world.spawn_y, r->z};
        if (i + 1 < world_route_len && n < cap) {
            int id2 = (unsigned char)world_route[i + 1];
            WorldConn *c = world_conn_between(id, id2);
            if (c) out[n++] = (Vector3){c->x, world.spawn_y, c->z};
        }
    }
    return n;
}

static int world_walk_route(void) {
    Vector3 pts[512];
    int n = world_route_points(pts, 512);
    if (n < 1 || world_route_len < 1) return 0;
    player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
    player.yaw = (float)spawn_yaw;
    for (int p = 0; p < n; p++) {
        int guard = 0;
        while (guard++ < 200000) {
            float dx = pts[p].x - player.pos.x;
            float dz = pts[p].z - player.pos.z;
            float d2 = dx * dx + dz * dz;
            if (d2 < 0.0025f) break;
            float d = sqrtf(d2);
            float step = d > 0.05f ? 0.05f : d;
            float ox = player.pos.x, oz = player.pos.z;
            try_move(dx / d * step, dz / d * step);
            if (fabsf(player.pos.x - ox) < 1e-6f && fabsf(player.pos.z - oz) < 1e-6f) {
                fprintf(stderr, "WORLD route stuck at %.2f,%.2f target %.2f,%.2f\n",
                        player.pos.x, player.pos.z, pts[p].x, pts[p].z);
                return 0;
            }
        }
        if (guard >= 200000) return 0;
    }
    int last = (unsigned char)world_route[world_route_len - 1];
    return world_room_at(player.pos.x, player.pos.z) == last;
}

static size_t world_retained_bytes(void) {
    size_t n = 0;
    for (int i = 0; i < mat_cache_n; i++) n += (size_t)mat_cache[i].cpu_bytes;
    for (int i = 0; i < graph_cache_n; i++) n += (size_t)graph_cache[i].cpu_bytes;
    for (int i = 0; i < oktg_cache_n; i++) n += (size_t)oktg_cache[i].cpu_bytes;
    for (int i = 0; i < image_cache_n; i++) n += (size_t)image_cache[i].cpu_bytes;
    return n;
}

static int world_prepare_arch(const char *path) {
    if (!world_glon_ready) world_load_glon();
    load_file(path); /* exits on failure */
    if (scene_parse(world_material_path(), &world_mat_cfg) != 0) {
        fprintf(stderr, "world: cannot parse material scene %s\n", world_material_path());
        return -1;
    }
    world_new_surfaces = world_mat_cfg.surf_trim >= 0 && world_mat_cfg.surf_vent >= 0;
    const char *objenv = getenv("GCS11_OBJECTS");
    world_objects_enabled = !(objenv && objenv[0] == '0');
    cell command = parse_source("[ arch/build-current ]", "architecture build command");
    if (world_build(command) != 0) return -1;
    world_object_build_ms = world_object_ingest_ms = 0;
    if (world_objects_enabled) {
        cell objcmd = parse_source("[ arch/build-objects ]", "object build command");
        int64_t ob0 = now_ns();
        cell objblock = world_make_block(objcmd);
        world_object_build_ms = (double)(now_ns() - ob0) / 1e6;
        if (objblock == R0_NONE) return -1;
        if (world_ingest_objects(objblock) != 0) return -1;
        if (world_collect_block) run_block(world_collect_block, "object collect");
    }
    int64_t t0 = now_ns();
    if (material_prepare(&world_mat_cfg) != 0) return -1;
    world_material_ms = (double)(now_ns() - t0) / 1e6;
    world_apply();
    if (gva_mode && gva_load() != 0) return -1;
    fprintf(stderr, "WORLD_START arch=%s rooms=%d connections=%d components=%d objects=%d build=%.3f ms ingest=%.3f ms geom=%.3f ms material=%.3f ms object_build=%.3f ms object_ingest=%.3f ms host_bytes=%zu loader=%ld heap=%ld gc=%ld\n",
            path, world.nrooms, world.nconn, world.ncomp, world.nobj, world_build_ms,
            world_ingest_ms, world_geom_ms, world_material_ms, world_object_build_ms,
            world_object_ingest_ms, world_host_bytes,
            (long)M[GC_LOADER_HP], r0_s1_heap_high(), r0_s1_gc_count());
    return 0;
}

static unsigned long long world_hash_block(cell block) {
    if (r0_tag(block) != T_BLOCK) return 0;
    cell p = r0_untag(block);
    cell n = M[p + BLK_COUNT];
    unsigned long long h = 1469598103934665603ULL;
    for (cell i = 0; i < n; i++) {
        h ^= (unsigned long long)M[p + BLK_DATA + i];
        h *= 1099511628211ULL;
    }
    return h;
}

static int world_arch_test(const char *path) {
    world_load_glon();
    const char *objenv = getenv("GCS11_OBJECTS");
    world_objects_enabled = !(objenv && objenv[0] == '0');
    load_file(path);
    cell command = parse_source("[ arch/build-current ]", "architecture test command");
    cell b1 = world_make_block(command);
    if (b1 == R0_NONE) return 1;
    unsigned long long h1 = world_hash_block(b1);
    if (world_ingest(b1) != 0) return 1;
    int objects = 0;
    unsigned long long oh1 = 0, oh2 = 0;
    if (world_objects_enabled) {
        cell objcmd = parse_source("[ arch/build-objects ]", "object test command");
        cell ob1 = world_make_block(objcmd);
        if (ob1 == R0_NONE) return 1;
        oh1 = world_hash_block(ob1);
        if (world_ingest_objects(ob1) != 0) return 1;
        if (world_collect_block) run_block(world_collect_block, "object test collect");
        cell ob2 = world_make_block(objcmd);
        if (ob2 == R0_NONE) return 1;
        oh2 = world_hash_block(ob2);
        if (world_collect_block) run_block(world_collect_block, "object test collect 2");
        objects = world.nobj;
    }
    world_apply();
    int rooms = world.nrooms, conns = world.nconn, comps = world.ncomp;
    int route = world_route_len;
    size_t bytes = world_host_bytes;
    if (world_collect_block) run_block(world_collect_block, "arch test collect");
    cell b2 = world_make_block(command);
    if (b2 == R0_NONE) return 1;
    unsigned long long h2 = world_hash_block(b2);
    if (world_collect_block) run_block(world_collect_block, "arch test collect 2");
    int ok = 1;
    for (int i = 0; i < world.nrooms; i++) {
        if (!world_point_in_walkable(world.rooms[i].x, world.rooms[i].z) ||
            world_object_collision(world.rooms[i].x, world.rooms[i].z)) {
            fprintf(stderr, "ARCH_TEST room %d at %.1f,%.1f blocked\n",
                    i, world.rooms[i].x, world.rooms[i].z);
            ok = 0;
        }
    }
    for (int i = 0; i < world.nconn; i++) {
        if (!world_point_in_walkable(world.conns[i].x, world.conns[i].z) ||
            world_object_collision(world.conns[i].x, world.conns[i].z)) {
            fprintf(stderr, "ARCH_TEST conn %d at %.1f,%.1f blocked\n",
                    i, world.conns[i].x, world.conns[i].z);
            ok = 0;
        }
    }
    if (!world_walk_route()) {
        fprintf(stderr, "ARCH_TEST route blocked\n");
        ok = 0;
    }
    printf("ARCH_TEST %s rooms=%d conns=%d comps=%d objects=%d route=%d hash=%016llx repeat=%016llx obj_hash=%016llx obj_repeat=%016llx host_bytes=%zu collision_nav=%s\n",
           path, rooms, conns, comps, objects, route, h1, h2, oh1, oh2, bytes, ok ? "PASS" : "FAIL");
    if (h1 != h2 || (objects && oh1 != oh2) || !ok) return 1;
    world_free();
    printf("ARCH_TEST %s PASS\n", path);
    return 0;
}

static int world_object_mutate_fails(cell block, int index, cell value) {
    cell p = r0_untag(block);
    cell old = M[p + BLK_DATA + index];
    M[p + BLK_DATA + index] = value;
    int bad = world_ingest_objects(block);
    M[p + BLK_DATA + index] = old;
    if (!bad) {
        if (world_ingest_objects(block) != 0) {
            fprintf(stderr, "world: could not restore valid objects\n");
            exit(2);
        }
        return 0;
    }
    return 1;
}

static int world_object_test(const char *path) {
    world_load_glon();
    world_objects_enabled = 1;
    load_file(path);
    cell command = parse_source("[ arch/build-current ]", "object test architecture");
    cell ab = world_make_block(command);
    if (ab == R0_NONE || world_ingest(ab) != 0) return 1;
    if (world_collect_block) run_block(world_collect_block, "object test arch collect");
    cell objcmd = parse_source("[ arch/build-objects ]", "object test objects");
    cell ob = world_make_block(objcmd);
    if (ob == R0_NONE || world_ingest_objects(ob) != 0) return 1;
    int n = world.nobj;
    int types = gcs11_unique_object_types();
    unsigned long long hash = world_hash_block(ob);
    size_t bytes = (size_t)n * sizeof(WorldObject);
    int base = OBJECT_HEADER_CELLS;
    int bad = 0;
    if (!world_object_mutate_fails(ob, base + 0, 16 * 99)) { printf("FAIL bad object id accepted\n"); bad++; }
    if (!world_object_mutate_fails(ob, base + 1, 16 * 99)) { printf("FAIL bad object type accepted\n"); bad++; }
    if (!world_object_mutate_fails(ob, base + 2, 16 * 99)) { printf("FAIL bad object room accepted\n"); bad++; }
    if (!world_object_mutate_fails(ob, base + 3, 16 * 9999)) { printf("FAIL bad object x accepted\n"); bad++; }
    if (!world_object_mutate_fails(ob, base + 6, 16 * 45)) { printf("FAIL bad object rotation accepted\n"); bad++; }
    if (!world_object_mutate_fails(ob, base + 7, 16 * 10)) { printf("FAIL bad object scale accepted\n"); bad++; }
    if (!world_object_mutate_fails(ob, base + 8, 16 * 10)) { printf("FAIL bad object material accepted\n"); bad++; }
    if (!world_object_mutate_fails(ob, base + 9, 16 * 8)) { printf("FAIL bad object flags accepted\n"); bad++; }
    if (world_collect_block) run_block(world_collect_block, "object test collect");
    object_audit_all();
    printf("OBJECT_TEST %s objects=%d types=%d object_defs=%d hash=%016llx host_bytes=%zu malformed=%s %s\n",
           path, n, types, GCS11_OBJECT_DEFS, hash, bytes,
           bad ? "FAIL" : "PASS", bad ? "FAILED" : "PASSED");
    world_free();
    return bad ? 1 : 0;
}

static void gva_load_assets(void) {
    const char *frames[7] = {"idle.png", "front1.png", "front2.png",
                             "threeq.png", "side.png", "rear.png", "attack.png"};
    for (int i = 0; i < 7; i++) {
        char path[4096];
        snprintf(path, sizeof path, "%s/experiments/gva-playable-encounter/assets/alien/directional/%s", root_dir, frames[i]);
        gva_alien_tex[i] = LoadTexture(path);
        if ((gva_alien_tex[i].id != 0)) SetTextureFilter(gva_alien_tex[i], TEXTURE_FILTER_BILINEAR);
    }
    const char *mirror_frames[2] = {"threeq.png", "side.png"};
    for (int i = 0; i < 2; i++) {
        char path[4096];
        snprintf(path, sizeof path, "%s/experiments/gva-playable-encounter/assets/alien/directional/%s", root_dir, mirror_frames[i]);
        Image img = LoadImage(path);
        if (img.data) {
            ImageFlipHorizontal(&img);
            gva_alien_mirror[i] = LoadTextureFromImage(img);
            if (gva_alien_mirror[i].id != 0) SetTextureFilter(gva_alien_mirror[i], TEXTURE_FILTER_BILINEAR);
            UnloadImage(img);
        }
    }
    char wp[4096];
    snprintf(wp, sizeof wp, "%s/experiments/gva-playable-encounter/assets/weapons/pulse-rifle-hands.png", root_dir);
    gva_weapon_tex = LoadTexture(wp);
    if ((gva_weapon_tex.id != 0)) SetTextureFilter(gva_weapon_tex, TEXTURE_FILTER_BILINEAR);
    {
        char fp[4096];
        snprintf(fp, sizeof fp, "%s/experiments/gva-playable-encounter/assets/fonts/DejaVuSans.ttf", root_dir);
        gva_credits_font = LoadFontEx(fp, 32, NULL, 0);
        gva_credits_font_ready = gva_credits_font.texture.id != 0;
        if (gva_credits_font_ready) SetTextureFilter(gva_credits_font.texture, TEXTURE_FILTER_BILINEAR);
    }
    char sp[4096];
    for (int i = 0; i < 8; i++) {
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/front_%d.png", root_dir, i);
        gva_scut_front[i] = LoadTexture(sp);
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/three_quarter_left_%d.png", root_dir, i);
        gva_scut_threeq[i] = LoadTexture(sp);
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/side_left_%d.png", root_dir, i);
        gva_scut_side[i] = LoadTexture(sp);
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/rear_%d.png", root_dir, i);
        gva_scut_rear[i] = LoadTexture(sp);
        Image mi = LoadImage(TextFormat("%s/experiments/gva-playable-encounter/assets/scuttlers/three_quarter_left_%d.png", root_dir, i));
        if (mi.data) { ImageFlipHorizontal(&mi); gva_scut_threeq_mirror[i] = LoadTextureFromImage(mi); UnloadImage(mi); }
        mi = LoadImage(TextFormat("%s/experiments/gva-playable-encounter/assets/scuttlers/side_left_%d.png", root_dir, i));
        if (mi.data) { ImageFlipHorizontal(&mi); gva_scut_side_mirror[i] = LoadTextureFromImage(mi); UnloadImage(mi); }
    }
    for (int i = 0; i < 6; i++) {
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/attack_%d.png", root_dir, i);
        gva_scut_attack[i] = LoadTexture(sp);
    }
    for (int i = 0; i < 4; i++) {
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/hit_%d.png", root_dir, i);
        gva_scut_hit[i] = LoadTexture(sp);
    }
    for (int i = 0; i < 6; i++) {
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/dying_%d.png", root_dir, i);
        gva_scut_dying[i] = LoadTexture(sp);
    }
    snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/scuttlers/dead_0.png", root_dir);
    gva_scut_dead = LoadTexture(sp);
    snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/cocoons/dormant.png", root_dir);
    gva_cocoon_dormant = LoadTexture(sp);
    for (int i = 0; i < 4; i++) {
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/cocoons/pulse%d.png", root_dir, i);
        gva_cocoon_pulse[i] = LoadTexture(sp);
    }
    for (int i = 0; i < 8; i++) {
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/cocoons/hatch%d.png", root_dir, i);
        gva_cocoon_hatch[i] = LoadTexture(sp);
    }
    snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/cocoons/hatched.png", root_dir);
    gva_cocoon_hatched = LoadTexture(sp);
    snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/cocoons/destroyed.png", root_dir);
    gva_cocoon_destroyed = LoadTexture(sp);
    for (int i = 0; i < 3; i++) {
        snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/cocoons/collapse%d.png", root_dir, i);
        gva_cocoon_collapse[i] = LoadTexture(sp);
    }
    snprintf(sp, sizeof sp, "%s/experiments/gva-playable-encounter/assets/cocoons/alert.png", root_dir);
    gva_cocoon_alert = LoadTexture(sp);
    gva_assets_ready = (gva_alien_tex[0].id != 0) && (gva_weapon_tex.id != 0);
    InitAudioDevice();
    if (IsAudioDeviceReady()) {
        char ap[4096];
        snprintf(ap, sizeof ap, "%s/experiments/gva-playable-encounter/assets/audio/sfx/rifle_shot.wav", root_dir);
        gva_snd_rifle = LoadSound(ap);
        snprintf(ap, sizeof ap, "%s/experiments/gva-playable-encounter/assets/audio/sfx/cargo_impact.wav", root_dir);
        gva_snd_impact = LoadSound(ap);
        snprintf(ap, sizeof ap, "%s/experiments/gva-playable-encounter/assets/audio/sfx/alien_shriek.wav", root_dir);
        gva_snd_shriek = LoadSound(ap);
        snprintf(ap, sizeof ap, "%s/experiments/gva-playable-encounter/assets/audio/sfx/wall_thud.wav", root_dir);
        gva_snd_thud = LoadSound(ap);
        snprintf(ap, sizeof ap, "%s/experiments/gva-playable-encounter/assets/audio/sfx/door_open.wav", root_dir);
        gva_snd_door_open = LoadSound(ap);
        snprintf(ap, sizeof ap, "%s/experiments/gva-playable-encounter/assets/audio/sfx/door_close.wav", root_dir);
        gva_snd_door_close = LoadSound(ap);
        snprintf(ap, sizeof ap, "%s/experiments/gva-playable-encounter/assets/audio/music/ambient_loop.wav", root_dir);
        snprintf(gva_music_path, sizeof gva_music_path, "%s", ap);
        gva_music = LoadMusicStream(ap);
        gva_music_ready = (gva_music.frameCount > 0);
        if (gva_music_ready) {
            gva_music.looping = true;
            SetMusicVolume(gva_music, gva_music_volume);
            PlayMusicStream(gva_music);
            gva_music_playing = 1;
        }
        printf("GVA_MUSIC device=%d path=%s ready=%d playing=%d volume=%.2f length=%.2f\n",
               IsAudioDeviceReady(), gva_music_path, gva_music_ready,
               gva_music_ready ? IsMusicStreamPlaying(gva_music) : 0,
               gva_music_volume, gva_music_ready ? GetMusicTimeLength(gva_music) : 0.0f);
        gva_audio_ready = (gva_snd_rifle.frameCount > 0);
    }
    printf("GVA assets textures=%d audio=%d weapon_pickup=%.2f,%.2f alien_spawn=%.2f,%.2f\n",
           gva_assets_ready, gva_audio_ready, gva_weapon_pickup.x, gva_weapon_pickup.z,
           gva_spawn_alien.x, gva_spawn_alien.z);
}

static void gva_unload_assets(void) {
    for (int i = 0; i < 8; i++) {
        if (gva_scut_front[i].id) UnloadTexture(gva_scut_front[i]);
        if (gva_scut_threeq[i].id) UnloadTexture(gva_scut_threeq[i]);
        if (gva_scut_side[i].id) UnloadTexture(gva_scut_side[i]);
        if (gva_scut_rear[i].id) UnloadTexture(gva_scut_rear[i]);
        if (gva_scut_threeq_mirror[i].id) UnloadTexture(gva_scut_threeq_mirror[i]);
        if (gva_scut_side_mirror[i].id) UnloadTexture(gva_scut_side_mirror[i]);
    }
    for (int i = 0; i < 6; i++) { if (gva_scut_attack[i].id) UnloadTexture(gva_scut_attack[i]); if (gva_scut_dying[i].id) UnloadTexture(gva_scut_dying[i]); }
    for (int i = 0; i < 4; i++) if (gva_scut_hit[i].id) UnloadTexture(gva_scut_hit[i]);
    if (gva_scut_dead.id) UnloadTexture(gva_scut_dead);
    if (gva_cocoon_dormant.id) UnloadTexture(gva_cocoon_dormant);
    for (int i = 0; i < 4; i++) if (gva_cocoon_pulse[i].id) UnloadTexture(gva_cocoon_pulse[i]);
    for (int i = 0; i < 8; i++) if (gva_cocoon_hatch[i].id) UnloadTexture(gva_cocoon_hatch[i]);
    if (gva_cocoon_hatched.id) UnloadTexture(gva_cocoon_hatched);
    if (gva_cocoon_destroyed.id) UnloadTexture(gva_cocoon_destroyed);
    for (int i = 0; i < 3; i++) if (gva_cocoon_collapse[i].id) UnloadTexture(gva_cocoon_collapse[i]);
    if (gva_cocoon_alert.id) UnloadTexture(gva_cocoon_alert);
    if (gva_music_ready) { StopMusicStream(gva_music); UnloadMusicStream(gva_music); gva_music_ready = 0; }
    for (int i = 0; i < 7; i++) if ((gva_alien_tex[i].id != 0)) UnloadTexture(gva_alien_tex[i]);
    if (gva_credits_font_ready) UnloadFont(gva_credits_font);
    for (int i = 0; i < 2; i++) if ((gva_alien_mirror[i].id != 0)) UnloadTexture(gva_alien_mirror[i]);
    if ((gva_weapon_tex.id != 0)) UnloadTexture(gva_weapon_tex);
    if (IsAudioDeviceReady()) {
        if ((gva_snd_rifle.frameCount > 0)) UnloadSound(gva_snd_rifle);
        if ((gva_snd_impact.frameCount > 0)) UnloadSound(gva_snd_impact);
        if ((gva_snd_shriek.frameCount > 0)) UnloadSound(gva_snd_shriek);
        if ((gva_snd_thud.frameCount > 0)) UnloadSound(gva_snd_thud);
        if ((gva_snd_door_open.frameCount > 0)) UnloadSound(gva_snd_door_open);
        if ((gva_snd_door_close.frameCount > 0)) UnloadSound(gva_snd_door_close);
        CloseAudioDevice();
    }
}

static void gva_alien_direction_select(float heading, float view_angle, int state,
                                        int phase, int *idx, int *flip) {
    while (heading - view_angle > 180.0f) heading -= 360.0f;
    while (heading - view_angle < -180.0f) heading += 360.0f;
    float rel = heading - view_angle;
    *flip = 0;
    if (state == 2) { *idx = 6; return; }          /* attack */
    if (state == 0) { *idx = 0; return; }          /* idle */
    if (state == 3) { *idx = 0; return; }          /* hit reaction */
    if (state == 4) { *idx = 0; return; }          /* death/corpse */
    float a = fabsf(rel);
    if (a < 22.5f) { *idx = (phase & 1) ? 2 : 1; return; } /* front approach */
    if (a < 67.5f) { *idx = 3; *flip = rel < 0.0f; return; }
    if (a < 112.5f) { *idx = 4; *flip = rel < 0.0f; return; }
    *idx = 5;                                      /* rear; no rear walk set */
}

static void gva_alien_frame(int *idx, int *flip) {
    float view = atan2f(player.pos.x - gva_alien.x, -(player.pos.z - gva_alien.z)) * RAD2DEG;
    gva_alien_direction_select(gva_alien_heading, view, gva_status[5],
                               (int)(GetTime() * 6.0), idx, flip);
}

static Texture2D gva_alien_frame_texture(int idx, int flip) {
    if (flip && (idx == 3 || idx == 4)) {
        int mi = idx == 3 ? 0 : 1;
        if (gva_alien_mirror[mi].id != 0) return gva_alien_mirror[mi];
    }
    return gva_alien_tex[idx];
}
static void gva_draw_diag_3d(void);
static void gva_draw_diag_hud(void);
static void gva_draw_panels(Camera3D camera) {
    (void)camera;
    int open = door_count > 0 && (door_target[0] > 0 || door_open[0] > 0);
    Color led = open ? (Color){70, 240, 120, 255} : (Color){245, 65, 45, 255};
    Color led_dim = open ? (Color){30, 100, 55, 255} : (Color){100, 28, 22, 255};
    for (int i = 0; i < gva_ninteractions; i++) {
        GvaInteraction *it = &gva_interactions[i];
        if (it->type != GVA_INTERACT_DOOR) continue;
        float x = it->pos.x, y = it->pos.y, z = it->pos.z;
        float wx = it->axis == 0 ? 0.12f : 0.34f;
        float wz = it->axis == 0 ? 0.34f : 0.12f;
        draw_box_s(x, y, z, wx, 0.82f, wz, (Color){28, 36, 40, 255}, 10);
        draw_box(x, y + 0.30f, z, wx + 0.02f, 0.06f, wz + 0.02f, (Color){18, 22, 25, 255});
        float bx = x + (it->axis == 0 ? (float)it->face * 0.075f : 0.0f);
        float bz = z + (it->axis == 1 ? (float)it->face * 0.075f : 0.0f);
        draw_box(bx, y - 0.10f, bz,
                 it->axis == 0 ? 0.05f : 0.30f, 0.22f,
                 it->axis == 0 ? 0.30f : 0.05f, (Color){18, 24, 28, 255});
        DrawSphere((Vector3){bx, y - 0.10f, bz}, 0.10f,
                   open ? (Color){120, 230, 150, 255} : (Color){220, 80, 60, 255});
        float lx = x + (it->axis == 0 ? (float)it->face * 0.085f : 0.0f);
        float lz = z + (it->axis == 1 ? (float)it->face * 0.085f : 0.0f);
        DrawSphere((Vector3){lx, y + 0.25f, lz}, 0.11f, led_dim);
        DrawSphere((Vector3){lx, y + 0.25f, lz}, 0.075f, led);
    }
}

static float gva_wrap_deg(float a) {
    while (a > 180.0f) a -= 360.0f;
    while (a < -180.0f) a += 360.0f;
    return a;
}

static void gva_draw_scuttler(Camera3D camera, int i) {
    int state = gva_status[GVA_S_A_S(i)];
    if (!gva_actor_active(i) && state != 4) return;
    GvaActor *a = &gva_actors[i];
    float view = atan2f(player.pos.x - a->pos.x, -(player.pos.z - a->pos.z)) * RAD2DEG;
    float rel = gva_wrap_deg(view - a->heading);
    float ar = fabsf(rel);
    int idx = (int)(GetTime() * 9.0f);
    Texture2D tex;
    if (state == 4) tex = gva_scut_dead;
    else if (state == 3) {
        tex = gva_scut_hit[idx % GVA_SCUT_HIT_N];
    } else if (state == 2) {
        tex = gva_scut_attack[idx % GVA_SCUT_ATTACK_N];
    } else if (state == 1) {
        if (ar < 45.0f) tex = gva_scut_front[idx % 8];
        else if (ar < 135.0f) tex = rel < 0 ? gva_scut_threeq_mirror[idx % 8] : gva_scut_threeq[idx % 8];
        else tex = gva_scut_rear[idx % 8];
    } else {
        if (ar < 25.0f) tex = gva_scut_front[idx % 8];
        else if (ar < 70.0f) tex = rel < 0 ? gva_scut_threeq_mirror[idx % 8] : gva_scut_threeq[idx % 8];
        else if (ar < 140.0f) tex = rel < 0 ? gva_scut_side_mirror[idx % 8] : gva_scut_side[idx % 8];
        else tex = gva_scut_rear[idx % 8];
    }
    if (tex.id == 0) return;
    Color tint = state == 3 ? (Color){255,140,110,220} : (Color){255,255,255,255};
    float h = 0.47f;
    Vector3 p = {a->pos.x, h * 0.5f, a->pos.z};
    DrawBillboard(camera, tex, p, h, tint);
}

static Texture2D gva_cocoon_frame(int i) {
    int state = gva_status[GVA_S_C0_STATE + i*2];
    int timer = 0; /* timer is not exposed; animate deterministically */
    if (state == 0) return gva_cocoon_dormant;
    if (state == 1) return gva_cocoon_pulse[(int)(GetTime()*5) & 3];
    if (state == 2) {
        timer = gva_status[GVA_S_C0_TIMER + i*2];
        int f = (48 - timer) / 6;
        if (f < 0) f = 0; if (f > 7) f = 7;
        return gva_cocoon_hatch[f];
    }
    if (state == 3) return gva_cocoon_hatched;
    if (state == 4) return gva_cocoon_collapse[0].id ? gva_cocoon_collapse[0] : gva_cocoon_destroyed;
    return gva_cocoon_dormant;
}

static void gva_draw_cocoons(Camera3D camera) {
    for (int i = 0; i < 2; i++) {
        Texture2D tex = gva_cocoon_frame(i);
        if (tex.id == 0) continue;
        Vector3 p = {gva_cocoon_pos[i].x, 0.70f, gva_cocoon_pos[i].z};
        int hp = gva_status[GVA_S_C0_HEALTH + i*2];
        Color tint = (Color){255,255,255,255};
        if (gva_cocoon_flash[i] > 0.0f)
            tint = (Color){255,180,120,255};
        else if (hp == 1)
            tint = (Color){255,150,125,230};
        DrawBillboard(camera, tex, p, 1.40f, tint);
    }
}

static void gva_draw_items(void) {
    for (int i = 0; i < GK_ITEM_COUNT; i++) {
        if (i != GK_ITEM_MED && gva_status[GVA_S_ITEM0_TAKEN + i]) continue;
        Vector3 p = gk_items[i].pos;
        if (i == GK_ITEM_HEALTH) {
            DrawCube((Vector3){p.x, 0.22f, p.z}, 0.42f, 0.44f, 0.42f,
                     (Color){45, 150, 80, 255});
            DrawCube((Vector3){p.x, 0.45f, p.z}, 0.28f, 0.08f, 0.09f,
                     (Color){235,245,240,255});
            DrawCube((Vector3){p.x, 0.45f, p.z}, 0.09f, 0.08f, 0.28f,
                     (Color){235,245,240,255});
        } else if (i == GK_ITEM_AMMO) {
            DrawCube((Vector3){p.x, 0.22f, p.z}, 0.46f, 0.44f, 0.32f,
                     (Color){205,155,45,255});
            DrawCube((Vector3){p.x, 0.46f, p.z}, 0.30f, 0.06f, 0.20f,
                     (Color){70,60,35,255});
        } else {
            DrawCube((Vector3){p.x, 0.65f, p.z}, 0.55f, 1.30f, 0.28f,
                     (Color){55,105,135,255});
            DrawCube((Vector3){p.x, 0.90f, p.z - 0.15f}, 0.30f, 0.20f, 0.04f,
                     (Color){130,230,210,255});
        }
    }
}

typedef struct {
    Color body;
    Color highlight;
    Color dark;
    Color tube;
    Color claw;
} GvaCorpseStyle;

static const GvaCorpseStyle gva_adult_corpse_style = {
    .body = {64, 69, 73, 255},
    .highlight = {126, 133, 138, 255},
    .dark = {30, 33, 36, 255},
    .tube = {45, 49, 53, 255},
    .claw = {168, 168, 150, 255}
};

static Vector3 gva_corpse_point(Vector3 pos, Vector3 f, Vector3 r,
                                float scale, float fwd, float side, float y) {
    Vector3 p = {
        pos.x + f.x * fwd * scale + r.x * side * scale,
        pos.y + y * scale,
        pos.z + f.z * fwd * scale + r.z * side * scale
    };
    return p;
}

static void gva_draw_fallen_actor(Vector3 pos, float heading, float scale,
                                  const GvaCorpseStyle *style) {
    float h = heading * DEG2RAD;
    Vector3 f = {sinf(h), 0.0f, -cosf(h)};
    Vector3 r = {cosf(h), 0.0f, sinf(h)};
    Vector3 p;
    Color body = style->body, hi = style->highlight, dark = style->dark;
    Color tube = style->tube, claw = style->claw;

    p = gva_corpse_point(pos, f, r, scale, -0.10f, 0.0f, 0.006f);
    DrawCube((Vector3){p.x, p.y, p.z}, 0.92f * scale, 0.012f * scale,
             2.35f * scale, (Color){7, 9, 8, 150});

    DrawCapsule(gva_corpse_point(pos, f, r, scale, -0.42f, 0.0f, 0.20f),
                gva_corpse_point(pos, f, r, scale, 0.40f, 0.0f, 0.21f),
                0.165f * scale, 8, 4, body);
    DrawSphereEx(gva_corpse_point(pos, f, r, scale, -0.44f, 0.0f, 0.19f),
                 0.19f * scale, 8, 8, body);
    DrawSphereEx(gva_corpse_point(pos, f, r, scale, 0.38f, 0.0f, 0.22f),
                 0.18f * scale, 8, 8, body);

    for (int i = 0; i < 5; i++) {
        float fw = -0.28f + (float)i * 0.145f;
        DrawCylinderEx(gva_corpse_point(pos, f, r, scale, fw, -0.225f, 0.25f),
                       gva_corpse_point(pos, f, r, scale, fw, 0.225f, 0.25f),
                       0.030f * scale, 0.030f * scale, 5, dark);
        DrawCylinderEx(gva_corpse_point(pos, f, r, scale, fw - 0.025f, -0.20f, 0.275f),
                       gva_corpse_point(pos, f, r, scale, fw - 0.025f, 0.20f, 0.275f),
                       0.012f * scale, 0.012f * scale, 4, hi);
        DrawCapsule(gva_corpse_point(pos, f, r, scale, fw, -0.20f, 0.15f),
                    gva_corpse_point(pos, f, r, scale, fw + 0.05f, -0.12f, 0.13f),
                    0.018f * scale, 5, 2, dark);
        DrawCapsule(gva_corpse_point(pos, f, r, scale, fw, 0.20f, 0.15f),
                    gva_corpse_point(pos, f, r, scale, fw + 0.05f, 0.12f, 0.13f),
                    0.018f * scale, 5, 2, dark);
    }

    DrawCylinderEx(gva_corpse_point(pos, f, r, scale, 0.34f, 0.0f, 0.22f),
                   gva_corpse_point(pos, f, r, scale, 0.78f, 0.0f, 0.19f),
                   0.145f * scale, 0.17f * scale, 8, body);
    DrawSphereEx(gva_corpse_point(pos, f, r, scale, 0.80f, 0.0f, 0.18f),
                 0.17f * scale, 8, 8, body);
    DrawCylinderEx(gva_corpse_point(pos, f, r, scale, 0.86f, 0.0f, 0.18f),
                   gva_corpse_point(pos, f, r, scale, 1.17f, 0.0f, 0.11f),
                   0.15f * scale, 0.045f * scale, 8, body);
    DrawCylinderEx(gva_corpse_point(pos, f, r, scale, 0.62f, 0.0f, 0.105f),
                   gva_corpse_point(pos, f, r, scale, 1.03f, 0.0f, 0.09f),
                   0.075f * scale, 0.035f * scale, 6, dark);
    DrawCylinderEx(gva_corpse_point(pos, f, r, scale, 0.52f, 0.0f, 0.275f),
                   gva_corpse_point(pos, f, r, scale, 0.14f, 0.0f, 0.285f),
                   0.042f * scale, 0.025f * scale, 6, hi);
    DrawSphereEx(gva_corpse_point(pos, f, r, scale, 0.71f, -0.13f, 0.22f),
                 0.038f * scale, 6, 6, dark);
    DrawSphereEx(gva_corpse_point(pos, f, r, scale, 0.71f, 0.13f, 0.22f),
                 0.038f * scale, 6, 6, dark);
    DrawCylinderEx(gva_corpse_point(pos, f, r, scale, 0.78f, -0.15f, 0.22f),
                   gva_corpse_point(pos, f, r, scale, 0.98f, -0.10f, 0.18f),
                   0.018f * scale, 0.010f * scale, 4, hi);
    DrawCylinderEx(gva_corpse_point(pos, f, r, scale, 0.78f, 0.15f, 0.22f),
                   gva_corpse_point(pos, f, r, scale, 0.98f, 0.10f, 0.18f),
                   0.018f * scale, 0.010f * scale, 4, hi);

    for (int i = 0; i < 4; i++) {
        float side = (i & 1) ? 0.135f : -0.135f;
        float fw = 0.02f + (float)(i / 2) * 0.22f;
        Vector3 a = gva_corpse_point(pos, f, r, scale, fw, side, 0.27f);
        Vector3 b = gva_corpse_point(pos, f, r, scale, fw - 0.13f, side * 1.55f, 0.55f);
        DrawCapsule(a, b, 0.035f * scale, 6, 3, tube);
        DrawSphereEx(b, 0.043f * scale, 6, 6, hi);
        DrawCylinderEx(gva_corpse_point(pos, f, r, scale, fw + 0.015f, side * 0.6f, 0.30f),
                       gva_corpse_point(pos, f, r, scale, fw + 0.06f, side * 0.9f, 0.34f),
                       0.020f * scale, 0.012f * scale, 4, hi);
    }

    float tail_f = -0.48f, tail_s = 0.0f, tail_y = 0.16f, tail_r = 0.095f;
    for (int i = 0; i < 6; i++) {
        float next_f = tail_f - 0.18f;
        float next_s = tail_s + 0.045f * (float)(i + 1);
        float next_y = tail_y - 0.021f;
        float next_r = tail_r * 0.73f;
        DrawCylinderEx(gva_corpse_point(pos, f, r, scale, tail_f, tail_s, tail_y),
                       gva_corpse_point(pos, f, r, scale, next_f, next_s, next_y),
                       tail_r * scale, next_r * scale, 6, i & 1 ? tube : body);
        tail_f = next_f; tail_s = next_s; tail_y = next_y; tail_r = next_r;
    }
    DrawSphereEx(gva_corpse_point(pos, f, r, scale, tail_f, tail_s, tail_y),
                 0.032f * scale, 5, 5, dark);

    for (int side = -1; side <= 1; side += 2) {
        float s = (float)side;
        float stretch = side < 0 ? 1.0f : 0.84f;
        Vector3 shoulder = gva_corpse_point(pos, f, r, scale, 0.30f, s * 0.16f, 0.24f);
        Vector3 elbow = gva_corpse_point(pos, f, r, scale, 0.49f + 0.05f * stretch,
                                         s * (0.33f + 0.10f * stretch), 0.10f + 0.05f * stretch);
        Vector3 hand = gva_corpse_point(pos, f, r, scale, 0.68f + 0.15f * stretch,
                                        s * (0.44f + 0.13f * stretch), 0.035f + 0.07f * stretch);
        DrawSphereEx(shoulder, 0.078f * scale, 7, 7, body);
        DrawCapsule(shoulder, elbow, 0.055f * scale, 6, 3, body);
        DrawCapsule(elbow, hand, 0.042f * scale, 6, 3, body);
        DrawSphereEx(hand, 0.05f * scale, 6, 6, hi);
        for (int c = -1; c <= 1; c++) {
            DrawCylinderEx(hand,
                           gva_corpse_point(pos, f, r, scale, 0.84f + 0.17f * stretch,
                                            s * (0.48f + 0.12f * stretch + c * 0.035f), 0.02f),
                           0.014f * scale, 0.003f * scale, 4, claw);
        }
    }

    for (int side = -1; side <= 1; side += 2) {
        float s = (float)side;
        float stretch = side < 0 ? 1.0f : 0.78f;
        Vector3 hip = gva_corpse_point(pos, f, r, scale, -0.28f, s * 0.14f, 0.19f);
        Vector3 knee = gva_corpse_point(pos, f, r, scale, -0.50f - 0.12f * stretch,
                                        s * (0.35f + 0.09f * stretch), 0.08f + 0.04f * stretch);
        Vector3 foot = gva_corpse_point(pos, f, r, scale, -0.78f - 0.23f * stretch,
                                        s * (0.42f + 0.14f * stretch), 0.04f + 0.04f * stretch);
        DrawSphereEx(hip, 0.085f * scale, 7, 7, body);
        DrawCapsule(hip, knee, 0.068f * scale, 6, 3, body);
        DrawCapsule(knee, foot, 0.047f * scale, 6, 3, body);
        DrawSphereEx(foot, 0.055f * scale, 6, 6, hi);
        for (int c = -1; c <= 1; c++) {
            DrawCylinderEx(foot,
                           gva_corpse_point(pos, f, r, scale, -0.92f - 0.24f * stretch,
                                            s * (0.44f + 0.13f * stretch + c * 0.035f), 0.015f),
                           0.015f * scale, 0.003f * scale, 4, claw);
        }
    }
}

static void gva_draw_adult_corpse(Vector3 pos, float heading) {
    gva_draw_fallen_actor(pos, heading, 1.0f, &gva_adult_corpse_style);
}

static void gva_draw_world(Camera3D camera) {
    gva_draw_panels(camera);
    if (gva_status[6] != 0 && gva_status[6] != 1) { /* loss still shows scene */ }
    if (gva_status[3] && gva_assets_ready) {
        Vector3 p = gva_weapon_pickup;
        p.y = 0.9f + sinf(GetTime() * 2.0f) * 0.08f;
        DrawCube((Vector3){p.x, 0.08f, p.z}, 0.5f, 0.12f, 0.5f, (Color){220, 170, 70, 255});
        DrawBillboard(camera, gva_weapon_tex, p, 0.55f, (Color){255,255,255,255});
    }
    gva_draw_items();
    if (gva_alien.x > -100.0f && gva_status[6] != 2) {
        int state = gva_status[5];
        if (state == 4) {
            gva_draw_adult_corpse(gva_alien, gva_alien_heading);
        } else {
            Color tint = state == 3 ? (Color){255, 130, 100, 210} : (Color){255,255,255,255};
            Vector3 p = {gva_alien.x, 0.9f, gva_alien.z};
            if (gva_assets_ready) {
                int aidx = 0, aflip = 0;
                gva_alien_frame(&aidx, &aflip);
                DrawBillboard(camera, gva_alien_frame_texture(aidx, aflip), p, 1.8f, tint);
            } else {
                DrawCube((Vector3){p.x, 0.9f, p.z}, 0.7f, 1.8f, 0.7f, (Color){120, 160, 90, 255});
            }
        }
        DrawCube((Vector3){gva_alien.x, 0.01f, gva_alien.z}, 0.9f, 0.02f, 0.9f,
                 (Color){10, 12, 10, 160});
    }
    gva_draw_cocoons(camera);
    for (int i = 1; i < GVA_ACTOR_COUNT; i++) gva_draw_scuttler(camera, i);
    gva_draw_diag_3d();
}

static void gva_draw_diag_3d(void) {
    if (!gva_diag_on) return;
    DrawCubeWires((Vector3){gva_alien.x, 0.95f, gva_alien.z}, 1.30f, 1.80f, 1.30f,
                  (Color){80, 220, 255, 210});
    for (int ci = 0; ci < 2; ci++)
        DrawCubeWires((Vector3){gva_cocoon_pos[ci].x, 0.70f, gva_cocoon_pos[ci].z},
                      1.40f, 1.40f, 1.40f, (Color){255, 180, 70, 210});
    if (gva_shot.valid) {
        DrawLine3D(gva_shot.ray_pos, gva_shot.intersect, (Color){255, 230, 70, 220});
        DrawSphereWires(gva_shot.intersect, 0.08f, 8, 6, (Color){255, 80, 60, 255});
        if (!gva_shot.los)
            DrawSphereWires(gva_shot.blocked_point, 0.12f, 8, 6, (Color){255, 40, 40, 255});
    }
}

static Rectangle gva_weapon_rect(int w, int h, float recoil) {
    float dw = (float)w * 0.38f;
    float dh = dw * (float)gva_weapon_tex.height / (float)gva_weapon_tex.width;
    return (Rectangle){(float)w * 0.34f, (float)h - dh * 0.80f + recoil, dw, dh};
}

static Vector2 gva_muzzle_point(Rectangle wr) {
    return (Vector2){wr.x + wr.width * GVA_MUZZLE_U, wr.y + wr.height * GVA_MUZZLE_V};
}

static void gva_draw_scanner(void) {
    int h = GetScreenHeight();
    float s = (float)h / 300.0f;
    if (s < 0.8f) s = 0.8f;
    float pw = 72.0f * s, ph = 54.0f * s;
    float x = 18.0f, y = (float)h - 88.0f - ph;
    float cx = x + 36.0f * s, cy = y + 26.0f * s, rad = 22.0f * s;
    DrawRectangle((int)x, (int)y, (int)pw, (int)ph, (Color){13, 17, 23, 235});
    Color bar = gva_scan_door_blocked ? (Color){154, 107, 54, 255} : (Color){61, 170, 88, 255};
    DrawRectangle((int)(x + 4*s), (int)(y + 4*s), (int)(64*s), (int)(4*s), bar);
    DrawCircleLines((int)cx, (int)cy, rad, (Color){85, 99, 90, 255});
    DrawLine((int)(cx - 19*s), (int)cy, (int)(cx + 19*s), (int)cy, (Color){38, 51, 43, 255});
    DrawLine((int)cx, (int)(cy - 19*s), (int)cx, (int)(cy + 19*s), (Color){38, 51, 43, 255});
    DrawRectangle((int)(cx - 1*s), (int)(y + 2*s), (int)(2*s), (int)(4*s),
                  (Color){184, 224, 160, 255});
    int contacts = 0;
    float range = (float)gva_status[GVA_S_SCANNER_RANGE] / 100.0f;
    if (range < 0.1f) range = 0.1f;
    for (int i = 0; i < GVA_ACTOR_COUNT; i++) {
        if (!gva_scan_contact[i]) continue;
        contacts++;
        float bx = cx + gva_scan_side_actor[i] * 18.0f / range * s;
        float by = cy - gva_scan_depth_actor[i] * 18.0f / range * s;
        float lim = rad - 3.0f * s;
        if (bx < cx - lim) bx = cx - lim;
        if (bx > cx + lim) bx = cx + lim;
        if (by < cy - lim) by = cy - lim;
        if (by > cy + lim) by = cy + lim;
        Color blip = gva_status[GVA_S_A_S(i)] == 2 ? (Color){224, 80, 80, 255}
                                                   : (Color){112, 224, 138, 255};
        int size = i == 0 ? 5 : 3;
        DrawRectangle((int)(bx - (size/2)*s), (int)(by - (size/2)*s),
                      (int)(size*s), (int)(size*s), blip);
    }
    if (!contacts) {
        DrawRectangle((int)(cx - 1*s), (int)(cy + 1*s), (int)(3*s), (int)(3*s),
                      (Color){77, 92, 82, 255});
    }
}

static Font gva_credit_font(void) {
    return gva_credits_font_ready ? gva_credits_font : GetFontDefault();
}

static float gva_credit_font_size(int index) {
    return index < 8 ? 32.0f : 29.0f;
}

static float gva_credit_line(Font font, const char *line, float x, float y,
                             float maxw, float fs, Color color, int draw) {
    if (!line || !*line) return y + fs * 0.55f;
    char out[1024];
    size_t used = 0;
    const char *p = line;
    while (*p) {
        while (*p == ' ') p++;
        if (!*p) break;
        const char *word = p;
        while (*p && *p != ' ') p++;
        size_t wl = (size_t)(p - word);
        char candidate[1024];
        size_t n = used;
        if (n && n + 1 < sizeof candidate) candidate[n++] = ' ';
        if (n + wl >= sizeof candidate) wl = sizeof candidate - n - 1;
        memcpy(candidate + n, word, wl); n += wl; candidate[n] = 0;
        Vector2 sz = MeasureTextEx(font, candidate, fs, 1.0f);
        if (used && sz.x > maxw) {
            if (draw) DrawTextEx(font, out, (Vector2){x, y}, fs, 1.0f, color);
            y += fs + 10.0f;
            used = 0;
            n = wl;
            memcpy(candidate, word, wl); candidate[n] = 0;
        }
        memcpy(out, candidate, n + 1);
        used = n;
    }
    if (used) {
        if (draw) DrawTextEx(font, out, (Vector2){x, y}, fs, 1.0f, color);
        y += fs + 10.0f;
    }
    return y;
}

static float gva_credits_content_height(Font font, float maxw, int draw) {
    float y = 0.0f;
    for (int i = 0; i < GVA_CREDIT_COUNT; i++) {
        Color c = i < 8 ? (Color){244,248,250,255} : (Color){198,218,228,255};
        y = gva_credit_line(font, gva_credits[i], 0.0f, y, maxw,
                            gva_credit_font_size(i), c, 0);
    }
    return y;
}

static float gva_credits_maxscroll(void) {
    Font font = gva_credit_font();
    int w = GetScreenWidth(), h = GetScreenHeight();
    float margin = w * 0.075f;
    if (margin < 36.0f) margin = 36.0f;
    float maxw = w - margin * 2.0f;
    float view = (float)h - 54.0f - 98.0f;
    float content = gva_credits_content_height(font, maxw, 0);
    return content > view ? content - view : 0.0f;
}

static void gva_update_credits_scroll(float dt, float maxscroll) {
    float speed = 260.0f * dt;
    if (gk_action_down(GK_ACT_LOOK_UP)) gva_credits_scroll -= speed;
    if (gk_action_down(GK_ACT_LOOK_DOWN)) gva_credits_scroll += speed;
    gva_credits_scroll -= GetMouseWheelMove() * 48.0f;
    if (gva_credits_scroll < 0.0f) gva_credits_scroll = 0.0f;
    if (gva_credits_scroll > maxscroll) gva_credits_scroll = maxscroll;
}

static void gva_draw_credits(void) {
    if (!gva_credits_on) return;
    int w = GetScreenWidth(), h = GetScreenHeight();
    Font font = gva_credit_font();
    float margin = w * 0.075f;
    if (margin < 36.0f) margin = 36.0f;
    float maxw = w - margin * 2.0f;
    float top = 98.0f;
    float bottom = h - 54.0f;
    float view = bottom - top;
    float content = gva_credits_content_height(font, maxw, 0);
    float maxscroll = content > view ? content - view : 0.0f;
    if (gva_credits_scroll < 0.0f) gva_credits_scroll = 0.0f;
    if (gva_credits_scroll > maxscroll) gva_credits_scroll = maxscroll;

    DrawRectangle(0, 0, w, h, (Color){4, 8, 12, 252});
    DrawRectangle(0, 0, w, 66, (Color){9, 15, 20, 255});
    DrawTextEx(font, "CREDITS", (Vector2){margin, 22.0f}, 40.0f, 1.0f,
               (Color){248, 218, 132, 255});
    DrawRectangle((int)margin, 72, (int)maxw, 2, (Color){196, 154, 70, 255});

    BeginScissorMode((int)margin, (int)top, (int)maxw, (int)view);
    float y = top - gva_credits_scroll;
    for (int i = 0; i < GVA_CREDIT_COUNT; i++) {
        Color c = i < 8 ? (Color){244,248,250,255} : (Color){198,218,228,255};
        y = gva_credit_line(font, gva_credits[i], margin, y, maxw,
                            gva_credit_font_size(i), c, 1);
    }
    EndScissorMode();

    DrawRectangle(0, h - 48, w, 48, (Color){9, 15, 20, 255});
    DrawTextEx(font, "C CLOSE CREDITS  |  UP/DOWN OR MOUSE WHEEL SCROLL",
               (Vector2){margin, h - 35.0f}, 18.0f, 1.0f,
               (Color){208, 218, 224, 255});
}

static void gva_draw_hud(void) {
    int w = GetScreenWidth(), h = GetScreenHeight();
    int health = gva_status[0], ammo = gva_status[1];
    int result = gva_status[6];
    Color fg = (Color){235, 242, 245, 255};
    Color dim = (Color){160, 180, 190, 255};
    Color panel = (Color){9, 13, 16, 205};
    int cx = w / 2, cy = h / 2;

    /* Weapon first so it never covers the ammunition block. */
    float recoil = (gva_status[1] < gva_prev_ammo) ? 16.0f : 0.0f;
    Rectangle wr = {0};
    if (gva_has_weapon && gva_weapon_tex.id != 0) {
        wr = gva_weapon_rect(w, h, recoil);
        Rectangle src = {0, 0, (float)gva_weapon_tex.width, (float)gva_weapon_tex.height};
        DrawTexturePro(gva_weapon_tex, src, wr, (Vector2){0, 0}, 0.0f, (Color){255,255,255,245});
        if (gva_flash_timer > 0.0f) {
            Vector2 m = gva_muzzle_point(wr);
            float fs = wr.height * 0.30f;
            if (fs < 42.0f) fs = 42.0f;
            float pulse = gva_flash_timer / 0.080f;
            DrawCircleV(m, fs * 0.42f, (Color){255, 175, 40, (unsigned char)(100 * pulse)});
            DrawCircleV(m, fs * 0.24f, (Color){255, 230, 120, (unsigned char)(220 * pulse)});
            DrawCircleV(m, fs * 0.10f, (Color){255, 255, 235, 255});
            for (int i = 0; i < 6; i++) {
                float a = (float)i * 60.0f * DEG2RAD;
                Vector2 e = {m.x + cosf(a) * fs * 0.58f, m.y + sinf(a) * fs * 0.58f};
                DrawLineEx(m, e, 2.0f, (Color){255, 210, 80, (unsigned char)(190 * pulse)});
            }
        }
    }

    /* Crosshair, with a shadow for bright backgrounds. */
    DrawLine(cx - 12, cy, cx - 4, cy, (Color){0,0,0,180});
    DrawLine(cx + 4, cy, cx + 12, cy, (Color){0,0,0,180});
    DrawLine(cx, cy - 12, cx, cy - 4, (Color){0,0,0,180});
    DrawLine(cx, cy + 4, cx, cy + 12, (Color){0,0,0,180});
    DrawLine(cx - 10, cy, cx - 3, cy, fg);
    DrawLine(cx + 3, cy, cx + 10, cy, fg);
    DrawLine(cx, cy - 10, cx, cy - 3, fg);
    DrawLine(cx, cy + 3, cx, cy + 10, fg);

    if (gva_hitmarker_timer > 0.0f) {
        Color hm = (Color){255, 235, 120, 255};
        DrawLineEx((Vector2){cx - 16, cy - 16}, (Vector2){cx - 6, cy - 6}, 3.0f, hm);
        DrawLineEx((Vector2){cx + 16, cy - 16}, (Vector2){cx + 6, cy - 6}, 3.0f, hm);
        DrawLineEx((Vector2){cx - 16, cy + 16}, (Vector2){cx - 6, cy + 6}, 3.0f, hm);
        DrawLineEx((Vector2){cx + 16, cy + 16}, (Vector2){cx + 6, cy + 6}, 3.0f, hm);
    }

    /* Health: bottom left. */
    DrawRectangle(18, h - 78, 210, 58, panel);
    DrawText(TextFormat("%03d", health), 28, h - 72, 40, health > 30 ? fg : (Color){255,105,80,255});
    DrawText("HEALTH", 94, h - 52, 18, dim);

    gva_draw_scanner();

    /* Ammunition: bottom right, large numerals. */
    const char *ammo_text = gva_has_weapon ? TextFormat("%02d", ammo) : "--";
    int atw = MeasureText(ammo_text, 52);
    int boxw = atw > 82 ? atw + 58 : 140;
    DrawText(TextFormat("PACKS %d   AMMO %d", gva_status[GVA_S_HEALTH_PACKS],
                        gva_status[GVA_S_AMMO_PACKS]), w - boxw - 18, h - 112, 14,
             (Color){175,215,190,255});
    DrawRectangle(w - boxw - 18, h - 88, boxw, 68, panel);
    DrawText(ammo_text, w - boxw + 10, h - 84, 52,
             (gva_has_weapon && ammo > 0) ? fg : (Color){255, 105, 80, 255});
    DrawText("AMMO", w - boxw + (boxw - MeasureText("AMMO", 16)) / 2, h - 28, 16, dim);

    /* Objective: unobtrusive upper centre. */
    const char *objective = "Locate and acquire the pulse rifle.";
    if (gva_status[14] == 1) objective = "Search the ship and eliminate hostiles.";
    else if (gva_status[14] == 2) objective = "Eliminate all hostile actors.";
    char obj[160];
    snprintf(obj, sizeof obj, "OBJECTIVE  %s", objective);
    int ow = MeasureText(obj, 18);
    DrawRectangle(w / 2 - ow / 2 - 12, 16, ow + 24, 30, (Color){9,13,16,170});
    DrawText(obj, w / 2 - ow / 2, 22, 18, (Color){235, 214, 140, 255});

    /* Contextual interaction: lower centre, clear of the weapon. */
    int nearest = gva_nearest_interaction(NULL);
    if (nearest >= 0) {
        const char *prompt = NULL;
        if (gva_interactions[nearest].type == GVA_INTERACT_PICKUP)
            prompt = "[E] PICK UP PULSE RIFLE";
        else if (gva_interactions[nearest].type == GVA_INTERACT_DOOR)
            prompt = (door_target[0] > 0 || door_open[0] > 0) ? "[E] CLOSE DOOR" : "[E] OPEN DOOR";
        else if (gva_interactions[nearest].type == GVA_INTERACT_ITEM) {
            int id = gva_interactions[nearest].id;
            prompt = id == GK_ITEM_HEALTH ? "[E] TAKE HEALTH PACK" :
                     id == GK_ITEM_AMMO ? "[E] TAKE AMMO" :
                     "[E] USE MEDICAL STATION";
        }
        if (prompt) {
            int tw = MeasureText(prompt, 24);
            DrawRectangle(w / 2 - tw / 2 - 12, h - 170, tw + 24, 38, panel);
            DrawText(prompt, w / 2 - tw / 2, h - 162, 24, (Color){245, 220, 120, 255});
        }
    }

    if (result == 1) {
        DrawRectangle(0, h / 2 - 70, w, 140, (Color){8, 18, 14, 220});
        const char *win = "ALIEN DOWN - ENCOUNTER COMPLETE";
        const char *restart = "R  RESTART ENCOUNTER       C  CREDITS";
        DrawText(win, w / 2 - MeasureText(win, 30) / 2, h / 2 - 28, 30, (Color){120, 240, 155, 255});
        DrawText(restart, w / 2 - MeasureText(restart, 22) / 2, h / 2 + 22, 22, fg);
    } else if (result == 2) {
        DrawRectangle(0, h / 2 - 70, w, 140, (Color){24, 8, 8, 220});
        const char *lose = "YOU DIED - MISSION FAILED";
        const char *restart = "R  RESTART ENCOUNTER       C  CREDITS";
        DrawText(lose, w / 2 - MeasureText(lose, 30) / 2, h / 2 - 28, 30, (Color){255, 100, 80, 255});
        DrawText(restart, w / 2 - MeasureText(restart, 22) / 2, h / 2 + 22, 22, fg);
    }
    gva_draw_diag_hud();
    gva_draw_credits();
}
static void gva_draw_diag_hud(void) {
    if (!gva_diag_on) return;
    int w = GetScreenWidth(), h = GetScreenHeight();
    Color panel = (Color){4, 10, 14, 235};
    DrawRectangle(16, 16, 820, 460, panel);
    DrawText("DIAGNOSTIC  F3 toggle", 28, 26, 18, (Color){120, 230, 255, 255});
    DrawText(TextFormat("alien health=%d state=%d", gva_status[4], gva_status[5]),
             28, 52, 18, (Color){235, 242, 245, 255});
    DrawText(TextFormat("alien pos=(%.2f, %.2f)  distance=%.2f m", gva_alien.x, gva_alien.z,
                        gva_shot.distance), 28, 76, 18, (Color){235, 242, 245, 255});
    DrawText(TextFormat("detect dist=%.2f  range=%.2f  fov=%.1f/%.1f  bearing=%.1f",
                        gva_vis_distance, (float)gva_status[GVA_S_DETECT_RANGE]/100.0f,
                        gva_vis_fov_half * 2.0f, gva_vis_fov_half, gva_vis_angle),
             28, 100, 16, (Color){235, 242, 245, 255});
    const char *reason = gva_status[GVA_S_REASON] == 1 ? "VISUAL" :
                         gva_status[GVA_S_REASON] == 2 ? "GUNFIRE" :
                         gva_status[GVA_S_REASON] == 3 ? "DAMAGE" :
                         gva_status[GVA_S_REASON] == 4 ? "LOST" : "NONE";
    DrawText(TextFormat("visible=%s  in_range=%s  in_fov=%s  los=%s  awareness=%d %s",
                        gva_vis_visible ? "YES" : "no",
                        gva_vis_in_range ? "yes" : "no",
                        gva_vis_in_fov ? "yes" : "no",
                        gva_vis_los ? "clear" : "blocked",
                        gva_status[GVA_S_AWARENESS], reason), 28, 122, 16,
             gva_vis_visible ? (Color){110, 255, 150, 255} : (Color){255, 150, 100, 255});
    DrawText(TextFormat("scanner=%d range=%.2f side=%.2f depth=%.2f door_block=%d",
                        gva_status[GVA_S_SCANNER_DETECTED],
                        (float)gva_status[GVA_S_SCANNER_RANGE]/100.0f,
                        gva_scan_side, gva_scan_depth, gva_scan_door_blocked),
             28, 144, 16, (Color){235, 242, 245, 255});
    DrawText(TextFormat("ray origin=(%.2f, %.2f, %.2f)", gva_shot.ray_pos.x,
                        gva_shot.ray_pos.y, gva_shot.ray_pos.z), 28, 168, 16,
             (Color){235, 242, 245, 255});
    DrawText(TextFormat("ray dir=(%.3f, %.3f, %.3f)", gva_shot.ray_dir.x,
                        gva_shot.ray_dir.y, gva_shot.ray_dir.z), 28, 190, 16,
             (Color){235, 242, 245, 255});
    DrawText(TextFormat("intersection d=%.2f  point=(%.2f, %.2f, %.2f)",
                        gva_shot.intersect_distance, gva_shot.intersect.x,
                        gva_shot.intersect.y, gva_shot.intersect.z), 28, 212, 16,
             (Color){235, 242, 245, 255});
    const char *block = "none";
    if (!gva_shot.los) {
        block = gva_shot.blocked_reason == 1 ? "wall/void" :
                gva_shot.blocked_reason == 2 ? "object" :
                gva_shot.blocked_reason == 3 ? "door leaf/frame" : "unknown";
    }
    DrawText(TextFormat("volume=%s  los=%s  range=%s  blocker=%s t=%.2f",
                        gva_shot.sphere_hit ? "hit" : "miss",
                        gva_shot.los ? "clear" : "blocked",
                        gva_shot.range_ok ? "ok" : "no", block, gva_shot.blocked_t),
             28, 234, 16, (Color){235, 242, 245, 255});
    const char *res = gva_shot.result ? gva_shot.result : "NONE";
    DrawText(TextFormat("target=%d  RESULT: %s   damage=%d  last hit=%d/%d",
                        gva_shot_target, res, gva_shot.damage,
                        gva_last_hit_target, gva_last_hit_damage), 28, 258, 18,
             !strcmp(res, "HIT") ? (Color){110, 255, 150, 255} : (Color){255, 120, 90, 255});
    if (gva_has_weapon) {
        float recoil = (gva_status[1] < gva_prev_ammo) ? 16.0f : 0.0f;
        Rectangle wr = gva_weapon_rect(w, h, recoil);
        Vector2 m = gva_muzzle_point(wr);
        DrawCircleLines((int)m.x, (int)m.y, 14.0f, (Color){255, 50, 240, 255});
        DrawLine((int)m.x - 18, (int)m.y, (int)m.x + 18, (int)m.y, (Color){255, 50, 240, 255});
        DrawLine((int)m.x, (int)m.y - 18, (int)m.x, (int)m.y + 18, (Color){255, 50, 240, 255});
        DrawText(TextFormat("muzzle px=(%.0f,%.0f)/(%.0f,%.0f)  screen=(%.1f,%.1f)",
                            GVA_MUZZLE_PX, GVA_MUZZLE_PY, GVA_WEAPON_NATIVE_W,
                            GVA_WEAPON_NATIVE_H, m.x, m.y),
                 28, 300, 16, (Color){255, 120, 240, 255});
    }
    int active_actors = 0, alive_actors = 0;
    for (int i = 0; i < GVA_ACTOR_COUNT; i++) {
        if (gva_status[GVA_S_A_ACTIVE(i)]) active_actors++;
        if (gva_actor_active(i)) alive_actors++;
    }
    float fwd_yaw = player.yaw * DEG2RAD;
    unsigned blockmask = gva_move_block_mask(player.pos.x + sinf(fwd_yaw) * 0.10f,
                                             player.pos.z - cosf(fwd_yaw) * 0.10f);
    DrawText(TextFormat("player=(%.2f,%.2f) result=%d move=%s mask=0x%x active=%d alive=%d",
                        player.pos.x, player.pos.z, gva_status[GVA_S_RESULT],
                        blockmask ? "BLOCKED" : "OK", blockmask, active_actors, alive_actors),
             28, 324, 16, blockmask ? (Color){255,150,100,255} : (Color){110,255,150,255});
    int unresolved = 0;
    for (int i = 0; i < 2; i++) unresolved += gva_status[GVA_S_C0_STATE+i*2] < 4 ? 1 : 0;
    DrawText(TextFormat("cocoons unresolved=%d c0 state/hp=%d/%d c1 state/hp=%d/%d",
                        unresolved, gva_status[GVA_S_C0_STATE], gva_status[GVA_S_C0_HEALTH],
                        gva_status[GVA_S_C1_STATE], gva_status[GVA_S_C1_HEALTH]),
             28, 348, 16, (Color){235,242,245,255});
    DrawText(TextFormat("items taken=%d%d%d packs=%d ammo=%d med=%d hp=%d/%d ammo=%d/%d",
                        gva_status[GVA_S_ITEM0_TAKEN], gva_status[GVA_S_ITEM1_TAKEN],
                        gva_status[GVA_S_ITEM2_TAKEN], gva_status[GVA_S_HEALTH_PACKS],
                        gva_status[GVA_S_AMMO_PACKS], gva_status[GVA_S_MED_USES],
                        gva_status[0], gva_status[GVA_S_MAX_HEALTH], gva_status[1],
                        gva_status[GVA_S_AMMO_CAP]), 28, 396, 14,
             (Color){185,235,200,255});
    DrawText(TextFormat("music device=%d ready=%d playing=%d status=%d vol=%.2f pos=%.2f/%.2f",
                        IsAudioDeviceReady(), gva_music_ready,
                        gva_music_ready ? IsMusicStreamPlaying(gva_music) : 0,
                        gva_status[GVA_S_MUSIC], gva_music_volume,
                        gva_music_ready ? GetMusicTimePlayed(gva_music) : 0.0f,
                        gva_music_ready ? GetMusicTimeLength(gva_music) : 0.0f),
             28, 420, 14, (Color){150,220,255,255});
    DrawText("M toggle music   N reference volume", 28, 442, 14,
             (Color){180,190,200,255});
}

static void gva_audio_event(const char *event, const char *asset, Sound *snd,
                            int actor, int state, const char *why) {
    if (!snd || snd->frameCount <= 0) return;
    if (gva_audio_trace) {
        fprintf(stderr, "GVA_AUDIO t=%.3f event=%s asset=%s actor=%d state=%d why=%s\n",
                GetTime(), event, asset, actor, state, why);
    }
    PlaySound(*snd);
}

static void gva_audio_frame(int prev_ammo, int prev_health, int prev_state,
                            int prev_result, int prev_door_target) {
    if (!gva_audio_ready) return;
    if (gva_status[1] < prev_ammo)
        gva_audio_event("rifle", "rifle_shot.wav", &gva_snd_rifle, 0,
                        gva_status[5], "ammo decreased");
    if (gva_shot.damage > 0) {
        int actor = gva_shot_target;
        int state = actor >= 0 && actor < GVA_ACTOR_COUNT ? gva_status[GVA_S_A_S(actor)] : -1;
        gva_audio_event("impact", "cargo_impact.wav", &gva_snd_impact, actor,
                        state, "damage this frame");
    }
    if (gva_status[0] < prev_health)
        gva_audio_event("thud", "wall_thud.wav", &gva_snd_thud, 0,
                        gva_status[5], "player health decreased");
    if (gva_status[10])
        gva_audio_event("shriek", "alien_shriek.wav", &gva_snd_shriek, 0,
                        gva_status[5], "attack event");
    if (gva_status[5] == 1 && (prev_state == 0 || prev_state == 6))
        gva_audio_event("shriek", "alien_shriek.wav", &gva_snd_shriek, 0,
                        gva_status[5], "adult pursuit transition");
    if (gva_status[5] == 2 && prev_state != 2)
        gva_audio_event("shriek", "alien_shriek.wav", &gva_snd_shriek, 0,
                        gva_status[5], "adult attack transition");
    if (gva_status[6] == 1 && prev_result != 1)
        gva_audio_event("shriek", "alien_shriek.wav", &gva_snd_shriek, 0,
                        gva_status[5], "victory transition");
    if (gva_status[9] != prev_door_target) {
        if (gva_status[9] > 0)
            gva_audio_event("door_open", "door_open.wav", &gva_snd_door_open, 0, 0, "door target opened");
        else if (gva_status[9] == 0)
            gva_audio_event("door_close", "door_close.wav", &gva_snd_door_close, 0, 0, "door target closed");
    }
}

static void gva_diag_fire(void) {
    int before = gva_status[4];
    int hit = gva_hit_alien();
    gva_update_conditions(1, hit, 0, 0);
    if (gva_tick() == 0)
        gva_shot.damage = before - gva_status[4];
    gva_flash_timer = 0.080f;
    if (gva_shot.damage > 0) gva_hitmarker_timer = 0.16f;
}

static int gva_interactive(const char *arch) {
    int64_t t0 = now_ns();
    if (world_prepare_arch(arch) != 0) return 2;
    int winw = 1280, winh = 720;
    const char *wenv = getenv("GVA_WINDOW_W"), *henv = getenv("GVA_WINDOW_H");
    if (wenv && atoi(wenv) >= 640) winw = atoi(wenv);
    if (henv && atoi(henv) >= 480) winh = atoi(henv);
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(winw, winh, "GVA - Glon spaceship encounter");
    if (material_upload_all() != 0) return 2;
    world_imported_prepare();
    world_total_ms = (double)(now_ns() - t0) / 1e6;
    gk_load_settings();
    gva_load_assets();
    gva_reset_scene_positions();
    if (gva_read_status() != 0) return 2;
    const char *diag_env = getenv("GVA_DIAG");
    gva_diag_on = diag_env && diag_env[0] && diag_env[0] != '0';
    const char *shot_scene = getenv("GVA_SHOT_SCENE");
    if (shot_scene && !strcmp(shot_scene, "start")) {
        player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
        player.yaw = (float)spawn_yaw; player.pitch = -4.0f;
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && (!strcmp(shot_scene, "door") || !strcmp(shot_scene, "panel") ||
                              !strcmp(shot_scene, "panel-lab") || !strcmp(shot_scene, "door-open"))) {
        int di = -1;
        for (int i = 0; i < gva_ninteractions; i++)
            if (gva_interactions[i].type == GVA_INTERACT_DOOR &&
                (!strcmp(shot_scene, "panel-lab") ? gva_interactions[i].face < 0 : 1)) { di = i; break; }
        if (di >= 0) {
            GvaInteraction *it = &gva_interactions[di];
            if (!strcmp(shot_scene, "door")) {
                player.pos = (Vector3){doors[0].x, 1.7f, doors[0].z + 3.0f};
                player.yaw = 0.0f; player.pitch = -3.0f;
            } else {
                float px, pz;
                gva_panel_approach(di, &px, &pz);
                player.pos = (Vector3){px, 1.7f, pz};
                player.yaw = atan2f(it->pos.x - px, -(it->pos.z - pz)) * RAD2DEG;
                player.pitch = -2.0f;
            }
            if (!strcmp(shot_scene, "door-open")) {
                if (gva_nearest_interaction(NULL) < 0) {
                    player.pos = (Vector3){doors[0].x - 1.1f, 1.7f, doors[0].z + 1.6f};
                    player.yaw = 0.0f;
                }
                dispatch_event("gva-door-toggle");
                for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
            } else if (gva_tick() != 0) return 2;
        }
    } else if (shot_scene && !strcmp(shot_scene, "fire")) {
        player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
        player.yaw = 90.0f; player.pitch = -2.0f;
        dispatch_event("gva-pickup"); dispatch_event("gva-near"); dispatch_event("gva-los");
        if (gva_tick() != 0) return 2;
        gva_diag_fire();
    } else if (shot_scene && !strncmp(shot_scene, "diag-", 5)) {
        dispatch_event("gva-pickup");
        if (!strcmp(shot_scene, "diag-doorway")) {
            player.pos = (Vector3){6.0f, 1.7f, -15.0f}; player.yaw = 90.0f; player.pitch = -3.0f;
        } else if (!strcmp(shot_scene, "diag-cargo")) {
            player.pos = (Vector3){9.5f, 1.7f, -15.0f}; player.yaw = 90.0f; player.pitch = -3.0f;
        } else if (!strcmp(shot_scene, "diag-doorway-edge")) {
            player.pos = (Vector3){9.5f, 1.7f, -14.0f}; player.yaw = 77.5f; player.pitch = -3.0f;
        } else if (!strcmp(shot_scene, "diag-close")) {
            player.pos = (Vector3){12.5f, 1.7f, -15.0f}; player.yaw = 90.0f; player.pitch = -20.0f;
        } else if (!strcmp(shot_scene, "diag-beside")) {
            player.pos = (Vector3){14.0f, 1.7f, -17.5f}; player.yaw = 0.0f; player.pitch = 0.0f;
        } else {
            player.pos = (Vector3){0.0f, 1.7f, -6.0f}; player.yaw = 57.3f; player.pitch = 0.0f;
        }
        if (!strcmp(shot_scene, "diag-doorway")) {
            dispatch_event("gva-door-toggle");
            if (gva_tick() != 0) return 2;
            for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
        }
        gva_alien_heading = 0.0f;
        if (gva_tick() != 0) return 2;
        gva_diag_fire();
    } else if (shot_scene && !strcmp(shot_scene, "credits")) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_credits_on = 1;
        const char *cs = getenv("GVA_CREDITS_SCROLL");
        if (cs && atof(cs) > 0.0) gva_credits_scroll = (float)atof(cs);
    } else if (shot_scene && !strcmp(shot_scene, "kit")) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){gk_items[GK_ITEM_HEALTH].pos.x, 1.7f,
                                gk_items[GK_ITEM_HEALTH].pos.z + 2.0f};
        player.yaw = 0.0f; player.pitch = -12.0f;
        gva_build_interactions();
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
    } else if (shot_scene && !strcmp(shot_scene, "adult-dead")) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
        player.yaw = 90.0f; player.pitch = 0.0f;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        for (int k = 0; k < 4; k++) {
            int hit = gva_hit_alien();
            gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
            for (int j = 0; j < 10; j++) if (gva_tick() != 0) return 2;
        }
    } else if (shot_scene && !strcmp(shot_scene, "adult-standing")) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z + 3.0f};
        player.yaw = 0.0f; player.pitch = -3.0f;
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && !strcmp(shot_scene, "keyboard-aim")) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){gva_spawn_alien.x + 2.8f, 1.7f, gva_spawn_alien.z};
        player.yaw = 238.0f; player.pitch = -3.0f;
        float target_yaw = 270.0f;
        for (int i = 0; i < 240 && player.yaw < target_yaw - 0.2f; i++)
            gva_apply_look(&player.yaw, &player.pitch, 1.0f/60.0f, 0, 1, 0, 0, 0, 0, 0);
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        if (hit) {
            gva_shot.damage = 25; gva_last_hit_target = gva_shot_target;
            gva_last_hit_damage = 25; gva_hitmarker_timer = 0.16f;
        }
        gva_flash_timer = 0.080f;
    } else if (shot_scene && (!strcmp(shot_scene, "adult-fatal") ||
                                !strcmp(shot_scene, "adult-corpse-side"))) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z + 1.6f};
        player.yaw = 0.0f; player.pitch = 0.0f;
        for (int k = 0; k < 4; k++) {
            int hit = gva_hit_alien();
            gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
            for (int j = 0; j < 10; j++) if (gva_tick() != 0) return 2;
        }
        if (!strcmp(shot_scene, "adult-fatal")) {
            player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z + 3.0f};
            player.yaw = 0.0f; player.pitch = -40.0f;
            gva_shot.damage = 1; gva_last_hit_target = 0; gva_last_hit_damage = 25;
            gva_flash_timer = 0.080f; gva_hitmarker_timer = 0.16f;
        } else {
            player.pos = (Vector3){gva_spawn_alien.x + 2.5f, 1.7f, gva_spawn_alien.z};
            player.yaw = 270.0f; player.pitch = -30.0f;
        }
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && !strcmp(shot_scene, "adult-corpse")) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z + 1.6f};
        player.yaw = 0.0f; player.pitch = 0.0f;
        for (int k = 0; k < 4; k++) {
            int hit = gva_hit_alien();
            gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
            for (int j = 0; j < 10; j++) if (gva_tick() != 0) return 2;
        }
        player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z + 3.0f};
        player.yaw = 0.0f; player.pitch = -40.0f;
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && (!strcmp(shot_scene, "cocoon-aim") ||
                                !strcmp(shot_scene, "cocoon-hit") ||
                                !strcmp(shot_scene, "cocoon-dead"))) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        float ccx = gva_cocoon_pos[0].x, ccz = gva_cocoon_pos[0].z;
        player.pos = (Vector3){ccx, 1.7f, ccz + 3.5f};
        float cdx = ccx - player.pos.x, cdz = ccz - player.pos.z;
        player.yaw = atan2f(cdx, -cdz) * RAD2DEG;
        player.pitch = atan2f(0.71f - 1.7f, sqrtf(cdx*cdx + cdz*cdz)) * RAD2DEG;
        gva_build_interactions();
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (strcmp(shot_scene, "cocoon-aim") != 0) {
            for (int k = 0; k < (strcmp(shot_scene, "cocoon-dead") == 0 ? 2 : 1); k++) {
                int hit = gva_hit_alien();
                gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
                for (int j = 0; j < 8; j++) if (gva_tick() != 0) return 2;
            }
        }
    } else if (shot_scene && !strcmp(shot_scene, "cocoon")) {
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){11.8f, 1.7f, -14.8f};
        player.yaw = 0.0f; player.pitch = -18.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        for (int i = 0; i < 486; i++) { gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2; }
    } else if (shot_scene && !strcmp(shot_scene, "multi")) {
        gva_reset_scene_positions();
        dispatch_event("gva-pickup");
        player.pos = (Vector3){9.5f, 1.7f, -15.0f};
        player.yaw = 90.0f; player.pitch = -5.0f;
        if (gva_tick() != 0) return 2;
        gva_update_conditions(0, 0, 0, 0);
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && !strncmp(shot_scene, "percept-", 8)) {
        gva_reset_scene_positions();
        dispatch_event("gva-pickup");
        if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){6.0f, 1.7f, -15.0f};
        player.yaw = 90.0f; player.pitch = -3.0f;
        gva_alien_heading = -90.0f;
        if (!strcmp(shot_scene, "percept-closed")) {
            gva_alien = (Vector3){0.0f, 0.0f, -10.0f};
            player.pos = (Vector3){0.0f, 1.7f, -5.0f};
            gva_alien_heading = 180.0f;
        } else if (!strcmp(shot_scene, "percept-fov") ||
                   !strcmp(shot_scene, "percept-gunfire") ||
                   !strcmp(shot_scene, "percept-damage")) {
            gva_alien_heading = 90.0f;
        } else if (!strcmp(shot_scene, "percept-scanner")) {
            player.pos = (Vector3){9.5f, 1.7f, -15.0f};
        }
        gva_update_conditions(0, 0, 0, 0);
        if (gva_tick() != 0) return 2;
        if (!strcmp(shot_scene, "percept-gunfire")) {
            gva_update_conditions(1, 0, 0, 0);
            if (gva_tick() != 0) return 2;
            gva_flash_timer = 0.080f;
        } else if (!strcmp(shot_scene, "percept-damage")) {
            int ph = gva_hit_alien();
            gva_update_conditions(1, ph, 0, 0);
            if (gva_tick() != 0) return 2;
            gva_flash_timer = 0.080f;
        } else if (!strcmp(shot_scene, "percept-lost")) {
            player.pos = (Vector3){0.0f, 1.7f, -5.0f};
            gva_update_conditions(0, 0, 0, 0);
            if (gva_tick() != 0) return 2;
        }
    } else if (shot_scene && (!strcmp(shot_scene, "alien-front") ||
                              !strcmp(shot_scene, "alien-side") ||
                              !strcmp(shot_scene, "alien-rear") ||
                              !strcmp(shot_scene, "alien-pursuit") ||
                              !strcmp(shot_scene, "alien-turn") ||
                              !strcmp(shot_scene, "alien-attack"))) {
        gva_alien_heading = 0.0f;
        if (!strcmp(shot_scene, "alien-front")) {
            player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z - 4.0f};
            player.yaw = 180.0f;
        } else if (!strcmp(shot_scene, "alien-side")) {
            player.pos = (Vector3){gva_spawn_alien.x + 4.0f, 1.7f, gva_spawn_alien.z};
            player.yaw = 270.0f;
        } else if (!strcmp(shot_scene, "alien-rear")) {
            player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z - 3.0f};
            player.yaw = 180.0f;
            gva_alien_heading = 180.0f;
        } else if (!strcmp(shot_scene, "alien-pursuit")) {
            player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z + 3.0f};
            player.yaw = 0.0f;
            gva_alien_heading = 0.0f;
            dispatch_event("gva-pickup"); dispatch_event("gva-near"); dispatch_event("gva-los");
            if (gva_tick() != 0) return 2;
            for (int i = 0; i < 12; i++) { gva_move_alien(1.0f / 60.0f); if (gva_tick() != 0) return 2; }
        } else if (!strcmp(shot_scene, "alien-turn")) {
            player.pos = (Vector3){gva_spawn_alien.x + 4.0f, 1.7f, gva_spawn_alien.z};
            player.yaw = 270.0f;
            gva_alien_heading = 45.0f;
        } else {
            player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
            player.yaw = 90.0f;
            dispatch_event("gva-pickup"); dispatch_event("gva-near"); dispatch_event("gva-los"); dispatch_event("gva-attack");
        }
        player.pitch = -3.0f;
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && !strcmp(shot_scene, "empty")) {
        player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
        player.yaw = 90.0f; player.pitch = -2.0f;
        dispatch_event("gva-pickup"); dispatch_event("gva-near"); dispatch_event("gva-los");
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 240; i++) {
            dispatch_event("gva-fire");
            if (gva_tick() != 0) return 2;
        }
    } else if (shot_scene && !strcmp(shot_scene, "cargo")) {
        player.pos = (Vector3){gva_spawn_alien.x - 4.0f, 1.7f, gva_spawn_alien.z};
        player.yaw = 90.0f; player.pitch = -3.0f;
        dispatch_event("gva-near"); dispatch_event("gva-los");
        if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup");
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && !strcmp(shot_scene, "bridge")) {
        player.pos = (Vector3){gva_weapon_pickup.x, 1.7f, gva_weapon_pickup.z + 1.6f};
        player.yaw = 180.0f; player.pitch = -40.0f;
        if (gva_tick() != 0) return 2;
    } else if (shot_scene && (!strcmp(shot_scene, "combat") || !strcmp(shot_scene, "win") || !strcmp(shot_scene, "lose"))) {
        player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
        player.yaw = 90.0f; player.pitch = -2.0f;
        dispatch_event("gva-pickup"); dispatch_event("gva-near"); dispatch_event("gva-los"); dispatch_event("gva-attack");
        if (gva_tick() != 0) return 2;
        if (!strcmp(shot_scene, "win")) {
            for (int k = 0; k < 4; k++) {
                dispatch_event("gva-fire"); dispatch_event("gva-hit");
                if (gva_tick() != 0) return 2;
                for (int i = 0; i < 10; i++) if (gva_tick() != 0) return 2;
            }
        } else if (!strcmp(shot_scene, "lose")) {
            for (int i = 0; i < 700; i++) if (gva_tick() != 0) return 2;
        }
    }
    printf("GVA_START total=%.3f player_health=%d ammo=%d alien=%d,%d result=%d\n",
           world_total_ms, gva_status[0], gva_status[1], (int)gva_spawn_alien.x, (int)gva_spawn_alien.z, gva_status[6]);
    SetTargetFPS(60);
    DisableCursor();
    int prev_ammo = gva_status[1], prev_health = gva_status[0], prev_alien = gva_status[4], prev_state = gva_status[5], prev_result = gva_status[6], prev_switch = gva_status[7], prev_door_target = gva_status[9];
    const char *bench_env = getenv("GVA_BENCH");
    int bench_frames = bench_env ? atoi(bench_env) : 0;
    gva_audio_trace = getenv("GVA_AUDIO_TRACE") != NULL;
    int bench_n = 0; int64_t bench_sum = 0;
    while (!WindowShouldClose()) {
        int64_t frame_t0 = now_ns();
        float dt = GetFrameTime();
        if (gva_credits_on) gva_update_credits_scroll(dt, gva_credits_maxscroll());
        else if (!shot_scene) update_camera_input(dt);
        if (gk_action_pressed(GK_ACT_DIAG)) gva_diag_on = !gva_diag_on;
        if (gk_action_pressed(GK_ACT_CREDITS)) {
            gva_credits_on = !gva_credits_on;
            if (gva_credits_on) gva_credits_scroll = 0.0f;
        }
        int fire = gk_action_pressed(GK_ACT_PRIMARY_FIRE) || gk_action_pressed(GK_ACT_ALT_FIRE);
        int use = gk_action_pressed(GK_ACT_INTERACT);
        int restart = gk_action_pressed(GK_ACT_RESTART);
        if (restart && gva_music_ready) gva_music_user_off = 0;
        int hit = fire ? gva_hit_alien() : 0;
        int prev_target_health = hit ? gva_target_health(gva_shot_target) : 0;
        gva_update_conditions(fire, hit, use, restart);
        if (gva_tick() != 0) break;
        gva_build_interactions();
        gva_shot.damage = fire ? (hit ? prev_target_health - gva_target_health(gva_shot_target) : 0) : 0;
        if (fire) { gva_last_hit_target = gva_shot_target; gva_last_hit_damage = gva_shot.damage; }
        if (fire && gva_shot.damage > 0) gva_hitmarker_timer = 0.16f;
        if (fire && gva_shot.damage > 0 && gva_shot_target >= 10)
            gva_cocoon_flash[gva_shot_target - 10] = 0.18f;
        for (int fi = 0; fi < 2; fi++) if (gva_cocoon_flash[fi] > 0.0f) gva_cocoon_flash[fi] -= dt;
        if (gva_status[12]) gva_flash_timer = 0.080f;
        if (gva_flash_timer > 0.0f) gva_flash_timer -= dt;
        if (gva_hitmarker_timer > 0.0f) gva_hitmarker_timer -= dt;
        if (!shot_scene) gva_move_alien(dt);
        if (gva_music_ready) {
            if (gk_action_pressed(GK_ACT_MUSIC)) {
                gva_music_user_off = !gva_music_user_off;
                if (gva_music_user_off) {
                    PauseMusicStream(gva_music); gva_music_playing = 0;
                } else {
                    PlayMusicStream(gva_music); gva_music_playing = 1;
                }
                printf("GVA_MUSIC toggle user_off=%d playing=%d volume=%.2f pos=%.2f\n",
                       gva_music_user_off, IsMusicStreamPlaying(gva_music),
                       gva_music_volume, GetMusicTimePlayed(gva_music));
            }
            if (IsKeyPressed(KEY_N)) {
                gva_music_user_off = 0;
                gva_music_volume = 1.80f;
                SetMusicVolume(gva_music, gva_music_volume);
                PlayMusicStream(gva_music); gva_music_playing = 1;
                printf("GVA_MUSIC reference volume=1.80 playing=%d pos=%.2f\n",
                       IsMusicStreamPlaying(gva_music), GetMusicTimePlayed(gva_music));
            }
            if (!gva_music_user_off && gva_status[GVA_S_MUSIC] && !gva_music_playing) {
                PlayMusicStream(gva_music); gva_music_playing = 1;
            } else if ((gva_music_user_off || !gva_status[GVA_S_MUSIC]) && gva_music_playing) {
                PauseMusicStream(gva_music); gva_music_playing = 0;
            }
            static int last_music_log;
            int now_s = (int)GetTime();
            if (!gva_music_diag_once || now_s != last_music_log) {
                printf("GVA_MUSIC status=%d playing=%d volume=%.2f pos=%.2f/%.2f\n",
                       gva_status[GVA_S_MUSIC], IsMusicStreamPlaying(gva_music),
                       gva_music_volume, GetMusicTimePlayed(gva_music),
                       GetMusicTimeLength(gva_music));
                last_music_log = now_s; gva_music_diag_once = 1;
            }
        }
        gva_audio_frame(prev_ammo, prev_health, prev_state, prev_result, prev_door_target);
        gva_prev_ammo = prev_ammo;
        prev_ammo = gva_status[1]; prev_health = gva_status[0]; prev_alien = gva_status[4];
        prev_state = gva_status[5]; prev_result = gva_status[6]; prev_switch = gva_status[7]; prev_door_target = gva_status[9];
        if (gva_music_ready) UpdateMusicStream(gva_music);
        BeginDrawing();
        ClearBackground((Color){10, 14, 18, 255});
        Camera3D c = camera_from_player(1280.0f / 720.0f);
        draw_scene(c);
        gva_draw_hud();
        EndDrawing();
        if (bench_frames > 0) {
            bench_sum += now_ns() - frame_t0; bench_n++;
            if (bench_n >= bench_frames) {
                printf("GVA_BENCH frames=%d avg_ms=%.3f fps=%.1f\n", bench_n,
                       (double)bench_sum / (1e6 * bench_n), 1e9 * bench_n / (double)bench_sum);
                break;
            }
        }
        const char *shot = getenv("GVA_SHOT");
        if (shot && *shot) {
            BeginDrawing();
            ClearBackground((Color){10, 14, 18, 255});
            draw_scene(c);
            gva_draw_hud();
            EndDrawing();
            TakeScreenshot(shot);
            break;
        }
    }
    gva_unload_assets();
    world_imported_cleanup();
    material_cleanup();
    world_free();
    CloseWindow();
    return 0;
}

static int gva_walk_to(float tx, float tz) {
    for (int i = 0; i < 8000; i++) {
        float dx = tx - player.pos.x, dz = tz - player.pos.z;
        if (dx * dx + dz * dz < 0.0225f) return 1;
        float len = sqrtf(dx * dx + dz * dz);
        float step = 0.055f;
        if (step > len) step = len;
        player.yaw = atan2f(dx, -dz) * RAD2DEG;
        try_move(dx / len * step, 0.0f);
        try_move(0.0f, dz / len * step);
        gva_update_conditions(0, 0, 0, 0);
        if (gva_tick() != 0) return 0;
    }
    return 0;
}

static int gva_find_door_panel(int side) {
    for (int i = 0; i < gva_ninteractions; i++) {
        GvaInteraction *it = &gva_interactions[i];
        if (it->type == GVA_INTERACT_DOOR && (side == 0 || it->face == side)) return i;
    }
    return -1;
}

static void gva_panel_approach(int idx, float *x, float *z) {
    GvaInteraction *it = &gva_interactions[idx];
    int di = it->id >= 0 && it->id < door_count ? it->id : 0;
    float nx = it->axis == 0 ? (float)it->face : 0.0f;
    float nz = it->axis == 1 ? (float)it->face : 0.0f;
    /* The jamb-mounted control is reached from inside the door opening. */
    if (it->axis == 1) {
        *x = doors[di].x + (it->pos.x > doors[di].x ? 1.0f : -1.0f) *
             (doors[di].w * 0.5f - 0.55f);
        *z = it->pos.z + nz * 1.55f;
    } else {
        *x = it->pos.x + nx * 1.55f;
        *z = doors[di].z + (it->pos.z > doors[di].z ? 1.0f : -1.0f) *
             (doors[di].w * 0.5f - 0.55f);
    }
}

static void gva_test_force_death(int i);
static void gva_test_destroy_cocoon(int i);
static int gva_test_set_player(int health, int ammo);

static int gva_e2e_test(const char *arch) {
    gva_mode = 1;
    if (world_prepare_arch(arch) != 0) return 2;
    int fails = 0;
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    printf("GVA_E2E start pos=%.2f,%.2f objective=%d health=%d ammo=%d\n",
           player.pos.x, player.pos.z, gva_status[14], gva_status[0], gva_status[1]);
    if (gva_status[14] != 0) { printf("GVA_E2E FAIL initial objective\n"); fails++; }

    /* 1. Walk to the rifle using normal movement, then use the normal E action. */
    if (!gva_walk_to(5.55f, 0.0f) || !gva_walk_to(5.55f, -1.55f) ||
        !gva_walk_to(gva_weapon_pickup.x, gva_weapon_pickup.z + 1.45f)) {
        printf("GVA_E2E FAIL walk to rifle pos=%.2f,%.2f\n", player.pos.x, player.pos.z); fails++;
    }
    int ni = gva_nearest_interaction(NULL);
    if (ni < 0 || gva_interactions[ni].type != GVA_INTERACT_PICKUP) {
        printf("GVA_E2E FAIL rifle prompt selection ni=%d\n", ni); fails++;
    }
    gva_update_conditions(0, 0, 1, 0);
    if (gva_tick() != 0) return 2;
    if (gva_status[2] != 1 || gva_status[14] != 1) {
        printf("GVA_E2E FAIL rifle acquisition weapon=%d objective=%d\n", gva_status[2], gva_status[14]); fails++;
    } else printf("GVA_E2E PASS rifle acquisition\n");
    if (!gva_walk_to(0.0f, 0.8f)) { printf("GVA_E2E FAIL leave rifle\n"); fails++; }
    if (gva_nearest_interaction(NULL) >= 0) { printf("GVA_E2E FAIL prompt did not clear\n"); fails++; }
    else printf("GVA_E2E PASS contextual prompt clears at range\n");

    /* 2. Approach the bridge-side visible panel and open the door. */
    int pidx = gva_find_door_panel(1);
    if (pidx < 0) { printf("GVA_E2E FAIL no bridge-side door panel\n"); fails++; }
    else {
        float px, pz; gva_panel_approach(pidx, &px, &pz);
        if (!gva_walk_to(px, pz)) { printf("GVA_E2E FAIL walk to bridge panel\n"); fails++; }
        ni = gva_nearest_interaction(NULL);
        if (ni < 0 || gva_interactions[ni].type != GVA_INTERACT_DOOR) {
            printf("GVA_E2E FAIL door prompt selection ni=%d\n", ni); fails++;
        }
        gva_update_conditions(0, 0, 1, 0);
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
        if (gva_status[9] != 64 || gva_status[8] != 64 || door_leaf_collision(doors[0].x, doors[0].z)) {
            printf("GVA_E2E FAIL door open target=%d open=%d\n", gva_status[9], gva_status[8]); fails++;
        } else printf("GVA_E2E PASS door opens from bridge panel\n");
    }

    /* 3. Walk through the aperture and verify the laboratory side is reachable. */
    if (!gva_walk_to(0.0f, -3.5f) || !gva_walk_to(0.0f, -8.8f) || !gva_walk_to(0.0f, -13.0f)) {
        printf("GVA_E2E FAIL walk through door pos=%.2f,%.2f\n", player.pos.x, player.pos.z); fails++;
    } else printf("GVA_E2E PASS through doorway into laboratory\n");

    /* 4. Operate the panel from the laboratory side, then reopen. */
    int lidx = gva_find_door_panel(-1);
    if (lidx < 0) { printf("GVA_E2E FAIL no laboratory-side door panel\n"); fails++; }
    else {
        float px, pz; gva_panel_approach(lidx, &px, &pz);
        if (!gva_walk_to(px, pz)) { printf("GVA_E2E FAIL walk to lab panel\n"); fails++; }
        if (gva_nearest_interaction(NULL) != lidx) { printf("GVA_E2E FAIL lab panel selection\n"); fails++; }
        gva_update_conditions(0, 0, 1, 0);
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
        if (gva_status[9] != 0 || gva_status[8] != 0) { printf("GVA_E2E FAIL lab close\n"); fails++; }
        gva_update_conditions(0, 0, 1, 0);
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
        if (gva_status[9] != 64 || gva_status[8] != 64) { printf("GVA_E2E FAIL lab reopen\n"); fails++; }
        else printf("GVA_E2E PASS door operable from both sides\n");
    }

    /* 5. Navigate lab -> cargo and let the alien detect and attack. */
    int cargo_conn = -1;
    for (int i = 0; i < world.nconn; i++)
        if ((world.conns[i].a == 3 && world.conns[i].b == 5) ||
            (world.conns[i].a == 5 && world.conns[i].b == 3)) { cargo_conn = i; break; }
    if (cargo_conn < 0) { printf("GVA_E2E FAIL no cargo connection\n"); fails++; }
    else {
        if (!gva_walk_to(world.conns[cargo_conn].x, world.conns[cargo_conn].z)) {
            printf("GVA_E2E FAIL walk to cargo portal pos=%.2f,%.2f\n", player.pos.x, player.pos.z); fails++;
        }
        if (!gva_walk_to(9.5f, -15.0f) || !gva_walk_to(gva_spawn_alien.x - 2.2f, gva_spawn_alien.z)) {
            printf("GVA_E2E FAIL walk into cargo pos=%.2f,%.2f\n", player.pos.x, player.pos.z); fails++;
        }
        /* A shot from outside the alien's facing cone must be heard. */
        gva_update_conditions(1, 0, 0, 0);
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) {
            gva_update_conditions(0, 0, 0, 0);
            if (gva_tick() != 0) return 2;
        }
        if (gva_status[5] != 1 && gva_status[5] != 2) {
            printf("GVA_E2E FAIL alien detection state=%d\n", gva_status[5]); fails++;
        } else printf("GVA_E2E PASS alien detection\n");
        gva_move_alien(0.05f);
        float face_player = atan2f(player.pos.x - gva_alien.x,
                                   -(player.pos.z - gva_alien.z)) * RAD2DEG;
        float dh = gva_alien_heading - face_player;
        while (dh > 180.0f) dh -= 360.0f;
        while (dh < -180.0f) dh += 360.0f;
        if (fabsf(dh) > 20.0f) {
            printf("GVA_E2E FAIL pursuit heading=%.1f target=%.1f\n",
                   gva_alien_heading, face_player); fails++;
        } else printf("GVA_E2E PASS pursuit faces player\n");
        if (gva_status[14] != 2) { printf("GVA_E2E FAIL combat objective=%d\n", gva_status[14]); fails++; }
    }

    /* 6. Let the alien kill the player, then restart through the normal input. */
    for (int i = 0; i < 800; i++) {
        gva_update_conditions(0, 0, 0, 0);
        if (gva_tick() != 0) return 2;
        gva_move_alien(0.05f);
    }
    if (gva_status[6] != 2 || gva_status[0] != 0) {
        printf("GVA_E2E FAIL player death result=%d health=%d\n", gva_status[6], gva_status[0]); fails++;
    } else printf("GVA_E2E PASS player death\n");
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    if (gva_status[6] != 0 || gva_status[0] != 100 || gva_status[2] != 0) {
        printf("GVA_E2E FAIL restart result=%d health=%d weapon=%d\n", gva_status[6], gva_status[0], gva_status[2]); fails++;
    } else printf("GVA_E2E PASS player-facing restart\n");

    /* 7. Repeat the player-facing route, then kill the alien. */
    if (!gva_walk_to(5.55f, 0.0f) || !gva_walk_to(5.55f, -1.55f) ||
        !gva_walk_to(gva_weapon_pickup.x, gva_weapon_pickup.z + 1.45f)) { printf("GVA_E2E FAIL repeat rifle walk\n"); fails++; }
    gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
    pidx = gva_find_door_panel(1);
    if (pidx >= 0) {
        float px, pz; gva_panel_approach(pidx, &px, &pz);
        if (!gva_walk_to(px, pz)) { printf("GVA_E2E FAIL repeat panel walk\n"); fails++; }
        gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
    }
    if (!gva_walk_to(0.0f, -3.5f) || !gva_walk_to(0.0f, -8.8f) || !gva_walk_to(0.0f, -13.0f)) {
        printf("GVA_E2E FAIL repeat door passage\n"); fails++;
    }
    if (cargo_conn >= 0) {
        if (!gva_walk_to(world.conns[cargo_conn].x, world.conns[cargo_conn].z)) { printf("GVA_E2E FAIL repeat cargo portal\n"); fails++; }
        if (!gva_walk_to(9.5f, -15.0f) || !gva_walk_to(gva_spawn_alien.x - 2.2f, gva_spawn_alien.z)) { printf("GVA_E2E FAIL repeat cargo walk\n"); fails++; }
    }
    player.yaw = atan2f(gva_alien.x - player.pos.x, -(gva_alien.z - player.pos.z)) * RAD2DEG;
    for (int k = 0; k < 4; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0);
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 10; i++) { if (gva_tick() != 0) return 2; gva_move_alien(0.05f); }
    }
    gva_test_force_death(1);
    gva_test_force_death(2);
    gva_test_destroy_cocoon(0);
    gva_test_destroy_cocoon(1);
    if (gva_status[6] != 1 || gva_status[4] != 0) {
        printf("GVA_E2E FAIL victory result=%d alien=%d a1=%d a2=%d\n",
               gva_status[6], gva_status[4], gva_status[GVA_S_A_H(1)],
               gva_status[GVA_S_A_H(2)]); fails++;
    } else printf("GVA_E2E PASS victory after player-facing route\n");

    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    if (gva_status[6] != 0 || gva_status[0] != 100 || gva_status[7] != 0 ||
        gva_status[9] != 0 || gva_status[3] != 1) {
        printf("GVA_E2E FAIL final restart result=%d health=%d switch=%d door=%d pickup=%d\n",
               gva_status[6], gva_status[0], gva_status[7], gva_status[9], gva_status[3]); fails++;
    } else printf("GVA_E2E PASS final restart restores door/switch/pickup\n");
    printf("GVA_E2E loader=%ld heap=%ld %s\n", (long)M[GC_LOADER_HP], r0_s1_heap_high(), fails ? "FAILED" : "PASSED");
    world_imported_cleanup(); material_cleanup(); world_free();
    return fails ? 1 : 0;
}

static int gva_ray_test(const char *arch) {
    gva_mode = 1;
    if (world_prepare_arch(arch) != 0) return 2;
    dispatch_event("gva-pickup");
    if (gva_tick() != 0) return 2;
    struct { float x, z, yaw, pitch; } cases[] = {
        {5.0f, -15.0f, 90.0f, -3.0f}, {6.0f, -15.0f, 90.0f, -3.0f},
        {7.0f, -15.0f, 90.0f, -3.0f}, {8.0f, -15.0f, 90.0f, -3.0f},
        {9.0f, -15.0f, 90.0f, -3.0f}, {9.5f, -15.0f, 90.0f, -3.0f},
        {10.0f, -15.0f, 90.0f, -3.0f}, {11.0f, -15.0f, 90.0f, -3.0f},
        {12.0f, -15.0f, 90.0f, -3.0f}, {12.5f, -15.0f, 90.0f, -20.0f},
        {9.5f, -14.0f, 90.0f, -3.0f}, {9.5f, -16.0f, 90.0f, -3.0f},
        {9.5f, -14.0f, 77.5f, -3.0f}, {9.5f, -16.0f, 102.5f, -3.0f},
        {0.0f, -6.0f, 57.3f, 0.0f}, {0.0f, -6.0f, 0.0f, 0.0f},
        {12.0f, -17.5f, 0.0f, 0.0f},
        {9.5f, -18.0f, 123.7f, -3.0f}, {9.5f, -17.0f, 116.6f, -3.0f},
        {9.0f, -18.0f, 123.7f, -3.0f}, {8.0f, -18.0f, 135.0f, -3.0f},
        {11.0f, -18.0f, 135.0f, -3.0f}, {9.5f, -12.0f, 56.3f, -3.0f}
    };
    for (int i = 0; i < (int)(sizeof cases / sizeof cases[0]); i++) {
        player.pos = (Vector3){cases[i].x, 1.7f, cases[i].z};
        player.yaw = cases[i].yaw; player.pitch = cases[i].pitch;
        int hit = gva_hit_alien();
        printf("RAY %2d pos=(%.1f,%.1f) yaw=%.1f pitch=%.1f -> %s sphere=%d los=%d d=%.2f blocked=%d t=%.2f\n",
               i, cases[i].x, cases[i].z, cases[i].yaw, cases[i].pitch,
               gva_shot.result, gva_shot.sphere_hit, gva_shot.los,
               gva_shot.distance, gva_shot.blocked_reason, gva_shot.blocked_t);
        (void)hit;
    }
    world_imported_cleanup(); material_cleanup(); world_free();
    return 0;
}

static void gva_test_force_death(int i) {
    char ev[48];
    int guard = 0;
    while (i >= 0 && i < GVA_ACTOR_COUNT && gva_status[GVA_S_A_H(i)] > 0 && guard++ < 8) {
        snprintf(ev, sizeof ev, "gva-a%d-damaged", i);
        dispatch_event(ev);
        if (gva_tick() != 0) return;
    }
}

static void gva_test_destroy_cocoon(int i) {
    char ev[48];
    for (int k = 0; k < 2; k++) {
        snprintf(ev, sizeof ev, "gva-c%d-damaged", i);
        dispatch_event(ev);
        if (gva_tick() != 0) return;
    }
}

static void gva_test_aim_cocoon(int idx, float ox, float oz) {
    float cx = gva_cocoon_pos[idx].x, cz = gva_cocoon_pos[idx].z;
    player.pos = (Vector3){cx + ox, 1.7f, cz + oz};
    float dx = cx - player.pos.x, dz = cz - player.pos.z;
    player.yaw = atan2f(dx, -dz) * RAD2DEG;
    player.pitch = atan2f(0.71f - 1.7f, sqrtf(dx*dx + dz*dz)) * RAD2DEG;
}

static int gva_test_set_player(int health, int ammo) {
    char src[96];
    snprintf(src, sizeof src, "[ gva/player-health: %d gva/ammo: %d ]", health, ammo);
    cell b = parse_source(src, "gva test player values");
    return run_block(b, "gva test player values");
}

static int gva_multi_test(const char *arch) {
    gva_mode = 1;
    if (world_prepare_arch(arch) != 0) return 2;
    int fails = 0;
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    gva_update_conditions(0, 0, 0, 0);
    if (gva_tick() != 0) return 2;
    int active = 0, contacts = 0;
    for (int i = 0; i < GVA_ACTOR_COUNT; i++) {
        if (gva_status[GVA_S_A_ACTIVE(i)]) active++;
        if (gva_scan_contact[i]) contacts++;
    }
    if (active != 3 || gva_status[GVA_S_C0_STATE] != 0 ||
        gva_status[GVA_S_C1_STATE] != 0) {
        printf("GVA_TEST FAIL multi initial active=%d contacts=%d c0=%d c1=%d\n",
               active, contacts, gva_status[GVA_S_C0_STATE], gva_status[GVA_S_C1_STATE]); fails++;
    } else printf("GVA_TEST PASS multiple independent actors\n");
    if (gva_status[GVA_S_DETECT_RANGE] != 1800 ||
        gva_status[GVA_S_SCANNER_RANGE] != 1094) {
        printf("GVA_TEST FAIL multi thresholds\n"); fails++;
    }

    /* Simultaneous scanner contacts from the three living actors. */
    player.pos = (Vector3){9.5f, 1.7f, -15.0f}; player.yaw = 90.0f;
    gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
    contacts = 0; for (int i = 0; i < GVA_ACTOR_COUNT; i++) contacts += gva_scan_contact[i] ? 1 : 0;
    if (contacts != 3) { printf("GVA_TEST FAIL simultaneous scanner contacts=%d\n", contacts); fails++; }
    else printf("GVA_TEST PASS simultaneous scanner contacts\n");

    /* Gunfire alerts multiple actors within hearing range. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){9.5f, 1.7f, -15.0f};
    gva_update_conditions(1, 0, 0, 0); if (gva_tick() != 0) return 2;
    if (gva_status[GVA_S_A_W(1)] < 1 || gva_status[GVA_S_A_W(2)] < 1) {
        printf("GVA_TEST FAIL multi hearing a1=%d a2=%d\n",
               gva_status[GVA_S_A_W(1)], gva_status[GVA_S_A_W(2)]); fails++;
    } else printf("GVA_TEST PASS gunfire alerts multiple actors\n");

    /* Scuttlers are faster than the adult and their lunge is visual/timing
       only in the recovered AVP implementation; it does not damage the player. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    if (gva_actor_speed(1) <= gva_actor_speed(0)) {
        printf("GVA_TEST FAIL scuttler is not faster\n"); fails++;
    }
    player.pos = (Vector3){12.5f, 1.7f, -14.0f};
    for (int i = 0; i < 8; i++) { gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2; }
    if (gva_status[GVA_S_A_S(1)] != 2 || gva_status[0] != 100) {
        printf("GVA_TEST FAIL scuttler attack state=%d player=%d\n",
               gva_status[GVA_S_A_S(1)], gva_status[0]); fails++;
    } else printf("GVA_TEST PASS distinct scuttler attack timing\n");

    /* The nearest actor in an overlapping line is the only hit target. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    gva_actors[1].pos = (Vector3){13.0f, 0.0f, -14.5f};
    gva_actors[2].pos = (Vector3){13.0f, 0.0f, -13.5f};
    player.pos = (Vector3){13.0f, 1.7f, -16.0f}; player.yaw = 180.0f; player.pitch = -55.0f;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    int hit2 = gva_hit_alien();
    int target2 = gva_shot_target;
    gva_update_conditions(1, hit2, 0, 0); if (gva_tick() != 0) return 2;
    if (!hit2 || target2 != 1 || gva_status[GVA_S_A_H(1)] != 25 ||
        gva_status[GVA_S_A_H(2)] != 50) {
        printf("GVA_TEST FAIL hit selection target=%d a1=%d a2=%d\n", target2,
               gva_status[GVA_S_A_H(1)], gva_status[GVA_S_A_H(2)]); fails++;
    } else printf("GVA_TEST PASS nearest overlapping actor hit\n");

    /* Adult-first death: result stays live, the corpse cannot obstruct, and
       WASD movement through the ordinary try_move path still works. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
    player.yaw = 90.0f; player.pitch = 0.0f;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    for (int k = 0; k < 4; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        for (int j = 0; j < 10; j++) {
            if (gva_tick() != 0) return 2;
            gva_move_alien(0.05f);
        }
    }
    float mx0 = player.pos.x, mz0 = player.pos.z;
    try_move(0.2f, 0.0f); try_move(0.0f, 0.2f);
    if (gva_status[GVA_S_RESULT] != 0 || gva_status[GVA_S_A_H(0)] != 0 ||
        gva_status[GVA_S_A_H(1)] <= 0 || gva_status[GVA_S_A_H(2)] <= 0 ||
        gva_player_actor_collision(gva_actors[0].pos.x, gva_actors[0].pos.z) ||
        player.pos.x - mx0 < 0.05f || player.pos.z - mz0 < 0.05f) {
        printf("GVA_TEST FAIL adult-first movement result=%d moved=%.2f,%.2f corpse_collide=%d\n",
               gva_status[GVA_S_RESULT], player.pos.x - mx0, player.pos.z - mz0,
               gva_player_actor_collision(gva_actors[0].pos.x, gva_actors[0].pos.z)); fails++;
    } else printf("GVA_TEST PASS adult death leaves movement live\n");
    /* Continue the fight after the adult is dead. */
    gva_actors[1].pos = (Vector3){12.5f, 0.0f, -14.5f};
    player.pos = (Vector3){12.5f, 1.7f, -13.5f}; player.yaw = 0.0f; player.pitch = -55.0f;
    gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
    for (int k = 0; k < 2; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        for (int j = 0; j < 8; j++) if (gva_tick() != 0) return 2;
    }
    if (gva_status[GVA_S_A_H(1)] != 0) {
        printf("GVA_TEST FAIL continue combat after adult a1=%d\n", gva_status[GVA_S_A_H(1)]); fails++;
    } else printf("GVA_TEST PASS combat continues after adult death\n");

    /* Scuttler-first death and movement. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){12.5f, 1.7f, -13.5f}; player.yaw = 0.0f; player.pitch = -55.0f;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    for (int k = 0; k < 2; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        for (int j = 0; j < 8; j++) if (gva_tick() != 0) return 2;
    }
    mx0 = player.pos.x; mz0 = player.pos.z;
    try_move(0.2f, 0.0f); try_move(0.0f, 0.2f);
    if (gva_status[GVA_S_A_H(1)] != 0 || player.pos.x - mx0 < 0.05f ||
        player.pos.z - mz0 < 0.05f) {
        printf("GVA_TEST FAIL scuttler-first movement a1=%d moved=%.2f,%.2f\n",
               gva_status[GVA_S_A_H(1)], player.pos.x - mx0, player.pos.z - mz0); fails++;
    } else printf("GVA_TEST PASS scuttler death leaves movement live\n");

    /* Overlapping live colliders must permit escape; this was the movement
       trap mechanism, not a result/victory gate. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){13.0f, 1.7f, -15.0f};
    gva_actors[1].pos = player.pos;
    mx0 = player.pos.x; mz0 = player.pos.z;
    try_move(0.15f, 0.0f); try_move(0.0f, 0.15f);
    if (player.pos.x - mx0 < 0.05f || player.pos.z - mz0 < 0.05f) {
        printf("GVA_TEST FAIL overlapping actor traps movement moved=%.2f,%.2f\n",
               player.pos.x - mx0, player.pos.z - mz0); fails++;
    } else printf("GVA_TEST PASS overlapping actor permits escape\n");

    /* Destroy a cocoon, then move normally. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){16.2f, 1.7f, -12.5f}; player.yaw = 0.0f; player.pitch = -37.0f;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    for (int k = 0; k < 2; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        for (int j = 0; j < 8; j++) if (gva_tick() != 0) return 2;
    }
    mx0 = player.pos.x; mz0 = player.pos.z;
    try_move(-0.2f, 0.0f); try_move(0.0f, -0.2f);
    if (gva_status[GVA_S_C1_STATE] != 4 || mx0 - player.pos.x < 0.05f ||
        mz0 - player.pos.z < 0.05f) {
        printf("GVA_TEST FAIL cocoon-first movement c1=%d moved=%.2f,%.2f\n",
               gva_status[GVA_S_C1_STATE], mx0 - player.pos.x, mz0 - player.pos.z); fails++;
    } else printf("GVA_TEST PASS cocoon destruction leaves movement live\n");

    /* A scuttler can use the shared room graph to pursue between rooms. */    /* A scuttler can use the shared room graph to pursue between rooms. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    gva_actors[1].pos = (Vector3){0.0f, 0.0f, -13.0f};
    player.pos = (Vector3){9.5f, 1.7f, -15.0f};
    gva_update_conditions(1, 0, 0, 0); if (gva_tick() != 0) return 2;
    for (int i = 0; i < 450; i++) {
        gva_update_conditions(0, 0, 0, 0);
        if (gva_tick() != 0) return 2;
        gva_move_alien(0.05f);
    }
    if (world_room_at(gva_actors[1].pos.x, gva_actors[1].pos.z) != 5) {
        printf("GVA_TEST FAIL scuttler pursuit room=%d pos=%.2f,%.2f\n",
               world_room_at(gva_actors[1].pos.x, gva_actors[1].pos.z),
               gva_actors[1].pos.x, gva_actors[1].pos.z); fails++;
    } else printf("GVA_TEST PASS scuttler pursuit between rooms\n");

    /* Hit and kill one scuttler; the adult and other scuttler are unaffected. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){12.5f, 1.7f, -14.0f}; player.yaw = 0.0f; player.pitch = -55.0f;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    for (int k = 0; k < 2; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        for (int j = 0; j < 8; j++) if (gva_tick() != 0) return 2;
    }
    if (gva_status[GVA_S_A_H(1)] != 0 || gva_status[GVA_S_A_H(0)] != 100 ||
        gva_status[GVA_S_A_H(2)] != 50) {
        printf("GVA_TEST FAIL independent damage a0=%d a1=%d a2=%d\n",
               gva_status[GVA_S_A_H(0)], gva_status[GVA_S_A_H(1)], gva_status[GVA_S_A_H(2)]); fails++;
    } else printf("GVA_TEST PASS independent damage and death\n");
    gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
    if (gva_scan_contact[1]) { printf("GVA_TEST FAIL dead scanner contact\n"); fails++; }
    else printf("GVA_TEST PASS scanner removes dead contact\n");

    /* Cocoon activation and hatch use the shared actor slot. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){11.8f, 1.7f, -15.0f};
    gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
    if (gva_status[GVA_S_C0_STATE] != 1 || gva_status[GVA_S_C0_TIMER] < 1) {
        printf("GVA_TEST FAIL cocoon activation state=%d timer=%d\n",
               gva_status[GVA_S_C0_STATE], gva_status[GVA_S_C0_TIMER]); fails++;
    } else printf("GVA_TEST PASS cocoon activation\n");
    for (int i = 0; i < 540; i++) { gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2; }
    if (gva_status[GVA_S_C0_STATE] != 3 || !gva_status[GVA_S_A_ACTIVE(3)] ||
        gva_status[GVA_S_A_H(3)] != 50) {
        printf("GVA_TEST FAIL cocoon hatch state=%d active=%d hp=%d\n",
               gva_status[GVA_S_C0_STATE], gva_status[GVA_S_A_ACTIVE(3)],
               gva_status[GVA_S_A_H(3)]); fails++;
    } else printf("GVA_TEST PASS cocoon hatch spawns shared actor\n");

    /* A cocoon destroyed before hatch never creates its actor. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){16.2f, 1.7f, -12.5f}; player.yaw = 0.0f; player.pitch = -37.0f;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    for (int k = 0; k < 2; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        for (int j = 0; j < 8; j++) if (gva_tick() != 0) return 2;
    }
    if (gva_status[GVA_S_C1_STATE] != 4 || gva_status[GVA_S_C1_HEALTH] != 0 ||
        gva_status[GVA_S_A_ACTIVE(4)]) {
        printf("GVA_TEST FAIL cocoon destruction state=%d hp=%d active=%d\n",
               gva_status[GVA_S_C1_STATE], gva_status[GVA_S_C1_HEALTH],
               gva_status[GVA_S_A_ACTIVE(4)]); fails++;
    } else printf("GVA_TEST PASS destroyed cocoon never spawns\n");

    /* Victory requires every hostile actor, then restart restores all state. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    gva_test_force_death(0); gva_test_force_death(1); gva_test_force_death(2);
    if (gva_status[GVA_S_RESULT] != 0) {
        printf("GVA_TEST FAIL dormant cocoons did not block victory result=%d\n",
               gva_status[GVA_S_RESULT]); fails++;
    } else printf("GVA_TEST PASS dormant cocoons block victory\n");
    gva_test_destroy_cocoon(0); gva_test_destroy_cocoon(1);
    if (gva_status[GVA_S_RESULT] != 1) {
        printf("GVA_TEST FAIL multi victory result=%d\n", gva_status[GVA_S_RESULT]); fails++;
    } else printf("GVA_TEST PASS all-hostile victory\n");
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    if (gva_status[GVA_S_RESULT] != 0 || gva_status[GVA_S_A_H(0)] != 100 ||
        gva_status[GVA_S_A_H(1)] != 50 || gva_status[GVA_S_A_H(2)] != 50 ||
        gva_status[GVA_S_C0_STATE] != 0 || gva_status[GVA_S_C1_STATE] != 0) {
        printf("GVA_TEST FAIL multi restart\n"); fails++;
    } else printf("GVA_TEST PASS multi restart restores actors and cocoons\n");

    printf(fails ? "GVA_MULTI_TEST FAILED\n" : "GVA_MULTI_TEST PASSED\n");
    world_imported_cleanup(); material_cleanup(); world_free();
    return fails ? 1 : 0;
}

static int gva_test(const char *arch) {
    gva_mode = 1;
    if (world_prepare_arch(arch) != 0) return 2;
    int fails = 0;
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    if (gva_status[0] != 100 || gva_status[1] != 24 || gva_status[2] != 0 || gva_status[6] != 0) {
        printf("GVA_TEST FAIL initial health=%d ammo=%d weapon=%d result=%d\n",
               gva_status[0], gva_status[1], gva_status[2], gva_status[6]); fails++;
    } else printf("GVA_TEST PASS initial state\n");

    player.pos = gva_weapon_pickup;
    if (!gva_near_weapon()) { printf("GVA_TEST FAIL native pickup proximity\n"); fails++; }
    dispatch_event("gva-pickup");
    if (gva_tick() != 0) return 2;
    if (gva_status[2] != 1 || gva_status[3] != 0) { printf("GVA_TEST FAIL weapon acquisition\n"); fails++; }
    else printf("GVA_TEST PASS weapon acquisition\n");

    player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
    player.yaw = 270.0f; player.pitch = 0.0f;
    dispatch_event("gva-fire");
    if (gva_tick() != 0) return 2;
    if (gva_status[1] != 23 || gva_status[4] != 100) {
        printf("GVA_TEST FAIL miss ammo=%d alien=%d\n", gva_status[1], gva_status[4]); fails++;
    } else printf("GVA_TEST PASS miss/ammo consumption\n");
    for (int i = 0; i < 8; i++) if (gva_tick() != 0) return 2;
    player.yaw = 90.0f; player.pitch = 0.0f;
    if (!gva_hit_alien()) { printf("GVA_TEST FAIL native ray hit\n"); fails++; }
    player.yaw = 270.0f;
    if (gva_hit_alien()) { printf("GVA_TEST FAIL native ray miss\n"); fails++; }
    player.yaw = 90.0f;

    gva_alien = gva_spawn_alien;
    gva_status[5] = 6;
    gva_move_alien(0.1f);
    if (!world_point_in_walkable(gva_alien.x, gva_alien.z)) { printf("GVA_TEST FAIL patrol collision\n"); fails++; }
    int hh = gva_hit_alien();
    gva_update_conditions(1, hh, 0, 0);
    if (gva_tick() != 0) return 2;
    if (gva_status[4] != 75 || gva_status[1] != 22) {
        printf("GVA_TEST FAIL hit health=%d ammo=%d\n", gva_status[4], gva_status[1]); fails++;
    } else printf("GVA_TEST PASS hit/ammo\n");
    for (int i = 0; i < 12; i++) if (gva_tick() != 0) return 2;
    gva_test_force_death(0);
    for (int i = 0; i < 10; i++) if (gva_tick() != 0) return 2;
    gva_test_force_death(1);
    gva_test_force_death(2);
    gva_test_destroy_cocoon(0);
    gva_test_destroy_cocoon(1);
    if (gva_status[6] != 1) { printf("GVA_TEST FAIL victory result=%d health=%d\n", gva_status[6], gva_status[4]); fails++; }
    else printf("GVA_TEST PASS all-hostile death/victory\n");

    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    if (gva_status[0] != 100 || gva_status[1] != 24 || gva_status[4] != 100 || gva_status[6] != 0) {
        printf("GVA_TEST FAIL restart health=%d ammo=%d alien=%d result=%d\n",
               gva_status[0], gva_status[1], gva_status[4], gva_status[6]); fails++;
    } else printf("GVA_TEST PASS restart\n");

    int door_interaction = -1;
    for (int i = 0; i < gva_ninteractions; i++)
        if (gva_interactions[i].type == GVA_INTERACT_DOOR) { door_interaction = i; break; }
    if (door_interaction < 0) { printf("GVA_TEST FAIL no door control panel\n"); fails++; }
    else {
        player.pos = gva_interactions[door_interaction].pos;
        player.pos.y = 1.7f;
        if (gva_nearest_interaction(NULL) != door_interaction) {
            printf("GVA_TEST FAIL door panel proximity\n"); fails++;
        }
    }
    if (door_count < 1 || !door_leaf_collision(doors[0].x, doors[0].z)) {
        printf("GVA_TEST FAIL closed door collision\n"); fails++;
    }
    dispatch_event("gva-door-toggle");
    if (gva_tick() != 0) return 2;
    for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
    if (gva_status[7] != 1 || gva_status[8] != 64 || door_leaf_collision(doors[0].x, doors[0].z)) {
        printf("GVA_TEST FAIL switch/door open switch=%d open=%d\n", gva_status[7], gva_status[8]); fails++;
    } else printf("GVA_TEST PASS switch/door open\n");

    player.pos = (Vector3){gva_spawn_alien.x, 1.7f, gva_spawn_alien.z - 1.0f};
    gva_alien = gva_spawn_alien;
    gva_alien_heading = atan2f(player.pos.x - gva_alien.x,
                               -(player.pos.z - gva_alien.z)) * RAD2DEG;
    gva_update_conditions(0, 0, 0, 0);
    if (gva_tick() != 0) return 2;
    for (int i = 0; i < 700; i++) {
        gva_update_conditions(0, 0, 0, 0);
        if (gva_tick() != 0) return 2;
    }
    if (gva_status[0] >= 100 || gva_status[6] != 2) {
        printf("GVA_TEST FAIL player death health=%d result=%d\n", gva_status[0], gva_status[6]); fails++;
    } else printf("GVA_TEST PASS player death health=%d result=%d\n", gva_status[0], gva_status[6]);
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    if (gva_status[0] != 100 || gva_status[6] != 0) { printf("GVA_TEST FAIL post-death restart\n"); fails++; }
    else printf("GVA_TEST PASS post-death restart\n");

    for (int k = 0; k < 10; k++) {
    gva_update_conditions(0, 0, 0, 1);
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
    }
    /* Closed/open door occlusion: the jamb aperture must not retain a false
       LOS blocker once the door is open. */
    {
        float bt = -1.0f; int why = 0; Vector3 bp = {0};
        int closed = gva_los_detail3((Vector3){0, 1.7f, -6.0f}, (Vector3){0, 1.0f, -9.0f},
                                     &bt, &why, &bp);
        if (closed || why != 3) {
            printf("GVA_TEST FAIL closed-door LOS closed=%d why=%d\n", closed, why); fails++;
        } else printf("GVA_TEST PASS closed-door LOS blocked by door\n");
        dispatch_event("gva-door-toggle");
        if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
        why = 0; bt = -1.0f;
        int open = gva_los_detail3((Vector3){0, 1.7f, -6.0f}, (Vector3){0, 1.0f, -9.0f},
                                   &bt, &why, &bp);
        if (!open) { printf("GVA_TEST FAIL open-door LOS blocked why=%d t=%.2f\n", why, bt); fails++; }
        else printf("GVA_TEST PASS open-door LOS clear\n");
    gva_update_conditions(0, 0, 0, 1);
        if (gva_tick() != 0) return 2;
    }

    /* Just inside the cargo doorway, next to cargo geometry: pre-fix 2D LOS
       stopped on the player-radius-inflated object at t=0.04 and dealt no
       damage; the 3D ray must clear the low object and deliver one hit. */
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    dispatch_event("gva-pickup");
    if (gva_tick() != 0) return 2;
    player.pos = (Vector3){9.5f, 1.7f, -14.0f};
    player.yaw = 77.5f; player.pitch = -3.0f;
    int edge_hit = gva_hit_alien();
    if (!edge_hit) {
        printf("GVA_TEST FAIL doorway-edge obstruction result=%s blocked=%d t=%.2f\n",
               gva_shot.result, gva_shot.blocked_reason, gva_shot.blocked_t); fails++;
    } else {
        int before = gva_status[4];
        gva_update_conditions(1, edge_hit, 0, 0);
        if (gva_tick() != 0) return 2;
        if (gva_status[4] != before - 25) {
            printf("GVA_TEST FAIL doorway-edge damage before=%d after=%d\n", before, gva_status[4]); fails++;
        } else printf("GVA_TEST PASS doorway-edge object-height LOS and damage\n");
    }
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;

    /* Complete normal weapon pipeline through the open lab/cargo doorway:
       camera aim -> actual ray/AABB -> Glon hit event -> damage. */
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;
    dispatch_event("gva-pickup");
    if (gva_tick() != 0) return 2;
    player.pos = (Vector3){6.0f, 1.7f, -15.0f};
    player.yaw = 90.0f; player.pitch = -3.0f;
    int doorway_fail = 0;
    for (int k = 0; k < 4; k++) {
        int before = gva_status[4];
        int hit = gva_hit_alien();
        if (!hit) {
            printf("GVA_TEST FAIL doorway shot %d result=%s blocked=%d t=%.2f\n",
                   k, gva_shot.result, gva_shot.blocked_reason, gva_shot.blocked_t);
            doorway_fail = 1; break;
        }
        gva_update_conditions(1, hit, 0, 0);
        if (gva_tick() != 0) return 2;
        if (gva_status[4] != before - 25) {
            printf("GVA_TEST FAIL doorway damage shot=%d before=%d after=%d\n",
                   k, before, gva_status[4]); doorway_fail = 1; break;
        }
        for (int i = 0; i < 10; i++) if (gva_tick() != 0) return 2;
    }
    if (!doorway_fail) {
        gva_test_force_death(1);
        gva_test_force_death(2);
        gva_test_destroy_cocoon(0);
        gva_test_destroy_cocoon(1);
    }
    if (!doorway_fail && (gva_status[6] != 1 || gva_status[4] != 0)) {
        printf("GVA_TEST FAIL doorway victory result=%d health=%d\n",
               gva_status[6], gva_status[4]); doorway_fail = 1;
    }
    if (doorway_fail) fails++;
    else printf("GVA_TEST PASS doorway fire/damage/death through normal pipeline\n");
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;

    /* Perception regression: visibility is distance + FOV + 3D LOS, not room
       membership; hearing and damage alert from outside the alien's room. */
    {
        int pf = 0;
        /* Open lab/cargo portal, alien facing the player. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){6.0f, 1.7f, -15.0f};
        player.yaw = 90.0f; player.pitch = -3.0f;
        gva_alien_heading = -90.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (!gva_vis_visible || gva_status[GVA_S_AWARENESS] != 2 ||
            (gva_status[GVA_S_ALIEN_STATE] != 1 && gva_status[GVA_S_ALIEN_STATE] != 2)) {
            printf("GVA_TEST FAIL open-door visual perception vis=%d aware=%d state=%d\n",
                   gva_vis_visible, gva_status[GVA_S_AWARENESS], gva_status[GVA_S_ALIEN_STATE]); pf = 1;
        } else printf("GVA_TEST PASS open-door visual perception\n");

        /* Closed bridge/lab door conceals the player despite proximity. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){0.0f, 0.0f, -10.0f};
        player.pos = (Vector3){0.0f, 1.7f, -5.0f};
        gva_alien_heading = 180.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (gva_vis_visible || gva_status[GVA_S_AWARENESS] != 0) {
            printf("GVA_TEST FAIL closed-door visual perception vis=%d aware=%d\n",
                   gva_vis_visible, gva_status[GVA_S_AWARENESS]); pf = 1;
        } else printf("GVA_TEST PASS closed-door concealment\n");

        /* The same bridge/lab geometry with the door open is visible. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-door-toggle"); if (gva_tick() != 0) return 2;
        for (int i = 0; i < 20; i++) if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){0.0f, 0.0f, -10.0f};
        player.pos = (Vector3){0.0f, 1.7f, -5.0f};
        gva_alien_heading = 180.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (!gva_vis_visible || gva_status[GVA_S_AWARENESS] != 2) {
            printf("GVA_TEST FAIL open bridge door vis=%d aware=%d\n",
                   gva_vis_visible, gva_status[GVA_S_AWARENESS]); pf = 1;
        } else printf("GVA_TEST PASS visual detection through open door\n");

        /* Same range and LOS, but outside the alien's facing cone. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){6.0f, 1.7f, -15.0f};
        gva_alien_heading = 90.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (gva_vis_visible || gva_status[GVA_S_AWARENESS] != 0) {
            printf("GVA_TEST FAIL outside-FOV perception vis=%d aware=%d angle=%.1f\n",
                   gva_vis_visible, gva_status[GVA_S_AWARENESS], gva_vis_angle); pf = 1;
        } else printf("GVA_TEST PASS outside-FOV rejection\n");

        /* Gunfire from an adjacent room alerts the alien to investigate. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){6.0f, 1.7f, -15.0f};
        gva_alien_heading = 90.0f;
        gva_update_conditions(1, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (gva_status[GVA_S_AWARENESS] != 1 || gva_status[GVA_S_ALIEN_STATE] != 1 ||
            gva_status[GVA_S_REASON] != 2) {
            printf("GVA_TEST FAIL gunfire alert aware=%d state=%d reason=%d\n",
                   gva_status[GVA_S_AWARENESS], gva_status[GVA_S_ALIEN_STATE], gva_status[GVA_S_REASON]); pf = 1;
        } else printf("GVA_TEST PASS gunfire hearing alert\n");

        /* Damage from outside the alien's room immediately alerts it. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){6.0f, 1.7f, -15.0f};
        player.yaw = 90.0f; player.pitch = -3.0f;
        gva_alien_heading = 90.0f;
        int dmg_hit = gva_hit_alien();
        int dmg_before = gva_status[GVA_S_ALIEN_HEALTH];
        gva_update_conditions(1, dmg_hit, 0, 0); if (gva_tick() != 0) return 2;
        if (!dmg_hit || gva_status[GVA_S_ALIEN_HEALTH] != dmg_before - 25 ||
            gva_status[GVA_S_AWARENESS] != 2 || gva_status[GVA_S_REASON] != 3) {
            printf("GVA_TEST FAIL damage alert hit=%d health=%d aware=%d reason=%d\n",
                   dmg_hit, gva_status[GVA_S_ALIEN_HEALTH], gva_status[GVA_S_AWARENESS],
                   gva_status[GVA_S_REASON]); pf = 1;
        } else printf("GVA_TEST PASS damage alert outside room\n");

        /* Loss and recovery of visual contact. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){9.5f, 1.7f, -15.0f};
        gva_alien_heading = -90.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){0.0f, 1.7f, -5.0f};
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        int lost_aware = gva_status[GVA_S_AWARENESS], lost_reason = gva_status[GVA_S_REASON];
        player.pos = (Vector3){9.5f, 1.7f, -15.0f};
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (lost_aware != 1 || lost_reason != 4 || gva_status[GVA_S_AWARENESS] != 2) {
            printf("GVA_TEST FAIL lost/recovered awareness lost=%d reason=%d now=%d\n",
                   lost_aware, lost_reason, gva_status[GVA_S_AWARENESS]); pf = 1;
        } else printf("GVA_TEST PASS visual loss and recovery\n");

        /* Last-known-position investigation: after losing sight, the alien
           walks to the last visible point and then returns to patrol. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){9.5f, 1.7f, -15.0f};
        gva_alien_heading = -90.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        player.pos = (Vector3){0.0f, 1.7f, -5.0f};
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        int investigated = 0;
        for (int i = 0; i < 320; i++) {
            gva_move_alien(0.05f);
            gva_update_conditions(0, 0, 0, 0);
            if (gva_tick() != 0) return 2;
            if (gva_status[GVA_S_AWARENESS] == 0) { investigated = 1; break; }
        }
        if (!investigated) {
            printf("GVA_TEST FAIL investigate last-known aware=%d alien=%.2f,%.2f\n",
                   gva_status[GVA_S_AWARENESS], gva_alien.x, gva_alien.z); pf = 1;
        } else printf("GVA_TEST PASS investigate last-known position\n");

        /* The alien pursues through the open laboratory/cargo doorway. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){6.0f, 0.0f, -15.0f};
        player.pos = (Vector3){9.5f, 1.7f, -15.0f};
        gva_alien_heading = -90.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        int crossed = 0;
        for (int i = 0; i < 240; i++) {
            gva_move_alien(0.05f);
            if (gva_alien.x > 7.1f) { crossed = 1; break; }
            gva_update_conditions(0, 0, 0, 0);
            if (gva_tick() != 0) return 2;
        }
        if (!crossed || (gva_status[GVA_S_ALIEN_STATE] != 1 && gva_status[GVA_S_ALIEN_STATE] != 2)) {
            printf("GVA_TEST FAIL pursuit doorway crossed=%d x=%.2f state=%d\n",
                   crossed, gva_alien.x, gva_status[GVA_S_ALIEN_STATE]); pf = 1;
        } else printf("GVA_TEST PASS pursuit through open doorway\n");

        /* Scanner range/direction mirrors AVP's 700-unit all-around proximity,
           adapted to metres: 700/64 = 10.94 m. It is not visual LOS. */
        gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
        gva_alien = (Vector3){14.0f, 0.0f, -15.0f};
        player.pos = (Vector3){9.5f, 1.7f, -15.0f};
        player.yaw = 90.0f;
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        int scan_near = gva_scan_contact[0];
        float scan_side = gva_scan_side_actor[0], scan_depth = gva_scan_depth_actor[0];
        player.pos = (Vector3){3.5f, 1.7f, -15.0f};
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        int scan_edge_near = gva_scan_contact[0];
        player.pos = (Vector3){2.9f, 1.7f, -15.0f};
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        if (!scan_near || !scan_edge_near || fabsf(scan_side) > 0.01f ||
            scan_depth < 0.0f || gva_scan_contact[0] != 0) {
            printf("GVA_TEST FAIL scanner range/direction near=%d side=%.2f depth=%.2f far=%d\n",
                   scan_near, scan_side, scan_depth, gva_scan_contact[0]); pf = 1;
        } else printf("GVA_TEST PASS proximity scanner range/direction\n");
        if (pf) fails++;
    }
    gva_update_conditions(0, 0, 0, 1);
    if (gva_tick() != 0) return 2;

    {
        int idx, flip;
        gva_alien_direction_select(0.0f, 0.0f, 1, 0, &idx, &flip);
        if (idx != 1 || flip) { printf("GVA_TEST FAIL front direction\n"); fails++; }
        gva_alien_direction_select(90.0f, 0.0f, 1, 0, &idx, &flip);
        if (idx != 4 || flip) { printf("GVA_TEST FAIL right-side direction\n"); fails++; }
        gva_alien_direction_select(-90.0f, 0.0f, 1, 0, &idx, &flip);
        if (idx != 4 || !flip) { printf("GVA_TEST FAIL left-side direction\n"); fails++; }
        gva_alien_direction_select(180.0f, 0.0f, 1, 0, &idx, &flip);
        if (idx != 5) { printf("GVA_TEST FAIL rear direction\n"); fails++; }
        gva_alien_direction_select(0.0f, 0.0f, 2, 0, &idx, &flip);
        if (idx != 6) { printf("GVA_TEST FAIL attack direction\n"); fails++; }
        printf("GVA_TEST PASS alien directional frame selection\n");
        int sizes[3][2] = {{960,600},{1280,720},{1920,1080}};
        for (int si = 0; si < 3; si++) {
            Rectangle wr = gva_weapon_rect(sizes[si][0], sizes[si][1], 0.0f);
            Vector2 mp = gva_muzzle_point(wr);
            float u = (mp.x - wr.x) / wr.width, v = (mp.y - wr.y) / wr.height;
            if (fabsf(u - GVA_MUZZLE_U) > 0.0001f || fabsf(v - GVA_MUZZLE_V) > 0.0001f) {
                printf("GVA_TEST FAIL muzzle anchor %dx%d u=%.5f v=%.5f\n",
                       sizes[si][0], sizes[si][1], u, v); fails++;
            }
        }
        printf("GVA_TEST PASS muzzle anchor follows weapon transform\n");
    }
    /* Cocoon close/medium/oblique hits, misses and destruction. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    struct { float ox, oz; int expected; } cshots[] = {
        {0.0f, 0.6f, 10}, {0.0f, 0.3f, 10}, {0.0f, 3.5f, 10},
        {1.5f, 2.5f, 10}, {0.0f, -2.5f, 10}, {-2.3f, 1.3f, 10}
    };
    for (int ci = 0; ci < 6; ci++) {
        gva_test_aim_cocoon(0, cshots[ci].ox, cshots[ci].oz);
        int hit = gva_hit_alien();
        printf("GVA_COCOON shot=%d target=%d result=%s expect=%d\n", ci,
               gva_shot_target, gva_shot.result, cshots[ci].expected);
        if (!hit || gva_shot_target != cshots[ci].expected) {
            printf("GVA_TEST FAIL cocoon hit %d target=%d\n", ci, gva_shot_target); fails++;
        }
    }
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    gva_test_aim_cocoon(0, 0.0f, 3.5f);
    gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
    int activated = gva_hit_alien();
    if (!activated || gva_shot_target != 10) {
        printf("GVA_TEST FAIL activated cocoon hit target=%d\n", gva_shot_target); fails++;
    } else printf("GVA_TEST PASS activated cocoon remains damageable\n");

    gva_test_aim_cocoon(0, 0.0f, 3.5f);
    player.yaw += 25.0f;
    int miss = gva_hit_alien();
    if (miss || gva_shot_target == 10) {
        printf("GVA_TEST FAIL cocoon deliberate miss target=%d\n", gva_shot_target); fails++;
    } else printf("GVA_TEST PASS cocoon deliberate miss\n");
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    gva_test_aim_cocoon(0, 0.0f, 3.5f);
    for (int k = 0; k < 2; k++) {
        int hit = gva_hit_alien();
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        for (int j = 0; j < 8; j++) if (gva_tick() != 0) return 2;
    }
    if (gva_status[GVA_S_C0_STATE] != 4 || gva_status[GVA_S_C0_HEALTH] != 0 ||
        gva_status[GVA_S_A_ACTIVE(3)]) {
        printf("GVA_TEST FAIL cocoon destruction state=%d hp=%d a3=%d\n",
               gva_status[GVA_S_C0_STATE], gva_status[GVA_S_C0_HEALTH],
               gva_status[GVA_S_A_ACTIVE(3)]); fails++;
    } else printf("GVA_TEST PASS cocoon close/medium/oblique hits and destruction\n");
    player.pos = (Vector3){0.0f, 1.7f, -6.0f};
    int corpse_block = gva_cocoon_collision(gva_cocoon_pos[0].x, gva_cocoon_pos[0].z);
    gva_test_aim_cocoon(0, 0.0f, 3.5f);
    int after_dead = gva_hit_alien();
    if (corpse_block || (after_dead && gva_shot_target == 10)) {
        printf("GVA_TEST FAIL destroyed cocoon still blocks shots/movement block=%d target=%d\n",
               corpse_block, gva_shot_target); fails++;
    } else printf("GVA_TEST PASS destroyed cocoon no longer blocks shots or movement\n");

    /* An intervening actor must remain the nearer target. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    gva_test_aim_cocoon(0, 0.0f, 3.5f);
    gva_actors[0].pos = (Vector3){gva_cocoon_pos[0].x, 0.0f,
                                  (gva_cocoon_pos[0].z + player.pos.z) * 0.5f};
    gva_status[GVA_S_A_H(0)] = 100; gva_status[GVA_S_A_S(0)] = 1;
    int blocker = gva_hit_alien();
    if (!blocker || gva_shot_target != 0) {
        printf("GVA_TEST FAIL intervening actor target=%d\n", gva_shot_target); fails++;
    } else printf("GVA_TEST PASS intervening actor blocks cocoon ray\n");

    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    if (gva_status[GVA_S_C0_STATE] != 0 || gva_status[GVA_S_C0_HEALTH] != 2) {
        printf("GVA_TEST FAIL cocoon restart\n"); fails++;
    } else printf("GVA_TEST PASS cocoon restart\n");

    for (int ii = 0; ii < GK_ITEM_COUNT; ii++) {
        int walk = world_point_in_walkable(gk_items[ii].pos.x, gk_items[ii].pos.z);
        int obj = world_object_collision(gk_items[ii].pos.x, gk_items[ii].pos.z);
        if (!walk || obj) { printf("GVA_TEST FAIL item placement %d\n", ii); fails++; }
    }
    printf("GVA_TEST PASS item placements walkable and clear\n");
    /* GAME KIT pickups and inventory. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    if (gva_test_set_player(50, 20) != 0) return 2;
    if (gva_tick() != 0) return 2;
    player.pos = (Vector3){gk_items[GK_ITEM_HEALTH].pos.x, 1.7f, gk_items[GK_ITEM_HEALTH].pos.z};
    gva_build_interactions();
    int hi = gva_nearest_interaction(NULL);
    if (hi < 0 || gva_interactions[hi].type != GVA_INTERACT_ITEM || gva_interactions[hi].id != GK_ITEM_HEALTH) {
        printf("GVA_TEST FAIL health pickup proximity\n"); fails++;
    } else {
        gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
        if (gva_status[0] != 75 || gva_status[GVA_S_ITEM0_TAKEN] != 1 || gva_status[GVA_S_HEALTH_PACKS] != 1) {
            printf("GVA_TEST FAIL health pickup hp=%d taken=%d packs=%d\n",
                   gva_status[0], gva_status[GVA_S_ITEM0_TAKEN], gva_status[GVA_S_HEALTH_PACKS]); fails++;
        } else printf("GVA_TEST PASS health pickup and inventory\n");
        gva_build_interactions();
        hi = gva_nearest_interaction(NULL);
        if (hi >= 0 && gva_interactions[hi].type == GVA_INTERACT_ITEM && gva_interactions[hi].id == GK_ITEM_HEALTH) {
            printf("GVA_TEST FAIL consumed health pickup remains\n"); fails++;
        }
        gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
        if (gva_status[0] != 75 || gva_status[GVA_S_HEALTH_PACKS] != 1) {
            printf("GVA_TEST FAIL health pickup repeats\n"); fails++;
        }
    }

    player.pos = (Vector3){gk_items[GK_ITEM_AMMO].pos.x, 1.7f, gk_items[GK_ITEM_AMMO].pos.z};
    gva_build_interactions();
    int ai = gva_nearest_interaction(NULL);
    if (ai < 0 || gva_interactions[ai].type != GVA_INTERACT_ITEM || gva_interactions[ai].id != GK_ITEM_AMMO) {
        printf("GVA_TEST FAIL ammo pickup proximity\n"); fails++;
    } else {
        gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
        if (gva_status[1] != 32 || gva_status[GVA_S_ITEM1_TAKEN] != 1 || gva_status[GVA_S_AMMO_PACKS] != 1) {
            printf("GVA_TEST FAIL ammo pickup ammo=%d taken=%d packs=%d\n",
                   gva_status[1], gva_status[GVA_S_ITEM1_TAKEN], gva_status[GVA_S_AMMO_PACKS]); fails++;
        } else printf("GVA_TEST PASS ammunition pickup and inventory\n");
        gva_build_interactions();
        ai = gva_nearest_interaction(NULL);
        if (ai >= 0 && gva_interactions[ai].type == GVA_INTERACT_ITEM && gva_interactions[ai].id == GK_ITEM_AMMO) {
            printf("GVA_TEST FAIL consumed ammo pickup remains\n"); fails++;
        }
    }

    player.pos = (Vector3){gk_items[GK_ITEM_MED].pos.x, 1.7f, gk_items[GK_ITEM_MED].pos.z};
    gva_build_interactions();
    int mi = gva_nearest_interaction(NULL);
    if (mi < 0 || gva_interactions[mi].type != GVA_INTERACT_ITEM || gva_interactions[mi].id != GK_ITEM_MED) {
        printf("GVA_TEST FAIL medical station proximity\n"); fails++;
    } else {
        if (gva_test_set_player(50, 24) != 0) return 2;
        gva_build_interactions();
        gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
        if (gva_status[0] != 80 || gva_status[GVA_S_MED_USES] != 1) {
            printf("GVA_TEST FAIL medical heal hp=%d uses=%d\n", gva_status[0], gva_status[GVA_S_MED_USES]); fails++;
        }
        gva_build_interactions();
        gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
        if (gva_status[0] != 100 || gva_status[GVA_S_MED_USES] != 2) {
            printf("GVA_TEST FAIL medical cap hp=%d uses=%d\n", gva_status[0], gva_status[GVA_S_MED_USES]); fails++;
        }
        gva_build_interactions();
        gva_update_conditions(0, 0, 1, 0); if (gva_tick() != 0) return 2;
        if (gva_status[0] != 100 || gva_status[GVA_S_MED_USES] != 2) {
            printf("GVA_TEST FAIL medical full reuse\n"); fails++;
        } else printf("GVA_TEST PASS medical station heal cap\n");
    }

    /* At full health/ammo the pickups must not be offered or consumed. */
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    if (gva_test_set_player(100, 48) != 0) return 2;
    if (gva_tick() != 0) return 2;
    player.pos = (Vector3){gk_items[GK_ITEM_HEALTH].pos.x, 1.7f, gk_items[GK_ITEM_HEALTH].pos.z};
    gva_build_interactions();
    hi = gva_nearest_interaction(NULL);
    if (hi >= 0 && gva_interactions[hi].type == GVA_INTERACT_ITEM &&
        gva_interactions[hi].id == GK_ITEM_HEALTH) {
        printf("GVA_TEST FAIL full-health pickup offered\n"); fails++;
    } else printf("GVA_TEST PASS full-health pickup suppressed\n");
    player.pos = (Vector3){gk_items[GK_ITEM_AMMO].pos.x, 1.7f, gk_items[GK_ITEM_AMMO].pos.z};
    gva_build_interactions();
    ai = gva_nearest_interaction(NULL);
    if (ai >= 0 && gva_interactions[ai].type == GVA_INTERACT_ITEM &&
        gva_interactions[ai].id == GK_ITEM_AMMO) {
        printf("GVA_TEST FAIL full-ammo pickup offered\n"); fails++;
    } else printf("GVA_TEST PASS full-ammo pickup suppressed\n");

    if (gk_bindings[GK_ACT_PRIMARY_FIRE].key != KEY_SPACE ||
        gk_bindings[GK_ACT_ALT_FIRE].mouse != MOUSE_BUTTON_LEFT ||
        gk_bindings[GK_ACT_FORWARD].key != KEY_W ||
        gk_bindings[GK_ACT_BACK].key != KEY_S ||
        gk_bindings[GK_ACT_LEFT].key != KEY_A ||
        gk_bindings[GK_ACT_RIGHT].key != KEY_D ||
        gk_bindings[GK_ACT_TURN_LEFT].key != KEY_LEFT ||
        gk_bindings[GK_ACT_TURN_RIGHT].key != KEY_RIGHT ||
        gk_bindings[GK_ACT_LOOK_UP].key != KEY_UP ||
        gk_bindings[GK_ACT_LOOK_DOWN].key != KEY_DOWN ||
        gk_bindings[GK_ACT_INTERACT].key != KEY_E ||
        gk_bindings[GK_ACT_RESTART].key != KEY_R ||
        gk_bindings[GK_ACT_CREDITS].key != KEY_C ||
        gk_bindings[GK_ACT_MUSIC].key != KEY_M ||
        gk_bindings[GK_ACT_DIAG].key != KEY_F3 ||
        gk_bindings[GK_ACT_EXIT].key != KEY_ESCAPE) {
        printf("GVA_TEST FAIL action input mapping\n"); fails++;
    } else printf("GVA_TEST PASS action input mapping\n");

    {
        float y = 0.0f, p = 0.0f;
        gva_apply_look(&y, &p, 0.5f, 0, 1, 0, 0, 0, 0, 0);
        float half_turn = y;
        gva_apply_look(&y, &p, 0.5f, 0, 1, 0, 0, 0, 0, 0);
        if (fabsf(half_turn - gk_turn_speed_deg_s * 0.5f) > 0.01f ||
            fabsf(y - gk_turn_speed_deg_s) > 0.01f) {
            printf("GVA_TEST FAIL keyboard turn speed %.3f %.3f\n", half_turn, y); fails++;
        } else printf("GVA_TEST PASS keyboard turn frame-independent\n");
        y = 0.0f; p = 0.0f;
        gva_apply_look(&y, &p, 1.0f, 1, 1, 0, 0, 100, 100, 0);
        if (fabsf(y) > 0.001f || fabsf(p) > 0.001f) {
            printf("GVA_TEST FAIL keyboard turn conflicted with mouse\n"); fails++;
        } else printf("GVA_TEST PASS keyboard turn ignores mouse delta\n");
        y = 0.0f; p = 0.0f;
        gva_apply_look(&y, &p, 1.0f, 0, 0, 1, 1, 0, 0, 0);
        if (fabsf(p) > 0.001f) { printf("GVA_TEST FAIL pitch cancel\n"); fails++; }
        else printf("GVA_TEST PASS look up/down cancel\n");
        y = 0.0f; p = 0.0f;
        gva_apply_look(&y, &p, 0.5f, 0, 0, 1, 0, 0, 0, 0);
        if (fabsf(p - gk_look_speed_deg_s * 0.5f) > 0.01f) {
            printf("GVA_TEST FAIL keyboard pitch speed %.3f\n", p); fails++;
        } else printf("GVA_TEST PASS keyboard pitch speed\n");
        float dx, dz;
        gva_apply_look(&y, &p, 0.5f, 0, 1, 0, 0, 0, 0, 0);
        gva_move_vector(y, 1, 0, 0, 1, &dx, &dz);
        if (fabsf(sqrtf(dx*dx + dz*dz) - 1.0f) > 0.001f || fabsf(dx) < 0.1f) {
            printf("GVA_TEST FAIL diagonal movement while turning\n"); fails++;
        } else printf("GVA_TEST PASS diagonal movement while turning\n");
    }
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){gva_spawn_alien.x + 2.8f, 1.7f, gva_spawn_alien.z};
    player.yaw = 238.0f; player.pitch = -3.0f;
    for (int i = 0; i < 240 && player.yaw < 269.8f; i++)
        gva_apply_look(&player.yaw, &player.pitch, 1.0f/60.0f, 0, 1, 0, 0, 0, 0, 0);
    if (!gva_hit_alien() || gva_shot_target != 0) {
        printf("GVA_TEST FAIL keyboard-only aim/fire target=%d\n", gva_shot_target); fails++;
    } else printf("GVA_TEST PASS keyboard-only aim/fire\n");

    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    if (gva_status[0] != 100 || gva_status[1] != 24 ||
        gva_status[GVA_S_ITEM0_TAKEN] != 0 || gva_status[GVA_S_ITEM1_TAKEN] != 0 ||
        gva_status[GVA_S_HEALTH_PACKS] != 0 || gva_status[GVA_S_AMMO_PACKS] != 0 ||
        gva_status[GVA_S_MED_USES] != 0) {
        printf("GVA_TEST FAIL game-kit restart hp=%d ammo=%d items=%d%d packs=%d/%d med=%d\n",
               gva_status[0], gva_status[1], gva_status[GVA_S_ITEM0_TAKEN],
               gva_status[GVA_S_ITEM1_TAKEN], gva_status[GVA_S_HEALTH_PACKS],
               gva_status[GVA_S_AMMO_PACKS], gva_status[GVA_S_MED_USES]); fails++;
    } else printf("GVA_TEST PASS game-kit restart restores items\n");

    long loader0 = (long)M[GC_LOADER_HP];
    for (int i = 0; i < 1000; i++) if (gva_tick() != 0) return 2;
    long loader1 = (long)M[GC_LOADER_HP];
    printf("GVA_TEST loader=%ld->%ld heap=%ld result=%d\n", loader0, loader1, r0_s1_heap_high(), gva_status[6]);
    if (loader0 != loader1) { printf("GVA_TEST FAIL loader growth\n"); fails++; }
    else printf("GVA_TEST PASS loader stable\n");
    int64_t bt0 = now_ns();
    for (int i = 0; i < 10000; i++) if (gva_tick() != 0) return 2;
    int64_t bt1 = now_ns();
    printf("GVA_BENCH tick_ns_avg=%.1f\n", (double)(bt1 - bt0) / 10000.0);
    volatile int sink = 0;
    int64_t ct0 = now_ns();
    for (int i = 0; i < 100000; i++) sink += world_point_in_walkable((float)(i % 31), (float)(i % 37));
    int64_t ct1 = now_ns();
    printf("GVA_BENCH collision_ns_avg=%.1f sink=%d\n", (double)(ct1 - ct0) / 100000.0, sink);
    world_imported_cleanup(); material_cleanup(); world_free();
    printf("GVA_TEST %s\n", fails ? "FAILED" : "PASSED");
    return fails ? 1 : 0;
}

static int world_interactive(int rows, int cols, int seed, const char *arch) {
    int64_t t0 = now_ns();
    if ((arch ? world_prepare_arch(arch) : world_prepare(rows, cols, seed)) != 0) return 2;
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "Glon GCS-11 spacecraft surfaces");
    if (material_upload_all() != 0) return 2;
    world_imported_prepare();
    world_total_ms = (double)(now_ns() - t0) / 1e6;
    printf("WORLD_START arch=%s rooms=%d connections=%d components=%d objects=%d object_types=%d build=%.3f ingest=%.3f geom=%.3f material=%.3f object_build=%.3f object_ingest=%.3f total=%.3f host_bytes=%zu texture_bytes=%zu imported_texture_bytes=%d imported_load=%.3f loader=%ld heap=%ld gc=%ld\n",
           arch ? arch : "grid", world.nrooms, world.nconn, world.ncomp, world.nobj,
           gcs11_unique_object_types(), world_build_ms,
           world_ingest_ms, world_geom_ms, world_material_ms,
           world_object_build_ms, world_object_ingest_ms, world_total_ms,
           world_host_bytes, world_retained_bytes(), gcs11_imported_texture_bytes,
           gcs11_imported_load_ms, (long)M[GC_LOADER_HP],
           r0_s1_heap_high(), r0_s1_gc_count());
    SetTargetFPS(60);
    DisableCursor();
    while (!WindowShouldClose()) {
        update_camera_input(GetFrameTime());
        if (glon_update() != 0) break;
        BeginDrawing();
        ClearBackground((Color){10, 14, 18, 255});
        Camera3D c = camera_from_player(1280.0f / 720.0f);
        int room = world_room_at(player.pos.x, player.pos.z);
        draw_scene(c);
        DrawText("GLON GCS-11  SPACECRAFT SURFACES", 20, 20, 20, (Color){220,230,235,255});
        DrawText(TextFormat("WASD move  mouse look  ESC exit | rooms %d  portals %d  room %d  Glon %.3f ms",
                            world.nrooms, world.nconn, room, last_glon_ms), 20, 48, 18,
                 (Color){170,190,200,255});
        DrawText(TextFormat("FPS %.1f  boxes %d  triangles %d  route %d",
                            GetFPS(), world_stat_boxes, world_stat_triangles, world_route_len),
                 20, 72, 18, (Color){150,180,190,255});
        EndDrawing();
        world_stat_boxes = world_stat_triangles = 0;
        world_stat_object_parts = world_stat_objects = 0;
        world_stat_imported_instances = 0;
    }
    world_imported_cleanup();
    material_cleanup();
    world_free();
    CloseWindow();
    return 0;
}

static int world_bench(int rows, int cols, int seed, const char *arch, int frames, int walk) {
    int64_t t0 = now_ns();
    if ((arch ? world_prepare_arch(arch) : world_prepare(rows, cols, seed)) != 0) return 2;
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "Glon GCS-11 benchmark");
    if (material_upload_all() != 0) return 2;
    world_imported_prepare();
    world_total_ms = (double)(now_ns() - t0) / 1e6;
    SetTargetFPS(0);
    DisableCursor();
    Vector3 *pts = (Vector3 *)malloc((size_t)(world_route_len * 2 + 2) * sizeof *pts);
    int npts = world_route_points(pts, world_route_len * 2 + 2);
    double *ft = (double *)malloc((size_t)frames * sizeof *ft);
    int n = 0;
    double draw_total = 0.0;
    long boxes_total = 0, tris_total = 0, obj_parts_total = 0, obj_total = 0;
    long imported_total = 0;
    for (int i = 0; i < frames; i++) {
        if (walk && npts > 1) {
            float t = (float)i / (float)(frames > 1 ? frames - 1 : 1);
            int seg = (int)(t * (float)(npts - 1));
            if (seg >= npts - 1) seg = npts - 2;
            float lt = t * (float)(npts - 1) - (float)seg;
            Vector3 a = pts[seg], b = pts[seg + 1];
            player.pos = (Vector3){a.x + (b.x - a.x) * lt, a.y, a.z + (b.z - a.z) * lt};
            player.yaw = atan2f(b.x - a.x, -(b.z - a.z)) * RAD2DEG;
        } else {
            player.pos = (Vector3){spawn_x, spawn_y, spawn_z};
            player.yaw = (float)spawn_yaw;
        }
        world_stat_boxes = world_stat_triangles = 0;
        world_stat_object_parts = world_stat_objects = 0;
        world_stat_imported_instances = 0;
        int64_t a = now_ns();
        if (glon_update() != 0) break;
        draw_total += 0.0;
        BeginDrawing();
        ClearBackground((Color){10, 14, 18, 255});
        Camera3D c = camera_from_player(1280.0f / 720.0f);
        draw_scene(c);
        EndDrawing();
        int64_t b = now_ns();
        boxes_total += world_stat_boxes;
        tris_total += world_stat_triangles;
        obj_parts_total += world_stat_object_parts;
        obj_total += world_stat_objects;
        imported_total += world_stat_imported_instances;
        ft[n++] = (double)(b - a) / 1e6;
        (void)draw_total;
    }
    int rooms = world.nrooms, conns = world.nconn;
    int objects = world.nobj, object_types = gcs11_unique_object_types();
    size_t object_host_bytes = (size_t)objects * sizeof(WorldObject);
    size_t host_bytes = world_host_bytes, texture_bytes = world_retained_bytes();
    int imported_ready = gcs11_imported_ready;
    int imported_texture_bytes = gcs11_imported_texture_bytes;
    double imported_load_ms = gcs11_imported_load_ms;
    int imported_vertices = gcs11_imported_vertices;
    int imported_triangles = gcs11_imported_triangles;
    double bms = world_build_ms, ims = world_ingest_ms, gms = world_geom_ms, mms = world_material_ms, tms = world_total_ms;
    long loader = (long)M[GC_LOADER_HP], heap = r0_s1_heap_high(), gc = r0_s1_gc_count();
    world_imported_cleanup();
    material_cleanup();
    world_free();
    CloseWindow();
    for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) if (ft[j] < ft[i]) {
        double tmp = ft[i]; ft[i] = ft[j]; ft[j] = tmp;
    }
    double sum = 0; for (int i = 0; i < n; i++) sum += ft[i];
    double p95 = n ? ft[(int)(n * 0.95)] : 0;
    printf("WORLD_BENCH mode=%s rooms=%d conns=%d objects=%d object_defs=%d object_types=%d n=%d avg=%.3f p95=%.3f fps=%.1f boxes_avg=%.1f triangles_avg=%.1f object_parts_avg=%.1f object_instances_avg=%.1f imported_instances_avg=%.1f startup=%.3f build=%.3f ingest=%.3f geom=%.3f material=%.3f object_build=%.3f object_ingest=%.3f host_bytes=%zu object_host_bytes=%zu texture_bytes=%zu imported_ready=%d imported_vertices=%d imported_triangles=%d imported_texture_bytes=%d imported_load_ms=%.3f loader=%ld heap=%ld gc=%ld\n",
           walk ? "traversal" : "stationary", rooms, conns, objects,
           GCS11_OBJECT_DEFS, object_types, n,
           n ? sum / n : 0, p95, n && sum > 0 ? 1000.0 * n / sum : 0,
           n ? (double)boxes_total / n : 0, n ? (double)tris_total / n : 0,
           n ? (double)obj_parts_total / n : 0, n ? (double)obj_total / n : 0,
           n ? (double)imported_total / n : 0,
           tms, bms, ims, gms, mms, world_object_build_ms, world_object_ingest_ms,
           host_bytes, object_host_bytes, texture_bytes,
           imported_ready, imported_vertices, imported_triangles,
           imported_texture_bytes, imported_load_ms, loader, heap, gc);
    free(pts); free(ft);
    return 0;
}

static int world_mutate_fails(cell block, int index, cell value) {
    cell p = r0_untag(block);
    cell old = M[p + BLK_DATA + index];
    M[p + BLK_DATA + index] = value;
    int bad = world_ingest(block);
    M[p + BLK_DATA + index] = old;
    if (!bad) {
        if (world_ingest(block) != 0) { fprintf(stderr, "world: could not restore valid descriptor\n"); exit(2); }
        return 0;
    }
    return 1;
}

static int world_test(void) {
    world_load_glon();
    const int sizes[3][3] = {{1,1,42},{2,5,42},{10,10,42}};
    const char *names[3] = {"1","10","100"};
    for (int k = 0; k < 3; k++) {
        char src[128];
        snprintf(src, sizeof src, "[ world/build-grid %d %d %d ]", sizes[k][0], sizes[k][1], sizes[k][2]);
        cell cmd = parse_source(src, "world test command");
        if (world_build(cmd) != 0) return 1;
        world_apply();
        printf("WORLD_TEST %s rooms=%d conns=%d comps=%d route=%d host_bytes=%zu build=%.3f ingest=%.3f geom=%.3f loader=%ld heap=%ld gc=%ld reclaimed=%ld\n",
               names[k], world.nrooms, world.nconn, world.ncomp, world_route_len,
               world_host_bytes, world_build_ms, world_ingest_ms, world_geom_ms,
               (long)M[GC_LOADER_HP], r0_s1_heap_high(), r0_s1_gc_count(),
               r0_s1_gc_reclaimed());
        int ok = 1;
        for (int i = 0; i < world.nrooms; i++)
            if (!world_point_in_walkable(world.rooms[i].x, world.rooms[i].z)) ok = 0;
        for (int i = 0; i < world.nconn; i++)
            if (!world_point_in_walkable(world.conns[i].x, world.conns[i].z)) ok = 0;
        if (!ok) { printf("WORLD_TEST %s collision/path FAIL\n", names[k]); return 1; }
        if (!world_walk_route()) { printf("WORLD_TEST %s navigation FAIL\n", names[k]); return 1; }
        if (k == 2) {
            volatile int sink = 0;
            int64_t c0 = now_ns();
            for (int q = 0; q < 100000; q++)
                sink += world_point_in_walkable((float)(q % 137), (float)(q % 149));
            int64_t c1 = now_ns();
            printf("WORLD_TEST 100 collision_ns_per_query=%.1f sink=%d\n",
                   (double)(c1 - c0) / 100000.0, sink);
        }
        printf("WORLD_TEST %s collision/path PASS navigation PASS\n", names[k]);
        world_free();
    }

    /* Malformed descriptors: each mutation must be rejected. */
    cell cmd = parse_source("[ world/build-grid 2 5 42 ]", "world malformed command");
    cell block = world_make_block(cmd);
    if (block == R0_NONE || world_ingest(block) != 0) return 1;
    cell p = r0_untag(block);
    int base_conn = 11 + 10 * 7;
    int base_comp = base_conn + 13 * 7;
    int bad = 0;
    if (!world_mutate_fails(block, 3, 0)) { printf("FAIL bad nrooms accepted\n"); bad++; }
    if (!world_mutate_fails(block, 6, 16 * 10)) { printf("FAIL bad spawn room accepted\n"); bad++; }
    if (!world_mutate_fails(block, 11 + 3, 0)) { printf("FAIL bad room width accepted\n"); bad++; }
    if (!world_mutate_fails(block, 11 + 6, 16 * 8)) { printf("FAIL bad palette accepted\n"); bad++; }
    if (!world_mutate_fails(block, base_conn + 1, 16 * 99)) { printf("FAIL bad connection ref accepted\n"); bad++; }
    if (!world_mutate_fails(block, base_comp + 2, 16 * 99)) { printf("FAIL bad component room accepted\n"); bad++; }
    if (bad) return 1;
    printf("WORLD_TEST malformed descriptors PASS (6 mutations rejected)\n");
    long free0 = r0_s1_gc_free_cells();
    if (world_collect_block) run_block(world_collect_block, "world test collect");
    printf("WORLD_TEST descriptor_reclaim free=%ld->%ld reclaimed=%ld\n",
           free0, r0_s1_gc_free_cells(), r0_s1_gc_reclaimed());
    world_free();

    /* Repeated construction must not grow host or managed storage. */
    cell soak = parse_source("[ world/build-grid 10 10 42 ]", "world soak command");
    size_t max_bytes = 0;
    for (int i = 0; i < 10; i++) {
        if (world_build(soak) != 0) return 1;
        if (world_host_bytes > max_bytes) max_bytes = world_host_bytes;
        world_free();
    }
    printf("WORLD_TEST soak PASS iterations=10 max_host_bytes=%zu heap=%ld gc=%ld\n",
           max_bytes, r0_s1_heap_high(), r0_s1_gc_count());
    (void)p;
    printf("WORLD_TEST ALL PASS\n");
    return 0;
}

static void world_shot_frame(const char *name, const char *title,
                             int room, float ox, float oz,
                             float yaw, float pitch) {
    if (room < 0 || room >= world.nrooms) room = 0;
    WorldRoom *r = &world.rooms[room];
    player.pos = (Vector3){r->x + ox, 1.70f, r->z + oz};
    player.yaw = yaw;
    player.pitch = pitch;
    shot_frame(name, title);
}

static int world_shots(const char *arch, const char *dir) {
    if (world_prepare_arch(arch) != 0) return 2;
    if (chdir(dir) != 0) {
        fprintf(stderr, "glon-gcs11: cannot chdir %s\n", dir);
        return 2;
    }
    SetConfigFlags(FLAG_MSAA_4X_HINT | FLAG_WINDOW_RESIZABLE);
    InitWindow(1280, 720, "Glon GCS-11 spacecraft surfaces");
    if (material_upload_all() != 0) return 2;
    world_imported_prepare();
    SetTargetFPS(60);
    DisableCursor();
    for (int i = 0; i < 2; i++) {
        BeginDrawing();
        ClearBackground((Color){12, 16, 20, 255});
        EndDrawing();
    }

    int bridge = 0;
    int medical = world.nrooms > 1 ? 1 : bridge;
    int lab = world.nrooms > 3 ? 3 : bridge;
    int engineering = world.nrooms > 4 ? 4 : bridge;
    int crew = world.nrooms > 6 ? 6 : medical;

    world_shot_frame("00-bridge.png", "Bridge - off-white panels, recessed seams",
                     bridge, 0.0f, 2.6f, 8.0f, -3.0f);
    world_shot_frame("01-bridge-corner.png", "Bridge - floor, trim and ceiling illumination",
                     bridge, 4.6f, 3.2f, 315.0f, -6.0f);
    world_shot_frame("02-medical.png", "Medical bay - light grey clinical surfaces",
                     medical, 0.0f, 2.2f, 0.0f, -2.0f);
    world_shot_frame("03-laboratory.png", "Laboratory - neutral panel field",
                     lab, 0.0f, 2.4f, 90.0f, -2.0f);
    world_shot_frame("04-engineering.png", "Engineering - cool-grey utility finish and vent",
                     engineering, 0.0f, 2.4f, 45.0f, -2.0f);
    world_shot_frame("05-crew.png", "Crew quarters - restrained trim",
                     crew, 0.0f, 2.2f, 180.0f, -2.0f);
    world_shot_frame("06-access-panel.png", "Removable access panel and metallic trim",
                     crew, 0.6f, -0.83f, 90.0f, -4.0f);
    world_shot_frame("07-ceiling.png", "Integrated ceiling illumination",
                     bridge, 0.0f, 1.0f, 20.0f, 62.0f);
    world_shot_frame("08-floor.png", "Dark non-slip flooring",
                     bridge, 0.0f, 1.0f, 0.0f, -62.0f);
    world_shot_frame("09-portal.png", "Open portal frame and corridor",
                     bridge, -4.9f, 0.0f, 270.0f, -3.0f);

    if (world.nobj > 0) {
        world_shot_frame("10-console.png", "Computer console with display screen",
                         bridge, -2.6f, -0.2f, 0.0f, -8.0f);
        world_shot_frame("11-bridge-objects.png", "Bridge stations, chairs and desk",
                         bridge, 0.0f, 3.6f, 0.0f, -6.0f);
        world_shot_frame("12-medical-objects.png", "Medical examination table and cabinets",
                         medical, 0.0f, 1.8f, 270.0f, -6.0f);
        world_shot_frame("13-laboratory-objects.png", "Laboratory desk, console and chair",
                         lab, 0.0f, 2.0f, 0.0f, -6.0f);
        world_shot_frame("14-storage-objects.png", "Storage lockers and cargo crates",
                         world.nrooms > 2 ? 2 : bridge, 0.0f, 0.0f, 0.0f, -5.0f);
        world_shot_frame("15-cargo-objects.png", "Industrial cargo bay - entrance view",
                         world.nrooms > 5 ? 5 : bridge, -4.2f, 0.0f, 90.0f, -3.0f);
        world_shot_frame("22-cargo-structure.png", "Industrial cargo bay - ribs, beams and service runs",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, 0.0f, 135.0f, -2.0f);
        world_shot_frame("23-cargo-machinery.png", "Industrial cargo bay - machinery and hazard zone",
                         world.nrooms > 5 ? 5 : bridge, -3.2f, 0.2f, 180.0f, -5.0f);
        world_shot_frame("24-cargo-crates.png", "Industrial cargo bay - cargo stacks and rack",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, 0.2f, 180.0f, -5.0f);
        world_shot_frame("25-cargo-equipment.png", "Industrial cargo bay - containers and equipment",
                         world.nrooms > 5 ? 5 : bridge, -2.5f, -2.0f, 270.0f, -4.0f);
        world_shot_frame("26-cargo-transition.png", "Clean corridor into industrial cargo bay",
                         world.nrooms > 5 ? 5 : bridge, -7.0f, 0.0f, 90.0f, -2.0f);
        world_shot_frame("27-cargo-ceiling.png", "Industrial cargo bay - service runs and lighting",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, 0.0f, 35.0f, 45.0f);
        world_shot_frame("28-cargo-hazard.png", "Industrial cargo bay - floor hazard markings",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, 0.3f, 180.0f, -35.0f);
        world_shot_frame("29-cargo-bulkhead.png", "Industrial cargo bay - bulkhead panels",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, 0.0f, 90.0f, 0.0f);
        world_shot_frame("30-cargo-service.png", "Industrial cargo bay - pipes and overhead service runs",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, -2.0f, 0.0f, 25.0f);
        world_shot_frame("31-cargo-racks.png", "Industrial cargo bay - racks and containers",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, 1.5f, 180.0f, -5.0f);
        world_shot_frame("32-cargo-indicator.png", "Industrial cargo bay - machinery and indicator",
                         world.nrooms > 5 ? 5 : bridge, 2.0f, -1.6f, 0.0f, -7.0f);
        world_shot_frame("33-cargo-floor.png", "Industrial cargo bay - floor grilles and hazard markings",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, 0.0f, 180.0f, -35.0f);
        world_shot_frame("34-simple-cabinet.png", "Simple cabinet with functional face",
                         world.nrooms > 5 ? 5 : bridge, -2.5f, -2.0f, 270.0f, -4.0f);
        world_shot_frame("35-simple-machinery.png", "Simple machinery with functional face",
                         world.nrooms > 5 ? 5 : bridge, -3.2f, 0.2f, 180.0f, -5.0f);
        world_shot_frame("36-simple-console.png", "Simple console with functional face",
                         world.nrooms > 5 ? 5 : bridge, 0.0f, -2.0f, 0.0f, -5.0f);
        world_shot_frame("16-crew-objects.png", "Crew beds, desk and locker",
                         crew, 0.0f, -2.0f, 180.0f, -6.0f);
        world_shot_frame("17-engineering-objects.png", "Machinery units",
                         engineering, 0.0f, 1.5f, 0.0f, -6.0f);
        world_shot_frame("18-screen-close.png", "Wall display screen",
                         bridge, 4.0f, -2.0f, 0.0f, 0.0f);
        world_shot_frame("19-machinery-close.png", "Machinery unit close-up",
                         engineering, -2.7f, -0.8f, 0.0f, -8.0f);
        world_shot_frame("20-bed.png", "Crew bed",
                         crew, -3.0f, -0.3f, 0.0f, -10.0f);
        world_shot_frame("21-imported-console.png", "Imported Kenney computer-system console",
                         bridge, 2.6f, 0.6f, 0.0f, -6.0f);
    }

    world_imported_cleanup();
    material_cleanup();
    world_free();
    CloseWindow();
    printf("WORLD shots written to %s\n", dir);
    return 0;
}

static int world_render_diagnostic(const char *arch, const char *dir) {
    if (world_prepare_arch(arch) != 0) return 2;
    if (chdir(dir) != 0) {
        fprintf(stderr, "glon-gcs11: cannot chdir %s\n", dir);
        return 2;
    }
    SetConfigFlags(FLAG_MSAA_4X_HINT | FLAG_WINDOW_RESIZABLE);
    InitWindow(1280, 720, "Glon GCS-11 render diagnostic");
    if (material_upload_all() != 0) return 2;
    world_imported_prepare();

    const char *vendor = (const char *)glGetString(GL_VENDOR);
    const char *renderer = (const char *)glGetString(GL_RENDERER);
    const char *version = (const char *)glGetString(GL_VERSION);
    int depth_bits = 0;
    glGetIntegerv(GL_DEPTH_BITS, &depth_bits);
    printf("RENDER_DIAG gl_vendor=%s gl_renderer=%s gl_version=%s depth_bits=%d raylib_near=%.3f raylib_far=%.3f projection_near=%.3f projection_far=%.3f\n",
           vendor ? vendor : "?", renderer ? renderer : "?", version ? version : "?",
           depth_bits, rlGetCullDistanceNear(), rlGetCullDistanceFar(),
           (double)GCS11_PROJECTION_NEAR, (double)GCS11_PROJECTION_FAR);
    printf("OBJECT_RENDER object_uv_repeat=%.3f object_parts=procedural_boxes_cylinders_spheres imported_model=type10\n",
           (double)GCS11_OBJECT_UV_REPEAT);

    world_set_palette(0);
    for (int surf = 0; surf < 8; surf++) {
        Texture2D *t = material_surface_texture(surf);
        printf("SURFACE surface=%d tex_id=%u size=%dx%d repeat=%.3f bound=%s\n",
               surf, t ? t->id : 0u, t ? t->width : 0, t ? t->height : 0,
               (double)material_surface_repeat(surf), t ? "yes" : "no");
    }
    for (int f = 0; f < 6; f++) {
        const ObjectFinish *fin = &gcs11_finishes[f];
        printf("FINISH finish=%d body_surface=%d trim_surface=%d accent_surface=%d\n",
               f, fin->body, fin->trim, fin->accent);
    }
    for (int p = 0; p <= 3; p++) {
        world_set_palette(p);
        printf("PALETTE p=%d wall=%d panel=%d ceiling=%d floor=%d door=%d trim=%d vent=%d\n",
               p, active_surf_wall, active_surf_panel, active_surf_ceiling,
               active_surf_floor, active_surf_door, active_surf_trim,
               active_surf_vent);
    }
    printf("MATERIAL_REUSE unique_oktg_graphs=11 palettes=4 clean=3 industrial=1 shared=1\n");
    printf("MATERIAL_BUDGET openktg_retained=%zu imported_texture=%d total=%zu graph_cap=%d\n",
           world_retained_bytes(), gcs11_imported_texture_bytes,
           world_retained_bytes() + (size_t)gcs11_imported_texture_bytes,
           OKTG_MAX_GRAPHS);
    int cargo_room = -1;
    for (int i = 0; i < world.nrooms; i++)
        if (world.rooms[i].palette == 3) { cargo_room = i; break; }
    if (cargo_room >= 0) {
        WorldLightSet cls;
        room_light_set(&world.rooms[cargo_room], &cls);
        world_light_build_occluders(&world.rooms[cargo_room], &cls);
        printf("LIGHTING_PROFILE room=%d industrial_materials=%d industrial_lighting=%d lights=%d fixture_lights=%d occluders=%d floor_grid=12x12 ambient=%.2f,%.2f,%.2f spec=%.2f\n",
               cargo_room, gcs11_industrial_materials_enabled(),
               gcs11_industrial_lighting_enabled(), cls.n, cls.fixture_lights,
               cls.occluder_count, (double)cls.ambient_r, (double)cls.ambient_g,
               (double)cls.ambient_b, (double)cls.spec);
    }
    world_set_palette(0);
    printf("PROJECTION raylib_default_near=0.010 raylib_default_far=1000.000 applied_near=%.3f applied_far=%.3f\n",
           (double)GCS11_PROJECTION_NEAR, (double)GCS11_PROJECTION_FAR);

    object_audit_all();

    if (world.nrooms > 0) {
        WorldRoom *r = &world.rooms[0];
        player.pos = (Vector3){r->x + 4.2f, 1.70f, r->z + 0.0f};
        player.yaw = -32.0f; player.pitch = -4.0f;
        shot_frame("diag-stationary.png", "diagnostic - stationary camera");
        player.pos.x += 0.4f; player.pos.z += 0.3f;
        player.yaw = -34.0f;
        shot_frame("diag-moved.png", "diagnostic - moved camera");
    }

    world_imported_cleanup();
    material_cleanup();
    world_free();
    CloseWindow();
    return 0;
}

static int world_model_bench(int frames) {
    SceneConfig cfg;
    if (scene_parse(world_material_path(), &cfg) != 0) return 2;
    if (material_prepare(&cfg) != 0) return 2;
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "Glon GCS-11 model benchmark");
    if (material_upload_all() != 0) return 2;
    gcs11_imported_force = 1;
    if (world_imported_prepare() != 0) return 2;
    world_set_palette(0);
    WorldLightSet ls;
    ls.n = 3;
    ls.p[0] = (Vector3){-2.0f, 3.5f, 2.0f};
    ls.p[1] = (Vector3){2.0f, 3.5f, 2.0f};
    ls.p[2] = (Vector3){0.0f, 3.5f, -2.0f};
    Camera3D cam = {0};
    cam.position = (Vector3){0.0f, 4.5f, 11.0f};
    cam.target = (Vector3){0.0f, 0.6f, 0.0f};
    cam.up = (Vector3){0, 1, 0};
    cam.fovy = 70.0f;
    cam.projection = CAMERA_PERSPECTIVE;
    const int grid = 100;
    Vector3 pos[100];
    for (int i = 0; i < grid; i++)
        pos[i] = (Vector3){((float)(i % 10) - 4.5f) * 1.55f, 0.0f,
                           ((float)(i / 10) - 4.5f) * 1.55f};
    double imported_total = 0.0, procedural_total = 0.0;
    if (frames < 1) frames = 1;
    SetTargetFPS(0);
    DisableCursor();
    for (int f = 0; f < frames; f++) {
        int64_t a = now_ns();
        BeginDrawing();
        ClearBackground((Color){12, 16, 20, 255});
        begin_precise_mode3d(cam);
        for (int i = 0; i < grid; i++) {
            float s = gcs11_imported_norm_scale;
            float lx = -(gcs11_imported_bbox.min.x + gcs11_imported_bbox.max.x) * 0.5f * s;
            float lz = -(gcs11_imported_bbox.min.z + gcs11_imported_bbox.max.z) * 0.5f * s;
            DrawModelEx(gcs11_imported_console,
                        (Vector3){pos[i].x + lx, pos[i].y, pos[i].z + lz},
                        (Vector3){0, 1, 0}, 0.0f, (Vector3){s, s, s},
                        world_imported_tint(1));
        }
        EndMode3D();
        EndDrawing();
        int64_t b = now_ns();
        imported_total += (double)(b - a) / 1e6;

        a = now_ns();
        BeginDrawing();
        ClearBackground((Color){12, 16, 20, 255});
        begin_precise_mode3d(cam);
        for (int i = 0; i < grid; i++) {
            ObjCtx ctx;
            ctx.ls = &ls;
            ctx.ox = pos[i].x;
            ctx.oy = pos[i].y;
            ctx.oz = pos[i].z;
            ctx.scale = 1.0f;
            ctx.c = 1.0f;
            ctx.s = 0.0f;
            ctx.rot = 0;
            ctx.finish = 1;
            ctx.power = 1;
            ctx.type = 0;
            draw_console_parts(&ctx);
        }
        EndMode3D();
        EndDrawing();
        b = now_ns();
        procedural_total += (double)(b - a) / 1e6;
    }
    double imported_ms = imported_total / (double)frames;
    double procedural_ms = procedural_total / (double)frames;
    printf("MODEL_BENCH frames=%d instances=%d imported_avg_ms=%.3f procedural_avg_ms=%.3f imported_per_instance_us=%.2f procedural_per_instance_us=%.2f imported_tris=%d procedural_tris=%d imported_texture_bytes=%d procedural_texture_count=8 imported_load_ms=%.3f\n",
           frames, grid, imported_ms, procedural_ms,
           imported_ms * 1000.0 / (double)grid,
           procedural_ms * 1000.0 / (double)grid,
           gcs11_imported_triangles, 22 * 12,
           gcs11_imported_texture_bytes, gcs11_imported_load_ms);
    world_imported_cleanup();
    material_cleanup();
    CloseWindow();
    return 0;
}

static int interactive(void) {
    load_session();
    if (glon_reset() != 0) return 2;
    SetConfigFlags(FLAG_MSAA_4X_HINT);
    InitWindow(1280, 720, "Glon GCS-6 OpenKTG textures");
    if (material_upload_all() != 0) return 2;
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
    material_cleanup();
    CloseWindow();
    return 0;
}

static int gva_click_test(const char *arch) {
    setvbuf(stdout, NULL, _IONBF, 0);
    InitWindow(320, 200, "GVA click trace");
    gva_mode = 1;
    if (world_prepare_arch(arch) != 0) return 2;
    gva_load_assets();
    gva_audio_trace = 1;
    gva_update_conditions(0, 0, 0, 1); if (gva_tick() != 0) return 2;
    player.pos = (Vector3){gva_spawn_alien.x - 3.0f, 1.7f, gva_spawn_alien.z};
    player.yaw = 90.0f; player.pitch = 0.0f;
    dispatch_event("gva-pickup"); if (gva_tick() != 0) return 2;
    int prev_ammo = gva_status[1], prev_health = gva_status[0];
    int prev_state = gva_status[5], prev_result = gva_status[6], prev_door = gva_status[9];
    for (int k = 0; k < 4; k++) {
        int hit = gva_hit_alien();
        int before = hit ? gva_target_health(gva_shot_target) : 0;
        gva_update_conditions(1, hit, 0, 0); if (gva_tick() != 0) return 2;
        gva_shot.damage = hit ? before - gva_target_health(gva_shot_target) : 0;
        gva_audio_frame(prev_ammo, prev_health, prev_state, prev_result, prev_door);
        prev_ammo = gva_status[1]; prev_health = gva_status[0];
        prev_state = gva_status[5]; prev_result = gva_status[6]; prev_door = gva_status[9];
        printf("CLICK shot=%d target=%d damage=%d adult=%d a1=%d a2=%d\n",
               k, gva_shot_target, gva_shot.damage, gva_status[GVA_S_A_H(0)],
               gva_status[GVA_S_A_H(1)], gva_status[GVA_S_A_H(2)]);
    }
    /* No fire: a stale gva_shot.damage would retrigger impact every frame. */
    for (int k = 0; k < 6; k++) {
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        gva_shot.damage = 0;
        gva_audio_frame(prev_ammo, prev_health, prev_state, prev_result, prev_door);
        prev_ammo = gva_status[1]; prev_health = gva_status[0];
        prev_state = gva_status[5]; prev_result = gva_status[6]; prev_door = gva_status[9];
        printf("CLICK idle=%d shot_damage=%d adult=%d a1=%d a2=%d\n",
               k, gva_shot.damage, gva_status[GVA_S_A_H(0)],
               gva_status[GVA_S_A_H(1)], gva_status[GVA_S_A_H(2)]);
    }
    /* Hit a scuttler while it is alive; impact must be one event, not a loop. */
    player.pos = (Vector3){12.5f, 1.7f, -13.5f}; player.yaw = 0.0f; player.pitch = -55.0f;
    int shit = gva_hit_alien();
    int sbefore = shit ? gva_target_health(gva_shot_target) : 0;
    gva_update_conditions(1, shit, 0, 0); if (gva_tick() != 0) return 2;
    gva_shot.damage = shit ? sbefore - gva_target_health(gva_shot_target) : 0;
    gva_audio_frame(prev_ammo, prev_health, prev_state, prev_result, prev_door);
    printf("CLICK scuttler target=%d damage=%d a1=%d state=%d\n",
           gva_shot_target, gva_shot.damage, gva_status[GVA_S_A_H(1)],
           gva_status[GVA_S_A_S(1)]);
    prev_ammo = gva_status[1]; prev_health = gva_status[0];
    prev_state = gva_status[5]; prev_result = gva_status[6]; prev_door = gva_status[9];
    gva_shot.damage = 0;
    for (int k = 0; k < 3; k++) {
        gva_update_conditions(0, 0, 0, 0); if (gva_tick() != 0) return 2;
        gva_audio_frame(prev_ammo, prev_health, prev_state, prev_result, prev_door);
        prev_ammo = gva_status[1]; prev_health = gva_status[0];
        prev_state = gva_status[5]; prev_result = gva_status[6]; prev_door = gva_status[9];
    }
    gva_unload_assets();
    world_imported_cleanup(); material_cleanup(); world_free();
    CloseWindow();
    return 0;
}

static int gva_music_test(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    InitWindow(320, 200, "GVA music reference test");
    InitAudioDevice();
    if (!IsAudioDeviceReady()) { printf("GVA_MUSIC_TEST FAIL audio device\n"); return 1; }
    char path[4096];
    snprintf(path, sizeof path, "%s/experiments/gva-playable-encounter/assets/audio/music/ambient_loop.wav", root_dir);
    Music m = LoadMusicStream(path);
    if (m.frameCount <= 0) { printf("GVA_MUSIC_TEST FAIL load %s\n", path); CloseAudioDevice(); CloseWindow(); return 1; }
    m.looping = true;
    SetMusicVolume(m, 1.80f);
    PlayMusicStream(m);
    printf("GVA_MUSIC_TEST device=1 path=%s ready=1 volume=1.80 length=%.2f\n",
           path, GetMusicTimeLength(m));
    for (int i = 0; i < 90; i++) {
        UpdateMusicStream(m);
        BeginDrawing(); ClearBackground((Color){0,0,0,255}); EndDrawing();
    }
    printf("GVA_MUSIC_TEST playing=%d pos=%.2f/%.2f\n",
           IsMusicStreamPlaying(m), GetMusicTimePlayed(m), GetMusicTimeLength(m));
    int ok = IsMusicStreamPlaying(m) && GetMusicTimePlayed(m) > 0.0f;
    StopMusicStream(m); UnloadMusicStream(m); CloseAudioDevice(); CloseWindow();
    printf(ok ? "GVA_MUSIC_TEST PASSED\n" : "GVA_MUSIC_TEST FAILED\n");
    return ok ? 0 : 1;
}

int main(int argc, char **argv) {
    const char *root = getenv("GLON_ROOT");
    if (root && *root) root_dir = root;
    if (argc > 1 && strcmp(argv[1], "--gva-music-test") == 0)
        return gva_music_test();
    if (argc > 2 && strcmp(argv[1], "--gva-click-test") == 0)
        return gva_click_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--gva-e2e") == 0) {
        gva_mode = 1;
        return gva_e2e_test(argv[2]);
    }
    if (argc > 2 && strcmp(argv[1], "--gva-ray-test") == 0)
        return gva_ray_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--gva-multi-test") == 0)
        return gva_multi_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--gva-test") == 0) {
        gva_mode = 1;
        return gva_test(argv[2]);
    }
    if (argc > 2 && strcmp(argv[1], "--gva") == 0) {
        gva_mode = 1;
        return gva_interactive(argv[2]);
    }
    if (argc > 1 && strcmp(argv[1], "--test") == 0) return host_test();
    if (argc > 2 && strcmp(argv[1], "--scene-test") == 0) return scene_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--multi-test") == 0) return multi_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--material-test") == 0) return material_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--oktg-test") == 0) return oktg_test(argv[2]);
    if (argc > 1 && strcmp(argv[1], "--oktg-pixel-test") == 0) return oktg_pixel_test();
    if (argc > 3 && strcmp(argv[1], "--graph-dump") == 0) return graph_dump(argv[2], argv[3]);
    if (argc > 3 && strcmp(argv[1], "--oktg-dump") == 0) return oktg_dump(argv[2], argv[3]);
    if (argc > 2 && strcmp(argv[1], "--shots") == 0) return write_shots(argv[2]);
    if (argc >= 5 && strcmp(argv[1], "--grid") == 0)
        return world_interactive(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), NULL);
    if (argc >= 5 && strcmp(argv[1], "--grid-bench") == 0) {
        int frames = argc > 5 ? atoi(argv[5]) : 600;
        int walk = argc > 6 ? atoi(argv[6]) : 0;
        return world_bench(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), NULL, frames, walk);
    }
    if (argc > 1 && strcmp(argv[1], "--grid-test") == 0)
        return world_test();
    if (argc > 2 && strcmp(argv[1], "--arch") == 0)
        return world_interactive(0, 0, 0, argv[2]);
    if (argc > 3 && strcmp(argv[1], "--arch-shot") == 0)
        return world_shots(argv[2], argv[3]);
    if (argc > 3 && strcmp(argv[1], "--render-diagnostic") == 0)
        return world_render_diagnostic(argv[2], argv[3]);
    if (argc > 2 && strcmp(argv[1], "--model-bench") == 0)
        return world_model_bench(argc > 3 ? atoi(argv[3]) : 60);
    if (argc > 2 && strcmp(argv[1], "--object-test") == 0)
        return world_object_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--arch-test") == 0)
        return world_arch_test(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--arch-bench") == 0) {
        int frames = argc > 3 ? atoi(argv[3]) : 600;
        int walk = argc > 4 ? atoi(argv[4]) : 0;
        return world_bench(0, 0, 0, argv[2], frames, walk);
    }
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

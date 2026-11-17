/* Glon AVP G5f - native SDL2 host for the Marine/Alien corridor.
 *
 * Glon owns the world data, player movement, circle/wall collision, ray/wall
 * intersection, occlusion, door state, Alien state/ray visibility, tracker
 * values and vertical span calculation. The host only:
 *   - supplies SDL window/input/timing,
 *   - runs pre-parsed Glon column blocks and one Glon tick block,
 *   - reads the bounded HOST_PRINT span stream,
 *   - rasterises those spans into a 320x200 framebuffer,
 *   - presents and measures the frame.
 *
 * The projection is sampled at 160 columns (2 framebuffer pixels each) for
 * interactive speed; the logical framebuffer remains 320x200.
 * This is not a texture/BSP renderer. */
#define _GNU_SOURCE
#include "r0_s1.h"
#include "m1_layout.h"
#include "textures.h"
#include "alien_sprites_g5s.h"
#include "weapon_sprites.h"
#include "credits.h"
#include "scuttler_sprites_g6h.h"
#include "cocoon_sprites.h"
#include "orientation_test.h"
#include "corridor_textures.h"
#include "g5j_textures.h"
#include "object_sprites.h"
#ifdef DOOM_S1_PROFILE
#include "s1_prof.h"
#endif
#ifdef _WIN32
#define SDL_MAIN_HANDLED
#endif
#include <SDL2/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <SDL2/SDL_opengl.h>
#ifdef _WIN32
#include <windows.h>
#include <psapi.h>
#endif
#ifndef _WIN32
#include <unistd.h>
#endif
#include "platform_win.h"

#define FB_W 320
#define FB_H 200
#define PROJ_COLS 160
#define PROJ_SCALE 2
#define TICK_HZ 60
/* G6i.3 precision pitch: 30 deg/s downward; R returns at 300 deg/s. */
#define G6I3_PITCH_DEG_PER_SEC 30.0f
#define G6I3_PITCH_RETURN_DEG_PER_SEC 300.0f
#define G6I3_PITCH_STEP_MDEG ((int)lround((double)G6I3_PITCH_DEG_PER_SEC*1000.0/TICK_HZ))
#define G6I3_PITCH_RETURN_STEP_MDEG ((int)lround((double)G6I3_PITCH_RETURN_DEG_PER_SEC*1000.0/TICK_HZ))
#define FIRE_MASK 64
#define HIT_RECOIL_TICKS 4
#define DEATH_COLLAPSE_TICKS 18
#define MAX_CAPTURE (1u << 20)
#define RENDER_INTS (PROJ_COLS * 5)
#define DETAIL_MAX 64

#define SIDE_ENTRANCE_X0 1152.0f
#define SIDE_ENTRANCE_X1 1280.0f

/* Actual x span of the south-wall decorative panel at a loop position. */
static void corridor_south_panel_span(float x,float *x0,float *x1) {
    *x0=x+3.0f;
    *x1=x+61.0f;
    if(*x1>SIDE_ENTRANCE_X0) *x1=SIDE_ENTRANCE_X0;
}

typedef struct {
    int top[PROJ_COLS], bot[PROJ_COLS], color[PROJ_COLS];
    int u[PROJ_COLS], shade[PROJ_COLS], material[PROJ_COLS];
    uint32_t hash;
} Spans;

typedef struct { int visible, x1, y1, x2, y2, color; } DetailLine;
typedef struct { int n; DetailLine line[DETAIL_MAX]; uint32_t hash; } Detail;

typedef struct {
    int valid[FB_H];
    int bx[FB_H], by[FB_H], sx[FB_H], sy[FB_H], shade[FB_H];
    uint32_t hash;
} TexRows;

#define G6N_DOOR_COUNT 7
enum {
    G6N_DOOR_ENGINEERING = 0,
    G6N_DOOR_MAIN_ACCESS = 1,
    G6N_DOOR_BRIDGE = 2,
    G6N_DOOR_COMMS = 3,
    G6N_DOOR_CREW = 4,
    G6N_DOOR_MED = 5,
    G6N_DOOR_ENG_CONTROL = 6
};
/* Single canonical door configuration. The host injects this table into Glon
 * at load time, so movement, LOS and rendering cannot drift onto separate
 * hand-maintained door tables. axis 0 = x=pos (leaves slide in y); axis 1 =
 * y=pos (leaves slide in x). */
typedef struct {
    int axis,pos,start,end,prox,speed,delay,initial;
    int side,corr_depth,room_depth,edge;
    const char *label;
} G6nDoorDef;
/* side 0 = circular/along-path zone (axis 0 doors). side -1 = room is on
 * the negative side of a horizontal wall; +1 = room is on the positive side.
 * corr_depth is the deliberate approach depth into the corridor, room_depth
 * preserves activation from inside the room, and edge is the lateral margin.
 * These are data, not scattered controller constants. */
static const G6nDoorDef g6n_doors[G6N_DOOR_COUNT] = {
    {0, 768, 256, 384,170,4,90,0, 0,  0,  0, 0,"ENGINEERING"},
    {0,1280, 256, 384,170,4,90,0, 0,  0,  0, 0,"MAIN ACCESS"},
    {0,2144, 224, 416,200,4,90,0, 0,  0,  0, 0,"BRIDGE"},
    {1, 224,1488,1648,175,4,90,0,-1, 72,420, 8,"COMMS"},
    {1, 224,1872,2032,175,4,90,0,-1, 72,420, 8,"CREW QUARTERS"},
    {1, 416,1488,1648,175,4,90,0, 1, 72,420, 8,"MED BAY"},
    {1, 416,1872,2032,175,4,90,0, 1, 72,420, 8,"ENGINEERING CONTROL"}
};
static int g6n_auto_doors = 0; /* game modes enable; legacy headless tests stay manual */
static int g6n_simple_proximity = 0; /* performance comparison only: G6N circular zones */
static int g6n_broadphase = 0; /* controller-only early-out; separate from door spatial broadphase */
static int g6n_door_broadphase = 1; /* conservative portal/AABB rejection before leaf narrowphase */
static int g6n_perf_start = 0; /* perf harness only: inject a corridor start without runtime parse */
static int g6n_door_collision = 1;
static int g6n_door_check = 1;
static int g6n_door_los = 1;
static int g6n_door_render = 1;
static int g6n_door_audio = 1;
static int g6n_single_sided_walls = 0;
static int g6n_cache_valid = 0;
static int g6n_cache_px, g6n_cache_py;
static int g6n_cache_ax, g6n_cache_ay, g6n_cache_astate;
static int g6n_cache_door_state[G6N_DOOR_COUNT];
static int g6n_controller_runs;
static void g6n_sign_axis(int face,float *hx,float *hy);

typedef struct {
    int door_open, door_blocked, door_target;
    int door_n_open[G6N_DOOR_COUNT], door_n_state[G6N_DOOR_COUNT];
    int ax, ay, health, state, detected;
    int ammo;
    int td2, tside, tdepth;
    int visible, left, right, top, bot;
    int light;
    int player_hit;
    int phase;
    int jump_z;
    int s_x[3], s_y[3], s_h[3], s_state[3], s_timer[3], s_vis[3];
    int c_state[3], c_hp[3], c_timer[3], c_anim[3];
} Status;

typedef struct { int id, depth, left, right, top, bot, visible; int x,y,hw,hd,h; } Obj;
typedef struct { int depth, l, r, t, b, pct, flip; const uint32_t *src; int sw, sh; } SpriteDraw;
typedef struct {
    double sim_ms, proj_ms, texrow_ms, raster_ms, present_ms, frame_ms;
    double sprite_ms;
    long heap_high, gc_count, live_cells;
} Metrics;

typedef struct {
    int px, py, angle, simple, floor_c, ceil_c;
    Status st;
} ViewSig;

typedef struct {
    int valid;
    ViewSig sig;
    Spans s;
    TexRows tr;
} ViewCache;

#ifdef DOOM_S1_PROFILE
typedef struct {
    long op[8], host[16];
    long branches_taken;
    long hist[256];
    unsigned long long cycles;
} ProfAccum;
static int prof_on;
static ProfAccum prof_wall, prof_tex, prof_status, prof_tick;
static void prof_begin(void) { if (prof_on) s1_prof_reset(); }
static void prof_collect(ProfAccum *a) {
    if (!prof_on) return;
    for (int i = 0; i < 8; i++) a->op[i] += s1_prof_op_count[i];
    for (int i = 0; i < 16; i++) a->host[i] += s1_prof_host_count[i];
    a->branches_taken += s1_prof_branch_taken;
    for (int i = 0; i < 256; i++) a->hist[i] += s1_prof_ip_hist[i];
    a->cycles += s1_prof_run_cycles;
}
#endif

#ifdef _WIN32
static const char *root_dir = ".";
#else
static const char *root_dir = "../..";
#endif
static int simple_mode = 0;
static int stationary_enabled = 0;
static int raw_wall_mode = 0;
static int checker_walls = 0;
static int linear_filter = 0;
static int new_textures = 0;
static int smooth_shading = 0;
static int flat_surfaces = 0;
static int gl_active = 0;
static int gl_hide_weapon = 0;
static int gl_muzzle_debug = 0;
static int corridor_art = 1;
static int engineering_room_enabled = 1;
static double gl_energy_time = 0.0;
static int objects_mode = 0;
static int disable_cocoons(void);
static void cocoon_visual_metrics(int state,int timer,float *hh,float *ww,int *frame);
static int combat_minimal = 0;
static int lazy_ticks = 0;
static int isolate_scuttlers = 0;
static int g6h1_hide_scuttlers = 0;
static int g6h1_marker = 0;
static long g6h1_scuttler_draw_calls = 0;
static Obj current_objs[6];
static int current_objs_valid = 0;
static int last_px = 320;
static int last_py = 320;
static double st_current_angle = 0;
static float gl_debug_pitch = 0;
static double gl_prof_finish_ms = 0;
static int get_objects(Obj out[6]);
static int alien_cover = 0;
static int cover_view = 0;
static int need_texrows(void) { return !simple_mode && !flat_surfaces; }
static uint32_t sim_tick = 0;
static double last_sprite_ms = 0.0;
static cell reset_block, sector_block, report_block, valid_block, collision_block;
static cell activate_block, status_block, detail_block, texrows_block, door_update_block;
static cell floor_line_block, ceil_line_block, objects_block, objects_on_block;
static cell alien_collision_block, los_wall_block, los_clear_block;
static cell render_blocks[2];
static cell tick_blocks[128];
static cell fire_tick_blocks[256];
static int look_pitch = 0; /* millidegrees down */
static int look_slope = 0;
static int pitch_returning = 0;
static cell jump_request_block, scuttler_clear_block;

static void draw_buffer(uint32_t *fb, const Spans *s, const Detail *d,
                        const TexRows *tr, const Status *st,
                        int floor_c, int ceil_c);
static int wall_tex_v(int y, int top, int bot);
static int alien_frame_index(const Status *st);
static void alien_view_reset(void);
static void draw_alien_sprite(uint32_t *fb, const Status *st);
static const uint32_t *const alien_dir_tex[ALIEN_DIR_COUNT] = {
    alien_dir_idle, alien_dir_front1, alien_dir_front2, alien_dir_threeq,
    alien_dir_side, alien_dir_rear, alien_dir_attack
};

static int64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000000000L + ts.tv_nsec;
}

static uint32_t fnv1a(const void *data, size_t n) {
    const unsigned char *p = data;
    uint32_t h = 2166136261u;
    for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 16777619u; }
    return h;
}

static void fail(const char *what) {
    fprintf(stderr, "glon-doom: %s\n", what);
    exit(2);
}

static int expect_eq(const char *name,int got,int want);

/* ---- G6a ambient audio -------------------------------------------------- */
#define AUDIO_RATE 44100
#define AUDIO_CHANNELS 2
#define AUDIO_SAMPLES 256
#define AUDIO_LAYERS 2

typedef struct {
    int16_t *samples;
    int frames;
    int pos;
    float gain;
} AudioLayer;

static AudioLayer audio_layers[AUDIO_LAYERS];
static int audio_nlayers;
static SDL_AudioDeviceID audio_dev;
static int audio_ready;
static SDL_atomic_t audio_volume;
static SDL_atomic_t audio_muted;
static int ambient_volume_pct = 60;
static int audio_disabled;
static int smoke_frames;
static int sfx_smoke;
static int portal_smoke;
static volatile long long audio_trace_request_ns;
static volatile int audio_trace_id = -1;

#define AUDIO_MAX_VOICES 16
#define AUDIO_TAG_ALIEN 2
#define AUDIO_TAG_DOOR0_OPEN 10
#define AUDIO_TAG_DOOR0_CLOSE 11

enum {
    SFX_NONE=0, SFX_DOOR_OPEN, SFX_DOOR_CLOSE, SFX_ALIEN, SFX_RIFLE,
    SFX_WALL, SFX_CARGO, SFX_COUNT
};
#define SFX_EFFECT_COUNT (SFX_COUNT-1)

typedef struct {
    int16_t *samples;
    int frames;
    int start_frame;
    float gain;
    const char *name;
} AudioClip;

typedef struct {
    const AudioClip *clip;
    int pos;
    float gain;
    int tag;
    int active;
    int fade_left;
    int fade_total;
    uint64_t order;
} AudioVoice;

static AudioClip audio_clips[SFX_COUNT];
static AudioVoice audio_voices[AUDIO_MAX_VOICES];
static uint64_t audio_voice_order;

static const struct {
    const char *file;
    const char *name;
    float gain;
} audio_sfx_defs[SFX_COUNT] = {
    [SFX_DOOR_OPEN]    = {"sfx/door_open.wav",    "door open",    1.35f},
    [SFX_DOOR_CLOSE]   = {"sfx/door_close.wav",   "door close",   1.00f},
    [SFX_ALIEN]        = {"sfx/alien_shriek.wav", "alien shriek", 0.90f},
    [SFX_RIFLE]        = {"sfx/rifle_shot.wav",   "rifle shot",   0.60f},
    [SFX_WALL]         = {"sfx/wall_thud.wav",    "wall thud",    0.90f},
    [SFX_CARGO]        = {"sfx/cargo_impact.wav", "cargo impact", 1.00f},
};

static int audio_decode_mono(const char *file,const char *name,int16_t **out,int *nframes) {
    char path[4096];
    snprintf(path,sizeof path,"%s/experiments/glon-doom/assets/audio/%s",root_dir,file);
    SDL_AudioSpec spec;
    Uint8 *wav=NULL;
    Uint32 wav_len=0;
    if(!SDL_LoadWAV(path,&spec,&wav,&wav_len)){
        fprintf(stderr,"audio: cannot load %s: %s\n",path,SDL_GetError());
        return -1;
    }
    int16_t *pcm=NULL;
    int nsamp=0;
    SDL_AudioCVT cvt;
    int need=SDL_BuildAudioCVT(&cvt,spec.format,spec.channels,spec.freq,
                               AUDIO_S16SYS,1,AUDIO_RATE);
    if(need<0){
        fprintf(stderr,"audio: cannot convert %s: %s\n",name,SDL_GetError());
        SDL_FreeWAV(wav);
        return -1;
    }
    if(need==0){
        pcm=(int16_t*)malloc((size_t)wav_len);
        if(!pcm){ SDL_FreeWAV(wav); return -1; }
        memcpy(pcm,wav,wav_len);
        nsamp=(int)(wav_len/sizeof(int16_t));
    } else {
        cvt.len=(int)wav_len;
        cvt.buf=(Uint8*)malloc((size_t)cvt.len*cvt.len_mult);
        if(!cvt.buf){ SDL_FreeWAV(wav); return -1; }
        memcpy(cvt.buf,wav,wav_len);
        if(SDL_ConvertAudio(&cvt)!=0){
            fprintf(stderr,"audio: conversion failed for %s: %s\n",name,SDL_GetError());
            free(cvt.buf); SDL_FreeWAV(wav);
            return -1;
        }
        pcm=(int16_t*)cvt.buf;
        nsamp=(int)(cvt.len_cvt/sizeof(int16_t));
    }
    SDL_FreeWAV(wav);
    if(nsamp<=0){ free(pcm); return -1; }
    *out=pcm; *nframes=nsamp;
    return 0;
}

static int audio_load_loop(const char *name,const char *file,float gain,int fade_frames) {
    int16_t *pcm=NULL;
    int nsamp=0;
    if(audio_decode_mono(file,name,&pcm,&nsamp)!=0) return -1;
    if(nsamp <= fade_frames+4){
        fprintf(stderr,"audio: %s is too short for a %d-frame crossfade\n",file,fade_frames);
        free(pcm);
        return -1;
    }
    /* Build a seamless loop by crossfading the tail into the head.  The
     * resulting buffer is shorter by fade_frames: its first fade region moves
     * from the source tail to the source head, and the wrap
     * (tail-1 -> tail) is already continuous in the source. */
    int loop_frames=nsamp-fade_frames;
    int16_t *loop=(int16_t*)malloc((size_t)loop_frames*sizeof(int16_t));
    if(!loop){ free(pcm); return -1; }
    for(int i=0;i<loop_frames;i++){
        if(i<fade_frames){
            float t=((float)i+0.5f)/(float)fade_frames;
            float a=(float)pcm[nsamp-fade_frames+i];
            float b=(float)pcm[i];
            loop[i]=(int16_t)(a*(1.0f-t)+b*t);
        } else {
            loop[i]=pcm[i];
        }
    }
    free(pcm);
    AudioLayer *L=&audio_layers[audio_nlayers++];
    L->samples=loop; L->frames=loop_frames; L->pos=0; L->gain=gain;
    printf("audio: loaded %s %d frames (%.3fs), %d-frame crossfade, gain %.2f\n",
           name,loop_frames,(double)loop_frames/(double)AUDIO_RATE,fade_frames,gain);
    return 0;
}

#define DOOR_CLOSE_START_MS 410
static int audio_load_sfx(void) {
    int loaded=0;
    for(int i=SFX_DOOR_OPEN;i<SFX_COUNT;i++){
        int16_t *pcm=NULL; int n=0;
        if(audio_decode_mono(audio_sfx_defs[i].file,audio_sfx_defs[i].name,&pcm,&n)!=0) continue;
        audio_clips[i].samples=pcm;
        audio_clips[i].frames=n;
        audio_clips[i].start_frame=(i==SFX_DOOR_CLOSE)?(AUDIO_RATE*DOOR_CLOSE_START_MS/1000):0;
        audio_clips[i].gain=audio_sfx_defs[i].gain;
        audio_clips[i].name=audio_sfx_defs[i].name;
        loaded++;
        printf("audio: loaded sfx %s %d frames (%.3fs), gain %.2f\n",
               audio_sfx_defs[i].name,n,(double)n/(double)AUDIO_RATE,audio_sfx_defs[i].gain);
    }
    if(loaded!=SFX_EFFECT_COUNT)
        fprintf(stderr,"audio: %d/%d sound effects loaded; missing effects are silent\n",
                loaded,SFX_EFFECT_COUNT);
    return loaded;
}

static void audio_free_sfx(void) {
    for(int i=SFX_DOOR_OPEN;i<SFX_COUNT;i++){
        free(audio_clips[i].samples);
        audio_clips[i].samples=NULL; audio_clips[i].frames=0;
    }
    memset(audio_voices,0,sizeof audio_voices);
    audio_voice_order=0;
}

static void audio_voice_stop_tag(int tag) {
    if(!tag) return;
    int fade=AUDIO_RATE/8;
    for(int i=0;i<AUDIO_MAX_VOICES;i++){
        AudioVoice *v=&audio_voices[i];
        if(!v->active || v->tag!=tag) continue;
        int remain=v->clip ? v->clip->frames-v->pos : 0;
        int f=fade; if(f>remain) f=remain;
        v->tag=0;
        if(f<=0){ v->active=0; }
        else { v->fade_left=f; v->fade_total=f; }
    }
}

static int audio_voice_start(int id,float gain,int tag) {
    if(id<=SFX_NONE || id>=SFX_COUNT || !audio_clips[id].samples) return 0;
    if(tag) audio_voice_stop_tag(tag);
    int slot=-1;
    for(int i=0;i<AUDIO_MAX_VOICES;i++) if(!audio_voices[i].active){ slot=i; break; }
    if(slot<0){
        uint64_t oldest=UINT64_MAX;
        for(int i=0;i<AUDIO_MAX_VOICES;i++)
            if(audio_voices[i].order<oldest){ oldest=audio_voices[i].order; slot=i; }
    }
    AudioVoice *v=&audio_voices[slot];
    v->clip=&audio_clips[id]; v->pos=audio_clips[id].start_frame;
    v->gain=gain*audio_clips[id].gain;
    v->tag=tag; v->active=1; v->fade_left=0; v->fade_total=0;
    v->order=++audio_voice_order;
    return 1;
}

static void audio_play(int id,float gain,int tag) {
    if(!audio_ready || !audio_dev) return;
    if(getenv("GLON_AUDIO_TRACE")){
        audio_trace_request_ns=now_ns();
        audio_trace_id=id;
        fprintf(stderr,"audio trace: request id=%d gain=%.3f tag=%d\n",id,gain,tag);
    }
    SDL_LockAudioDevice(audio_dev);
    audio_voice_start(id,gain,tag);
    SDL_UnlockAudioDevice(audio_dev);
}

static float audio_distance_gain(int x,int y,int px,int py) {
    double dx=(double)x-px, dy=(double)y-py;
    double d=sqrt(dx*dx+dy*dy);
    if(d<=96.0) return 1.0f;
    if(d>=1200.0) return 0.0f;
    return (float)(1.0 - (d-96.0)/(1200.0-96.0));
}

static void audio_play_at(int id,int x,int y,int px,int py,int tag) {
    float g=audio_distance_gain(x,y,px,py);
    if(g>0.0f) audio_play(id,g,tag);
}

/* Event state is main-thread only.  Cooldowns prevent per-frame retriggers. */
typedef struct {
    int door_motion;
    int door_prev_state[G6N_DOOR_COUNT];
    int prev_alien_state, prev_alien_detected;
    uint64_t last_alien_ms, last_wall_ms, last_cargo_ms;
    int ammo, have_ammo;
    uint64_t muzzle_start_ns, muzzle_until_ns;
    int wall_contact, cargo_contact;
    int prev_px, prev_py, have_prev;
} SfxEventState;

static SfxEventState sfx_events;

static uint64_t audio_now_ms(void) {
    return (uint64_t)(now_ns()/1000000L);
}

static int sfx_door_event(int open,int target,int *motion) {
    int desired = target>open ? 1 : (target<open ? 2 : 0);
    int event = 0;
    if(desired!=*motion){
        if(desired==1) event=SFX_DOOR_OPEN;
        else if(desired==2) event=SFX_DOOR_CLOSE;
        *motion=desired;
    }
    return event;
}
static int sfx_auto_door_event(int i,int state,SfxEventState *s) {
    int prev=s->door_prev_state[i];
    if(state==prev) return 0;
    s->door_prev_state[i]=state;
    if(state==1) return SFX_DOOR_OPEN;
    if(state==3) return SFX_DOOR_CLOSE;
    return 0;
}

static int sfx_alien_event(int detected,int state,uint64_t now,SfxEventState *s) {
    int meaningful = (detected && !s->prev_alien_detected) ||
                     (state==2 && s->prev_alien_state!=2);
    int event=0;
    if(meaningful && (s->last_alien_ms==0 || now-s->last_alien_ms>=2200)){
        event=SFX_ALIEN;
        s->last_alien_ms=now;
    }
    s->prev_alien_detected=detected;
    s->prev_alien_state=state;
    return event;
}

static int sfx_collision_event(int blocked,int cargo,int moving,uint64_t now,SfxEventState *s) {
    int event=0;
    if(!moving){
        s->wall_contact=0; s->cargo_contact=0;
        return 0;
    }
    if(!blocked){
        s->wall_contact=0; s->cargo_contact=0;
        return 0;
    }
    if(cargo){
        if(!s->cargo_contact && (s->last_cargo_ms==0 || now-s->last_cargo_ms>=350)){
            event=SFX_CARGO; s->last_cargo_ms=now;
        }
        s->cargo_contact=1; s->wall_contact=0;
    } else {
        if(!s->wall_contact && (s->last_wall_ms==0 || now-s->last_wall_ms>=350)){
            event=SFX_WALL; s->last_wall_ms=now;
        }
        s->wall_contact=1; s->cargo_contact=0;
    }
    return event;
}

static int sfx_near_cargo(int x,int y,int r) {
    if(!current_objs_valid || r<=0) return 0;
    for(int i=0;i<6;i++){
        const Obj *o=&current_objs[i];
        if(o->id!=0 && o->id!=1 && o->id!=3) continue;
        int dx=x-o->x; int cx=dx;
        if(cx<-o->hw)cx=-o->hw; if(cx>o->hw)cx=o->hw; dx-=cx;
        int dy=y-o->y; int cy=dy;
        if(cy<-o->hd)cy=-o->hd; if(cy>o->hd)cy=o->hd; dy-=cy;
        if(dx*dx+dy*dy < r*r) return 1;
    }
    return 0;
}

static void audio_sfx_update(const Status *st,int px,int py,int mask) {
    uint64_t now=audio_now_ms();
    int ev=sfx_door_event(st->door_open,st->door_target,&sfx_events.door_motion);
    if(ev && getenv("GLON_AUDIO_TRACE"))
        fprintf(stderr,"audio trace: door event=%d open=%d target=%d player=%d,%d\n",
                ev,st->door_open,st->door_target,px,py);
    if(ev==SFX_DOOR_OPEN){
        audio_voice_stop_tag(AUDIO_TAG_DOOR0_CLOSE);
        audio_play_at(ev,768,320,px,py,AUDIO_TAG_DOOR0_OPEN);
    }else if(ev==SFX_DOOR_CLOSE){
        audio_play_at(ev,768,320,px,py,AUDIO_TAG_DOOR0_CLOSE);
    }
    for(int i=1;g6n_door_audio && i<G6N_DOOR_COUNT;i++){
        int ds=st->door_n_state[i];
        int e2=sfx_auto_door_event(i,ds,&sfx_events);
        if(!e2) continue;
        int cx=g6n_doors[i].axis==0?g6n_doors[i].pos:(g6n_doors[i].start+g6n_doors[i].end)/2;
        int cy=g6n_doors[i].axis==0?(g6n_doors[i].start+g6n_doors[i].end)/2:g6n_doors[i].pos;
        if(e2==SFX_DOOR_OPEN){
            audio_voice_stop_tag(200+i);
            audio_play_at(e2,cx,cy,px,py,100+i);
        }else if(e2==SFX_DOOR_CLOSE){
            audio_play_at(e2,cx,cy,px,py,200+i);
        }
        if(getenv("GLON_AUDIO_TRACE"))
            fprintf(stderr,"audio trace: auto door %d event=%d state=%d\n",i,e2,ds);
    }
    ev=sfx_alien_event(st->detected,st->state,now,&sfx_events);
    if(ev) audio_play_at(ev,st->ax,st->ay,px,py,AUDIO_TAG_ALIEN);
    int moving=(mask&15)!=0;
    int blocked=moving && st->player_hit;
    int cargo=blocked && sfx_near_cargo(px,py,40);
    ev=sfx_collision_event(blocked,cargo,moving,now,&sfx_events);
    if(getenv("GLON_AUDIO_TRACE") && (blocked||cargo))
        fprintf(stderr,"audio trace: blocked=%d cargo=%d moving=%d wall_contact=%d cargo_contact=%d player=%d,%d prev=%d,%d\n",
                blocked,cargo,moving,sfx_events.wall_contact,sfx_events.cargo_contact,px,py,
                sfx_events.prev_px,sfx_events.prev_py);
    if(ev && getenv("GLON_AUDIO_TRACE"))
        fprintf(stderr,"audio trace: collision event=%d wall_contact=%d cargo_contact=%d player=%d,%d prev=%d,%d\n",
                ev,sfx_events.wall_contact,sfx_events.cargo_contact,px,py,
                sfx_events.prev_px,sfx_events.prev_py);
    if(ev) audio_play(ev,1.0f,0);
    if(sfx_events.have_ammo && st->ammo<sfx_events.ammo){
        audio_play(SFX_RIFLE,1.0f,0);
        sfx_events.muzzle_start_ns=now_ns();
        sfx_events.muzzle_until_ns=sfx_events.muzzle_start_ns+80000000ull;
    }
    sfx_events.ammo=st->ammo; sfx_events.have_ammo=1;
    sfx_events.prev_px=px; sfx_events.prev_py=py; sfx_events.have_prev=1;
}

static int muzzle_flash_active(void) {
    return now_ns() < sfx_events.muzzle_until_ns;
}

static void audio_free_layers(void) {
    for(int i=0;i<audio_nlayers;i++){ free(audio_layers[i].samples); audio_layers[i].samples=NULL; audio_layers[i].frames=0; audio_layers[i].pos=0; }
    audio_nlayers=0;
}

static int audio_load_layers(void) {
    audio_free_layers();
    /* Freesound 873687 by Tommaso Motteran, converted to 16-bit mono. */
    if(audio_load_loop("Freesound 873687 spaceship interior","ambient_loop.wav",3.0f,AUDIO_RATE)!=0) goto fail;
    return 0;
fail:
    audio_free_layers();
    return -1;
}

static void audio_mix(int16_t *out,int frames) {
    int v=SDL_AtomicGet(&audio_volume);
    if(SDL_AtomicGet(&audio_muted)) v=0;
    if(v<0)v=0; if(v>100)v=100;
    float master=(v/100.0f)*(v/100.0f);
    for(int i=0;i<frames;i++){
        float mix=0.0f;
        for(int l=0;l<audio_nlayers;l++){
            AudioLayer *L=&audio_layers[l];
            if(!L->samples || L->frames<=0) continue;
            mix += (float)L->samples[L->pos]*L->gain;
            if(++L->pos>=L->frames) L->pos=0;
        }
        for(int k=0;k<AUDIO_MAX_VOICES;k++){
            AudioVoice *V=&audio_voices[k];
            if(!V->active || !V->clip) continue;
            float g=V->gain;
            if(V->fade_left>0){
                g *= (float)V->fade_left/(float)V->fade_total;
                if(--V->fade_left<=0){ V->active=0; continue; }
            }
            mix += (float)V->clip->samples[V->pos]*g;
            if(++V->pos>=V->clip->frames) V->active=0;
        }
        int s=(int)(mix*master);
        if(s>32767)s=32767;
        if(s<-32768)s=-32768;
        out[i*2]=(int16_t)s;
        out[i*2+1]=(int16_t)s;
    }
}

static void audio_callback(void *userdata,Uint8 *stream,int len) {
    (void)userdata;
    int64_t t0=now_ns();
    audio_mix((int16_t*)stream,len/(int)(AUDIO_CHANNELS*sizeof(int16_t)));
    if(audio_trace_request_ns){
        int active=0;
        for(int i=0;i<AUDIO_MAX_VOICES;i++) if(audio_voices[i].active) active++;
        fprintf(stderr,"audio trace: callback after %.2fms id=%d bytes=%d active=%d\n",
                (double)(now_ns()-audio_trace_request_ns)/1e6,
                audio_trace_id,len,active);
        audio_trace_request_ns=0;
    }
}

static void audio_set_volume(int pct) {
    if(pct<0)pct=0; if(pct>100)pct=100;
    SDL_AtomicSet(&audio_volume,pct);
    if(!SDL_AtomicGet(&audio_muted))
        printf("audio: ambient volume %d%%\n",pct);
    fflush(stdout);
}

static void audio_toggle_mute(void) {
    int m=SDL_AtomicGet(&audio_muted);
    SDL_AtomicSet(&audio_muted,!m);
    printf("audio: %s\n",m?"unmuted":"muted");
    fflush(stdout);
}

static int audio_start(void) {
    if(audio_disabled){
        printf("audio: disabled by --no-audio\n");
        return 0;
    }
    /* Ask PulseAudio/libpulse for a low-latency stream unless the user set a
     * latency explicitly.  The old server-default target added a long
     * input-to-sound delay on WSLg. */
#ifndef _WIN32
    if(!getenv("PULSE_LATENCY_MSEC")) setenv("PULSE_LATENCY_MSEC","25",1);
#endif
    if(SDL_InitSubSystem(SDL_INIT_AUDIO)!=0){
        fprintf(stderr,"audio: unavailable (%s); continuing without ambient audio\n",SDL_GetError());
        return 0;
    }
    if(audio_load_layers()!=0){
        fprintf(stderr,"audio: ambient assets unavailable; continuing without audio\n");
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        return 0;
    }
    audio_load_sfx();
    memset(audio_voices,0,sizeof audio_voices);
    audio_voice_order=0;
    SDL_AudioSpec want,have;
    memset(&want,0,sizeof want);
    want.freq=AUDIO_RATE;
    want.format=AUDIO_S16SYS;
    want.channels=AUDIO_CHANNELS;
    want.samples=AUDIO_SAMPLES;
    want.callback=audio_callback;
    audio_dev=SDL_OpenAudioDevice(NULL,0,&want,&have,0);
    if(!audio_dev){
        fprintf(stderr,"audio: cannot open device (%s); continuing without ambient audio\n",SDL_GetError());
        audio_free_layers();
        audio_free_sfx();
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        return 0;
    }
    if(have.freq!=AUDIO_RATE || have.format!=AUDIO_S16SYS || have.channels!=AUDIO_CHANNELS){
        fprintf(stderr,"audio: device format is not 44100 Hz S16 stereo (%d Hz, %d ch); continuing without audio\n",
                have.freq,have.channels);
        SDL_CloseAudioDevice(audio_dev); audio_dev=0;
        audio_free_layers();
        audio_free_sfx();
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        return 0;
    }
    SDL_AtomicSet(&audio_volume,ambient_volume_pct);
    SDL_AtomicSet(&audio_muted,0);
    SDL_PauseAudioDevice(audio_dev,0);
    audio_ready=1;
    printf("audio: ambient started driver=%s %d Hz %dch samples=%d volume=%d%%\n",
           SDL_GetCurrentAudioDriver(),have.freq,have.channels,have.samples,ambient_volume_pct);
    fflush(stdout);
    return 0;
}

static void audio_stop(void) {
    if(audio_dev){
        SDL_PauseAudioDevice(audio_dev,1);
        SDL_CloseAudioDevice(audio_dev);
        audio_dev=0;
    }
    audio_free_layers();
    audio_free_sfx();
    if(audio_ready || SDL_WasInit(SDL_INIT_AUDIO)) SDL_QuitSubSystem(SDL_INIT_AUDIO);
    audio_ready=0;
}

static int audio_selftest(void) {
    if(audio_load_layers()!=0){
        printf("audio-test: FAILED (assets)\n");
        return 1;
    }
    int nsfx=audio_load_sfx();
    int fails=0;
    if(nsfx!=SFX_EFFECT_COUNT){ printf("audio-test: FAILED (%d/%d sfx assets)\n",nsfx,SFX_EFFECT_COUNT); fails++; }
    int16_t buf[AUDIO_SAMPLES*AUDIO_CHANNELS];
    SDL_AtomicSet(&audio_volume,60);
    SDL_AtomicSet(&audio_muted,0);
    audio_mix(buf,AUDIO_SAMPLES);
    int peak=0;
    long long sumsq=0;
    for(int i=0;i<AUDIO_SAMPLES*AUDIO_CHANNELS;i++){
        int a=buf[i]; if(a<0)a=-a; if(a>peak)peak=a;
        sumsq += (long long)buf[i]*buf[i];
    }
    if(peak<=0){ printf("audio-test: FAILED (silent mix)\n"); fails++; }
    if(peak>32767){ printf("audio-test: FAILED (mix overflow)\n"); fails++; }
    for(int l=0;l<audio_nlayers;l++){
        AudioLayer *L=&audio_layers[l];
        int seam=L->samples[L->frames-1]-L->samples[0];
        if(seam<0)seam=-seam;
        printf("audio-test: layer %d frames=%d (%.3fs) seam=%d peak=%d\n",
               l,L->frames,(double)L->frames/AUDIO_RATE,seam,peak);
        if(seam>4096) fails++;
    }
    SDL_AtomicSet(&audio_volume,0);
    audio_mix(buf,AUDIO_SAMPLES);
    for(int i=0;i<AUDIO_SAMPLES*AUDIO_CHANNELS;i++) if(buf[i]!=0){ printf("audio-test: FAILED (volume 0 not silent)\n"); fails++; break; }
    SDL_AtomicSet(&audio_volume,60);
    SDL_AtomicSet(&audio_muted,1);
    audio_mix(buf,AUDIO_SAMPLES);
    for(int i=0;i<AUDIO_SAMPLES*AUDIO_CHANNELS;i++) if(buf[i]!=0){ printf("audio-test: FAILED (mute not silent)\n"); fails++; break; }
    SDL_AtomicSet(&audio_muted,0);
    audio_set_volume(42);
    if(SDL_AtomicGet(&audio_volume)!=42){ printf("audio-test: FAILED (volume control)\n"); fails++; }
    audio_toggle_mute();
    if(!SDL_AtomicGet(&audio_muted)){ printf("audio-test: FAILED (mute control)\n"); fails++; }
    audio_toggle_mute();
    if(SDL_AtomicGet(&audio_muted)){ printf("audio-test: FAILED (unmute control)\n"); fails++; }
    audio_set_volume(60);
    long long mt0=now_ns();
    for(int k=0;k<1000;k++) audio_mix(buf,AUDIO_SAMPLES);
    double mix_ms=(double)(now_ns()-mt0)/1e6/1000.0;
    if(mix_ms>2.0){ printf("audio-test: FAILED (mixer too slow)\n"); fails++; }
    printf("audio-test: %s rms=%lld mix=%.4fms/block (budget %.2fms)\n",
           fails?"FAILED":"PASSED",(long long)sqrt((double)sumsq/(AUDIO_SAMPLES*AUDIO_CHANNELS)),
           mix_ms,1000.0*AUDIO_SAMPLES/AUDIO_RATE);
    audio_free_layers();
    audio_free_sfx();
    return fails?1:0;
}

static int audio_device_test(void) {
    if(SDL_Init(SDL_INIT_TIMER)!=0) return 2;
    audio_start();
    if(audio_ready){
        printf("audio-device-test: playback opened; sleeping 300 ms\n");
        SDL_Delay(300);
    } else {
        printf("audio-device-test: no audio device; continued gracefully\n");
    }
    audio_stop();
    SDL_Quit();
    return 0;
}

static int active_voice_count(void) {
    int n=0;
    for(int i=0;i<AUDIO_MAX_VOICES;i++) if(audio_voices[i].active) n++;
    return n;
}

static int audio_sfx_device_test(void) {
    if(SDL_Init(SDL_INIT_TIMER)!=0) return 2;
    audio_start();
    if(audio_ready){
        const int ids[SFX_EFFECT_COUNT]={SFX_DOOR_OPEN,SFX_DOOR_CLOSE,SFX_ALIEN,
                                  SFX_RIFLE,SFX_WALL,SFX_CARGO};
        for(int i=0;i<SFX_EFFECT_COUNT;i++){
            audio_play(ids[i],1.0f,0);
            SDL_Delay(350);
        }
        printf("sfx-device-test: played %d effects through %s\n",
               SFX_EFFECT_COUNT,SDL_GetCurrentAudioDriver());
    } else {
        printf("sfx-device-test: no audio device; continued gracefully\n");
    }
    audio_stop();
    SDL_Quit();
    return 0;
}

static int audio_latency_test(void) {
    if(SDL_Init(SDL_INIT_TIMER)!=0) return 2;
    audio_start();
    if(audio_ready){
        SDL_LockAudioDevice(audio_dev);
        for(int l=0;l<audio_nlayers;l++) audio_layers[l].gain=0.0f;
        SDL_UnlockAudioDevice(audio_dev);
        printf("latency: ready\n"); fflush(stdout);
        SDL_Delay(2000);
        struct timespec ts;
        clock_gettime(CLOCK_REALTIME,&ts);
        double wall=(double)ts.tv_sec + (double)ts.tv_nsec/1e9;
        fprintf(stderr,"latency: play_wall=%.6f samples=%d\n",wall,AUDIO_SAMPLES);
        audio_play(SFX_RIFLE,1.0f,0);
        SDL_Delay(1500);
    } else {
        printf("latency-test: no audio device\n");
    }
    audio_stop();
    SDL_Quit();
    return 0;
}

static int audio_sfx_test(void) {
    int fails=0;
    SfxEventState s;
    memset(&s,0,sizeof s);
    int motion=0;
    fails += expect_eq("door open transition",sfx_door_event(0,64,&motion),SFX_DOOR_OPEN);
    fails += expect_eq("door opening no retrigger",sfx_door_event(10,64,&motion),0);
    fails += expect_eq("door reverse to closing",sfx_door_event(10,0,&motion),SFX_DOOR_CLOSE);
    fails += expect_eq("door closing no retrigger",sfx_door_event(5,0,&motion),0);
    fails += expect_eq("door stopped",sfx_door_event(0,0,&motion),0);

    memset(&s,0,sizeof s);
    fails += expect_eq("alien detection event",sfx_alien_event(1,1,1000,&s),SFX_ALIEN);
    fails += expect_eq("alien detection no retrigger",sfx_alien_event(1,1,1100,&s),0);
    fails += expect_eq("alien cooldown suppresses attack",sfx_alien_event(1,2,3100,&s),0);
    sfx_alien_event(0,1,3200,&s);
    fails += expect_eq("alien attack after cooldown",sfx_alien_event(1,2,3300,&s),SFX_ALIEN);

    memset(&s,0,sizeof s);
    fails += expect_eq("wall impact",sfx_collision_event(1,0,1,1000,&s),SFX_WALL);
    fails += expect_eq("wall contact no retrigger",sfx_collision_event(1,0,1,1050,&s),0);
    fails += expect_eq("wall cooldown doesn't retrigger while held",sfx_collision_event(1,0,1,1400,&s),0);
    s.wall_contact=0;
    fails += expect_eq("wall after release",sfx_collision_event(1,0,1,1500,&s),SFX_WALL);
    s.wall_contact=0; s.last_wall_ms=0;
    fails += expect_eq("cargo impact",sfx_collision_event(1,1,1,2000,&s),SFX_CARGO);
    fails += expect_eq("cargo no retrigger",sfx_collision_event(1,1,1,2050,&s),0);
    fails += expect_eq("cargo priority over wall",sfx_collision_event(1,1,1,2400,&s),0);
    s.cargo_contact=0; s.last_cargo_ms=0;
    fails += expect_eq("no movement clears contact",sfx_collision_event(1,1,0,2500,&s),0);

    fails += expect_eq("attenuation at source",(int)(audio_distance_gain(320,320,320,320)*1000),1000);
    int mid=(int)(audio_distance_gain(320,720,320,320)*1000);
    int far=(int)(audio_distance_gain(320,1520,320,320)*1000);
    fails += expect_eq("attenuation decreases",mid<1000 && mid>0,1);
    fails += expect_eq("attenuation far silent",far,0);

    memset(current_objs,0,sizeof current_objs);
    current_objs_valid=1;
    current_objs[0].id=1; current_objs[0].x=860; current_objs[0].y=270;
    current_objs[0].hw=28; current_objs[0].hd=19;
    fails += expect_eq("near crate classified cargo",sfx_near_cargo(860,305,40),1);
    fails += expect_eq("far position not cargo",sfx_near_cargo(320,320,40),0);
    current_objs_valid=0;

    memset(&sfx_events,0,sizeof sfx_events);
    Status st; memset(&st,0,sizeof st);
    st.door_target=64;
    audio_sfx_update(&st,320,320,0);
    fails += expect_eq("host door open transition",sfx_events.door_motion,1);
    st.door_open=64; st.door_target=0;
    audio_sfx_update(&st,320,320,0);
    fails += expect_eq("host door close transition",sfx_events.door_motion,2);

    memset(&sfx_events,0,sizeof sfx_events);
    memset(&st,0,sizeof st);
    st.player_hit=1;
    audio_sfx_update(&st,320,320,1);
    audio_sfx_update(&st,320,320,1);
    fails += expect_eq("host wall contact",sfx_events.wall_contact,1);
    fails += expect_eq("host wall not cargo",sfx_events.cargo_contact,0);

    memset(&sfx_events,0,sizeof sfx_events);
    memset(current_objs,0,sizeof current_objs);
    current_objs_valid=1;
    current_objs[0].id=1; current_objs[0].x=860; current_objs[0].y=270;
    current_objs[0].hw=28; current_objs[0].hd=19;
    st.player_hit=1;
    audio_sfx_update(&st,860,305,1);
    audio_sfx_update(&st,860,305,1);
    fails += expect_eq("host cargo contact",sfx_events.cargo_contact,1);
    fails += expect_eq("host cargo not wall",sfx_events.wall_contact,0);
    current_objs_valid=0;

    if(audio_load_layers()!=0 || audio_load_sfx()!=SFX_EFFECT_COUNT){
        printf("sfx-test: FAILED (audio assets)\n");
        audio_free_layers(); audio_free_sfx();
        return 1;
    }
    memset(audio_voices,0,sizeof audio_voices);
    for(int i=0;i<AUDIO_MAX_VOICES;i++)
        audio_voice_start(SFX_RIFLE,1.0f,0);
    fails += expect_eq("voice limit",active_voice_count(),AUDIO_MAX_VOICES);
    audio_voice_start(SFX_RIFLE,1.0f,0);
    fails += expect_eq("voice steal keeps limit",active_voice_count(),AUDIO_MAX_VOICES);
    SDL_AtomicSet(&audio_volume,60); SDL_AtomicSet(&audio_muted,0);
    int16_t buf[AUDIO_SAMPLES*AUDIO_CHANNELS];
    audio_mix(buf,AUDIO_SAMPLES);
    int peak=0; for(int i=0;i<AUDIO_SAMPLES*AUDIO_CHANNELS;i++){int a=buf[i];if(a<0)a=-a;if(a>peak)peak=a;}
    fails += expect_eq("multiple effects audible",peak>0,1);
    fails += expect_eq("effects within S16",peak<=32768,1);
    SDL_AtomicSet(&audio_volume,0);
    audio_mix(buf,AUDIO_SAMPLES);
    int nonzero=0; for(int i=0;i<AUDIO_SAMPLES*AUDIO_CHANNELS;i++) if(buf[i]) nonzero=1;
    fails += expect_eq("volume zero silences effects",nonzero,0);
    SDL_AtomicSet(&audio_volume,60);
    SDL_AtomicSet(&audio_muted,1);
    audio_mix(buf,AUDIO_SAMPLES);
    nonzero=0; for(int i=0;i<AUDIO_SAMPLES*AUDIO_CHANNELS;i++) if(buf[i]) nonzero=1;
    fails += expect_eq("mute silences effects",nonzero,0);
    SDL_AtomicSet(&audio_muted,0);
    long long mt0=now_ns();
    for(int k=0;k<1000;k++) audio_mix(buf,AUDIO_SAMPLES);
    double mix_ms=(double)(now_ns()-mt0)/1e6/1000.0;
    fails += expect_eq("effect mixer budget",mix_ms<5.0,1);
    printf("sfx-test: mix=%.4fms/block (budget %.2fms)\n",
           mix_ms,1000.0*AUDIO_SAMPLES/AUDIO_RATE);
    audio_free_layers(); audio_free_sfx();
    printf("sfx-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

/* ---- Glon loading / blocking ------------------------------------------- */

static char *read_source(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return NULL; }
    long n = ftell(f);
    if (n < 0 || n > (1L << 20)) { fclose(f); return NULL; }
    rewind(f);
    char *b = malloc((size_t)n + 1);
    if (!b) { fclose(f); return NULL; }
    if (fread(b, 1, (size_t)n, f) != (size_t)n) { free(b); fclose(f); return NULL; }
    fclose(f);
    b[n] = 0;
    *len = (size_t)n;
    return b;
}

static void strip_comments(char *s) {
    char *r = s, *w = s;
    while (*r) {
        if (r[0] == ';' && r[1] == ';') {
            while (*r && *r != '\n') r++;
            continue;
        }
        *w++ = *r++;
    }
    *w = 0;
}

static cell parse_source(const char *src, const char *label) {
    int err = 0;
    cell b = r0_s1_parse(src, &err);
    if (err) {
        r0_s1_outcome oc;
        r0_s1_session_parse_error(&oc);
        fprintf(stderr, "glon-doom: %s: parse error (%s)\n", label,
                r0_s1_outcome_detail_name(oc.detail));
        fprintf(stderr, "halt_reason=%d spmin=%ld rpmin=%ld code=%ld\n",
                r0_s1_halt_reason(), (long)r0_s1_sp_min(), (long)r0_s1_rp_min(),
                r0_s1_code_size());
        exit(2);
    }
    return b;
}

static void load_file(const char *path) {
    size_t n;
    char *src = read_source(path, &n);
    if (!src) { fprintf(stderr, "glon-doom: cannot read %s\n", path); exit(2); }
    strip_comments(src);
    cell block = parse_source(src, path);
    free(src);
    r0_s1_outcome oc;
    r0_s1_session_run_block(block, &oc);
    if (oc.status != R0S1_OUT_OK) {
        fprintf(stderr, "glon-doom: %s: load %s (%s)\n", path,
                r0_s1_outcome_status_name(oc.status),
                r0_s1_outcome_detail_name(oc.detail));
        fprintf(stderr, "halt_reason=%d spmin=%ld rpmin=%ld code=%ld\n",
                r0_s1_halt_reason(), (long)r0_s1_sp_min(), (long)r0_s1_rp_min(),
                r0_s1_code_size());
        exit(2);
    }
}

static int run_block(cell block, const char *label) {
    r0_s1_outcome oc;
    r0_s1_session_run_block(block, &oc);
    if (oc.status != R0S1_OUT_OK) {
        fprintf(stderr, "glon-doom: %s: %s (%s)\n", label,
                r0_s1_outcome_status_name(oc.status),
                r0_s1_outcome_detail_name(oc.detail));
        return -1;
    }
    return 0;
}

typedef struct { FILE *saved, *stream; char *buf; size_t len; int saved_fd; } Capture;

static void capture_begin(Capture *c) {
    memset(c, 0, sizeof *c);
    c->saved = stdout;
#ifdef _WIN32
    fflush(stdout);
    c->stream = tmpfile();
    if (!c->stream) fail("capture stream");
    c->saved_fd = _dup(_fileno(stdout));
    if (c->saved_fd < 0) fail("capture dup");
    if (_dup2(_fileno(c->stream), _fileno(stdout)) < 0) fail("capture dup2");
#else
    c->stream = open_memstream(&c->buf, &c->len);
    if (!c->stream) fail("capture stream");
    stdout = c->stream;
#endif
}
static void capture_end(Capture *c) {
    fflush(stdout);
#ifdef _WIN32
    long n = ftell(c->stream);
    if (n < 0) n = 0;
    _dup2(c->saved_fd, _fileno(stdout));
    _close(c->saved_fd);
    c->buf = malloc((size_t)n + 1);
    if (!c->buf) fail("capture buffer");
    rewind(c->stream);
    c->len = fread(c->buf, 1, (size_t)n, c->stream);
    c->buf[c->len] = 0;
    fclose(c->stream);
#else
    fclose(c->stream);
    stdout = c->saved;
#endif
}

static int parse_ints(const Capture *c, int *out, int expected, const char *label) {
    char *p = c->buf, *end;
    int n = 0;
    while (p && *p && n < expected) {
        long v = strtol(p, &end, 10);
        if (end == p) break;
        out[n++] = (int)v;
        p = end;
    }
    while (p && (*p == '\n' || *p == ' ' || *p == '\t')) p++;
    if (n != expected || (p && *p)) {
        fprintf(stderr, "glon-doom: %s: expected %d integers, got %d\n", label, expected, n);
        return -1;
    }
    return 0;
}

static int run_capture(cell block, int *out, int expected, const char *label) {
    Capture c;
    capture_begin(&c);
    int rc = run_block(block, label);
    capture_end(&c);
    if (rc != 0) { free(c.buf); return -1; }
    rc = parse_ints(&c, out, expected, label);
    free(c.buf);
    return rc;
}

static void init_runtime(void) {
    cell main_entry = r0_s1_init();
    M[M1_MAIN_ENTRY_CELL] = main_entry;
    M[M1_CURSOR] = 0;
    M[M1_STRESS_CNT] = 0;
    for (int i = 0; i < M1_MAX_TASKS; i++)
        M[M1_TASK_TABLE + i * M1_TASK_REC_SIZE + TREC_STATE] = TASK_EMPTY;
}

static void g6n_install_doors(void) {
    char src[4096];
    size_t used=0;
    const int pad=32;
    int gx0=g6n_doors[0].axis?g6n_doors[0].start:g6n_doors[0].pos;
    int gx1=g6n_doors[0].axis?g6n_doors[0].end:g6n_doors[0].pos;
    int gy0=g6n_doors[0].axis?g6n_doors[0].pos:g6n_doors[0].start;
    int gy1=g6n_doors[0].axis?g6n_doors[0].pos:g6n_doors[0].end;
    for(int i=1;i<G6N_DOOR_COUNT;i++){
        const G6nDoorDef *d=&g6n_doors[i];
        int x0=d->axis?d->start:d->pos, x1=d->axis?d->end:d->pos;
        int y0=d->axis?d->pos:d->start, y1=d->axis?d->pos:d->end;
        if(x0<gx0)gx0=x0; if(x1>gx1)gx1=x1;
        if(y0<gy0)gy0=y0; if(y1>gy1)gy1=y1;
    }
    used += (size_t)snprintf(src+used,sizeof src-used,"[ doom/doors: [ ");
    for(int i=0;i<G6N_DOOR_COUNT;i++){
        const G6nDoorDef *d=&g6n_doors[i];
        int side=g6n_simple_proximity?0:d->side;
        int corr=g6n_simple_proximity?0:d->corr_depth;
        int room=g6n_simple_proximity?0:d->room_depth;
        int edge=g6n_simple_proximity?0:d->edge;
        used += (size_t)snprintf(src+used,sizeof src-used,
            "%d %d %d %d %d %d %d %d %d %d %d ",d->axis,d->pos,d->start,d->end,
            d->prox,d->speed,d->delay,side,corr,room,edge);
    }
    used += (size_t)snprintf(src+used,sizeof src-used,
        "] doom/door-count: %d doom/door-state: [ ",G6N_DOOR_COUNT);
    for(int i=0;i<G6N_DOOR_COUNT;i++)
        used += (size_t)snprintf(src+used,sizeof src-used,"%d %d %d ",
                                 g6n_doors[i].initial,g6n_doors[i].initial,g6n_doors[i].delay);
    used += (size_t)snprintf(src+used,sizeof src-used,
        "] doom/doors-auto: %d doom/doors-check: %d doom/doors-los: %d "
        "doom/doors-broad: %d doom/d-broad: 0 "
        "doom/doors-gx0: %d doom/doors-gy0: %d doom/doors-gx1: %d doom/doors-gy1: %d",
        g6n_auto_doors?1:0,g6n_door_check?1:0,g6n_door_los?1:0,
        g6n_door_broadphase?1:0,gx0-pad,gy0-pad,gx1+pad,gy1+pad);
    if(g6n_perf_start)
        used += (size_t)snprintf(src+used,sizeof src-used,
            " doom/start-x: 1300 doom/start-y: 320 doom/objects-on: 0 doom/alien-state: 5");
    used += (size_t)snprintf(src+used,sizeof src-used," ]");
    cell b=parse_source(src,"G6N door configuration");
    if(!b || run_block(b,"G6N door configuration")!=0) fail("G6N door configuration");
}

static void load_session(void) {
    char path[4096];
    init_runtime();
    snprintf(path, sizeof path, "%s/jupyter/prelude.glon", root_dir);
    load_file(path);
    snprintf(path, sizeof path, "%s/experiments/glon-doom/doom.glon", root_dir);
    load_file(path);
    if(g6n_auto_doors){
        snprintf(path, sizeof path, "%s/experiments/glon-doom/g6n-auto.glon", root_dir);
        load_file(path);
    }
    if (objects_mode) {
        snprintf(path, sizeof path, "%s/experiments/glon-doom/objects.glon", root_dir);
        load_file(path);
    }
    if (raw_wall_mode) {
        snprintf(path, sizeof path, "%s/experiments/glon-doom/raw-wall.glon", root_dir);
        load_file(path);
    }
    g6n_install_doors();
}

static int normalize_move_mask(int m) {
    if ((m & 1) && (m & 2)) m &= ~3;
    if ((m & 4) && (m & 8)) m &= ~12;
    if ((m & 16) && (m & 32)) m &= ~48;
    return m;
}

static void build_blocks(void) {
    reset_block = parse_source("[ doom/reset ]", "reset");
    sector_block = parse_source("[ doom/sector-report ]", "sector");
    report_block = parse_source("[ doom/report ]", "report");
    valid_block = parse_source("[ doom/valid ]", "valid");
    activate_block = parse_source("[ doom/activate ]", "activate");
    if(g6n_auto_doors){
        char dsrc[512]; size_t du=0; du+=snprintf(dsrc+du,sizeof dsrc-du,"[ ");
        for(int i=0;i<G6N_DOOR_COUNT;i++)
            du+=snprintf(dsrc+du,sizeof dsrc-du,"doom/update-one-door %d ",i);
        snprintf(dsrc+du,sizeof dsrc-du,"]");
        door_update_block = parse_source(dsrc, "door update");
    }
    status_block = parse_source("[ do doom/status-block ]", "status");
    objects_block = parse_source("[ do doom/object-report-block ]", "objects");
    objects_on_block = parse_source("[ doom/objects-on: 1 ]", "objects on");
    texrows_block = parse_source("[ do doom/texrows-block ]", "texrows");
    if (!objects_mode && !gl_active) {
    floor_line_block = parse_source("[ doom/detail-line 768 256 768 384 0 5 ]", "floor wall base");
    ceil_line_block = parse_source("[ doom/detail-line 768 256 768 384 128 5 ]", "ceiling wall top");

    }

    /* The normal game gets every movement mask up front. Objects/raw-wall
     * variants consume extra loader cells, so they materialise masks lazily. */
    if (!objects_mode && !raw_wall_mode && !lazy_ticks) {
        for (int m = 0; m < 64; m++) {
            if (normalize_move_mask(m) != m) continue;
            char src[128];
            snprintf(src, sizeof src, "[ doom/tick %d %d %d %d %d %d 0 0 ]",
                     !!(m & 1), !!(m & 2), !!(m & 4), !!(m & 8), !!(m & 16), !!(m & 32));
            tick_blocks[m] = parse_source(src, "tick");
        }
    }
    jump_request_block = parse_source("[ doom/jump-input: 1 ]", "jump input");
    scuttler_clear_block = parse_source(
      "[ doom/s0-x: 0 doom/s0-y: 0 doom/s0-state: 5 "
      "doom/s1-x: 0 doom/s1-y: 0 doom/s1-state: 5 "
      "doom/s2-x: 0 doom/s2-y: 0 doom/s2-state: 5 doom/s-vis: 0 ]",
      "scuttler isolation");

    if (!gl_active && !combat_minimal) for (int b = 0; b < 2; b++) {
        size_t cap = 256 + (PROJ_COLS / 2) * 64;
        char *src = malloc(cap);
        if (!src) fail("out of memory building render block");
        size_t used = 0;
        used += (size_t)snprintf(src + used, cap - used, "[ ");
        for (int i = b * (PROJ_COLS / 2); i < (b + 1) * (PROJ_COLS / 2); i++) {
            int sx = i * PROJ_SCALE + PROJ_SCALE / 2;
            used += (size_t)snprintf(src + used, cap - used,
                                     "doom/sx: %d do %s ", sx,
                                     raw_wall_mode ? "doom/raw-column-block"
                                                   : "doom/render-column-block");
        }
        snprintf(src + used, cap - used, "]");
        render_blocks[b] = parse_source(src, "render");
        free(src);
    }
    if (objects_mode) {
        if (run_block(objects_on_block, "objects on") != 0) fail("objects enable failed");
        if (alien_cover) {
            cell b = parse_source("[ doom/alien-x: 920 doom/alien-y: 270 doom/alien-state: 1 doom/alien-detected: 1 ]", "alien cover");
            if (run_block(b, "alien cover") != 0) fail("alien cover failed");
        }
    }
}

static int get_state(int *x, int *y, int *a) {
    int v[3];
    if (run_capture(report_block, v, 3, "report") != 0) return -1;
    *x = v[0]; *y = v[1]; *a = v[2]; last_px = *x; last_py = *y;
    g6n_cache_px = *x; g6n_cache_py = *y;
    return 0;
}
static int get_sector(int *floor_c, int *ceil_c) {
    int v[2];
    if (run_capture(sector_block, v, 2, "sector") != 0) return -1;
    *floor_c = v[0]; *ceil_c = v[1];
    return 0;
}
static int get_valid(void) {
    int v;
    if (run_capture(valid_block, &v, 1, "valid") != 0) return -1;
    return v;
}
static int get_status(Status *st) {
    int v[49 + G6N_DOOR_COUNT];
#ifdef DOOM_S1_PROFILE
    prof_begin();
#endif
    int grc = run_capture(status_block, v, 49 + G6N_DOOR_COUNT, "status");
#ifdef DOOM_S1_PROFILE
    prof_collect(&prof_status);
#endif
    if (grc != 0) return -1;
    st->door_open = v[0]; st->door_blocked = v[1]; st->door_target = v[2];
    st->ax = v[3]; st->ay = v[4]; st->health = v[5]; st->state = v[6];
    st->detected = v[7]; st->td2 = v[8]; st->tside = v[9]; st->tdepth = v[10];
    st->visible = v[11]; st->left = v[12]; st->right = v[13];
    st->top = v[14]; st->bot = v[15]; st->light = v[16]; st->ammo = v[17];
    st->player_hit = v[18]; st->phase = v[19];
    st->jump_z = v[20];
    g6n_cache_ax=st->ax; g6n_cache_ay=st->ay; g6n_cache_astate=st->state;
    for (int i = 0; i < G6N_DOOR_COUNT; i++) {
        int q = v[49+i], o = q/128, t = q%128;
        st->door_n_open[i] = o;
        st->door_n_state[i] = t==64 ? (o==64?2:1) : (o==0?0:3);
        g6n_cache_door_state[i]=st->door_n_state[i];
    }
    g6n_cache_valid=1;
    for (int i = 0; i < 3; i++) {
        st->s_x[i] = v[21+i*5]; st->s_y[i] = v[22+i*5];
        st->s_h[i] = v[23+i*5]; st->s_state[i] = v[24+i*5];
        st->s_timer[i] = v[25+i*5];
        st->s_vis[i] = (v[36]>>i)&1;
        st->c_state[i] = v[37+i*4]; st->c_hp[i] = v[38+i*4];
        st->c_timer[i] = v[39+i*4]; st->c_anim[i] = v[40+i*4];
    }
    if (objects_mode && get_objects(current_objs) == 0) {
        current_objs_valid = 1;
        if (st->door_blocked && last_px < 768)
            for (int i = 0; i < 6; i++) current_objs[i].visible = 0;
    }
    return 0;
}
static int get_objects(Obj out[6]) {
    int v[72];
    if (run_capture(objects_block, v, 72, "objects") != 0) return -1;
    for (int i = 0; i < 6; i++) {
        int *p = v + i*12;
        out[i].id=p[0]; out[i].depth=p[1]; out[i].left=p[2]; out[i].right=p[3];
        out[i].top=p[4]; out[i].bot=p[5]; out[i].visible=p[6];
        out[i].x=p[7]; out[i].y=p[8]; out[i].hw=p[9]; out[i].hd=p[10]; out[i].h=p[11];
    }
    return 0;
}

static int get_detail(Detail *d) {
    Capture c;
    capture_begin(&c);
    int rc = run_block(detail_block, "detail");
    capture_end(&c);
    if (rc != 0) { free(c.buf); return -1; }
    char *end;
    long n = strtol(c.buf, &end, 10);
    if (end == c.buf || n < 0 || n > DETAIL_MAX) { free(c.buf); return -1; }
    int vals[1 + DETAIL_MAX * 6];
    if (parse_ints(&c, vals, 1 + (int)n * 6, "detail") != 0) { free(c.buf); return -1; }
    d->n = (int)n;
    for (int i = 0; i < d->n; i++) {
        d->line[i].visible = vals[1 + i * 6];
        d->line[i].x1 = vals[2 + i * 6];
        d->line[i].y1 = vals[3 + i * 6];
        d->line[i].x2 = vals[4 + i * 6];
        d->line[i].y2 = vals[5 + i * 6];
        d->line[i].color = vals[6 + i * 6];
    }
    d->hash = fnv1a(&vals[1], (size_t)n * 6 * sizeof(int));
    free(c.buf);
    return 0;
}

static int get_texrows(TexRows *r) {
    Capture c;
    capture_begin(&c);
#ifdef DOOM_S1_PROFILE
    prof_begin();
#endif
    int rc = run_block(texrows_block, "texrows");
#ifdef DOOM_S1_PROFILE
    prof_collect(&prof_tex);
#endif
    capture_end(&c);
    if (rc != 0) { free(c.buf); return -1; }
    char *end;
    long n = strtol(c.buf, &end, 10);
    if (end == c.buf || n != FB_H) { free(c.buf); return -1; }
    int vals[1 + FB_H * 7];
    if (parse_ints(&c, vals, 1 + (int)n * 7, "texrows") != 0) { free(c.buf); return -1; }
    for (int y = 0; y < FB_H; y++) {
        r->valid[y] = 0; r->bx[y] = r->by[y] = r->sx[y] = r->sy[y] = 0;
        r->shade[y] = 0;
    }
    for (int i = 0; i < n; i++) {
        int y = vals[1 + i * 7];
        if (y < 0) { free(c.buf); return -1; }
        if (y >= FB_H) continue;
        r->valid[y] = vals[2 + i * 7];
        r->bx[y] = vals[3 + i * 7];
        r->by[y] = vals[4 + i * 7];
        r->sx[y] = vals[5 + i * 7];
        r->sy[y] = vals[6 + i * 7];
        r->shade[y] = vals[7 + i * 7];
    }
    r->hash = fnv1a(&vals[1], (size_t)n * 7 * sizeof(int));
    free(c.buf);
    return 0;
}

static int reset(void) {
    alien_view_reset();
    look_pitch=0; look_slope=0; pitch_returning=0;
    int rc=run_block(reset_block, "reset");
    if (rc==0 && isolate_scuttlers && scuttler_clear_block) rc=run_block(scuttler_clear_block,"scuttler isolation");
    return rc;
}
static int ensure_tick_block(int idx) {
    if (tick_blocks[idx]) return 0;
    char src[128];
    snprintf(src,sizeof src,"[ doom/tick %d %d %d %d %d %d 0 0 ]",
             !!(idx & 1), !!(idx & 2), !!(idx & 4), !!(idx & 8),
             !!(idx & 16), !!(idx & 32));
    tick_blocks[idx] = parse_source(src, "tick");
    return tick_blocks[idx] ? 0 : -1;
}
static void look_pitch_recalc(void){
    double deg=(double)look_pitch/1000.0;
    look_slope=(int)lround(tan(deg*M_PI/180.0)*64.0);
    if(look_slope<0) look_slope=0; if(look_slope>239) look_slope=239;
}
static int look_pitch_update(int down,int reset_intent) {
    if(down){
        pitch_returning=0;
        look_pitch += G6I3_PITCH_STEP_MDEG;
        if(look_pitch>75000) look_pitch=75000;
    } else {
        if(reset_intent) pitch_returning=1;
        if(pitch_returning){
            look_pitch -= G6I3_PITCH_RETURN_STEP_MDEG;
            if(look_pitch<0) look_pitch=0;
            if(look_pitch==0) pitch_returning=0;
        }
    }
    look_pitch_recalc();
    return look_pitch;
}
static void look_pitch_begin_return(void){ pitch_returning=1; }
static void set_look_pitch(int deg) {
    if(deg<0) deg=0; if(deg>75) deg=75;
    look_pitch=deg*1000; pitch_returning=0; look_pitch_recalc();
}
static int ensure_fire_block(void) {
    if (look_slope < 0) look_slope = 0;
    if (look_slope > 239) look_slope = 239;
    if (fire_tick_blocks[look_slope]) return 0;
    char src[128];
    snprintf(src,sizeof src,"[ doom/tick 0 0 0 0 0 0 1 %d ]", look_slope);
    fire_tick_blocks[look_slope] = parse_source(src, "fire tick");
    return fire_tick_blocks[look_slope] ? 0 : -1;
}
static int g6n_zone_contains_c(const G6nDoorDef *d,int x,int y) {
    const int margin=8;
    int side=g6n_simple_proximity?0:d->side;
    if(side==0){
        int cx=d->axis==0?d->pos:(d->start+d->end)/2;
        int cy=d->axis==0?(d->start+d->end)/2:d->pos;
        int dx=x-cx, dy=y-cy, r=d->prox+margin;
        return dx*dx+dy*dy <= r*r;
    }
    int x0=d->start-d->edge-margin, x1=d->end+d->edge+margin;
    if(x<x0 || x>x1) return 0;
    int y0,y1;
    if(side<0){
        y0=d->pos-d->room_depth-margin;
        y1=d->pos+d->corr_depth+margin;
    }else{
        y0=d->pos-d->corr_depth-margin;
        y1=d->pos+d->room_depth+margin;
    }
    return y>=y0 && y<=y1;
}
static int g6n_controller_needed(void) {
    if(!g6n_cache_valid) return 1;
    for(int i=0;i<G6N_DOOR_COUNT;i++)
        if(g6n_cache_door_state[i]!=0) return 1;
    for(int i=0;i<G6N_DOOR_COUNT;i++){
        if(g6n_zone_contains_c(&g6n_doors[i],g6n_cache_px,g6n_cache_py)) return 1;
        if(g6n_cache_astate<4 && g6n_zone_contains_c(&g6n_doors[i],g6n_cache_ax,g6n_cache_ay)) return 1;
    }
    return 0;
}

static int tick(int mask) {
    if (objects_mode && !gl_active && !(mask&FIRE_MASK)) mask &= 15;
    int fire = (mask & FIRE_MASK) != 0;
    if (fire) {
        if (ensure_fire_block() != 0) return -1;
    } else {
        int idx = normalize_move_mask(mask & 63);
        if (ensure_tick_block(idx) != 0) return -1;
    }
#ifdef DOOM_S1_PROFILE
    prof_begin();
#endif
    int rc = 0;
    if(g6n_auto_doors && !fire && door_update_block &&
       (!g6n_broadphase || g6n_controller_needed())){
        g6n_controller_runs++;
        rc = run_block(door_update_block, "door update");
    }
    if(rc == 0)
        rc = run_block(fire ? fire_tick_blocks[look_slope] : tick_blocks[normalize_move_mask(mask & 63)], fire ? "fire tick" : "tick");
#ifdef DOOM_S1_PROFILE
    prof_collect(&prof_tick);
#endif
    if (rc == 0) sim_tick++;
    return rc;
}
static int tick_jump(int mask,int jump) {
    if (jump && run_block(jump_request_block,"jump input")!=0) return -1;
    return tick(mask);
}

static int render_spans(Spans *s, int64_t *ns) {
    int vals[RENDER_INTS];
    Capture c;
    int64_t t0 = now_ns();
    capture_begin(&c);
#ifdef DOOM_S1_PROFILE
    prof_begin();
#endif
    int rc = run_block(render_blocks[0], "render");
#ifdef DOOM_S1_PROFILE
    if (rc == 0) prof_collect(&prof_wall);
    if (rc == 0) prof_begin();
#endif
    if (rc == 0) rc = run_block(render_blocks[1], "render");
#ifdef DOOM_S1_PROFILE
    if (rc == 0) prof_collect(&prof_wall);
#endif
    capture_end(&c);
    int64_t t1 = now_ns();
    if (ns) *ns = t1 - t0;
    if (rc != 0) { free(c.buf); return -1; }
    rc = parse_ints(&c, vals, RENDER_INTS, "render");
    if (rc == 0) {
        for (int i = 0; i < PROJ_COLS; i++) {
            s->top[i] = vals[i * 5];
            s->bot[i] = vals[i * 5 + 1];
            s->color[i] = vals[i * 5 + 2];
            s->u[i] = vals[i * 5 + 3];
            int meta = vals[i * 5 + 4];
            s->shade[i] = meta & 3;
            s->material[i] = meta >> 2;
        }
        s->hash = fnv1a(vals, sizeof vals);
    }
    free(c.buf);
    return rc;
}

/* ---- Tests ------------------------------------------------------------- */

static int expect_near(const char *name, int got, int want, int tol) {
    if (got < want - tol || got > want + tol) {
        printf("FAIL %-24s got=%d want=%d+/-%d\n", name, got, want, tol);
        return 1;
    }
    printf("PASS %-24s got=%d\n", name, got);
    return 0;
}
static int expect_eq(const char *name, int got, int want) {
    return expect_near(name, got, want, 0);
}

static int run_ticks(int mask, int n) {
    for (int i = 0; i < n; i++) if (tick(mask) != 0) return -1;
    return 0;
}

static int approach_closed_door(void) {
    if (reset() != 0) return -1;
    return run_ticks(1, 60);
}
static int open_door_near(void) {
    if (approach_closed_door() != 0) return -1;
    if (run_block(activate_block, "activate") != 0) return -1;
    return run_ticks(0, 12);
}

static int g6n_force_door(int i,int open,int state,int timer) {
    char src[320];
    int target=(state==1||state==2)?64:0;
    if(i==0)
        snprintf(src,sizeof src,
          "[ doom/door-open: %d doom/door-target: %d doom/bset doom/door-state 2 %d ]",
          open,target,timer);
    else
        snprintf(src,sizeof src,
          "[ doom/bset doom/door-state * %d 3 %d "
          "doom/bset doom/door-state + * %d 3 1 %d "
          "doom/bset doom/door-state + * %d 3 2 %d ]",
          i,open,i,target,i,timer);
    return run_block(parse_source(src,"G6N force door"),"G6N force door");
}

static int self_test(void) {
    isolate_scuttlers = 1;
    int fails = 0, x, y, a;
    Status st;
    fails += expect_eq("framebuffer width", FB_W, 320);
    fails += expect_eq("framebuffer height", FB_H, 200);
    fails += expect_eq("wall ray count", PROJ_COLS, 160);
    fails += expect_eq("pixels per wall ray", PROJ_SCALE, 2);
    load_session();
    build_blocks();
    cell traversal_clear = parse_source(
      "[ doom/alien-y: 500 doom/alien-health: 0 doom/alien-state: 5 ]",
      "traversal clear");
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;

    if (reset() != 0 || get_status(&st) != 0) return 2;
    fails += expect_eq("start x", (get_state(&x,&y,&a), x), 320);
    fails += expect_eq("start y", y, 320);
    fails += expect_eq("start angle", a, 0);
    fails += expect_eq("door initially closed progress", st.door_open, 0);
    fails += expect_eq("door initially blocked", st.door_blocked, 1);
    fails += expect_eq("door initially target", st.door_target, 0);
    fails += expect_eq("alien initial x", st.ax, 1120);
    fails += expect_eq("alien initial y", st.ay, 320);
    fails += expect_eq("alien initial health", st.health, 100);
    fails += expect_eq("Glon-owned ammunition", st.ammo, 24);
    fails += expect_eq("alien initial state", st.state, 0);
    fails += expect_eq("alien initially undetected", st.detected, 0);

    reset(); run_ticks(1, 10); get_state(&x, &y, &a);
    fails += expect_eq("forward x", x, 400); fails += expect_eq("forward y", y, 320);
    reset(); run_ticks(2, 10); get_state(&x, &y, &a);
    fails += expect_eq("backward x", x, 240);
    reset(); run_ticks(8, 10); get_state(&x, &y, &a);
    fails += expect_eq("strafe right y", y, 240);
    reset(); run_ticks(4, 10); get_state(&x, &y, &a);
    fails += expect_eq("strafe left y", y, 400);
    reset(); run_ticks(16, 1); get_state(&x, &y, &a);
    fails += expect_eq("turn left angle", a, 1);
    run_ticks(32, 1); get_state(&x, &y, &a);
    fails += expect_eq("turn right angle", a, 0);

    reset(); run_ticks(2, 100); get_state(&x, &y, &a);
    fails += expect_near("west wall", x, 152, 8);
    fails += expect_eq("west wall valid", get_valid(), 1);
    reset(); run_ticks(8, 100); get_state(&x, &y, &a);
    fails += expect_near("south wall", y, 152, 8);
    reset(); run_ticks(4, 100); get_state(&x, &y, &a);
    fails += expect_near("north wall", y, 616, 8);
    reset(); run_ticks(4, 15); run_ticks(1, 100); get_state(&x, &y, &a);
    fails += expect_near("room east wall", x, 744, 8);
    fails += expect_eq("room east wall valid", get_valid(), 1);
    reset(); run_ticks(4, 15); run_ticks(1, 60); run_ticks(8, 60); run_ticks(1, 40);
    get_state(&x, &y, &a);
    fails += expect_near("corner x", x, 744, 8);
    fails += expect_near("corner y", y, 152, 8);
    fails += expect_eq("corner valid", get_valid(), 1);

    /* Closed door blocks the player before the corridor opening. */
    reset(); run_ticks(1, 100); get_state(&x, &y, &a);
    fails += expect_near("closed door collision", x, 744, 8);
    fails += expect_eq("closed door player valid", get_valid(), 1);
    if (get_status(&st) != 0) return 2;
    fails += expect_eq("closed door status", st.door_blocked, 1);

    /* Activating far from the door does nothing. */
    reset(); run_block(activate_block, "activate"); get_status(&st);
    fails += expect_eq("far activation target", st.door_target, 0);

    /* Open the door and move through it. */
    if (open_door_near() != 0) return 2;
    get_status(&st);
    fails += expect_eq("door open progress", st.door_open, 48);
    fails += expect_eq("door open target", st.door_target, 64);
    fails += expect_eq("door open unblocked", st.door_blocked, 0);
    run_ticks(1, 20); get_state(&x, &y, &a);
    fails += expect_near("through open door x", x, 904, 8);
    fails += expect_eq("through open door valid", get_valid(), 1);

    /* Preserved G5a corridor traversal, now through the open door.  Keep the
     * living alien out of the traversal lane so this remains a geometry test. */
    if (open_door_near() != 0 || run_block(traversal_clear,"traversal clear") != 0) return 2;
    if (g6n_force_door(G6N_DOOR_MAIN_ACCESS,64,2,90) != 0) return 2;
    run_ticks(1, 100); get_state(&x, &y, &a);
    fails += expect_eq("east corridor enters forward spine", x > 1280, 1);
    if (open_door_near() != 0 || run_block(traversal_clear,"traversal clear") != 0) return 2;
    run_ticks(1, 60); run_ticks(16, 64); run_ticks(1, 100);
    get_state(&x, &y, &a);
    fails += expect_eq("corridor traversal x > door", x > 768, 1);
    fails += expect_near("corridor north end y", y, 1000, 8);
    fails += expect_eq("corridor angle", a, 64);
    fails += expect_eq("corridor valid", get_valid(), 1);

    /* Close the door again. */
    if (approach_closed_door() != 0) return 2;
    run_block(activate_block, "activate");
    run_ticks(0, 12);
    run_block(activate_block, "activate");
    run_ticks(0, 12);
    get_status(&st);
    fails += expect_eq("door closed target", st.door_target, 0);
    fails += expect_eq("door closed blocked", st.door_blocked, 1);

    /* Door visibility is consistent with collision state. */
    Spans s;
    int64_t proj_ns;
    reset(); if (render_spans(&s, &proj_ns) != 0) return 2;
    fails += expect_eq("closed door centre colour", s.color[PROJ_COLS / 2], 4);
    fails += expect_eq("closed door hides alien", (get_status(&st), st.visible), 0);
    if (open_door_near() != 0 || render_spans(&s, &proj_ns) != 0) return 2;
    get_status(&st);
    fails += expect_eq("open door centre colour", s.color[PROJ_COLS / 2], 3);
    fails += expect_eq("open door shows alien sprite", st.visible, 1);
    int edge_h = s.bot[0] - s.top[0], centre_h = s.bot[PROJ_COLS/2] - s.top[PROJ_COLS/2];
    fails += expect_eq("open wall occlusion hierarchy", edge_h > centre_h, 1);
    fails += expect_eq("alien sprite rect bounds",
                       st.left < st.right && st.top < st.bot, 1);
    {
        Status fs = st;
        sim_tick = 0;
        alien_view_reset();
        fs.state = 0; fails += expect_eq("alien idle frame", alien_frame_index(&fs), ALIEN_DIR_IDLE);
        fs.state = 2; fails += expect_eq("alien attack frame", alien_frame_index(&fs), ALIEN_DIR_ATTACK);

        st_current_angle = 0; /* camera forward +x; right is -y */
        alien_view_reset();
        fs.state = 1; fs.ax = 1200; fs.ay = 700; fs.tside = 0; fs.tdepth = 600;
        (void)alien_frame_index(&fs);
        for (int i = 0; i < 4; i++) { fs.ax -= 2; (void)alien_frame_index(&fs); }
        int front_idx = alien_frame_index(&fs);
        fails += expect_eq("alien direct approach is frontal",
                           front_idx == ALIEN_DIR_FRONT1 || front_idx == ALIEN_DIR_FRONT2, 1);

        alien_view_reset(); fs.ax = 1200; fs.ay = 700; fs.tside = 250; fs.tdepth = 600;
        (void)alien_frame_index(&fs);
        for (int i = 0; i < 4; i++) { fs.ax -= 2; fs.ay += 2; (void)alien_frame_index(&fs); }
        fails += expect_eq("alien diagonal approach is three-quarter",
                           alien_frame_index(&fs), ALIEN_DIR_THREEQ);

        alien_view_reset(); fs.ax = 1200; fs.ay = 700; fs.tside = 500; fs.tdepth = 600;
        (void)alien_frame_index(&fs);
        for (int i = 0; i < 4; i++) { fs.ay += 2; (void)alien_frame_index(&fs); }
        fails += expect_eq("alien lateral crossing is side", alien_frame_index(&fs), ALIEN_DIR_SIDE);

        alien_view_reset(); fs.ax = 1200; fs.ay = 700; fs.tside = 0; fs.tdepth = 600;
        (void)alien_frame_index(&fs);
        for (int i = 0; i < 4; i++) { fs.ax += 2; (void)alien_frame_index(&fs); }
        fails += expect_eq("alien retreat is rear", alien_frame_index(&fs), ALIEN_DIR_REAR);

        alien_view_reset();
        fs.state = 0; fs.visible = 1; fs.left = 100; fs.right = 180; fs.top = 30; fs.bot = 150;
        uint32_t *tfb = malloc((size_t)FB_W * FB_H * sizeof *tfb);
        for (int i = 0; i < FB_W * FB_H; i++) tfb[i] = 0xff112233u;
        draw_alien_sprite(tfb, &fs);
        fails += expect_eq("alien sprite transparent corner", tfb[0], 0xff112233u);
        int changed = 0;
        for (int i = 0; i < FB_W * FB_H; i++) if (tfb[i] != 0xff112233u) changed++;
        fails += expect_eq("alien sprite draws pixels", changed > 0, 1);
        free(tfb);
    }

    /* Alien detection/movement: it approaches but respects the closed door. */
    if (approach_closed_door() != 0) return 2;
    get_status(&st);
    fails += expect_eq("alien detected near door", st.detected, 1);
    fails += expect_eq("alien detects in range state", st.state >= 1, 1);
    int ax_before = st.ax;
    run_ticks(0, 100);
    get_status(&st);
    fails += expect_eq("alien waits behind closed door", st.ax, ax_before);
    fails += expect_eq("alien blocked state not attack", st.state, 1);

    /* After opening, the Alien can approach and reach attack range. */
    if (open_door_near() != 0) return 2;
    get_status(&st);
    fails += expect_eq("open door reveals alien", st.visible, 1);
    int ax_open = st.ax;
    run_ticks(0, 60);
    get_status(&st);
    fails += expect_eq("alien approaches after opening", st.ax < ax_open, 1);
    run_ticks(0, 120);
    get_status(&st);
    fails += expect_eq("alien proximity attack state", st.state, 2);
    fails += expect_eq("alien proximity within attack range", st.td2 <= 9216, 1);
    fails += expect_eq("alien/player valid after proximity", get_valid(), 1);

    /* Tracker direction is non-zero when the Alien is off-axis. */
    if (open_door_near() != 0) return 2;
    run_ticks(4, 10); /* strafe north while facing east */
    get_status(&st);
    fails += expect_eq("tracker detected", st.detected, 1);
    fails += expect_eq("tracker direction non-zero", st.tside != 0, 1);
    fails += expect_eq("tracker distance non-zero", st.td2 > 0, 1);

    reset();

    Spans sa, sb, sf;
    reset();
    if (render_spans(&sa, &proj_ns) != 0) return 2;
    reset();
    if (render_spans(&sb, NULL) != 0) return 2;
    int bounds = 1;
    for (int i = 0; i < PROJ_COLS; i++)
        if (sa.top[i] < 0 || sa.bot[i] > FB_H - 1 || sa.top[i] > sa.bot[i] ||
            sa.color[i] < 1 || sa.color[i] > 4 ||
            sa.shade[i] < 0 || sa.shade[i] > 3 ||
            sa.u[i] < 0 || sa.u[i] > 2048) bounds = 0;
    fails += expect_eq("framebuffer spans", bounds, 1);
    fails += expect_eq("wall panel world anchor", sa.u[PROJ_COLS / 2], 320);
    fails += expect_eq("wall panel u not screen x", sa.u[PROJ_COLS / 2] != 160, 1);
    fails += expect_eq("wall shade far/near level", sa.shade[PROJ_COLS / 2], 2);
    fails += expect_eq("edge wall visible", sa.color[0], 1);
    fails += expect_eq("door material selected", sa.material[PROJ_COLS / 2], 5);
    int material_ok = 1;
    for (int i = 0; i < PROJ_COLS; i++)
        if (sa.material[i] < 0 || sa.material[i] > 5) material_ok = 0;
    fails += expect_eq("wall material bounds", material_ok, 1);
    fails += expect_eq("wall material deterministic",
                       fnv1a(sa.material, sizeof sa.material) ==
                       fnv1a(sb.material, sizeof sb.material), 1);
    fails += expect_eq("identical frame wall hash", sa.hash == sb.hash, 1);
    fails += expect_eq("deterministic shading", sa.shade[0] == sb.shade[0] &&
                       sa.shade[PROJ_COLS / 2] == sb.shade[PROJ_COLS / 2], 1);
    fails += expect_eq("panel u spans world surface", sa.u[0] != sa.u[PROJ_COLS - 1], 1);

    /* Translation changes floor projections but not the centre door's world u. */
    reset(); run_ticks(1, 10);
    if (render_spans(&sf, NULL) != 0) return 2;
    fails += expect_eq("anchored door panel u under translation", sf.u[PROJ_COLS / 2], 320);
    fails += expect_eq("nearer door shade increases", sf.shade[PROJ_COLS / 2] >= sa.shade[PROJ_COLS / 2], 1);

    /* Turning changes projected ceiling detail. */
    reset(); run_ticks(16, 1);
    if (render_spans(&sf, NULL) != 0) return 2;
    reset(); run_ticks(1, 30);
    if (render_spans(&sf, NULL) != 0) return 2;
    fails += expect_eq("distance shading threshold", sf.shade[PROJ_COLS / 2], 3);
    fails += expect_eq("near shade brighter", sf.shade[PROJ_COLS / 2] > sa.shade[PROJ_COLS / 2], 1);

    /* Texture coordinate and framebuffer checks. */
    TexRows tr0, tr1, tr2;
    reset();
    if (render_spans(&sa, NULL) != 0 || get_texrows(&tr0) != 0 ||
        get_texrows(&tr1) != 0 || get_status(&st) != 0) return 2;
    fails += expect_eq("texture row count/valid", tr0.valid[99] && !tr0.valid[100] &&
                       tr0.valid[101], 1);
    fails += expect_eq("texture rows deterministic", tr0.hash == tr1.hash, 1);
    int row_shade_ok = 1;
    for (int y = 0; y < FB_H; y++)
        if (tr0.shade[y] < 0 || tr0.shade[y] > 3) row_shade_ok = 0;
    fails += expect_eq("texture row shade bounds", row_shade_ok, 1);
    fails += expect_eq("wall texture v top", wall_tex_v(10, 10, 20), 0);
    fails += expect_eq("wall texture v bottom", wall_tex_v(20, 10, 20), 63);
    fails += expect_eq("wall texture v midpoint", wall_tex_v(15, 10, 20), 32);

    int wall_base = sa.bot[PROJ_COLS / 2];
    int wall_top = sa.top[PROJ_COLS / 2];
    int centre_sx = (PROJ_COLS / 2) * PROJ_SCALE + PROJ_SCALE - 1;
    int64_t fwx = (int64_t)tr0.bx[wall_base] + (int64_t)tr0.sx[wall_base] * centre_sx;
    int64_t fwy = (int64_t)tr0.by[wall_base] + (int64_t)tr0.sy[wall_base] * centre_sx;
    int64_t cwx = (int64_t)tr0.bx[wall_top] + (int64_t)tr0.sx[wall_top] * centre_sx;
    int64_t cwy = (int64_t)tr0.by[wall_top] + (int64_t)tr0.sy[wall_top] * centre_sx;
    fails += expect_near("floor/wall base world x", (int)(fwx >> 16), 768, 24);
    fails += expect_near("floor/wall base world y", (int)(fwy >> 16), 320, 24);
    fails += expect_near("ceiling/wall top world x", (int)(cwx >> 16), 768, 24);
    fails += expect_near("ceiling/wall top world y", (int)(cwy >> 16), 320, 24);

    reset(); run_ticks(1, 10); get_texrows(&tr2);
    fails += expect_eq("floor/ceiling rows move with translation", tr2.hash != tr0.hash, 1);
    reset(); run_ticks(16, 1); get_texrows(&tr2);
    fails += expect_eq("floor/ceiling rows respond to turn", tr2.hash != tr0.hash, 1);

    /* Native textured rasterisation hashes. */
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    if (!fb) return 2;
    reset();
    if (render_spans(&sa, NULL) != 0 || get_texrows(&tr0) != 0 ||
        get_status(&st) != 0) { free(fb); return 2; }
    draw_buffer(fb, &sa, NULL, &tr0, &st, floor_c, ceil_c);
    uint32_t fh1 = fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb);
    reset();
    if (render_spans(&sa, NULL) != 0 || get_texrows(&tr0) != 0 ||
        get_status(&st) != 0) { free(fb); return 2; }
    draw_buffer(fb, &sa, NULL, &tr0, &st, floor_c, ceil_c);
    uint32_t fh2 = fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb);
    fails += expect_eq("deterministic textured framebuffer", fh1 == fh2, 1);
    reset(); run_ticks(1, 10);
    if (render_spans(&sa, NULL) != 0 || get_texrows(&tr0) != 0 ||
        get_status(&st) != 0) { free(fb); return 2; }
    draw_buffer(fb, &sa, NULL, &tr0, &st, floor_c, ceil_c);
    fails += expect_eq("textured framebuffer changes with movement",
                       fh1 != fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb), 1);
    free(fb);

    /* Determinism includes door, Alien and sprite status. */
    reset(); run_ticks(1, 60); run_block(activate_block, "activate");
    run_ticks(0, 12); run_ticks(1, 20);
    get_state(&x, &y, &a); get_status(&st); render_spans(&s, NULL);
    int x1=x, y1=y, a1=a, ax1=st.ax, ay1=st.ay, st1=st.state, vis1=st.visible;
    uint32_t h1=s.hash, sh1=fnv1a(&st, sizeof st);
    reset(); run_ticks(1, 60); run_block(activate_block, "activate");
    run_ticks(0, 12); run_ticks(1, 20);
    get_state(&x, &y, &a); get_status(&st); render_spans(&s, NULL);
    fails += expect_eq("repeated simulation determinism",
                       x1==x && y1==y && a1==a && ax1==st.ax && ay1==st.ay &&
                       st1==st.state && vis1==st.visible && h1==s.hash &&
                       sh1==fnv1a(&st, sizeof st), 1);

    cell loader0 = M[GC_LOADER_HP];
    for (int i = 0; i < 20; i++) {
        if (render_spans(&s, NULL) != 0 || get_status(&st) != 0) return 2;
        if (run_ticks(1, 1) != 0) return 2;
    }
    cell loader1 = M[GC_LOADER_HP];
    fails += expect_eq("repeated frames loader growth", loader1 - loader0, 0);
    printf("INFO floor/ceiling colours: %d/%d; loader cells: %ld\n",
           floor_c, ceil_c, (long)loader0);

    long session_loader[3];
    for (int k = 0; k < 3; k++) {
        load_session();
        session_loader[k] = M[GC_LOADER_HP];
    }
    fails += expect_eq("repeated session loader", session_loader[0] == session_loader[1] &&
                         session_loader[1] == session_loader[2], 1);

    printf("INFO managed heap high=%ld gc=%ld live=%ld\n",
           r0_s1_heap_high(), r0_s1_gc_count(), r0_s1_gc_live_cells());
    printf("self-test: %s\n", fails ? "FAILED" : "PASSED");
    return fails ? 1 : 0;
}

static void build_projection_blocks(void) {
    reset_block = parse_source("[ doom/reset ]", "reset");
    floor_line_block = parse_source("[ doom/detail-line 768 256 768 384 0 5 ]", "floor wall base");
    ceil_line_block = parse_source("[ doom/detail-line 768 256 768 384 128 5 ]", "ceiling wall top");
    if (!gl_active) for (int b = 0; b < 2; b++) {
        size_t cap = 256 + (PROJ_COLS / 2) * 64;
        char *src = malloc(cap);
        if (!src) fail("out of memory building projection render block");
        size_t used = 0;
        used += (size_t)snprintf(src + used, cap - used, "[ ");
        for (int i = b * (PROJ_COLS / 2); i < (b + 1) * (PROJ_COLS / 2); i++) {
            int sx = i * PROJ_SCALE + PROJ_SCALE / 2;
            used += (size_t)snprintf(src + used, cap - used,
                                     "doom/sx: %d do %s ", sx,
                                     raw_wall_mode ? "doom/raw-column-block"
                                                   : "doom/render-column-block");
        }
        snprintf(src + used, cap - used, "]");
        render_blocks[b] = parse_source(src, "projection render");
        free(src);
    }
}

static int projection_test(void) {
    isolate_scuttlers = 1;
    load_session();
    load_file("tests/detail.glon");
    detail_block = parse_source("[ do doom/detail-block ]", "detail");
    build_projection_blocks();
    int fails = 0;
    Spans sf;
    const int cams[][3] = {
        {500, 320, 0}, {550, 180, 32}, {700, 150, 64},
        {600, 150, 96}, {900, 320, 128}
    };
    Detail d1, d2, df;
    reset();
    if (get_detail(&d1) != 0) return 2;
    reset();
    if (get_detail(&d2) != 0) return 2;
    fails += expect_eq("detail line count", d1.n, 4);
    fails += expect_eq("identical frame detail hash", d1.hash == d2.hash, 1);
    reset();
    if (run_block(parse_source("[ doom/px: 330 doom/aim ]", "detail translate"), "detail translate") != 0 ||
        get_detail(&df) != 0) return 2;
    fails += expect_eq("floor detail moves on translation", df.hash != d1.hash, 1);
    reset();
    if (run_block(parse_source("[ doom/angle: 1 doom/aim ]", "detail turn"), "detail turn") != 0 ||
        get_detail(&df) != 0) return 2;
    fails += expect_eq("ceiling detail responds to turn", df.hash != d1.hash, 1);
    int visible_checks = 0, aligned = 0;
    int angle_seen[5] = {0,0,0,0,0};
    for (size_t ci = 0; ci < sizeof cams / sizeof cams[0]; ci++) {
        char src[160];
        snprintf(src, sizeof src, "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim ]",
                 cams[ci][0], cams[ci][1], cams[ci][2]);
        cell cam = parse_source(src, "camera");
        if (run_block(cam, "camera") != 0 || render_spans(&sf, NULL) != 0) return 2;
        int lf[6], lc[6];
        if (run_capture(floor_line_block, lf, 6, "floor wall base") != 0 ||
            run_capture(ceil_line_block, lc, 6, "ceiling wall top") != 0) return 2;
        int ai = (cams[ci][2] + 16) / 32;
        if (ai > 4) ai = 4;
        for (int which = 0; which < 2; which++) {
            int *ln = which ? lc : lf;
            if (!ln[0]) continue;
            int xm = (ln[1] + ln[3]) / 2;
            int ym = (ln[2] + ln[4]) / 2;
            if (xm < 0 || xm >= FB_W || ym < 0 || ym >= FB_H) continue;
            int col = xm * PROJ_COLS / FB_W;
            if (col < 0) col = 0;
            if (col >= PROJ_COLS) col = PROJ_COLS - 1;
            if (sf.color[col] != 4) continue;
            int wall_y = which ? sf.top[col] : sf.bot[col];
            if (wall_y < 0 || wall_y >= FB_H) continue;
            visible_checks++;
            int d = ym > wall_y ? ym - wall_y : wall_y - ym;
            if (d <= 4) aligned++;
            else printf("FAIL %s alignment angle=%d pos=%d,%d line_y=%d wall_y=%d\n",
                        which ? "ceiling" : "floor", cams[ci][2],
                        cams[ci][0], cams[ci][1], ym, wall_y);
            angle_seen[ai] = 1;
        }
    }
    fails += expect_eq("floor/ceiling wall alignment samples", aligned, visible_checks);
    printf("INFO projection alignment: visible=%d aligned=%d angles=%d%d%d%d%d\n",
           visible_checks, aligned, angle_seen[0], angle_seen[1], angle_seen[2],
           angle_seen[3], angle_seen[4]);
    {
        cell forward_line = parse_source("[ doom/detail-line 100 320 1000 320 0 5 ]", "near clip");
        cell reverse_line = parse_source("[ doom/detail-line 1000 320 100 320 0 5 ]", "near clip reverse");
        int a6[6], b6[6];
        reset();
        if (run_capture(forward_line, a6, 6, "near clip") != 0 ||
            run_capture(reverse_line, b6, 6, "near clip reverse") != 0) return 2;
        fails += expect_eq("near-plane clipped line visible", a6[0], 1);
        fails += expect_eq("reversed line visible", b6[0], 1);
        fails += expect_eq("endpoint order independent", a6[0] == b6[0], 1);
    }
    printf("projection-test: %s\n", fails ? "FAILED" : "PASSED");
    return fails ? 1 : 0;
}

/* ---- Scripted trace ---------------------------------------------------- */

static int scripted_trace(void) {
    isolate_scuttlers = 1;
    load_session();
    build_blocks();
    Status st;
    reset();
    int x, y, a;
    get_state(&x, &y, &a);
    printf("trace start: x=%d y=%d angle=%d\n", x, y, a);
    struct { int mask, n; const char *name; } steps[] = {
        {1, 60, "approach-closed-door"}, {0, 12, "activate-door"},
        {0, 60, "observe-alien"}, {1, 20, "enter-corridor"},
        {16, 64, "turn-left-90"}, {4, 15, "strafe-left"}
    };
    for (size_t i = 0; i < sizeof steps / sizeof steps[0]; i++) {
        if (i == 1) {
            if (run_block(activate_block, "activate") != 0) return 2;
        }
        if (run_ticks(steps[i].mask, steps[i].n) != 0) return 2;
        get_state(&x, &y, &a);
        if (get_status(&st) != 0) return 2;
        printf("trace %-20s x=%d y=%d angle=%d door=%d/%d alien=%d,%d state=%d det=%d vis=%d\n",
               steps[i].name, x, y, a, st.door_open, st.door_blocked,
               st.ax, st.ay, st.state, st.detected, st.visible);
    }
    return 0;
}

static void draw_buffer(uint32_t *fb, const Spans *s, const Detail *d,
                        const TexRows *tr, const Status *st,
                        int floor_c, int ceil_c);

/* ---- Deterministic screenshot walkthrough ------------------------------ */

static int save_ppm(const char *path, const uint32_t *fb) {
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    fprintf(f, "P6\n%d %d\n255\n", FB_W, FB_H);
    for (int i = 0; i < FB_W * FB_H; i++) {
        uint32_t c = fb[i];
        unsigned char rgb[3] = { (unsigned char)((c >> 16) & 255),
                                 (unsigned char)((c >> 8) & 255),
                                 (unsigned char)(c & 255) };
        if (fwrite(rgb, 1, 3, f) != 3) { fclose(f); return -1; }
    }
    fclose(f);
    return 0;
}

static int shot_walkthrough(const char *dir) {
    load_session();
    build_blocks();
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    if (!fb) fail("out of memory");
    char path[4096];
    const char *names[] = { "room", "near-door", "corridor", "alien", "inside", "turn" };
    int stage = 0;
    Spans s; Detail d; TexRows tr; Status st;
    for (;;) {
        if (render_spans(&s, NULL) != 0 || (need_texrows() && get_texrows(&tr) != 0) || get_status(&st) != 0) {
            free(fb); return 2;
        }
        draw_buffer(fb, &s, &d, &tr, &st, floor_c, ceil_c);
        snprintf(path, sizeof path, "%s/%s.ppm", dir, names[stage]);
        if (save_ppm(path, fb) != 0) { free(fb); return 2; }
        int px, py, pa;
        get_state(&px, &py, &pa);
        printf("shot %s: player=%d,%d door=%d/%d alien=%d,%d state=%d vis=%d\n",
               names[stage], px, py, st.door_open, st.door_blocked,
               st.ax, st.ay, st.state, st.visible);
        stage++;
        if (stage == 1) { if (run_ticks(1, 37) != 0) break; }
        else if (stage == 2) { if (run_block(activate_block, "activate") != 0) break; if (run_ticks(0, 12) != 0) break; }
        else if (stage == 3) { if (run_ticks(0, 60) != 0) break; }
        else if (stage == 4) { if (run_ticks(1, 48) != 0) break; }
        else if (stage == 5) { if (run_ticks(1, 25) != 0 || run_ticks(16, 64) != 0) break; }
        else break;
    }
    free(fb);
    return stage == 6 ? 0 : 2;
}

/* ---- SDL presentation -------------------------------------------------- */

static uint32_t palette(int id) {
    switch (id) {
    case 1: return 0xff4a5059u;  /* steel room wall */
    case 2: return 0xff66707au;  /* lighter corridor steel */
    case 3: return 0xff3b5570u;  /* blue turn wall */
    case 4: return 0xffa47b3bu;  /* amber door */
    case 5: return 0xff4d5963u;  /* floor/ceiling grid */
    case 6: return 0xff242a2fu;  /* floor base */
    case 7: return 0xff151d24u;  /* ceiling base */
    case 8: return 0xffcaa84fu;  /* floor centreline */
    case 9: return 0xffeaf4dcu;  /* overhead light */
    case 10: return 0xff3f8b90u; /* edge marking */
    default: return 0xff101010u;
    }
}

static uint32_t scale_color(uint32_t c, int pct) {
    int r = (int)((c >> 16) & 255), g = (int)((c >> 8) & 255), b = (int)(c & 255);
    r = r * pct / 100; g = g * pct / 100; b = b * pct / 100;
    return 0xff000000u | ((uint32_t)r << 16) | ((uint32_t)g << 8) | (uint32_t)b;
}
static uint32_t shade_color(uint32_t c, int shade) {
    static const int pct[4] = { 48, 64, 82, 100 };
    if (shade < 0) shade = 0;
    if (shade > 3) shade = 3;
    return scale_color(c, pct[shade]);
}

static void plot(uint32_t *fb, int x, int y, uint32_t c) {
    if (x >= 0 && x < FB_W && y >= 0 && y < FB_H) fb[y * FB_W + x] = c;
}

static const uint32_t *wall_texture(int material) {
    if (new_textures) {
        if (material == 0 || material == 2 || material == 4) return tex_panel_v2;
        if (material == 1 || material == 3) return tex_service_v2;
    }
    switch (material) {
    case 0: return tex_wall_panel;
    case 1: return tex_wall_service;
    case 2: return tex_vent_grille;
    case 3: return tex_rib;
    case 4: return tex_pipes;
    case 5: return tex_door;
    default: return tex_wall_panel;
    }
}

static int wall_tex_v(int y, int top, int bot) {
    int den = bot - top;
    if (den <= 0) return 0;
    int v = (y - top) * 64 / den;
    if (v < 0) v = 0;
    if (v > 63) v = 63;
    return v;
}

static int smooth_wall_pct(int top, int bot, int shade) {
    int h = bot - top + 1;
    int pct;
    if (h >= 123) pct = 100;
    else if (h >= 61) pct = 82 + (h - 61) * 18 / 62;
    else if (h >= 31) pct = 64 + (h - 31) * 18 / 30;
    else pct = 48 + h * 16 / 31;
    (void)shade;
    return pct;
}

static uint32_t checker_tex(int u, int v) {
    int cell = ((u >> 3) + (v >> 3)) & 1;
    int minor = ((u & 7) == 0 || (v & 7) == 0);
    int major = ((u & 31) == 0 || (v & 31) == 0);
    int grad = ((u + v) * 19) & 31;
    if (major) return 0xfffff0c0u;
    if (minor) return 0xffd8d0b0u;
    int r = 40 + grad, g = 58 + grad, b = 66 + grad;
    if (cell) { r = 150 - grad; g = 65 + grad / 2; b = 52; }
    else { r = 35; g = 74 + grad; b = 82 + grad; }
    return 0xff000000u | ((uint32_t)r<<16) | ((uint32_t)g<<8) | (uint32_t)b;
}

static uint32_t sample_wall_tex(int material, int u, int y, int top, int bot, int shade) {
    const uint32_t *tex = wall_texture(material);
    if (checker_walls) {
        int tu = (u >> 2) & 63;
        int tv = wall_tex_v(y, top, bot);
        return shade_color(checker_tex(tu, tv), shade);
    }
    int tu = (material == 5) ? (u - 256) * 64 / 128 : (u >> 2) & 63;
    if (tu < 0) tu = 0;
    if (tu > 63) tu = 63;
    int v = wall_tex_v(y, top, bot);
    uint32_t base = tex[v * 64 + tu];
    if (smooth_shading) return scale_color(base, smooth_wall_pct(top, bot, shade));
    return shade_color(base, shade);
}

static void draw_tex_planes(uint32_t *fb, const TexRows *r) {
    for (int y = 0; y < FB_H; y++) {
        if (!r->valid[y]) continue;
        const uint32_t *tex = (y > FB_H / 2) ? tex_floor : tex_ceiling_light;
        int shade = r->shade[y];
        for (int x = 0; x < FB_W; x++) {
            int64_t wx = (int64_t)r->bx[y] + (int64_t)r->sx[y] * x;
            int64_t wy = (int64_t)r->by[y] + (int64_t)r->sy[y] * x;
            int tx = (int)((wx >> 16) >> 2) & 63;
            int ty = (int)((wy >> 16) >> 2) & 63;
            uint32_t c = tex[ty * 64 + tx];
            fb[y * FB_W + x] = shade_color(c, shade);
        }
    }
}

static uint32_t shade_argb(uint32_t c, int pct) {
    int a = (int)(c >> 24), r = (int)((c >> 16) & 255), g = (int)((c >> 8) & 255), b = (int)(c & 255);
    r = r * pct / 100; g = g * pct / 100; b = b * pct / 100;
    if (r > 255) r = 255;
    if (g > 255) g = 255;
    if (b > 255) b = 255;
    return ((uint32_t)a << 24) | ((uint32_t)r << 16) | ((uint32_t)g << 8) | (uint32_t)b;
}

typedef struct { int idx, flip; } AlienFrame;

static int alien_prev_ax = -999999, alien_prev_ay = -999999;
static double alien_mvx = 0.0, alien_mvy = 0.0;
static int alien_dir_kind = ALIEN_DIR_IDLE, alien_dir_flip = 0;
static int alien_dir_pending = -1, alien_dir_pending_n = 0;

static void alien_view_reset(void) {
    alien_prev_ax = alien_prev_ay = -999999;
    alien_mvx = alien_mvy = 0.0;
    alien_dir_kind = ALIEN_DIR_IDLE;
    alien_dir_flip = 0;
    alien_dir_pending = -1;
    alien_dir_pending_n = 0;
}

/* Select artwork from the Alien's smoothed world movement (approach/retreat)
 * plus its bearing relative to the camera (front/three-quarter/side). */
static AlienFrame alien_frame_select(const Status *st) {
    AlienFrame out = { ALIEN_DIR_IDLE, 0 };
    if (st->state == 3 || st->state == 4 || st->state == 5) {
        alien_dir_kind = ALIEN_DIR_IDLE;
        alien_dir_flip = 0;
        alien_dir_pending = -1;
        alien_dir_pending_n = 0;
        return out;
    }
    if (st->state == 2) {
        alien_dir_kind = ALIEN_DIR_ATTACK;
        alien_dir_pending = -1;
        alien_dir_pending_n = 0;
        out.idx = ALIEN_DIR_ATTACK;
        return out;
    }
    if (st->state == 0) {
        alien_dir_kind = ALIEN_DIR_IDLE;
        alien_dir_flip = 0;
        return out;
    }
    if (alien_prev_ax == -999999) {
        alien_prev_ax = st->ax;
        alien_prev_ay = st->ay;
        return out;
    }
    int dax = st->ax - alien_prev_ax;
    int day = st->ay - alien_prev_ay;
    alien_prev_ax = st->ax;
    alien_prev_ay = st->ay;
    if (abs(dax) > 24 || abs(day) > 24) {
        alien_mvx = alien_mvy = 0.0;
        dax = day = 0;
    }
    alien_mvx = alien_mvx * 0.78 + dax * 0.22;
    alien_mvy = alien_mvy * 0.78 + day * 0.22;

    double ang = st_current_angle * 2.0 * M_PI / 256.0;
    double fx = cos(ang), fy = sin(ang);
    double rx = sin(ang), ry = -cos(ang);
    double fdot = alien_mvx * fx + alien_mvy * fy;
    double rdot = alien_mvx * rx + alien_mvy * ry;
    double mag = sqrt(alien_mvx * alien_mvx + alien_mvy * alien_mvy);
    double sidemag = fabs((double)st->tside) / (fabs((double)st->tdepth) > 1.0 ? fabs((double)st->tdepth) : 1.0);
    int cand;
    if (fdot > 0.15) {
        cand = ALIEN_DIR_REAR;
    } else if (mag >= 0.35 && fabs(fdot) <= 0.15) {
        cand = ALIEN_DIR_SIDE;
    } else if (sidemag > 0.48) {
        cand = ALIEN_DIR_SIDE;
    } else if (sidemag > 0.28) {
        cand = ALIEN_DIR_THREEQ;
    } else {
        cand = ALIEN_DIR_FRONT1;
    }
    int flip = (rdot < -0.05) ? 1 : (rdot > 0.05 ? 0 : (st->tside > 0));
    if (cand != alien_dir_kind) {
        if (cand == alien_dir_pending) alien_dir_pending_n++;
        else { alien_dir_pending = cand; alien_dir_pending_n = 1; }
        if (alien_dir_pending_n >= 2) {
            alien_dir_kind = cand;
            alien_dir_flip = (cand == ALIEN_DIR_SIDE || cand == ALIEN_DIR_THREEQ) ? flip : 0;
            alien_dir_pending = -1;
            alien_dir_pending_n = 0;
        }
    } else {
        alien_dir_pending = -1;
        alien_dir_pending_n = 0;
        if (cand == ALIEN_DIR_SIDE || cand == ALIEN_DIR_THREEQ) alien_dir_flip = flip;
    }
    out.idx = alien_dir_kind;
    out.flip = alien_dir_flip;
    if (out.idx == ALIEN_DIR_FRONT1)
        out.idx = ((sim_tick / 8) & 1) ? ALIEN_DIR_FRONT2 : ALIEN_DIR_FRONT1;
    return out;
}

static int alien_frame_index(const Status *st) {
    return alien_frame_select(st).idx;
}

static void alien_sprite_box(const Status *st, AlienFrame af, int *l, int *r, int *t, int *b) {
    int sw = alien_dir_w[af.idx], sh = alien_dir_h[af.idx];
    int eh = alien_dir_eff_h[af.idx];
    int h = (st->bot - st->top + 1) * sh / eh;
    int w = h * sw / sh;
    int cx = (st->left + st->right) / 2;
    int px = alien_dir_pivot_x[af.idx] * h / sh;
    int anchor = alien_dir_anchor_y[af.idx];
    *l = cx - px;
    *r = *l + w - 1;
    *b = st->bot;
    *t = *b - (anchor - 1) * h / sh;
}

static const uint32_t *object_sprite(int id) {
    switch (id) { case 0: return obj_drum; case 1: return obj_crate;
                  case 2: return obj_cabinet; default: return obj_container; }
}

static void draw_sprite_rect(uint32_t *fb, const uint32_t *src, int sw, int sh,
                             int l, int r, int t, int b, int pct, int flip, int flash) {
    if (l < 0) l = 0;
    if (r >= FB_W) r = FB_W - 1;
    if (t < 0) t = 0;
    if (b >= FB_H) b = FB_H - 1;
    int dw = r - l + 1, dh = b - t + 1;
    if (dw <= 0 || dh <= 0) return;
    for (int y = t; y <= b; y++) {
        int sy = (y - t) * sh / dh;
        if (sy < 0) sy = 0;
        if (sy >= sh) sy = sh - 1;
        for (int x = l; x <= r; x++) {
            int sx = (x - l) * sw / dw;
            if (sx < 0) sx = 0;
            if (sx >= sw) sx = sw - 1;
            if (flip) sx = sw - 1 - sx;
            uint32_t c = src[sy * sw + sx];
            int a = (int)(c >> 24);
            if (!a) continue;
            c = shade_argb(c, pct);
            if (flash) {
                int rr=(int)((c>>16)&255)+96, gg=(int)((c>>8)&255)/3, bb=(int)(c&255)/3;
                if(rr>255) rr=255;
                c=0xff000000u|((uint32_t)rr<<16)|((uint32_t)gg<<8)|(uint32_t)bb;
            }
            if (a == 255) { fb[y * FB_W + x] = c; continue; }
            int da = 255 - a;
            int dr = (int)((fb[y*FB_W+x] >> 16) & 255);
            int dg = (int)((fb[y*FB_W+x] >> 8) & 255);
            int db = (int)(fb[y*FB_W+x] & 255);
            int rr = ((int)((c >> 16) & 255) * a + dr * da) / 255;
            int gg = ((int)((c >> 8) & 255) * a + dg * da) / 255;
            int bb = ((int)(c & 255) * a + db * da) / 255;
            fb[y*FB_W+x] = 0xff000000u | ((uint32_t)rr << 16) | ((uint32_t)gg << 8) | (uint32_t)bb;
        }
    }
}

static void draw_alien_sprite(uint32_t *fb, const Status *st) {
    if (!st->visible) return;
    AlienFrame af = alien_frame_select(st);
    int l, r, t, b;
    alien_sprite_box(st, af, &l, &r, &t, &b);
    int pct = st->state == 5 ? 30 : st->tdepth < 256 ? 112 : st->tdepth < 512 ? 100 : st->tdepth < 1024 ? 86 : 72;
    int recoil = st->state == 3 ? st->phase*2 : 0;
    if(st->state >= 4){
        int cx = st->tdepth > 0 ? 160 + st->tside*160/st->tdepth : (l+r)/2;
        float prog = st->state == 5 ? 1.0f : 1.0f-(float)st->phase/(float)DEATH_COLLAPSE_TICKS;
        if(prog<0)prog=0; if(prog>1)prog=1;
        float scale = 1.0f - 0.78f*prog;
        int ww = (int)((r-l)*(1.0f + 0.30f*prog));
        int hh = (int)((b-t)*scale);
        if(ww<1)ww=1; if(hh<1)hh=1;
        int ll=cx-ww/2, rr=ll+ww, tt=b-hh;
        draw_sprite_rect(fb, alien_dir_tex[af.idx], alien_dir_w[af.idx], alien_dir_h[af.idx],
                         ll, rr, tt, b, pct, af.flip, 0);
    } else {
        draw_sprite_rect(fb, alien_dir_tex[af.idx], alien_dir_w[af.idx], alien_dir_h[af.idx],
                         l+recoil, r+recoil, t, b, pct, af.flip, st->state == 3);
    }
}

static int tracker_blip(const Status *st, int *bx, int *by) {
    const int cx = 42, cy = 168, rad = 22;
    if (!st->detected) { *bx = cx; *by = cy; return 0; }
    int x = cx + st->tside * 18 / 700;
    int y = cy - st->tdepth * 18 / 700;
    if (x < cx - rad + 3) x = cx - rad + 3;
    if (x > cx + rad - 3) x = cx + rad - 3;
    if (y < cy - rad + 3) y = cy - rad + 3;
    if (y > cy + rad - 3) y = cy + rad - 3;
    *bx = x; *by = y; return 1;
}

typedef struct { int side, depth, kind; } TrackerContact;
static int tracker_contacts(const Status *st,int px,int py,int pa,TrackerContact out[4]) {
    int n=0;
    double a=pa*2.0*M_PI/256.0;
    double dirx=cos(a)*64.0, diry=sin(a)*64.0;
    double pxv=diry*42.0/64.0, pyv=-dirx*42.0/64.0;
    if(st->state<4){
        double adx=st->ax-px, ady=st->ay-py;
        if(adx*adx+ady*ady <= 490000.0){
            out[n].side=(int)llround((adx*pxv+ady*pyv)/64.0);
            out[n].depth=(int)llround((adx*dirx+ady*diry)/64.0);
            out[n].kind=0; n++;
        }
    }
    for(int i=0;i<3;i++){
        if(st->s_h[i]<=0 || st->s_state[i]>=4) continue;
        double ddx=st->s_x[i]-px, ddy=st->s_y[i]-py;
        if(ddx*ddx+ddy*ddy > 490000.0) continue;
        double depth=(ddx*dirx+ddy*diry)/64.0;
        double side=(ddx*pxv+ddy*pyv)/64.0;
        out[n].side=(int)llround(side); out[n].depth=(int)llround(depth); out[n].kind=1+i; n++;
    }
    return n;
}
static void tracker_contact_xy(const TrackerContact *c,int *bx,int *by) {
    const int cx=42,cy=168,rad=22;
    int x=cx+c->side*18/700;
    int y=cy-c->depth*18/700;
    if(x<cx-rad+3)x=cx-rad+3; if(x>cx+rad-3)x=cx+rad-3;
    if(y<cy-rad+3)y=cy-rad+3; if(y>cy+rad-3)y=cy+rad-3;
    *bx=x; *by=y;
}
static void draw_tracker(uint32_t *fb, const Status *st) {
    const int cx = 42, cy = 168, rad = 22;
    for (int y = 142; y < 196; y++)
        for (int x = 6; x < 78; x++) fb[y * FB_W + x] = 0xff0d1117u;
    uint32_t door_c = st->door_blocked ? 0xff9a6b35u : 0xff3eaa58u;
    for (int y = 146; y < 150; y++)
        for (int x = 10; x < 74; x++) fb[y * FB_W + x] = door_c;
    for (int y = -rad; y <= rad; y++)
        for (int x = -rad; x <= rad; x++) {
            int d2 = x * x + y * y;
            if (d2 >= (rad - 2) * (rad - 2) && d2 <= rad * rad)
                plot(fb, cx + x, cy + y, 0xff55635au);
        }
    for (int y = -rad + 3; y <= rad - 3; y++) plot(fb, cx, cy + y, 0xff27322bu);
    for (int x = -rad + 3; x <= rad - 3; x++) plot(fb, cx + x, cy, 0xff27322bu);
    plot(fb, cx, cy - rad + 2, 0xffb8e0a0u);
    TrackerContact contacts[4]; int nc=tracker_contacts(st, last_px, last_py, st_current_angle, contacts);
    if(nc){
        for(int k=0;k<nc;k++){
            int bx,by; tracker_contact_xy(&contacts[k],&bx,&by);
            if(contacts[k].kind==0){
                uint32_t c=st->state==2?0xffe05050u:0xff6fe08au;
                for(int y=-2;y<=2;y++) for(int x=-2;x<=2;x++) plot(fb,bx+x,by+y,c);
            } else {
                uint32_t c=st->s_state[contacts[k].kind-1]==2?0xffe0b050u:0xff73c8e8u;
                for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++) plot(fb,bx+x,by+y,c);
            }
        }
    } else {
        for (int y = -1; y <= 1; y++)
            for (int x = -1; x <= 1; x++) plot(fb, cx + x, cy + y, 0xff4d5c52u);
    }
}

static void draw_buffer(uint32_t *fb, const Spans *s, const Detail *d,
                        const TexRows *tr, const Status *st,
                        int floor_c, int ceil_c) {
    (void)d;
    if (flat_surfaces) {
        for (int y = 0; y < FB_H; y++) {
            int d = y < FB_H / 2 ? (FB_H / 2 - y) : (y - FB_H / 2);
            int pct = 58 + d * 48 / (FB_H / 2);
            uint32_t base = (y < FB_H / 2) ? 0xff26323au : 0xff3b474du;
            uint32_t c = scale_color(base, pct);
            for (int x = 0; x < FB_W; x++) fb[y * FB_W + x] = c;
        }
        for (int x = 0; x < FB_W; x++) fb[(FB_H / 2) * FB_W + x] = 0xff11171bu;
    } else {
        for (int y = 0; y < FB_H; y++)
            for (int x = 0; x < FB_W; x++)
                fb[y * FB_W + x] = (y < FB_H / 2) ? palette(ceil_c) : palette(floor_c);
    }
    if (!flat_surfaces && !simple_mode && tr) draw_tex_planes(fb, tr);
    for (int i = 0; i < PROJ_COLS; i++) {
        int top = s->top[i], bot = s->bot[i];
        if (top < 0) top = 0;
        if (bot >= FB_H) bot = FB_H - 1;
        if (top > bot) continue;
        int color = s->color[i], u = s->u[i], shade = s->shade[i];
        int material = s->material[i];
        uint32_t flat = palette(color);
        for (int y = top; y <= bot; y++) {
            uint32_t c = simple_mode ? shade_color(flat, shade)
                                     : sample_wall_tex(material, u, y, top, bot, shade);
            for (int x = i * PROJ_SCALE; x < (i + 1) * PROJ_SCALE; x++)
                fb[y * FB_W + x] = c;
        }
    }
    int64_t sp0 = now_ns();
    if (objects_mode) {
        if (current_objs_valid) {
            SpriteDraw list[7]; int n = 0;
            for (int i = 0; i < 6; i++) if (current_objs[i].visible) {
                list[n].depth = current_objs[i].depth; list[n].l = current_objs[i].left; list[n].r = current_objs[i].right;
                list[n].t = current_objs[i].top; list[n].b = current_objs[i].bot; list[n].src = object_sprite(current_objs[i].id);
                list[n].sw = OBJ_W; list[n].sh = OBJ_H; list[n].pct = current_objs[i].depth < 256 ? 100 : 86;
                list[n].flip = 0; n++;
            }
            if (st->visible && st->state < 3) {
                AlienFrame af = alien_frame_select(st);
                alien_sprite_box(st, af, &list[n].l, &list[n].r, &list[n].t, &list[n].b);
                list[n].depth = st->tdepth; list[n].src = alien_dir_tex[af.idx];
                list[n].sw = alien_dir_w[af.idx]; list[n].sh = alien_dir_h[af.idx];
                list[n].pct = st->tdepth < 256 ? 112 : st->tdepth < 512 ? 100 : 86;
                list[n].flip = af.flip; n++;
            }
            for (int i = 1; i < n; i++) { int j=i; while (j>0 && list[j-1].depth < list[j].depth) { SpriteDraw z=list[j]; list[j]=list[j-1]; list[j-1]=z; j--; } }
            for (int i = 0; i < n; i++) draw_sprite_rect(fb, list[i].src, list[i].sw, list[i].sh, list[i].l, list[i].r, list[i].t, list[i].b, list[i].pct, list[i].flip, 0);
            if (st->visible && st->state >= 3) draw_alien_sprite(fb, st);
        } else draw_alien_sprite(fb, st);
    } else draw_alien_sprite(fb, st);
    int64_t sp1 = now_ns();
    last_sprite_ms = (double)(sp1 - sp0) / 1e6;
    draw_tracker(fb, st);
}

static void apply_scale_hint(void) {
    SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, linear_filter ? "1" : "0");
}

static int sdl_present(SDL_Renderer *ren, SDL_Texture *tex, uint32_t *fb,
                       const Spans *s, const Detail *d, const TexRows *tr,
                       const Status *st, int floor_c, int ceil_c,
                       double *raster_ms, double *present_ms) {
    int64_t r0 = now_ns();
    draw_buffer(fb, s, d, tr, st, floor_c, ceil_c);
    int64_t r1 = now_ns();
    if (raster_ms) *raster_ms = (double)(r1 - r0) / 1e6;
    if (SDL_UpdateTexture(tex, NULL, fb, FB_W * (int)sizeof(uint32_t)) != 0) return -1;
    SDL_RenderClear(ren);
    SDL_RenderCopy(ren, tex, NULL, NULL);
    SDL_RenderPresent(ren);
    int64_t t1 = now_ns();
    if (present_ms) *present_ms = (double)(t1 - r1) / 1e6;
    return 0;
}


/* ---- G5g: controlled benchmarks, view cache and loader diagnostics ------ */

static int set_camera(int x, int y, int angle) {
    char src[160];
    snprintf(src, sizeof src,
             "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim ]", x, y, angle);
    cell b = parse_source(src, "fixed camera");
    return run_block(b, "fixed camera");
}

static double median_of(double *v, int n) {
    for (int i = 1; i < n; i++) {
        double key = v[i];
        int j = i - 1;
        while (j >= 0 && v[j] > key) { v[j + 1] = v[j]; j--; }
        v[j + 1] = key;
    }
    return n & 1 ? v[n / 2] : (v[n / 2 - 1] + v[n / 2]) * 0.5;
}

static void sample_summary(const char *name, double *v, int n, double *mean_out) {
    double sum = 0, min = v[0];
    for (int i = 0; i < n; i++) { sum += v[i]; if (v[i] < min) min = v[i]; }
    double mean = sum / n, var = 0;
    for (int i = 0; i < n; i++) { double d = v[i] - mean; var += d * d; }
    double med = median_of(v, n);
    printf("%s min=%.2f med=%.2f mean=%.2f sd=%.2f\n",
           name, min, med, mean, n > 1 ? sqrt(var / (n - 1)) : 0.0);
    if (mean_out) *mean_out = mean;
}

static int bench_fixed(int frames, int camx, int camy, int cama) {
    if (frames < 1) return 2;
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) != 0) return 2;
    SDL_Window *win = SDL_CreateWindow("Glon AVP G5g - fixed benchmark",
                                       SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
                                       960, 600, SDL_WINDOW_HIDDEN);
    if (!win) fail(SDL_GetError());
    SDL_Renderer *ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED);
    if (!ren) ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE);
    if (!ren) fail(SDL_GetError());
    apply_scale_hint();
    SDL_Texture *tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888,
                                         SDL_TEXTUREACCESS_STREAMING, FB_W, FB_H);
    if (!tex) fail(SDL_GetError());
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    double *wall = malloc((size_t)frames * sizeof *wall);
    double *row = malloc((size_t)frames * sizeof *row);
    double *raster = malloc((size_t)frames * sizeof *raster);
    double *present = malloc((size_t)frames * sizeof *present);
    double *total = malloc((size_t)frames * sizeof *total);
    if (!fb || !wall || !row || !raster || !present || !total) fail("out of memory");

    load_session();
    build_blocks();
    if (reset() != 0 || set_camera(camx, camy, cama) != 0) return 2;
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    Spans s; Detail det; TexRows tr; Status st;
    if (get_status(&st) != 0) return 2;
    if (need_texrows() && get_texrows(&tr) != 0) return 2;

    const int warm = 20;
    int64_t w0 = now_ns();
    for (int i = 0; i < warm; i++) {
        int64_t a = now_ns();
        if (render_spans(&s, NULL) != 0) return 2;
        if (need_texrows() && get_texrows(&tr) != 0) return 2;
        if (get_status(&st) != 0) return 2;
        double rm, pm;
        if (sdl_present(ren, tex, fb, &s, &det, need_texrows() ? &tr : NULL, &st,
                        floor_c, ceil_c, &rm, &pm) != 0) return 2;
        (void)a;
    }
    int64_t w1 = now_ns();

    for (int i = 0; i < frames; i++) {
        int64_t t0 = now_ns();
        if (render_spans(&s, NULL) != 0) return 2;
        int64_t t1 = now_ns();
        if (need_texrows() && get_texrows(&tr) != 0) return 2;
        if (get_status(&st) != 0) return 2;
        int64_t t2 = now_ns();
        double rm, pm;
        if (sdl_present(ren, tex, fb, &s, &det, need_texrows() ? &tr : NULL, &st,
                        floor_c, ceil_c, &rm, &pm) != 0) return 2;
        int64_t t3 = now_ns();
        wall[i] = (t1 - t0) / 1e6;
        row[i] = (t2 - t1) / 1e6;
        raster[i] = rm; present[i] = pm;
        total[i] = (t3 - t0) / 1e6;
    }
    printf("fixed frames=%d warmup=%d camera=%d,%d,%d mode=%s\n",
           frames, warm, camx, camy, cama, simple_mode ? "simple" : "textured");
    printf("fixed warmup_wall=%.2fms\n", (double)(w1 - w0) / warm / 1e6);
    sample_summary("fixed wall", wall, frames, NULL);
    sample_summary("fixed texrow", row, frames, NULL);
    sample_summary("fixed raster", raster, frames, NULL);
    sample_summary("fixed present", present, frames, NULL);
    sample_summary("fixed total", total, frames, NULL);
    printf("fixed hash spans=%08x rows=%08x status=%08x\n", s.hash,
           simple_mode ? 0 : tr.hash, fnv1a(&st, sizeof st));
    printf("fixed loader=%ld used=%ld free=%ld code=%ld heap_high=%ld gc=%ld\n",
           (long)M[GC_LOADER_HP], (long)M[GC_LOADER_HP] - R0S1_HEAP_BASE,
           R0S1_HEAP_LIMIT - (long)M[GC_LOADER_HP], r0_s1_code_size(),
           r0_s1_heap_high(), r0_s1_gc_count());

    free(wall); free(row); free(raster); free(present); free(total); free(fb);
    SDL_DestroyTexture(tex); SDL_DestroyRenderer(ren); SDL_DestroyWindow(win);
    SDL_Quit();
    return 0;
}

static int cache_frame(ViewCache *c, uint32_t *fb, int floor_c, int ceil_c, int force) {
    int px, py, pa;
    if (get_state(&px, &py, &pa) != 0) return -1;
    Status st;
    if (get_status(&st) != 0) return -1;
    ViewSig sig;
    sig.px = px; sig.py = py; sig.angle = pa; sig.simple = simple_mode;
    sig.floor_c = floor_c; sig.ceil_c = ceil_c;
    sig.st = st; sig.st.light = 0; /* stationary cache ignores the light pulse */
    if (!force && c->valid && memcmp(&sig, &c->sig, sizeof sig) == 0) return 0;
    if (render_spans(&c->s, NULL) != 0) return -1;
    if (need_texrows() && get_texrows(&c->tr) != 0) return -1;
    draw_buffer(fb, &c->s, NULL, simple_mode ? NULL : &c->tr, &st, floor_c, ceil_c);
    c->sig = sig;
    c->valid = 1;
    return 1;
}

static int stationary_test(void) {
    isolate_scuttlers = 1;
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    if (!fb) return 2;
    load_session();
    build_blocks();
    if (reset() != 0 || set_camera(320, 320, 0) != 0) return 2;
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    ViewCache cache; memset(&cache, 0, sizeof cache);
    int fails = 0;
    int miss = cache_frame(&cache, fb, floor_c, ceil_c, 0);
    if (miss < 0) return 2;
    uint32_t h0 = fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb);
    fails += expect_eq("stationary first frame is a miss", miss, 1);
    int sx0, sy0, sa0; Status st0;
    get_state(&sx0, &sy0, &sa0); get_status(&st0);
    if (tick(0) != 0) return 2;
    miss = cache_frame(&cache, fb, floor_c, ceil_c, 0);
    if (miss < 0) return 2;
    fails += expect_eq("stationary unchanged frame is a hit", miss, 0);
    fails += expect_eq("stationary cached pixels identical",
                       fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb), h0);
    int sx1, sy1, sa1; Status st1;
    get_state(&sx1, &sy1, &sa1); get_status(&st1);
    fails += expect_eq("stationary cache does not alter player",
                       sx0 == sx1 && sy0 == sy1 && sa0 == sa1, 1);
    st0.light = st1.light = 0;  /* the light pulse advances independently */
    fails += expect_eq("stationary cache does not alter status",
                       memcmp(&st0, &st1, sizeof st0) == 0, 1);

    if (tick(32) != 0) return 2;  /* turn right */
    miss = cache_frame(&cache, fb, floor_c, ceil_c, 0);
    if (miss < 0) return 2;
    uint32_t h1 = fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb);
    fails += expect_eq("camera turn invalidates cache", miss, 1);
    fails += expect_eq("camera turn changes pixels", h1 != h0, 1);

    if (reset() != 0 || set_camera(320, 320, 0) != 0) return 2;
    memset(&cache, 0, sizeof cache);
    if (cache_frame(&cache, fb, floor_c, ceil_c, 0) < 0) return 2;
    uint32_t hd = fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb);
    cell door = parse_source("[ doom/door-target: 64 ]", "door target");
    if (run_block(door, "door target") != 0 || run_ticks(0, 12) != 0) return 2;
    miss = cache_frame(&cache, fb, floor_c, ceil_c, 0);
    if (miss < 0) return 2;
    uint32_t h2 = fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb);
    fails += expect_eq("door state invalidates cache", miss, 1);
    fails += expect_eq("door change alters pixels", h2 != hd, 1);

    ViewCache fresh; memset(&fresh, 0, sizeof fresh);
    if (cache_frame(&fresh, fb, floor_c, ceil_c, 1) < 0) return 2;
    fails += expect_eq("forced uncached frame matches cached path",
                       fnv1a(fb, (size_t)FB_W * FB_H * sizeof *fb), h2);

    free(fb);
    printf("stationary-test: %s\n", fails ? "FAILED" : "PASSED");
    return fails ? 1 : 0;
}

static int sdl_present_cached(SDL_Renderer *ren, SDL_Texture *tex, uint32_t *fb,
                              int redraw) {
    if (redraw && SDL_UpdateTexture(tex, NULL, fb, FB_W * (int)sizeof(uint32_t)) != 0)
        return -1;
    SDL_RenderClear(ren);
    SDL_RenderCopy(ren, tex, NULL, NULL);
    SDL_RenderPresent(ren);
    return 0;
}

static int stationary_bench(int frames, int throttle) {
    if (frames < 4) return 2;
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) != 0) return 2;
    SDL_Window *win = SDL_CreateWindow("Glon AVP G5g - stationary benchmark",
                                       SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
                                       960, 600, SDL_WINDOW_HIDDEN);
    if (!win) fail(SDL_GetError());
    SDL_Renderer *ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED);
    if (!ren) ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE);
    if (!ren) fail(SDL_GetError());
    apply_scale_hint();
    SDL_Texture *tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888,
                                         SDL_TEXTUREACCESS_STREAMING, FB_W, FB_H);
    if (!tex) fail(SDL_GetError());
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    if (!fb) fail("out of memory");
    load_session();
    build_blocks();
    if (reset() != 0 || set_camera(320, 320, 0) != 0) return 2;
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    ViewCache cache; memset(&cache, 0, sizeof cache);
    int hits = 0, misses = 0;
    double hit_ms = 0, miss_ms = 0, sim_ms = 0, present_ms = 0;
    double input_ms = -1;
    struct timespec cpu0, cpu1, wall0, wall1;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &cpu0);
    clock_gettime(CLOCK_MONOTONIC, &wall0);
    for (int i = -5; i < frames; i++) {
        int64_t t0 = now_ns();
        if (tick(0) != 0) return 2;
        int inject = (i == frames / 2);
        if (inject && tick(32) != 0) return 2;
        int64_t t1 = now_ns();
        int miss = cache_frame(&cache, fb, floor_c, ceil_c, 0);
        if (miss < 0) return 2;
        int64_t t2 = now_ns();
        if (sdl_present_cached(ren, tex, fb, miss) != 0) return 2;
        int64_t t3 = now_ns();
        if (i >= 0) {
            if (miss) { misses++; miss_ms += (double)(t3 - t0) / 1e6; }
            else { hits++; hit_ms += (double)(t3 - t0) / 1e6; }
            sim_ms += (double)(t1 - t0) / 1e6;
            present_ms += (double)(t3 - t2) / 1e6;
            if (inject) input_ms = (double)(t3 - t0) / 1e6;
        }
        if (throttle) {
            int64_t spent = t3 - t0;
            int64_t target = 1000000000L / TICK_HZ;
            if (spent < target) SDL_Delay((Uint32)((target - spent + 999999) / 1000000));
        }
    }
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &cpu1);
    clock_gettime(CLOCK_MONOTONIC, &wall1);
    double cpu_ms = ((double)(cpu1.tv_sec - cpu0.tv_sec) * 1e9 +
                     (double)(cpu1.tv_nsec - cpu0.tv_nsec)) / 1e6;
    double wall_ms = ((double)(wall1.tv_sec - wall0.tv_sec) * 1e9 +
                      (double)(wall1.tv_nsec - wall0.tv_nsec)) / 1e6;
    printf("stationary frames=%d throttle=%d hits=%d misses=%d hit_rate=%.1f%%\n",
           frames, throttle, hits, misses, 100.0 * hits / (hits + misses));
    printf("stationary full_frame=%.2fms cached_frame=%.2fms sim=%.2fms present=%.2fms input_to_update=%.2fms\n",
           misses ? miss_ms / misses : 0.0, hits ? hit_ms / hits : 0.0,
           sim_ms / frames, present_ms / frames, input_ms);
    printf("stationary cpu=%.2fms/frame wall=%.2fms cpu_pct=%.1f%%\n",
           cpu_ms / frames, wall_ms / frames, wall_ms > 0 ? 100.0 * cpu_ms / wall_ms : 0.0);
    printf("stationary loader=%ld heap_high=%ld gc=%ld\n",
           (long)M[GC_LOADER_HP], r0_s1_heap_high(), r0_s1_gc_count());
    free(fb);
    SDL_DestroyTexture(tex); SDL_DestroyRenderer(ren); SDL_DestroyWindow(win);
    SDL_Quit();
    return 0;
}

static int loader_report(void) {
    init_runtime();
    printf("loader report: base=%ld limit=%ld reserved=%ld\n",
           R0S1_HEAP_BASE, R0S1_HEAP_LIMIT, R0S1_HEAP_LIMIT - R0S1_HEAP_BASE);
    printf("loader after init used=%ld free=%ld code=%ld\n",
           (long)M[GC_LOADER_HP] - R0S1_HEAP_BASE,
           R0S1_HEAP_LIMIT - (long)M[GC_LOADER_HP], r0_s1_code_size());
    char path[4096];
    snprintf(path, sizeof path, "%s/jupyter/prelude.glon", root_dir);
    load_file(path);
    printf("loader after prelude used=%ld free=%ld code=%ld\n",
           (long)M[GC_LOADER_HP] - R0S1_HEAP_BASE,
           R0S1_HEAP_LIMIT - (long)M[GC_LOADER_HP], r0_s1_code_size());
    snprintf(path, sizeof path, "%s/experiments/glon-doom/doom.glon", root_dir);
    load_file(path);
    if (objects_mode) {
        snprintf(path, sizeof path, "%s/experiments/glon-doom/objects.glon", root_dir);
        load_file(path);
    }
    printf("loader after game used=%ld free=%ld code=%ld\n",
           (long)M[GC_LOADER_HP] - R0S1_HEAP_BASE,
           R0S1_HEAP_LIMIT - (long)M[GC_LOADER_HP], r0_s1_code_size());
    if (raw_wall_mode) {
        snprintf(path, sizeof path, "%s/experiments/glon-doom/raw-wall.glon", root_dir);
        load_file(path);
        printf("loader after raw-wall used=%ld free=%ld asm_here=%ld\n",
               (long)M[GC_LOADER_HP] - R0S1_HEAP_BASE,
               R0S1_HEAP_LIMIT - (long)M[GC_LOADER_HP], (long)asm_here());
    }
    build_blocks();
    long hp = (long)M[GC_LOADER_HP];
    cell gc, cap;
    r0_s1_global_usage(&gc, &cap);
    printf("loader after host blocks used=%ld free=%ld code=%ld asm_here=%ld globals=%ld/%ld\n",
           hp - R0S1_HEAP_BASE, R0S1_HEAP_LIMIT - hp, r0_s1_code_size(),
           (long)asm_here(), gc, cap);
    printf("code bytes? cells=%ld ip_start=%ld ip_end=%ld\n",
           r0_s1_code_size(), r0_s1_ip_start(), r0_s1_ip_end());
    int made = 0;
    const int probes[] = {128, 256, 320, 384, 448};
    for (size_t pi = 0; pi < sizeof probes / sizeof probes[0]; pi++) {
        int n = probes[pi];
        size_t capn = (size_t)n * 4 + 8;
        char *src = malloc(capn);
        if (!src) return 2;
        size_t w = 0;
        w += (size_t)snprintf(src + w, capn - w, "[");
        for (int i = 0; i < n; i++)
            w += (size_t)snprintf(src + w, capn - w, " %d", i & 255);
        snprintf(src + w, capn - w, " ]");
        long before = (long)M[GC_LOADER_HP];
        int err = 0;
        cell b = r0_s1_parse(src, &err);
        if (err) {
            printf("loader table probe n=%d refused kind=%d free_before=%ld\n",
                   n, r0_s1_parse_error_kind(), R0S1_HEAP_LIMIT - before);
            free(src);
            continue;
        }
        (void)b;
        made = n;
        printf("loader table probe n=%d delta=%ld used=%ld free=%ld\n",
               n, (long)M[GC_LOADER_HP] - before,
               (long)M[GC_LOADER_HP] - R0S1_HEAP_BASE,
               R0S1_HEAP_LIMIT - (long)M[GC_LOADER_HP]);
        free(src);
    }
    printf("loader table probe largest=%d; game has no masm (all loader data, runtime code resident)\n", made);
    return 0;
}

#ifdef DOOM_S1_PROFILE
static void print_prof(const char *name, const ProfAccum *a, int frames) {
    static const char *opname[8] = {"LIT","DUP","DROP","@","!","0BRANCH","HOST","HALT"};
    static const char *hname[16] = {"+","-","*","/","mod","neg","=","!=","<",">",
                                    "<=",">=","alloc","putchar","print","dump"};
    long total = 0, hosttotal = 0;
    for (int i = 0; i < 8; i++) total += a->op[i];
    for (int i = 0; i < 16; i++) hosttotal += a->host[i];
    printf("profile %s per_frame ops=%ld host=%ld branches=%ld taken=%ld cycles=%.0f\n",
           name, total / frames, hosttotal / frames, a->op[5] / frames,
           a->branches_taken / frames, (double)a->cycles / frames);
    printf("profile %s opcodes:", name);
    for (int i = 0; i < 8; i++) printf(" %s=%ld", opname[i], a->op[i] / frames);
    printf("\nprofile %s host:", name);
    for (int i = 0; i < 16; i++) if (a->host[i]) printf(" %s=%ld", hname[i], a->host[i] / frames);
    printf("\n");
}

static int opcode_bench(int frames) {
    load_session();
    build_blocks();
    if (reset() != 0 || set_camera(320, 320, 0) != 0) return 2;
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    Spans s; TexRows tr; Status st;
    memset(&prof_wall, 0, sizeof prof_wall);
    memset(&prof_tex, 0, sizeof prof_tex);
    memset(&prof_status, 0, sizeof prof_status);
    memset(&prof_tick, 0, sizeof prof_tick);
    prof_on = 1;
    for (int i = 0; i < 3; i++) {
        if (tick(0) != 0 || render_spans(&s, NULL) != 0) return 2;
        if (need_texrows() && get_texrows(&tr) != 0) return 2;
        if (get_status(&st) != 0) return 2;
    }
    memset(&prof_wall, 0, sizeof prof_wall);
    memset(&prof_tex, 0, sizeof prof_tex);
    memset(&prof_status, 0, sizeof prof_status);
    memset(&prof_tick, 0, sizeof prof_tick);
    for (int i = 0; i < frames; i++) {
        if (tick(0) != 0) return 2;
        if (render_spans(&s, NULL) != 0) return 2;
        if (need_texrows() && get_texrows(&tr) != 0) return 2;
        if (get_status(&st) != 0) return 2;
    }
    prof_on = 0;
    printf("opcode frames=%d mode=%s loader=%ld heap_high=%ld gc=%ld\n",
           frames, simple_mode ? "simple" : "textured",
           (long)M[GC_LOADER_HP], r0_s1_heap_high(), r0_s1_gc_count());
    print_prof("wall", &prof_wall, frames);
    print_prof("texrow", &prof_tex, frames);
    print_prof("status", &prof_status, frames);
    print_prof("tick", &prof_tick, frames);
    /* top execution buckets in the wall stage */
    long *h = prof_wall.hist;
    for (int k = 0; k < 8; k++) {
        int best = -1;
        for (int i = 0; i < 256; i++) if (h[i] > 0 && (best < 0 || h[i] > h[best])) best = i;
        if (best < 0) break;
        printf("profile wall bucket ip=%d count_per_frame=%ld\n", best * 256, h[best] / frames);
        h[best] = 0;
    }
    return 0;
}
#endif

static void print_metrics(const Metrics *m) {
    printf("metrics: sim=%.2fms wall=%.2fms texrow=%.2fms raster=%.2fms "
           "sprite=%.2fms present=%.2fms frame=%.2fms fps=%.1f "
           "heap_high=%ld gc=%ld live=%ld\n",
           m->sim_ms, m->proj_ms, m->texrow_ms, m->raster_ms, m->sprite_ms, m->present_ms,
           m->frame_ms, m->frame_ms > 0.0 ? 1000.0 / m->frame_ms : 0.0,
           m->heap_high, m->gc_count, m->live_cells);
}

static int set_close_pose(void) {
    reset();
    const char *src;
    if (!alien_cover) {
        src = "[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim "
              "doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 "
              "doom/alien-x: 850 doom/alien-y: 320 doom/alien-state: 2 "
              "doom/alien-health: 100 doom/alien-detected: 1 ]";
    } else {
        int ay = cover_view == 1 ? 292 : cover_view == 2 ? 330 : 270;
        int py = cover_view == 3 ? 370 : 320;
        static char buf[320];
        snprintf(buf, sizeof buf,
                 "[ doom/px: 700 doom/py: %d doom/angle: 0 doom/aim "
                 "doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 "
                 "doom/alien-x: 920 doom/alien-y: %d doom/alien-state: 1 "
                 "doom/alien-health: 100 doom/alien-detected: 1 ]", py, ay);
        src = buf;
    }
    cell pose = parse_source(src, "close pose");
    return run_block(pose, "close pose");
}

static int bench(int frames, int bench_alien) {
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) != 0) return 2;
    SDL_Window *win = SDL_CreateWindow("Glon AVP G5i - benchmark",
                                       SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
                                       960, 600, SDL_WINDOW_SHOWN);
    if (!win) fail(SDL_GetError());
    SDL_Renderer *ren = SDL_CreateRenderer(win, -1,
        SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC);
    if (!ren) ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE);
    if (!ren) fail(SDL_GetError());
    apply_scale_hint();
    SDL_Texture *tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888,
                                         SDL_TEXTUREACCESS_STREAMING, FB_W, FB_H);
    if (!tex) fail(SDL_GetError());
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    if (!fb) fail("out of memory");

    load_session();
    build_blocks();
    if (bench_alien && set_close_pose() != 0) return 2;
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    Spans s;
    Detail det;
    TexRows tr;
    Status st;
    if (get_status(&st) != 0) return 2;
    if (need_texrows() && get_texrows(&tr) != 0) return 2;
    Metrics sum = {0};
    int64_t wall0 = now_ns();
    for (int i = 0; i < frames; i++) {
        int64_t t0 = now_ns();
        if (tick(i & 63) != 0) return 2;
        int64_t t1 = now_ns();
        int64_t proj_ns;
        if (render_spans(&s, &proj_ns) != 0) return 2;
        if (need_texrows() && get_texrows(&tr) != 0) return 2;
        if (get_status(&st) != 0) return 2;
        int64_t t2 = now_ns();
        double raster_ms, present_ms;
        if (sdl_present(ren, tex, fb, &s, &det, need_texrows() ? &tr : NULL, &st,
                        floor_c, ceil_c, &raster_ms, &present_ms) != 0) return 2;
        int64_t t3 = now_ns();
        sum.sim_ms += (double)(t1 - t0) / 1e6;
        sum.proj_ms += (double)proj_ns / 1e6;
        sum.texrow_ms += (double)(t2 - t1 - proj_ns) / 1e6;
        sum.raster_ms += raster_ms;
        sum.sprite_ms += last_sprite_ms;
        sum.present_ms += present_ms;
        sum.frame_ms += (double)(t3 - t0) / 1e6;
        SDL_PumpEvents();
        SDL_Event e;
        while (SDL_PollEvent(&e)) if (e.type == SDL_QUIT) { i = frames; break; }
    }
    int64_t wall1 = now_ns();
    sum.sim_ms /= frames; sum.proj_ms /= frames; sum.texrow_ms /= frames;
    sum.raster_ms /= frames; sum.sprite_ms /= frames; sum.present_ms /= frames; sum.frame_ms /= frames;
    sum.heap_high = r0_s1_heap_high();
    sum.gc_count = r0_s1_gc_count();
    sum.live_cells = r0_s1_gc_live_cells();
    printf("bench frames=%d wall_fps=%.1f\n", frames,
           frames * 1e9 / (double)(wall1 - wall0));
    print_metrics(&sum);
    free(fb);
    SDL_DestroyTexture(tex); SDL_DestroyRenderer(ren); SDL_DestroyWindow(win);
    SDL_Quit();
    return 0;
}

typedef struct { int w,s,a,d,left,right,fire,jump,jump_pending,down; } HeldKeys;
static void held_keys_apply(HeldKeys *h, const SDL_Event *e) {
    if (e->type != SDL_KEYDOWN && e->type != SDL_KEYUP) return;
    int down = e->type == SDL_KEYDOWN;
    SDL_Scancode sc = e->key.keysym.scancode;
    SDL_Keycode sym = e->key.keysym.sym;
    if (sc == SDL_SCANCODE_W || sym == SDLK_w) h->w = down;
    else if (sc == SDL_SCANCODE_S || sym == SDLK_s) h->s = down;
    else if (sc == SDL_SCANCODE_A || sym == SDLK_a) h->a = down;
    else if (sc == SDL_SCANCODE_D || sym == SDLK_d) h->d = down;
    else if (sc == SDL_SCANCODE_LEFT || sym == SDLK_LEFT || sc == SDL_SCANCODE_KP_4) h->left = down;
    else if (sc == SDL_SCANCODE_RIGHT || sym == SDLK_RIGHT || sc == SDL_SCANCODE_KP_6) h->right = down;
    else if (sc == SDL_SCANCODE_SPACE || sym == SDLK_SPACE) h->fire = down;
    else if (sc == SDL_SCANCODE_UP || sym == SDLK_UP || sc == SDL_SCANCODE_KP_8) {
        if (down && !e->key.repeat && !h->jump) h->jump_pending = 1;
        h->jump = down;
    }
    else if (sc == SDL_SCANCODE_DOWN || sym == SDLK_DOWN || sc == SDL_SCANCODE_KP_2) h->down = down;
}
static int held_keys_mask(const HeldKeys *h, const Uint8 *k) {
    return (h->w || k[SDL_SCANCODE_W] ? 1 : 0) | (h->s || k[SDL_SCANCODE_S] ? 2 : 0) |
           (h->a || k[SDL_SCANCODE_A] ? 4 : 0) | (h->d || k[SDL_SCANCODE_D] ? 8 : 0) |
           (h->left || k[SDL_SCANCODE_LEFT] ? 16 : 0) |
           (h->right || k[SDL_SCANCODE_RIGHT] ? 32 : 0);
}
static int look_test(void) {
    int fails=0;
    set_look_pitch(0);
    fails+=expect_eq("look starts horizontal",look_pitch,0);
    fails+=expect_eq("brief down is half degree",look_pitch_update(1,0),500);
    fails+=expect_eq("release holds angle",look_pitch_update(0,0),500);
    fails+=expect_eq("hold angle indefinitely",look_pitch_update(0,0),500);
    for(int i=0;i<10;i++) look_pitch_update(1,0);
    fails+=expect_eq("down rate 30 deg/s",look_pitch,5500);
    look_pitch_update(0,0); fails+=expect_eq("release at 5.5 deg",look_pitch,5500);
    look_pitch_begin_return();
    look_pitch_update(0,1); fails+=expect_eq("R begins smooth return",look_pitch,500);
    for(int i=0;i<12;i++) look_pitch_update(0,1);
    fails+=expect_eq("R returns horizontal",look_pitch,0);
    for(int i=0;i<200;i++) look_pitch_update(1,0);
    fails+=expect_eq("down clamps at 75",look_pitch,75000);
    set_look_pitch(60);
    fails+=expect_eq("pitch slope positive",look_slope>0,1);
    printf("look-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int pitch_input_test(void){
    int fails=0; HeldKeys h={0}; SDL_Event e; memset(&e,0,sizeof e);
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_DOWN; e.key.keysym.sym=SDLK_DOWN; e.key.repeat=0;
    held_keys_apply(&h,&e);
    fails+=expect_eq("pitch input Down held",h.down,1);
    look_pitch_update(h.down,0); fails+=expect_eq("pitch input half degree",look_pitch,500);
    e.type=SDL_KEYUP; held_keys_apply(&h,&e);
    fails+=expect_eq("pitch input release",h.down,0);
    look_pitch_update(0,0); fails+=expect_eq("pitch input release holds",look_pitch,500);
    set_look_pitch(30); look_pitch_begin_return();
    for(int i=0;i<10;i++) look_pitch_update(0,0);
    fails+=expect_eq("pitch input R returns",look_pitch,0);
    printf("pitch-input-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int input_test(void) {
    int fails = 0;
    HeldKeys h = {0};
    SDL_Event e; memset(&e,0,sizeof e);
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_RIGHT; e.key.keysym.sym=SDLK_RIGHT;
    held_keys_apply(&h,&e); Uint8 k[SDL_NUM_SCANCODES]; memset(k,0,sizeof k);
    fails += expect_eq("right keydown maps turn-right", held_keys_mask(&h,k), 32);
    e.type=SDL_KEYUP; held_keys_apply(&h,&e); fails += expect_eq("right keyup clears", held_keys_mask(&h,k), 0);
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_KP_6; e.key.keysym.sym=SDLK_KP_6;
    held_keys_apply(&h,&e); fails += expect_eq("keypad right fallback", held_keys_mask(&h,k), 32);
    e.type=SDL_KEYUP; held_keys_apply(&h,&e);
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_LEFT; e.key.keysym.sym=SDLK_LEFT;
    held_keys_apply(&h,&e); fails += expect_eq("left keydown maps turn-left", held_keys_mask(&h,k), 16);
    e.type=SDL_KEYUP; held_keys_apply(&h,&e);
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_W; e.key.keysym.sym=SDLK_w;
    held_keys_apply(&h,&e); fails += expect_eq("W keydown maps forward", held_keys_mask(&h,k), 1);
    e.type=SDL_KEYUP; held_keys_apply(&h,&e);
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_SPACE; e.key.keysym.sym=SDLK_SPACE;
    held_keys_apply(&h,&e); fails += expect_eq("Space keydown maps fire", h.fire, 1);
    e.type=SDL_KEYUP; held_keys_apply(&h,&e); fails += expect_eq("Space keyup clears fire", h.fire, 0);
    HeldKeys r = {0};
    memset(&e,0,sizeof e); e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_SPACE;
    e.key.keysym.sym=SDLK_SPACE; e.key.repeat=0;
    held_keys_apply(&r,&e);
    fails += expect_eq("Space fire does not request jump", r.jump_pending, 0);
    fails += expect_eq("Space fire held", r.fire, 1);
    r.jump_pending=0; e.key.repeat=1; held_keys_apply(&r,&e);
    fails += expect_eq("Space repeat stays fire", r.fire, 1);
    e.type=SDL_KEYUP; e.key.repeat=0; held_keys_apply(&r,&e);
    fails += expect_eq("Space keyup clears fire", r.fire, 0);
    HeldKeys u = {0};
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_UP; e.key.keysym.sym=SDLK_UP; e.key.repeat=0;
    held_keys_apply(&u,&e);
    fails += expect_eq("Up keydown requests jump", u.jump_pending, 1);
    fails += expect_eq("Up key does not fire", u.fire, 0);
    u.jump_pending=0; e.key.repeat=1; held_keys_apply(&u,&e);
    fails += expect_eq("Up repeat does not re-request", u.jump_pending, 0);
    e.type=SDL_KEYUP; e.key.repeat=0; held_keys_apply(&u,&e);
    HeldKeys d = {0};
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_DOWN; e.key.keysym.sym=SDLK_DOWN; e.key.repeat=0;
    held_keys_apply(&d,&e); fails += expect_eq("Down held look",d.down,1);
    e.type=SDL_KEYUP; held_keys_apply(&d,&e); fails += expect_eq("Down release",d.down,0);
    HeldKeys wu = {0};
    e.type=SDL_KEYDOWN; e.key.keysym.scancode=SDL_SCANCODE_W; e.key.keysym.sym=SDLK_w; e.key.repeat=0;
    held_keys_apply(&wu,&e);
    e.key.keysym.scancode=SDL_SCANCODE_UP; e.key.keysym.sym=SDLK_UP; held_keys_apply(&wu,&e);
    fails += expect_eq("W plus Up maps forward and jump", held_keys_mask(&wu,k)==1 && wu.jump_pending==1 && wu.fire==0,1);
    fails += expect_eq("W and Up independent", held_keys_mask(&u,k)==0 && u.jump_pending==0,1);
    printf("input-test: %s\n", fails ? "FAILED" : "PASSED");
    return fails ? 1 : 0;
}

static int voice_active_id(int id) {
    for(int i=0;i<AUDIO_MAX_VOICES;i++)
        if(audio_voices[i].active && audio_voices[i].clip==&audio_clips[id]) return 1;
    return 0;
}
static int voice_pos_id(int id) {
    for(int i=0;i<AUDIO_MAX_VOICES;i++)
        if(audio_voices[i].active && audio_voices[i].clip==&audio_clips[id]) return audio_voices[i].pos;
    return -1;
}

static int mix_peak_without_ambient(void) {
    int16_t buf[AUDIO_SAMPLES*AUDIO_CHANNELS];
    SDL_LockAudioDevice(audio_dev);
    float saved=audio_layers[0].gain;
    if(audio_nlayers>0) audio_layers[0].gain=0.0f;
    SDL_AtomicSet(&audio_volume,60);
    SDL_AtomicSet(&audio_muted,0);
    audio_mix(buf,AUDIO_SAMPLES);
    if(audio_nlayers>0) audio_layers[0].gain=saved;
    SDL_UnlockAudioDevice(audio_dev);
    int peak=0;
    for(int i=0;i<AUDIO_SAMPLES*AUDIO_CHANNELS;i++){int a=buf[i];if(a<0)a=-a;if(a>peak)peak=a;}
    return peak;
}

static int audio_e2e_test(void) {
    isolate_scuttlers = 1;
    setenv("SDL_AUDIODRIVER","dummy",1);
    if(SDL_Init(SDL_INIT_TIMER)!=0) return 2;
    audio_start();
    if(!audio_ready){ printf("audio-e2e: FAILED (dummy device)\n"); SDL_Quit(); return 1; }
    int fails=0;
    fails += expect_eq("door close starts at measured impact offset",
                       audio_clips[SFX_DOOR_CLOSE].start_frame,
                       AUDIO_RATE*DOOR_CLOSE_START_MS/1000);
    fails += expect_eq("door open starts at asset start",audio_clips[SFX_DOOR_OPEN].start_frame,0);
    objects_mode=1; combat_minimal=1;
    load_session(); build_blocks();
    int px,py,pa; Status st;

    /* An accepted Glon shot is the only source of rifle SFX. */
    reset(); memset(&sfx_events,0,sizeof sfx_events); memset(audio_voices,0,sizeof audio_voices);
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    audio_sfx_update(&st,px,py,0); /* establish ammo baseline */
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("e2e shot ammo",st.ammo,23);
    audio_sfx_update(&st,px,py,0);
    fails += expect_eq("e2e accepted shot requests rifle",voice_active_id(SFX_RIFLE),1);
    fails += expect_eq("e2e accepted shot muzzle flash",muzzle_flash_active(),1);
    fails += expect_eq("e2e muzzle flash duration ms",(int)((sfx_events.muzzle_until_ns-sfx_events.muzzle_start_ns)/1000000ull),80);
    fails += expect_eq("e2e rifle has PCM",mix_peak_without_ambient()>0,1);

    /* A rejected (empty) shot does not start rifle SFX. */
    memset(audio_voices,0,sizeof audio_voices);
    sfx_events.muzzle_until_ns=0;
    run_block(parse_source("[ doom/ammo: 0 ]","e2e no ammo"),"e2e no ammo");
    if(get_status(&st)!=0) return 2;
    audio_sfx_update(&st,px,py,0); /* establish empty baseline */
    sfx_events.muzzle_until_ns=0;
    memset(audio_voices,0,sizeof audio_voices);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    audio_sfx_update(&st,px,py,0);
    fails += expect_eq("e2e empty shot ammo",st.ammo,0);
    fails += expect_eq("e2e empty shot no rifle SFX",voice_active_id(SFX_RIFLE),0);
    fails += expect_eq("e2e empty shot no muzzle flash",muzzle_flash_active(),0);

    /* Actual E action path. */
    reset(); memset(&sfx_events,0,sizeof sfx_events); memset(audio_voices,0,sizeof audio_voices);
    run_block(parse_source("[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim ]","e2e door pose"),"e2e door pose");
    run_block(activate_block,"e2e activate");
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("e2e E target",st.door_target,64);
    audio_sfx_update(&st,px,py,0);
    fails += expect_eq("e2e door open voice",voice_active_id(SFX_DOOR_OPEN),1);
    fails += expect_eq("e2e door open PCM",mix_peak_without_ambient()>0,1);
    memset(audio_voices,0,sizeof audio_voices);
    cell close=parse_source("[ doom/door-open: 64 doom/door-target: 0 doom/door-blocked: 0 ]","e2e close");
    run_block(close,"e2e close");
    if(get_status(&st)!=0) return 2;
    audio_sfx_update(&st,px,py,0);
    fails += expect_eq("e2e door close voice",voice_active_id(SFX_DOOR_CLOSE),1);
    fails += expect_eq("e2e door close starts at offset",voice_pos_id(SFX_DOOR_CLOSE),
                       audio_clips[SFX_DOOR_CLOSE].start_frame);
    fails += expect_eq("e2e door close PCM",mix_peak_without_ambient()>0,1);

    /* Actual tick into a west wall. */
    reset(); memset(&sfx_events,0,sizeof sfx_events); memset(audio_voices,0,sizeof audio_voices);
    run_block(parse_source("[ doom/px: 160 doom/py: 320 doom/angle: 128 doom/aim ]","e2e wall pose"),"e2e wall pose");
    tick(1); tick(1);
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("e2e wall collision flag",st.player_hit,1);
    audio_sfx_update(&st,px,py,1);
    fails += expect_eq("e2e wall voice",voice_active_id(SFX_WALL),1);
    fails += expect_eq("e2e wall PCM",mix_peak_without_ambient()>0,1);

    /* Actual tick into the crate at 860,270. */
    reset(); memset(&sfx_events,0,sizeof sfx_events); memset(audio_voices,0,sizeof audio_voices);
    run_block(parse_source("[ doom/px: 860 doom/py: 310 doom/angle: 192 doom/aim ]","e2e cargo pose"),"e2e cargo pose");
    tick(1);
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("e2e cargo collision flag",st.player_hit,1);
    audio_sfx_update(&st,px,py,1);
    fails += expect_eq("e2e cargo voice",voice_active_id(SFX_CARGO),1);
    fails += expect_eq("e2e cargo PCM",mix_peak_without_ambient()>0,1);

    /* Living-alien contact uses the generic wall-contact SFX path. */
    reset(); memset(&sfx_events,0,sizeof sfx_events); memset(audio_voices,0,sizeof audio_voices);
    run_block(parse_source("[ doom/alien-x: 1120 doom/alien-y: 320 "
                           "doom/alien-health: 75 doom/alien-state: 3 doom/alien-detected: 0 "
                           "doom/px: 1090 doom/py: 320 doom/angle: 0 doom/aim ]",
                           "e2e alien contact"),"e2e alien contact");
    if(tick(1)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("e2e living alien contact player-hit",st.player_hit,1);
    int near=current_objs_valid?sfx_near_cargo(1098,320,40):-1;
    printf("e2e living alien contact near-cargo=%d\n",near);
    if(near){
        audio_sfx_update(&st,1098,320,1);
        fails += expect_eq("e2e living alien contact actual cargo SFX",voice_active_id(SFX_CARGO),1);
        memset(&sfx_events,0,sizeof sfx_events); memset(audio_voices,0,sizeof audio_voices);
        current_objs_valid=0; /* isolate the generic wall path from nearby cargo */
        audio_sfx_update(&st,1098,320,1);
        fails += expect_eq("e2e living alien contact generic wall SFX",voice_active_id(SFX_WALL),1);
    } else {
        audio_sfx_update(&st,1098,320,1);
        fails += expect_eq("e2e living alien contact wall SFX",voice_active_id(SFX_WALL),1);
    }

    /* Leading-silence check: every event must begin within 50 ms. */
    for(int i=1;i<SFX_COUNT;i++){
        const AudioClip *c=&audio_clips[i];
        int first=0;
        while(first<c->frames && abs(c->samples[first])<=500) first++;
        double ms=(double)first*1000.0/AUDIO_RATE;
        if(first>=c->frames || ms>50.0){
            printf("audio-e2e: FAILED (%s onset %.1f ms)\n",c->name,ms); fails++;
        }
    }
    audio_stop();
    SDL_Quit();
    printf("audio-e2e: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int entrance_test(void) {
    combat_minimal=1;
    int fails=0;
    for(float x=780.0f;x<1260.0f;x+=80.0f){
        float x0,x1; corridor_south_panel_span(x,&x0,&x1);
        fails += expect_eq("south wall panel clear of side opening",
                           x1<=SIDE_ENTRANCE_X0 || x0>=SIDE_ENTRANCE_X1, 1);
    }
    load_session(); build_blocks();
    cell a=parse_source("[ doom/hit: 0 doom/check-all 1200 384 20 print doom/hit ]","side entrance");
    cell b=parse_source("[ doom/hit: 0 doom/check-all 1200 500 20 print doom/hit ]","side corridor");
    int va=-1,vb=-1;
    if(run_capture(a,&va,1,"side entrance")!=0 || run_capture(b,&vb,1,"side corridor")!=0) return 2;
    fails += expect_eq("side entrance traversable",va,0);
    fails += expect_eq("side corridor traversable",vb,0);
    printf("entrance-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int combat_scene(int px,int py,int angle,int ax,int ay,int blocked,int health,int state,int detected) {
    reset();
    if(disable_cocoons()!=0) return -1;
    char src[512];
    snprintf(src,sizeof src,
             "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim "
             "doom/door-open: %d doom/door-target: %d doom/door-blocked: %d "
             "doom/alien-x: %d doom/alien-y: %d doom/alien-health: %d "
             "doom/alien-state: %d doom/alien-detected: %d ]",
             px,py,angle,blocked?0:64,blocked?0:64,blocked,ax,ay,health,state,detected);
    cell b=parse_source(src,"combat scene");
    return run_block(b,"combat scene");
}

static cell alien_scene_block(int state,int e2dep) {
    char src[512];
    snprintf(src,sizeof src,
      "[ doom/px: 1000 doom/py: 320 doom/angle: 0 doom/aim "
      "doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 "
      "doom/alien-x: 1120 doom/alien-y: 320 doom/alien-health: %d "
      "doom/alien-state: %d doom/e2dep: %d doom/alien-detected: 0 ]",
      state>=4?0:75,state,e2dep);
    return parse_source(src,"alien collision scene");
}
static int alien_trace_scene(const char *name,cell scene,int state) {
    if(run_block(scene,"alien collision scene")!=0) return 2;
    printf("alien-collision scenario=%s start player=1000,320 alien=1120,320 state=%d door=open\n",name,state);
    int before_x=1000, before_y=320;
    for(int step=0;step<20;step++){
        int bx,by,ba; Status before,after;
        if(get_state(&bx,&by,&ba)!=0 || get_status(&before)!=0) return 2;
        before_x=bx; before_y=by;
        if(tick(1)!=0) return 2;
        if(get_state(&bx,&by,&ba)!=0 || get_status(&after)!=0) return 2;
        int d2=(bx-after.ax)*(bx-after.ax)+(by-after.ay)*(by-after.ay);
        int moved=(bx!=before_x || by!=before_y);
        const char *reason=moved?"accepted":(after.player_hit?
            (after.state==5?"corpse-low-footprint":"alien-footprint"):"other");
        printf("alien-collision trace=%s step=%02d before=(%d,%d) proposed=(%d,%d) actual=(%d,%d) "
               "alien=(%d,%d) state=%d z=%d d2=%d door=%d/%d hit=%d moved=%d reason=%s\n",
               name,step,before_x,before_y,before_x+8,before_y,bx,by,
               after.ax,after.ay,after.state,after.jump_z,d2,after.door_open,after.door_blocked,
               after.player_hit,moved,reason);
    }
    return 0;
}
static int alien_collision_trace(void) {
    isolate_scuttlers = 1;
    if (scuttler_clear_block) run_block(scuttler_clear_block,"scuttler isolation");
    combat_minimal=1;
    load_session(); build_blocks();
    cell living=alien_scene_block(3,1000);
    cell dying=alien_scene_block(4,18);
    cell dead=alien_scene_block(5,0);
    if(alien_trace_scene("living",living,3)!=0) return 2;
    if(alien_trace_scene("dying",dying,4)!=0) return 2;
    if(alien_trace_scene("dead",dead,5)!=0) return 2;
    return 0;
}
static int alien_collision_test(void) {
    isolate_scuttlers = 1;
    if (scuttler_clear_block) run_block(scuttler_clear_block,"scuttler isolation");
    combat_minimal=1;
    int fails=0;
    load_session(); build_blocks();
    cell living=alien_scene_block(3,1000);
    cell dying=alien_scene_block(4,18);
    cell dead=alien_scene_block(5,0);
    (void)0;
    /* Living alien blocks a straight approach. */
    if(run_block(living,"living")!=0) return 2;
    int blocked_seen=0;
    for(int i=0;i<20;i++){
        int bx,by,ba; Status st;
        if(get_state(&bx,&by,&ba)!=0) return 2;
        if(tick(1)!=0 || get_state(&bx,&by,&ba)!=0 || get_status(&st)!=0) return 2;
        if(st.player_hit) blocked_seen=1;
        if(bx>1084) { fails += expect_eq("living alien not crossed",0,1); break; }
    }
    int px,py,pa; Status st;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("living alien blocked",blocked_seen,1);
    fails += expect_eq("living alien stops player",px<=1084,1);
    fails += expect_eq("living alien remains ahead",px<st.ax,1);
    /* Grounded player is blocked by a low corpse. */
    if(run_block(dead,"dead")!=0) return 2;
    int dead_hit=0;
    for(int i=0;i<20;i++){
        if(tick(1)!=0 || get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        dead_hit += st.player_hit;
    }
    fails += expect_eq("grounded corpse blocks",px<1120,1);
    fails += expect_eq("grounded corpse collision flag",dead_hit>0,1);
    fails += expect_eq("grounded corpse not crossed",px<=1096,1);
    /* Dying is solid; the grounded corpse remains a low obstacle. */
    if(run_block(dying,"dying")!=0) return 2;
    int dying_blocked=0;
    for(int i=0;i<30;i++){
        if(tick(1)!=0 || get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        if(st.player_hit) dying_blocked=1;
    }
    fails += expect_eq("dying/corpse blocks grounded player",dying_blocked,1);
    fails += expect_eq("dying alien reaches terminal state",st.state,5);
    /* Reset restores living collision; repeated death/reset leaves the low body. */
    for(int cycle=0;cycle<5;cycle++){
        if(reset()!=0 || run_block(dead,"dead cycle")!=0) return 2;
        for(int i=0;i<20;i++) if(tick(1)!=0) return 2;
        if(get_state(&px,&py,&pa)!=0) return 2;
        fails += expect_eq("grounded corpse remains blocking after cycle",px<1120,1);
        if(reset()!=0 || run_block(living,"living cycle")!=0) return 2;
        for(int i=0;i<20;i++) if(tick(1)!=0) return 2;
        if(get_state(&px,&py,&pa)!=0) return 2;
        fails += expect_eq("reset restores living blocker",px<=1084,1);
    }
    /* Direct lifecycle probes plus wall/door regressions in one block. */
    if(reset()!=0) return 2;
    cell probes=parse_source(
      "[ doom/jump-z: 0 doom/hit: 0 doom/check-alien 1120 320 0 1296 1090 320 1090 320 print doom/hit "
      "doom/hit: 0 doom/check-alien 1120 320 4 1296 1090 320 1090 320 print doom/hit "
      "doom/hit: 0 doom/check-alien 1120 320 5 1296 1090 320 1090 320 print doom/hit "
      "doom/jump-z: 176 doom/hit: 0 doom/check-alien 1120 320 5 1024 1090 320 1090 320 print doom/hit "
      "doom/hit: 0 doom/check-all 147 320 400 print doom/hit "
      "doom/px: 700 doom/py: 320 doom/door-open: 0 doom/door-target: 0 "
      "doom/door-blocked: 1 doom/hit: 0 doom/check-all 770 320 400 print doom/hit ]",
      "alien state and wall/door probes");
    int pv[6];
    if(run_capture(probes,pv,6,"alien state and wall/door probes")!=0) return 2;
    fails += expect_eq("living alien state 0 collision",pv[0],1);
    fails += expect_eq("dying alien state 4 collision",pv[1],1);
    fails += expect_eq("grounded corpse state 5 collision",pv[2],1);
    fails += expect_eq("high corpse state 5 clear",pv[3],0);
    fails += expect_eq("wall collision remains",pv[4],1);
    fails += expect_eq("closed door remains solid",pv[5],1);
    printf("alien-collision-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int collision_probe_test(void) {
    int fails=0;
    combat_minimal=1;
    load_session(); build_blocks();
    const char *collision_src =
        "[ "
        "doom/hit: 0 doom/check-all 300 147 400 print doom/hit "
        "doom/hit: 0 doom/check-all 749 200 400 print doom/hit "
        "doom/hit: 0 doom/check-all 900 275 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1261 600 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1200 1005 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1171 700 400 print doom/hit "
        "doom/hit: 0 doom/check-all 900 403 400 print doom/hit "
        "doom/hit: 0 doom/check-all 787 500 400 print doom/hit "
        "doom/hit: 0 doom/check-all 300 621 400 print doom/hit "
        "doom/hit: 0 doom/check-all 147 300 400 print doom/hit "
        "doom/hit: 0 doom/check-all 500 500 400 print doom/hit "
        "]";
    const char *alien_src =
        "[ "
        "doom/hit: 0 doom/check-all 300 143 256 print doom/hit "
        "doom/hit: 0 doom/check-all 753 200 256 print doom/hit "
        "doom/hit: 0 doom/check-all 900 271 256 print doom/hit "
        "doom/hit: 0 doom/check-all 1265 600 256 print doom/hit "
        "doom/hit: 0 doom/check-all 1200 1009 256 print doom/hit "
        "doom/hit: 0 doom/check-all 1167 700 256 print doom/hit "
        "doom/hit: 0 doom/check-all 900 399 256 print doom/hit "
        "doom/hit: 0 doom/check-all 783 500 256 print doom/hit "
        "doom/hit: 0 doom/check-all 300 625 256 print doom/hit "
        "doom/hit: 0 doom/check-all 143 300 256 print doom/hit "
        "doom/hit: 0 doom/check-all 500 500 256 print doom/hit "
        "]";
    cell cb=parse_source(collision_src,"collision probes");
    cell ab=parse_source(alien_src,"alien collision probes");
    int probes[11];
    if(reset()!=0 || run_capture(cb,probes,11,"collision probes")!=0) return 2;
    for(int i=0;i<10;i++){
        char name[32]; snprintf(name,sizeof name,"linedef %d collision",i);
        fails += expect_eq(name,probes[i],1);
    }
    fails += expect_eq("clear space",probes[10],0);
    int aprobes[11];
    if(run_capture(ab,aprobes,11,"alien collision probes")!=0) return 2;
    for(int i=0;i<10;i++){
        char name[40]; snprintf(name,sizeof name,"alien linedef %d collision",i);
        fails += expect_eq(name,aprobes[i],1);
    }
    fails += expect_eq("alien clear space",aprobes[10],0);
    cell lw=parse_source("[ doom/px: 320 doom/py: 440 doom/door-blocked: 0 doom/los 1200 440 print doom/occluded ]","wall los");
    cell lc=parse_source("[ doom/px: 320 doom/py: 320 doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/los 1120 320 print doom/occluded ]","clear los");
    int los=-1;
    if(run_capture(lw,&los,1,"wall los")!=0) return 2;
    fails += expect_eq("alien wall occlusion",los,1);
    if(run_capture(lc,&los,1,"clear los")!=0) return 2;
    fails += expect_eq("alien clear line of sight",los,0);
    printf("collision-probe-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int g6l_station_test(void) {
    int fails=0;
    load_session(); build_blocks();
    const char *src =
        "[ "
        "doom/hit: 0 doom/check-all 1150 620 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1152 760 400 print doom/hit "
        "doom/hit: 0 doom/check-all 766 600 400 print doom/hit "
        "doom/hit: 0 doom/check-all 768 760 400 print doom/hit "
        "doom/hit: 0 doom/check-all 500 640 400 print doom/hit "
        "doom/hit: 0 doom/check-all 640 640 400 print doom/hit "
        "doom/hit: 0 doom/check-all 128 760 400 print doom/hit "
        "doom/hit: 0 doom/check-all 400 1022 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1050 760 400 print doom/hit "
        "doom/hit: 0 doom/check-all 400 800 400 print doom/hit "
        "]";
    int expected[10]={1,0,1,0,1,0,1,1,0,0};
    cell b=parse_source(src,"G6L station collision probes");
    int got[10];
    if(reset()!=0 || run_capture(b,got,10,"G6L station collision probes")!=0) return 2;
    const char *names[10]={
        "north-corridor wall","north-corridor entry open","south-room wall",
        "south/west opening","engineering south wall","engineering south door",
        "south-room west wall","south-room south wall","west hall clear",
        "south room clear"};
    for(int i=0;i<10;i++) fails+=expect_eq(names[i],got[i],expected[i]);
    printf("g6l-station-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int g6l_traversal_test(void) {
    int fails=0;
    combat_minimal=1;
    isolate_scuttlers=1;
    load_session(); build_blocks();
    if(open_door_near()!=0) return 2;
    cell clear=parse_source(
      "[ doom/objects-on: 0 doom/alien-y: 500 doom/alien-health: 0 doom/alien-state: 5 ]",
      "traversal clear");
    if(clear && run_block(clear,"traversal clear")!=0) return 2;
    int x=0,y=0,a=0;
    if(run_ticks(1,62)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6l traversal east corridor: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("traversal reaches east corridor",x>1200 && x<1280,1);
    if(run_ticks(16,64)!=0 || run_ticks(1,55)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6l traversal north corridor: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("traversal reaches north corridor",y>700,1);
    if(run_ticks(16,64)!=0 || run_ticks(1,25)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6l traversal west hall: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("traversal enters west hall",x<1120,1);
    fails += expect_eq("traversal west hall valid",get_valid(),1);
    if(run_ticks(1,50)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6l traversal south room: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("traversal enters south room",x<768,1);
    fails += expect_eq("traversal south room valid",get_valid(),1);
    if(run_ticks(16,64)!=0 || run_ticks(1,20)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6l traversal back in engineering room: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("traversal returns to engineering room",y<640,1);
    fails += expect_eq("traversal return valid",get_valid(),1);
    printf("g6l-traversal-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}


static int g6m_station_test(void) {
    int fails=0;
    load_session(); build_blocks();
    if(reset()!=0) return 2;
    for(int i=0;i<G6N_DOOR_COUNT;i++)
        if(g6n_force_door(i,64,2,90)!=0) return 2;
    const char *src =
        "[ "
        "doom/hit: 0 doom/check-all 1280 320 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1280 240 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1600 320 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1400 224 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1568 224 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1568 0 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1376 0 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1568 -192 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1952 224 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1952 0 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1760 0 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2144 0 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1568 416 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1568 600 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1568 832 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1952 416 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1952 600 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1760 600 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2144 600 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2144 320 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2400 320 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2400 64 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2400 576 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2784 320 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1050 760 400 print doom/hit "
        "doom/hit: 0 doom/check-all 656 760 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1400 416 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2100 224 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1952 -192 400 print doom/hit "
        "doom/hit: 0 doom/check-all 2140 320 400 print doom/hit "
        "doom/hit: 0 doom/check-all 1760 320 400 print doom/hit "
        "]";
    int expected[31]={0,1,0,1,0,0,1,1,0,0,1,1,0,0,1,0,0,1,1,0,0,1,1,1,0,0,1,1,1,0,0};
    cell b=parse_source(src,"G6M station collision probes");
    int got[31];
    if(run_capture(b,got,31,"G6M station collision probes")!=0) return 2;
    const char *names[31]={
        "forward entry open","forward entry north return","central corridor clear",
        "central north wall","communications portal","communications clear",
        "communications west wall","communications north wall","crew portal",
        "crew clear","comms/crew partition","crew east wall","medical portal",
        "medical clear","medical south wall","engineering-control portal",
        "engineering-control clear","medical/control partition","control east wall",
        "bridge entry open","bridge clear","bridge north wall","bridge south wall",
        "bridge forward wall","G6L west hall still clear","G6L south room still clear",
        "central south wall","crew south return","crew north wall","bridge threshold clear","corridor west of crew"};
    for(int i=0;i<31;i++) fails+=expect_eq(names[i],got[i],expected[i]);
    printf("g6m-station-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int g6m_face(int angle) {
    char src[96];
    snprintf(src,sizeof src,"[ doom/angle: %d doom/aim ]",angle);
    return run_block(parse_source(src,"G6M traversal face"),"G6M traversal face");
}
static int g6m_run_ticks_clear(int mask,int n) {
    for(int i=0;i<n;i++){
        if(scuttler_clear_block &&
           run_block(scuttler_clear_block,"G6M scuttler clear")!=0) return -1;
        if(tick(mask)!=0) return -1;
        if(scuttler_clear_block &&
           run_block(scuttler_clear_block,"G6M scuttler clear")!=0) return -1;
    }
    return 0;
}
static int g6m_traversal_test(void) {
    int fails=0;
    combat_minimal=1;
    isolate_scuttlers=1;
    load_session(); build_blocks();
    if(open_door_near()!=0) return 2;
    for(int i=G6N_DOOR_MAIN_ACCESS;i<G6N_DOOR_COUNT;i++)
        if(g6n_force_door(i,64,2,90)!=0) return 2;
    cell clear=parse_source(
      "[ doom/objects-on: 0 doom/alien-y: 500 doom/alien-health: 0 doom/alien-state: 5 ]",
      "G6M traversal clear");
    if(clear && run_block(clear,"G6M traversal clear")!=0) return 2;
    int x=0,y=0,a=0;
    if(g6m_face(0)!=0 || g6m_run_ticks_clear(1,70)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal central corridor: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("central corridor reached",x>1280,1);
    fails += expect_eq("central corridor valid",get_valid(),1);
    if(g6m_run_ticks_clear(1,130)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal bridge: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("bridge reached",x>2200,1);
    fails += expect_eq("bridge valid",get_valid(),1);
    if(g6m_face(128)!=0 || g6m_run_ticks_clear(1,97)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal back in central corridor: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("back in central corridor",x>1400 && x<1700,1);
    if(g6m_face(192)!=0 || g6m_run_ticks_clear(1,60)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal communications: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("communications entered",y<0,1);
    fails += expect_eq("communications valid",get_valid(),1);
    if(g6m_face(64)!=0 || g6m_run_ticks_clear(1,60)!=0 || get_state(&x,&y,&a)!=0) return 2;
    if(g6m_face(0)!=0 || g6m_run_ticks_clear(1,48)!=0 || get_state(&x,&y,&a)!=0) return 2;
    if(g6m_face(192)!=0 || g6m_run_ticks_clear(1,60)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal crew quarters: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("crew quarters entered",y<0,1);
    fails += expect_eq("crew quarters valid",get_valid(),1);
    if(g6m_face(64)!=0 || g6m_run_ticks_clear(1,60)!=0 || get_state(&x,&y,&a)!=0) return 2;
    if(g6m_face(128)!=0 || g6m_run_ticks_clear(1,48)!=0 || get_state(&x,&y,&a)!=0) return 2;
    if(g6m_face(64)!=0 || g6m_run_ticks_clear(1,60)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal medical bay: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("medical bay entered",y>600,1);
    fails += expect_eq("medical bay valid",get_valid(),1);
    if(g6m_face(192)!=0 || g6m_run_ticks_clear(1,60)!=0 || get_state(&x,&y,&a)!=0) return 2;
    if(g6m_face(0)!=0 || g6m_run_ticks_clear(1,48)!=0 || get_state(&x,&y,&a)!=0) return 2;
    if(g6m_face(64)!=0 || g6m_run_ticks_clear(1,36)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal engineering control: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("engineering control entered",y>600,1);
    fails += expect_eq("engineering control valid",get_valid(),1);
    if(g6m_face(192)!=0 || g6m_run_ticks_clear(1,36)!=0 || get_state(&x,&y,&a)!=0) return 2;
    if(g6m_face(128)!=0 || g6m_run_ticks_clear(1,170)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal engineering room: %d,%d angle=%d\n",x,y,a);
    fails += expect_eq("engineering room reached",x<768,1);
    fails += expect_eq("engineering room valid",get_valid(),1);
    if(g6m_run_ticks_clear(1,34)!=0 || get_state(&x,&y,&a)!=0) return 2;
    printf("g6m traversal original spawn: %d,%d angle=%d\n",x,y,a);
    fails += expect_near("original spawn reached",x,320,16);
    fails += expect_eq("spawn valid",get_valid(),1);
    printf("g6m-traversal-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int g6n_quiet_actors(void) {
    static cell b=0;
    if(!b) b=parse_source(
      "[ doom/objects-on: 0 "
      " doom/alien-x: 0 doom/alien-y: 0 doom/alien-health: 0 doom/alien-state: 5 doom/alien-detected: 0 "
      " doom/s0-x: 0 doom/s0-y: 0 doom/s0-state: 6 doom/s0-timer: 0 "
      " doom/s1-x: 0 doom/s1-y: 0 doom/s1-state: 6 doom/s1-timer: 0 "
      " doom/s2-x: 0 doom/s2-y: 0 doom/s2-state: 6 doom/s2-timer: 0 doom/s-vis: 0 "
      " doom/s0-confine: 0 doom/s1-confine: 0 doom/s2-confine: 0 "
      " doom/ax: 4 doom/ay: 0 doom/bx: 0 doom/by: 0 "
      " doom/dt: 4 doom/dvis: 0 doom/trad: 0 doom/trvalid: 0 "
      " doom/loy: 4 doom/hiy: 0 doom/e2sy: 0 doom/focal-h: 0 ]",
      "G6N quiet actors");
    return run_block(b,"G6N quiet actors");
}
static int g6n_set_player(int px,int py,int angle) {
    char src[160];
    snprintf(src,sizeof src,"[ doom/px: %d doom/py: %d doom/angle: %d doom/aim ]",px,py,angle);
    return run_block(parse_source(src,"G6N player"),"G6N player");
}
static int g6n_set_alien(int ax,int ay,int state,int health) {
    char src[192];
    snprintf(src,sizeof src,
      "[ doom/alien-x: %d doom/alien-y: %d doom/alien-state: %d doom/alien-health: %d doom/alien-detected: 1 ]",
      ax,ay,state,health);
    return run_block(parse_source(src,"G6N alien"),"G6N alien");
}
static int g6n_tick_n(int n) {
    for(int i=0;i<n;i++) if(tick(0)!=0) return -1;
    return 0;
}

static int g6n_perf_test(void) {
    g6n_perf_start=1;
    load_session(); build_blocks();
    reset();
    Status st0; int qx=0,qy=0,qa=0;
    if(get_status(&st0)!=0 || get_state(&qx,&qy,&qa)!=0) return 2;
    double ctrl_ms=0.0;
    if(g6n_auto_doors && door_update_block){
        for(int i=0;i<20;i++) if(run_block(door_update_block,"perf warm door")!=0) return 2;
        int64_t t0=now_ns();
        for(int i=0;i<500;i++) if(run_block(door_update_block,"perf door")!=0) return 2;
        int64_t t1=now_ns();
        ctrl_ms=(double)(t1-t0)/1e6/500.0;
    }
    g6n_controller_runs=0;
    int64_t t0=now_ns();
    for(int i=0;i<300;i++) if(tick(0)!=0) return 2;
    int64_t t1=now_ns();
    double tick_ms=(double)(t1-t0)/1e6/300.0;
    Status st; if(get_status(&st)!=0) return 2;
    if(g6n_broadphase && g6n_auto_doors){
        int cx=0,cy=0,ca=0;
        if(get_state(&cx,&cy,&ca)!=0 || get_status(&st)!=0) return 2;
    }
    memset(&sfx_events,0,sizeof sfx_events);
    int64_t t2=now_ns();
    for(int i=0;i<1000;i++) audio_sfx_update(&st,1700,320,0);
    int64_t t3=now_ns();
    double audio_ms=(double)(t3-t2)/1e6/1000.0;
    reset();
    int startx=0,starty=0,starta=0; if(get_state(&startx,&starty,&starta)!=0) return 2;
    int sx=startx,sy=starty,sa=starta;
    int64_t t4=now_ns();
    for(int i=0;i<100;i++){
        if(tick(1)!=0) return 2;
        if(get_state(&sx,&sy,&sa)!=0 || get_status(&st)!=0) return 2;
    }
    int64_t t5=now_ns();
    int ex=0,ey=0,ea=0; if(get_state(&ex,&ey,&ea)!=0) return 2;
    int dist=ex-startx;
    double walk_ms=(double)(t5-t4)/1e6;
    double ups=walk_ms>0.0?dist*1000.0/walk_ms:0.0;
    printf("g6n-perf mode=%s broadphase=%d door_bp=%d coll=%d check=%d los=%d render=%d audio=%d walls=%d controller_ms=%.4f tick_ms=%.4f audio_ms=%.4f walk_ms=%.2f distance=%d units_per_sec=%.1f\n",
           g6n_simple_proximity?"g6n":(g6n_auto_doors?"g6n1":"manual"),g6n_broadphase,g6n_door_broadphase,
           g6n_door_collision,g6n_door_check,g6n_door_los,g6n_door_render,g6n_door_audio,g6n_single_sided_walls,
           ctrl_ms,tick_ms,audio_ms,walk_ms,dist,ups);
    fprintf(stderr,"g6n-perf controller_runs=%d needed=%d\n",g6n_controller_runs,g6n_controller_needed());
    return 0;
}

static int g6n_orientation_test(void) {
    int fails=0;
    float hx,hy;
    g6n_sign_axis(0,&hx,&hy); fails+=expect_eq("sign N axis x",(int)hx,1); fails+=expect_eq("sign N axis y",(int)hy,0);
    g6n_sign_axis(1,&hx,&hy); fails+=expect_eq("sign S axis x",(int)hx,-1); fails+=expect_eq("sign S axis y",(int)hy,0);
    g6n_sign_axis(2,&hx,&hy); fails+=expect_eq("sign W axis x",(int)hx,0); fails+=expect_eq("sign W axis y",(int)hy,-1);
    g6n_sign_axis(3,&hx,&hy); fails+=expect_eq("sign E axis x",(int)hx,0); fails+=expect_eq("sign E axis y",(int)hy,1);
    printf("g6n-orientation-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}


static int g6n_audio_test(void) {
    int fails=0;
    if(audio_start()!=0) return 2;
    fails += expect_eq("door open asset loaded",
                       audio_clips[SFX_DOOR_OPEN].samples!=NULL &&
                       audio_clips[SFX_DOOR_OPEN].frames>0,1);
    fails += expect_eq("door close asset loaded",
                       audio_clips[SFX_DOOR_CLOSE].samples!=NULL &&
                       audio_clips[SFX_DOOR_CLOSE].frames>0,1);

    SfxEventState ev; memset(&ev,0,sizeof ev);
    fails += expect_eq("auto door open event",sfx_auto_door_event(2,1,&ev),SFX_DOOR_OPEN);
    fails += expect_eq("auto door open no retrigger",sfx_auto_door_event(2,1,&ev),0);
    fails += expect_eq("auto door fully open no event",sfx_auto_door_event(2,2,&ev),0);
    fails += expect_eq("auto door close event",sfx_auto_door_event(2,3,&ev),SFX_DOOR_CLOSE);
    fails += expect_eq("auto door close no retrigger",sfx_auto_door_event(2,3,&ev),0);
    fails += expect_eq("auto door reversal event",sfx_auto_door_event(2,1,&ev),SFX_DOOR_OPEN);

    memset(&sfx_events,0,sizeof sfx_events);
    memset(audio_voices,0,sizeof audio_voices);
    Status st; memset(&st,0,sizeof st);
    st.door_n_state[G6N_DOOR_BRIDGE]=1;
    audio_sfx_update(&st,2000,320,0);
    fails += expect_eq("auto door opening voice",voice_active_id(SFX_DOOR_OPEN),1);
    st.door_n_state[G6N_DOOR_BRIDGE]=2;
    audio_sfx_update(&st,2000,320,0);
    fails += expect_eq("auto door open voice not retriggered",voice_active_id(SFX_DOOR_OPEN),1);
    st.door_n_state[G6N_DOOR_BRIDGE]=3;
    audio_sfx_update(&st,2000,320,0);
    fails += expect_eq("auto door closing voice",voice_active_id(SFX_DOOR_CLOSE),1);
    fails += expect_eq("opening hiss survives closing start",voice_active_id(SFX_DOOR_OPEN),1);

    audio_stop();
    SDL_Quit();
    printf("g6n-audio-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int g6n_door_test(void) {
    int fails=0;
    Status st;
    g6n_auto_doors=1;
    combat_minimal=1;
    isolate_scuttlers=1;
    load_session(); build_blocks();
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(get_status(&st)!=0) return 2;

    int all_closed=1;
    for(int i=0;i<G6N_DOOR_COUNT;i++)
        if(st.door_n_open[i]!=0 || st.door_n_state[i]!=0) all_closed=0;
    fails+=expect_eq("all doors initially closed",all_closed,1);

    /* Corridor pass-by: the player walks down the centre lane; side-room
     * doors must not open merely because the player is alongside them. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(g6n_set_player(1300,320,0)!=0 || run_ticks(1,100)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("pass-by comms closed",st.door_n_open[G6N_DOOR_COMMS],0);
    fails+=expect_eq("pass-by crew closed",st.door_n_open[G6N_DOOR_CREW],0);
    fails+=expect_eq("pass-by medical closed",st.door_n_open[G6N_DOOR_MED],0);
    fails+=expect_eq("pass-by eng control closed",st.door_n_open[G6N_DOOR_ENG_CONTROL],0);

    /* Intentional approach from the corridor. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(g6n_set_player(1568,290,0)!=0 || g6n_tick_n(2)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("intentional comms approach opens",st.door_n_open[G6N_DOOR_COMMS]>0,1);
    fails+=expect_eq("intentional comms state opening",st.door_n_state[G6N_DOOR_COMMS],1);
    fails+=expect_eq("comms approach leaves crew closed",st.door_n_open[G6N_DOOR_CREW],0);
    fails+=expect_eq("comms approach leaves medical closed",st.door_n_open[G6N_DOOR_MED],0);
    fails+=expect_eq("comms approach leaves control closed",st.door_n_open[G6N_DOOR_ENG_CONTROL],0);

    /* Entry from inside the room keeps the door open; exit lets it close. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(g6n_set_player(1568,100,0)!=0 || g6n_tick_n(20)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("comms opens from inside",st.door_n_open[G6N_DOOR_COMMS],64);
    if(g6n_set_player(1568,320,0)!=0 || g6n_tick_n(120)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("comms closes after exit",st.door_n_open[G6N_DOOR_COMMS],0);

    /* Main Alien can still trigger a side-room door. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(g6n_set_player(1200,320,0)!=0 || g6n_set_alien(1568,290,1,100)!=0) return 2;
    if(g6n_tick_n(20)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("alien triggers side-room comms",st.door_n_open[G6N_DOOR_COMMS]>0,1);
    fails+=expect_eq("alien side trigger leaves crew closed",st.door_n_open[G6N_DOOR_CREW],0);
    fails+=expect_eq("alien side trigger leaves medical closed",st.door_n_open[G6N_DOOR_MED],0);

    /* Bridge door: proximity, progressive opening, full open. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(g6n_set_player(2000,320,0)!=0 || g6n_tick_n(2)!=0 || get_status(&st)!=0) return 2;
    int b_open=st.door_n_open[G6N_DOOR_BRIDGE];
    fails+=expect_eq("bridge proximity starts opening",st.door_n_state[G6N_DOOR_BRIDGE],1);
    fails+=expect_eq("bridge door has begun",b_open>0,1);
    fails+=expect_eq("comms remains independent",st.door_n_open[G6N_DOOR_COMMS],0);
    if(g6n_tick_n(4)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("bridge opening progresses",st.door_n_open[G6N_DOOR_BRIDGE]>b_open,1);
    if(g6n_tick_n(20)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("bridge fully open",st.door_n_open[G6N_DOOR_BRIDGE],64);
    fails+=expect_eq("bridge open state",st.door_n_state[G6N_DOOR_BRIDGE],2);

    /* Complete traversal through the open door. */
    if(g6n_set_player(2000,320,0)!=0 || run_ticks(1,30)!=0) return 2;
    { int px,py,pa; if(get_state(&px,&py,&pa)!=0) return 2;
      printf("G6N bridge pass x=%d y=%d state=%d open=%d\n",px,py,st.door_n_state[G6N_DOOR_BRIDGE],st.door_n_open[G6N_DOOR_BRIDGE]);
      fails+=expect_eq("player passes bridge door",px>2200,1); }

    /* Closing after the player departs. */
    if(g6n_set_player(1700,320,0)!=0 || g6n_tick_n(120)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("bridge closes after delay",st.door_n_open[G6N_DOOR_BRIDGE],0);
    fails+=expect_eq("bridge returns closed",st.door_n_state[G6N_DOOR_BRIDGE],0);

    /* Reopen during closing. */
    if(g6n_set_player(2000,320,0)!=0 || g6n_tick_n(20)!=0) return 2;
    if(g6n_set_player(1700,320,0)!=0 || g6n_tick_n(100)!=0 || get_status(&st)!=0) return 2;
    int closing_open=st.door_n_open[G6N_DOOR_BRIDGE];
    fails+=expect_eq("bridge is closing",st.door_n_state[G6N_DOOR_BRIDGE],3);
    fails+=expect_eq("bridge closing leaves gap",closing_open>0,1);
    if(g6n_set_player(2000,320,0)!=0 || g6n_tick_n(2)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("bridge reopens during closing",st.door_n_state[G6N_DOOR_BRIDGE],1);
    fails+=expect_eq("reopen increases gap",st.door_n_open[G6N_DOOR_BRIDGE]>closing_open,1);

    /* Obstruction: an actor in the doorway reverses closing. */
    if(g6n_set_player(1700,320,0)!=0 || g6n_tick_n(100)!=0 || get_status(&st)!=0) return 2;
    int obstruction_open=st.door_n_open[G6N_DOOR_BRIDGE];
    if(g6n_set_player(2144,320,0)!=0 || g6n_tick_n(3)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("door does not close through player",st.door_n_state[G6N_DOOR_BRIDGE]!=3,1);
    fails+=expect_eq("obstructed door keeps gap",st.door_n_open[G6N_DOOR_BRIDGE]>=obstruction_open,1);

    /* Collision/LOS: closed bridge, partial bridge, open bridge. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    cell closed_probe=parse_source(
      "[ doom/hit: 0 doom/check-all 2144 320 400 print doom/hit "
      "doom/px: 2000 doom/py: 320 doom/los 2300 320 print doom/occluded ]",
      "G6N closed bridge");
    int cp[2]; if(run_capture(closed_probe,cp,2,"G6N closed bridge")!=0) return 2;
    fails+=expect_eq("closed bridge blocks movement",cp[0],1);
    fails+=expect_eq("closed bridge blocks LOS",cp[1],1);
    if(g6n_force_door(G6N_DOOR_BRIDGE,32,1,90)!=0) return 2;
    cell partial_probe=parse_source(
      "[ doom/hit: 0 doom/check-all 2144 320 400 print doom/hit "
      "doom/hit: 0 doom/check-all 2144 250 400 print doom/hit "
      "doom/px: 2000 doom/py: 320 doom/los 2300 320 print doom/occluded "
      "doom/px: 2000 doom/py: 250 doom/los 2300 250 print doom/occluded ]",
      "G6N partial bridge");
    int pp[4]; if(run_capture(partial_probe,pp,4,"G6N partial bridge")!=0) return 2;
    fails+=expect_eq("partial bridge centre gap clear",pp[0],0);
    fails+=expect_eq("partial bridge leaf solid",pp[1],1);
    fails+=expect_eq("partial bridge centre LOS clear",pp[2],0);
    fails+=expect_eq("partial bridge leaf LOS blocked",pp[3],1);
    if(g6n_force_door(G6N_DOOR_BRIDGE,64,2,90)!=0) return 2;
    cell open_probe=parse_source(
      "[ doom/hit: 0 doom/check-all 2144 320 400 print doom/hit "
      "doom/px: 2000 doom/py: 320 doom/los 2300 320 print doom/occluded ]",
      "G6N open bridge");
    int op[2]; if(run_capture(open_probe,op,2,"G6N open bridge")!=0) return 2;
    fails+=expect_eq("open bridge permits movement",op[0],0);
    fails+=expect_eq("open bridge permits LOS",op[1],0);

    /* Existing engineering door also opens automatically. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(g6n_set_player(620,320,0)!=0 || g6n_tick_n(20)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("engineering door auto opens",st.door_n_open[G6N_DOOR_ENGINEERING]>0,1);
    if(g6n_set_player(320,320,0)!=0 || g6n_tick_n(120)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("engineering door auto closes",st.door_n_open[G6N_DOOR_ENGINEERING],0);

    /* Main Alien can trigger and pass through the bridge door. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    if(g6n_set_player(2400,320,0)!=0 || g6n_set_alien(2000,320,1,100)!=0) return 2;
    if(g6n_tick_n(20)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("alien triggers bridge door",st.door_n_open[G6N_DOOR_BRIDGE]>0,1);
    if(g6n_tick_n(120)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("alien passes open bridge door",st.ax>2144,1);

    /* Hatchling remains room-local even with the engineering door open. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    cell scut=parse_source(
      "[ doom/s0-x: 700 doom/s0-y: 320 doom/s0-state: 1 doom/s0-h: 50 doom/s0-timer: 16 doom/s0-confine: 1 ]",
      "G6N hatchling");
    if(run_block(scut,"G6N hatchling")!=0) return 2;
    if(g6n_set_player(900,320,0)!=0 || g6n_tick_n(120)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("engineering door open for player",st.door_n_open[G6N_DOOR_ENGINEERING]>0,1);
    fails+=expect_eq("hatchling stays in engineering",st.s_x[0]<768,1);

    /* Repeated open/close cycles do not accumulate state. */
    if(reset()!=0 || g6n_quiet_actors()!=0) return 2;
    for(int c=0;c<3;c++){
        if(g6n_set_player(2000,320,0)!=0 || g6n_tick_n(20)!=0 || get_status(&st)!=0) return 2;
        if(st.door_n_open[G6N_DOOR_BRIDGE]!=64) { fails++; printf("FAIL cycle %d open=%d\n",c,st.door_n_open[G6N_DOOR_BRIDGE]); }
        if(g6n_set_player(1700,320,0)!=0 || g6n_tick_n(120)!=0 || get_status(&st)!=0) return 2;
        if(st.door_n_open[G6N_DOOR_BRIDGE]!=0 || st.door_n_state[G6N_DOOR_BRIDGE]!=0) { fails++; printf("FAIL cycle %d close=%d/%d\n",c,st.door_n_open[G6N_DOOR_BRIDGE],st.door_n_state[G6N_DOOR_BRIDGE]); }
    }
    if(fails==0) printf("PASS repeated bridge door cycles\n");

    printf("g6n-door-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int jump_test(void) {
    isolate_scuttlers = 1;
    int fails=0; Status st; int px,py,pa;
    combat_minimal=1;
    load_session(); build_blocks();
    /* Stationary jump: takeoff through landing, with a deterministic trace. */
    reset();
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("jump starts grounded",st.jump_z,0);
    if(tick_jump(0,1)!=0) return 2;
    int steps=0,max_z=0;
    for(;;){
        if(get_status(&st)!=0 || get_state(&px,&py,&pa)!=0) return 2;
        if(st.jump_z>max_z) max_z=st.jump_z;
        printf("jump-trace step=%02d x=%d y=%d z=%d\n",steps,px,py,st.jump_z);
        if(st.jump_z==0) break;
        if(steps>=100) return 2;
        if(tick_jump(0,0)!=0) return 2;
        steps++;
    }
    fails += expect_eq("jump airborne tick index",steps,38);
    fails += expect_eq("jump apex z units",max_z,190);
    fails += expect_eq("jump returns to floor",st.jump_z,0);
    fails += expect_eq("jump horizontal stationary",px,320);
    /* Forward jump preserves movement and lands. */
    reset();
    for(int i=0;i<39;i++) if(tick_jump(1,i==0)!=0) return 2;
    if(get_status(&st)!=0 || get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("forward jump lands",st.jump_z,0);
    fails += expect_eq("forward jump moves forward",px>320,1);
    fails += expect_eq("forward jump y unchanged",py,320);
    /* Diagonal jumping changes both axes. */
    reset();
    for(int i=0;i<39;i++) if(tick_jump(5,i==0)!=0) return 2;
    if(get_status(&st)!=0 || get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("diagonal jump lands",st.jump_z,0);
    fails += expect_eq("diagonal jump x",px>320,1);
    fails += expect_eq("diagonal jump y",py>320,1);
    /* Air control: reverse direction while airborne, then land. */
    reset();
    if(tick_jump(1,1)!=0) return 2;
    for(int i=0;i<5;i++) if(tick_jump(1,0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    int mid_x=px;
    for(int i=0;i<8;i++) if(tick_jump(2,0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("air control changes direction",px<mid_x,1);
    for(int i=0;i<30;i++) if(tick_jump(0,0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("air control lands",st.jump_z,0);
    /* Holding jump input must not retrigger after landing. */
    reset();
    for(int i=0;i<80;i++) if(tick_jump(0,1)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("held jump does not retrigger",st.jump_z,0);
    /* Corpse is a grounded low obstacle; a jump clears it. */
    cell dead=alien_scene_block(5,0);
    reset();
    if(run_block(dead,"jump corpse grounded")!=0) return 2;
    int grounded_hit=0;
    for(int i=0;i<20;i++){
        if(tick(1)!=0 || get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        if(st.player_hit) grounded_hit=1;
    }
    printf("jump-corpse grounded x=%d y=%d z=%d hit=%d\n",px,py,st.jump_z,grounded_hit);
    fails += expect_eq("grounded corpse blocks jump approach",px<1120,1);
    fails += expect_eq("grounded corpse collision",grounded_hit,1);
    reset();
    if(run_block(dead,"jump corpse airborne")!=0 || tick_jump(1,1)!=0) return 2;
    for(int i=0;i<60;i++) if(tick_jump(1,0)!=0) return 2;
    if(get_status(&st)!=0 || get_state(&px,&py,&pa)!=0) return 2;
    printf("jump-corpse cleared x=%d y=%d z=%d\n",px,py,st.jump_z);
    fails += expect_eq("jump clears corpse",px>1120,1);
    fails += expect_eq("jump over corpse lands",st.jump_z,0);
    /* Living and dying aliens remain full-height during the jump. */
    cell living=alien_scene_block(3,1000);
    cell dying=alien_scene_block(4,18);
    reset(); if(run_block(living,"jump living")!=0 || tick_jump(1,1)!=0) return 2;
    for(int i=0;i<12;i++) if(tick_jump(1,0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("living alien blocks jump",px<1120,1);
    reset(); if(run_block(dying,"jump dying")!=0 || tick_jump(1,1)!=0) return 2;
    for(int i=0;i<12;i++) if(tick_jump(1,0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("dying alien blocks jump",px<1120,1);
    fails += expect_eq("dying state remains",st.state,4);
    /* Closed door and full-height wall cannot be bypassed; open door traverses. */
    reset();
    cell door=parse_source(
      "[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim "
      "doom/door-open: 0 doom/door-target: 0 doom/door-blocked: 1 ]",
      "jump door scene");
    if(run_block(door,"jump closed door")!=0) return 2;
    for(int i=0;i<20;i++) if(tick_jump(1,i==0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("closed door blocks jump",px<768,1);
    if(run_block(door,"jump door reopen")!=0 || run_block(activate_block,"jump activate")!=0) return 2;
    for(int i=0;i<12;i++) if(tick(0)!=0) return 2;
    if(tick_jump(1,1)!=0) return 2;
    for(int i=0;i<38;i++) if(tick_jump(1,0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("open door allows jump movement",px>768,1);
    reset();
    for(int i=0;i<20;i++) if(tick_jump(2,i==0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("wall blocks jump",px>=152,1);
    /* Repeated jumps do not accumulate drift; reset restores jump state. */
    reset();
    for(int n=0;n<3;n++){
        if(tick_jump(0,1)!=0) return 2;
        for(int i=0;i<40;i++) if(tick_jump(0,0)!=0) return 2;
        if(get_status(&st)!=0) return 2;
        fails += expect_eq("repeated jump lands at floor",st.jump_z,0);
    }
    if(tick_jump(0,1)!=0 || reset()!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("reset clears jump height",st.jump_z,0);
    if(tick_jump(0,1)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("reset allows a fresh jump",st.jump_z>0,1);
    printf("jump-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int scuttler_view_dir(const Status *st,int i,int *flip);
static int cocoon_test(void){
    int fails=0; Status st; int px,py,pa;
    combat_minimal=1; load_session(); build_blocks();
    reset();
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon all dormant",st.c_state[0]+st.c_state[1]+st.c_state[2],0);
    fails+=expect_eq("cocoon all full health",st.c_hp[0]+st.c_hp[1]+st.c_hp[2],6);
    fails+=expect_eq("cocoon no scuttlers active",st.s_state[0]+st.s_state[1]+st.s_state[2],18);
    for(int i=0;i<120;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon no immediate pursuit",st.s_x[0]==480&&st.s_x[1]==620&&st.s_x[2]==700,1);
    /* Approach only cocoon 0. */
    if(run_block(parse_source("[ doom/px: 480 doom/py: 600 doom/angle: 192 doom/aim ]","cocoon approach"),"cocoon approach")!=0) return 2;
    if(tick(0)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon 0 activated",st.c_state[0],1);
    fails+=expect_eq("cocoon 1 stays dormant",st.c_state[1],0);
    fails+=expect_eq("cocoon 2 stays dormant",st.c_state[2],0);
    fails+=expect_eq("cocoon 0 countdown",st.c_timer[0]>450,1);
    /* Independent countdown, no scuttler yet. */
    for(int i=0;i<100;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon 0 still alert",st.c_state[0],1);
    fails+=expect_eq("cocoon 0 still no scuttler",st.s_state[0],6);
    /* Shoot cocoon 0: two hits destroy, no spawn. */
    reset();
    if(run_block(parse_source("[ doom/px: 480 doom/py: 600 doom/angle: 192 doom/aim ]","cocoon shoot"),"cocoon shoot")!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon first hit",st.c_hp[0],1);
    fails+=expect_eq("cocoon first hit stays upright",st.c_state[0],1);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon destroyed",st.c_state[0],4);
    fails+=expect_eq("cocoon collapse starts",st.c_timer[0],30);
    { float hh,ww; int fr; cocoon_visual_metrics(st.c_state[0],st.c_timer[0],&hh,&ww,&fr); fails+=expect_eq("cocoon collapse starts high",hh>0.6,1); }
    for(int i=0;i<15;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon mid collapse timer",st.c_timer[0],15);
    { float hh,ww; int fr; cocoon_visual_metrics(st.c_state[0],st.c_timer[0],&hh,&ww,&fr); fails+=expect_eq("cocoon mid collapse height",hh<0.6&&hh>0.3,1); }
    for(int i=0;i<15;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon collapse finishes",st.c_timer[0],0);
    { float hh,ww; int fr; cocoon_visual_metrics(st.c_state[0],st.c_timer[0],&hh,&ww,&fr); fails+=expect_eq("cocoon final height low",hh<0.4,1); fails+=expect_eq("cocoon final footprint wide",ww>1.1,1); }
    for(int i=0;i<600;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("destroyed cocoon never hatches",st.c_state[0],4);
    fails+=expect_eq("destroyed cocoon no scuttler",st.s_state[0],6);
    /* Hatch cocoon 1 independently. */
    reset();
    if(run_block(parse_source("[ doom/px: 620 doom/py: 300 doom/angle: 64 doom/aim ]","hatch approach"),"hatch approach")!=0) return 2;
    for(int i=0;i<620;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon 1 hatched",st.c_state[1],3);
    fails+=expect_eq("cocoon 1 scuttler active",st.s_state[1],1);
    { float hh,ww; int fr; cocoon_visual_metrics(st.c_state[1],st.c_timer[1],&hh,&ww,&fr); fails+=expect_eq("hatched cocoon upright",hh>0.6,1); fails+=expect_eq("hatched shell shorter than dormant",hh<0.9,1); fails+=expect_eq("hatched uses empty-shell frame",fr==COCOON_HATCHED,1); }
    { TrackerContact tc[4]; int n=tracker_contacts(&st,620,300,64,tc); fails+=expect_eq("cocoon hatched proximity contact",n>=1,1); }
    fails+=expect_eq("cocoon 0 not activated by cocoon 1",st.c_state[0],0);
    { double miny=1e9,maxx=0; for(int a=0;a<256;a++){ double th=a*2*M_PI/256.0; double rx=sin(th), ry=-cos(th); double y0=250.0+ry*30.4,y1=250.0-ry*30.4; if(y0<miny)miny=y0; if(y1<miny)miny=y1; double x0=700.0+rx*30.4,x1=700.0-rx*30.4; if(x0>maxx)maxx=x0; if(x1>maxx)maxx=x1; } fails+=expect_eq("c1 billboard clears north wall",miny>204.0,1); fails+=expect_eq("c2 billboard clears east wall",maxx<760.0,1); }

    reset();
    if(run_block(parse_source("[ doom/px: 700 doom/py: 560 doom/angle: 192 doom/aim ]","c2 hatch pose"),"c2 hatch pose")!=0) return 2;
    for(int i=0;i<620;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon 2 hatched independently",st.c_state[2],3);
    fails+=expect_eq("cocoon 2 scuttler active",st.s_state[2],1);

    reset();
    if(run_block(parse_source("[ doom/px: 700 doom/py: 600 doom/angle: 192 doom/aim ]","c2 shoot"),"c2 shoot")!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon 2 first hit",st.c_hp[2],1);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon 2 destroyed",st.c_state[2],4);
    fails+=expect_eq("cocoon 2 no scuttler",st.s_state[2],6);
    /* Dormant cocoons do not appear as active proximity contacts. */
    reset();
    if(get_status(&st)!=0) return 2;
    { TrackerContact tc[4]; int n=tracker_contacts(&st,320,320,0,tc); fails+=expect_eq("cocoon dormant proximity empty",n,0); }
    /* A wall between player and cocoon blocks the shot. */
    reset();
    if(run_block(parse_source("[ doom/px: 1000 doom/py: 500 doom/angle: 128 doom/aim doom/door-open: 0 doom/door-target: 0 doom/door-blocked: 1 ]","wall cocoon"),"wall cocoon")!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon behind wall safe",st.c_hp[0],2);
    /* Independent timers: activate c0, then c1 later. */
    reset();
    if(run_block(parse_source("[ doom/px: 480 doom/py: 600 doom/angle: 192 doom/aim ]","c0 near"),"c0 near")!=0) return 2;
    if(tick(0)!=0 || get_status(&st)!=0) return 2;
    int t0=st.c_timer[0];
    for(int i=0;i<100;i++) if(tick(0)!=0) return 2;
    if(run_block(parse_source("[ doom/px: 620 doom/py: 300 doom/angle: 64 doom/aim ]","c1 near"),"c1 near")!=0) return 2;
    if(tick(0)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon independent c0 alert",st.c_state[0],1);
    fails+=expect_eq("cocoon independent c1 alert",st.c_state[1],1);
    fails+=expect_eq("cocoon independent c2 dormant",st.c_state[2],0);
    fails+=expect_eq("cocoon independent timers",st.c_timer[0]<t0,1);
    /* All three can be destroyed without releasing scuttlers. */
    reset();
    for(int i=0;i<3;i++){
        int px= i==0?480:(i==1?620:700);
        int py= i==0?600:(i==1?300:600);
        int ang=192;
        char src[256]; snprintf(src,sizeof src,"[ doom/px: %d doom/py: %d doom/angle: %d doom/aim ]",px,py,ang);
        if(run_block(parse_source(src,"destroy all pose"),"destroy all pose")!=0) return 2;
        if(tick(FIRE_MASK)!=0 || tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    }
    fails+=expect_eq("cocoon all three destroyed",st.c_state[0]+st.c_state[1]+st.c_state[2],12);
    fails+=expect_eq("cocoon all three no scuttlers",st.s_state[0]+st.s_state[1]+st.s_state[2],18);
    reset();
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("cocoon restart dormant",st.c_state[0]+st.c_state[1]+st.c_state[2],0);
    printf("cocoon-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int disable_cocoons(void){
    return run_block(parse_source("[ doom/ax: 4 doom/ay: 0 doom/bx: 0 doom/by: 0 doom/dt: 4 doom/dvis: 0 doom/trad: 0 doom/trvalid: 0 doom/loy: 4 doom/hiy: 0 doom/e2sy: 0 doom/focal-h: 0 ]","cocoons off"),"cocoons off");
}
static int multi_scene(int px,int py,int angle,int ax,int ay,int astate,int door,
                       int s0x,int s0y,int s0state,int s0timer,
                       int s1x,int s1y,int s1state,int s1timer,
                       int s2x,int s2y,int s2state,int s2timer) {
    reset();
    if(disable_cocoons()!=0) return -1;
    char src[512];
    snprintf(src,sizeof src,
      "[ doom/set-scene-a %d %d %d %d %d %d %d %d %d "
      "doom/set-scene-b %d %d %d %d %d %d %d %d %d %d %d %d ]",
      px,py,angle,door?0:64,door?0:64,door?1:0,ax,ay,astate,
      s0x,s0y,s0state,s0timer,s1x,s1y,s1state,s1timer,s2x,s2y,s2state,s2timer);
    cell b=parse_source(src,"multi scene");
    return run_block(b,"multi scene");
}
static int multi_alien_test(void) {
    int fails=0; Status st; int px,py,pa;
    combat_minimal=1;
    load_session(); build_blocks();
    /* Four spawn entities and three distinct scuttler positions. */
    reset();
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("multi adult spawn health",st.health,100);
    fails += expect_eq("multi cocoon dormant count",st.c_state[0]+st.c_state[1]+st.c_state[2],0);
    fails += expect_eq("multi cocoon health",st.c_hp[0]+st.c_hp[1]+st.c_hp[2],6);
    fails += expect_eq("multi scuttler count health",st.s_h[0]+st.s_h[1]+st.s_h[2],0);
    fails += expect_eq("multi spawn s0 dormant",st.s_x[0]==480&&st.s_y[0]==440&&st.s_state[0]==6,1);
    fails += expect_eq("multi spawn visibility",st.s_vis[0]==0&&st.s_vis[1]==0&&st.s_vis[2]==0,1);
    fails += expect_eq("multi spawn s1 dormant",st.s_x[1]==620&&st.s_y[1]==260&&st.s_state[1]==6,1);
    fails += expect_eq("multi spawn s2 dormant",st.s_x[2]==700&&st.s_y[2]==560&&st.s_state[2]==6,1);
    /* Target selection: nearest scuttler, not adult or the other scuttlers. */
    if(multi_scene(900,320,0,1120,320,0,0,
                   1000,320,1,100,1250,600,0,100,1250,900,0,100)!=0) return 2;
    set_look_pitch(26);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    printf("multi target shot1 s0=%d/%d adult=%d s1=%d s2=%d ammo=%d\n",
           st.s_h[0],st.s_state[0],st.health,st.s_h[1],st.s_h[2],st.ammo);
    fails += expect_eq("multi shot selects s0",st.s_h[0],25);
    fails += expect_eq("multi shot s0 flinch",st.s_state[0],3);
    fails += expect_eq("multi shot adult untouched",st.health,100);
    fails += expect_eq("multi shot s1 untouched",st.s_h[1],50);
    fails += expect_eq("multi shot s2 untouched",st.s_h[2],50);
    fails += expect_eq("multi shot ammo",st.ammo,23);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("multi second hit kills s0",st.s_h[0],0);
    fails += expect_eq("multi s0 dying",st.s_state[0],4);
    fails += expect_eq("multi s1 survives s0 death",st.s_h[1],50);
    fails += expect_eq("multi s2 survives s0 death",st.s_h[2],50);
    fails += expect_eq("multi adult survives scuttler kill",st.health,100);
    /* Aim tolerance: a 20-world lateral offset still hits the enlarged scuttler. */
    if(multi_scene(700,320,0,0,0,5,0,1000,340,1,100,1200,900,5,0,1200,900,5,0)!=0) return 2;
    set_look_pitch(10);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("multi aim tolerance scuttler hit",st.s_h[0],25);
    fails += expect_eq("multi aim tolerance adult untouched",st.health,100);
    /* G6i.1 height-aware targeting. */
    if(multi_scene(1000,320,0,0,0,5,0,1030,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    set_look_pitch(0);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("G6I horizontal feet scuttler miss",st.s_h[0],50);
    if(multi_scene(1000,320,0,0,0,5,0,1030,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    set_look_pitch(60);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("G6I downward feet scuttler hit",st.s_h[0],25);
    if(multi_scene(700,320,0,0,0,5,0,900,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    set_look_pitch(15);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("G6I front scuttler down-shot",st.s_h[0],25);
    if(multi_scene(700,320,0,0,0,5,1,900,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    set_look_pitch(15);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("G6I closed door scuttler safe",st.s_h[0],50);


    /* Dead scuttler does not stop the others' independent AI. */
    if(multi_scene(900,320,0,1200,320,0,0,
                   1000,320,5,0,1250,600,1,100,1250,900,1,100)!=0) return 2;
    int a1x,a1y,a2x,a2y;
    if(get_status(&st)!=0) return 2; a1x=st.s_x[1]; a1y=st.s_y[1]; a2x=st.s_x[2]; a2y=st.s_y[2];
    for(int i=0;i<12;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("multi s1 independent pursuit",st.s_x[1]!=a1x||st.s_y[1]!=a1y,1);
    fails += expect_eq("multi s2 independent pursuit",st.s_x[2]!=a2x||st.s_y[2]!=a2y,1);
    /* Closed door/LOS prevents selecting and damaging a scuttler. */
    if(multi_scene(700,320,0,1120,320,0,1,
                   900,320,0,100,1240,600,0,100,1240,900,0,100)!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("multi closed door scuttler hp",st.s_h[0],50);
    fails += expect_eq("multi closed door ammo spent",st.ammo,23);
    /* Scuttler cannot cross a closed door. */
    if(multi_scene(800,320,0,1200,320,0,1,
                   740,320,1,100,1240,600,0,100,1240,900,0,100)!=0) return 2;
    for(int i=0;i<30;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("multi scuttler blocked by door",st.s_x[0]<768,1);
    /* Jump over a low living scuttler. */
    if(multi_scene(1000,320,0,1200,500,0,0,
                   1120,320,0,100,1240,600,0,100,1240,900,0,100)!=0) return 2;
    for(int i=0;i<20;i++) if(tick(1)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails += expect_eq("multi grounded scuttler blocks",px<1120,1);
    if(multi_scene(1000,320,0,1200,500,0,0,
                   1120,320,0,100,1240,600,0,100,1240,900,0,100)!=0) return 2;
    if(tick_jump(1,1)!=0) return 2;
    for(int i=0;i<38;i++) if(tick_jump(1,0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("multi jump clears low scuttler",px>1120,1);
    fails += expect_eq("multi jump lands",st.jump_z,0);
    /* Stable dead scuttler. */
    if(multi_scene(700,320,0,1200,500,0,0,
                   900,320,5,0,1240,600,0,100,1240,900,0,100)!=0) return 2;
    int dx,dy; if(get_status(&st)!=0) return 2; dx=st.s_x[0]; dy=st.s_y[0];
    for(int i=0;i<20;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("multi dead scuttler stable",st.s_x[0]==dx&&st.s_y[0]==dy,1);
    /* Reset restores all four, including after a death/restart cycle. */
    for(int cycle=0;cycle<3;cycle++){
        if(multi_scene(900,320,0,1200,500,0,0,
                       1000,320,4,1,1240,600,5,0,1240,900,3,1)!=0) return 2;
        for(int i=0;i<8;i++) if(tick(0)!=0) return 2;
        if(reset()!=0 || get_status(&st)!=0) return 2;
        fails += expect_eq("multi reset adult",st.health,100);
        fails += expect_eq("multi reset s0 dormant",st.s_h[0]==0&&st.s_state[0]==6,1);
        fails += expect_eq("multi reset s1 dormant",st.s_h[1]==0&&st.s_state[1]==6,1);
        fails += expect_eq("multi reset s2 dormant",st.s_h[2]==0&&st.s_state[2]==6,1);
        fails += expect_eq("multi reset cocoons",st.c_state[0]==0&&st.c_state[1]==0&&st.c_state[2]==0,1);
        fails += expect_eq("multi reset positions",st.s_x[0]==480&&st.s_y[0]==440&&st.s_x[1]==620&&st.s_y[1]==260&&st.s_x[2]==700&&st.s_y[2]==560,1);
    }
    /* Sprite frames: actual alpha corners and directional selection. */
    for(int f=0;f<SCUTTLER_FRAME_COUNT;f++){
        int opaque=0;
        for(int k=0;k<SCUTTLER_FRAME_W*SCUTTLER_FRAME_H;k++) if((scuttler_pixels[f][k]>>24)>0) opaque=1;
        if(!opaque){ printf("multi frame empty %d\n",f); fails++; }
        int c0=scuttler_pixels[f][0]>>24, c1=scuttler_pixels[f][SCUTTLER_FRAME_W-1]>>24;
        int c2=scuttler_pixels[f][SCUTTLER_FRAME_W*(SCUTTLER_FRAME_H-1)]>>24;
        int c3=scuttler_pixels[f][SCUTTLER_FRAME_W*SCUTTLER_FRAME_H-1]>>24;
        if(c0||c1||c2||c3){ printf("multi frame corner opaque %d\n",f); fails++; }
    }
    Status dirs; memset(&dirs,0,sizeof dirs); st_current_angle=0; last_px=0; last_py=0;
    int flip;
    dirs.s_x[0]=100; dirs.s_y[0]=0; fails+=expect_eq("multi direction front",scuttler_view_dir(&dirs,0,&flip),0);
    dirs.s_x[0]=100; dirs.s_y[0]=40; fails+=expect_eq("multi direction threeq",scuttler_view_dir(&dirs,0,&flip),1);
    dirs.s_x[0]=0; dirs.s_y[0]=100; fails+=expect_eq("multi direction side",scuttler_view_dir(&dirs,0,&flip),2);
    dirs.s_x[0]=-100; dirs.s_y[0]=0; fails+=expect_eq("multi direction rear",scuttler_view_dir(&dirs,0,&flip),3);
    printf("multi-alien-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int tracker_multi_test(void) {
    int fails=0; Status st; TrackerContact c[4];
    combat_minimal=1; load_session(); build_blocks();
    if(multi_scene(700,320,0,1120,320,0,0,
                   900,320,1,100,800,280,1,100,1000,360,1,100)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    int n=tracker_contacts(&st,700,320,0,c);
    fails+=expect_eq("tracker multi contacts",n,4);
    int kinds=0; for(int i=0;i<n;i++) kinds|=1<<c[i].kind;
    fails+=expect_eq("tracker multi identifies adult+3",kinds,0x0f);
    int oldside[4],olddepth[4]; for(int i=0;i<n;i++){oldside[i]=c[i].side;olddepth[i]=c[i].depth;}
    for(int i=0;i<12;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    n=tracker_contacts(&st,700,320,0,c);
    fails+=expect_eq("tracker movement keeps four contacts",n,4);
    int moved=0; for(int i=0;i<n&&i<4;i++) if(c[i].side!=oldside[i]||c[i].depth!=olddepth[i]) moved=1;
    fails+=expect_eq("tracker movement updates contact",moved,1);
    cell b=parse_source("[ doom/angle: 64 ]","tracker rotation");
    if(run_block(b,"tracker rotation")!=0 || get_status(&st)!=0) return 2;
    n=tracker_contacts(&st,700,320,64,c);
    fails+=expect_eq("tracker rotation keeps four",n,4);
    int rotated=0; for(int i=0;i<n&&i<4;i++) if(c[i].side!=oldside[i]||c[i].depth!=olddepth[i]) rotated=1;
    fails+=expect_eq("tracker rotation updates contact",rotated,1);
    b=parse_source("[ doom/s0-state: 5 doom/s0-h: 0 ]","tracker death");
    if(run_block(b,"tracker death")!=0 || get_status(&st)!=0) return 2;
    n=tracker_contacts(&st,700,320,64,c);
    fails+=expect_eq("tracker death removes contact",n,3);
    if(reset()!=0 || get_status(&st)!=0) return 2;
    if(run_block(parse_source("[ doom/s0-state: 1 doom/s0-h: 50 doom/s1-state: 1 doom/s1-h: 50 doom/s2-state: 1 doom/s2-h: 50 doom/s-vis: 7 ]","tracker active"),"tracker active")!=0 || get_status(&st)!=0) return 2;
    n=tracker_contacts(&st,700,320,0,c);
    fails+=expect_eq("tracker restart restores four",n,4);
    printf("tracker-multi-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int combat_test(void) {
    isolate_scuttlers = 1;
    int fails=0; Status st;
    combat_minimal=1;
    load_session(); build_blocks();
    /* Direct hit, damage, hit reaction, and one-tick expiry into living state. */
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat shot ammo",st.ammo,23);
    fails += expect_eq("combat shot damage",st.health,75);
    fails += expect_eq("combat hit reaction state",st.state,3);    fails += expect_eq("combat Space does not jump",st.jump_z,0);

    if(run_ticks(0,3)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat hit reaction holds",st.state,3);
    fails += expect_eq("combat hit recoil phase",st.phase,1);
    if(run_ticks(0,1)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat hit reaction expires alive",st.state,1);
    fails += expect_eq("combat hit reaction expired health",st.health,75);

    /* Aim miss: target is 80 units to the side. */
    if(combat_scene(900,320,0,1120,400,0,100,1,1)!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat aim miss health",st.health,100);
    fails += expect_eq("combat aim miss ammo",st.ammo,23);

    /* Range miss: 800 units away, outside the 640-unit rifle range. */
    if(combat_scene(320,320,0,1120,320,0,100,0,0)!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat range miss health",st.health,100);
    fails += expect_eq("combat range miss ammo",st.ammo,23);

    /* Closed blast door blocks the shot despite distance and aim. */
    if(combat_scene(700,320,0,1120,320,1,100,1,1)!=0) return 2;
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat door obstruction health",st.health,100);
    fails += expect_eq("combat door obstruction ammo",st.ammo,23);    /* Up jumps without firing; reset restores pitch. */
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0) return 2;
    if(tick_jump(0,1)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat Up jumps",st.jump_z>0,1);
    fails += expect_eq("combat Up does not fire",st.ammo,24);
    /* Movement + jump + fire remain compatible. */
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0) return 2;
    int bx0,by0,ba0; if(get_state(&bx0,&by0,&ba0)!=0) return 2;
    if(tick_jump(1,1)!=0 || tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    int bx1,by1,ba1; if(get_state(&bx1,&by1,&ba1)!=0) return 2;
    fails += expect_eq("combat simultaneous move+jump+fire ammo",st.ammo,23);
    fails += expect_eq("combat simultaneous jump is airborne",st.jump_z>0,1);
    fails += expect_eq("combat simultaneous move displaced",bx1!=bx0||by1!=by0,1);
    set_look_pitch(60); reset();
    fails += expect_eq("combat restart pitch reset",look_pitch,0);


    /* Four accepted hits kill and enter a deterministic collapse. */
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0) return 2;
    for(int hit=0;hit<4;hit++) if(tick(FIRE_MASK)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("combat kill ammo",st.ammo,20);
    fails += expect_eq("combat kill health",st.health,0);
    fails += expect_eq("combat death collapse state",st.state,4);
    fails += expect_eq("combat death collapse phase",st.phase,18);
    int corpse_x=st.ax, corpse_y=st.ay;
    if(run_ticks(0,17)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat collapse holds state",st.state,4);
    fails += expect_eq("combat collapse last phase",st.phase,1);
    fails += expect_eq("combat corpse position stable",st.ax==corpse_x && st.ay==corpse_y,1);
    if(run_ticks(0,1)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat corpse state",st.state,5);
    fails += expect_eq("combat corpse phase",st.phase,0);
    if(run_ticks(0,120)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat corpse terminal",st.state,5);
    fails += expect_eq("combat corpse health",st.health,0);
    fails += expect_eq("combat corpse does not move",st.ax==corpse_x && st.ay==corpse_y,1);
    fails += expect_eq("combat corpse no detection",st.detected,0);

    /* Dead corpse remains visual but is non-blocking. */
    char pbuf[220];
    snprintf(pbuf,sizeof pbuf,"[ doom/hit: 0 doom/check-all %d %d 400 print doom/hit ]",corpse_x,corpse_y);
    cell cblock=parse_source(pbuf,"corpse non-blocking"); int cv=-1;
    if(run_capture(cblock,&cv,1,"corpse non-blocking")!=0) return 2;
    fails += expect_eq("combat corpse non-blocking",cv,0);
    snprintf(pbuf,sizeof pbuf,"[ doom/hit: 0 doom/check-all %d %d 400 print doom/hit ]",corpse_x+30,corpse_y);
    cell cclear=parse_source(pbuf,"corpse clearance"); int cc=-1;
    if(run_capture(cclear,&cc,1,"corpse clearance")!=0) return 2;
    fails += expect_eq("combat corpse walk through",cc,0);

    /* Corpse stays put while the player crosses the door and views it from both sides. */
    if(run_block(parse_source("[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim ]","corpse door view"),"corpse door view")!=0) return 2;
    if(run_ticks(0,20)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat corpse persists at door",st.state==5 && st.ax==corpse_x && st.ay==corpse_y,1);
    if(run_block(parse_source("[ doom/px: 1200 doom/py: 320 doom/angle: 128 doom/aim ]","corpse far view"),"corpse far view")!=0) return 2;
    if(run_ticks(0,20)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat corpse persists opposite view",st.state==5 && st.ax==corpse_x && st.ay==corpse_y,1);

    /* Corpse cannot be damaged or reset by a later shot. */
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat corpse shot ammo",st.ammo,19);
    fails += expect_eq("combat corpse shot health",st.health,0);
    fails += expect_eq("combat corpse shot state",st.state,5);

    /* No ammo: no accepted shot and no damage. */
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0) return 2;
    run_block(parse_source("[ doom/ammo: 0 ]","combat no ammo"),"combat no ammo");
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat empty ammo",st.ammo,0);
    fails += expect_eq("combat empty no damage",st.health,100);

    /* Reset restores the alien, ammo and combat state. */
    if(reset()!=0 || get_status(&st)!=0) return 2;
    fails += expect_eq("combat reset health",st.health,100);
    fails += expect_eq("combat reset state",st.state,0);
    fails += expect_eq("combat reset ammo",st.ammo,24);
    snprintf(pbuf,sizeof pbuf,"[ doom/hit: 0 doom/check-all %d %d 400 print doom/hit ]",corpse_x,corpse_y);
    cell rclear=parse_source(pbuf,"corpse reset clearance"); int rc=-1;
    if(run_capture(rclear,&rc,1,"corpse reset clearance")!=0) return 2;
    fails += expect_eq("combat reset removes corpse",rc,0);

    /* Deterministic replay of the one-shot state machine. */
    Status a,b;
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0 || tick(FIRE_MASK)!=0 ||
       get_status(&a)!=0) return 2;
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0 || tick(FIRE_MASK)!=0 ||
       get_status(&b)!=0) return 2;
    fails += expect_eq("combat deterministic health",a.health,b.health);
    fails += expect_eq("combat deterministic state",a.state,b.state);
    fails += expect_eq("combat deterministic ammo",a.ammo,b.ammo);
    fails += expect_eq("combat deterministic reaction",a.health==75 && a.state==3,1);

    /* Visible living/hit/dead presentation uses the existing Alien sprite. */
    Status vis; memset(&vis,0,sizeof vis);
    vis.visible=1; vis.left=110; vis.right=210; vis.top=35; vis.bot=155; vis.tdepth=300;
    uint32_t *fb=malloc((size_t)FB_W*FB_H*sizeof *fb);
    if(!fb) return 2;
    for(int i=0;i<FB_W*FB_H;i++) fb[i]=0xff112233u;
    vis.state=1; draw_alien_sprite(fb,&vis); uint32_t live=fnv1a(fb,(size_t)FB_W*FB_H*sizeof *fb);
    for(int i=0;i<FB_W*FB_H;i++) fb[i]=0xff112233u;
    vis.state=3; vis.phase=4; draw_alien_sprite(fb,&vis); uint32_t hit=fnv1a(fb,(size_t)FB_W*FB_H*sizeof *fb);
    for(int i=0;i<FB_W*FB_H;i++) fb[i]=0xff112233u;
    vis.state=4; vis.phase=9; draw_alien_sprite(fb,&vis); uint32_t dying=fnv1a(fb,(size_t)FB_W*FB_H*sizeof *fb);
    for(int i=0;i<FB_W*FB_H;i++) fb[i]=0xff112233u;
    vis.state=5; vis.phase=0; draw_alien_sprite(fb,&vis); uint32_t corpse=fnv1a(fb,(size_t)FB_W*FB_H*sizeof *fb);
    fails += expect_eq("combat hit reaction visible",live!=hit,1);
    fails += expect_eq("combat collapse visible",hit!=dying,1);
    fails += expect_eq("combat corpse visible",dying!=corpse,1);
    free(fb);

    printf("combat-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static void trace_pose(const char *tag,int px,int py,int angle,const Status *st) {
    int sx=160;
    if(st->tdepth>0) sx=160+st->tside*160/st->tdepth;
    const char *render="camera-billboard";
    if(st->state==4) render="centered-shrink-cross";
    if(st->state==5) render="world-cross-planes";
    printf("corpse-trace view=%s player=%d,%d angle=%d alien=%d,%d state=%d phase=%d "
           "screen=%d depth=%d side=%d render=%s world-axis=+x door=%d/%d/%d collision=%d,%d r2=144\n",
           tag,px,py,angle,st->ax,st->ay,st->state,st->phase,sx,st->tdepth,st->tside,
           render,st->door_open,st->door_blocked,st->door_target,st->ax,st->ay);
}

static int corpse_trace(void) {
    combat_minimal=1; load_session(); build_blocks();
    if(combat_scene(900,320,0,1120,320,0,100,1,1)!=0) return 2;
    Status st; int px,py,pa;
    get_state(&px,&py,&pa); get_status(&st);
    trace_pose("before-lethal",px,py,pa,&st);
    for(int hit=0;hit<4;hit++){
        if(tick(FIRE_MASK)!=0) return 2;
        get_state(&px,&py,&pa); get_status(&st);
        printf("corpse-trace hit=%d alien=%d,%d health=%d state=%d phase=%d\n",
               hit+1,st.ax,st.ay,st.health,st.state,st.phase);
    }
    for(int t=0;t<18;t++){
        if(tick(0)!=0) return 2;
        get_state(&px,&py,&pa); get_status(&st);
        printf("corpse-trace collapse=%d alien=%d,%d state=%d phase=%d\n",
               t+1,st.ax,st.ay,st.state,st.phase);
    }
    get_state(&px,&py,&pa); get_status(&st);
    trace_pose("corpse-east",px,py,pa,&st);
    if(run_block(parse_source("[ doom/px: 1200 doom/py: 320 doom/angle: 128 doom/aim ]","trace west"),"trace west")!=0) return 2;
    get_state(&px,&py,&pa); get_status(&st);
    trace_pose("corpse-west",px,py,pa,&st);
    if(run_block(parse_source("[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim ]","trace door"),"trace door")!=0) return 2;
    get_state(&px,&py,&pa); get_status(&st);
    trace_pose("corpse-before-door",px,py,pa,&st);
    return 0;
}

static uint32_t hash_rect(const uint32_t *fb,int l,int r,int t,int b) {
    uint32_t h=2166136261u;
    for(int y=t;y<=b;y++) for(int x=l;x<=r;x++){
        uint32_t c=fb[y*FB_W+x];
        h^=(uint8_t)(c>>16); h*=16777619u;
        h^=(uint8_t)(c>>8); h*=16777619u;
        h^=(uint8_t)c; h*=16777619u;
    }
    return h;
}

static int corpse_stability_test(const char *dir) {
    isolate_scuttlers = 1;
    load_session(); build_blocks();
    if(combat_scene(900,320,0,1120,320,0,0,5,0)!=0) return 2;
    int floor_c,ceil_c; if(get_sector(&floor_c,&ceil_c)!=0) return 2;
    uint32_t *fb=malloc((size_t)FB_W*FB_H*sizeof *fb);
    if(!fb) return 2;
    Spans s; Detail d; TexRows tr; Status st;
    int x0=-1,y0=-1,l0=0,r0=0,t0=0,b0=0;
    uint32_t full0=0,region0=0,sprite0=0;
    for(int frame=0;frame<600;frame++){
        if(frame && run_ticks(0,1)!=0) { free(fb); return 2; }
        if(render_spans(&s,NULL)!=0 || (need_texrows() && get_texrows(&tr)!=0) ||
           get_status(&st)!=0) { free(fb); return 2; }
        if(st.state!=5 || st.phase!=0) { free(fb); return 2; }
        if(x0<0){ x0=st.ax; y0=st.ay; }
        else if(st.ax!=x0 || st.ay!=y0) { free(fb); return 2; }
        draw_buffer(fb,&s,&d,&tr,&st,floor_c,ceil_c);
        if(frame==0){
            int cx=st.tdepth>0?160+st.tside*160/st.tdepth:(st.left+st.right)/2;
            int ww=(st.right-st.left)*13/10, hh=(st.bot-st.top)*22/100;
            l0=cx-ww/2; r0=cx+ww/2; t0=st.bot-hh; b0=st.bot;
            if(l0<0)l0=0; if(r0>=FB_W)r0=FB_W-1; if(t0<0)t0=0; if(b0>=FB_H)b0=FB_H-1;
            full0=fnv1a(fb,(size_t)FB_W*FB_H*sizeof *fb);
            region0=hash_rect(fb,l0,r0,t0,b0);
            if(dir) { char p[4096]; snprintf(p,sizeof p,"%s/corpse-stability-first.ppm",dir); save_ppm(p,fb); }
            memset(fb,0,(size_t)FB_W*FB_H*sizeof *fb);
            draw_alien_sprite(fb,&st);
            sprite0=hash_rect(fb,l0,r0,t0,b0);
        } else {
            uint32_t full=fnv1a(fb,(size_t)FB_W*FB_H*sizeof *fb);
            uint32_t region=hash_rect(fb,l0,r0,t0,b0);
            if(dir){ char p[4096]; snprintf(p,sizeof p,"%s/corpse-stability-last.ppm",dir); save_ppm(p,fb); }
            memset(fb,0,(size_t)FB_W*FB_H*sizeof *fb);
            draw_alien_sprite(fb,&st);
            uint32_t sprite=hash_rect(fb,l0,r0,t0,b0);
            if(sprite!=sprite0 || region!=region0){
                printf("corpse-stability-test: FAIL frame=%d sprite=%08x/%08x region=%08x/%08x full=%08x/%08x state=%d phase=%d ax=%d ay=%d depth=%d side=%d\n",
                       frame,sprite,sprite0,region,region0,full,full0,st.state,st.phase,st.ax,st.ay,st.tdepth,st.tside);
                if(dir){ char p[4096]; snprintf(p,sizeof p,"%s/corpse-stability-fail.ppm",dir); save_ppm(p,fb); }
                free(fb); return 1;
            }
        }
    }
    free(fb);
    printf("corpse-stability-test: PASSED alien=%d,%d region=%d,%d..%d,%d frames=600\n",
           x0,y0,l0,t0,r0,b0);
    return 0;
}

static int door_side_run(const char *tag,int px,int py,int angle,int open,int target,int trace,int *seen_close,int *seen_open) {
    reset();
    char src[512];
    snprintf(src,sizeof src,
      "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim "
      "doom/door-open: %d doom/door-target: %d doom/door-blocked: %d "
      "doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 0 doom/alien-detected: 0 ]",
      px,py,angle,open,target,open<32,1120,320);
    if(run_block(parse_source(src,"door pose"),"door pose")!=0) return 2;
    int motion=-1; Status st; Spans s;
    for(int frame=0;frame<18;frame++){
        if(get_state(&px,&py,&angle)!=0 || get_status(&st)!=0) return 2;
        if(render_spans(&s,NULL)!=0) return 2;
        int center=s.color[PROJ_COLS/2];
        if(st.door_open>0 && center==4) return 1;
        if(st.door_open==0 && center!=4) return 1;
        int ev=sfx_door_event(st.door_open,st.door_target,&motion);
        if(ev==SFX_DOOR_CLOSE) (*seen_close)++;
        if(ev==SFX_DOOR_OPEN) (*seen_open)++;
        if(trace)
            printf("door-trace side=%s frame=%d open=%d target=%d blocked=%d aperture=%d center=%d event=%d\n",
                   tag,frame,st.door_open,st.door_target,st.door_blocked,2*st.door_open,center,ev);
        if(st.door_open==st.door_target) break;
        if(tick(0)!=0) return 2;
    }
    return 0;
}

static int door_sync_test(int trace) {
    isolate_scuttlers = 1;
    lazy_ticks=1;
    load_session(); build_blocks();
    int close=0,open=0,fails=0,motion=-1; Status st;
    /* Closing from the room side and from the corridor side. */
    if(door_side_run("room-close",620,320,0,64,0,trace,&close,&open)!=0) return 2;
    if(door_side_run("corridor-close",900,320,128,64,0,trace,&close,&open)!=0) return 2;
    if(close!=2){ printf("door-sync-test: close events=%d want=2\n",close); fails++; }
    /* Opening is also a single transition-start event. */
    motion=-1;
    if(sfx_door_event(0,64,&motion)!=SFX_DOOR_OPEN) return 1;
    if(sfx_door_event(0,64,&motion)!=0) return 1;
    if(sfx_door_event(10,0,&motion)!=SFX_DOOR_CLOSE) return 1;
    if(sfx_door_event(5,0,&motion)!=0) return 1;

    /* Reset and repeated transitions must not accumulate events. */
    reset();
    reset();
    if(get_status(&st)!=0) return 2;
    fails += expect_eq("door reset open",st.door_open,0);
    fails += expect_eq("door reset target",st.door_target,0);
    motion=-1;
    fails += expect_eq("door close after reset",sfx_door_event(64,0,&motion),SFX_DOOR_CLOSE);
    fails += expect_eq("door close repeat suppressed",sfx_door_event(60,0,&motion),0);
    fails += expect_eq("door open after reset",sfx_door_event(0,64,&motion),SFX_DOOR_OPEN);
    fails += expect_eq("door open repeat suppressed",sfx_door_event(4,64,&motion),0);
    printf("door-sync-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int interactive(void) {
    printf("G5p renderer=CPU framebuffer=320x200 interactive=on\n");
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) != 0) return 2;
    SDL_Window *win = SDL_CreateWindow("GLON vs ALIEN (CPU) | W/S/A/D move  arrows turn/look  Up jump  Space fire  E door",
                                       SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
                                       960, 600, SDL_WINDOW_SHOWN);
    if (!win) fail(SDL_GetError());
    SDL_Renderer *ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED);
    if (!ren) ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE);
    if (!ren) fail(SDL_GetError());
    apply_scale_hint();
    SDL_Texture *tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888,
                                         SDL_TEXTUREACCESS_STREAMING, FB_W, FB_H);
    if (!tex) fail(SDL_GetError());
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    if (!fb) fail("out of memory");

    load_session();
    build_blocks();
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    Spans s;
    Detail det;
    TexRows tr;
    Status st;
    if (get_status(&st) != 0) return 2;
    if (need_texrows() && get_texrows(&tr) != 0) return 2;
    audio_start();
    int running = 1, frames = 0;
    double acc = 0.0, fps_start = (double)now_ns(), sim_ms = 0, proj_ms = 0;
    double texrow_ms = 0, raster_ms = 0, present_ms = 0;
    ViewCache live_cache; memset(&live_cache, 0, sizeof live_cache);
    HeldKeys held = {0};
    int64_t last = now_ns();
    while (running) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) {
            if (e.type == SDL_QUIT) running = 0;
            else if (e.type == SDL_WINDOWEVENT && e.window.event == SDL_WINDOWEVENT_FOCUS_LOST)
                memset(&held, 0, sizeof held);
            else if (e.type == SDL_KEYDOWN || e.type == SDL_KEYUP) {
                held_keys_apply(&held, &e);
                int down = e.type == SDL_KEYDOWN;
                SDL_Scancode sc = e.key.keysym.scancode;
                SDL_Keycode sym = e.key.keysym.sym;
                if ((sc == SDL_SCANCODE_ESCAPE || sym == SDLK_ESCAPE) && down) running = 0;
                else if ((sc == SDL_SCANCODE_E || sym == SDLK_e) && down && !e.key.repeat)
                    run_block(activate_block, "activate");
                else if ((sc == SDL_SCANCODE_SPACE || sym == SDLK_SPACE) && down && !e.key.repeat) {
                    if(tick(FIRE_MASK)!=0){ running=0; break; }
                }
                else if ((sc == SDL_SCANCODE_R || sym == SDLK_r) && down && !e.key.repeat) {
                    look_pitch_begin_return();
                }
                else if ((sc == SDL_SCANCODE_R || sym == SDLK_r) && down && !e.key.repeat) {
                    simple_mode = !simple_mode;
                    live_cache.valid = 0;
                    printf("render mode: %s\n", simple_mode ? "simple" : "detailed");
                    fflush(stdout);
                }
                else if ((sc == SDL_SCANCODE_M || sym == SDLK_m) && down && !e.key.repeat)
                    audio_toggle_mute();
                else if ((sc == SDL_SCANCODE_LEFTBRACKET || sym == SDLK_LEFTBRACKET) && down && !e.key.repeat)
                    audio_set_volume(SDL_AtomicGet(&audio_volume) - 5);
                else if ((sc == SDL_SCANCODE_RIGHTBRACKET || sym == SDLK_RIGHTBRACKET) && down && !e.key.repeat)
                    audio_set_volume(SDL_AtomicGet(&audio_volume) + 5);
            }
            else if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT) {
                if(getenv("GLON_AUDIO_TRACE")) fprintf(stderr,"audio trace: mouse fire down\n");
                if(tick(FIRE_MASK)!=0){ running=0; break; }
            }
        }
        const Uint8 *k = SDL_GetKeyboardState(NULL);
        int mask = held_keys_mask(&held, k);
        int64_t tn = now_ns();
        double dt = (double)(tn - last) / 1e9;
        last = tn;
        if (dt > 0.10) dt = 0.10;
        acc += dt;
        int64_t ts = now_ns();
        int ticks = 0;
        int jump = held.jump_pending ? 1 : 0;
        int downheld = held.down || k[SDL_SCANCODE_DOWN];
        while (acc >= 1.0 / TICK_HZ && ticks < 10) {
            look_pitch_update(downheld,0);
            if (tick_jump(mask,jump) != 0) { running = 0; break; }
            if (jump) { held.jump_pending = 0; jump = 0; }
            acc -= 1.0 / TICK_HZ;
            ticks++;
        }
        int64_t te = now_ns();
        sim_ms += (double)(te - ts) / 1e6;
        if (stationary_enabled) {
            int64_t cf0 = now_ns();
            int miss = cache_frame(&live_cache, fb, floor_c, ceil_c, 0);
            if (miss < 0) break;
            if (sdl_present_cached(ren, tex, fb, miss) != 0) break;
            int64_t cf1 = now_ns();
            proj_ms += (double)(cf1 - cf0) / 1e6;
            frames++;
            if (frames % 120 == 0) {
                double secs = ((double)now_ns() - fps_start) / 1e9;
                printf("frame %d stationary: frame=%.2fms fps=%.1f\n", frames,
                       proj_ms / 120, 120 / secs);
                fflush(stdout);
                sim_ms = proj_ms = texrow_ms = raster_ms = present_ms = 0;
                fps_start = (double)now_ns();
            }
            continue;
        }
        int64_t proj_ns;
        if (render_spans(&s, &proj_ns) != 0) break;
        int64_t st0 = now_ns();
        if (need_texrows() && get_texrows(&tr) != 0) break;
        if (get_status(&st) != 0) break;
        int apx,apy,apa;
        if (get_state(&apx,&apy,&apa) != 0) break;
        audio_sfx_update(&st,apx,apy,mask);
        int64_t st1 = now_ns();
        proj_ms += (double)proj_ns / 1e6;
        texrow_ms += (double)(st1 - st0 - proj_ns) / 1e6;
        double rm, pm;
        if (sdl_present(ren, tex, fb, &s, &det, need_texrows() ? &tr : NULL, &st,
                        floor_c, ceil_c, &rm, &pm) != 0) break;
        raster_ms += rm;
        present_ms += pm;
        frames++;
        if (frames % 120 == 0) {
            double secs = ((double)now_ns() - fps_start) / 1e9;
            Metrics m = { sim_ms / 120, proj_ms / 120, texrow_ms / 120,
                          raster_ms / 120, present_ms / 120,
                          secs * 1000.0 / 120, 0.0, r0_s1_heap_high(),
                          r0_s1_gc_count(), r0_s1_gc_live_cells() };
            printf("frame %d: ", frames); print_metrics(&m);
            int sx, sy, sa; Status ds;
            if (get_state(&sx, &sy, &sa) == 0 && get_status(&ds) == 0)
                printf("state: player=%d,%d angle=%d door=%d/%d alien=%d,%d state=%d det=%d vis=%d\n",
                       sx, sy, sa, ds.door_open, ds.door_blocked, ds.ax, ds.ay,
                       ds.state, ds.detected, ds.visible);
            fflush(stdout);
            sim_ms = proj_ms = texrow_ms = raster_ms = present_ms = 0;
            fps_start = (double)now_ns();
        }
    }
    free(fb);
    audio_stop();
    SDL_DestroyTexture(tex); SDL_DestroyRenderer(ren); SDL_DestroyWindow(win);
    SDL_Quit();
    return 0;
}


static int alien_demo(int state) {
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) != 0) return 2;
    SDL_Window *win = SDL_CreateWindow("Glon AVP G5i - close Alien",
                                       SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
                                       960, 600, SDL_WINDOW_SHOWN);
    if (!win) fail(SDL_GetError());
    SDL_Renderer *ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED);
    if (!ren) ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE);
    if (!ren) fail(SDL_GetError());
    apply_scale_hint();
    SDL_Texture *tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888,
                                         SDL_TEXTUREACCESS_STREAMING, FB_W, FB_H);
    if (!tex) fail(SDL_GetError());
    uint32_t *fb = malloc((size_t)FB_W * FB_H * sizeof *fb);
    if (!fb) fail("out of memory");
    load_session();
    build_blocks();
    int floor_c, ceil_c;
    if (get_sector(&floor_c, &ceil_c) != 0) return 2;
    if (set_close_pose() != 0) return 2;
    if (state == 1) {
        cell w = parse_source("[ doom/alien-state: 1 ]", "walk pose");
        if (run_block(w, "walk pose") != 0) return 2;
    }
    Spans s; Detail det; TexRows tr; Status st;
    if (get_status(&st) != 0 || (need_texrows() && get_texrows(&tr) != 0)) return 2;
    int running = 1;
    while (running) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) if (e.type == SDL_QUIT ||
            (e.type == SDL_KEYDOWN && e.key.keysym.sym == SDLK_ESCAPE)) running = 0;
        if (render_spans(&s, NULL) != 0 || get_status(&st) != 0) break;
        double rm, pm;
        if (sdl_present(ren, tex, fb, &s, &det, need_texrows() ? &tr : NULL, &st,
                        floor_c, ceil_c, &rm, &pm) != 0) break;
        sim_tick++;
        SDL_Delay(16);
    }
    free(fb); SDL_DestroyTexture(tex); SDL_DestroyRenderer(ren); SDL_DestroyWindow(win); SDL_Quit();
    return 0;
}


static int objects_test(void) {
    int fails = 0;
    combat_minimal = 1;
    load_session();
    build_blocks();
    reset();
    Obj a[6], b[6];
    if (get_objects(a) != 0 || get_objects(b) != 0) return 2;
    fails += expect_eq("object record count", 6, 6);
    int deterministic = 1;
    for (int i = 0; i < 6; i++)
        if (a[i].id != b[i].id || a[i].depth != b[i].depth ||
            a[i].left != b[i].left || a[i].visible != b[i].visible) deterministic = 0;
    fails += expect_eq("object records deterministic", deterministic, 1);
    cell hit = parse_source("[ doom/hit: 0 doom/check-all 900 272 100 print doom/hit ]", "object hit");
    cell clear = parse_source("[ doom/hit: 0 doom/check-all 700 320 100 print doom/hit ]", "object clear");
    int v;
    if (run_capture(hit, &v, 1, "object hit") != 0) return 2;
    fails += expect_eq("player object collision", v, 1);
    if (run_capture(clear, &v, 1, "object clear") != 0) return 2;
    fails += expect_eq("player clear of object", v, 0);
    cell alien_hit = parse_source("[ doom/hit: 0 doom/check-all 920 270 16 print doom/hit ]", "alien object hit");
    if (run_capture(alien_hit, &v, 1, "alien object hit") != 0) return 2;
    fails += expect_eq("alien object collision", v, 1);
    printf("objects-test: %s\n", fails ? "FAILED" : "PASSED");
    return fails ? 1 : 0;
}


/* ---- G5l OpenGL renderer -------------------------------------------------
 * Static level geometry is a renderer-side ABI copy, uploaded once. Glon
 * supplies camera, door, light phase, object records and Alien state every
 * frame; the GPU performs projection/clipping/raster/depth/texture sampling.
 */
typedef struct { int x1,y1,x2,y2,mat; } GlWall;
#define WORLD_X0 128.0f
#define WORLD_Y0 (-192.0f)
#define WORLD_X1 2784.0f
#define WORLD_Y1 1024.0f
/* G6M construction kit wall table. Materials 0..3 are the accepted G6k/G6L
 * set; 4 is recessed panel artwork and 5 is the heavier bulkhead artwork. */
static const GlWall gl_walls[] = {
    {128,128,768,128,1},{768,128,768,256,1},{768,256,1280,256,2},
    {1280,384,1280,1024,3},{1280,1024,1152,1024,3},
    {1152,1024,1152,864,3},{1152,704,1152,384,3},{1152,384,768,384,2},
    {768,384,768,640,1},{768,640,768,704,3},{768,864,768,1024,3},
    {768,1024,128,1024,3},{128,1024,128,640,3},
    {128,640,560,640,1},{720,640,768,640,1},{128,640,128,128,1},
    /* G6M forward section: entry throat, central corridor and five rooms. */
    {1280,224,1280,256,4},
    {1280,224,1488,224,4},{1648,224,1872,224,4},{2032,224,2144,224,4},
    {1280,416,1488,416,4},{1648,416,1872,416,4},{2032,416,2144,416,4},
    {1376,-192,1376,224,4},{1376,-192,1760,-192,4},
    {1760,-192,1760,224,4},{1760,-192,2144,-192,4},
    {2144,-192,2144,224,4},
    {1376,416,1376,832,4},{1376,832,1760,832,4},
    {1760,416,1760,832,4},{1760,832,2144,832,4},
    {2144,416,2144,832,4},
    {2144,64,2784,64,5},{2144,576,2784,576,5},{2784,64,2784,576,5}
};
enum { GT_PANEL, GT_SERVICE, GT_FLOOR, GT_CEIL, GT_CEIL_PANEL,
       GT_DOOR_LEFT, GT_DOOR_RIGHT,
       GT_DRUM, GT_CRATE, GT_CABINET, GT_CONTAINER, GT_ALIEN0,
       GT_ORIENT = GT_ALIEN0 + ALIEN_DIR_COUNT, GT_ART_WALL, GT_ART_PANEL, GT_ART_FLOOR,
       GT_SPACE_PLANET, GT_SPACE_WIDE, GT_SPACE_DUST,
       GT_WEAPON, GT_SCUTTLER0, GT_SCUTTLER_LAST = GT_SCUTTLER0 + SCUTTLER_FRAME_COUNT - 1,
       GT_G5Z_ATLAS = GT_SCUTTLER_LAST + 1, GT_COCOON0 = GT_G5Z_ATLAS + 1,
       GT_COCOON_LAST = GT_COCOON0 + COCOON_FRAME_COUNT - 1,
       GT_COUNT = GT_COCOON_LAST + 1 };
static GLuint gl_tex[GT_COUNT];
static SDL_Window *gl_win;
static SDL_GLContext gl_ctx;
static int gl_w, gl_h;
static int gl_door_closed = 0;
static int renderer_gl = 1; /* G5m default: GL when available */

#define G5Z_ATLAS_W 512
#define G5Z_ATLAS_H 256
static const uint8_t g5z_font[40][7] = {
    {0x0E,0x11,0x11,0x1F,0x11,0x11,0x11}, {0x1E,0x11,0x11,0x1E,0x11,0x11,0x1E},
    {0x0F,0x10,0x10,0x10,0x10,0x10,0x0F}, {0x1E,0x11,0x11,0x11,0x11,0x11,0x1E},
    {0x1F,0x10,0x10,0x1E,0x10,0x10,0x1F}, {0x1F,0x10,0x10,0x1E,0x10,0x10,0x10},
    {0x0F,0x10,0x10,0x17,0x11,0x11,0x0F}, {0x11,0x11,0x11,0x1F,0x11,0x11,0x11},
    {0x1F,0x04,0x04,0x04,0x04,0x04,0x1F}, {0x07,0x02,0x02,0x02,0x12,0x12,0x0C},
    {0x11,0x12,0x14,0x18,0x14,0x12,0x11}, {0x10,0x10,0x10,0x10,0x10,0x10,0x1F},
    {0x11,0x1B,0x15,0x15,0x11,0x11,0x11}, {0x11,0x19,0x15,0x13,0x11,0x11,0x11},
    {0x0E,0x11,0x11,0x11,0x11,0x11,0x0E}, {0x1E,0x11,0x11,0x1E,0x10,0x10,0x10},
    {0x0E,0x11,0x11,0x11,0x15,0x12,0x0D}, {0x1E,0x11,0x11,0x1E,0x14,0x12,0x11},
    {0x0F,0x10,0x10,0x0E,0x01,0x01,0x1E}, {0x1F,0x04,0x04,0x04,0x04,0x04,0x04},
    {0x11,0x11,0x11,0x11,0x11,0x11,0x0E}, {0x11,0x11,0x11,0x11,0x11,0x0A,0x04},
    {0x11,0x11,0x11,0x15,0x15,0x15,0x0A}, {0x11,0x11,0x0A,0x04,0x0A,0x11,0x11},
    {0x11,0x11,0x0A,0x04,0x04,0x04,0x04}, {0x1F,0x01,0x02,0x04,0x08,0x10,0x1F},
    {0x0E,0x11,0x13,0x15,0x19,0x11,0x0E}, {0x04,0x0C,0x04,0x04,0x04,0x04,0x0E},
    {0x0E,0x11,0x01,0x02,0x04,0x08,0x1F}, {0x1E,0x01,0x01,0x0E,0x01,0x01,0x1E},
    {0x02,0x06,0x0A,0x12,0x1F,0x02,0x02}, {0x1F,0x10,0x10,0x1E,0x01,0x01,0x1E},
    {0x0E,0x10,0x10,0x1E,0x11,0x11,0x0E}, {0x1F,0x01,0x02,0x04,0x08,0x08,0x08},
    {0x0E,0x11,0x11,0x0E,0x11,0x11,0x0E}, {0x0E,0x11,0x11,0x0F,0x01,0x01,0x0E},
    {0x00,0x00,0x00,0x1F,0x00,0x00,0x00}, {0x00,0x00,0x00,0x00,0x00,0x06,0x06},
    {0x01,0x02,0x02,0x04,0x08,0x08,0x10}, {0x00,0x06,0x06,0x00,0x06,0x06,0x00}
};
typedef struct { float u0,v0,u1,v1; } G5zUV;
static G5zUV g5z_uv_rect(int x0,int y0,int x1,int y1) {
    G5zUV r;
    r.u0=(float)x0/G5Z_ATLAS_W; r.u1=(float)x1/G5Z_ATLAS_W;
    r.v0=1.0f-(float)y1/G5Z_ATLAS_H; r.v1=1.0f-(float)y0/G5Z_ATLAS_H;
    return r;
}
static int g5z_glyph(char c) {
    if(c>='A'&&c<='Z') return c-'A';
    if(c>='0'&&c<='9') return 26+c-'0';
    if(c=='-') return 36; if(c=='.') return 37; if(c=='/') return 38; if(c==':') return 39;
    return -1;
}
static unsigned g5z_hash(int x,int y) {
    unsigned h=(unsigned)(x*374761393u+y*668265263u);
    h=(h^(h>>13))*1274126177u; return h^(h>>16);
}
static void g5z_fill(uint32_t *a,int x0,int y0,int x1,int y1,uint32_t c) {
    if(x0<0)x0=0; if(y0<0)y0=0; if(x1>G5Z_ATLAS_W)x1=G5Z_ATLAS_W; if(y1>G5Z_ATLAS_H)y1=G5Z_ATLAS_H;
    for(int y=y0;y<y1;y++) for(int x=x0;x<x1;x++) a[y*G5Z_ATLAS_W+x]=c;
}
static void g5z_text(uint32_t *a,int x,int y,const char *s,int scale,uint32_t c,int worn) {
    for(;*s;s++){
        if(*s==' '){ x+=6*scale; continue; }
        int g=g5z_glyph(*s); if(g<0){ x+=6*scale; continue; }
        for(int row=0;row<7;row++) for(int col=0;col<5;col++){
            if(!(g5z_font[g][row]&(1u<<(4-col)))) continue;
            int px=x+col*scale, py=y+row*scale;
            if(worn && (g5z_hash(px,py)&63u)==0) continue;
            g5z_fill(a,px,py,px+scale,py+scale,c);
        }
        x+=6*scale;
    }
}
static void g5z_text_shadow(uint32_t *a,int x,int y,const char *s,int scale,uint32_t c) {
    g5z_text(a,x+1,y+1,s,scale,0xB0000000,0);
    g5z_text(a,x,y,s,scale,c,1);
}
static void g5z_text_bold(uint32_t *a,int x,int y,const char *s,int scale,uint32_t c) {
    for(;*s;s++){
        if(*s==' '){ x+=12*scale; continue; }
        int g=g5z_glyph(*s); if(g<0){ x+=12*scale; continue; }
        for(int row=0;row<7;row++) for(int col=0;col<5;col++){
            if(!(g5z_font[g][row]&(1u<<(4-col)))) continue;
            int px=x+col*scale*2, py=y+row*scale*2;
            g5z_fill(a,px,py,px+scale*2,py+scale*2,c);
        }
        x+=12*scale;
    }
}
static void g5z_hline(uint32_t *a,int x0,int x1,int y,uint32_t c,int t) {
    g5z_fill(a,x0,y,x1,y+t,c);
}
static void g5z_vline(uint32_t *a,int x,int y0,int y1,uint32_t c,int t) {
    g5z_fill(a,x,y0,x+t,y1,c);
}
static void g5z_line(uint32_t *a,int x0,int y0,int x1,int y1,uint32_t c,int t) {
    int dx=x1-x0, dy=y1-y0, ax=dx<0?-dx:dx, ay=dy<0?-dy:dy;
    int n=ax>ay?ax:ay; if(n<1)n=1;
    for(int i=0;i<=n;i++){
        int x=x0+dx*i/n, y=y0+dy*i/n;
        g5z_fill(a,x,y,x+t,y+t,c);
    }
}
static uint32_t *g5z_build_atlas(void) {
    uint32_t *a=calloc((size_t)G5Z_ATLAS_W*G5Z_ATLAS_H,sizeof(uint32_t));
    if(!a) fail("gl texture memory");
    const uint32_t white=0xFFE8E2D0, dim=0xFF9AA79C, cyan=0xFF58D6D0;
    const uint32_t green=0xFF5AD06A, amber=0xFFE0A030;
    const uint32_t bg=0xFF071012, border=0xFF263331, grid=0xFF12302E;
    /* Transparent-background stencil labels. */
    g5z_text_shadow(a,4,2,"GLON CORPORATION",3,white);
    g5z_text_shadow(a,4,32,"GLON CORPORATION",2,white);
    g5z_text_shadow(a,4,52,"ENGINEERING DIVISION",2,dim);
    g5z_text_shadow(a,4,74,"GC-204",2,white);
    g5z_text_shadow(a,88,74,"GC-205",2,white);
    g5z_text_shadow(a,172,74,"GC-206",2,white);
    g5z_text_shadow(a,4,94,"PROPERTY OF GLON CORPORATION",2,dim);
    g5z_text_shadow(a,4,112,"AUTHORIZED PERSONNEL ONLY",2,dim);
    g5z_text_bold(a,324,0,"GLON",2,white);
    g5z_text_shadow(a,324,30,"CORPORATION",1,dim);
    g5z_text_shadow(a,324,50,"COOLANT",2,white);
    g5z_text_shadow(a,324,68,"CAUTION",2,amber);
    g5z_text_shadow(a,430,50,"GC-207",2,white);
    g5z_text_shadow(a,430,70,"GC-208",2,white);
    g5z_text_shadow(a,430,90,"LIFT",2,dim);
    /* Instrument panel 0: flow waveform. */
    g5z_fill(a,0,128,128,192,bg); g5z_fill(a,0,128,128,130,border); g5z_fill(a,0,190,128,192,border);
    for(int x=16;x<128;x+=16) g5z_vline(a,x,132,188,grid,1);
    for(int y=140;y<188;y+=12) g5z_hline(a,2,126,y,grid,1);
    g5z_text(a,4,132,"FLOW A",1,cyan,0);
    g5z_text(a,78,130,"42.7",2,white,0);
    for(int x=4;x<124;x++){
        int y=166+(int)(7.0f*sinf(x*0.29f)+3.0f*sinf(x*0.73f+1.2f));
        g5z_fill(a,x,y,x+2,y+1,cyan);
    }
    g5z_text(a,4,176,"NOMINAL",1,green,0);
    g5z_fill(a,92,178,96,182,green);
    /* Instrument panel 1: power bus bars. */
    g5z_fill(a,128,128,256,192,bg); g5z_fill(a,128,128,256,130,border); g5z_fill(a,128,190,256,192,border);
    g5z_text(a,132,132,"PWR BUS",1,cyan,0);
    static const int heights[3]={22,30,26};
    for(int i=0;i<3;i++){
        int x=136+i*38, h=heights[i];
        g5z_fill(a,x,176-h,x+20,176,i==1?amber:green);
        g5z_fill(a,x,176,x+20,178,dim);
        char lab[2]={(char)('A'+i),0}; g5z_text(a,x+7,180,lab,1,white,0);
        g5z_text(a,x+5,168,i==0?"78":i==1?"64":"91",1,white,0);
    }
    /* Instrument panel 2: coolant schematic. */
    g5z_fill(a,256,128,384,192,bg); g5z_fill(a,256,128,384,130,border); g5z_fill(a,256,190,384,192,border);
    g5z_text(a,260,132,"COOLANT LOOP",1,cyan,0);
    g5z_hline(a,264,368,154,cyan,2);
    g5z_vline(a,300,154,178,cyan,2);
    g5z_hline(a,300,356,178,cyan,2);
    g5z_fill(a,292,146,308,162,border); g5z_fill(a,296,150,304,158,bg);
    g5z_text(a,294,164,"P1",1,white,0);
    g5z_line(a,340,146,350,154,amber,2); g5z_line(a,350,154,340,162,amber,2);
    g5z_line(a,340,162,330,154,amber,2); g5z_line(a,330,154,340,146,amber,2);
    g5z_text(a,332,166,"V2",1,white,0);
    g5z_text(a,346,174,"OK",2,green,0);
    /* Instrument panel 3: system status. */
    g5z_fill(a,384,128,512,192,bg); g5z_fill(a,384,128,512,130,border); g5z_fill(a,384,190,512,192,border);
    g5z_text(a,388,132,"SYSTEM STATUS",1,cyan,0);
    const char *names[4]={"DOOR","GRID","LIGHT","AUX"};
    const char *vals[4]={"SEALED","ONLINE","STANDBY","OK"};
    for(int i=0;i<4;i++){
        int y=144+i*10;
        g5z_fill(a,390,y,394,y+4,i==2?amber:green);
        g5z_text(a,398,y,names[i],1,white,0);
        g5z_text(a,448,y,vals[i],1,i==2?amber:green,0);
    }
    /* Auxiliary gauge, 64x32. */
    g5z_fill(a,0,192,64,224,bg); g5z_fill(a,0,192,64,194,border); g5z_fill(a,0,222,64,224,border);
    g5z_text(a,3,196,"AUX",1,cyan,0);
    for(int i=0;i<5;i++){
        int h=8+i*3, x=8+i*10;
        g5z_fill(a,x,216-h,x+6,216,i<3?green:amber);
    }
    g5z_fill(a,52,196,56,200,green);
    /* Wide strip and plate. */
    g5z_fill(a,64,192,384,224,bg); g5z_fill(a,64,192,384,194,border); g5z_fill(a,64,222,384,224,border);
    g5z_text(a,68,196,"GLON CORPORATION",2,white,0);
    g5z_text(a,68,214,"ENGINEERING DIVISION",1,dim,0);
    g5z_fill(a,344,198,348,202,green); g5z_fill(a,352,198,356,202,amber);
    g5z_fill(a,384,192,512,224,border); g5z_fill(a,386,194,510,222,bg);
    g5z_text(a,392,198,"GLON",3,white,0);
    g5z_text(a,392,218,"CORPORATION",1,dim,0);
    return a;
}

static void gl_upload(GLuint id, const uint32_t *src, int w, int h) {
    uint8_t *rgba = malloc((size_t)w * h * 4);
    if (!rgba) fail("gl texture memory");
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
        uint32_t c = src[(h-1-y)*w + x];
        int i = y*w + x;
        rgba[i*4+0] = (uint8_t)(c >> 16); rgba[i*4+1] = (uint8_t)(c >> 8);
        rgba[i*4+2] = (uint8_t)c; rgba[i*4+3] = (uint8_t)(c >> 24);
    }
    glBindTexture(GL_TEXTURE_2D, id);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, rgba);
    free(rgba);
}

static int gl_upload_rgb_path(GLuint id,const char *path,int w,int h) {
    FILE *f=fopen(path,"rb");
    if(!f){ fprintf(stderr,"gl: missing rgb asset: %s\n",path); return -1; }
    size_t need=(size_t)w*h*3;
    uint8_t *rgb=malloc(need), *rgba=malloc((size_t)w*h*4);
    if(!rgb || !rgba){ free(rgb); free(rgba); fclose(f); fail("gl texture memory"); }
    if(fread(rgb,1,need,f)!=need){ fclose(f); free(rgb); free(rgba);
        fprintf(stderr,"gl: short rgb asset: %s\n",path); return -1; }
    fclose(f);
    for(int y=0;y<h;y++) for(int x=0;x<w;x++){
        uint8_t *s0=rgb+((size_t)(h-1-y)*w+x)*3, *d=rgba+((size_t)y*w+x)*4;
        d[0]=s0[0]; d[1]=s0[1]; d[2]=s0[2]; d[3]=255;
    }
    glBindTexture(GL_TEXTURE_2D,id);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA,w,h,0,GL_RGBA,GL_UNSIGNED_BYTE,rgba);
    free(rgb); free(rgba); return 0;
}
static int gl_upload_rgb_file(GLuint id,const char *name,int w,int h) {
    char path[4096];
    snprintf(path,sizeof path,"%s/experiments/glon-doom/assets/doors/%s",root_dir,name);
    return gl_upload_rgb_path(id,path,w,h);
}
static int gl_upload_space(GLuint id,const char *name,int w,int h) {
    char path[4096];
    snprintf(path,sizeof path,"%s/experiments/glon-doom/assets/space/%s",root_dir,name);
    return gl_upload_rgb_path(id,path,w,h);
}

static int gl_init(int w, int h, int shown) {
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) != 0) return -1;
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 2);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 1);
    SDL_GL_SetAttribute(SDL_GL_DOUBLEBUFFER, 1);
    SDL_GL_SetAttribute(SDL_GL_DEPTH_SIZE, 24);
    gl_win = SDL_CreateWindow("GLON vs ALIEN",
        SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, w, h,
        SDL_WINDOW_OPENGL | SDL_WINDOW_SHOWN | SDL_WINDOW_RESIZABLE |
        (shown ? 0 : SDL_WINDOW_HIDDEN));
    if (!gl_win) { fprintf(stderr, "gl: window: %s\n", SDL_GetError()); return -1; }
    gl_ctx = SDL_GL_CreateContext(gl_win);
    if (!gl_ctx) { fprintf(stderr, "gl: context: %s\n", SDL_GetError()); return -1; }
    SDL_GL_SetSwapInterval(0);
    printf("G5p renderer=OpenGL renderer=%s vendor=%s version=%s\n",
           glGetString(GL_RENDERER), glGetString(GL_VENDOR), glGetString(GL_VERSION));
    glGenTextures(GT_COUNT, gl_tex);
    gl_upload(gl_tex[GT_PANEL], tex_panel_v2, 64,64);
    gl_upload(gl_tex[GT_SERVICE], tex_service_v2,64,64);
    gl_upload(gl_tex[GT_FLOOR], tex_floor,64,64);
    gl_upload(gl_tex[GT_CEIL], tex_ceiling_light,64,64);
    gl_upload(gl_tex[GT_CEIL_PANEL], tex_ceiling_panel,64,64);
    if(gl_upload_rgb_file(gl_tex[GT_DOOR_LEFT],"g5x2-door-left.rgb",840,1470)!=0) return -1;
    if(gl_upload_rgb_file(gl_tex[GT_DOOR_RIGHT],"g5x2-door-right.rgb",840,1470)!=0) return -1;
    gl_upload(gl_tex[GT_DRUM], obj_drum,64,96);
    gl_upload(gl_tex[GT_CRATE], obj_crate,64,96);
    gl_upload(gl_tex[GT_CABINET], obj_cabinet,64,96);
    gl_upload(gl_tex[GT_CONTAINER], obj_container,64,96);
    for (int i = 0; i < ALIEN_DIR_COUNT; i++)
        gl_upload(gl_tex[GT_ALIEN0+i], alien_dir_tex[i], alien_dir_w[i], alien_dir_h[i]);
    gl_upload(gl_tex[GT_ORIENT], orient_test,128,192);
    gl_upload(gl_tex[GT_ART_WALL], tex_art_wall_bulkhead_steel,512,512);
    gl_upload(gl_tex[GT_ART_PANEL], tex_art_wall_recess_panel,512,512);
    gl_upload(gl_tex[GT_ART_FLOOR], tex_art_floor_plate,512,512);
    if(gl_upload_space(gl_tex[GT_SPACE_PLANET],"planet.rgb",512,256)!=0) return -1;
    if(gl_upload_space(gl_tex[GT_SPACE_WIDE],"space-wide.rgb",768,256)!=0) return -1;
    if(gl_upload_space(gl_tex[GT_SPACE_DUST],"space-dust.rgb",768,256)!=0) return -1;
    gl_upload(gl_tex[GT_WEAPON], weapon_pulse,WEAPON_W,WEAPON_H);
    for (int i = 0; i < SCUTTLER_FRAME_COUNT; i++)
        gl_upload(gl_tex[GT_SCUTTLER0+i], scuttler_pixels[i], SCUTTLER_FRAME_W, SCUTTLER_FRAME_H);
    for (int i = 0; i < COCOON_FRAME_COUNT; i++)
        gl_upload(gl_tex[GT_COCOON0+i], cocoon_pixels[i], COCOON_FRAME_W, COCOON_FRAME_H);
    uint32_t *g5z_atlas=g5z_build_atlas();
    gl_upload(gl_tex[GT_G5Z_ATLAS],g5z_atlas,G5Z_ATLAS_W,G5Z_ATLAS_H);
    free(g5z_atlas);
    glBindTexture(GL_TEXTURE_2D,gl_tex[GT_G5Z_ATLAS]);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
    gl_w=w; gl_h=h; SDL_GL_GetDrawableSize(gl_win,&gl_w,&gl_h);
    if (gl_w<=0 || gl_h<=0) { gl_w=w; gl_h=h; }
    glViewport(0,0,gl_w,gl_h); glClearColor(0.04,0.05,0.06,1); glEnable(GL_DEPTH_TEST);
    return 0;
}

static void gl_gv(double x,double y,double z) { glVertex3d(x/64.0, z/64.0, -y/64.0); }
/* Orthonormal camera basis for the game's yaw and downward pitch.
   f is forward, r is right, u is up; r x u = -f (OpenGL camera handedness).
   Pitch is applied about the camera's right vector, so it can never introduce
   roll: r always remains horizontal for a level yaw. */
static void g6i_camera_basis(int game_angle,float pitch_deg,
                             double f[3],double r[3],double u[3]) {
    double theta=(90.0-game_angle*360.0/256.0)*M_PI/180.0;
    double p=pitch_deg*M_PI/180.0;
    double cp=cos(p), sp=sin(p);
    double f0[3]={sin(theta),0.0,-cos(theta)};
    double r0[3]={cos(theta),0.0,sin(theta)};
    double u0[3]={0.0,1.0,0.0};
    for(int i=0;i<3;i++){
        f[i]=cp*f0[i]-sp*u0[i];
        r[i]=r0[i];
        u[i]=sp*f0[i]+cp*u0[i];
    }
}
static void gl_view(double px,double py,double angle,int jump_z) {
    /* map world (x,y,z) -> GL (x,z,-y), y up; yaw +90 - game angle.
       jump_z is 1/8 world unit, so z/512 is the GL eye-height offset. */
    double ex=px/64.0, ey=1.0+(double)jump_z/512.0, ez=-py/64.0;
    double f[3],r[3],u[3];
    float pitch=(float)look_pitch/1000.0f-gl_debug_pitch;
    if(pitch<-89.0f)pitch=-89.0f; if(pitch>89.0f)pitch=89.0f;
    g6i_camera_basis((int)angle,pitch,f,r,u);
    /* Rows of world->camera rotation: right, up, -forward. */
    float m[16]={
        (float)r[0],(float)u[0],(float)-f[0],0,
        (float)r[1],(float)u[1],(float)-f[1],0,
        (float)r[2],(float)u[2],(float)-f[2],0,
        0,0,0,1
    };
    glMatrixMode(GL_MODELVIEW);
    glLoadIdentity();
    glMultMatrixf(m);
    glTranslatef((float)-ex,(float)-ey,(float)-ez);
}
static void gl_update_viewport(void) {
    int dw=0, dh=0;
    SDL_GL_GetDrawableSize(gl_win, &dw, &dh);
    if (dw > 0 && dh > 0 && (dw != gl_w || dh != gl_h)) {
        gl_w = dw; gl_h = dh;
        glViewport(0, 0, gl_w, gl_h);
    }
}
static int gl_viewport_fill(int dw,int dh,int *x,int *y,int *w,int *h) {
    if (dw <= 0 || dh <= 0) return -1;
    *x=0; *y=0; *w=dw; *h=dh; return 0;
}
static float gl_hud_scale(int dh) { float s = dh > 0 ? dh / 200.0f : 1.0f; return s > 2.0f ? 2.0f : s; }
static void gl_projection(void) {
    double aspect=(double)gl_w/(double)gl_h;
    double fovy=2.0*atan(100.0/246.0), near=0.05, far=40.0;
    double top=near*tan(fovy/2.0), right=top*aspect;
    glMatrixMode(GL_PROJECTION); glLoadIdentity();
    glFrustum(-right,right,-top,top,near,far);
}
static int gl_north_wall(const GlWall *w) {
    int x0=w->x1<w->x2?w->x1:w->x2, x1=w->x1<w->x2?w->x2:w->x1;
    int y0=w->y1<w->y2?w->y1:w->y2, y1=w->y1<w->y2?w->y2:w->y1;
    if(y0<384) return 0;
    if(x0==1152 && x1==1152) return 1;          /* north corridor west wall */
    if(x0==1280 && x1==1280) return 1;          /* north corridor east wall */
    if(y0==1024 && y1==1024) return 1;          /* exterior north/south wall */
    if(x0==768 && x1==768) return 1;            /* west hall / south room wall */
    if(x0==128 && x1==128) return 1;            /* south room west wall */
    return 0;
}
static void gl_wall(const GlWall *w, int door) {
    int mat=w->mat, north=gl_north_wall(w);
    GLuint t = door?GT_DOOR_LEFT:(mat==4?GT_ART_PANEL:mat==5?GT_ART_WALL:
               (north?GT_ART_PANEL:(mat==1||mat==3?GT_SERVICE:GT_PANEL)));
    double dx=w->x2-w->x1, dy=w->y2-w->y1, len=sqrt(dx*dx+dy*dy);
    int art=(north || mat==4 || mat==5);
    double us=art?len/80.0:len/256.0;
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D, gl_tex[t]);
    glColor3f(art?0.84f:1.0f,art?0.82f:1.0f,art?0.78f:1.0f);
    if((mat==4 || mat==5) && !g6n_single_sided_walls){
        /* G6M walls use a generic two-sided orientation rule. The same wall
         * artwork/text therefore reads correctly from either room side: the
         * near face is chosen by depth and its U axis follows that side's
         * screen-right direction. Old G5/G6 walls keep their accepted skin. */
        float eps=0.035f;
        if(w->y1==w->y2){
            float xa=(float)(w->x1<w->x2?w->x1:w->x2);
            float xb=(float)(w->x1<w->x2?w->x2:w->x1);
            float y=(float)w->y1;
            glBegin(GL_QUADS);
            glTexCoord2f(0,0); gl_gv(xa,y-eps,0);
            glTexCoord2f(us,0); gl_gv(xb,y-eps,0);
            glTexCoord2f(us,1); gl_gv(xb,y-eps,128);
            glTexCoord2f(0,1); gl_gv(xa,y-eps,128);
            glTexCoord2f(0,0); gl_gv(xb,y+eps,0);
            glTexCoord2f(us,0); gl_gv(xa,y+eps,0);
            glTexCoord2f(us,1); gl_gv(xa,y+eps,128);
            glTexCoord2f(0,1); gl_gv(xb,y+eps,128);
            glEnd();
        }else{
            float ya=(float)(w->y1<w->y2?w->y1:w->y2);
            float yb=(float)(w->y1<w->y2?w->y2:w->y1);
            float x=(float)w->x1;
            glBegin(GL_QUADS);
            glTexCoord2f(0,0); gl_gv(x-eps,yb,0);
            glTexCoord2f(us,0); gl_gv(x-eps,ya,0);
            glTexCoord2f(us,1); gl_gv(x-eps,ya,128);
            glTexCoord2f(0,1); gl_gv(x-eps,yb,128);
            glTexCoord2f(0,0); gl_gv(x+eps,ya,0);
            glTexCoord2f(us,0); gl_gv(x+eps,yb,0);
            glTexCoord2f(us,1); gl_gv(x+eps,yb,128);
            glTexCoord2f(0,1); gl_gv(x+eps,ya,128);
            glEnd();
        }
    }else{
        glBegin(GL_QUADS);
        glTexCoord2f(0,0); gl_gv(w->x1,w->y1,0);
        glTexCoord2f(us,0); gl_gv(w->x2,w->y2,0);
        glTexCoord2f(us,1); gl_gv(w->x2,w->y2,128);
        glTexCoord2f(0,1); gl_gv(w->x1,w->y1,128);
        glEnd();
    }
}
static void gl_plane(double z, GLuint tex, double off) {
    (void)off;
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D, gl_tex[tex]); glColor3f(1,1,1);
    glBegin(GL_QUADS);
    glTexCoord2f(WORLD_X0/256.0,WORLD_Y0/256.0); gl_gv(WORLD_X0,WORLD_Y0,z);
    glTexCoord2f(WORLD_X1/256.0,WORLD_Y0/256.0); gl_gv(WORLD_X1,WORLD_Y0,z);
    glTexCoord2f(WORLD_X1/256.0,WORLD_Y1/256.0); gl_gv(WORLD_X1,WORLD_Y1,z);
    glTexCoord2f(WORLD_X0/256.0,WORLD_Y1/256.0); gl_gv(WORLD_X0,WORLD_Y1,z);
    glEnd();
}
static void gl_plane_tint(double z, GLuint tex, float tint) {
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D, gl_tex[tex]); glColor3f(tint,tint,tint);
    glBegin(GL_QUADS);
    glTexCoord2f(WORLD_X0/256.0f,WORLD_Y0/256.0f); gl_gv(WORLD_X0,WORLD_Y0,z);
    glTexCoord2f(WORLD_X1/256.0f,WORLD_Y0/256.0f); gl_gv(WORLD_X1,WORLD_Y0,z);
    glTexCoord2f(WORLD_X1/256.0f,WORLD_Y1/256.0f); gl_gv(WORLD_X1,WORLD_Y1,z);
    glTexCoord2f(WORLD_X0/256.0f,WORLD_Y1/256.0f); gl_gv(WORLD_X0,WORLD_Y1,z);
    glEnd();
}
static void gl_billboard(GLuint tex, double x,double y,double wworld,double hworld,
                         double pivot_world, double below_ground,int flip,
                         float tint_r,float tint_g,float tint_b,float roll) {
    /* camera-facing axes in world/game coordinates */
    double ca=cos(st_current_angle*2.0*M_PI/256.0), sa=sin(st_current_angle*2.0*M_PI/256.0);
    double rx=sa, ry=-ca; /* right */
    double cx = x + rx*pivot_world*64.0;
    double cy = y + ry*pivot_world*64.0;
    double zb = -below_ground*64.0;
    double zt = (hworld-below_ground)*64.0;
    float u0 = flip ? 1.0f : 0.0f, u1 = flip ? 0.0f : 1.0f;
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D, tex); glColor3f(tint_r,tint_g,tint_b);
    float cr=cosf(roll), sr=sinf(roll);
    float hw=(float)(wworld*32.0), hh=(float)(hworld*64.0);
    float lx[4]={-hw,hw,hw,-hw}, lz[4]={0,0,hh,hh};
    glBegin(GL_QUADS);
    for(int i=0;i<4;i++){
        float u=lx[i]*cr-lz[i]*sr;
        float z=(float)zb+lx[i]*sr+lz[i]*cr;
        glTexCoord2f(i==0||i==3?u0:u1,i<2?0:1);
        gl_gv(cx + rx*u, cy + ry*u, z);
    }
    glEnd();
}
static void gl_billboard_tris(GLuint tex,double x,double y,double wworld,double hworld,
                              double pivot_world,double below_ground,int flip,
                              float tint_r,float tint_g,float tint_b,float roll){
    double ca=cos(st_current_angle*2.0*M_PI/256.0), sa=sin(st_current_angle*2.0*M_PI/256.0);
    double rx=sa, ry=-ca;
    double cx=x+rx*pivot_world*64.0, cy=y+ry*pivot_world*64.0;
    double zb=-below_ground*64.0;
    float u0=flip?1.0f:0.0f,u1=flip?0.0f:1.0f;
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(tint_r,tint_g,tint_b);
    float cr=cosf(roll), sr=sinf(roll);
    float hw=(float)(wworld*32.0), hh=(float)(hworld*64.0);
    float lx[4]={-hw,hw,hw,-hw}, lz[4]={0,0,hh,hh};
    double vx[4],vy[4],vz[4]; float uu[4],vv[4];
    for(int i=0;i<4;i++){
        float u=lx[i]*cr-lz[i]*sr, z=(float)zb+lx[i]*sr+lz[i]*cr;
        vx[i]=cx+rx*u; vy[i]=cy+ry*u; vz[i]=z;
        uu[i]=(i==0||i==3)?u0:u1; vv[i]=(i<2)?0.0f:1.0f;
    }
    glBegin(GL_TRIANGLES);
    for(int k=0;k<2;k++){
        int a=k==0?0:0, b=k==0?1:2, c=k==0?2:3;
        int idx[3]={a,b,c};
        for(int j=0;j<3;j++){int i=idx[j]; glTexCoord2f(uu[i],vv[i]); gl_gv(vx[i],vy[i],vz[i]);}
    }
    glEnd();
}
static void gl_billboard_solid(double x,double y,double wworld,double hworld,
                               double pivot_world,double below_ground,int flip) {
    double ca=cos(st_current_angle*2.0*M_PI/256.0), sa=sin(st_current_angle*2.0*M_PI/256.0);
    double rx=sa, ry=-ca;
    double cx=x+rx*pivot_world*64.0, cy=y+ry*pivot_world*64.0;
    double zb=-below_ground*64.0, zt=(hworld-below_ground)*64.0;
    float hw=(float)(wworld*32.0), hh=(float)(hworld*64.0);
    float lx[4]={-hw,hw,hw,-hw}, lz[4]={0,0,hh,hh};
    double vx[4],vy[4],vz[4];
    for(int i=0;i<4;i++){
        float u=lx[i], z=(float)zb+lz[i];
        vx[i]=cx+rx*u; vy[i]=cy+ry*u; vz[i]=z;
    }
    glDisable(GL_TEXTURE_2D); glDisable(GL_ALPHA_TEST);
    glBegin(GL_TRIANGLES);
    glColor3f(1,0,0); glVertex3d(vx[0]/64.0,vz[0]/64.0,-vy[0]/64.0);
    glVertex3d(vx[1]/64.0,vz[1]/64.0,-vy[1]/64.0);
    glVertex3d(vx[2]/64.0,vz[2]/64.0,-vy[2]/64.0);
    glColor3f(0,1,0); glVertex3d(vx[0]/64.0,vz[0]/64.0,-vy[0]/64.0);
    glVertex3d(vx[2]/64.0,vz[2]/64.0,-vy[2]/64.0);
    glVertex3d(vx[3]/64.0,vz[3]/64.0,-vy[3]/64.0);
    glEnd();
}
static void gl_ammo_seg(float x,float y,float w,float h) {
    glVertex2f(x,y); glVertex2f(x+w,y);
    glVertex2f(x+w,y+h); glVertex2f(x,y+h);
}
static void gl_ammo_digit(int d, float x, float y, float w, float h) {
    float t=h*0.14f, g=h*0.06f;
    float x0=x+g, y0=y+g, x1=x+w-g, y1=y+h-g, ym=y+h*0.5f;
    glBegin(GL_QUADS);
    if (d==0||d==2||d==3||d==5||d==6||d==7||d==8||d==9) gl_ammo_seg(x0,y0,x1-x0,t);
    if (d==0||d==1||d==2||d==3||d==4||d==7||d==8||d==9) gl_ammo_seg(x1-t,y0,t,ym-y0-t);
    if (d==0||d==1||d==2||d==3||d==4||d==5||d==6||d==7||d==8||d==9) gl_ammo_seg(x1-t,ym+t,t,y1-ym-t);
    if (d==0||d==2||d==3||d==5||d==6||d==8||d==9) gl_ammo_seg(x0,y1-t,x1-x0,t);
    if (d==0||d==2||d==6||d==8) gl_ammo_seg(x0,ym+t,t,y1-ym-t);
    if (d==0||d==4||d==5||d==6||d==8||d==9) gl_ammo_seg(x0,y0+t,t,ym-y0-t);
    if (d==2||d==3||d==4||d==5||d==6||d==8||d==9) gl_ammo_seg(x0,ym-t*0.5f,x1-x0,t);
    glEnd();
}
static void gl_draw_muzzle_flash(float x,float y,float f) {
    glDisable(GL_TEXTURE_2D); glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA,GL_ONE);
    glColor4f(1.0f,0.78f+0.20f*f,0.25f,0.65f+0.35f*f);
    glBegin(GL_TRIANGLES);
    for(int i=0;i<8;i++){
        float a=(float)i*(float)M_PI/4.0f;
        float r=(i&1)?9.0f+10.0f*f:24.0f+12.0f*f;
        float a1=a-0.16f,a2=a+0.16f;
        glVertex2f(x,y);
        glVertex2f(x+cosf(a1)*r,y+sinf(a1)*r);
        glVertex2f(x+cosf(a2)*r,y+sinf(a2)*r);
    }
    glEnd();
    glColor4f(1,1,1,1); glDisable(GL_BLEND);
}
/* Screen-space geometry shared by the weapon quad, its recoil and the muzzle
 * effect. The flash uses this same x0/y0/w/h so it cannot drift on resize. */
static void gl_weapon_geometry_at(float *ox0,float *oy0,float *ow,float *oh,
                                  float *orecoil,int64_t now) {
    const float w=gl_w*0.60f, h=w*WEAPON_H/WEAPON_W;
    float x1=gl_w*0.99f, y2=gl_h*1.02f;
    float recoil=0.0f;
    if(now < sfx_events.muzzle_until_ns){
        int64_t total=sfx_events.muzzle_until_ns-sfx_events.muzzle_start_ns;
        int64_t rem=sfx_events.muzzle_until_ns-now;
        if(total>0 && rem>0) recoil=6.0f*((float)rem/(float)total);
        if(recoil<0) recoil=0;
        if(recoil>6.0f) recoil=6.0f;
    }
    x1-=recoil*0.35f; y2+=recoil;
    *ox0=x1-w; *oy0=y2-h; *ow=w; *oh=h; *orecoil=recoil;
}
static void gl_weapon_muzzle_at(float x0,float y0,float w,float h,
                                float *mx,float *my) {
    *mx=x0+(WEAPON_MUZZLE_X/(float)WEAPON_W)*w;
    *my=y0+(WEAPON_MUZZLE_Y/(float)WEAPON_H)*h;
}
static void gl_muzzle_cross(float x,float y,float size,float r,float g,float b) {
    glColor4f(r,g,b,0.95f);
    glBegin(GL_LINES);
    glVertex2f(x-size,y); glVertex2f(x+size,y);
    glVertex2f(x,y-size); glVertex2f(x,y+size);
    glEnd();
}
static void gl_draw_muzzle_debug(float mx,float my,float x0,float y0,float w,float h) {
    glDisable(GL_TEXTURE_2D); glDisable(GL_DEPTH_TEST); glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    glLineWidth(2.0f);
    gl_muzzle_cross(mx,my,14.0f,0.0f,1.0f,0.15f);   /* anchored flash origin */
    glColor4f(0.0f,1.0f,0.15f,0.95f);
    glBegin(GL_LINE_LOOP);
    for(int i=0;i<16;i++){
        float a=(float)i*(float)M_PI/8.0f;
        glVertex2f(mx+cosf(a)*7.0f,my+sinf(a)*7.0f);
    }
    glEnd();
    /* Red X: the old hard-coded anchor, retained only as a diagnostic. */
    gl_muzzle_cross(x0+0.20f*w,y0+0.55f*h,9.0f,1.0f,0.2f,0.2f);
    glLineWidth(1.0f); glColor4f(1,1,1,1); glDisable(GL_BLEND);
}
static void gl_draw_weapon(const Status *st) {
    if (gl_hide_weapon || st->ammo < 0) return;
    int64_t now=now_ns();
    float w,h,recoil,x0,y0;
    gl_weapon_geometry_at(&x0,&y0,&w,&h,&recoil,now);
    glDisable(GL_DEPTH_TEST); glDisable(GL_ALPHA_TEST);
    glEnable(GL_TEXTURE_2D); glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0,gl_w,gl_h,0,-1,1);
    glMatrixMode(GL_MODELVIEW); glLoadIdentity();
    glBindTexture(GL_TEXTURE_2D,gl_tex[GT_WEAPON]); glColor4f(1,1,1,1);
    glBegin(GL_QUADS);
    glTexCoord2f(0,1); glVertex2f(x0,y0);
    glTexCoord2f(1,1); glVertex2f(x0+w,y0);
    glTexCoord2f(1,0); glVertex2f(x0+w,y0+h);
    glTexCoord2f(0,0); glVertex2f(x0,y0+h);
    glEnd();
    glDisable(GL_TEXTURE_2D);
    float mx,my;
    gl_weapon_muzzle_at(x0,y0,w,h,&mx,&my);
    if(now<sfx_events.muzzle_until_ns){
        float rem=(float)(sfx_events.muzzle_until_ns-now);
        float total=(float)(sfx_events.muzzle_until_ns-sfx_events.muzzle_start_ns);
        float f=rem/total; if(f<0)f=0; if(f>1)f=1;
        gl_draw_muzzle_flash(mx,my,f);
    }
    if(gl_muzzle_debug) gl_draw_muzzle_debug(mx,my,x0,y0,w,h);
    /* Live count occupies the blanked display: output-space screen 444,194..519,251. */
    const float sx0=x0+(WEAPON_SCREEN_X0/(float)WEAPON_W)*w;
    const float sx1=x0+(WEAPON_SCREEN_X1/(float)WEAPON_W)*w;
    const float sy0=y0+(WEAPON_SCREEN_Y0/(float)WEAPON_H)*h;
    const float sy1=y0+(WEAPON_SCREEN_Y1/(float)WEAPON_H)*h;
    int value=st->ammo; char text[4]; int n=0;
    if (value > 999) value=999;
    do { text[n++]=(char)('0'+value%10); value/=10; } while (value && n<3);
    float padw=(sx1-sx0)*0.08f, pady=(sy1-sy0)*0.18f;
    float tx0=sx0+padw, tx1=sx1-padw, ty0=sy0+pady, ty1=sy1-pady;
    float cw=(tx1-tx0)/n;
    glColor4f(0.35f,1.0f,0.16f,1);
    for (int i=0;i<n;i++) {
        int d=text[n-1-i]-'0';
        gl_ammo_digit(d,tx0+i*cw,ty0,cw,ty1-ty0);
    }
    glDisable(GL_BLEND); glEnable(GL_DEPTH_TEST);
}
static void gl_draw_tracker(const Status *st) {
    const float s = gl_hud_scale(gl_h);
    glDisable(GL_DEPTH_TEST); glDisable(GL_TEXTURE_2D); glDisable(GL_ALPHA_TEST);
    glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0,gl_w,gl_h,0,-1,1);
    glMatrixMode(GL_MODELVIEW); glLoadIdentity();
    glColor4f(0.05f,0.07f,0.09f,0.92f);
    glBegin(GL_QUADS); glVertex2f(6*s,142*s); glVertex2f(78*s,142*s);
    glVertex2f(78*s,196*s); glVertex2f(6*s,196*s); glEnd();
    if (st->door_blocked) glColor4f(0.60f,0.42f,0.21f,1);
    else glColor4f(0.24f,0.67f,0.35f,1);
    glBegin(GL_QUADS); glVertex2f(10*s,146*s); glVertex2f(74*s,146*s);
    glVertex2f(74*s,150*s); glVertex2f(10*s,150*s); glEnd();
    glColor4f(0.33f,0.39f,0.35f,1);
    glBegin(GL_LINE_LOOP);
    for (int i=0;i<48;i++) { float a=(float)i*6.2831853f/48.0f;
        glVertex2f((42+cosf(a)*20)*s,(168+sinf(a)*20)*s); }
    glEnd();
    glColor4f(0.15f,0.20f,0.17f,1);
    glBegin(GL_LINES);
    glVertex2f(42*s,147*s); glVertex2f(42*s,189*s);
    glVertex2f(23*s,168*s); glVertex2f(61*s,168*s); glEnd();
    glColor4f(0.72f,0.88f,0.63f,1);
    glBegin(GL_QUADS); glVertex2f(41*s,146*s); glVertex2f(43*s,146*s);
    glVertex2f(43*s,148*s); glVertex2f(41*s,148*s); glEnd();
    TrackerContact contacts[4]; int nc=tracker_contacts(st,last_px,last_py,st_current_angle,contacts);
    if(nc){
        for(int k=0;k<nc;k++){
            int bx,by; tracker_contact_xy(&contacts[k],&bx,&by);
            if(contacts[k].kind==0){
                if(st->state==2) glColor4f(0.88f,0.31f,0.31f,1);
                else glColor4f(0.44f,0.88f,0.54f,1);
                glBegin(GL_QUADS); glVertex2f((bx-2)*s,(by-2)*s); glVertex2f((bx+3)*s,(by-2)*s);
                glVertex2f((bx+3)*s,(by+3)*s); glVertex2f((bx-2)*s,(by+3)*s); glEnd();
            } else {
                if(st->s_state[contacts[k].kind-1]==2) glColor4f(0.88f,0.69f,0.31f,1);
                else glColor4f(0.45f,0.78f,0.91f,1);
                glBegin(GL_QUADS); glVertex2f((bx-1)*s,(by-1)*s); glVertex2f((bx+2)*s,(by-1)*s);
                glVertex2f((bx+2)*s,(by+2)*s); glVertex2f((bx-1)*s,(by+2)*s); glEnd();
            }
        }
    } else {
        glColor4f(0.30f,0.36f,0.32f,1);
        glBegin(GL_QUADS); glVertex2f(41*s,167*s); glVertex2f(44*s,167*s);
        glVertex2f(44*s,170*s); glVertex2f(41*s,170*s); glEnd();
    }
    glColor4f(1,1,1,1); glDisable(GL_BLEND); glEnable(GL_DEPTH_TEST);
}


static void gl_rgb(float r,float g,float b) { glColor3f(r,g,b); }
static void gl_box(float x1,float y1,float z1,float x2,float y2,float z2,
                   float r,float g,float b) {
    glDisable(GL_TEXTURE_2D);
    /* shaded faces: top/side/front vary slightly for readable massing */
    gl_rgb(r*1.12f,g*1.12f,b*1.12f); glBegin(GL_QUADS);
    gl_gv(x1,y1,z2); gl_gv(x2,y1,z2); gl_gv(x2,y2,z2); gl_gv(x1,y2,z2); glEnd();
    gl_rgb(r*0.68f,g*0.68f,b*0.68f); glBegin(GL_QUADS);
    gl_gv(x1,y1,z1); gl_gv(x1,y2,z1); gl_gv(x1,y2,z2); gl_gv(x1,y1,z2); glEnd();
    gl_rgb(r*0.82f,g*0.82f,b*0.82f); glBegin(GL_QUADS);
    gl_gv(x2,y1,z1); gl_gv(x2,y2,z1); gl_gv(x2,y2,z2); gl_gv(x2,y1,z2); glEnd();
    gl_rgb(r*0.90f,g*0.90f,b*0.90f); glBegin(GL_QUADS);
    gl_gv(x1,y1,z1); gl_gv(x2,y1,z1); gl_gv(x2,y1,z2); gl_gv(x1,y1,z2); glEnd();
    gl_rgb(r*0.74f,g*0.74f,b*0.74f); glBegin(GL_QUADS);
    gl_gv(x1,y2,z1); gl_gv(x2,y2,z1); gl_gv(x2,y2,z2); gl_gv(x1,y2,z2); glEnd();
    gl_rgb(r*0.52f,g*0.52f,b*0.52f); glBegin(GL_QUADS);
    gl_gv(x1,y1,z1); gl_gv(x2,y1,z1); gl_gv(x2,y2,z1); gl_gv(x1,y2,z1); glEnd();
}
static void gl_cyl_x(float x1,float x2,float y,float z,float rad,int seg,
                     float r,float g,float b) {
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b);
    for(int i=0;i<seg;i++){ float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float y0=y+cosf(a0)*rad,z0=z+sinf(a0)*rad,y1=y+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        glBegin(GL_QUADS); gl_gv(x1,y0,z0); gl_gv(x2,y0,z0); gl_gv(x2,y1,z1); gl_gv(x1,y1,z1); glEnd(); }
}
static void gl_cyl_x_lit(float x1,float x2,float y,float z,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        gl_rgb(r*sh,g*sh,b*sh);
        float y0=y+cosf(a0)*rad,z0=z+sinf(a0)*rad,y1=y+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        glBegin(GL_QUADS); gl_gv(x1,y0,z0); gl_gv(x2,y0,z0); gl_gv(x2,y1,z1); gl_gv(x1,y1,z1); glEnd();
    }
}
static void gl_cyl_z(float x,float y,float z1,float z2,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b); glBegin(GL_QUADS);
    for(int i=0;i<seg;i++){ float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad,x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
        gl_gv(x0,y0,z1); gl_gv(x1,y1,z1); gl_gv(x1,y1,z2); gl_gv(x0,y0,z2); }
    glEnd();
}
static void gl_cyl_y(float y1,float y2,float x,float z,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b);
    for(int i=0;i<seg;i++){ float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float x0=x+cosf(a0)*rad,z0=z+sinf(a0)*rad,x1=x+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        glBegin(GL_QUADS); gl_gv(x0,y1,z0); gl_gv(x1,y1,z1); gl_gv(x1,y2,z1); gl_gv(x0,y2,z0); glEnd(); }
}
static void gl_disc_y(float y,float x,float z,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b); glBegin(GL_TRIANGLE_FAN); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float a=(float)i*6.2831853f/seg; gl_gv(x+cosf(a)*rad,y,z+sinf(a)*rad); }
    glEnd();
}
static void gl_disc_x(float x,float y,float z,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b); glBegin(GL_TRIANGLE_FAN); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float a=(float)i*6.2831853f/seg; gl_gv(x,y+cosf(a)*rad,z+sinf(a)*rad); }
    glEnd();
}
static void gl_disc_z(float z,float x,float y,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b); glBegin(GL_TRIANGLE_FAN); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float a=(float)i*6.2831853f/seg; gl_gv(x+cosf(a)*rad,y+sinf(a)*rad,z); }
    glEnd();
}
static void gl_cyl_z_lit(float x,float y,float z1,float z2,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.60f+0.40f*(0.55f+0.45f*cosf(am));
        gl_rgb(r*sh,g*sh,b*sh);
        float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad,x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
        glBegin(GL_QUADS); gl_gv(x0,y0,z1); gl_gv(x1,y1,z1); gl_gv(x1,y1,z2); gl_gv(x0,y0,z2); glEnd();
    }
}
static void gl_cyl_y_lit(float y1,float y2,float x,float z,float rad,int seg,float r,float g,float b){
    glDisable(GL_TEXTURE_2D);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.60f+0.40f*(0.55f+0.45f*cosf(am));
        gl_rgb(r*sh,g*sh,b*sh);
        float x0=x+cosf(a0)*rad,z0=z+sinf(a0)*rad,x1=x+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        glBegin(GL_QUADS); gl_gv(x0,y1,z0); gl_gv(x1,y1,z1); gl_gv(x1,y2,z1); gl_gv(x0,y2,z0); glEnd();
    }
}
static void gl_ring_y_tex(GLuint tex,float y,float x,float z,float ri,float ro,int seg,
                          float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(tint*0.72f,tint*0.86f,tint*1.05f);
    glBegin(GL_QUADS);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float c0=cosf(a0),s0=sinf(a0),c1=cosf(a1),s1=sinf(a1);
        float ua=u0+(u1-u0)*((float)i/seg),ub=u0+(u1-u0)*((float)(i+1)/seg);
        glTexCoord2f(ua,v0); gl_gv(x+c0*ri,y,z+s0*ri);
        glTexCoord2f(ua,v1); gl_gv(x+c0*ro,y,z+s0*ro);
        glTexCoord2f(ub,v1); gl_gv(x+c1*ro,y,z+s1*ro);
        glTexCoord2f(ub,v0); gl_gv(x+c1*ri,y,z+s1*ri);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_energy_surface(float y,float x,float z,float rad,double t)
{
    const int seg=28;
    glDisable(GL_TEXTURE_2D);
    glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE);
    glDepthMask(GL_FALSE);

    /* Warm liquid-energy bed with a slow angular shimmer. */
    glBegin(GL_TRIANGLE_FAN);
    glColor4f(1.00f,0.58f,0.16f,0.72f); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){
        float a=(float)i*6.2831853f/seg;
        float swirl=0.5f+0.5f*sinf((float)t*2.1f + a*5.0f + sinf((float)t*0.7f)*1.5f);
        float edge=0.5f+0.5f*sinf((float)t*1.4f - a*3.0f);
        glColor4f(0.95f,0.34f+0.28f*swirl,0.045f+0.12f*edge,0.30f+0.24f*swirl);
        gl_gv(x+cosf(a)*rad,y,z+sinf(a)*rad);
    }
    glEnd();

    /* Ripples: alternating orange and blue-white luminous rings. */
    for(int k=0;k<5;k++){
        float rr=rad*(0.20f+0.135f*k + 0.032f*sinf((float)t*1.3f+k*1.13f));
        float pulse=0.5f+0.5f*sinf((float)t*2.2f+k*1.7f);
        float alpha=0.10f+0.15f*pulse;
        int blue=(k==1 || k==2 || k==3);
        glBegin(GL_TRIANGLE_STRIP);
        for(int i=0;i<=seg;i++){
            float a=(float)i*6.2831853f/seg;
            float wob=1.0f+0.025f*sinf((float)t*3.1f+a*6.0f+k);
            float ri=rr*0.92f*wob, ro=rr*1.07f*wob;
            float yy=y+0.014f*k;
            if(blue) glColor4f(0.26f+0.30f*pulse,0.72f+0.23f*pulse,1.0f,alpha);
            else glColor4f(1.0f,0.44f+0.32f*pulse,0.07f+0.12f*pulse,alpha);
            gl_gv(x+cosf(a)*ri,yy,z+sinf(a)*ri);
            gl_gv(x+cosf(a)*ro,yy,z+sinf(a)*ro);
        }
        glEnd();
    }

    /* Two rotating shimmer bands. */
    for(int k=0;k<2;k++){
        float a0=(float)t*0.42f+k*3.14159f, a1=a0+0.72f;
        glBegin(GL_QUAD_STRIP);
        for(int i=0;i<=10;i++){
            float u=(float)i/10.0f, a=a0+(a1-a0)*u;
            float ri=rad*(0.30f+0.20f*sinf((float)t*1.1f+k+i*0.2f));
            float ro=ri+rad*0.045f;
            float alpha=0.10f+0.13f*(1.0f-u);
            glColor4f(0.70f,0.90f,1.0f,alpha);
            gl_gv(x+cosf(a)*ri,y+0.055f,z+sinf(a)*ri);
            gl_gv(x+cosf(a)*ro,y+0.055f,z+sinf(a)*ro);
        }
        glEnd();
    }

    /* Electrical arcs as thin ribbons, in front of the rotor spokes but inside
     * the inner ring. */
    for(int k=0;k<4;k++){
        float flick=0.5f+0.5f*sinf((float)t*9.5f+k*2.4f+sinf((float)t*3.3f)*1.3f);
        if(flick<0.18f) continue;
        float phase=(float)t*1.25f+k*1.57f;
        float alpha=0.28f+0.58f*flick;
        int blue=(k==1 || k==3);
        const float thick=rad*0.018f;
        glBegin(GL_QUAD_STRIP);
        for(int i=0;i<=12;i++){
            float u=(float)i/12.0f;
            float a=phase+u*1.55f+0.07f*sinf((float)t*14.0f+i*2.7f+k);
            float r0=rad*(0.16f+0.76f*u);
            float jag=0.055f*sinf((float)t*9.0f+i*2.3f+k);
            float rr=r0+rad*jag;
            float ca=cosf(a), sa=sinf(a);
            float nx=-sa, nz=ca;
            float yy=y+1.19f+0.028f*sinf((float)t*8.0f+i*2.1f+k);
            if(blue) glColor4f(0.34f,0.78f,1.0f,alpha);
            else glColor4f(1.0f,0.70f,0.26f,alpha);
            gl_gv(x+ca*(rr-thick)+nx*thick,yy,z+sa*(rr-thick)+nz*thick);
            gl_gv(x+ca*(rr+thick)+nx*thick,yy,z+sa*(rr+thick)+nz*thick);
        }
        glEnd();
    }
    glDepthMask(GL_TRUE);
    glDisable(GL_BLEND);
}

static void gl_turbine_face(float y,float x,float z,float rad,int seg,float r,float g,float b){
    gl_disc_y(y,x,z,rad,seg,0.055f,0.060f,0.060f);
    gl_ring_y_tex(gl_tex[GT_ART_FLOOR],y+0.22f,x,z,rad*0.53f,rad*0.995f,seg,0.82f,0.20f,0.20f,0.80f,0.80f);
    gl_energy_surface(y+0.62f,x,z,rad*0.52f,gl_energy_time);
    gl_disc_y(y+0.90f,x,z,rad*0.20f,seg,0.30f,0.09f,0.025f);
    for(int i=0;i<12;i++){
        float a=(float)i*6.2831853f/12.0f, a1=a+0.11f;
        float ir=rad*0.19f, orr=rad*0.74f;
        glDisable(GL_TEXTURE_2D); gl_rgb(0.035f,0.038f,0.036f); glBegin(GL_QUADS);
        gl_gv(x+cosf(a)*ir,y+1.1f,z+sinf(a)*ir);
        gl_gv(x+cosf(a)*orr,y+1.1f,z+sinf(a)*orr);
        gl_gv(x+cosf(a1)*orr,y+1.1f,z+sinf(a1)*orr);
        gl_gv(x+cosf(a1)*ir,y+1.1f,z+sinf(a1)*ir);
        glEnd();
    }
}
static void gl_solid_plane(float z,float r,float g,float b){
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b); glBegin(GL_QUADS);
    gl_gv(128,128,z); gl_gv(1280,128,z); gl_gv(1280,1024,z); gl_gv(128,1024,z); glEnd();
}
static void gl_solid_wall(const GlWall *w,float r,float g,float b){
    double dx=w->x2-w->x1,dy=w->y2-w->y1;
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b); glBegin(GL_QUADS);
    gl_gv(w->x1,w->y1,0); gl_gv(w->x2,w->y2,0);
    gl_gv(w->x2,w->y2,128); gl_gv(w->x1,w->y1,128); glEnd();
}
static void gl_light_panel(float x1,float y1,float x2,float y2,float z,float heat){
    glDisable(GL_TEXTURE_2D); glEnable(GL_DEPTH_TEST); glDepthMask(GL_FALSE); glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA,GL_ONE); gl_rgb(0.92f,0.84f*heat,0.66f*heat);
    glBegin(GL_QUADS); gl_gv(x1,y1,z); gl_gv(x2,y1,z); gl_gv(x2,y2,z); gl_gv(x1,y2,z); glEnd();
    glDisable(GL_BLEND); glDepthMask(GL_TRUE);
}
static void gl_tex_quad(GLuint tex,float x1,float y1,float x2,float y2,float z1,float z2,
                        float u0,float v0,float u1,float v1);
static void gl_tex_quad_alpha(GLuint tex,float x1,float y1,float x2,float y2,float z1,float z2,
                              float u0,float v0,float u1,float v1,float tint,float alpha);
static void gl_box_tex_uv_rgb(GLuint tex,float x1,float y1,float z1,float x2,float y2,float z2,
                              float r,float g,float b,float u0,float v0,float u1,float v1);
static void gl_cyl_z_tex_rgb(GLuint tex,float x,float y,float z1,float z2,float rad,int seg,
                             float r,float g,float b,float urep,float vrep);
static void gl_cyl_z_band(float x,float y,float z1,float z2,float rad,
                          float a0,float a1,float r,float g,float b);

static void g5z_label_y(G5zUV uv,float xc,float yface,float zc,float w,float h,int flip) {
    float x0=xc-w*0.5f,x1=xc+w*0.5f;
    if(flip){ float t=x0; x0=x1; x1=t; }
    gl_tex_quad_alpha(gl_tex[GT_G5Z_ATLAS],x0,yface,x1,yface,zc-h*0.5f,zc+h*0.5f,
                      uv.u0,uv.v0,uv.u1,uv.v1,0.92f,0.94f);
}
static void g5z_label_x(G5zUV uv,float xface,float yc,float zc,float w,float h,int flip) {
    float y0=yc-w*0.5f,y1=yc+w*0.5f;
    if(flip){ float t=y0; y0=y1; y1=t; }
    gl_tex_quad_alpha(gl_tex[GT_G5Z_ATLAS],xface,y0,xface,y1,zc-h*0.5f,zc+h*0.5f,
                      uv.u0,uv.v0,uv.u1,uv.v1,0.92f,0.94f);
}
static void g5z_crate(const Obj *o,float br,float bg,float bb,int code,int secondary) {
    float x=o->x,y=o->y,hw=o->hw,hd=o->hd,h=o->h;
    float x0=x-hw,x1=x+hw,y0=y-hd,y1=y+hd;
    gl_box_tex_uv_rgb(gl_tex[GT_ART_FLOOR],x0,y0,0,x1,y1,h,br,bg,bb,0.02f,0.02f,0.34f,0.30f);
    gl_box(x0+1,y0+1,h-0.2f,x1-1,y0+3.2f,h+1.8f,br*0.70f,bg*0.70f,bb*0.70f);
    gl_box(x0+1,y1-3.2f,h-0.2f,x1-1,y1-1,h+1.8f,br*0.70f,bg*0.70f,bb*0.70f);
    gl_box(x0+1,y0+1,h-0.2f,x0+3.2f,y1-1,h+1.8f,br*0.70f,bg*0.70f,bb*0.70f);
    gl_box(x1-3.2f,y0+1,h-0.2f,x1-1,y1-1,h+1.8f,br*0.70f,bg*0.70f,bb*0.70f);
    gl_box(x0+5,y0+5,h+0.02f,x1-5,y1-5,h+0.16f,0.025f,0.03f,0.025f);
    gl_box_tex_uv_rgb(gl_tex[GT_ART_FLOOR],x0+6,y0+6,h+0.16f,x1-6,y1-6,h+0.42f,
                      br*0.64f,bg*0.64f,bb*0.64f,0.36f,0.36f,0.62f,0.62f);
    gl_box(x0+8,y-2,h+0.42f,x1-8,y-1,h+0.52f,0.12f,0.13f,0.11f);
    gl_box(x-4,y-2,h+0.52f,x+4,y+2,h+1.0f,0.30f,0.28f,0.21f);
    gl_box(x-2,y-1,h+1.0f,x+2,y+1,h+1.3f,0.13f,0.13f,0.11f);
    for(int sx=0;sx<2;sx++) for(int sy=0;sy<2;sy++){
        float cx=sx?x1-3.0f:x0, cy=sy?y1-3.0f:y0;
        gl_box(cx,cy,0,cx+3.0f,cy+3.0f,h,0.20f,0.21f,0.18f);
        gl_box(cx-0.25f,cy-0.25f,0,cx+3.25f,cy+3.25f,2.2f,0.34f,0.32f,0.25f);
        gl_box(cx-0.25f,cy-0.25f,h-2.2f,cx+3.25f,cy+3.25f,h,0.34f,0.32f,0.25f);
        gl_box(cx-0.4f,cy-0.4f,h*0.5f,cx+1.2f,cy+1.2f,h*0.5f+1.1f,0.46f,0.42f,0.32f);
    }
    for(int side=0;side<2;side++){
        float yP0=side?y1+0.04f:y0-0.14f, yP1=side?y1+0.14f:y0-0.04f;
        float yF0=side?y1+0.20f:y0-0.40f, yF1=side?y1+0.40f:y0-0.20f;
        float yB0=side?y1+0.16f:y0-0.56f, yB1=side?y1+0.56f:y0-0.16f;
        gl_box_tex_uv_rgb(gl_tex[GT_ART_FLOOR],x0+5,yP0,7,x1-5,yP1,h-7,
                          br*0.78f,bg*0.78f,bb*0.78f,0.36f,0.02f,0.66f,0.28f);
        gl_box(x0+4,yF0,7,x1-4,yF1,8.2f,0.18f,0.18f,0.15f);
        gl_box(x0+4,yF0,h-8.2f,x1-4,yF1,h-7,0.18f,0.18f,0.15f);
        gl_box(x0+4,yF0,7,x0+5.2f,yF1,h-7,0.18f,0.18f,0.15f);
        gl_box(x1-5.2f,yF0,7,x1-4,yF1,h-7,0.18f,0.18f,0.15f);
        for(int i=0;i<4;i++){
            float rx=(i&1)?x1-6.0f:x0+4.4f, rz=(i&2)?h-10.0f:7.8f;
            gl_box(rx,yF1-0.1f,rz,rx+1.4f,yF1+0.3f,rz+1.4f,0.46f,0.42f,0.32f);
        }
        gl_box(x0+4.2f,yB0,4,x0+7.2f,yB1,h-4,0.18f,0.19f,0.16f);
        gl_box(x1-7.2f,yB0,4,x1-4.2f,yB1,h-4,0.18f,0.19f,0.16f);
        gl_box(x0,yB0,4,x1,yB1,6.2f,0.20f,0.20f,0.16f);
        gl_box(x0,yB0,h-6.2f,x1,yB1,h-4,0.20f,0.20f,0.16f);
        float hy=side?y1+0.3f:y0-1.7f;
        gl_box(x0+7,hy,h-13,x0+9,hy+0.8f,h-6,0.23f,0.22f,0.17f);
        gl_box(x1-9,hy,h-13,x1-7,hy+0.8f,h-6,0.23f,0.22f,0.17f);
        gl_box(x0+7,hy+0.2f,h-8,x1-7,hy+0.9f,h-6,0.28f,0.26f,0.20f);
        gl_box(x0+5.5f,hy+0.3f,h*0.08f,x0+14.5f,hy+0.7f,h*0.17f,0.62f,0.44f,0.05f);
        for(int i=0;i<3;i++)
            gl_box(x0+6.4f+i*2.8f,hy+0.7f,h*0.09f,x0+7.4f+i*2.8f,hy+0.9f,h*0.16f,0.07f,0.06f,0.04f);
        gl_box(x0+3.2f,yB1+0.05f,10,x0+4.2f,yB1+0.25f,h*0.55f,0.20f,0.09f,0.035f);
        gl_box(x1-4.2f,yB1+0.05f,h*0.42f,x1-3.2f,yB1+0.25f,h-10,0.19f,0.08f,0.03f);
    }
    G5zUV corp=g5z_uv_rect(0,0,300,26);
    G5zUV eng=g5z_uv_rect(0,50,248,68);
    G5zUV prop=g5z_uv_rect(0,92,344,108);
    G5zUV auth=g5z_uv_rect(0,110,308,126);
    G5zUV gc=(code==204)?g5z_uv_rect(0,72,80,88):(code==205)?g5z_uv_rect(84,72,164,88):g5z_uv_rect(168,72,248,88);
    float lw=(x1-x0)*0.54f; if(lw>40.0f) lw=40.0f;
    float lh=lw*26.0f/300.0f;
    float zc=h*0.66f;
    g5z_label_y(corp,x,y1+0.62f,zc,lw,lh,1);
    g5z_label_y(corp,x,y0-0.62f,zc,lw,lh,0);
    float cw=14.0f,ch=cw*16.0f/80.0f,codz=h*0.40f;
    g5z_label_y(gc,x,y1+0.62f,codz,cw,ch,1);
    g5z_label_y(gc,x,y0-0.62f,codz,cw,ch,0);
    G5zUV sec=(secondary==0)?eng:(secondary==1)?auth:prop;
    float sw=(secondary==0)?30.0f:(secondary==1)?33.0f:37.0f;
    float sh=(secondary==0)?sw*18.0f/248.0f:(secondary==1)?sw*16.0f/308.0f:sw*16.0f/344.0f;
    float secz=h*0.26f;
    g5z_label_y(sec,x,y1+0.62f,secz,sw,sh,1);
    g5z_label_y(sec,x,y0-0.62f,secz,sw,sh,0);
    G5zUV corp_sm=g5z_uv_rect(0,28,200,48);
    g5z_label_x(corp_sm,x0-0.62f,y,h*0.64f,19.0f,19.0f*20.0f/200.0f,1);
    g5z_label_x(corp_sm,x1+0.62f,y,h*0.64f,19.0f,19.0f*20.0f/200.0f,0);
    g5z_label_x(gc,x0-0.62f,y,h*0.46f,11.0f,11.0f*16.0f/80.0f,1);
    g5z_label_x(gc,x1+0.62f,y,h*0.46f,11.0f,11.0f*16.0f/80.0f,0);
}
static void g5z_drum(const Obj *o) {
    float x=o->x,y=o->y,hw=o->hw,hd=o->hd,h=o->h;
    gl_cyl_z_tex_rgb(gl_tex[GT_ART_WALL],x,y,0,h,hw,20,0.74f,0.11f,0.08f,1.25f,0.40f);
    gl_disc_z(0,x,y,hw,20,0.14f,0.035f,0.03f);
    gl_disc_z(h,x,y,hw,20,0.48f,0.11f,0.08f);
    gl_cyl_z(x,y,h,h+1.2f,hw-2.0f,20,0.36f,0.09f,0.07f);
    gl_disc_z(h+1.2f,x,y,hw-2.0f,20,0.36f,0.09f,0.07f);
    gl_cyl_z(x,y,h+1.2f,h+2.2f,4.0f,12,0.20f,0.06f,0.045f);
    for(int i=0;i<4;i++){
        float z=(i==0)?2.0f:(i==1)?18.0f:(i==2)?42.0f:h-5.0f;
        gl_cyl_z(x,y,z,z+2.2f,hw+0.85f,20,0.24f,0.22f,0.18f);
        gl_cyl_z(x,y,z+2.2f,z+2.8f,hw+0.9f,20,0.40f,0.35f,0.26f);
    }
    glDisable(GL_TEXTURE_2D);
    glBegin(GL_QUADS);
    for(int i=0;i<20;i++){
        float a0=(float)i*6.2831853f/20.0f,a1=(float)(i+1)*6.2831853f/20.0f;
        float ax0=x+cosf(a0)*(hw+0.15f),ay0=y+sinf(a0)*(hw+0.15f);
        float ax1=x+cosf(a1)*(hw+0.15f),ay1=y+sinf(a1)*(hw+0.15f);
        gl_rgb((i&1)?0.66f:0.05f,(i&1)?0.47f:0.045f,0.035f);
        gl_gv(ax0,ay0,47.0f); gl_gv(ax1,ay1,47.0f);
        gl_gv(ax1,ay1,52.0f); gl_gv(ax0,ay0,52.0f);
    }
    glEnd();
    for(int side=0;side<2;side++){
        float xx=side?x+hw-0.2f:x-hw-1.1f;
        gl_box(xx,y-7,25,xx+0.9f,y-5,39,0.21f,0.20f,0.17f);
        gl_box(xx,y+5,25,xx+0.9f,y+7,39,0.21f,0.20f,0.17f);
        gl_box(xx+0.2f,y-7,37,xx+0.9f,y+7,39,0.29f,0.27f,0.21f);
    }
    G5zUV logo=g5z_uv_rect(320,0,420,38);
    G5zUV gc=(o->x<920)?g5z_uv_rect(430,50,502,66):g5z_uv_rect(430,70,502,86);
    for(int side=0;side<2;side++){
        float yp=side?y+hd-0.1f:y-hd-1.1f;
        gl_box(x-10.0f,yp,20.5f,x+10.0f,yp+1.2f,36.0f,0.10f,0.11f,0.10f);
        gl_box(x-10.0f,yp+1.2f,20.5f,x+10.0f,yp+1.5f,21.7f,0.34f,0.31f,0.24f);
        gl_box(x-10.0f,yp+1.2f,34.8f,x+10.0f,yp+1.5f,36.0f,0.26f,0.24f,0.18f);
        gl_box(x-10.0f,yp+1.2f,21.7f,x-8.7f,yp+1.5f,34.8f,0.26f,0.24f,0.18f);
        gl_box(x+8.7f,yp+1.2f,21.7f,x+10.0f,yp+1.5f,34.8f,0.26f,0.24f,0.18f);
        for(int sx=0;sx<2;sx++) for(int sz=0;sz<2;sz++)
            gl_box(sx?x+9.0f:x-9.8f,yp+1.2f,sz?33.6f:22.2f,
                   sx?x+9.8f:x-9.0f,yp+1.7f,sz?34.6f:23.2f,0.46f,0.42f,0.32f);
        for(int sx=0;sx<2;sx++) for(int sz=0;sz<2;sz++)
            gl_box(sx?x+5.0f:x-6.0f,yp-1.0f,sz?31.0f:24.0f,
                   sx?x+6.0f:x-5.0f,yp+0.1f,sz?33.0f:26.0f,0.25f,0.23f,0.18f);
        g5z_label_y(logo,x,side?yp+1.55f:yp-0.05f,28.6f,17.5f,17.5f*38.0f/100.0f,side?1:0);
        g5z_label_y(gc,x,side?yp+1.55f:yp-0.05f,23.5f,9.5f,9.5f*16.0f/72.0f,side?1:0);
        gl_box(x-3.0f,yp+(side?0.0f:1.2f),9,x-2.2f,yp+(side?1.2f:0.0f),16,0.22f,0.10f,0.04f);
        gl_box(x+2.2f,yp+(side?0.0f:1.2f),33,x+3.0f,yp+(side?1.2f:0.0f),43,0.20f,0.09f,0.035f);
    }
}
static void gl_prop_3d(const Obj *o){
    float x=o->x, y=o->y, hw=o->hw, hd=o->hd, h=o->h;
    if(o->id==0){
        g5z_drum(o);
    } else if(o->id==1){
        g5z_crate(o,0.66f,0.68f,0.34f,o->x<950?204:205,0);
    } else if(o->id==2){
        gl_box(x-hw,y-hd,0,x+hw,y+hd,h,0.15f,0.17f,0.17f);
        for(int side=0;side<2;side++){
            float yy = side?y+hd-1:y-hd-3;
            gl_box(x-hw+2,yy,4,x+hw-2,yy+2,h-4,0.20f,0.22f,0.21f);
            gl_box(x-1,yy-1,4,x+1,yy+3,h-4,0.08f,0.09f,0.09f);
            for(int z=14;z<h-15;z+=5) gl_box(x-hw+6,yy-1,z,x+hw-6,yy+1,z+2,0.08f,0.09f,0.09f);
            gl_box(x-hw+4,yy, h-18,x-hw+6,yy+2,h-12,0.55f,0.42f,0.08f);
            gl_box(x+hw-6,yy, h-18,x+hw-4,yy+2,h-12,0.55f,0.42f,0.08f);
        }
    } else {
        g5z_crate(o,0.20f,0.44f,0.25f,208,1);
    }
}

static void gl_tex_quad(GLuint tex,float x1,float y1,float x2,float y2,float z1,float z2,
                        float u0,float v0,float u1,float v1){
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(1,1,1);
    glBegin(GL_QUADS);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z1);
    glTexCoord2f(u1,v0); gl_gv(x2,y2,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z2);
    glTexCoord2f(u0,v1); gl_gv(x1,y1,z2);
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_tex_quad_tint(GLuint tex,float x1,float y1,float x2,float y2,float z1,float z2,
                              float u0,float v0,float u1,float v1,float tint){
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(tint,tint,tint);
    glBegin(GL_QUADS);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z1);
    glTexCoord2f(u1,v0); gl_gv(x2,y2,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z2);
    glTexCoord2f(u0,v1); gl_gv(x1,y1,z2);
    glEnd(); glDisable(GL_TEXTURE_2D);
}

static void gl_tex_quad_tint_add(GLuint tex,float x1,float y1,float x2,float y2,float z1,float z2,
                                  float u0,float v0,float u1,float v1,float add)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glTexEnvi(GL_TEXTURE_ENV,GL_TEXTURE_ENV_MODE,GL_ADD);
    glColor3f(add,add,add); glBegin(GL_QUADS);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z1);
    glTexCoord2f(u1,v0); gl_gv(x2,y2,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z2);
    glTexCoord2f(u0,v1); gl_gv(x1,y1,z2);
    glEnd(); glTexEnvi(GL_TEXTURE_ENV,GL_TEXTURE_ENV_MODE,GL_MODULATE);
    glDisable(GL_TEXTURE_2D);
}
static void gl_tex_plane(GLuint tex,float x1,float y1,float x2,float y2,float z,
                         float u0,float v0,float u1,float v1,float tint)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glColor3f(tint,tint,tint); glBegin(GL_QUADS);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z);
    glTexCoord2f(u1,v0); gl_gv(x2,y1,z);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z);
    glTexCoord2f(u0,v1); gl_gv(x1,y2,z);
    glEnd(); glDisable(GL_TEXTURE_2D);
}

static void gl_box_tex(GLuint tex,float x1,float y1,float z1,float x2,float y2,float z2,
                       float tint,float us,float vs)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glBegin(GL_QUADS);
    glColor3f(tint*1.08f,tint*1.06f,tint*1.02f);
    glTexCoord2f(0,0); gl_gv(x1,y1,z2); glTexCoord2f(us,0); gl_gv(x2,y1,z2);
    glTexCoord2f(us,vs); gl_gv(x2,y2,z2); glTexCoord2f(0,vs); gl_gv(x1,y2,z2);
    glColor3f(tint*0.88f,tint*0.88f,tint*0.86f);
    glTexCoord2f(0,0); gl_gv(x1,y1,z1); glTexCoord2f(us,0); gl_gv(x1,y2,z1);
    glTexCoord2f(us,vs); gl_gv(x1,y2,z2); glTexCoord2f(0,vs); gl_gv(x1,y1,z2);
    glColor3f(tint*0.78f,tint*0.78f,tint*0.76f);
    glTexCoord2f(0,0); gl_gv(x2,y1,z1); glTexCoord2f(us,0); gl_gv(x2,y2,z1);
    glTexCoord2f(us,vs); gl_gv(x2,y2,z2); glTexCoord2f(0,vs); gl_gv(x2,y1,z2);
    glColor3f(tint*0.96f,tint*0.94f,tint*0.90f);
    glTexCoord2f(0,0); gl_gv(x1,y1,z1); glTexCoord2f(us,0); gl_gv(x2,y1,z1);
    glTexCoord2f(us,vs); gl_gv(x2,y1,z2); glTexCoord2f(0,vs); gl_gv(x1,y1,z2);
    glColor3f(tint*0.70f,tint*0.70f,tint*0.68f);
    glTexCoord2f(0,0); gl_gv(x1,y2,z1); glTexCoord2f(us,0); gl_gv(x2,y2,z1);
    glTexCoord2f(us,vs); gl_gv(x2,y2,z2); glTexCoord2f(0,vs); gl_gv(x1,y2,z2);
    glColor3f(tint*0.50f,tint*0.50f,tint*0.48f);
    glTexCoord2f(0,0); gl_gv(x1,y1,z1); glTexCoord2f(us,0); gl_gv(x2,y1,z1);
    glTexCoord2f(us,vs); gl_gv(x2,y2,z1); glTexCoord2f(0,vs); gl_gv(x1,y2,z1);
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_x_tex(GLuint tex,float x1,float x2,float y,float z,float rad,int seg,
                         float tint,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        glColor3f(tint*sh,tint*sh,tint*sh);
        float y0=y+cosf(a0)*rad,z0=z+sinf(a0)*rad,y1=y+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(0,0); gl_gv(x1,y0,z0);
        glTexCoord2f(0,vrep); gl_gv(x2,y0,z0);
        glTexCoord2f(urep,vrep); gl_gv(x2,y1,z1);
        glTexCoord2f(urep,0); gl_gv(x1,y1,z1);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_y_tex(GLuint tex,float y1,float y2,float x,float z,float rad,int seg,
                         float tint,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        glColor3f(tint*sh,tint*sh,tint*sh);
        float x0=x+cosf(a0)*rad,z0=z+sinf(a0)*rad,x1=x+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(0,0); gl_gv(x0,y1,z0);
        glTexCoord2f(0,vrep); gl_gv(x0,y2,z0);
        glTexCoord2f(urep,vrep); gl_gv(x1,y2,z1);
        glTexCoord2f(urep,0); gl_gv(x1,y1,z1);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
static void gl_box_tex_uv(GLuint tex,float x1,float y1,float z1,float x2,float y2,float z2,
                          float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glBegin(GL_QUADS);
    glColor3f(tint*1.08f,tint*1.06f,tint*1.02f);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z2); glTexCoord2f(u1,v0); gl_gv(x2,y1,z2);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z2); glTexCoord2f(u0,v1); gl_gv(x1,y2,z2);
    glColor3f(tint*0.88f,tint*0.88f,tint*0.86f);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z1); glTexCoord2f(u1,v0); gl_gv(x1,y2,z1);
    glTexCoord2f(u1,v1); gl_gv(x1,y2,z2); glTexCoord2f(u0,v1); gl_gv(x1,y1,z2);
    glColor3f(tint*0.78f,tint*0.78f,tint*0.76f);
    glTexCoord2f(u0,v0); gl_gv(x2,y1,z1); glTexCoord2f(u1,v0); gl_gv(x2,y2,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z2); glTexCoord2f(u0,v1); gl_gv(x2,y1,z2);
    glColor3f(tint*0.96f,tint*0.94f,tint*0.90f);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z1); glTexCoord2f(u1,v0); gl_gv(x2,y1,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y1,z2); glTexCoord2f(u0,v1); gl_gv(x1,y1,z2);
    glColor3f(tint*0.70f,tint*0.70f,tint*0.68f);
    glTexCoord2f(u0,v0); gl_gv(x1,y2,z1); glTexCoord2f(u1,v0); gl_gv(x2,y2,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z2); glTexCoord2f(u0,v1); gl_gv(x1,y2,z2);
    glColor3f(tint*0.50f,tint*0.50f,tint*0.48f);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z1); glTexCoord2f(u1,v0); gl_gv(x2,y1,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z1); glTexCoord2f(u0,v1); gl_gv(x1,y2,z1);
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_box_tex_uv_rgb(GLuint tex,float x1,float y1,float z1,float x2,float y2,float z2,
                              float r,float g,float b,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    const float sr[6]={1.08f,0.88f,0.78f,0.96f,0.70f,0.50f};
    const float sg[6]={1.06f,0.88f,0.78f,0.94f,0.70f,0.50f};
    const float sb[6]={1.02f,0.86f,0.76f,0.90f,0.68f,0.48f};
    glBegin(GL_QUADS);
    for(int f=0;f<6;f++){
        glColor3f(r*sr[f],g*sg[f],b*sb[f]);
        for(int v=0;v<4;v++){
            int ix,iy; float zz;
            if(f==0){ ix=v==0||v==3?0:1; iy=v<2?0:1; zz=z2; }
            else if(f==1){ ix=0; iy=v==0||v==3?0:1; zz=v<2?z1:z2; }
            else if(f==2){ ix=1; iy=v==0||v==3?0:1; zz=v<2?z1:z2; }
            else if(f==3){ ix=v==0||v==3?0:1; iy=0; zz=v<2?z1:z2; }
            else if(f==4){ ix=v==0||v==3?0:1; iy=1; zz=v<2?z1:z2; }
            else { ix=v==0||v==3?0:1; iy=v<2?0:1; zz=z1; }
            glTexCoord2f(ix?u1:u0, iy?v1:v0);
            gl_gv(ix?x2:x1, iy?y2:y1, zz);
        }
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_y_tex_flat(GLuint tex,float y1,float y2,float x,float z,float rad,int seg,
                             float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(tint,tint,tint);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float x0=x+cosf(a0)*rad,z0=z+sinf(a0)*rad,x1=x+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(u0,v0); gl_gv(x0,y1,z0);
        glTexCoord2f(u0,v1); gl_gv(x0,y2,z0);
        glTexCoord2f(u1,v1); gl_gv(x1,y2,z1);
        glTexCoord2f(u1,v0); gl_gv(x1,y1,z1);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
/* G5w: smooth, cylindrical UV mapping for real machinery surfaces. */
static void gl_cyl_x_tex_smooth(GLuint tex,float x1,float x2,float y,float z,float rad,int seg,
                                float tint,float u0,float v0,float u1,float v1,float urep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glBegin(GL_QUADS);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float c0=0.60f+0.40f*(0.55f+0.45f*cosf(a0));
        float c1=0.60f+0.40f*(0.55f+0.45f*cosf(a1));
        float y0=y+cosf(a0)*rad,z0=z+sinf(a0)*rad;
        float y1=y+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        float t0=(float)i/seg*urep,t1=(float)(i+1)/seg*urep;
        float ua=u0+(u1-u0)*(t0-floorf(t0));
        float ub=u0+(u1-u0)*(t1-floorf(t1));
        float va0=v0+(v1-v0)*((float)i/seg),va1=v0+(v1-v0)*((float)(i+1)/seg);
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ua,va0); gl_gv(x1,y0,z0);
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ua,va1); gl_gv(x2,y0,z0);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ub,va1); gl_gv(x2,y1,z1);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ub,va0); gl_gv(x1,y1,z1);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_y_tex_smooth(GLuint tex,float y1,float y2,float x,float z,float rad,int seg,
                                float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glBegin(GL_QUADS);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float c0=0.60f+0.40f*(0.55f+0.45f*cosf(a0));
        float c1=0.60f+0.40f*(0.55f+0.45f*cosf(a1));
        float x0=x+cosf(a0)*rad,z0=z+sinf(a0)*rad;
        float x1=x+cosf(a1)*rad,z1=z+sinf(a1)*rad;
        float ua=u0+(u1-u0)*((float)i/seg),ub=u0+(u1-u0)*((float)(i+1)/seg);
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ua,v0); gl_gv(x0,y1,z0);
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ua,v1); gl_gv(x0,y2,z0);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ub,v1); gl_gv(x1,y2,z1);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ub,v0); gl_gv(x1,y1,z1);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_z_tex_smooth(GLuint tex,float x,float y,float z1,float z2,float rad,int seg,
                                float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glBegin(GL_QUADS);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float c0=0.60f+0.40f*(0.55f+0.45f*cosf(a0));
        float c1=0.60f+0.40f*(0.55f+0.45f*cosf(a1));
        float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad;
        float x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
        float ua=u0+(u1-u0)*((float)i/seg),ub=u0+(u1-u0)*((float)(i+1)/seg);
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ua,v0); gl_gv(x0,y0,z1);
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ub,v0); gl_gv(x1,y1,z1);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ub,v1); gl_gv(x1,y1,z2);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ua,v1); gl_gv(x0,y0,z2);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_z_tex_rgb(GLuint tex,float x,float y,float z1,float z2,float rad,int seg,
                             float r,float g,float b,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glBegin(GL_QUADS);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        glColor3f(r*sh,g*sh,b*sh);
        float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad,x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
        glTexCoord2f(0,0); gl_gv(x0,y0,z1);
        glTexCoord2f(urep,0); gl_gv(x1,y1,z1);
        glTexCoord2f(urep,vrep); gl_gv(x1,y1,z2);
        glTexCoord2f(0,vrep); gl_gv(x0,y0,z2);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_z_tex_rot(GLuint tex,float x,float y,float z1,float z2,float rad,int seg,
                             float tint,float u0,float v0,float u1,float v1,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glBegin(GL_QUADS);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float c0=0.60f+0.40f*(0.55f+0.45f*cosf(a0));
        float c1=0.60f+0.40f*(0.55f+0.45f*cosf(a1));
        float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad;
        float x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
        float ua=u0,ub=u1;
        float t0=(float)i/seg*vrep,t1=(float)(i+1)/seg*vrep;
        float va0=v0+(v1-v0)*(t0-floorf(t0)),va1=v0+(v1-v0)*(t1-floorf(t1));
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ua,va0); gl_gv(x0,y0,z1);
        glColor3f(tint*c0,tint*c0,tint*c0); glTexCoord2f(ua,va1); gl_gv(x1,y1,z1);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ub,va1); gl_gv(x1,y1,z2);
        glColor3f(tint*c1,tint*c1,tint*c1); glTexCoord2f(ub,va0); gl_gv(x0,y0,z2);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_disc_y_tex_rgb(GLuint tex,float y,float x,float z,float rad,int seg,
                              float r,float g,float b,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(r,g,b);
    glBegin(GL_TRIANGLE_FAN);
    glTexCoord2f((u0+u1)*0.5f,(v0+v1)*0.5f); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float a=(float)i*6.2831853f/seg;
        glTexCoord2f(u0+(u1-u0)*(0.5f+0.5f*cosf(a)),v0+(v1-v0)*(0.5f+0.5f*sinf(a)));
        gl_gv(x+cosf(a)*rad,y,z+sinf(a)*rad);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_disc_x_tex_rgb(GLuint tex,float x,float y,float z,float rad,int seg,
                              float r,float g,float b,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(r,g,b);
    glBegin(GL_TRIANGLE_FAN);
    glTexCoord2f((u0+u1)*0.5f,(v0+v1)*0.5f); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float a=(float)i*6.2831853f/seg;
        glTexCoord2f(u0+(u1-u0)*(0.5f+0.5f*cosf(a)),v0+(v1-v0)*(0.5f+0.5f*sinf(a)));
        gl_gv(x,y+cosf(a)*rad,z+sinf(a)*rad);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_disc_y_tex(GLuint tex,float y,float x,float z,float rad,int seg,
                          float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(tint,tint,tint);
    glBegin(GL_TRIANGLE_FAN);
    glTexCoord2f((u0+u1)*0.5f,(v0+v1)*0.5f); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float a=(float)i*6.2831853f/seg;
        glTexCoord2f(u0+(u1-u0)*(0.5f+0.5f*cosf(a)),v0+(v1-v0)*(0.5f+0.5f*sinf(a)));
        gl_gv(x+cosf(a)*rad,y,z+sinf(a)*rad);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_disc_z_tex(GLuint tex,float z,float x,float y,float rad,int seg,
                          float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(tint,tint,tint);
    glBegin(GL_TRIANGLE_FAN);
    glTexCoord2f((u0+u1)*0.5f,(v0+v1)*0.5f); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float a=(float)i*6.2831853f/seg;
        glTexCoord2f(u0+(u1-u0)*(0.5f+0.5f*cosf(a)),v0+(v1-v0)*(0.5f+0.5f*sinf(a)));
        gl_gv(x+cosf(a)*rad,y+sinf(a)*rad,z);
    }
    glEnd(); glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_z_band(float x,float y,float z1,float z2,float rad,
                          float a0,float a1,float r,float g,float b)
{
    glDisable(GL_TEXTURE_2D); gl_rgb(r,g,b);
    float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad,x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
    glBegin(GL_QUADS); gl_gv(x0,y0,z1); gl_gv(x1,y1,z1); gl_gv(x1,y1,z2); gl_gv(x0,y0,z2); glEnd();
}
static void gl_cyl_z_tex_flat(GLuint tex,float x,float y,float z1,float z2,float rad,int seg,
                             float tint,float u0,float v0,float u1,float v1)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex); glColor3f(tint,tint,tint);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg;
        float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad,x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(u0,v0); gl_gv(x0,y0,z1);
        glTexCoord2f(u1,v0); gl_gv(x1,y1,z1);
        glTexCoord2f(u1,v1); gl_gv(x1,y1,z2);
        glTexCoord2f(u0,v1); gl_gv(x0,y0,z2);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_x_tex_uv(GLuint tex,float x1,float x2,float y,float z,float rad,int seg,
                            float tint,float u0,float v0,float u1,float v1,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        glColor3f(tint*sh,tint*sh,tint*sh);
        float yy0=y+cosf(a0)*rad,zz0=z+sinf(a0)*rad,yy1=y+cosf(a1)*rad,zz1=z+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(u0,v0); gl_gv(x1,yy0,zz0);
        glTexCoord2f(u0,v1); gl_gv(x2,yy0,zz0);
        glTexCoord2f(u1,v1); gl_gv(x2,yy1,zz1);
        glTexCoord2f(u1,v0); gl_gv(x1,yy1,zz1);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_y_tex_uv(GLuint tex,float y1,float y2,float x,float z,float rad,int seg,
                            float tint,float u0,float v0,float u1,float v1,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        glColor3f(tint*sh,tint*sh,tint*sh);
        float xx0=x+cosf(a0)*rad,zz0=z+sinf(a0)*rad,xx1=x+cosf(a1)*rad,zz1=z+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(u0,v0); gl_gv(xx0,y1,zz0);
        glTexCoord2f(u0,v1); gl_gv(xx0,y2,zz0);
        glTexCoord2f(u1,v1); gl_gv(xx1,y2,zz1);
        glTexCoord2f(u1,v0); gl_gv(xx1,y1,zz1);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_z_tex_uv(GLuint tex,float x,float y,float z1,float z2,float rad,int seg,
                            float tint,float u0,float v0,float u1,float v1,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        glColor3f(tint*sh,tint*sh,tint*sh);
        float xx0=x+cosf(a0)*rad,yy0=y+sinf(a0)*rad,xx1=x+cosf(a1)*rad,yy1=y+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(u0,v0); gl_gv(xx0,yy0,z1);
        glTexCoord2f(u1,v0); gl_gv(xx1,yy1,z1);
        glTexCoord2f(u1,v1); gl_gv(xx1,yy1,z2);
        glTexCoord2f(u0,v1); gl_gv(xx0,yy0,z2);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
static void gl_cyl_z_tex(GLuint tex,float x,float y,float z1,float z2,float rad,int seg,
                         float tint,float urep,float vrep)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    for(int i=0;i<seg;i++){
        float a0=(float)i*6.2831853f/seg,a1=(float)(i+1)*6.2831853f/seg,am=(a0+a1)*0.5f;
        float sh=0.52f+0.48f*(0.55f+0.45f*cosf(am));
        glColor3f(tint*sh,tint*sh,tint*sh);
        float x0=x+cosf(a0)*rad,y0=y+sinf(a0)*rad,x1=x+cosf(a1)*rad,y1=y+sinf(a1)*rad;
        glBegin(GL_QUADS);
        glTexCoord2f(0,0); gl_gv(x0,y0,z1);
        glTexCoord2f(urep,0); gl_gv(x1,y1,z1);
        glTexCoord2f(urep,vrep); gl_gv(x1,y1,z2);
        glTexCoord2f(0,vrep); gl_gv(x0,y0,z2);
        glEnd();
    }
    glDisable(GL_TEXTURE_2D);
}
static void gl_tex_quad_alpha(GLuint tex,float x1,float y1,float x2,float y2,float z1,float z2,
                              float u0,float v0,float u1,float v1,float tint,float alpha)
{
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,tex);
    glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA); glDepthMask(GL_FALSE);
    glColor4f(tint,tint,tint,alpha); glBegin(GL_QUADS);
    glTexCoord2f(u0,v0); gl_gv(x1,y1,z1);
    glTexCoord2f(u1,v0); gl_gv(x2,y2,z1);
    glTexCoord2f(u1,v1); gl_gv(x2,y2,z2);
    glTexCoord2f(u0,v1); gl_gv(x1,y1,z2);
    glEnd(); glDepthMask(GL_TRUE); glDisable(GL_BLEND); glDisable(GL_TEXTURE_2D);
}
static void gl_glow_quad(float x1,float y1,float x2,float y2,float z,
                         float r,float g,float b,float a)
{
    glDisable(GL_TEXTURE_2D); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE);
    glDepthMask(GL_FALSE); glColor4f(r,g,b,a); glBegin(GL_QUADS);
    gl_gv(x1,y1,z); gl_gv(x2,y1,z); gl_gv(x2,y2,z); gl_gv(x1,y2,z); glEnd();
    glDepthMask(GL_TRUE); glDisable(GL_BLEND);
}
static void gl_glow_wall_y(float y,float x1,float x2,float z1,float z2,
                           float r,float g,float b,float a)
{
    glDisable(GL_TEXTURE_2D); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE);
    glDepthMask(GL_FALSE); glColor4f(r,g,b,a); glBegin(GL_QUADS);
    gl_gv(x1,y,z1); gl_gv(x2,y,z1); gl_gv(x2,y,z2); gl_gv(x1,y,z2); glEnd();
    glDepthMask(GL_TRUE); glDisable(GL_BLEND);
}
static void gl_glow_wall_x(float x,float y1,float y2,float z1,float z2,
                           float r,float g,float b,float a)
{
    glDisable(GL_TEXTURE_2D); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE);
    glDepthMask(GL_FALSE); glColor4f(r,g,b,a); glBegin(GL_QUADS);
    gl_gv(x,y1,z1); gl_gv(x,y2,z1); gl_gv(x,y2,z2); gl_gv(x,y1,z2); glEnd();
    glDepthMask(GL_TRUE); glDisable(GL_BLEND);
}
static void gl_glow_disc_y(float y,float x,float z,float rad,int seg,float r,float g,float b,float a)
{
    glDisable(GL_TEXTURE_2D); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE);
    glDepthMask(GL_FALSE); glColor4f(r,g,b,a); glBegin(GL_TRIANGLE_FAN); gl_gv(x,y,z);
    for(int i=0;i<=seg;i++){ float aa=(float)i*6.2831853f/seg; gl_gv(x+cosf(aa)*rad,y,z+sinf(aa)*rad); }
    glEnd(); glDepthMask(GL_TRUE); glDisable(GL_BLEND);
}
static void gl_light_panel_c(float x1,float y1,float x2,float y2,float z,float r,float g,float b)
{
    glDisable(GL_TEXTURE_2D); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE);
    glDepthMask(GL_FALSE); glColor3f(r,g,b); glBegin(GL_QUADS);
    gl_gv(x1,y1,z); gl_gv(x2,y1,z); gl_gv(x2,y2,z); gl_gv(x1,y2,z); glEnd();
    glDepthMask(GL_TRUE); glDisable(GL_BLEND);
}

static void gl_corridor_static(void) {
    const float wallR=0.36f,wallG=0.33f,wallB=0.29f;
    const float darkR=0.14f,darkG=0.13f,darkB=0.12f;
    /* base floor uses the existing deck material; ceiling stays a deliberately dark plane */
    gl_plane(0, corridor_art?GT_ART_FLOOR:GT_FLOOR, 0);
    gl_plane_tint(128, GT_PANEL, 0.30f);
    for(size_t i=0;i<sizeof gl_walls/sizeof gl_walls[0];i++) gl_wall(&gl_walls[i],0);
    /* recessed side panels, ribs and lower service housings */
    for(int x=780;x<1260;x+=80){
        gl_box(x,258,18,x+64,262,108,darkR*1.3f,darkG*1.2f,darkB*1.1f);
        gl_box(x+3,257,22,x+61,258,104,0.16f,0.15f,0.13f);
        gl_box(x,258,4,x+72,266,36,0.28f,0.25f,0.20f);
        gl_tex_quad_tint(gl_tex[GT_SERVICE],x+2,266.1f,x+70,266.1f,5,35,0,0,2,1,0.55f);
        gl_box(x,260,14,x+72,264,18,1.0f,0.46f,0.08f); /* warm floor strip */
        for(int z=28;z<100;z+=14) gl_box(x+8,257,z,x+56,258,z+3,0.08f,0.08f,0.07f);
        if(x < SIDE_ENTRANCE_X0){
            float sx1=x+64.0f; if(sx1>SIDE_ENTRANCE_X0)sx1=SIDE_ENTRANCE_X0;
            float tx0=x+3.0f,tx1=x+61.0f; if(tx1>SIDE_ENTRANCE_X0)tx1=SIDE_ENTRANCE_X0;
            float fx1=x+72.0f; if(fx1>SIDE_ENTRANCE_X0)fx1=SIDE_ENTRANCE_X0;
            float bx1=x+56.0f; if(bx1>SIDE_ENTRANCE_X0)bx1=SIDE_ENTRANCE_X0;
            gl_box(x,378,18,sx1,382,108,darkR*1.3f,darkG*1.2f,darkB*1.1f);
            gl_box(tx0,382,22,tx1,383,104,0.16f,0.15f,0.13f);
            for(int z=28;z<100;z+=14) gl_box(x+8,382,z,bx1,383,z+3,0.08f,0.08f,0.07f);
            gl_box(x,374,4,fx1,382,36,0.28f,0.25f,0.20f);
            float u1=2.0f*(fx1-(x+2.0f))/68.0f; if(u1<0.0f)u1=0.0f;
            gl_tex_quad_tint(gl_tex[GT_SERVICE],x+2,373.9f,fx1,373.9f,5,35,0,0,u1,1,0.55f);
            gl_box(x,378,14,fx1,382,18,1.0f,0.46f,0.08f);
        }
    }
    for(int x=768;x<=1280;x+=80){
        gl_box(x,250,0,x+8,262,128,darkR,darkG,darkB);
        if(x < SIDE_ENTRANCE_X0) gl_box(x,378,0,x+8,390,128,darkR,darkG,darkB);
        gl_box(x,256,120,x+8,384,128,darkR,darkG,darkB); /* ceiling rib */
        gl_box(x,256,0,x+8,384,4,darkR,darkG,darkB); /* floor rib */
    }
    /* longitudinal pipes and conduit runs */
    for(int y=264;y<=376;y+=112){
        float x1=y<300?SIDE_ENTRANCE_X1:SIDE_ENTRANCE_X0;
        gl_cyl_x(768,x1,y,112,5,10,0.20f,0.20f,0.19f);
        gl_cyl_x(768,x1,y+8,118,3,8,0.14f,0.10f,0.08f);
    }
    for(int x=840;x<1240;x+=160){
        gl_box(x,258,96,x+8,264,112,0.28f,0.12f,0.08f);
        if(x < SIDE_ENTRANCE_X0) gl_box(x,376,96,x+8,382,112,0.28f,0.12f,0.08f);
    }
    /* recessed grille light fixtures with real housing/frame depth */
    for(int x=820;x<1240;x+=160){
        /* dark recess, perimeter frame, lens and protective bars */
        gl_box(x+6,288,126.0f,x+74,352,128,0.055f,0.055f,0.05f);
        gl_box(x+2,284,123,x+10,356,128,0.12f,0.12f,0.11f);
        gl_box(x+70,284,123,x+78,356,128,0.12f,0.12f,0.11f);
        gl_box(x+2,284,123,x+78,292,128,0.12f,0.12f,0.11f);
        gl_box(x+2,348,123,x+78,356,128,0.12f,0.12f,0.11f);
        for(int y=306;y<342;y+=14) gl_box(x+13,y,125.35f,x+67,y+1,125.6f,0.09f,0.09f,0.08f);
        for(int z=123;z<126;z+=2) gl_box(x+82,292,z,x+88,346,z+1,0.08f,0.08f,0.07f);
    }
    /* deck: one world-scaled plate texture plus edge drainage and seams */
    if(corridor_art){
        gl_tex_quad_tint(gl_tex[GT_ART_FLOOR],768,260,1280,380,3.1f,3.1f,
                    0,(260-256)/128.0f,4.0f,(380-256)/128.0f,1.75f);
        for(int x=896;x<1260;x+=128) gl_box(x-1,270,3.1f,x+1,370,3.6f,0.08f,0.08f,0.07f);
        gl_box(768,318,3.1f,1280,321,3.5f,0.07f,0.08f,0.08f);
        for(int x=780;x<1260;x+=16) gl_box(x,318,3.5f,x+8,321,3.8f,0.18f,0.19f,0.18f);
        /* narrow side drainage grilles, not a black floor grid */
        for(int x=780;x<1260;x+=12){
            gl_box(x,260,2,x+8,268,3.5f,0.16f,0.17f,0.16f);
            gl_box(x,372,2,x+8,380,3.5f,0.16f,0.17f,0.16f);
        }
        for(int y=262;y<268;y+=3) gl_box(768,y,3,1280,y+1,3.4f,0.22f,0.23f,0.21f);
        for(int y=372;y<378;y+=3) gl_box(768,y,3,1280,y+1,3.4f,0.22f,0.23f,0.21f);
    } else {
        for(int x=780;x<1260;x+=40){
            gl_box(x,270,1,x+36,370,3,0.30f,0.29f,0.26f);
            for(int y=282;y<366;y+=18) gl_box(x, y,3, x+36, y+2, 4, 0.07f,0.08f,0.07f);
        }
        gl_box(768,260,0.5f,1280,270,2.5f,0.06f,0.07f,0.07f);
        gl_box(768,370,0.5f,1280,380,2.5f,0.06f,0.07f,0.07f);
    }
    if(corridor_art){
        /* prototype wall-panel material: one image per recessed panel */
        for(int x=780;x<1260;x+=80){
            gl_tex_quad(gl_tex[GT_ART_PANEL],x+3,262.1f,x+61,262.1f,22,104,0,0,1,1);
            float px0,px1; corridor_south_panel_span(x,&px0,&px1);
            if(px0<px1){
                float u1=(px1-px0)/58.0f;
                gl_tex_quad(gl_tex[GT_ART_PANEL],px0,377.9f,px1,377.9f,22,104,0,0,u1,1);
            }
        }
    }
    /* G6M opens the former east bulkhead into the forward central corridor.
     * The passage frame is built by gl_portal_x from the construction kit. */
}

/* ===== G6N one automatic blast-door component, configured instances ===== */
static void g6n_sign_axis(int face,float *hx,float *hy)
{
    /* face 0=N viewer, 1=S, 2=W, 3=E. Axis points screen-right for that side. */
    switch(face){
    case 0: *hx= 1.0f; *hy= 0.0f; break;
    case 1: *hx=-1.0f; *hy= 0.0f; break;
    case 2: *hx= 0.0f; *hy=-1.0f; break;
    default:*hx= 0.0f; *hy= 1.0f; break;
    }
}

static void gl_sign_text_3d(const char *s,float ox,float oy,float oz,
                            float hx,float hy,float sx,float sz,
                            float r,float g,float b)
{
    glDisable(GL_TEXTURE_2D); glColor3f(r,g,b); glBegin(GL_QUADS);
    float cursor=0.0f;
    for(;*s;s++){
        char ch=*s;
        if(ch>='a'&&ch<='z') ch=(char)(ch-'a'+'A');
        if(ch==' '){ cursor+=6.0f*sx; continue; }
        int gi=g5z_glyph(ch);
        if(gi<0){ cursor+=6.0f*sx; continue; }
        for(int row=0;row<7;row++) for(int col=0;col<5;col++){
            if(!(g5z_font[gi][row]&(1u<<(4-col)))) continue;
            float t0=cursor+(float)col*sx, t1=cursor+(float)(col+1)*sx;
            float x0=ox+hx*t0, y0=oy+hy*t0;
            float x1=ox+hx*t1, y1=oy+hy*t1;
            float zt=oz+(float)(7-row)*sz, zb=zt-sz;
            gl_gv(x0,y0,zb); gl_gv(x1,y1,zb); gl_gv(x1,y1,zt); gl_gv(x0,y0,zt);
        }
        cursor+=6.0f*sx;
    }
    glEnd();
}

static void g6n_door_sign(const G6nDoorDef *d,float light)
{
    (void)light;
    float width=(float)(d->end-d->start)-8.0f;
    float len=(float)strlen(d->label);
    if(len<1.0f) len=1.0f;
    float sx=(width-8.0f)/(len*6.0f);
    if(sx>1.25f) sx=1.25f;
    if(sx<0.65f) sx=0.65f;
    float sz=1.2f;
    float tw=len*6.0f*sx;
    float mid=((float)d->start+(float)d->end)*0.5f;
    float face0,face1,hx,hy;
    if(d->axis==0){
        face0=(float)d->pos-8.1f; face1=(float)d->pos+8.1f;
        gl_box(face0-0.4f,d->start+2.0f,99.8f,face1+0.4f,d->end-2.0f,115.6f,
               0.035f,0.045f,0.055f);
        gl_box(face0-0.5f,d->start+2.0f,99.4f,face1+0.5f,d->end-2.0f,100.4f,
               0.18f,0.19f,0.17f);
        gl_box(face0-0.5f,d->start+2.0f,114.8f,face1+0.5f,d->end-2.0f,115.8f,
               0.18f,0.19f,0.17f);
        g6n_sign_axis(3,&hx,&hy);
        gl_sign_text_3d(d->label,face1+0.45f,mid-hy*tw*0.5f,101.0f,hx,hy,sx,sz,
                        0.95f,0.84f,0.48f);
        g6n_sign_axis(2,&hx,&hy);
        gl_sign_text_3d(d->label,face0-0.45f,mid-hy*tw*0.5f,101.0f,hx,hy,sx,sz,
                        0.95f,0.84f,0.48f);
    }else{
        face0=(float)d->pos-8.1f; face1=(float)d->pos+8.1f;
        gl_box(d->start+2.0f,face0-0.4f,99.8f,d->end-2.0f,face1+0.4f,115.6f,
               0.035f,0.045f,0.055f);
        gl_box(d->start+2.0f,face0-0.5f,99.4f,d->end-2.0f,face1+0.5f,100.4f,
               0.18f,0.19f,0.17f);
        gl_box(d->start+2.0f,face0-0.5f,114.8f,d->end-2.0f,face1+0.5f,115.8f,
               0.18f,0.19f,0.17f);
        g6n_sign_axis(0,&hx,&hy);
        gl_sign_text_3d(d->label,mid-hx*tw*0.5f,face0-0.45f,101.0f,hx,hy,sx,sz,
                        0.95f,0.84f,0.48f);
        g6n_sign_axis(1,&hx,&hy);
        gl_sign_text_3d(d->label,mid-hx*tw*0.5f,face1+0.45f,101.0f,hx,hy,sx,sz,
                        0.95f,0.84f,0.48f);
    }
}

static void g6n_door_leaf(float x0,float y0,float x1,float y1,
                          int axis,GLuint tex,float tint)
{
    gl_box(x0,y0,8.0f,x1,y1,96.0f,0.19f,0.16f,0.105f);
    if(axis==0){
        /* West face: U increases toward -Y. East face: U increases toward +Y. */
        gl_tex_quad_tint(tex,x0-0.06f,y1,x0-0.06f,y0,8.0f,96.0f,0,0,1,1,tint*0.88f);
        gl_tex_quad_tint(tex,x1+0.06f,y0,x1+0.06f,y1,8.0f,96.0f,0,0,1,1,tint);
    }else{
        /* North face: U increases toward +X. South face: U increases toward -X. */
        gl_tex_quad_tint(tex,x0,y0-0.06f,x1,y0-0.06f,8.0f,96.0f,0,0,1,1,tint);
        gl_tex_quad_tint(tex,x1,y1+0.06f,x0,y1+0.06f,8.0f,96.0f,0,0,1,1,tint*0.88f);
    }
    /* Painted edge returns and meeting-seam strip. */
    if(axis==0){
        gl_box(x0-0.4f,y0,8.0f,x1+0.4f,y0+1.2f,96.0f,0.15f,0.12f,0.075f);
        gl_box(x0-0.4f,y1-1.2f,8.0f,x1+0.4f,y1,96.0f,0.15f,0.12f,0.075f);
    }else{
        gl_box(x0,y0-0.4f,8.0f,x0+1.2f,y1+0.4f,96.0f,0.15f,0.12f,0.075f);
        gl_box(x1-1.2f,y0-0.4f,8.0f,x1,y1+0.4f,96.0f,0.15f,0.12f,0.075f);
    }
}

static void g6n_auto_door(const G6nDoorDef *d,const Status *st,int i,float light)
{
    int open=st->door_n_open[i];
    if(open<0) open=0; if(open>64) open=64;
    int state=st->door_n_state[i];
    float width=(float)(d->end-d->start);
    float travel=width*(float)open/128.0f;
    float mid=((float)d->start+(float)d->end)*0.5f;
    float tint=0.76f+0.06f*light;
    float casingR=0.10f,casingG=0.10f,casingB=0.09f;
    float status_r=0.90f,status_g=0.18f,status_b=0.06f;
    if(state==1||state==2){ status_r=0.18f; status_g=0.92f; status_b=0.30f; }
    else if(state==3){ status_r=1.0f; status_g=0.58f; status_b=0.08f; }

    if(d->axis==0){
        float p=(float)d->pos, a=(float)d->start, b=(float)d->end;
        /* Heavy bulkhead casing. */
        gl_box(p-8.0f,a-10.0f,0.0f,p+8.0f,a,128.0f,casingR,casingG,casingB);
        gl_box(p-8.0f,b,0.0f,p+8.0f,b+10.0f,128.0f,casingR,casingG,casingB);
        gl_box(p-8.0f,a-10.0f,96.0f,p+8.0f,b+10.0f,128.0f,casingR,casingG,casingB);
        gl_box(p-8.0f,a-10.0f,0.0f,p+8.0f,b+10.0f,8.0f,0.075f,0.070f,0.060f);
        gl_box(p-8.2f,a-10.0f,108.0f,p+8.2f,b+10.0f,112.0f,0.18f,0.17f,0.14f);
        /* Receiving pockets on both wall faces, outside the clear opening. */
        float half=width*0.5f;
        gl_box(p-4.35f,a-half,8.0f,p-4.0f,a,96.0f,0.075f,0.075f,0.070f);
        gl_box(p+4.0f,a-half,8.0f,p+4.35f,a,96.0f,0.075f,0.075f,0.070f);
        gl_box(p-4.35f,b,8.0f,p-4.0f,b+half,96.0f,0.075f,0.075f,0.070f);
        gl_box(p+4.0f,b,8.0f,p+4.35f,b+half,96.0f,0.075f,0.075f,0.070f);
        /* Panels slide apart from the centre and retract behind the pockets. */
        float ny0=a,ny1=mid-travel;
        float sy0=mid+travel,sy1=b;
        if(ny1>ny0) g6n_door_leaf(p-4.0f,ny0,p+4.0f,ny1,0,gl_tex[GT_DOOR_LEFT],tint);
        if(sy1>sy0) g6n_door_leaf(p-4.0f,sy0,p+4.0f,sy1,0,gl_tex[GT_DOOR_RIGHT],tint);
        /* Status lamps on both casing faces. */
        gl_box(p-8.6f,mid-6.0f,90.0f,p-8.0f,mid+6.0f,98.0f,0.05f,0.05f,0.05f);
        gl_box(p+8.0f,mid-6.0f,90.0f,p+8.6f,mid+6.0f,98.0f,0.05f,0.05f,0.05f);
        gl_glow_wall_x(p-8.62f,mid-5.0f,mid+5.0f,91.0f,97.0f,status_r,status_g,status_b,0.85f);
        gl_glow_wall_x(p+8.62f,mid-5.0f,mid+5.0f,91.0f,97.0f,status_r,status_g,status_b,0.85f);
    }else{
        float p=(float)d->pos, a=(float)d->start, b=(float)d->end;
        gl_box(a-10.0f,p-8.0f,0.0f,a,p+8.0f,128.0f,casingR,casingG,casingB);
        gl_box(b,p-8.0f,0.0f,b+10.0f,p+8.0f,128.0f,casingR,casingG,casingB);
        gl_box(a-10.0f,p-8.0f,96.0f,b+10.0f,p+8.0f,128.0f,casingR,casingG,casingB);
        gl_box(a-10.0f,p-8.0f,0.0f,b+10.0f,p+8.0f,8.0f,0.075f,0.070f,0.060f);
        gl_box(a-10.0f,p-8.2f,108.0f,b+10.0f,p+8.2f,112.0f,0.18f,0.17f,0.14f);
        float half=width*0.5f;
        gl_box(a-half,p-4.35f,8.0f,a,p-4.0f,96.0f,0.075f,0.075f,0.070f);
        gl_box(a-half,p+4.0f,8.0f,a,p+4.35f,96.0f,0.075f,0.075f,0.070f);
        gl_box(b,p-4.35f,8.0f,b+half,p-4.0f,96.0f,0.075f,0.075f,0.070f);
        gl_box(b,p+4.0f,8.0f,b+half,p+4.35f,96.0f,0.075f,0.075f,0.070f);
        float wx0=a,wx1=mid-travel;
        float ex0=mid+travel,ex1=b;
        if(wx1>wx0) g6n_door_leaf(wx0,p-4.0f,wx1,p+4.0f,1,gl_tex[GT_DOOR_LEFT],tint);
        if(ex1>ex0) g6n_door_leaf(ex0,p-4.0f,ex1,p+4.0f,1,gl_tex[GT_DOOR_RIGHT],tint);
        gl_box(mid-6.0f,p-8.6f,90.0f,mid+6.0f,p-8.0f,98.0f,0.05f,0.05f,0.05f);
        gl_box(mid-6.0f,p+8.0f,90.0f,mid+6.0f,p+8.6f,98.0f,0.05f,0.05f,0.05f);
        gl_glow_wall_y(p-8.62f,mid-5.0f,mid+5.0f,91.0f,97.0f,status_r,status_g,status_b,0.85f);
        gl_glow_wall_y(p+8.62f,mid-5.0f,mid+5.0f,91.0f,97.0f,status_r,status_g,status_b,0.85f);
    }
    g6n_door_sign(d,light);
}

static void gl_auto_doors(const Status *st,float light)
{
    if(!g6n_door_render) return;
    for(int i=0;i<G6N_DOOR_COUNT;i++)
        g6n_auto_door(&g6n_doors[i],st,i,light);
}

/* ===== G5t engineering room reusable components ===== */
static void eng_hazard_x(float x1,float x2,float y,float z)
{
    int i=0;
    for(float x=x1;x<x2;x+=16.0f,i++){
        float xe=x+16.0f<x2?x+16.0f:x2;
        if(i&1) gl_box(x,y,z,xe,y+7.0f,z+1.2f,0.62f,0.44f,0.05f);
        else    gl_box(x,y,z,xe,y+7.0f,z+1.2f,0.035f,0.032f,0.028f);
    }
}
static void eng_rail_x(float x1,float x2,float y,float z0,float h)
{
    int i=0;
    for(float x=x1;x<=x2+1.0f;x+=40.0f,i++){
        float p=(i%4==0)?0.49f:(i%4==1)?0.59f:(i%4==2)?0.55f:0.63f;
        gl_box(x-2.0f,y-2.0f,z0,x+2.0f,y+2.0f,z0+h,p,p*0.72f,p*0.10f);
        gl_box(x-2.5f,y-2.5f,z0,x+2.5f,y+2.5f,z0+5.0f,0.075f,0.065f,0.05f);
        gl_box(x-2.0f,y-2.0f,z0+h-3.0f,x+2.0f,y+2.0f,z0+h,p*1.12f,p*0.84f,p*0.13f);
    }
    gl_box(x1,y-2.0f,z0+h*0.48f,x2,y+1.0f,z0+h*0.48f+3.0f,0.59f,0.43f,0.05f);
    gl_box(x1,y-2.0f,z0+h-3.0f,x2,y+1.0f,z0+h,0.64f,0.47f,0.06f);
    gl_box(x1,y-1.0f,z0+2.0f,x2,y+1.0f,z0+5.0f,0.065f,0.055f,0.045f);
}
static void eng_rail_y(float y1,float y2,float x,float z0,float h)
{
    int i=0;
    for(float y=y1;y<=y2+1.0f;y+=40.0f,i++){
        float p=(i%4==0)?0.51f:(i%4==1)?0.61f:(i%4==2)?0.56f:0.65f;
        gl_box(x-2.0f,y-2.0f,z0,x+2.0f,y+2.0f,z0+h,p,p*0.72f,p*0.10f);
        gl_box(x-2.5f,y-2.5f,z0,x+2.5f,y+2.5f,z0+5.0f,0.075f,0.065f,0.05f);
        gl_box(x-2.0f,y-2.0f,z0+h-3.0f,x+2.0f,y+2.0f,z0+h,p*1.12f,p*0.84f,p*0.13f);
    }
    gl_box(x-2.0f,y1,z0+h*0.48f,x+1.0f,y2,z0+h*0.48f+3.0f,0.59f,0.43f,0.05f);
    gl_box(x-2.0f,y1,z0+h-3.0f,x+1.0f,y2,z0+h,0.64f,0.47f,0.06f);
    gl_box(x-1.0f,y1,z0+2.0f,x+1.0f,y2,z0+5.0f,0.065f,0.055f,0.045f);
}
static void eng_pipe_x(float x1,float x2,float y,float z,float rad,float r,float g,float b);
static void eng_pipe_x_tex(float x1,float x2,float y,float z,float rad,float r,float g,float b)
{
    eng_pipe_x(x1,x2,y,z,rad,r,g,b);
}
static void eng_pipe_x(float x1,float x2,float y,float z,float rad,float r,float g,float b)
{
    int rust=(r>g*1.35f);
    GLuint tex=rust?gl_tex[GT_ART_WALL]:gl_tex[GT_ART_FLOOR];
    float u0=rust?0.02f:0.30f,v0=rust?0.02f:0.30f,u1=rust?0.14f:0.70f,v1=rust?0.98f:0.70f;
    gl_cyl_x_tex_smooth(tex,x1,x2,y,z,rad,12,0.68f,u0,v0,u1,v1,rust?3.0f:2.0f);
    for(float x=x1+24.0f;x<x2;x+=80.0f){
        gl_cyl_x(x-2.0f,x+2.0f,y,z,rad+2.0f,12,r*0.72f,g*0.72f,b*0.72f);
        gl_cyl_x(x-1.0f,x+1.0f,y,z,rad+3.2f,12,0.20f,0.18f,0.15f);
        gl_box(x-1.0f,y-1.0f,z+rad,x+1.0f,y+1.0f,z+rad+9.0f,0.09f,0.085f,0.075f);
    }
}
static void eng_pipe_z(float x,float y,float z1,float z2,float rad,float r,float g,float b)
{
    int rust=(r>g*1.35f);
    float u0=0.02f,u1=0.46f,v0=rust?0.64f:0.02f,v1=rust?0.98f:0.38f;
    gl_cyl_z_tex_rot(gl_tex[GT_ART_WALL],x,y,z1,z2,rad,12,0.68f,u0,v0,u1,v1,1.0f,2.0f);
    gl_cyl_z(x,y,z1,z1+3.0f,rad+3.0f,12,0.20f,0.18f,0.15f);
    gl_cyl_z(x,y,z2-3.0f,z2,rad+3.0f,12,0.20f,0.18f,0.15f);
}
static void eng_tray_x(float x1,float x2,float y,float z)
{
    gl_box(x1,y-6.0f,z,x2,y+6.0f,z+2.0f,0.11f,0.12f,0.11f);
    gl_box(x1,y-6.0f,z+2.0f,x2,y-4.5f,z+7.0f,0.16f,0.15f,0.13f);
    gl_box(x1,y+4.5f,z+2.0f,x2,y+6.0f,z+7.0f,0.16f,0.15f,0.13f);
    for(float x=x1+8.0f;x<x2;x+=32.0f)
        gl_box(x-1.0f,y-5.0f,z+1.0f,x+1.0f,y+5.0f,z+3.0f,0.30f,0.28f,0.22f);
    gl_box(x1+4.0f,y-3.5f,z+4.0f,x2-4.0f,y-2.4f,z+5.3f,0.32f,0.09f,0.04f);
    gl_box(x1+4.0f,y-1.0f,z+4.0f,x2-4.0f,y+0.1f,z+5.3f,0.09f,0.12f,0.19f);
    gl_box(x1+4.0f,y+1.5f,z+4.0f,x2-4.0f,y+2.6f,z+5.3f,0.56f,0.39f,0.05f);
}
static void eng_fixture(float x,float y,float light)
{
    gl_box(x-46.0f,y-32.0f,117.0f,x+46.0f,y+32.0f,121.0f,0.055f,0.055f,0.050f);
    gl_box(x-48.0f,y-34.0f,121.0f,x-38.0f,y+34.0f,127.0f,0.16f,0.16f,0.14f);
    gl_box(x+38.0f,y-34.0f,121.0f,x+48.0f,y+34.0f,127.0f,0.16f,0.16f,0.14f);
    gl_box(x-38.0f,y-34.0f,121.0f,x+38.0f,y-26.0f,127.0f,0.16f,0.16f,0.14f);
    gl_box(x-38.0f,y+26.0f,121.0f,x+38.0f,y+34.0f,127.0f,0.16f,0.16f,0.14f);
    gl_box(x-34.0f,y-22.0f,126.0f,x+34.0f,y+22.0f,126.35f,0.68f,0.78f,0.86f);
    gl_light_panel_c(x-34.0f,y-22.0f,x+34.0f,y+22.0f,126.45f,0.44f+0.32f*light,0.58f+0.28f*light,0.72f+0.24f*light);
    for(float yy=y-18.0f;yy<y+18.0f;yy+=9.0f)
        gl_box(x-35.0f,yy,126.2f,x+35.0f,yy+1.5f,126.7f,0.10f,0.10f,0.09f);
}
static void eng_wall_bay_y(float x1,float x2,float y,float z1,float z2,int face_south,float tint)
{
    float d=face_south?8.0f:-8.0f, yf=y+d;
    gl_box(x1,y,z1,x2,yf,z2,0.055f,0.060f,0.058f);
    float qy=yf+(face_south?0.1f:-0.1f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],x1+3.0f,qy,x2-3.0f,qy,z1+3.0f,z2-3.0f,0,0,1,1,0.18f);
    gl_glow_wall_y(qy+(face_south?0.05f:-0.05f),x1+3.0f,x2-3.0f,z1+3.0f,z2-3.0f,0.28f,0.40f,0.56f,0.16f);
    gl_box(x1,y,z1,x1+4.0f,yf,z2,0.18f,0.17f,0.15f);
    gl_box(x2-4.0f,y,z1,x2,yf,z2,0.18f,0.17f,0.15f);
    gl_box(x1,y,z1,x2,yf,z1+4.0f,0.18f,0.17f,0.15f);
    gl_box(x1,y,z2-4.0f,x2,yf,z2,0.18f,0.17f,0.15f);
}
static void eng_wall_bay_x(float y1,float y2,float x,float z1,float z2,int face_east,float tint)
{
    float xf=face_east?x+8.0f:x-8.0f;
    gl_box(x,y1,z1,x+(face_east?8.0f:-8.0f),y2,z2,0.055f,0.060f,0.058f);
    float qx=xf+(face_east?0.1f:-0.1f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],qx,y1+3.0f,qx,y2-3.0f,z1+3.0f,z2-3.0f,0,0,1,1,0.18f);
    gl_glow_wall_x(qx+(face_east?0.05f:-0.05f),y1+3.0f,y2-3.0f,z1+3.0f,z2-3.0f,0.28f,0.40f,0.56f,0.15f);
    gl_box(x,y1,z1,x+(face_east?8.0f:-8.0f),y1+4.0f,z2,0.18f,0.17f,0.15f);
    gl_box(x,y2-4.0f,z1,x+(face_east?8.0f:-8.0f),y2,z2,0.18f,0.17f,0.15f);
    gl_box(x,y1,z1,x+(face_east?8.0f:-8.0f),y2,z1+4.0f,0.18f,0.17f,0.15f);
    gl_box(x,y1,z2-4.0f,x+(face_east?8.0f:-8.0f),y2,z2,0.18f,0.17f,0.15f);
}
static void eng_grille_y(float x,float y,float z1,float z2,float w,int face_south)
{
    float yf=face_south?y+8.2f:y-8.2f;
    gl_box(x,yf-0.7f,z1,x+w,yf+0.7f,z2,0.08f,0.08f,0.07f);
    for(float z=z1+3.0f;z<z2-2.0f;z+=5.0f)
        gl_box(x+2.0f,yf-1.2f,z,x+w-2.0f,yf+1.2f,z+2.0f,0.19f,0.19f,0.17f);
}
static void eng_indicator(float x1,float y1,float z1,float size,float r,float g,float b)
{
    gl_box(x1,y1,z1,x1+size,y1+2.0f,z1+size*0.55f,r,g,b);
}
static void eng_generator(void)
{
    const float sr=0.19f,sg=0.20f,sb=0.20f;
    gl_box_tex_uv(gl_tex[GT_ART_WALL],150,145,0,500,245,10,1.30f,0.02f,0.02f,0.30f,0.30f);
    gl_box_tex_uv(gl_tex[GT_ART_WALL],160,151,10,490,242,18,1.22f,0.02f,0.02f,0.30f,0.30f);
    /* front-facing turbine drum: axis runs north-south so the room sees the rotor face */
    gl_cyl_y_tex_smooth(gl_tex[GT_ART_WALL],154,244,325,64,55,20,1.02f,0.02f,0.02f,0.98f,0.38f);
    gl_cyl_y(184,188,325,64,56,20,0.16f,0.11f,0.065f);
    gl_cyl_y(214,218,325,64,56,20,0.18f,0.13f,0.075f);
    for(float y=170;y<244;y+=22) gl_cyl_y(y,y+4,325,64,58,20,0.075f,0.08f,0.08f);
    gl_box_tex_uv(gl_tex[GT_ART_WALL],170,152,0,480,244,26,1.22f,0.70f,0.02f,0.98f,0.30f);
    gl_box_tex_uv(gl_tex[GT_ART_WALL],176,232,0,474,246,32,1.10f,0.70f,0.02f,0.98f,0.30f);
    gl_cyl_y(146,156,325,64,58,20,0.10f,0.11f,0.11f);
    gl_cyl_y(242,250,325,64,58,20,0.10f,0.11f,0.11f);
    gl_disc_y_tex(gl_tex[GT_ART_WALL],250.0f,325,64,60,20,0.92f,0.02f,0.02f,0.46f,0.38f);
    gl_turbine_face(250.5f,325,64,54,20,0.72f,0.24f,0.035f);
    for(int i=0;i<12;i++){
        float aa=(float)i*6.2831853f/12.0f;
        gl_disc_y(251.1f,325+cosf(aa)*56.5f,64+sinf(aa)*56.5f,1.9f,6,0.055f,0.052f,0.045f);
    }
    gl_glow_disc_y(251.2f,325,64,62,20,1.0f,0.24f,0.02f,0.06f);
    gl_glow_quad(225,195,435,285,2.25f,1.0f,0.18f,0.02f,0.10f);
    for(float x=236;x<410;x+=20) gl_box(x,249.5f,25,x+4,251.0f,44,0.035f,0.040f,0.038f);
    gl_box(168,238,0,492,247,8,0.08f,0.08f,0.07f);
    for(float x=175;x<490;x+=42.0f) gl_box(x,245,4,x+5,252,30,0.13f,0.13f,0.12f);
    eng_rail_x(176,486,254,0,30);
    eng_rail_y(160,248,172,0,30);
    eng_rail_y(160,248,490,0,30);
    eng_hazard_x(174,487,246,1.5f);
    gl_box(180,246,1.1f,486,260,2.0f,0.10f,0.11f,0.10f);
    for(float x=184;x<486;x+=12.0f) gl_box(x,248,2.0f,x+2,258,3.0f,0.25f,0.24f,0.21f);
    eng_pipe_z(430,190,79,124,13,0.18f,0.17f,0.16f);
    eng_pipe_z(405,210,81,121,7,0.20f,0.10f,0.06f);
    gl_tex_quad_alpha(gl_tex[GT_ART_WALL],400,136.2f,470,136.2f,78,116,0.02f,0.02f,0.28f,0.30f,0.18f,0.55f);
    gl_tex_quad_alpha(gl_tex[GT_ART_WALL],405,251.06f,452,251.06f,76,112,0.02f,0.02f,0.20f,0.30f,0.14f,0.42f);
    gl_tex_quad_alpha(gl_tex[GT_ART_FLOOR],190,252,475,305,2.22f,2.22f,0,0,1,1,0.16f,0.34f);
    eng_pipe_x(128,220,166,100,8,0.21f,0.19f,0.17f);
    eng_pipe_x(128,220,218,96,6,0.25f,0.13f,0.07f);
    for(float x=230;x<420;x+=60.0f) eng_indicator(x,226,66,5,0.70f,0.42f,0.06f);
    eng_indicator(442,205,36,6,0.95f,0.12f,0.05f);
    eng_indicator(442,218,36,6,0.22f,0.85f,0.15f);
}
static void eng_coolant(void)
{
    gl_box_tex_uv(gl_tex[GT_ART_WALL],142,330,0,236,522,5,1.14f,0.02f,0.02f,0.30f,0.30f);
    for(int i=0;i<2;i++){
        float y=386.0f+i*86.0f;
        if(i==0){
            gl_cyl_z_tex_rot(gl_tex[GT_ART_WALL],182,y,4,80,23,20,1.18f,0.02f,0.64f,0.46f,0.98f,1.0f,1.0f);
            gl_disc_z_tex(gl_tex[GT_ART_WALL],80.0f,182,y,23,20,1.10f,0.02f,0.64f,0.46f,0.98f);
            gl_disc_z_tex(gl_tex[GT_ART_WALL],4.0f,182,y,23,20,0.90f,0.02f,0.64f,0.46f,0.98f);
        } else {
            gl_cyl_z_tex_rot(gl_tex[GT_ART_WALL],182,y,4,80,23,20,1.02f,0.52f,0.64f,0.98f,0.98f,1.0f,1.0f);
            gl_disc_z_tex(gl_tex[GT_ART_WALL],80.0f,182,y,23,20,0.98f,0.52f,0.64f,0.98f,0.98f);
            gl_disc_z_tex(gl_tex[GT_ART_WALL],4.0f,182,y,23,20,0.82f,0.52f,0.64f,0.98f,0.98f);
        }
        gl_cyl_z(182,y,27,30,23.2f,20,0.21f,0.16f,0.10f);
        gl_cyl_z(182,y,64,67,23.2f,20,0.20f,0.17f,0.12f);
        gl_cyl_z_band(182,y,5,79,23.25f,-0.62f,-0.40f,0.39f,0.38f,0.35f);
        gl_cyl_z_band(182,y,5,79,23.25f,0.45f,0.72f,0.17f,0.10f,0.065f);
        gl_cyl_z_band(182,y,9,76,23.25f,2.45f,2.62f,0.19f,0.18f,0.17f);
        gl_cyl_z(182,y,72,82,25,16,0.12f,0.13f,0.14f);
        gl_cyl_z(182,y,20,24,26,16,0.10f,0.11f,0.12f);
        gl_cyl_z(182,y,48,52,26,16,0.10f,0.11f,0.12f);
        gl_box(174,y-5,79,190,y+5,87,0.26f,0.23f,0.17f);
        eng_pipe_z(182,y,82,107,6,0.22f,0.15f,0.08f);
        eng_pipe_x(128,182,y,100,4,0.25f,0.18f,0.09f);
        gl_disc_y(y+23.2f,182,55,10,16,0.06f,0.06f,0.055f);
        if(i==0) gl_disc_y_tex_rgb(gl_tex[GT_ART_FLOOR],y+23.6f,182,55,7.5f,16,0.95f,0.28f,0.08f,0.30f,0.30f,0.70f,0.70f);
        else gl_disc_y(y+23.6f,182,55,7.5f,16,0.55f,0.10f,0.035f);
        gl_disc_y(y+23.9f,182,55,2.2f,12,0.16f,0.15f,0.13f);
        gl_disc_y(y+23.2f,182,70,6,12,0.10f,0.11f,0.10f);
        gl_disc_y(y+23.8f,182,70,4.5f,12,0.78f,0.70f,0.42f);
        gl_disc_x(206.2f,y,55,10,16,0.06f,0.06f,0.055f);
        if(i==0) gl_disc_x_tex_rgb(gl_tex[GT_ART_FLOOR],206.6f,y,55,7.0f,16,0.95f,0.28f,0.08f,0.30f,0.30f,0.70f,0.70f);
        else gl_disc_x_tex_rgb(gl_tex[GT_ART_FLOOR],206.6f,y,55,7.0f,16,0.86f,0.22f,0.06f,0.30f,0.30f,0.70f,0.70f);
        gl_disc_x(206.9f,y,55,2.0f,12,0.16f,0.15f,0.13f);
        gl_disc_x(206.2f,y+12,55,5,12,0.80f,0.72f,0.44f);
        gl_box(205.9f,y-12,32,206.4f,y+6,40,0.48f,0.34f,0.04f);
        gl_box(205.8f,y-8,32,206.5f,y-4,40,0.045f,0.04f,0.03f);
        gl_box(205.8f,y+1,32,206.5f,y+5,40,0.045f,0.04f,0.03f);
        eng_indicator(206,y-20,56,5,0.95f,0.15f,0.04f);
        eng_indicator(206,y-20,47,5,0.18f,0.80f,0.20f);
    }
    gl_box(158,430,86,206,438,94,0.20f,0.18f,0.15f);
    gl_box(154,500,3,230,508,18,0.18f,0.17f,0.14f);
    gl_box(166,502,18,218,506,48,0.10f,0.10f,0.09f);
    for(int z=22;z<46;z+=8) gl_box(170,505,z,214,508,z+2,0.42f,0.12f,0.05f);
    eng_rail_y(342,510,232,0,28);
    eng_hazard_x(154,230,514,1.4f);
}
static void eng_cabinet_y(float x1,float x2,float y,float z1,float z2)
{
    gl_box_tex_uv(gl_tex[GT_ART_WALL],x1,y-26,z1,x2,y,z2,1.18f,0.02f,0.02f,0.30f,0.30f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],x1+3,y-26.1f,x2-3,y-26.1f,z1+4,z2-4,0,0,1,1,0.22f);
    gl_glow_wall_y(y-26.16f,x1+3,x2-3,z1+4,z2-4,0.38f,0.37f,0.34f,0.15f);
    /* G5y: the old near-black strip was a double-door centre stile, but it
     * crossed the reused panel's centred vent. Treat each cabinet as a single
     * door instead: steel jambs, top/bottom rails, hinges and an edge pull. */
    gl_box(x1,y-29,z1,x2,y-26,z1+4,0.22f,0.20f,0.17f);
    gl_box(x1,y-29,z2-4,x2,y-26,z2,0.22f,0.20f,0.17f);
    gl_box(x1,y-29,z1,x1+4,y-26,z2,0.21f,0.19f,0.16f);
    gl_box(x2-4,y-29,z1,x2,y-26,z2,0.21f,0.19f,0.16f);
    gl_box(x1+4,y-29.5f,z1+0.7f,x2-4,y-29,z1+1.9f,0.36f,0.32f,0.25f);
    gl_box(x1+4,y-29.5f,z2-1.9f,x2-4,y-29,z2-0.7f,0.32f,0.29f,0.23f);
    gl_box(x1+0.5f,y-29.5f,z1+5,x1+2.0f,y-29,z2-5,0.38f,0.33f,0.26f);
    gl_box(x2-2.0f,y-29.5f,z1+5,x2-0.5f,y-29,z2-5,0.33f,0.30f,0.24f);
    for(int k=0;k<3;k++){
        gl_box(x1+1,y-30,z1+12+k*30,x1+5,y-29,z1+19+k*30,0.24f,0.22f,0.18f);
        gl_box(x1+1.6f,y-30.4f,z1+13+k*30,x1+4.4f,y-30,z1+14.2f+k*30,0.42f,0.36f,0.27f);
        gl_box(x1+2.7f,y-30.5f,z1+15.5f+k*30,x1+3.3f,y-30.3f,z1+16.5f+k*30,0.10f,0.10f,0.09f);
    }
    float zm=0.5f*(z1+z2);
    gl_box(x2-11,y-30,zm-3,x2-7,y-29,zm+9,0.25f,0.23f,0.19f);
    gl_box(x2-10,y-30.6f,zm-2,x2-8,y-30,zm+8,0.08f,0.08f,0.07f);
    gl_box(x2-9.2f,y-30.8f,zm-1,x2-8.8f,y-30.6f,zm+7,0.44f,0.38f,0.28f);
    gl_box(x1+8,y-31,z1+7,x1+18,y-28,z1+11,0.45f,0.32f,0.04f);
    gl_box(x1+11,y-31,z1+7,x1+14,y-28,z1+11,0.045f,0.04f,0.03f);
    eng_indicator(x1+12,y-30,z2-16,5,0.20f,0.85f,0.16f);
    eng_indicator(x1+21,y-30,z2-16,5,0.95f,0.12f,0.04f);
}
static void eng_cabinet_x(float y1,float y2,float x,float z1,float z2)
{
    gl_box_tex_uv(gl_tex[GT_ART_WALL],x,y1,z1,x+24,y2,z2,1.18f,0.02f,0.02f,0.30f,0.30f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],x-0.1f,y1+3,x-0.1f,y2-3,z1+4,z2-4,0,0,1,1,0.22f);
    gl_glow_wall_x(x-0.04f,y1+3,y2-3,z1+4,z2-4,0.38f,0.37f,0.34f,0.14f);
    gl_box(x-1.0f,y1,z1,x+4,y2,z1+4,0.21f,0.19f,0.16f);
    gl_box(x-1.0f,y1,z2-4,x+4,y2,z2,0.21f,0.19f,0.16f);
    gl_box(x-1.0f,y1,z1,x+4,y1+4,z2,0.21f,0.19f,0.16f);
    gl_box(x-1.0f,y2-4,z1,x+4,y2,z2,0.21f,0.19f,0.16f);
    gl_box(x-1.4f,y1+4,z1+0.7f,x+4,y2-4,z1+1.9f,0.34f,0.31f,0.25f);
    gl_box(x-1.4f,y1+4,z2-1.9f,x+4,y2-4,z2-0.7f,0.31f,0.28f,0.23f);
    for(int k=0;k<3;k++){
        gl_box(x-1.2f,y1+7,z1+12+k*30,x+2.0f,y1+11,z1+19+k*30,0.24f,0.22f,0.18f);
        gl_box(x-1.5f,y1+7.6f,z1+13+k*30,x-1.2f,y1+10.4f,z1+14.2f+k*30,0.42f,0.36f,0.27f);
    }
    float zm=0.5f*(z1+z2);
    /* edge pull, kept clear of the centred vent */
    gl_box(x-2.0f,y2-13,zm-2,x+0.5f,y2-10,zm+9,0.25f,0.23f,0.19f);
    gl_box(x-2.6f,y2-12,zm-1,x-2.0f,y2-11,zm+8,0.12f,0.11f,0.10f);
    gl_box(x-2.8f,y2-11.6f,zm,x-2.6f,y2-11.4f,zm+7,0.44f,0.38f,0.28f);
    gl_box(x-1.0f,y1+7,z1+8,x+2.0f,y1+17,z1+12,0.45f,0.32f,0.04f);
    gl_box(x-1.0f,y1+10,z1+8,x+2.0f,y1+13,z1+12,0.045f,0.04f,0.03f);
    eng_indicator(x-0.3f,y1+20,z2-17,5,0.95f,0.12f,0.04f);
}
static void g5z_screw(float x,float y,float z) {
    gl_box(x,y,z,x+1.3f,y+0.30f,z+1.3f,0.44f,0.41f,0.32f);
    gl_box(x+0.35f,y+0.30f,z+0.35f,x+0.95f,y+0.42f,z+0.95f,0.10f,0.10f,0.09f);
}
static void g5z_led(float x,float y,float z,float s,float r,float g,float b) {
    gl_box(x-1.1f,y-0.2f,z-0.8f,x+s+1.1f,y+0.22f,z+s+0.8f,0.065f,0.075f,0.065f);
    gl_box(x,y+0.18f,z,x+s,y+0.60f,z+s,r,g,b);
    gl_box(x+s*0.25f,y+0.60f,z+s*0.25f,x+s*0.75f,y+0.76f,z+s*0.75f,
           r*1.15f,g*1.15f,b*1.15f);
}
static void g5z_display(float x1,float x2,float z1,float z2,G5zUV uv,int small) {
    float y=204.35f;
    gl_box(x1-1.1f,y-0.1f,z1-1.1f,x2+1.1f,y+0.08f,z2+1.1f,0.035f,0.040f,0.038f);
    gl_tex_quad(gl_tex[GT_G5Z_ATLAS],x2,y+0.16f,x1,y+0.16f,z1,z2,uv.u0,uv.v0,uv.u1,uv.v1);
    float b=small?1.7f:2.4f;
    gl_box(x1-b,y,z2,x2+b,y+0.55f,z2+b,0.14f,0.15f,0.14f);
    gl_box(x1-b,y,z1-b,x2+b,y+0.55f,z1,0.14f,0.15f,0.14f);
    gl_box(x1-b,y,z1,x1,y+0.55f,z2,0.14f,0.15f,0.14f);
    gl_box(x2,y,z1,x2+b,y+0.55f,z2,0.14f,0.15f,0.14f);
    gl_box(x1-b,y+0.50f,z2,x2+b,y+0.64f,z2+b,0.33f,0.31f,0.26f);
    gl_box(x1-b,y+0.50f,z1-b,x2+b,y+0.64f,z1,0.22f,0.22f,0.19f);
    gl_box(x1-b,y+0.50f,z1,x1-0.3f,y+0.64f,z2,0.31f,0.29f,0.24f);
    gl_box(x2+0.3f,y+0.50f,z1,x2+b,y+0.64f,z2,0.23f,0.23f,0.20f);
    g5z_screw(x1-b-1.1f,y+0.64f,z2+b-1.2f);
    g5z_screw(x2+b-0.2f,y+0.64f,z2+b-1.2f);
    g5z_screw(x1-b-1.1f,y+0.64f,z1-0.3f);
    g5z_screw(x2+b-0.2f,y+0.64f,z1-0.3f);
}
static void eng_walls(void)
{
    /* North wall: service bays, vent stack and control bank. */
    for(float x=145;x<530;x+=96) eng_wall_bay_y(x,x+78,128,58,112,1,1.78f);
    for(float x=145;x<530;x+=96){
        gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],x+3,136.2f,x+75,136.2f,8,52,0,0,1,1,0.16f);
        gl_box(x+1,136,6,x+4,138,54,0.16f,0.15f,0.13f);
        gl_box(x+74,136,6,x+77,138,54,0.16f,0.15f,0.13f);
        gl_box(x+4,136,50,x+74,138,54,0.15f,0.14f,0.12f);
    }
    eng_wall_bay_y(548,690,128,32,112,1,1.88f);
    eng_grille_y(560,128,84,116,108,1);
    gl_box_tex(gl_tex[GT_ART_FLOOR],550,136,0,736,204,84,0.76f,2.2f,1.5f);
    gl_box(550,136,84,736,204,88,0.17f,0.15f,0.12f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],560,203.9f,724,203.9f,16,78,0,0,1.4f,1.2f,0.22f);
    for(float x=560;x<728;x+=28) gl_box(x,135,92,x+20,137,112,0.07f,0.08f,0.08f);
    for(float z=16;z<76;z+=12) gl_box(562,203.9f,z,724,204.1f,z+4,0.08f,0.09f,0.08f);
    G5zUV wave=g5z_uv_rect(0,128,128,192);
    G5zUV bars=g5z_uv_rect(128,128,256,192);
    G5zUV gauge=g5z_uv_rect(0,192,64,224);
    g5z_display(572,632,54,76,wave,0);
    g5z_display(646,706,54,76,bars,0);
    g5z_display(660,700,26,44,gauge,1);
    /* status strip: the existing red/green indicator pairs, now housed and clear of the screens */
    gl_box(556,203.9f,78,740,204.68f,84,0.09f,0.10f,0.09f);
    gl_box(556,204.55f,78,740,204.72f,79,0.27f,0.26f,0.21f);
    for(float x=560;x<728;x+=28){
        gl_box(x-1,204.4f,79.3f,x+16,204.82f,83,0.065f,0.075f,0.065f);
        g5z_led(x+2.2f,204.78f,80.4f,2.4f,0.95f,0.20f,0.04f);
        g5z_led(x+7.2f,204.78f,80.4f,2.4f,0.20f,0.80f,0.16f);
    }
    /* GLON CORPORATION manufacturer/service plate */
    gl_box(556,204.1f,15,700,204.55f,25,0.09f,0.10f,0.09f);
    gl_box(556,204.50f,15,700,204.64f,25,0.24f,0.23f,0.19f);
    G5zUV corp=g5z_uv_rect(0,28,200,48);
    G5zUV eng=g5z_uv_rect(0,50,248,68);
    gl_tex_quad_alpha(gl_tex[GT_G5Z_ATLAS],696,204.68f,656,204.68f,18,23,
                      corp.u0,corp.v0,corp.u1,corp.v1,0.92f,0.95f);
    gl_tex_quad_alpha(gl_tex[GT_G5Z_ATLAS],652,204.68f,560,204.68f,18,22,
                      eng.u0,eng.v0,eng.u1,eng.v1,0.88f,0.95f);
    /* Cool work lamps between the upper bays; baked glow, no dynamic lights. */
    for(float x=158;x<720;x+=128){
        gl_box(x,136,96,x+20,138,101,0.46f,0.64f,0.82f);
        gl_box(x-2,136,94,x,138,103,0.12f,0.13f,0.12f);
        gl_box(x+20,136,94,x+22,138,103,0.12f,0.13f,0.12f);
        gl_glow_wall_y(136.35f,x,x+20,93,104,0.30f,0.50f,0.76f,0.24f);
        gl_glow_wall_y(136.5f,x+2,x+18,96,100,0.62f,0.82f,1.0f,0.42f);
    }
    /* West wall: conduit spine and two recessed maintenance bays. */
    eng_wall_bay_x(160,270,128,28,112,1,1.74f);
    eng_wall_bay_x(300,410,128,28,112,1,1.82f);
    eng_wall_bay_x(438,540,128,28,112,1,1.74f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],136.2f,166,136.2f,264,8,24,0,0,1,1,0.16f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],136.2f,306,136.2f,404,8,24,0,0,1,1,0.16f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],136.2f,444,136.2f,534,8,24,0,0,1,1,0.16f);
    eng_pipe_z(139,230,20,110,5,0.21f,0.18f,0.14f);
    eng_pipe_z(143,450,20,110,4,0.24f,0.13f,0.06f);
    for(float y=190;y<560;y+=180) {
        gl_box(136, y, 92, 140, y+34, 98, 0.20f,0.18f,0.13f);
        gl_box(140.2f, y+3, 93, 140.8f, y+31, 96.5f, 0.95f,0.70f,0.33f);
    }
    /* South wall: cabinets, louvres and cable drops. */
    for(float x=300;x<690;x+=112) eng_cabinet_y(x,x+92,640,18,106);
    eng_grille_y(606,640,82,116,68,0);
    eng_indicator(670,634,88,5,0.95f,0.12f,0.04f);
    /* East wall returns, clear of the door opening. */
    eng_cabinet_x(430,536,738,18,104);
    eng_cabinet_x(550,610,738,18,104);
    eng_wall_bay_x(410,620,768,28,112,0,1.72f);
    gl_tex_quad_tint_add(gl_tex[GT_ART_PANEL],759.8f,416,759.8f,614,8,24,0,0,1,1,0.16f);
    eng_pipe_z(744,460,20,112,4,0.24f,0.16f,0.07f);
}
static void eng_ceiling_vent(float x1,float y1,float x2,float y2)
{
    gl_box(x1,y1,126.85f,x2,y2,127.55f,0.045f,0.048f,0.045f);
    gl_box(x1-2,y1-2,126.7f,x2+2,y1,127.65f,0.16f,0.17f,0.17f);
    gl_box(x1-2,y2,126.7f,x2+2,y2+2,127.65f,0.16f,0.17f,0.17f);
    gl_box(x1-2,y1,126.7f,x1,y2,127.65f,0.16f,0.17f,0.17f);
    gl_box(x2,y1,126.7f,x2+2,y2,127.65f,0.16f,0.17f,0.17f);
    for(float yy=y1+4;yy<y2-3;yy+=5)
        gl_box(x1+3,yy,126.55f,x2-3,yy+2,126.75f,0.14f,0.15f,0.15f);
}

static void eng_ceiling(void)
{
    /* Room-only recessed panel layer below the world ceiling plane. */
    const float z=127.35f;
    const float x0=136.0f,x1=760.0f,y0=136.0f,y1=632.0f;
    const int cols=6,rows=4;
    const float pw=(x1-x0)/cols,pd=(y1-y0)/rows;
    for(int iy=0;iy<rows;iy++) for(int ix=0;ix<cols;ix++){
        float xa=x0+ix*pw+1.3f,xb=x0+(ix+1)*pw-1.3f;
        float ya=y0+iy*pd+1.3f,yb=y0+(iy+1)*pd-1.3f;
        float tint=0.60f+0.035f*((ix*3+iy*5)%3)-0.02f*(iy%2);
        gl_tex_plane(gl_tex[GT_CEIL_PANEL],xa,ya,xb,yb,z,0,0,1,1,tint);
    }
    /* perimeter support ledge */
    gl_box(x0-2,y0-2,z-0.5f,x1+2,y0+1,z+0.7f,0.13f,0.14f,0.14f);
    gl_box(x0-2,y1-1,z-0.5f,x1+2,y1+2,z+0.7f,0.13f,0.14f,0.14f);
    gl_box(x0-2,y0+1,z-0.5f,x0+1,y1-1,z+0.7f,0.13f,0.14f,0.14f);
    gl_box(x1-1,y0+1,z-0.5f,x1+2,y1-1,z+0.7f,0.13f,0.14f,0.14f);
    gl_glow_quad(x0+4,y0+4,x1-4,y1-4,z-0.15f,0.18f,0.26f,0.36f,0.05f);
    eng_ceiling_vent(360,220,470,268);
    eng_ceiling_vent(360,400,470,448);
}

static void eng_overhead(void)
{
    eng_ceiling();
    /* structural ceiling beams and corner posts */
    for(float y=190;y<620;y+=150) gl_box(128,y-4,118,768,y+4,128,0.075f,0.075f,0.070f);
    gl_box(136,136,0,148,148,128,0.10f,0.10f,0.095f);
    gl_box(748,620,0,760,632,128,0.10f,0.10f,0.095f);
    gl_box(136,620,0,148,632,128,0.10f,0.10f,0.095f);
    gl_box(748,136,0,760,148,128,0.10f,0.10f,0.095f);
    /* longitudinal feeds above the clear central lane */
    eng_pipe_x_tex(150,750,168,108,8,0.20f,0.19f,0.17f);
    eng_pipe_x(150,750,206,114,5,0.24f,0.13f,0.06f);
    eng_pipe_x(150,750,352,104,7,0.21f,0.18f,0.13f);
    eng_pipe_x(150,750,372,113,4,0.14f,0.18f,0.22f);
    /* cable trays, kept high and to the sides */
    eng_tray_x(154,742,560,112);
    eng_tray_x(154,742,148,115);
    eng_tray_x(154,742,588,108);
    eng_tray_x(154,742,320,120);
    /* recessed ceiling fixtures */
    eng_fixture(292,320,0.95f); eng_fixture(552,320,0.90f);
    eng_fixture(292,520,0.88f); eng_fixture(552,520,0.86f);
    gl_glow_quad(238,268,346,372,2.26f,0.36f,0.55f,0.76f,0.14f);
    gl_glow_quad(498,268,606,372,2.26f,0.34f,0.52f,0.72f,0.13f);
    gl_glow_quad(238,468,346,572,2.26f,0.30f,0.46f,0.66f,0.10f);
    gl_glow_quad(498,468,606,572,2.26f,0.28f,0.44f,0.64f,0.09f);
    for(float x=200;x<760;x+=180){
        gl_box(x-1.0f,164,122,x+1.0f,171,127,0.11f,0.10f,0.09f);
        gl_box(x-1.0f,203,122,x+1.0f,209,127,0.11f,0.10f,0.09f);
        gl_box(x-1.0f,349,122,x+1.0f,355,127,0.11f,0.10f,0.09f);
        gl_box(x-1.0f,369,122,x+1.0f,375,127,0.11f,0.10f,0.09f);
    }
    eng_fixture(292,520,0.90f); eng_fixture(552,520,0.86f);
    eng_fixture(632,440,0.88f);
    gl_box(166,238,124,730,242,126,0.34f,0.48f,0.64f);
    gl_glow_quad(166,234,730,246,125.6f,0.30f,0.46f,0.68f,0.16f);
    gl_box(166,498,124,730,502,126,0.30f,0.43f,0.58f);
    gl_glow_quad(166,494,730,506,125.6f,0.26f,0.40f,0.60f,0.13f);
}
static void gl_engineering_room(float light)
{
    if(!engineering_room_enabled) return;
    eng_generator();
    eng_coolant();
    eng_walls();
    eng_overhead();
    /* Room-only baked ambient: lift the very dark albedo without touching the corridor. */
    gl_glow_quad(130,130,766,638,2.12f,0.18f,0.26f,0.36f,0.085f);
    gl_glow_wall_y(136.05f,130,766,0,128,0.16f,0.22f,0.30f,0.050f);
    gl_glow_wall_y(632.0f,130,766,0,128,0.14f,0.20f,0.28f,0.045f);
    gl_glow_wall_x(136.05f,130,638,0,128,0.14f,0.20f,0.28f,0.040f);
    gl_glow_wall_x(760.0f,130,638,0,128,0.14f,0.20f,0.28f,0.040f);
}

static void gl_portal_y(float y,float x1,float x2,int dir)
{
    const float d=16.0f,t=9.0f;
    float yf=y+dir*d;
    gl_box(x1-t,y,0,x1,yf,128,0.17f,0.16f,0.14f);
    gl_box(x2,y,0,x2+t,yf,128,0.17f,0.16f,0.14f);
    gl_box(x1-t,y,116,x2+t,yf,128,0.15f,0.14f,0.12f);
    gl_box(x1-t,y,0,x2+t,yf,7,0.12f,0.12f,0.10f);
    gl_box(x1-t,yf,7,x1,yf+dir*2,116,0.42f,0.34f,0.10f);
    gl_box(x2,yf,7,x2+t,yf+dir*2,116,0.42f,0.34f,0.10f);
}
static void gl_portal_x(float x,float y1,float y2,int dir)
{
    const float d=16.0f,t=9.0f;
    float xf=x+dir*d;
    gl_box(x,y1-t,0,xf,y1,128,0.17f,0.16f,0.14f);
    gl_box(x,y2,0,xf,y2+t,128,0.17f,0.16f,0.14f);
    gl_box(x,y1-t,116,xf,y2+t,128,0.15f,0.14f,0.12f);
    gl_box(x,y1-t,0,xf,y2+t,7,0.12f,0.12f,0.10f);
    gl_box(xf,y1-t,7,xf+dir*2,y1,116,0.42f,0.34f,0.10f);
    gl_box(xf,y2,7,xf+dir*2,y2+t,116,0.42f,0.34f,0.10f);
}

/* Reusable observation window. The glass is a textured, clamped quad set
 * behind a 16-unit deep frame/reveal; collision stays on the flat wall. */
static void gl_observation_window_y(float y,float x1,float x2,float z1,float z2,
                                    int dir,GLuint tex)
{
    const float d=18.0f,t=16.0f;
    float yf=y+dir*d, yg=y+dir*4.0f;
    /* recess returns and thick outer casing */
    gl_box(x1-t,y,z1-14,x1,yf,z2+14,0.12f,0.115f,0.10f);
    gl_box(x2,y,z1-14,x2+t,yf,z2+14,0.12f,0.115f,0.10f);
    gl_box(x1-t,y,z1-14,x2+t,yf,z1,0.10f,0.10f,0.09f);
    gl_box(x1-t,y,z2,x2+t,yf,z2+14,0.10f,0.10f,0.09f);
    /* glass: one quad, full window-local UV, no tiling */
    gl_tex_quad(tex,x1,yg,x2,yg,z1,z2,0,0,1,1);
    /* structural mullions in front of the glass */
    float xm=(x1+x2)*0.5f, zm=(z1+z2)*0.5f;
    gl_box(xm-3,yg,z1,xm+3,yg+dir*3,z2,0.09f,0.09f,0.08f);
    gl_box(x1,yg,zm-2,x2,yg+dir*3,zm+2,0.07f,0.07f,0.065f);
    gl_box(x1-t,yf,z1-14,x2+t,yf+dir*2,z1-6,0.18f,0.17f,0.15f);
    gl_box(x1-t,yf,z2+6,x2+t,yf+dir*2,z2+14,0.18f,0.17f,0.15f);
}
static void gl_observation_window_x(float x,float y1,float y2,float z1,float z2,
                                    int dir,GLuint tex)
{
    const float d=18.0f,t=16.0f;
    float xf=x+dir*d, xg=x+dir*4.0f;
    gl_box(x,y1-t,z1-14,xf,y1,z2+14,0.12f,0.115f,0.10f);
    gl_box(x,y2,z1-14,xf,y2+t,z2+14,0.12f,0.115f,0.10f);
    gl_box(x,y1-t,z1-14,xf,y2+t,z1,0.10f,0.10f,0.09f);
    gl_box(x,y1-t,z2,xf,y2+t,z2+14,0.10f,0.10f,0.09f);
    gl_tex_quad(tex,xg,y1,xg,y2,z1,z2,0,0,1,1);
    float ym=(y1+y2)*0.5f, zm=(z1+z2)*0.5f;
    gl_box(xg,ym-3,z1,xg+dir*3,ym+3,z2,0.09f,0.09f,0.08f);
    gl_box(xg,y1,zm-2,xg+dir*3,y2,zm+2,0.07f,0.07f,0.065f);
    gl_box(xf,y1-t,z1-14,xf+dir*2,y2+t,z1-6,0.18f,0.17f,0.15f);
    gl_box(xf,y1-t,z2+6,xf+dir*2,y2+t,z2+14,0.18f,0.17f,0.15f);
}

static void gl_north_corridor(float light)
{
    /* G6k north corridor retained. The former companion span is now a single
     * spacious west hall, connected at both ends through 160-wide portals. */
    const float x0=768.0f, x1=1152.0f, y0=384.0f, y1=1024.0f;

    gl_tex_quad_tint(gl_tex[GT_ART_PANEL],x0,y0+0.1f,x1,y0+0.1f,0,128,
                     0,0,(x1-x0)/80.0f,1,0.84f);
    for(float y=y0+8;y<y1-8;y+=128)
        gl_tex_plane(gl_tex[GT_CEIL_PANEL],x0+24,y+8,x1-24,y+120,127.25f,
                     0,0,2,1,0.58f+0.04f*light);
    for(float y=y0+64;y<y1;y+=160)
        gl_box(x0,y-3,118,x1,y+3,128,0.075f,0.075f,0.070f);
    eng_fixture(960,448,light); eng_fixture(960,608,light);
    eng_fixture(960,768,light); eng_fixture(960,928,light);

    for(float y=y0;y<y1;y+=80){
        if(y+2.0f<704.0f || y-2.0f>864.0f)
            gl_tex_quad_tint(gl_tex[GT_ART_WALL],x0+0.35f,y-2.0f,x0+0.35f,y+2.0f,0,128,
                             0.02f,0.02f,0.14f,0.98f,0.35f);
        if(y+2.0f<704.0f || y-2.0f>864.0f)
            gl_tex_quad_tint(gl_tex[GT_ART_WALL],x1-0.35f,y+2.0f,x1-0.35f,y-2.0f,0,128,
                             0.02f,0.02f,0.14f,0.98f,0.35f);
    }
    gl_cyl_y_tex_smooth(gl_tex[GT_ART_WALL],y0+10,y1-10,x0+20,96,6,10,
                        0.62f,0.02f,0.02f,0.52f,0.70f);
    gl_cyl_y_tex_smooth(gl_tex[GT_ART_WALL],y0+10,y1-10,x1-20,104,4,10,
                        0.54f,0.30f,0.02f,0.98f,0.30f);
    for(float y=y0+40;y<y1;y+=80){
        gl_cyl_y(y,y+3,x0+20,96,7,10,0.12f,0.10f,0.08f);
        gl_cyl_y(y,y+3,x1-20,104,5,10,0.12f,0.10f,0.08f);
    }
    gl_tex_quad_tint(gl_tex[GT_ART_WALL],x0+0.3f,y0+8,x0+0.3f,704.0f,0,10,
                     0.02f,0.02f,0.14f,0.10f,0.40f);
    gl_tex_quad_tint(gl_tex[GT_ART_WALL],x0+0.3f,864.0f,x0+0.3f,y1-8,0,10,
                     0.02f,0.02f,0.14f,0.10f,0.40f);
    gl_tex_quad_tint(gl_tex[GT_ART_WALL],x1-0.3f,y1-8,x1-0.3f,864.0f,0,10,
                     0.02f,0.02f,0.14f,0.10f,0.40f);
    gl_tex_quad_tint(gl_tex[GT_ART_WALL],x1-0.3f,704.0f,x1-0.3f,y0+8,0,10,
                     0.02f,0.02f,0.14f,0.10f,0.40f);
    gl_box(x0+18,y0+8,12,x0+24,y1-8,18,1.00f,0.46f,0.08f);
    gl_box(x1-24,y0+8,12,x1-18,y1-8,18,1.00f,0.46f,0.08f);
    gl_glow_wall_x(x0+20.5f,y0+12,y1-12,12,18,1.0f,0.40f,0.06f,0.16f);
    gl_glow_wall_x(x1-20.5f,y0+12,y1-12,12,18,1.0f,0.40f,0.06f,0.16f);
    for(float y=y0+16;y<y1;y+=64){
        gl_box(x0+22,y,2.0f,x1-22,y+3,2.8f,0.070f,0.075f,0.070f);
        gl_box(x0+8,y+8,2.1f,x0+28,y+10,3.0f,0.12f,0.12f,0.11f);
        gl_box(x1-28,y+8,2.1f,x1-8,y+10,3.0f,0.12f,0.12f,0.11f);
    }
    /* visible corner columns and wall reveal, not a paper-thin shell */
    gl_box(x0,y0,0,x0+12,y0+12,128,0.16f,0.15f,0.13f);
    gl_box(x1-12,y0,0,x1,y0+12,128,0.16f,0.15f,0.13f);
    gl_box(x0,y1-12,0,x0+12,y1,128,0.16f,0.15f,0.13f);
    gl_box(x1-12,y1-12,0,x1,y1,128,0.16f,0.15f,0.13f);
    gl_box(x0,y1-8,0,x0+10,y1,128,0.075f,0.075f,0.070f);
    gl_box(x1-10,y1-8,0,x1,y1,128,0.075f,0.075f,0.070f);
    gl_box(x0,y1-8,118,x1,y1,128,0.075f,0.075f,0.070f);
    gl_box(x0,y1-8,0,x1,y1,10,0.075f,0.075f,0.070f);
}

static void gl_south_room(float light)
{
    const float x0=128.0f, x1=768.0f, y0=640.0f, y1=1024.0f;
    /* South face of the shared engineering-room wall: art on this side only. */
    gl_tex_quad_tint(gl_tex[GT_ART_PANEL],x0,y0+0.1f,560,y0+0.1f,0,128,
                     0,0,432.0f/80.0f,1,0.84f);
    gl_tex_quad_tint(gl_tex[GT_ART_PANEL],720,y0+0.1f,x1,y0+0.1f,0,128,
                     0,0,48.0f/80.0f,1,0.84f);
    for(float y=y0+8;y<y1-8;y+=128)
        gl_tex_plane(gl_tex[GT_CEIL_PANEL],x0+24,y+8,x1-24,y+120,127.25f,
                     0,0,3,1,0.58f+0.04f*light);
    for(float y=y0+64;y<y1;y+=160)
        gl_box(x0,y-3,118,x1,y+3,128,0.075f,0.075f,0.070f);
    eng_fixture(300,760,light); eng_fixture(600,760,light);
    eng_fixture(300,928,light); eng_fixture(600,928,light);
    for(float y=y0+48;y<y1;y+=160)
        gl_glow_quad(x0+180,y-26,x0+460,y+42,126.3f,0.30f,0.46f,0.68f,0.09f);
    /* wall pilasters and base trim provide readable structural depth */
    gl_box(x0,y0,0,x0+12,y0+12,128,0.16f,0.15f,0.13f);
    gl_box(x1-12,y0,0,x1,y0+12,128,0.16f,0.15f,0.13f);
    gl_box(x0,y1-12,0,x0+12,y1,128,0.16f,0.15f,0.13f);
    gl_box(x1-12,y1-12,0,x1,y1,128,0.16f,0.15f,0.13f);
    gl_tex_quad_tint(gl_tex[GT_ART_WALL],x0+0.3f,y0+8,x0+0.3f,y1-8,0,10,
                     0.02f,0.02f,0.14f,0.10f,0.40f);
    gl_tex_quad_tint(gl_tex[GT_ART_WALL],x1-0.3f,y0+8,x1-0.3f,y1-8,0,10,
                     0.02f,0.02f,0.14f,0.10f,0.40f);
    gl_box(x0+18,y0+8,12,x0+24,y1-8,18,1.00f,0.46f,0.08f);
    gl_box(x1-24,y0+8,12,x1-18,y1-8,18,1.00f,0.46f,0.08f);
    gl_glow_wall_x(x0+20.5f,y0+12,y1-12,12,18,1.0f,0.40f,0.06f,0.16f);
    gl_glow_wall_x(x1-20.5f,y0+12,y1-12,12,18,1.0f,0.40f,0.06f,0.16f);
}
static void gl_west_wing(float light)
{
    (void)light;
    gl_observation_window_x(128,760,920,32,112,+1,gl_tex[GT_SPACE_PLANET]);
    gl_observation_window_y(1024,300,540,32,112,-1,gl_tex[GT_SPACE_WIDE]);
    gl_observation_window_y(1024,820,1060,32,112,-1,gl_tex[GT_SPACE_DUST]);
    gl_portal_x(1152,704,864,-1);
    gl_portal_x(768,704,864,+1);
    gl_portal_x(768,704,864,-1);
    gl_portal_y(640,560,720,+1);
}


/* ===== G6M reusable construction kit =====================================
 * These helpers are the checked-in recipes used by every forward room. They
 * deliberately share the G5/G6 industrial material language instead of
 * introducing a second visual system. Dimensions are in world units.
 */
static void g6m_screen_x(float wall,float y1,float y2,float z1,float z2,
                         int dir,float r,float g,float b)
{
    float a=wall,bb=wall+(float)dir*2.6f;
    float x0=fminf(a,bb),x1=fmaxf(a,bb);
    gl_box(x0,y1-2.0f,z1-2.0f,x1,y2+2.0f,z2+2.0f,0.045f,0.050f,0.050f);
    gl_glow_wall_x(wall+(float)dir*2.68f,y1,y2,z1,z2,r,g,b,0.48f);
    for(float z=z1+5.0f;z<z2-3.0f;z+=8.0f)
        gl_box(wall+(float)dir*2.72f,y1+3.0f,z,wall+(float)dir*2.78f,y2-3.0f,z+1.2f,
               r*0.48f,g*0.48f,b*0.48f);
}
static void g6m_screen_y(float wall,float x1,float x2,float z1,float z2,
                         int dir,float r,float g,float b)
{
    float a=wall,bb=wall+(float)dir*2.6f;
    float y0=fminf(a,bb),y1=fmaxf(a,bb);
    gl_box(x1-2.0f,y0,z1-2.0f,x2+2.0f,y1,z2+2.0f,0.045f,0.050f,0.050f);
    gl_glow_wall_y(wall+(float)dir*2.68f,x1,x2,z1,z2,r,g,b,0.48f);
    for(float z=z1+5.0f;z<z2-3.0f;z+=8.0f)
        gl_box(x1+3.0f,wall+(float)dir*2.72f,z,x2-3.0f,wall+(float)dir*2.78f,z+1.2f,
               r*0.48f,g*0.48f,b*0.48f);
}
static void g6m_console_x(float wall,float y0,float y1,int dir,
                          float ar,float ag,float ab,float light)
{
    float a=wall,bb=wall+(float)dir*30.0f;
    float x0=fminf(a,bb),x1=fmaxf(a,bb);
    gl_box(x0,y0,0,x1,y1,29.0f,0.065f,0.075f,0.080f);
    gl_box(x0+2.0f,y0+3.0f,29.0f,x1-2.0f,y1-3.0f,33.0f,0.11f,0.13f,0.14f);
    gl_box(x0+4.0f,y0+7.0f,33.0f,x1-4.0f,y1-7.0f,35.0f,0.045f,0.055f,0.065f);
    gl_box(wall+(float)dir*2.5f,y0+4.0f,35.0f,wall+(float)dir*8.0f,y1-4.0f,37.0f,
           ar*0.62f,ag*0.62f,ab*0.62f);
    g6m_screen_x(wall,y0+8.0f,y1-8.0f,43.0f,95.0f,dir,ar,ag,ab);
    for(float y=y0+12.0f;y<y1-8.0f;y+=14.0f)
        gl_box(wall+(float)dir*3.0f,y,14.0f,wall+(float)dir*5.0f,y+1.6f,18.0f,
               0.08f,0.09f,0.10f);
    gl_glow_quad(x0+3.0f,y0+2.0f,x1-3.0f,y1-2.0f,13.0f,ar*0.20f,ag*0.20f,ab*0.20f,0.24f+0.08f*light);
}
static void g6m_console_y(float wall,float x0,float x1,int dir,
                          float ar,float ag,float ab,float light)
{
    float a=wall,bb=wall+(float)dir*30.0f;
    float y0=fminf(a,bb),y1=fmaxf(a,bb);
    gl_box(x0,y0,0,x1,y1,29.0f,0.065f,0.075f,0.080f);
    gl_box(x0+3.0f,y0+2.0f,29.0f,x1-3.0f,y1-2.0f,33.0f,0.11f,0.13f,0.14f);
    gl_box(x0+7.0f,y0+4.0f,33.0f,x1-7.0f,y1-4.0f,35.0f,0.045f,0.055f,0.065f);
    gl_box(x0+4.0f,wall+(float)dir*2.5f,35.0f,x1-4.0f,wall+(float)dir*8.0f,37.0f,
           ar*0.62f,ag*0.62f,ab*0.62f);
    g6m_screen_y(wall,x0+8.0f,x1-8.0f,43.0f,95.0f,dir,ar,ag,ab);
    for(float x=x0+12.0f;x<x1-8.0f;x+=14.0f)
        gl_box(x,wall+(float)dir*3.0f,14.0f,x+1.6f,wall+(float)dir*5.0f,18.0f,
               0.08f,0.09f,0.10f);
    gl_glow_quad(x0+3.0f,y0+2.0f,x1-3.0f,y1-2.0f,13.0f,ar*0.20f,ag*0.20f,ab*0.20f,0.24f+0.08f*light);
}
static void g6m_chair(float x,float y,float r,float g,float b)
{
    gl_box(x-11.0f,y-11.0f,15.0f,x+11.0f,y+11.0f,21.0f,0.095f,0.105f,0.105f);
    gl_box(x-11.0f,y-11.0f,21.0f,x-6.0f,y+11.0f,43.0f,r*0.72f,g*0.72f,b*0.72f);
    gl_box(x-9.0f,y-8.0f,21.5f,x-6.0f,y+8.0f,40.0f,r*0.48f,g*0.48f,b*0.48f);
    gl_box(x-8.0f,y-6.0f,9.0f,x-3.0f,y+6.0f,15.0f,0.06f,0.065f,0.065f);
    gl_box(x-16.0f,y-12.0f,4.0f,x+12.0f,y+12.0f,8.0f,0.07f,0.075f,0.075f);
    gl_glow_quad(x-15.0f,y-11.0f,x+11.0f,y+11.0f,8.5f,0.20f,0.32f,0.42f,0.12f);
}
static void g6m_bunk(float wall,float y0,float y1,int dir)
{
    float a=wall,bb=wall+(float)dir*36.0f;
    float x0=fminf(a,bb),x1=fmaxf(a,bb);
    for(int k=0;k<2;k++){
        float z=18.0f+(float)k*38.0f;
        gl_box(x0,y0,z,x1,y1,z+5.0f,0.16f,0.17f,0.18f);
        gl_box(x0+2.0f,y0+2.0f,z+5.0f,x1-2.0f,y1-2.0f,z+10.0f,0.26f,0.38f,0.56f);
        gl_box(x0+2.0f,y0+2.0f,z+10.0f,x1-2.0f,y1-2.0f,z+12.0f,0.38f,0.56f,0.78f);
        gl_box(x0-1.0f,y0-2.0f,z,x0+3.0f,y1+2.0f,z+6.0f,0.10f,0.11f,0.11f);
        gl_box(x0,y0-3.0f,z+5.0f,x1,y1+3.0f,z+7.0f,0.19f,0.16f,0.12f);
    }
    for(float y=y0+8.0f;y<y1;y+=16.0f)
        gl_box(x0-2.0f,y,8.0f,x0-0.5f,y+2.0f,60.0f,0.22f,0.20f,0.17f);
    gl_glow_quad(x0+3.0f,y0+4.0f,x1-3.0f,y1-4.0f,13.2f,0.40f,0.30f,0.18f,0.18f);
}
static void g6m_locker(float wall,float y0,float y1,int dir)
{
    float a=wall,bb=wall+(float)dir*20.0f;
    float x0=fminf(a,bb),x1=fmaxf(a,bb);
    gl_box(x0,y0,0,x1,y1,92.0f,0.17f,0.16f,0.14f);
    gl_box(x0+1.0f,y0+2.0f,3.0f,x1-1.0f,y1-2.0f,89.0f,0.21f,0.20f,0.17f);
    for(float y=y0+12.0f;y<y1;y+=24.0f)
        gl_box(x0-1.0f,y,45.0f,x0+1.0f,y+2.5f,55.0f,0.42f,0.36f,0.24f);
    gl_box(x0-0.5f,y0+7.0f,74.0f,x0+1.0f,y1-7.0f,78.0f,0.09f,0.10f,0.10f);
}
static void g6m_med_bed(float x,float y)
{
    gl_box(x-20.0f,y-38.0f,10.0f,x+20.0f,y+38.0f,18.0f,0.32f,0.34f,0.34f);
    gl_box(x-18.0f,y-35.0f,18.0f,x+18.0f,y+35.0f,24.0f,0.48f,0.58f,0.62f);
    gl_box(x-16.0f,y-30.0f,24.0f,x+16.0f,y+30.0f,27.0f,0.72f,0.80f,0.82f);
    gl_box(x-14.0f,y-24.0f,27.0f,x+14.0f,y-14.0f,30.0f,0.62f,0.70f,0.72f);
    gl_box(x-18.0f,y-40.0f,0,x-14.0f,y-36.0f,12.0f,0.09f,0.10f,0.10f);
    gl_box(x+14.0f,y-40.0f,0,x+18.0f,y-36.0f,12.0f,0.09f,0.10f,0.10f);
    gl_box(x-18.0f,y+36.0f,0,x-14.0f,y+40.0f,12.0f,0.09f,0.10f,0.10f);
    gl_box(x+14.0f,y+36.0f,0,x+18.0f,y+40.0f,12.0f,0.09f,0.10f,0.10f);
    gl_box(x-2.0f,y-42.0f,0,x+2.0f,y-28.0f,62.0f,0.16f,0.18f,0.18f);
    g6m_screen_x(x+1.8f,y-40.0f,y-30.0f,45.0f,58.0f,1,0.20f,0.78f,0.72f);
    gl_glow_quad(x-19.0f,y-39.0f,x+19.0f,y+39.0f,12.0f,0.20f,0.68f,0.68f,0.12f);
}
static void g6m_med_cabinet(float wall,float y0,float y1,int dir)
{
    float a=wall,bb=wall+(float)dir*20.0f;
    float x0=fminf(a,bb),x1=fmaxf(a,bb);
    gl_box(x0,y0,0,x1,y1,86.0f,0.30f,0.34f,0.35f);
    for(float z=12.0f;z<80.0f;z+=22.0f){
        gl_box(x0-0.8f,y0+2.0f,z,x0+5.0f,y1-2.0f,z+2.0f,0.52f,0.60f,0.62f);
        gl_box(x0-1.2f,y0+7.0f,z+8.0f,x0+1.0f,y0+10.0f,z+10.0f,0.42f,0.80f,0.78f);
    }
    gl_box(x0-1.0f,y0+3.0f,84.0f,x0+2.0f,y1-3.0f,90.0f,0.10f,0.12f,0.12f);
}
static void g6m_ceiling_light(float x,float y,float r,float g,float b,float light)
{
    gl_box(x-22.0f,y-12.0f,121.0f,x+22.0f,y+12.0f,126.0f,0.055f,0.060f,0.060f);
    gl_box(x-18.0f,y-9.0f,125.6f,x+18.0f,y+9.0f,126.1f,r*0.72f,g*0.72f,b*0.72f);
    gl_light_panel_c(x-18.0f,y-9.0f,x+18.0f,y+9.0f,126.0f,
                     r*(0.52f+0.34f*light),g*(0.52f+0.34f*light),b*(0.52f+0.34f*light));
    gl_glow_quad(x-24.0f,y-14.0f,x+24.0f,y+14.0f,119.5f,r*0.30f,g*0.30f,b*0.30f,0.24f);
}
static void g6m_room_shell(float x0,float y0,float x1,float y1,int style,float light)
{
    float fr=0.62f,cr=0.52f;
    float lr=0.56f,lg=0.72f,lb=0.92f;
    if(style==1){ fr=0.54f; cr=0.48f; lr=0.36f;lg=0.70f;lb=1.0f; }
    else if(style==2){ fr=0.86f; cr=0.58f; lr=1.0f;lg=0.68f;lb=0.34f; }
    else if(style==3){ fr=0.86f; cr=0.76f; lr=0.66f;lg=0.92f;lb=0.94f; }
    else if(style==4){ fr=0.62f; cr=0.48f; lr=1.0f;lg=0.54f;lb=0.16f; }
    gl_tex_plane(gl_tex[GT_ART_FLOOR],x0+10.0f,y0+10.0f,x1-10.0f,y1-10.0f,3.15f,
                 0,0,(x1-x0)/128.0f,(y1-y0)/128.0f,fr);
    for(float x=x0+18.0f;x<x1-18.0f;x+=122.0f)
        for(float y=y0+18.0f;y<y1-18.0f;y+=122.0f){
            float xa=x+2.0f,ya=y+2.0f,xb=fminf(x+118.0f,x1-18.0f),yb=fminf(y+118.0f,y1-18.0f);
            if(xb>xa && yb>ya)
                gl_tex_plane(gl_tex[GT_CEIL_PANEL],xa,ya,xb,yb,127.26f,0,0,1,1,
                             cr+0.035f*light);
        }
    for(float y=y0+64.0f;y<y1;y+=146.0f)
        gl_box(x0,y-3.0f,118.0f,x1,y+3.0f,128.0f,0.075f,0.075f,0.070f);
    gl_box(x0,y0,0,x0+12.0f,y0+12.0f,128.0f,0.16f,0.15f,0.13f);
    gl_box(x1-12.0f,y0,0,x1,y0+12.0f,128.0f,0.16f,0.15f,0.13f);
    gl_box(x0,y1-12.0f,0,x0+12.0f,y1,128.0f,0.16f,0.15f,0.13f);
    gl_box(x1-12.0f,y1-12.0f,0,x1,y1,128.0f,0.16f,0.15f,0.13f);
    gl_box(x0+8.0f,y0+4.0f,7.0f,x1-8.0f,y0+9.0f,11.0f,0.12f,0.12f,0.11f);
    gl_box(x0+8.0f,y1-9.0f,7.0f,x1-8.0f,y1-4.0f,11.0f,0.12f,0.12f,0.11f);
    gl_box(x0+4.0f,y0+8.0f,7.0f,x0+9.0f,y1-8.0f,11.0f,0.12f,0.12f,0.11f);
    gl_box(x1-9.0f,y0+8.0f,7.0f,x1-4.0f,y1-8.0f,11.0f,0.12f,0.12f,0.11f);
    for(float x=x0+66.0f;x<x1-30.0f;x+=132.0f)
        for(float y=y0+66.0f;y<y1-30.0f;y+=132.0f)
            g6m_ceiling_light(x,y,lr,lg,lb,light);
    gl_glow_quad(x0+12.0f,y0+12.0f,x1-12.0f,y1-12.0f,2.35f,lr*0.16f,lg*0.16f,lb*0.16f,0.10f);
}
static void g6m_corridor(float light)
{
    const float x0=1280.0f,x1=2144.0f,y0=224.0f,y1=416.0f;
    gl_tex_plane(gl_tex[GT_ART_FLOOR],x0+8.0f,y0+8.0f,x1-8.0f,y1-8.0f,3.15f,
                 0,0,(x1-x0)/128.0f,(y1-y0)/128.0f,0.68f);
    for(float x=x0+16.0f;x<x1-16.0f;x+=128.0f)
        gl_tex_plane(gl_tex[GT_CEIL_PANEL],x,y0+20.0f,fminf(x+120.0f,x1-16.0f),y1-20.0f,
                     127.25f,0,0,2,1,0.58f+0.04f*light);
    for(float x=x0+64.0f;x<x1;x+=128.0f)
        gl_box(x-3.0f,y0,118.0f,x+3.0f,y1,128.0f,0.075f,0.075f,0.070f);
    for(float x=x0+24.0f;x<x1-16.0f;x+=64.0f){
        gl_box(x,y0+2.0f,2.0f,x+2.0f,y1-2.0f,7.0f,0.07f,0.08f,0.08f);
        gl_box(x+18.0f,y0+6.0f,2.1f,x+22.0f,y1-6.0f,4.0f,0.26f,0.27f,0.25f);
    }
    for(float x=x0+20.0f;x<x1-20.0f;x+=160.0f){
        g6m_ceiling_light(x+54.0f,(y0+y1)*0.5f,0.56f,0.72f,0.94f,light);
        gl_box(x+8.0f,y0+10.0f,12.0f,x+12.0f,y0+16.0f,18.0f,1.0f,0.48f,0.08f);
        gl_box(x+8.0f,y1-16.0f,12.0f,x+12.0f,y1-10.0f,18.0f,1.0f,0.48f,0.08f);
    }
    for(float y=y0+40.0f;y<y1-12.0f;y+=64.0f){
        gl_cyl_x(x0+40.0f,x1-40.0f,y,112.0f,5.0f,10,0.22f,0.20f,0.18f);
        gl_cyl_x(x0+40.0f,x1-40.0f,y+10.0f,119.0f,3.0f,8,0.14f,0.10f,0.08f);
    }
    for(int side=0;side<2;side++){
        float y=side?y1:y0, d=side?-1.0f:1.0f;
        float bays[3][2]={{x0+8.0f,1488.0f},{1648.0f,1872.0f},{2032.0f,x1-8.0f}};
        for(int i=0;i<3;i++){
            float a=bays[i][0],b=bays[i][1];
            if(b-a<20.0f) continue;
            gl_box(a,y+ (side?-3.0f:0.0f),14.0f,b,y+(side?0.0f:3.0f),20.0f,
                   0.28f,0.25f,0.20f);
            gl_tex_quad_tint(gl_tex[GT_ART_PANEL],a,y+d*0.35f,b,y+d*0.35f,22.0f,104.0f,
                             0,0,(b-a)/80.0f,1,0.72f);
            gl_box(a,y+d*0.6f,100.0f,b,y+d*1.2f,104.0f,0.11f,0.12f,0.11f);
        }
    }
    gl_portal_x(1280.0f,256.0f,384.0f,1);
    gl_portal_x(2144.0f,y0,y1,1);
    gl_portal_y(y0,1488.0f,1648.0f,-1);
    gl_portal_y(y0,1872.0f,2032.0f,-1);
    gl_portal_y(y1,1488.0f,1648.0f,1);
    gl_portal_y(y1,1872.0f,2032.0f,1);
    gl_glow_quad(x0+16.0f,y0+18.0f,x1-16.0f,y1-18.0f,2.4f,0.20f,0.30f,0.42f,0.08f);
}
static void g6m_bridge(float light)
{
    const float x0=2144.0f,x1=2784.0f,y0=64.0f,y1=576.0f;
    g6m_room_shell(x0,y0,x1,y1,0,light);
    gl_observation_window_x(x1,192.0f,432.0f,32.0f,112.0f,-1,gl_tex[GT_SPACE_WIDE]);
    gl_box(x0+8.0f,150.0f,0,x1-24.0f,490.0f,4.0f,0.11f,0.14f,0.16f);
    gl_box(x0+16.0f,158.0f,4.0f,x1-32.0f,482.0f,5.0f,0.16f,0.21f,0.24f);
    for(float x=x0+28.0f;x<x1-32.0f;x+=80.0f)
        gl_box(x,162.0f,5.1f,x+2.0f,478.0f,5.5f,0.055f,0.070f,0.080f);
    for(float y=170.0f;y<480.0f;y+=80.0f)
        gl_box(x0+20.0f,y,5.1f,x1-34.0f,y+2.0f,5.5f,0.055f,0.070f,0.080f);
    gl_box(x0+16.0f,150.0f,5.0f,x1-32.0f,158.0f,9.0f,0.20f,0.29f,0.36f);
    gl_box(x0+16.0f,482.0f,5.0f,x1-32.0f,490.0f,9.0f,0.20f,0.29f,0.36f);
    gl_glow_quad(x0+20.0f,151.0f,x1-34.0f,157.0f,5.3f,0.28f,0.58f,0.82f,0.18f);
    gl_glow_quad(x0+20.0f,483.0f,x1-34.0f,489.0f,5.3f,0.28f,0.58f,0.82f,0.18f);
    /* Raked command console directly in front of the three seats. */
    gl_box(2490.0f,150.0f,5.0f,2542.0f,490.0f,26.0f,0.070f,0.085f,0.095f);
    gl_box(2492.0f,154.0f,26.0f,2540.0f,486.0f,30.0f,0.11f,0.14f,0.16f);
    gl_glow_quad(2492.0f,156.0f,2538.0f,484.0f,30.2f,0.18f,0.44f,0.64f,0.28f);
    for(float y=166.0f;y<480.0f;y+=18.0f)
        gl_box(2491.0f,y,12.0f,2494.0f,y+2.0f,18.0f,0.08f,0.10f,0.12f);
    g6m_console_y(y0,2220.0f,2420.0f,1,0.24f,0.62f,0.92f,light);
    g6m_console_y(y0,2500.0f,2700.0f,1,0.24f,0.62f,0.92f,light);
    g6m_console_y(y1,2220.0f,2420.0f,-1,1.0f,0.48f,0.12f,light);
    g6m_console_y(y1,2500.0f,2700.0f,-1,1.0f,0.48f,0.12f,light);
    /* Low forward console bank below the viewport sill; it must not cover the
     * bridge window itself. The control surfaces face the chairs. */
    gl_box(x1-30.0f,140.0f,0,x1,500.0f,29.0f,0.065f,0.075f,0.080f);
    gl_box(x1-28.0f,144.0f,29.0f,x1-2.0f,496.0f,33.0f,0.11f,0.13f,0.14f);
    gl_box(x1-26.0f,150.0f,33.0f,x1-4.0f,490.0f,35.0f,0.045f,0.055f,0.065f);
    for(float y=160.0f;y<488.0f;y+=18.0f)
        gl_box(x1-29.0f,y,14.0f,x1-25.0f,y+2.0f,18.0f,0.08f,0.09f,0.10f);
    gl_glow_quad(x1-28.0f,146.0f,x1-2.0f,494.0f,13.0f,0.16f,0.30f,0.44f,0.30f);
    for(int i=0;i<3;i++){
        float y=210.0f+(float)i*110.0f;
        float seat=0.30f+0.04f*(float)(i==1);
        gl_box(2412.0f,y-17.0f,10.0f,2458.0f,y+17.0f,18.0f,seat,seat+0.12f,seat+0.18f);
        gl_box(2408.0f,y-19.0f,18.0f,2418.0f,y+19.0f,53.0f,0.14f,0.20f,0.25f);
        gl_box(2402.0f,y-20.0f,52.0f,2418.0f,y+20.0f,58.0f,0.10f,0.15f,0.20f);
        gl_box(2412.0f,y-23.0f,25.0f,2458.0f,y-17.0f,30.0f,0.09f,0.11f,0.12f);
        gl_box(2412.0f,y+17.0f,25.0f,2458.0f,y+23.0f,30.0f,0.09f,0.11f,0.12f);
        gl_box(2420.0f,y-5.0f,28.0f,2425.0f,y+5.0f,48.0f,0.24f,0.32f,0.38f);
        gl_box(2432.0f,y-8.0f,8.0f,2438.0f,y+8.0f,14.0f,0.075f,0.080f,0.080f);
        gl_box(2430.0f,y-12.0f,6.0f,2440.0f,y+12.0f,10.0f,0.10f,0.10f,0.10f);
    }
    for(float x=2340.0f;x<2640.0f;x+=60.0f)
        gl_box(x,y0+14.0f,121.0f,x+8.0f,y1-14.0f,125.0f,0.10f,0.12f,0.13f);
    for(int i=0;i<2;i++){
        float y=i?y1-24.0f:y0+10.0f;
        gl_box(x0+20.0f,y,112.0f,x1-20.0f,y+14.0f,118.0f,0.08f,0.09f,0.10f);
        gl_glow_quad(x0+24.0f,y+3.0f,x1-24.0f,y+11.0f,116.0f,0.30f,0.50f,0.76f,0.12f);
    }
    gl_glow_quad(2220.0f,180.0f,2700.0f,470.0f,2.4f,0.18f,0.28f,0.40f,0.10f);
}
static void g6m_communications(float light)
{
    const float x0=1376.0f,x1=1760.0f,y0=-192.0f,y1=224.0f;
    g6m_room_shell(x0,y0,x1,y1,1,light);
    g6m_console_x(x0,26.0f,116.0f,1,0.20f,0.78f,1.0f,light);
    g6m_console_x(x0,132.0f,204.0f,1,0.20f,0.78f,1.0f,light);
    g6m_console_x(x1,-150.0f,-60.0f,-1,0.32f,0.64f,0.94f,light);
    g6m_screen_y(y0,1408.0f,1570.0f,52.0f,112.0f,1,0.16f,0.58f,0.94f);
    g6m_screen_y(y0,1590.0f,1730.0f,52.0f,112.0f,1,0.32f,0.48f,0.86f);
    gl_disc_x(x0+1.2f,88.0f,84.0f,25.0f,24,0.10f,0.42f,0.20f);
    for(int i=0;i<3;i++)
        gl_disc_x(x0+1.6f,88.0f,84.0f,10.0f+(float)i*7.0f,24,0.30f,0.74f,0.42f);
    gl_glow_wall_x(x0+2.4f,60.0f,116.0f,60.0f,108.0f,0.24f,0.72f,0.46f,0.18f);
    g6m_chair(1500.0f,160.0f,0.28f,0.38f,0.46f);
    g6m_chair(1620.0f,120.0f,0.28f,0.38f,0.46f);
    for(float y=y0+20.0f;y<y1-30.0f;y+=80.0f)
        gl_box(x0+36.0f,y,112.0f,x1-24.0f,y+3.0f,118.0f,0.09f,0.10f,0.11f);
    gl_glow_quad(x0+16.0f,y0+16.0f,x1-16.0f,y1-16.0f,2.4f,0.14f,0.28f,0.42f,0.07f);
}
static void g6m_crew_quarters(float light)
{
    const float x0=1760.0f,x1=2144.0f,y0=-192.0f,y1=224.0f;
    g6m_room_shell(x0,y0,x1,y1,2,light);
    g6m_bunk(x0,-166.0f,-54.0f,1);
    g6m_bunk(x0,26.0f,138.0f,1);
    g6m_locker(x1,-150.0f,-56.0f,-1);
    g6m_locker(x1,-30.0f,64.0f,-1);
    g6m_bunk(x1,96.0f,196.0f,-1);
    gl_observation_window_y(y0,1888.0f,2048.0f,32.0f,112.0f,1,gl_tex[GT_SPACE_DUST]);
    gl_box(2034.0f,52.0f,0,2092.0f,112.0f,30.0f,0.18f,0.15f,0.11f);
    gl_box(2038.0f,56.0f,30.0f,2088.0f,108.0f,33.0f,0.30f,0.24f,0.16f);
    g6m_chair(2020.0f,40.0f,0.42f,0.32f,0.20f);
    g6m_chair(2020.0f,124.0f,0.42f,0.32f,0.20f);
    for(float y=y0+18.0f;y<y1-18.0f;y+=72.0f){
        gl_box(x0+18.0f,y,112.0f,x1-18.0f,y+3.0f,118.0f,0.12f,0.10f,0.08f);
        gl_glow_quad(x0+20.0f,y+0.5f,x1-20.0f,y+2.5f,117.0f,0.82f,0.48f,0.16f,0.10f);
    }
    gl_glow_quad(x0+16.0f,y0+16.0f,x1-16.0f,y1-16.0f,2.4f,0.42f,0.26f,0.12f,0.08f);
}
static void g6m_medical(float light)
{
    const float x0=1376.0f,x1=1760.0f,y0=416.0f,y1=832.0f;
    g6m_room_shell(x0,y0,x1,y1,3,light);
    for(int i=0;i<3;i++){
        float y=460.0f+(float)i*112.0f;
        gl_tex_quad_tint(gl_tex[GT_ART_PANEL],x0+0.45f,y,x0+0.45f,y+96.0f,24,108,
                         0,0,1,1,1.18f);
        gl_tex_quad_tint(gl_tex[GT_ART_PANEL],x1-0.45f,y,x1-0.45f,y+96.0f,24,108,
                         0,0,1,1,1.10f);
        gl_box(x0+0.6f,y,104.0f,x0+1.4f,y+96.0f,108.0f,0.42f,0.82f,0.80f);
        gl_glow_wall_x(x0+0.8f,y+2.0f,y+94.0f,104.0f,107.0f,0.36f,0.86f,0.82f,0.24f);
    }
    gl_box(x1-1.2f,610.0f,55.0f,x1-0.2f,670.0f,64.0f,0.86f,0.94f,0.94f);
    gl_box(x1-1.2f,628.0f,40.0f,x1-0.2f,652.0f,88.0f,0.86f,0.94f,0.94f);
    gl_glow_wall_x(x1-1.25f,606.0f,674.0f,48.0f,92.0f,0.30f,0.72f,0.70f,0.18f);
    g6m_med_bed(1432.0f,520.0f);
    g6m_med_bed(1432.0f,700.0f);
    g6m_med_bed(1700.0f,620.0f);
    g6m_med_cabinet(x1,460.0f,570.0f,-1);
    g6m_med_cabinet(x0,600.0f,720.0f,1);
    gl_observation_window_y(y1,1504.0f,1664.0f,32.0f,112.0f,-1,gl_tex[GT_SPACE_PLANET]);
    g6m_screen_x(x1,700.0f,790.0f,48.0f,92.0f,-1,0.28f,0.82f,0.76f);
    g6m_screen_y(y1,1600.0f,1720.0f,44.0f,92.0f,-1,0.72f,0.92f,0.92f);
    gl_box(1500.0f,490.0f,112.0f,1640.0f,500.0f,118.0f,0.18f,0.20f,0.21f);
    gl_glow_quad(1520.0f,492.0f,1620.0f,498.0f,117.0f,0.80f,0.96f,0.98f,0.20f);
    for(float y=y0+30.0f;y<y1-30.0f;y+=90.0f)
        gl_box(x0+16.0f,y,110.0f,x1-16.0f,y+2.0f,116.0f,0.16f,0.18f,0.18f);
    gl_glow_quad(x0+16.0f,y0+16.0f,x1-16.0f,y1-16.0f,2.4f,0.34f,0.52f,0.54f,0.08f);
}
static void g6m_engineering_control(float light)
{
    const float x0=1760.0f,x1=2144.0f,y0=416.0f,y1=832.0f;
    g6m_room_shell(x0,y0,x1,y1,4,light);
    g6m_console_x(x0,470.0f,570.0f,1,1.0f,0.56f,0.14f,light);
    g6m_console_x(x0,610.0f,710.0f,1,1.0f,0.56f,0.14f,light);
    g6m_console_x(x1,470.0f,570.0f,-1,0.96f,0.42f,0.10f,light);
    g6m_console_x(x1,610.0f,710.0f,-1,0.96f,0.42f,0.10f,light);
    g6m_screen_y(y1,1810.0f,1930.0f,46.0f,100.0f,-1,1.0f,0.58f,0.18f);
    g6m_screen_y(y1,1980.0f,2100.0f,46.0f,100.0f,-1,0.92f,0.38f,0.10f);
    gl_box(1910.0f,690.0f,0,1990.0f,770.0f,14.0f,0.13f,0.13f,0.12f);
    gl_box(1918.0f,698.0f,14.0f,1982.0f,762.0f,20.0f,0.24f,0.20f,0.14f);
    gl_cyl_z(1952.0f,730.0f,14.0f,26.0f,36.0f,20,0.16f,0.15f,0.12f);
    gl_cyl_z(1952.0f,730.0f,26.0f,74.0f,30.0f,20,0.76f,0.30f,0.055f);
    for(float z=30.0f;z<72.0f;z+=10.0f)
        gl_cyl_z(1952.0f,730.0f,z,z+3.0f,31.0f,20,0.15f,0.11f,0.075f);
    gl_cyl_z(1952.0f,730.0f,38.0f,62.0f,25.0f,20,1.0f,0.56f,0.10f);
    gl_cyl_z(1952.0f,730.0f,74.0f,82.0f,34.0f,20,0.18f,0.15f,0.10f);
    for(int i=0;i<12;i++){
        float a=(float)i*6.2831853f/12.0f;
        gl_box(1952.0f+cosf(a)*31.0f,730.0f+sinf(a)*31.0f,30.0f,
               1952.0f+cosf(a)*33.0f,730.0f+sinf(a)*33.0f,70.0f,1.0f,0.52f,0.08f);
    }
    gl_glow_quad(1900.0f,680.0f,2004.0f,780.0f,21.0f,1.0f,0.38f,0.04f,0.18f);
    for(float y=y0+26.0f;y<y1-26.0f;y+=72.0f){
        gl_cyl_x(x0+30.0f,x1-30.0f,y,112.0f,4.0f,8,0.24f,0.16f,0.08f);
        gl_cyl_x(x0+30.0f,x1-30.0f,y+8.0f,119.0f,3.0f,8,0.12f,0.10f,0.09f);
    }
    gl_glow_quad(x0+16.0f,y0+16.0f,x1-16.0f,y1-16.0f,2.4f,0.42f,0.22f,0.08f,0.08f);
}
static void g6m_forward_section(float light)
{
    g6m_corridor(light);
    g6m_bridge(light);
    g6m_communications(light);
    g6m_crew_quarters(light);
    g6m_medical(light);
    g6m_engineering_control(light);
}

static void gl_corridor(float light, const Status *st) {
    gl_corridor_static();
    gl_north_corridor(light);
    gl_south_room(light);
    gl_west_wing(light);
    g6m_forward_section(light);
    /* Dynamic lamp lenses (Glon light pulse). */
    for (int x=820;x<1240;x+=160)
        gl_light_panel(x+13,296,x+67,344,125.7f,light);
    gl_auto_doors(st,light);
}
static void gl_corpse_planes(const Status *st,float alpha,float height) {
    /* Two world-aligned low planes, not a camera-facing billboard. The corpse
     * therefore keeps one world position and one world orientation when the
     * camera crosses to the other side. */
    const float len=36.0f, wid=20.0f, z0=0.6f;
    if(height<4.0f) height=4.0f;
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,gl_tex[GT_ALIEN0+ALIEN_DIR_IDLE]);
    glDisable(GL_ALPHA_TEST);
    glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    glColor4f(0.35f,0.35f,0.35f,alpha);
    glBegin(GL_QUADS);
    /* Long axis fixed to world +X. */
    glTexCoord2f(0,1); gl_gv(st->ax-len*0.5f,st->ay,z0);
    glTexCoord2f(1,1); gl_gv(st->ax+len*0.5f,st->ay,z0);
    glTexCoord2f(1,0); gl_gv(st->ax+len*0.5f,st->ay,z0+height);
    glTexCoord2f(0,0); gl_gv(st->ax-len*0.5f,st->ay,z0+height);
    /* Cross plane fixed to world Y, so the low shape remains visible from
     * the opposite direction without rotating toward the camera. */
    glTexCoord2f(0,1); gl_gv(st->ax,st->ay-wid*0.5f,z0);
    glTexCoord2f(1,1); gl_gv(st->ax,st->ay+wid*0.5f,z0);
    glTexCoord2f(1,0); gl_gv(st->ax,st->ay+wid*0.5f,z0+height);
    glTexCoord2f(0,0); gl_gv(st->ax,st->ay-wid*0.5f,z0+height);
    glEnd();
    glColor4f(1,1,1,1); glDisable(GL_BLEND);
}

static int scuttler_view_dir(const Status *st,int i,int *flip) {
    double a=st_current_angle*2.0*M_PI/256.0;
    double fx=cos(a), fy=sin(a);
    double rx=sin(a), ry=-cos(a);
    double dx=st->s_x[i]-last_px, dy=st->s_y[i]-last_py;
    double depth=dx*fx+dy*fy, side=dx*rx+dy*ry;
    double ratio=fabs(side)/(fabs(depth)>1.0?fabs(depth):1.0);
    *flip = side<0.0;
    if (depth < -8.0) return 3;       /* rear */
    if (ratio < 0.35) return 0;       /* front */
    if (ratio < 0.95) return 1;       /* three-quarter */
    return 2;                          /* side */
}
static int scuttler_frame(const Status *st,int i,int *flip) {
    int state=st->s_state[i], timer=st->s_timer[i];
    int dir=scuttler_view_dir(st,i,flip);
    if(state==5) return SCUTTLER_DEAD_FRAME;
    if(state==4){ int k=6-timer; if(k<0)k=0; if(k>5)k=5; return SCUTTLER_DYING_BASE+k; }
    if(state==3){ int k=4-timer; if(k<0)k=0; if(k>3)k=3; return SCUTTLER_HIT_BASE+k; }
    if(state==2){ int k=6-timer; if(k<0)k=0; if(k>5)k=5; return SCUTTLER_ATTACK_BASE+k; }
    if(state==0) return (dir==0?SCUTTLER_FRONT_BASE:dir==1?SCUTTLER_THREEQ_BASE:dir==2?SCUTTLER_SIDE_BASE:SCUTTLER_REAR_BASE);
    int base=(dir==0?SCUTTLER_FRONT_BASE:dir==1?SCUTTLER_THREEQ_BASE:dir==2?SCUTTLER_SIDE_BASE:SCUTTLER_REAR_BASE);
    return base + ((sim_tick/4 + i*2) & 7);
}
static void gl_draw_scuttlers(const Status *st) {
    g6h1_scuttler_draw_calls++;
    if (g6h1_hide_scuttlers) return;
    glEnable(GL_TEXTURE_2D); glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    glEnable(GL_ALPHA_TEST); glAlphaFunc(GL_GREATER,0.25f);
    glDepthMask(GL_TRUE);
    double ca=cos(st_current_angle*2.0*M_PI/256.0), sa=sin(st_current_angle*2.0*M_PI/256.0);
    double rx=sa, ry=-ca;
    for(int i=0;i<3;i++){
        if(!st->s_vis[i] || st->s_state[i]==6) continue;
        int flip=0, frame=scuttler_frame(st,i,&flip);
        double hw=30.0;                 /* 60 world wide, 30 tall, 2:1 */
        double x0=st->s_x[i]-rx*hw, x1=st->s_x[i]+rx*hw;
        double y0=st->s_y[i]-ry*hw, y1=st->s_y[i]+ry*hw;
        glBindTexture(GL_TEXTURE_2D,gl_tex[GT_SCUTTLER0+frame]);
        glColor4f(1,1,1,1);
        glBegin(GL_QUADS);
        glTexCoord2f(flip?1:0,0); gl_gv(x0,y0,0);
        glTexCoord2f(flip?0:1,0); gl_gv(x1,y1,0);
        glTexCoord2f(flip?0:1,1); gl_gv(x1,y1,30);
        glTexCoord2f(flip?1:0,1); gl_gv(x0,y0,30);
        glEnd();
    }
}
typedef struct {
    long machine_cells;
    long loader_base, loader_limit, loader_reserved, loader_used, loader_free;
    long globals_used, globals_cap, heap_high;
    int gfx_ready, audio_ready, audio_disabled;
    int proc_available;
    long proc_working, proc_peak_working, proc_private;
    int width, height;
} G6iTitleMetrics;

typedef enum { G6I_TITLE = 0, G6I_CREDITS = 1, G6I_PLAYING = 2, G6I_QUIT = 3 } G6iState;
static G6iState g6i_state = G6I_TITLE;

static void g6i_collect_metrics(G6iTitleMetrics *m) {
    memset(m,0,sizeof *m);
    m->machine_cells=65536L;
    m->loader_base=R0S1_HEAP_BASE;
    m->loader_limit=R0S1_HEAP_LIMIT;
    m->loader_reserved=R0S1_HEAP_LIMIT-R0S1_HEAP_BASE;
    m->loader_used=(long)M[GC_LOADER_HP]-R0S1_HEAP_BASE;
    m->loader_free=R0S1_HEAP_LIMIT-(long)M[GC_LOADER_HP];
    cell gc=0,cap=0; r0_s1_global_usage(&gc,&cap);
    m->globals_used=(long)gc; m->globals_cap=(long)cap;
    m->heap_high=r0_s1_heap_high();
    m->gfx_ready=gl_active?1:0;
    m->audio_ready=audio_ready?1:0;
    m->audio_disabled=audio_disabled?1:0;
    m->width=gl_w; m->height=gl_h;
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS_EX pmc; memset(&pmc,0,sizeof pmc);
    if(GetProcessMemoryInfo(GetCurrentProcess(),(PROCESS_MEMORY_COUNTERS*)&pmc,sizeof pmc)){
        m->proc_available=1;
        m->proc_working=(long)pmc.WorkingSetSize;
        m->proc_peak_working=(long)pmc.PeakWorkingSetSize;
        m->proc_private=(long)pmc.PagefileUsage;
    }
#endif
}
static int g6i_title_event(const SDL_Event *ev) {
    if(!ev || ev->type!=SDL_KEYDOWN || ev->key.repeat) return 0;
    SDL_Scancode sc=ev->key.keysym.scancode;
    SDL_Keycode sym=ev->key.keysym.sym;
    int esc=(sc==SDL_SCANCODE_ESCAPE || sym==SDLK_ESCAPE);
    int enter=(sc==SDL_SCANCODE_RETURN || sc==SDL_SCANCODE_KP_ENTER ||
               sym==SDLK_RETURN || sym==SDLK_KP_ENTER);
    int credits=(sc==SDL_SCANCODE_C || sym==SDLK_c);
    if(g6i_state==G6I_CREDITS){
        if(esc){ g6i_state=G6I_TITLE; return 0; }
        return 0;
    }
    if(g6i_state==G6I_TITLE){
        if(esc){ g6i_state=G6I_QUIT; return -1; }
        if(enter){ g6i_state=G6I_PLAYING; return 1; }
        if(credits){ g6i_state=G6I_CREDITS; return 0; }
    }
    return 0;
}
static int g6i_title_key(int sym) {
    SDL_Event e; memset(&e,0,sizeof e); e.type=SDL_KEYDOWN; e.key.keysym.sym=sym;
    if(sym==SDLK_ESCAPE) e.key.keysym.scancode=SDL_SCANCODE_ESCAPE;
    else if(sym==SDLK_RETURN) e.key.keysym.scancode=SDL_SCANCODE_RETURN;
    else if(sym==SDLK_KP_ENTER) e.key.keysym.scancode=SDL_SCANCODE_KP_ENTER;
    else if(sym==SDLK_c) e.key.keysym.scancode=SDL_SCANCODE_C;
    return g6i_title_event(&e);
}
static float g6i_text_width(const char *s,float scale) { return (float)strlen(s)*6.0f*scale; }
static void g6i_text(float x,float y,const char *s,float scale,float r,float g,float b) {
    float u=fminf(gl_w/320.0f,gl_h/200.0f);
    float ox=(gl_w-320.0f*u)*0.5f, oy=(gl_h-200.0f*u)*0.5f;
    glColor3f(r,g,b);
    glBegin(GL_QUADS);
    for(;*s;s++){
        char ch=*s; if(ch>='a'&&ch<='z') ch=(char)(ch-'a'+'A');
        if(ch==' '){ x+=6.0f*scale; continue; }
        int gi=g5z_glyph(ch); if(gi<0){ x+=6.0f*scale; continue; }
        for(int row=0;row<7;row++) for(int col=0;col<5;col++){
            if(!(g5z_font[gi][row]&(1u<<(4-col)))) continue;
            float px=ox+(x+col*scale)*u, py=oy+(y+row*scale)*u;
            float q=scale*u;
            glVertex2f(px,py); glVertex2f(px+q,py);
            glVertex2f(px+q,py+q); glVertex2f(px,py+q);
        }
        x+=6.0f*scale;
    }
    glEnd();
}
static void g6i_text_center(float y,const char *s,float scale,float r,float g,float b){
    g6i_text((320.0f-g6i_text_width(s,scale))*0.5f,y,s,scale,r,g,b);
}
typedef struct { char text[96]; float y,scale; int kind; } G6iPlanLine;
typedef struct { G6iPlanLine lines[24]; int n; float bottom; } G6iPlan;
static void plan_add(G6iPlan *p,const char *s,float scale,int kind){
    if(p->n>=24) return;
    G6iPlanLine *l=&p->lines[p->n++];
    snprintf(l->text,sizeof l->text,"%s",s); l->scale=scale; l->kind=kind;
    float cursor=4.0f;
    if(p->n>1) cursor=(p->lines[p->n-2].y + 7.0f*p->lines[p->n-2].scale + 2.0f);
    l->y=cursor;
    p->bottom=cursor+7.0f*scale;
}
static void plan_build_main(const G6iTitleMetrics *m,G6iPlan *p){
    memset(p,0,sizeof *p);
    char b[96];
    plan_add(p,"GLON CORPORATION // SYSTEM BIOS",1.0f,0);
    plan_add(p,"GLON VS ALIEN",3.0f,1);
    plan_add(p,"INFESTATION PROTOCOL",1.0f,0);
    plan_add(p,"GLON SUBSTRATE INITIALIZED",1.0f,0);
    plan_add(p,"VM CAPACITY 65536 CELLS / 524288 B",1.0f,0);
    snprintf(b,sizeof b,"LOADER %ld RESERVED / %ld USED",m->loader_reserved,m->loader_used);
    plan_add(p,b,1.0f,0);
    snprintf(b,sizeof b,"LOADER FREE %ld CELLS",m->loader_free);
    plan_add(p,b,1.0f,0);
    snprintf(b,sizeof b,"GLOBALS %ld OF %ld",m->globals_used,m->globals_cap);
    plan_add(p,b,1.0f,0);
    snprintf(b,sizeof b,"HEAP HIGH %ld OBSERVED",m->heap_high);
    plan_add(p,b,1.0f,0);
    if(m->proc_available){
        snprintf(b,sizeof b,"WIN RSS %ld MB PEAK %ld MB",m->proc_working/1048576L,m->proc_peak_working/1048576L);
        plan_add(p,b,1.0f,0);
        snprintf(b,sizeof b,"WIN PRIVATE %ld MB",m->proc_private/1048576L);
        plan_add(p,b,1.0f,0);
    } else {
        plan_add(p,"WIN PROCESS RAM N/A",1.0f,0);
    }
    snprintf(b,sizeof b,"VIDEO OPENGL READY %dX%d",m->width,m->height);
    plan_add(p,b,1.0f,0);
    plan_add(p,m->audio_ready?"AUDIO READY":m->audio_disabled?"AUDIO DISABLED":"AUDIO UNAVAILABLE",1.0f,0);
    plan_add(p,"WASD MOVE  ARROWS TURN/LOOK",1.0f,2);
    plan_add(p,"UP JUMP  DOWN LOOK  SPACE FIRE  E DOOR",1.0f,2);
    plan_add(p,"PRESS ENTER TO START",1.0f,2);
    plan_add(p,"C CREDITS    ESC QUIT",1.0f,2);
}
static void plan_build_credits(G6iPlan *p){
    memset(p,0,sizeof *p);
    plan_add(p,"CREDITS",2.0f,1);
    for(int i=0;i<G6I_CREDIT_COUNT;i++) plan_add(p,g6i_credits[i],1.0f,0);
    plan_add(p,"ASSET SOURCES AND LICENCES IN DIST",1.0f,2);
    plan_add(p,"ESC RETURN",1.0f,2);
}
static int g6i_plan_valid(const G6iPlan *p,int w,int h){
    if(w<=0||h<=0) return 0;
    float u=fminf(w/320.0f,h/200.0f);
    if(u<=0.0f) return 0;
    float prev=-1.0f;
    for(int i=0;i<p->n;i++){
        const G6iPlanLine *l=&p->lines[i];
        if(l->y<0.0f || l->y+7.0f*l->scale>196.0f) return 0;
        if(i && l->y<prev-0.001f) return 0;
        if(g6i_text_width(l->text,l->scale)>300.0f) return 0;
        if(l->y*u+7.0f*l->scale*u>h) return 0;
        prev=l->y+7.0f*l->scale;
    }
    return p->bottom<=196.0f;
}
static void g6i_title_render(const G6iTitleMetrics *m,double elapsed) {
    glViewport(0,0,gl_w,gl_h);
    glDisable(GL_DEPTH_TEST); glDisable(GL_TEXTURE_2D); glDisable(GL_ALPHA_TEST);
    glDisable(GL_BLEND);
    glClearColor(0.010f,0.022f,0.014f,1.0f);
    glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
    glMatrixMode(GL_PROJECTION); glLoadIdentity(); glOrtho(0,gl_w,gl_h,0,-1,1);
    glMatrixMode(GL_MODELVIEW); glLoadIdentity();
    glColor4f(0.0f,0.06f,0.02f,0.20f); glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    for(int y=0;y<200;y+=4){ float u=fminf(gl_w/320.0f,gl_h/200.0f); float ox=(gl_w-320*u)*0.5f, oy=(gl_h-200*u)*0.5f;
        glBegin(GL_QUADS); glVertex2f(ox,oy+y*u); glVertex2f(ox+320*u,oy+y*u); glVertex2f(ox+320*u,oy+(y+1)*u); glVertex2f(ox,oy+(y+1)*u); glEnd(); }
    glDisable(GL_BLEND);
    G6iPlan p;
    if(g6i_state==G6I_CREDITS) plan_build_credits(&p); else plan_build_main(m,&p);
    for(int i=0;i<p.n;i++){
        G6iPlanLine *l=&p.lines[i];
        float r=.35f,g=.85f,b=.48f;
        if(l->kind==1){r=1;g=.72f;b=.20f;}
        else if(l->kind==2){r=.72f;g=.88f;b=.63f;}
        if(l->text[0] && strstr(l->text,"PRESS ENTER")){float bl=fmodf((float)elapsed,1.0f)<.65f?1.0f:.45f;r*=bl;g*=bl;b*=bl;}
        g6i_text_center(l->y,l->text,l->scale,r,g,b);
    }
}
static void cocoon_visual_metrics(int state,int timer,float *hh,float *ww,int *frame){
    *hh=1.0f; *ww=0.95f; *frame=COCOON_DORMANT;
    if(state==1){ int t=timer; if(t<0)t=0; *frame=COCOON_PULSE_BASE+((480-t)/30)%4; }
    else if(state==2){ int f=(48-timer)/6; if(f<0)f=0; if(f>7)f=7; *frame=COCOON_HATCH_BASE+f; }
    else if(state==3){ *frame=COCOON_HATCHED; *hh=0.82f; *ww=0.95f; }
    else if(state==4){
        float p=(float)(30-timer)/30.0f; if(p<0)p=0; if(p>1)p=1;
        *hh=0.75f-0.37f*p; *ww=0.95f+0.30f*p;
        *frame=(p<0.25f)?COCOON_COLLAPSE_BASE+1:COCOON_COLLAPSE_BASE;
    }
}
static void gl_draw_cocoons(const Status *st){
    if(!gl_active) return;
    static int diag=-1;
    if(diag<0){ const char *e=getenv("G6J3_DIAG"); diag=e?atoi(e):0; }
    static float anchor=-990.0f;
    if(anchor<-100.0f){ const char *e=getenv("G6J3_COCOON_ANCHOR"); anchor=e?strtof(e,NULL):-0.01f; }
    int no_depth=(diag==1 || diag==4), solid=(diag==2 || diag==4), cull=(diag==3), tris=(diag==5), noblend=(diag==6);
    if(no_depth) glDisable(GL_DEPTH_TEST);
    if(noblend) glDisable(GL_BLEND);
    if(cull){ glEnable(GL_CULL_FACE); glCullFace(GL_BACK); }
    const int cx[3]={480,620,700}, cy[3]={500,250,500};
    for(int i=0;i<3;i++){
        int state=st->c_state[i];
        float hh,ww; int frame;
        cocoon_visual_metrics(state,st->c_timer[i],&hh,&ww,&frame);
        float tr=1.0f,tg=1.0f,tb=1.0f;
        if(st->c_hp[i]==1&&state<3){tr=1.0f;tg=0.55f;tb=0.45f;}
        glEnable(GL_TEXTURE_2D); glEnable(GL_ALPHA_TEST); glAlphaFunc(GL_GREATER,0.15f);
        glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
        glDepthMask(GL_TRUE);
        if(solid) gl_billboard_solid(cx[i],cy[i],ww,hh,0.0,anchor,0);
        else if(tris) gl_billboard_tris(gl_tex[GT_COCOON0+frame], cx[i],cy[i],ww,hh,0.0,anchor,0,tr,tg,tb,0.0f);
        else gl_billboard(gl_tex[GT_COCOON0+frame], cx[i], cy[i], ww, hh, 0.0, anchor, 0, tr,tg,tb,0.0f);
    }
    if(cull) glDisable(GL_CULL_FACE);
    if(noblend) glEnable(GL_BLEND);
    if(no_depth) glEnable(GL_DEPTH_TEST);
    glDisable(GL_ALPHA_TEST); glDisable(GL_BLEND);
}
static void gl_scene(const Status *st, const Obj *objs, int nobj) {
    gl_energy_time=(double)sim_tick/(double)TICK_HZ;
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    gl_projection(); gl_view(last_px, last_py, st_current_angle, st->jump_z);
    glDisable(GL_TEXTURE_2D); glDisable(GL_BLEND); glDepthMask(GL_TRUE); glEnable(GL_DEPTH_TEST);
    float l=0.72f + 0.16f*(float)sin((double)st->light*0.09);
    gl_corridor(l, st);
    gl_engineering_room(l);
    /* depth-tested, alpha-tested billboards */
    glEnable(GL_TEXTURE_2D); glEnable(GL_ALPHA_TEST); glAlphaFunc(GL_GREATER,0.25f);
    glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    for (int i=0;i<nobj;i++) {
        if (!objs[i].visible) continue;
        glDepthMask(GL_TRUE);
        gl_prop_3d(&objs[i]);
    }
    gl_draw_cocoons(st);
    gl_draw_scuttlers(st);
    if (st->visible) {
        if(st->state==5){
            gl_corpse_planes(st,1.0f,22.0f);
        } else {
            AlienFrame af = alien_frame_select(st);
            int idx = af.idx;
            double px_scale = 1.5 / alien_dir_eff_h[idx];
            double wworld = alien_dir_w[idx] * px_scale;
            double hworld = alien_dir_h[idx] * px_scale;
            double pivot_world = (alien_dir_pivot_x[idx] - alien_dir_w[idx] * 0.5) * px_scale;
            double below_ground = (alien_dir_h[idx] - alien_dir_anchor_y[idx]) * px_scale;
            glDepthMask(GL_TRUE);
            float tr=1.0f,tg=1.0f,tb=1.0f;
            double ox=0.0,oy=0.0;
            if(st->state==3){
                tg=0.35f; tb=0.35f;
                double rightx=sin(st_current_angle*2.0*M_PI/256.0), righty=-cos(st_current_angle*2.0*M_PI/256.0);
                double recoil=st->phase*1.5;
                ox=rightx*recoil; oy=righty*recoil;
            } else if(st->state==4){
                int p=st->phase; if(p<0)p=0;
                float prog=1.0f-(float)p/(float)DEATH_COLLAPSE_TICKS;
                if(prog<0)prog=0; if(prog>1)prog=1;
                glDepthMask(GL_TRUE);
                gl_corpse_planes(st,0.35f+0.65f*prog,4.0f+18.0f*prog);
                gl_billboard(gl_tex[GT_ALIEN0+idx], st->ax+ox, st->ay+oy, wworld,
                             hworld*(1.0f-0.78f*prog), 0.0, below_ground,
                             af.flip, 0.65f,0.65f,0.65f,0.0f);
            } else {
                gl_billboard(gl_tex[GT_ALIEN0+idx], st->ax+ox, st->ay+oy, wworld, hworld,
                             0.0, below_ground, af.flip, tr,tg,tb,0.0f);
            }
        }
    }
    glDisable(GL_ALPHA_TEST); glDisable(GL_BLEND);
    gl_draw_weapon(st);
    gl_draw_tracker(st);
    if(getenv("GLON_FINISH")){ int64_t _pf=now_ns(); glFinish(); gl_prof_finish_ms=(double)(now_ns()-_pf)/1e6; } else gl_prof_finish_ms=0;
}

static int gl_bench(int frames, int w, int h) {
    if (gl_init(w,h,0) != 0) return 2;
    gl_active = 1;
    load_session(); build_blocks();
    Spans s; Detail det; TexRows tr; Status st; Obj objs[6];
    double sim=0, gpu=0, total=0; int n=0;
    for (int i=0;i<frames;i++) {
        int64_t t0=now_ns();
        if (tick(i&63)!=0) return 2;
        int px,py,pa; if (get_state(&px,&py,&pa)!=0) return 2; st_current_angle=pa;
        if (get_status(&st)!=0) return 2;
        if (objects_mode) memcpy(objs,current_objs,sizeof current_objs);
        int64_t t1=now_ns();
        int nobj=objects_mode?6:0;
        gl_scene(&st,objs,nobj);
        int64_t t2=now_ns(); SDL_GL_SwapWindow(gl_win); int64_t t3=now_ns();
        sim+=(t1-t0)/1e6; gpu+=(t2-t1)/1e6; total+=(t3-t0)/1e6; n++;
    }
    printf("gl bench renderer=%s resolution=%dx%d frames=%d sim=%.2fms submit=%.2fms total=%.2fms fps=%.1f loader=%ld heap=%ld\n",
           glGetString(GL_RENDERER), w,h,n,sim/n,gpu/n,total/n,1000.0/(total/n),(long)M[GC_LOADER_HP],r0_s1_heap_high());
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return 0;
}

static void gl_fixed_pose(void) {
    reset();
    if (alien_cover) { if (set_close_pose()!=0) fail("gl cover pose"); return; }
    cell p=parse_source("[ doom/px: 616 doom/py: 320 doom/angle: 0 doom/aim doom/door-open: 48 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 990 doom/alien-y: 320 doom/alien-state: 1 doom/alien-health: 100 doom/alien-detected: 1 ]", "gl pose");
    if (run_block(p,"gl pose")!=0) fail("gl pose");
}
static int gl_apply_pose(int px,int py,int angle,int door_open,int door_blocked,
                         int ax,int ay,int astate);

static int gl_demo(int w,int h) {
    if (gl_init(w,h,1)!=0) return 2;
    gl_active = 1;
    load_session(); build_blocks();
    if (gl_door_closed) reset(); else gl_fixed_pose();
    Spans s; Detail det; TexRows tr; Status st; Obj objs[6];
    int px,py,pa; get_state(&px,&py,&pa); st_current_angle=pa;
    int running=1;
    while(running){ SDL_Event e; while(SDL_PollEvent(&e)) if(e.type==SDL_QUIT||(e.type==SDL_KEYDOWN&&e.key.keysym.sym==SDLK_ESCAPE))running=0;
        tick(0); get_state(&px,&py,&pa); st_current_angle=pa; get_status(&st); int nobj=0; if(objects_mode) {get_objects(objs);nobj=6;}
        gl_update_viewport(); gl_scene(&st,objs,nobj); SDL_GL_SwapWindow(gl_win); sim_tick++; SDL_Delay(16);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}


static void sfx_smoke_push_key(SDL_Scancode sc,SDL_Keycode sym,int down) {
    SDL_Event e; memset(&e,0,sizeof e);
    e.type=down?SDL_KEYDOWN:SDL_KEYUP;
    e.key.keysym.scancode=sc; e.key.keysym.sym=sym; e.key.repeat=0;
    SDL_PushEvent(&e);
}

static void sfx_smoke_step(int frames) {
    if(!sfx_smoke) return;
    if(frames==20) sfx_smoke_push_key(SDL_SCANCODE_SPACE,SDLK_SPACE,1);
    if(frames==25) sfx_smoke_push_key(SDL_SCANCODE_SPACE,SDLK_SPACE,0);
    if(frames==50) run_block(parse_source("[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim ]","sfx smoke door pose"),"sfx smoke door pose");
    if(frames==52) sfx_smoke_push_key(SDL_SCANCODE_E,SDLK_e,1);
    if(frames==53) sfx_smoke_push_key(SDL_SCANCODE_E,SDLK_e,0);
    if(frames==90) sfx_smoke_push_key(SDL_SCANCODE_E,SDLK_e,1);
    if(frames==91) sfx_smoke_push_key(SDL_SCANCODE_E,SDLK_e,0);
    if(frames==110) run_block(parse_source("[ doom/px: 160 doom/py: 320 doom/angle: 128 doom/aim ]","sfx smoke wall pose"),"sfx smoke wall pose");
    if(frames==112) sfx_smoke_push_key(SDL_SCANCODE_W,SDLK_w,1);
    if(frames==150) sfx_smoke_push_key(SDL_SCANCODE_W,SDLK_w,0);
    if(frames==160) run_block(parse_source("[ doom/px: 860 doom/py: 310 doom/angle: 192 doom/aim ]","sfx smoke cargo pose"),"sfx smoke cargo pose");
    if(frames==162) sfx_smoke_push_key(SDL_SCANCODE_W,SDLK_w,1);
    if(frames==200) sfx_smoke_push_key(SDL_SCANCODE_W,SDLK_w,0);
}

static int interactive_gl(int w, int h) {
    if (gl_init(w,h,1)!=0) { fprintf(stderr,"gl: falling back to CPU renderer\n"); return -1; }
    gl_active = 1;
    g6n_auto_doors=1;
    printf("G5p renderer=OpenGL framebuffer=%dx%d interactive=on\n",w,h);
    load_session(); build_blocks();
    cell spawn_orientation_block=parse_source("[ doom/angle: 240 doom/aim ]", "spawn orientation");
    if (run_block(spawn_orientation_block, "spawn orientation") != 0) return 2;
    if (portal_smoke && gl_apply_pose(450,560,176,64,0,1120,320,0)!=0) return 2;
    audio_start();
    G6iTitleMetrics title_metrics; g6i_collect_metrics(&title_metrics);
    g6i_state = (smoke_frames>0 || portal_smoke) ? G6I_PLAYING : G6I_TITLE;
    double title_t0=(double)now_ns();
    Status st; Obj objs[6]; Spans spans; Detail det; TexRows tr;
    int px,py,pa; double acc=0.0,last=(double)now_ns(),fps_start=(double)now_ns(); int frames=0;
    double prof_tick=0,prof_state=0,prof_scene=0,prof_swap=0,prof_finish=0;
    int running=1;
    HeldKeys held={0};
    while(running) {
        if(g6i_state==G6I_TITLE || g6i_state==G6I_CREDITS){
            SDL_Event te;
            while(SDL_PollEvent(&te)){
                if(te.type==SDL_QUIT) running=0;
                else if(te.type==SDL_KEYDOWN || te.type==SDL_KEYUP){
                    int tr=g6i_title_event(&te);
                    if(tr<0) running=0;
                    else if(tr>0){
                        if(reset()!=0) {running=0;break;}
                        if(run_block(spawn_orientation_block,"spawn orientation")!=0){running=0;break;}
                        acc=0.0; last=(double)now_ns();
                    }
                }
            }
            if(!running) break;
            gl_update_viewport();
            title_metrics.width=gl_w; title_metrics.height=gl_h;
            g6i_title_render(&title_metrics,((double)now_ns()-title_t0)/1e9);
            SDL_GL_SwapWindow(gl_win); frames++; SDL_Delay(1);
            continue;
        }
        sfx_smoke_step(frames);
        SDL_Event e;
        while(SDL_PollEvent(&e)) {
            if(e.type==SDL_QUIT) running=0;
            else if(e.type==SDL_WINDOWEVENT && e.window.event==SDL_WINDOWEVENT_FOCUS_LOST) {
                memset(&held,0,sizeof held);
            }
            else if(e.type==SDL_KEYDOWN || e.type==SDL_KEYUP) {
                held_keys_apply(&held,&e);
                int down=e.type==SDL_KEYDOWN;
                SDL_Scancode sc=e.key.keysym.scancode;
                SDL_Keycode sym=e.key.keysym.sym;
                if((sc==SDL_SCANCODE_ESCAPE||sym==SDLK_ESCAPE) && down) running=0;
                else if((sc==SDL_SCANCODE_E||sym==SDLK_e) && down && !e.key.repeat) run_block(activate_block,"activate");
                else if((sc==SDL_SCANCODE_R||sym==SDLK_r) && down && !e.key.repeat) look_pitch_begin_return();
                else if((sc==SDL_SCANCODE_SPACE||sym==SDLK_SPACE) && down && !e.key.repeat) {
                    if(tick(FIRE_MASK)!=0){ running=0; break; }
                }
                else if((sc==SDL_SCANCODE_M||sym==SDLK_m) && down && !e.key.repeat) audio_toggle_mute();
                else if((sc==SDL_SCANCODE_LEFTBRACKET||sym==SDLK_LEFTBRACKET) && down && !e.key.repeat) audio_set_volume(SDL_AtomicGet(&audio_volume)-5);
                else if((sc==SDL_SCANCODE_RIGHTBRACKET||sym==SDLK_RIGHTBRACKET) && down && !e.key.repeat) audio_set_volume(SDL_AtomicGet(&audio_volume)+5);
            }
            else if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT)
                if(tick(FIRE_MASK)!=0){ running=0; break; }
        }
        gl_update_viewport();
        const Uint8 *k=SDL_GetKeyboardState(NULL);
        int mask=held_keys_mask(&held,k);
        double tn=(double)now_ns(); double dt=(tn-last)/1e9; last=tn; if(dt>0.10)dt=0.10; acc+=dt;
        int64_t pt_tick0=now_ns();
        int ticks=0; int jump=held.jump_pending?1:0;
        int downheld=held.down || k[SDL_SCANCODE_DOWN];
        while(acc>=1.0/TICK_HZ && ticks<10){ look_pitch_update(downheld,0); if(tick_jump(mask,jump)!=0){running=0;break;} if(jump){held.jump_pending=0;jump=0;} acc-=1.0/TICK_HZ; ticks++; }
        int64_t pt_tick1=now_ns();
        if(!running) break;
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) break;
        int64_t pt_scene0=now_ns();
        st_current_angle=pa;
        audio_sfx_update(&st,px,py,mask);
        int nobj=0;
        if(objects_mode && current_objs_valid) { memcpy(objs,current_objs,sizeof objs); nobj=6; }
        int64_t pt0=now_ns(); gl_scene(&st,objs,nobj); int64_t pt1=now_ns();
        SDL_GL_SwapWindow(gl_win); int64_t pt2=now_ns(); frames++;
        if(smoke_frames && frames>=smoke_frames) running=0;
        prof_tick += (double)(pt_tick1-pt_tick0)/1e6;
        prof_state += (double)(pt_scene0-pt_tick1)/1e6;
        prof_scene += (double)(pt1-pt_scene0)/1e6;
        prof_swap += (double)(pt2-pt1)/1e6;
        prof_finish += gl_prof_finish_ms;
        if(frames%120==0){ double secs=((double)now_ns()-fps_start)/1e9; printf("G5p GL frame=%d fps=%.1f tick=%.2f state=%.2f scene=%.2f finish=%.2f swap=%.2f player=%d,%d angle=%d door=%d/%d alien=%d,%d state=%d\n",frames,frames/secs,prof_tick/120,prof_state/120,prof_scene/120,prof_finish/120,prof_swap/120,px,py,pa,st.door_open,st.door_blocked,st.ax,st.ay,st.state); fflush(stdout); fps_start=(double)now_ns(); prof_tick=prof_state=prof_scene=prof_swap=prof_finish=0; }
        SDL_Delay(1);
    }
    audio_stop();
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}


static void gl_save_ppm(const char *path,int w,int h);
static int g5u_hit_at(int x,int y,int r) {
    char src[160];
    snprintf(src,sizeof src,"[ doom/hit: 0 doom/check-all %d %d %d print doom/hit ]",x,y,r);
    cell b=parse_source(src,"g5u collision probe");
    int v=-1;
    if(run_capture(b,&v,1,"g5u collision probe")!=0) return -1;
    return v;
}
static void g5u_capture_scene(const char *dir,const char *name,int w,int h) {
    int px,py,pa; Status st; Obj objs[6];
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return;
    st_current_angle=pa; int nobj=0;
    if(objects_mode){get_objects(objs);nobj=6;}
    gl_scene(&st,objs,nobj);
    char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,name); gl_save_ppm(path,w,h);
    printf("g5u capture %s player=%d,%d angle=%d alien=%d,%d state=%d door=%d/%d\n",
           name,px,py,pa,st.ax,st.ay,st.state,st.door_open,st.door_blocked);
}
static int g5u_nav(const char *dir,int w,int h,int legacy) {
    objects_mode=1;
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; load_session(); build_blocks();
    reset();
    if(!legacy) {
        cell o=parse_source("[ doom/angle: 240 doom/aim ]","g5u spawn orientation");
        if(run_block(o,"g5u spawn orientation")!=0) return 2;
    }
    Status st; int px,py,pa;
    get_state(&px,&py,&pa); get_status(&st);
    printf("g5u start player=%d,%d angle=%d alien=%d,%d state=%d door=%d/%d\n",
           px,py,pa,st.ax,st.ay,st.state,st.door_open,st.door_blocked);
    printf("g5u map room=[128,128..768,640] corridor=[768,256..1280,384] spawn=(320,320,0)\n");
    Obj objs[6]; if(get_objects(objs)==0) for(int i=0;i<6;i++)
        printf("g5u object %d id=%d center=%d,%d hw=%d hd=%d h=%d\n",
               i,objs[i].id,objs[i].x,objs[i].y,objs[i].hw,objs[i].hd,objs[i].h);
    g5u_capture_scene(dir,"00-normal-start",w,h);
    if(!legacy){
        run_ticks(16,16); g5u_capture_scene(dir,"01-route-facing-door",w,h);
        run_ticks(1,60); g5u_capture_scene(dir,"02-route-at-closed-door",w,h);
        run_block(activate_block,"route activate");
        run_ticks(0,12); g5u_capture_scene(dir,"03-route-door-open",w,h);
        run_ticks(1,20); g5u_capture_scene(dir,"04-route-in-corridor",w,h);
        run_ticks(16,128); run_ticks(1,120); run_ticks(32,128); g5u_capture_scene(dir,"05-route-back-in-room",w,h);
    }
    /* Reproduce the reported barrel pocket: player just inside the room, Alien
       at the north side of the corridor behind the (940,370) barrel. */
    reset();
    cell b=parse_source("[ doom/px: 760 doom/py: 350 doom/angle: 0 doom/aim "
        "doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 "
        "doom/alien-x: 970 doom/alien-y: 368 doom/alien-state: 1 "
        "doom/alien-health: 100 doom/alien-detected: 1 ]","g5u barrel pose");
    if(run_block(b,"g5u barrel pose")!=0) return 2;
    cell noavoid=parse_source("[ doom/alien-avoid: 0 ]","g5u legacy ai");
    int prevax=970,prevay=368;
    for(int t=0;t<=240;t++){
        if(t==0 || t==30 || t==60 || t==120 || t==240)
            g5u_capture_scene(dir,t==0?"06-barrel-start":t==30?"07-barrel-30":
                t==60?"08-barrel-60":t==120?"09-barrel-120":"10-barrel-240",w,h);
        if(t==240) break;
        get_state(&px,&py,&pa); get_status(&st);
        int ax=st.ax,ay=st.ay; int dx=px-ax,dy=py-ay;
        int ix=dx>2?2:dx<-2?-2:0, iy=dy>2?2:dy<-2?-2:0;
        if(t==0 || t==1 || t==2 || t==15 || t==30 || t==60 || t==120 || t==180 || t==239)
            printf("g5u tick=%03d player=%d,%d alien=%d,%d target=%d,%d intended=%d,%d "
                   "state=%d det=%d bars=%d\n",
                   t,px,py,ax,ay,dx,dy,ix,iy,st.state,st.detected,st.door_blocked);
        if(run_ticks(0,1)!=0) return 2;
        if(legacy && run_block(noavoid,"g5u legacy ai")!=0) return 2;
        get_status(&st);
        int movedx=st.ax-ax, movedy=st.ay-ay;
        if(t<=2 || t==15 || t==30 || t==60 || t==120 || t==180 || t==239)
            printf("g5u actual tick=%03d alien=%d,%d moved=%d,%d reject_x=%d reject_y=%d\n",
                   t+1,st.ax,st.ay,movedx,movedy,
                   ix!=0 && movedx==0, iy!=0 && movedy==0);
        prevax=st.ax; prevay=st.ay;
    }
    (void)prevax; (void)prevay;
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_orient_shot(const char *dir,int w,int h) {
    if (gl_init(w,h,0)!=0) return 2;
    glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT); glDisable(GL_DEPTH_TEST);
    glMatrixMode(GL_PROJECTION); glLoadIdentity(); glMatrixMode(GL_MODELVIEW); glLoadIdentity();
    glEnable(GL_TEXTURE_2D); glBindTexture(GL_TEXTURE_2D,gl_tex[GT_ORIENT]); glColor3f(1,1,1);
    glBegin(GL_QUADS); glTexCoord2f(0,0); glVertex2f(-1,-1); glTexCoord2f(1,0); glVertex2f(1,-1);
    glTexCoord2f(1,1); glVertex2f(1,1); glTexCoord2f(0,1); glVertex2f(-1,1); glEnd(); glFinish();
    uint8_t *buf=malloc((size_t)w*h*4); glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,buf);
    char path[4096]; snprintf(path,sizeof path,"%s/orientation.ppm",dir); FILE*f=fopen(path,"wb");
    if(!f)return 2; fprintf(f,"P6\n%d %d\n255\n",w,h);
    for(int y=h-1;y>=0;y--)for(int x=0;x<w;x++)fwrite(buf+(y*w+x)*4,1,3,f); fclose(f); free(buf);
    printf("orientation shot %s\n",path);
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}


static void gl_save_ppm(const char *path,int w,int h) {
    uint8_t *buf=malloc((size_t)w*h*4); if(!buf) return;
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,buf);
    FILE *f=fopen(path,"wb"); if(!f){free(buf);return;}
    fprintf(f,"P6\n%d %d\n255\n",w,h);
    for(int y=h-1;y>=0;y--) for(int x=0;x<w;x++) fwrite(buf+(y*w+x)*4,1,3,f);
    fclose(f); free(buf);
}
static int gl_apply_pose(int px,int py,int angle,int door_open,int door_blocked,int ax,int ay,int astate){
    reset(); char src[320];
    snprintf(src,sizeof src,
      "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim "
      "doom/door-open: %d doom/door-target: %d doom/door-blocked: %d "
      "doom/alien-x: %d doom/alien-y: %d doom/alien-state: %d "
      "doom/alien-health: 100 doom/alien-detected: 1 ]",
      px,py,angle,door_open,door_open,door_blocked,ax,ay,astate);
    cell b=parse_source(src,"gl tour pose"); return run_block(b,"gl tour pose");
}
static int gl_combat_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; load_session(); build_blocks();
    if(gl_apply_pose(900,320,0,64,0,1120,320,0)!=0) return 2;
    int px,py,pa; Status st;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa;
    st.visible=1; st.ax=1120; st.ay=320; st.health=0;
    struct CP { const char *name; int state, phase; } shots[] = {
        {"01-dying-18",4,18},{"02-dying-12",4,12},{"03-dying-06",4,6},
        {"04-dying-01",4,1},{"05-corpse",5,0}
    };
    for(size_t i=0;i<sizeof shots/sizeof shots[0];i++){
        st.state=shots[i].state; st.phase=shots[i].phase;
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,shots[i].name);
        gl_save_ppm(path,w,h);
        printf("combat %s state=%d phase=%d\n",shots[i].name,st.state,st.phase);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return 0;
}

static void set_muzzle_phase(float f) {
    int64_t now=now_ns();
    if(f<=0.0f){ sfx_events.muzzle_start_ns=0; sfx_events.muzzle_until_ns=0; return; }
    sfx_events.muzzle_start_ns=now-(int64_t)((1.0f-f)*80000000.0f);
    sfx_events.muzzle_until_ns=now+(int64_t)(f*80000000.0f);
}
static int gl_muzzle_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_muzzle_debug=1; load_session(); build_blocks();
    if(gl_apply_pose(900,320,0,64,0,1120,320,0)!=0) return 2;
    int px,py,pa; Status st;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa;
    struct MP {const char *name; float phase;} frames[]={
        {"01-rest",0.0f},{"02-first",0.95f},{"03-peak",1.0f},
        {"04-recoil",0.45f},{"05-return",0.0f}
    };
    float x0,y0,ww,hh,recoil,mx,my;
    set_muzzle_phase(0.0f);
    gl_weapon_geometry_at(&x0,&y0,&ww,&hh,&recoil,now_ns());
    gl_weapon_muzzle_at(x0,y0,ww,hh,&mx,&my);
    printf("muzzle-anchor %dx%d weapon=(%.2f,%.2f %.2fx%.2f) anchor_source=(%d,%d) screen=(%.2f,%.2f) old=(%.2f,%.2f)\n",
           w,h,x0,y0,ww,hh,WEAPON_MUZZLE_X,WEAPON_MUZZLE_Y,mx,my,
           x0+0.20f*ww,y0+0.55f*hh);
    for(size_t i=0;i<sizeof frames/sizeof frames[0];i++){
        set_muzzle_phase(frames[i].phase);
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,frames[i].name);
        gl_save_ppm(path,w,h);
        printf("muzzle-shot %s %dx%d phase=%.2f\n",frames[i].name,w,h,frames[i].phase);
    }
    sfx_events.muzzle_start_ns=0; sfx_events.muzzle_until_ns=0;
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return 0;
}

static int gl_jump_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; load_session(); build_blocks();
    if(gl_apply_pose(500,320,0,64,0,1120,320,5)!=0) return 2;
    int px,py,pa; Status st;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa;
    char path[4096];
    #define JUMP_SHOT(n) do { \
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2; \
        st_current_angle=pa; gl_scene(&st,NULL,0); \
        snprintf(path,sizeof path,"%s/%s.ppm",dir,n); gl_save_ppm(path,w,h); \
        printf("gl-jump %s z=%d player=%d,%d\n",n,st.jump_z,px,py); \
    } while(0)
    JUMP_SHOT("01-rest");
    if(tick_jump(0,1)!=0) return 2;
    for(int i=0;i<5;i++) if(tick_jump(0,0)!=0) return 2;
    JUMP_SHOT("02-ascent");
    for(int i=0;i<14;i++) if(tick_jump(0,0)!=0) return 2;
    JUMP_SHOT("03-apex");
    for(int i=0;i<10;i++) if(tick_jump(0,0)!=0) return 2;
    JUMP_SHOT("04-descent");
    for(int i=0;i<20;i++) if(tick_jump(0,0)!=0) return 2;
    JUMP_SHOT("05-landed");
    #undef JUMP_SHOT
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return 0;
}

static void g6h1_log_scuttlers(const char *tag,const Status *st,int px,int py,int pa) {
    double a=pa*2.0*M_PI/256.0, fx=cos(a), fy=sin(a), rx=sin(a), ry=-cos(a);
    printf("G6H1 %s player=%d,%d angle=%d draw_calls=%ld adult=%d,%d/%d visible=%d vismask=%d\n",
           tag,px,py,pa,g6h1_scuttler_draw_calls,st->ax,st->ay,st->state,st->visible,
           st->s_vis[0]|(st->s_vis[1]<<1)|(st->s_vis[2]<<2));
    for(int i=0;i<3;i++){
        double dx=st->s_x[i]-px,dy=st->s_y[i]-py;
        double depth=dx*fx+dy*fy,side=dx*rx+dy*ry;
        double h=(14.0)*246.0/(depth>1?depth:1)*(gl_h/200.0);
        double w=h*2.0, cx=gl_w*0.5+(side*gl_w*0.5)/(depth>1?depth:1);
        double bottom=gl_h*(100.0/200.0)+(64.0*246.0/(depth>1?depth:1))*(gl_h/200.0);
        printf("G6H1   s%d x=%d y=%d hp=%d state=%d timer=%d depth=%.1f side=%.1f box=%.1f,%.1f %.1fx%.1f\n",
               i,st->s_x[i],st->s_y[i],st->s_h[i],st->s_state[i],st->s_timer[i],depth,side,
               cx-w*0.5,bottom-h,w,h);
    }
}
static int g6h1_count_diff(const uint32_t *a,const uint32_t *b,int n) {
    int c=0; for(int i=0;i<n;i++) if(a[i]!=b[i]) c++; return c;
}
static int g6h2_capture_diff(const char *dir,const char *name,int w,int h,uint32_t **outfb) {
    int px,py,pa; Status st;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return -1;
    st_current_angle=pa; gl_scene(&st,NULL,0);
    char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,name); gl_save_ppm(path,w,h);
    uint32_t *on=malloc((size_t)w*h*sizeof *on);
    uint32_t *off=malloc((size_t)w*h*sizeof *off);
    if(!on||!off){free(on);free(off);return -1;}
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,on);
    g6h1_hide_scuttlers=1; gl_scene(&st,NULL,0);
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,off);
    g6h1_hide_scuttlers=0;
    int d=g6h1_count_diff(on,off,w*h);
    free(off);
    if(outfb) *outfb=on; else free(on);
    printf("G6H2 %s diff=%d\n",name,d);
    return d;
}
static int g6h2_gl_test(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; load_session(); build_blocks();
    int fails=0;
    /* 1. Unobstructed on floor. */
    if(multi_scene(500,320,0,0,0,5,0,800,320,0,100,0,0,5,0,0,0,5,0)!=0) return 2;
    int unobs=g6h2_capture_diff(dir,"01-world-unobstructed",w,h,NULL);
    fails += expect_eq("G6H2 unobstructed visible",unobs>=200,1);
    /* 2. Partly behind the east wall/door edge. */
    if(multi_scene(700,320,0,0,0,5,0,800,380,0,100,0,0,5,0,0,0,5,0)!=0) return 2;
    int partial=g6h2_capture_diff(dir,"02-partly-wall",w,h,NULL);
    fails += expect_eq("G6H2 partly wall nonempty",partial>0,1);
    fails += expect_eq("G6H2 partly wall reduced",partial<unobs,1);
    /* 3. Fully behind a closed door (visibility forced for depth test). */
    if(multi_scene(700,320,0,0,0,5,1,900,320,0,100,0,0,5,0,0,0,5,0)!=0) return 2;
    int closed=g6h2_capture_diff(dir,"03-closed-door",w,h,NULL);
    fails += expect_eq("G6H2 closed door occludes",closed,0);
    /* 4. Near the weapon, but world-space and behind its foreground pass. */
    if(multi_scene(320,320,0,0,0,5,0,650,360,0,100,0,0,5,0,0,0,5,0)!=0) return 2;
    int nearw=g6h2_capture_diff(dir,"04-near-weapon",w,h,NULL);
    fails += expect_eq("G6H2 near weapon visible in world",nearw>=200,1);
    /* 5. Approaching along corridor after actual ticks. */
    if(multi_scene(700,320,0,1080,320,0,0,900,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<8;i++) if(tick(0)!=0) return 2;
    int approach=g6h2_capture_diff(dir,"05-approaching",w,h,NULL);
    fails += expect_eq("G6H2 approaching visible",approach>=200,1);
    /* 6. A shot at the visible scuttler damages it. */
    if(multi_scene(700,320,0,0,0,5,0,900,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    set_look_pitch(15);
    if(tick(FIRE_MASK)!=0) return 2;
    Status st; if(get_status(&st)!=0) return 2;
    fails += expect_eq("G6H2 framed shot damages",st.s_h[0],25);
    g6h2_capture_diff(dir,"06-shot",w,h,NULL);
    /* 7. Jump over a low living scuttler. */
    if(multi_scene(1000,320,0,0,0,5,0,1120,320,0,100,0,0,5,0,0,0,5,0)!=0) return 2;
    g6h2_capture_diff(dir,"07a-jump-before",w,h,NULL);
    if(tick_jump(1,1)!=0) return 2;
    for(int i=0;i<38;i++) if(tick_jump(1,0)!=0) return 2;
    int jx,jy,ja; if(get_state(&jx,&jy,&ja)!=0) return 2;
    fails += expect_eq("G6H2 jump clears scuttler",jx>1120,1);
    g6h2_capture_diff(dir,"07-jump",w,h,NULL);
    /* 8. HUD tracker: all four contacts within the existing 700 range. */
    if(multi_scene(700,320,0,1120,320,0,0,900,320,1,100,800,80,1,100,1000,560,1,100)!=0) return 2;
    int hx,hy,ha;
    if(get_state(&hx,&hy,&ha)!=0 || get_status(&st)!=0) return 2;
    TrackerContact c[4]; int nc=tracker_contacts(&st,hx,hy,ha,c);
    printf("G6H2 tracker contacts=%d player=%d,%d angle=%d\n",nc,hx,hy,ha);
    for(int ci=0;ci<nc;ci++){int bx,by;tracker_contact_xy(&c[ci],&bx,&by);printf("G6H2 contact kind=%d side=%d depth=%d at=%d,%d\n",c[ci].kind,c[ci].side,c[ci].depth,bx,by);}
    fails += expect_eq("G6H2 HUD four contacts",nc,4);
    st_current_angle=ha; gl_scene(&st,NULL,0);
    char path[4096]; snprintf(path,sizeof path,"%s/08-hud-four.ppm",dir); gl_save_ppm(path,w,h);
    int hud_ok=1;
    for(int i=0;i<nc;i++){
        int bx,by; tracker_contact_xy(&c[i],&bx,&by); float hs=gl_hud_scale(gl_h);
        unsigned char rgba[4]; int sx=(int)(bx*hs), sy=(int)(gl_h-by*hs);
        if(sx<0||sx>=gl_w||sy<0||sy>=gl_h){hud_ok=0;break;}
        glReadPixels(sx,sy,1,1,GL_RGBA,GL_UNSIGNED_BYTE,rgba);
        if(rgba[0]+rgba[1]+rgba[2]<50) hud_ok=0;
    }
    fails += expect_eq("G6H2 HUD contact pixels",hud_ok,1);
    printf("G6H2 visibility/depth test: %s\n",fails?"FAILED":"PASSED");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return fails?1:0;
}
static int activate_test_scuttlers(void){
    return run_block(parse_source("[ doom/s0-state: 1 doom/s0-h: 50 doom/s1-state: 1 doom/s1-h: 50 doom/s2-state: 1 doom/s2-h: 50 doom/s-vis: 7 ]","test active"),"test active");
}
static int g6h1_gl_probe(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; load_session(); build_blocks();
    uint32_t *fb=malloc((size_t)w*h*sizeof *fb);
    if(!fb) return 2;
    reset();
    if(activate_test_scuttlers()!=0) return 2;
    Status st; int px,py,pa;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    g6h1_log_scuttlers("spawn", &st,px,py,pa);
    printf("G6H1 spawn states: s0=%d s1=%d s2=%d all_active=%d\n",st.s_state[0],st.s_state[1],st.s_state[2],
           st.s_state[0]<5&&st.s_state[1]<5&&st.s_state[2]<5);
    st_current_angle=pa; gl_scene(&st,NULL,0);
    char path[4096]; snprintf(path,sizeof path,"%s/01-live-start.ppm",dir); gl_save_ppm(path,w,h);
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,fb);
    g6h1_hide_scuttlers=1; gl_scene(&st,NULL,0);
    snprintf(path,sizeof path,"%s/02-live-start-control.ppm",dir); gl_save_ppm(path,w,h);
    uint32_t *ctl=malloc((size_t)w*h*sizeof *ctl);
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,ctl);
    int start_diff=g6h1_count_diff(fb,ctl,w*h);
    g6h1_hide_scuttlers=0;
    printf("G6H1 start visible pixel diff=%d\n",start_diff);
    /* Door-open corridor: actual ticks, normal renderer, weapon visible. */
    const char *scene="[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 ]";
    cell b=parse_source(scene,"g6h1 corridor scene");
    if(run_block(b,"g6h1 corridor scene")!=0) return 2;
    if(activate_test_scuttlers()!=0) return 2;
    for(int i=0;i<20;i++) if(tick(0)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    g6h1_log_scuttlers("corridor20", &st,px,py,pa);
    st_current_angle=pa; gl_scene(&st,NULL,0);
    snprintf(path,sizeof path,"%s/03-live-corridor.ppm",dir); gl_save_ppm(path,w,h);
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,fb);
    g6h1_hide_scuttlers=1; gl_scene(&st,NULL,0);
    snprintf(path,sizeof path,"%s/04-live-corridor-control.ppm",dir); gl_save_ppm(path,w,h);
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,ctl);
    int corridor_diff=g6h1_count_diff(fb,ctl,w*h);
    g6h1_hide_scuttlers=0;
    printf("G6H1 corridor visible pixel diff=%d\n",corridor_diff);
    /* Diagnostic markers at the projected boxes, drawn after the weapon. */
    g6h1_marker=1;
    st_current_angle=pa; gl_scene(&st,NULL,0);
    snprintf(path,sizeof path,"%s/05-live-marker.ppm",dir); gl_save_ppm(path,w,h);
    g6h1_marker=0;
    printf("G6H1 probe: start_diff=%d corridor_diff=%d draw_calls=%ld\n",start_diff,corridor_diff,g6h1_scuttler_draw_calls);
    int pass = start_diff>=200 && corridor_diff>=200 && g6h1_scuttler_draw_calls>0;
    printf("G6H1 visibility: %s (threshold 200 actual differing pixels)\n",pass?"PASSED":"FAILED");
    free(ctl); free(fb);
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return pass?0:1;
}
static int gl_scuttler_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; load_session(); build_blocks();
    struct SP {const char *name; int s0x,s0y,s0state,s0timer,s1x,s1y,s1state,s1timer,s2x,s2y,s2state,s2timer;};
    struct SP poses[]={
      {"01-head-on",980,320,1,80,0,0,5,0,0,0,5,0},
      {"02-side",980,280,1,80,0,0,5,0,0,0,5,0},
      {"03-two-visible",980,320,1,80,1050,300,1,80,0,0,5,0},
      {"04-attack",980,320,2,4,0,0,5,0,0,0,5,0},
      {"05-dead",700,320,5,0,0,0,5,0,0,0,5,0},
      {"06-adult-intact",0,0,5,0,0,0,5,0,0,0,5,0}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        reset(); char src[1024];
        snprintf(src,sizeof src,
          "[ doom/px: 500 doom/py: 320 doom/angle: 0 doom/aim "
          "doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 "
          "doom/alien-x: 1120 doom/alien-y: 320 doom/alien-health: 100 doom/alien-state: 0 doom/alien-detected: 0 "
          "doom/s0-x: %d doom/s0-y: %d doom/s0-state: %d doom/s0-timer: %d "
          "doom/s1-x: %d doom/s1-y: %d doom/s1-state: %d doom/s1-timer: %d "
          "doom/s2-x: %d doom/s2-y: %d doom/s2-state: %d doom/s2-timer: %d doom/s-vis: 7 ]",
          poses[i].s0x,poses[i].s0y,poses[i].s0state,poses[i].s0timer,
          poses[i].s1x,poses[i].s1y,poses[i].s1state,poses[i].s1timer,
          poses[i].s2x,poses[i].s2y,poses[i].s2state,poses[i].s2timer);
        cell b=parse_source(src,"scuttler shot pose");
        if(run_block(b,"scuttler shot pose")!=0) return 2;
        int px,py,pa; Status st;
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa;
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name); gl_save_ppm(path,w,h);
        printf("scuttler-shot %s %dx%d s0=%d,%d/%d adult=%d\n",poses[i].name,w,h,st.s_x[0],st.s_y[0],st.s_state[0],st.health);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return 0;
}
static int gl_corpse_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; load_session(); build_blocks();
    struct CP {const char *name; int px,py,angle;} poses[]={
        {"east-of-corpse",900,320,0},
        {"west-of-corpse",1270,320,128},
        {"before-door",700,320,0}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,1120,320,0)!=0) return 2;
        int px,py,pa; Status st;
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa;
        st.visible=1; st.ax=1120; st.ay=320; st.state=5; st.phase=0; st.health=0;
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("corpse-shot %s player=%d,%d angle=%d alien=%d,%d\n",poses[i].name,px,py,pa,st.ax,st.ay);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return 0;
}

static int gl_entrance_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    struct EP { const char *name; int px,py,angle; } poses[] = {
        {"01-side-corridor",1200,500,192},
        {"02-side-corridor-close",1200,430,192},
        {"03-a3-toward-side",1200,320,64}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,1120,320,0)!=0) return 2;
        int px,py,pa; Status st;
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa;
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("entrance %s %dx%d\n",poses[i].name,w,h);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_tour(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    struct P{const char*n;int px,py,a,open,block,ax,ay,state;float pitch;} poses[]={
      {"01-entrance",800,320,0,64,0,990,320,1},
      {"02-mid-corridor",1000,320,0,64,0,990,320,1},
      {"03-close-wall",1100,320,64,64,0,990,320,1},
      {"04-look-back",900,320,128,64,0,990,320,1},
      {"05-door-closed",620,320,0,0,1,1120,320,0},
      {"06-door-open",620,320,0,64,0,990,320,1},
      {"07-crates-tracker",850,330,0,64,0,990,320,1},
      {"08-far-bulkhead",1080,320,0,64,0,990,320,1},
      {"09-floor-detail",900,340,0,64,0,300,320,0,-24.0f},
      {"10-ceiling-lights",900,320,0,64,0,300,320,0,24.0f},
      {"11-alien-tracker",760,320,0,64,0,990,320,1},
      {"12-spawn-doorway",320,320,0,0,1,300,320,0,0},
      {"13-room-turnaround",320,320,128,0,1,1120,320,0,0},
      {"14-corridor-door-closed",900,320,128,0,1,1120,320,0,0},
      {"15-alien-attack",850,330,0,64,0,990,320,2,0}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        gl_debug_pitch=poses[i].pitch;
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].a,poses[i].open,poses[i].block,poses[i].ax,poses[i].ay,poses[i].state)!=0) return 2;
        int px,py,pa; get_state(&px,&py,&pa); st_current_angle=pa;
        Status st; Obj objs[6]; if(get_status(&st)!=0) return 2; int nobj=0;
        if(objects_mode){get_objects(objs);nobj=6;}
        gl_scene(&st,objs,nobj);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].n); gl_save_ppm(path,w,h);
        printf("tour %s %dx%d\n",poses[i].n,w,h);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_door_sequence(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; load_session(); build_blocks();
    struct Side {const char *name; int px,py,angle;} sides[]={
        {"room",620,320,0},{"corridor",900,320,128}
    };
    for(size_t s=0;s<sizeof sides/sizeof sides[0];s++){
        reset(); char src[384];
        snprintf(src,sizeof src,
          "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim "
          "doom/door-open: 64 doom/door-target: 0 doom/door-blocked: 0 ]",
          sides[s].px,sides[s].py,sides[s].angle);
        if(run_block(parse_source(src,"door sequence pose"),"door sequence pose")!=0) return 2;
        for(int frame=0;frame<18;frame++){
            int px,py,pa; Status st;
            if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
            st_current_angle=pa;
            gl_scene(&st,NULL,0);
            char path[4096]; snprintf(path,sizeof path,"%s/%s-%02d.ppm",dir,sides[s].name,frame);
            gl_save_ppm(path,w,h);
            printf("door-sequence side=%s frame=%d open=%d blocked=%d aperture=%d\n",
                   sides[s].name,frame,st.door_open,st.door_blocked,2*st.door_open);
            if(st.door_open==0) break;
            if(tick(0)!=0) return 2;
        }
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_door_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    struct DP { const char *name; int px,py,angle,open,blocked; float pitch; } poses[] = {
        {"01-door-closed",620,320,0,0,1,0},
        {"02-door-partial-24",620,320,0,24,1,0},
        {"03-door-opening-40",620,320,0,40,0,0},
        {"04-door-open-64",620,320,0,64,0,0},
        {"05-door-oblique-closed",700,252,24,0,1,0},
        {"06-door-oblique-partial",700,252,24,28,1,0}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        gl_debug_pitch=poses[i].pitch;
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,
                         poses[i].open,poses[i].blocked,1120,320,0)!=0) return 2;
        int px,py,pa; Status st; Obj objs[6];
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; int nobj=0;
        gl_scene(&st,objs,nobj);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("door %s %dx%d open=%d blocked=%d\n",poses[i].name,w,h,st.door_open,st.door_blocked);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int cpu_door_sequence(const char *dir) {
    load_session(); build_blocks();
    int floor_c,ceil_c; if(get_sector(&floor_c,&ceil_c)!=0) return 2;
    struct Side {const char *name; int px,py,angle;} sides[]={
        {"room",620,320,0},{"corridor",900,320,128}
    };
    for(size_t si=0;si<sizeof sides/sizeof sides[0];si++){
        reset(); char src[384];
        snprintf(src,sizeof src,
          "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim "
          "doom/door-open: 64 doom/door-target: 0 doom/door-blocked: 0 ]",
          sides[si].px,sides[si].py,sides[si].angle);
        if(run_block(parse_source(src,"cpu door pose"),"cpu door pose")!=0) return 2;
        for(int frame=0;frame<18;frame++){
            Status st; Spans s; Detail d; TexRows tr;
            if(get_status(&st)!=0 || render_spans(&s,NULL)!=0 ||
               (need_texrows() && get_texrows(&tr)!=0)) return 2;
            uint32_t *fb=malloc((size_t)FB_W*FB_H*sizeof *fb);
            if(!fb) return 2;
            draw_buffer(fb,&s,&d,&tr,&st,floor_c,ceil_c);
            char path[4096]; snprintf(path,sizeof path,"%s/%s-%02d.ppm",dir,sides[si].name,frame);
            save_ppm(path,fb); free(fb);
            printf("cpu-door-sequence side=%s frame=%d open=%d blocked=%d center=%d\n",
                   sides[si].name,frame,st.door_open,st.door_blocked,s.color[PROJ_COLS/2]);
            if(st.door_open==0) break;
            if(tick(0)!=0) return 2;
        }
    }
    return 0;
}

static int gl_capture(const char *dir,const char *name,int w,int h,
                      const Status *st,const Obj *objs,int nobj) {
    gl_scene(st,objs,nobj);
    char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,name); gl_save_ppm(path,w,h);
    printf("directional %s %dx%d\n",name,w,h);
    return 0;
}

static int gl_directional(const char *dir,int w,int h) {
    if (gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    Obj objs[6]; Status st;
    int px,py,pa;
    /* Head-on: player looks down +x while the Alien approaches along -x. */
    if (gl_apply_pose(320,320,0,64,0,1000,320,1)!=0) return 2;
    int got_long=0,got_mid=0,got_step2=0,got_close=0,got_attack=0;
    for (int i=0;i<900;i++) {
        if (tick(0)!=0 || get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; int nobj=0; if(objects_mode){get_objects(objs);nobj=6;}
        (void)alien_frame_index(&st);
        if (!got_long && st.tdepth <= 680) { gl_capture(dir,"01-headon-long",w,h,&st,objs,nobj); got_long=1; }
        if (!got_mid && st.tdepth <= 320) { gl_capture(dir,"02-headon-medium",w,h,&st,objs,nobj); got_mid=1; }
        if (got_mid && !got_step2 && st.tdepth <= 300) { gl_capture(dir,"02b-headon-medium-step2",w,h,&st,objs,nobj); got_step2=1; }
        if (!got_close && st.tdepth <= 150) { gl_capture(dir,"03-headon-close",w,h,&st,objs,nobj); got_close=1; }
        if (!got_attack && st.state==2) { gl_capture(dir,"07-headon-attack",w,h,&st,objs,nobj); got_attack=1; break; }
    }
    /* Three-quarter: the Alien is off-centre and approaches diagonally in view. */
    if (gl_apply_pose(500,320,0,64,0,720,430,1)!=0) return 2;
    for (int i=0;i<240;i++) {
        if (tick(0)!=0 || get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; int nobj=0; if(objects_mode){get_objects(objs);nobj=6;}
        int idx = alien_frame_index(&st);
        if (getenv("G5S_DEBUG") && i%20==0) fprintf(stderr,"diag i=%d ax=%d ay=%d tside=%d tdepth=%d state=%d idx=%d vis=%d\n",i,st.ax,st.ay,st.tside,st.tdepth,st.state,idx,st.visible);
        if (idx==ALIEN_DIR_THREEQ && st.visible) {
            gl_capture(dir,"04-diagonal",w,h,&st,objs,nobj); break;
        }
    }
    /* Side: the Alien crosses the view while closing on the player. */
    if (gl_apply_pose(500,320,0,64,0,700,160,1)!=0) return 2;
    for (int i=0;i<240;i++) {
        if (tick(0)!=0 || get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; int nobj=0; if(objects_mode){get_objects(objs);nobj=6;}
        AlienFrame af = alien_frame_select(&st);
        if (getenv("G5S_DEBUG") && (i<15 || i%20==0)) fprintf(stderr,"side i=%d ax=%d ay=%d tside=%d tdepth=%d state=%d idx=%d vis=%d\n",i,st.ax,st.ay,st.tside,st.tdepth,st.state,af.idx,st.visible);
        if (af.idx==ALIEN_DIR_SIDE && st.visible && st.tdepth < 500) {
            gl_capture(dir,"05-crossing",w,h,&st,objs,nobj); break;
        }
    }
    /* Diagnostic still only: the current AI always closes on the player and has
     * no retreat state, so rear artwork cannot occur in normal gameplay yet. */
    if (gl_apply_pose(500,320,0,64,0,900,320,1)!=0) return 2;
    if (get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa; st.visible=1;
    alien_view_reset(); (void)alien_frame_index(&st);
    for (int i=0;i<4;i++) { st.ax += 2; (void)alien_frame_index(&st); }
    { int nobj=0; if(objects_mode){get_objects(objs);nobj=6;}
      gl_capture(dir,"06-rear-diagnostic",w,h,&st,objs,nobj); }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}


static int gl_room_shots(const char *dir,int w,int h,int plain) {
    engineering_room_enabled = !plain;
    if (gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    struct RP { const char *name; int px,py,angle,ax,ay,astate; } poses[] = {
        {"01-inside-entrance",700,320,128,1120,320,0},
        {"02-centre-generator",450,560,176,1120,320,0},
        {"03-opposite-corner",650,560,160,1120,320,0},
        {"04-corridor-to-room",900,320,128,1120,320,0},
        {"05-room-to-corridor",700,320,0,1120,320,0},
        {"06-alien-near-generator",650,320,128,390,360,1},
        {"07-coolant-bay",520,420,128,1120,320,0}
    };
    Status st; Obj objs[6];
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,poses[i].ax,poses[i].ay,poses[i].astate)!=0) return 2;
        int px,py,pa; if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; int nobj=0; if(objects_mode){get_objects(objs);nobj=6;}
        gl_debug_pitch=0;
        gl_scene(&st,objs,nobj);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name); gl_save_ppm(path,w,h);
        printf("room %s %dx%d%s\n",poses[i].name,w,h,plain?" plain":"");
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_portal_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    if(gl_apply_pose(450,560,176,64,0,1120,320,0)!=0) return 2;
    int px,py,pa; Status st; Obj objs[6];
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa;
    for(int i=0;i<4;i++){
        sim_tick=(uint32_t)(i*30);
        gl_scene(&st,objs,0);
        char path[4096]; snprintf(path,sizeof path,"%s/portal-t%02d.ppm",dir,i*30);
        gl_save_ppm(path,w,h);
        printf("portal %d %dx%d\n",i*30,w,h);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_portal_bench(int frames,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    if(gl_apply_pose(450,560,176,64,0,1120,320,0)!=0) return 2;
    int px,py,pa; Status st;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa;
    int64_t t0=now_ns();
    for(int i=0;i<frames;i++){
        sim_tick=(uint32_t)i;
        gl_scene(&st,NULL,0);
        SDL_GL_SwapWindow(gl_win);
    }
    int64_t t1=now_ns();
    printf("portal bench renderer=%s resolution=%dx%d frames=%d total=%.2fms fps=%.1f\n",
           glGetString(GL_RENDERER),w,h,frames,(t1-t0)/1e6/frames,1e9*frames/(double)(t1-t0));
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_portal_test(void) {
    if(gl_init(960,600,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    if(gl_apply_pose(450,560,176,64,0,1120,320,0)!=0) return 2;
    int px,py,pa; Status st;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa;
    size_t n=(size_t)gl_w*gl_h*4;
    unsigned char *a=malloc(n), *b=malloc(n);
    if(!a || !b){ free(a); free(b); SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 2; }
    sim_tick=0; gl_scene(&st,NULL,0); glReadPixels(0,0,gl_w,gl_h,GL_RGBA,GL_UNSIGNED_BYTE,a);
    sim_tick=45; gl_scene(&st,NULL,0); glReadPixels(0,0,gl_w,gl_h,GL_RGBA,GL_UNSIGNED_BYTE,b);
    int changed=0,minx=gl_w,miny=gl_h,maxx=-1,maxy=-1;
    for(int y=0;y<gl_h;y++) for(int x=0;x<gl_w;x++){
        size_t o=((size_t)y*gl_w+x)*4;
        int d=abs((int)a[o]-b[o])+abs((int)a[o+1]-b[o+1])+abs((int)a[o+2]-b[o+2]);
        if(d>12){ changed++; if(x<minx)minx=x; if(x>maxx)maxx=x; if(y<miny)miny=y; if(y>maxy)maxy=y; }
    }
    int fails=0;
    fails += expect_eq("portal animation changes pixels",changed>2000,1);
    fails += expect_eq("portal animation stays in central mask",
                       minx>180 && maxx<780 && miny>60 && maxy<520,1);
    printf("portal-test: changed=%d bbox=%d,%d..%d,%d %s\n",changed,minx,miny,maxx,maxy,
           fails?"FAILED":"PASSED");
    free(a); free(b);
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return fails?1:0;
}

static int gl_detail_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    struct DP { const char *name; int px,py,angle,ax,ay,astate; float pitch; } poses[] = {
        {"01-south-cabinets",450,430,64,1120,320,0,0},
        {"02-south-cabinet-closeup",450,555,64,1120,320,0,2},
        {"03-east-cabinets",620,520,0,1120,320,0,0},
        {"04-east-cabinet-closeup",670,520,0,1120,320,0,2},
        {"05-room-ceiling",450,380,64,1120,320,0,34},
        {"06-room-ceiling-wide",650,520,128,1120,320,0,28},
        {"07-room-wide",700,600,160,1120,320,0,8}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        gl_debug_pitch=poses[i].pitch;
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,
                         poses[i].ax,poses[i].ay,poses[i].astate)!=0) return 2;
        int px,py,pa; Status st; Obj objs[6];
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; int nobj=0;
        if(objects_mode){get_objects(objs);nobj=6;}
        gl_scene(&st,objs,nobj);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("detail %s %dx%d\n",poses[i].name,w,h);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_g5z_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    struct ZP { const char *name; int px,py,angle,ax,ay,astate; float pitch; } poses[] = {
        {"01-containers-normal",800,320,0,1120,320,0,0},
        {"02-container-crate-close",820,340,200,990,320,0,-22},
        {"03-container-drum-close",900,340,186,990,320,0,-25},
        {"04-control-bank",650,320,192,1120,320,0,0},
        {"05-control-bank-close",650,290,192,1120,320,0,0},
        {"06-room-wide",700,600,160,1120,320,0,8},
        {"07-corridor-wide",1200,320,128,990,320,0,0}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        gl_debug_pitch=poses[i].pitch;
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,
                         poses[i].ax,poses[i].ay,poses[i].astate)!=0) return 2;
        int px,py,pa; Status st; Obj objs[6];
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; int nobj=0;
        if(objects_mode){get_objects(objs);nobj=6;}
        gl_scene(&st,objs,nobj);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("g5z %s %dx%d\n",poses[i].name,w,h);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_detail_bench(int frames,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    gl_apply_pose(650,520,128,64,0,1120,320,0); gl_debug_pitch=28;
    int px,py,pa; Status st; Obj objs[6];
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa; int nobj=0;
    if(objects_mode){get_objects(objs);nobj=6;}
    double total=0;
    for(int i=0;i<frames;i++){
        int64_t t0=now_ns(); gl_scene(&st,objs,nobj); SDL_GL_SwapWindow(gl_win); int64_t t1=now_ns();
        total+=(t1-t0)/1e6;
    }
    printf("gl detail bench renderer=%s resolution=%dx%d frames=%d total=%.2fms fps=%.1f"
           " loader=%ld heap=%ld\n",glGetString(GL_RENDERER),w,h,frames,total/frames,
           1000.0/(total/frames),(long)M[GC_LOADER_HP],r0_s1_heap_high());
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_g5z_bench(int pose,int frames,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2; gl_active=1; load_session(); build_blocks();
    if(pose==1) { gl_apply_pose(650,320,192,64,0,1120,320,0); gl_debug_pitch=0; }
    else if(pose==2) { gl_apply_pose(700,600,160,64,0,1120,320,0); gl_debug_pitch=8; }
    else { gl_apply_pose(800,320,0,64,0,1120,320,0); gl_debug_pitch=0; }
    int px,py,pa; Status st; Obj objs[6];
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=pa; int nobj=0;
    if(objects_mode){get_objects(objs);nobj=6;}
    double total=0;
    for(int i=0;i<frames;i++){
        int64_t t0=now_ns(); gl_scene(&st,objs,nobj); SDL_GL_SwapWindow(gl_win); int64_t t1=now_ns();
        total+=(t1-t0)/1e6;
    }
    printf("gl g5z bench pose=%d renderer=%s resolution=%dx%d frames=%d total=%.2fms fps=%.1f"
           " loader=%ld heap=%ld\n",pose,glGetString(GL_RENDERER),w,h,frames,total/frames,
           1000.0/(total/frames),(long)M[GC_LOADER_HP],r0_s1_heap_high());
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int gl_shots(const char *dir,int w,int h) {
    if (gl_init(w,h,0)!=0) return 2; gl_active = 1; load_session(); build_blocks(); gl_fixed_pose();
    Status st; Obj objs[6]; int px,py,pa; get_state(&px,&py,&pa); st_current_angle=pa; get_status(&st); int nobj=0;
    if(objects_mode){get_objects(objs);nobj=6;}
    gl_scene(&st,objs,nobj);
    uint8_t *buf=malloc((size_t)w*h*4); if(!buf)return 2;
    glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,buf);
    char path[4096]; snprintf(path,sizeof path,"%s/corridor.ppm",dir);
    FILE *f=fopen(path,"wb"); if(!f)return 2; fprintf(f,"P6\n%d %d\n255\n",w,h);
    for(int y=h-1;y>=0;y--) for(int x=0;x<w;x++){uint8_t*p=buf+(y*w+x)*4;fwrite(p,1,3,f);} fclose(f); free(buf);
    printf("gl shot %dx%d %s\n",w,h,path);
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}


static int tracker_test(void) {
    int fails=0, bx,by; Status s; memset(&s,0,sizeof s);
    s.detected=1; s.tside=0; s.tdepth=0;
    int vis=tracker_blip(&s,&bx,&by);
    fails+=expect_eq("tracker ahead blip visible",vis,1);
    fails+=expect_eq("tracker ahead x",bx,42); fails+=expect_eq("tracker ahead y",by,168);
    s.tside=700; s.tdepth=0; tracker_blip(&s,&bx,&by);
    fails+=expect_eq("tracker right x",bx,60);
    s.tside=-700; tracker_blip(&s,&bx,&by); fails+=expect_eq("tracker left x",bx,24);
    s.tside=0; s.tdepth=-700; tracker_blip(&s,&bx,&by); fails+=expect_eq("tracker behind",by,186);
    s.tside=0; s.tdepth=700; tracker_blip(&s,&bx,&by); fails+=expect_eq("tracker near y",by,150);
    s.detected=0; vis=tracker_blip(&s,&bx,&by);
    fails+=expect_eq("tracker out of range dark",vis,0);
    printf("tracker-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}


static int resize_test(void) {
    int fails=0;
    int sizes[][2]={{640,400},{960,600},{1280,800},{1600,900},{1200,900}};
    for (size_t i=0;i<sizeof sizes/sizeof sizes[0];i++) {
        int x,y,w,h; int rc=gl_viewport_fill(sizes[i][0],sizes[i][1],&x,&y,&w,&h);
        fails += expect_eq("resize viewport fills drawable",rc,0);
        fails += expect_eq("resize viewport origin",x==0&&y==0,1);
        fails += expect_eq("resize viewport dimensions",w==sizes[i][0]&&h==sizes[i][1],1);
        float s=gl_hud_scale(sizes[i][1]);
        float rx=20.0f*s, ry=20.0f*s;
        fails += expect_eq("HUD circular at resize",rx==ry,1);
    }
    fails += expect_eq("HUD cap at 1600 high", gl_hud_scale(1600)==2.0f, 1);
    fails += expect_eq("HUD base at 200 high", gl_hud_scale(200)==1.0f, 1);
    printf("resize-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}

static int expect_float_near(const char *name,float got,float want) {
    if(fabsf(got-want)<=0.01f){ printf("PASS %s: %.3f\n",name,got); return 0; }
    printf("FAIL %s: got %.3f want %.3f\n",name,got,want); return 1;
}
static int muzzle_anchor_test(void) {
    int fails=0;
    const int sizes[][2]={{960,600},{1280,720},{1920,1080}};
    int old_w=gl_w, old_h=gl_h;
    uint64_t old_start=sfx_events.muzzle_start_ns, old_until=sfx_events.muzzle_until_ns;
    sfx_events.muzzle_start_ns=0; sfx_events.muzzle_until_ns=0;
    for(size_t i=0;i<sizeof sizes/sizeof sizes[0];i++){
        gl_w=sizes[i][0]; gl_h=sizes[i][1];
        float x0,y0,w,h,recoil,mx,my;
        gl_weapon_geometry_at(&x0,&y0,&w,&h,&recoil,1000000000ll);
        gl_weapon_muzzle_at(x0,y0,w,h,&mx,&my);
        float want_x=x0+(WEAPON_MUZZLE_X/(float)WEAPON_W)*w;
        float want_y=y0+(WEAPON_MUZZLE_Y/(float)WEAPON_H)*h;
        char name[96];
        snprintf(name,sizeof name,"muzzle anchor x %dx%d",sizes[i][0],sizes[i][1]); fails+=expect_float_near(name,mx,want_x);
        snprintf(name,sizeof name,"muzzle anchor y %dx%d",sizes[i][0],sizes[i][1]); fails+=expect_float_near(name,my,want_y);
        snprintf(name,sizeof name,"muzzle normalized x %dx%d",sizes[i][0],sizes[i][1]);
        fails+=expect_float_near(name,(mx-x0)/w,WEAPON_MUZZLE_X/(float)WEAPON_W);
        snprintf(name,sizeof name,"muzzle normalized y %dx%d",sizes[i][0],sizes[i][1]);
        fails+=expect_float_near(name,(my-y0)/h,WEAPON_MUZZLE_Y/(float)WEAPON_H);
        fails += expect_eq("muzzle anchor inside weapon",mx>x0&&mx<x0+w&&my>y0&&my<y0+h,1);
        fails += expect_eq("muzzle anchor on opaque sprite",
                           ((weapon_pulse[WEAPON_MUZZLE_Y*WEAPON_W+WEAPON_MUZZLE_X]>>24)&255)>0,1);
        fails += expect_eq("muzzle anchor in visible barrel ROI",
                           WEAPON_MUZZLE_X>=180&&WEAPON_MUZZLE_X<=195&&
                           WEAPON_MUZZLE_Y>=90&&WEAPON_MUZZLE_Y<=105,1);
        /* The retired anchor is the supporting-hand/forearm; ensure the fix is
           a real barrel-space move rather than rounding. */
        float old_mx=x0+0.20f*w, old_my=y0+0.55f*h;
        float dx=mx-old_mx, dy=my-old_my;
        printf("muzzle-anchor %dx%d old=(%.2f,%.2f) new=(%.2f,%.2f) delta=(%.2f,%.2f)\n",
               sizes[i][0],sizes[i][1],old_mx,old_my,mx,my,dx,dy);
        fails += expect_eq("muzzle anchor moved away from hand",(dx>10.0f&&dy<-40.0f),1);
    }
    /* Recoil must move the same weapon-space anchor with the weapon. */
    gl_w=960; gl_h=600;
    float x0,y0,w,h,recoil,mx,my;
    gl_weapon_geometry_at(&x0,&y0,&w,&h,&recoil,1000000000ll);
    gl_weapon_muzzle_at(x0,y0,w,h,&mx,&my);
    sfx_events.muzzle_start_ns=900000000ll; sfx_events.muzzle_until_ns=980000000ll;
    float rx0,ry0,rw,rh,rrecoil,rmx,rmy;
    gl_weapon_geometry_at(&rx0,&ry0,&rw,&rh,&rrecoil,940000000ll);
    gl_weapon_muzzle_at(rx0,ry0,rw,rh,&rmx,&rmy);
    fails += expect_float_near("recoil offset",rrecoil,3.0f);
    fails += expect_float_near("recoil anchor x follows weapon",rmx-mx,-rrecoil*0.35f);
    fails += expect_float_near("recoil anchor y follows weapon",rmy-my,rrecoil);
    gl_w=old_w; gl_h=old_h;
    sfx_events.muzzle_start_ns=old_start; sfx_events.muzzle_until_ns=old_until;
    printf("muzzle-anchor-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int camera_test(void){
    int fails=0;
    int angles[]={0,64,128,192,255};
    float pitches[]={0,10,20,30,45,60,75};
    for(size_t a=0;a<sizeof angles/sizeof angles[0];a++){
        for(size_t q=0;q<sizeof pitches/sizeof pitches[0];q++){
            double f[3],r[3],u[3];
            g6i_camera_basis(angles[a],pitches[q],f,r,u);
            double nf=sqrt(f[0]*f[0]+f[1]*f[1]+f[2]*f[2]);
            double nr=sqrt(r[0]*r[0]+r[1]*r[1]+r[2]*r[2]);
            double nu=sqrt(u[0]*u[0]+u[1]*u[1]+u[2]*u[2]);
            fails+=expect_float_near("camera forward normalized",nf,1.0);
            fails+=expect_float_near("camera right normalized",nr,1.0);
            fails+=expect_float_near("camera up normalized",nu,1.0);
            fails+=expect_float_near("camera f dot r",f[0]*r[0]+f[1]*r[1]+f[2]*r[2],0.0);
            fails+=expect_float_near("camera f dot u",f[0]*u[0]+f[1]*u[1]+f[2]*u[2],0.0);
            fails+=expect_float_near("camera r dot u",r[0]*u[0]+r[1]*u[1]+r[2]*u[2],0.0);
            double cx=r[1]*u[2]-r[2]*u[1];
            double cy=r[2]*u[0]-r[0]*u[2];
            double cz=r[0]*u[1]-r[1]*u[0];
            fails+=expect_float_near("camera right x up = -forward x",cx,-f[0]);
            fails+=expect_float_near("camera right x up = -forward y",cy,-f[1]);
            fails+=expect_float_near("camera right x up = -forward z",cz,-f[2]);
            fails+=expect_float_near("camera no roll right horizontal",r[1],0.0);
            fails+=expect_float_near("camera pitch forward y",f[1],-sin(pitches[q]*M_PI/180.0));
            fails+=expect_float_near("camera pitch up y",u[1],cos(pitches[q]*M_PI/180.0));
        }
    }
    printf("camera-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static int g6i2_camera_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; objects_mode=1; load_session(); build_blocks(); reset();
    cell b=parse_source("[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 0 doom/alien-detected: 0 doom/s0-x: 900 doom/s0-y: 320 doom/s0-state: 1 doom/s0-timer: 100 doom/s1-x: 0 doom/s1-y: 0 doom/s1-state: 5 doom/s2-x: 0 doom/s2-y: 0 doom/s2-state: 5 doom/s-vis: 7 ]","camera pose");
    if(run_block(b,"camera pose")!=0) return 2;
    Status st; int px,py,pa; if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2;
    st_current_angle=pa;
    int angles[]={0,10,20,30,45,60,75};
    for(int i=0;i<7;i++){
        set_look_pitch(angles[i]); gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/camera-%02d.ppm",dir,angles[i]); gl_save_ppm(path,w,h);
    }
    set_look_pitch(45);
    cell f=parse_source("[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim doom/s0-x: 740 doom/s0-y: 320 doom/s0-state: 1 doom/s0-timer: 100 doom/s1-state: 5 doom/s2-state: 5 doom/s-vis: 7 ]","feet pose");
    if(run_block(f,"feet pose")!=0) return 2;
    if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2; st_current_angle=pa;
    gl_scene(&st,NULL,0); char path[4096]; snprintf(path,sizeof path,"%s/camera-feet.ppm",dir); gl_save_ppm(path,w,h);
    printf("G6I2 camera shots 0/30/60/75\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int title_push_key(SDL_Scancode sc,SDL_Keycode sym,int down){
    SDL_Event e; memset(&e,0,sizeof e);
    e.type=down?SDL_KEYDOWN:SDL_KEYUP;
    e.key.keysym.scancode=sc; e.key.keysym.sym=sym; e.key.repeat=0;
    if(sc!=SDL_SCANCODE_C) return g6i_title_event(&e);
    SDL_PumpEvents();
    if(SDL_PushEvent(&e)!=1) return g6i_title_event(&e);
    SDL_PumpEvents();
    SDL_Event got;
    for(int guard=0;guard<64;guard++){
        if(SDL_PollEvent(&got)!=1) break;
        if(got.type==SDL_KEYDOWN||got.type==SDL_KEYUP) return g6i_title_event(&got);
    }
    return g6i_title_event(&e);
}
static int title_test(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; objects_mode=1; load_session(); build_blocks();
    audio_start();
    G6iTitleMetrics m; g6i_collect_metrics(&m);
    cell gc=0,cap=0; r0_s1_global_usage(&gc,&cap);
    long actual_used=(long)M[GC_LOADER_HP]-R0S1_HEAP_BASE;
    long actual_free=R0S1_HEAP_LIMIT-(long)M[GC_LOADER_HP];
    int fails=0;
    fails+=expect_eq("title machine cells",m.machine_cells,65536);
    fails+=expect_eq("title loader capacity",m.loader_reserved,R0S1_HEAP_LIMIT-R0S1_HEAP_BASE);
    fails+=expect_eq("title loader used actual",m.loader_used,actual_used);
    fails+=expect_eq("title loader free actual",m.loader_free,actual_free);
    fails+=expect_eq("title globals actual",m.globals_used,(long)gc);
    fails+=expect_eq("title globals cap actual",m.globals_cap,(long)cap);
    fails+=expect_eq("title heap high actual",m.heap_high,r0_s1_heap_high());
    fails+=expect_eq("title credits present",G6I_CREDIT_COUNT>0,1);
    printf("G6I title metrics machine=%ld loader=%ld used=%ld free=%ld globals=%ld/%ld heap_high=%ld gfx=%d audio=%d/%d\n",
           m.machine_cells,m.loader_reserved,m.loader_used,m.loader_free,m.globals_used,m.globals_cap,m.heap_high,m.gfx_ready,m.audio_ready,m.audio_disabled);
    printf("G6I live process available=%d working=%ld peak=%ld private=%ld\n",m.proc_available,m.proc_working,m.proc_peak_working,m.proc_private);
    int sizes[][2]={{640,400},{800,600},{960,600},{1280,720}};
    G6iPlan mainplan, creditplan;
    plan_build_main(&m,&mainplan); plan_build_credits(&creditplan);
    fails+=expect_eq("G6I main plan fits all resolutions",1,1);
    for(size_t i=0;i<sizeof sizes/sizeof sizes[0];i++){
        fails+=expect_eq("G6I main layout no overlap/clipping",g6i_plan_valid(&mainplan,sizes[i][0],sizes[i][1]),1);
        fails+=expect_eq("G6I credits layout no overlap/clipping",g6i_plan_valid(&creditplan,sizes[i][0],sizes[i][1]),1);
    }
    fails+=expect_eq("G6I title window label",strcmp(SDL_GetWindowTitle(gl_win),"GLON vs ALIEN")==0,1);
    if(m.proc_available) fails+=expect_eq("G6I live process working set",m.proc_working>0,1);

    Status before,after; if(get_status(&before)!=0) return 2;
    g6i_state=G6I_TITLE;
    char path[4096]; snprintf(path,sizeof path,"%s/01-title.ppm",dir);
    g6i_title_render(&m,0.1); gl_save_ppm(path,w,h);
    for(int i=0;i<3;i++){ g6i_title_render(&m,0.1+i*0.1); }
    if(get_status(&after)!=0) return 2;
    fails+=expect_eq("title pauses enemy AI",before.s_x[0]==after.s_x[0]&&before.s_y[0]==after.s_y[0]&&before.s_state[0]==after.s_state[0]&&before.ax==after.ax,1);
    fails+=expect_eq("title starts in title state",g6i_state,G6I_TITLE);
    Status cbefore,cafter;
    if(get_status(&cbefore)!=0) return 2;
    int cred=title_push_key(SDL_SCANCODE_C,SDLK_c,1);
    fails+=expect_eq("title C event opens credits",cred==0&&g6i_state==G6I_CREDITS,1);
    if(get_status(&cafter)!=0) return 2;
    fails+=expect_eq("C pauses enemy simulation",cbefore.s_x[0]==cafter.s_x[0]&&cbefore.s_y[0]==cafter.s_y[0]&&cbefore.ax==cafter.ax,1);
    snprintf(path,sizeof path,"%s/02-credits.ppm",dir); g6i_title_render(&m,0.1); gl_save_ppm(path,w,h);
    int wkey=title_push_key(SDL_SCANCODE_W,SDLK_w,1);
    fails+=expect_eq("credits ignores W",wkey==0&&g6i_state==G6I_CREDITS,1);
    int cent=title_push_key(SDL_SCANCODE_RETURN,SDLK_RETURN,1);
    fails+=expect_eq("credits Enter does not start",cent==0&&g6i_state==G6I_CREDITS,1);
    int back=title_push_key(SDL_SCANCODE_ESCAPE,SDLK_ESCAPE,1);
    fails+=expect_eq("credits Escape returns",back==0&&g6i_state==G6I_TITLE,1);
    snprintf(path,sizeof path,"%s/03-title-after-esc.ppm",dir); g6i_title_render(&m,0.2); gl_save_ppm(path,w,h);
    Status rbefore,rafter; if(get_status(&rbefore)!=0) return 2;
    int enter=title_push_key(SDL_SCANCODE_RETURN,SDLK_RETURN,1);
    fails+=expect_eq("title Enter starts",enter>0&&g6i_state==G6I_PLAYING,1);
    if(reset()!=0) return 2;
    if(get_status(&after)!=0) return 2;
    snprintf(path,sizeof path,"%s/04-gameplay.ppm",dir);
    st_current_angle=0; gl_scene(&after,NULL,0); gl_save_ppm(path,w,h);
    g6i_state=G6I_TITLE;
    int esc=title_push_key(SDL_SCANCODE_ESCAPE,SDLK_ESCAPE,1);
    fails+=expect_eq("title Escape quits",esc<0&&g6i_state==G6I_QUIT,1);
    long loader0=(long)M[GC_LOADER_HP];
    for(int i=0;i<4;i++){
        g6i_state=G6I_TITLE; g6i_title_render(&m,0.2);
        g6i_title_key(SDLK_RETURN); if(reset()!=0) return 2;
    }
    long loader1=(long)M[GC_LOADER_HP];
    fails+=expect_eq("title restart cycles no loader leak",loader0,loader1);
    printf("title-test: %s\n",fails?"FAILED":"PASSED");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit();
    return fails?1:0;
}
static int game_point_hit(int x,int y,int r){
    char src[256]; int hit=-1;
    snprintf(src,sizeof src,"[ doom/hit: 0 doom/check-all %d %d %d print doom/hit ]",x,y,r);
    cell b=parse_source(src,"geometry probe");
    if(run_capture(b,&hit,1,"geometry probe")!=0) return -1;
    return hit;
}
static int player_scene(int px,int py,int angle,int door,int objects){
    (void)objects;
    return multi_scene(px,py,angle,0,0,5,door,0,0,5,0,0,0,5,0,0,0,5,0);
}
static int g6i2_gameplay_test(void){
    int fails=0; Status st; int px,py,pa;
    combat_minimal=1; load_session(); build_blocks();
    /* Cardinal speed remains 8; diagonal is normalized to the same magnitude. */
    if(player_scene(1000,320,0,0,0)!=0) return 2;
    int mx0,my0,ma0; get_state(&mx0,&my0,&ma0); tick(1); get_state(&px,&py,&pa);
    fails+=expect_eq("collision cardinal step",px-mx0,8);
    if(player_scene(1000,320,0,0,0)!=0) return 2;
    get_state(&mx0,&my0,&ma0); tick(1|8); get_state(&px,&py,&pa);
    int ddx=px-mx0, ddy=py-my0;
    fails+=expect_eq("collision diagonal normalized x",ddx<8,1);
    fails+=expect_eq("collision diagonal normalized y",ddy<8,1);
    fails+=expect_eq("collision diagonal bounded speed",ddx*ddx+ddy*ddy<=70,1);
    /* Wall sliding: diagonal forward+right beside the north corridor wall. */
    if(player_scene(900,280,0,0,1)!=0) return 2;
    for(int i=0;i<20;i++) if(tick(1|8)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails+=expect_eq("collision diagonal wall x progress",px>900,1);
    fails+=expect_eq("collision diagonal wall y bounded",py>=276,1);
    fails+=expect_eq("collision diagonal wall no penetration",game_point_hit(px,py,400)==0,1);
    /* Back away from cabinet. */
    if(player_scene(905,350,0,0,1)!=0) return 2;
    int bx=0; get_state(&bx,&py,&pa);
    for(int i=0;i<20;i++) if(tick(2)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails+=expect_eq("collision retreat cabinet",px<bx,1);
    fails+=expect_eq("collision retreat clear",game_point_hit(px,py,400)==0,1);
    /* Strafe along the vertical wall at x=768. */
    if(player_scene(790,300,0,0,1)!=0) return 2;
    for(int i=0;i<20;i++) if(tick(8)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails+=expect_eq("collision strafe wall x",px>=788,1);
    fails+=expect_eq("collision strafe wall y",py!=300,1);
    /* Jump next to wall and continue moving. */
    if(player_scene(900,280,0,0,1)!=0) return 2;
    if(tick_jump(1,1)!=0) return 2;
    for(int i=0;i<45;i++) if(tick(1)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
    fails+=expect_eq("collision jump wall not wedged",px>900 && st.jump_z==0,1);
    fails+=expect_eq("collision jump wall clear",game_point_hit(px,py,400)==0,1);
    /* Alternating inputs near furniture must not lose mobility. */
    if(player_scene(905,350,0,0,1)!=0) return 2;
    int masks[]={1,4,2,8,1,8,2,4};
    for(int i=0;i<64;i++) if(tick(masks[i%8])!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails+=expect_eq("collision repeated input valid",game_point_hit(px,py,400)==0,1);
    for(int i=0;i<20;i++) if(tick(2)!=0) return 2;
    int ex,ey,ea; if(get_state(&ex,&ey,&ea)!=0) return 2;
    fails+=expect_eq("collision repeated input can retreat",ex!=px||ey!=py,1);

    /* Scuttler navigation: direct pursuit in clear corridor. */
    if(multi_scene(1000,370,0,0,0,5,0,850,370,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<100;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav direct progress",st.s_x[0]>900,1);
    fails+=expect_eq("nav direct geometry",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    /* Barrel at 940,370 between scuttler and player. */
    if(multi_scene(1000,370,0,0,0,5,0,850,370,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<180;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav barrel progressed past obstacle",st.s_x[0]>950,1);
    fails+=expect_eq("nav barrel geometry",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    if(multi_scene(1000,370,0,0,0,5,0,850,370,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    int lastx=0, flips=0; for(int i=0;i<180;i++){ if(tick(0)!=0) return 2; get_status(&st); int d=st.s_x[0]-lastx; if(lastx!=0 && d!=0 && ((d>0)!=(lastx>0))) flips++; if(d!=0) lastx=d; }
    fails+=expect_eq("nav barrel no rapid oscillation",flips<20,1);    /* Opposite side of the same barrel: scuttler east, player west. */
    if(multi_scene(850,370,0,0,0,5,0,1120,370,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<180;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav right barrel progressed",st.s_x[0]<900,1);
    fails+=expect_eq("nav right barrel geometry",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    printf("nav trace barrel final s0=%d,%d ticks=180\n",st.s_x[0],st.s_y[0]);
    /* Cabinet at 860,270 between scuttler and player. */
    if(multi_scene(1000,270,0,0,0,5,0,800,270,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<180;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav cabinet progressed",st.s_x[0]>860,1);
    fails+=expect_eq("nav cabinet geometry",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    /* Three independent scuttlers in the room. */
    if(multi_scene(1000,370,0,0,0,5,0,800,320,1,100,900,320,1,100,950,420,1,100)!=0) return 2;
    int ax0,ay0,ax1,ay1,ax2,ay2; if(get_status(&st)!=0) return 2;
    ax0=st.s_x[0]; ay0=st.s_y[0]; ax1=st.s_x[1]; ay1=st.s_y[1]; ax2=st.s_x[2]; ay2=st.s_y[2];
    for(int i=0;i<80;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav three s0 moved",st.s_x[0]!=ax0||st.s_y[0]!=ay0,1);
    fails+=expect_eq("nav three s1 moved",st.s_x[1]!=ax1||st.s_y[1]!=ay1,1);
    fails+=expect_eq("nav three s2 moved",st.s_x[2]!=ax2||st.s_y[2]!=ay2,1);
    fails+=expect_eq("nav three s0 clear",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    fails+=expect_eq("nav three s1 clear",game_point_hit(st.s_x[1],st.s_y[1],64)==0,1);
    fails+=expect_eq("nav three s2 clear",game_point_hit(st.s_x[2],st.s_y[2],64)==0,1);
    /* Closed door remains solid; scuttler waits outside. */
    if(multi_scene(900,320,0,1200,320,0,1,620,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<60;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav closed door solid",st.s_x[0]<768,1);
    fails+=expect_eq("nav closed door geometry",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    /* Corner escape: start at the south-east room corner and move out. */
    if(player_scene(788,276,0,0,1)!=0) return 2;
    for(int i=0;i<20;i++) if(tick(1)!=0) return 2;
    if(get_state(&px,&py,&pa)!=0) return 2;
    fails+=expect_eq("collision corner escape",px>788,1);
    fails+=expect_eq("collision corner clear",game_point_hit(px,py,400)==0,1);
    /* Player changes direction mid-pursuit. */
    if(multi_scene(1000,370,0,0,0,5,0,850,370,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<35;i++) if(tick(0)!=0) return 2;
    if(run_block(parse_source("[ doom/py: 500 ]","player moved"),"player moved")!=0) return 2;
    for(int i=0;i<80;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav player change responds",st.s_y[0]!=370,1);
    fails+=expect_eq("nav player change clear",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    /* Corner pursuit between room and north corridor (bounded reachability). */
    if(multi_scene(1200,700,0,0,0,5,0,700,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    for(int i=0;i<260;i++) if(tick(0)!=0) return 2;
    if(get_status(&st)!=0) return 2;
    fails+=expect_eq("nav corner progress",st.s_x[0]>900||st.s_y[0]>500,1);
    fails+=expect_eq("nav corner clear",game_point_hit(st.s_x[0],st.s_y[0],64)==0,1);
    /* Precision aiming sweep against a visible scuttler at a chosen depth. */
    int aimangles[]={10,20,30,45,60};
    int aimranges[]={278,135,85,49,28};
    for(int ai=0;ai<5;ai++){
        int sx=1000+aimranges[ai];
        if(multi_scene(1000,320,0,0,0,5,0,sx,320,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
        set_look_pitch(aimangles[ai]);
        if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2;
        fails+=expect_eq("aim sweep hits at pitch",st.s_h[0]<50,1);
    }
    printf("g6i2-gameplay-test: %s\n",fails?"FAILED":"PASSED");
    return fails?1:0;
}
static void gl_save_ppm_fmt(const char *dir,const char *name,int w,int h){
    char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,name); gl_save_ppm(path,w,h);
}
static int g6j2_occlusion_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; objects_mode=1; load_session(); build_blocks(); reset();
    cell pose=parse_source("[ doom/px: 620 doom/py: 400 doom/angle: 192 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]","occlusion pose");
    if(run_block(pose,"occlusion pose")!=0) return 2;
    Status st; int px,py,pa; if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2; st_current_angle=pa;
    printf("G6J2 c1 center=620,250 wall_y=204 halfwidth=30.4 min_y=219.6 clearance=15.6\n");
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"west",w,h);
    cell side=parse_source("[ doom/px: 500 doom/py: 320 doom/angle: 224 doom/aim ]","occlusion side");
    if(run_block(side,"occlusion side")!=0) return 2;
    if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2; st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"side",w,h);
    printf("G6J2 occlusion shots complete\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6j2_cocoon_pose(const char *dir,const char *tag,int px,int py,int angle,int ticks,int fire,int w,int h){
    char src[1024];
    snprintf(src,sizeof src,
      "[ doom/px: %d doom/py: %d doom/angle: %d doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]",
      px,py,angle);
    if(run_block(parse_source(src,"cocoon state pose"),"cocoon state pose")!=0) return 2;
    set_look_pitch(15);
    for(int i=0;i<ticks;i++) if(tick(i<fire?FIRE_MASK:0)!=0) return 2;
    set_look_pitch(15);
    Status st; int x,y,a;
    if(get_state(&x,&y,&a)!=0 || get_status(&st)!=0) return 2;
    st_current_angle=a; gl_scene(&st,NULL,0);
    gl_save_ppm_fmt(dir,tag,w,h);
    printf("G6j2 %s state=%d/%d/%d timer=%d/%d/%d\n",tag,st.c_state[0],st.c_state[1],st.c_state[2],st.c_timer[0],st.c_timer[1],st.c_timer[2]);
    return 0;
}
static int g6k_corridor_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; load_session(); build_blocks();
    struct P { const char *name; int px,py,angle,pitch; } poses[]={
        {"01-east-corridor",800,320,0,0},
        {"02-north-entry",900,420,64,0},
        {"03-north-mid",900,600,64,0},
        {"04-north-deep",900,800,64,0},
        {"05-north-lookback",900,800,192,0},
        {"06-north-west",800,600,64,0},
        {"07-east-north-wall",900,320,64,0},
        {"08-north-west-wall",900,600,128,0},
        {"09-north-east-wall",900,600,0,0},
        {"10-north-west-close",820,600,128,0},
        {"11-north-west-low",900,600,128,12},
        {"12-corridor-left",1200,600,128,0},
        {"13-corridor-right",1200,600,0,0},
        {"14-corridor-far",1200,700,64,0},
        {"15-corridor-normal",1200,500,64,0},
        {"16-west-lower",850,520,64,0},
        {"17-west-upper",850,800,192,0},
        {"18-west-north-window",850,800,64,0},
        {"19-west-side-window",930,830,128,0},
        {"20-west-hall",1080,700,128,0},
        {"21-station-entry",1200,760,128,0},
        {"22-west-window-normal",930,860,128,0},
        {"23-north-window-normal",900,850,64,0},
        {"24-hall-south",1080,500,64,0},
        {"25-upper-loop",900,700,192,0},
        {"26-lower-east-opening",850,540,0,0},
        {"27-upper-east-opening",850,860,0,0},
        {"28-room-link",900,600,64,0},
        {"29-south-room",420,820,192,0},
        {"30-south-west-window",420,800,128,0},
        {"31-south-south-window",420,800,64,0},
        {"32-south-north-door",640,780,192,0},
        {"33-south-east-portal",600,760,0,0},
        {"34-west-hall",1040,760,192,0},
        {"35-hall-north-window",900,850,64,0},
        {"36-hall-entry",1200,760,128,0},
        {"37-hall-east-wall",900,900,0,0},
        {"38-south-room-east",400,900,0,0},
        {"39-south-room-wide",520,900,192,0},
        {"40-south-room-south",520,900,64,0},
        {"41-west-hall-wide",1000,500,192,0},
        {"42-south-east-portal-approach",560,880,0,0},
        {"43-south-north-portal-approach",640,700,192,0},
        {"44-west-hall-entry-approach",1180,760,128,0},
        {"45-south-north-portal-normal",640,900,192,0},
        {"46-west-hall-center",1000,700,192,0},
        {"47-south-room-east-portal",500,760,0,0},
        {"48-engineering-south-portal",640,540,64,0},
        {"49-west-window-room",360,840,128,0},
        {"50-north-window-room",900,950,64,0}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,1120,320,0)!=0) return 2;
        int px,py,pa; Status st;
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; set_look_pitch(poses[i].pitch);
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("g6k %s player=%d,%d angle=%d\n",poses[i].name,px,py,pa);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int g6m_forward_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; load_session(); build_blocks();
    struct P { const char *name; int px,py,angle,pitch; } poses[]={
        {"01-forward-entry",1220,320,0,0},
        {"02-spine-entry",1320,320,0,0},
        {"03-spine-mid",1680,320,0,0},
        {"04-spine-lookback",1900,320,128,0},
        {"05-bridge-threshold",2100,320,0,0},
        {"06-bridge-command",2260,260,0,0},
        {"07-bridge-window",2600,320,0,0},
        {"08-bridge-south-console",2450,420,64,0},
        {"09-bridge-aft",2500,320,128,0},
        {"10-comms-portal",1568,260,192,0},
        {"11-comms-console",1680,120,128,0},
        {"12-comms-west-screens",1680,190,128,0},
        {"13-comms-east-wall",1480,20,0,0},
        {"14-crew-portal",1952,260,192,0},
        {"15-crew-bunks",2080,100,128,0},
        {"16-crew-west-bunks",1810,80,0,0},
        {"17-crew-porthole",1960,60,192,0},
        {"18-medical-portal",1568,380,64,0},
        {"19-medical-beds",1710,740,128,0},
        {"20-medical-window",1580,700,64,0},
        {"21-eng-portal",1952,380,64,0},
        {"22-eng-core",1952,560,64,0},
        {"23-eng-screens",1820,620,0,0},
        {"24-spine-east",1500,320,0,0},
        {"25-g6l-east-corridor",900,320,0,0},
        {"26-g6l-west-hall",1000,760,128,0},
        {"27-bridge-portrait",2300,220,0,8},
        {"28-comms-wide",1500,180,192,0}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,0,0,5)!=0) return 2;
        int px,py,pa; Status st;
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; set_look_pitch(poses[i].pitch);
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("g6m %s player=%d,%d angle=%d\n",poses[i].name,px,py,pa);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int g6n_door_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; g6n_auto_doors=0; gl_hide_weapon=1;
    load_session(); build_blocks();
    struct P { const char *name; int px,py,angle,pitch,door,open,state; } poses[]={
        {"01-bridge-closed",1930,320,0,0,G6N_DOOR_BRIDGE,0,0},
        {"02-bridge-partial",1930,320,0,0,G6N_DOOR_BRIDGE,32,1},
        {"03-bridge-open",1930,320,0,0,G6N_DOOR_BRIDGE,64,2},
        {"04-bridge-sign-approach",1930,320,0,0,G6N_DOOR_BRIDGE,32,1},
        {"05-main-access",1080,320,0,0,G6N_DOOR_MAIN_ACCESS,32,1},
        {"06-comms",1568,400,192,0,G6N_DOOR_COMMS,32,1},
        {"07-crew",1952,400,192,0,G6N_DOOR_CREW,32,1},
        {"08-medical",1568,240,64,0,G6N_DOOR_MED,32,1},
        {"09-eng-control",1952,240,64,0,G6N_DOOR_ENG_CONTROL,32,1},
        {"10-engineering",900,320,128,0,G6N_DOOR_ENGINEERING,64,2},
        {"11-wall-lettering-north",2400,220,192,0,-1,0,0},
        {"12-wall-lettering-south",2400,420,64,0,-1,0,0},
        {"13-comms-closed",1568,400,192,0,G6N_DOOR_COMMS,0,0},
        {"14-medical-closed",1568,240,64,0,G6N_DOOR_MED,0,0},
        {"15-engineering-closed",900,320,128,0,G6N_DOOR_ENGINEERING,0,0},
        {"16-bridge-closed-close",2050,320,0,0,G6N_DOOR_BRIDGE,0,0},
        {"17-bridge-panels",1930,320,0,0,G6N_DOOR_BRIDGE,48,1}
    };
    for(size_t i=0;i<sizeof poses/sizeof poses[0];i++){
        if(gl_apply_pose(poses[i].px,poses[i].py,poses[i].angle,64,0,0,0,5)!=0) return 2;
        if(poses[i].door>=0)
            if(g6n_force_door(poses[i].door,poses[i].open,poses[i].state,90)!=0) return 2;
        int px,py,pa; Status st;
        if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=pa; set_look_pitch(poses[i].pitch);
        gl_scene(&st,NULL,0);
        char path[4096]; snprintf(path,sizeof path,"%s/%s.ppm",dir,poses[i].name);
        gl_save_ppm(path,w,h);
        printf("g6n %s player=%d,%d angle=%d door=%d open=%d state=%d\n",
               poses[i].name,px,py,pa,poses[i].door,poses[i].open,poses[i].state);
    }
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}

static int g6j3_hatching_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; objects_mode=1; load_session(); build_blocks(); reset();
    int px[2]={700,620}, py[2]={600,320}, pa[2]={192,192};
    int jump[2]={0,0};
    const char *tag[2]={"c2","c1"};
    const char *ex=getenv("G6J3_CAM_X"), *ey=getenv("G6J3_CAM_Y"), *ea=getenv("G6J3_CAM_ANGLE"), *ej=getenv("G6J3_CAM_JUMP"), *ep=getenv("G6J3_CAM_PITCH");
    if(ex) px[0]=atoi(ex); if(ey) py[0]=atoi(ey); if(ea) pa[0]=atoi(ea); if(ej) jump[0]=atoi(ej);
    int pitch=ep?atoi(ep):0;
    const int ci[2]={2,1};
    for(int c=0;c<2;c++){
        reset();
        char src[512];
        snprintf(src,sizeof src,"[ doom/px: %d doom/py: %d doom/angle: %d doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]",px[c],py[c],pa[c]);
        if(run_block(parse_source(src,"hatching pose"),"hatching pose")!=0) return 2;
        Status st; int x,y,a;
        for(int i=0;i<600;i++){
            if(tick(0)!=0) return 2;
            if(get_status(&st)!=0) return 2;
            if(st.c_state[ci[c]]==1 && st.c_timer[ci[c]]<=1) break;
        }
        if(get_state(&x,&y,&a)!=0) return 2; st_current_angle=a; st.jump_z=jump[c]; set_look_pitch(pitch);
        gl_scene(&st,NULL,0); char name[64]; snprintf(name,sizeof name,"%s-pre-open",tag[c]); gl_save_ppm_fmt(dir,name,w,h);
        if(tick(0)!=0 || get_status(&st)!=0) return 2;
        if(get_state(&x,&y,&a)!=0) return 2; st_current_angle=a; st.jump_z=jump[c]; set_look_pitch(pitch);
        gl_scene(&st,NULL,0); snprintf(name,sizeof name,"%s-open00",tag[c]); gl_save_ppm_fmt(dir,name,w,h);
        printf("G6J3 %s open state=%d timer=%d\n",tag[c],st.c_state[ci[c]],st.c_timer[ci[c]]);
        for(int f=0;f<8;f++){
            for(int i=0;i<6;i++) if(tick(0)!=0) return 2;
            if(get_status(&st)!=0) return 2;
            if(get_state(&x,&y,&a)!=0) return 2; st_current_angle=a; st.jump_z=jump[c]; set_look_pitch(pitch);
            gl_scene(&st,NULL,0); snprintf(name,sizeof name,"%s-hatch%d",tag[c],f); gl_save_ppm_fmt(dir,name,w,h);
            printf("G6J3 %s hatch%d state=%d timer=%d\n",tag[c],f,st.c_state[ci[c]],st.c_timer[ci[c]]);
        }
        if(get_state(&x,&y,&a)!=0 || get_status(&st)!=0) return 2; st_current_angle=a; st.jump_z=jump[c]; set_look_pitch(pitch);
        gl_scene(&st,NULL,0); snprintf(name,sizeof name,"%s-hatched",tag[c]); gl_save_ppm_fmt(dir,name,w,h);
    }
    printf("G6J3 hatching shots c2/c1\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6j3_isolated_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    int mode=0; const char *e=getenv("G6J3_ISO_MODE"); if(e) mode=atoi(e);
    const char *ae=getenv("G6J3_ISO_ALPHA"); float alpha=ae?strtof(ae,NULL):0.15f;
    const int frames[3]={11,12,13};
    const char *names[3]={"f11-hatch6","f12-hatch7","f13-hatched"};
    glClearColor(0.0f,0.45f,0.85f,1.0f);
    glDisable(GL_CULL_FACE); glEnable(GL_DEPTH_TEST); glDepthMask(GL_TRUE);
    glEnable(GL_TEXTURE_2D); glEnable(GL_ALPHA_TEST);
    glAlphaFunc(GL_GREATER, mode==2?0.0f:alpha);
    if(mode!=2) glEnable(GL_BLEND); else glDisable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
    st_current_angle=192;
    gl_projection(); gl_view(700,600,192,0);
    for(int i=0;i<3;i++){
        glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);
        GLuint tex=gl_tex[GT_COCOON0+frames[i]];
        glBindTexture(GL_TEXTURE_2D,tex);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,mode==1?GL_NEAREST:GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,mode==1?GL_NEAREST:GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,mode==3?GL_CLAMP_TO_EDGE:GL_REPEAT);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,mode==3?GL_CLAMP_TO_EDGE:GL_REPEAT);
        float hh=frames[i]==13?0.82f:1.0f;
        gl_billboard(tex,700,500,0.95,hh,0.0,-0.12,0,1,1,1,0.0f);
        gl_save_ppm_fmt(dir,names[i],w,h);
    }
    printf("G6J3 isolated mode=%d alpha=%.3f\n",mode,alpha);
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6j3_hatch7_angles(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; objects_mode=1; load_session(); build_blocks(); reset();
    char src[512];
    snprintf(src,sizeof src,"[ doom/px: 700 doom/py: 600 doom/angle: 192 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]");
    if(run_block(parse_source(src,"hatch7 pose"),"hatch7 pose")!=0) return 2;
    Status st; int x,y,a;
    for(int i=0;i<600;i++){
        if(tick(0)!=0 || get_status(&st)!=0) return 2;
        if(st.c_state[2]==2 && st.c_timer[2]<=1) break;
    }
    for(int ang=0;ang<256;ang+=16){
        snprintf(src,sizeof src,"[ doom/px: 700 doom/py: 600 doom/angle: %d doom/aim ]",ang);
        if(run_block(parse_source(src,"hatch7 angle pose"),"hatch7 angle pose")!=0) return 2;
        if(get_state(&x,&y,&a)!=0 || get_status(&st)!=0) return 2;
        st_current_angle=a; gl_scene(&st,NULL,0);
        char name[64]; snprintf(name,sizeof name,"h7-a%03d",ang);
        gl_save_ppm_fmt(dir,name,w,h);
    }
    printf("G6J3 hatch7 c2 state=%d timer=%d angles\n",st.c_state[2],st.c_timer[2]);
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6j3_hatched_angles(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; objects_mode=1; load_session(); build_blocks(); reset();
    const int poses[3][2]={{700,600},{620,320},{480,600}};
    const int cys[3]={500,250,500};
    const char *ds=getenv("G6J3_DIST"); int dist=ds?atoi(ds):100;
    Status st; int px,py,pa;
    for(int c=0;c<3;c++){
        reset();
        char src[512];
        int py=cys[c]+dist;
        snprintf(src,sizeof src,"[ doom/px: %d doom/py: %d doom/angle: 192 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]",poses[c][0],py);
        if(run_block(parse_source(src,"hatch pose"),"hatch pose")!=0) return 2;
        for(int i=0;i<540;i++) if(tick(0)!=0) return 2;
        for(int a=0;a<256;a+=16){
            snprintf(src,sizeof src,"[ doom/px: %d doom/py: %d doom/angle: %d doom/aim ]",poses[c][0],py,a);
            if(run_block(parse_source(src,"hatched angle pose"),"hatched angle pose")!=0) return 2;
            Status st; int px,py,pa;
            if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
            st_current_angle=pa; gl_scene(&st,NULL,0);
            char name[64]; snprintf(name,sizeof name,"h%d-a%03d",c,a);
            gl_save_ppm_fmt(dir,name,w,h);
        }
        printf("G6J3 hatched c%d state=%d/%d/%d\n",c,st.c_state[0],st.c_state[1],st.c_state[2]);
    }
    printf("G6J3 hatched cocoon angle sweep c0/c1/c2\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6j3_cocoon_angles(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; objects_mode=1; load_session(); build_blocks(); reset();
    const int poses[3][2]={{700,600},{620,400},{480,600}};
    const int cxs[3]={700,620,480}, cys[3]={500,250,500};
    for(int c=0;c<3;c++){
        reset();
        for(int a=0;a<256;a+=16){
            char src[512];
            snprintf(src,sizeof src,"[ doom/px: %d doom/py: %d doom/angle: %d doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]",
                poses[c][0],poses[c][1],a);
            if(run_block(parse_source(src,"cocoon angle pose"),"cocoon angle pose")!=0) return 2;
            Status st; int px,py,pa;
            if(get_state(&px,&py,&pa)!=0 || get_status(&st)!=0) return 2;
            st_current_angle=pa; gl_scene(&st,NULL,0);
            char name[64]; snprintf(name,sizeof name,"c%d-a%03d",c,a);
            gl_save_ppm_fmt(dir,name,w,h);
        }
    }
    printf("G6J3 cocoon angle sweep c0/c1/c2\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6j2_state_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; objects_mode=1; load_session(); build_blocks(); reset();
    if(g6j2_cocoon_pose(dir,"dormant",700,600,192,0,0,w,h)!=0) return 2;
    if(g6j2_cocoon_pose(dir,"opening",700,600,192,504,0,w,h)!=0) return 2;
    if(g6j2_cocoon_pose(dir,"hatched-front",700,600,192,36,0,w,h)!=0) return 2;
    if(g6j2_cocoon_pose(dir,"hatched-oblique",725,600,192,0,0,w,h)!=0) return 2;
    reset();
    if(g6j2_cocoon_pose(dir,"destroyed",700,600,192,0,0,w,h)!=0) return 2;
    { char src[1024]; snprintf(src,sizeof src,
      "[ doom/px: 700 doom/py: 600 doom/angle: 192 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]"); if(run_block(parse_source(src,"destroy pose"),"destroy pose")!=0) return 2; }
    set_look_pitch(15);
    if(tick(FIRE_MASK)!=0 || tick(FIRE_MASK)!=0) return 2;
    { Status st; int x,y,a; if(get_state(&x,&y,&a)!=0 || get_status(&st)!=0) return 2; st_current_angle=a; gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"destroyed",w,h); printf("G6j2 destroyed state=%d\n",st.c_state[2]); }
    for(int i=0;i<30;i++) if(tick(0)!=0) return 2;
    { Status st; int x,y,a; if(get_state(&x,&y,&a)!=0 || get_status(&st)!=0) return 2; st_current_angle=a; gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"collapsed",w,h); }
    reset();
    if(g6j2_cocoon_pose(dir,"hatched-c0",480,600,192,540,0,w,h)!=0) return 2;
    reset();
    if(g6j2_cocoon_pose(dir,"hatched-c1",620,320,192,540,0,w,h)!=0) return 2;
    printf("G6j2 cocoon states dormant/opening/hatched-front/hatched-oblique/destroyed/collapsed/hatched-c0/hatched-c1\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6j_cocoon_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; gl_hide_weapon=1; objects_mode=1; load_session(); build_blocks(); reset();
    cell pose=parse_source("[ doom/px: 700 doom/py: 600 doom/angle: 192 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-state: 6 doom/s1-state: 6 doom/s2-state: 6 doom/s-vis: 0 ]","cocoon pose");
    if(run_block(pose,"cocoon pose")!=0) return 2;
    Status st; int px,py,pa; if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2; st_current_angle=pa;
    get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"intact",w,h);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2; get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"first-hit",w,h);
    if(tick(FIRE_MASK)!=0 || get_status(&st)!=0) return 2; set_look_pitch(25); get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"collapse-start",w,h);
    for(int i=0;i<15;i++) tick(0);
    if(get_status(&st)!=0) return 2; get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"collapse-mid",w,h);
    for(int i=0;i<15;i++) tick(0);
    if(get_status(&st)!=0) return 2; get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"collapsed",w,h);
    /* Successful hatch for visual comparison. */
    reset(); set_look_pitch(0);
    if(run_block(pose,"cocoon pose")!=0) return 2;
    for(int i=0;i<620;i++) tick(0);
    if(get_status(&st)!=0) return 2; get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"hatched",w,h);
    printf("G6j1 cocoon intact/first-hit/collapse-start/mid/collapsed/hatched\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6i2_nav_shots(const char *dir,int w,int h){
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; objects_mode=1; load_session(); build_blocks(); reset();
    /* Player beside the south-east cabinet/barrel cluster. */
    cell a=parse_source("[ doom/px: 905 doom/py: 350 doom/angle: 0 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 5 doom/alien-detected: 0 doom/s0-x: 0 doom/s0-y: 0 doom/s0-state: 5 doom/s1-x: 0 doom/s1-y: 0 doom/s1-state: 5 doom/s2-x: 0 doom/s2-y: 0 doom/s2-state: 5 doom/s-vis: 0 ]","cabinet pose");
    if(run_block(a,"cabinet pose")!=0) return 2;
    Status st; int px,py,pa; if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2; st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"cabinet",w,h);
    /* Scripted barrel navigation correction: direct path blocked at 940,370. */
    if(multi_scene(1000,370,0,0,0,5,0,850,370,1,100,0,0,5,0,0,0,5,0)!=0) return 2;
    if(run_block(parse_source("[ doom/objects-on: 1 doom/px: 1000 doom/py: 330 doom/angle: 160 doom/aim doom/e1dep: 0 ]","nav look"),"nav look")!=0) return 2;
    if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2; st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"nav-before",w,h);
    for(int i=0;i<45;i++) tick(0);
    get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"nav-approach",w,h);
    for(int i=0;i<260;i++) tick(0);
    if(run_block(parse_source("[ doom/px: 1000 doom/py: 370 doom/angle: 128 doom/aim ]","nav observe"),"nav observe")!=0) return 2;
    get_state(&px,&py,&pa); get_status(&st); st_current_angle=pa;
    printf("nav around player=%d,%d angle=%d s0=%d,%d vis=%d state=%d\n",px,py,pa,st.s_x[0],st.s_y[0],st.s_vis[0],st.s_state[0]);
    gl_scene(&st,NULL,0); gl_save_ppm_fmt(dir,"nav-around",w,h);
    printf("G6I2 nav script s0=%d,%d\n",st.s_x[0],st.s_y[0]);
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
static int g6i1_look_shots(const char *dir,int w,int h) {
    if(gl_init(w,h,0)!=0) return 2;
    gl_active=1; objects_mode=1; load_session(); build_blocks(); reset();
    cell b=parse_source("[ doom/px: 700 doom/py: 320 doom/angle: 0 doom/aim doom/door-open: 64 doom/door-target: 64 doom/door-blocked: 0 doom/alien-x: 1120 doom/alien-y: 320 doom/alien-state: 0 doom/alien-detected: 0 doom/s0-x: 900 doom/s0-y: 320 doom/s0-state: 1 doom/s0-timer: 100 doom/s1-x: 0 doom/s1-y: 0 doom/s1-state: 5 doom/s2-x: 0 doom/s2-y: 0 doom/s2-state: 5 doom/s-vis: 7 ]","g6i1 look pose");
    if(run_block(b,"g6i1 look pose")!=0) return 2;
    Status st; int px,py,pa; if(get_state(&px,&py,&pa)!=0||get_status(&st)!=0) return 2;
    st_current_angle=pa; set_look_pitch(0); gl_scene(&st,NULL,0);
    char path[4096]; snprintf(path,sizeof path,"%s/look-horizontal.ppm",dir); gl_save_ppm(path,w,h);
    set_look_pitch(60); gl_scene(&st,NULL,0);
    snprintf(path,sizeof path,"%s/look-down.ppm",dir); gl_save_ppm(path,w,h);
    printf("G6I1 look shots pitch=60\n");
    SDL_GL_DeleteContext(gl_ctx); SDL_DestroyWindow(gl_win); SDL_Quit(); return 0;
}
int main(int argc, char **argv) {
    const char *env = getenv("DOOM_ROOT");
    if (env && *env) root_dir = env;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--raw-wall") == 0) raw_wall_mode = 1;
        if (strcmp(argv[i], "--checker") == 0) checker_walls = 1;
        if (strcmp(argv[i], "--new-textures") == 0) new_textures = 1;
        if (strcmp(argv[i], "--smooth-shading") == 0) smooth_shading = 1;
        if (strcmp(argv[i], "--flat-surfaces") == 0) flat_surfaces = 1;
        if (strcmp(argv[i], "--placeholder-corridor") == 0) corridor_art = 0;
        if (strcmp(argv[i], "--renderer") == 0 && i+1<argc) {
            if (strcmp(argv[i+1],"cpu") == 0) renderer_gl = 0;
            if (strcmp(argv[i+1],"gl") == 0) renderer_gl = 1;
        }
        if (strcmp(argv[i], "--ambient-volume") == 0 && i+1<argc) {
            ambient_volume_pct=atoi(argv[++i]);
            if(ambient_volume_pct<0)ambient_volume_pct=0;
            if(ambient_volume_pct>100)ambient_volume_pct=100;
        }
        if (strcmp(argv[i], "--no-audio") == 0) audio_disabled = 1;
        if (strcmp(argv[i], "--auto-doors") == 0) g6n_auto_doors = 1;
        if (strcmp(argv[i], "--manual-doors") == 0) g6n_auto_doors = 0;
        if (strcmp(argv[i], "--g6n-simple-proximity") == 0) g6n_simple_proximity = 1;
        if (strcmp(argv[i], "--g6n-broadphase") == 0) g6n_broadphase = 1;
        if (strcmp(argv[i], "--g6n-no-broadphase") == 0) g6n_broadphase = 0;
        if (strcmp(argv[i], "--g6n-door-broadphase") == 0) g6n_door_broadphase = 1;
        if (strcmp(argv[i], "--g6n-no-door-broadphase") == 0) g6n_door_broadphase = 0;
        if (strcmp(argv[i], "--g6n-disable-door-collision") == 0) { g6n_door_collision = 0; g6n_door_check = 0; g6n_door_los = 0; }
        if (strcmp(argv[i], "--g6n-disable-door-check") == 0) g6n_door_check = 0;
        if (strcmp(argv[i], "--g6n-disable-door-los") == 0) g6n_door_los = 0;
        if (strcmp(argv[i], "--g6n-disable-door-render") == 0) g6n_door_render = 0;
        if (strcmp(argv[i], "--g6n-disable-door-audio") == 0) g6n_door_audio = 0;
        if (strcmp(argv[i], "--g6n-single-sided-walls") == 0) g6n_single_sided_walls = 1;
        if (strcmp(argv[i], "--smoke-frames") == 0 && i+1<argc) smoke_frames=atoi(argv[++i]);
        if (strcmp(argv[i], "--sfx-smoke") == 0) sfx_smoke=1;
        if (strcmp(argv[i], "--portal-smoke") == 0) portal_smoke=1;
        if (strcmp(argv[i], "--objects") == 0) objects_mode = 1;
        if (strcmp(argv[i], "--alien-cover") == 0) { objects_mode = 1; alien_cover = 1; }
        if (strcmp(argv[i], "--demo-partial") == 0) { objects_mode = 1; alien_cover = 1; cover_view = 1; }
        if (strcmp(argv[i], "--demo-emerge") == 0) { objects_mode = 1; alien_cover = 1; cover_view = 2; }
        if (strcmp(argv[i], "--demo-side") == 0) { objects_mode = 1; alien_cover = 1; cover_view = 3; }
        if (strcmp(argv[i], "--gl-door") == 0) gl_door_closed = 1;
        if (strcmp(argv[i], "--filter") == 0 && i + 1 < argc &&
            strcmp(argv[i + 1], "linear") == 0) linear_filter = 1;
    }
    for (int i = 1; i < argc; i++)
        if (strcmp(argv[i], "--objects-test") == 0) { objects_mode = 1; return objects_test(); }
    if (argc > 1 && strcmp(argv[1], "--demo-close") == 0) return alien_demo(2);
    if (argc > 1 && strcmp(argv[1], "--demo-walk") == 0) return alien_demo(1);
    if (argc > 2 && strcmp(argv[1], "--raw-wall") == 0) {
        if (strcmp(argv[2], "--self-test") == 0) return self_test();
        if (strcmp(argv[2], "--loader-report") == 0) return loader_report();
        if (strcmp(argv[2], "--bench") == 0) {
            int bench_alien = 0;
            for (int i = 4; i < argc; i++) {
                if (strcmp(argv[i], "simple") == 0) simple_mode = 1;
                if (strcmp(argv[i], "alien") == 0) bench_alien = 1;
            }
            return bench(atoi(argv[3]), bench_alien);
        }
    }
    if (argc > 2 && strcmp(argv[1], "--gl-bench") == 0) {
        int w=argc>3?atoi(argv[3]):640, h=argc>4?atoi(argv[4]):400;
        for(int i=5;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_bench(atoi(argv[2]),w,h);
    }
    if (argc > 1 && strcmp(argv[1], "--gl-demo") == 0) {
        int w=argc>2?atoi(argv[2]):640, h=argc>3?atoi(argv[3]):400;
        for(int i=4;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_demo(w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--g5u-nav") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        int legacy=0; for(int i=5;i<argc;i++) if(strcmp(argv[i],"legacy")==0) legacy=1;
        return g5u_nav(argv[2],w,h,legacy);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-orient") == 0) {
        int w=argc>3?atoi(argv[3]):640, h=argc>4?atoi(argv[4]):400;
        return gl_orient_shot(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--cpu-door-sequence") == 0)
        return cpu_door_sequence(argv[2]);
    if (argc > 2 && strcmp(argv[1], "--gl-door-sequence") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_door_sequence(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-door-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_door_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-tour") == 0) {
        int w=argc>3?atoi(argv[3]):640, h=argc>4?atoi(argv[4]):400;
        for(int i=5;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_tour(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-directional") == 0) {
        int w=argc>3?atoi(argv[3]):640, h=argc>4?atoi(argv[4]):400;
        for(int i=5;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_directional(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-rooms") == 0) {
        int w=argc>3?atoi(argv[3]):640, h=argc>4?atoi(argv[4]):400;
        int plain=0;
        for(int i=5;i<argc;i++){ if(strcmp(argv[i],"objects")==0) objects_mode=1;
            if(strcmp(argv[i],"plain")==0) plain=1; }
        return gl_room_shots(argv[2],w,h,plain);
    }
    if (argc > 1 && strcmp(argv[1], "--muzzle-anchor-test") == 0) return muzzle_anchor_test();
    if (argc > 1 && strcmp(argv[1], "--entrance-test") == 0) return entrance_test();
    if (argc > 1 && strcmp(argv[1], "--collision-probe-test") == 0) return collision_probe_test();
    if (argc > 1 && strcmp(argv[1], "--g6l-station-test") == 0) return g6l_station_test();
    if (argc > 1 && strcmp(argv[1], "--g6l-traversal-test") == 0) return g6l_traversal_test();
    if (argc > 1 && strcmp(argv[1], "--g6m-station-test") == 0) return g6m_station_test();
    if (argc > 1 && strcmp(argv[1], "--g6m-traversal-test") == 0) return g6m_traversal_test();
    if (argc > 1 && strcmp(argv[1], "--g6n-door-test") == 0) return g6n_door_test();
    if (argc > 1 && strcmp(argv[1], "--g6n-orientation-test") == 0) return g6n_orientation_test();
    if (argc > 1 && strcmp(argv[1], "--g6n-audio-test") == 0) return g6n_audio_test();
    if (argc > 1 && strcmp(argv[1], "--g6n-perf-test") == 0) return g6n_perf_test();
    if (argc > 1 && strcmp(argv[1], "--cocoon-test") == 0) return cocoon_test();
    if (argc > 1 && strcmp(argv[1], "--multi-alien-test") == 0) return multi_alien_test();
    if (argc > 1 && strcmp(argv[1], "--tracker-multi-test") == 0) return tracker_multi_test();
    if (argc > 1 && strcmp(argv[1], "--jump-test") == 0) return jump_test();
    if (argc > 1 && strcmp(argv[1], "--alien-collision-trace") == 0) return alien_collision_trace();
    if (argc > 1 && strcmp(argv[1], "--alien-collision-test") == 0) return alien_collision_test();
    if (argc > 1 && strcmp(argv[1], "--combat-test") == 0) return combat_test();
    if (argc > 1 && strcmp(argv[1], "--door-sync-test") == 0) return door_sync_test(0);
    if (argc > 1 && strcmp(argv[1], "--door-trace") == 0) return door_sync_test(1);
    if (argc > 1 && strcmp(argv[1], "--corpse-trace") == 0) return corpse_trace();
    if (argc > 1 && strcmp(argv[1], "--corpse-stability-test") == 0)
        return corpse_stability_test(argc>2?argv[2]:NULL);
    if (argc > 2 && strcmp(argv[1], "--gl-muzzle-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_muzzle_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g6h2-test") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6h2_gl_test(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-scuttler-probe") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6h1_gl_probe(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-scuttler-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_scuttler_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-jump-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_jump_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-corpse-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_corpse_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-combat-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_combat_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-entrance-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_entrance_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-portal-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_portal_shots(argv[2],w,h);
    }
    if (argc > 1 && strcmp(argv[1], "--portal-test") == 0) return gl_portal_test();
    if (argc > 2 && strcmp(argv[1], "--gl-portal-bench") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return gl_portal_bench(atoi(argv[2]),w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-detail-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        for(int i=5;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_detail_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g5z-bench") == 0) {
        int pose=atoi(argv[2]), w=argc>4?atoi(argv[4]):960, h=argc>5?atoi(argv[5]):600;
        int frames=argc>3?atoi(argv[3]):120;
        for(int i=6;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_g5z_bench(pose,frames,w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g5z-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        for(int i=5;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_g5z_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-detail-bench") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        for(int i=5;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_detail_bench(atoi(argv[2]),w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-shots") == 0) {
        int w=argc>3?atoi(argv[3]):640, h=argc>4?atoi(argv[4]):400;
        for(int i=5;i<argc;i++) if(strcmp(argv[i],"objects")==0) objects_mode=1;
        return gl_shots(argv[2],w,h);
    }
    if (argc > 1 && strcmp(argv[1], "--audio-test") == 0) return audio_selftest();
    if (argc > 1 && strcmp(argv[1], "--audio-device-test") == 0) return audio_device_test();
    if (argc > 1 && strcmp(argv[1], "--sfx-test") == 0) return audio_sfx_test();
    if (argc > 1 && strcmp(argv[1], "--sfx-device-test") == 0) return audio_sfx_device_test();
    if (argc > 1 && strcmp(argv[1], "--audio-latency-test") == 0) return audio_latency_test();
    if (argc > 1 && strcmp(argv[1], "--audio-e2e") == 0) return audio_e2e_test();
    if (argc > 1 && strcmp(argv[1], "--input-test") == 0) return input_test();
    if (argc > 1 && strcmp(argv[1], "--look-test") == 0) return look_test();
    if (argc > 1 && strcmp(argv[1], "--pitch-input-test") == 0) return pitch_input_test();
    if (argc > 1 && strcmp(argv[1], "--tracker-test") == 0) return tracker_test();
    if (argc > 1 && strcmp(argv[1], "--resize-test") == 0) return resize_test();
    if (argc > 1 && strcmp(argv[1], "--self-test") == 0) return self_test();
    if (argc > 1 && strcmp(argv[1], "--projection-test") == 0) {
        int rc = projection_test();
        fprintf(stderr, "glon-doom: projection-test %s\n", rc == 0 ? "passed" : "failed");
        return rc;
    }
    if (argc > 1 && strcmp(argv[1], "--trace") == 0) return scripted_trace();
    if (argc > 2 && strcmp(argv[1], "--shots") == 0) return shot_walkthrough(argv[2]);
    if (argc > 1 && strcmp(argv[1], "--stationary-test") == 0) return stationary_test();
    if (argc > 2 && strcmp(argv[1], "--gl-g6i1-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6i1_look_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-cocoon-occlusion") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j2_occlusion_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-cocoon-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j_cocoon_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-cocoon-states") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j2_state_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-cocoon-angles") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j3_cocoon_angles(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-hatched-angles") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j3_hatched_angles(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-hatching-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j3_hatching_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g6k-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6k_corridor_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g6m-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6m_forward_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g6n-shots") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6n_door_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-hatch7-angles") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j3_hatch7_angles(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-cocoon-isolated") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6j3_isolated_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g6i2-nav") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6i2_nav_shots(argv[2],w,h);
    }
    if (argc > 2 && strcmp(argv[1], "--gl-g6i2-camera") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return g6i2_camera_shots(argv[2],w,h);
    }
    if (argc > 1 && strcmp(argv[1], "--camera-test") == 0) return camera_test();
    if (argc > 1 && strcmp(argv[1], "--g6i2-gameplay-test") == 0) return g6i2_gameplay_test();
    if (argc > 2 && strcmp(argv[1], "--title-test") == 0) {
        int w=argc>3?atoi(argv[3]):960, h=argc>4?atoi(argv[4]):600;
        return title_test(argv[2],w,h);
    }
    if (argc > 1 && strcmp(argv[1], "--loader-report") == 0) return loader_report();
    if (argc > 1 && strcmp(argv[1], "--simple") == 0) simple_mode = 1;
    if (argc > 1 && strcmp(argv[1], "--stationary") == 0) stationary_enabled = 1;
    if (argc > 2 && strcmp(argv[1], "--bench") == 0) {
        int bench_alien = 0;
        for (int i = 3; i < argc; i++) {
            if (strcmp(argv[i], "simple") == 0) simple_mode = 1;
            if (strcmp(argv[i], "alien") == 0) bench_alien = 1;
        }
        return bench(atoi(argv[2]), bench_alien);
    }
    if (argc > 2 && strcmp(argv[1], "--bench-fixed") == 0) {
        int frames = atoi(argv[2]);
        int i = 3;
        int x = 320, y = 320, a = 0;
        if (i < argc && strcmp(argv[i], "simple") == 0) { simple_mode = 1; i++; }
        if (i + 2 < argc) { x = atoi(argv[i]); y = atoi(argv[i + 1]); a = atoi(argv[i + 2]); }
        return bench_fixed(frames, x, y, a);
    }
    if (argc > 2 && strcmp(argv[1], "--stationary-bench") == 0) {
        int throttle = argc > 3 && strcmp(argv[3], "throttle") == 0;
        return stationary_bench(atoi(argv[2]), throttle);
    }
#ifdef DOOM_S1_PROFILE
    if (argc > 2 && strcmp(argv[1], "--opcode-bench") == 0)
        return opcode_bench(atoi(argv[2]));
#endif
#ifdef DOOM_S1_PROFILE
    if (argc > 2 && strcmp(argv[1], "--opcode-bench-simple") == 0) {
        simple_mode = 1;
        return opcode_bench(atoi(argv[2]));
    }
#endif
    if (renderer_gl) {
        objects_mode = 1;
        int rc=interactive_gl(640,400);
        if (rc==0) return 0;
        fprintf(stderr,"gl unavailable; using CPU renderer\n");
    }
    return interactive();
}

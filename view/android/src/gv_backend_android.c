/* gv_backend_android.c -- INTENT-ANDROID-1: Glon/View on Android.
 *
 * Two parts:
 *   1. a gv_backend whose drawing, text measuring, image decoding and
 *      clipboard are Android's own (org.glon.view.Engine, through JNI).  A
 *      frame is written once into a flat buffer and drawn by Java on an
 *      android.graphics.Canvas: no SDL, Cairo or Pango;
 *   2. the engine: what glon_demo.c's main loop does on a desktop, as calls
 *      that Engine makes from its one Glon thread.
 *
 * Everything here runs on that one thread, so nothing is locked and the
 * JNIEnv of the current call is always the right one.  Coordinates are
 * density-independent pixels (dp); Java scales them.  No application or
 * widget meaning belongs in this file. */
#include "gv_backend.h"
#include "gv_glon_host.h"
#include "gv_host.h"
#include "gv_view.h"

#include <android/bitmap.h>
#include <android/log.h>
#include <jni.h>
#include <math.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define TAG "glon"
#define GVA_FRAME_VERSION 1

static JNIEnv *E;               /* the current call's (one thread) */
static jobject J;               /* the Engine */
static jmethodID m_measure, m_wrap, m_decode, m_clip_set, m_clip_get;
static jmethodID m_service_ask, m_service_stop;
static gv_backend *B;
static gv_view *V;
static gv_glon_host *H;
static const gv_display_list *cur_dl;   /* during a draw: nativeFillBitmap reads it */

/* ==== 1. the backend ====================================================== */
typedef struct frame { uint8_t *p; size_t len, cap; int bad; } frame;
static frame F;

static void put(const void *src, size_t n) {
    size_t pad = (4 - (n & 3)) & 3;
    if (F.bad) return;
    if (F.len + n + pad > F.cap) {
        size_t cap = F.cap ? F.cap : 65536;
        while (cap < F.len + n + pad) cap *= 2;
        uint8_t *np = realloc(F.p, cap);
        if (!np) { F.bad = 1; return; }
        F.p = np; F.cap = cap;
    }
    if (n) memcpy(F.p + F.len, src, n);
    memset(F.p + F.len + n, 0, pad);
    F.len += n + pad;
}
static void put_i(int32_t v) { put(&v, 4); }
static void put_f(double d) { float v = (float)d; put(&v, 4); }

static jbyteArray bytes_of(const char *s, int len) {
    jbyteArray a = (*E)->NewByteArray(E, len);
    if (a && len) (*E)->SetByteArrayRegion(E, a, 0, len, (const jbyte *)s);
    return a;
}
/* a Java exception inside a callback: logged and cleared, the call fails */
static int threw(void) {
    if (!(*E)->ExceptionCheck(E)) return 0;
    (*E)->ExceptionDescribe(E);
    (*E)->ExceptionClear(E);
    return 1;
}

static int a_init(gv_backend *b, const gv_backend_config *cfg) { (void)b; (void)cfg; return 0; }
static void a_shutdown(gv_backend *b) { (void)b; }
static void a_destroy(gv_backend *b) { free(b); free(F.p); memset(&F, 0, sizeof F); }
static int a_create_window(gv_backend *b, int w, int h, const char *t) { (void)b; (void)w; (void)h; (void)t; return 0; }
static void a_destroy_window(gv_backend *b) { (void)b; }
static int a_resize_window(gv_backend *b, int w, int h) { (void)b; (void)w; (void)h; return 0; }

static int a_begin_frame(gv_backend *b) {
    (void)b;
    F.len = 0; F.bad = 0;
    put_i(GVA_FRAME_VERSION);
    put_i(0);                                   /* the command count, set at the end */
    return 0;
}
/* Engine.draw reads exactly this */
static int a_draw(gv_backend *b, const gv_display_list *dl) {
    (void)b;
    for (int i = 0; dl && i < dl->count; i++) {
        const gv_cmd *c = &dl->cmds[i];
        put_i(c->op);
        put_i(c->rect.x); put_i(c->rect.y); put_i(c->rect.w); put_i(c->rect.h);
        put_i((int32_t)((uint32_t)c->color.a << 24 | (uint32_t)c->color.r << 16 | (uint32_t)c->color.g << 8 | c->color.b));
        switch (c->op) {
        case GV_DRAW_TRANSFORM:
            put_f(c->transform.a); put_f(c->transform.b); put_f(c->transform.c);
            put_f(c->transform.d); put_f(c->transform.e); put_f(c->transform.f);
            break;
        case GV_DRAW_RECT: case GV_DRAW_LINE:
            put_f(c->f1);
            break;
        case GV_DRAW_TEXT:
            put_f(c->f1); put_f(c->f2);
            put_i((int)c->f3); put_i((int)c->f4); put_i((int)c->f5); put_i((int)c->f6);
            put_i(c->font_style);
            put_i((int32_t)c->text_len);
            put(c->text, c->text_len);
            break;
        case GV_DRAW_IMAGE:
            put_i(i); put_i(c->format);
            put_i(c->pixels ? c->image_w : 0); put_i(c->pixels ? c->image_h : 0);
            break;
        default: break;
        }
    }
    if (F.bad) return -1;
    int32_t n = dl ? dl->count : 0;
    memcpy(F.p + 4, &n, 4);
    return 0;
}
static int a_end_frame(gv_backend *b) { (void)b; return F.bad ? -1 : 0; }
static int a_poll_event(gv_backend *b, gv_event *ev) { (void)b; (void)ev; return 0; }   /* Java calls in */
static int a_has_cap(gv_backend *b, gv_cap cap) {
    (void)b;
    return cap == GV_CAP_WINDOW || cap == GV_CAP_CLIPBOARD || cap == GV_CAP_TOUCH || cap == GV_CAP_IME ||
           cap == GV_CAP_HIGH_DPI || cap == GV_CAP_IMAGE_DECODE || cap == GV_CAP_TEXT_SHAPE;
}
static void *a_native_handle(gv_backend *b) { (void)b; return NULL; }
static int a_nc_create(gv_backend *b, int k, gv_rect r, const char *t, void **o) { (void)b; (void)k; (void)r; (void)t; if (o) *o = NULL; return -1; }
static void a_nc_destroy(gv_backend *b, void *c) { (void)b; (void)c; }
static int a_nc_set(gv_backend *b, void *c, const char *t) { (void)b; (void)c; (void)t; return -1; }
static int a_nc_get(gv_backend *b, void *c, char *t, int n) { (void)b; (void)c; (void)t; (void)n; return -1; }
static int a_nc_focus(gv_backend *b, void *c, int f) { (void)b; (void)c; (void)f; return -1; }

static int a_set_clipboard(gv_backend *b, const char *text) {
    (void)b;
    jbyteArray a = bytes_of(text ? text : "", text ? (int)strlen(text) : 0);
    if (!a) { threw(); return -1; }
    (*E)->CallVoidMethod(E, J, m_clip_set, a);
    (*E)->DeleteLocalRef(E, a);
    return threw() ? -1 : 0;
}
static int a_get_clipboard(gv_backend *b, char *buf, int cap) {
    (void)b;
    if (cap <= 0) return -1;
    jbyteArray a = (*E)->CallObjectMethod(E, J, m_clip_get, cap - 1);
    if (threw() || !a) return -1;
    int n = (*E)->GetArrayLength(E, a);
    if (n > cap - 1) n = cap - 1;
    (*E)->GetByteArrayRegion(E, a, 0, n, (jbyte *)buf);
    buf[n] = 0;
    (*E)->DeleteLocalRef(E, a);
    return 0;
}
static int a_measure_text(gv_backend *b, const char *s, int len, double size) {
    (void)b;
    if (!s || len <= 0) return 0;
    jbyteArray a = bytes_of(s, len);
    if (!a) { threw(); return 0; }
    int w = (*E)->CallIntMethod(E, J, m_measure, a, (jfloat)size);
    (*E)->DeleteLocalRef(E, a);
    return threw() ? 0 : w;
}
static int a_wrap_text(gv_backend *b, const char *s, int len, double size, int width, int *starts, int *lens, int max) {
    (void)b;
    if (!s || len <= 0 || max <= 0) return 0;
    jbyteArray a = bytes_of(s, len);
    if (!a) { threw(); return 0; }
    jintArray r = (*E)->CallObjectMethod(E, J, m_wrap, a, (jfloat)size, (jint)width);
    (*E)->DeleteLocalRef(E, a);
    if (threw() || !r) return 0;
    int n = (*E)->GetArrayLength(E, r) / 2;
    if (n > max) n = max;
    jint *v = (*E)->GetIntArrayElements(E, r, NULL);
    if (!v) { threw(); (*E)->DeleteLocalRef(E, r); return 0; }
    for (int i = 0; i < n; i++) { starts[i] = v[2 * i]; lens[i] = v[2 * i + 1]; }
    (*E)->ReleaseIntArrayElements(E, r, v, JNI_ABORT);
    (*E)->DeleteLocalRef(E, r);
    return n;
}
/* View's pixels are premultiplied ARGB32 (B G R A in memory); Android's
 * ARGB_8888 bitmaps are premultiplied R G B A */
static void swap_rb(uint8_t *dst, const uint8_t *src, int w) {
    for (int x = 0; x < w; x++, dst += 4, src += 4) {
        uint8_t r = src[2], g = src[1], bl = src[0], a = src[3];
        dst[0] = r; dst[1] = g; dst[2] = bl; dst[3] = a;
    }
}
static int a_decode_image(gv_backend *b, const char *path, uint8_t **pixels, int *w, int *h, char *err, int cap) {
    (void)b;
    jbyteArray a = bytes_of(path, (int)strlen(path));
    jobject bmp = a ? (*E)->CallObjectMethod(E, J, m_decode, a) : NULL;
    if (a) (*E)->DeleteLocalRef(E, a);
    AndroidBitmapInfo in;
    void *src = NULL;
    if (threw() || !bmp || AndroidBitmap_getInfo(E, bmp, &in) != 0 || in.format != ANDROID_BITMAP_FORMAT_RGBA_8888 ||
        AndroidBitmap_lockPixels(E, bmp, &src) != 0) {
        snprintf(err, (size_t)cap, "not a PNG or JPEG file that Android can read");
        if (bmp) (*E)->DeleteLocalRef(E, bmp);
        return -1;
    }
    uint8_t *out = malloc((size_t)in.width * in.height * 4);
    if (out)
        for (uint32_t y = 0; y < in.height; y++)
            swap_rb(out + (size_t)y * in.width * 4, (uint8_t *)src + (size_t)y * in.stride, (int)in.width);
    AndroidBitmap_unlockPixels(E, bmp);
    (*E)->DeleteLocalRef(E, bmp);
    if (!out) { snprintf(err, (size_t)cap, "out of memory"); return -1; }
    *pixels = out; *w = (int)in.width; *h = (int)in.height;
    return 0;
}

/* GL-ANDROID-1: requests go to Java's Services, which answers through
 * nativeAnswer; what each service does is there */
static void a_service_ask(void *ctx, int q, const char *name, const char *op, const char *arg) {
    (void)ctx;
    jbyteArray n = bytes_of(name, (int)strlen(name)), o = bytes_of(op, (int)strlen(op)), a = bytes_of(arg, (int)strlen(arg));
    if (n && o && a) (*E)->CallVoidMethod(E, J, m_service_ask, (jint)q, n, o, a);
    if (threw() || !n || !o || !a) gv_glon_host_service_answer(H, q, "error", "the request did not reach Android");
    if (n) (*E)->DeleteLocalRef(E, n);
    if (o) (*E)->DeleteLocalRef(E, o);
    if (a) (*E)->DeleteLocalRef(E, a);
}
static void a_service_stop(void *ctx, int q) {
    (void)ctx;
    (*E)->CallVoidMethod(E, J, m_service_stop, (jint)q);
    threw();
}

static gv_backend *gv_backend_android(void) {
    gv_backend *b = calloc(1, sizeof *b);
    if (!b) return NULL;
    snprintf(b->name, sizeof b->name, "android");
    b->init = a_init; b->shutdown = a_shutdown; b->destroy = a_destroy;
    b->create_window = a_create_window; b->destroy_window = a_destroy_window; b->resize_window = a_resize_window;
    b->begin_frame = a_begin_frame; b->draw = a_draw; b->end_frame = a_end_frame;
    b->poll_event = a_poll_event; b->has_cap = a_has_cap; b->native_handle = a_native_handle;
    b->native_control_create = a_nc_create; b->native_control_destroy = a_nc_destroy;
    b->native_control_set_text = a_nc_set; b->native_control_get_text = a_nc_get;
    b->native_control_set_focus = a_nc_focus;
    b->set_clipboard = a_set_clipboard; b->get_clipboard = a_get_clipboard;
    b->wrap_text = a_wrap_text; b->measure_text = a_measure_text;
    b->decode_image = a_decode_image;
    return b;
}

/* The two components that need X11 do not exist here.  The registry names
 * them, so they are present and refuse, as they do on a desktop without X. */
static void *no_create(const gv_host_env *env, const char *props, char *err, int cap) {
    (void)env; (void)props;
    snprintf(err, (size_t)cap, "this component needs X11");
    return NULL;
}
const gv_host_provider gv_host_x11_provider = { .abi = GV_HOST_ABI, .kind = "x11-edit", .create = no_create };
const gv_host_provider gv_host_webkit_provider = { .abi = GV_HOST_ABI, .kind = "webkit", .create = no_create };

/* ==== 2. the engine ======================================================= */
/* stdout and stderr go to Android's log; the last lines are kept, so that a
 * failure to start can be shown on the screen */
static char last_log[2048];
static pthread_mutex_t log_lock = PTHREAD_MUTEX_INITIALIZER;
static void *log_thread(void *arg) {
    FILE *in = fdopen((int)(intptr_t)arg, "r");
    char line[1024];
    while (in && fgets(line, sizeof line, in)) {
        size_t n = strlen(line);
        while (n && (line[n - 1] == '\n' || line[n - 1] == '\r')) line[--n] = 0;
        if (!n) continue;
        __android_log_write(ANDROID_LOG_INFO, TAG, line);
        pthread_mutex_lock(&log_lock);
        size_t have = strlen(last_log);
        if (have + n + 2 > sizeof last_log) { have = 0; }
        snprintf(last_log + have, sizeof last_log - have, "%s\n", line);
        pthread_mutex_unlock(&log_lock);
    }
    return NULL;
}
static void log_start(void) {
    static int done;
    int fd[2];
    pthread_t t;
    if (done || pipe(fd) != 0) return;
    done = 1;
    setvbuf(stdout, NULL, _IOLBF, 0);
    setvbuf(stderr, NULL, _IOLBF, 0);
    dup2(fd[1], 1);
    dup2(fd[1], 2);
    close(fd[1]);
    if (pthread_create(&t, NULL, log_thread, (void *)(intptr_t)fd[0]) == 0) pthread_detach(t);
}

#define FN(ret, name) JNIEXPORT ret JNICALL Java_org_glon_view_Engine_##name

static int dispatch(gv_event *ev) {
    int rc = gv_glon_host_dispatch(H, ev);
    gv_glon_host_pump(H);
    return rc;
}

/* NULL: started; else what went wrong */
FN(jstring, nativeStart)(JNIEnv *env, jobject self, jstring jroot, jstring japp, jstring jgrant, jint w, jint h) {
    E = env;
    log_start();
    if (H) return NULL;                         /* one Glon session per process */
    if (!J) {
        J = (*env)->NewGlobalRef(env, self);
        jclass c = (*env)->GetObjectClass(env, self);
        m_measure = (*env)->GetMethodID(env, c, "measure", "([BF)I");
        m_wrap = (*env)->GetMethodID(env, c, "wrap", "([BFI)[I");
        m_decode = (*env)->GetMethodID(env, c, "decode", "([B)Landroid/graphics/Bitmap;");
        m_clip_set = (*env)->GetMethodID(env, c, "setClipboard", "([B)V");
        m_clip_get = (*env)->GetMethodID(env, c, "getClipboard", "(I)[B");
        m_service_ask = (*env)->GetMethodID(env, c, "serviceAsk", "(I[B[B[B)V");
        m_service_stop = (*env)->GetMethodID(env, c, "serviceStop", "(I)V");
        if (threw()) return (*env)->NewStringUTF(env, "Engine.java and the native library do not match");
    }
    const char *root = (*env)->GetStringUTFChars(env, jroot, NULL);
    const char *app = (*env)->GetStringUTFChars(env, japp, NULL);
    const char *why = NULL;
    if (!root || !app || chdir(root) != 0) why = "cannot open the application's folder";
    if (!why) {
        V = gv_view_new(w, h);
        B = gv_backend_android();
        H = V && B ? gv_glon_host_new(V, B) : NULL;
        if (!H) why = "out of memory";
        else {
            gv_glon_host_fold_layouts(H, 1);        /* INTENT-FOLD-1 */
            gv_glon_host_use_back(H, 1);            /* GL-ANDROID-3 */
            gv_glon_host_use_input(H, 1);           /* GL-ANDROID-IME */
            const char *grant = (*env)->GetStringUTFChars(env, jgrant, NULL);
            if (grant && grant[0]) {                 /* GL-ANDROID-1 */
                gv_service_provider p = { a_service_ask, a_service_stop, NULL };
                gv_glon_host_use_services(H, grant);
                gv_glon_host_set_service_provider(H, &p);
            }
            if (grant) (*env)->ReleaseStringUTFChars(env, jgrant, grant);
        }
    }
    if (!why && gv_glon_host_load_vocab_vid_app(H, root, app) != 0) why = "the application did not load";
    if (!why && gv_glon_host_build_app(H, NULL) != 0) why = "the application did not build its window";
    if (!why && gv_glon_host_bind(H) != 0) why = "the application's first window was refused";
    /* a finger scrolls by small steps (Java counts them): 8 dp a step in a
     * viewport (a mouse wheel's is 40), one row or 8 dp in a table */
    if (!why && gv_glon_host_run(H, "[ lay/wheel-step: 8 ]") != 0) why = "the scroll step was refused";
    if (!why) { gv_glon_host_set_wheel_rows(1); gv_glon_host_set_table_slide(8); }
    if (!why && gv_glon_host_resize(H, w, h) != 0) why = "the application did not lay itself out";
    if (root) (*env)->ReleaseStringUTFChars(env, jroot, root);
    if (app) (*env)->ReleaseStringUTFChars(env, japp, app);
    if (!why) return NULL;
    /* the reason is what the host printed: give the log thread a moment */
    usleep(50000);
    char msg[2400], safe[2400];
    pthread_mutex_lock(&log_lock);
    snprintf(msg, sizeof msg, "%s\n\n%s", why, last_log);
    pthread_mutex_unlock(&log_lock);
    size_t k = 0;
    for (const char *p = msg; *p && k + 1 < sizeof safe; p++) safe[k++] = (unsigned char)*p < 0x80 ? *p : '?';
    safe[k] = 0;                                /* NewStringUTF wants modified UTF-8 */
    if (H) { gv_glon_host_free(H); H = NULL; }
    if (V) { gv_view_free(V); V = NULL; }
    if (B) { B->destroy(B); B = NULL; }
    return (*env)->NewStringUTF(env, safe);
}
FN(jint, nativePointer)(JNIEnv *env, jobject self, jint kind, jint x, jint y, jint clicks) {
    (void)self; E = env;
    if (!H) return -1;
    gv_event ev; memset(&ev, 0, sizeof ev);
    ev.type = kind == 0 ? GV_EVENT_POINTER_MOVE : kind == 1 ? GV_EVENT_POINTER_DOWN : GV_EVENT_POINTER_UP;
    ev.x = x; ev.y = y; ev.key = 1;
    if (kind == 1) ev.mods = (unsigned)clicks;
    return dispatch(&ev);
}
/* key: SDL's keycodes, which the host translates (as from the SDL backend) */
FN(jint, nativeKey)(JNIEnv *env, jobject self, jint key, jint mods) {
    (void)self; E = env;
    if (!H) return -1;
    gv_event ev; memset(&ev, 0, sizeof ev);
    ev.type = GV_EVENT_KEY_DOWN; ev.key = key; ev.mods = (unsigned)mods;
    return dispatch(&ev);
}
FN(jint, nativeChar)(JNIEnv *env, jobject self, jint codepoint) {
    (void)self; E = env;
    if (!H) return -1;
    gv_event ev; memset(&ev, 0, sizeof ev);
    ev.type = GV_EVENT_TEXT; ev.codepoint = (unsigned)codepoint;
    return dispatch(&ev);
}
/* the row height of the table at x, y (0: none there): Java's step size */
FN(jint, nativeTableRow)(JNIEnv *env, jobject self, jint x, jint y) {
    (void)self; E = env;
    gv_node_id id = 0;
    int lx, ly;
    gv_table *t = NULL;
    if (!H) return 0;
    if (V->layout_dirty) gv_view_layout(V);
    if (!gv_view_hit_test(V, x, y, &id, &lx, &ly) || !id) return 0;
    int gid = gv_glon_host_glon_id(H, id);
    return gid && gv_glon_host_table(H, gid, &t) == 0 && t ? t->row_h : 0;
}
FN(jint, nativeWheel)(JNIEnv *env, jobject self, jint x, jint y, jint dx, jint dy) {
    (void)self; E = env;
    if (!H) return -1;
    gv_event ev; memset(&ev, 0, sizeof ev);
    ev.type = GV_EVENT_WHEEL; ev.x = x; ev.y = y; ev.key = dx; ev.mods = (unsigned)dy;
    return dispatch(&ev);
}
FN(jint, nativeResize)(JNIEnv *env, jobject self, jint w, jint h) {
    (void)self; E = env;
    if (!H) return -1;
    gv_event ev; memset(&ev, 0, sizeof ev);
    ev.type = GV_EVENT_RESIZE; ev.width = w; ev.height = h;
    return dispatch(&ev);
}
static char *copy_bytes(JNIEnv *env, jbyteArray a) {
    int n = (*env)->GetArrayLength(env, a);
    char *s = malloc((size_t)n + 1);
    if (!s) return NULL;
    (*env)->GetByteArrayRegion(env, a, 0, n, (jbyte *)s);
    s[n] = 0;
    return s;
}
/* a service's answer; the application hears it before this returns */
FN(jint, nativeAnswer)(JNIEnv *env, jobject self, jint q, jbyteArray status, jbyteArray detail) {
    (void)self; E = env;
    if (!H) return -1;
    char *s = copy_bytes(env, status), *d = copy_bytes(env, detail);
    int rc = s && d ? gv_glon_host_service_answer(H, q, s, d) : -1;
    free(s); free(d);
    return rc == 0 ? gv_glon_host_bind(H) : rc;
}
/* the field with the focus: its text, and [id mode read-only caret anchor] in V; NULL: none */
FN(jbyteArray, nativeField)(JNIEnv *env, jobject self, jintArray v) {
    (void)self; E = env;
    gv_input_field f;
    if (!H || !gv_glon_host_input(H, &f)) return NULL;
    jint i[5] = { f.id, f.mode, f.read_only, f.caret, f.anchor };
    (*env)->SetIntArrayRegion(env, v, 0, 5, i);
    return bytes_of(f.text, (int)strlen(f.text));
}
FN(jint, nativeEdit)(JNIEnv *env, jobject self, jint start, jint end, jbyteArray text, jint caret, jint anchor) {
    (void)self; E = env;
    char *t = H ? copy_bytes(env, text) : NULL;
    int rc = t ? gv_glon_host_input_edit(H, start, end, t, caret, anchor) : -1;
    free(t);
    if (H) gv_glon_host_pump(H);
    return rc;
}
/* the system's Back, and whether the application wants it */
FN(jint, nativeBack)(JNIEnv *env, jobject self) {
    (void)self; E = env;
    return H ? gv_glon_host_back(H) : -1;
}
FN(jboolean, nativeBackWanted)(JNIEnv *env, jobject self) {
    (void)env; (void)self;
    return gv_glon_host_back_wanted(H) ? JNI_TRUE : JNI_FALSE;
}
FN(jint, nativeTick)(JNIEnv *env, jobject self) {
    (void)self; E = env;
    if (!H) return -1;
    int rc = gv_glon_host_tick(H);
    gv_glon_host_pump(H);
    return rc;
}
/* the frame as a buffer Java reads before the next call, or NULL */
FN(jobject, nativeFrame)(JNIEnv *env, jobject self) {
    (void)self; E = env;
    if (!H) return NULL;
    cur_dl = gv_glon_host_display(H);
    if (!cur_dl || B->begin_frame(B) != 0 || B->draw(B, cur_dl) != 0 || B->end_frame(B) != 0) return NULL;
    return (*env)->NewDirectByteBuffer(env, F.p, (jlong)F.len);
}
/* image command CMD of the frame just made, into a bitmap of its size */
FN(jboolean, nativeFillBitmap)(JNIEnv *env, jobject self, jint cmd, jobject bmp) {
    (void)self;
    AndroidBitmapInfo in;
    void *dst = NULL;
    if (!cur_dl || cmd < 0 || cmd >= cur_dl->count) return JNI_FALSE;
    const gv_cmd *c = &cur_dl->cmds[cmd];
    if (c->op != GV_DRAW_IMAGE || !c->pixels || AndroidBitmap_getInfo(env, bmp, &in) != 0 ||
        in.format != ANDROID_BITMAP_FORMAT_RGBA_8888 || (int)in.width != c->image_w || (int)in.height != c->image_h ||
        AndroidBitmap_lockPixels(env, bmp, &dst) != 0) return JNI_FALSE;
    for (int y = 0; y < c->image_h; y++) {
        const uint8_t *s = c->pixels + (size_t)y * c->image_w * 4;
        uint8_t *d = (uint8_t *)dst + (size_t)y * in.stride;
        if (c->format == 1 || c->format == 2) swap_rb(d, s, c->image_w);
        else for (int x = 0; x < c->image_w; x++, s += 4, d += 4) {     /* RGBA8, not premultiplied */
            int a = s[3];
            d[0] = (uint8_t)((s[0] * a + 127) / 255); d[1] = (uint8_t)((s[1] * a + 127) / 255);
            d[2] = (uint8_t)((s[2] * a + 127) / 255); d[3] = (uint8_t)a;
        }
    }
    AndroidBitmap_unlockPixels(env, bmp);
    return JNI_TRUE;
}
/* Glon time so far, for measurements: [ms in Glon, runs, collections] */
FN(jdoubleArray, nativeTiming)(JNIEnv *env, jobject self) {
    (void)self;
    double g = 0, t = 0, b = 0; long runs = 0, gcs = 0;
    gv_glon_host_timing_totals(&g, &t, &b, &runs, &gcs);
    jdouble v[3] = { g + t + b, (double)runs, (double)gcs };
    jdoubleArray a = (*env)->NewDoubleArray(env, 3);
    if (a) (*env)->SetDoubleArrayRegion(env, a, 0, 3, v);
    return a;
}

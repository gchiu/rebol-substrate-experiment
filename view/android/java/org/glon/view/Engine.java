package org.glon.view;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.Picture;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.icu.text.BreakIterator;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextPaint;
import android.text.TextUtils;
import android.util.Log;
import android.util.LruCache;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * The one Glon session of this process and the thread it lives on.
 *
 * Every native call is made on the "glon" thread; the screen's thread only
 * posts events here and draws finished frames, so a slow Glon event never
 * freezes the screen. The session outlives the activity: rotating, leaving
 * and coming back keep the application as it was, until Android ends the
 * process.
 */
final class Engine {
    /** A finished frame: replayable, in dp. */
    static final class Frame {
        Picture picture;
        int width, height, background = 0xFF1C1F24;
        /** An editable text has the caret, and where it is (dp). */
        boolean caret;
        float caretTop, caretBottom, caretX;
    }

    /** The editable field with the focus, as Glon shows it; offsets are UTF-16. */
    static final class Field {
        static final Field NONE = new Field();
        int id, mode, caret, anchor;            // mode 0: one line, 1: a password (bullets), 2: lines
        boolean readOnly;
        String text = "";
        long upto;                              // the last event it includes

        boolean same(Field f) {
            return id == f.id && mode == f.mode && readOnly == f.readOnly && caret == f.caret && anchor == f.anchor
                    && text.equals(f.text);
        }
    }

    interface Listener {
        void onField(Field f);
        /** A long press: whether it was in the field, so that a menu can be offered. */
        void onHeld(boolean inText);
        void onFrame(Frame f);
        void onFailed(String why);
        /** Whether the application wants Back; otherwise it is the system's. */
        void onBackWanted(boolean on);
    }

    private static final String TAG = "glon";
    private static final int TICK_MS = 500;         // as the desktop runner
    private static final int BUSY_MS = 100;         // the longest without a frame while events wait
    private static final int STEP = 8;              // dp a viewport moves in one wheel step
    private static Engine only;

    static {
        System.loadLibrary("glonview");
    }

    static synchronized Engine get(Context c) {
        if (only == null) only = new Engine(c.getApplicationContext());
        return only;
    }

    private final Context context;
    /** The system's services (GL-ANDROID-1); the activity lends itself to it. */
    final Services services;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private Handler glon;
    private final AtomicInteger waiting = new AtomicInteger();
    private boolean backWanted;                     // screen thread
    private Listener listener;                      // screen thread
    private Frame last;                             // screen thread
    private String failed;                          // screen thread
    private boolean started, asked, visible;        // glon thread, except asked
    private byte[] lastBytes = new byte[0];

    private Engine(Context c) {
        context = c;
        services = new Services(c, this::answer);
        final CountDownLatch ready = new CountDownLatch(1);
        // Glon's own stacks are in its memory map; the C code still nests
        // deeper than a default Java thread allows for
        Thread t = new Thread(null, () -> {
            Looper.prepare();
            glon = new Handler(Looper.myLooper());
            ready.countDown();
            Looper.loop();
        }, "glon", 32L << 20);
        t.start();
        try {
            ready.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    // ---- from the screen's thread -------------------------------------------

    void setListener(Listener l) {
        listener = l;
        if (l == null) return;
        l.onBackWanted(backWanted);
        l.onField(field());
        if (failed != null) l.onFailed(failed);
        else if (last != null) l.onFrame(last);
    }

    /** The first size starts the application; later ones are resizes. */
    void size(String app, String granted, int w, int h) {
        if (!asked) {
            asked = true;
            glon.post(() -> start(app, granted, w, h));
        } else {
            event(() -> {
                nativeResize(w, h);
                width = w;
                height = h;
            });
        }
    }

    long pointer(int kind, int x, int y, int clicks) {
        return event(() -> nativePointer(kind, x, y, clicks));
    }

    private float moveX, moveY;
    private boolean moveQueued;

    /** Only the newest of several waiting moves is delivered. */
    void drag(float x, float y, boolean held) {
        synchronized (this) {
            moveX = x;
            moveY = y;
            if (moveQueued) return;
            moveQueued = true;
        }
        event(() -> {
            int px, py;
            synchronized (this) {
                px = (int) moveX;
                py = (int) moveY;
                moveQueued = false;
            }
            nativePointer(0, px, py, 0);
            if (held && selecting) place(x, y, EXTEND);
        });
    }

    void back() {
        event(this::nativeBack);
    }

    long key(int key, int mods) {
        return event(() -> nativeKey(key, mods));
    }

    /** From START to END of the text BASE becomes PART, which makes it NOW. */
    long edit(int id, String base, int start, int end, String part, String now, int caret, int anchor) {
        return event(() -> {
            Field f = current;
            int a = start, z = end, c = caret, n = anchor;
            String to = now;
            if (!f.text.equals(base)) {         // the application changed it meanwhile: typed at its caret
                if (f.id != id || part.isEmpty()) return;
                a = Math.min(f.caret, f.anchor);
                z = Math.max(f.caret, f.anchor);
                to = f.text.substring(0, a) + part + f.text.substring(z);
                c = n = a + part.length();
            }
            nativeEdit(bytes(f.text, a), bytes(f.text, z), part.getBytes(StandardCharsets.UTF_8),
                    bytes(to, c), bytes(to, n));
        });
    }
    private static int bytes(String s, int n) {
        return s.substring(0, n).getBytes(StandardCharsets.UTF_8).length;
    }

    static final int CARET = 0, WORD = 1, EXTEND = 2;

    /** A finger at x, y (dp) puts the caret there, selects the word, or extends the selection. */
    long touch(float x, float y, int how, boolean held) {
        return event(() -> {
            selecting = place(x, y, how) && held;
            if (held) ui.post(() -> { if (listener != null) listener.onHeld(selecting); });
        });
    }
    private volatile boolean selecting;

    private boolean place(float x, float y, int how) {
        render();                               // where the text is now
        Field f = current;
        Matrix back = new Matrix();
        if (edited == null || f.id == 0 || !editAt.invert(back)) return false;
        float[] p = {x, y};
        back.mapPoints(p);
        if (how != EXTEND && !(p[0] >= editBox.left - 10 && p[0] <= editBox.right + 10
                && p[1] >= editBox.top - 8 && p[1] <= editBox.bottom + 8)) return false;
        int line = edited.getLineForVertical(Math.round(p[1] - editY));
        int at = Math.min(edited.getOffsetForHorizontal(line, p[0] - editX), f.text.length());
        int caret = at, anchor = how == EXTEND ? f.anchor : at;
        if (how == WORD && !f.text.isEmpty()) {
            BreakIterator w = BreakIterator.getWordInstance();
            w.setText(f.text);
            caret = at >= f.text.length() ? w.last() : w.following(at);
            anchor = w.previous();
            if (at > 0 && !Character.isLetterOrDigit(f.text.codePointAt(anchor))) {     // beside a word: that one
                anchor = w.preceding(at);
                caret = w.next();
            }
        }
        if (caret != f.caret || anchor != f.anchor) {
            nativeEdit(0, 0, new byte[0], bytes(f.text, caret), bytes(f.text, anchor));
            current = read();
        }
        return true;
    }

    /** Until that event has been heard, but not for ever. Without it, text after a key or tap
     *  would go to the old place; normally this takes a few milliseconds. */
    boolean waitFor(long event) {
        synchronized (heard) {
            long end = SystemClock.elapsedRealtime() + 2000;
            while (done < event) {
                long left = end - SystemClock.elapsedRealtime();
                if (left <= 0) return false;
                try {
                    heard.wait(left);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return false;
                }
            }
            return true;
        }
    }
    /** The field after the last event heard. */
    Field field() { return current; }

    void text(CharSequence s) {
        final int[] cps = s.toString().codePoints().toArray();
        event(() -> {
            for (int cp : cps) {
                if (cp == '\n') nativeKey(13, 0);
                else if (cp >= 32) nativeChar(cp);
            }
        });
    }

    private float addX, addY;
    private boolean scrollQueued;

    /** Scroll what is at x, y by dx, dy (dp, positive toward the end). */
    void scroll(int x, int y, float dx, float dy) {
        synchronized (this) {
            addX += dx;
            addY += dy;
            if (scrollQueued) return;
            scrollQueued = true;
        }
        event(() -> {
            int nx, ny;
            int row = nativeTableRow(x, y);
            int step = row > 0 ? row : STEP;
            synchronized (this) {
                nx = (int) (addX / STEP);
                ny = (int) (addY / step);
                addX -= nx * STEP;
                addY -= ny * step;
                scrollQueued = false;
            }
            if (nx != 0 || ny != 0) nativeWheel(x, y, nx, ny);
        });
    }

    synchronized void scrollEnd() {
        addX = addY = 0;
    }

    /** No ticks while nobody can see the application. */
    void setVisible(boolean on) {
        glon.post(() -> {
            if (visible == on) return;
            visible = on;
            glon.removeCallbacks(tick);
            if (on) glon.postDelayed(tick, TICK_MS);
            if (on && started) render();
        });
    }

    // ---- the glon thread ----------------------------------------------------

    private int width, height;
    private final Runnable tick = new Runnable() {
        @Override public void run() {
            if (started) {
                nativeTick();
                Field f = read();
                f.upto = done;                  // (only this thread writes it)
                current = f;
                tell(f, false);
                if (waiting.get() == 0) render();
            }
            if (visible) glon.postDelayed(this, TICK_MS);
        }
    };

    private final Object heard = new Object();
    private long asks, done;                        // events given and heard, under heard
    private volatile Field current = Field.NONE;    // written by the glon thread
    private Field told = Field.NONE;                // glon thread

    /** The field now; told to the screen when it differs from what it knows, or may. */
    private Field read() {
        int[] v = new int[5];
        byte[] t = started ? nativeField(v) : null;
        Field f = new Field();
        if (t != null) {
            f.id = v[0];
            f.mode = v[1];
            f.readOnly = v[2] != 0;
            f.text = new String(t, StandardCharsets.UTF_8);
            f.caret = chars(t, v[3]);
            f.anchor = chars(t, v[4]);
        }
        return f;
    }
    private void tell(Field f, boolean always) {
        if (!always && f.same(told)) return;
        told = f;
        ui.post(() -> { if (listener != null) listener.onField(f); });
    }

    /** Deliver an event; draw when no other is waiting, and in between when they keep coming. Its number. */
    private long event(Runnable r) {
        synchronized (heard) {
            long n = ++asks;
            waiting.incrementAndGet();
            glon.post(() -> run(r, n));
            return n;
        }
    }
    private void run(Runnable r, long n) {
            int left;
            try {
                if (started) r.run();
            } finally {
                left = waiting.decrementAndGet();
                Field f = read();
                f.upto = n;
                current = f;
                synchronized (heard) {
                    done = n;
                    heard.notifyAll();
                }
                tell(f, left == 0);
            }
            if (started && (left == 0 || SystemClock.elapsedRealtime() - drawn > BUSY_MS)) render();
    }

    private void start(String app, String granted, int w, int h) {
        long t0 = SystemClock.elapsedRealtime();
        String why;
        try {
            File root = install();
            long t1 = SystemClock.elapsedRealtime();
            why = nativeStart(root.getPath(), app, granted, w, h);
            Log.i(TAG, "start " + app + " " + w + "x" + h + " dp: files " + (t1 - t0) + " ms, Glon "
                    + (SystemClock.elapsedRealtime() - t1) + " ms");
        } catch (IOException e) {
            why = "cannot unpack the application: " + e.getMessage();
        }
        if (why != null) {
            final String w1 = why;
            Log.e(TAG, "not started: " + why);
            ui.post(() -> {
                failed = w1;
                if (listener != null) listener.onFailed(w1);
            });
            return;
        }
        width = w;
        height = h;
        started = true;
        render();
    }

    /**
     * The Glon sources, copied from the package when it changed. Only the
     * package's own files are written: what an application saved stays.
     */
    private File install() throws IOException {
        File root = new File(context.getFilesDir(), "glon");
        File stamp = new File(context.getFilesDir(), "glon.build");
        AssetManager am = context.getAssets();
        byte[] list = all(am.open("files.txt"));
        if (stamp.exists() && Arrays.equals(all(new FileInputStream(stamp)), list)) return root;
        for (String line : new String(list, StandardCharsets.UTF_8).split("\n")) {
            int sp = line.indexOf(' ');
            if (sp < 0) continue;
            String name = line.substring(sp + 1);
            File out = new File(root, name);
            File dir = out.getParentFile();
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("no folder " + dir);
            try (FileOutputStream f = new FileOutputStream(out)) {
                f.write(all(am.open("glon/" + name)));
            }
        }
        try (FileOutputStream f = new FileOutputStream(stamp)) {
            f.write(list);
        }
        return root;
    }

    static byte[] all(InputStream in) throws IOException {
        try (InputStream s = in; ByteArrayOutputStream b = new ByteArrayOutputStream()) {
            byte[] buf = new byte[16384];
            for (int n; (n = s.read(buf)) > 0; ) b.write(buf, 0, n);
            return b.toByteArray();
        }
    }

    private boolean backSaid;                       // glon thread

    private void sayBack() {
        boolean on = nativeBackWanted();
        if (on == backSaid) return;
        backSaid = on;
        ui.post(() -> {
            backWanted = on;
            if (listener != null) listener.onBackWanted(on);
        });
    }

    private long drawn;

    private void render() {
        drawn = SystemClock.elapsedRealtime();
        sayBack();
        ByteBuffer b = nativeFrame();
        if (b == null) return;
        byte[] bytes = new byte[b.remaining()];
        b.get(bytes);
        // most ticks change nothing (pictures may: their pixels are not here)
        boolean images = false;
        if (Arrays.equals(bytes, lastBytes)) {
            images = lastHasImages;
            if (!images) return;
        }
        lastBytes = bytes;
        Frame f = draw(ByteBuffer.wrap(bytes).order(ByteOrder.nativeOrder()));
        ui.post(() -> {
            last = f;
            if (listener != null) listener.onFrame(f);
        });
    }

    // ---- drawing (glon thread, into a Picture) ------------------------------

    private static final int PUSH = 0, POP = 1, TRANSFORM = 2, CLIP = 3, RECT = 4, LINE = 5, TEXT = 6, IMAGE = 7;
    private boolean lastHasImages;
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF box = new RectF();
    private final LruCache<String, StaticLayout> layouts = new LruCache<>(400);

    /** The text with the caret, as last drawn: its layout, and where. */
    private StaticLayout edited;
    private final Matrix editAt = new Matrix();
    private final RectF editBox = new RectF();
    private float editX, editY;

    private Frame draw(ByteBuffer b) {
        Frame f = new Frame();
        f.width = width;
        f.height = height;
        f.picture = new Picture();
        Canvas c = f.picture.beginRecording(width, height);
        lastHasImages = false;
        edited = null;
        ArrayDeque<Matrix> saved = new ArrayDeque<>();
        Matrix now = new Matrix();
        if (b.getInt() != 1) throw new IllegalStateException("frame version");
        int n = b.getInt();
        boolean first = true;
        for (int i = 0; i < n; i++) {
            int op = b.getInt();
            int x = b.getInt(), y = b.getInt(), w = b.getInt(), h = b.getInt(), color = b.getInt();
            switch (op) {
                case PUSH:
                    c.save();
                    saved.push(new Matrix(now));
                    break;
                case POP:
                    if (!saved.isEmpty()) {
                        c.restore();
                        now = saved.pop();
                    }
                    break;
                case TRANSFORM: {
                    float xx = b.getFloat(), yx = b.getFloat(), xy = b.getFloat();
                    float yy = b.getFloat(), x0 = b.getFloat(), y0 = b.getFloat();
                    Matrix m = new Matrix();
                    m.setValues(new float[] {xx, xy, x0, yx, yy, y0, 0, 0, 1});
                    c.concat(m);
                    now.preConcat(m);
                    break;
                }
                case CLIP:
                    c.clipRect(x, y, x + w, y + h);
                    break;
                case RECT: {
                    float r = b.getFloat();
                    fill.setColor(color);
                    fill.setStyle(Paint.Style.FILL);
                    if (first && w >= width && h >= height && Color.alpha(color) == 255) f.background = color;
                    first = false;
                    if (r > 0 && w > 0 && h > 0) {
                        r = Math.min(r, Math.min(w, h) / 2f);
                        c.drawRoundRect(x, y, x + w, y + h, r, r, fill);
                    } else if (w > 0 && h > 0) c.drawRect(x, y, x + w, y + h, fill);
                    break;
                }
                case LINE: {
                    float t = b.getFloat();
                    fill.setColor(color);
                    fill.setStyle(Paint.Style.STROKE);
                    fill.setStrokeWidth(t > 0 ? t : 1);
                    c.drawLine(x, y, x + w, y + h, fill);
                    break;
                }
                case TEXT:
                    text(b, c, f, now, x, y, w, h, color);
                    break;
                case IMAGE: {
                    int cmd = b.getInt(), format = b.getInt(), iw = b.getInt(), ih = b.getInt();
                    lastHasImages = true;
                    if (iw <= 0 || ih <= 0 || w <= 0 || h <= 0) break;
                    Bitmap bmp = Bitmap.createBitmap(iw, ih, Bitmap.Config.ARGB_8888);
                    if (!nativeFillBitmap(cmd, bmp)) break;
                    Paint p = new Paint(format == 2 ? 0 : Paint.FILTER_BITMAP_FLAG);
                    if (format == 1 || format == 2) box.set(x, y, x + w, y + h);
                    else box.set(x, y, x + iw, y + ih);
                    c.save();
                    c.clipRect(x, y, x + w, y + h);
                    c.drawBitmap(bmp, null, box, p);
                    c.restore();
                    break;
                }
                default:
                    throw new IllegalStateException("draw op " + op);
            }
        }
        f.picture.endRecording();
        return f;
    }

    private void text(ByteBuffer b, Canvas c, Frame f, Matrix now, int x, int y, int w, int h, int color) {
        float size = b.getFloat(), align = b.getFloat();
        int caret = b.getInt() - 1, fit = b.getInt(), anchor = b.getInt() - 1, edit = b.getInt(), style = b.getInt();
        int len = b.getInt();
        byte[] raw = new byte[len];
        b.get(raw);
        b.position(b.position() + ((4 - (len & 3)) & 3));
        String s = new String(raw, StandardCharsets.UTF_8);
        if (size <= 0) size = 12;

        if (edit >= 1) {
            StaticLayout l = layout(s, size, style, color, -1, 0, false);
            int at = caret < 0 ? -1 : chars(raw, caret);
            float bw = w > 0 ? w : 1e6f, bh = h > 0 ? h : 1e6f, ox = 0, oy = 0, cx = 0, top = 0, bottom = 0;
            if (at >= 0) {
                int line = l.getLineForOffset(at);
                cx = l.getPrimaryHorizontal(at);
                top = l.getLineTop(line);
                bottom = l.getLineBottom(line);
                if (cx + 2 > bw) ox = cx + 2 - bw;
                if (bottom > bh) oy = bottom - bh;
            }
            if (at >= 0) {
                edited = l;
                editAt.set(now);
                editBox.set(x, y, x + bw, y + bh);
                editX = x - ox;
                editY = y - oy;
            }
            c.save();
            c.clipRect(x, y, x + bw, y + bh);
            c.translate(x - ox, y - oy);
            if (at >= 0 && anchor >= 0 && anchor != caret) {
                int a = chars(raw, anchor);
                Path p = new Path();
                l.getSelectionPath(Math.min(a, at), Math.max(a, at), p);
                fill.setStyle(Paint.Style.FILL);
                fill.setColor((color & 0xFFFFFF) | (Color.alpha(color) / 4) << 24);
                c.drawPath(p, fill);
            }
            l.draw(c);
            if (at >= 0) {
                caretAt(c, f, now, color, cx, top, bottom, x - ox, y - oy);
            }
            c.restore();
            return;
        }
        boolean cut = fit >= 1 && w > 0;
        StaticLayout l = layout(cut ? s.replace('\n', ' ') : s, size, style, color, cut ? w : -1,
                cut ? align : 0, cut);
        float tx = x;
        if (align > 0 && w > 0 && !cut) {           // as the SDL backend: in the parent's box
            int pw = l.getWidth();
            tx = pw < w ? (align < 1.5f ? (w - pw) / 2f : w - pw) : 0;
        }
        c.save();
        c.translate(tx, y);
        l.draw(c);
        if (caret >= 0) {
            int at = chars(raw, caret);
            int line = l.getLineForOffset(at);
            caretAt(c, f, now, color, l.getPrimaryHorizontal(at), l.getLineTop(line), l.getLineBottom(line), tx, y);
        }
        c.restore();
    }

    private void caretAt(Canvas c, Frame f, Matrix now, int color, float cx, float top, float bottom, float dx, float dy) {
        fill.setStyle(Paint.Style.FILL);
        fill.setColor(color);
        c.drawRect(cx, top, cx + 2, bottom, fill);
        float[] p = {dx + cx, dy + top, dx + cx, dy + bottom};
        now.mapPoints(p);
        f.caret = true;
        f.caretX = p[0];
        f.caretTop = p[1];
        f.caretBottom = p[3];
    }

    /** How many UTF-16 units the first n bytes make. */
    private static int chars(byte[] utf8, int n) {
        n = Math.max(0, Math.min(n, utf8.length));
        return new String(utf8, 0, n, StandardCharsets.UTF_8).length();
    }

    private static Typeface face(int style) {
        int fam = (style >> 1) & 3;
        Typeface t = fam == 1 ? Typeface.SERIF : fam == 2 ? Typeface.MONOSPACE : Typeface.SANS_SERIF;
        return (style & 1) != 0 ? Typeface.create(t, Typeface.BOLD) : t;
    }

    /** View's sizes are points at 96 to the inch, as Pango takes them. */
    private static TextPaint paint(float size, int style, int color) {
        TextPaint p = new TextPaint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
        p.setTextSize(size * 96f / 72f);
        p.setTypeface(face(style));
        p.setColor(color);
        return p;
    }

    private StaticLayout layout(String s, float size, int style, int color, int width, float align, boolean cut) {
        String key = size + "|" + style + "|" + color + "|" + width + "|" + align + "|" + cut + "|" + s;
        StaticLayout l = layouts.get(key);
        if (l != null) return l;
        TextPaint p = paint(size, style, color);
        int w = width >= 0 ? width : (int) Math.ceil(Layout.getDesiredWidth(s, p));
        StaticLayout.Builder b = StaticLayout.Builder.obtain(s, 0, s.length(), p, w).setIncludePad(false);
        if (align > 0) b.setAlignment(align < 1.5f ? Layout.Alignment.ALIGN_CENTER : Layout.Alignment.ALIGN_OPPOSITE);
        if (cut) b.setMaxLines(1).setEllipsize(TextUtils.TruncateAt.END).setEllipsizedWidth(w);
        l = b.build();
        layouts.put(key, l);
        return l;
    }

    // ---- called by the native backend (glon thread) --------------------------

    @SuppressWarnings("unused")
    private int measure(byte[] utf8, float size) {
        return (int) Math.ceil(Layout.getDesiredWidth(new String(utf8, StandardCharsets.UTF_8), paint(size, 0, 0)));
    }

    /** Rows no wider than width: byte offset and length of each. */
    @SuppressWarnings("unused")
    private int[] wrap(byte[] utf8, float size, int width) {
        String s = new String(utf8, StandardCharsets.UTF_8);
        StaticLayout l = StaticLayout.Builder.obtain(s, 0, s.length(), paint(size, 0, 0), Math.max(1, width))
                .setIncludePad(false).build();
        int[] out = new int[2 * l.getLineCount()];
        int at = 0, done = 0;
        for (int i = 0; i < l.getLineCount(); i++) {
            int end = l.getLineEnd(i);
            int bytes = s.substring(done, end).getBytes(StandardCharsets.UTF_8).length;
            out[2 * i] = at;
            out[2 * i + 1] = Math.min(bytes, utf8.length - at);
            at += out[2 * i + 1];
            done = end;
        }
        return out;
    }

    @SuppressWarnings("unused")
    private Bitmap decode(byte[] path) {
        String p = new String(path, StandardCharsets.UTF_8);
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(p, o);
        if (o.outWidth <= 0 || o.outHeight <= 0 || (long) o.outWidth * o.outHeight > 16_000_000L) return null;
        o.inJustDecodeBounds = false;
        o.inPreferredConfig = Bitmap.Config.ARGB_8888;
        o.inScaled = false;
        return BitmapFactory.decodeFile(p, o);
    }

    @SuppressWarnings("unused")
    // called by the native code, on the glon thread
    private void serviceAsk(int q, byte[] name, byte[] op, byte[] arg) {
        services.ask(q, new String(name, StandardCharsets.UTF_8), new String(op, StandardCharsets.UTF_8),
                new String(arg, StandardCharsets.UTF_8));
    }

    private void serviceStop(int q) {
        services.stop(q);
    }

    /** From any thread. */
    private void answer(int q, String status, String detail) {
        event(() -> nativeAnswer(q, status.getBytes(StandardCharsets.UTF_8), detail.getBytes(StandardCharsets.UTF_8)));
    }

    private void setClipboard(byte[] utf8) {
        context.getSystemService(ClipboardManager.class)
                .setPrimaryClip(ClipData.newPlainText("Glon", new String(utf8, StandardCharsets.UTF_8)));
    }

    @SuppressWarnings("unused")
    private byte[] getClipboard(int max) {
        ClipData d = context.getSystemService(ClipboardManager.class).getPrimaryClip();
        if (d == null || d.getItemCount() == 0) return null;
        String s = d.getItemAt(0).coerceToText(context).toString();
        byte[] b = s.getBytes(StandardCharsets.UTF_8);
        if (b.length <= max) return b;
        while (max > 0 && (b[max] & 0xC0) == 0x80) max--;       // cut between characters
        return Arrays.copyOf(b, max);
    }

    private native String nativeStart(String root, String app, String granted, int w, int h);
    private native int nativeAnswer(int q, byte[] status, byte[] detail);
    private native int nativePointer(int kind, int x, int y, int clicks);
    private native int nativeKey(int key, int mods);
    private native byte[] nativeField(int[] v);
    private native int nativeEdit(int start, int end, byte[] text, int caret, int anchor);
    private native int nativeChar(int codepoint);
    private native int nativeTableRow(int x, int y);
    private native int nativeWheel(int x, int y, int dx, int dy);
    private native int nativeResize(int w, int h);
    private native int nativeBack();
    private native boolean nativeBackWanted();
    private native int nativeTick();
    private native ByteBuffer nativeFrame();
    private native boolean nativeFillBitmap(int cmd, Bitmap b);
    private native double[] nativeTiming();
}

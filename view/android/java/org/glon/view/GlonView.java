package org.glon.view;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.text.InputType;
import android.text.StaticLayout;
import android.text.TextPaint;
import android.view.ActionMode;
import android.view.HapticFeedbackConstants;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.Menu;
import android.view.MenuItem;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.WindowInsets;
import android.view.inputmethod.BaseInputConnection;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import android.widget.OverScroller;

/**
 * Shows the engine's frames and turns fingers and keys into View's events.
 *
 * Touch: a tap is a click; a drag scrolls (and keeps going when let go); a
 * finger held still, then moved, drags as a mouse button would (selecting
 * text, a scrollbar, a column's edge).
 */
final class GlonView extends View implements Engine.Listener {
    interface BackgroundListener { void onBackground(int color); }
    interface BackListener { void onBackWanted(boolean on); }

    private static final int WAIT = 0, PRESSED = 1, DRAG = 2, SCROLL = 3, NONE = 4;
    private static final int SHIFT = 1, CTRL = 0x40;        // SDL's modifier bits
    private static final int SDL = 1 << 30;                 // SDL's non-character keys

    private final Engine engine;
    private final String app, granted;
    private final float density;
    private final int slop;
    private final OverScroller fling;
    private final TextInput input;
    private Engine.Frame frame;
    private String failed;
    private BackgroundListener background;
    private BackListener back;

    GlonView(Context c, Engine e, String app, String granted) {
        super(c);
        engine = e;
        this.app = app;
        this.granted = granted;
        density = getResources().getDisplayMetrics().density;
        slop = ViewConfiguration.get(c).getScaledTouchSlop();
        fling = new OverScroller(c);
        input = new TextInput(this, e);
        setFocusable(true);
        setFocusableInTouchMode(true);
        setDefaultFocusHighlightEnabled(false);
    }

    void setBackgroundListener(BackgroundListener l) { background = l; }

    void setBackListener(BackListener l) { back = l; }

    @Override public void onBackWanted(boolean on) {
        if (back != null) back.onBackWanted(on);
    }

    // ---- frames ---------------------------------------------------------------

    @Override public void onFrame(Engine.Frame f) {
        frame = f;
        failed = null;
        if (background != null) background.onBackground(f.background);
        invalidate();
        reveal();
    }

    @Override public void onFailed(String why) {
        failed = why;
        invalidate();
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        int dw = Math.round(w / density), dh = Math.round(h / density);
        if (dw <= 0 || dh <= 0) return;
        revealSize = dh < Math.round(oh / density) ? dh : 0;
        engine.size(app, granted, dw, dh);
    }

    private int revealSize;

    /** After the keyboard took part of the screen: bring the caret back into it. */
    private void reveal() {
        if (revealSize == 0 || frame.height != revealSize) return;
        revealSize = 0;
        float over = frame.caretBottom + 12 - frame.height;
        if (frame.caret && over > 0) {
            engine.scrollEnd();
            engine.scroll(frame.width / 2, frame.height / 2, 0, over + 8);
        }
    }

    @Override protected void onDraw(Canvas c) {
        if (failed != null || frame == null) {
            c.drawColor(0xFF1C1F24);
            TextPaint p = new TextPaint(Paint.ANTI_ALIAS_FLAG);
            p.setColor(0xFFE2E5EA);
            p.setTextSize(16 * density);
            String s = failed == null ? "Starting\u2026" : "This application could not start.\n\n" + failed;
            int w = Math.max(1, getWidth() - (int) (32 * density));
            c.translate(16 * density, 16 * density);
            StaticLayout.Builder.obtain(s, 0, s.length(), p, w).build().draw(c);
            return;
        }
        c.drawColor(frame.background);
        c.scale(density, density);
        frame.picture.draw(c);
    }

    // ---- touch ----------------------------------------------------------------

    private int state = NONE, taps;
    private float downX, downY, lastX, lastY;
    private long tapTime;
    private float tapX, tapY;
    private boolean touched;
    private VelocityTracker velocity;

    private int dp(float px) { return (int) Math.floor(px / density); }

    private final Runnable press = () -> {
        if (state != WAIT) return;
        state = PRESSED;
        pressAt(downX, downY);
    };
    private final Runnable hold = () -> {
        if (state == PRESSED) hold();
    };
    private void hold() {
        state = DRAG;
        performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
        input.after(engine.touch(downX / density, downY / density, Engine.WORD, true));
    }

    private void pressAt(float x, float y) {
        engine.pointer(0, dp(x), dp(y), 0);
        engine.pointer(1, dp(x), dp(y), taps);
    }
    private void release(float x, float y) {
        engine.pointer(2, dp(x), dp(y), 0);
        input.after(engine.pointer(0, -1, -1, 0));  // no finger, no hover
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        float x = e.getX(), y = e.getY();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                requestFocus();
                touched = true;
                held = extending = false;
                if (menu != null) menu.finish();
                fling.forceFinished(true);
                engine.scrollEnd();
                state = WAIT;
                downX = lastX = x;
                downY = lastY = y;
                boolean again = e.getEventTime() - tapTime < ViewConfiguration.getDoubleTapTimeout()
                        && Math.hypot(x - tapX, y - tapY) < 3 * slop;
                taps = again ? taps + 1 : 1;
                velocity = VelocityTracker.obtain();
                velocity.addMovement(e);
                postDelayed(press, ViewConfiguration.getTapTimeout());
                postDelayed(hold, ViewConfiguration.getLongPressTimeout());
                return true;
            case MotionEvent.ACTION_MOVE:
                if (velocity != null) velocity.addMovement(e);
                if ((state == WAIT || state == PRESSED) && Math.hypot(x - downX, y - downY) > slop) {
                    if (state == PRESSED) release(-density, -density);  // let go outside: nothing is clicked
                    stopTimers();
                    state = SCROLL;
                }
                if (state == SCROLL) engine.scroll(dp(downX), dp(downY), (lastX - x) / density, (lastY - y) / density);
                else if (state == DRAG) {
                    if (Math.hypot(x - downX, y - downY) > slop) extending = true;
                    engine.drag(x / density, y / density, extending);
                }
                lastX = x;
                lastY = y;
                return true;
            case MotionEvent.ACTION_UP:
                stopTimers();
                if (state == WAIT) pressAt(downX, downY);
                if (state == WAIT || state == PRESSED) {
                    tapTime = e.getEventTime();
                    tapX = x;
                    tapY = y;
                    // a tap in the text it is already in: the keyboard again
                    postDelayed(() -> { if (input.writable()) keyboard(true); }, 150);
                }
                boolean tapped = state != DRAG;
                if (state == WAIT || state == PRESSED || state == DRAG) {
                    release(x, y);
                    if (tapped) input.after(engine.touch(x / density, y / density, taps == 2 ? Engine.WORD : Engine.CARET, false));
                }
                else if (state == SCROLL && velocity != null) {
                    velocity.computeCurrentVelocity(1000, ViewConfiguration.get(getContext()).getScaledMaximumFlingVelocity());
                    flingX = flingY = 0;
                    fling.fling(0, 0, (int) -velocity.getXVelocity(), (int) -velocity.getYVelocity(),
                            -100000, 100000, -100000, 100000);
                    postInvalidateOnAnimation();
                }
                end();
                if (held) offer();
                return true;
            case MotionEvent.ACTION_CANCEL:
                stopTimers();
                if (state == PRESSED || state == DRAG) release(-density, -density);
                end();
                return true;
            default:
                return true;
        }
    }

    private int flingX, flingY;

    @Override public void computeScroll() {
        if (!fling.computeScrollOffset()) return;
        engine.scroll(dp(downX), dp(downY), (fling.getCurrX() - flingX) / density, (fling.getCurrY() - flingY) / density);
        flingX = fling.getCurrX();
        flingY = fling.getCurrY();
        postInvalidateOnAnimation();
    }

    private void stopTimers() {
        removeCallbacks(press);
        removeCallbacks(hold);
    }
    private void end() {
        state = NONE;
        if (velocity != null) velocity.recycle();
        velocity = null;
    }

    /** A mouse or touchpad on a tablet, a Chromebook or the emulator. */
    @Override public boolean onGenericMotionEvent(MotionEvent e) {
        if (!e.isFromSource(InputDevice.SOURCE_CLASS_POINTER)) return super.onGenericMotionEvent(e);
        if (e.getActionMasked() == MotionEvent.ACTION_SCROLL) {
            engine.scroll(dp(e.getX()), dp(e.getY()), 40 * e.getAxisValue(MotionEvent.AXIS_HSCROLL),
                    -40 * e.getAxisValue(MotionEvent.AXIS_VSCROLL));
            return true;
        }
        return super.onGenericMotionEvent(e);
    }

    @Override public boolean onHoverEvent(MotionEvent e) {
        if (e.getActionMasked() == MotionEvent.ACTION_HOVER_MOVE) engine.drag(e.getX() / density, e.getY() / density, false);
        return true;
    }

    // ---- the keyboard -----------------------------------------------------------

    private void keyboard(boolean on) {
        InputMethodManager m = getContext().getSystemService(InputMethodManager.class);
        if (on) {
            requestFocus();
            m.showSoftInput(this, 0);
        } else m.hideSoftInputFromWindow(getWindowToken(), 0);
    }

    /** The keyboard follows the field, once the person has touched something. */
    @Override public void onField(Engine.Field f) {
        int had = input.writable() ? input.field().id : 0;
        input.onField(f);
        int has = input.writable() ? input.field().id : 0;
        if (has != 0 && has != had && touched) keyboard(true);
        else if (has == 0 && had != 0) keyboard(false);
        if (menu != null && has == 0) menu.finish();
        else if (menu != null) menu.invalidate();
    }

    @Override public boolean onCheckIsTextEditor() { return input.writable(); }

    @Override public InputConnection onCreateInputConnection(EditorInfo info) {
        if (input.writable()) return input.connect(info);
        info.inputType = InputType.TYPE_NULL;               // no text: a keyboard may press keys
        return new BaseInputConnection(this, false);
    }

    // ---- cut, copy, paste ---------------------------------------------------------

    private ActionMode menu;
    private boolean held, extending;

    @Override public void onHeld(boolean inText) {
        held = inText;
        if (inText && state == NONE) offer();
    }

    private void offer() {
        held = false;
        final int[] ids = {android.R.id.cut, android.R.id.copy, android.R.id.paste, android.R.id.selectAll};
        final int[] names = {android.R.string.cut, android.R.string.copy, android.R.string.paste, android.R.string.selectAll};
        menu = startActionMode(new ActionMode.Callback2() {
            @Override public boolean onCreateActionMode(ActionMode m, Menu list) {
                for (int i = 0; i < ids.length; i++) list.add(Menu.NONE, ids[i], i, names[i]);
                return true;
            }
            @Override public boolean onPrepareActionMode(ActionMode m, Menu list) {
                for (int id : ids) list.findItem(id).setVisible(input.can(id));
                return true;
            }
            @Override public boolean onActionItemClicked(ActionMode m, MenuItem item) {
                input.menu(item.getItemId());
                if (item.getItemId() == android.R.id.selectAll) m.invalidate();
                else m.finish();
                return true;
            }
            @Override public void onDestroyActionMode(ActionMode m) { menu = null; }
            @Override public void onGetContentRect(ActionMode m, View v, Rect r) {
                if (frame == null) return;
                r.set((int) ((frame.caretX - 40) * density), (int) (frame.caretTop * density),
                        (int) ((frame.caretX + 40) * density), (int) (frame.caretBottom * density));
            }
        }, ActionMode.TYPE_FLOATING);
    }

    @Override public boolean onKeyDown(int code, KeyEvent e) {
        int mods = (e.isShiftPressed() ? SHIFT : 0) | (e.isCtrlPressed() ? CTRL : 0);
        int key;
        boolean text = input.writable() && !e.isCtrlPressed();
        switch (code) {
            case KeyEvent.KEYCODE_DEL:
                if (text) { input.delete(-1); return true; }
                key = 8;
                break;
            case KeyEvent.KEYCODE_FORWARD_DEL:
                if (text) { input.delete(1); return true; }
                key = 127;
                break;
            case KeyEvent.KEYCODE_TAB: key = 9; break;
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_NUMPAD_ENTER:
                if (text && input.lines()) { input.insert("\n"); return true; }
                key = 13;
                break;
            case KeyEvent.KEYCODE_DPAD_CENTER: key = 13; break;
            case KeyEvent.KEYCODE_ESCAPE: key = 27; break;
            case KeyEvent.KEYCODE_DPAD_RIGHT: key = SDL | 79; break;
            case KeyEvent.KEYCODE_DPAD_LEFT: key = SDL | 80; break;
            case KeyEvent.KEYCODE_DPAD_DOWN: key = SDL | 81; break;
            case KeyEvent.KEYCODE_DPAD_UP: key = SDL | 82; break;
            case KeyEvent.KEYCODE_MOVE_HOME: key = SDL | 74; break;
            case KeyEvent.KEYCODE_PAGE_UP: key = SDL | 75; break;
            case KeyEvent.KEYCODE_MOVE_END: key = SDL | 77; break;
            case KeyEvent.KEYCODE_PAGE_DOWN: key = SDL | 78; break;
            default:
                if (e.isCtrlPressed() && code >= KeyEvent.KEYCODE_A && code <= KeyEvent.KEYCODE_Z) {
                    key = 'a' + code - KeyEvent.KEYCODE_A;
                    break;
                }
                int ch = e.getUnicodeChar();
                if (ch == 0 || (ch & Integer.MIN_VALUE) != 0) return super.onKeyDown(code, e);
                if (text) { input.insert(new String(Character.toChars(ch))); return true; }
                if (ch == ' ') engine.key(32, mods);    // as SDL: the key, then the character
                engine.text(new String(Character.toChars(ch)));
                return true;
        }
        input.after(engine.key(key, mods));
        return true;
    }

    @Override public WindowInsets onApplyWindowInsets(WindowInsets i) { return i; }
}

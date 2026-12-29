package org.glon.view;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.icu.text.BreakIterator;
import android.os.Bundle;
import android.text.Editable;
import android.text.InputFilter;
import android.text.InputType;
import android.text.Selection;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.view.KeyEvent;
import android.view.View;
import android.view.inputmethod.BaseInputConnection;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.ExtractedText;
import android.view.inputmethod.ExtractedTextRequest;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;

import java.nio.charset.StandardCharsets;

/**
 * GL-ANDROID-IME: the system's keyboard on Glon's focused field.
 *
 * Keyboards edit an Editable; Android's BaseInputConnection does all of that
 * (composing, correcting, deleting around the cursor). So this keeps one, the
 * same as the field Glon shows, and after each step of the keyboard sends the
 * one part that changed, with the selection. Glon's text is the real one: what
 * it reports back, when no edit of ours is still on its way, replaces this
 * copy if they differ. Everything here is on the screen's thread.
 */
final class TextInput {
    /** The longest text a Glon field can show (view/text-exact). */
    private static final int MOST = 3900;
    private static final int PASSWORD = 1, LINES = 2;       // Field.mode; 0: one line
    private static final char BULLET = '\u2022';

    private final View view;
    private final Engine engine;
    private final InputMethodManager imm;
    private final SpannableStringBuilder text = new SpannableStringBuilder();
    private Engine.Field field = Engine.Field.NONE;
    private String sent = "";                               // Glon's text once our edits have arrived
    private int sentCaret, sentAnchor;
    private long mine, other;                               // our last edit; the last key or tap
    private int batch;
    private int[] said = new int[4];
    private ExtractedTextRequest watch;

    TextInput(View v, Engine e) {
        view = v;
        engine = e;
        imm = v.getContext().getSystemService(InputMethodManager.class);
        text.setFilters(new InputFilter[] {this::clean});
    }

    Engine.Field field() { return field; }
    boolean writable() { return field.id != 0 && !field.readOnly; }
    boolean lines() { return field.mode == LINES; }

    /** A key or tap went to Glon by itself: wait for its result before the next edit. */
    void after(long event) { other = event; }

    // ---- from Glon --------------------------------------------------------------

    void onField(Engine.Field f) {
        if (f.upto < mine) return;                          // an edit of ours is still on its way
        boolean another = f.id != field.id || f.mode != field.mode || f.readOnly != field.readOnly;
        field = f;
        boolean same = f.text.contentEquals(text);
        if (same && !another && f.caret == Selection.getSelectionEnd(text) && f.anchor == Selection.getSelectionStart(text)) return;
        if (!same || another) {
            InputFilter[] keep = text.getFilters();
            text.setFilters(new InputFilter[0]);
            text.clear();
            text.clearSpans();
            text.append(f.text);
            text.setFilters(keep);
        }
        Selection.setSelection(text, f.anchor, f.caret);
        sent = f.text;
        sentCaret = f.caret;
        sentAnchor = f.anchor;
        if (!same || another) {
            batch = 0;
            watch = null;
            imm.restartInput(view);
        } else tell();
    }

    /** Before an edit: the text as Glon has it after the keys and taps so far. */
    private void sync() {
        if (engine.waitFor(other)) onField(engine.field());
    }

    // ---- to Glon ----------------------------------------------------------------

    private void send() {
        if (batch > 0 || field.id == 0) return;
        String now = text.toString();
        int caret = Selection.getSelectionEnd(text), anchor = Selection.getSelectionStart(text);
        if (caret < 0) Selection.setSelection(text, caret = anchor = now.length());
        if (!now.equals(sent) || caret != sentCaret || anchor != sentAnchor) {
            int a = 0, most = Math.min(now.length(), sent.length());
            while (a < most && now.charAt(a) == sent.charAt(a)) a++;
            if (a > 0 && Character.isHighSurrogate(now.charAt(a - 1))) a--;
            int z = 0;
            while (z < most - a && now.charAt(now.length() - 1 - z) == sent.charAt(sent.length() - 1 - z)) z++;
            if (z > 0 && Character.isLowSurrogate(now.charAt(now.length() - z))) z--;
            String part = now.substring(a, now.length() - z);
            if (field.mode == PASSWORD && !part.isEmpty()) {        // here, as there: bullets
                int n = part.codePointCount(0, part.length()), shorter = part.length() - n;
                StringBuilder dots = new StringBuilder();
                for (int i = 0; i < n; i++) dots.append(BULLET);
                text.replace(a, now.length() - z, dots);
                caret -= caret >= a + part.length() ? shorter : 0;
                anchor -= anchor >= a + part.length() ? shorter : 0;
                Selection.setSelection(text, anchor, caret);
                now = text.toString();
            }
            mine = engine.edit(field.id, sent, a, sent.length() - z, part, now, caret, anchor);
            sent = now;
            sentCaret = caret;
            sentAnchor = anchor;
        }
        tell();
    }

    /** The keyboard hears where the selection and the composed part are now. */
    private void tell() {
        int[] is = {Selection.getSelectionStart(text), Selection.getSelectionEnd(text),
                BaseInputConnection.getComposingSpanStart(text), BaseInputConnection.getComposingSpanEnd(text)};
        if (watch != null) imm.updateExtractedText(view, watch.token, extracted());
        if (java.util.Arrays.equals(is, said)) return;
        said = is;
        imm.updateSelection(view, Math.min(is[0], is[1]), Math.max(is[0], is[1]), Math.min(is[2], is[3]), Math.max(is[2], is[3]));
    }

    /** What may enter a field: no control characters, lines only in an area, no more than fits. */
    private CharSequence clean(CharSequence s, int start, int end, Spanned dest, int dstart, int dend) {
        int room = MOST - bytes(dest.subSequence(0, dstart)) - bytes(dest.subSequence(dend, dest.length()));
        StringBuilder b = new StringBuilder();
        for (int i = start; i < end; ) {
            int c = Character.codePointAt(s, i);
            i += Character.charCount(c);
            if (c == '\t' || (c == '\n' && field.mode != LINES)) c = ' ';
            if ((c < 32 && c != '\n') || c == 127 || (c >= 0xD800 && c < 0xE000)) continue;
            room -= c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4;
            if (room < 0) break;
            b.appendCodePoint(c);
        }
        return b.length() == end - start && b.toString().contentEquals(s.subSequence(start, end)) ? null : b;
    }
    private static int bytes(CharSequence s) { return s.toString().getBytes(StandardCharsets.UTF_8).length; }

    // ---- keys and the menu, on the same copy --------------------------------------

    void insert(CharSequence s) {
        sync();
        if (!writable()) return;
        BaseInputConnection.removeComposingSpans(text);
        text.replace(from(), to(), s);
        Selection.setSelection(text, to());
        send();
    }

    /** Backspace (-1) or Delete (1): the selection, or one character as people see them. */
    void delete(int way) {
        sync();
        if (!writable()) return;
        BaseInputConnection.removeComposingSpans(text);
        int a = from(), b = to();
        if (a == b) {
            BreakIterator i = BreakIterator.getCharacterInstance();
            i.setText(text.toString());
            if (way < 0) a = a == 0 ? 0 : i.preceding(a);
            else b = b == text.length() ? b : i.following(b);
        }
        text.delete(a, b);
        send();
    }

    private int from() { return Math.min(Selection.getSelectionStart(text), Selection.getSelectionEnd(text)); }
    private int to() { return Math.max(Selection.getSelectionStart(text), Selection.getSelectionEnd(text)); }

    boolean can(int id) {
        boolean some = field.id != 0 && from() != to() && field.mode != PASSWORD;
        if (id == android.R.id.copy) return some;
        if (id == android.R.id.cut) return some && writable();
        if (id == android.R.id.paste) return writable() && clipboard().hasPrimaryClip();
        return id == android.R.id.selectAll && text.length() > 0 && to() - from() < text.length();
    }

    boolean menu(int id) {
        sync();
        if (id == android.R.id.pasteAsPlainText) id = android.R.id.paste;
        if (!can(id)) return false;
        if (id == android.R.id.selectAll) {
            Selection.selectAll(text);
            send();
        } else if (id == android.R.id.paste) {
            ClipData d = clipboard().getPrimaryClip();
            if (d != null && d.getItemCount() > 0) insert(d.getItemAt(0).coerceToText(view.getContext()).toString());
        } else {
            clipboard().setPrimaryClip(ClipData.newPlainText("Glon", text.subSequence(from(), to()).toString()));
            if (id == android.R.id.cut) delete(-1);
        }
        return true;
    }
    private ClipboardManager clipboard() {
        return (ClipboardManager) view.getContext().getSystemService(Context.CLIPBOARD_SERVICE);
    }

    // ---- the keyboard's side -------------------------------------------------------

    InputConnection connect(EditorInfo info) {
        info.imeOptions = EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_FLAG_NO_EXTRACT_UI;
        int type = InputType.TYPE_CLASS_TEXT;
        if (field.mode == PASSWORD) {
            type |= InputType.TYPE_TEXT_VARIATION_PASSWORD;
            info.imeOptions |= EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING;
        } else type |= InputType.TYPE_TEXT_FLAG_AUTO_CORRECT;
        if (field.mode == LINES) {
            type |= InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES;
            info.imeOptions |= EditorInfo.IME_ACTION_NONE | EditorInfo.IME_FLAG_NO_ENTER_ACTION;
        } else info.imeOptions |= EditorInfo.IME_ACTION_DONE;
        info.inputType = type;
        info.initialSelStart = from();
        info.initialSelEnd = to();
        info.setInitialSurroundingText(text);
        said = new int[] {Selection.getSelectionStart(text), Selection.getSelectionEnd(text), -1, -1};
        batch = 0;
        return new Connection(field.id);
    }

    private ExtractedText extracted() {
        ExtractedText e = new ExtractedText();
        e.text = text.toString();
        e.partialStartOffset = e.partialEndOffset = -1;
        e.selectionStart = from();
        e.selectionEnd = to();
        if (field.mode != LINES) e.flags = ExtractedText.FLAG_SINGLE_LINE;
        return e;
    }

    private final class Connection extends BaseInputConnection {
        private final int id;                               // the field it was made for

        Connection(int id) {
            super(view, true);
            this.id = id;
        }
        /** Each step of the keyboard: on the right text, and sent when it is whole. */
        private boolean step(java.util.function.BooleanSupplier s) {
            if (batch == 0) sync();
            if (id != field.id || !writable()) return false;
            batch++;
            boolean ok;
            try {
                ok = s.getAsBoolean();
            } finally {
                if (batch > 0) batch--;
            }
            send();
            return ok;
        }
        @Override public Editable getEditable() { return text; }
        @Override public boolean beginBatchEdit() {
            if (id != field.id) return false;
            if (batch == 0) sync();
            batch++;
            return true;
        }
        @Override public boolean endBatchEdit() {
            if (id != field.id || batch == 0) return false;
            batch--;
            send();
            return batch > 0;
        }
        @Override public boolean commitText(CharSequence s, int cursor) {
            if (field.mode != LINES && "\n".contentEquals(s)) return performEditorAction(EditorInfo.IME_ACTION_DONE);
            return step(() -> super.commitText(s, cursor));
        }
        @Override public boolean setComposingText(CharSequence s, int cursor) { return step(() -> super.setComposingText(s, cursor)); }
        @Override public boolean setComposingRegion(int a, int b) { return step(() -> super.setComposingRegion(a, b)); }
        @Override public boolean finishComposingText() { return step(super::finishComposingText); }
        @Override public boolean deleteSurroundingText(int a, int b) { return step(() -> super.deleteSurroundingText(a, b)); }
        @Override public boolean deleteSurroundingTextInCodePoints(int a, int b) {
            return step(() -> super.deleteSurroundingTextInCodePoints(a, b));
        }
        @Override public boolean setSelection(int a, int b) { return step(() -> super.setSelection(a, b)); }
        /**
         * A key the keyboard presses. Android would send it round by the window's
         * queue, and text committed after it would arrive first: so here, in its turn.
         */
        @Override public boolean sendKeyEvent(KeyEvent e) {
            int code = e.getKeyCode();
            if (id != field.id || e.isSystem()) return super.sendKeyEvent(e);
            if (e.getAction() == KeyEvent.ACTION_UP && code == pressed) {
                pressed = 0;
                return true;
            }
            if (e.getAction() != KeyEvent.ACTION_DOWN) return super.sendKeyEvent(e);
            int open = batch;                               // what the batch has so far goes before the key
            batch = 0;
            send();
            boolean ours = view.onKeyDown(code, e);
            if (ours && open > 0) sync();                   // and what follows in it, after
            batch = open;
            pressed = ours ? code : 0;
            return ours || super.sendKeyEvent(e);
        }
        private int pressed;
        @Override public boolean performContextMenuAction(int what) { return id == field.id && menu(what); }
        @Override public boolean performEditorAction(int action) {
            if (id != field.id) return false;
            BaseInputConnection.removeComposingSpans(text);
            after(engine.key(13, 0));
            return true;
        }
        @Override public ExtractedText getExtractedText(ExtractedTextRequest r, int flags) {
            if (id != field.id) return null;
            watch = (flags & GET_EXTRACTED_TEXT_MONITOR) != 0 ? r : null;
            return extracted();
        }
        @Override public boolean performPrivateCommand(String action, Bundle data) { return false; }
    }
}

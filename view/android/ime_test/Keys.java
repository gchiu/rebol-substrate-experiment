package org.glon.imetest;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.inputmethodservice.InputMethodService;
import android.util.Base64;
import android.util.Log;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.ExtractedText;
import android.view.inputmethod.ExtractedTextRequest;
import android.view.inputmethod.InputConnection;
import java.nio.charset.StandardCharsets;

/** A keyboard without keys: accept_ime.py sends it the calls to make, one a line. */
public final class Keys extends InputMethodService {
    private int starts, s0, s1, c0, c1;

    private final BroadcastReceiver told = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) {
            StringBuilder out = new StringBuilder();
            for (String line : new String(Base64.decode(i.getStringExtra("do"), 0), StandardCharsets.UTF_8).split("\n"))
                one(line.split("\t", -1), out);
            Log.i("imetest", i.getStringExtra("n") + " " + Base64.encodeToString(out.toString().getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP));
        }
    };

    private void one(String[] a, StringBuilder out) {
        InputConnection k = getCurrentInputConnection();
        if (k == null) { out.append("none\n"); return; }
        switch (a[0]) {
            case "commit": k.commitText(a[1].replace("\\n", "\n"), 1); break;
            case "compose": k.setComposingText(a[1], 1); break;
            case "finish": k.finishComposingText(); break;
            case "region": k.setComposingRegion(n(a[1]), n(a[2])); break;
            case "delete": k.deleteSurroundingText(n(a[1]), n(a[2])); break;
            case "delete-points": k.deleteSurroundingTextInCodePoints(n(a[1]), n(a[2])); break;
            case "select": k.setSelection(n(a[1]), n(a[2])); break;
            case "key": sendDownUpKeyEvents(n(a[1])); break;
            case "menu": k.performContextMenuAction(n(a[1])); break;
            case "action": k.performEditorAction(EditorInfo.IME_ACTION_DONE); break;
            case "begin": k.beginBatchEdit(); break;
            case "end": k.endBatchEdit(); break;
            case "wait": try { Thread.sleep(n(a[1])); } catch (InterruptedException e) { } break;
            case "text": {
                ExtractedText e = k.getExtractedText(new ExtractedTextRequest(), 0);
                out.append(e == null ? "null" : e.text + "|" + e.selectionStart + "|" + e.selectionEnd).append('\n');
                break;
            }
            case "size": out.append(k.getExtractedText(new ExtractedTextRequest(), 0).text.length()).append('\n'); break;
            case "around":
                out.append(k.getTextBeforeCursor(1000, 0)).append('|').append(k.getSelectedText(0)).append('|')
                        .append(k.getTextAfterCursor(1000, 0)).append('\n');
                break;
            case "heard": {
                EditorInfo e = getCurrentInputEditorInfo();
                out.append(starts + "|" + s0 + "," + s1 + "|" + c0 + "," + c1 + "|" + Integer.toHexString(e.inputType)).append('\n');
                break;
            }
            default: out.append("? " + a[0] + "\n");
        }
    }
    private static int n(String s) { return Integer.parseInt(s); }

    @Override public void onCreate() {
        super.onCreate();
        registerReceiver(told, new IntentFilter("org.glon.imetest.DO"), "android.permission.DUMP", null, Context.RECEIVER_EXPORTED);
    }
    @Override public void onDestroy() { unregisterReceiver(told); super.onDestroy(); }
    @Override public View onCreateInputView() {
        View v = new View(this) {
            @Override protected void onMeasure(int w, int h) { setMeasuredDimension(MeasureSpec.getSize(w), 600); }
        };
        v.setBackgroundColor(0xFF336699);
        return v;
    }
    @Override public void onStartInput(EditorInfo e, boolean again) {
        starts++;
        s0 = e.initialSelStart; s1 = e.initialSelEnd; c0 = c1 = -1;
    }
    @Override public void onUpdateSelection(int os, int oe, int ns, int ne, int cs, int ce) { s0 = ns; s1 = ne; c0 = cs; c1 = ce; }
}

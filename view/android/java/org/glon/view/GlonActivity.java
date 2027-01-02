package org.glon.view;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.FrameLayout;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

/** The window: a GlonView inside the part of the screen that is free. */
public final class GlonActivity extends Activity {
    private Engine engine;
    private GlonView view;
    private int shade;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        engine = Engine.get(this);
        if (saved == null) engine.services.orphaned();       // no result can come to this one
        if (saved == null) opened(getIntent());
        String[] app = chosen();
        view = new GlonView(this, engine, app[0], app[1]);
        FrameLayout frame = new FrameLayout(this);
        frame.addView(view);
        frame.setBackgroundColor(0xFF1C1F24);
        // bars, a camera cut-out and the keyboard all shrink the application
        frame.setOnApplyWindowInsetsListener((v, i) -> {
            Insets s = i.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout()
                    | WindowInsets.Type.ime());
            v.setPadding(s.left, s.top, s.right, s.bottom);
            return WindowInsets.CONSUMED;
        });
        view.setBackgroundListener(color -> {
            if (color == shade) return;
            shade = color;
            frame.setBackgroundColor(color);
            boolean light = Color.luminance(color) > 0.4f;
            int bars = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                    | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) c.setSystemBarsAppearance(light ? bars : 0, bars);
        });
        view.setBackListener(this::backWanted);
        getWindow().setDecorFitsSystemWindows(false);
        setContentView((View) frame);
    }

    /**
     * assets/apps.txt lists the packaged applications ("name path service ...":
     * the services the application is given), the default first. A start command may name one of them, never a path:
     * adb shell am start -n org.glon.view/.GlonActivity --es app members
     */
    private String[] chosen() {
        String want = getIntent().getStringExtra("app");
        String[] first = null;
        try {
            String list = new String(Engine.all(getAssets().open("apps.txt")), StandardCharsets.UTF_8);
            for (String line : list.split("\n")) {
                String[] part = line.trim().split(" +", 3);
                if (part.length < 2) continue;
                String[] app = { part[1], part.length > 2 ? part[2] : "" };
                if (first == null) first = app;
                if (part[0].equals(want)) return app;
            }
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        return first;
    }

    // GL-ANDROID-3: Back is the application's only while it asks for it, so that
    // the system can otherwise show where Back leads. An open keyboard is first.
    private boolean back;
    private Object callback;                    // OnBackInvokedCallback, Android 13

    private void backWanted(boolean on) {
        if (on == back) return;
        back = on;
        if (Build.VERSION.SDK_INT < 33) return;
        if (callback == null) callback = (OnBackInvokedCallback) engine::back;
        OnBackInvokedDispatcher d = getOnBackInvokedDispatcher();
        if (on) d.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, (OnBackInvokedCallback) callback);
        else d.unregisterOnBackInvokedCallback((OnBackInvokedCallback) callback);
    }

    /** Android 11 and 12 only. */
    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        if (back) engine.back();
        else super.onBackPressed();
    }

    @Override protected void onNewIntent(android.content.Intent i) {
        super.onNewIntent(i);
        opened(i);
    }

    /** GL-ANDROID-PUSH: from a notification, and not again from the list of recent applications. */
    private void opened(android.content.Intent i) {
        if (PushService.OPEN.equals(i.getAction()) && (i.getFlags() & android.content.Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) == 0)
            engine.services.openedBy(i.getStringExtra(PushService.NAME));
    }

    @Override protected void onStart() {
        super.onStart();
        engine.setListener(view);
        engine.setVisible(true);
        engine.services.attach(this);
    }

    @Override protected void onActivityResult(int code, int result, android.content.Intent data) {
        engine.services.onResult(code, result, data);
    }

    @Override public void onRequestPermissionsResult(int code, String[] names, int[] results) {
        engine.services.onPermission(code, names, results);
    }

    @Override protected void onStop() {
        engine.services.detach(this);
        engine.setVisible(false);
        engine.setListener(null);
        super.onStop();
    }
}

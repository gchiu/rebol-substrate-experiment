package org.glon.view;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Insets;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.FrameLayout;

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
        view = new GlonView(this, engine, chosen());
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
        getWindow().setDecorFitsSystemWindows(false);
        setContentView((View) frame);
    }

    /**
     * assets/apps.txt lists the packaged applications ("name path"), the
     * default first. A start command may name one of them, never a path:
     * adb shell am start -n org.glon.view/.GlonActivity --es app members
     */
    private String chosen() {
        String want = getIntent().getStringExtra("app"), first = null;
        try {
            String list = new String(Engine.all(getAssets().open("apps.txt")), StandardCharsets.UTF_8);
            for (String line : list.split("\n")) {
                int sp = line.indexOf(' ');
                if (sp < 0) continue;
                String path = line.substring(sp + 1).trim();
                if (first == null) first = path;
                if (line.substring(0, sp).equals(want)) return path;
            }
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        return first;
    }

    @Override protected void onStart() {
        super.onStart();
        engine.setListener(view);
        engine.setVisible(true);
    }

    @Override protected void onStop() {
        engine.setVisible(false);
        engine.setListener(null);
        super.onStop();
    }
}

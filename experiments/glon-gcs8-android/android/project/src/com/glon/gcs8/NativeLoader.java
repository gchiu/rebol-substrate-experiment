package com.glon.gcs8;

import android.app.NativeActivity;
import android.os.Bundle;
import android.content.res.AssetManager;
import android.util.Log;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;

public class NativeLoader extends NativeActivity {
    private static final String TAG = "GlonGCS8";
    private static final String DEFAULT_SCENE = "scenes/ai-session.gcs";
    private static final String[] SCENES = {
        "scenes/clean.gcs",
        "scenes/worn.gcs",
        "scenes/ai-session.gcs"
    };

    static {
        System.loadLibrary("main");
    }

    private static native void nativeSetRoot(String root, String scene);

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        try {
            File files = getFilesDir();
            copyAsset("jupyter/prelude.glon", new File(files, "jupyter/prelude.glon"));
            copyAsset("experiments/glon-gcs5-texture-graphs/host-components.glon",
                      new File(files, "experiments/glon-gcs5-texture-graphs/host-components.glon"));
            for (String name : SCENES) {
                copyAsset(name, new File(files, name));
            }
            String requested = getIntent().getStringExtra("scene");
            String selected = isKnownScene(requested) ? requested : DEFAULT_SCENE;
            File scene = new File(files, "scene.gcs");
            copyAsset(selected, scene);
            Log.i(TAG, "Using scene asset " + selected);
            nativeSetRoot(files.getAbsolutePath(), scene.getAbsolutePath());
        } catch (Exception e) {
            Log.e(TAG, "asset setup failed", e);
        }
        super.onCreate(savedInstanceState);
    }

    private static boolean isKnownScene(String name) {
        if (name == null) return false;
        for (String scene : SCENES) {
            if (scene.equals(name)) return true;
        }
        return false;
    }

    private void copyAsset(String name, File out) throws Exception {
        AssetManager am = getAssets();
        InputStream in = am.open(name);
        File parent = out.getParentFile();
        if (parent != null) parent.mkdirs();
        OutputStream os = new FileOutputStream(out);
        byte[] buf = new byte[16384];
        int n;
        while ((n = in.read(buf)) > 0) os.write(buf, 0, n);
        os.close();
        in.close();
    }
}

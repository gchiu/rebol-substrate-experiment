package org.glon.view;

import android.content.Context;
import android.os.BatteryManager;
import android.util.Log;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * GL-ANDROID-PUSH: what push did and when, to judge it by. A line each:
 *     seconds-since-1970 battery% c|- what detail
 * c: charging. Never an address, a key, a title or a text.
 */
final class PushLog {
    private static final int LIMIT = 64_000, PAGE = 3_800;

    private static File file(Context c, String name) {
        return new File(c.getFilesDir(), "push-" + name + ".log");
    }

    static synchronized void note(Context c, String name, String what, String detail) {
        BatteryManager b = c.getSystemService(BatteryManager.class);
        String line = System.currentTimeMillis() / 1000 + " " + b.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) + (b.isCharging() ? " c " : " - ") + what + (detail.isEmpty() ? "" : " " + detail) + "\n";
        Log.i("glon", "push " + name + ": " + what + " " + detail);
        File f = file(c, name);
        try {
            if (f.length() > LIMIT) {
                String s = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
                s = s.substring(s.indexOf('\n', s.length() / 2) + 1);
                Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8));
            }
            try (FileOutputStream o = new FileOutputStream(f, true)) {
                o.write(line.getBytes(StandardCharsets.UTF_8));
            }
        } catch (IOException e) {
            Log.i("glon", "push: the log was not written");
        }
    }

    /** Page 0 is the newest; "" when there is no more. Whole lines. */
    static synchronized String page(Context c, String name, int page) {
        try {
            String s = new String(Files.readAllBytes(file(c, name).toPath()), StandardCharsets.UTF_8);
            return Push.page(s, page, PAGE);
        } catch (IOException e) {
            return "";
        }
    }
}

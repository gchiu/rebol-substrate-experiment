package org.glon.view;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.net.ConnectivityManager;
import android.net.Network;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;

import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.TreeSet;

/**
 * GL-ANDROID-PUSH: keeps the connections of push while the application is not on
 * the screen, and shows what comes. It starts no Glon session and judges nothing:
 * touching a notification opens the application, which looks for itself.
 *
 * Only packages with "services push" declare this service and its receiver.
 */
public final class PushService extends Service {
    static final String OPEN = "org.glon.view.PUSH_OPEN", NAME = "push";
    private static final String LOOK = "org.glon.view.PUSH_LOOK", ALERTS = "glon-alerts", LINK = "glon-link";
    private static final int LINK_ID = 1, ALERT_ID = 2;
    private static final long LOOK_EVERY = 15 * 60_000, SILENT = 5 * 60_000;
    private static PushService running;                     // screen thread

    private final Map<String, Push> open = new HashMap<>();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private ConnectivityManager.NetworkCallback network;
    private Network known;

    // ---- what is kept: private storage, not backed up --------------------------

    static SharedPreferences store(Context c) {
        return c.getSharedPreferences("push", Context.MODE_PRIVATE);
    }

    private static TreeSet<String> wanted(Context c) {
        TreeSet<String> names = new TreeSet<>();
        for (Map.Entry<String, ?> e : store(c).getAll().entrySet())
            if (e.getKey().endsWith(".on") && Boolean.TRUE.equals(e.getValue())) names.add(e.getKey().substring(0, e.getKey().length() - 3));
        return names;
    }

    static boolean wanted(Context c, String name) {
        return store(c).getBoolean(name + ".on", false);
    }

    /** The name under which Addresses keeps an entry of push; no entry of https can have it. */
    static String entry(String name) {
        return "push." + name;
    }

    // ---- from Services (screen thread) -------------------------------------------

    static void want(Context c, String name, boolean on) {
        store(c).edit().putBoolean(name + ".on", on).commit();
        PushLog.note(c, name, on ? "on" : "off", "");
        if (on || running != null) begin(c);
    }

    /** Another address: what was noted about the old one means nothing. */
    static void addressChanged(Context c, String name) {
        PushService s = running;
        Push p = s == null ? null : s.open.remove(name);
        if (p != null) {
            p.end();
            aside(p::stop);
        }
        SharedPreferences.Editor e = store(c).edit();
        for (String k : new String[] { "since", "start", "seen", "last" }) e.remove(name + "." + k);
        e.commit();
        if (Addresses.address(c, entry(name)).isEmpty()) want(c, name, false);
        else if (wanted(c, name)) begin(c);
    }

    private static void begin(Context c) {
        try {
            c.startForegroundService(new Intent(c, PushService.class));
        } catch (RuntimeException e) {                      // Android 12 and newer: not now, from the background
            for (String n : wanted(c)) PushLog.note(c, n, "refused", "Android did not let it start");
        }
    }

    /** state | seconds since the last sign of life | notifications on or off | battery free or restricted */
    static String status(Context c, String name) {
        Push p = running == null ? null : running.open.get(name);
        long quiet = p == null ? -1 : p.quiet();
        return (!wanted(c, name) ? "off" : quiet < 0 ? "waiting" : "connected") + "|" + (quiet < 0 ? "" : Long.toString(quiet / 1000)) + "|" + (allowed(c) ? "on" : "off")
                + "|" + (c.getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(c.getPackageName()) ? "free" : "restricted");
    }

    static boolean allowed(Context c) {
        NotificationManager m = c.getSystemService(NotificationManager.class);
        NotificationChannel a = m.getNotificationChannel(ALERTS);
        return m.areNotificationsEnabled() && (a == null || a.getImportance() != NotificationManager.IMPORTANCE_NONE);
    }

    // ---- the service (screen thread) ----------------------------------------------

    @Override public IBinder onBind(Intent i) {
        return null;
    }

    @Override public void onCreate() {
        running = this;
        NotificationManager m = getSystemService(NotificationManager.class);
        NotificationChannel link = new NotificationChannel(LINK, "Connection", NotificationManager.IMPORTANCE_MIN);
        link.setDescription("Shown while this application waits for messages. Silent.");
        link.setShowBadge(false);
        m.createNotificationChannel(link);
        m.createNotificationChannel(new NotificationChannel(ALERTS, "Alerts", NotificationManager.IMPORTANCE_HIGH));
        network = new ConnectivityManager.NetworkCallback() {
            @Override public void onAvailable(Network n) {
                if (n.equals(known)) return;
                known = n;
                each("network", p -> p.networkChanged());
            }

            @Override public void onLost(Network n) {
                if (!n.equals(known)) return;
                known = null;
                each("offline", p -> { });
            }
        };
        getSystemService(ConnectivityManager.class).registerDefaultNetworkCallback(network, ui);
    }

    private interface Act {
        void on(Push p);
    }

    /** Ending a connection can itself wait for the network: never on the screen's thread. */
    private void each(String what, Act act) {
        for (Map.Entry<String, Push> e : open.entrySet()) {
            PushLog.note(this, e.getKey(), what, "");
            aside(() -> act.on(e.getValue()));
        }
    }

    private static void aside(Runnable r) {
        new Thread(r, "push-aside").start();
    }

    @Override public int onStartCommand(Intent i, int flags, int id) {
        Notification n = new Notification.Builder(this, LINK).setSmallIcon(android.R.drawable.stat_notify_sync_noanim)
                .setContentTitle("Waiting for messages").setOngoing(true).setShowWhen(false).setContentIntent(opens(null)).build();
        TreeSet<String> names = wanted(this);
        try {
            if (Build.VERSION.SDK_INT >= 34) startForeground(LINK_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            else startForeground(LINK_ID, n);
        } catch (IllegalStateException e) {                 // restarted by the system at a moment when it may not
            for (String name : names) PushLog.note(this, name, "refused", "Android did not let it start");
            if (!names.isEmpty()) later(this);
            stopSelf();
            return START_NOT_STICKY;
        }
        for (Iterator<Map.Entry<String, Push>> it = open.entrySet().iterator(); it.hasNext(); ) {
            Map.Entry<String, Push> e = it.next();
            if (names.contains(e.getKey())) continue;
            aside(e.getValue()::stop);
            it.remove();
        }
        for (String name : names) if (!open.containsKey(name)) connect(name);
        if (open.isEmpty()) {
            stopForeground(STOP_FOREGROUND_REMOVE);
            stopSelf();
            return START_NOT_STICKY;
        }
        later(this);
        return START_STICKY;
    }

    private void connect(String name) {
        String address = Addresses.address(this, entry(name)), key = Addresses.key(this, entry(name));
        if (address.isEmpty()) return;
        SharedPreferences s = store(this);
        Push p = new Push(() -> Push.transport(address, key), new Push.Memory() {
            @Override public String get(String k) {
                return s.getString(name + "." + k, "");
            }

            @Override public void put(String k, String v, String k2, String v2) {
                SharedPreferences.Editor e = s.edit().putString(name + "." + k, v);
                if (k2 != null) e.putString(name + "." + k2, v2);
                e.commit();                                 // on disk: what was shown must not be forgotten
            }
        }, new Push.Out() {
            @Override public void show(PushTransport.Message m) {
                long now = System.currentTimeMillis() / 1000;
                PushLog.note(PushService.this, name, allowed(PushService.this) ? "message" : "message-hidden", m.time + " " + (now - m.time));
                PushService.this.show(name, m.id, m.title.isEmpty() ? "A message" : m.title, m.text, m.time * 1000);
            }

            @Override public void note(String what, String detail) {
                PushLog.note(PushService.this, name, what, detail);
                if (what.equals("cut")) PushService.this.show(name, "gap", "Messages may be missing", "More messages were waiting than the server gives back.", System.currentTimeMillis());
                if (what.equals("gap")) PushService.this.show(name, "gap", "Messages may be missing",
                        "There was no connection for " + Long.parseLong(detail) / 3600 + " hours. Older messages are not kept that long.", System.currentTimeMillis());
            }
        }, SystemClock::elapsedRealtime, System::currentTimeMillis, 5_000, LOOK_EVERY);
        open.put(name, p);
        new Thread(p, "push-" + name).start();
    }

    private PendingIntent opens(String name) {
        Intent i = new Intent(this, GlonActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        if (name != null) i.setAction(OPEN).putExtra(NAME, name);
        return PendingIntent.getActivity(this, name == null ? 0 : 1 + (name.hashCode() & 0xffff), i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    /** The same id replaces, and does not sound again. A locked screen shows only that there is something. */
    private void show(String name, String id, String title, String text, long when) {
        Notification quiet = new Notification.Builder(this, ALERTS).setSmallIcon(android.R.drawable.stat_sys_warning)
                .setContentTitle(getApplicationInfo().loadLabel(getPackageManager())).setContentText("Open to see").build();
        Notification n = new Notification.Builder(this, ALERTS).setSmallIcon(android.R.drawable.stat_sys_warning).setContentTitle(title).setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text)).setWhen(when).setShowWhen(true).setOnlyAlertOnce(true).setAutoCancel(true)
                .setCategory(Notification.CATEGORY_ERROR).setVisibility(Notification.VISIBILITY_PRIVATE).setPublicVersion(quiet).setContentIntent(opens(name)).build();
        getSystemService(NotificationManager.class).notify(name + "/" + id, ALERT_ID, n);
    }

    @Override public void onDestroy() {
        running = null;
        getSystemService(ConnectivityManager.class).unregisterNetworkCallback(network);
        for (Push p : open.values()) aside(p::stop);
        open.clear();
    }

    // ---- a look now and then, and after the device starts -----------------------------

    /** Inexact, and allowed while the device dozes; the system may put it off. Needs no permission. */
    private static void later(Context c) {
        PendingIntent p = PendingIntent.getBroadcast(c, 0, new Intent(c, Wake.class).setAction(LOOK), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        c.getSystemService(AlarmManager.class).setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, SystemClock.elapsedRealtime() + LOOK_EVERY, p);
    }

    public static final class Wake extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            String a = i.getAction();
            boolean look = LOOK.equals(a);
            if (!look && !Intent.ACTION_BOOT_COMPLETED.equals(a) && !Intent.ACTION_MY_PACKAGE_REPLACED.equals(a)) return;
            TreeSet<String> names = wanted(c);
            if (names.isEmpty()) return;
            PushService s = running;
            for (String n : names) {
                Push p = s == null ? null : s.open.get(n);
                long quiet = p == null ? -1 : p.quiet();
                PushLog.note(c, n, look ? "look" : Intent.ACTION_BOOT_COMPLETED.equals(a) ? "boot" : "updated", p == null ? "not running" : quiet < 0 ? "waiting" : Long.toString(quiet / 1000));
                if (p != null) aside(() -> p.look(SILENT));
            }
            later(c);
            if (s == null) begin(c);
        }
    }
}

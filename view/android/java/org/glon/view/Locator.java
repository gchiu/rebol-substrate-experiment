package org.glon.view;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.location.GnssStatus;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.SystemClock;
import android.util.Log;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

/**
 * One location for one request (GL-ANDROID-1.1), with Android's own
 * LocationManager: no Google Play Services.
 *
 * Why it is not one call to getCurrentLocation: for an application with only
 * the approximate permission, Android renews a location every 10 minutes at
 * most. That call gives back nothing older than 30 seconds, but does not ask
 * the source again before the 10 minutes are over: in between it can only time
 * out. Nor does an approximate request to the "fused" source turn GPS on. So:
 * a remembered location that is recent enough is an answer, and otherwise all
 * the sources that are on are asked together.
 *
 * On the screen's thread only. End is called once at most, and never after
 * stop().
 */
final class Locator implements LocationListener {
    interface Report {
        void waiting(String detail);
        void end(String status, String detail);
    }

    static final int NONE = 0, APPROXIMATE = 1, PRECISE = 2;
    private static final String[] LEVEL = { "none", "approximate", "precise" };
    private static final long GOOD_METRES = 30;         // a precise request looks no further
    private static final long APPROXIMATE_EVERY = 600;  // seconds: Android's own limit

    private final Context context;
    private final LocationManager manager;
    private final Handler ui;
    private final Report report;
    private final int seconds, maxAge, level;
    private final boolean trace;
    private final Map<String, String> asked = new TreeMap<>();      // source -> what became of it
    private final Runnable tick = this::tick, late = this::late;
    private GnssStatus.Callback sky;
    private Location best, kept;        // kept: the remembered one, if it was recent enough
    private long begun;
    private int seen, used;
    private boolean ended;

    Locator(Context c, Handler ui, int seconds, int maxAge, boolean precise, boolean trace, Report r) {
        context = c;
        this.ui = ui;
        this.seconds = seconds;
        this.maxAge = maxAge;
        this.trace = trace;
        report = r;
        manager = c.getSystemService(LocationManager.class);
        level = Math.min(precise ? PRECISE : APPROXIMATE, granted(c));
    }

    /** What the person allows now. */
    static int granted(Context c) {
        if (c.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) return PRECISE;
        return c.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED ? APPROXIMATE : NONE;
    }

    /** "level|on|source on, source off ...": asks nobody, needs no permission. */
    static String status(Context c) {
        LocationManager m = c.getSystemService(LocationManager.class);
        StringBuilder s = new StringBuilder(LEVEL[granted(c)]).append('|');
        s.append(m != null && m.isLocationEnabled() ? "on" : "off").append('|');
        String gap = "";
        for (String p : sources(m)) {
            s.append(gap).append(p).append(m.isProviderEnabled(p) ? " on" : " off");
            gap = ", ";
        }
        return s.toString();
    }

    /** Every source but "passive", which only listens to the others. */
    private static List<String> sources(LocationManager m) {
        List<String> all = new ArrayList<>();
        if (m != null) for (String p : m.getAllProviders()) if (!LocationManager.PASSIVE_PROVIDER.equals(p)) all.add(p);
        return all;
    }

    void start() {
        begun = SystemClock.elapsedRealtime();
        if (manager == null || !manager.isLocationEnabled()) {
            end("unavailable", "location is off in the settings");
            return;
        }
        Location l = remembered();
        if (l != null && age(l) <= maxAge) {
            best = kept = l;
            if (level != PRECISE || l.getAccuracy() <= GOOD_METRES) {
                fixed(l, ", remembered");
                return;
            }
        }
        boolean any = false;
        for (String p : sources(manager)) {
            if (!manager.isProviderEnabled(p)) {
                asked.put(p, "off");
                continue;
            }
            try {
                manager.requestLocationUpdates(p, 1000, 0, this, ui.getLooper());
                asked.put(p, "asked");
                any = true;
            } catch (SecurityException e) {
                asked.put(p, "needs the precise permission");       // GPS before Android 12
            } catch (IllegalArgumentException e) {
                asked.put(p, "missing");
            }
        }
        if (!any && best != null) {
            late();
            return;
        }
        if (!any) {
            end("unavailable", "no source of locations is on\n" + sourcesNow());
            return;
        }
        if (level == PRECISE) watchSky();
        ui.postDelayed(late, seconds * 1000L);
        if (trace) tick();
    }

    /** Leave nothing running. The request's owner has its answer already. */
    void stop() {
        if (ended) return;
        ended = true;
        manager.removeUpdates(this);
        if (sky != null) manager.unregisterGnssStatusCallback(sky);
        ui.removeCallbacks(late);
        ui.removeCallbacks(tick);
    }

    private void end(String status, String detail) {
        if (ended) return;
        stop();
        Log.i("glon", "location: " + (status.equals("ok") ? "found" : detail.replace('\n', ' ')));
        report.end(status, detail);
    }

    // ---- from Android ---------------------------------------------------------

    @Override public void onLocationChanged(Location l) {
        if (ended || age(l) > Math.max(maxAge, 30)) return;
        asked.put(String.valueOf(l.getProvider()), "answered");
        if (best == null || l.getAccuracy() <= best.getAccuracy()) best = l;
        // a rough one is not the end of a precise request: a better one may follow
        if (level != PRECISE || best.getAccuracy() <= GOOD_METRES) fixed(best, "");
    }

    @Override public void onProviderDisabled(String p) {
        if (ended || !asked.containsKey(p)) return;
        asked.put(p, "switched off meanwhile");
        if (best == null && !asked.containsValue("asked") && !asked.containsValue("answered"))
            end("unavailable", "location was switched off meanwhile");
    }

    @Override public void onProviderEnabled(String p) {
        if (!ended && asked.containsKey(p)) asked.put(p, "asked");
    }

    // Android 10 and older call it; 11 is the oldest here, but the interface of some still names it
    @Override public void onStatusChanged(String p, int status, Bundle extras) {
    }

    private void watchSky() {
        sky = new GnssStatus.Callback() {
            @Override public void onSatelliteStatusChanged(GnssStatus s) {
                seen = s.getSatelliteCount();
                used = 0;
                for (int i = 0; i < seen; i++) if (s.usedInFix(i)) used++;
            }
        };
        try {
            manager.registerGnssStatusCallback(sky, ui);
        } catch (RuntimeException e) {
            sky = null;                                 // no GPS here: only a detail is missing
        }
    }

    // ---- what to say ------------------------------------------------------------

    /** "seconds|sources|metres|satellites seen|used|latitude|longitude|age|source": the best so far, or empty */
    private void tick() {
        if (ended) return;
        ui.postDelayed(tick, 1000);
        report.waiting(waited() / 1000 + "|" + sourcesNow() + "|" + (best == null ? "" : Math.round(best.getAccuracy())) + "|"
                + satellites() + "|" + (best == null ? "|||" : String.format(Locale.ROOT, "%.6f|%.6f|%d|%s", best.getLatitude(),
                best.getLongitude(), age(best), best.getProvider() + (best == kept ? ", remembered" : ""))));
    }

    private void late() {
        if (best != null) {
            fixed(best, best == kept ? ", remembered" : "");
            return;
        }
        StringBuilder s = new StringBuilder("no location in ").append(seconds).append(" s\n").append(sourcesNow());
        if (sky != null) s.append("\nsatellites: ").append(seen).append(" seen, ").append(used).append(" used");
        Location l = remembered();
        if (l == null) s.append("\nno remembered location");
        else {
            s.append("\nthe last one is ").append(age(l)).append(" s old");
            if (level == APPROXIMATE && age(l) < APPROXIMATE_EVERY) s.append("; Android renews\nan approximate one every 10 minutes");
        }
        end("timeout", s.toString());
    }

    /** "seen|used", empty if nobody counted */
    private String satellites() { return sky == null ? "|" : seen + "|" + used; }

    /** "latitude|longitude|metres|age in seconds|source|level|milliseconds it took|satellites seen|used|what became of GPS" */
    private void fixed(Location l, String how) {
        // for the log: everything but the place
        Log.i("glon", "location: from " + l.getProvider() + how + ", " + LEVEL[level] + ", " + Math.round(l.getAccuracy()) + " m, " + age(l) + " s old");
        end("ok", String.format(Locale.ROOT, "%.6f|%.6f|%d|%d|%s%s|%s|%d|%s|%s", l.getLatitude(), l.getLongitude(),
                Math.round(l.getAccuracy()), age(l), l.getProvider(), how, LEVEL[level], waited(), satellites(), asked.getOrDefault("gps", "")));
    }

    /** The newest that Android still has from any source; nothing is switched on for it. */
    private Location remembered() {
        Location newest = null;
        for (String p : manager.getAllProviders()) {
            try {
                Location l = manager.getLastKnownLocation(p);
                if (l != null && (newest == null || l.getElapsedRealtimeNanos() > newest.getElapsedRealtimeNanos())) newest = l;
            } catch (SecurityException e) {
                // this source needs more than was allowed
            }
        }
        return newest;
    }

    private String sourcesNow() {
        StringBuilder s = new StringBuilder();
        for (Map.Entry<String, String> e : asked.entrySet()) s.append(s.length() == 0 ? "" : ", ").append(e.getKey()).append(' ').append(e.getValue());
        return s.toString();
    }

    private long waited() {
        return SystemClock.elapsedRealtime() - begun;
    }

    private static long age(Location l) {
        return Math.max(0, (SystemClock.elapsedRealtimeNanos() - l.getElapsedRealtimeNanos()) / 1_000_000_000L);
    }
}

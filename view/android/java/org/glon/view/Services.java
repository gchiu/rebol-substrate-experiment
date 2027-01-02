package org.glon.view;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.ImageDecoder;
import android.net.ConnectivityManager;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.ext.SdkExtensions;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Log;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.util.HashMap;
import java.util.Map;
import java.util.TimeZone;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Android's side of the services bridge (GL-ANDROID-1.md): a fixed list of
 * services, each a few calls to the system. The host has already checked that
 * the application was given the service. Nothing here is reached by name
 * except through begin()'s switch.
 *
 * Everything but copying a photo and fetching a text runs on the screen's thread. A request ends
 * once, in done(); the native host drops anything after that too.
 */
final class Services {
    interface Answers {
        void answer(int q, String status, String detail);
    }

    private static final int PHOTO = 1, PERMISSION = 2, NOTIFY = 3;     // kinds of activity result
    private static final int PHOTO_SIDE = 1600;             // the longest side of the copy
    private static final String RECEIVED = "view/data/received";

    private final Context context;
    private final Answers answers;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private static final Runnable NOTHING = () -> { };
    private final Map<Integer, Runnable> open = new HashMap<>();     // request -> what stopping it takes
    private final Map<Integer, String> names = new HashMap<>();       // for the log
    private Activity activity;                              // while it is on the screen
    private int photoQ, permissionQ;     // 0: none; one of each at a time
    private int setupQ;                                     // the open question for an address, or 0
    private Activity setupOn;                               // the activity it is shown on
    private int notifyQ;                                    // waits for the person's answer about notifications
    private String notifyName;
    private int openedQ;                                    // hears which alert the application was opened from
    private String openedBy;                                // not yet told
    private Runnable permitted;                             // what the permission is wanted for

    Services(Context c, Answers a) {
        context = c;
        answers = a;
    }

    // ---- from the glon thread -----------------------------------------------

    void ask(int q, String name, String op, String arg) {
        ui.post(() -> {
            open.put(q, NOTHING);
            names.put(q, name + " " + op);
            try {
                begin(q, name + " " + op, arg);
            } catch (RuntimeException e) {
                // a system service that fails is an answer, not a crash
                done(q, "error", e.getClass().getSimpleName());
            }
        });
    }

    void stop(int q) {
        ui.post(() -> {
            Runnable r = open.remove(q);
            if (r == null) return;
            Log.i("glon", "service " + q + " " + names.remove(q) + ": stopped");
            r.run();
        });
    }

    // ---- from the activity ---------------------------------------------------

    void attach(Activity a) {
        activity = a;
        // another activity: the question for an address went with the old one
        if (setupQ != 0 && setupOn != a) endSetup("cancelled", "the question was interrupted");
    }

    void detach(Activity a) {
        if (activity == a) activity = null;
    }

    /**
     * A new activity, not one that Android brings back: whatever the last one
     * had open (a picker, a question) went with it, and its answer never comes.
     */
    void orphaned() {
        int p = photoQ, l = permissionQ, n = notifyQ;
        photoQ = permissionQ = notifyQ = 0;
        if (n != 0) done(n, "cancelled", "the application was closed meanwhile");
        if (setupQ != 0) endSetup("cancelled", "the application was closed meanwhile");
        if (p != 0) done(p, "cancelled", "the application was closed meanwhile");
        if (l != 0) done(l, "cancelled", "the application was closed meanwhile");
    }

    void onResult(int code, int result, Intent data) {
        if (code != PHOTO || photoQ == 0) return;           // of an earlier process: nobody waits
        int q = photoQ;
        photoQ = 0;
        Uri from = result == Activity.RESULT_OK && data != null ? data.getData() : null;
        if (!open.containsKey(q)) return;
        if (from == null) done(q, "cancelled", "nothing was chosen");
        else new Thread(() -> receive(q, from), "photo").start();
    }

    void onPermission(int code, String[] names, int[] results) {
        if (code == NOTIFY && notifyQ != 0) {
            int q = notifyQ;
            notifyQ = 0;
            if (!open.containsKey(q)) return;
            if (results.length == 0) done(q, "cancelled", "the question was interrupted");
            else pushStart(q, notifyName);
            return;
        }
        if (code != PERMISSION || permissionQ == 0) return;
        int q = permissionQ;
        permissionQ = 0;
        if (!open.containsKey(q)) return;
        // empty: the question was interrupted, which is not a no
        if (results.length == 0) done(q, "cancelled", "the question was interrupted");
        else if (Locator.granted(context) != Locator.NONE) permitted.run();
        else done(q, "denied", "the location permission was not given\nAndroid stops asking after two refusals:\nthen only its settings can change it");
    }

    // ---- the services (screen thread) ------------------------------------------

    private void begin(int q, String what, String arg) {
        switch (what) {
            case "clipboard read": clipboardRead(q); break;
            case "clipboard write": clipboardWrite(q, arg); break;
            case "photo pick": photoPick(q); break;
            case "share text": share(q, new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, arg)); break;
            case "share image": shareImage(q, arg); break;
            case "location get": location(q, arg, false, false); break;
            case "location trace": location(q, arg, false, true); break;
            case "location-precise get": location(q, arg, true, false); break;
            case "location-precise trace": location(q, arg, true, true); break;
            case "location status":
            case "location-precise status": done(q, "ok", Locator.status(context)); break;
            case "clock now": clock(q); break;
            case "https get": httpsGet(q, arg); break;
            case "https setup": setup(q, arg, arg, Fetch::addressProblem); break;
            case "push setup": setup(q, arg, PushService.entry(arg), NtfyStream::addressProblem); break;
            case "push on": pushOn(q, arg); break;
            case "push off": if (entry(q, arg)) { PushService.want(context, arg, false); done(q, "ok", ""); } break;
            case "push status": if (entry(q, arg)) done(q, "ok", PushService.status(context, arg)); break;
            case "push battery": pushBattery(q); break;
            case "push opened": pushOpened(q); break;
            case "push log": pushLog(q, arg); break;
            default: done(q, "unavailable", "this version for Android does not offer " + what);
        }
    }

    private void done(int q, String status, String detail) {
        if (open.remove(q) == null) return;
        Log.i("glon", "service " + q + " " + names.remove(q) + ": " + status);          // never what was copied, chosen or located
        answers.answer(q, status, detail == null ? "" : detail);
    }

    /** Pickers and questions need the application on the screen. */
    private boolean offScreen(int q) {
        if (activity != null) return false;
        done(q, "unavailable", "the application is not on the screen");
        return true;
    }

    /** seconds since 1970 | minutes east of UTC, now, summer time included */
    private void clock(int q) {
        long now = System.currentTimeMillis();
        done(q, "ok", now / 1000 + "|" + TimeZone.getDefault().getOffset(now) / 60000);
    }

    private static final Pattern ENTRY = Pattern.compile("[a-z0-9-]{1,24}");
    private static final int HTTPS_MILLIS = 10000;          // for the whole request

    /** The text at the address that the person gave for an entry. */
    private void httpsGet(int q, String name) {
        if (!ENTRY.matcher(name).matches()) {
            done(q, "error", "not the name of an entry");
            return;
        }
        String address = Addresses.address(context, name);
        if (address.isEmpty()) {
            done(q, "denied", "no address was given for this entry");
            return;
        }
        if (context.getSystemService(ConnectivityManager.class).getActiveNetwork() == null) {
            done(q, "unavailable", "this device has no connection");
            return;
        }
        Fetch f = new Fetch(address, Addresses.key(context, name), HTTPS_MILLIS);
        Runnable late = () -> {
            done(q, "timeout", "no whole answer in time");
            aside(f::stop);
        };
        // closing a connection may itself wait for the network: never on the screen's thread
        open.put(q, () -> {
            ui.removeCallbacks(late);
            aside(f::stop);
        });
        ui.postDelayed(late, HTTPS_MILLIS);
        new Thread(() -> {
            Fetch.Answer a = f.run();
            ui.post(() -> {
                ui.removeCallbacks(late);
                done(q, a.status, a.detail);
            });
        }, "https").start();
    }

    private static void aside(Runnable r) {
        new Thread(r, "https-stop").start();
    }

    /** The person gives, changes or removes an entry's address and key. */
    private void setup(int q, String name, String kept, Addresses.Check check) {
        if (!entry(q, name) || offScreen(q)) return;
        if (setupQ != 0) {
            done(q, "busy", "an address is being asked for");
            return;
        }
        setupQ = q;
        setupOn = activity;
        String before = Addresses.address(context, kept) + " " + Addresses.key(context, kept);
        AlertDialog d = Addresses.ask(activity, kept, name, check, saved -> {
            if (saved && !kept.equals(name) && !before.equals(Addresses.address(context, kept) + " " + Addresses.key(context, kept))) PushService.addressChanged(context, name);
            if (setupQ == q) endSetup(saved ? "ok" : "cancelled", saved ? "" : "nothing was changed");
        });
        open.put(q, () -> {
            setupQ = 0;
            setupOn = null;
            d.dismiss();
        });
    }

    private boolean entry(int q, String name) {
        if (ENTRY.matcher(name).matches()) return true;
        done(q, "error", "not the name of an entry");
        return false;
    }

    // ---- push (GL-ANDROID-PUSH): PushService does the work -----------------------

    private void pushOn(int q, String name) {
        if (!entry(q, name)) return;
        if (Addresses.address(context, PushService.entry(name)).isEmpty()) {
            done(q, "denied", "no address was given for this entry");
            return;
        }
        if (offScreen(q)) return;
        if (Build.VERSION.SDK_INT < 33 || context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) {
            pushStart(q, name);
            return;
        }
        if (notifyQ != 0) {
            done(q, "busy", "the permission is being asked for");
            return;
        }
        notifyQ = q;
        notifyName = name;
        activity.requestPermissions(new String[] { Manifest.permission.POST_NOTIFICATIONS }, NOTIFY);
    }

    private void pushStart(int q, String name) {
        if (!PushService.allowed(context)) {
            done(q, "denied", "notifications are not allowed\nAndroid's settings for this application can change it");
            return;
        }
        PushService.want(context, name, true);
        done(q, "ok", "");
    }

    /** Android's own list, where the person can lift the battery restrictions. Asks for nothing itself. */
    private void pushBattery(int q) {
        if (offScreen(q)) return;
        try {
            activity.startActivity(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
            done(q, "ok", "");
        } catch (ActivityNotFoundException e) {
            done(q, "unavailable", "this device has no such settings");
        }
    }

    private void pushOpened(int q) {
        if (openedQ != 0) {
            done(q, "busy", "somebody listens already");
            return;
        }
        openedQ = q;
        open.put(q, () -> openedQ = 0);
        tellOpened();
    }

    /** From the activity: an alert was touched. */
    void openedBy(String name) {
        if (name == null || !ENTRY.matcher(name).matches()) return;         // any application can start this one
        openedBy = name;
        tellOpened();
    }

    private void tellOpened() {
        if (openedQ == 0 || openedBy == null) return;
        answers.answer(openedQ, "more", openedBy);
        openedBy = null;
    }

    private void pushLog(int q, String arg) {
        Matcher m = Pattern.compile("([a-z0-9-]{1,24}) (\\d{1,3})").matcher(arg);
        if (m.matches()) done(q, "ok", PushLog.page(context, m.group(1), Integer.parseInt(m.group(2))));
        else done(q, "error", "not the name of an entry and a page");
    }

    private void endSetup(String status, String detail) {
        int q = setupQ;
        setupQ = 0;
        setupOn = null;
        done(q, status, detail);
    }

    private void clipboardRead(int q) {
        // Android gives the clipboard only to the window the person is using
        if (activity == null || !activity.hasWindowFocus()) {
            done(q, "unavailable", "only the application in use may read the clipboard");
            return;
        }
        ClipboardManager m = context.getSystemService(ClipboardManager.class);
        ClipDescription d = m.getPrimaryClipDescription();
        if (d == null || !(d.hasMimeType(ClipDescription.MIMETYPE_TEXT_PLAIN) || d.hasMimeType(ClipDescription.MIMETYPE_TEXT_HTML))) {
            done(q, "unavailable", "the clipboard holds no text");
            return;
        }
        ClipData c = m.getPrimaryClip();
        CharSequence s = c == null || c.getItemCount() == 0 ? null : c.getItemAt(0).getText();
        if (s == null) done(q, "unavailable", "the clipboard holds no text");
        else done(q, "ok", s.toString());
    }

    private void clipboardWrite(int q, String text) {
        context.getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("Glon", text));
        done(q, "ok", "");
    }

    /** The system's photo picker: the application sees only what is chosen, and needs no permission. */
    private void photoPick(int q) {
        if (offScreen(q)) return;
        if (photoQ != 0) {
            done(q, "busy", "a photo is being chosen");
            return;
        }
        boolean picker = Build.VERSION.SDK_INT >= 33 || SdkExtensions.getExtensionVersion(Build.VERSION_CODES.R) >= 2;
        Intent i = picker ? new Intent(MediaStore.ACTION_PICK_IMAGES)
                : new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE);
        try {
            activity.startActivityForResult(i.setType("image/*"), PHOTO);
        } catch (ActivityNotFoundException e) {
            done(q, "unavailable", "this device has no photo picker");
            return;
        }
        photoQ = q;
        // stopped: the picker stays until the person closes it; its result finds nobody
    }

    /**
     * Copy the photo, turned upright and no larger than a screen needs, into the
     * application's folder. Its place, time and camera are not copied. (own thread)
     */
    private void receive(int q, Uri from) {
        String status = "ok", detail;
        File made = null;
        try {
            Bitmap b = ImageDecoder.decodeBitmap(ImageDecoder.createSource(context.getContentResolver(), from), (d, info, s) -> {
                d.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                int w = info.getSize().getWidth(), h = info.getSize().getHeight(), side = Math.max(w, h);
                if (side > PHOTO_SIDE)
                    d.setTargetSize(Math.max(1, (int) ((long) w * PHOTO_SIDE / side)), Math.max(1, (int) ((long) h * PHOTO_SIDE / side)));
            });
            File dir = new File(root(), RECEIVED);
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("no folder");
            boolean alpha = b.hasAlpha();
            String name = "photo-" + System.currentTimeMillis() + (alpha ? ".png" : ".jpg");
            File out = new File(dir, name);
            try (OutputStream o = new FileOutputStream(out)) {
                if (!b.compress(alpha ? Bitmap.CompressFormat.PNG : Bitmap.CompressFormat.JPEG, 90, o)) throw new IOException("not written");
            }
            made = out;
            detail = RECEIVED + "/" + name + "|" + b.getWidth() + "|" + b.getHeight();
            b.recycle();
        } catch (IOException | RuntimeException | OutOfMemoryError e) {
            status = "error";
            detail = "the photo could not be read (" + e.getClass().getSimpleName() + ")";
        }
        String s = status, t = detail;
        File kept = made;
        ui.post(() -> {
            // stopped while it was copied: the application keeps the photo it had
            if (kept != null && !open.containsKey(q)) kept.delete();
            else if (kept != null) for (File f : kept.getParentFile().listFiles()) if (!f.equals(kept)) f.delete();
            done(q, s, t);
        });
    }

    private File root() {
        return new File(context.getFilesDir(), "glon");
    }

    /** Android does not say whether anything was sent: ok means that its list was shown. */
    private void share(int q, Intent what) {
        if (offScreen(q)) return;
        try {
            activity.startActivity(Intent.createChooser(what, null));
            done(q, "ok", "");
        } catch (ActivityNotFoundException e) {
            done(q, "unavailable", "nothing on this device can share");
        }
    }

    /** Only a picture below the application's view folder; others can read it only through this one grant. */
    private void shareImage(int q, String path) {
        Uri u = SharedImage.uri(context, root(), path);
        if (u == null) {
            done(q, "error", "not a picture of this application");
            return;
        }
        Intent i = new Intent(Intent.ACTION_SEND).setType(SharedImage.type(path)).putExtra(Intent.EXTRA_STREAM, u)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newRawUri(null, u));
        share(q, i);
    }

    /**
     * arg: "seconds" "greatest age in seconds". Precise is a service of its own:
     * the application must have been given it. If the person allows only the
     * approximate location, that is the answer, and it says so.
     */
    private void location(int q, String arg, boolean precise, boolean trace) {
        Matcher m = Pattern.compile("(\\d{1,3}) (\\d{1,5})").matcher(arg);
        int seconds = m.matches() ? Integer.parseInt(m.group(1)) : 0;
        if (seconds < 1 || seconds > 120) {
            done(q, "error", "the time must be 1 to 120 seconds");
            return;
        }
        Runnable locate = () -> locate(q, seconds, Integer.parseInt(m.group(2)), precise, trace);
        if (Locator.granted(context) >= (precise ? Locator.PRECISE : Locator.APPROXIMATE)) {
            locate.run();
            return;
        }
        if (offScreen(q)) return;
        if (permissionQ != 0) {
            done(q, "busy", "the permission is being asked for");
            return;
        }
        permissionQ = q;
        permitted = locate;
        String coarse = Manifest.permission.ACCESS_COARSE_LOCATION;     // Android wants both asked together
        activity.requestPermissions(precise ? new String[] { Manifest.permission.ACCESS_FINE_LOCATION, coarse } : new String[] { coarse }, PERMISSION);
    }

    private void locate(int q, int seconds, int maxAge, boolean precise, boolean trace) {
        Locator l = new Locator(context, ui, seconds, maxAge, precise, trace, new Locator.Report() {
            @Override public void waiting(String detail) {
                if (open.containsKey(q)) answers.answer(q, "more", detail);
            }

            @Override public void end(String status, String detail) {
                done(q, status, detail);
            }
        });
        open.put(q, l::stop);
        l.start();
    }
}

package org.glon.view;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.LongSupplier;
import java.util.function.Supplier;

/**
 * GL-ANDROID-PUSH: keeps one transport connected, and shows each message once.
 *
 * After a break it asks for everything after the last message it has shown, so
 * what was missed comes as long as the service keeps it. A message is first
 * shown and then noted: if the process dies between the two it is shown again,
 * under the same id, which replaces the notification instead of adding one.
 *
 * Nothing here belongs to Android: push_test.py runs it on a desktop.
 */
final class Push implements Runnable {
    /** Where it notes what it has shown; survives the process. */
    interface Memory {
        String get(String name);                    // "" if there is nothing
        void put(String name, String value, String name2, String value2);      // both or neither, and on disk when it returns
    }

    /** What becomes of it. Called on the thread of run(). */
    interface Out {
        void show(PushTransport.Message m);
        /** opened: connected. lost: and why. repeat: a message that was shown before, or is from before this began. cut: too many were missed. gap: seconds without a connection, more than the service keeps. */
        void note(String what, String detail);
    }

    static final int KEPT = 1000;                   // ids and marks remembered: for an id it no longer has, a server sends all it kept
    static final long GAP = 12 * 3600 * 1000L;      // an ntfy server keeps messages for 12 hours unless told otherwise
    static final long EARLY = 3600;                 // seconds that the two clocks may differ
    static final long GOOD = 60_000;                // a connection that lasted this long was a good one

    private final Supplier<PushTransport> make;
    private final Memory memory;
    private final Out out;
    private final LongSupplier clock, wall;         // milliseconds: one that is never set, and the time of day
    private final long first, longest;
    private final double[] jitter = { 0.8, 1.0, 1.2, 0.9, 1.1 };
    private int turn;
    private PushTransport current;                  // under this
    private boolean stopped, hurry, connected;      // under this
    private long alive, opened;                     // under this

    Push(Supplier<PushTransport> make, Memory memory, Out out, LongSupplier clock, LongSupplier wall, long first, long longest) {
        this.make = make;
        this.memory = memory;
        this.out = out;
        this.clock = clock;
        this.wall = wall;
        this.first = first;
        this.longest = longest;
    }

    /** The transport for what the person entered. */
    static PushTransport transport(String address, String key) {
        return new NtfyStream(address, key, 20_000, 120_000);
    }

    @Override public void run() {
        long wait = first;
        while (true) {
            PushTransport t = make.get();
            synchronized (this) {
                if (stopped) return;
                current = t;
                hurry = false;
                opened = 0;
            }
            if (memory.get("since").isEmpty()) {
                String now = Long.toString(wall.getAsLong() / 1000);
                keep("start", now, null, null);
                keep("since", now, "seen", "");
            }
            String why = t.listen(memory.get("since"), new PushTransport.Sink() {
                @Override public void open() {
                    Push.this.open();
                }

                @Override public void cut() {
                    out.note("cut", "");
                }

                @Override public void alive() {
                    synchronized (Push.this) {
                        alive = clock.getAsLong();
                    }
                }

                @Override public void message(PushTransport.Message m) {
                    Push.this.message(m);
                }
            });
            synchronized (this) {
                current = null;
                if (connected) keep("last", Long.toString(wall.getAsLong() - Math.max(0, clock.getAsLong() - alive)), null, null);
                boolean good = connected && clock.getAsLong() - opened >= GOOD;
                connected = false;
                if (stopped) return;
                if (good) wait = first;
            }
            out.note("lost", why);
            if (pause((long) (wait * jitter[turn++ % jitter.length]))) wait = first;
            else wait = Math.min(wait * 2, longest);
        }
    }

    private void open() {
        long now = wall.getAsLong(), last = 0;
        synchronized (this) {
            connected = true;
            opened = alive = clock.getAsLong();
        }
        String s = memory.get("last");
        if (!s.isEmpty()) last = Long.parseLong(s);
        keep("last", Long.toString(now), null, null);
        out.note("opened", "");
        if (last > 0 && now - last > GAP) out.note("gap", Long.toString((now - last) / 1000));
    }

    private void message(PushTransport.Message m) {
        synchronized (this) {
            if (stopped) return;
        }
        List<String> seen = new ArrayList<>(Arrays.asList(memory.get("seen").split(" ")));
        boolean known = seen.contains(m.id) || !m.mark.isEmpty() && seen.contains(m.mark) || m.time < begun() - EARLY;
        if (known) out.note("repeat", "");
        else out.show(m);
        for (String s : new String[] { m.id, m.mark }) if (!s.isEmpty() && !seen.contains(s)) seen.add(s);
        keep("since", m.id, "seen", String.join(" ", seen.subList(Math.max(0, seen.size() - KEPT), seen.size())).trim());
    }

    private long begun() {
        String s = memory.get("start");
        return s.isEmpty() ? 0 : Long.parseLong(s);
    }

    /** Nothing is noted after the end: the memory may belong to another address by then. */
    private synchronized void keep(String n, String v, String n2, String v2) {
        if (!stopped) memory.put(n, v, n2, v2);
    }

    /** True if somebody called for haste meanwhile. */
    private synchronized boolean pause(long millis) {
        long end = clock.getAsLong() + millis;
        try {
            for (long left; !stopped && !hurry && (left = end - clock.getAsLong()) > 0; ) wait(left);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            stopped = true;
        }
        return hurry;
    }

    /** There is a network, or another one: what was connected is dead or soon will be. */
    void networkChanged() {
        PushTransport t;
        synchronized (this) {
            hurry = true;
            notifyAll();
            t = current;
        }
        if (t != null) t.stop();
    }

    /** From time to time, as the system allows: a connection silent for too long is given up; a long wait is cut short. */
    void look(long silent) {
        boolean dead;
        synchronized (this) {
            dead = current == null || connected && clock.getAsLong() - alive > silent;
            if (connected) keep("last", Long.toString(wall.getAsLong() - Math.max(0, clock.getAsLong() - alive)), null, null);
        }
        if (dead) networkChanged();
    }

    /** Milliseconds since the last sign of life, or -1 if it is not connected. */
    synchronized long quiet() {
        return connected ? clock.getAsLong() - alive : -1;
    }

    /** At once, without touching the network. */
    synchronized void end() {
        stopped = true;
        notifyAll();
    }

    void stop() {
        PushTransport t;
        end();
        synchronized (this) {
            t = current;
        }
        if (t != null) t.stop();
    }

    /** A page of a log, whole lines; page 0 is the newest, "" means there is no more. */
    static String page(String s, int page, int size) {
        for (int end = s.length(); ; page--) {
            int from = Math.max(0, end - size);
            if (from > 0) from = s.indexOf('\n', from - 1) + 1;
            if (page == 0 || end == 0) return s.substring(from, end);
            end = from;
        }
    }
}

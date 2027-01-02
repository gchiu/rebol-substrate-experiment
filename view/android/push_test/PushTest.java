package org.glon.view;

import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;

import java.io.FileInputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executors;
import java.util.function.BooleanSupplier;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

/** GL-ANDROID-PUSH: Push.java and NtfyStream.java against a stand-in for an ntfy server. */
public final class PushTest {
    private static int n, bad;

    private static void check(String what, boolean ok, String more) {
        n++;
        if (ok) return;
        bad++;
        System.out.println("FAIL " + what + "  [" + more + "]");
    }

    private static boolean until(BooleanSupplier b) throws InterruptedException {
        for (int i = 0; i < 400; i++, Thread.sleep(10)) if (b.getAsBoolean()) return true;
        return false;
    }

    /** As ntfy: keeps messages; since=ID gives those after it, or all if it does not know ID; since=TIME those from then on. */
    static final class Server {
        final List<String[]> kept = new CopyOnWriteArrayList<>();       // id, time, line
        final List<String> asked = new CopyOnWriteArrayList<>();
        final List<Long> when = new CopyOnWriteArrayList<>();
        final HttpsServer s;
        volatile int code = 200, drop;                                  // drop: all connections up to this number end
        volatile boolean mute;                                          // connected, but nothing comes, not even a sign of life
        volatile int breakAfter = -1;                                   // ends the connection after so many messages, once
        volatile String junk = "";
        volatile boolean cut;

        Server(String store) throws Exception {
            KeyStore k = KeyStore.getInstance("PKCS12");
            k.load(new FileInputStream(store), "testing".toCharArray());
            KeyManagerFactory f = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
            f.init(k, "testing".toCharArray());
            SSLContext c = SSLContext.getInstance("TLS");
            c.init(f.getKeyManagers(), null, null);
            s = HttpsServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
            s.setHttpsConfigurator(new HttpsConfigurator(c));
            s.setExecutor(Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; }));
            s.createContext("/", x -> {
                when.add(System.nanoTime() / 1000000);
                asked.add(x.getRequestMethod() + " " + x.getRequestURI() + " " + x.getRequestHeaders().getFirst("Authorization"));
                int me = asked.size();
                try {
                    if (code != 200) {
                        if (code == 302) x.getResponseHeaders().add("Location", "/stolen/json");
                        x.sendResponseHeaders(code, -1);
                        return;
                    }
                    String since = x.getRequestURI().getQuery().replace("since=", "");
                    int at = 0;
                    if (since.matches("\\d+")) while (at < kept.size() && Long.parseLong(kept.get(at)[1]) < Long.parseLong(since)) at++;
                    else for (int i = 0; i < kept.size(); i++) if (kept.get(i)[0].equals(since)) at = i + 1;
                    if (cut) x.getResponseHeaders().add("X-Messages-Truncated", "1");
                    x.sendResponseHeaders(200, 0);
                    try (OutputStream o = x.getResponseBody()) {
                        o.write(("{\"id\":\"o\",\"time\":1,\"event\":\"open\",\"topic\":\"t\"}\n" + junk).getBytes(StandardCharsets.UTF_8));
                        o.flush();
                        for (int i = 0, sent = 0; me > drop; i++, Thread.sleep(10)) {
                            if (mute) continue;
                            while (at < kept.size()) {
                                o.write((kept.get(at++)[2] + "\n").getBytes(StandardCharsets.UTF_8));
                                if (++sent == breakAfter) { breakAfter = -1; o.flush(); return; }
                            }
                            if (i % 10 == 0) o.write("{\"event\":\"keepalive\"}\n".getBytes());
                            o.flush();
                        }
                    }
                } catch (InterruptedException | java.io.IOException e) { /* the client left */ } finally { x.close(); }
            });
            s.start();
        }

        String address() {
            return "https://localhost:" + s.getAddress().getPort() + "/topic";
        }

        void post(String id, String mark, String text) {
            kept.add(new String[] { id, id.equals("before") ? "1000" : "5000", "{\"id\":\"" + id + "\",\"time\":" + (id.equals("before") ? 1000 : 5000) + ",\"event\":\"message\",\"priority\":5,\"tags\":[\"x\",\"" + mark + "\"],\"title\":\"T " + id + "\",\"message\":\"" + text + "\"}" });
        }

        void dropAll() {
            drop = asked.size();
        }
    }

    static final class Waiting implements PushTransport {
        private boolean stopped;

        @Override public synchronized String listen(String since, Sink sink) {
            sink.open();
            try {
                while (!stopped) wait();
            } catch (InterruptedException e) { /* ends */ }
            return "stopped";
        }

        @Override public synchronized void stop() {
            stopped = true;
            notifyAll();
        }
    }

    /** A phone: what it has on disk, what it showed. */
    static final class Phone implements Push.Memory, Push.Out {
        final Map<String, String> disk = Collections.synchronizedMap(new HashMap<>());
        final List<String> shown = new CopyOnWriteArrayList<>(), notes = new CopyOnWriteArrayList<>();
        volatile long wall = 4_000_000, skip;
        volatile boolean dies, diesShowing;
        Push p;
        Thread t;

        @Override public String get(String k) { return disk.getOrDefault(k, ""); }
        @Override public void put(String k, String v, String k2, String v2) {
            if (dies) return;
            disk.put(k, v);
            if (k2 != null) disk.put(k2, v2);
        }
        @Override public void show(PushTransport.Message m) { dies |= diesShowing; shown.add(m.id + "=" + m.text); }
        @Override public void note(String what, String detail) { notes.add(what + " " + detail); }

        void start(Server s, String key, int silent, long first, long longest) {
            start(() -> new NtfyStream(s.address(), key, 2000, silent), first, longest);
        }

        void start(java.util.function.Supplier<PushTransport> make, long first, long longest) {
            dies = false;
            p = new Push(make, this, this, () -> System.nanoTime() / 1000000 + skip, () -> wall, first, longest);
            t = new Thread(p);
            t.setDaemon(true);
            t.start();
        }

        boolean ends() throws InterruptedException {
            p.stop();
            t.join(3000);
            return !t.isAlive();
        }

        long count(String note) { return notes.stream().filter(x -> x.startsWith(note)).count(); }
    }

    public static void main(String[] a) throws Exception {
        long t0 = System.nanoTime();
        Thread limit = new Thread(() -> {
            try { Thread.sleep(40_000); } catch (InterruptedException e) { return; }
            System.out.println("FAIL " + a[4] + " hangs");
            Runtime.getRuntime().halt(1);
        });
        limit.setDaemon(true);
        limit.start();
        Thread.setDefaultUncaughtExceptionHandler((t, e) -> {
            System.out.println("FAIL " + a[4] + " ended with " + e);
            Runtime.getRuntime().halt(1);
        });
        switch (a[4]) {
            case "missed": missed(a); break;
            case "silent": silent(a); break;
            case "waits": waits(a); break;
            default: refused(a);
        }
        System.out.println(a[4] + ": " + (n - bad) + " of " + n + " checks passed in " + (System.nanoTime() - t0) / 1000000 + " ms");
        System.exit(bad == 0 ? 0 : 1);
    }

    private static void missed(String[] a) throws Exception {
        Server s = new Server(a[0]);
        Phone f = new Phone();
        s.post("before", "", "old");
        f.wall = 6_000_000;                                             // that message is from an earlier time
        f.start(s, "Key.1", 1500, 40, 300);
        check("it connects", until(() -> f.count("opened") == 1), f.notes.toString());
        check("first request: from now on, with the key", s.asked.get(0).equals("GET /topic/json?since=6000 Bearer Key.1"), s.asked.toString());
        s.post("a1", "glon-0000000000000001", "one");
        check("a message is shown, and nothing older", until(() -> f.shown.size() == 1) && f.shown.get(0).equals("a1=one"), f.shown.toString());

        s.dropAll();
        s.post("a2", "", "two");
        s.post("a3", "", "three");
        check("after a break, the missed ones come, in order, once", until(() -> f.shown.size() >= 3) && f.shown.toString().equals("[a1=one, a2=two, a3=three]"), f.shown.toString());
        check("it asked for those after the last one", s.asked.get(1).startsWith("GET /topic/json?since=a1 "), s.asked.toString());

        s.post("a4", "glon-0000000000000001", "one");
        check("the same alert sent twice is shown once", until(() -> f.count("repeat") == 1) && f.shown.size() == 3, f.shown.toString());

        check("stop ends it", f.ends(), "");
        int before = s.asked.size();
        s.post("a5", "", "five");
        f.start(s, "", 1500, 40, 300);
        check("after a restart only the new one comes", until(() -> f.shown.size() == 4) && f.shown.get(3).equals("a5=five"), f.shown.toString());
        check("without a key none is sent", s.asked.get(before).endsWith(" null"), s.asked.toString());

        s.kept.removeIf(k -> k[0].equals("a5"));                        // the server forgot the last one: it sends all it has
        f.ends();
        s.post("a6", "", "six");
        f.start(s, "", 1500, 40, 300);
        check("an id the server forgot: no old one again, no new one lost", until(() -> f.shown.size() >= 5) && f.shown.size() == 5 && f.shown.get(4).equals("a6=six"), f.shown.toString());

        f.ends();
        for (int i = 0; i < 300; i++) s.post("m" + i, String.format("glon-%016x", 1000 + i), "x");
        s.breakAfter = 120;                                             // and the connection breaks in the middle
        f.start(s, "", 1500, 40, 300);
        check("many missed, broken off in the middle: each once", until(() -> f.shown.size() >= 305) && f.shown.size() == 305 && f.shown.stream().distinct().count() == 305, "" + f.shown.size());
        f.ends();
        s.kept.remove(s.kept.size() - 1);
        f.start(s, "", 1500, 40, 300);
        s.post("m999", "", "last");
        check("all of them again: none is shown again", until(() -> f.shown.contains("m999=last")) && f.shown.size() == 306, "" + f.shown.size());
        f.ends();
        check("no cut so far", f.count("cut") == 0, "");
        s.cut = true;
        f.start(s, "", 1500, 40, 300);
        check("more were missed than it gives back: it says so", until(() -> f.count("cut") >= 1), f.notes.toString());
        f.ends();
    }

    private static void silent(String[] a) throws Exception {
        Phone g = new Phone();                                          // the process dies after showing, before noting
        Server s2 = new Server(a[0]);
        g.start(s2, "", 1500, 40, 300);
        until(() -> g.count("opened") == 1);
        g.diesShowing = true;
        s2.post("b1", "", "x");
        until(() -> g.shown.size() == 1);
        g.ends();
        g.diesShowing = false;
        g.start(s2, "", 1500, 40, 300);
        check("died between showing and noting: shown again under the same id", until(() -> g.shown.size() == 2) && g.shown.get(0).equals(g.shown.get(1)), g.shown.toString());

        int c0 = (int) g.count("opened");
        s2.mute = true;
        check("no sign of life: it gives up and connects again", until(() -> g.count("lost no sign of life") >= 1) && until(() -> g.count("opened") > c0), g.notes.toString());
        g.ends();

        Phone q = new Phone();                                          // another transport, which only waits
        List<Waiting> made = new CopyOnWriteArrayList<>();
        q.start(() -> { Waiting t = new Waiting(); made.add(t); return t; }, 40, 300);
        check("another transport works as well", until(() -> q.count("opened") == 1) && q.p.quiet() >= 0, q.notes.toString());
        q.p.look(300_000);
        Thread.sleep(200);
        check("a look leaves a young connection alone", made.size() == 1 && q.count("opened") == 1, q.notes.toString());
        q.skip = 400_000;
        q.p.look(300_000);
        check("a look ends one that was silent too long", until(() -> q.count("opened") == 2) && made.size() == 2, q.notes.toString());
        q.ends();
        check("a stopped one says it is not connected", q.p.quiet() == -1, "" + q.p.quiet());

    }

    private static void waits(String[] a) throws Exception {
        for (int code : new int[] { 401, 403, 404, 429, 500, 302 }) {
            Server e = new Server(a[0]);
            e.code = code;
            Phone h = new Phone();
            h.start(e, "secretkey", 1500, 20, 300);
            check("HTTP " + code + " is said, and tried again", until(() -> h.count("lost HTTP " + code) >= 2), h.notes.toString());
            h.ends();
            check("a redirect is not followed", e.asked.stream().noneMatch(q -> q.contains("stolen")), e.asked.toString());
            e.s.stop(0);
        }

        Server e = new Server(a[0]);                                    // waits grow, to a limit, and a network cuts them short
        e.code = 500;
        Phone h = new Phone();
        h.start(e, "", 1500, 40, 640);
        until(() -> e.when.size() >= 8);
        List<Long> gaps = new ArrayList<>();
        for (int i = 1; i < 8; i++) gaps.add(e.when.get(i) - e.when.get(i - 1));
        check("waits grow to the limit", gaps.get(0) < 250 && gaps.get(3) > 200 && gaps.get(5) > 450 && gaps.get(6) < 1500, gaps.toString());
        h.ends();
        Phone w = new Phone();
        w.start(e, "", 1500, 30_000, 30_000);
        until(() -> w.count("lost") == 1);
        e.code = 200;
        w.p.networkChanged();
        check("a network ends the wait", until(() -> w.count("opened") == 1), w.notes.toString());
        int r = e.asked.size();
        w.p.networkChanged();
        check("another network: a new connection at once", until(() -> e.asked.size() == r + 1 && w.count("opened") == 2), w.notes.toString());
        check("stop during a connection", w.ends(), "");
        w.start(new Server(a[1]), "secretkey", 1500, 30_000, 30_000);
        until(() -> w.count("lost no secure") == 1);
        check("stop during a wait", w.ends(), "");

        Phone v = new Phone();                                          // thirteen hours without a connection
        v.start(e, "", 1500, 40, 300);
        until(() -> v.count("opened") == 1);
        check("no gap at first", v.count("gap") == 0, v.notes.toString());
        v.ends();
        v.wall += 11 * 3600_000L;
        v.start(e, "", 1500, 40, 300);
        until(() -> v.count("opened") == 2);
        check("eleven hours: the server still has them", v.count("gap") == 0, v.notes.toString());
        v.ends();
        v.wall += 13 * 3600_000L;
        v.start(e, "", 1500, 40, 300);
        check("thirteen hours: it says that some may be missing", until(() -> v.count("gap 46800") == 1), v.notes.toString());
        v.ends();

        e.s.stop(0);
    }

    private static void refused(String[] a) throws Exception {
        Server e = new Server(a[0]);
        for (int i : new int[] { 1, 2, 3 }) {                           // unknown authority, other name, expired
            Server x = new Server(a[i]);
            x.post("evil", "", "x");
            Phone y = new Phone();
            y.start(x, "secretkey", 1500, 20, 100);
            check("certificate " + i + ": refused", until(() -> y.count("lost no secure connection") >= 2) && y.shown.isEmpty() && y.count("opened") == 0, y.notes.toString());
            check("certificate " + i + ": it received nothing", x.asked.isEmpty(), x.asked.toString());
            check("no address or key in what is said", y.notes.stream().noneMatch(q -> q.contains("localhost") || q.contains("127.") || q.contains("topic") || q.contains("secretkey")), y.notes.toString());
            y.ends();
            x.s.stop(0);
        }
        e.s.stop(0);
        Phone z = new Phone();
        z.start(e, "secretkey", 1500, 20, 100);
        check("nobody there, without its address", until(() -> z.count("lost no connection (") >= 2) && z.notes.stream().noneMatch(q -> q.contains("localhost")), z.notes.toString());
        z.ends();

        Server j = new Server(a[0]);
        j.junk = "nonsense\n{\"event\":\"message\"}\n{\"event\":\"message\",\"id\":\"../x\",\"message\":\"m\"}\n{\"event\":\"message\",\"id\":5}\n[1]\n{\"event\":\"message\",\"id\":\"q\",\"message\":\"cut\n";
        j.post("ok1", "", "after");
        Phone k = new Phone();
        k.wall = 1000;
        k.start(j, "", 1500, 40, 300);
        check("nonsense is passed over, what follows is not lost", until(() -> k.shown.size() == 1) && k.shown.get(0).equals("ok1=after") && k.count("lost") == 0, k.shown + " " + k.notes);
        k.ends();
        j.junk = "x".repeat(40000);
        k.start(j, "", 1500, 40, 300);
        check("an endless line ends the connection", until(() -> k.count("lost a line is too long") >= 1), k.notes.toString());
        k.ends();

        PushTransport.Message m = NtfyStream.read("{\"id\":\"x\",\"event\":\"message\",\"time\":1700000000,\"priority\":9,\"title\":\"a\\nb\\u202e\",\"message\":\"\\u4e16\\ud83d\\ude00 \\\"q\\\"\\u0007\\nz\",\"tags\":[\"glon-00000000000000ff\"],\"extra\":{\"a\":[1,2.5,true,null]}}");
        check("its parts", m != null && m.time == 1700000000L && m.priority == 5 && m.title.equals("a b") && m.text.equals("世😀 \"q\" \nz") && m.mark.equals("glon-00000000000000ff"), m == null ? "null" : m.title + "|" + m.text);
        m = NtfyStream.read("{\"id\":\"x\",\"event\":\"message\",\"message\":\"" + "y".repeat(3999) + "😀\"}");
        check("a long text is cut between letters", m != null && m.text.length() == 3999 && m.title.isEmpty() && m.priority == 3, m == null ? "null" : "" + m.text.length());
        for (String t : new String[] { "", "{", "{}", "{\"id\":\"x\",\"event\":\"keepalive\"}", "{\"id\":\"x\",\"event\":\"message\"} x", "{\"id\":\"x\",\"event\":\"message\",\"a\":" + "[".repeat(100) + "]".repeat(100) + "}", "[".repeat(5000), "{\"a\":" + "[".repeat(5000), "{\"id\":\"x\",\"event\":\"message\",}", "{\"id\":\"x y\",\"event\":\"message\"}", "{\"a\":\"\\u12\"}", "{\"a\":01x}" })
            check("no message: " + t.substring(0, Math.min(30, t.length())), NtfyStream.read(t) == null, "read");
        for (String t : new String[] { "https://ntfy.sh/a-Topic_1", "https://a.example:8443/t/" }) check("good address " + t, NtfyStream.addressProblem(t) == null, NtfyStream.addressProblem(t));
        for (String t : new String[] { "https://ntfy.sh", "https://ntfy.sh/", "https://ntfy.sh/a/b", "https://ntfy.sh/a,b", "http://ntfy.sh/a", "https://ntfy.sh/a?x=1", "https://ntfy.sh/" + "a".repeat(65) })
            check("refused address " + t, NtfyStream.addressProblem(t) != null, "accepted");
        String log = "1111\n2222\n3333\n4444\n5555\n";
        check("pages of a log", Push.page(log, 0, 11).equals("4444\n5555\n") && Push.page(log, 1, 11).equals("2222\n3333\n") && Push.page(log, 2, 11).equals("1111\n") && Push.page(log, 3, 11).isEmpty() && Push.page("", 0, 11).isEmpty() && Push.page(log, 0, 99).equals(log),
                Push.page(log, 0, 11) + "|" + Push.page(log, 1, 11) + "|" + Push.page(log, 2, 11));
    }
}

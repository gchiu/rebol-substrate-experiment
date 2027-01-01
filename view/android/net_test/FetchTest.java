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
import java.util.List;
import java.util.concurrent.Executors;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

/** Fetch.java against real TLS servers on this computer alone. Run by net_test.py. */
public final class FetchTest {
    private static int bad, n;
    private static final List<String> seen = Collections.synchronizedList(new ArrayList<>());

    private static void check(String what, boolean ok, String said) {
        n++;
        if (!ok) bad++;
        System.out.println((ok ? "ok    " : "FAIL  ") + what + (ok ? "" : ": " + said));
    }

    private static HttpsServer server(String store) throws Exception {
        KeyStore k = KeyStore.getInstance("PKCS12");
        try (FileInputStream in = new FileInputStream(store)) { k.load(in, "testing".toCharArray()); }
        KeyManagerFactory f = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
        f.init(k, "testing".toCharArray());
        SSLContext c = SSLContext.getInstance("TLS");
        c.init(f.getKeyManagers(), null, null);
        HttpsServer s = HttpsServer.create(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 0);
        s.setHttpsConfigurator(new HttpsConfigurator(c));
        s.setExecutor(Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; }));
        s.createContext("/", x -> {
            String p = x.getRequestURI().getPath();
            seen.add(x.getRequestMethod() + " " + p + " " + x.getRequestHeaders().getFirst("Authorization") + " " + x.getRequestHeaders().getFirst("Cookie"));
            x.getResponseHeaders().add("Set-Cookie", "a=b; Path=/");
            byte[] b = "glon-health 1\nend\n".getBytes(StandardCharsets.UTF_8);
            int code = 200;
            try {
                switch (p) {
                    case "/404": code = 404; break;
                    case "/401": code = 401; x.getResponseHeaders().add("WWW-Authenticate", "Basic realm=x"); break;
                    case "/500": code = 500; break;
                    case "/moved": code = 302; x.getResponseHeaders().add("Location", "/stolen"); break;
                    case "/4000": b = "x".repeat(4000).getBytes(); break;
                    case "/4001": b = "x".repeat(4001).getBytes(); break;
                    case "/utf8": b = "世界 Māori\r\n\t".getBytes(StandardCharsets.UTF_8); break;
                    case "/broken": b = new byte[] { 'a', (byte) 0xc3 }; break;
                    case "/nul": b = new byte[] { 'a', 0, 'b' }; break;
                    case "/empty": b = new byte[0]; break;
                    case "/silent": Thread.sleep(8000); break;
                    case "/endless": case "/drip":
                        x.sendResponseHeaders(200, 0);
                        try (OutputStream o = x.getResponseBody()) {
                            for (int i = 0; i < 400; i++) { o.write(p.equals("/drip") ? new byte[] { 'x' } : new byte[10000]); o.flush(); if (p.equals("/drip")) Thread.sleep(100); }
                        }
                        return;
                    case "/short":                                  // says 100 bytes, sends 5
                        x.sendResponseHeaders(200, 100);
                        x.getResponseBody().write("short".getBytes()); x.getResponseBody().flush(); x.close();
                        return;
                    default:
                }
                x.sendResponseHeaders(code, b.length == 0 ? -1 : b.length);
                if (b.length > 0) x.getResponseBody().write(b);
            } catch (InterruptedException | java.io.IOException e) { /* the client left */ } finally { x.close(); }
        });
        s.start();
        return s;
    }

    private static void expect(String what, String address, String key, int ms, String status, String detail) {
        long t = System.nanoTime();
        Fetch.Answer a = new Fetch(address, key, ms).run();
        long took = (System.nanoTime() - t) / 1000000;
        check(what, a.status.equals(status) && (detail == null || a.detail.equals(detail)) && !a.detail.contains("127.0") && !a.detail.contains("localhost")
                && (key.isEmpty() || !a.detail.contains(key)) && took < 2L * ms + 1500, a.status + " | " + a.detail + " after " + took + " ms");
    }

    public static void main(String[] a) throws Exception {
        HttpsServer good = server(a[0]), stranger = server(a[1]), otherName = server(a[2]), expired = server(a[3]);
        String u = "https://localhost:" + good.getAddress().getPort();
        expect("a text", u + "/x", "", 5000, "ok", "glon-health 1\nend\n");
        check("without a key none is sent, and only GET", seen.contains("GET /x null null"), seen.toString());
        expect("with a key", u + "/y", "Abc.123-_~+/=", 5000, "ok", "glon-health 1\nend\n");
        check("the key goes in the header; no cookie comes back", seen.contains("GET /y Bearer Abc.123-_~+/= null"), seen.toString());
        expect("4,000 bytes", u + "/4000", "", 5000, "ok", "x".repeat(4000));
        expect("4,001 bytes", u + "/4001", "", 5000, "error", "the answer is too large");
        expect("an endless answer ends", u + "/endless", "", 5000, "error", "the answer is too large");
        expect("other letters and line ends", u + "/utf8", "", 5000, "ok", "世界 Māori\r\n\t");
        expect("broken UTF-8", u + "/broken", "", 5000, "error", "the answer is not plain text");
        expect("a zero byte", u + "/nul", "", 5000, "error", "the answer is not plain text");
        expect("an empty text", u + "/empty", "", 5000, "ok", "");
        expect("an answer cut short", u + "/short", "", 5000, "error", "the answer was cut short");
        for (int c : new int[] { 404, 401, 500 }) expect("HTTP " + c, u + "/" + c, "secretkey1", 5000, "error", "HTTP " + c);
        expect("a redirect is not followed", u + "/moved", "secretkey2", 5000, "error", "HTTP 302");
        check("and the key did not follow it", seen.stream().noneMatch(s -> s.contains("/stolen")), seen.toString());
        expect("a silent server", u + "/silent", "", 1000, "timeout", null);
        expect("a server that drips", u + "/drip", "", 1500, "timeout", null);
        expect("a certificate from a known authority", "https://localhost:" + server(a[4]).getAddress().getPort() + "/x", "", 5000, "ok", null);
        int before = seen.size();
        expect("an unknown certificate", "https://localhost:" + stranger.getAddress().getPort() + "/c", "secretkey3", 5000, "error", "no secure connection");
        expect("a certificate for another name", "https://localhost:" + otherName.getAddress().getPort() + "/c", "secretkey3", 5000, "error", "no secure connection");
        expect("an expired certificate", "https://localhost:" + expired.getAddress().getPort() + "/c", "secretkey3", 5000, "error", "no secure connection");
        check("none of the three received the request", seen.size() == before, seen.toString());
        good.stop(0);
        expect("nobody there", u + "/x", "secretkey4", 5000, "error", null);
        expect("http: is refused", "http://localhost/x", "", 5000, "error", "the address or key is not usable");
        Fetch[] f = { new Fetch("https://localhost:" + server(a[0]).getAddress().getPort() + "/silent", "", 9000) };
        new Thread(() -> { try { Thread.sleep(700); } catch (InterruptedException e) { } f[0].stop(); }).start();
        long t = System.nanoTime();
        f[0].run();
        check("stop ends a waiting request", System.nanoTime() - t < 4000000000L, (System.nanoTime() - t) / 1000000 + " ms");
        Fetch g = new Fetch(u, "", 5000);
        g.stop();
        check("stopped before it began", g.run().status.equals("cancelled"), "");
        for (String s : new String[] { "https://a.example/x", "https://a.example:8443", "HTTPS://a.example/", "https://[::1]/x" })
            check("good address " + s, Fetch.addressProblem(s) == null, Fetch.addressProblem(s));
        for (String s : new String[] { "", "a.example", "http://a.example", "https://", "https:///x", "https://u:p@a.example/", "https://a.example/?k=1", "https://a.example/#x",
                "https://a.example/ x", "https://a.example/\n", "file:///etc/passwd", "jar:https://a.example!/", "https://a.example:0/", "https://a.example:99999/", "https://ā.example/", "https://a.example/世",
                "https://a.example/" + "x".repeat(500) })
            check("refused address " + (s.length() > 40 ? "(long)" : s.trim()), Fetch.addressProblem(s) != null, "accepted");
        check("keys", Fetch.keyProblem("") == null && Fetch.keyProblem("a b") != null && Fetch.keyProblem("a\r\nX: y") != null && Fetch.keyProblem("x".repeat(201)) != null, "");
        System.out.println((n - bad) + " of " + n + " checks passed");
        System.exit(bad == 0 ? 0 : 1);
    }
}

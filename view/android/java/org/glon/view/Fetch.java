package org.glon.view;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Pattern;

import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLException;

/**
 * One small text over HTTPS (GL-ANDROID-NET.md). GET only; certificates and
 * host names are always checked, by the system's own rules; a redirect is not
 * followed, so the key can go nowhere but to the address the person gave.
 * Nothing here belongs to Android: net_test.py runs it on a desktop.
 * What it says never contains the address, the key or the text.
 */
final class Fetch {
    static final int LIMIT = 4000;                          // bytes of text
    private static final Pattern KEY = Pattern.compile("[A-Za-z0-9._~+/=-]{0,200}");

    static final class Answer {
        final String status, detail;

        Answer(String s, String d) {
            status = s;
            detail = d;
        }
    }

    private final String address, key;
    private final int millis;
    private HttpsURLConnection connection;                  // under this
    private boolean stopped;                                // under this

    Fetch(String address, String key, int millis) {
        this.address = address;
        this.key = key;
        this.millis = millis;
    }

    /** What is wrong with an address, for the person; null if nothing. */
    static String addressProblem(String s) {
        try {
            URI u = new URI(s);
            if (s.length() > 500) return "The address is too long.";
            if (u.getScheme() == null || !u.getScheme().toLowerCase(Locale.ROOT).equals("https")) return "The address must begin with https://";
            if (u.getHost() == null || u.getHost().isEmpty() || u.getPort() > 65535 || u.getPort() == 0) return "That is not a complete address.";
            if (u.getRawUserInfo() != null) return "The address must not contain a name or password.";
            if (u.getRawQuery() != null || u.getRawFragment() != null) return "The address must not contain ? or #";
            return s.chars().allMatch(c -> c > 32 && c < 127) ? null : "The address may contain only plain letters.";
        } catch (URISyntaxException e) {
            return "That is not a complete address.";
        }
    }

    static String keyProblem(String s) {
        return KEY.matcher(s).matches() ? null : "The key has a character that no key has, such as a space.";
    }

    /** Blocks; ends soon after stop(). Call once, on a thread of its own. */
    Answer run() {
        if (addressProblem(address) != null || keyProblem(key) != null) return new Answer("error", "the address or key is not usable");
        long end = System.nanoTime() + millis * 1000000L;
        try {
            HttpsURLConnection c = (HttpsURLConnection) new URL(address).openConnection();
            synchronized (this) {
                if (stopped) return new Answer("cancelled", "stopped");
                connection = c;
            }
            c.setInstanceFollowRedirects(false);
            c.setUseCaches(false);
            c.setConnectTimeout(millis);
            c.setReadTimeout(millis);
            c.setRequestProperty("User-Agent", "glon");
            c.setRequestProperty("Accept", "text/plain");
            c.setRequestProperty("Accept-Encoding", "identity");
            c.setRequestProperty("Connection", "close");
            if (!key.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + key);
            int code = c.getResponseCode();
            if (code != 200) return new Answer("error", "HTTP " + code);
            ByteArrayOutputStream all = new ByteArrayOutputStream();
            byte[] part = new byte[1024];
            try (InputStream in = c.getInputStream()) {
                for (int n; (n = in.read(part)) >= 0; ) {
                    all.write(part, 0, n);
                    if (all.size() > LIMIT) return new Answer("error", "the answer is too large");
                    if (System.nanoTime() > end) return new Answer("timeout", "no whole answer in time");
                }
            }
            // not every system reports a connection that ends too early
            if (c.getContentLengthLong() >= 0 && c.getContentLengthLong() != all.size()) return new Answer("error", "the answer was cut short");
            String text = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(all.toByteArray())).toString();
            if (!text.chars().allMatch(x -> x >= 32 && x != 127 || x == '\n' || x == '\r' || x == '\t')) return new Answer("error", "the answer is not plain text");
            return new Answer("ok", text);
        } catch (SocketTimeoutException e) {
            return new Answer("timeout", "no answer in time");
        } catch (SSLException e) {
            return new Answer("error", "no secure connection");
        } catch (CharacterCodingException e) {
            return new Answer("error", "the answer is not plain text");
        } catch (IOException | RuntimeException e) {
            return new Answer("error", "no answer (" + e.getClass().getSimpleName() + ")");      // never its message: it has the address
        } finally {
            stop();
        }
    }

    synchronized void stop() {
        stopped = true;
        if (connection != null) connection.disconnect();
        connection = null;
    }
}

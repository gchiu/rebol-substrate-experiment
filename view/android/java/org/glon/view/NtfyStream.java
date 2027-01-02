package org.glon.view;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.regex.Pattern;

import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLException;

/**
 * GL-ANDROID-PUSH: the stream of an ntfy server, ntfy.sh or one's own. A plain
 * HTTPS answer that does not end: a line of JSON for each message, and one as a
 * sign of life about every 45 seconds. Certificates and names are checked by the
 * system's rules; no redirect is followed. Nothing here belongs to Android.
 */
final class NtfyStream implements PushTransport {
    private static final int LINE = 32768;                  // bytes; a message has at most 4,096, more when escaped
    private static final Pattern ID = Pattern.compile("[A-Za-z0-9_-]{1,64}"), SINCE = Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final String address, key;
    private final int connectMillis, silentMillis;
    private HttpsURLConnection connection;                  // under this
    private boolean stopped;                                // under this

    NtfyStream(String address, String key, int connectMillis, int silentMillis) {
        this.address = address.replaceAll("/+$", "");
        this.key = key;
        this.connectMillis = connectMillis;
        this.silentMillis = silentMillis;
    }

    /** What is wrong with an address, for the person; null if nothing. */
    static String addressProblem(String s) {
        String p = Fetch.addressProblem(s);
        return p != null ? p : s.matches("(?i)https://[^/]+/[A-Za-z0-9_-]{1,64}/?") ? null : "The address must end in one topic: https://SERVER/TOPIC";
    }

    @Override public String listen(String since, Sink sink) {
        if (addressProblem(address) != null || Fetch.keyProblem(key) != null || !SINCE.matcher(since).matches()) return "the address or key is not usable";
        try {
            HttpsURLConnection c = (HttpsURLConnection) new URL(address + "/json?since=" + since).openConnection();
            synchronized (this) {
                if (stopped) return "stopped";
                connection = c;
            }
            c.setInstanceFollowRedirects(false);
            c.setUseCaches(false);
            c.setConnectTimeout(connectMillis);
            c.setReadTimeout(silentMillis);
            c.setRequestProperty("User-Agent", "glon");
            c.setRequestProperty("Accept-Encoding", "identity");
            if (!key.isEmpty()) c.setRequestProperty("Authorization", "Bearer " + key);
            int code = c.getResponseCode();
            if (code != 200) return "HTTP " + code;
            sink.open();
            if ("1".equals(c.getHeaderField("X-Messages-Truncated"))) sink.cut();
            ByteArrayOutputStream line = new ByteArrayOutputStream();
            byte[] part = new byte[4096];
            try (InputStream in = c.getInputStream()) {
                for (int n; (n = in.read(part)) >= 0; ) {
                    sink.alive();
                    for (int i = 0; i < n; i++) {
                        if (part[i] != '\n') {
                            line.write(part[i]);
                            if (line.size() > LINE) return "a line is too long";
                        } else {
                            Message m = read(line.toString("UTF-8"));
                            line.reset();
                            if (m != null) sink.message(m);
                        }
                    }
                }
            }
            return "the server closed the connection";
        } catch (SocketTimeoutException e) {
            return "no sign of life";
        } catch (SSLException e) {
            return "no secure connection";
        } catch (IOException | RuntimeException e) {
            return "no connection (" + e.getClass().getSimpleName() + ")";     // never its message: it has the address
        } finally {
            stop();
        }
    }

    @Override public synchronized void stop() {
        stopped = true;
        if (connection != null) connection.disconnect();
        connection = null;
    }

    /** A message, or null for anything else. What is not understood is passed over: it must not end the stream. */
    static Message read(String line) {
        Map<String, Object> j = Json.object(line);
        if (j == null || !"message".equals(j.get("event")) || !(j.get("id") instanceof String)) return null;
        String id = (String) j.get("id");
        if (!ID.matcher(id).matches()) return null;
        String mark = "";
        if (j.get("tags") instanceof Iterable)
            for (Object t : (Iterable<?>) j.get("tags")) if (t instanceof String && ((String) t).matches("glon-[0-9a-f]{16}")) mark = (String) t;
        long time = j.get("time") instanceof Double ? ((Double) j.get("time")).longValue() : 0;
        int priority = j.get("priority") instanceof Double ? Math.max(1, Math.min(5, ((Double) j.get("priority")).intValue())) : 3;
        return new Message(id, mark, time, priority, clean(j.get("title"), 200).replace('\n', ' '), clean(j.get("message"), 4000));
    }

    private static String clean(Object o, int limit) {
        if (!(o instanceof String)) return "";
        String s = ((String) o).replaceAll("[\\p{Cntrl}&&[^\\n]]|[\\u200e\\u200f\\u202a-\\u202e\\u2066-\\u2069]", " ").trim();
        return s.length() <= limit ? s : s.substring(0, Character.isHighSurrogate(s.charAt(limit - 1)) ? limit - 1 : limit);
    }
}

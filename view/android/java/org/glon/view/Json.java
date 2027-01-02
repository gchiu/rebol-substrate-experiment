package org.glon.view;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** A strict, small reader of one JSON object. Strings, Doubles, Booleans, null, Lists and Maps. */
final class Json {
    private static final int DEEP = 8;
    private final String s;
    private int i;

    private Json(String s) {
        this.s = s;
    }

    /** null if it is not one whole object. */
    @SuppressWarnings("unchecked")
    static Map<String, Object> object(String s) {
        try {
            Json j = new Json(s);
            Object o = j.value(0);
            j.space();
            return j.i == s.length() && o instanceof Map ? (Map<String, Object>) o : null;
        } catch (IllegalArgumentException | IndexOutOfBoundsException e) {
            return null;
        }
    }

    private void space() {
        while (i < s.length() && " \t\r\n".indexOf(s.charAt(i)) >= 0) i++;
    }

    private boolean take(char c) {
        space();
        if (i >= s.length() || s.charAt(i) != c) return false;
        i++;
        return true;
    }

    private void need(char c) {
        if (!take(c)) throw new IllegalArgumentException();
    }

    private Object value(int depth) {
        if (depth > DEEP) throw new IllegalArgumentException();
        space();
        char c = s.charAt(i);
        if (c == '"') return string();
        if (take('{')) {
            Map<String, Object> m = new HashMap<>();
            if (take('}')) return m;
            do {
                space();
                String k = string();
                need(':');
                m.put(k, value(depth + 1));
            } while (take(','));
            need('}');
            return m;
        }
        if (take('[')) {
            List<Object> l = new ArrayList<>();
            if (take(']')) return l;
            do l.add(value(depth + 1)); while (take(','));
            need(']');
            return l;
        }
        int from = i;
        while (i < s.length() && ",]} \t\r\n".indexOf(s.charAt(i)) < 0) i++;
        String w = s.substring(from, i);
        if (w.equals("true") || w.equals("false")) return w.equals("true");
        if (w.equals("null")) return null;
        if (!w.matches("-?[0-9]{1,18}(\\.[0-9]{1,18})?([eE][+-]?[0-9]{1,3})?")) throw new IllegalArgumentException();
        return Double.valueOf(w);
    }

    private String string() {
        need('"');
        StringBuilder b = new StringBuilder();
        for (char c; (c = s.charAt(i++)) != '"'; ) {
            if (c < 32) throw new IllegalArgumentException();
            if (c != '\\') {
                b.append(c);
                continue;
            }
            c = s.charAt(i++);
            int k = "\"\\/bfnrt".indexOf(c);
            if (k >= 0) b.append("\"\\/\b\f\n\r\t".charAt(k));
            else if (c == 'u' && s.substring(i, i + 4).matches("[0-9a-fA-F]{4}")) {
                b.append((char) Integer.parseInt(s.substring(i, i + 4), 16));
                i += 4;
            } else throw new IllegalArgumentException();
        }
        return b.toString();
    }
}

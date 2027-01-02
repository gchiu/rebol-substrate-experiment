package org.glon.view;

/**
 * GL-ANDROID-PUSH: one way for messages to reach this device. A transport knows
 * one service's protocol and nothing of Android, notifications or Glon. Another
 * (Firebase, for one) is another class and a line in Push.transport().
 */
interface PushTransport {
    /** A message as it came, already limited and cleaned. */
    final class Message {
        final String id, mark, title, text;         // mark: the sender's own, the same if it sent this twice; or ""
        final long time;                            // seconds since 1970, by the service's clock
        final int priority;                         // 1 to 5; 3 is normal

        Message(String id, String mark, long time, int priority, String title, String text) {
            this.id = id;
            this.mark = mark;
            this.time = time;
            this.priority = priority;
            this.title = title;
            this.text = text;
        }
    }

    interface Sink {
        /** The service accepted the connection. */
        void open();
        /** There were more missed messages than the service gives back. */
        void cut();
        /** Something came, if only a sign of life. */
        void alive();
        void message(Message m);
    }

    /**
     * Connect once, and hand over what comes, beginning after since: a message's
     * id, or a time in seconds. Blocks until the connection ends. Answers why, in
     * words without address, key or text.
     */
    String listen(String since, Sink sink);

    /** From any thread: listen() ends soon, also if it has not begun. */
    void stop();
}

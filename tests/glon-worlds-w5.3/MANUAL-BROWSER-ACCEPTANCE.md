# W5.3 compact UI — manual browser acceptance

No browser engine is installed on this host, so the visual/interaction checks
below remain unverified until run in a real browser. Use temporary data and a
non-production port; never test against the production database or port 8443.

1. Build/run the temporary app on `127.0.0.1:8543` with a temporary I/O root.
2. Sign in with two browser profiles or windows.
3. Confirm the header is a single short bar with the `general` group pill and
   no permanent user/navigation panel. Confirm the message area fills the
   window and the composer stays at the bottom.
4. Send short one-line messages from both clients. Confirm rows are compact,
   borderless and show local time, author and text inline. Aim for roughly
   25–30 short rows in the visible desktop message area after loading history.
5. Send a multiline message and a long unbroken word. Confirm newlines are
   preserved and long content wraps inside the message column.
6. Send `https://example.com/path?q=1` and `http://example.org/a_b`. Confirm both
   are links opening a new tab with `noopener noreferrer`. Send
   `<img src=x onerror=alert(1)>` and `<b>not bold</b>` and confirm they render
   as literal text, not HTML.
7. Seed or send messages on different local calendar days. Confirm subtle
   separators show `Today`, `Yesterday` or a local date at each day boundary.
8. Scroll up so the newest row is off-screen. Have the other client send a
   message. Confirm the view does not jump. Scroll to the bottom and confirm new
   messages appear automatically when at the newest view.
9. Click **Load older** and confirm older rows are prepended without losing the
   current reading position. Confirm **Refresh** returns to the newest rows.
10. Confirm two-second polling adds messages once, without duplicates, and that
    login/logout, invitation registration, CSRF and session expiry still work.
11. Repeat at a 375×700 mobile viewport. Confirm rows remain readable, the
    composer is reachable, and there is no horizontal page scroll.

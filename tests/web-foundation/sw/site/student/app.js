/* WF-5 test page logic, driven by tests/web-foundation/sw/sw_test.py through
 * window.T.  The account id comes from the server (login or /api/session) and
 * pending events are queued per account with GlonSW.queue. */
"use strict";
window.T = {
  acct() { return sessionStorage.getItem("acct"); },
  async login(user, pw) {
    try {
      const r = await fetch("/api/login", { method: "POST", body: user + "\n" + pw, credentials: "same-origin" });
      const t = await r.text();
      if (r.status !== 200) return r.status;
      const [csrf, id] = t.split("|");
      sessionStorage.setItem("csrf", csrf); sessionStorage.setItem("acct", id);
      return 200;
    } catch (e) { return "NETWORK-ERROR"; }
  },
  async whoami() {
    try {
      const r = await fetch("/api/session", { credentials: "same-origin" });
      if (r.status !== 200) { sessionStorage.removeItem("acct"); return r.status; }
      const t = await r.text(); sessionStorage.setItem("acct", t.split("|")[0]); return t;
    } catch (e) { return "NETWORK-ERROR"; }
  },
  async logout() {
    try {
      const r = await fetch("/api/logout", { method: "POST", body: "", headers: { "X-CSRF-Token": sessionStorage.getItem("csrf") || "" }, credentials: "same-origin" });
      sessionStorage.removeItem("csrf"); sessionStorage.removeItem("acct");
      return r.status;
    } catch (e) { return "NETWORK-ERROR"; }
  },
  async progress() {
    try { const r = await fetch("/api/progress", { credentials: "same-origin" }); return r.status + ":" + (await r.text()); }
    catch (e) { return "NETWORK-ERROR"; }
  },
  async personal() {
    try { const r = await fetch("/personal/config.json", { credentials: "same-origin" }); return await r.text(); }
    catch (e) { return "NETWORK-ERROR"; }
  },
  record(item) { return GlonSW.queue(this.acct()).push(item); },
  pending(acct) { return GlonSW.queue(acct || this.acct()).items().length; },
  async flush() {
    const csrf = sessionStorage.getItem("csrf") || "";
    return GlonSW.queue(this.acct()).flush(async (item) => {
      try {
        const r = await fetch("/api/progress", { method: "POST", headers: { "X-CSRF-Token": csrf }, body: JSON.stringify(item), credentials: "same-origin" });
        return r.status === 200;
      } catch (e) { return false; }
    });
  },
  async cacheEntries() {
    const out = [];
    for (const k of await caches.keys()) {
      const c = await caches.open(k);
      for (const r of await c.keys()) out.push(k + " " + new URL(r.url).pathname);
    }
    return out;
  },
  controller() { const c = navigator.serviceWorker.controller; return c ? c.scriptURL : null; },
  events: [],
};
if ("serviceWorker" in navigator)
  navigator.serviceWorker.addEventListener("message", (e) => { if (e.data && e.data.type) window.T.events.push(e.data); });

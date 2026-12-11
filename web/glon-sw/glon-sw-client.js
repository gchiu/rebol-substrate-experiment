/* Glon reference service-worker client (GLON-WEB-FOUNDATION-01 WF-5).
 *
 *   GlonSW.register(url)        register the worker (default "/sw.js");
 *                               resolves to the registration or null
 *   GlonSW.status()             { offlineReady, missing, version, cached, problems }
 *                               from the worker: lesson pages and assets that
 *                               will load without a network
 *   GlonSW.serverReachable(url) true if the server answered at all (any HTTP
 *                               status, e.g. 401), false on a network error.
 *                               Separate from offlineReady: lessons can work
 *                               offline while signing in and saving cannot.
 *   GlonSW.queue(account)       a pending-item store for one account, kept in
 *                               localStorage under that account's own key:
 *                                 push(item)       add (JSON-serialisable)
 *                                 items()          the pending items
 *                                 flush(send)      send(item) -> Promise<bool>;
 *                                                  an item is removed only
 *                                                  after send resolves true;
 *                                                  stops at the first failure
 *                               `account` must be the signed-in account's id;
 *                               items queued under one account are never
 *                               returned for another.
 *   window "glon-sw" events     detail = the worker's message, e.g.
 *                               {type: "glon-sw-activated", version, purged}
 *
 * Nothing here caches API answers or stores credentials.
 */
(function () {
  "use strict";
  const KEY = "glon-queue:v1:";

  function queue(account) {
    if (account === null || account === undefined || String(account) === "")
      throw new Error("GlonSW.queue needs the signed-in account id");
    const key = KEY + String(account);
    const read = () => { try { return JSON.parse(localStorage.getItem(key) || "[]"); } catch (e) { return []; } };
    const write = (xs) => { if (xs.length) localStorage.setItem(key, JSON.stringify(xs)); else localStorage.removeItem(key); };
    return {
      account: String(account),
      push(item) { const xs = read(); xs.push(item); write(xs); return xs.length; },
      items() { return read(); },
      async flush(send) {
        let sent = 0;
        for (;;) {
          const xs = read();
          if (!xs.length) return { sent: sent, left: 0 };
          let ok = false;
          try { ok = (await send(xs[0])) === true; } catch (e) { ok = false; }
          if (!ok) return { sent: sent, left: xs.length };
          const now = read();                       /* another tab may have flushed */
          if (now.length && JSON.stringify(now[0]) === JSON.stringify(xs[0])) write(now.slice(1));
          sent++;
        }
      }
    };
  }

  const GlonSW = {
    async register(url) {
      if (!("serviceWorker" in navigator)) return null;
      navigator.serviceWorker.addEventListener("message", (e) => {
        if (e.data && typeof e.data.type === "string" && e.data.type.startsWith("glon-sw"))
          window.dispatchEvent(new CustomEvent("glon-sw", { detail: e.data }));
      });
      try { return await navigator.serviceWorker.register(url || "/sw.js"); }
      catch (e) { return null; }
    },
    status() {
      /* the worker answers through event.source, not the channel */
      return new Promise((resolve) => {
        const sw = navigator.serviceWorker && navigator.serviceWorker.controller;
        if (!sw) { resolve({ offlineReady: false, version: null, cached: 0, problems: [] }); return; }
        const timer = setTimeout(() => { navigator.serviceWorker.removeEventListener("message", on); resolve({ offlineReady: false, version: null, cached: 0, problems: ["no answer"] }); }, 3000);
        function on(e) {
          if (!e.data || e.data.type !== "glon-sw-status") return;
          clearTimeout(timer); navigator.serviceWorker.removeEventListener("message", on); resolve(e.data);
        }
        navigator.serviceWorker.addEventListener("message", on);
        sw.postMessage({ type: "glon-sw-status" });
      });
    },
    async serverReachable(url) {
      try { await fetch(url, { method: "GET", cache: "no-store", credentials: "same-origin" }); return true; }
      catch (e) { return false; }
    },
    queue: queue
  };
  window.GlonSW = GlonSW;
})();

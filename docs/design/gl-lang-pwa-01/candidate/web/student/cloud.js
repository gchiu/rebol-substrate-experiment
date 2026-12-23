// Cloud account adapter for the existing Glon Languages learner model.
//
// The learner model stays in learner.js and localStorage.  This file adds:
//   - a small login/account panel;
//   - a one-time, reversible merge of the browser profile into the account;
//   - debounced, versioned lesson/state uploads;
//   - paged restore on page load and after login.
//
// It never replaces the local profile: the original profiles array is backed
// up in localStorage before the first merge, and the local copy remains the
// source for the app.
(function () {
  "use strict";

  const L = window.Learner;
  const ACCOUNT_KEY = "glon-cloud-profile-v1";
  const SESSION_STUDENT_KEY = "glon-cloud-student-v1";
  const VERSIONS_KEY = "glon-cloud-versions-v1";
  const QUARANTINE_KEY = "glon-cloud-quarantine-v1";
  const DEVICE_KEY = "glon-cloud-device-v1";
  const BACKUP_KEY = "glon-cloud-backup-v1";
  const PAGE_LESSON_LIMIT = 8;
  const COURSE_ROW = "__course__";
  const DEBOUNCE_MS = 600;

  let session = null;
  let csrf = "";
  let timer = null;
  let boundAccountId = null;
  let locked = false;
  let offline = false;
  let lastVerify = 0;
  const SESSION_MARKER_KEY = "glon-cloud-session-v1";
  const LAST_ACCOUNT_KEY = "glon-last-account-v1";
  const OFFLINE_AUTH_KEY = "glon-offline-auth-v1";
  const TAB_ID = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : ("t" + Math.random().toString(36).slice(2));
  const PENDING_KEY = "glon-cloud-pending-v1";
  let pending = new Set();
  let pendingRemoved = new Set();
  let settingsOpen = false;

  let accessWasBlocked = false;

  function mustChangeStudent(student) {
    return !!(student && (student.must_change_password === true || Number(student.must_change_password) === 1));
  }
  function mustChangeSession() { return mustChangeStudent(session); }
  function primaryEnrolment() {
    return session && session.enrolment ? session.enrolment : null;
  }
  function supplementaryCourses() {
    return session && Array.isArray(session.supplementaryCourses) ? session.supplementaryCourses : [];
  }
  function authorisedCourses() {
    const out = [];
    const p = primaryEnrolment();
    if (p && p.courseId) out.push(Object.assign({}, p, { kind: "primary" }));
    for (const s of supplementaryCourses()) {
      if (s && s.courseId) out.push(Object.assign({}, s, { kind: "supplementary" }));
    }
    return out;
  }
  function currentPageCourse() {
    return window.__GLON_COURSE_ID ? String(window.__GLON_COURSE_ID) : "";
  }
  function pageEnrolment() {
    const list = authorisedCourses();
    const page = currentPageCourse();
    if (page) return list.find((c) => String(c.courseId) === page) || null;
    return list.length === 1 ? list[0] : null;
  }
  function currentEnrolment() {
    return pageEnrolment() || primaryEnrolment();
  }
  // GL-LANG-PWA-01: true when running as the installed Glon Languages app.
  function installedApp() {
    try {
      return window.navigator.standalone === true ||
        ["standalone", "minimal-ui", "fullscreen"].some((m) => window.matchMedia("(display-mode: " + m + ")").matches);
    } catch (_) { return false; }
  }
  function editionMismatch() {
    if (!session || mustChangeSession()) return false;
    const list = authorisedCourses();
    if (!list.length) return false;
    const page = currentPageCourse();
    if (!page) return false;
    return !pageEnrolment();
  }
  function keyCourse(key) {
    const text = String(key == null ? "" : key);
    const i = text.indexOf("\u0000");
    return i >= 0 ? text.slice(0, i) : "";
  }
  function activePendingKeys() {
    const c = courseId();
    return [...pending].filter((k) => keyCourse(k) === c);
  }
  function preservedPendingKeys() {
    const c = courseId();
    return [...pending].filter((k) => keyCourse(k) !== c);
  }
  function rememberEnrolment(enrolment, supplementary) {
    if (!session || session.id == null) return;
    try {
      const rec = lastAccount();
      if (!rec || String(rec.id) !== String(session.id)) return;
      rec.enrolment = enrolment || null;
      rec.supplementaryCourses = Array.isArray(supplementary) ? supplementary : [];
      localStorage.setItem(LAST_ACCOUNT_KEY, JSON.stringify(rec));
    } catch (_) {}
  }
  function offlineSupplementaryFor(rec) {
    if (!rec) return [];
    return Array.isArray(rec.supplementaryCourses) ? rec.supplementaryCourses : [];
  }
  function legacyOfflineEnrolment() {
    const page = currentPageCourse() || "cantonese-foundations";
    return {
      classId: 0,
      className: "",
      courseId: page,
      courseTitle: "",
      editionPath: location.pathname.replace(/\/student\/?$/, "/") || "/student/",
    };
  }
  function offlineEnrolmentFor(rec) {
    if (!rec) return null;
    if (Object.prototype.hasOwnProperty.call(rec, "enrolment")) return rec.enrolment || null;
    return legacyOfflineEnrolment();
  }
  function clearOfflineAuthFor(student) {
    if (!student || student.id == null) return;
    try { localStorage.removeItem(OFFLINE_AUTH_KEY + ":" + String(student.id)); } catch (_) {}
    try {
      const rec = lastAccount();
      if (!rec || String(rec.id) === String(student.id)) localStorage.removeItem(LAST_ACCOUNT_KEY);
    } catch (_) {}
  }

  function access() {
    const mustChange = mustChangeSession();
    const list = authorisedCourses();
    const page = pageEnrolment();
    const enrolled = !!page;
    const mismatch = editionMismatch();
    const unassigned = !!(session && !mustChange && !list.length);
    const signedIn = !!(session && !locked && !mustChange && enrolled && !mismatch);
    const primary = primaryEnrolment();
    const active = page || primary;
    return {
      signedIn,
      offline: !!(session && session.offline),
      locked: !!(locked || mustChange || unassigned || mismatch),
      mustChangePassword: mustChange,
      unassigned,
      editionMismatch: mismatch,
      classId: primary ? primary.classId : 0,
      className: primary ? (primary.className || "") : "",
      courseId: courseId(),
      courseTitle: active ? (active.courseTitle || "") : "",
      editionPath: active ? (active.editionPath || "") : "",
      primaryCourseId: primary ? String(primary.courseId || "") : "",
      supplementaryCourses: supplementaryCourses().map((x) => Object.assign({}, x)),
      authorisedCourses: list.map((x) => Object.assign({}, x)),
      id: session ? String(session.id) : (boundAccountId || null),
      name: session ? (session.display_name || session.username || "") : "",
      profileId: session && !mustChange && enrolled && !mismatch ? localStorage.getItem(accountKey()) : null,
    };
  }

  function lockTab(reason) {
    if (locked) return;
    locked = true;
    clearTimeout(timer);
    session = null;
    csrf = "";
    pending = new Set();
    previous = new Map();
    generation.clear();
    flushing = false;
    settingsOpen = false;
    setStatus(reason || "Signed out. Progress is hidden until you sign in.");
    renderUI();
    window.dispatchEvent(new CustomEvent("glon-account-locked", { detail: { reason: reason || "" } }));
  }

  function bindAccount(student) {
    if (!student) return false;
    const sid = String(student.id);
    if (boundAccountId && boundAccountId !== sid) {
      lockTab("Another student signed in on this device. Sign in again to continue.");
      return false;
    }
    if (!boundAccountId) {
      boundAccountId = sid;
      L.setStorageAccount(sid);
    }
    return true;
  }

  function writeMarker(student, isOffline) {
    try {
      localStorage.setItem(SESSION_MARKER_KEY, JSON.stringify({
        id: String(student.id),
        name: student.display_name || student.username || "",
        offline: !!isOffline,
        tab: TAB_ID,
        at: Date.now()
      }));
    } catch (_) {}
  }
  function clearMarker() {
    try { localStorage.removeItem(SESSION_MARKER_KEY); } catch (_) {}
  }
  function lastAccount() {
    try { return JSON.parse(localStorage.getItem(LAST_ACCOUNT_KEY)) || null; } catch (_) { return null; }
  }

  function b64(bytes) {
    let out = "";
    const view = new Uint8Array(bytes);
    for (let i = 0; i < view.length; i++) out += String.fromCharCode(view[i]);
    return btoa(out);
  }
  function unb64(text) {
    const raw = atob(text || "");
    const out = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
    return out;
  }
  async function derivePasswordKey(password, salt, iterations) {
    const material = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]);
    return crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations }, material, 256);
  }
  async function storeOfflineAuth(student, password) {
    if (!password || !window.crypto || !crypto.subtle) return;
    try {
      const salt = crypto.getRandomValues(new Uint8Array(16));
      const iterations = 210000;
      const bits = await derivePasswordKey(password, salt, iterations);
      localStorage.setItem(OFFLINE_AUTH_KEY + ":" + student.id, JSON.stringify({
        salt: b64(salt), hash: b64(bits), iterations, at: Date.now()
      }));
      localStorage.setItem(LAST_ACCOUNT_KEY, JSON.stringify({
        id: String(student.id), name: student.display_name || student.username || "", at: Date.now()
      }));
    } catch (_) {}
  }
  async function verifyOfflinePassword(rec, password) {
    if (!password || !window.crypto || !crypto.subtle) return false;
    let saved = null;
    try { saved = JSON.parse(localStorage.getItem(OFFLINE_AUTH_KEY + ":" + rec.id)); } catch (_) { return false; }
    if (!saved || !saved.salt || !saved.hash) return false;
    try {
      const want = unb64(saved.hash);
      const got = new Uint8Array(await derivePasswordKey(password, unb64(saved.salt), saved.iterations || 210000));
      if (want.length !== got.length) return false;
      let diff = 0;
      for (let i = 0; i < want.length; i++) diff |= want[i] ^ got[i];
      return diff === 0;
    } catch (_) { return false; }
  }

  function accountKey() { return session ? ACCOUNT_KEY + ":" + session.id : ACCOUNT_KEY; }
  function pendingKey() { return session ? PENDING_KEY + ":" + session.id : PENDING_KEY; }
  function versionsKey() { return session ? VERSIONS_KEY + ":" + session.id : VERSIONS_KEY; }
  function deviceId() {
    try {
      let id = localStorage.getItem(DEVICE_KEY);
      if (!id) { id = "d" + Math.random().toString(36).slice(2, 12); localStorage.setItem(DEVICE_KEY, id); }
      return id.replace(/[^a-z0-9]/gi, "").slice(0, 16) || "d";
    } catch (_) { return "d"; }
  }
  function loadPending() {
    try { return new Set(JSON.parse(localStorage.getItem(pendingKey())) || []); }
    catch (_) { return new Set(); }
  }
  let previous = new Map();      // lesson key -> signature
  let retryMs = 1000;
  let flushing = false;
  let flushAgain = false;
  let suppress = false;
  let statusText = "";
  let ui = null;
  const CONFLICT_RETRIES = 5;
  // Per-row change generation.  A row is acknowledged only if no save touched
  // it while its upload was in flight.
  const generation = new Map();
  const debug = { uploads: 0, conflicts: 0, retries: 0, lastUploaded: null, lastError: null };
  function bumpGeneration(key) {
    generation.set(key, (generation.get(key) || 0) + 1);
  }
  function generationOf(key) { return generation.get(key) || 0; }

  function courseId() {
    const e = pageEnrolment();
    return e && e.courseId ? String(e.courseId) : "";
  }
  const loadJSON = (key, fallback) => {
    try { return JSON.parse(localStorage.getItem(key)) || fallback; }
    catch (_) { return fallback; }
  };
  const saveJSON = (key, value) => localStorage.setItem(key, JSON.stringify(value));

  function setStatus(text) {
    statusText = text;
    if (text === "Synced.") lastSyncedAt = Date.now();
    const el = ui && ui.querySelector(".cloud-status");
    if (el) el.textContent = text;
    renderBadge();
  }

  // TEACHER-PROGRESS-02: who is signed in, and where the progress is, always
  // visible in the top bar.  The state comes from the same session, offline
  // and pending-change records that decide uploads, so "Saved to your
  // account" never shows while a change is still waiting to upload.
  let lastSyncedAt = 0;
  function badgeState() {
    if (!session || locked) {
      return { cls: "state-none", who: "Not signed in",
        where: "Sign in to study. Nothing is saved to an account until you sign in." };
    }
    const name = session.display_name || session.username || "";
    if (mustChangeSession()) {
      return { cls: "state-local", who: "Signed in as " + name,
        where: "Password change required before studying." };
    }
    const list = authorisedCourses();
    if (!list.length) {
      return { cls: "state-local", who: "Signed in as " + name,
        where: "No class assigned — ask your teacher." };
    }
    if (editionMismatch()) {
      const e = primaryEnrolment() || list[0];
      return { cls: "state-local", who: "Signed in as " + name,
        where: "Authorised course " + (e.courseTitle || e.courseId) + ". Open " + (e.editionPath || "your class edition") + "." };
    }
    const n = activePendingKeys().length;
    const preserved = preservedPendingKeys().length;
    const changes = n + " change" + (n === 1 ? "" : "s");
    const kept = preserved ? " " + preserved + " previous-course change" + (preserved === 1 ? "" : "s") + " kept on this device." : "";
    if (session.offline || offline) {
      return { cls: "state-local", who: "Signed in as " + name + " (offline)",
        where: (n ? "Saved on this device only: " + changes + " will upload when you reconnect."
                 : "Saved on this device. Reconnect to check your account.") + kept };
    }
    if (n) {
      return { cls: "state-local", who: "Signed in as " + name,
        where: "Saved on this device, not yet in your account: uploading " + changes + "…" + kept };
    }
    const q = quarantineSize();
    if (q) {
      return { cls: "state-local", who: "Signed in as " + name,
        where: q + " save" + (q === 1 ? " was" : "s were") + " rejected and kept on this device. Ask your teacher." + kept };
    }
    const at = lastSyncedAt ? " (" + new Date(lastSyncedAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) + ")" : "";
    return { cls: "state-synced", who: "Signed in as " + name, where: "\u2713 Saved to your account" + at + kept };
  }
  function renderBadge() {
    let el = document.getElementById("account-badge");
    if (!el) {
      const bar = document.querySelector(".topbar .top-actions") || document.querySelector(".topbar");
      if (!bar) return;
      el = document.createElement("div");
      el.id = "account-badge";
      el.setAttribute("role", "status");
      el.setAttribute("aria-live", "polite");
      bar.prepend(el);
    }
    const s = badgeState();
    el.className = "account-badge " + s.cls;
    el.textContent = "";
    const who = document.createElement("strong"); who.className = "account-who"; who.textContent = s.who;
    const where = document.createElement("span"); where.className = "account-where"; where.textContent = s.where;
    el.append(who, where);
  }

  async function api(path, options = {}) {
    const opt = Object.assign({ credentials: "same-origin", cache: "no-store" }, options);
    opt.headers = Object.assign({}, opt.headers || {});
    if (csrf) opt.headers["X-CSRF-Token"] = csrf;
    const r = await fetch(path, opt);
    const text = await r.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch (_) {}
    if (!r.ok) {
      const msg = (data && data.error) || ("HTTP " + r.status);
      const err = new Error(msg);
      err.status = r.status;
      err.code = msg;
      err.enrolmentForbidden = r.status === 403 && /course|class|enrol|assigned/i.test(msg);
      if (r.status === 403 && /^\/api\/(sync|lesson)/.test(path) && boundAccountId && !err.enrolmentForbidden) {
        lockTab("This tab is signed in as a different student. Sign in again to continue.");
      }
      throw err;
    }
    return data;
  }

  async function checkSession() {
    let d;
    try {
      d = await api("/api/session");
      offline = false;
    } catch (e) {
      offline = true;
      throw e;
    }
    if (locked) return;
    const student = d && d.student ? d.student : null;
    if (!student) {
      if (boundAccountId) {
        clearMarker();
        lockTab("Signed out. Progress is hidden until you sign in.");
        return;
      }
      session = null;
      csrf = "";
      pending = new Set();
      previous = new Map();
      generation.clear();
      return;
    }
    if (!bindAccount(student)) return;
    session = Object.assign({}, student, { enrolment: d.enrolment || null, supplementaryCourses: Array.isArray(d.supplementaryCourses) ? d.supplementaryCourses : [] });
    csrf = d.csrf || "";
    if (mustChangeStudent(student)) {
      clearOfflineAuthFor(student);
      pending = new Set();
      pendingRemoved = new Set();
      previous = new Map();
      generation.clear();
      writeMarker(session, false);
      lastVerify = Date.now();
      return;
    }
    pending = loadPending();
    pendingRemoved = new Set();
    previous = new Map();
    generation.clear();
    localStorage.setItem(SESSION_STUDENT_KEY, String(session.id));
    if ((d.enrolment && d.enrolment.courseId) || (d.supplementaryCourses || []).length) {
      rememberEnrolment(d.enrolment || null, d.supplementaryCourses || []);
    } else clearOfflineAuthFor(student);
    // The account's own profile is the active one only for an authorised page course.
    if (pageEnrolment()) L.setActive(linkedProfile().id);
    writeMarker(session, false);
    lastVerify = Date.now();
  }

  function handleCourseChange(oldCourse) {
    const nowCourse = courseId();
    if (oldCourse !== nowCourse) {
      persistPending();
      pending = loadPending();
      pendingRemoved = new Set();
      previous = new Map();
      generation.clear();
      if (nowCourse && !editionMismatch()) {
        try {
          const p = linkedProfile();
          if (p) previous = snapshot(L.loadProfiles(), p);
        } catch (_) {}
      }
    }
    return oldCourse !== nowCourse;
  }

  async function verifyAccount(force) {
    if (locked) return false;
    if (!session || !boundAccountId) return false;
    if (offline) return true;
    const now = Date.now();
    if (!force && now - lastVerify < 10000) return true;
    try {
      const d = await api("/api/session");
      const student = d && d.student ? d.student : null;
      lastVerify = now;
      if (!student || String(student.id) !== boundAccountId) {
        lockTab("Another student signed in on this device. Sign in again to continue.");
        return false;
      }
      if (mustChangeStudent(student)) {
        session = Object.assign({}, student, { enrolment: d.enrolment || null, supplementaryCourses: Array.isArray(d.supplementaryCourses) ? d.supplementaryCourses : [] });
        csrf = d.csrf || csrf;
        return false;
      }
      const oldCourse = courseId();
      session = Object.assign({}, student, { enrolment: d.enrolment || null, supplementaryCourses: Array.isArray(d.supplementaryCourses) ? d.supplementaryCourses : [] });
      csrf = d.csrf || csrf;
      if ((d.enrolment && d.enrolment.courseId) || (d.supplementaryCourses || []).length) {
        rememberEnrolment(d.enrolment || null, d.supplementaryCourses || []);
      } else clearOfflineAuthFor(student);
      const changed = handleCourseChange(oldCourse);
      if (changed) {
        setStatus(access().signedIn
          ? "Class updated. Showing this class's assigned course."
          : badgeState().where);
        renderUI();
      }
      if (!access().signedIn) {
        if (!accessWasBlocked) {
          accessWasBlocked = true;
          window.dispatchEvent(new CustomEvent("glon-account-locked", { detail: { reason: badgeState().where } }));
        }
        showBlockedMain(badgeState().where);
        return false;
      }
      if (accessWasBlocked) {
        accessWasBlocked = false;
        renderUI();
        window.dispatchEvent(new CustomEvent("glon-account-ready"));
      }
      return true;
    } catch (_) {
      return true;
    }
  }

  async function resumeOnline() {
    if (locked || !session || !session.offline) return false;
    try {
      const d = await api("/api/session");
      const student = d && d.student ? d.student : null;
      if (!student || String(student.id) !== boundAccountId) {
        lockTab("Sign in again to continue.");
        return false;
      }
      const oldCourse = courseId();
      session = Object.assign({}, student, { enrolment: d.enrolment || null, supplementaryCourses: Array.isArray(d.supplementaryCourses) ? d.supplementaryCourses : [] });
      csrf = d.csrf || "";
      offline = false;
      lastVerify = Date.now();
      if ((d.enrolment && d.enrolment.courseId) || (d.supplementaryCourses || []).length) {
        rememberEnrolment(d.enrolment || null, d.supplementaryCourses || []);
      } else clearOfflineAuthFor(student);
      handleCourseChange(oldCourse);
      writeMarker(session, false);
      if (!access().signedIn) {
        const reason = badgeState().where;
        setStatus(reason);
        renderUI();
        window.dispatchEvent(new CustomEvent("glon-account-locked", { detail: { reason } }));
        showBlockedMain(reason);
        return false;
      }
      setStatus("Back online. Syncing…");
      renderUI();
      return true;
    } catch (_) {
      return false;
    }
  }

  function ensureUI() {
    if (ui) return ui;
    ui = document.createElement("div");
    ui.id = "cloud-ui";
    ui.className = "cloud-panel";
    const slot = document.getElementById("cloud-slot");
    (slot || document.body).append(ui);
    renderUI();
    return ui;
  }

  // Pilot requirement: students are told what the teacher can review.
  const TEACHER_NOTICE = "Your teacher can see your individual progress: your name, which lessons you have started and completed, and when you last studied. Your saved progress is stored on the class server and included in the teacher\u2019s backups.";

  function buildPasswordPanel(forced) {
    const panel = document.createElement("div");
    panel.className = "cloud-password-panel";
    panel.style.cssText = "margin-top:.55rem;border-top:1px solid #dde3ed;padding-top:.55rem";
    const heading = document.createElement("strong");
    heading.textContent = forced ? "Change temporary password" : "Change password";
    panel.append(heading);
    if (forced) {
      const intro = document.createElement("div");
      intro.style.cssText = "color:#5d6b82;font-size:.85rem;margin:.2rem 0 .1rem";
      intro.textContent = "You must choose a new password before continuing to study.";
      panel.append(intro);
    }
    const form = document.createElement("form");
    form.className = "cloud-password-form";
    form.noValidate = true;
    form.style.cssText = "display:flex;flex-direction:column;gap:.35rem;margin-top:.45rem";
    const field = (text, input) => {
      const label = document.createElement("label");
      label.className = "fine";
      label.textContent = text;
      label.append(document.createElement("br"), input);
      return label;
    };
    const makeInput = (placeholder, autocomplete, name, id) => {
      const input = document.createElement("input");
      input.type = "password";
      input.placeholder = placeholder;
      input.autocomplete = autocomplete;
      input.name = name;
      input.id = id;
      input.required = true;
      input.style.cssText = "min-width:0;width:100%;max-width:none;padding:.3rem";
      return input;
    };
    const cur = makeInput("Current password", "current-password", "current_password", "cloud-current-password");
    const np = makeInput("New password (8-128 bytes)", "new-password", "new_password", "cloud-new-password");
    const confirm = makeInput("Confirm new password", "new-password", "confirm_password", "cloud-confirm-password");
    const submit = document.createElement("button");
    submit.type = "submit";
    submit.className = "btn small";
    submit.textContent = "Change password";
    const msg = document.createElement("div");
    msg.className = "pw-message fine";
    msg.setAttribute("role", "status");
    msg.style.cssText = "min-height:1.1rem;color:#5d6b82";
    const showMsg = (text, kind) => {
      msg.textContent = text;
      msg.className = "pw-message fine" + (kind ? " " + kind : "");
      msg.style.color = kind === "err" ? "#9a2f1f" : kind === "ok" ? "#17834c" : "#5d6b82";
    };
    form.append(field("Current password", cur), field("New password", np), field("Confirm new password", confirm), submit, msg);
    form.onsubmit = async (e) => {
      e.preventDefault();
      const current = cur.value, next = np.value, again = confirm.value;
      if (!current || !next || !again) {
        showMsg("Enter your current password and the new password twice.", "err");
        return;
      }
      const bytes = new TextEncoder().encode(next).length;
      if (bytes < 8 || bytes > 128) {
        showMsg("New password must be 8-128 bytes.", "err");
        return;
      }
      if (next !== again) {
        showMsg("New password and confirmation do not match.", "err");
        return;
      }
      if (next === current) {
        showMsg("New password must be different from your current password.", "err");
        return;
      }
      showMsg("Changing password...", "");
      submit.disabled = true;
      try {
        await api("/api/account/password", {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: new URLSearchParams({ current_password: current, new_password: next, confirm_password: again }).toString()
        });
        if (session) clearOfflineAuthFor(session);
        cur.value = ""; np.value = ""; confirm.value = "";
        if (forced) {
          if (session) session.must_change_password = 0;
          setStatus("Password changed. Loading your progress...");
          location.reload();
          return;
        }
        if (session) session.must_change_password = 0;
        settingsOpen = false;
        setStatus("Password changed. Other devices signed in to this account have been signed out.");
        renderUI();
      } catch (err) {
        submit.disabled = false;
        showMsg(err && err.message ? err.message : "Could not change password.", "err");
      }
    };
    panel.append(form);
    if (forced) {
      const out = document.createElement("button");
      out.type = "button";
      out.className = "btn small";
      out.textContent = "Sign out";
      out.style.marginTop = ".4rem";
      out.onclick = logout;
      panel.append(out);
    }
    return panel;
  }

  function renderUI() {
    renderBadge();
    if (!ui) return;
    if (session && mustChangeSession()) {
      ui.innerHTML = "";
      ui.append(buildPasswordPanel(true));
      const status = document.createElement("div");
      status.className = "cloud-status";
      status.style.cssText = "color:#5d6b82;font-size:.85rem;margin-top:.35rem";
      status.textContent = statusText;
      ui.append(status);
      return;
    }
    if (session && !authorisedCourses().length) {
      ui.innerHTML = "";
      const row = document.createElement("div");
      row.style.cssText = "display:flex;gap:.5rem;align-items:center;justify-content:space-between;flex-wrap:wrap";
      const who = document.createElement("strong");
      who.textContent = "Signed in as " + (session.display_name || session.username);
      const out = document.createElement("button");
      out.type = "button"; out.className = "btn small"; out.textContent = "Sign out"; out.onclick = logout;
      row.append(who, out);
      const msg = document.createElement("div");
      msg.className = "cloud-status";
      msg.style.cssText = "color:#9a2f1f;font-size:.9rem;margin-top:.35rem";
      msg.textContent = "No class assigned to this account. Ask your teacher to add you to a class. Your progress is hidden until you have an active class.";
      const notice = document.createElement("div");
      notice.className = "cloud-notice";
      notice.style.cssText = "color:#5d6b82;font-size:.8rem;margin-top:.35rem";
      notice.textContent = TEACHER_NOTICE;
      ui.append(row, msg, notice);
      return;
    }
    if (session && editionMismatch()) {
      ui.innerHTML = "";
      const list = authorisedCourses();
      const e = primaryEnrolment() || list[0];
      const row = document.createElement("div");
      row.style.cssText = "display:flex;gap:.5rem;align-items:center;justify-content:space-between;flex-wrap:wrap";
      const who = document.createElement("strong");
      who.textContent = "Signed in as " + (session.display_name || session.username);
      const out = document.createElement("button");
      out.type = "button"; out.className = "btn small"; out.textContent = "Sign out"; out.onclick = logout;
      row.append(who, out);
      const msg = document.createElement("div");
      msg.className = "cloud-status";
      msg.style.cssText = "color:#9a2f1f;font-size:.9rem;margin-top:.35rem";
      if (list.length === 1) {
        msg.textContent = "Your class is assigned to " + (e.courseTitle || e.courseId) + " (" + e.courseId + "). ";
        if (e.editionPath) {
          const link = document.createElement("a");
          link.href = e.editionPath;
          link.textContent = "Open " + e.editionPath;
          msg.append(link);
        }
      } else {
        msg.textContent = "Your classes use these authorised editions: ";
        list.forEach((c, i) => {
          if (i) msg.append(document.createTextNode(" · "));
          if (c.editionPath) {
            const link = document.createElement("a");
            link.href = c.editionPath;
            link.textContent = (c.kind === "primary" ? "Class: " : "Supplementary: ") + (c.courseTitle || c.courseId) + " (" + c.editionPath + ")";
            msg.append(link);
          } else {
            msg.append(document.createTextNode((c.kind === "primary" ? "Class: " : "Supplementary: ") + (c.courseTitle || c.courseId)));
          }
        });
      }
      const notice = document.createElement("div");
      notice.className = "cloud-notice";
      notice.style.cssText = "color:#5d6b82;font-size:.8rem;margin-top:.35rem";
      notice.textContent = TEACHER_NOTICE;
      ui.append(row, msg, notice);
      return;
    }
    if (session) {
      ui.innerHTML = "";
      const row = document.createElement("div");
      row.style.cssText = "display:flex;gap:.5rem;align-items:center;justify-content:space-between;flex-wrap:wrap";
      const who = document.createElement("strong");
      who.textContent = "Signed in as " + (session.display_name || session.username) + (session.offline ? " (offline)" : "");
      const actions = document.createElement("span");
      if (!session.offline) {
        const settings = document.createElement("button");
        settings.type = "button";
        settings.className = "btn small";
        settings.id = "cloud-settings-btn";
        settings.textContent = "Account settings";
        settings.setAttribute("aria-expanded", String(settingsOpen));
        settings.onclick = () => { settingsOpen = !settingsOpen; renderUI(); };
        actions.append(settings, document.createTextNode(" "));
      }
      const sync = document.createElement("button");
      sync.type = "button";
      sync.className = "btn small";
      sync.textContent = "Sync";
      sync.onclick = () => { syncNow().catch((e) => setStatus(e.message)); };
      const out = document.createElement("button");
      out.type = "button";
      out.className = "btn small";
      out.textContent = "Sign out";
      out.onclick = logout;
      actions.append(sync, document.createTextNode(" "), out);
      row.append(who, actions);
      const status = document.createElement("div");
      status.className = "cloud-status";
      status.style.cssText = "color:#5d6b82;font-size:.85rem;margin-top:.35rem";
      status.textContent = statusText;
      const notice = document.createElement("div");
      notice.className = "cloud-notice";
      notice.style.cssText = "color:#5d6b82;font-size:.8rem;margin-top:.35rem";
      notice.textContent = TEACHER_NOTICE;
      const authList = authorisedCourses();
      const pe = pageEnrolment() || primaryEnrolment() || authList[0];
      const classInfo = document.createElement("div");
      classInfo.className = "cloud-enrolment";
      classInfo.style.cssText = "color:#5d6b82;font-size:.8rem;margin-top:.25rem";
      if (authList.length <= 1) {
        if (pe && pe.kind === "supplementary") {
          classInfo.textContent = "Self-study course edition: " + (pe.courseTitle || pe.courseId);
        } else {
          classInfo.textContent = "Class: " + ((pe && pe.className) || "—") + " · Course edition: " +
            ((pe && (pe.courseTitle || pe.courseId)) || courseId());
        }
      } else {
        classInfo.textContent = "Authorised courses: " + authList.length;
      }
      ui.append(row, status, classInfo);
      if (authList.length > 1) {
        const coursesEl = document.createElement("div");
        coursesEl.className = "cloud-courses";
        coursesEl.style.cssText = "font-size:.8rem;margin-top:.3rem;display:flex;flex-direction:column;gap:.2rem";
        for (const c of authList) {
          const line = document.createElement("div");
          const current = String(c.courseId) === courseId();
          const prefix = c.kind === "primary" ? "Primary class" : "Supplementary self-study";
          const text = prefix + ": " + (c.kind === "primary" && c.className ? c.className + " — " : "") +
            (c.courseTitle || c.courseId) + (current ? " (current)" : "");
          if (!current && c.editionPath) {
            const link = document.createElement("a");
            link.href = c.editionPath;
            link.textContent = text + " — Open " + c.editionPath;
            line.append(link);
          } else {
            line.textContent = text;
          }
          coursesEl.append(line);
        }
        ui.append(coursesEl);
      }
      ui.append(notice);
      if (settingsOpen && !session.offline) ui.append(buildPasswordPanel(false));
      return;
    }

    ui.innerHTML = "";
    const title = document.createElement("div");
    const notice = document.createElement("div");
    notice.className = "cloud-notice";
    notice.style.cssText = "color:#5d6b82;font-size:.8rem;margin-top:.25rem";
    notice.textContent = TEACHER_NOTICE;
    const status = document.createElement("div");
    status.className = "cloud-status";
    status.style.cssText = "color:#5d6b82;font-size:.85rem;margin-top:.35rem";
    status.textContent = statusText;

    if (offline) {
      const rec = lastAccount();
      const saved = rec && localStorage.getItem(OFFLINE_AUTH_KEY + ":" + rec.id);
      const offlineEnrolment = saved ? offlineEnrolmentFor(rec) : null;
      const offlineSupplementary = saved ? offlineSupplementaryFor(rec) : [];
      const canUnlock = !!(saved && ((offlineEnrolment && offlineEnrolment.courseId) || offlineSupplementary.length));
      title.innerHTML = "<strong>Offline</strong><div style='color:#5d6b82;font-size:.85rem'>" +
        (canUnlock
          ? "Continue with the account saved on this browser. Enter your password to unlock its progress."
          : "Connect to the internet to sign in. Offline progress stays hidden.") + "</div>";
      title.append(notice);
      ui.append(title);
      if (canUnlock) {
        const form = document.createElement("form");
        form.style.cssText = "display:flex;gap:.3rem;margin-top:.45rem";
        const pass = document.createElement("input");
        pass.type = "password"; pass.placeholder = "Password"; pass.autocomplete = "current-password"; pass.required = true;
        pass.style.cssText = "min-width:0;flex:1;padding:.3rem";
        const go = document.createElement("button");
        go.textContent = "Unlock"; go.className = "btn small";
        form.append(pass, go);
        form.onsubmit = async (e) => {
          e.preventDefault();
          setStatus("Unlocking...");
          if (!(await verifyOfflinePassword(rec, pass.value))) {
            setStatus("Password not recognised.");
            return;
          }
          boundAccountId = String(rec.id);
          locked = false;
          offline = true;
          session = { id: rec.id, display_name: rec.name, username: rec.name, offline: true,
            enrolment: offlineEnrolment, supplementaryCourses: offlineSupplementary };
          csrf = "";
          L.setStorageAccount(boundAccountId);
          pending = loadPending();
          previous = new Map();
          generation.clear();
          if (pageEnrolment()) L.setActive(linkedProfile().id);
          writeMarker(session, true);
          if (access().signedIn) {
            setStatus("Offline - progress is saved on this device and will sync when you reconnect.");
            renderUI();
            window.dispatchEvent(new CustomEvent("glon-account-ready"));
          } else {
            const reason = badgeState().where;
            setStatus(reason);
            renderUI();
            window.dispatchEvent(new CustomEvent("glon-account-locked", { detail: { reason } }));
            showBlockedMain(reason);
          }
        };
        ui.append(form);
      }
      ui.append(status);
      return;
    }

    title.innerHTML = "<strong>Cloud account</strong><div style='color:#5d6b82;font-size:.85rem'>Sign in to study. Your progress is hidden until you sign in.</div>";
    title.append(notice);
    const form = document.createElement("form");
    form.style.cssText = "display:flex;gap:.3rem;margin-top:.45rem";
    const user = document.createElement("input");
    user.placeholder = "Username"; user.autocomplete = "username"; user.required = true;
    user.style.cssText = "min-width:0;flex:1;padding:.3rem";
    const pass = document.createElement("input");
    pass.type = "password"; pass.placeholder = "Password"; pass.autocomplete = "current-password"; pass.required = true;
    pass.style.cssText = "min-width:0;flex:1;padding:.3rem";
    const go = document.createElement("button");
    go.textContent = "Sign in"; go.className = "btn small";
    form.append(user, pass, go);
    form.onsubmit = async (e) => {
      e.preventDefault();
      setStatus("Signing in...");
      try {
        const body = new URLSearchParams({ username: user.value, password: pass.value });
        const d = await api("/api/login", {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: body.toString()
        });
        // Remember a password verifier for offline unlock only; the password
        // itself is never stored.  A temporary password session must change
        // its password before any offline unlock or progress merge.
        if (mustChangeStudent(d.student)) clearOfflineAuthFor(d.student);
        else await storeOfflineAuth(d.student, pass.value);
        location.reload();
      } catch (err) { setStatus(err.message); }
    };
    ui.append(title, form, status);
  }

  function escapeHtml(text) {
    return String(text == null ? "" : text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function logout() {
    const sid = session && session.id != null ? String(session.id) : null;
    if (session && !session.offline) {
      try {
        await api("/api/logout", {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: ""
        });
      } catch (_) {}
    }
    persistPending();
    if (sid) {
      try { localStorage.removeItem(OFFLINE_AUTH_KEY + ":" + sid); } catch (_) {}
    }
    try { localStorage.removeItem(LAST_ACCOUNT_KEY); } catch (_) {}
    clearMarker();
    L.setStorageAccount(null);
    lockTab("Signed out. Progress is hidden until you sign in.");
  }

  function lessonKey(course, lesson) { return course + "\u0000" + lesson; }
  function itemPrefix(lesson) { return lesson + ":"; }

  function coursePrefix() { return courseId() + ":"; }
  const SRS_PREFIX = "__srs_";
  const SRS_HISTORY_CHUNK = 40;
  const SRS_HISTORY_MAX_BYTES = 7000;

  function fnv1a(text, seed) {
    let h = seed >>> 0;
    for (const ch of String(text)) h = Math.imul(h ^ ch.codePointAt(0), 16777619) >>> 0;
    return h.toString(16).padStart(8, "0");
  }
  function srsHash(key) { return fnv1a(key, 2166136261) + fnv1a(key, 3339675911); }
  function srsRowId(key) { return SRS_PREFIX + srsHash(key); }
  function srsRows(profile) {
    const rows = {};
    const encoder = new TextEncoder();
    const prefix = coursePrefix();
    if (!prefix) return rows;
    for (const [key, modalities] of Object.entries(profile.items || {})) {
      if (!key.startsWith(prefix)) continue;
      const hash = srsHash(key);
      const id = SRS_PREFIX + hash;
      const clean = {};
      for (const [modality, state] of Object.entries(modalities || {})) {
        const copy = Object.assign({}, state);
        delete copy.history;
        clean[modality] = copy;
      }
      rows[id] = { items: { [key]: clean }, history: [] };
      const ownPrefix = "ev-" + String(profile.id) + "-";
      const itemHistory = (profile.history || []).filter((h) => h && h.itemKey === key);
      // SRS8 events belong to the device that created them.  Pre-SRS8 events
      // have no device prefix, so every device used to re-upload them.  Route
      // every legacy event (and every id-less event) to one content-addressed
      // row shared by all devices; the occurrence suffix preserves identical
      // repeats as a multiset.
      const ownHist = itemHistory.filter((h) => h.id &&
        /^ev-learner-/.test(String(h.id)) && String(h.id).startsWith(ownPrefix));
      const legacyHist = itemHistory.filter((h) => !h.id || !/^ev-learner-/.test(String(h.id)));
      // Bound each chunk by serialized bytes as well as event count.  A long
      // item key can make 40 events exceed the 8,192-byte state limit and block
      // every later save behind that row.
      let chunk = [], bytes = 0, ci = 0;
      const flushChunk = () => {
        if (!chunk.length) return;
        rows["__srs_h_" + hash + "_" + deviceId() + "_" + ci] = { items: {}, history: chunk };
        ci += 1; chunk = []; bytes = 0;
      };
      for (const h of ownHist) {
        const size = encoder.encode(JSON.stringify(h)).length + 1;
        if (chunk.length && (chunk.length >= SRS_HISTORY_CHUNK || bytes + size > SRS_HISTORY_MAX_BYTES)) flushChunk();
        chunk.push(h); bytes += size;
      }
      flushChunk();
      // Legacy events with ids are grouped into content-addressed buckets, so
      // every device computes the same small set of rows instead of uploading
      // one copy per device.  Id-less events keep one row per occurrence so the
      // server's union cannot collapse identical repeats.
      const legacyBuckets = new Map();
      for (const h of legacyHist.filter((x) => x.id)) {
        const sig = String(h.id);
        const bucket = (fnv1a(sig, 2166136261) + fnv1a(sig, 3339675911)).slice(0, 2);
        if (!legacyBuckets.has(bucket)) legacyBuckets.set(bucket, []);
        legacyBuckets.get(bucket).push(h);
      }
      for (const [bucket, events] of legacyBuckets) {
        events.sort((a, b) => String(a.id).localeCompare(String(b.id)));
        let chunk = [], bytes = 0, ci = 0;
        const flushLegacy = () => {
          if (!chunk.length) return;
          rows["__srs_h_" + hash + "_legacy_" + bucket + "_" + ci] = { items: {}, history: chunk };
          ci += 1; chunk = []; bytes = 0;
        };
        for (const h of events) {
          const size = encoder.encode(JSON.stringify(h)).length + 1;
          if (chunk.length && (chunk.length >= SRS_HISTORY_CHUNK || bytes + size > SRS_HISTORY_MAX_BYTES)) flushLegacy();
          chunk.push(h); bytes += size;
        }
        flushLegacy();
      }
      const legacySeen = new Map();
      for (const h of legacyHist.filter((x) => !x.id)) {
        const sig = JSON.stringify(h);
        const occurrence = (legacySeen.get(sig) || 0) + 1;
        legacySeen.set(sig, occurrence);
        const rowId = "__srs_h_" + hash + "_legacy_" +
          fnv1a(sig, 2166136261) + fnv1a(sig, 3339675911) + "_" + occurrence;
        rows[rowId] = { items: {}, history: [h] };
      }
    }
    return rows;
  }
  function srsRowState(profile, rowId) {
    return srsRows(profile)[rowId] || { items: {}, history: [] };
  }

  function lessonState(profile, lesson) {
    if (lesson.startsWith(SRS_PREFIX)) return srsRowState(profile, lesson);
    if (lesson === COURSE_ROW) {
      const prefix = coursePrefix();
      const items = {};
      for (const k of Object.keys(profile.items || {})) {
        if (k.startsWith(prefix)) items[k] = profile.items[k];
      }
      const history = (profile.history || []).filter((h) => h && String(h.itemKey || "").startsWith(prefix));
      return { items, history, prefs: profile.prefs || null };
    }
    const items = {};
    const prefix = itemPrefix(lesson);
    for (const k of Object.keys(profile.items || {})) {
      if (k.startsWith(prefix)) items[k] = profile.items[k];
    }
    const history = (profile.history || []).filter((h) => h && String(h.itemKey || "").startsWith(prefix));
    const c = courseOf(profile, courseId(), false);
    const lp = c && c.lessonProgress ? c.lessonProgress[lesson] : null;
    return {
      items, history, prefs: profile.prefs || null,
      lesson: lp ? { best: lp.best || null, reviewEnrolled: !!lp.reviewEnrolled } : null,
    };
  }

  function courseOf(profile, id, create) {
    let c = (profile.courses || []).find((x) => x.courseId === id);
    if (!c && create) {
      c = { courseId: id, enrolled: true, lessonProgress: {} };
      profile.courses = profile.courses || [];
      profile.courses.push(c);
    }
    if (c && !c.lessonProgress) c.lessonProgress = {};
    return c;
  }

  // True when this profile is already bound to a different signed-in account
  // in this browser.  The binding is what the old login path wrote when it
  // reused the active profile for a newly signed-in account.
  function boundToOtherAccount(profileId, key) {
    if (!profileId) return false;
    // A legacy shared-browser binding can point two account keys at the same
    // profile.  The lowest session id is the owner (the same rule migration
    // uses); only a lower id may take the profile away from this account.
    const mine = Number(key.slice((ACCOUNT_KEY + ":").length));
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (!k || k.indexOf(ACCOUNT_KEY + ":") !== 0 || k === key || localStorage.getItem(k) !== profileId) continue;
      const other = Number(k.slice((ACCOUNT_KEY + ":").length));
      if (!isFinite(mine) || !isFinite(other) || other < mine) return true;
    }
    return false;
  }

  function linkedProfile() {
    const profiles = L.loadProfiles();
    const key = accountKey();
    const id = localStorage.getItem(key);
    let p = id ? profiles.find((x) => x.id === id) : null;
    // PWA-01: a signed-in account must never inherit the profile of whoever
    // used this browser before it.  A fresh binding is created per account;
    // a stale binding from the old login path is discarded and rebound.
    if (p && session && boundToOtherAccount(p.id, key)) p = null;
    if (!p) {
      if (session) {
        p = L.newProfile(session.display_name || session.username);
        profiles.push(p);
        localStorage.setItem(key, p.id);
        L.setActive(p.id);
        suppress = true;
        try { L.saveProfiles(profiles); } finally { suppress = false; }
        return p;
      }
      p = profiles.find((x) => x.id === L.activeId()) || profiles[0];
      if (!p) {
        p = L.newProfile("Learner");
        profiles.push(p);
        L.saveProfiles(profiles);
      }
      localStorage.setItem(key, p.id);
      L.setActive(p.id);
    }
    return p;
  }

  function backupOnce(profiles) {
    if (!session) return;
    const key = BACKUP_KEY + ":" + session.id;
    if (localStorage.getItem(key)) return;
    try {
      localStorage.setItem("glon-l3-profiles-backup-" + Date.now(), JSON.stringify(profiles));
      localStorage.setItem(key, "1");
    } catch (_) {}
  }

  function localMoreAdvanced(local, row) {
    if (!local) return false;
    const lc = !!local.completed, rc = !!row.completed;
    if (lc && !rc) return true;
    if (lc === rc && (local.lastSlide || 0) > (row.last_slide || 0)) return true;
    if (!rc && (local.started || local.lastSlide > 0) && !row.started && !row.last_slide) return true;
    return false;
  }

  function applyServerRow(profile, row, historySink) {
    const c = courseOf(profile, row.course || courseId(), true);
    if (row.lesson === COURSE_ROW) {
      const prefix = coursePrefix();
      // Once per-item SRS rows exist, the legacy whole-course row must not
      // overwrite local state; the per-item rows are authoritative.
      if (Object.keys(profile.items || {}).some((k) => k.startsWith(prefix))) return false;
      profile.items = profile.items || {};
      for (const k of Object.keys(profile.items)) if (k.startsWith(prefix)) delete profile.items[k];
      if (row.state && row.state.items) Object.assign(profile.items, row.state.items);
      if (row.state && Array.isArray(row.state.history)) {
        const local = (profile.history || []).filter((h) => !h || !String(h.itemKey || "").startsWith(prefix));
        profile.history = L.mergeHistory(local, row.state.history);
      }
      return false;
    }
    if (row.lesson.startsWith(SRS_PREFIX)) {
      const items = (row.state && row.state.items) || {};
      profile.items = profile.items || {};
      for (const key of Object.keys(items)) {
        profile.items[key] = L.mergeItemState(profile.items[key], items[key]);
        for (const state of Object.values(profile.items[key] || {})) L.ensureItemHistory(state);
      }
      if (row.state && Array.isArray(row.state.history)) {
        if (historySink) {
          const arr = row.state.history;
          if (arr.some((h) => h && !h.id)) historySink.groups.push(arr);
          else historySink.ids.push(...arr);
        } else profile.history = L.mergeHistory(profile.history || [], row.state.history);
      }
      return false;
    }
    const local = c.lessonProgress[row.lesson] || null;
    const remoteLesson = (row.state && row.state.lesson) || {};
    const remote = {
      started: !!row.started,
      completed: !!row.completed,
      lastSlide: Number(row.last_slide) || 0,
      best: remoteLesson.best || null,
      reviewEnrolled: !!remoteLesson.reviewEnrolled,
    };
    c.lessonProgress[row.lesson] = L.mergeLessonProgress(local, remote);
    // Local contributed if it is ahead of the server row in any monotonic
    // field.  The merged value is what the caller uploads, never the raw local
    // copy, so a completion cannot be traded away for a longer slide.
    const localContributed = !!local && (
      (!!local.started && !remote.started) ||
      (!!local.completed && !remote.completed) ||
      ((Number(local.lastSlide) || 0) > remote.lastSlide) ||
      (!!local.best && !remote.best) ||
      (!!local.reviewEnrolled && !remote.reviewEnrolled)
    );
    if (row.state && row.state.items) {
      const prefix = itemPrefix(row.lesson);
      profile.items = profile.items || {};
      for (const k of Object.keys(profile.items)) {
        if (k.startsWith(prefix)) delete profile.items[k];
      }
      Object.assign(profile.items, row.state.items);
      for (const state of Object.values(row.state.items || {})) {
        for (const modalityState of Object.values(state || {})) L.ensureItemHistory(modalityState);
      }
      if (Array.isArray(row.state.history)) {
        if (historySink) {
          const arr = row.state.history;
          if (arr.some((h) => h && !h.id)) historySink.groups.push(arr);
          else historySink.ids.push(...arr);
        } else {
          const localHist = (profile.history || []).filter(
            (h) => !h || !String(h.itemKey || "").startsWith(prefix));
          profile.history = L.mergeHistory(localHist, row.state.history);
        }
      }
    }
    return localContributed;
  }

  async function fetchRows(course, includeHistory) {
    const rows = [];
    let after = "";
    for (;;) {
      let q = "/api/sync?after=" + encodeURIComponent(after);
      if (course) q += "&course=" + encodeURIComponent(course);
      if (includeHistory === false) q += "&history=auto";
      const d = await api(q);
      rows.push(...(d.rows || []));
      if (d.done || !d.next) break;
      after = d.next;
    }
    return rows;
  }

  async function uploadLesson(profile, course, lesson, version) {
    const c = courseOf(profile, course, false);
    const lp = (lesson === COURSE_ROW || lesson.startsWith(SRS_PREFIX)) ? null : (c && c.lessonProgress ? c.lessonProgress[lesson] : null);
    const state = lessonState(profile, lesson);
    const hasState = Object.keys(state.items).length || state.history.length;
    if (!lp && !hasState) return null;
    const fields = new URLSearchParams({
      lesson: lesson,
      course: course,
      started: (lp && lp.started) ? 1 : 0,
      completed: (lp && lp.completed) ? 1 : 0,
      slide: (lp && lp.lastSlide) || 0,
      version: version || 0
    });
    const serialized = JSON.stringify(state);
    const d = await api("/api/lesson?" + fields.toString(), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: serialized
    });
    const versions = loadJSON(versionsKey(), {});
    versions[course + "/" + lesson] = d.version;
    saveJSON(versionsKey(), versions);
    return d.version;
  }

  function quarantineSize() { try { return loadJSON(QUARANTINE_KEY, []).length; } catch (_) { return 0; } }

  function persistPending() {
    setTimeout(renderBadge, 0);
    // Pending rows are shared by every tab of this account.  Merge with the
    // stored queue so a tab that loaded an older copy (or a second tab that
    // signs out) cannot erase progress another tab has not synced yet.
    const merged = new Set();
    try { for (const key of JSON.parse(localStorage.getItem(pendingKey())) || []) merged.add(key); } catch (_) {}
    for (const key of pending) merged.add(key);
    for (const key of pendingRemoved) merged.delete(key);
    try { localStorage.setItem(pendingKey(), JSON.stringify([...merged])); } catch (_) {}
  }
  function removePending(key) { pending.delete(key); pendingRemoved.add(key); }

  function profileFrom(profiles) {
    const id = localStorage.getItem(accountKey());
    let p = profiles.find((x) => x.id === id);
    if (!p) {
      p = profiles.find((x) => x.id === L.activeId()) || profiles[0];
      if (!p) {
        p = L.newProfile((session && (session.display_name || session.username)) || "Learner");
        profiles.push(p);
        L.saveProfiles(profiles);
      }
      localStorage.setItem(accountKey(), p.id);
      L.setActive(p.id);
    }
    return p;
  }

  function signatureFor(profile, key) {
    const parts = String(key).split("\u0000");
    const course = parts[0], lesson = parts[1];
    if (!lesson) return "";
    if (lesson.startsWith(SRS_PREFIX)) {
      return JSON.stringify({ lp: null, state: srsRowState(profile, lesson) });
    }
    const c = courseOf(profile, course, false);
    const lp = c && c.lessonProgress ? c.lessonProgress[lesson] : null;
    return JSON.stringify({ lp: lp || null, state: lessonState(profile, lesson) });
  }

  // Fetch every page first, then reload the profile.  The await is the only
  // suspension point; merging and saving are synchronous afterwards, so a save
  // made by the app while the fetch was in flight is included rather than
  // overwritten by a stale profile object.
  async function fetchAndMerge(uploadLocal) {
    if (!session || locked || mustChangeSession()) return null;
    if (!(await verifyAccount())) return null;
    linkedProfile();
    const course = courseId();
    const preProfiles = L.loadProfiles();
    const preId = localStorage.getItem(accountKey());
    const pre = preProfiles.find((p) => p.id === preId) || preProfiles[0];
    const includeHistory = !!((pre && (pre.history || []).length) || pending.size);
    const rows = await fetchRows(course, includeHistory);
    const profiles = L.loadProfiles();
    const profile = profileFrom(profiles);
    if (!profile) throw new Error("could not create a local profile");
    backupOnce(profiles);
    const versions = loadJSON(versionsKey(), {});
    const seen = new Set();
    const localAdvanced = new Set();
    const historySink = { groups: [], ids: [] };
    const hadHistory = (profile.history || []).length > 0;
    const oldIds = new Set((profile.history || []).map((h) => h && h.id).filter(Boolean));
    for (const row of rows) {
      const rcourse = row.course || course;
      if (rcourse !== course) continue;
      seen.add(row.lesson);
      versions[rcourse + "/" + row.lesson] = row.version;
      if (applyServerRow(profile, row, historySink)) localAdvanced.add(row.lesson);
    }
    if (historySink.ids.length) profile.history = L.mergeHistory(profile.history || [], historySink.ids);
    for (const group of historySink.groups) profile.history = L.mergeHistory(profile.history || [], group);
    // Replay only items whose event union gained new events and that already
    // had local state.  A fresh restore trusts the materialised item rows; it
    // must not replay thousands of historical events (scheduler exhaustion).
    const dirty = new Set();
    const incoming = historySink.ids.concat(...historySink.groups);
    for (const h of incoming) {
      if (!h || typeof h.itemKey !== "string" || typeof h.modality !== "string") continue;
      if (hadHistory && !oldIds.has(h.id) && profile.items && profile.items[h.itemKey]) {
        dirty.add(h.itemKey + "\u0000" + h.modality);
      }
    }
    const schedulerVersion = (profile.prefs && profile.prefs.schedulerVersion) || 1;
    if (dirty.size && schedulerVersion >= 2) {
      try { L.rebuildItemStates(profile, window.__schedule, dirty); }
      catch (e) { debug.lastError = "rebuild: " + (e && e.message ? e.message : e); }
    }
    L.ensureItemHistories(profile);
    const uploads = [];
    if (uploadLocal) {
      const c = courseOf(profile, course, true);
      for (const lesson of Object.keys(c.lessonProgress || {})) {
        const key = lessonKey(course, lesson);
        if (pending.has(key) || localAdvanced.has(lesson) || !seen.has(lesson)) {
          uploads.push([course, lesson, versions[course + "/" + lesson] || 0]);
        }
      }
      for (const rowId of Object.keys(srsRows(profile))) {
        const key = lessonKey(course, rowId);
        if (pending.has(key) || !seen.has(rowId)) {
          uploads.push([course, rowId, versions[course + "/" + rowId] || 0]);
        }
      }
    }
    saveJSON(versionsKey(), versions);
    suppress = true;
    try { L.saveProfile(profile); } finally { suppress = false; }
    previous = snapshot(profiles, profile);
    L.notifyStateChanged();
    for (const [rcourse, lesson] of uploads) { const key = lessonKey(rcourse, lesson); pending.add(key); pendingRemoved.delete(key); }
    persistPending();
    debug.lastSeen = [...seen].slice(0, 4);
    debug.lastUploads = uploads.map((u) => u[1]).slice(0, 4);
    return { profiles, profile, uploads };
  }

  // One row upload with conflict resolution.  A 409 is never resolved by
  // reloading or by replacing server state with this device's copy: the client
  // re-fetches, merges event history and lesson progress, then retries against
  // the new version.  The server's compare-and-swap remains the atomic
  // acceptance point for every row.
  async function uploadOne(profile, course, lesson, version) {
    let lastError = null;
    for (let attempt = 0; attempt <= CONFLICT_RETRIES; attempt++) {
      try {
        const v = await uploadLesson(profile, course, lesson, version);
        debug.uploads += 1;
        debug.lastUploaded = { course, lesson, version: v, attempt };
        return { version: v, profile };
      } catch (e) {
        if (e.status !== 409) throw e;
        debug.conflicts += 1;
        lastError = e;
        if (attempt === CONFLICT_RETRIES) break;
        const merged = await fetchAndMerge(false);
        if (!merged) throw e;
        profile = merged.profile;
        version = loadJSON(versionsKey(), {})[course + "/" + lesson] || 0;
        debug.retries += 1;
        await new Promise((r) => setTimeout(r, 50 * (attempt + 1)));
      }
    }
    throw lastError || new Error("sync conflict could not be resolved");
  }

  async function pullMerge(uploadLocal) {
    const merged = await fetchAndMerge(uploadLocal);
    if (!merged) return;
    let profile = merged.profile;
    if (uploadLocal) {
      for (const [course, lesson, version] of merged.uploads) {
        const key = lessonKey(course, lesson);
        const gen = generationOf(key);
        try {
          const result = await uploadOne(profile, course, lesson, version);
          profile = result.profile;
          if (generationOf(key) === gen) {
            removePending(key);
            persistPending();
            previous.set(key, signatureFor(profile, key));
          }
        } catch (e) {
          debug.lastError = String(e.message || e);
          if (e.status === 400 || e.status === 413) {
            // Permanent validation failure: quarantine the row so later rows
            // are not blocked, and keep it visible for recovery/export.
            removePending(key);
            persistPending();
            const q = loadJSON(QUARANTINE_KEY, []);
            q.push({ key, error: String(e.message || e), at: new Date().toISOString() });
            saveJSON(QUARANTINE_KEY, q.slice(-20));
            setStatus("A rejected save was quarantined; other changes continue.");
            continue;
          }
          setStatus("Cloud save pending — " + pending.size + " change" + (pending.size === 1 ? "" : "s") + " will retry.");
          break;
        }
      }
    }
    return profile;
  }

  function snapshot(profiles, profile) {
    const map = new Map();
    if (!profile) return map;
    const course = courseId();
    if (!course) return map;
    const c = courseOf(profile, course, false);
    const lessons = new Set(Object.keys((c && c.lessonProgress) || {}));
    for (const k of Object.keys(profile.items || {})) {
      if (String(k).startsWith(coursePrefix())) continue;
      const i = k.indexOf(":");
      if (i > 0) lessons.add(k.slice(0, i));
    }
    for (const lesson of lessons) {
      const lp = c && c.lessonProgress ? c.lessonProgress[lesson] : null;
      map.set(lessonKey(course, lesson), JSON.stringify({
        lp: lp || null,
        state: lessonState(profile, lesson)
      }));
    }
    for (const [rowId, state] of Object.entries(srsRows(profile))) {
      map.set(lessonKey(course, rowId), JSON.stringify({ lp: null, state }));
    }
    return map;
  }

  function queueChanges(profiles) {
    if (!session || locked || suppress || mustChangeSession() || !courseId() || editionMismatch()) return;
    const profile = linkedProfile();
    const currentMap = snapshot(profiles, profile);
    for (const [key, sig] of currentMap) {
      if (previous.get(key) !== sig) {
        pending.add(key);
        pendingRemoved.delete(key);
        bumpGeneration(key);
      }
    }
    for (const key of previous.keys()) {
      if (!currentMap.has(key)) {
        pending.add(key);
        pendingRemoved.delete(key);
        bumpGeneration(key);
      }
    }
    previous = currentMap;
    persistPending();
    if (!pending.size) return;
    // L1/SRS8: pending must be visible immediately, not only once flush starts.
    setStatus(`Cloud save pending — ${pending.size} change${pending.size === 1 ? "" : "s"} queued.`);
    clearTimeout(timer);
    timer = setTimeout(flush, DEBOUNCE_MS);
  }

  async function flush() {
    if (!session || locked || mustChangeSession()) return;
    if (!courseId() || editionMismatch()) { renderUI(); return; }
    if (!(await verifyAccount())) return;
    if (!courseId() || editionMismatch()) { renderUI(); return; }
    const keys = activePendingKeys();
    const preservedAtStart = preservedPendingKeys().length;
    if (!keys.length) {
      setStatus(preservedAtStart
        ? `Synced current course. ${preservedAtStart} previous-course change${preservedAtStart === 1 ? "" : "s"} kept on this device.`
        : (quarantineSize() ? "Cloud: " + quarantineSize() + " rejected save(s) quarantined." : "Synced."));
      return;
    }
    if (flushing) { flushAgain = true; return; }
    flushing = true;
    flushAgain = false;
    setStatus("Syncing…");
    let madeProgress = false;
    let failed = false;
    try {
      for (const key of keys) {
        if (!session || locked || mustChangeSession()) break;
        const parts = key.split("\u0000");
        const course = parts[0], lesson = parts[1];
        if (!lesson) { removePending(key); persistPending(); continue; }
        if (course !== courseId()) continue;
        const gen = generationOf(key);
        try {
          // Reload before every row so a save made during the previous await is
          // uploaded rather than overwritten by this loop's older snapshot.
          const profiles = L.loadProfiles();
          let profile = profileFrom(profiles);
          const version = loadJSON(versionsKey(), {})[course + "/" + lesson] || 0;
          const result = await uploadOne(profile, course, lesson, version);
          profile = result.profile;
          if (generationOf(key) === gen) {
            removePending(key);
            persistPending();
            previous.set(key, signatureFor(profile, key));
          }
          madeProgress = true;
        } catch (e) {
          failed = true;
          debug.lastError = String(e.message || e);
          if (e.status === 400 || e.status === 413) {
            removePending(key);
            persistPending();
            const q = loadJSON(QUARANTINE_KEY, []);
            q.push({ key, error: String(e.message || e), at: new Date().toISOString() });
            saveJSON(QUARANTINE_KEY, q.slice(-20));
            setStatus("A rejected save was quarantined; other changes continue.");
            continue;
          }
          if (e.status === 403) {
            if (locked) break;
            if (e.enrolmentForbidden) {
              await verifyAccount(true);
              if (!access().signedIn || !courseId() || editionMismatch()) {
                const kept = pending.size;
                setStatus(badgeState().where + (kept ? ` ${kept} change${kept === 1 ? "" : "s"} kept on this device.` : ""));
                break;
              }
              if (course !== courseId()) {
                setStatus("Class changed; previous-course changes kept on this device.");
                break;
              }
              setStatus("Save rejected for the current class; change kept on this device. " + e.message);
              break;
            }
            lockTab("This tab is signed in as a different student. Sign in again to continue.");
            break;
          }
          if (e.status === 409) {
            setStatus("Sync conflict — changes kept; retrying.");
          } else {
            setStatus("Cloud save pending (will retry): " + e.message);
          }
          break;
        }
      }
      const activeLeft = activePendingKeys().length;
      const preservedLeft = preservedPendingKeys().length;
      if (!activeLeft) {
        if (!preservedLeft && !quarantineSize()) {
          retryMs = 1000;
          setStatus("Synced.");
        } else if (quarantineSize()) {
          retryMs = 1000;
          setStatus("Cloud: " + quarantineSize() + " rejected save(s) quarantined; other changes synced.");
        } else {
          retryMs = 1000;
          setStatus(`Synced current course. ${preservedLeft} previous-course change${preservedLeft === 1 ? "" : "s"} kept on this device.`);
        }
      } else if (quarantineSize()) {
        setStatus("Cloud: " + quarantineSize() + " rejected save(s) quarantined; other changes pending.");
      } else {
        setStatus(`Cloud save pending — ${activeLeft} change${activeLeft === 1 ? "" : "s"} will retry.`);
      }
    } finally {
      flushing = false;
      if (activePendingKeys().length) {
        clearTimeout(timer);
        const delay = madeProgress && !failed ? 50 : retryMs;
        if (!madeProgress || failed) retryMs = Math.min(30000, retryMs * 2);
        timer = setTimeout(flush, delay);
      }
      if (flushAgain) {
        flushAgain = false;
        if (activePendingKeys().length) setTimeout(flush, 0);
      }
    }
  }

  async function syncNow() {
    if (!session || locked || mustChangeSession()) return;
    if (!courseId() || editionMismatch()) { renderUI(); return; }
    if (session.offline) {
      const resumed = await resumeOnline();
      if (!resumed) {
        if (!offline && !access().signedIn) { renderUI(); return; }
        setStatus("Still offline. Saved changes will sync when the connection returns.");
        return;
      }
    }
    if (!(await verifyAccount())) return;
    if (!courseId() || editionMismatch()) { renderUI(); return; }
    setStatus("Syncing…");
    try {
      await pullMerge(true);
    } catch (e) {
      if (e && e.enrolmentForbidden) {
        await verifyAccount(true);
        renderUI();
        return;
      }
      throw e;
    }
    await flush();
    const activeLeft = activePendingKeys().length;
    const preservedLeft = preservedPendingKeys().length;
    if (!activeLeft && !quarantineSize()) {
      setStatus(preservedLeft
        ? `Synced current course. ${preservedLeft} previous-course change${preservedLeft === 1 ? "" : "s"} kept on this device.`
        : "Synced.");
    }
  }

  function showBlockedMain(message) {
    setTimeout(() => {
      try {
        if (!session || access().signedIn) return;
        const main = document.getElementById("main-panel");
        if (!main) return;
        main.innerHTML = "";
        const note = document.createElement("div");
        note.className = "locked-note";
        const h = document.createElement("h2");
        h.textContent = !authorisedCourses().length ? "No class assigned" : "Class edition";
        const p = document.createElement("p");
        p.textContent = message;
        note.append(h, p);
        main.append(note);
        setStatus(message);
      } catch (_) {}
    }, 60);
  }

  async function start() {
    ensureUI();
    try {
      await checkSession();
      if (locked) { renderUI(); return; }
      if (!session) {
        accessWasBlocked = false;
        // ensureUI() already rendered the login form; update its status in
        // place so a student typing during the session check is not wiped.
        setStatus("Sign in to study. Progress is hidden until you sign in.");
        window.dispatchEvent(new CustomEvent("glon-account-ready"));
        return;
      }
      if (mustChangeSession()) {
        setStatus("Password change required before studying.");
        renderUI();
        window.dispatchEvent(new CustomEvent("glon-account-locked", { detail: { reason: "You are signed in. Change your temporary password before studying." } }));
        return;
      }
      if (!authorisedCourses().length) {
        const reason = "No class assigned. Ask your teacher to add you to a class.";
        accessWasBlocked = true;
        setStatus(reason);
        renderUI();
        window.dispatchEvent(new CustomEvent("glon-account-locked", { detail: { reason } }));
        showBlockedMain(reason);
        return;
      }
      if (editionMismatch()) {
        const list = authorisedCourses();
        const e = primaryEnrolment() || list[0];
        // GL-LANG-PWA-01: the installed app has no address bar, so open the class edition.
        if (e && e.editionPath && installedApp() && location.pathname.indexOf(e.editionPath) !== 0) {
          location.replace(e.editionPath);
          return;
        }
        const reason = list.length > 1
          ? "Authorised course editions: " + list.map((c) => (c.courseTitle || c.courseId) + (c.editionPath ? " (" + c.editionPath + ")" : "")).join(", ") + "."
          : "Your class is assigned to " + (e.courseTitle || e.courseId) + ". Open " + (e.editionPath || "your class edition") + ".";
        accessWasBlocked = true;
        setStatus(reason);
        renderUI();
        window.dispatchEvent(new CustomEvent("glon-account-locked", { detail: { reason } }));
        showBlockedMain(reason);
        return;
      }
      await pullMerge(true);
      accessWasBlocked = false;
      const activeCount = activePendingKeys().length;
      const preservedCount = preservedPendingKeys().length;
      setStatus(activeCount ? "Cloud progress loaded; pending changes queued." :
        (quarantineSize() ? "Cloud: " + quarantineSize() + " rejected save(s) quarantined." :
          (preservedCount ? `Cloud progress loaded. ${preservedCount} previous-course change${preservedCount === 1 ? "" : "s"} kept on this device.` : "Cloud progress loaded.")));
      if (activeCount) { retryMs = 1000; setTimeout(flush, 200); }
      renderUI();
    } catch (e) {
      if (offline) {
        setStatus(lastAccount() ? "Offline. Unlock your saved progress to continue." : "Offline. Connect to the internet to sign in.");
        renderUI();
        window.dispatchEvent(new CustomEvent("glon-account-ready"));
        return;
      }
      if (e && e.enrolmentForbidden) {
        await verifyAccount(true);
        renderUI();
        return;
      }
      setStatus("Cloud: " + e.message);
      if (activePendingKeys().length) { retryMs = 1000; setTimeout(flush, 1500); }
      renderUI();
    }
  }

  const originalSave = L.saveProfiles;
  L.saveProfiles = function (profiles) {
    originalSave(profiles);
    queueChanges(profiles);
  };
  const originalSaveOne = L.saveProfile;
  L.saveProfile = function (profile) {
    originalSaveOne(profile);
    queueChanges([profile]);
  };

  window.addEventListener("storage", (e) => {
    if (e.key !== SESSION_MARKER_KEY || locked || !boundAccountId) return;
    let marker = null;
    try { marker = JSON.parse(e.newValue || "null"); } catch (_) { marker = null; }
    if (!marker || String(marker.id) !== boundAccountId) {
      lockTab("Another student signed in on this device. Sign in again to continue.");
    }
  });
  function revalidate() {
    if (locked || !session || session.offline) return;
    verifyAccount().catch(() => {});
  }
  window.addEventListener("focus", revalidate);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) revalidate(); });
  window.addEventListener("online", () => {
    resumeOnline().then((ok) => { if (ok) flush().catch(() => {}); }).catch(() => {});
  });

  window.Cloud = {
    start, pullMerge, flush, syncNow, login: null, logout, access,
    pendingCount: () => pending.size,
    activePendingCount: () => activePendingKeys().length,
    preservedPendingCount: () => preservedPendingKeys().length,
    quarantineCount: () => loadJSON(QUARANTINE_KEY, []).length,
    pendingKeys: () => [...pending],
    status: () => statusText,
    debug,
  };
})();

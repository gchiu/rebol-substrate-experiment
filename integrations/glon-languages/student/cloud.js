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
  const VERSIONS_KEY = "glon-cloud-versions-v1";
  const BACKUP_KEY = "glon-cloud-backup-v1";
  const PAGE_LESSON_LIMIT = 8;
  const DEBOUNCE_MS = 600;

  let session = null;
  let csrf = "";
  let timer = null;
  let pending = new Set();       // "courseId\u0000lessonId"
  let previous = new Map();      // lesson key -> signature
  let flushing = false;
  let suppress = false;
  let statusText = "";
  let ui = null;

  const courseId = () => window.__GLON_COURSE_ID || "cantonese-foundations";
  const loadJSON = (key, fallback) => {
    try { return JSON.parse(localStorage.getItem(key)) || fallback; }
    catch (_) { return fallback; }
  };
  const saveJSON = (key, value) => localStorage.setItem(key, JSON.stringify(value));

  function setStatus(text) {
    statusText = text;
    const el = ui && ui.querySelector(".cloud-status");
    if (el) el.textContent = text;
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
      const err = new Error((data && data.error) || ("HTTP " + r.status));
      err.status = r.status;
      throw err;
    }
    return data;
  }

  async function checkSession() {
    const d = await api("/api/session");
    if (d && d.student) {
      session = d.student;
      csrf = d.csrf || "";
    } else {
      session = null;
      csrf = "";
    }
  }

  function ensureUI() {
    if (ui) return ui;
    ui = document.createElement("div");
    ui.id = "cloud-ui";
    ui.style.cssText = [
      "position:fixed", "right:1rem", "bottom:1rem", "z-index:9999",
      "background:#fff", "border:1px solid #c9d2e2", "border-radius:.5rem",
      "padding:.7rem", "box-shadow:0 6px 20px rgba(23,32,51,.14)",
      "font:14px/1.35 system-ui,sans-serif", "color:#172033", "max-width:22rem"
    ].join(";");
    document.body.append(ui);
    renderUI();
    return ui;
  }

  // Pilot requirement: students are told what the teacher can review.
  const TEACHER_NOTICE = "Your teacher can see your individual progress: your name, which lessons you have started and completed, and when you last studied. Your saved progress is stored on the class server and included in the teacher\u2019s backups.";

  function renderUI() {
    if (!ui) return;
    if (session) {
      ui.innerHTML = "";
      const row = document.createElement("div");
      row.style.cssText = "display:flex;gap:.5rem;align-items:center;justify-content:space-between";
      const who = document.createElement("strong");
      who.textContent = "Cloud: " + (session.display_name || session.username);
      const actions = document.createElement("span");
      const sync = document.createElement("button");
      sync.textContent = "Sync";
      sync.onclick = () => { pullMerge(true).then(() => setStatus("Synced.")).catch((e) => setStatus(e.message)); };
      const out = document.createElement("button");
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
      ui.append(row, status, notice);
    } else {
      ui.innerHTML = "";
      const title = document.createElement("div");
      title.innerHTML = "<strong>Cloud account</strong><div style='color:#5d6b82;font-size:.85rem'>Sign in to restore progress on another device.</div>";
      const notice = document.createElement("div");
      notice.className = "cloud-notice";
      notice.style.cssText = "color:#5d6b82;font-size:.8rem;margin-top:.25rem";
      notice.textContent = TEACHER_NOTICE;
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
        setStatus("Signing in…");
        try {
          const body = new URLSearchParams({ username: user.value, password: pass.value });
          const d = await api("/api/login", {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: body.toString()
          });
          session = d.student; csrf = d.csrf;
          await pullMerge(true);
          location.reload();
        } catch (err) { setStatus(err.message); }
      };
      const status = document.createElement("div");
      status.className = "cloud-status";
      status.style.cssText = "color:#5d6b82;font-size:.85rem;margin-top:.35rem";
      status.textContent = statusText;
      ui.append(title, form, status);
    }
  }

  async function logout() {
    try {
      await api("/api/logout", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: ""
      });
    } catch (_) {}
    session = null; csrf = "";
    setStatus("Signed out. Local progress remains on this device.");
    renderUI();
  }

  function lessonKey(course, lesson) { return course + "\u0000" + lesson; }
  function itemPrefix(lesson) { return lesson + ":"; }

  function lessonState(profile, lesson) {
    const items = {};
    const prefix = itemPrefix(lesson);
    for (const k of Object.keys(profile.items || {})) {
      if (k.startsWith(prefix)) items[k] = profile.items[k];
    }
    const history = (profile.history || []).filter((h) => h && String(h.itemKey || "").startsWith(prefix));
    return { items, history, prefs: profile.prefs || null };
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

  function linkedProfile() {
    const profiles = L.loadProfiles();
    const id = localStorage.getItem(ACCOUNT_KEY);
    let p = profiles.find((x) => x.id === id);
    if (!p) {
      p = profiles.find((x) => x.id === L.activeId()) || profiles[0];
      if (!p) {
        p = L.newProfile((session && (session.display_name || session.username)) || "Learner");
        profiles.push(p);
        L.saveProfiles(profiles);
      }
      localStorage.setItem(ACCOUNT_KEY, p.id);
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
      setStatus("Local learner profiles backed up before first cloud merge.");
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

  function applyServerRow(profile, row) {
    const c = courseOf(profile, row.course || courseId(), true);
    const local = c.lessonProgress[row.lesson];
    if (localMoreAdvanced(local, row)) return false; // keep local, upload it
    c.lessonProgress[row.lesson] = Object.assign({}, local || {}, {
      started: !!row.started,
      completed: !!row.completed,
      lastSlide: row.last_slide || 0,
      best: (local && local.best) || null,
      reviewEnrolled: !!(local && local.reviewEnrolled)
    });
    if (row.state && row.state.items) {
      const prefix = itemPrefix(row.lesson);
      profile.items = profile.items || {};
      for (const k of Object.keys(profile.items)) {
        if (k.startsWith(prefix)) delete profile.items[k];
      }
      Object.assign(profile.items, row.state.items);
      if (Array.isArray(row.state.history)) {
        profile.history = (profile.history || []).filter(
          (h) => !h || !String(h.itemKey || "").startsWith(prefix));
        profile.history.push(...row.state.history);
      }
    }
    return true;
  }

  async function fetchRows(course) {
    const rows = [];
    let after = "";
    for (;;) {
      let q = "/api/sync?after=" + encodeURIComponent(after);
      if (course) q += "&course=" + encodeURIComponent(course);
      const d = await api(q);
      rows.push(...(d.rows || []));
      if (d.done || !d.next) break;
      after = d.next;
    }
    return rows;
  }

  async function uploadLesson(profile, course, lesson, version) {
    const c = courseOf(profile, course, false);
    const lp = c && c.lessonProgress ? c.lessonProgress[lesson] : null;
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
    const d = await api("/api/lesson?" + fields.toString(), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state)
    });
    const versions = loadJSON(VERSIONS_KEY, {});
    versions[course + "/" + lesson] = d.version;
    saveJSON(VERSIONS_KEY, versions);
    return d.version;
  }

  async function pullMerge(uploadLocal) {
    if (!session) return;
    linkedProfile();
    const profiles = L.loadProfiles();
    const profileId = localStorage.getItem(ACCOUNT_KEY);
    const profile = profiles.find((p) => p.id === profileId) || profiles[0];
    if (!profile) throw new Error("could not create a local profile");
    backupOnce(profiles);
    const course = courseId();
    const rows = await fetchRows(course);
    const versions = loadJSON(VERSIONS_KEY, {});
    const seen = new Set();
    const uploads = [];
    for (const row of rows) {
      const rcourse = row.course || course;
      if (rcourse !== course) continue;
      seen.add(row.lesson);
      versions[rcourse + "/" + row.lesson] = row.version;
      const keepLocal = !applyServerRow(profile, row);
      if (keepLocal && uploadLocal) uploads.push([rcourse, row.lesson, row.version]);
    }
    if (uploadLocal) {
      const c = courseOf(profile, course, true);
      for (const lesson of Object.keys(c.lessonProgress || {})) {
        if (!seen.has(lesson)) uploads.push([course, lesson, 0]);
      }
    }
    saveJSON(VERSIONS_KEY, versions);
    suppress = true;
    try { L.saveProfiles(profiles); } finally { suppress = false; }
    previous = snapshot(profiles, profile);
    for (const [rcourse, lesson, version] of uploads) {
      try { await uploadLesson(profile, rcourse, lesson, version); }
      catch (e) {
        if (e.status === 409) {
          setStatus("Progress changed elsewhere; reloading.");
          setTimeout(() => location.reload(), 800);
          return;
        }
        throw e;
      }
    }
  }

  function snapshot(profiles, profile) {
    const map = new Map();
    if (!profile) return map;
    const course = courseId();
    const c = courseOf(profile, course, false);
    const lessons = new Set(Object.keys((c && c.lessonProgress) || {}));
    for (const k of Object.keys(profile.items || {})) {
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
    return map;
  }

  function queueChanges(profiles) {
    if (!session || suppress) return;
    const profile = linkedProfile();
    const currentMap = snapshot(profiles, profile);
    const course = courseId();
    for (const [key, sig] of currentMap) {
      if (previous.get(key) !== sig) pending.add(key);
    }
    for (const key of previous.keys()) {
      if (!currentMap.has(key)) pending.add(key);
    }
    previous = currentMap;
    if (!pending.size) return;
    clearTimeout(timer);
    timer = setTimeout(flush, DEBOUNCE_MS);
  }

  async function flush() {
    if (!session || flushing || !pending.size) return;
    flushing = true;
    const keys = Array.from(pending);
    pending.clear();
    try {
      const profiles = L.loadProfiles();
      const profile = linkedProfile();
      const versions = loadJSON(VERSIONS_KEY, {});
      for (const key of keys) {
        const [course, lesson] = key.split("\u0000");
        if (!lesson) continue;
        try {
          await uploadLesson(profile, course, lesson, versions[course + "/" + lesson] || 0);
        } catch (e) {
          if (e.status === 409) {
            setStatus("Progress changed elsewhere; reloading.");
            setTimeout(() => location.reload(), 800);
            return;
          }
          setStatus("Cloud save failed: " + e.message);
        }
      }
      setStatus("Synced.");
    } finally {
      flushing = false;
      if (pending.size) setTimeout(flush, DEBOUNCE_MS);
    }
  }

  async function start() {
    ensureUI();
    try {
      await checkSession();
      if (!session) {
        setStatus("Local progress only. Sign in to sync.");
        renderUI();
        return;
      }
      await pullMerge(true);
      setStatus("Cloud progress loaded.");
      renderUI();
    } catch (e) {
      setStatus("Cloud: " + e.message);
      renderUI();
    }
  }

  const originalSave = L.saveProfiles;
  L.saveProfiles = function (profiles) {
    originalSave(profiles);
    queueChanges(profiles);
  };

  window.Cloud = { start, pullMerge, flush, login: null, logout };
})();

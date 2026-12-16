// GL-L3 learner profiles + review model. Local-only (not a security boundary).
// Curriculum, media and progress are logically separate. Progress references
// stable curriculum ids only (never duplicated curriculum text).
"use strict";

const PROFILE_KEY = "glon-l3-profiles-v1";
const STORAGE_SCOPE_KEY = "glon-l3-storage-v2";
const GUEST_SCOPE = "guest";
const SCHEDULER_VERSION = 2;
const ACTIVE_KEY = "glon-l3-active-v1";
const DAY_MS = 86400000;

// Local storage is scoped to the signed-in account.  The signed-out and
// unbound "guest" scope is kept so migrated progress is not destroyed, but the
// classroom does not display it.
let storageAccount = null;
function setStorageAccount(id) {
  storageAccount = id == null || id === "" ? null : String(id);
  ensureMigrated();
}
function accountScope() { return storageAccount || GUEST_SCOPE; }
function profilesKey() { return PROFILE_KEY + ":" + accountScope(); }
function activeKey() { return ACTIVE_KEY + ":" + accountScope(); }

// One-time split of the old single profile array into per-account arrays.
// A profile bound to more than one session (the old shared-browser bug) is
// assigned to the lowest session id; the other account will create its own
// profile on its next sign-in.  Unbound profiles go to the guest scope, which
// is preserved but hidden while signed out.
function migrateLegacyProfiles() {
  try {
    if (localStorage.getItem(STORAGE_SCOPE_KEY) === "1") return;
    let legacy = [];
    try { legacy = JSON.parse(localStorage.getItem(PROFILE_KEY)) || []; } catch (_) { legacy = []; }
    if (Array.isArray(legacy) && legacy.length) {
      const bindings = new Map();
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (!key || key.indexOf("glon-cloud-profile-v1:") !== 0) continue;
        const sid = key.slice("glon-cloud-profile-v1:".length);
        const pid = localStorage.getItem(key);
        if (!sid || !pid) continue;
        if (!bindings.has(pid)) bindings.set(pid, []);
        bindings.get(pid).push(sid);
      }
      const targets = new Map();
      const add = (key, profile) => {
        const list = targets.get(key) || [];
        if (!list.some((p) => p.id === profile.id)) list.push(profile);
        targets.set(key, list);
      };
      for (const profile of legacy) {
        if (!profile || !profile.id) continue;
        const sids = (bindings.get(profile.id) || []).slice().sort((a, b) => Number(a) - Number(b));
        add(PROFILE_KEY + ":" + (sids[0] || GUEST_SCOPE), profile);
      }
      for (const [key, list] of targets) {
        let existing = [];
        try { existing = JSON.parse(localStorage.getItem(key)) || []; } catch (_) { existing = []; }
        if (!Array.isArray(existing)) existing = [];
        const merged = existing.slice();
        for (const profile of list) {
          const at = merged.findIndex((p) => p.id === profile.id);
          if (at >= 0) merged[at] = profile; else merged.push(profile);
        }
        localStorage.setItem(key, JSON.stringify(merged));
      }
      const oldActive = localStorage.getItem(ACTIVE_KEY);
      if (oldActive) {
        for (const [key, list] of targets) {
          if (list.some((p) => p.id === oldActive)) {
            const scope = key.slice(PROFILE_KEY.length + 1);
            localStorage.setItem(ACTIVE_KEY + ":" + scope, oldActive);
            break;
          }
        }
      }
      localStorage.removeItem(PROFILE_KEY);
      localStorage.removeItem(ACTIVE_KEY);
    }
    localStorage.setItem(STORAGE_SCOPE_KEY, "1");
  } catch (_) {
    // Keep the legacy copy if a write failed; the next load retries.
  }
}
function ensureMigrated() { migrateLegacyProfiles(); }

// A review item's per-modality state: {interval, ease100, reps, due, lapses, history:[]}
function newItemState(now) {
  return { interval: 0, ease100: 250, reps: 0, due: now, lapses: 0, history: [] };
}

// Stable identity for a review event.  The id travels with the event through
// local storage and the cloud history chunks, so a retransmitted event stays
// idempotent while two legitimate reviews with the same rating and day remain
// distinct.
let eventSeq = 0;
function newEventId(prefix) {
  const p = prefix ? String(prefix).replace(/[^a-zA-Z0-9-]/g, "") + "-" : "";
  if (typeof crypto !== "undefined" && crypto.randomUUID) return "ev-" + p + crypto.randomUUID();
  eventSeq += 1;
  return "ev-" + p + Date.now().toString(36) + "-" + eventSeq.toString(36) + "-" +
    Math.random().toString(36).slice(2, 10);
}

// Merge history arrays without collapsing repeated legitimate reviews.
// Events with an id are unique by id.  Legacy events without an id are merged
// as a multiset: the maximum occurrence count in either copy survives, which
// preserves repeated legacy events and makes an identical retransmission
// idempotent.
function mergeHistory(a, b) {
  const left = Array.isArray(a) ? a : [];
  const right = Array.isArray(b) ? b : [];
  const countLegacy = (list) => {
    const counts = new Map();
    for (const h of list) {
      if (!h || (typeof h.id === "string" && h.id)) continue;
      const key = JSON.stringify(h);
      counts.set(key, (counts.get(key) || 0) + 1);
    }
    return counts;
  };
  const leftCounts = countLegacy(left);
  const rightCounts = countLegacy(right);
  const limit = (key) => Math.max(leftCounts.get(key) || 0, rightCounts.get(key) || 0);
  const emitted = new Map();
  const ids = new Set();
  const out = [];
  const push = (h) => {
    if (!h) return;
    if (typeof h.id === "string" && h.id) {
      if (ids.has(h.id)) return;
      ids.add(h.id);
      out.push(h);
      return;
    }
    const key = JSON.stringify(h);
    const n = emitted.get(key) || 0;
    if (n >= limit(key)) return;
    emitted.set(key, n + 1);
    out.push(h);
  };
  for (const h of left) push(h);
  for (const h of right) push(h);
  return out;
}

// Restored server item states intentionally omit history (history is stored
// once in bounded profile.history chunks).  The grading path still expects an
// array, so restore the empty per-item contract without re-uploading history.
function ensureItemHistory(state) {
  if (!state || typeof state !== "object") return state;
  if (!Array.isArray(state.history)) state.history = [];
  return state;
}

function notifyStateChanged() {
  if (typeof window !== "undefined" && typeof window.dispatchEvent === "function" && typeof CustomEvent !== "undefined") {
    window.dispatchEvent(new CustomEvent("glon-state-changed"));
  }
}

function ensureItemHistories(profile) {
  for (const modalities of Object.values((profile && profile.items) || {})) {
    for (const state of Object.values(modalities || {})) ensureItemHistory(state);
  }
}

// Deterministic merge for two copies of the same SRS item state.  The higher
// practice rank wins; history is unioned by event id.  This is a fallback for
// items that have no replayable events (legacy records).  Items with events are
// rebuilt from the merged event list by rebuildItemStates instead.
function stateRank(state) {
  const s = state || {};
  return [Number(s.reps) || 0, Number(s.interval) || 0, Number(s.lapses) || 0, Number(s.due) || 0];
}
function mergeModalityState(a, b) {
  if (!a) return b;
  if (!b) return a;
  const ra = stateRank(a), rb = stateRank(b);
  let pick = a, other = b;
  for (let i = 0; i < ra.length; i++) {
    if (rb[i] !== ra[i]) {
      if (rb[i] > ra[i]) { pick = b; other = a; }
      break;
    }
  }
  const out = Object.assign({}, other || {}, pick || {});
  out.history = mergeHistory(a.history || [], b.history || []);
  return out;
}

// An item is a map of modality -> state.  Merge each modality separately; a
// plain Object.assign at this level would copy a modality named "history" into
// the item itself and break server validation.
function mergeItemState(a, b) {
  if (!a) return b;
  if (!b) return a;
  const out = {};
  for (const modality of ["reading", "listening", "recall", "character"]) {
    if (a[modality] || b[modality]) out[modality] = mergeModalityState(a[modality], b[modality]);
  }
  return out;
}

// Lesson progress is monotonic: completion and enrolment are OR-ed, the
// furthest slide wins and the first completion timestamp is kept.  A conflict
// can therefore never lose a completion or move a learner backwards.
function mergeLessonProgress(local, remote) {
  const a = local || {}, b = remote || {};
  const bests = [a.best, b.best].filter(Boolean).sort();
  return Object.assign({}, a, b, {
    started: !!(a.started || b.started),
    completed: !!(a.completed || b.completed),
    lastSlide: Math.max(Number(a.lastSlide) || 0, Number(b.lastSlide) || 0),
    best: bests.length ? bests[0] : null,
    reviewEnrolled: !!(a.reviewEnrolled || b.reviewEnrolled),
  });
}

// Rebuild item states from the accepted review events.  Events are ordered by
// (day, event id, canonical JSON), then replayed through the same pure
// scheduler used for live grading.  Two devices that hold the same event union
// therefore derive byte-identical interval/ease/reps/due/lapses values.
function rebuildItemStates(profile, scheduleFn, only) {
  if (!profile || typeof scheduleFn !== "function") return false;
  const allowed = only instanceof Set ? only : (Array.isArray(only) ? new Set(only) : null);
  const groups = new Map();
  for (const h of (profile.history || [])) {
    if (!h || typeof h.itemKey !== "string" || !h.itemKey) continue;
    if (typeof h.modality !== "string" || !h.modality) continue;
    const rating = Number(h.rating);
    const ts = Number(h.ts);
    if (!isFinite(rating) || !isFinite(ts)) continue;
    const k = h.itemKey + "\u0000" + h.modality;
    if (allowed && !allowed.has(k)) continue;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(h);
  }
  for (const [k, events] of groups) {
    const at = k.indexOf("\u0000");
    const itemKey = k.slice(0, at), modality = k.slice(at + 1);
    events.sort((x, y) => {
      const dx = Number(x.ts) || 0, dy = Number(y.ts) || 0;
      if (dx !== dy) return dx - dy;
      const ix = typeof x.id === "string" ? x.id : "";
      const iy = typeof y.id === "string" ? y.id : "";
      if (ix !== iy) return ix < iy ? -1 : 1;
      return JSON.stringify(x) < JSON.stringify(y) ? -1 : JSON.stringify(x) > JSON.stringify(y) ? 1 : 0;
    });
    let interval = 0, ease100 = 250, reps = 0, due = 0, lapses = 0;
    let ok = true;
    for (const e of events) {
      try {
        const next = scheduleFn([interval, ease100, reps, due], Number(e.rating) || 0, Number(e.ts) || 0);
        interval = next[0]; ease100 = next[1]; reps = next[2]; due = next[3];
        if ((Number(e.rating) || 0) === 0) lapses += 1;
      } catch (_) { ok = false; break; }
    }
    if (!ok) continue;
    if (!profile.items[itemKey]) profile.items[itemKey] = {};
    profile.items[itemKey][modality] = { interval, ease100, reps, due, lapses, history: [] };
  }
  return true;
}

function newProfile(name) {
  const id = "learner-" + Math.random().toString(36).slice(2, 9);
  return {
    id, name: name || "Learner", created: nowDay(),
    prefs: { dailyNew: 10, showJyutping: true, showEnglish: true, speed: 1.0, schedulerVersion: SCHEDULER_VERSION },
    courses: [],           // [{courseId, enrolled, lessonProgress:{lessonId:{completed, best}}}]
    items: {},             // itemKey -> {reading, listening, recall, character} each an itemState
    history: []            // [{ts, itemKey, modality, rating, interval, due}]
  };
}

// Inject clock (day number). Default uses host time via Date.
let clock = () => Math.floor(Date.now() / DAY_MS);
function nowDay() { return clock(); }
function setClock(fn) { clock = fn; }

// Legacy lesson-scoped key. Kept for migration and non-SRS rows.
function itemKey(lessonId, kind, id) { return lessonId + ":" + kind + ":" + id; }

// Course-scoped learning identity. A word or expression is the same memory
// item wherever it is encountered in the course.
function courseItemKey(courseId, kind, id) { return courseId + ":" + kind + ":" + id; }
function normalizeExpression(text) {
  return String(text == null ? "" : text).trim().replace(/[。！？!?]+$/u, "");
}

function loadProfiles() {
  ensureMigrated();
  try { return JSON.parse(localStorage.getItem(profilesKey())) || []; } catch (e) { return []; }
}
function saveProfiles(p) {
  ensureMigrated();
  localStorage.setItem(profilesKey(), JSON.stringify(p));
}
// Write one profile without replacing the other profiles in this account's
// scope.  This keeps a stale tab from clobbering a different local profile.
function saveProfile(profile) {
  if (!profile || !profile.id) return;
  ensureMigrated();
  const list = loadProfiles();
  const at = list.findIndex((p) => p.id === profile.id);
  if (at >= 0) list[at] = profile; else list.push(profile);
  localStorage.setItem(profilesKey(), JSON.stringify(list));
}
function activeId() { ensureMigrated(); return localStorage.getItem(activeKey()); }
function setActive(id) { ensureMigrated(); localStorage.setItem(activeKey(), id); }

function getActive() {
  const id = activeId();
  return loadProfiles().find((p) => p.id === id) || null;
}

// Get (creating if absent) a modality state for an item.
function itemState(profile, key, modality, now) {
  if (!profile.items[key]) profile.items[key] = {};
  if (!profile.items[key][modality]) profile.items[key][modality] = newItemState(now);
  return profile.items[key][modality];
}

// Apply a review rating via the injected scheduler function.
function review(profile, key, modality, rating, now, scheduleFn) {
  const st = itemState(profile, key, modality, now);
  profile.prefs = profile.prefs || {};
  profile.prefs.schedulerVersion = SCHEDULER_VERSION;
  const [interval, ease100, reps, due] = scheduleFn([st.interval, st.ease100, st.reps, st.due], rating, now);
  st.interval = interval; st.ease100 = ease100; st.reps = reps; st.due = due;
  if (rating === 0) st.lapses++;
  const eventId = newEventId(profile.id);
  st.history.push({ id: eventId, ts: now, rating });
  profile.history.push({ id: eventId, ts: now, itemKey: key, modality, rating, interval, due });
  return st;
}

// Due items for a modality (due <= now), oldest first.
function dueItems(profile, modality, now) {
  const out = [];
  for (const key of Object.keys(profile.items)) {
    const st = profile.items[key][modality];
    if (st && st.due <= now) out.push({ key, due: st.due, state: st });
  }
  out.sort((a, b) => a.due - b.due);
  return out;
}

const Learner = {
  PROFILE_KEY, ACTIVE_KEY, DAY_MS, SCHEDULER_VERSION, newProfile, newItemState, itemKey,
  courseItemKey, normalizeExpression, newEventId, mergeHistory,
  mergeItemState, mergeLessonProgress, rebuildItemStates,
  ensureItemHistory, ensureItemHistories, notifyStateChanged,
  loadProfiles, saveProfiles, saveProfile, setStorageAccount, migrateLegacyProfiles,
  activeId, setActive, getActive, itemState,
  review, dueItems, nowDay, setClock,
};
if (typeof module !== "undefined" && module.exports) module.exports = Learner;
if (typeof window !== "undefined") {
  window.Learner = Learner;
  // Split the legacy single array on load, before any screen can read it.
  try { migrateLegacyProfiles(); } catch (_) {}
}

if (typeof require !== "undefined" && require.main === module) {
  const p = newProfile("Test");
  console.log("profile", p.id, p.name);
}
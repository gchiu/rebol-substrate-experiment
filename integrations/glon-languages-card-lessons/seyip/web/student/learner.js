// GL-L3 learner profiles + review model. Local-only (not a security boundary).
// Curriculum, media and progress are logically separate. Progress references
// stable curriculum ids only (never duplicated curriculum text).
"use strict";

const PROFILE_KEY = "glon-l3-profiles-v1";
const ACTIVE_KEY = "glon-l3-active-v1";
const DAY_MS = 86400000;

// A review item's per-modality state: {interval, ease100, reps, due, lapses, history:[]}
function newItemState(now) {
  return { interval: 0, ease100: 250, reps: 0, due: now, lapses: 0, history: [] };
}

function newProfile(name) {
  const id = "learner-" + Math.random().toString(36).slice(2, 9);
  return {
    id, name: name || "Learner", created: nowDay(),
    prefs: { dailyNew: 10, showJyutping: true, showEnglish: true, speed: 1.0 },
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
  try { return JSON.parse(localStorage.getItem(PROFILE_KEY)) || []; } catch (e) { return []; }
}
function saveProfiles(p) { localStorage.setItem(PROFILE_KEY, JSON.stringify(p)); }
function activeId() { return localStorage.getItem(ACTIVE_KEY); }
function setActive(id) { localStorage.setItem(ACTIVE_KEY, id); }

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
  const [interval, ease100, reps, due] = scheduleFn([st.interval, st.ease100, st.reps, st.due], rating, now);
  st.interval = interval; st.ease100 = ease100; st.reps = reps; st.due = due;
  if (rating === 0) st.lapses++;
  st.history.push({ ts: now, rating });
  profile.history.push({ ts: now, itemKey: key, modality, rating, interval, due });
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
  PROFILE_KEY, ACTIVE_KEY, DAY_MS, newProfile, newItemState, itemKey,
  courseItemKey, normalizeExpression,
  loadProfiles, saveProfiles, activeId, setActive, getActive, itemState,
  review, dueItems, nowDay, setClock,
};
if (typeof module !== "undefined" && module.exports) module.exports = Learner;
if (typeof window !== "undefined") window.Learner = Learner;

if (typeof require !== "undefined" && require.main === module) {
  const p = newProfile("Test");
  console.log("profile", p.id, p.name);
}
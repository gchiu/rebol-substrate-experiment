// GL-L1 browser host — thin glue over the Glon WASM machine.
//
// Responsibilities (and ONLY these):
//   - instantiate glon.wasm (GLON_LIVE) once, load libs + a lesson bundle,
//   - render the HTML fragment Glon emits (host_set_html),
//   - forward clicks: [data-glon-event] -> glon_event (then re-route);
//     audio-* events are handled here (browser capability),
//   - decode host_print with a STREAMING UTF-8 decoder (Glon emits one byte
//     per call, so per-call decoding corrupts multi-byte characters),
//   - perform audio playback / variable speed via the Web Audio API,
//   - keep all bulk audio bytes OUT of the Glon heap (buffers live in JS).
//
// It holds NO lesson semantics. Teaching policy lives in Glon.
"use strict";

const LIBS = ["libs/prelude.glon", "libs/strings.glon", "libs/strings-ext.glon"];
const CARD_LIBS = ["bundles/cards/emit-min.glon", "bundles/cards/progressive-engine.glon", "bundles/cards/card-engine.glon"];

// Optional overrides so a page can reuse shared assets at a different base
// (used by the public /demo/ player, which shares the root font/wasm/libs but
// keeps its own bundle + audio manifest). Defaults preserve the normal app.
const ASSET_BASE = (typeof window !== "undefined" && window.__GLON_ASSET_BASE__) || "";
const AUDIO_MANIFEST_URL =
  (typeof window !== "undefined" && window.__GLON_AUDIO_MANIFEST__) ||
  new URLSearchParams(location.search).get("audioManifest") || "audio/manifest.json";
const LEXICON_URL =
  (typeof window !== "undefined" && window.__GLON_LEXICON__) || "lexicon.json";
const BUNDLE_URL = (typeof window !== "undefined" && window.__GLON_BUNDLE_URL__) || null;

// ---- module state ---------------------------------------------------------
let ex = null;               // WASM exports
let mem = null;              // DataView over linear memory
const dec = new TextDecoder(); // streaming decoder for host_print
let currentRate = 1.0;
let applyMode = null;
let currentLessonId = "";
let lessonMeta = null;
let currentContentIndex = 0;
let goalsVisible = false;
let completionSent = false;
let jumping = false;
let adaptiveKey = "";
let adaptiveLog = [];
let adaptiveEnabled = false;
let restoring = false;
let classroomMode = false;

function view() { return new Uint8Array(ex.memory.buffer); }

const imports = {
  env: {
    // Glon emits ONE BYTE per call; accumulate and stream-decode.
    host_print(ptr, len) {
      const text = dec.decode(view().subarray(ptr, ptr + len), { stream: true });
      if (typeof console !== "undefined") console.log("[glon]", text);
    },
    host_set_text() {},
    host_set_html(handle, ptr, len) {
      const html = new TextDecoder().decode(view().subarray(ptr, ptr + len));
      const el = document.querySelector("[data-glon-id='" + handle + "']") ||
                 document.getElementById("glon-root");
      if (el) el.innerHTML = html;
    },
    host_canvas_script() {},
    // Outbound capability request from Glon (future audio/mic ops).
    host_call(opPtr, opLen, argPtr, argLen) {
      const op = new TextDecoder().decode(view().subarray(opPtr, opPtr + opLen));
      const arg = new TextDecoder().decode(view().subarray(argPtr, argPtr + argLen));
      handleHostCall(op, arg);
    }
  }
};

function put(s) {
  const b = new TextEncoder().encode(s);
  const p = ex.glon_alloc(b.length);
  view().set(b, p);
  return [p, b.length];
}

async function loadText(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error("fetch " + url + " " + r.status);
  return r.text();
}

async function boot(lessonName) {
  const wasmResp = await fetch(glonVer(ASSET_BASE + "glon.wasm"));
  if (!wasmResp.ok) throw new Error("fetch glon.wasm " + wasmResp.status);
  const bytes = await wasmResp.arrayBuffer();
  const result = await WebAssembly.instantiate(bytes, imports);
  ex = result.instance.exports;
  mem = new DataView(ex.memory.buffer);
  if (ex.glon_init() !== 0) throw new Error("glon_init");

  for (const lib of LIBS) {
    const [p, n] = put(await loadText(glonVer(ASSET_BASE + lib)));
    const rc = ex.glon_load(p, n);
    if (rc !== 0) throw new Error("glon_load " + lib + " rc=" + rc);
  }
  // The bundle is either a pre-built file (bundles/<lesson>.glon), a dynamic
  // bundle passed via ?bundle=<base64> (authoring preview), or an explicit
  // __GLON_BUNDLE_URL__ (public demo).
  const params = new URLSearchParams(location.search);
  const hashParams = new URLSearchParams(location.hash.replace(/^#/, ""));
  const dyn = params.get("bundle") || hashParams.get("bundle");
  let bundleSrc;
  if (dyn) {
    bundleSrc = new TextDecoder().decode(
      Uint8Array.from(atob(dyn), (c) => c.charCodeAt(0)));
  } else if (BUNDLE_URL) {
    bundleSrc = await loadText(BUNDLE_URL);
  } else {
    bundleSrc = await loadText(glonVer(ASSET_BASE + "bundles/" + lessonName + ".glon"));
  }
  if (bundleSrc.indexOf("cards: reduce [") >= 0) {
    for (const lib of CARD_LIBS) {
      const [lp, ln] = put(await loadText(glonVer(ASSET_BASE + lib)));
      const lrc = ex.glon_load(lp, ln);
      if (lrc !== 0) throw new Error("glon_load " + lib + " rc=" + lrc);
    }
  }
  const [bp, bn] = put(bundleSrc);
  const brc = ex.glon_load(bp, bn);
  if (brc !== 0) throw new Error("glon_load bundle rc=" + brc);

  await loadAudioManifest();
  await loadLexicon();
  const metaParams = new URLSearchParams(location.search);
  const metaKey = metaParams.get("metaKey");
  if (metaKey) {
    try { lessonMeta = JSON.parse(sessionStorage.getItem(metaKey) || "null"); }
    catch (e) { lessonMeta = null; }
  }
  setupLessonShell();
  adaptiveEnabled = !!lessonMeta && !classroomMode;
  adaptiveLog = adaptiveEnabled ? loadAdaptiveLog() : [];
  // A completed lesson always reopens on its goals screen with a clear
  // "Start again" action.  Ignore the adaptive last-slide marker, which would
  // otherwise drop the learner on the old final card with no obvious restart.
  const lessonCompleted = !!(lessonMeta && lessonMeta.completed);
  const savedSlide = adaptiveEnabled && !lessonCompleted ? loadLastSlide() : 0;
  const resume = lessonCompleted ? 0 : (lessonMeta ? Math.max(lessonMeta.resume || 0, savedSlide) : 0);
  if (resume > 0) restoreTo(resume);
  else if (lessonMeta) showGoalsScreen();
  else route("study");
}

// ---- GL-UX-1 lesson shell: goals, slide navigator, chrome, timer ----------
function postToParent(msg) {
  if (typeof window !== "undefined" && window.parent && window.parent !== window) {
    try { window.parent.postMessage(msg, "*"); } catch (e) {}
  }
}
function adaptiveStorageKey() {
  const params = new URLSearchParams(location.search);
  const profile = params.get("profileId") || "anon";
  const build = (typeof window !== "undefined" && window.__GLON_BUILD__) || "dev";
  return "glon-adaptive:" + build + ":" + profile + ":" + currentLessonId;
}
function loadAdaptiveLog() {
  if (!adaptiveKey) return [];
  try {
    const raw = localStorage.getItem(adaptiveKey);
    const arr = JSON.parse(raw || "[]");
    return Array.isArray(arr) ? arr : [];
  } catch (e) { return []; }
}
function saveAdaptiveLog(arr) {
  adaptiveLog = Array.isArray(arr) ? arr.slice(-200) : [];
  if (!adaptiveKey) return;
  try { localStorage.setItem(adaptiveKey, JSON.stringify(adaptiveLog)); } catch (e) {}
}
function clearAdaptiveLog() {
  adaptiveLog = [];
  if (!adaptiveKey) return;
  try {
    localStorage.removeItem(adaptiveKey);
    localStorage.removeItem(adaptiveKey + ":last");
  } catch (e) {}
}
function loadLastSlide() {
  if (!adaptiveKey) return 0;
  const n = parseInt(localStorage.getItem(adaptiveKey + ":last") || "0", 10);
  return isNaN(n) ? 0 : Math.max(0, n);
}
function saveLastSlide(n) {
  if (!adaptiveKey || !adaptiveEnabled || restoring) return;
  try { localStorage.setItem(adaptiveKey + ":last", String(Math.max(0, n || 0))); } catch (e) {}
}
function recordScore(name) {
  if (!adaptiveEnabled || !adaptiveKey) return;
  if (name !== "remembered" && name !== "reveal") return;
  if (adaptiveLog.some((e) => e.step === currentContentIndex)) return;
  adaptiveLog.push({ step: currentContentIndex, event: name });
  saveAdaptiveLog(adaptiveLog);
}

function goalList(items) {
  return (items || []).map((x) => "<li>" + escHtml(x) + "</li>").join("");
}
function showGoalsScreen() {
  stopNarration();
  if (!lessonMeta) { route("study"); return; }
  const completed = !!lessonMeta.completed;
  closeSlideDrawer();
  goalsVisible = true;
  completionSent = false;
  currentContentIndex = 0;
  const root = document.getElementById("glon-root");
  if (root) root.classList.add("hidden");
  const g = document.getElementById("goals-screen");
  if (!g) { route("study"); return; }
  g.classList.remove("hidden");
  const mainLabel = lessonMeta.mainUnitNumber
    ? "主单元 " + escHtml(lessonMeta.mainUnitNumber) + " · " + escHtml(lessonMeta.mainUnitTitle) + " · "
    : "";
  g.innerHTML = "<div class='goals-card'><div class='goals-body'><div class='goals-hero'><div class='kicker'>" + mainLabel +
    "第 " + escHtml(lessonMeta.unitNumber) + " 章 · " + escHtml(lessonMeta.unitTitle) + " · " + escHtml(lessonMeta.lessonLabel) +
    "</div><h1>" + escHtml(lessonMeta.lessonTitle) + "</h1><div class='sub'>第 " + escHtml(lessonMeta.unitNumber) + " 章 · " + escHtml(lessonMeta.unitTitle) + "</div></div>" +
    (() => {
      const blocks = [];
      const conv = goalList(lessonMeta.conversationalGoals);
      const gram = goalList(lessonMeta.grammarGoals);
      if (conv) blocks.push("<div><h3>会话目标</h3><ul>" + conv + "</ul></div>");
      if (gram) blocks.push("<div><h3>语法目标</h3><ul>" + gram + "</ul></div>");
      return blocks.length
        ? "<div class='goals-grid'>" + blocks.join("") + "</div>"
        : "<p class='fine goals-empty'>课程目标显示在卡片中。</p>";
    })() +
    (completed
      ? "<p class='fine goals-complete-note'>你已经完成本课。</p>"
      : "") +
    "</div><div class='goals-actions'><button class='start' id='goals-start'>" +
    (completed ? "重新开始" : "开始") + "</button></div></div>";
  const start = document.getElementById("goals-start");
  if (start) start.addEventListener("click", () => startContentAt(1));
  updateLessonChrome();
  if (!classroomMode) postToParent({ type: "glon-progress", slide: 0, total: lessonMeta.slides.length });
}
function enterContentShell() {
  goalsVisible = false;
  const g = document.getElementById("goals-screen");
  if (g) g.classList.add("hidden");
  const root = document.getElementById("glon-root");
  if (root) root.classList.remove("hidden");
  closeSlideDrawer();
}
function contentCount() { return lessonMeta && lessonMeta.slides ? lessonMeta.slides.length : 0; }
function startFreshAt(contentIndex) {
  enterContentShell();
  completionSent = false;
  if (adaptiveEnabled) clearAdaptiveLog();
  const n = contentCount();
  const target = n ? Math.min(Math.max(1, contentIndex || 1), n) : 1;
  jumping = true;
  event("restart");
  let guard = 0;
  while (currentContentIndex < target && guard++ < 200 && !document.querySelector("#glon-root .card.complete")) event("next");
  jumping = false;
  updateLessonChrome();
  startNarrationIfNeeded();
}
function restoreTo(contentIndex) {
  enterContentShell();
  completionSent = false;
  const n = contentCount();
  const target = n ? Math.min(Math.max(1, contentIndex || 1), n) : 1;
  const saved = adaptiveEnabled ? loadAdaptiveLog() : [];
  const byStep = new Map();
  for (const row of saved) {
    if (!row || row.step < 1 || row.step > target) continue;
    if (!byStep.has(row.step)) byStep.set(row.step, row.event);
  }
  if (adaptiveEnabled) saveAdaptiveLog([...byStep.entries()].sort((a, b) => a[0] - b[0]).map(([step, event]) => ({ step, event })));
  restoring = true;
  jumping = true;
  event("restart");
  let guard = 0;
  while (currentContentIndex <= target && guard++ < 200 && !document.querySelector("#glon-root .card.complete")) {
    const step = currentContentIndex;
    const answer = byStep.get(step);
    if (answer) event(answer);
    if (step >= target) break;
    event("next");
  }
  restoring = false;
  jumping = false;
  updateLessonChrome();
  startNarrationIfNeeded();
  saveLastSlide(currentContentIndex);
}
function startContentAt(contentIndex) {
  if (goalsVisible) { startFreshAt(contentIndex); return; }
  const n = contentCount();
  const target = n ? Math.min(Math.max(1, contentIndex || 1), n) : 1;
  const current = currentContentIndex || 1;
  if (target === current) { updateLessonChrome(); return; }
  jumping = true;
  let guard = 0;
  if (target > current) {
    while (currentContentIndex < target && guard++ < 200 && !document.querySelector("#glon-root .card.complete")) event("next");
  } else {
    while (currentContentIndex > target && guard++ < 200) event("prev");
  }
  jumping = false;
  updateLessonChrome();
  startNarrationIfNeeded();
}
function buildSlideNavigator() {
  const navBtn = document.getElementById("navigator-btn");
  const list = document.getElementById("slide-list");
  if (!navBtn || !list) return;
  if (!lessonMeta || !lessonMeta.slides || !lessonMeta.slides.length) {
    navBtn.hidden = true;
    return;
  }
  navBtn.hidden = false;
  const cards = [{ type: "Goals", text: "课程目标" }].concat(lessonMeta.slides);
  list.innerHTML = cards.map((s, i) => "<button class='slide-card' data-slide='" + i + "'><div class='row'><span>" +
    (i === 0 ? "目标" : "第 " + i + " / " + (cards.length - 1) + " 张") + "</span><span>" + escHtml(TYPE_ZH[s.type] || s.type) + "</span></div><div class='preview'>" +
    (s.type === "Build" ? "" : escHtml(s.text)) + "</div></button>").join("");
  list.querySelectorAll("[data-slide]").forEach((b) => {
    b.addEventListener("click", () => {
      const i = +b.getAttribute("data-slide");
      closeSlideDrawer();
      if (i === 0) showGoalsScreen(); else startContentAt(i);
    });
  });
}
function updateSlideNavigator() {
  const list = document.getElementById("slide-list");
  if (!list) return;
  const idx = goalsVisible ? 0 : currentContentIndex;
  list.querySelectorAll("[data-slide]").forEach((b) => {
    b.classList.toggle("current", +b.getAttribute("data-slide") === idx);
  });
}
function openSlideDrawer() {
  const d = document.getElementById("slide-drawer"), b = document.getElementById("drawer-backdrop");
  if (d) d.classList.remove("hidden");
  if (b) b.classList.remove("hidden");
  updateSlideNavigator();
}
function closeSlideDrawer() {
  const d = document.getElementById("slide-drawer"), b = document.getElementById("drawer-backdrop");
  if (d) d.classList.add("hidden");
  if (b) b.classList.add("hidden");
}
function classroomCommand(command, value) {
  if (command === "start") { startFreshAt(1); return; }
  if (command === "goals") { showGoalsScreen(); return; }
  if (command === "next") { event("next"); return; }
  if (command === "prev") { event("prev"); return; }
  if (command === "repeat") { event("repeat"); return; }
  if (command === "skip") { event("skip"); return; }
  if (command === "jump") { startContentAt(parseInt(value, 10) || 1); return; }
  if (command === "more") { event("classroom-more"); return; }
  if (command === "less") { event("classroom-less"); return; }
  if (command === "slow") { event("classroom-slow"); return; }
  if (command === "fast") { event("classroom-fast"); return; }
  if (command === "reveal") {
    if (document.querySelector("#glon-root [data-glon-event='reveal']")) event("reveal");
    return;
  }
  if (command === "play-audio") {
    const b = document.querySelector("#glon-root [data-glon-event='audio-play']");
    if (b) b.click();
  }
}

function setupLessonShell() {
  window.addEventListener("message", (e) => {
    const d = e.data || {};
    if (d.type === "glon-classroom") classroomCommand(d.command, d.value);
  });
  const exit = document.getElementById("exit-btn");
  if (exit) exit.addEventListener("click", () => {
    // Flush the last known position before leaving so Continue is reliable.
    if (currentContentIndex > 0) {
      postToParent({ type: "glon-progress", slide: currentContentIndex, total: lessonMeta ? lessonMeta.slides.length : 0 });
    }
    postToParent({ type: "glon-back" });
    if (!(window.parent && window.parent !== window)) location.href = "student/";
  });
  const nav = document.getElementById("navigator-btn");
  if (nav) nav.addEventListener("click", openSlideDrawer);
  const close = document.getElementById("drawer-close");
  if (close) close.addEventListener("click", closeSlideDrawer);
  const backdrop = document.getElementById("drawer-backdrop");
  if (backdrop) backdrop.addEventListener("click", closeSlideDrawer);
  buildSlideNavigator();
  updateLessonChrome();
}
function parsedEngineProgress() {
  const el = document.querySelector("#glon-root .progress");
  const m = el && el.textContent.match(/(\d+)\s*\/\s*(\d+)/);
  return m ? { current: +m[1], total: +m[2] } : null;
}
function updateLessonChrome() {
  const lessonEl = document.getElementById("lesson-id");
  const subEl = document.getElementById("lesson-sub");
  const fill = document.getElementById("thin-progress-fill");
  const complete = !!document.querySelector("#glon-root .card.complete");
  const eng = parsedEngineProgress();
  const contentTotal = lessonMeta && lessonMeta.slides ? lessonMeta.slides.length : (eng ? eng.total : 0);
  if (lessonMeta) {
    if (lessonEl) lessonEl.textContent = lessonMeta.mainUnitNumber
      ? "主单元 " + lessonMeta.mainUnitNumber + " · 第 " + lessonMeta.unitNumber + " 章 · " + lessonMeta.lessonLabel
      : "单元 " + lessonMeta.unitNumber + " · " + lessonMeta.unitTitle + " · " + lessonMeta.lessonLabel;
  } else {
    const p = new URLSearchParams(location.search);
    if (lessonEl) lessonEl.textContent = p.get("title") || p.get("lesson") || "课程";
  }
  let display = 1, total = contentTotal, type = "Goals";
  if (!goalsVisible) {
    if (eng) currentContentIndex = eng.current;
    else if (!currentContentIndex) currentContentIndex = 1;
    display = currentContentIndex;
    total = contentTotal || (eng ? eng.total : 1);
    const s = lessonMeta && lessonMeta.slides ? lessonMeta.slides[currentContentIndex - 1] : null;
    type = s ? s.type : (document.querySelector("#glon-root .progress") ? (document.querySelector("#glon-root .progress").getAttribute("data-label") || "Lesson") : "Lesson");
    if (!lessonMeta) { display = currentContentIndex; total = contentTotal || (eng ? eng.total : 1); }
    if (complete) { display = total; type = "Complete"; }
  }
  if (subEl) subEl.textContent = goalsVisible ? "课程目标" : complete ? "完成本课" : ("第 " + display + " / " + total + " 张 · " + (TYPE_ZH[type] || type));
  if (fill) fill.style.width = goalsVisible ? "0%" : ((100 * Math.min(display, total) / Math.max(total, 1)) + "%");
  updateSlideNavigator();
  if (!goalsVisible && !restoring && !classroomMode) {
    postToParent({ type: "glon-progress", slide: currentContentIndex, total: contentTotal });
    saveLastSlide(currentContentIndex);
  }
  if (complete && !completionSent && !restoring && !classroomMode) {
    completionSent = true;
    const reviewLex = [...document.querySelectorAll("#glon-root [data-review-lex]")]
      .map((el) => el.getAttribute("data-review-lex")).filter(Boolean);
    postToParent({ type: "glon-complete", reviewLex });
  }
}
function replayAudio(rid) {
  stopNarration();
  if (!currentAudio || (rid && currentAudio.dataset.rid !== rid)) { if (rid) playAudio(rid, currentRate); return; }
  if (!currentAudio.dataset.rid) return;
  const token = ++playToken;
  try { currentAudio.pause(); } catch (e) {}
  currentAudio.currentTime = 0;
  currentAudio.playbackRate = currentRate;
  audioState = "playing";
  updateAudioButtons();
  const p = currentAudio.play();
  if (p && p.catch) p.catch(() => audioPlaybackFailed(token));
  setStatus("正在播放 " + currentAudio.dataset.rid);
}

  const route = (token) => {
    const [p, n] = put(token);
    const rc = ex.glon_route(p, n);
    if (rc !== 0) console.error("glon_route(" + token + ") rc=" + rc);
    if (applyMode) applyMode();
    resetAudio();
    postRender();
  };

function event(token) {
  // Any render that replaces the card invalidates the popup and suppresses
  // stray hover for a moment.
  suppressWordPopUntil = performance.now() + 500;
  closeWordPop();
  if (token !== "reveal") pendingRecallReveal = null;
  else if (!restoring && !jumping && !goalsVisible) pendingRecallReveal = { step: currentContentIndex };
  if (token === "next" || token === "prev" || token === "restart" || token === "skip" || token === "repeat" || token === "jump") {
    autoPlayStep = null;
    narrationStartedFor = "";
    stopNarration();
    clearNarrationPreload();
  }
  if (token === "restart") completionSent = false;
  if (token === "restart" && !restoring && adaptiveEnabled) clearAdaptiveLog();
  if (token === "remembered" || token === "reveal") recordScore(token);
  const [p, n] = put(token);
  const [dp, dn] = put("");
  const rc = ex.glon_event(p, n, dp, dn);
  if (rc !== 0) console.error("glon_event(" + token + ") rc=" + rc);
  route("study");
}

// ---- audio (browser capability; bulk bytes stay in JS) --------------------
// Generic interface: Glon emits a logical resource id; the host resolves it to
// a URL and plays it through an HTMLAudioElement at the requested speed. Bulk
// audio bytes live in the browser, never in the Glon heap.
//
// Learner-facing playback uses REAL audio resolved from a data-driven manifest
// (web/audio/manifest.json). Each entry maps a logical resource id to a real
// recording URL plus provenance (provider/model/revision/source). The speech
// provider is replaceable: swapping in Azure Speech later means writing a new
// manifest + files, with no change to this host or the lessons. Synthetic
// buzzing TONES are NOT used. If no recording can play, a Cantonese (zh-HK) TTS
// voice is used ONLY when available; a Mandarin (zh-CN) voice is NEVER silently
// substituted.
let audioCtx = null;
let currentAudio = null;

// resource id -> { url, source, provider, ... }. Populated from the manifest.
const AUDIO_MANIFEST = {};
let audioManifestLoaded = false;
let AUDIO_MAP_OVERRIDE = null;
try {
  const encoded = new URLSearchParams(location.search).get("audioMap");
  if (encoded) AUDIO_MAP_OVERRIDE = JSON.parse(encoded);
} catch (e) { AUDIO_MAP_OVERRIDE = null; }

async function loadAudioManifest() {
  try {
    if (AUDIO_MAP_OVERRIDE && Object.keys(AUDIO_MAP_OVERRIDE).length) {
      Object.assign(AUDIO_MANIFEST, AUDIO_MAP_OVERRIDE);
      audioManifestLoaded = true;
      return;
    }
    const r = await fetch(AUDIO_MANIFEST_URL, { cache: "no-cache" });
    if (!r.ok) return;
    const m = await r.json();
    for (const e of (m.entries || [])) {
      if (e && e.resourceId && e.url) AUDIO_MANIFEST[e.resourceId] = e;
    }
    audioManifestLoaded = true;
    console.log("[glon] audio manifest: " + Object.keys(AUDIO_MANIFEST).length + " entries");
  } catch (e) {
    console.log("[glon] no audio manifest (" + e.message + ")");
  }
}
function resolveAudioUrl(resourceId) {
  // A teacher recording attached to a loaded lesson package takes precedence
  // over the generated manifest entry (teacher recordings are never
  // overwritten by regeneration). The override map is injected by the host
  // page when a package with media is loaded.
  const ov = window.__glonAudioOverride;
  if (ov && ov[resourceId]) return ov[resourceId];
  const e = AUDIO_MANIFEST[resourceId];
  if (!e) return null;
  // Version the recording by its generation timestamp so a regenerated clip
  // is fetched fresh while the service worker caches each version immutably.
  const ver = e.generatedAt || e.revision || "";
  return ver ? e.url + "?v=" + ver : e.url;
}

// ---- GL-LEX-1 shared lexicon (words + per-lesson token alignment) ---------
// The canonical data lives in src/lexicon.glon and is built into
// web/lexicon.json. The host performs ONLY lookup/presentation; lexical
// identity, readings, meanings and grammatical roles are data supplied by Glon.
const LEXICON = {};        // lexId -> word
let LEXICON_LESSONS = {};  // lessonId -> { phrases: { n: { tokens, components } } }
let lexiconLoaded = false;

async function loadLexicon() {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 5000);
    const r = await fetch(glonVer(ASSET_BASE + LEXICON_URL), { cache: "no-cache", signal: controller.signal });
    clearTimeout(timer);
    if (!r.ok) return;
    const m = await r.json();
    for (const w of (m.words || [])) {
      if (w && w.id) LEXICON[w.id] = w;
    }
    LEXICON_LESSONS = m.lessons || {};
    lexiconLoaded = true;
    console.log("[glon] lexicon: " + Object.keys(LEXICON).length + " words");
  } catch (e) {
    console.log("[glon] no lexicon (" + e.message + ")");
  }
}

const escAttr = (s) => escHtml(String(s)).replace(/"/g, "&quot;").replace(/'/g, "&#39;");

let playToken = 0;
let audioState = "idle"; // idle | playing | paused | ended
let autoPlay = false;
let audioMuted = false;
let pendingRecallReveal = null;
let autoPlayStep = null;
let narrateInstruction = true;
let autoTargetNarration = true;
let autoAnswerPlayback = true;
let narrationCurrentSegment = null;
let answerAutoplayRid = "";
let narrationAudio = null;
let narrationToken = 0;
let narrationQueue = [];
let narrationIndex = 0;
let narrationPlaying = false;
let narrationMode = "";
let narrationStartedFor = "";
let narrationPlayedFor = "";
let narrationPaused = false;
let narrationPreloaded = [];
let narrationPreloadKey = "";

function updateAudioButtons() {
  const slowRate = !!(currentAudio && Math.abs((currentAudio.playbackRate || 1) - 1) > 0.01);
  const playing = audioState === "playing";
  const paused = audioState === "paused";
  const ended = audioState === "ended";
  const playLabel = playing && !slowRate ? "⏸ 暂停"
    : playing && slowRate ? "▶ 1× 播放"
    : paused ? "▶ 继续"
    : ended ? "↻ 重听" : "▶ 播放";
  const slowLabel = playing && slowRate ? "⏸ 暂停 0.75×"
    : paused && slowRate ? "▶ 继续 0.75×"
    : ended && slowRate ? "↻ 重听 0.75×" : "▶ 慢速 0.75×";
  for (const b of document.querySelectorAll("#glon-root [data-glon-event='audio-play']")) {
    const inAnswer = !!b.closest(".recall-card .answer");
    b.textContent = inAnswer
      ? playLabel.replace("暂停", "暂停答案").replace("继续", "继续答案").replace("重听", "重听答案").replace("▶ 播放", "▶ 播放答案")
      : playLabel;
  }
  for (const b of document.querySelectorAll("#glon-root [data-glon-event='audio-slow']")) {
    const inAnswer = !!b.closest(".recall-card .answer");
    b.textContent = inAnswer
      ? (slowRate ? (playing ? "⏸ 暂停答案" : paused ? "▶ 继续答案" : ended ? "↻ 重听答案" : "▶ 慢速答案") : "▶ 慢速答案")
      : slowLabel;
  }
}

function currentNarrationPlan() {
  const slide = lessonMeta && Array.isArray(lessonMeta.slides) ? lessonMeta.slides[currentContentIndex - 1] : null;
  return slide && Array.isArray(slide.narration) ? slide.narration.filter((segment) => segment && segment.audio) : [];
}

function targetLanguageCode() {
  return (lessonMeta && lessonMeta.targetLanguage) || "";
}

function targetLanguageLabel() {
  return (lessonMeta && lessonMeta.targetLanguageLabel) || "目标语言";
}

function targetNarrationSegments(plan) {
  const lang = targetLanguageCode();
  if (!lang) return [];
  return (plan || []).filter((segment) => segment && segment.lang === lang && segment.audio);
}

function isTargetSegment(segment) {
  const lang = (segment && segment.lang) || "";
  const target = targetLanguageCode();
  if (target) return lang === target;
  return !!lang && lang !== "en";
}

function automaticNarrationPlan(plan) {
  return (plan || []).filter((segment) =>
    isTargetSegment(segment) ? autoTargetNarration : narrateInstruction);
}

// Manual replay keeps target-language audio available even when automatic
// target playback is off, but still honours an explicit request to suppress
// instruction-language narration.
function manualNarrationPlan(plan) {
  return (plan || []).filter((segment) => isTargetSegment(segment) || narrateInstruction);
}

function onNarrationPreferenceChange() {
  if (!narrationPlaying) {
    if (narrateInstruction || autoTargetNarration) {
      narrationStartedFor = "";
      postRender();
    }
    return;
  }
  const segment = narrationCurrentSegment;
  const wanted = segment ? (isTargetSegment(segment) ? autoTargetNarration : narrateInstruction) : true;
  if (wanted) return;
  stopNarration();
  narrationStartedFor = narrationKey();
  setStatus("旁白设置已更改");
}

function stopAutomaticAnswer() {
  if (!answerAutoplayRid || !currentAudio || currentAudio.dataset.rid !== answerAutoplayRid) return;
  if (audioState === "playing") {
    try { currentAudio.pause(); } catch (e) {}
    audioState = "paused";
    updateAudioButtons();
    setStatus("自动播放答案已关闭——请点击播放答案");
  }
  answerAutoplayRid = "";
}

function narrationKey() { return currentLessonId + ":" + currentContentIndex; }

function updateNarrationBar() {
  const card = document.querySelector("#glon-root .card");
  if (!card) return;
  const plan = currentNarrationPlan();
  let bar = card.querySelector(".narration-bar");
  if (!plan.length) { if (bar) bar.remove(); return; }
  const targetSegments = targetNarrationSegments(plan);
  const showTarget = targetSegments.length > 0;
  const showPhrases = targetSegments.length > 1;
  const label = targetLanguageLabel();
  if (!bar) {
    bar = document.createElement("div");
    bar.className = "narration-bar";
    bar.addEventListener("click", (event) => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.hasAttribute("data-narration-target")) {
        playNarrationPlan("target");
      } else if (button.hasAttribute("data-narration-segment")) {
        const index = Number(button.getAttribute("data-narration-segment"));
        const segment = targetNarrationSegments(currentNarrationPlan())[index];
        if (segment) playNarrationPlan("segment", [segment]);
      }
    });
    const host = card.querySelector(".card-main") || card;
    host.insertBefore(bar, host.firstChild);
  }
  const signature = [narrationKey(), plan.length, targetSegments.length, targetLanguageCode(), label].join("|");
  if (bar.getAttribute("data-plan-signature") !== signature) {
    bar.setAttribute("data-plan-signature", signature);
    bar.innerHTML = "<span class='narration-label'>教学旁白</span>" +
      "<button type='button' class='btn narration-btn' data-narration-play aria-label='重听全部旁白'>↺ 重听全部</button>" +
      (showTarget
        ? "<button type='button' class='btn narration-btn narration-target' data-narration-target aria-label='只重听" + escAttr(label) + "'>↺ 重听" + escHtml(label) + "</button>"
        : "") +
      (showPhrases
        ? "<span class='narration-phrases' role='group' aria-label='单独播放" + escAttr(label) + "片段'>" +
          targetSegments.map((segment, index) =>
            "<button type='button' class='btn narration-phrase-btn' data-narration-segment='" + index +
            "' aria-label='播放" + escAttr(label) + "片段 " + (index + 1) + "'>▶ " + (index + 1) + "</button>"
          ).join("") + "</span>"
        : "");
  }
  const button = bar.querySelector("[data-narration-play]");
  if (button) button.textContent = "↺ 重听全部";
  const targetButton = bar.querySelector("[data-narration-target]");
  if (targetButton) targetButton.textContent = "↺ 重听" + label;
}

function clearNarrationPreload() {
  for (const audio of narrationPreloaded) {
    if (audio) { try { audio.pause(); } catch (e) {} }
  }
  narrationPreloaded = [];
  narrationPreloadKey = "";
}

function preloadNarration(plan, key) {
  if (!plan || !plan.length) return [];
  key = key || narrationKey();
  if (narrationPreloadKey === key && narrationPreloaded.length === Math.min(plan.length, 8)) return narrationPreloaded;
  clearNarrationPreload();
  narrationPreloadKey = key;
  narrationPreloaded = plan.slice(0, 8).map((segment) => {
    const resource = resolveAudioResource(segment.audio);
    const url = resolveAudioUrl(resource);
    if (!url) return null;
    const audio = new Audio();
    audio.preload = "auto";
    audio.src = url;
    try { audio.load(); } catch (e) {}
    return audio;
  });
  return narrationPreloaded;
}

function stopNarration() {
  narrationToken++;
  narrationQueue = [];
  narrationIndex = 0;
  narrationPlaying = false;
  narrationMode = "";
  narrationPaused = false;
  narrationCurrentSegment = null;
  if (narrationAudio) {
    try { narrationAudio.pause(); } catch (e) {}
    narrationAudio.onended = null;
  }
  for (const audio of narrationPreloaded) {
    if (audio) { try { audio.pause(); } catch (e) {} }
  }
  updateNarrationBar();
}

function playNarrationPlan(mode = "all", explicitPlan = null) {
  const allPlan = currentNarrationPlan();
  const plan = explicitPlan
    ? explicitPlan.slice()
    : mode === "target"
      ? targetNarrationSegments(allPlan)
      : manualNarrationPlan(allPlan);
  if (!plan.length) {
    setStatus("本卡旁白已关闭——可在设置中开启");
    return;
  }
  if (audioMuted) {
    setStatus("音频已静音——请在设置中开启声音");
    return;
  }
  // Narration and answer/target audio never overlap.
  if (currentAudio) { try { currentAudio.pause(); } catch (e) {} }
  audioState = "idle";
  updateAudioButtons();
  stopNarration();
  narrationQueue = plan.slice();
  narrationIndex = 0;
  narrationPlaying = true;
  narrationMode = mode;
  narrationStartedFor = narrationKey();
  const token = ++narrationToken;
  const planKey = narrationKey() + ":" + mode + ":" + plan.map((segment) => segment.audio || "").join(",");
  const preloaded = preloadNarration(plan, planKey);
  const step = () => {
    if (token !== narrationToken) return;
    if (narrationIndex >= narrationQueue.length) {
      narrationPlaying = false;
      narrationMode = "";
      narrationCurrentSegment = null;
      updateNarrationBar();
      setStatus(mode === "target" ? "粤语重听完毕" : "旁白播放完毕");
      return;
    }
    const index = narrationIndex++;
    const segment = narrationQueue[index];
    narrationCurrentSegment = segment;
    const audio = preloaded[index];
    const resource = resolveAudioResource(segment.audio);
    const url = resolveAudioUrl(resource);
    if (!audio || !url) {
      console.warn("[narration] missing recording", segment.audio);
      step();
      return;
    }
    narrationAudio = audio;
    window.narrationAudio = audio;
    audio.currentTime = 0;
    audio.playbackRate = currentRate;
    audio.onended = () => { if (token === narrationToken) step(); };
    const p = audio.play();
    if (p && p.then) {
      p.then(() => {
        if (token !== narrationToken) return;
        narrationPlayedFor = narrationKey();
        updateNarrationBar();
        setStatus("正在播放旁白");
      }).catch(() => {
        if (token !== narrationToken) return;
        narrationPlaying = false;
        updateNarrationBar();
        setStatus("旁白无法播放，请点击重听");
      });
    } else {
      narrationPlayedFor = narrationKey();
      updateNarrationBar();
      setStatus("正在播放旁白");
    }
  };
  updateNarrationBar();
  step();
}

function resetAudio() {
  audioState = "idle";
  if (currentAudio) { try { currentAudio.pause(); } catch (e) {} }
  stopNarration();
  updateAudioButtons();
}

function lexiconWordByRef(ref) {
  if (!ref) return null;
  if (LEXICON[ref]) return LEXICON[ref];
  const text = String(ref);
  for (const w of Object.values(LEXICON)) {
    if (w && (w.traditional === text || w.simplified === text)) return w;
  }
  return null;
}

function resolveAudioResource(ref) {
  if (!ref) return ref;
  if (AUDIO_MANIFEST[ref]) return ref;
  const w = lexiconWordByRef(ref);
  if (w && w.audio && AUDIO_MANIFEST[w.audio]) return w.audio;
  return ref;
}

function audioPlaybackFailed(token) {
  if (token !== playToken) return;
  if (currentAudio) { try { currentAudio.pause(); } catch (e) {} }
  audioState = "idle";
  updateAudioButtons();
  setStatus("音频播放失败，请用答案旁的按钮重试");
}

function playAudio(resourceId, rate, text) {
  stopNarration();
  if (audioMuted) {
    setStatus("音频已静音——请在设置中开启声音");
    return;
  }
  resourceId = resolveAudioResource(resourceId);
  const url = resolveAudioUrl(resourceId);
  if (!url) {
    if (currentAudio) { try { currentAudio.pause(); } catch (e) {} }
    audioState = "idle"; updateAudioButtons();
    setStatus("此答案暂无音频，请用答案旁的按钮重试");
    return;
  }
  if (!currentAudio) {
    currentAudio = new Audio();
    window.currentAudio = currentAudio;
    currentAudio.onended = () => { audioState = "ended"; updateAudioButtons(); setStatus("播放完毕 " + currentAudio.dataset.rid); };
  }
  const a = currentAudio;
  const same = a.dataset.rid === resourceId;
  const rateChanged = same && Math.abs((a.playbackRate || 1) - rate) > 0.01;
  const token = ++playToken;
  // Toggle: pause while playing at this rate; switch rate without pausing.
  if (same && audioState === "playing" && !rateChanged) {
    a.pause(); audioState = "paused"; updateAudioButtons(); setStatus("已暂停"); return;
  }
  if (same && audioState === "playing" && rateChanged) {
    a.playbackRate = rate; audioState = "playing"; updateAudioButtons();
    setStatus("正在播放 " + resourceId + " @ " + rate + "x"); return;
  }
  if (same && audioState === "paused") {
    a.playbackRate = rate; audioState = "playing"; updateAudioButtons();
    const p = a.play(); if (p && p.catch) p.catch(() => audioPlaybackFailed(token));
    setStatus("继续播放" + (rate !== 1 ? " @ " + rate + "x" : "")); return;
  }
  // idle / ended / different resource -> (re)start.
  a.pause();
  a.dataset.rid = resourceId;
  a.src = url;
  a.playbackRate = rate;
  audioState = "playing";
  updateAudioButtons();
  const p = a.play();
  if (p && p.catch) p.catch(() => audioPlaybackFailed(token));
  setStatus("正在播放 " + resourceId + (rate !== 1 ? " @ " + rate + "x" : ""));
}

function handleHostCall(op, arg) {
  if (op === "audio/play") { answerAutoplayRid = ""; playAudio(arg, currentRate); }
  else if (op === "audio/slow") { answerAutoplayRid = ""; playAudio(arg, 0.75); }
  else if (op === "audio/stop") { if (currentAudio) { try { currentAudio.pause(); } catch (e) {} } audioState = "idle"; updateAudioButtons(); setStatus("已停止"); }
  else console.error("host_call unknown op " + op);
}

function setStatus(s) {
  const el = document.getElementById("status");
  if (el) el.textContent = s;
}

// ---- GL-L6 presentation chrome (no lesson semantics) ----------------------
let SEGMENTS = [];
let SCRIPT_MAP = []; // [{from,to}] traditional->simplified
let SCRIPT_OVERRIDE = {}; // resourceId -> {from:to}
let currentScript = "traditional"; // traditional | simplified

function displayedChar(ch) {
  if (currentScript !== "simplified" || !ch) return ch;
  const hit = SCRIPT_MAP.find((m) => m.from === ch);
  return hit ? hit.to : ch;
}
function displayedText(text) {
  return currentScript === "simplified" ? [...String(text || "")].map(displayedChar).join("") : String(text || "");
}

const escHtml = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const TYPE_ZH = { Goals: "目标", Introduce: "新表达", Listen: "听力", Recall: "回忆", Explain: "讲解", Build: "组句", Character: "汉字", Review: "复习" };
const unesc = (s) => s.replace(/\\"/g, '"').replace(/\\\\/g, "\\");

// Best-effort semantic colouring of the revealed English: wrap the lesson's own
// English fragments with the same data-seg-id colours. If a fragment does not
// appear verbatim (e.g. the natural translation says "how much are" while the
// gloss is "how much money"), fall back to the longest matching prefix so the
// meaning is still coloured. Unmatched text is left plain; nothing is reordered.
function colouriseEnglish() {
  const el = document.querySelector("#glon-root .english");
  if (!el || !SEGMENTS.length) return;
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const text = el.textContent;
  const lower = text.toLowerCase();
  const has = (p) => lower.includes(p.toLowerCase());
  // Build candidate {phrase, id} pairs, longest first, non-overlapping.
  const cands = [];
  for (const s of SEGMENTS) {
    if (!s.english || !s.english.trim()) continue;
    let phrase = s.english.trim();
    if (!has(phrase)) {
      while (phrase.length >= 4 && !has(phrase)) phrase = phrase.slice(0, -1).trimEnd();
      if (phrase.length < 4 || !has(phrase)) continue;
    }
    cands.push({ phrase, id: s.id, key: phrase.toLowerCase() });
  }
  if (!cands.length) return;
  cands.sort((a, b) => b.phrase.length - a.phrase.length);
  const re = new RegExp("(" + cands.map((c) => esc(c.phrase)).join("|") + ")", "gi");
  const map = Object.fromEntries(cands.map((c) => [c.key, c.id]));
  let out = "", last = 0, m;
  while ((m = re.exec(text))) {
    out += escHtml(text.slice(last, m.index));
    out += "<span class='seg' data-seg-id='" + map[m[0].toLowerCase()] + "'>" + escHtml(m[0]) + "</span>";
    last = m.index + m[0].length;
  }
  out += escHtml(text.slice(last));
  el.innerHTML = out;
}

function toScript(text) {
  if (currentScript !== "simplified" || !text) return text;
  const ov = SCRIPT_OVERRIDE[currentAudio && currentAudio.dataset ? currentAudio.dataset.rid : ""] || {};
  let out = "";
  for (const ch of text) out += ov[ch] || (SCRIPT_MAP.find((m) => m.from === ch) || {}).to || ch;
  return out;
}

function colouriseTarget() {
  if (currentScript !== "simplified") return;
  const root = document.getElementById("glon-root");
  if (!root) return;
  for (const t of root.querySelectorAll(".target, .word-han")) {
    const orig = t.getAttribute("data-orig") || t.innerHTML;
    t.setAttribute("data-orig", orig);
    // Convert text nodes only, preserving .seg spans/ids.
    const walker = document.createTreeWalker(t, NodeFilter.SHOW_TEXT);
    const nodes = []; while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const n of nodes) n.nodeValue = toScript(n.nodeValue);
  }
}

function updateProgress() {
  const root = document.getElementById("glon-root");
  const fill = document.getElementById("progress-fill");
  if (root && root.querySelector(".card.complete")) {
    if (fill) fill.style.width = "100%";
    setStatus("完成本课");
    return;
  }
  const el = root && root.querySelector(".progress");
  if (!el) return;
  const m = el.textContent.match(/(\d+)\s*\/\s*(\d+)/);
  if (m) {
    if (fill) fill.style.width = (100 * (+m[1]) / (+m[2])) + "%";
    const label = el.getAttribute("data-label") || "卡片";
    setStatus(label + " " + m[1] + " / " + m[2]);
  }
}

function currentPhraseNumber() {
  const el = document.querySelector("#glon-root .progress");
  const m = el && el.textContent.match(/(\d+)\s*\/\s*(\d+)/);
  return m ? +m[1] : 0;
}

// Wrap each lexical token inside its semantic group span with a stable
// data-lex-id. The semantic colour group (data-seg-id) is preserved and may
// span several words; tokens may cross word order/languages via the lexicon.
function decorateLexical() {
  if (!lexiconLoaded) return;
  const les = LEXICON_LESSONS[currentLessonId];
  const pn = currentPhraseNumber();
  const ph = les && les.phrases && les.phrases[String(pn)];
  if (!ph || !ph.tokens || !ph.tokens.length) return;
  const bySeg = new Map();
  for (const t of ph.tokens) {
    if (!bySeg.has(t.segment)) bySeg.set(t.segment, []);
    bySeg.get(t.segment).push(t);
  }
  const root = document.getElementById("glon-root");
  if (!root) return;
  for (const seg of root.querySelectorAll(".target .seg[data-seg-id]")) {
    const sid = +seg.getAttribute("data-seg-id");
    const toks = bySeg.get(sid);
    if (!toks || !toks.length) continue;
    const existing = seg.querySelector(".lex");
    if (existing) {
      // Card-engine targets already carry one synthetic lex span for the
      // whole target. Replace it only when the recorded lexId is not a real
      // lexicon word, so genuine word targets keep their existing binding.
      const ref = existing.getAttribute("data-lex-id");
      if (ref && Object.prototype.hasOwnProperty.call(LEXICON, ref)) continue;
    }
    if (toks.map((t) => t.surface).join("") !== seg.textContent) continue;
    seg.innerHTML = toks.map((t) => {
      if (!t.lexId) return escHtml(t.surface);
      return "<span class='lex' data-lex-id='" + escAttr(t.lexId) + "'>" +
        escHtml(t.surface) + "</span>";
    }).join("");
  }
}

function ensureCardJyutping() {
  for (const card of document.querySelectorAll("#glon-root .card")) {
    const target = card.querySelector(".target");
    if (!target || card.querySelector(".jyutping")) continue;
    let refs = [...card.querySelectorAll(".chips .lex[data-lex-id]")];
    if (!refs.length) refs = [...target.querySelectorAll(".lex[data-lex-id]")];
    const readings = [];
    for (const el of refs) {
      const w = lexiconWordByRef(el.getAttribute("data-lex-id"));
      if (w && w.jyutping) readings.push(w.jyutping);
    }
    if (!readings.length) continue;
    const j = document.createElement("div");
    j.className = "jyutping";
    j.textContent = readings.join(" ");
    target.insertAdjacentElement("afterend", j);
  }
}

function ensureAnswerAudio() {
  if (!lessonMeta || !Array.isArray(lessonMeta.tokens)) return;
  for (const card of document.querySelectorAll("#glon-root .card.recall-card, #glon-root .card.listen-card")) {
    const answer = card.querySelector(".answer");
    if (!answer || answer.querySelector("[data-glon-event='audio-play']")) continue;
    // Listening cards already show the engine's sentence player above the
    // answer; adding a second row there duplicated the controls.
    if (card.querySelector(".audio [data-glon-event='audio-play']")) continue;
    const target = answer.querySelector(".target");
    const text = (target ? target.textContent : answer.textContent).trim();
    // The card's own audio row is authoritative. This fallback exists only
    // for unrendered legacy cards and must never substitute a component word
    // recording for the complete answer.
    const token = lessonMeta.tokens.find((t) => t && t.audio && t.surface === text);
    const rid = token ? token.audio : (AUDIO_MANIFEST[text] ? text : "");
    const row = document.createElement("div");
    row.className = "audio answer-audio";
    if (!rid) {
      row.innerHTML = "<div class='audio-error'>此答案暂无音频。</div>" +
        "<button class='btn audio-btn' data-glon-event='audio-play' data-glon-value='" + escAttr(text) + "'>▶ 重试</button>";
    } else {
      row.innerHTML = "<button class='btn audio-btn' data-glon-event='audio-play' data-glon-value='" + escAttr(rid) + "'>▶ 播放</button>" +
        "<button class='btn audio-btn slow' data-glon-event='audio-slow' data-glon-value='" + escAttr(rid) + "'>▶ 慢速 0.75×</button>";
    }
    answer.appendChild(row);
  }
}

let buildRenderSerial = 0;
const buildAttempts = new Map();
const buildCorrect = new Map();

function buildCardKey() { return currentLessonId + ":" + currentPhraseNumber(); }

function buildTileOrder(count, seedText) {
  const order = Array.from({ length: count }, (_, i) => i);
  let hash = 2166136261;
  for (const ch of String(seedText || "")) hash = Math.imul(hash ^ ch.codePointAt(0), 16777619) >>> 0;
  for (let i = count - 1; i > 0; i--) {
    hash = (Math.imul(hash, 1664525) + 1013904223) >>> 0;
    const j = hash % (i + 1);
    [order[i], order[j]] = [order[j], order[i]];
  }
  if (count > 1 && order.every((v, i) => v === i)) order.reverse();
  return order;
}

// Turn the authored word chips into a shuffled tile bank plus an assembly
// area. Repeated surfaces stay distinct by source index. The authored lesson
// data is untouched; the same generic activity serves every build card.
function enhanceBuildCards() {
  const card = document.querySelector("#glon-root .build-card");
  if (!card || card.querySelector(".answer")) return;
  const bank = card.querySelector(".chips");
  if (!bank || bank.dataset.buildReady) return;
  const sourceChips = [...bank.children].filter((el) => el.classList.contains("chip"));
  if (!sourceChips.length) return;
  bank.dataset.buildReady = "1";
  const key = buildCardKey();
  const items = sourceChips.map((el, index) => ({
    index,
    surface: el.textContent.trim(),
    html: el.innerHTML,
  }));
  const seed = (card.querySelector(".build-prompt")?.textContent || "") + "|" + items.map((x) => x.surface).join("|") + "|" + (buildRenderSerial++);
  const order = buildTileOrder(items.length, seed);
  const targetSurfaces = items.map((x) => x.surface);
  bank.innerHTML = "";
  bank.classList.add("build-bank");
  bank.setAttribute("aria-label", "词块");
  const assembly = document.createElement("div");
  assembly.className = "build-assembly";
  assembly.setAttribute("data-build-assembly", "");
  assembly.innerHTML = "<div class='build-hint'>按顺序点击词块来组装句子。</div>";
  const tools = document.createElement("div");
  tools.className = "build-tools";
  const undo = document.createElement("button");
  undo.type = "button"; undo.className = "btn small"; undo.textContent = "撤销";
  const clear = document.createElement("button");
  clear.type = "button"; clear.className = "btn small"; clear.textContent = "清空";
  tools.append(undo, clear);
  bank.insertAdjacentElement("afterend", assembly);
  assembly.insertAdjacentElement("afterend", tools);
  const hint = assembly.querySelector(".build-hint");
  const feedback = document.createElement("div");
  feedback.className = "build-feedback";
  tools.insertAdjacentElement("beforebegin", feedback);
  const refresh = () => {
    const placed = [...assembly.querySelectorAll(".build-tile")];
    hint.hidden = placed.length > 0;
    const surfaces = placed.map((tile) => tile.dataset.buildSurface);
    if (surfaces.length) buildAttempts.set(key, surfaces); else buildAttempts.delete(key);
    if (surfaces.length < targetSurfaces.length) {
      feedback.textContent = "请排列全部词块。";
      feedback.className = "build-feedback";
      buildCorrect.delete(key);
    } else {
      const correct = surfaces.join("\u0000") === targetSurfaces.join("\u0000");
      buildCorrect.set(key, correct);
      feedback.textContent = correct ? "✓ 顺序正确。" : "还不对——移走一个词块再调整顺序。";
      feedback.className = "build-feedback " + (correct ? "correct" : "incorrect");
    }
  };
  const makeTile = (item) => {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "chip build-tile";
    tile.dataset.buildIndex = String(item.index);
    tile.dataset.buildSurface = item.surface;
    const holder = document.createElement("span");
    holder.innerHTML = item.html;
    holder.querySelectorAll("[data-lex-id]").forEach((el) => el.removeAttribute("data-lex-id"));
    holder.querySelectorAll("[data-seg-id]").forEach((el) => el.removeAttribute("data-seg-id"));
    tile.innerHTML = holder.innerHTML;
    tile.setAttribute("aria-label", "词块 " + item.surface);
    tile.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      if (tile.parentElement === bank) assembly.appendChild(tile);
      else bank.appendChild(tile);
      refresh();
    });
    return tile;
  };
  order.forEach((index) => bank.appendChild(makeTile(items[index])));
  undo.addEventListener("click", () => {
    const placed = [...assembly.querySelectorAll(".build-tile")];
    if (placed.length) { const last = placed[placed.length - 1]; bank.appendChild(last); refresh(); }
  });
  clear.addEventListener("click", () => {
    [...assembly.querySelectorAll(".build-tile")].forEach((tile) => bank.appendChild(tile));
    refresh();
  });
}

function showBuildAttempt(card) {
  const key = buildCardKey();
  const surfaces = buildAttempts.get(key);
  const answer = card.querySelector(".answer");
  if (!answer) return;
  const bank = card.querySelector(".chips");
  const assembly = card.querySelector(".build-assembly");
  const tools = card.querySelector(".build-tools");
  const prompt = card.querySelector(".prompt-en:not(.build-prompt)");
  if (bank) bank.hidden = true;
  if (assembly) assembly.remove();
  if (tools) tools.remove();
  if (prompt) prompt.hidden = true;
  if (!surfaces || !surfaces.length) return;
  if (answer.querySelector(".build-attempt")) return;
  const correct = buildCorrect.get(key);
  const attempt = document.createElement("div");
  attempt.className = "build-attempt " + (correct === true ? "correct" : correct === false ? "incorrect" : "");
  attempt.innerHTML = "<div class='build-attempt-label'>你的尝试</div><div class='build-attempt-tiles'>" +
    surfaces.map((surface) => "<span class='chip build-attempt-tile'>" + escHtml(surface) + "</span>").join("") +
    "</div>" + (correct === true ? "<div class='build-attempt-note'>✓ 顺序正确。</div>" : correct === false ? "<div class='build-attempt-note'>不是目标顺序。</div>" : "");
  answer.insertAdjacentElement("afterbegin", attempt);
}

function visibleRecallCard() {
  const cards = [...document.querySelectorAll("#glon-root .card.recall-card")];
  return cards.find((card) => card.getClientRects().length && card.querySelector(".answer")) || null;
}

function hideDuplicateEnglish() {
  // The prompt and the revealed translation are separate source fields and
  // must stay in the lesson bundle.  When a recall card uses the same text for
  // both, showing it twice adds no information.
  for (const card of document.querySelectorAll("#glon-root .card.recall-card")) {
    const prompt = card.querySelector(".prompt-en");
    const english = card.querySelector(".answer .english");
    if (!prompt || !english) continue;
    const cue = prompt.textContent.replace(/\s+/g, " ").trim();
    const translation = english.textContent.replace(/\s+/g, " ").trim();
    if (cue && cue === translation) english.classList.add("duplicate-english-hidden");
  }
}

function ensureReplayControl() {
  for (const row of document.querySelectorAll("#glon-root .card .audio, #glon-root .card .answer .audio")) {
    if (row.querySelector("[data-audio-replay]")) continue;
    const play = row.querySelector("[data-glon-event='audio-play']");
    const rid = play && play.getAttribute("data-glon-value");
    if (!rid) continue;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "replay-audio";
    b.setAttribute("data-audio-replay", rid);
    b.setAttribute("aria-label", "重听音频");
    b.textContent = "↺ 重听";
    row.appendChild(b);
  }
}

function playRecallAnswerOnce() {
  if (jumping || restoring || goalsVisible || !autoAnswerPlayback) return;
  const card = visibleRecallCard();
  if (!card) return;
  const play = card.querySelector(".answer .audio [data-glon-event='audio-play'], .answer [data-glon-event='audio-play']");
  const rid = play && play.getAttribute("data-glon-value");
  if (!rid) {
    setStatus("此答案暂无音频，请用答案旁的按钮重试");
    return;
  }
  // Restart deterministically.  The ordinary Play button toggles pause/resume;
  // reveal needs exactly one fresh playback even if the same clip was used on
  // an earlier card.
  if (currentAudio) { try { currentAudio.pause(); } catch (e) {} }
  audioState = "idle";
  answerAutoplayRid = rid;
  playAudio(rid, 1, card.querySelector(".answer .target")?.textContent || "");
}

function enhanceExplanationText() {
  for (const note of document.querySelectorAll("#glon-root .grammar-note")) {
    if (note.dataset.presentationEnhanced) continue;
    const raw = note.textContent || "";
    let html = escHtml(raw)
      .replace(/([\u3400-\u9fff]+)/g, '<span class="zh">$1</span>')
      .replace(/(\s*\+\s*)/g, ' <span class="op">+</span> ');
    note.innerHTML = html;
    note.dataset.presentationEnhanced = "1";
  }
}

function wrapCardMain() {
  const card = document.querySelector("#glon-root .card");
  if (!card || card.querySelector(".card-main")) return;
  const main = document.createElement("div");
  main.className = "card-main";
  const nav = card.querySelector(".nav");
  for (const child of [...card.children]) {
    if (child !== nav) main.appendChild(child);
  }
  card.insertBefore(main, nav || null);
}

function renderCue(slide) {
  const card = document.querySelector("#glon-root .card.recall-card");
  if (!card) return;
  let box = card.querySelector(".cue-box");
  if (!slide || !slide.cue || card.querySelector(".answer")) {
    if (box) box.remove();
    return;
  }
  if (!box) {
    box = document.createElement("div");
    box.className = "cue-box";
    box.innerHTML = "<button type='button' class='btn small cue-toggle' data-cue-toggle>显示提示</button>" +
      "<div class='cue-content' hidden></div>";
    const main = card.querySelector(".card-main");
    if (main) main.appendChild(box);
    else {
      const nav = card.querySelector(".nav");
      if (nav) card.insertBefore(box, nav); else card.appendChild(box);
    }
  }
  const content = box.querySelector(".cue-content");
  content.innerHTML = "<div class='cue-text'>" + escHtml(slide.cue.text || "") + "</div>" +
    (slide.cue.jyutping ? "<div class='cue-jyutping'>" + escHtml(slide.cue.jyutping) + "</div>" : "") +
    (slide.cue.english ? "<div class='cue-english'>" + escHtml(slide.cue.english) + "</div>" : "");
}

function renderAnswerKind(slide) {
  const card = document.querySelector("#glon-root .card.recall-card");
  if (!card || !slide || !slide.answerKind) return;
  const answer = card.querySelector(".answer");
  if (!answer) return;
  if (answer.querySelector(".answer-kind")) return;
  const badge = document.createElement("div");
  badge.className = "answer-kind";
  badge.textContent = slide.answerLabel || (slide.answerKind === "model" ? "参考答案（一种说法）" : "答案");
  answer.insertBefore(badge, answer.firstChild);
}

function startNarrationIfNeeded() {
  const plan = automaticNarrationPlan(currentNarrationPlan());
  if (jumping || restoring || goalsVisible || !plan.length || audioMuted) return;
  preloadNarration(plan);
  if (narrationStartedFor === narrationKey()) return;
  narrationStartedFor = narrationKey();
  playNarrationPlan("all");
}

function postRender() {
  // A popover must never outlive the render it describes (e.g. keyboard
  // navigation to another phrase), otherwise it shows stale lexical data.
  closeWordPop();
  updateProgress();
  decorateLexical();
  colouriseEnglish();
  colouriseTarget();
  ensureCardJyutping();
  ensureAnswerAudio();
  const buildCard = document.querySelector("#glon-root .build-card");
  if (buildCard && buildCard.querySelector(".answer")) showBuildAttempt(buildCard);
  else enhanceBuildCards();
  hideDuplicateEnglish();
  updateLessonChrome();
  applyPromptRoles();
  const currentSlide = lessonMeta && Array.isArray(lessonMeta.slides) ? lessonMeta.slides[currentContentIndex - 1] : null;
  const narrationPlan = currentNarrationPlan();
  renderCue(currentSlide);
  renderAnswerKind(currentSlide);
  if (narrationPlan.length) {
    const recall = document.querySelector("#glon-root .card.recall-card");
    const heading = recall && recall.querySelector(".teacher");
    if (heading) heading.remove();
  }
  updateNarrationBar();
  // A reveal is a one-shot request.  It is deliberately independent of the
  // general slide autoplay preference and can never leak into a later render.
  if (pendingRecallReveal) {
    const pending = pendingRecallReveal;
    pendingRecallReveal = null;
    if (!jumping && !restoring && !goalsVisible && pending.step === currentContentIndex) {
      playRecallAnswerOnce();
    }
  }
  // Narration is the teaching sequence for this card.  It replaces the general
  // target-audio autoplay so the two cannot overlap.
  enhanceExplanationText();
  wrapCardMain();
  startNarrationIfNeeded();
  if (!jumping && narrationPlan.length === 0 && autoPlay && audioState === "idle" && autoPlayStep !== currentContentIndex) {
    autoPlayStep = currentContentIndex;
    const b = document.querySelector("#glon-root [data-glon-event='audio-play']");
    if (b) b.click();
  }
}

function applyPromptRoles() {
  const slides = lessonMeta && Array.isArray(lessonMeta.slides) ? lessonMeta.slides : [];
  const slide = slides[currentContentIndex - 1];
  if (!slide || !slide.promptRoles) return;
  const card = document.querySelector("#glon-root .card.recall-card, #glon-root .card.build-card");
  if (!card) return;
  const prompt = card.querySelector(".prompt-en");
  if (!prompt || prompt.dataset.structured === "1") return;
  const roles = slide.promptRoles;
  const parts = [];
  const standalone = !roles.sentence && !roles.situation;
  if (roles.instruction) parts.push("<div class='prompt-instruction" + (standalone ? " prompt-instruction-standalone" : "") + "'>" + escHtml(roles.instruction) + "</div>");
  if (roles.situation) parts.push("<div class='prompt-situation'>" + escHtml(roles.situation) + "</div>");
  if (roles.sentence) parts.push("<div class='prompt-sentence'>" + escHtml(roles.sentence) + "</div>");
  if (roles.encouragement) parts.push("<div class='prompt-encouragement'>" + escHtml(roles.encouragement) + "</div>");
  if (!parts.length) return;
  prompt.innerHTML = parts.join("");
  prompt.classList.add("prompt-structured");
  prompt.dataset.structured = "1";
  const teacher = card.querySelector(".teacher");
  if (teacher) teacher.hidden = true;
}

function isRevealed() { return !!document.querySelector("#glon-root .answer, #glon-root .english"); }

// ---- GL-PED-2 contextual word exploration (hover/click/tap) ----------------
let wordPop = null;
let wordPinned = false;
let wordOpenedAt = 0;
let wordPopAnchor = null;
// After a navigation/restart render, the pointer can still be over the card
// when the new DOM appears.  Ignore hover for a moment so the freshly shown
// word does not immediately open a popover (e.g. after "Start again").
let suppressWordPopUntil = 0;
function closeWordPop() {
  if (wordPop) { wordPop.remove(); wordPop = null; }
  wordPopAnchor = null;
  activeCharWriter = null;
  wordPinned = false;
  wordOpenedAt = 0;
}
function expressionBounds(anchor) {
  const card = anchor.closest ? anchor.closest(".card") : null;
  if (!card) return anchor.getBoundingClientRect();
  const rects = [];
  for (const node of card.querySelectorAll(".target, .jyutping, .audio, .chips, .prompt-en")) {
    if (node.offsetParent === null) continue;
    const r = node.getBoundingClientRect();
    if (r.width || r.height) rects.push(r);
  }
  if (!rects.length) return anchor.getBoundingClientRect();
  return rects.reduce((a, r) => ({
    left: Math.min(a.left, r.left), top: Math.min(a.top, r.top),
    right: Math.max(a.right, r.right), bottom: Math.max(a.bottom, r.bottom),
  }), { left: rects[0].left, top: rects[0].top, right: rects[0].right, bottom: rects[0].bottom });
}
function placeWordPop(anchorEl) {
  if (!wordPop) return;
  const anchor = anchorEl || wordPopAnchor;
  if (!anchor || !anchor.isConnected) return;
  const margin = 8, gap = 10;
  const vw = window.innerWidth, vh = window.innerHeight;
  const nav = document.querySelector("#glon-root .card .nav");
  const navRect = nav ? nav.getBoundingClientRect() : null;
  const bar = document.querySelector(".bottom-bar");
  const barH = bar ? Math.max(0, bar.getBoundingClientRect().height) : 0;
  const usableBottom = Math.min(navRect ? navRect.top - gap : vh - barH, vh - barH) - margin;
  const block = expressionBounds(anchor);
  if (!wordPop.querySelector(".wp-close")) {
    const close = document.createElement("button");
    close.type = "button";
    close.className = "wp-close";
    close.setAttribute("aria-label", "关闭词语详情");
    close.textContent = "×";
    close.onclick = () => closeWordPop();
    wordPop.insertBefore(close, wordPop.firstChild);
    wordPop.setAttribute("role", "dialog");
    wordPop.setAttribute("aria-label", "词语详情");
  }
  wordPop.classList.remove("word-pop-lateral", "word-pop-anchored", "word-pop-sheet");
  wordPop.style.left = "auto";
  wordPop.style.right = "auto";
  wordPop.style.top = "auto";
  wordPop.style.bottom = "auto";
  wordPop.style.maxHeight = "none";
  const isChar = wordPop.classList.contains("char-mode");
  // Character explorer is a reading/study surface, not a word hint.  Give it
  // a stable, tall panel at every viewport, including short ones, so the
  // stroke stage and its controls remain usable.
  if (isChar) {
    wordPop.classList.add("word-pop-anchored");
    const panelW = Math.min(448, vw - margin * 2);
    const avail = Math.max(200, usableBottom - margin * 2);
    wordPop.style.width = panelW + "px";
    wordPop.style.left = Math.max(margin, Math.round((vw - panelW) / 2)) + "px";
    wordPop.style.top = margin + "px";
    wordPop.style.maxHeight = avail + "px";
    return;
  }
  const mobile = vw <= 700 ||
    (vh < 560 && vw < 1000) ||
    (window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
  if (mobile) {
    wordPop.classList.add("word-pop-sheet");
    wordPop.style.left = "0";
    wordPop.style.right = "0";
    wordPop.style.top = "auto";
    const sheetBottom = navRect ? vh - navRect.top + margin : barH + margin;
    wordPop.style.bottom = sheetBottom + "px";
    wordPop.style.width = "100%";
    wordPop.style.maxWidth = "none";
    wordPop.style.maxHeight = Math.max(180, Math.min(vh * 0.62, usableBottom - margin)) + "px";
    return;
  }
  wordPop.style.width = "";
  const naturalW = wordPop.offsetWidth;
  const naturalH = wordPop.offsetHeight;
  const width = Math.min(352, Math.max(240, naturalW));
  wordPop.style.width = Math.min(width, vw - margin * 2) + "px";

  if (vw >= 1100) {
    const card = anchor.closest ? anchor.closest(".card") : null;
    const lateralEl = (card && (card.querySelector(".target") || card.querySelector(".prompt-sentence"))) || anchor;
    const lateral = lateralEl.getBoundingClientRect();
    const rightSpace = vw - lateral.right - gap - margin;
    const leftSpace = lateral.left - gap - margin;
    const side = Math.max(rightSpace, leftSpace);
    const sideWidth = Math.min(width, side - gap);
    if (sideWidth >= 180) {
      const left = rightSpace >= leftSpace ? lateral.right + gap : lateral.left - gap - sideWidth;
      wordPop.classList.add("word-pop-lateral");
      wordPop.style.width = sideWidth + "px";
      const top = Math.max(margin, Math.min(lateral.top, usableBottom - margin - 120));
      wordPop.style.left = Math.max(margin, Math.min(left, vw - sideWidth - margin)) + "px";
      wordPop.style.top = top + "px";
      wordPop.style.maxHeight = Math.max(160, usableBottom - top - margin) + "px";
      return;
    }
  }
  wordPop.classList.add("word-pop-anchored");
  const maxW = Math.min(width, vw - margin * 2);
  wordPop.style.width = maxW + "px";
  const height = Math.min(naturalH, usableBottom - margin * 2);
  const belowTop = block.bottom + gap;
  const belowAvail = usableBottom - belowTop;
  const aboveBottom = block.top - gap;
  const aboveAvail = aboveBottom - margin;
  let top, available;
  if (Math.min(height, belowAvail) < 160 && aboveAvail > belowAvail) {
    available = Math.min(height, aboveAvail);
    top = aboveBottom - available;
  } else if (belowAvail < 160) {
    top = margin;
    available = usableBottom - margin * 2;
  } else {
    available = Math.min(height, belowAvail);
    top = belowTop;
  }
  available = Math.max(120, available);
  top = Math.max(margin, Math.min(top, usableBottom - available - margin));
  let left = block.left + (block.right - block.left) / 2 - maxW / 2;
  left = Math.max(margin, Math.min(left, vw - maxW - margin));
  wordPop.style.left = left + "px";
  wordPop.style.top = top + "px";
  wordPop.style.maxHeight = available + "px";
}

function showWord(el, ev) {
  // Prefer the lexical token under the pointer (GL-LEX-1). Segment ids are
  // per-phrase and a semantic group may span several words, so never use the
  // segment id alone to look up a word.
  // The event target is the actual word span; `el` is its enclosing semantic
  // group. Check the target first so a group that spans several words never
  // resolves to the wrong word.
  const targetLex = ev && ev.target && ev.target.closest
    ? ev.target.closest("[data-lex-id]") : null;
  const lexEl = targetLex || (el.closest ? el.closest("[data-lex-id]") : null);
  const lexId = lexEl && lexEl.getAttribute("data-lex-id");
  const word = lexId ? lexiconWordByRef(lexId) : null;
  if (word) { showLexWord(el, ev, lexId, word); return; }

  // Fallback for a lesson that has not yet been lexically annotated: show the
  // segment meaning only, and say so. Never fake word-level Jyutping/audio.
  const id = +el.getAttribute("data-seg-id");
  const text = el.textContent;
  const seg = SEGMENTS.find((s) => s.id === id && s.target === text);
  const gloss = seg ? seg.english : "";
  const chars = [...text].map((c) => "<span class='seg' data-seg-id='" + id + "'>" + escHtml(c) + "</span>").join("");
  closeWordPop();
  wordPop = document.createElement("div");
  wordPop.className = "word-pop";
  wordPop.innerHTML =
    "<div class='wp-target'>" + chars + "</div>" +
    (gloss ? "<div class='wp-gloss'>" + escHtml(gloss) + "</div>" : "<div class='wp-gloss wp-none'>暂无释义</div>") +
    "<div class='wp-note'>此词暂无词汇数据</div>";
  wordPopAnchor = el;
  wordOpenedAt = performance.now();
  document.body.appendChild(wordPop);
  placeWordPop(el, ev);
}

function showLexWord(el, ev, lexId, word) {
  const chars = (word.characters || []).map((c) => {
    const shown = displayedChar(c.char);
    return "<button type='button' class='wp-char' data-char='" + escAttr(shown) + "' aria-label='汉字笔顺和字形：" + escAttr(shown) + "'>" +
      "<span class='wp-char-han'>" + escHtml(shown) + "</span>" +
      "<span class='wp-char-jyut'>" + escHtml(c.jyutping) + "</span>" +
      "<span class='wp-char-gloss'>" + escHtml(c.gloss) + "</span>" +
      "<span class='wp-char-open'>笔顺 ›</span></button>";
  }).join("");
  const audio = word.audio
    ? "<button class='btn small wp-audio' data-word-audio='" + escAttr(word.audio) + "'>▶ 词语发音</button>"
    : "<div class='wp-note wp-none'>暂无词语录音</div>";
  closeWordPop();
  wordPop = document.createElement("div");
  wordPop.className = "word-pop";
  wordPop.innerHTML =
    "<div class='wp-target'>" + escHtml(displayedText(word.traditional)) + "</div>" +
    "<div class='wp-jyut'>" + escHtml(word.jyutping) + "</div>" +
    "<div class='wp-gloss'>" + escHtml(word.gloss) + "</div>" +
    (word.pos ? "<div class='wp-pos'>" + escHtml(word.pos) + "</div>" : "") +
    (chars ? "<div class='wp-char-explore' role='group' aria-label='笔顺和字形'><div class='wp-char-title'>笔顺和字形</div><div class='wp-char-hint'>点击汉字查看笔顺动画。</div><div class='wp-chars'>" + chars + "</div></div>" : "") +
    "<div class='wp-actions'>" + audio + "</div>";
  wordPopAnchor = el;
  wordOpenedAt = performance.now();
  document.body.appendChild(wordPop);
  placeWordPop(el, ev);
}


let hanziWriterPromise = null;
const charDataCache = Object.create(null);
let activeCharWriter = null;
let charRun = 0;

function ensureHanziWriter() {
  if (window.HanziWriter) return Promise.resolve(window.HanziWriter);
  if (hanziWriterPromise) return hanziWriterPromise;
  hanziWriterPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = glonVer(ASSET_BASE + "characters/vendor/hanzi-writer.min.js");
    script.onload = () => resolve(window.HanziWriter);
    script.onerror = () => reject(new Error("无法加载汉字笔顺动画库"));
    document.head.appendChild(script);
  });
  return hanziWriterPromise;
}

function charDataPath(char) {
  return ASSET_BASE + "characters/data/" + ("0000" + char.codePointAt(0).toString(16).toUpperCase()).slice(-4) + ".json";
}

async function loadCharData(char) {
  if (charDataCache[char]) return charDataCache[char];
  const res = await fetch(glonVer(charDataPath(char)), { cache: "no-cache" });
  if (!res.ok) throw new Error("暂时无法加载汉字数据");
  const data = await res.json();
  charDataCache[char] = data;
  return data;
}

function charFormLine(forms) {
  if (!forms) return "";
  const labels = [["traditional", "繁体"], ["simplified", "简体"], ["colloquial", "粤语口语"], ["literary", "书面语"]];
  return labels.filter(([k]) => forms[k] && forms[k] !== "undefined").map(([k, label]) => label + ": " + forms[k]).join(" · ");
}

function structureText(data) {
  const e = data.etymology;
  if (!e) return "尚未记录部件结构。";
  if (e.type === "pictophonetic") return "形声字。";
  return e.type ? e.type + "." : "尚未记录部件结构。";
}

function decompositionText(data) {
  const parts = data.decomposition ? [...data.decomposition].filter((c) => /[\u3400-\u9fff]/.test(c)) : [];
  return parts.length ? parts.join(" + ") : "未记录";
}

function memoryAidText(data) {
  const e = data.etymology || {};
  const components = data.decomposition ? [...data.decomposition].filter((c) => /[\u3400-\u9fff]/.test(c)) : [];
  const hint = String(data.mnemonic || e.hint || "").replace(/\u00a0/g, " ").trim();
  if (hint.length > 8) return hint;
  if (e.type === "pictophonetic" && (e.semantic || e.phonetic)) {
    return (e.semantic || "偏旁") + "提示字义；" + (e.phonetic || "另一部件") + "提示读音。";
  }
  if (components.length) return "由 " + components.join(" + ") + " 组成。";
  return "";
}

async function showCharacter(char) {
  if (!wordPop) return;
  const run = ++charRun;
  const original = wordPop.innerHTML;
  wordPop.classList.add("char-mode");
  wordPop.innerHTML = "<div class='char-loading'>正在加载 " + escHtml(char) + "…</div>";
  try {
    const data = await loadCharData(char);
    const components = data.decomposition ? [...data.decomposition].filter((c) => /[\u3400-\u9fff]/.test(c)) : [];
    const forms = charFormLine(data.forms);
    const structure = structureText(data);
    const decomposition = decompositionText(data);
    const memoryAid = memoryAidText(data);
    const sem = data.etymology && data.etymology.type === "pictophonetic"
      ? "<div><strong>形旁：</strong> " + escHtml(data.etymology.semantic || "—") + " · <strong>声旁：</strong> " + escHtml(data.etymology.phonetic || "—") + "</div>"
      : "";
    wordPop.innerHTML =
      "<div class='char-detail'>" +
      "<div class='char-detail-head'><button type='button' class='btn small char-back'>← " + escHtml(data.char) + "</button>" +
      "<span class='char-kicker'>汉字探索</span></div>" +
      "<div class='char-main'>" +
      "<div class='char-visual'><div id='char-anim' class='char-anim'></div>" +
      (data.strokeData
        ? "<div class='char-controls'><button type='button' class='btn small' data-char-action='replay'>重播</button><button type='button' class='btn small' data-char-action='pause'>暂停</button><button type='button' class='btn small' data-char-action='step'>下一笔</button><span id='char-stroke-status' class='char-status'>笔画 0 / " + data.strokeCount + "</span></div>"
        : "<div class='char-status char-unavailable'>" + escHtml(data.strokeDataReason || "暂无经过验证的笔顺数据。") + "</div>") +
      "</div>" +
      "<div class='char-facts'>" +
      "<div><strong>笔画：</strong> " + data.strokeCount + " · <strong>部首：</strong> " + escHtml(data.radical) + "</div>" +
      "<div><strong>部件：</strong> " + escHtml(decomposition) + "</div>" +
      sem +
      "<div class='char-etymology'><strong>结构：</strong> " + escHtml(structure) + "</div>" +
      (memoryAid ? "<div class='char-mnemonic'><strong>记忆提示：</strong> " + escHtml(memoryAid) + "</div>" : "") +
      "<div><strong>粤语：</strong> " + escHtml(data.jyutping || "—") + " · <strong>普通话：</strong> " + escHtml(data.mandarin || "—") + "</div>" +
      (forms ? "<div><strong>字形：</strong> " + escHtml(forms) + "</div>" : "") +
      "<div class='char-source'>笔顺图形：<a href='https://makemeahanzi.com/' target='_blank' rel='noopener noreferrer'>Make Me a Hanzi</a> " +
      "(hanzi-writer-data 2.0.1) · <a href='characters/vendor/ARPHICPL.TXT' target='_blank' rel='noopener'>Arphic Public License</a>. " +
      "汉字数据：<a href='characters/vendor/UNICODE-LICENSE.txt' target='_blank' rel='noopener'>Unicode Unihan (Unicode License)</a>. " +
      "动画：<a href='characters/vendor/HANZI-WRITER-LICENSE.txt' target='_blank' rel='noopener'>Hanzi Writer (MIT)</a>.</div>" +
      "<div class='char-disclaimer'>记忆提示仅用于学习联想，并非历史字源；结构说明来自汉字数据。</div>" +
      "</div></div></div>";
    placeWordPop();
    const back = wordPop.querySelector(".char-back");
    if (back) back.onclick = () => { wordPop.classList.remove("char-mode"); wordPop.innerHTML = original; placeWordPop(); };
    if (!data.strokeData) return;
    const Writer = await ensureHanziWriter();
    const stage = document.getElementById("char-anim");
    if (!stage || run !== charRun) return;
    const stageWidth = Math.max(132, Math.min(240, Math.floor(stage.clientWidth || 190)));
    const drawSize = Math.max(120, stageWidth - 2);
    const writer = Writer.create(stage, data.char, {
      width: drawSize, height: drawSize, padding: Math.max(10, Math.round(drawSize * 0.07)),
      showCharacter: false, showOutline: false,
      strokeColor: "#1f6feb", radicalColor: "#d9480f", highlightColor: "#ffd43b",
      charDataLoader: (ch, done) => done(data),
    });
    activeCharWriter = writer;
    let strokeIndex = 0;
    let animToken = 0;
    let timer = null;
    const status = document.getElementById("char-stroke-status");
    const updateStatus = () => { if (status) status.textContent = "笔画 " + strokeIndex + " / " + data.strokeCount; };
    const cancelAuto = () => { animToken++; if (timer) { clearTimeout(timer); timer = null; } };
    const animateNext = (token) => {
      if (run !== charRun || token !== animToken || strokeIndex >= data.strokeCount) return;
      const current = strokeIndex;
      const animation = writer.animateStroke(current, { onComplete: () => {
        if (run !== charRun || token !== animToken) return;
        strokeIndex = current + 1;
        updateStatus();
        if (strokeIndex < data.strokeCount) timer = setTimeout(() => animateNext(token), 140);
      }});
      if (animation && animation.catch) animation.catch(() => {});
    };
    const startAuto = async () => {
      cancelAuto();
      strokeIndex = 0;
      updateStatus();
      // animateStroke does not clear previously drawn strokes. Hide the
      // character first so Replay starts from a blank drawing area.
      const token = animToken;
      try { await writer.hideCharacter({ duration: 0 }); } catch (e) {}
      if (run !== charRun || token !== animToken) return;
      await new Promise((resolve) => setTimeout(resolve, 180));
      if (run !== charRun || token !== animToken) return;
      animateNext(token);
    };
    const replay = wordPop.querySelector("[data-char-action='replay']");
    if (replay) replay.onclick = startAuto;
    const pause = wordPop.querySelector("[data-char-action='pause']");
    if (pause) pause.onclick = () => {
      if (pause.dataset.paused === "1") { activeCharWriter.resumeAnimation(); pause.dataset.paused = "0"; pause.textContent = "暂停"; }
      else { activeCharWriter.pauseAnimation(); pause.dataset.paused = "1"; pause.textContent = "继续"; }
    };
    const step = wordPop.querySelector("[data-char-action='step']");
    if (step) step.onclick = () => {
      cancelAuto();
      if (run !== charRun || strokeIndex >= data.strokeCount) return;
      const current = strokeIndex;
      const animation = writer.animateStroke(current, { onComplete: () => {
        if (run !== charRun) return;
        strokeIndex = current + 1;
        updateStatus();
      }});
      if (animation && animation.catch) animation.catch(() => {});
    };
    updateStatus();
    startAuto();
  } catch (e) {
    wordPop.innerHTML = "<div class='char-detail'><div class='char-detail-head'><button type='button' class='btn small char-back'>← 返回</button></div><div class='char-status char-unavailable'>暂无汉字数据：" + escHtml(e.message) + "</div></div>";
    placeWordPop();
    const back = wordPop.querySelector(".char-back");
    if (back) back.onclick = () => { wordPop.classList.remove("char-mode"); wordPop.innerHTML = original; placeWordPop(); };
  }
}

// Word audio is separate from the sentence player: playing a word must not
// hijack the lesson audio button state.
let wordAudio = null;
function playWordAudio(resourceId) {
  const url = resolveAudioUrl(resourceId);
  if (!url) { setStatus("该词暂无录音：" + resourceId); return; }
  if (wordAudio) { try { wordAudio.pause(); } catch (e) {} }
  wordAudio = new Audio(url);
  wordAudio.playbackRate = 1;
  const p = wordAudio.play();
  if (p && p.catch) p.catch(() => setStatus("词语音频播放失败"));
  setStatus("正在播放词语 " + resourceId);
}
function setupWordExplore() {
  const root = document.getElementById("glon-root");
  if (!root) return;
  const find = (t) => t.closest(".seg[data-seg-id]");
  const coarsePointer = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
  root.addEventListener("mouseover", (e) => {
    if (coarsePointer || wordPinned || performance.now() < suppressWordPopUntil) return;
    const s = find(e.target);
    if (s && s.getAttribute("data-seg-id") !== "99") showWord(s, e);
  });
  root.addEventListener("mouseout", (e) => { if (!coarsePointer && !wordPinned && wordPop) closeWordPop(); });
  root.addEventListener("click", (e) => { const s = find(e.target); if (s && s.getAttribute("data-seg-id") !== "99") { e.stopPropagation(); showWord(s, e); wordPinned = true; } });
  root.addEventListener("touchstart", (e) => { const s = find(e.target); if (s && s.getAttribute("data-seg-id") !== "99") { showWord(s, e); wordPinned = true; } }, { passive: true });
  document.addEventListener("click", (e) => {
    const c = e.target.closest && e.target.closest("[data-char]");
    if (c && wordPop && wordPop.contains(c)) { e.stopPropagation(); showCharacter(c.getAttribute("data-char")); return; }
    const b = e.target.closest && e.target.closest("[data-word-audio]");
    if (b) playWordAudio(b.getAttribute("data-word-audio"));
    if (wordPop && !wordPop.contains(e.target)) {
      const onSegment = e.target.closest && e.target.closest(".seg[data-seg-id]");
      if (!onSegment && performance.now() - wordOpenedAt > 120) closeWordPop();
    }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeWordPop(); });
  window.addEventListener("resize", () => { if (wordPop) placeWordPop(); });
  document.addEventListener("scroll", (e) => {
    if (!wordPop) return;
    // Scrolling inside the popover (notably the character/stroke panel) must
    // keep its scroll position.  Re-running placement resizes/repositions the
    // panel and resets that scroll container to the top.
    if (e.target === wordPop || (e.target && wordPop.contains(e.target))) return;
    placeWordPop();
  }, true);
}

function setView(v) {
  const root = document.getElementById("glon-root");
  if (root) root.classList.toggle("view-practice", v === "practice");
  const l = document.getElementById("view-learn"), p = document.getElementById("view-practice");
  if (l) l.classList.toggle("active", v !== "practice");
  if (p) p.classList.toggle("active", v === "practice");
}
function toggleView() {
  const root = document.getElementById("glon-root");
  setView(root && root.classList.contains("view-practice") ? "learn" : "practice");
}

function applyTheme(t) {
  document.documentElement.setAttribute("data-theme", t);
  const cb = document.getElementById("theme-toggle");
  if (cb) cb.checked = t === "dark";
  localStorage.setItem("glon-theme", t);
}

function setupChrome() {
  const params = new URLSearchParams(location.search);
  const title = params.get("title");
  const idEl = document.getElementById("lesson-id");
  if (idEl) idEl.textContent = title || params.get("lesson") || "课程";
  const segsParam = params.get("segs");
  if (segsParam) {
    try {
      SEGMENTS = JSON.parse(new TextDecoder().decode(
        Uint8Array.from(atob(segsParam), (c) => c.charCodeAt(0))));
    } catch (e) { SEGMENTS = []; }
  }

  // Settings popover (closed by default; open state is never persisted, only
  // preferences are). Dismiss on outside tap, Escape, Done, or lesson change.
  const sBtn = document.getElementById("settings-btn"), sPop = document.getElementById("settings");
  const closeSettings = () => { if (sPop) sPop.hidden = true; if (sBtn) sBtn.setAttribute("aria-expanded", "false"); };
  if (sBtn && sPop) {
    sBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = sPop.hidden;
      sPop.hidden = !open;
      sBtn.setAttribute("aria-expanded", String(open));
    });
    document.addEventListener("click", (e) => {
      // Ignore programmatic clicks (for example the auto-play click issued by
      // postRender).  Only a real click outside the panel dismisses it.
      if (e.isTrusted === false) return;
      if (!sPop.hidden && !sPop.contains(e.target) && e.target !== sBtn) closeSettings();
    });
    const done = document.getElementById("settings-done");
    if (done) done.addEventListener("click", closeSettings);
  }
  // A lesson change (message from the parent, or a new document) closes the panel.
  window.addEventListener("message", (e) => {
    if (e.data && (e.data.type === "glon-lesson" || e.data.type === "glon-back")) closeSettings();
  });

  // Return to the course / lesson selection screen.
  const lessonsBtn = document.getElementById("lessons-btn");
  if (lessonsBtn) lessonsBtn.addEventListener("click", () => {
    if (window.parent && window.parent !== window) window.parent.postMessage({ type: "glon-back" }, "*");
    else location.href = "student/";
  });

  // Learn / Practice view switch.
  const vl = document.getElementById("view-learn"), vp = document.getElementById("view-practice");
  if (vl) vl.addEventListener("click", () => setView("learn"));
  if (vp) vp.addEventListener("click", () => setView("practice"));

  // Theme.
  const savedTheme = localStorage.getItem("glon-theme") || "light";
  applyTheme(savedTheme);
  const themeCb = document.getElementById("theme-toggle");
  if (themeCb) themeCb.addEventListener("change", () => applyTheme(themeCb.checked ? "dark" : "light"));

  // Auto-play audio (optional; disabled by default — classroom mode).
  const ap = document.getElementById("autoplay-toggle");
  autoPlay = localStorage.getItem("glon-autoplay") === "true";
  if (ap) { ap.checked = autoPlay; ap.addEventListener("change", () => { autoPlay = ap.checked; localStorage.setItem("glon-autoplay", String(autoPlay)); if (autoPlay) { autoPlayStep = null; postRender(); } }); }

  // Audio preferences are language-independent: instruction-language audio is
  // distinguished from the lesson's target language, not from Cantonese or
  // English by name.  All three default on, preserving existing behaviour.
  const legacyNarrationOff = localStorage.getItem("glon-narration") === "false";
  const hasSplitPreference = localStorage.getItem("glon-narrate-instruction") !== null ||
    localStorage.getItem("glon-narrate-target") !== null;
  narrateInstruction = localStorage.getItem("glon-narrate-instruction") !== "false";
  autoTargetNarration = localStorage.getItem("glon-narrate-target") !== "false";
  if (legacyNarrationOff && !hasSplitPreference) {
    narrateInstruction = false;
    autoTargetNarration = false;
  }
  autoAnswerPlayback = localStorage.getItem("glon-auto-answer") !== "false";

  const ni = document.getElementById("narrate-instruction-toggle");
  if (ni) {
    ni.checked = narrateInstruction;
    ni.addEventListener("change", () => {
      narrateInstruction = ni.checked;
      localStorage.setItem("glon-narrate-instruction", String(narrateInstruction));
      onNarrationPreferenceChange();
    });
  }
  const ntg = document.getElementById("narrate-target-toggle");
  if (ntg) {
    ntg.checked = autoTargetNarration;
    ntg.addEventListener("change", () => {
      autoTargetNarration = ntg.checked;
      localStorage.setItem("glon-narrate-target", String(autoTargetNarration));
      onNarrationPreferenceChange();
    });
  }
  const aa = document.getElementById("answer-autoplay-toggle");
  if (aa) {
    aa.checked = autoAnswerPlayback;
    aa.addEventListener("change", () => {
      autoAnswerPlayback = aa.checked;
      localStorage.setItem("glon-auto-answer", String(autoAnswerPlayback));
      if (!autoAnswerPlayback) stopAutomaticAnswer();
      else if (isRevealed()) playRecallAnswerOnce();
    });
  }

  // Explicit mute preference.  It suppresses automatic recall playback and
  // manual playback; the replay control stays visible so the student can
  // discover it after turning sound back on.
  audioMuted = localStorage.getItem("glon-audio-muted") === "true";
  const mt = document.getElementById("mute-toggle");
  if (mt) {
    mt.checked = audioMuted;
    mt.addEventListener("change", () => {
      audioMuted = mt.checked;
      localStorage.setItem("glon-audio-muted", String(audioMuted));
      if (audioMuted) {
        if (currentAudio) { try { currentAudio.pause(); } catch (e) {} }
        audioState = "idle";
        updateAudioButtons();
        setStatus("音频已静音——请在设置中开启声音后收听");
      } else {
        setStatus("已开启声音——点击重听播放");
      }
    });
  }

  // Script (Traditional/Simplified) — independent of font & pronunciation.
  const loadMap = () => fetch("script-map.json").then((r) => r.json()).then((m) => { SCRIPT_MAP = m.map || []; }).catch(() => {});
  const scriptSel = document.getElementById("script");
  const applyScript = (s) => {
    currentScript = s;
    localStorage.setItem("glon-script", s);
    if (scriptSel) scriptSel.value = s;
    const root = document.getElementById("glon-root");
    if (root) {
      for (const t of root.querySelectorAll(".target[data-orig], .word-han[data-orig]"))
        t.innerHTML = t.getAttribute("data-orig");
    }
    colouriseTarget();
  };
  loadMap().then(() => {
    // Cantonese currently teaches Traditional only. Simplified conversion and
    // its data remain available, but the option is hidden until explicitly
    // re-enabled for a course.
    const simplifiedAvailable = !!(scriptSel && [...scriptSel.options].some((o) => o.value === "simplified"));
    let saved = localStorage.getItem("glon-script") || "traditional";
    if (!simplifiedAvailable && saved === "simplified") saved = "traditional";
    if (scriptSel) scriptSel.value = saved;
    currentScript = saved;
    if (scriptSel) scriptSel.addEventListener("change", () => applyScript(scriptSel.value));
  });

  // Keyboard navigation.
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { closeSettings(); return; }
    if (e.target && e.target.matches && e.target.matches("input,select,textarea")) return;
    const k = e.key;
    if (k === "ArrowLeft") { event("prev"); e.preventDefault(); }
    else if (k === "ArrowRight" || k === " ") {
      const hasReveal = document.querySelector("#glon-root [data-glon-event='reveal']");
      if (isRevealed() || !hasReveal) event("next"); else event("reveal");
      e.preventDefault();
    } else if (k === "1") { const b = document.querySelector("[data-glon-event='audio-play']"); if (b) b.click(); }
    else if (k === "2") { const b = document.querySelector("[data-glon-event='audio-slow']"); if (b) b.click(); }
  });
}

// ---- wiring ---------------------------------------------------------------
function phraseText() { const el = document.querySelector(".target"); return el ? el.textContent : ""; }

document.addEventListener("click", (ev) => {
  const cue = ev.target.closest("[data-cue-toggle]");
  if (cue) {
    const box = cue.closest(".cue-box");
    const content = box && box.querySelector(".cue-content");
    if (content) {
      content.hidden = !content.hidden;
      cue.textContent = content.hidden ? "显示提示" : "隐藏提示";
    }
    return;
  }
  const narration = ev.target.closest("[data-narration-play]");
  if (narration) { playNarrationPlan("all"); return; }
  const replay = ev.target.closest("[data-audio-replay]");
  if (replay) { replayAudio(replay.getAttribute("data-audio-replay")); return; }
  const t = ev.target.closest("[data-glon-event]");
  if (!t) return;
  const name = t.getAttribute("data-glon-event");
  const value = t.getAttribute("data-glon-value") || "";
  if (name === "audio-play") { playAudio(value, currentRate, phraseText()); return; }
  if (name === "audio-slow") { playAudio(value, 0.75, phraseText()); return; }
  event(name);
});

// Jyutping / English visibility toggles (presentation only; Glon emits both,
// CSS hides them; the toggle flips a class on the root).
function setupToggles() {
  const root = document.getElementById("glon-root");
  const jp = document.getElementById("toggle-jyutping");
  const en = document.getElementById("toggle-english");
  if (jp) jp.addEventListener("change", () => root.classList.toggle("hide-jyutping", !jp.checked));
  if (en) en.addEventListener("change", () => root.classList.toggle("hide-english", !en.checked));
  const sizeInc = document.getElementById("size-inc");
  const sizeDec = document.getElementById("size-dec");
  const applySize = (delta) => {
    const cur = parseFloat(getComputedStyle(root).getPropertyValue("--target-size")) || 5.5;
    const next = Math.min(9, Math.max(2, cur + delta));
    closeWordPop();
    suppressWordPopUntil = performance.now() + 500;
    root.style.setProperty("--target-size", next + "rem");
    localStorage.setItem("glon-target-size", String(next));
  };
  if (sizeInc) sizeInc.addEventListener("click", () => applySize(0.5));
  if (sizeDec) sizeDec.addEventListener("click", () => applySize(-0.5));
  const savedSize = localStorage.getItem("glon-target-size");
  if (savedSize) root.style.setProperty("--target-size", savedSize + "rem");
  const sp = document.getElementById("speed");
  if (sp) sp.addEventListener("change", () => { currentRate = parseFloat(sp.value) || 1.0; if (narrationAudio) { try { narrationAudio.playbackRate = currentRate; } catch (e) {} } });
  // Display mode: ordinary / jyutping / annotated (Canto font, lazy).
  const mode = document.getElementById("mode");
  if (mode) {
    let fontLoading = false;
    function ensureFont() {
      if (fontLoading || !document.fonts) return;
      fontLoading = true;
      // Preload at the size the annotated target actually uses: loading a
      // second, unrelated 16px instance of this large font was wasteful.
      const target = document.querySelector("#glon-root .card .target");
      const size = target ? getComputedStyle(target).fontSize : "88px";
      document.fonts.load(size + " CantoFont").catch(() => {});
    }
    const apply = (m) => {
      // A display change reflows the card under the pointer; drop any popover
      // and ignore the resulting hover so it does not open by itself.
      closeWordPop();
      suppressWordPopUntil = performance.now() + 500;
      root.classList.remove("mode-ordinary", "mode-jyutping", "mode-annotated", "mode-natural");
      root.classList.add("mode-" + m);
      if (m === "annotated" || m === "natural") ensureFont();
    };
    const saved = localStorage.getItem("glon-display-mode");
    if (saved) mode.value = saved;
    apply(mode.value || "jyutping");
    applyMode = () => { apply(mode.value || "jyutping"); localStorage.setItem("glon-display-mode", mode.value); };
    mode.addEventListener("change", () => applyMode());
  }
}

function start() {
  const params = new URLSearchParams(location.search);
  currentLessonId = params.get("lessonId") || params.get("lesson") || "";
  classroomMode = params.get("classroom") === "1";
  adaptiveKey = adaptiveStorageKey();
  setupToggles();
  setupChrome();
  setupWordExplore();
  const lesson = params.get("lesson") || "duration-001";
  boot(lesson).catch((e) => { setStatus("Error: " + e.message); console.error(e); });
}

if (document.readyState === "loading") {
  window.addEventListener("DOMContentLoaded", start);
} else {
  start();
}
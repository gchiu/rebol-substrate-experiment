// GL-UX-1 student shell: Mango-referenced pathway, lesson launch, review.
// Learning/teaching policy still lives in the Glon engines; this file owns the
// course/unit presentation, local learner progress and the iframe bridge.
"use strict";
const L = window.Learner;
const DAY = L.DAY_MS;
let profiles = [], current = null, accountLocked = false;
// A page restored from the back/forward cache may contain the previous
// account's DOM.  Never trust it: re-enter through the session check.
window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });
let selectedUnitId = "";
let selectedMainUnitId = "";
let activeLesson = null;
let reviewBusy = false;
const bundleCache = Object.create(null);
const vocabCache = Object.create(null);
const metaCache = Object.create(null);
let reviewLexicon = null;
let reviewLexiconPromise = null;
let reviewAudioManifest = {};
let reviewAudioByText = {};
const REVIEW_MAX_CARDS = 30;
const REVIEW_MAX_MS = 5 * 60 * 1000;
let reviewSession = { active: false, total: 0, done: 0, card: 1, startedAt: 0, queue: [], retry: [] };
// Test/diagnostic view of the authoritative in-memory state.  Read-only.
window.__glonState = () => ({ profiles, current });
async function ensureReviewLexicon() {
  if (reviewLexicon) return reviewLexicon;
  if (!reviewLexiconPromise) {
    const lexiconFetch = fetch(window.glonVer("../lexicon.json"))
      .then((r) => r.ok ? r.json() : { words: [], lessons: {} });
    const audioFetch = fetch("../audio/manifest.json", { cache: "no-cache" })
      .then((r) => r.ok ? r.json() : { entries: [] })
      .catch(() => ({ entries: [] }));
    reviewLexiconPromise = Promise.all([lexiconFetch, audioFetch]).then(([d, m]) => {
      const words = Object.fromEntries((d.words || []).map((w) => [w.id, w]));
      const expressions = {};
      for (const info of Object.values(d.lessons || {})) {
        for (const phrase of Object.values((info && info.phrases) || {})) {
          const target = phrase.target || (phrase.tokens || []).map((t) => t.surface).join("");
          const key = L.normalizeExpression(target);
          if (!key || expressions[key]) continue;
          const readings = (phrase.tokens || []).map((t) => {
            const w = t.lexId && words[t.lexId];
            return w && w.jyutping ? w.jyutping : "";
          }).filter(Boolean);
          expressions[key] = { target, reading: readings.join(" ") };
        }
      }
      reviewAudioManifest = Object.fromEntries((m.entries || []).map((e) => [e.resourceId, e]));
      reviewAudioByText = {};
      for (const e of (m.entries || [])) {
        const key = L.normalizeExpression(e.text || "");
        if (key && !reviewAudioByText[key]) reviewAudioByText[key] = e.resourceId;
      }
      reviewLexicon = { words, lessons: d.lessons || {}, expressions };
      return reviewLexicon;
    }).catch(() => { reviewLexicon = { words: {}, lessons: {}, expressions: {} }; reviewAudioManifest = {}; reviewAudioByText = {}; return reviewLexicon; });
  }
  return reviewLexiconPromise;
}
let expressionMeanings = null;
let expressionMeaningsPromise = null;
async function ensureExpressionMeanings() {
  if (expressionMeanings) return expressionMeanings;
  if (!expressionMeaningsPromise) {
    expressionMeaningsPromise = (async () => {
      const map = {};
      for (const les of ALL_LESSONS) {
        try {
          let src = bundleCache[les.bundle];
          if (!src) {
            const r = await fetch(window.glonVer("../bundles/" + bundleFile(les.bundle)));
            if (!r.ok) continue;
            src = await r.text();
            bundleCache[les.bundle] = src;
          }
          const meta = metaCache[les.id] || parseLessonMeta(src, les);
          metaCache[les.id] = meta;
          for (const phrase of meta.phrases || []) {
            const key = L.normalizeExpression(phrase.target || "");
            if (key && phrase.english && !map[key]) map[key] = phrase.english;
          }
        } catch (_) {}
      }
      return map;
    })();
    expressionMeaningsPromise = expressionMeaningsPromise.then((map) => { expressionMeanings = map; return map; });
  }
  return expressionMeaningsPromise;
}

function reviewAudioFor(lexId, term, reading) {
  if (lexId) {
    const w = reviewLexicon && reviewLexicon.words[lexId];
    if (w) return w.audio || "";
  }
  // Exact written form (and verified pronunciation when supplied) first.
  const found = reviewLexicon && Object.values(reviewLexicon.words).find((x) =>
    x.traditional === term && (!reading || x.jyutping === reading));
  if (found && found.audio) return found.audio;
  const byText = reviewAudioByText[L.normalizeExpression(term)];
  return byText || "";
}
function reviewAudioUrl(resourceId) {
  const e = resourceId && reviewAudioManifest[resourceId];
  if (!e) return null;
  const version = e.generatedAt || e.revision || "";
  return "../" + e.url + (version ? (e.url.includes("?") ? "&" : "?") + "v=" + version : "");
}
function isTechnicalWord(pos, gloss) {
  return /particle|classifier|aspect|marker|possessive|relative|structural|auxiliary|conjunction/i.test(String(pos || "") + " " + String(gloss || ""));
}
function reviewContextFor(meta, tokenIndex) {
  const tokens = (meta && meta.tokens) || [];
  if (!tokens.length || tokenIndex < 0) return "";
  return tokens.map((t, i) => i === tokenIndex ? "＿＿" : t.surface).join("");
}

// Course/unit/lesson catalog is data, not application logic. Adding a lesson
// means adding a curriculum.json entry plus its generated bundle/assets.
let COURSE = null;
let MAIN_UNITS = [];
let MAIN_BY_ID = {};
let UNITS = [];
let ALL_LESSONS = [];
let BY_ID = {};
let DEFAULT_UNIT_ID = "";
let DEFAULT_MAIN_UNIT_ID = "";
let PREVIEW = null;

// The course carries the target language code explicitly.  The name map is a
// fallback for older curricula that only carry a human-readable language name;
// the player itself never assumes Cantonese.
const LANGUAGE_CODE_BY_NAME = {
  cantonese: "yue",
  mandarin: "cmn",
  chinese: "zh",
  english: "en",
};
function courseTargetLanguage() {
  if (COURSE && COURSE.targetLanguage) return String(COURSE.targetLanguage);
  const name = String((COURSE && COURSE.language) || "").trim().toLowerCase();
  return LANGUAGE_CODE_BY_NAME[name] || "";
}
function courseTargetLanguageLabel() {
  return (COURSE && (COURSE.language || COURSE.targetLanguage)) || "目标语言";
}

async function loadCurriculum() {
  const res = await fetch(window.glonVer("curriculum.json"));
  if (!res.ok) throw new Error("curriculum " + res.status);
  const data = await res.json();
  COURSE = data.course;
  window.__GLON_COURSE_ID = COURSE.id;
  UNITS = Array.isArray(data.units) ? data.units : [];
  MAIN_UNITS = Array.isArray(data.mainUnits) && data.mainUnits.length
    ? data.mainUnits
    : [{ id: "main-1", number: 1, title: "课程", status: "preview" }];
  MAIN_BY_ID = Object.fromEntries(MAIN_UNITS.map((m) => [m.id, m]));
  for (const unit of UNITS) if (!unit.mainUnitId) unit.mainUnitId = MAIN_UNITS[0].id;
  PREVIEW = data.preview || null;
  DEFAULT_UNIT_ID = data.defaultUnitId || (UNITS[0] && UNITS[0].id) || "";
  DEFAULT_MAIN_UNIT_ID = data.defaultMainUnitId
    || (unitById(DEFAULT_UNIT_ID) || {}).mainUnitId
    || (MAIN_UNITS[0] && MAIN_UNITS[0].id) || "";
  selectedMainUnitId = DEFAULT_MAIN_UNIT_ID;
  selectedUnitId = DEFAULT_UNIT_ID;
  ALL_LESSONS = UNITS.flatMap((u) => u.lessons.map((l) => ({
    ...l, unitId: u.id, unitTitle: u.title, unitNumber: u.number,
    unitStatus: u.status, mainUnitId: u.mainUnitId,
    mainUnitTitle: (MAIN_BY_ID[u.mainUnitId] || {}).title || "",
    mainUnitNumber: (MAIN_BY_ID[u.mainUnitId] || {}).number || "",
  })));
  BY_ID = Object.fromEntries(ALL_LESSONS.map((l) => [l.id, l]));
}

function setStatus(s) { const el = document.getElementById("status"); if (el) el.textContent = s; }
function bundleFile(bundle) { return /\.glon$/.test(bundle || "") ? bundle : bundle + ".glon"; }
function save() { if (accountLocked || !current) return; L.saveProfile(current); }
function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
function unesc(s) { return String(s).replace(/\\"/g, '"').replace(/\\\\/g, "\\"); }

function extractBlock(src, marker) {
  const i = src.indexOf(marker);
  if (i < 0) return "";
  let j = i + marker.length, depth = 1; const start = j;
  for (; j < src.length && depth > 0; j++) {
    const c = src[j];
    if (c === '"') { j++; while (j < src.length) { if (src[j] === "\\") { j += 2; continue; } if (src[j] === '"') break; j++; } }
    else if (c === "[") depth++;
    else if (c === "]") depth--;
  }
  return src.slice(start, j - 1);
}
function parseSegments(src) {
  const block = extractBlock(src, "'segments reduce [");
  const out = [];
  const re = /reduce\s*\[(\d+)\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\]/g;
  let m; while ((m = re.exec(block))) out.push({ id: +m[1], target: unesc(m[2]), english: unesc(m[3]) });
  return out;
}
function parseVocab(src) {
  const block = extractBlock(src, "'vocab reduce [");
  const out = [];
  const re = /reduce\s*\[\s*(\d+)\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*\]/g;
  let m; while ((m = re.exec(block))) out.push({ id: +m[1], term: unesc(m[2]), reading: unesc(m[3]), gloss: unesc(m[4]) });
  return out;
}
function parseGrammar(src) {
  const block = extractBlock(src, "'grammar reduce [");
  const out = [];
  const re = /reduce\s*\[\s*(\d+)\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*\]/g;
  let m; while ((m = re.exec(block))) out.push({ id: +m[1], term: unesc(m[2]), note: unesc(m[3]) });
  return out;
}
function parsePhrases(src) {
  const out = [];
  const re = /'id\s+(\d+)\s*'target\s+"((?:[^"\\]|\\.)*)"\s*'english\s+"((?:[^"\\]|\\.)*)"/g;
  let m; while ((m = re.exec(src))) out.push({ id: +m[1], target: unesc(m[2]), english: unesc(m[3]) });
  return out;
}
function parseProgressive(src) {
  const block = extractBlock(src, "progressive: reduce [");
  if (!block) return null;
  const seqBlock = extractBlock(block, "'sequence reduce [");
  const sequence = (seqBlock.match(/-?\d+/g) || []).map(Number);
  const tokenBlock = extractBlock(block, "'token reduce [");
  const tokenRe = /reduce\s*\[\s*'surface\s+"((?:[^"\\]|\\.)*)"\s*'lexId\s+"((?:[^"\\]|\\.)*)"\s*'segment\s+(\d+)\s*'reading\s+"((?:[^"\\]|\\.)*)"\s*'gloss\s+"((?:[^"\\]|\\.)*)"\s*'pos\s+"((?:[^"\\]|\\.)*)"\s*'audio\s+"((?:[^"\\]|\\.)*)"[^\]]*\]/g;
  const tokens = [];
  let tm;
  while ((tm = tokenRe.exec(tokenBlock))) {
    tokens.push({
      surface: unesc(tm[1]), lexId: unesc(tm[2]), segment: +tm[3],
      reading: unesc(tm[4]), gloss: unesc(tm[5]), pos: unesc(tm[6]), audio: unesc(tm[7]),
    });
  }
  const surfaces = tokens.map((t) => t.surface);
  const english = (block.match(/'english\s+"((?:[^"\\]|\\.)*)"/) || [])[1] || "";
  const grammarBlock = extractBlock(block, "'grammar reduce [");
  const grammarNotes = [...grammarBlock.matchAll(/'note\s+"((?:[^"\\]|\\.)*)"/g)].map((m) => unesc(m[1]));
  return { sequence, surfaces, tokens, grammarNotes, english: unesc(english) };
}
function slideForCode(code, surfaces) {
  const surface = (i) => surfaces[i] || ("word " + (i + 1));
  if (code === 1) return { type: "Exposure", text: "完成句子" };
  if (code >= 10 && code < 20) return { type: "Vocabulary", text: "新词 · " + surface(code - 10) };
  if (code >= 20 && code < 30) return { type: "Recall", text: "回忆 · " + surface(code - 20) };
  if (code >= 30 && code < 40) return { type: "Grammar", text: "语法说明 " + (code - 29) };
  if (code >= 40 && code < 50) return { type: "Review", text: "复习 · " + surface(code - 40) };
  if (code >= 50 && code < 60) return { type: "Build phrase", text: "组句 " + (code - 49) };
  if (code === 60) return { type: "Production", text: "组装句子" };
  if (code >= 70 && code < 80) return { type: "Substitution", text: "替换 " + (code - 69) };
  if (code === 80) return { type: "Practice", text: "自适应复习" };
  return { type: "Activity", text: "活动" };
}

function bundleHash(text) {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}

function parseCards(src, les) {
  if (!src.includes("cards: reduce [")) return null;
  const block = extractBlock(src, "cards: reduce [");
  if (!block) return null;
  const titleMatch = src.match(/lesson-title:\s*"((?:[^"\\]|\\.)*)"/);
  const objectiveMatch = src.match(/lesson-objective:\s*"((?:[^"\\]|\\.)*)"/);
  const title = titleMatch ? unesc(titleMatch[1]) : les.title;
  const objective = objectiveMatch ? unesc(objectiveMatch[1]) : "";
  const lex = reviewLexicon && reviewLexicon.words ? reviewLexicon.words : {};
  const bySurface = {};
  for (const w of Object.values(lex)) {
    if (w.traditional) bySurface[w.traditional] = w;
    if (w.simplified) bySurface[w.simplified] = w;
  }
  const tokenList = [], seen = new Set(), slides = [], phrases = [], grammarGoals = [];
  function resolveToken(surface, explicitLex, explicitAudio) {
    const w = (explicitLex && lex[explicitLex]) || bySurface[surface] || null;
    const lexId = w ? w.id : (explicitLex || ("w:" + surface));
    return {
      surface,
      lexId,
      segment: tokenList.length + 1,
      reading: w ? w.jyutping || "" : "",
      gloss: w ? w.gloss || "" : "",
      pos: w ? w.pos || "" : "",
      audio: explicitAudio || (w && w.audio) || "",
    };
  }
  function addToken(t) {
    if (!t.surface) return;
    const key = t.lexId || t.surface;
    if (seen.has(key)) return;
    seen.add(key);
    tokenList.push(t);
  }
  function addPhrase(target, english) {
    if (target) phrases.push({ id: phrases.length + 1, target, english: english || "" });
  }
  const lines = block.split(/\r?\n/);
  for (const raw of lines) {
    const line = raw.trim();
    if (!line) continue;
    let m;
    if ((m = line.match(/^introduce\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$/))) {
      const target = unesc(m[1]), english = unesc(m[2]), lx = unesc(m[3]), audio = unesc(m[4]);
      slides.push({ type: "Introduce", text: target });
      addToken(resolveToken(target, lx, audio));
      addPhrase(target, english);
    } else if ((m = line.match(/^listen\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$/))) {
      const target = unesc(m[1]), english = unesc(m[2]), audio = unesc(m[3]);
      slides.push({ type: "Listen", text: english || target });
      addToken(resolveToken(target, "", audio));
      addPhrase(target, english);
    } else if ((m = line.match(/^recall\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$/))) {
      const prompt = unesc(m[1]), target = unesc(m[2]), english = unesc(m[3]), audio = unesc(m[4]);
      slides.push({ type: "Recall", text: prompt });
      addToken(resolveToken(target, "", audio));
      addPhrase(target, english);
    } else if ((m = line.match(/^explain\s+"((?:[^"\\]|\\.)*)"\s*$/))) {
      const text = unesc(m[1]);
      slides.push({ type: "Explain", text });
      const instructional = /^(Instruction|Practice):/.test(text);
      if (text && !instructional && !grammarGoals.includes(text)) grammarGoals.push(text);
    } else if ((m = line.match(/^build\s+\[([^\]]*)\]\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$/))) {
      const toks = [...m[1].matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((x) => unesc(x[1]));
      const target = unesc(m[2]), english = unesc(m[3]), audio = unesc(m[4]);
      slides.push({ type: "Build", text: target });
      for (const tok of toks) addToken(resolveToken(tok, "", ""));
      addPhrase(target, english);
    } else if ((m = line.match(/^character\s+"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"\s*$/))) {
      const target = unesc(m[1]), lx = unesc(m[2]);
      slides.push({ type: "Character", text: target });
      addToken(resolveToken(target, lx, ""));
      addPhrase(target, "");
    } else if (/^review\s*$/.test(line)) {
      slides.push({ type: "Review", text: "复习" });
    } else if ((m = line.match(/^narrate\s+\[([^\]]*)\]\s*$/))) {
      // A narration directive belongs to the preceding card and never creates
      // a slide.  Segments are written as "en:text" or "yue:text".
      const segments = [...m[1].matchAll(/"((?:[^"\\]|\\.)*)"/g)]
        .map((x) => unesc(x[1]))
        .map((value) => {
          const at = value.indexOf(":");
          if (at < 1) return null;
          const lang = value.slice(0, at).trim();
          const text = value.slice(at + 1).trim();
          return lang && text ? { lang, text } : null;
        })
        .filter(Boolean);
      const previous = slides[slides.length - 1];
      if (previous && segments.length) previous.narration = (previous.narration || []).concat(segments);
    }
  }
  if (!slides.length) return null;
  const first = phrases[0] || {};
  // The same expression appears in introduce/listen/recall slides, so the raw
  // phrase list repeats English goals.  Keep the first spelling of each goal
  // and never repeat the objective.
  const seenConversational = new Set();
  const conversationalGoals = [];
  for (const text of [objective, ...phrases.map((p) => p.english || p.target)]) {
    if (conversationalGoals.length >= 4) break;
    const value = String(text || "").replace(/^(Example answer|Model answer|Answer):\s*/i, "").trim();
    if (!value) continue;
    const key = value.toLowerCase();
    if (seenConversational.has(key)) continue;
    seenConversational.add(key);
    conversationalGoals.push(value);
  }
  const seenGrammar = new Set();
  const grammar = [];
  for (const text of grammarGoals) {
    if (grammar.length >= 4) break;
    const value = String(text || "").trim();
    if (!value) continue;
    const key = value.toLowerCase();
    if (seenGrammar.has(key) || seenConversational.has(key)) continue;
    seenGrammar.add(key);
    grammar.push(value);
  }
  return {
    courseTitle: COURSE.title, unitTitle: les.unitTitle, unitNumber: les.unitNumber,
    mainUnitTitle: les.mainUnitTitle || "", mainUnitNumber: les.mainUnitNumber || "",
    lessonLabel: les.label, lessonTitle: title, objective,
    grammarGoals: grammar,
    conversationalGoals,
    slides, phrases,
    vocab: tokenList.map((t, i) => ({ id: i + 1, term: t.surface, reading: t.reading, gloss: t.gloss, audio: t.audio, lexId: t.lexId })),
    tokens: tokenList,
    english: first.english || first.target || "",
    totalSlides: slides.length,
    source: "cards",
    bundleHash: bundleHash(src),
  };
}

async function loadPromptRoles(lessonId, meta) {
  if (!meta || !Array.isArray(meta.slides)) return;
  try {
    const res = await fetch(window.glonVer("../prompt-roles/" + encodeURIComponent(lessonId) + ".json"), { cache: "no-cache" });
    if (!res.ok) return;
    const plan = await res.json();
    for (const card of (plan.cards || [])) {
      const slide = meta.slides[(card.slide || 0) - 1];
      if (slide && card.roles) slide.promptRoles = card.roles;
    }
  } catch (e) {
    console.warn("[prompt-roles] unavailable", e.message);
  }
}

async function loadNarrationSidecar(lessonId, meta) {
  if (!meta || !meta.bundleHash || !Array.isArray(meta.slides)) return;
  try {
    const res = await fetch(window.glonVer("../narration/" + encodeURIComponent(lessonId) + ".json"), { cache: "no-cache" });
    if (!res.ok) return;
    const plan = await res.json();
    if (plan.bundleHash !== meta.bundleHash) {
      console.warn("[narration] sidecar does not match lesson content", lessonId);
      for (const slide of meta.slides) delete slide.narration;
      return;
    }
    for (const card of (plan.cards || [])) {
      const slide = meta.slides[(card.slide || 0) - 1];
      if (!slide || !Array.isArray(slide.narration)) continue;
      for (let i = 0; i < card.segments.length && i < slide.narration.length; i++) {
        const planned = card.segments[i], inline = slide.narration[i];
        if (planned.lang === inline.lang && planned.text === inline.text && planned.audio) inline.audio = planned.audio;
      }
      slide.narration = slide.narration.filter((segment) => segment.audio);
      if (!slide.narration.length) delete slide.narration;
      if (card.cue) slide.cue = card.cue;
      if (card.answerKind) slide.answerKind = card.answerKind;
      if (card.answerLabel) slide.answerLabel = card.answerLabel;
    }
    if (plan.goals) {
      if (Array.isArray(plan.goals.conversational)) meta.conversationalGoals = plan.goals.conversational.slice();
      if (Array.isArray(plan.goals.grammar)) meta.grammarGoals = plan.goals.grammar.slice();
    }
  } catch (e) {
    console.warn("[narration] sidecar unavailable", e.message);
  }
}

function parseLessonMeta(src, les) {
  const cardMeta = parseCards(src, les);
  if (cardMeta) return cardMeta;
  const title = (src.match(/'title\s+"((?:[^"\\]|\\.)*)"/) || [])[1] || les.title;
  const objective = (src.match(/'objective\s+"((?:[^"\\]|\\.)*)"/) || [])[1] || "";
  const grammar = parseGrammar(src);
  const vocab = parseVocab(src);
  const phrases = parsePhrases(src);
  const progressive = parseProgressive(src);
  let slides = [];
  if (progressive && progressive.sequence.length) {
    slides = progressive.sequence.map((code) => slideForCode(code, progressive.surfaces));
  } else {
    slides = phrases.map((p, i) => ({ type: "Conversation", text: p.english || p.target || ("Phrase " + (i + 1)) }));
  }
  let grammarGoals = grammar.map((g) => g.note).filter(Boolean);
  if (!grammarGoals.length && progressive) grammarGoals = progressive.grammarNotes.slice(0, 4);
  const conversational = [];
  const addConversational = (text) => {
    const value = String(text || "").trim();
    if (!value) return;
    if (conversational.some((item) => item.toLowerCase() === value.toLowerCase())) return;
    conversational.push(value);
  };
  addConversational(objective);
  if (vocab.length) addConversational("Learn the new words: " + vocab.slice(0, 4).map((v) => v.term).join("、") + ".");
  if (phrases.length && !progressive) addConversational("Say the complete sentence: " + phrases[0].english);
  const dedupedGrammar = [...new Set(grammarGoals.map((g) => String(g || "").trim()).filter(Boolean))]
    .filter((g) => !conversational.some((item) => item.toLowerCase() === g.toLowerCase()));
  return {
    courseTitle: COURSE.title, unitTitle: les.unitTitle, unitNumber: les.unitNumber,
    lessonLabel: les.label, lessonTitle: les.title, objective,
    grammarGoals: dedupedGrammar.slice(0, 4), conversationalGoals: conversational.slice(0, 4),
    slides, phrases, vocab, tokens: progressive ? progressive.tokens : [],
    english: progressive ? progressive.english : (phrases[0] && phrases[0].english) || "",
    totalSlides: slides.length,
  };
}

function migrateProfile(p) {
  let changed = false;
  let main = p.courses.find((c) => c.courseId === COURSE.id);
  if (!main) { main = { courseId: COURSE.id, enrolled: true, lessonProgress: {} }; p.courses.push(main); changed = true; }
  if (!main.lessonProgress) { main.lessonProgress = {}; changed = true; }
  for (const oldId of ["cantonese-experimental", "cantonese-draft-preview"]) {
    const old = p.courses.find((c) => c.courseId === oldId);
    if (!old) continue;
    for (const [k, v] of Object.entries(old.lessonProgress || {})) {
      if (!main.lessonProgress[k]) main.lessonProgress[k] = v;
      else main.lessonProgress[k] = Object.assign({}, v, main.lessonProgress[k]);
    }
    p.courses = p.courses.filter((c) => c.courseId !== oldId);
    changed = true;
  }
  if (!p.legacyReviewItems) p.legacyReviewItems = {};
  if (!p.reviewRetries || typeof p.reviewRetries !== 'object') p.reviewRetries = {};
  for (const key of Object.keys(p.items || {})) {
    const lessonId = String(key).split(":")[0];
    if (lessonId === COURSE.id) continue; // course-scoped SRS identity
    if (BY_ID[lessonId]) continue;
    // Preserve stale history without letting obsolete identities appear in
    // today's due queue. Current lesson identities remain unchanged.
    p.legacyReviewItems[key] = p.items[key];
    delete p.items[key];
    changed = true;
  }
  return changed;
}

function retryId(key, modality) { return key + "|" + modality; }
function markReviewRetry(profile, key, modality, now) {
  profile.reviewRetries = profile.reviewRetries || {};
  const id = retryId(key, modality);
  const rec = profile.reviewRetries[id] || { attempts: 0, firstDay: now };
  rec.attempts = (Number(rec.attempts) || 0) + 1;
  rec.due = now;
  rec.lastDay = now;
  profile.reviewRetries[id] = rec;
}
function clearReviewRetry(profile, key, modality) {
  if (!profile.reviewRetries) return;
  delete profile.reviewRetries[retryId(key, modality)];
}

function canonicalSrsKey(key) {
  const parts = String(key).split(":");
  const first = parts[0];
  if (first === COURSE.id) return key;
  if (!BY_ID[first] || parts[1] !== "lex") return null;
  const lexId = parts.slice(2).join(":");
  const word = reviewLexicon && reviewLexicon.words[lexId];
  if (word) return L.courseItemKey(COURSE.id, "lex", lexId);
  const text = lexId.startsWith("w:") ? lexId.slice(2) : lexId;
  if (/[\u3400-\u9fff]/.test(text)) return L.courseItemKey(COURSE.id, "expr", L.normalizeExpression(text));
  return null;
}

function mergeSrsStates(states) {
  const copies = states.map((s) => JSON.parse(JSON.stringify(s || {})));
  const rank = (s) => [Number(s.reps) || 0, Number(s.interval) || 0, (s.history || []).length, Number(s.due) || 0];
  const base = copies.slice().sort((a, b) => {
    const ra = rank(a), rb = rank(b);
    for (let i = 0; i < ra.length; i++) if (ra[i] !== rb[i]) return rb[i] - ra[i];
    return 0;
  })[0];
  base.history = copies.reduce((acc, state) => L.mergeHistory(acc, state.history || []), []);
  base.lapses = Math.max(0, ...copies.map((s) => Number(s.lapses) || 0));
  return base;
}

function migrateSrsIdentity(p) {
  if (p.srsIdentityVersion >= 2) return false;
  const grouped = new Map();
  const keep = {};
  for (const [key, state] of Object.entries(p.items || {})) {
    const canonical = canonicalSrsKey(key);
    if (!canonical) { keep[key] = state; continue; }
    if (!grouped.has(canonical)) grouped.set(canonical, {});
    const bucket = grouped.get(canonical);
    for (const [modality, modalityState] of Object.entries(state || {})) {
      if (!bucket[modality]) bucket[modality] = [];
      bucket[modality].push(modalityState);
    }
  }
  const out = Object.assign({}, keep);
  for (const [key, modalities] of grouped) {
    out[key] = {};
    for (const [modality, states] of Object.entries(modalities)) out[key][modality] = mergeSrsStates(states);
  }
  const now = L.nowDay();
  for (const [key, modalities] of Object.entries(out)) {
    const wanted = ["reading", "listening", "recall"];
    for (const modality of wanted) {
      if (!modalities[modality]) modalities[modality] = L.newItemState(now);
    }
  }
  p.items = out;
  const mapped = [];
  for (const entry of p.history || []) {
    if (!entry) continue;
    const canonical = canonicalSrsKey(entry.itemKey);
    mapped.push(canonical ? Object.assign({}, entry, { itemKey: canonical }) : entry);
  }
  p.history = L.mergeHistory([], mapped);
  p.srsIdentityVersion = 2;
  p.srsMigratedAt = new Date().toISOString();
  return true;
}

function srsKeyForLexId(lexId, surface) {
  const word = reviewLexicon && reviewLexicon.words[lexId];
  if (word) return L.courseItemKey(COURSE.id, "lex", lexId);
  const text = String(surface || (String(lexId || "").startsWith("w:") ? String(lexId).slice(2) : lexId || "")).trim();
  if (/[\u3400-\u9fff]/.test(text)) return L.courseItemKey(COURSE.id, "expr", L.normalizeExpression(text));
  return "";
}
function ensureSrsItem(profile, key, modalities, now) {
  if (!key) return false;
  if (!profile.items[key]) profile.items[key] = {};
  let changed = false;
  for (const modality of modalities) {
    if (!profile.items[key][modality]) { L.itemState(profile, key, modality, now); changed = true; }
  }
  return changed;
}
async function reconcileReviewEnrollment() {
  const anyCompleted = profiles.some((p) => (p.courses || []).some((c) => Object.values(c.lessonProgress || {}).some((x) => x && (x.completed || x.reviewEnrolled))));
  if (!anyCompleted) return;
  const lex = await ensureReviewLexicon();
  let changed = false;
  const now = L.nowDay();
  for (const p of profiles) {
    p.items = p.items || {};
    for (const course of p.courses || []) {
      for (const [lessonId, prog] of Object.entries(course.lessonProgress || {})) {
        if (!prog || !(prog.completed || prog.reviewEnrolled) || !BY_ID[lessonId]) continue;
        const info = lex.lessons[lessonId];
        const phrases = info && info.phrases ? Object.values(info.phrases) : [];
        const lexIds = new Set();
        for (const phrase of phrases) {
          for (const token of (phrase.tokens || [])) if (token.lexId) lexIds.add(token.lexId);
          const target = phrase.target || (phrase.tokens || []).map((t) => t.surface).join("");
          const exprKey = srsKeyForLexId("", target);
          if (exprKey && ensureSrsItem(p, exprKey, ["reading", "listening", "recall"], now)) changed = true;
        }
        for (const lexId of lexIds) {
          const key = srsKeyForLexId(lexId);
          if (key && ensureSrsItem(p, key, ["reading", "listening", "recall"], now)) changed = true;
        }
      }
    }
  }
  if (changed) L.saveProfiles(profiles);
}
function resetReviewSession() { reviewSession = { active: false, total: 0, done: 0, card: 1, startedAt: 0, queue: [], retry: [] }; }
function mainCourse() { return current && current.courses.find((c) => c.courseId === COURSE.id); }
function progressFor(id) { const c = mainCourse(); return c && c.lessonProgress ? c.lessonProgress[id] : null; }
function unitProgress(unit) {
  const done = unit.lessons.filter((l) => (progressFor(l.id) || {}).completed).length;
  const started = unit.lessons.some((l) => { const p = progressFor(l.id); return p && (p.started || p.lastSlide > 0); });
  return { done, total: unit.lessons.length, started };
}
function chaptersFor(mainUnitId) { return UNITS.filter((u) => u.mainUnitId === mainUnitId); }
function chapterNumber(chapter) {
  const list = chaptersFor(chapter.mainUnitId);
  return list.findIndex((c) => c.id === chapter.id) + 1;
}
function mainUnitProgress(main) {
  const chapters = chaptersFor(main.id);
  const lessons = chapters.flatMap((c) => c.lessons || []);
  const done = lessons.filter((l) => (progressFor(l.id) || {}).completed).length;
  const started = lessons.some((l) => { const p = progressFor(l.id); return p && (p.started || p.lastSlide > 0); });
  return { done, total: lessons.length, started, chapters: chapters.length };
}
function unitById(id) { return UNITS.find((u) => u.id === id) || chaptersFor(selectedMainUnitId)[0] || UNITS[0]; }
function resumeLesson() {
  const started = ALL_LESSONS.find((l) => { const p = progressFor(l.id); return p && p.started && !p.completed; });
  if (started) return started;
  const next = ALL_LESSONS.find((l) => !(progressFor(l.id) || {}).completed);
  return next || ALL_LESSONS[0];
}

function renderProfiles() {
  const sel = document.getElementById("profile-select");
  const box = document.querySelector(".profile-box");
  if (!sel) return;
  sel.innerHTML = "";
  if (accountLocked || !current) {
    if (box) box.hidden = true;
    return;
  }
  if (box) box.hidden = false;
  // Only the profile bound to the authenticated account is shown.  Other
  // local profiles remain stored but are not exposed by the classroom UI.
  const o = document.createElement("option");
  o.value = current.id; o.textContent = current.name; sel.appendChild(o);
  sel.value = current.id;
  const nu = document.getElementById("new-profile"); if (nu) nu.hidden = true;
  const imp = document.getElementById("import-btn"); if (imp) imp.hidden = true;
}
function reviewBadge(item) {
  if (!item) return "";
  const status = item.reviewStatus || item.status;
  if (status === "teacher-review") return '<span class="badge review">教师复核</span>';
  if (status === "needs-review") return '<span class="badge review">需要复核</span>';
  if (status === "draft") return '<span class="badge draft">草稿</span>';
  return "";
}
function renderUnits() {
  const ul = document.getElementById("unit-list"); if (!ul) return;
  ul.innerHTML = "";
  if (accountLocked || !current) return;
  for (const main of MAIN_UNITS) {
    const p = mainUnitProgress(main);
    const ring = p.done === p.total && p.total ? "done" : (p.done || p.started) ? "part" : "";
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.className = "unit-item" + (main.id === selectedMainUnitId ? " active" : "");
    b.setAttribute("data-main-unit", main.id);
    b.innerHTML = `<span class="num">${main.number}</span><span class="name">${esc(main.title)}<small>${p.chapters} 章</small></span><span class="ring ${ring}"></span>`;
    b.onclick = () => selectMainUnit(main.id);
    li.appendChild(b); ul.appendChild(li);
  }
}
function updateMainUnitSelection() {
  document.querySelectorAll("#unit-list .unit-item").forEach((button) => {
    button.classList.toggle("active", button.dataset.mainUnit === selectedMainUnitId);
  });
}
function selectMainUnit(id) {
  const main = MAIN_BY_ID[id] || MAIN_UNITS[0];
  selectedMainUnitId = main ? main.id : "";
  const chapters = chaptersFor(selectedMainUnitId);
  selectedUnitId = chapters.length ? chapters[0].id : "";
  updateMainUnitSelection();
  renderMain();
}
function toggleChapter(id) {
  selectedUnitId = selectedUnitId === id ? "" : id;
  document.querySelectorAll(".chapter-block").forEach((block) => {
    const open = block.dataset.chapter === selectedUnitId;
    block.classList.toggle("expanded", open);
    const lessons = block.querySelector(".chapter-lessons");
    if (lessons) lessons.classList.toggle("hidden", !open);
    const row = block.querySelector("[data-toggle-chapter]");
    if (row) row.setAttribute("aria-expanded", String(open));
  });
}
function circleFor(les, index) {
  const p = progressFor(les.id) || {};
  const cls = p.completed ? "done" : (p.started || p.lastSlide > 0) ? "active" : "";
  const check = p.completed ? '<span class="check">✓</span>' : "";
  return `<div class="circle-wrap"><button class="circle ${cls}" data-lesson-id="${esc(les.id)}" aria-label="第 ${index} 课：${esc(les.title)}">${index}${check}</button><span class="label">${esc(les.title)}</span></div>`;
}
function renderMain() {
  const panel = document.getElementById("main-panel"); if (!panel) return;
  if (accountLocked || !current) {
    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;
    if (acc && acc.mustChangePassword) {
      panel.innerHTML = '<div class="locked-note"><h2>修改临时密码</h2><p>你已登录，但在选择新密码之前，课程、复习卡片和学习进度都会隐藏。请使用本页的<strong>修改临时密码</strong>面板。</p><p class="fine">你已保存的学习进度和此设备上尚未同步的更改都会保留。</p></div>';
    } else if (acc && acc.unassigned) {
      panel.innerHTML = '<div class="locked-note"><h2>尚未分配班级</h2><p>此账户尚未分配班级。请联系老师将你加入班级。在获得有效班级之前，课程、复习卡片和学习进度都会隐藏。</p><p class="fine">你无需选择语言或课程；老师会为你分配班级。</p></div>';
    } else if (acc && acc.editionMismatch) {
      const list = acc.authorisedCourses || [];
      const labels = list.map((c) => (c.kind === "primary" ? "主修班级：" : "补充自学：") + (c.courseTitle || c.courseId) + (c.editionPath ? " (" + c.editionPath + ")" : "")).join(" · ");
      const title = esc(acc.courseTitle || acc.courseId || "你的课程版本");
      if (list.length > 1) {
        panel.innerHTML = '<div class="locked-note"><h2>课程版本</h2><p>你已获授权的课程版本：' + esc(labels) + '。请打开你的班级或补充课程版本开始学习。</p><p class="fine">其他版本的学习进度不会显示在此页面。</p></div>';
      } else {
        const path = acc.editionPath ? ' 请打开 <strong>' + esc(acc.editionPath) + '</strong> 开始学习。' : ' 请打开你的课程版本开始学习。';
        panel.innerHTML = '<div class="locked-note"><h2>课程版本</h2><p>你的班级已分配至 ' + title + ' (' + esc(acc.courseId) + ')。' + path + '</p><p class="fine">其他版本的学习进度不会显示在此页面。</p></div>';
      }
    } else {
      panel.innerHTML = '<div class="locked-note"><h2>登录后学习</h2><p>登录后才会显示课程、复习卡片和学习进度。请使用本页的<strong>云账户</strong>面板登录。</p><p class="fine">在共用电脑上，请使用自己的浏览器配置文件，并在使用完毕后退出登录。</p></div>';
    }
    return;
  }
  const main = MAIN_BY_ID[selectedMainUnitId] || MAIN_UNITS[0];
  if (!main) { panel.innerHTML = ""; return; }
  const chapters = chaptersFor(main.id);
  const mp = mainUnitProgress(main);
  const pct = mp.total ? Math.round(100 * mp.done / mp.total) : 0;
  const chapterRows = chapters.map((chapter) => {
    const p = unitProgress(chapter);
    const ring = p.done === p.total && p.total ? "done" : (p.done || p.started) ? "part" : "";
    const open = chapter.id === selectedUnitId;
    const circles = chapter.lessons.map((l, i) => circleFor(l, i + 1)).join("");
    const reviewCircle = chapter.id === "unit-1"
      ? '<div class="circle-wrap"><button class="circle vocab" data-review-open>复习</button><span class="label">间隔复习</span></div>' : "";
    return `<section class="chapter-block${open ? " expanded" : ""}" data-chapter="${esc(chapter.id)}">
      <div class="chapter-row" data-toggle-chapter="${esc(chapter.id)}" role="button" tabindex="0" aria-expanded="${open}">
        <div class="body"><div class="kicker">第 ${chapterNumber(chapter)} 章 ${reviewBadge(chapter)}</div><div class="title">${esc(chapter.title)}</div><div class="fine">已完成 ${p.done} / ${p.total}</div></div>
        <button class="goals-btn" data-unit-goals="${esc(chapter.id)}">目标</button><span class="ring ${ring}"></span>
      </div>
      <div class="chapter-lessons${open ? "" : " hidden"}">${circles}${reviewCircle}</div>
    </section>`;
  }).join("");
  panel.innerHTML = `<div class="chapter-head"><div><h2>主单元 ${main.number} · ${esc(main.title)} ${reviewBadge(main)}</h2><div class="chapter-meta">${mp.chapters} 章 · ${mp.total} 课 · 已完成 ${mp.done}</div></div><span class="chapter-ring" style="background:conic-gradient(#182235 0 ${pct}%,#e7ebf1 ${pct}% 100%)"></span></div>
    <div class="chapter-list">${chapterRows}</div>`;
  panel.querySelectorAll("[data-lesson-id]").forEach((b) => { b.onclick = () => openLesson(BY_ID[b.dataset.lessonId]); });
  panel.querySelectorAll("[data-toggle-chapter]").forEach((row) => {
    const toggle = () => toggleChapter(row.dataset.toggleChapter);
    row.onclick = (e) => { if (e.target.closest("[data-unit-goals]")) return; toggle(); };
    row.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } };
  });
  panel.querySelectorAll("[data-unit-goals]").forEach((b) => { b.onclick = (e) => { e.stopPropagation(); showUnitGoals(unitById(b.dataset.unitGoals)); }; });
  panel.querySelectorAll("[data-review-open]").forEach((b) => { b.onclick = () => { switchView("review"); startReview(); }; });
}
function renderProgress() {
  const now = L.nowDay();
  const due = current ? L.dueItems(current, "reading", now).length + L.dueItems(current, "recall", now).length + L.dueItems(current, "listening", now).length : 0;
  for (const id of ["due-count", "due-count-review"]) { const el = document.getElementById(id); if (el) el.textContent = String(due); }
}
function renderAll() {
  const cont = document.getElementById("continue-btn");
  if (cont) cont.hidden = accountLocked || !current;
  renderProfiles(); renderUnits(); renderMain(); renderProgress();
}
function switchView(view) {
  const learn = view !== "review";
  document.getElementById("learn-view").classList.toggle("hidden", !learn);
  document.getElementById("review-view").classList.toggle("hidden", learn);
  document.getElementById("tab-learn").classList.toggle("active", learn);
  document.getElementById("tab-review").classList.toggle("active", !learn);
  if (!learn && (accountLocked || !current)) {
    const area = document.getElementById("review-area");
    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;
    if (area) area.innerHTML = acc && acc.mustChangePassword
      ? "<p class='fine'>修改临时密码后查看复习卡片。你的学习进度仅属于你的账户。</p>"
      : "<p class='fine'>登录后查看复习卡片。你的学习进度仅属于你的账户。</p>";
  }
  if (!learn) { renderProgress(); }
}
async function lessonGoalsFor(lesson) {
  let meta = metaCache[lesson.id];
  if (!meta) {
    try {
      let src = bundleCache[lesson.bundle];
      if (!src) {
        const res = await fetch(window.glonVer("../bundles/" + bundleFile(lesson.bundle)));
        if (!res.ok) throw new Error("课程包 " + res.status);
        src = await res.text();
        bundleCache[lesson.bundle] = src;
      }
      meta = parseLessonMeta(src, lesson);
      metaCache[lesson.id] = meta;
    } catch (e) { meta = null; }
  }
  if (!meta) return [];
  const goals = [];
  for (const text of [...(meta.conversationalGoals || []), ...(meta.grammarGoals || [])]) {
    const value = String(text || "").trim();
    if (!value) continue;
    if (goals.some((item) => item.toLowerCase() === value.toLowerCase())) continue;
    goals.push(value);
  }
  return goals;
}
async function showUnitGoals(unit) {
  if (!unit) return;
  const body = document.getElementById("unit-goals-body");
  const p = unitProgress(unit);
  document.getElementById("unit-goals-title").textContent = "第 " + chapterNumber(unit) + " 章 · " + unit.title;
  body.innerHTML = `<p class="fine">已完成 ${p.done} / ${p.total} 课。</p><p class="fine">正在加载课程目标…</p>`;
  document.getElementById("unit-goals").classList.remove("hidden");
  const sections = [];
  for (const lesson of unit.lessons) {
    const goals = await lessonGoalsFor(lesson);
    if (!goals.length) continue;
    sections.push(`<section class="goal-lesson"><div class="kicker">${esc(lesson.label)} · ${esc(lesson.title)}</div><ul>${goals.map((g) => `<li>${esc(g)}</li>`).join("")}</ul></section>`);
  }
  body.innerHTML = `<p class="fine">已完成 ${p.done} / ${p.total} 课。</p>` +
    (sections.length ? sections.join("") : `<p class="fine">课程目标显示在每课卡片中。</p>`);
}
function closeUnitGoals() { document.getElementById("unit-goals").classList.add("hidden"); }

function ensureCourse() {
  let c = mainCourse();
  if (!c) { c = { courseId: COURSE.id, enrolled: true, lessonProgress: {} }; current.courses.push(c); }
  if (!c.lessonProgress) c.lessonProgress = {};
  c.enrolled = true;
  return c;
}
function beginLesson(les) {
  if (!current) return;
  const c = ensureCourse();
  let p = c.lessonProgress[les.id];
  if (!p) { p = { started: true, completed: false, lastSlide: 0, best: null, reviewEnrolled: false }; c.lessonProgress[les.id] = p; }
  p.started = true;
  save(); renderUnits(); renderMain(); renderProgress();
}
function updateLessonProgress(les, slide) {
  if (!current) return;
  const c = ensureCourse();
  const p = c.lessonProgress[les.id] || { started: true, completed: false, lastSlide: 0, best: null, reviewEnrolled: false };
  p.started = true; p.lastSlide = slide || 0; c.lessonProgress[les.id] = p; save();
}
function completeLesson(les, reviewLex) {
  if (!current) return;
  const c = ensureCourse();
  const p = c.lessonProgress[les.id] || { started: true, lastSlide: 0, reviewEnrolled: false };
  p.started = true; p.completed = true; p.best = new Date().toISOString();
  const now = L.nowDay();
  if (!p.reviewEnrolled) {
    const meta = metaCache[les.id];
    if (meta && meta.tokens && meta.tokens.length) {
      for (const token of meta.tokens) {
        const key = srsKeyForLexId(token.lexId, token.surface);
        if (!key) continue;
        const word = reviewLexicon && reviewLexicon.words[token.lexId];
        ensureSrsItem(current, key, ["reading", "listening", "recall"], now);
      }
    } else if (meta && meta.vocab && meta.vocab.length) {
      for (const row of meta.vocab) {
        const key = srsKeyForLexId("", row.term);
        if (key) ensureSrsItem(current, key, ["reading", "listening", "recall"], now);
      }
    }
    p.reviewEnrolled = true;
  }
  // Deferred production words reuse the same course-wide item identity.
  for (const lexId of (Array.isArray(reviewLex) ? reviewLex : [])) {
    if (!lexId) continue;
    const key = srsKeyForLexId(lexId);
    if (key) ensureSrsItem(current, key, ["recall", "listening"], now);
  }
  c.lessonProgress[les.id] = p; save(); renderUnits(); renderMain(); renderProgress();
}

const lessonStage = () => document.getElementById("lesson-stage");
const lessonFrame = () => document.getElementById("lesson-frame");
function showLessonLoading(text) {
  const l = document.getElementById("lesson-loading");
  if (l) { l.classList.remove("hidden"); document.getElementById("lesson-loading-title").textContent = text || "正在加载课程…"; }
}
function hideLessonLoading() { const l = document.getElementById("lesson-loading"); if (l) l.classList.add("hidden"); }
function closeLesson() {
  document.body.classList.remove("lesson-open");
  const stage = lessonStage(); if (stage) stage.classList.add("hidden");
  const f = lessonFrame(); if (f) f.src = "about:blank";
  activeLesson = null; hideLessonLoading(); renderAll(); setStatus("准备就绪");
}
function resetLessonLoading(title) {
  const l = document.getElementById("lesson-loading");
  if (!l) return;
  l.innerHTML = '<div class="spinner"></div><div class="row-title" id="lesson-loading-title">' + esc(title || "正在加载课程…") +
    '</div><p class="fine">首次打开可能需要几秒钟加载课程播放器。</p><button id="lesson-cancel" class="btn">取消</button>';
  l.classList.remove("hidden");
  const cancel = document.getElementById("lesson-cancel");
  if (cancel) cancel.onclick = closeLesson;
}
async function openLesson(les) {
  if (!les) return;
  if (accountLocked || !current) {
    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;
    setStatus(acc && acc.mustChangePassword ? "请先修改临时密码再学习。" : "请登录后学习。");
    return;
  }
  activeLesson = les;
  document.body.classList.add("lesson-open");
  lessonStage().classList.remove("hidden");
  resetLessonLoading("正在加载 " + les.title + "…");
  beginLesson(les);
  try {
    let src = bundleCache[les.bundle];
    if (!src) {
      const res = await fetch(window.glonVer("../bundles/" + bundleFile(les.bundle)));
      if (!res.ok) throw new Error("课程包 " + res.status);
      src = await res.text();
      bundleCache[les.bundle] = src;
    }
    await ensureReviewLexicon();
    const meta = parseLessonMeta(src, les);
    meta.targetLanguage = courseTargetLanguage();
    meta.targetLanguageLabel = courseTargetLanguageLabel();
    await loadPromptRoles(les.id, meta);
    await loadNarrationSidecar(les.id, meta);
    metaCache[les.id] = meta;
    const p = progressFor(les.id) || {};
    // The lesson player needs to know whether this is a completed lesson so it
    // reopens on the goals screen with a clear restart instead of restoring the
    // old final slide from localStorage.
    meta.completed = !!p.completed;
    meta.resume = p.completed ? 0 : (p.lastSlide || 0);
    const metaKey = "glon-meta-" + Date.now() + "-" + les.id;
    sessionStorage.setItem(metaKey, JSON.stringify(meta));
    const segs = btoa(unescape(encodeURIComponent(JSON.stringify(parseSegments(src)))));
    // narrate is a presentation directive consumed by this parser.  Remove it
    // before the Glon card engine evaluates the bundle so it creates no card.
    const runtimeSrc = src.replace(/^\s*narrate\s+\[[^\]]*\]\s*$/gm, "");
    const f = lessonFrame();
    f.onload = () => { hideLessonLoading(); };
    f.src = window.glonVer("../preview.html") + "&n=" + Date.now() +
      "&lessonId=" + encodeURIComponent(les.id) +
      "&profileId=" + encodeURIComponent(current ? current.id : "") +
      "&metaKey=" + encodeURIComponent(metaKey) +
      "&segs=" + encodeURIComponent(segs) +
      "#bundle=" + encodeURIComponent(btoa(unescape(encodeURIComponent(runtimeSrc))));
    setStatus("正在加载 " + les.title + "…");
  } catch (e) {
    showLessonLoading("无法加载课程");
    const l = document.getElementById("lesson-loading");
    l.innerHTML = `<div class="row-title">无法加载课程</div><p class="fine">${esc(e.message)}</p><button class="btn" id="lesson-error-back">返回学习路径</button>`;
    document.getElementById("lesson-error-back").onclick = closeLesson;
  }
}

async function fetchReviewBundle(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 6000);
  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) throw new Error("课程包 " + res.status);
    return await res.text();
  } finally {
    clearTimeout(timer);
  }
}
async function reviewContent(key) {
  const parts = String(key).split(":");
  const lessonId = parts[0], kind = parts[1], ref = parts.slice(2).join(":");
  await ensureReviewLexicon();
  if (lessonId === COURSE.id) {
    if (kind === "lex") {
      const word = reviewLexicon.words[ref];
      if (!word) return null;
      return {
        lessonTitle: "全课复习", term: word.traditional, reading: word.jyutping,
        gloss: word.gloss, pos: word.pos,
        audio: word.audio || reviewAudioFor(ref, word.traditional, word.jyutping),
        context: "", contextMeaning: "", isTechnical: false,
      };
    }
    if (kind === "expr") {
      const expr = (reviewLexicon.expressions && reviewLexicon.expressions[ref]) || { target: ref, reading: "" };
      const meanings = await ensureExpressionMeanings();
      return {
        lessonTitle: "全课复习", term: expr.target, reading: expr.reading,
        gloss: meanings[ref] || "", pos: "", audio: reviewAudioFor("", expr.target, expr.reading),
        context: "", contextMeaning: "", isTechnical: false,
      };
    }
    return null;
  }
  const les = BY_ID[lessonId];
  if (!les) return null;
  let src = bundleCache[les.bundle];
  if (!src) {
    src = await fetchReviewBundle(window.glonVer("../bundles/" + bundleFile(les.bundle)));
    bundleCache[les.bundle] = src;
  }
  if (!metaCache[lessonId]) metaCache[lessonId] = parseLessonMeta(src, les);
  const meta = metaCache[lessonId];
  await ensureReviewLexicon();
  if (kind === "lex") {
    const index = (meta.tokens || []).findIndex((t) => t.lexId === ref);
    if (index < 0) return null;
    const row = meta.tokens[index];
    return {
      lessonTitle: les.title, term: row.surface, reading: row.reading,
      gloss: row.gloss, pos: row.pos, audio: row.audio || reviewAudioFor(ref, row.surface, row.reading),
      context: reviewContextFor(meta, index), contextMeaning: meta.english || "",
      isTechnical: isTechnicalWord(row.pos, row.gloss),
    };
  }
  const idx = parseInt(ref || "0", 10);
  const row = (meta.vocab || []).find((v) => v.id === idx) || (meta.vocab || [])[idx - 1];
  if (!row) return null;
  return {
    lessonTitle: les.title, term: row.term, reading: row.reading,
    gloss: row.gloss, pos: "", audio: reviewAudioFor("", row.term, row.reading),
    context: "", contextMeaning: (meta.phrases && meta.phrases[0] && meta.phrases[0].english) || "",
    isTechnical: isTechnicalWord("", row.gloss),
  };
}

function reviewAudioControls(resourceId) {
  if (!resourceId || !reviewAudioUrl(resourceId)) return "";
  return `<div class="audio review-audio"><button type="button" class="btn audio-btn" data-review-audio="${esc(resourceId)}">▶ 播放</button><button type="button" class="btn audio-btn slow" data-review-audio-slow="${esc(resourceId)}">▶ 慢速 0.75×</button></div>`;
}

function mixReviewDue(due) {
  const groups = { reading: [], listening: [], recall: [] };
  for (const item of due) (groups[item.modality] || groups.reading).push(item);
  for (const key of Object.keys(groups)) groups[key].sort((a, b) => a.due - b.due);
  const out = [];
  const order = ["reading", "listening", "recall"];
  let turn = 0;
  while (groups.reading.length || groups.listening.length || groups.recall.length) {
    let added = false;
    for (let i = 0; i < order.length; i++) {
      const key = order[(turn + i) % order.length];
      if (groups[key].length) { out.push(groups[key].shift()); added = true; }
    }
    if (!added) break;
    turn++;
  }
  return out;
}

function finishReviewSession(area, text) {
  const now = L.nowDay();
  const remaining = L.dueItems(current, "reading", now).length
    + L.dueItems(current, "recall", now).length
    + L.dueItems(current, "listening", now).length;
  reviewSession = { active: false, total: 0, done: 0, card: 1, startedAt: 0, queue: [], retry: [] };
  reviewBusy = false;
  renderProgress();
  area.innerHTML = `<div class="review-card review-summary"><div class="review-prompt">${esc(text || "复习完成。")}</div><div class="fine">还有 ${remaining} 个复习项目到期。</div><button class="btn primary" id="review-again">再复习一轮</button></div>`;
  const again = area.querySelector("#review-again");
  if (again) again.onclick = startReview;
  setStatus(text || "复习完成");
}

async function startReview() {
  if (reviewBusy) return;
  const area = document.getElementById("review-area"); if (!area) return;
  if (accountLocked || !current) {
    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;
    area.innerHTML = "<p class='fine'>" + (acc && acc.mustChangePassword ? "修改临时密码后查看复习卡片。" : "登录后查看复习卡片。") + "</p>";
    return;
  }
  const now = L.nowDay();
  const elapsed = reviewSession.active ? Date.now() - reviewSession.startedAt : 0;
  if (reviewSession.active && (reviewSession.done >= REVIEW_MAX_CARDS || elapsed >= REVIEW_MAX_MS)) {
    finishReviewSession(area, `复习会话在 ${reviewSession.done} 张卡片后达到 5 分钟上限，已停止。`);
    return;
  }
  const due = [...L.dueItems(current, "reading", now).map((d) => ({ ...d, modality: "reading" })),
               ...L.dueItems(current, "recall", now).map((d) => ({ ...d, modality: "recall" })),
               ...L.dueItems(current, "listening", now).map((d) => ({ ...d, modality: "listening" }))];
  renderProgress();
  if (!reviewSession.active) {
    if (due.length === 0) {
      reviewSession = { active: false, total: 0, done: 0, card: 1, startedAt: 0, queue: [], retry: [] };
      area.innerHTML = "<p class='fine'>暂无到期项目。完成一课后会加入复习卡片。</p>";
      return;
    }
    const mixed = mixReviewDue(due).slice(0, REVIEW_MAX_CARDS);
    reviewSession = {
      active: true,
      total: mixed.length,
      done: 0,
      card: 1,
      startedAt: Date.now(),
      queue: mixed,
      retry: [],
    };
  }
  reviewBusy = true; area.innerHTML = "<p class='fine'>正在加载复习卡片…</p>";
  let item = null, content = null, skipped = 0;
  const missingAudio = [];
  while (!item && (reviewSession.retry.length || reviewSession.queue.length)) {
    if (reviewSession.retry.length && reviewSession.done >= reviewSession.retry[0].after) {
      item = reviewSession.retry.shift();
    } else if (reviewSession.queue.length) {
      item = reviewSession.queue.shift();
    } else if (reviewSession.retry.length) {
      item = reviewSession.retry.shift();
    }
    if (!item) break;
    try { content = await reviewContent(item.key); }
    catch (e) {
      reviewBusy = false;
      area.innerHTML = `<div class="review-card"><div class="fine">无法加载复习。</div><div class="review-prompt">卡片下载失败。</div><div class="review-actions"><button class="btn primary" id="review-retry">重试</button></div></div>`;
      const retry = document.getElementById("review-retry"); if (retry) retry.onclick = startReview;
      return;
    }
    if (content && item.modality === "listening" && !reviewAudioUrl(content.audio)) {
      missingAudio.push(item.key + " (" + (content.audio || "无音频编号") + ")");
      item = null; content = null; continue;
    }
    if (content) break;
    quarantineReviewKey(item.key);
    item = null; content = null; skipped++;
  }
  if (!content) {
    if (missingAudio.length) setStatus("已跳过缺少录音的项目：" + missingAudio[0]);
    finishReviewSession(area, missingAudio.length
      ? `已跳过 ${missingAudio.length} 张没有可用录音的听力卡片。`
      : skipped ? "没有可加载的有效复习项目。" : "复习完成。");
    return;
  }
  const modality = item.modality;
  const cardNumber = reviewSession.done + 1;
  let prompt = "", front = "";
  if (modality === "listening") {
    prompt = "听录音。你听到的是什么词或表达？";
    front = reviewAudioControls(content.audio);
  } else if (modality === "reading") {
    prompt = "朗读这个词或表达。它的读音和意思是什么？";
    front = `<div class="target review-target">${esc(content.term)}</div>`;
  } else if (content.isTechnical && content.context) {
    prompt = "用缺失的语法词补全句子。";
    front = `<div class="target review-target review-context">${esc(content.context)}</div>` +
      (content.contextMeaning ? `<div class="fine">意思：${esc(content.contextMeaning)}</div>` : "");
  } else if (content.isTechnical) {
    prompt = "根据课文语境回忆这个语法词。";
  } else {
    prompt = content.gloss ? `用粤语说：“${esc(content.gloss)}”` : "用粤语说这个表达。";
  }
  const answerTarget = modality === "reading" ? "" : `<div class="target review-answer-target">${esc(content.term)}</div>`;
  area.innerHTML = `<div class="review-card card" data-review-modality="${esc(modality)}">
    <div class="fine">第 ${cardNumber} / ${reviewSession.total} 张 · ${esc({ reading: "阅读", listening: "听力", recall: "回忆" }[modality] || modality)} · ${esc(content.lessonTitle)}</div>
    <div class="review-prompt">${prompt}</div>${front}
    <div class="review-answer hidden">${answerTarget}<div class="jyutping">${esc(content.reading)}</div><div class="review-gloss">${esc(content.gloss)}</div>${reviewAudioControls(content.audio)}</div>
    <div class="review-actions"><button class="btn" id="review-show">显示答案</button><button class="btn primary hidden" data-r="2">我记住了</button><button class="btn hidden" data-r="1">有点难</button><button class="btn hidden" data-r="0">忘记了</button></div></div>`;
  const card = area.querySelector(".review-card");
  const playAudio = (rate) => {
    const url = reviewAudioUrl(content.audio);
    if (!url) { setStatus("缺少录音：" + (content.audio || "无音频编号")); return; }
    const a = new Audio(url); a.playbackRate = rate || 1;
    a.play().catch(() => setStatus("音频不可用"));
  };
  card.querySelectorAll("[data-review-audio]").forEach((b) => { b.onclick = () => playAudio(1); });
  card.querySelectorAll("[data-review-audio-slow]").forEach((b) => { b.onclick = () => playAudio(0.75); });
  card.querySelector("#review-show").onclick = () => {
    card.querySelector(".review-answer").classList.remove("hidden");
    card.querySelectorAll("[data-r]").forEach((b) => b.classList.remove("hidden"));
    card.querySelector("#review-show").classList.add("hidden");
  };
  card.querySelectorAll("[data-r]").forEach((b) => {
    b.onclick = () => {
      if (!window.__schedule) { setStatus("复习调度器不可用"); return; }
      const rating = parseInt(b.dataset.r, 10);
      try {
        L.review(current, item.key, item.modality, rating, now, window.__schedule);
      } catch (err) {
        // Never discard a grade because the scheduler failed.  Keep the card
        // on screen so the learner can retry once the scheduler is healthy.
        setStatus("评分未保存：" + (err && err.message ? err.message : err));
        return;
      }
      const state = L.itemState(current, item.key, item.modality, now);
      if (rating === 0) {
        // Keep a missed card due today and persist retry metadata; the normal
        // SM-2 interval is retained for longer-term scheduling.
        state.due = now;
        markReviewRetry(current, item.key, item.modality, now);
        reviewSession.retry.push(Object.assign({}, item, { after: reviewSession.done + 3 }));
      } else {
        clearReviewRetry(current, item.key, item.modality);
      }
      reviewSession.done++; reviewSession.card++;
      save(); renderProgress(); reviewBusy = false; startReview();
    };
  });
  reviewBusy = false;
}

function quarantineReviewKey(key) {
  if (!current || !current.items || !current.items[key]) return;
  current.legacyReviewItems = current.legacyReviewItems || {};
  current.legacyReviewItems[key] = current.items[key];
  delete current.items[key];
}

let initStarted = false;
function applyAccountView() {
  if (!window.Cloud || !Cloud.access) { accountLocked = true; profiles = []; current = null; return; }
  const access = Cloud.access();
  if (!access || !access.signedIn || access.locked) {
    accountLocked = true; profiles = []; current = null; return;
  }
  accountLocked = false;
  L.setStorageAccount(access.id);
  profiles = L.loadProfiles();
  for (const p of profiles) {
    let changed = migrateProfile(p);
    if (migrateSrsIdentity(p)) changed = true;
    if (changed) L.saveProfile(p);
  }
  const bound = access.profileId ? profiles.find((p) => p.id === access.profileId) : null;
  current = bound || profiles.find((p) => p.id === L.activeId()) || profiles[0] || null;
  if (current) L.setActive(current.id); else accountLocked = true;
  if (accountLocked) { profiles = []; current = null; }
}

async function init() {
  if (initStarted) return;
  initStarted = true;
  window.addEventListener("glon-account-locked", (ev) => {
    accountLocked = true; profiles = []; current = null;
    try { closeLesson(); } catch (_) {}
    try {
      const area = document.getElementById("review-area");
      if (area) area.innerHTML = "";
      switchView("learn");
    } catch (_) {}
    renderAll();
    setStatus((ev && ev.detail && ev.detail.reason) || "请重新登录后继续。");
  });
  window.addEventListener("glon-account-ready", () => {
    applyAccountView();
    if (accountLocked) { renderAll(); return; }
    reconcileReviewEnrollment().catch(() => {});
    renderAll();
    const access = window.Cloud ? Cloud.access() : null;
    setStatus(access && access.offline ? "离线——重新联网后进度将同步。" : "准备就绪");
  });
  window.addEventListener("glon-state-changed", () => {
    if (accountLocked) return;
    try {
      applyAccountView();
      renderAll();
    } catch (_) {}
  });
  window.addEventListener("message", (e) => {
    const d = e.data || {};
    if (d.type === "glon-back") { closeLesson(); return; }
    if (d.type === "glon-progress" && activeLesson) { updateLessonProgress(activeLesson, d.slide || 0); return; }
    if (d.type === "glon-complete" && activeLesson) { completeLesson(activeLesson, d.reviewLex); return; }
  });
  try { await loadCurriculum(); }
  catch (e) { setStatus("课程数据加载失败：" + e.message); return; }
  try {
    const schedulerInit = Scheduler.init("../glon.wasm", "../libs", "scheduler.glon").then(() => {
      window.__schedule = Scheduler.schedule;
      setStatus("准备就绪");
      renderProgress();
      return "ready";
    }).catch((e) => { setStatus("调度器加载失败：" + e.message); return "error"; });
    const timeout = new Promise((resolve) => setTimeout(() => resolve("timeout"), 8000));
    const result = await Promise.race([schedulerInit, timeout]);
    if (result === "timeout") setStatus("复习调度器仍在加载…");
  } catch (e) { setStatus("调度器加载失败：" + e.message); }
  try { if (window.Cloud) await Cloud.start(); } catch (e) { setStatus("云同步失败：" + e.message); }
  try { await ensureReviewLexicon(); } catch (_) {}
  applyAccountView();
  if (!accountLocked) await reconcileReviewEnrollment();
  renderAll();
  if (accountLocked) {
    const acc = window.Cloud && Cloud.access ? Cloud.access() : null;
    setStatus(acc && acc.mustChangePassword ? "你已登录。请先修改临时密码再学习。"
      : acc && acc.unassigned ? "尚未分配班级——请联系老师。"
      : acc && acc.editionMismatch ? "已分配课程版本——请打开你的课程版本学习。"
      : "已退出登录——请重新登录学习。");
  }

  document.getElementById("tab-learn").onclick = () => switchView("learn");
  document.getElementById("tab-review").onclick = () => switchView("review");
  document.getElementById("continue-btn").onclick = () => openLesson(resumeLesson());
  document.getElementById("review-btn").onclick = () => { switchView("review"); startReview(); };
  document.getElementById("review-start").onclick = startReview;
  document.getElementById("review-back").onclick = () => switchView("learn");
  document.getElementById("lesson-cancel").onclick = closeLesson;
  document.getElementById("unit-goals-close").onclick = closeUnitGoals;
  document.getElementById("unit-goals").onclick = (e) => { if (e.target.id === "unit-goals") closeUnitGoals(); };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeUnitGoals(); if (!lessonStage().classList.contains("hidden")) closeLesson(); } });
  document.getElementById("profile-select").onchange = (e) => {
    current = profiles.find((p) => p.id === e.target.value); L.setActive(current.id);
    resetReviewSession(); renderAll(); setStatus("已切换到 " + current.name);
  };
  document.getElementById("new-profile").onclick = () => {
    if (accountLocked || !current) return;
    const name = prompt("学习者姓名：", "学习者 " + (profiles.length + 1)); if (!name) return;
    current = L.newProfile(name); profiles.push(current); L.setActive(current.id); save();
    resetReviewSession(); renderAll(); setStatus("已新建 " + name);
  };
  document.getElementById("export-btn").onclick = () => {
    if (accountLocked || !current) { setStatus("请登录后导出学习进度。"); return; }
    const blob = new Blob([JSON.stringify({ format: "glon-learner-progress", version: 1, profile: current }, null, 2)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = current.id + ".glonprogress.json"; a.click();
  };
  document.getElementById("import-btn").onclick = () => document.getElementById("import-file").click();
  document.getElementById("import-file").onchange = (e) => {
    if (accountLocked || !current) return;
    const f = e.target.files[0]; if (!f) return; const r = new FileReader();
    r.onload = () => { try { const p = JSON.parse(r.result).profile; migrateProfile(p); profiles.push(p); current = p; L.setActive(p.id); save(); resetReviewSession(); renderAll(); setStatus("已导入 " + p.name); } catch (err) { setStatus("导入失败：" + err.message); } };
    r.readAsText(f);
  };
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
window.addEventListener("load", init);
setTimeout(init, 0);

// Browser/audio acceptance for GL-LANGUAGES-MANDARIN-INTERMEDIATE-01.
// Defaults to the trusted public preview; set GLON_MANDARIN_FIXTURE=1 for the
// internal loopback fixture (never a browser-facing URL).
const { chromium, request } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = (process.env.GLON_MANDARIN_BASE || 'https://preview.canto.tungjung.nz/experimental/mandarin-01').replace(/\/$/, '');
const FIXTURE = process.env.GLON_MANDARIN_FIXTURE === '1';
const EVIDENCE_DIR = process.env.GLON_MANDARIN_EVIDENCE || '/tmp';
const RESULT_FILE = process.env.GLON_MANDARIN_INTERMEDIATE_RESULT || '';
const PREFIX = 'glon-scope:experimental_mandarin-01:';
const COURSE = 'yue-for-mandarin-01';
const LESSON = 'mandarin-intermediate-25-day-01';
const BEGINNER = ['mandarin-01-day-01', 'mandarin-02-day-01', 'mandarin-03-day-01', 'mandarin-04-day-01'];
const MDIR = path.join(__dirname, '..', 'mandarin');
const COURSE_DATA = JSON.parse(fs.readFileSync(path.join(MDIR, 'course-intermediate-preview.json'), 'utf8'));
const LESSONS = COURSE_DATA.lessons.map((l) => l.id);

const ENGLISH_UI = [
  'New expression', 'Listen first', 'Recall from the English cue', 'Explanation',
  'Build the sentence', 'Use these words', 'Show the answer', 'Show the sentence',
  'I remembered it', 'Character exploration', 'Lesson complete', 'Start again',
  'Conversational Goals', 'Grammar Goals', 'Lesson goals', 'Ready',
  'Teaching narration', 'Replay all', 'Play narration',
];

function parseLessonFile(file) {
  const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);
  const cards = [];
  for (const raw of lines) {
    const line = raw.trim();
    if (!/^(explain|introduce|listen|recall|build|character|review)\b/.test(line)) continue;
    if (line === 'review') { cards.push({ kind: 'review' }); continue; }
    if (line.startsWith('explain ')) { cards.push({ kind: 'explain' }); continue; }
    if (line.startsWith('build ')) {
      const tokens = [...line.match(/^build \[([^\]]*)\]/)[1].matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((m) => m[1]);
      const rest = line.slice(line.indexOf(']') + 1);
      const qs = [...rest.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((m) => m[1]);
      cards.push({ kind: 'build', tokens, target: qs[0], english: qs[1], audio: qs[2] });
      continue;
    }
    const qs = [...line.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((m) => m[1]);
    if (line.startsWith('introduce ')) cards.push({ kind: 'introduce', target: qs[0], english: qs[1], lex: qs[2], audio: qs[3] });
    else if (line.startsWith('listen ')) cards.push({ kind: 'listen', target: qs[0], english: qs[1], audio: qs[2] });
    else if (line.startsWith('recall ')) cards.push({ kind: 'recall', prompt: qs[0], target: qs[1], english: qs[2], audio: qs[3] });
    else if (line.startsWith('character ')) cards.push({ kind: 'character', target: qs[0], lex: qs[1] });
  }
  return cards;
}

const SPEC = parseLessonFile(path.join(MDIR, 'intermediate/lessons/mandarin-intermediate-25-day-01.glon'));
const SELECTION = JSON.parse(fs.readFileSync(path.join(MDIR, 'intermediate/selection.json'), 'utf8'));
// Recall cards whose pre-reveal narration carries Cantonese stimulus audio
// (question/statements/base sentence) rather than the answer; these correctly
// expose the independent Cantonese replay control before reveal.
const RECALL_WITH_STIMULUS = new Set([39, 42, 44, 46, 48, 50, 52, 54, 56]);

function contextOptions(viewport, mobile = false, blockSW = true) {
  return {
    httpCredentials: { username: 'canto', password: 'test' },
    viewport,
    isMobile: !!mobile,
    hasTouch: !!mobile,
    ...(blockSW ? { serviceWorkers: 'block' } : {}),
    ...(FIXTURE ? { ignoreHTTPSErrors: true } : {}),
  };
}

async function pageFor(browser, viewport = { width: 1280, height: 900 }, mobile = false, blockSW = true) {
  const ctx = await browser.newContext(contextOptions(viewport, mobile, blockSW));
  const page = await ctx.newPage();
  await ctx.addInitScript(() => {
    try { if (!window.__testNativeGetItem) window.__testNativeGetItem = Storage.prototype.getItem; } catch (e) {}
  });
  page.setDefaultTimeout(15000);
  const logs = [];
  const audioRequests = [];
  const failed = [];
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') logs.push(m.type() + ': ' + m.text().slice(0, 300));
  });
  page.on('pageerror', (e) => logs.push('PAGEERROR: ' + e.message));
  page.on('request', (r) => { if (/\.(wav|mp3)(\?|$)/.test(r.url())) audioRequests.push(r.url()); });
  page.on('requestfailed', (r) => failed.push(r.url() + ' ' + (r.failure() && r.failure().errorText)));
  return { ctx, page, logs, audioRequests, failed };
}

async function cardInfo(frame) {
  return await frame.evaluate(() => {
    const root = document.querySelector('#glon-root');
    if (!root) return { missing: true };
    const q = (s) => { const el = root.querySelector(s); return el ? el.textContent.trim() : ''; };
    return {
      progress: q('.progress'),
      teacher: q('.teacher'),
      target: q('.target'),
      jyutping: q('.jyutping'),
      english: q('.english'),
      prompt: q('.prompt-en'),
      bar: q('.narration-bar'),
      barButtons: [...root.querySelectorAll('.narration-bar button')].map((b) => ({
        text: b.textContent.trim(),
        aria: b.getAttribute('aria-label'),
        target: b.hasAttribute('data-narration-target'),
      })),
      text: root.innerText,
      audios: [...root.querySelectorAll('[data-glon-event="audio-play"]')].map((e) => e.getAttribute('data-glon-value')),
      buttons: [...root.querySelectorAll('button')].map((b) => ({ text: b.textContent.trim(), ev: b.getAttribute('data-glon-event') })),
      complete: !!root.querySelector('.card.complete'),
      tokens: [...root.querySelectorAll('.build-bank .build-tile')].map((e) => e.dataset.buildSurface),
    };
  });
}

async function selectMainUnit(page, id) {
  await page.locator(`[data-main-unit="${id}"]`).click();
  await page.waitForTimeout(250);
}

async function openLesson(page, lessonId = LESSON) {
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  const isIntermediate = lessonId === LESSON;
  if (isIntermediate) await selectMainUnit(page, 'main-2');
  else await selectMainUnit(page, 'main-1');
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().click();
  await page.waitForTimeout(1200);
  const frame = page.frames().find((f) => f.url().includes('preview.html') && f.url().includes(lessonId));
  assert(frame, 'lesson iframe opened: ' + lessonId);
  await frame.locator('#goals-start').waitFor({ timeout: 12000 });
  return frame;
}

async function advance(page, frame) {
  const info = await cardInfo(frame);
  if (info.complete) return;
  if (info.buttons.some((b) => b.ev === 'next')) {
    await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="next"]').click());
  } else if (info.buttons.some((b) => b.ev === 'reveal')) {
    await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
    await page.waitForTimeout(120);
    await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="next"]').click());
  } else {
    const ok = await frame.evaluate(() => {
      const b = [...document.querySelectorAll('#glon-root button')].find((x) => /继续/.test(x.textContent));
      if (b) { b.click(); return true; } return false;
    });
    assert(ok, 'advance control present on ' + info.progress + ' ' + info.text.slice(0, 120));
  }
  await page.waitForTimeout(120);
}

async function assembleBuild(page, frame, tokens) {
  for (const token of tokens) {
    const clicked = await frame.evaluate((surface) => {
      const tile = [...document.querySelectorAll('#glon-root .build-bank .build-tile')]
        .find((el) => el.dataset.buildSurface === surface);
      if (!tile) return false;
      tile.click();
      return true;
    }, token);
    assert(clicked, 'build tile present: ' + token);
    await page.waitForTimeout(60);
  }
  const feedback = await frame.locator('#glon-root .build-feedback').innerText();
  assert(feedback.includes('✓ 顺序正确。'), 'build order accepted: ' + feedback);
}

async function apiValidation(apiCtx, result) {
  const curResp = await apiCtx.get(BASE + '/student/curriculum.json');
  assert.equal(curResp.status(), 200, 'curriculum HTTP 200');
  const cur = await curResp.json();
  assert.equal(cur.course.id, COURSE);
  assert.deepEqual(cur.mainUnits.map((m) => m.id), ['main-1', 'main-2']);
  assert.deepEqual(cur.units[0].lessons.map((l) => l.id), BEGINNER, 'four beginner lessons kept in main-1');
  assert.deepEqual(cur.units[1].lessons.map((l) => l.id), [LESSON], 'intermediate lesson in main-2');
  assert.equal(cur.preview.lessons, 5);

  const metaResp = await apiCtx.get(BASE + '/deploy-meta.json');
  assert.equal(metaResp.status(), 200);
  const meta = await metaResp.json();
  assert.equal(meta.build, '20261216-mandarin-intermediate-01');
  assert.equal(meta.experiment, 'GL-LANGUAGES-MANDARIN-INTERMEDIATE-01');
  assert.equal(meta.lessons.length, 5);
  const metaById = Object.fromEntries(meta.lessons.map((l) => [l.id, l]));
  assert.equal(metaById[LESSON].cards, 61);
  assert.equal(metaById[LESSON].targetExpressions, 14);

  const manResp = await apiCtx.get(BASE + '/audio/manifest.json');
  assert.equal(manResp.status(), 200);
  const manifest = await manResp.json();
  const entries = Object.fromEntries(manifest.entries.map((e) => [e.resourceId, e]));
  assert.equal(manifest.entries.length, 401, '401 manifest entries = 148 shared Cantonese + 253 Mandarin narration');
  assert.equal(manifest.narration.lessonCount, 5);
  assert.equal(manifest.narration.cardsWithNarration, 221);
  assert.equal(manifest.narration.totalSegments, 468);
  assert.equal(manifest.narration.mandarinSegments, 330);
  assert.equal(manifest.narration.mandarinUniqueClips, 253);
  assert.equal(manifest.narration.cantoneseSegments, 138);
  assert.equal(manifest.narration.cantoneseUniqueClips, 92);
  assert.equal(manifest.narration.instructionVoice, 'zh-CN-XiaoxiaoNeural');
  assert.equal(manifest.narration.instructionRate, '-5%');
  assert.equal(manifest.narration.instructionFormat, 'audio-24khz-48kbitrate-mono-mp3');
  for (const e of manifest.entries) {
    assert(!String(e.voice || '').startsWith('en-'), 'no English voice: ' + e.resourceId);
    assert(String(e.voice || '').startsWith('zh-HK-') || e.voice === 'zh-CN-XiaoxiaoNeural', 'unexpected voice: ' + e.voice);
    assert(e.voice !== 'zh-CN-XiaoxiaoNeural' || (e.lang === 'zh' && e.rate === '-5%' && e.provider === 'azure' && e.kind === 'narration'), 'Mandarin narration provenance: ' + e.resourceId);
  }

  // Existing four beginner sidecars must remain available and unchanged.
  for (const lid of BEGINNER) {
    const r = await apiCtx.get(BASE + '/narration/' + lid + '.json');
    assert.equal(r.status(), 200, 'beginner sidecar HTTP 200: ' + lid);
    const side = await r.json();
    assert.equal(side.cards.length, 40, 'beginner sidecar 40 cards: ' + lid);
    assert.equal(side.lessonId, lid);
    assert.equal(side.bundleHash, metaById[lid].bundleHash);
  }
  for (const lid of BEGINNER) {
    const r = await apiCtx.get(BASE + '/bundles/' + lid + '.glon');
    assert.equal(r.status(), 200, 'beginner bundle HTTP 200: ' + lid);
  }

  const sideResp = await apiCtx.get(BASE + '/narration/' + LESSON + '.json');
  assert.equal(sideResp.status(), 200, 'intermediate sidecar HTTP 200');
  const side = await sideResp.json();
  assert.equal(side.lessonId, LESSON);
  assert.equal(side.bundleHash, metaById[LESSON].bundleHash, 'sidecar bundleHash matches deploy-meta');
  assert.equal(side.cards.length, 61, '61 narrated cards');
  assert.deepEqual(side.cards.map((c) => c.slide), Array.from({ length: 61 }, (_, i) => i + 1));
  const forbiddenChars = new Set('唔該咩係佢邊識講聽謝見廣東話紐蘭晨嘅啲咗喺嚟冇乜'.split(''));
  const forbiddenTargets = [...SELECTION.targetExpressions, ...SELECTION.substitutionVariants]
    .map((t) => t.replace(/[。！？!?]+$/u, '')).filter((t) => t.length >= 2);
  let zh = 0, yue = 0, maxSeg = 0;
  const zhIds = new Set(), yueIds = new Set();
  const buildCards = new Set([32, 33]);
  for (const card of side.cards) {
    assert(card.segments.length >= 1 && card.segments.length <= 8, 'segments 1..8 on slide ' + card.slide);
    maxSeg = Math.max(maxSeg, card.segments.length);
    for (const seg of card.segments) {
      assert(['zh', 'yue'].includes(seg.lang), 'only zh/yue segments');
      const me = entries[seg.audio];
      assert(me, 'manifest entry for ' + seg.audio);
      assert.equal(me.text, seg.text, 'manifest text matches sidecar: ' + seg.audio);
      assert.equal(me.source, 'tts');
      assert.equal(me.provider, 'azure');
      if (seg.lang === 'zh') {
        zh++; zhIds.add(seg.audio);
        assert(/^nar-zh-[0-9a-f]{10}$/.test(seg.audio));
        assert(!/[A-Za-z0-9]/.test(seg.text), 'Mandarin narration no Latin/digits: ' + seg.text);
        const bad = [...seg.text].filter((ch) => forbiddenChars.has(ch));
        assert.equal(bad.length, 0, 'Mandarin narration no Cantonese chars: ' + bad.join('') + ' / ' + seg.text);
        for (const t of forbiddenTargets) assert(!seg.text.includes(t), 'Mandarin narration must not contain Cantonese target ' + t + ': ' + seg.text);
        assert.equal(me.voice, 'zh-CN-XiaoxiaoNeural');
        assert.equal(me.lang, 'zh');
        assert.equal(me.rate, '-5%');
        assert.equal(me.kind, 'narration');
        assert(/\.mp3$/.test(me.url));
        assert(me.bytes > 0);
      } else {
        yue++; yueIds.add(seg.audio);
        assert(!seg.audio.startsWith('nar-zh-'), 'yue segment is not Mandarin narration');
        assert(String(me.voice || '').startsWith('zh-HK-'), 'Cantonese target voice: ' + me.voice);
        assert(/\.(wav|mp3)$/.test(me.url), 'Cantonese target audio file: ' + me.url);
      }
    }
    // Build cards with no isolated recording must not carry a yue substitute.
    if (buildCards.has(card.slide)) {
      assert(!card.segments.some((s) => s.lang === 'yue'), 'missing phrase recording not substituted on slide ' + card.slide);
    }
  }
  assert.equal(zh, 102, '102 Mandarin segments');
  assert.equal(yue, 55, '55 Cantonese target segments');
  assert.equal(zhIds.size, 81, '81 unique Mandarin clips in intermediate lesson');
  assert.equal(yueIds.size, 39, '39 unique existing Cantonese clips');
  assert(maxSeg <= 8, 'max segments per card <= 8');
  // Gloss-only words have no isolated lexicon audio id and are not silently
  // substituted with a new word recording.
  const lexResp = await apiCtx.get(BASE + '/lexicon.json');
  assert.equal(lexResp.status(), 200, 'lexicon HTTP 200');
  const lex = await lexResp.json();
  const lexById = Object.fromEntries(lex.words.map((w) => [w.id, w]));
  for (const w of SELECTION.glossOnly) {
    const word = lexById['w:' + w.word] || Object.values(lexById).find((x) => x.traditional === w.word);
    assert(word, 'gloss-only lexicon entry kept: ' + w.word);
    assert(!word.audio, 'gloss-only word has no substituted isolated audio id: ' + w.word);
  }
  for (const missing of SELECTION.missingRecordings) {
    const matches = manifest.entries.filter((e) => e.text === missing.target);
    assert.equal(matches.length, 0, 'no substituted isolated manifest recording for declared missing phrase ' + missing.target);
  }

  // Verify every referenced audio URL (all 401 manifest entries) serves HTTP 200.
  const allUrls = [...new Set(manifest.entries.map((e) => BASE + '/' + e.url))];
  let audio200 = 0;
  for (let i = 0; i < allUrls.length; i += 20) {
    const batch = allUrls.slice(i, i + 20);
    const resps = await Promise.all(batch.map((u) => apiCtx.get(u)));
    resps.forEach((r, j) => {
      assert.equal(r.status(), 200, 'audio URL HTTP 200: ' + batch[j]);
      const ct = r.headers()['content-type'] || '';
      if (/nar-zh-/.test(batch[j])) assert(/audio\/mpeg/.test(ct), 'Mandarin narration content-type audio/mpeg: ' + ct);
      else assert(/audio\//.test(ct), 'Cantonese target audio content-type: ' + ct);
      audio200++;
    });
  }
  result.api = {
    lessons: LESSONS,
    build: meta.build,
    manifestEntries: manifest.entries.length,
    intermediateCards: side.cards.length,
    zhSegments: zh, yueSegments: yue, zhClips: zhIds.size, yueClips: yueIds.size,
    maxSegmentsPerCard: maxSeg,
    audioUrlsVerified: audio200,
    beginnerLessonsPreserved: BEGINNER,
  };
}

async function intermediateDesktop(browser, evidence, result) {
  const { ctx, page, logs, audioRequests, failed } = await pageFor(browser);
  await ctx.addInitScript(() => {
    try {
      if (!/^https?:/.test(location.protocol)) return;
      window.__testNativeGetItem = Storage.prototype.getItem;
      if (localStorage.getItem('glon-scope:experimental_mandarin-01:glon-intermediate-seed')) return;
      const now = Math.floor(Date.now() / 86400000);
      const profile = {
        id: 'learner-intermediate', name: 'Seed', created: now,
        prefs: { dailyNew: 10, showJyutping: true, showEnglish: true, speed: 1.0 },
        courses: [{
          courseId: 'cantonese-foundations', enrolled: true,
          lessonProgress: {
            'fsi-original-01-day-01': { started: true, completed: true, lastSlide: 8, best: '2026-12-01T00:00:00Z', reviewEnrolled: true, notes: 'preserve-me' },
          },
        }],
        items: {
          'cantonese-foundations:expr:existing': { reading: { interval: 1, ease100: 250, reps: 1, due: now + 3, lapses: 0, history: [] } },
          'yue-for-mandarin-01:expr:existing-mandarin': { reading: { interval: 1, ease100: 250, reps: 1, due: now + 3, lapses: 0, history: [] } },
        },
        history: [],
      };
      localStorage.setItem('glon-scope:experimental_mandarin-01:glon-l3-profiles-v1', JSON.stringify([profile]));
      localStorage.setItem('glon-scope:experimental_mandarin-01:glon-l3-active-v1', 'learner-intermediate');
      localStorage.setItem('glon-scope:experimental_mandarin-01:glon-intermediate-seed', '1');
    } catch (e) {}
  });
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  assert.equal(await page.evaluate(() => window.__GLON_STORAGE_PREFIX__), PREFIX, 'path-scoped storage prefix');
  assert.equal(await page.evaluate(() => window.__GLON_PATH_SCOPE__), '/experimental/mandarin-01/', 'path scope');
  const mainUnits = await page.locator('[data-main-unit]').evaluateAll((els) => els.map((e) => e.dataset.mainUnit));
  assert.deepEqual(mainUnits, ['main-1', 'main-2'], 'two main units rendered');
  let homeIds = await page.locator('[data-lesson-id]').evaluateAll((els) => els.map((e) => e.dataset.lessonId));
  assert.deepEqual(homeIds, BEGINNER, 'four beginner lessons remain on home main-1');
  const homeText = await page.locator('body').innerText();
  for (const zh of ['普通话使用者学粤语', '第一课：问候和自我介绍', '第二课：姓氏与住处', '第三课：称呼与道歉', '第四课：请求重复与表达能力']) {
    assert(homeText.includes(zh), 'home retains beginner title: ' + zh);
  }
  assert(!homeText.includes('中级第一课'), 'intermediate is in its own main unit, not mixed into main-1');
  await page.screenshot({ path: path.join(evidence, 'desktop-home-beginner-preserved.png'), fullPage: true });

  await selectMainUnit(page, 'main-2');
  homeIds = await page.locator('[data-lesson-id]').evaluateAll((els) => els.map((e) => e.dataset.lessonId));
  assert.deepEqual(homeIds, [LESSON], 'intermediate lesson listed under main-2');
  const interHome = await page.locator('body').innerText();
  assert(interHome.includes('中级第一课：虽然……但是……'), 'intermediate title visible');
  await page.screenshot({ path: path.join(evidence, 'desktop-home-intermediate.png'), fullPage: true });

  const frame = await openLesson(page, LESSON);
  const goals = await frame.locator('#goals-screen').innerText();
  for (const zh of ['会话目标', '语法目标', '先学习新词', '雖然…但係…', '開始'.replace('開', '开')]) {
    assert(goals.includes(zh), 'intermediate goals Chinese: ' + zh);
  }
  for (const en of ['Conversational Goals', 'Grammar Goals', 'Start']) assert(!goals.includes(en), 'goals no English: ' + en);
  await frame.locator('#goals-start').click();
  await page.waitForTimeout(500);
  let info = await cardInfo(frame);
  assert.equal(info.progress, '卡片 1 / 61', 'intermediate starts at 1/61');
  assert(info.bar.includes('教学旁白') && info.bar.includes('重听全部'), 'narration bar on card 1');
  await frame.waitForFunction(() => window.narrationAudio && !window.narrationAudio.paused, null, { timeout: 8000 });
  const firstNar = await frame.evaluate(() => ({ src: window.narrationAudio.src, rate: window.narrationAudio.playbackRate }));
  assert(/nar-zh-/.test(firstNar.src), 'card 1 plays Mandarin narration: ' + firstNar.src);
  // Speed control applies to narration.
  await frame.locator('#settings-btn').click();
  await frame.locator('#speed').selectOption('0.75');
  await page.waitForTimeout(150);
  let st = await frame.evaluate(() => window.narrationAudio && window.narrationAudio.playbackRate);
  assert.equal(st, 0.75, '0.75x applies to live narration');
  await frame.locator('#settings-done').click();
  await page.screenshot({ path: path.join(evidence, 'desktop-intermediate-card1.png') });

  let builds = 0, recalls = 0, introduces = 0, explains = 0, targetReplayChecked = 0;
  for (let n = 1; n <= 61; n++) {
    await frame.locator('#glon-root .card').first().waitFor({ timeout: 5000 });
    info = await cardInfo(frame);
    assert.equal(info.progress, `卡片 ${n} / 61`, `card progress ${n}: ${info.progress}`);
    for (const en of ENGLISH_UI) assert(!info.text.includes(en), `card ${n} no English UI: ${en}`);
    const spec = SPEC[n - 1];
    assert(spec, 'spec for card ' + n);
    if (spec.kind === 'explain') {
      assert.equal(info.teacher, '讲解', `explain label ${n}`);
      assert(/[\u3400-\u9fff]{6,}/.test(info.text) && info.text.length > 30, `explain Chinese ${n}`);
      explains++;
    } else if (spec.kind === 'introduce') {
      assert.equal(info.teacher, '新表达', `introduce label ${n}`);
      assert.equal(info.target, spec.target, `introduce target ${n}: ${info.target}`);
      assert(info.jyutping.length > 0, `introduce jyutping ${n}`);
      assert(info.audios.includes(spec.audio), `introduce audio ${n}: ${info.audios.join(',')}`);
      introduces++;
      if (n === 3) {
        // Independent Cantonese replay: only the existing Cantonese word clip,
        // no Mandarin narration request.
        const before = audioRequests.length;
        await frame.locator('#glon-root [data-narration-target]').click();
        await page.waitForTimeout(250);
        const reqs = audioRequests.slice(before);
        assert(!reqs.some((u) => /nar-zh-/.test(u)), 'target-only replay requests no Mandarin narration: ' + reqs.join(' | '));
        assert(reqs.some((u) => u.includes('word-seoi1-jin4.wav')), 'target-only replay plays Cantonese word clip: ' + reqs.join(' | '));
        st = await frame.evaluate(() => window.narrationAudio && window.narrationAudio.src);
        assert(st && st.includes('word-seoi1-jin4.wav'), 'independent Cantonese replay source: ' + st);
        targetReplayChecked++;
      }
    } else if (spec.kind === 'recall') {
      assert(!info.target, `recall target hidden ${n}`);
      if (!RECALL_WITH_STIMULUS.has(n)) {
        assert(!info.barButtons.some((b) => b.target), `recall pre-reveal has no target replay ${n}`);
      } else {
        assert(info.barButtons.some((b) => b.target), `recall stimulus exposes independent Cantonese replay ${n}`);
      }
      const show = info.buttons.find((b) => b.ev === 'reveal');
      assert(show && show.text === '显示答案', `recall reveal label ${n}`);
      await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
      await page.waitForTimeout(140);
      info = await cardInfo(frame);
      assert.equal(info.target, spec.target, `recall target ${n}: ${info.target}`);
      assert(info.jyutping.length > 0, `recall jyutping ${n}`);
      assert(info.audios.includes(spec.audio), `recall audio ${n}: ${info.audios.join(',')}`);
      recalls++;
      if (n === 54) {
        // Substitution recall: valid audio is the existing shared answer clip.
        assert(info.text.includes('替换') || info.text.includes('完成句子') || info.target.includes('三年'), 'substitution recall rendered');
      }
    } else if (spec.kind === 'build') {
      assert.equal(info.teacher, '组装句子。', `build label ${n}`);
      for (const t of spec.tokens) assert(info.text.includes(t), `build chip ${n}: ${t}`);
      await assembleBuild(page, frame, spec.tokens);
      await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
      await page.waitForTimeout(160);
      info = await cardInfo(frame);
      assert.equal(info.target, spec.target, `build target ${n}: ${info.target}`);
      if (spec.audio) {
        assert(info.audios.includes(spec.audio), `build audio ${n}: ${info.audios.join(',')}`);
      } else {
        // Missing phrase recording must be visibly not substituted with a
        // different existing clip id.
        assert(!info.audios.some((a) => a && a.startsWith('fsi25c-')), `phrase build ${n} does not substitute full-sentence audio`);
      }
      builds++;
      if (n === 35) {
        const completeBuilds = await frame.locator('#glon-root .card .target').innerText();
        assert(completeBuilds.includes('雖然眼瞓，但係瞓唔著。'), 'full build target rendered');
        await page.screenshot({ path: path.join(evidence, 'desktop-intermediate-build-35.png') });
      }
    }
    if (n !== 61) await advance(page, frame);
  }
  assert.equal(builds, 4, 'four build cards');
  assert.equal(recalls, 27, '27 recall cards');
  assert.equal(introduces, 14, '14 vocabulary-first introduce cards');
  assert.equal(explains, 16, '16 explain cards');
  assert.equal(targetReplayChecked, 1, 'independent Cantonese replay checked');

  // Completion card.
  await advance(page, frame);
  await frame.locator('#glon-root .card.complete').waitFor({ timeout: 5000 });
  const completeText = await frame.locator('#glon-root .card.complete').innerText();
  assert(completeText.includes('完成本课') && completeText.includes('61 张卡片'), 'completion screen Chinese: ' + completeText);
  await page.screenshot({ path: path.join(evidence, 'desktop-intermediate-complete.png') });
  await page.waitForTimeout(900);

  const store = await page.evaluate(() => {
    const get = window.__testNativeGetItem;
    return {
      scopedProfiles: JSON.parse(get.call(localStorage, 'glon-scope:experimental_mandarin-01:glon-l3-profiles-v1') || 'null'),
      rawSentinel: JSON.parse(get.call(localStorage, 'glon-l3-profiles-v1') || 'null'),
    };
  });
  const prof = store.scopedProfiles.find((p) => p.id === 'learner-intermediate');
  assert(prof, 'seeded profile remains');
  const oldCourse = prof.courses.find((c) => c.courseId === 'cantonese-foundations');
  assert.equal(oldCourse.lessonProgress['fsi-original-01-day-01'].notes, 'preserve-me', 'English progress preserved');
  const mandarin = prof.courses.find((c) => c.courseId === COURSE);
  assert(mandarin, 'Mandarin course progress present');
  const lp = mandarin.lessonProgress[LESSON];
  assert(lp && lp.completed && lp.reviewEnrolled, 'intermediate lesson completed and review enrolled');
  const mandarinKeys = Object.keys(prof.items).filter((k) => k.startsWith(COURSE + ':'));
  for (const key of [
    'yue-for-mandarin-01:lex:w:雖然', 'yue-for-mandarin-01:lex:w:但係',
    'yue-for-mandarin-01:lex:w:瞓唔著', 'yue-for-mandarin-01:lex:w:女朋友',
    'yue-for-mandarin-01:lex:w:學',
  ]) assert(mandarinKeys.includes(key), 'SRS key present: ' + key);
  assert(mandarinKeys.length >= 20, 'SRS items enrolled: ' + mandarinKeys.length);
  assert(!mandarinKeys.some((k) => k.startsWith('cantonese-foundations:')), 'no cross-course SRS keys');
  assert(!audioRequests.some((u) => /nar-en-/.test(u)), 'no English narration requested');
  const narrationZhRequested = new Set(audioRequests.filter((u) => /nar-zh-/.test(u)));
  assert(narrationZhRequested.size >= 50, 'Mandarin narration clips loaded: ' + narrationZhRequested.size);

  // Review UI remains available and due items include intermediate words.
  await frame.locator('#exit-btn').click();
  await page.waitForTimeout(350);
  await page.locator('#tab-review').click();
  await page.waitForTimeout(300);
  const due = parseInt(await page.locator('#due-count-review').innerText(), 10);
  assert(due > 0, 'due review cards exist');
  await page.locator('#review-start').click();
  await page.waitForTimeout(450);
  const reviewText = await page.locator('#review-area').innerText();
  assert(reviewText.includes('显示答案'), 'review UI Simplified: ' + reviewText.slice(0, 160));
  await page.screenshot({ path: path.join(evidence, 'desktop-intermediate-review.png') });
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'desktop console/page errors: ' + logs.join(' | '));
  assert(failed.length === 0, 'desktop failed requests: ' + failed.join(' | '));

  result.desktop = {
    base: BASE, fixture: FIXTURE, cards: 61, builds, recalls, introduces, explains,
    targetReplayChecked, srsItems: mandarinKeys.length, dueReview: due,
    narrationZhRequested: narrationZhRequested.size,
    beginnerLessonsPreserved: BEGINNER, consoleErrors: 0,
  };
  await ctx.close();
}

async function beginnerAvailability(browser, evidence, result) {
  const { ctx, page, logs } = await pageFor(browser);
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  const checked = [];
  for (const lid of BEGINNER) {
    const frame = await openLesson(page, lid);
    const goals = await frame.locator('#goals-screen').innerText();
    assert(goals.includes('会话目标') && goals.includes('开始'), 'beginner goals available: ' + lid);
    await frame.locator('#goals-start').click();
    await page.waitForTimeout(350);
    const info = await cardInfo(frame);
    assert.equal(info.progress, '卡片 1 / 40', 'beginner lesson starts at 1/40: ' + lid);
    assert(info.bar.includes('教学旁白'), 'beginner narration bar: ' + lid);
    checked.push(lid);
    await frame.locator('#exit-btn').click();
    await page.waitForTimeout(250);
  }
  assert.equal(checked.length, 4, 'all four beginner lessons open');
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'beginner availability console errors: ' + logs.join(' | '));
  result.beginner = { checked, available: true };
  await ctx.close();
}

async function intermediateMobile(browser, evidence, result) {
  const { ctx, page, logs, audioRequests } = await pageFor(browser, { width: 390, height: 844 }, true);
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile home no overflow');
  await selectMainUnit(page, 'main-2');
  const homeText = await page.locator('body').innerText();
  assert(homeText.includes('中级第一课：虽然……但是……'), 'mobile intermediate home title');
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile main-2 home no overflow');
  await page.screenshot({ path: path.join(evidence, 'mobile-intermediate-home.png'), fullPage: true });
  const frame = await openLesson(page, LESSON);
  await frame.locator('#goals-start').click();
  await page.waitForTimeout(400);
  // Advance to card 3 (introduce 雖然) and check target + independent replay.
  await advance(page, frame);
  await advance(page, frame);
  const info = await cardInfo(frame);
  assert(info.progress === '卡片 3 / 61', 'mobile intermediate card 3');
  assert.equal(info.target, '雖然');
  assert.equal(info.jyutping, 'seoi1 jin4');
  assert(info.bar.includes('教学旁白') && info.bar.includes('重听粤语'), 'mobile intermediate narration bar');
  assert(await frame.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile intermediate lesson no overflow');
  const before = audioRequests.length;
  const reqWait = page.waitForRequest((r) => r.url().includes('word-seoi1-jin4.wav'), { timeout: 3000 }).catch(() => null);
  await frame.locator('#glon-root [data-narration-target]').click();
  await reqWait;
  await page.waitForTimeout(250);
  assert(audioRequests.slice(before).some((u) => u.includes('word-seoi1-jin4.wav')), 'mobile independent Cantonese replay requests word clip');
  assert(!audioRequests.slice(before).some((u) => /nar-zh-/.test(u)), 'mobile target-only replay requests no Mandarin narration');
  await page.screenshot({ path: path.join(evidence, 'mobile-intermediate-card3.png') });
  // Word popover works for the new vocabulary.
  await frame.evaluate(() => document.querySelector('#glon-root .target .lex').click());
  await frame.locator('.word-pop').waitFor({ timeout: 3000 });
  const pop = await frame.locator('.word-pop').innerText();
  assert(pop.includes('雖然') && pop.includes('seoi1 jin4') && pop.includes('▶ 词语发音'), 'mobile intermediate word popover: ' + pop.slice(0, 120));
  await frame.evaluate(() => document.querySelector('.word-pop .wp-close').click());
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'mobile console errors: ' + logs.join(' | '));
  result.mobile = { viewport: '390x844', card3: '雖然 / seoi1 jin4', independentCantoneseReplay: true, consoleErrors: 0 };
  await ctx.close();
}

async function serviceWorkerCheck(browser, result) {
  const ctx = await browser.newContext(contextOptions({ width: 1280, height: 900 }, false, false));
  const page = await ctx.newPage();
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.ready, null, { timeout: 15000 });
  await selectMainUnit(page, 'main-2');
  await page.locator(`[data-lesson-id="${LESSON}"]`).first().click();
  await page.waitForTimeout(1500);
  const scope = await page.evaluate(async () => (await navigator.serviceWorker.ready).scope);
  assert(scope.endsWith('/experimental/mandarin-01/'), 'service worker scope path-scoped: ' + scope);
  const cacheNames = await page.evaluate(() => caches.keys());
  assert(cacheNames.some((n) => n.includes('glon-path-experimental_mandarin-01-20261216-mandarin-intermediate-01')), 'cache name new build: ' + cacheNames.join(','));
  result.serviceWorker = { scope, cache: 'glon-path-experimental_mandarin-01-20261216-mandarin-intermediate-01' };
  await ctx.close();
}

(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });
  const result = { base: BASE, fixture: FIXTURE, checkedAt: new Date().toISOString() };
  try {
    const apiCtx = await request.newContext({
      httpCredentials: { username: 'canto', password: 'test' },
      ...(FIXTURE ? { ignoreHTTPSErrors: true } : {}),
    });
    await apiValidation(apiCtx, result);
    await apiCtx.dispose();
    await intermediateDesktop(browser, EVIDENCE_DIR, result);
    await beginnerAvailability(browser, EVIDENCE_DIR, result);
    await intermediateMobile(browser, EVIDENCE_DIR, result);
    await serviceWorkerCheck(browser, result);
    if (RESULT_FILE) fs.writeFileSync(RESULT_FILE, JSON.stringify(result, null, 2) + '\n');
    console.log('MANDARIN_INTERMEDIATE_ACCEPT_OK');
    console.log(JSON.stringify(result));
  } catch (e) {
    console.error('MANDARIN_INTERMEDIATE_ACCEPT_FAILED:', e && e.stack || e);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();

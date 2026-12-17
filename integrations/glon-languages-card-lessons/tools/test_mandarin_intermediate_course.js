// Browser/audio acceptance for GL-LANGUAGES-MANDARIN-INTERMEDIATE-02.
// Complete intermediate Mandarin course (FSI 25-30) plus the four accepted
// beginner lessons and bilingual evaluation questionnaire.
const { chromium, request } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = (process.env.GLON_MANDARIN_BASE || 'https://preview.canto.tungjung.nz/experimental/mandarin-01').replace(/\/$/, '');
const FIXTURE = process.env.GLON_MANDARIN_FIXTURE === '1';
const EVIDENCE_DIR = process.env.GLON_MANDARIN_EVIDENCE || '/tmp';
const RESULT_FILE = process.env.GLON_MANDARIN_COURSE_RESULT || process.env.GLON_MANDARIN_INTERMEDIATE_RESULT || '';
const PREFIX = 'glon-scope:experimental_mandarin-01:';
const COURSE = 'yue-for-mandarin-01';
const MDIR = path.join(__dirname, '..', 'mandarin');
const COURSE_DATA = JSON.parse(fs.readFileSync(path.join(MDIR, 'course-intermediate-preview.json'), 'utf8'));
const ALL_LESSONS = COURSE_DATA.lessons.map((l) => l.id);
const BEGINNER = ALL_LESSONS.filter((id) => /^mandarin-0[1-4]-day-01$/.test(id));
const INTERMEDIATE = ALL_LESSONS.filter((id) => id.startsWith('mandarin-intermediate-'));
const PROTO = 'mandarin-intermediate-25-day-01';
const NEW_LESSON = 'mandarin-intermediate-26-day-01';
const REPRESENTATIVES = [
  'mandarin-intermediate-25-day-08',
  'mandarin-intermediate-26-day-01',
  'mandarin-intermediate-27-day-05',
  'mandarin-intermediate-28-day-06',
  'mandarin-intermediate-29-day-03',
  'mandarin-intermediate-30-day-07',
];
const ENGLISH_UI = [
  'New expression', 'Listen first', 'Recall from the English cue', 'Explanation',
  'Build the sentence', 'Use these words', 'Show the answer', 'Show the sentence',
  'I remembered it', 'Character exploration', 'Lesson complete', 'Start again',
  'Conversational Goals', 'Grammar Goals', 'Lesson goals', 'Ready',
  'Teaching narration', 'Replay all', 'Play narration',
];

function lessonEntry(id) {
  const e = COURSE_DATA.lessons.find((x) => x.id === id);
  assert(e, 'course manifest entry: ' + id);
  return e;
}
function parseLessonFile(file) {
  const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);
  const cards = [];
  for (const raw of lines) {
    const line = raw.trim();
    if (!/^(explain|introduce|listen|recall|build|character|review)\b/.test(line)) continue;
    if (line === 'review') { cards.push({ kind: 'review' }); continue; }
    if (line.startsWith('explain ')) {
      const q = [...line.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((m) => m[1]);
      cards.push({ kind: 'explain', text: q[0] || '' });
      continue;
    }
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
function localLessonPath(entry) {
  // Combined manifest paths are relative to mandarin/.
  return path.join(MDIR, entry.lesson);
}
function localSelectionPath(entry) {
  return path.join(MDIR, entry.selection);
}
const NEW_SPEC = parseLessonFile(localLessonPath(lessonEntry(NEW_LESSON)));
const NEW_SEL = JSON.parse(fs.readFileSync(localSelectionPath(lessonEntry(NEW_LESSON)), 'utf8'));
const PROTO_SPEC = parseLessonFile(localLessonPath(lessonEntry(PROTO)));
const PROTO_SEL = JSON.parse(fs.readFileSync(localSelectionPath(lessonEntry(PROTO)), 'utf8'));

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
  await page.addInitScript(() => {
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
        text: b.textContent.trim(), aria: b.getAttribute('aria-label'), target: b.hasAttribute('data-narration-target'),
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
  await page.waitForTimeout(200);
}
function chapterOf(lid) {
  if (BEGINNER.includes(lid)) return 'unit-1';
  const m = lid.match(/^mandarin-intermediate-(\d+)-/);
  return `unit-fsi-original-${m[1]}`;
}
async function openLesson(page, lessonId) {
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  await selectMainUnit(page, BEGINNER.includes(lessonId) ? 'main-1' : 'main-2');
  const chap = chapterOf(lessonId);
  const block = page.locator(`.chapter-block[data-chapter="${chap}"]`);
  if (!(await block.evaluate((el) => el.classList.contains('expanded')))) {
    await block.locator('[data-toggle-chapter]').click();
    await page.waitForTimeout(150);
  }
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().click();
  await page.waitForTimeout(1100);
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
    await page.waitForTimeout(100);
    await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="next"]').click());
  } else {
    const ok = await frame.evaluate(() => {
      const b = [...document.querySelectorAll('#glon-root button')].find((x) => /继续/.test(x.textContent));
      if (b) { b.click(); return true; } return false;
    });
    assert(ok, 'advance control present on ' + info.progress + ' ' + info.text.slice(0, 120));
  }
  await page.waitForTimeout(90);
}
async function assembleBuild(page, frame, tokens) {
  for (const token of tokens) {
    const clicked = await frame.evaluate((surface) => {
      const tile = [...document.querySelectorAll('#glon-root .build-bank .build-tile')]
        .find((el) => el.dataset.buildSurface === surface);
      if (!tile) return false;
      tile.click(); return true;
    }, token);
    assert(clicked, 'build tile present: ' + token);
    await page.waitForTimeout(40);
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
  assert(cur.mainUnits[0].title.includes('初级') && cur.mainUnits[0].title.includes('普通话'), 'beginner main unit clearly labelled: ' + cur.mainUnits[0].title);
  assert(cur.mainUnits[1].title.includes('中级') && cur.mainUnits[1].title.includes('FSI'), 'intermediate main unit clearly labelled: ' + cur.mainUnits[1].title);
  const unitLessons = Object.fromEntries(cur.units.map((u) => [u.id, u.lessons.map((l) => l.id)]));
  assert.deepEqual(unitLessons['unit-1'], BEGINNER, 'four beginner lessons preserved in unit-1');
  assert.equal(cur.preview.lessons, ALL_LESSONS.length, 'all lessons in curriculum');
  for (const chapter of [25, 26, 27, 28, 29, 30]) {
    const expected = INTERMEDIATE.filter((id) => id.startsWith(`mandarin-intermediate-${chapter}-`));
    assert(expected.length > 0, 'chapter expected lessons: ' + chapter);
    assert.deepEqual(unitLessons[`unit-fsi-original-${chapter}`], expected, 'chapter lessons preserved: ' + chapter);
  }
  assert.equal(INTERMEDIATE.length, 44, '44 intermediate lessons in FSI 25-30');

  const metaResp = await apiCtx.get(BASE + '/deploy-meta.json');
  assert.equal(metaResp.status(), 200);
  const meta = await metaResp.json();
  assert.equal(meta.build, COURSE_DATA.build);
  assert.equal(meta.experiment, COURSE_DATA.experiment);
  assert.equal(meta.lessons.length, ALL_LESSONS.length);
  const metaById = Object.fromEntries(meta.lessons.map((l) => [l.id, l]));
  for (const lid of ALL_LESSONS) {
    const e = lessonEntry(lid);
    const spec = parseLessonFile(localLessonPath(e));
    assert(metaById[lid], 'deploy-meta lesson exists: ' + lid);
    assert.equal(metaById[lid].cards, spec.length, 'deploy-meta card count: ' + lid);
    assert.equal(metaById[lid].bundleHash, meta.lessons.find((x) => x.id === lid).bundleHash);
  }

  const manResp = await apiCtx.get(BASE + '/audio/manifest.json');
  assert.equal(manResp.status(), 200);
  const manifest = await manResp.json();
  const entries = Object.fromEntries(manifest.entries.map((e) => [e.resourceId, e]));
  assert.equal(manifest.narration.lessonCount, ALL_LESSONS.length);
  assert.equal(manifest.narration.instructionVoice, 'zh-CN-XiaoxiaoNeural');
  assert.equal(manifest.narration.instructionRate, '-5%');
  assert.equal(manifest.narration.instructionFormat, 'audio-24khz-48kbitrate-mono-mp3');
  const totalCards = ALL_LESSONS.reduce((s, id) => s + parseLessonFile(localLessonPath(lessonEntry(id))).length, 0);
  assert.equal(manifest.narration.cardsWithNarration, totalCards, 'every card narrated across course');
  const forbiddenChars = new Set('唔該咩係佢邊識講聽謝見廣東話紐蘭晨嘅啲咗喺嚟冇乜哋嘢睇呢嗰咦喎'.split(''));
  let zh = 0, yue = 0, maxSeg = 0, sidecarCount = 0;
  const zhIds = new Set(), yueIds = new Set();
  for (const lid of ALL_LESSONS) {
    const r = await apiCtx.get(BASE + '/narration/' + lid + '.json');
    assert.equal(r.status(), 200, 'sidecar HTTP 200: ' + lid);
    const side = await r.json();
    sidecarCount++;
    const e = lessonEntry(lid);
    const spec = parseLessonFile(localLessonPath(e));
    const sel = JSON.parse(fs.readFileSync(localSelectionPath(e), 'utf8'));
    assert.equal(side.lessonId, lid, 'sidecar lessonId: ' + lid);
    assert.equal(side.bundleHash, metaById[lid].bundleHash, 'sidecar bundleHash matches deploy-meta: ' + lid);
    assert.equal(side.cards.length, spec.length, 'sidecar card count: ' + lid);
    assert.deepEqual(side.cards.map((c) => c.slide), Array.from({ length: spec.length }, (_, i) => i + 1), 'sidecar slides: ' + lid);
    const forbiddenTargets = [...(sel.targetExpressions || []), ...(sel.substitutionVariants || [])]
      .map((t) => String(t).replace(/[。！？!?]+$/u, '')).filter((t) => t.length >= 2);
    for (const card of side.cards) {
      assert(card.segments.length >= 1 && card.segments.length <= 8, 'segments 1..8: ' + lid + ' slide ' + card.slide);
      maxSeg = Math.max(maxSeg, card.segments.length);
      for (const seg of card.segments) {
        assert(['zh', 'yue'].includes(seg.lang), 'only zh/yue segments: ' + lid + ' slide ' + card.slide);
        const me = entries[seg.audio];
        assert(me, 'manifest entry for ' + seg.audio + ' (' + lid + ' slide ' + card.slide + ')');
        assert.equal(me.text, seg.text, 'manifest text matches sidecar: ' + seg.audio);
        assert.equal(me.source, 'tts');
        assert.equal(me.provider, 'azure');
        if (seg.lang === 'zh') {
          zh++; zhIds.add(seg.audio);
          assert(/^nar-zh-[0-9a-f]{10}$/.test(seg.audio), 'narration id format: ' + seg.audio);
          assert(!/[A-Za-z0-9]/.test(seg.text), 'Mandarin narration no Latin/digits: ' + seg.text);
          const bad = [...seg.text].filter((ch) => forbiddenChars.has(ch));
          assert.equal(bad.length, 0, 'Mandarin narration no Cantonese chars: ' + bad.join('') + ' / ' + seg.text);
          for (const t of forbiddenTargets) assert(!seg.text.includes(t), 'Mandarin narration must not contain target ' + t + ': ' + seg.text);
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
    }
    const br = await apiCtx.get(BASE + '/bundles/' + e.bundle + '.glon');
    assert.equal(br.status(), 200, 'bundle HTTP 200: ' + lid);
  }
  assert.equal(sidecarCount, ALL_LESSONS.length);
  for (const e of manifest.entries) {
    assert(!String(e.voice || '').startsWith('en-'), 'no English voice: ' + e.resourceId);
    assert(String(e.voice || '').startsWith('zh-HK-') || e.voice === 'zh-CN-XiaoxiaoNeural', 'unexpected voice: ' + e.voice);
    assert(e.voice !== 'zh-CN-XiaoxiaoNeural' || (e.lang === 'zh' && e.rate === '-5%' && e.provider === 'azure' && e.kind === 'narration'), 'Mandarin narration provenance: ' + e.resourceId);
  }

  // Verify every referenced audio URL resolves on the public preview.
  const allUrls = [...new Set(manifest.entries.map((e) => BASE + '/' + e.url))];
  let audio200 = 0;
  for (let i = 0; i < allUrls.length; i += 40) {
    const batch = allUrls.slice(i, i + 40);
    const resps = await Promise.all(batch.map(async (u) => {
      const r = await apiCtx.fetch(u, { method: 'HEAD' });
      return { u, status: r.status(), ct: r.headers()['content-type'] || '' };
    }));
    for (const r of resps) {
      assert.equal(r.status, 200, 'audio URL HTTP 200: ' + r.u);
      if (/nar-zh-/.test(r.u)) assert(/audio\/mpeg/.test(r.ct), 'Mandarin narration content-type audio/mpeg: ' + r.ct);
      else assert(/audio\//.test(r.ct), 'Cantonese target audio content-type: ' + r.ct);
      audio200++;
    }
  }
  result.api = {
    lessons: ALL_LESSONS.length, beginner: BEGINNER.length, intermediate: INTERMEDIATE.length,
    units: cur.units.length, cards: totalCards, build: meta.build,
    manifestEntries: manifest.entries.length, zhSegments: zh, yueSegments: yue,
    zhClips: zhIds.size, yueClips: yueIds.size, maxSegmentsPerCard: maxSeg,
    audioUrlsVerified: audio200, sidecarsVerified: sidecarCount,
    narration: manifest.narration,
  };
}

async function seedProfile(page) {
  await page.addInitScript(() => {
    try {
      if (!/^https?:/.test(location.protocol)) return;
      window.__testNativeGetItem = Storage.prototype.getItem;
      if (localStorage.getItem('glon-scope:experimental_mandarin-01:glon-intermediate-course-seed')) return;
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
      localStorage.setItem('glon-scope:experimental_mandarin-01:glon-intermediate-course-seed', '1');
    } catch (e) {}
  });
}

async function homeAndChapterNavigation(browser, evidence, result) {
  const { ctx, page, logs } = await pageFor(browser);
  await seedProfile(page);
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  assert.equal(await page.evaluate(() => window.__GLON_STORAGE_PREFIX__), PREFIX, 'path-scoped storage prefix');
  assert.equal(await page.evaluate(() => window.__GLON_PATH_SCOPE__), '/experimental/mandarin-01/', 'path scope');
  const mainUnits = await page.locator('[data-main-unit]').evaluateAll((els) => els.map((e) => e.dataset.mainUnit));
  assert.deepEqual(mainUnits, ['main-1', 'main-2'], 'two main units rendered');
  let ids = await page.locator('[data-lesson-id]').evaluateAll((els) => els.map((e) => e.dataset.lessonId));
  assert.deepEqual(ids, BEGINNER, 'main-1 home lists the four beginner lessons');
  let text = await page.locator('body').innerText();
  for (const zh of ['初级粤语', '第一课：问候和自我介绍', '第二课：姓氏与住处', '第三课：称呼与道歉', '第四课：请求重复与表达能力']) {
    assert(text.includes(zh), 'home retains beginner label/title: ' + zh);
  }
  assert(!text.includes('中级第 1 课'), 'intermediate is not mixed into main-1');
  assert(await page.locator('#eval-link').count() === 1, 'evaluation questionnaire link visible');
  await page.screenshot({ path: path.join(evidence, 'desktop-home-beginner.png'), fullPage: true });

  await selectMainUnit(page, 'main-2');
  ids = await page.locator('[data-lesson-id]').evaluateAll((els) => els.map((e) => e.dataset.lessonId));
  assert.deepEqual(ids, INTERMEDIATE, 'main-2 lists all 44 intermediate lessons');
  text = await page.locator('body').textContent();
  for (const zh of ['中级粤语', 'FSI 第25课', 'FSI 第26课', 'FSI 第27课', 'FSI 第28课', 'FSI 第29课', 'FSI 第30课', '中级第一课：虽然……但是……', '中级第 44 课']) {
    assert(text.includes(zh), 'intermediate home label/title present: ' + zh);
  }
  // Check chapter expansion/navigation for each unit.
  for (const chapter of [25, 26, 27, 28, 29, 30]) {
    const uid = `unit-fsi-original-${chapter}`;
    const block = page.locator(`.chapter-block[data-chapter="${uid}"]`);
    assert(await block.count() === 1, 'chapter block present: ' + uid);
    if (!(await block.evaluate((el) => el.classList.contains('expanded')))) {
      await block.locator('[data-toggle-chapter]').click();
      await page.waitForTimeout(80);
    }
    const visible = await block.locator('[data-lesson-id]').evaluateAll((els) => els.map((e) => e.dataset.lessonId));
    assert(visible.length >= 7, 'chapter lessons navigable: ' + uid);
  }
  await page.screenshot({ path: path.join(evidence, 'desktop-home-intermediate.png'), fullPage: true });

  // Open one representative lesson from each chapter and confirm the player,
  // goals screen and lesson sidecar load.
  const opened = [];
  for (const lid of REPRESENTATIVES) {
    const frame = await openLesson(page, lid);
    const goals = await frame.locator('#goals-screen').innerText();
    assert(goals.includes('会话目标') && goals.includes('语法目标') && goals.includes('开始'), 'goals Chinese: ' + lid);
    await frame.locator('#goals-start').click();
    await frame.locator('#glon-root .narration-bar').waitFor({ timeout: 5000 });
    await page.waitForTimeout(180);
    const info = await cardInfo(frame);
    assert(info.bar.includes('教学旁白') && info.bar.includes('重听全部'), 'narration bar: ' + lid);
    opened.push(lid);
    await frame.locator('#exit-btn').click();
    await page.waitForTimeout(220);
  }
  assert.equal(opened.length, 6, 'representative lessons opened');
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'home console errors: ' + logs.join(' | '));
  result.navigation = { beginner: BEGINNER.length, intermediate: INTERMEDIATE.length, openedRepresentatives: opened };
  await ctx.close();
}

async function walkLesson(browser, lessonId, spec, selection, opts, result) {
  const { ctx, page, logs, audioRequests, failed } = await pageFor(browser);
  await seedProfile(page);
  const frame = await openLesson(page, lessonId);
  const goals = await frame.locator('#goals-screen').innerText();
  assert(goals.includes('会话目标') && goals.includes('语法目标'), 'goals Chinese: ' + lessonId);
  for (const en of ['Conversational Goals', 'Grammar Goals', 'Start']) assert(!goals.includes(en), 'goals no English: ' + lessonId + ' / ' + en);
  await frame.locator('#goals-start').click();
  await frame.locator('#glon-root .narration-bar').waitFor({ timeout: 5000 });
  await page.waitForTimeout(250);
  let info = await cardInfo(frame);
  assert.equal(info.progress, `卡片 1 / ${spec.length}`, lessonId + ' starts at 1/' + spec.length);
  assert(info.bar.includes('教学旁白') && info.bar.includes('重听全部'), 'narration bar on card 1: ' + lessonId);
  await frame.waitForFunction(() => window.narrationAudio && !window.narrationAudio.paused, null, { timeout: 8000 });
  const firstNar = await frame.evaluate(() => ({ src: window.narrationAudio.src, rate: window.narrationAudio.playbackRate }));
  assert(/nar-zh-/.test(firstNar.src), 'card 1 plays Mandarin narration: ' + firstNar.src);
  await frame.locator('#settings-btn').click();
  await frame.locator('#speed').selectOption('0.75');
  await page.waitForTimeout(120);
  assert.equal(await frame.evaluate(() => window.narrationAudio && window.narrationAudio.playbackRate), 0.75, '0.75x applies to narration');
  await frame.locator('#settings-done').click();
  await page.screenshot({ path: path.join(opts.evidence, opts.screenshotCard1 || 'desktop-intermediate-card1.png') });

  let builds = 0, recalls = 0, introduces = 0, explains = 0, targetReplay = 0;
  const targetReplayCard = opts.targetReplayCard || null;
  const recallWithStimulus = opts.recallWithStimulus || new Set();
  const recallNoTarget = opts.recallNoTarget || new Set();
  for (let n = 1; n <= spec.length; n++) {
    await frame.locator('#glon-root .card').first().waitFor({ timeout: 5000 });
    info = await cardInfo(frame);
    assert.equal(info.progress, `卡片 ${n} / ${spec.length}`, lessonId + ' card progress ' + n + ': ' + info.progress);
    for (const en of ENGLISH_UI) assert(!info.text.includes(en), lessonId + ' card ' + n + ' no English UI: ' + en);
    const card = spec[n - 1];
    if (card.kind === 'explain') {
      assert.equal(info.teacher, '讲解', lessonId + ' explain label ' + n);
      assert(/[\u3400-\u9fff]{6,}/.test(info.text) && info.text.length > 30, lessonId + ' explain Chinese ' + n);
      explains++;
    } else if (card.kind === 'introduce') {
      assert.equal(info.teacher, '新表达', lessonId + ' introduce label ' + n);
      assert.equal(info.target, card.target, lessonId + ' introduce target ' + n);
      assert(info.jyutping.length > 0, lessonId + ' introduce jyutping ' + n);
      assert(info.audios.includes(card.audio), lessonId + ' introduce audio ' + n + ': ' + info.audios.join(','));
      introduces++;
      if (targetReplayCard === n) {
        const before = audioRequests.length;
        await frame.locator('#glon-root [data-narration-target]').click();
        await page.waitForTimeout(220);
        const reqs = audioRequests.slice(before);
        assert(!reqs.some((u) => /nar-zh-/.test(u)), lessonId + ' target-only replay requests no Mandarin narration: ' + reqs.join(' | '));
        assert(reqs.length > 0 && reqs.some((u) => u.includes(card.target) || u.includes(card.audio)), lessonId + ' target-only replay requests target clip: ' + reqs.join(' | '));
        const src = await frame.evaluate(() => window.narrationAudio && window.narrationAudio.src);
        assert(src && !/nar-zh-/.test(src), lessonId + ' independent Cantonese replay source: ' + src);
        targetReplay++;
      }
    } else if (card.kind === 'recall') {
      assert(!info.target, lessonId + ' recall target hidden ' + n);
      if (recallWithStimulus.has(n)) assert(info.barButtons.some((b) => b.target), lessonId + ' recall stimulus exposes target replay ' + n);
      if (recallNoTarget.has(n)) assert(!info.barButtons.some((b) => b.target), lessonId + ' recall pre-reveal no target replay ' + n);
      const show = info.buttons.find((b) => b.ev === 'reveal');
      assert(show && show.text === '显示答案', lessonId + ' recall reveal label ' + n);
      await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
      await page.waitForTimeout(100);
      info = await cardInfo(frame);
      assert.equal(info.target, card.target, lessonId + ' recall target ' + n + ': ' + info.target);
      assert(info.jyutping.length > 0, lessonId + ' recall jyutping ' + n);
      assert(info.audios.includes(card.audio), lessonId + ' recall audio ' + n + ': ' + info.audios.join(','));
      recalls++;
    } else if (card.kind === 'build') {
      assert.equal(info.teacher, '组装句子。', lessonId + ' build label ' + n);
      for (const t of card.tokens) assert(info.text.includes(t), lessonId + ' build chip ' + n + ': ' + t);
      await assembleBuild(page, frame, card.tokens);
      await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
      await page.waitForTimeout(120);
      info = await cardInfo(frame);
      assert.equal(info.target, card.target, lessonId + ' build target ' + n + ': ' + info.target);
      if (card.audio) assert(info.audios.includes(card.audio), lessonId + ' build audio ' + n + ': ' + info.audios.join(','));
      builds++;
      if (opts.screenshotBuildCard === n) await page.screenshot({ path: path.join(opts.evidence, opts.screenshotBuild || 'desktop-intermediate-build.png') });
    }
    if (n !== spec.length) await advance(page, frame);
  }
  assert.equal(builds, spec.filter((c) => c.kind === 'build').length, lessonId + ' build count');
  assert.equal(recalls, spec.filter((c) => c.kind === 'recall').length, lessonId + ' recall count');
  assert.equal(introduces, spec.filter((c) => c.kind === 'introduce').length, lessonId + ' introduce count');
  assert.equal(explains, spec.filter((c) => c.kind === 'explain').length, lessonId + ' explain count');
  if (targetReplayCard) assert.equal(targetReplay, 1, lessonId + ' target replay checked');
  await advance(page, frame);
  await frame.locator('#glon-root .card.complete').waitFor({ timeout: 5000 });
  const completeText = await frame.locator('#glon-root .card.complete').innerText();
  assert(completeText.includes('完成本课') && completeText.includes(`${spec.length} 张卡片`), lessonId + ' completion screen Chinese: ' + completeText);
  await page.screenshot({ path: path.join(opts.evidence, opts.screenshotComplete || 'desktop-intermediate-complete.png') });
  await page.waitForTimeout(600);

  const store = await page.evaluate(() => {
    const get = window.__testNativeGetItem;
    return {
      scopedProfiles: JSON.parse(get.call(localStorage, 'glon-scope:experimental_mandarin-01:glon-l3-profiles-v1') || 'null'),
      rawSentinel: JSON.parse(get.call(localStorage, 'glon-l3-profiles-v1') || 'null'),
    };
  });
  const prof = store.scopedProfiles.find((p) => p.id === 'learner-intermediate');
  assert(prof, lessonId + ' seeded profile remains');
  const oldCourse = prof.courses.find((c) => c.courseId === 'cantonese-foundations');
  assert.equal(oldCourse.lessonProgress['fsi-original-01-day-01'].notes, 'preserve-me', lessonId + ' English progress preserved');
  const mandarin = prof.courses.find((c) => c.courseId === COURSE);
  assert(mandarin, lessonId + ' Mandarin course progress present');
  const lp = mandarin.lessonProgress[lessonId];
  assert(lp && lp.completed && lp.reviewEnrolled, lessonId + ' lesson completed and review enrolled');
  const mandarinKeys = Object.keys(prof.items).filter((k) => k.startsWith(COURSE + ':'));
  for (const key of (opts.srsKeys || [])) assert(mandarinKeys.includes(key), lessonId + ' SRS key present: ' + key);
  assert(mandarinKeys.length >= (opts.minSrs || 1), lessonId + ' SRS items enrolled: ' + mandarinKeys.length);
  assert(!mandarinKeys.some((k) => k.startsWith('cantonese-foundations:')), lessonId + ' no cross-course SRS keys');
  assert(!audioRequests.some((u) => /nar-en-/.test(u)), lessonId + ' no English narration requested');
  assert(!store.rawSentinel, lessonId + ' no unscoped profile written');
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, lessonId + ' console/page errors: ' + logs.join(' | '));
  assert(failed.length === 0, lessonId + ' failed requests: ' + failed.join(' | '));

  result[opts.resultKey] = {
    lessonId, cards: spec.length, builds, recalls, introduces, explains,
    targetReplayChecked: targetReplay, srsItems: mandarinKeys.length, consoleErrors: 0,
  };
  await ctx.close();
}

async function beginnerAvailability(browser, result) {
  const { ctx, page, logs } = await pageFor(browser);
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  const checked = [];
  for (const lid of BEGINNER) {
    const frame = await openLesson(page, lid);
    const goals = await frame.locator('#goals-screen').innerText();
    assert(goals.includes('会话目标') && goals.includes('开始'), 'beginner goals available: ' + lid);
    await frame.locator('#goals-start').click();
    await page.waitForTimeout(200);
    const info = await cardInfo(frame);
    assert.equal(info.progress, '卡片 1 / 40', 'beginner starts at 1/40: ' + lid);
    assert(info.bar.includes('教学旁白'), 'beginner narration bar: ' + lid);
    checked.push(lid);
    await frame.locator('#exit-btn').click();
    await page.waitForTimeout(150);
  }
  assert.equal(checked.length, 4, 'all four beginner lessons open');
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'beginner console errors: ' + logs.join(' | '));
  result.beginner = { checked, available: true };
  await ctx.close();
}

async function mobileCourseAndEvaluation(browser, evidence, result) {
  const { ctx, page, logs, audioRequests } = await pageFor(browser, { width: 390, height: 844 }, true);
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 12000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 12000 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile home no overflow');
  const evalHref = await page.locator('#eval-link').getAttribute('href');
  assert(evalHref && evalHref.includes('evaluation'), 'evaluation link target: ' + evalHref);
  await selectMainUnit(page, 'main-2');
  const homeText = await page.locator('body').innerText();
  assert(homeText.includes('中级粤语') && homeText.includes('中级第一课：虽然……但是……'), 'mobile intermediate home title');
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile main-2 no overflow');
  await page.screenshot({ path: path.join(evidence, 'mobile-intermediate-home.png'), fullPage: true });

  const frame = await openLesson(page, NEW_LESSON);
  await frame.locator('#goals-start').click();
  await frame.locator('#glon-root .narration-bar').waitFor({ timeout: 5000 });
  await page.waitForTimeout(220);
  await advance(page, frame); // card 2: first introduce
  const info = await cardInfo(frame);
  assert.equal(info.progress, `卡片 2 / ${NEW_SPEC.length}`, 'mobile new lesson card 2');
  assert.equal(info.target, NEW_SPEC[1].target, 'mobile first vocabulary target: ' + info.target);
  assert(info.jyutping.length > 0, 'mobile first vocabulary jyutping');
  assert(info.bar.includes('教学旁白') && info.bar.includes('重听粤语'), 'mobile narration bar');
  assert(await frame.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile lesson no overflow');
  const before = audioRequests.length;
  const reqWait = page.waitForRequest((r) => /\.(wav|mp3)(\?|$)/.test(r.url()) && !/nar-zh-/.test(r.url()), { timeout: 3000 }).catch(() => null);
  await frame.locator('#glon-root [data-narration-target]').click();
  await reqWait;
  await page.waitForTimeout(200);
  assert(audioRequests.slice(before).some((u) => /\.(wav|mp3)(\?|$)/.test(u) && !/nar-zh-/.test(u)), 'mobile independent Cantonese replay requests target audio');
  assert(!audioRequests.slice(before).some((u) => /nar-zh-/.test(u)), 'mobile target-only replay no Mandarin narration');
  await page.screenshot({ path: path.join(evidence, 'mobile-intermediate-card2.png'), fullPage: true });
  await frame.evaluate(() => document.querySelector('#glon-root .target .lex').click());
  await frame.locator('.word-pop').waitFor({ timeout: 3000 });
  const pop = await frame.locator('.word-pop').innerText();
  assert(pop.includes(info.target) && pop.includes('▶ 词语发音'), 'mobile word popover: ' + pop.slice(0, 140));
  await frame.evaluate(() => document.querySelector('.word-pop .wp-close').click());
  await frame.locator('#exit-btn').click();
  await page.waitForTimeout(250);

  // Bilingual evaluation questionnaire: no personal data fields, mobile layout,
  // required coverage and local summary generation.
  await page.goto(BASE + '/evaluation/', { waitUntil: 'load' });
  const evalText = await page.locator('body').innerText();
  for (const phrase of [
    '学习评价问卷', 'Cantonese Course Evaluation Questionnaire',
    '讲解是否清楚易懂', 'Mandarin explanations clear', 'natural',
    '粤语难度', 'Cantonese difficulty', '粤语发音质量', 'Cantonese pronunciation quality',
    '教学节奏', 'Pacing', '词汇和句子练习', 'Vocabulary and sentence exercises',
    '与英语版相比', 'Compared with the English edition', '令人困惑的地方', 'Confusing parts',
    '不收集姓名', 'does not ask for your name',
  ]) assert(evalText.includes(phrase) || (await page.locator('body').textContent()).includes(phrase), 'evaluation bilingual text: ' + phrase);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), 'mobile evaluation no overflow');
  const personal = await page.locator('input,textarea,select').evaluateAll((els) => els.map((el) => ({
    name: (el.getAttribute('name') || '').toLowerCase(), id: (el.id || '').toLowerCase(), type: (el.getAttribute('type') || '').toLowerCase(),
  })));
  for (const f of personal) {
    assert(!/(email|phone|tel|name|account|password|user)/.test(f.name + ' ' + f.id), 'evaluation has no personal info field: ' + JSON.stringify(f));
    assert(!['email', 'tel', 'password'].includes(f.type), 'evaluation input type is not PII: ' + JSON.stringify(f));
  }
  // Required choices.
  await page.locator('input[name="lessons"][value="beginner-1"]').check();
  await page.locator('input[name="lessons"][value="intermediate-25"]').check();
  await page.locator('input[name="clarity"][value="4"]').check();
  await page.locator('input[name="naturalness"][value="4"]').check();
  await page.selectOption('#difficulty', 'just_right');
  await page.locator('input[name="pronunciation"][value="4"]').check();
  await page.selectOption('#pacing', 'just_right');
  await page.locator('input[name="exercises"][value="5"]').check();
  await page.selectOption('#preference', 'mandarin_edition');
  await page.fill('#confusing', '第 9 课第 12 张卡片的词义');
  await page.fill('#comments', '词汇先行很有帮助');
  await page.locator('#generate').click();
  await page.waitForTimeout(120);
  const summaryText = await page.locator('#summary').innerText();
  const summary = JSON.parse(summaryText);
  assert.equal(summary.schema, 'glon-mandarin-evaluation-response');
  assert.equal(summary.courseId, COURSE);
  assert.deepEqual(summary.lessonsTried, ['beginner-1', 'intermediate-25']);
  assert.equal(summary.clarity, 4);
  assert.equal(summary.naturalness, 4);
  assert.equal(summary.difficulty, 'just_right');
  assert.equal(summary.pronunciationQuality, 4);
  assert.equal(summary.pacing, 'just_right');
  assert.equal(summary.exercisesUsefulness, 5);
  assert.equal(summary.preference, 'mandarin_edition');
  assert(summary.confusingInstructionsOrTranslations.includes('第 9 课'));
  assert.equal(await page.locator('#download').isDisabled(), false, 'download enabled');
  await page.screenshot({ path: path.join(evidence, 'mobile-evaluation-summary.png'), fullPage: true });
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'mobile console errors: ' + logs.join(' | '));
  result.mobile = { viewport: '390x844', newLessonCard: info.target, independentCantoneseReplay: true, evaluationQuestionnaire: true, consoleErrors: 0 };
  await ctx.close();
}

async function serviceWorkerCheck(browser, result) {
  const ctx = await browser.newContext(contextOptions({ width: 1280, height: 900 }, false, false));
  const page = await ctx.newPage();
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.ready, null, { timeout: 15000 });
  await selectMainUnit(page, 'main-2');
  const block = page.locator('.chapter-block[data-chapter="unit-fsi-original-25"]');
  if (!(await block.evaluate((el) => el.classList.contains('expanded')))) {
    await block.locator('[data-toggle-chapter]').click();
    await page.waitForTimeout(120);
  }
  await page.locator(`[data-lesson-id="${PROTO}"]`).first().click();
  await page.waitForTimeout(1200);
  const scope = await page.evaluate(async () => (await navigator.serviceWorker.ready).scope);
  assert(scope.endsWith('/experimental/mandarin-01/'), 'service worker scope path-scoped: ' + scope);
  const cacheNames = await page.evaluate(() => caches.keys());
  const expectedCache = `glon-path-experimental_mandarin-01-${COURSE_DATA.build}`;
  assert(cacheNames.some((n) => n.includes(expectedCache)), 'cache name new build: ' + cacheNames.join(','));
  result.serviceWorker = { scope, cache: expectedCache };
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
    await homeAndChapterNavigation(browser, EVIDENCE_DIR, result);
    await walkLesson(browser, PROTO, PROTO_SPEC, PROTO_SEL, {
      evidence: EVIDENCE_DIR, resultKey: 'prototype',
      targetReplayCard: 3, recallWithStimulus: new Set([39, 42, 44, 46, 48, 50, 52, 54, 56]),
      srsKeys: ['yue-for-mandarin-01:lex:w:雖然', 'yue-for-mandarin-01:lex:w:但係', 'yue-for-mandarin-01:lex:w:瞓唔著', 'yue-for-mandarin-01:lex:w:女朋友', 'yue-for-mandarin-01:lex:w:學'],
      minSrs: 20,
      screenshotCard1: 'desktop-proto-card1.png', screenshotComplete: 'desktop-proto-complete.png',
    }, result);
    await walkLesson(browser, NEW_LESSON, NEW_SPEC, NEW_SEL, {
      evidence: EVIDENCE_DIR, resultKey: 'newLesson',
      targetReplayCard: 2, recallNoTarget: new Set([3]),
      srsKeys: ['yue-for-mandarin-01:lex:' + NEW_SEL.lexicon.find((r) => r.surface === NEW_SEL.targetExpressions[0]).id],
      minSrs: 10,
      screenshotCard1: 'desktop-new-card1.png', screenshotComplete: 'desktop-new-complete.png',
      screenshotBuildCard: NEW_SPEC.findIndex((c) => c.kind === 'build') + 1,
      screenshotBuild: 'desktop-new-build.png',
    }, result);
    await beginnerAvailability(browser, result);
    await mobileCourseAndEvaluation(browser, EVIDENCE_DIR, result);
    await serviceWorkerCheck(browser, result);
    if (RESULT_FILE) fs.writeFileSync(RESULT_FILE, JSON.stringify(result, null, 2) + '\n');
    console.log('MANDARIN_INTERMEDIATE_COURSE_ACCEPT_OK');
    console.log(JSON.stringify(result));
  } catch (e) {
    console.error('MANDARIN_INTERMEDIATE_COURSE_ACCEPT_FAILED:', e && e.stack || e);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();

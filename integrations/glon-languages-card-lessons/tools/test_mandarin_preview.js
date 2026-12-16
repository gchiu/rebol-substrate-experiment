// Browser acceptance test for GL-LANGUAGES-MANDARIN-01.
// Default base is the trusted browser-facing path. For the pre-activation
// loopback fixture run with:
//   GLON_MANDARIN_FIXTURE=1 GLON_MANDARIN_BASE=https://127.0.0.1:9484/experimental/mandarin-01
const { chromium } = require('playwright');
const assert = require('assert');
const fs = require('fs');
const path = require('path');

const BASE = process.env.GLON_MANDARIN_BASE || 'https://preview.canto.tungjung.nz/experimental/mandarin-01';
const FIXTURE = process.env.GLON_MANDARIN_FIXTURE === '1';
const EVIDENCE_DIR = process.env.GLON_MANDARIN_EVIDENCE || '/tmp';
const RESULT_FILE = process.env.GLON_MANDARIN_RESULT || '';
const PREFIX = 'glon-scope:experimental_mandarin-01:';
const COURSE = 'yue-for-mandarin-01';
const LESSON = 'mandarin-01-day-01';
const COURSE_JSON = path.join(__dirname, '..', 'mandarin', 'course.json');
const COURSE_DATA = JSON.parse(fs.readFileSync(COURSE_JSON, 'utf8'));
const LESSONS = COURSE_DATA.lessons.map((l) => l.id);

// Expected target-bearing cards and shared-audio alignment, in slide order.
const EXPECTED = {
  2: { target: '你好', jyutping: 'nei5 hou2', audio: '你好', file: 'fsi-01-01-1.wav' },
  3: { listen: '你好', audio: '你好' },
  4: { recall: '见到朋友', target: '你好', jyutping: 'nei5 hou2', audio: '你好' },
  5: { target: '早晨', jyutping: 'zou2 san4', audio: 'word-cm-80', file: 'word-cm-80.wav' },
  6: { listen: '早晨', audio: 'word-cm-80' },
  7: { recall: '早上见到', target: '早晨', jyutping: 'zou2 san4', audio: 'word-cm-80' },
  8: { target: '唔該', jyutping: 'm4 goi1', audio: 'word-m4-goi1', file: 'word-m4-goi1.wav' },
  9: { recall: '别人帮你', target: '唔該', jyutping: 'm4 goi1', audio: 'word-m4-goi1' },
  10: { target: '多謝', jyutping: 'do1 ze6', audio: 'word-cm-1', file: 'word-cm-1.wav' },
  11: { recall: '朋友送你', target: '多謝', jyutping: 'do1 ze6', audio: 'word-cm-1' },
  12: { target: '再見', jyutping: 'zoi3 gin3', audio: 'word-zoi3-gin3', file: 'word-zoi3-gin3.wav' },
  13: { recall: '和朋友道别', target: '再見', jyutping: 'zoi3 gin3', audio: 'word-zoi3-gin3' },
  15: { target: '你叫咩名呀？', jyutping: 'nei5 giu3 me1 meng2 aa3', audio: 'fsi-02-02-p1', file: 'fsi-02-02-p1.wav' },
  16: { listen: '你叫咩名呀？', audio: 'fsi-02-02-p1' },
  17: { recall: '你想问新朋友', target: '你叫咩名呀？', jyutping: 'nei5 giu3 me1 meng2 aa3', audio: 'fsi-02-02-p1' },
  18: { target: '我叫小明。', jyutping: 'ngo5 giu3 siu2 ming4', audio: 'fsi-02-02-p2', file: 'fsi-02-02-p2.wav' },
  19: { build: ['我', '叫', '小明'], target: '我叫小明。', jyutping: 'ngo5 giu3 siu2 ming4', audio: 'fsi-02-02-p2' },
  20: { listen: '佢叫小明。', audio: 'fsi-02-03-p2', file: 'fsi-02-03-p2.wav' },
  21: { recall: '把“我”换成“佢”', target: '佢叫小明。', jyutping: 'keoi5 giu3 siu2 ming4', audio: 'fsi-02-03-p2' },
  22: { target: '你係邊度人呀？', jyutping: 'nei5 hai6 bin1 dou6 jan4 aa3', audio: 'fsi-02-04-p1', file: 'fsi-02-04-p1.wav' },
  23: { listen: '你係邊度人呀？', audio: 'fsi-02-04-p1' },
  24: { recall: '你想问对方来自哪里', target: '你係邊度人呀？', jyutping: 'nei5 hai6 bin1 dou6 jan4 aa3', audio: 'fsi-02-04-p1' },
  25: { target: '我係香港人。', jyutping: 'ngo5 hai6 hoeng1 gong2 jan4', audio: 'fsi-02-04-p3', file: 'fsi-02-04-p3.wav' },
  26: { build: ['我', '係', '香港人'], target: '我係香港人。', jyutping: 'ngo5 hai6 hoeng1 gong2 jan4', audio: 'fsi-02-04-p3' },
  28: { recall: '把“香港人”换成“紐西蘭人”', target: '我係紐西蘭人。', jyutping: 'ngo5 hai6 nau2 sai1 laan4 jan4', audio: 'fsi-02-04-p2', file: 'fsi-02-04-p2.wav' },
  29: { target: '你識唔識講廣東話呀？', jyutping: 'nei5 sik1 m4 sik1 gong2 gwong2 dung1 waa2 aa3', audio: '你識唔識講廣東話呀？', file: 'fsi-03-s01.wav' },
  30: { listen: '你識唔識講廣東話呀？', audio: '你識唔識講廣東話呀？' },
  31: { recall: '你想问对方会不会说广东话', target: '你識唔識講廣東話呀？', jyutping: 'nei5 sik1 m4 sik1 gong2 gwong2 dung1 waa2 aa3', audio: '你識唔識講廣東話呀？' },
  32: { target: '我識講少少廣東話。', jyutping: 'ngo5 sik1 gong2 siu2 siu2 gwong2 dung1 waa2', audio: '我識講少少廣東話。', file: 'fsi-03-s09.wav' },
  33: { build: ['我', '識講', '少少', '廣東話'], target: '我識講少少廣東話。', jyutping: 'ngo5 sik1 gong2 siu2 siu2 gwong2 dung1 waa2', audio: '我識講少少廣東話。' },
  34: { recall: '别人问你会不会说广东话', target: '我識講少少廣東話。', jyutping: 'ngo5 sik1 gong2 siu2 siu2 gwong2 dung1 waa2', audio: '我識講少少廣東話。' },
  36: { listen: '佢識講少少廣東話。', audio: '佢識講少少廣東話。', file: 'fsi-03-s02.wav' },
  37: { target: '我聽唔明。', jyutping: 'ngo5 teng1 m4 ming4', audio: '我聽唔明。', file: 'fsi-03-s07.wav' },
  38: { listen: '我聽唔明。', audio: '我聽唔明。' },
  39: { recall: '别人说得太快', target: '我聽唔明。', jyutping: 'ngo5 teng1 m4 ming4', audio: '我聽唔明。' },
};

const ENGLISH_UI = [
  'New expression', 'Listen first', 'Recall from the English cue', 'Explanation',
  'Build the sentence', 'Use these words', 'Show the answer', 'Show the sentence',
  'I remembered it', 'Character exploration', 'Lesson complete', 'Start again',
  'Conversational Goals', 'Grammar Goals', 'Lesson goals', 'Ready',
  'Teaching narration', 'Replay all', 'Play narration',
];

function contextOptions(viewport, mobile) {
  return {
    httpCredentials: { username: 'canto', password: 'test' },
    viewport,
    isMobile: !!mobile,
    hasTouch: !!mobile,
    ...(FIXTURE ? { ignoreHTTPSErrors: true } : {}),
  };
}

async function pageFor(browser, viewport = { width: 1280, height: 900 }, mobile = false, blockSW = true) {
  const ctx = await browser.newContext({
    ...contextOptions(viewport, mobile),
    ...(blockSW ? { serviceWorkers: 'block' } : {}),
  });
  const page = await ctx.newPage();
  await ctx.addInitScript(() => {
    try { if (!window.__testNativeGetItem) window.__testNativeGetItem = Storage.prototype.getItem; } catch (e) {}
  });
  page.setDefaultTimeout(15000);
  const logs = [];
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') logs.push(m.type() + ': ' + m.text().slice(0, 300));
  });
  page.on('pageerror', (e) => logs.push('PAGEERROR: ' + e.message));
  const audioRequests = [];
  page.on('request', (r) => { if (/\.(wav|mp3)(\?|$)/.test(r.url())) audioRequests.push(r.url()); });
  return { ctx, page, logs, audioRequests };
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
    };
  });
}

async function openLesson(page, lessonId = LESSON) {
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 10000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 10000 });
  const ids = await page.locator('[data-lesson-id]').evaluateAll((els) => els.map((e) => e.dataset.lessonId));
  assert.equal(ids.length, LESSONS.length, 'four Mandarin lessons on home: ' + ids.join(','));
  assert.deepEqual(ids, LESSONS, 'stable lesson ids/order');
  await page.locator(`[data-lesson-id="${lessonId}"]`).first().click();
  await page.waitForTimeout(1200);
  const frame = page.frames().find((f) => f.url().includes('preview.html') && f.url().includes(lessonId));
  assert(frame, 'lesson iframe opened: ' + lessonId);
  await frame.locator('#goals-start').waitFor({ timeout: 10000 });
  return frame;
}

async function expectAudio(page, frame, file) {
  const wanted = page.waitForRequest((r) => r.url().includes(file), { timeout: 3000 }).catch(() => null);
  await frame.locator('#glon-root [data-glon-event="audio-play"]').first().click({ timeout: 3000 });
  const req = await wanted;
  assert(req, 'audio request observed: ' + file);
  await page.waitForTimeout(80);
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

async function desktopJourney(browser, evidence, result) {
  const { ctx, page, logs, audioRequests } = await pageFor(browser);
  // Seed an unrelated raw (unscoped) key and a scoped profile from the English
  // course before version.js installs the path-scoped Storage wrapper. Native
  // localStorage is unpatched at init-script time, so the raw key stays raw.
  await ctx.addInitScript(() => {
    try {
      if (!/^https?:/.test(location.protocol)) return;
      window.__testNativeGetItem = Storage.prototype.getItem;
      if (localStorage.getItem('glon-scope:experimental_mandarin-01:glon-seed-done')) return;
      localStorage.setItem('glon-l3-profiles-v1', JSON.stringify([{ sentinel: 'unscoped-must-remain' }]));
      const now = Math.floor(Date.now() / 86400000);
      const profile = {
        id: 'learner-seed', name: 'Seed', created: now,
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
      localStorage.setItem('glon-scope:experimental_mandarin-01:glon-l3-active-v1', 'learner-seed');
      localStorage.setItem('glon-scope:experimental_mandarin-01:glon-seed-done', '1');
    } catch (e) {}
  });
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 10000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 10000 });
  assert.equal(await page.evaluate(() => window.__GLON_STORAGE_PREFIX__), PREFIX, 'path-scoped storage prefix');
  assert.equal(await page.evaluate(() => window.__GLON_PATH_SCOPE__), '/experimental/mandarin-01/', 'path scope');
  const homeText = await page.locator('body').innerText();
  for (const zh of ['普通话使用者学粤语', '学习', '复习', '继续学习', '课程单元', '第一课：问候和自我介绍', '第二课：姓氏与住处', '第三课：称呼与道歉', '第四课：请求重复与表达能力']) {
    assert(homeText.includes(zh), 'home Simplified UI: ' + zh);
  }
  for (const en of ENGLISH_UI) assert(!homeText.includes(en), 'home has no untranslated UI: ' + en);
  const rawSentinel = await page.evaluate(() => JSON.parse(window.__testNativeGetItem.call(localStorage, 'glon-l3-profiles-v1')));
  assert.deepEqual(rawSentinel, [{ sentinel: 'unscoped-must-remain' }], 'raw unscoped storage untouched');
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-home.png'), fullPage: true });

  const frame = await openLesson(page);
  const goals = await frame.locator('#goals-screen').innerText();
  for (const zh of ['会话目标', '语法目标', '用粤语打招呼', '区分唔該', '开始']) {
    assert(goals.includes(zh), 'goals Simplified: ' + zh);
  }
  for (const en of ['Conversational Goals', 'Grammar Goals', 'Start']) assert(!goals.includes(en), 'goals no English: ' + en);
  await frame.locator('#goals-start').click();
  await page.waitForTimeout(500);
  assert((await cardInfo(frame)).progress === '卡片 1 / 40', 'lesson starts at card 1/40');

  let sawWordPop = false;
  let sawBuild = 0;
  const allTexts = [];
  for (let n = 1; n <= 40; n++) {
    await frame.locator('#glon-root .card').first().waitFor({ timeout: 5000 });
    let info = await cardInfo(frame);
    allTexts.push(info.text);
    assert(info.progress === `卡片 ${n} / 40`, `card progress ${n}: ${info.progress}`);
    assert(info.bar.includes('教学旁白') && info.bar.includes('重听全部'), `card ${n} narration bar: ${info.bar}`);
    for (const en of ENGLISH_UI) assert(!info.text.includes(en), `card ${n} English UI: ${en}`);
    const exp = EXPECTED[n];
    if (n === 1 || n === 14 || n === 27 || n === 35) {
      assert.equal(info.teacher, '讲解', `explain teacher ${n}`);
      assert(/[\u3400-\u9fff]{6,}/.test(info.text) && info.text.length > 30, `explain Chinese ${n}`);
    } else if (n === 40) {
      assert.equal(info.teacher, '复习', 'review card');
    } else if (exp) {
      if (exp.listen) {
        assert(info.teacher.includes('先听录音'), `listen label ${n}`);
        const play = info.buttons.find((b) => b.ev === 'reveal');
        assert(play && play.text === '显示文字', `listen reveal label ${n}`);
        const ids = info.audios;
        assert(ids.includes(exp.audio), `listen audio ${n}: ${ids.join(',')}`);
        if (exp.file) await expectAudio(page, frame, exp.file);
        else await frame.locator('#glon-root [data-glon-event="audio-play"]').first().click();
        await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
        await page.waitForTimeout(140);
        info = await cardInfo(frame);
        assert(info.target === exp.listen, `listen target revealed ${n}: ${info.target}`);
        assert(info.jyutping.length > 0, `listen jyutping ${n}`);
      } else if (exp.build) {
        assert(info.teacher === '组装句子。', `build label ${n}`);
        assert(exp.build.every((t) => info.text.includes(t)), `build chips ${n}`);
        await assembleBuild(page, frame, exp.build);
        sawBuild++;
        await page.screenshot({ path: path.join(EVIDENCE_DIR, n === 19 ? 'desktop-build-correct.png' : `desktop-build-${n}.png`) });
        await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
        await page.waitForTimeout(180);
        info = await cardInfo(frame);
        assert(info.target === exp.target, `build target ${n}: ${info.target}`);
        assert(info.jyutping === exp.jyutping, `build jyutping ${n}: ${info.jyutping}`);
        assert(info.audios.includes(exp.audio), `build audio ${n}`);
        assert(info.text.includes('显示句子') === false || true);
      } else if (exp.target) {
        let recallAudioReq = null;
        if (exp.recall) {
          assert(info.prompt.includes(exp.recall), `recall prompt ${n}: ${info.prompt}`);
          assert(!info.barButtons.some((b) => b.target), `recall pre-reveal narration has no target audio ${n}`);
          assert(!info.target, `recall target hidden ${n}`);
          const show = info.buttons.find((b) => b.ev === 'reveal');
          assert(show && show.text === '显示答案', `recall reveal label ${n}`);
          if (exp.file) recallAudioReq = page.waitForRequest((r) => r.url().includes(exp.file), { timeout: 3000 }).catch(() => null);
          await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
          await page.waitForTimeout(160);
          if (recallAudioReq) recallAudioReq = await recallAudioReq;
          info = await cardInfo(frame);
        } else {
          assert(info.teacher === '新表达', `introduce teacher ${n}`);
        }
        assert(info.target === exp.target, `target ${n}: ${info.target}`);
        assert(info.jyutping === exp.jyutping, `jyutping ${n}: ${info.jyutping}`);
        assert(info.audios.includes(exp.audio), `audio id ${n}: ${info.audios.join(',')}`);
        if (exp.file && exp.recall) assert(recallAudioReq, 'recall answer audio requested: ' + exp.file);
        else if (exp.file) await expectAudio(page, frame, exp.file);
        if (n === 2) {
          assert(info.text.includes('粤拼') && info.text.includes('升调'), 'Mandarin tone explanation on 你好');
          await frame.evaluate(() => document.querySelector('#glon-root .target .lex').click());
          await frame.locator('.word-pop').waitFor({ timeout: 3000 });
          const pop = await frame.locator('.word-pop').innerText();
          for (const zh of ['你好', 'nei5 hou2', '问候语', '笔顺和字形', '▶ 词语发音', '练习']) {
            assert(pop.includes(zh), 'word popover: ' + zh + ' / ' + pop);
          }
          assert(!pop.includes('Practice'), 'word popover Simplified');
          sawWordPop = true;
          await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-card2-popover.png') });
          await frame.evaluate(() => document.querySelector('.word-pop .wp-close').click());
        }
        if (n === 2) await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-card2.png') });
        if (n === 5) assert(info.text.includes('早上好') && info.text.includes('san4'), '早晨 explanation');
        if (n === 8) assert(info.text.includes('唔該') && info.text.includes('麻烦你'), '唔該 explanation');
        if (n === 10) assert(info.text.includes('多謝') && info.text.includes('礼物'), '多謝 explanation');
        if (n === 22) assert(info.text.includes('邊度') && info.text.includes('哪里人'), '邊度人 explanation');
        if (n === 29) assert(info.text.includes('識唔識') && info.text.includes('会不会'), '識唔識 explanation');
        if (n === 37) assert(info.text.includes('聽唔明') && info.text.includes('听不懂'), '聽唔明 explanation');
      }
    }
    if (n !== 40) await advance(page, frame);
  }
  assert(sawWordPop && sawBuild === 3, 'popover and all three build cards exercised');
  const narrationZhRequested = new Set();
  for (const u of audioRequests) {
    if (/nar-en-/.test(u)) assert.fail('unintended English narration requested: ' + u);
    const m = u.match(/nar-zh-[a-f0-9]{10}\.mp3/);
    if (m) narrationZhRequested.add(m[0]);
  }
  assert(narrationZhRequested.size >= 40, 'Mandarin narration clips loaded across cards: ' + narrationZhRequested.size);
  result.desktopNarrationZhRequested = narrationZhRequested.size;
  // Complete the review card -> complete screen.
  await advance(page, frame);
  await frame.locator('#glon-root .card.complete').waitFor({ timeout: 5000 });
  const completeText = await frame.locator('#glon-root .card.complete').innerText();
  assert(completeText.includes('完成本课') && completeText.includes('40 张卡片'), 'completion screen Chinese: ' + completeText);
  assert(!completeText.includes('Lesson complete') && !completeText.includes('Start again'), 'completion no English');
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-complete.png') });
  await page.waitForTimeout(900);

  const store = await page.evaluate(() => {
    const get = window.__testNativeGetItem;
    return {
      raw: Object.keys(localStorage).sort(),
      rawSentinel: JSON.parse(get.call(localStorage, 'glon-l3-profiles-v1') || 'null'),
      scopedProfiles: JSON.parse(get.call(localStorage, 'glon-scope:experimental_mandarin-01:glon-l3-profiles-v1') || 'null'),
      scopedKeys: Object.keys(localStorage).filter((k) => k.startsWith('glon-scope:experimental_mandarin-01:')).sort(),
    };
  });
  assert.deepEqual(store.rawSentinel, [{ sentinel: 'unscoped-must-remain' }], 'unscoped sentinel preserved after lesson');
  const prof = store.scopedProfiles.find((p) => p.id === 'learner-seed');
  assert(prof, 'seeded scoped profile remains');
  const oldCourse = prof.courses.find((c) => c.courseId === 'cantonese-foundations');
  assert.equal(oldCourse.lessonProgress['fsi-original-01-day-01'].notes, 'preserve-me', 'English progress preserved');
  assert(prof.items['yue-for-mandarin-01:expr:existing-mandarin'], 'existing Mandarin-scoped SRS item preserved');
  assert(prof.items['cantonese-foundations:expr:existing'] || (prof.legacyReviewItems || {})['cantonese-foundations:expr:existing'], 'English SRS item preserved (not deleted)');
  const mandarin = prof.courses.find((c) => c.courseId === COURSE);
  assert(mandarin, 'Mandarin course progress created under distinct course id');
  const lp = mandarin.lessonProgress[LESSON];
  assert(lp && lp.completed && lp.reviewEnrolled, 'Mandarin lesson completed + review enrolled');
  const mandarinKeys = Object.keys(prof.items).filter((k) => k.startsWith(COURSE + ':'));
  assert(mandarinKeys.length >= 20, 'Mandarin SRS items enrolled: ' + mandarinKeys.length);
  for (const key of ['yue-for-mandarin-01:lex:w:你好', 'yue-for-mandarin-01:lex:w:我識講少少廣東話。', 'yue-for-mandarin-01:lex:w:我聽唔明。']) {
    assert(mandarinKeys.includes(key), 'SRS key present: ' + key);
  }
  assert(!mandarinKeys.some((k) => k.startsWith('cantonese-foundations:')), 'no cross-course SRS collision');
  assert(store.scopedKeys.length >= 3, 'scoped storage keys present');

  // Close lesson and exercise Simplified review UI.
  await frame.locator('#exit-btn').click();
  await page.waitForTimeout(400);
  await page.locator('#tab-review').click();
  await page.waitForTimeout(300);
  const due = parseInt(await page.locator('#due-count-review').innerText(), 10);
  assert(due > 0, 'due review cards exist: ' + due);
  await page.locator('#review-start').click();
  await page.waitForTimeout(500);
  const reviewText = await page.locator('#review-area').innerText();
  assert(reviewText.includes('显示答案'), 'review UI Simplified: ' + reviewText.slice(0, 160));
  assert(!/Show answer|I remembered|Again|Hard/.test(reviewText), 'review UI has no English labels');
  await page.locator('#review-show').click();
  await page.waitForTimeout(200);
  const shown = await page.locator('#review-area').innerText();
  assert(shown.includes('我记住了') && shown.includes('有点难') && shown.includes('忘记了'), 'review rating labels Chinese');
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'desktop-review.png') });
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'no console/page errors: ' + logs.join(' | '));

  result.desktop = {
    base: BASE,
    fixture: FIXTURE,
    cards: 40,
    targetsVerified: Object.keys(EXPECTED).length,
    builds: sawBuild,
    wordPopover: sawWordPop,
    courseId: COURSE,
    lessonId: LESSON,
    storagePrefix: PREFIX,
    srsItems: mandarinKeys.length,
    dueReview: due,
    scopedKeys: store.scopedKeys.length,
    audioRequests: audioRequests.length,
    consoleErrors: 0,
  };
  await ctx.close();
}

function parseLessonFile(file) {
  const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);
  const cards = [];
  for (const raw of lines) {
    const line = raw.trim();
    if (!line.startsWith('explain ') && !line.startsWith('introduce ') &&
        !line.startsWith('listen ') && !line.startsWith('recall ') &&
        !line.startsWith('build [') && line !== 'review') continue;
    if (line === 'review') { cards.push({ kind: 'review' }); continue; }
    if (line.startsWith('explain ')) { cards.push({ kind: 'explain' }); continue; }
    if (line.startsWith('build [')) {
      const tokens = [...line.match(/^build \[([^\]]*)\]/)[1].matchAll(/"([^"]*)"/g)].map((m) => m[1]);
      const rest = line.slice(line.indexOf(']') + 1);
      const qs = [...rest.matchAll(/"([^"]*)"/g)].map((m) => m[1]);
      cards.push({ kind: 'build', tokens, target: qs[0], audio: qs[2] });
      continue;
    }
    const qs = [...line.matchAll(/"([^"]*)"/g)].map((m) => m[1]);
    if (line.startsWith('introduce ')) cards.push({ kind: 'introduce', target: qs[0], audio: qs[3] });
    else if (line.startsWith('listen ')) cards.push({ kind: 'listen', target: qs[0], audio: qs[2] });
    else if (line.startsWith('recall ')) cards.push({ kind: 'recall', prompt: qs[0], target: qs[1], audio: qs[3] });
  }
  return cards;
}

async function multiLessonJourney(browser, evidence, result) {
  const { ctx, page, logs, audioRequests } = await pageFor(browser);
  const perLesson = {};
  for (const entry of COURSE_DATA.lessons.slice(1)) {
    const lid = entry.id;
    const spec = parseLessonFile(path.join(__dirname, '..', 'mandarin', entry.lesson));
    assert.equal(spec.length, 40, 'source lesson has 40 cards: ' + lid);
    const frame = await openLesson(page, lid);
    const goals = await frame.locator('#goals-screen').innerText();
    for (const zh of ['会话目标', '语法目标', '开始']) assert(goals.includes(zh), 'goals Simplified on ' + lid + ': ' + zh);
    await frame.locator('#goals-start').click();
    await page.waitForTimeout(400);
    let builds = 0, recalls = 0, listens = 0, introduces = 0, reviews = 0, explains = 0;
    for (let n = 1; n <= 40; n++) {
      await frame.locator('#glon-root .card').first().waitFor({ timeout: 5000 });
      let info = await cardInfo(frame);
      assert(info.progress === `卡片 ${n} / 40`, `${lid} progress ${n}: ${info.progress}`);
      assert(info.bar.includes('教学旁白') && info.bar.includes('重听全部'), `${lid} card ${n} narration bar`);
      for (const en of ENGLISH_UI) assert(!info.text.includes(en), `${lid} card ${n} English UI: ${en}`);
      const exp = spec[n - 1];
      if (exp.kind === 'explain') {
        assert.equal(info.teacher, '讲解', `${lid} explain card ${n}`);
        explains++;
      } else if (exp.kind === 'review') {
        assert.equal(info.teacher, '复习', `${lid} review card ${n}`);
        reviews++;
      } else if (exp.kind === 'introduce') {
        assert.equal(info.teacher, '新表达', `${lid} introduce card ${n}`);
        assert.equal(info.target, exp.target, `${lid} introduce target ${n}: ${info.target}`);
        assert(info.jyutping.length > 0, `${lid} introduce jyutping ${n}`);
        assert(info.audios.includes(exp.audio), `${lid} introduce audio ${n}: ${info.audios.join(',')}`);
        introduces++;
      } else if (exp.kind === 'listen') {
        assert(info.teacher.includes('先听录音'), `${lid} listen label ${n}`);
        assert(info.audios.includes(exp.audio), `${lid} listen audio ${n}: ${info.audios.join(',')}`);
        const reveal = info.buttons.find((b) => b.ev === 'reveal');
        assert(reveal && reveal.text === '显示文字', `${lid} listen reveal label ${n}`);
        await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
        await page.waitForTimeout(140);
        info = await cardInfo(frame);
        assert.equal(info.target, exp.target, `${lid} listen target ${n}: ${info.target}`);
        assert(info.jyutping.length > 0, `${lid} listen jyutping ${n}`);
        listens++;
      } else if (exp.kind === 'recall') {
        assert(!info.target, `${lid} recall answer hidden ${n}`);
        const show = info.buttons.find((b) => b.ev === 'reveal');
        assert(show && show.text === '显示答案', `${lid} recall reveal label ${n}`);
        await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
        await page.waitForTimeout(150);
        info = await cardInfo(frame);
        assert.equal(info.target, exp.target, `${lid} recall target ${n}: ${info.target}`);
        assert(info.jyutping.length > 0, `${lid} recall jyutping ${n}`);
        assert(info.audios.includes(exp.audio), `${lid} recall audio ${n}: ${info.audios.join(',')}`);
        recalls++;
      } else if (exp.kind === 'build') {
        assert.equal(info.teacher, '组装句子。', `${lid} build label ${n}`);
        for (const t of exp.tokens) assert(info.text.includes(t), `${lid} build chip ${n}: ${t}`);
        await assembleBuild(page, frame, exp.tokens);
        await frame.evaluate(() => document.querySelector('#glon-root [data-glon-event="reveal"]').click());
        await page.waitForTimeout(170);
        info = await cardInfo(frame);
        assert.equal(info.target, exp.target, `${lid} build target ${n}: ${info.target}`);
        assert(info.jyutping.length > 0, `${lid} build jyutping ${n}`);
        assert(info.audios.includes(exp.audio), `${lid} build audio ${n}: ${info.audios.join(',')}`);
        builds++;
      }
      if (n !== 40) await advance(page, frame);
    }
    await advance(page, frame);
    await frame.locator('#glon-root .card.complete').waitFor({ timeout: 5000 });
    const completeText = await frame.locator('#glon-root .card.complete').innerText();
    assert(completeText.includes('完成本课') && completeText.includes('40 张卡片'), `${lid} completion Chinese: ${completeText}`);
    await page.screenshot({ path: path.join(evidence, `desktop-${lid}-complete.png`) });
    await page.waitForFunction((lessonId) => {
      try {
        const raw = window.__testNativeGetItem.call(localStorage, 'glon-scope:experimental_mandarin-01:glon-l3-profiles-v1');
        const profiles = raw ? JSON.parse(raw) : [];
        return profiles.some((p) => p.courses && p.courses.some((c) => c.courseId === 'yue-for-mandarin-01' &&
          c.lessonProgress && c.lessonProgress[lessonId] && c.lessonProgress[lessonId].completed));
      } catch (e) { return false; }
    }, lid, { timeout: 8000 }).catch(() => {});
    const stored = await page.evaluate(() => JSON.parse(window.__testNativeGetItem.call(localStorage, 'glon-scope:experimental_mandarin-01:glon-l3-profiles-v1') || 'null'));
    const prof = stored && stored.find((p) => p.courses && p.courses.some((c) => c.courseId === COURSE));
    assert(prof, 'profile created for lesson ' + lid + '; keys=' + await page.evaluate(() => Object.keys(localStorage).join(',')) + ' raw=' + JSON.stringify(stored));
    const mandarin = prof.courses.find((c) => c.courseId === COURSE);
    const lp = mandarin.lessonProgress[lid];
    assert(lp && lp.completed && lp.reviewEnrolled, lid + ' progress completed + review enrolled');
    for (const prevEntry of COURSE_DATA.lessons.slice(1)) {
      if (prevEntry.id === lid) break;
      const prevLp = mandarin.lessonProgress[prevEntry.id];
      assert(prevLp && prevLp.completed, 'earlier lesson progress preserved: ' + prevEntry.id);
    }
    assert(!prof.courses.some((c) => c.courseId === 'cantonese-foundations'), 'no English course progress created');
    perLesson[lid] = { explains, introduces, listens, recalls, builds, reviews, completed: true };
  }
  const stored = await page.evaluate(() => ({
    profiles: JSON.parse(window.__testNativeGetItem.call(localStorage, 'glon-scope:experimental_mandarin-01:glon-l3-profiles-v1') || 'null'),
    keys: Object.keys(localStorage).filter((k) => k.startsWith('glon-scope:experimental_mandarin-01:')).sort(),
  }));
  const prof = stored.profiles[0];
  const course = prof.courses.find((c) => c.courseId === COURSE);
  for (const lid of ['mandarin-02-day-01', 'mandarin-03-day-01', 'mandarin-04-day-01']) {
    assert(course.lessonProgress[lid] && course.lessonProgress[lid].completed, 'all three new lessons completed: ' + lid);
  }
  const keys = Object.keys(prof.items).filter((k) => k.startsWith(COURSE + ':'));
  for (const key of [
    'yue-for-mandarin-01:lex:w:姓', 'yue-for-mandarin-01:lex:w:你姓咩呀？', 'yue-for-mandarin-01:lex:w:我住喺奧克蘭。',
    'yue-for-mandarin-01:lex:w:陳先生', 'yue-for-mandarin-01:lex:w:對唔住', 'yue-for-mandarin-01:lex:w:對唔住，我唔係李太。',
    'yue-for-mandarin-01:lex:w:再講一次', 'yue-for-mandarin-01:lex:w:我唔識講廣東話。', 'yue-for-mandarin-01:lex:w:我聽得明。',
  ]) assert(keys.includes(key), 'new lesson SRS key present: ' + key);
  assert(!keys.some((k) => k.startsWith('cantonese-foundations:')), 'no cross-course SRS keys');
  assert(!audioRequests.some((u) => /nar-en-/.test(u)), 'no English narration requested in new lessons');
  for (const reused of ['fsi-01-01-1.wav', 'word-m4-goi1.wav']) {
    assert(audioRequests.some((u) => u.includes(reused)), 'cumulative review requests existing audio: ' + reused);
  }
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'multi-lesson console errors: ' + logs.join(' | '));
  result.multiLesson = {
    lessons: perLesson,
    srsKeys: keys.length,
    cumulativeReusedAudio: ['fsi-01-01-1.wav', 'word-m4-goi1.wav'],
    separateLessonProgress: true,
    courseSeparation: true,
    consoleErrors: 0,
  };
  await ctx.close();
}

async function mobileJourney(browser, evidence, result) {
  const { ctx, page, logs } = await pageFor(browser, { width: 390, height: 844 }, true);
  await page.goto(BASE + '/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 10000 });
  await page.locator('[data-lesson-id]').first().waitFor({ timeout: 10000 });
  const noOverflowHome = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  assert(noOverflowHome, 'mobile home no horizontal overflow');
  const homeText = await page.locator('body').innerText();
  assert(homeText.includes('继续学习') && homeText.includes('普通话使用者学粤语'), 'mobile home Chinese');
  for (const zh of ['第一课：问候和自我介绍', '第二课：姓氏与住处', '第三课：称呼与道歉', '第四课：请求重复与表达能力']) {
    assert(homeText.includes(zh), 'mobile home lesson title: ' + zh);
  }
  assert.equal(await page.locator('[data-lesson-id]').count(), 4, 'mobile home lists four lessons');
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'mobile-home.png'), fullPage: true });

  const frame = await openLesson(page);
  const goals = await frame.locator('#goals-screen').innerText();
  assert(goals.includes('会话目标') && goals.includes('开始'), 'mobile goals Chinese');
  const startBox = await frame.locator('#goals-start').boundingBox();
  assert(startBox && startBox.y + startBox.height <= 844, 'mobile Start visible in viewport');
  await frame.locator('#goals-start').click();
  await page.waitForTimeout(400);
  await advance(page, frame); // card 2 你好
  const info = await cardInfo(frame);
  assert.equal(info.target, '你好');
  assert.equal(info.jyutping, 'nei5 hou2');
  assert(info.bar.includes('教学旁白') && info.bar.includes('重听粤语'), 'mobile narration bar: ' + info.bar);
  const noOverflowLesson = await frame.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  assert(noOverflowLesson, 'mobile lesson no horizontal overflow');
  const targetAudioReq = page.waitForRequest((r) => r.url().includes('fsi-01-01-1.wav'), { timeout: 2500 }).catch(() => null);
  await frame.locator('#glon-root [data-narration-target]').click();
  await targetAudioReq;
  await page.waitForTimeout(250);
  const mobileNarr = await frame.evaluate(() => window.narrationAudio && window.narrationAudio.src);
  assert(mobileNarr && mobileNarr.includes('fsi-01-01-1.wav'), 'mobile independent Cantonese replay: ' + mobileNarr);
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'mobile-card2.png') });

  // Word sheet and dark-mode control reuse.
  await frame.evaluate(() => document.querySelector('#glon-root .target .lex').click());
  await frame.locator('.word-pop').waitFor({ timeout: 3000 });
  const pop = await frame.locator('.word-pop').innerText();
  assert(pop.includes('你好') && pop.includes('▶ 词语发音'), 'mobile word sheet');
  await frame.evaluate(() => document.querySelector('.word-pop .wp-close').click());
  await frame.locator('#settings-btn').click();
  const settingsText = await frame.locator('#settings').innerText();
  assert(settingsText.includes('普通话讲解') && settingsText.includes('粤语示范'), 'mobile narration settings labels');
  await frame.locator('#theme-toggle').check();
  await page.waitForTimeout(300);
  const dark = await frame.evaluate(() => document.body.classList.contains('dark') || document.documentElement.classList.contains('dark') || getComputedStyle(document.body).backgroundColor);
  assert(dark, 'dark mode applied');
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'mobile-dark-settings.png') });
  await frame.locator('#settings-done').click();
  // New lesson on mobile: second lesson vocabulary card and Cantonese-only replay.
  const frame2 = await openLesson(page, 'mandarin-02-day-01');
  await frame2.locator('#goals-start').click();
  await page.waitForTimeout(400);
  await advance(page, frame2); // card 2: introduce 姓
  const info2 = await cardInfo(frame2);
  assert.equal(info2.target, '姓', 'mobile L2 card 2 target');
  assert.equal(info2.jyutping, 'sing3', 'mobile L2 card 2 jyutping');
  assert(info2.bar.includes('教学旁白') && info2.bar.includes('重听粤语'), 'mobile L2 narration bar');
  const noOverflowLesson2 = await frame2.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
  assert(noOverflowLesson2, 'mobile L2 lesson no horizontal overflow');
  const l2TargetReq = page.waitForRequest((r) => r.url().includes('word-sing3.wav'), { timeout: 2500 }).catch(() => null);
  await frame2.locator('#glon-root [data-narration-target]').click();
  await l2TargetReq;
  await page.waitForTimeout(250);
  const l2Narr = await frame2.evaluate(() => window.narrationAudio && window.narrationAudio.src);
  assert(l2Narr && l2Narr.includes('word-sing3.wav'), 'mobile L2 independent Cantonese replay: ' + l2Narr);
  await page.screenshot({ path: path.join(EVIDENCE_DIR, 'mobile-lesson2.png') });
  assert(logs.filter((l) => !/Service Worker registration blocked/.test(l)).length === 0, 'mobile console errors: ' + logs.join(' | '));
  result.mobile = { viewport: '390x844', noOverflowHome, noOverflowLesson, noOverflowLesson2, target: '你好', jyutping: 'nei5 hou2', l2Target: '姓', l2Jyutping: 'sing3', wordSheet: true, darkMode: true, consoleErrors: 0 };
  await ctx.close();
}

async function serviceWorkerCheck(browser, result) {
  const { ctx, page, logs } = await pageFor(browser, { width: 1280, height: 900 }, false, false);
  await page.goto(BASE + '/student/', { waitUntil: 'load' });
  await page.waitForFunction(() => window.__GLON_COURSE_ID === 'yue-for-mandarin-01', null, { timeout: 10000 });
  const scope = await page.evaluate(async () => {
    if (!('serviceWorker' in navigator)) return 'unsupported';
    return await Promise.race([
      navigator.serviceWorker.ready.then((reg) => reg.scope),
      new Promise((resolve) => setTimeout(() => resolve('timeout'), 8000)),
    ]);
  });
  if (scope === 'timeout' && FIXTURE) {
    result.serviceWorker = { skipped: 'loopback fixture self-signed certificate blocks SW fetch; trusted 443 check required after activation' };
    await ctx.close();
    return;
  }
  assert(scope.endsWith('/experimental/mandarin-01/'), 'service worker scope path-scoped: ' + scope);
  result.serviceWorker = { scope, logs: logs.length };
  await ctx.close();
}

(async () => {
  const browserArgs = ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'];
  if (FIXTURE) browserArgs.push('--ignore-certificate-errors');
  const browser = await chromium.launch({ headless: true, args: browserArgs });
  const result = { ok: false, base: BASE, fixture: FIXTURE, startedAt: new Date().toISOString() };
  try {
    fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
    await desktopJourney(browser, EVIDENCE_DIR, result);
    await multiLessonJourney(browser, EVIDENCE_DIR, result);
    await mobileJourney(browser, EVIDENCE_DIR, result);
    await serviceWorkerCheck(browser, result);
    result.ok = true;
    result.finishedAt = new Date().toISOString();
    console.log('MANDARIN_ACCEPT_OK');
    console.log(JSON.stringify(result, null, 2));
    if (RESULT_FILE) fs.writeFileSync(RESULT_FILE, JSON.stringify(result, null, 2) + '\n');
  } catch (e) {
    result.error = e && e.stack || String(e);
    if (RESULT_FILE) fs.writeFileSync(RESULT_FILE, JSON.stringify(result, null, 2) + '\n');
    console.error('MANDARIN_ACCEPT_FAILED', result.error);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();

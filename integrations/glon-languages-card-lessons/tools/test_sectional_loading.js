#!/usr/bin/env node
// Direct WASM-runtime check for the 78-card sectional-loading investigation.
// Requires bundles produced by build_sectional_experiment.py.
const fs = require('fs');

const PREVIEW = process.env.GLON_VOCAB_PREVIEW || '/var/tmp/glon-fsi-vocab-01-preview';
const SECTIONS = process.env.GLON_VOCAB_SECTIONS || '/tmp/vocab-01a-sections';
const bytes = fs.readFileSync(PREVIEW + '/glon.wasm');
const libraryFiles = [
  'libs/prelude.glon', 'libs/strings.glon', 'libs/strings-ext.glon',
  'bundles/cards/emit-min.glon', 'bundles/cards/progressive-engine.glon',
  'bundles/cards/card-engine.glon',
];
const libs = libraryFiles.map(f => fs.readFileSync(PREVIEW + '/' + f, 'utf8'));
const strip = s => s.replace(/^\s*narrate\s+\[[^\]]*\]\s*$/gm, '');
const loadFile = name => strip(fs.readFileSync(SECTIONS + '/' + name, 'utf8'));

async function freshRuntime() {
  let ex = null, html = '';
  const imports = {
    env: {
      host_print() {},
      host_set_text() {},
      host_set_html(handle, ptr, len) {
        html = new TextDecoder().decode(new Uint8Array(ex.memory.buffer, ptr, len));
      },
      host_canvas_script() {},
      host_call() {},
    },
  };
  const { instance } = await WebAssembly.instantiate(bytes, imports);
  ex = instance.exports;
  ex.glon_init();
  const enc = new TextEncoder();
  function put(s) {
    const b = enc.encode(s);
    const p = ex.glon_alloc(b.length);
    new Uint8Array(ex.memory.buffer).set(b, p);
    return [p, b.length];
  }
  function load(src) {
    const [p, n] = put(src);
    return ex.glon_load(p, n);
  }
  for (const lib of libs) {
    if (load(lib) !== 0) throw new Error('library failed to load');
  }
  function route() {
    const [p, n] = put('study');
    const rc = ex.glon_route(p, n);
    const m = html.match(/Card (\d+) \/ (\d+)/);
    return {
      rc,
      progress: m ? Number(m[1]) + '/' + Number(m[2]) : '',
      total: m ? Number(m[2]) : 0,
      complete: /card complete/.test(html),
    };
  }
  function event(token) {
    const [p, n] = put(token);
    const [vp, vn] = put('');
    return ex.glon_event(p, n, vp, vn);
  }
  function advanceUntilComplete(max) {
    let last = route();
    for (let i = 0; i < max && !last.complete; i++) {
      event('next');
      last = route();
      if (last.rc !== 0) throw new Error('route failed while advancing');
    }
    return last;
  }
  return { load, route, event, advanceUntilComplete };
}

(async () => {
  const full = loadFile('full78.glon');
  const s1 = loadFile('section1.glon');
  const s2 = loadFile('section2.glon');

  let rt = await freshRuntime();
  const fullRc = rt.load(full);
  if (fullRc !== -2) throw new Error('expected full78 to fail parse with -2, got ' + fullRc);
  console.log('full78 single bundle: glon_load rc=' + fullRc + ' (expected parser limit)');

  rt = await freshRuntime();
  if (rt.load(s1) !== 0) throw new Error('section1 failed fresh');
  let r = rt.route();
  if (r.rc !== 0 || r.total !== 50 || r.progress !== '1/50') throw new Error('section1 route: ' + JSON.stringify(r));
  r = rt.advanceUntilComplete(60);
  if (!r.complete) throw new Error('section1 did not complete');
  console.log('section1 fresh: loaded, completed 50 cards');

  rt = await freshRuntime();
  if (rt.load(s2) !== 0) throw new Error('section2 failed fresh');
  r = rt.route();
  if (r.rc !== 0 || r.total !== 28 || r.progress !== '1/28') throw new Error('section2 route: ' + JSON.stringify(r));
  r = rt.advanceUntilComplete(40);
  if (!r.complete) throw new Error('section2 did not complete');
  console.log('section2 fresh: loaded, completed 28 cards');

  rt = await freshRuntime();
  if (rt.load(s1) !== 0) throw new Error('section1 failed sequential');
  r = rt.advanceUntilComplete(60);
  if (!r.complete) throw new Error('section1 sequential did not complete');
  if (rt.load(s2) !== 0) throw new Error('section2 failed incremental load in same runtime');
  r = rt.route();
  if (!r.complete) throw new Error('expected old completed state before reset: ' + JSON.stringify(r));
  rt.event('restart');
  r = rt.route();
  if (r.rc !== 0 || r.total !== 28 || r.progress !== '1/28') throw new Error('section2 after restart: ' + JSON.stringify(r));
  r = rt.advanceUntilComplete(40);
  if (!r.complete) throw new Error('section2 sequential did not complete');
  console.log('same WASM instance: section1 complete -> glon_load(section2) -> restart -> section2 complete');
  console.log('SECTIONAL_LOADING_OK');
})().catch(e => { console.error('FAILED', e && e.stack || e); process.exit(1); });

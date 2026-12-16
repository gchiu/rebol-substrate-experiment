// GL-L3 scheduler driver: runs the Glon SM-2 policy (student/scheduler.glon)
// in a WASM instance. The scheduler is a pure function; the host injects the
// current day number (now) and the rating. No clock inside Glon.
//
// SRS8: glon_run parses a fresh program on every call and the standalone
// runtime keeps parsed/interned words in a persistent 64 KiB heap.  A page
// therefore stops after about 4,083 calls.  The scheduler is pure, so the WASM
// instance is recycled from cached bytes/module before that limit.  This does
// not reload the page or change the scheduling policy.  The underlying runtime
// issue is recorded separately; a future runtime reset/parse-arena fix should
// make this recycling unnecessary.
"use strict";
const isNode = typeof require !== "undefined" && typeof module !== "undefined";
const fs = isNode ? require("fs") : null;
const path = isNode ? require("path") : null;

const LIBS = ["prelude.glon", "strings.glon", "strings-ext.glon"];
const MAX_CALLS = 3000;
const SCHEDULER_POLICY_VERSION = 2;

let ex = null, mem = null, ready = false;
let calls = 0, boots = 0, totalCalls = 0;
let cached = null;              // { module, libTexts, schedText }

const isBrowser = !isNode && typeof window !== "undefined" && typeof fetch === "function";
async function readFile(p) { return isBrowser ? new Uint8Array(await (await fetch(isBrowser&&window.glonVer?window.glonVer(p):p)).arrayBuffer()) : fs.readFileSync(p); }
async function readText(p) { return isBrowser ? await (await fetch(isBrowser&&window.glonVer?window.glonVer(p):p)).text() : fs.readFileSync(p, "utf8"); }

function boot() {
  const inst = new WebAssembly.Instance(cached.module, { env: {
    host_print() {}, host_set_text() {}, host_set_html() {}, host_canvas_script() {}, host_call() {} } });
  ex = inst.exports; mem = new DataView(ex.memory.buffer);
  if (ex.glon_init() !== 0) throw new Error("glon_init");
  const view = () => new Uint8Array(ex.memory.buffer);
  const put = (s) => { const b = new TextEncoder().encode(s); const p = ex.glon_alloc(b.length); view().set(b, p); return [p, b.length]; };
  for (const l of LIBS) {
    const [p, n] = put(cached.libTexts[l]);
    if (ex.glon_load(p, n) !== 0) throw new Error("load " + l);
  }
  const [p, n] = put(cached.schedText);
  if (ex.glon_load(p, n) !== 0) throw new Error("load scheduler");
  calls = 0;
  boots += 1;
  ready = true;
}

async function init(wasmPath, libDir, schedPath) {
  if (!cached) {
    const wasmBytes = await readFile(wasmPath);
    const libTexts = {};
    const libPath = (l) => isBrowser ? libDir.replace(/\/$/, "") + "/" + l : path.join(libDir, l);
    for (const l of LIBS) libTexts[l] = await readText(libPath(l));
    cached = {
      module: new WebAssembly.Module(wasmBytes),
      libTexts,
      schedText: await readText(schedPath),
    };
  }
  boot();
}

// state = [interval ease100 reps due]; rating 0..3; now = day number.
// returns [interval ease100 reps due].
function schedule(state, rating, now) {
  if (!ready) throw new Error("scheduler not initialised");
  if (calls >= MAX_CALLS) boot();
  const view = () => new Uint8Array(ex.memory.buffer);
  const src = `sm2 reduce [${state[0]} ${state[1]} ${state[2]} ${state[3]}] ${rating} ${now}`;
  const b = new TextEncoder().encode(src);
  const p = ex.glon_alloc(b.length);
  view().set(b, p);
  ex.glon_run(p, b.length);
  const out = new TextDecoder().decode(view().subarray(ex.glon_result_ptr(), ex.glon_result_ptr() + ex.glon_result_len())).trim();
  // out = "[ i e r d ]"
  const nums = out.replace(/[\[\]]/g, "").trim().split(/\s+/).map(Number);
  if (nums.length !== 4 || nums.some((x) => isNaN(x))) throw new Error("bad scheduler result: " + out);
  calls += 1;
  totalCalls += 1;
  return nums;
}

const Scheduler = { init, schedule, version: SCHEDULER_POLICY_VERSION, stats: () => ({ calls, totalCalls, boots, maxCalls: MAX_CALLS }) };
if (typeof module !== "undefined" && module.exports) module.exports = Scheduler;
if (typeof window !== "undefined") window.Scheduler = Scheduler;

// CLI self-test: node scheduler.js <wasm> <libdir>
if (typeof require !== "undefined" && require.main === module) {
  const wasm = process.argv[2] || path.join(__dirname, "..", "glon.wasm");
  const libDir = process.argv[3] || path.join(__dirname, "..", "libs");
  init(wasm, libDir, path.join(__dirname, "scheduler.glon")).then(() => {
    const cases = [
      [[0, 250, 0, 0], 2, 100], [[0, 250, 0, 0], 3, 100],
      [[6, 250, 2, 106], 2, 106], [[6, 250, 2, 106], 0, 106], [[6, 250, 2, 106], 1, 106],
    ];
    for (const [s, r, n] of cases) console.log(JSON.stringify(s), r, n, "->", JSON.stringify(schedule(s, r, n)));
  }).catch((e) => { console.error(e); process.exit(1); });
}

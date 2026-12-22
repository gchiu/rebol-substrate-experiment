// GL-L3 scheduler driver: runs the Glon SM-2 policy (student/scheduler.glon)
// in a WASM instance. The scheduler is a pure function; the host injects the
// current day number (now) and the rating. No clock inside Glon.
"use strict";
const isNode = typeof require !== "undefined" && typeof module !== "undefined";
const fs = isNode ? require("fs") : null;
const path = isNode ? require("path") : null;

let ex = null, mem = null, ready = false;
const LIBS = ["prelude.glon", "strings.glon", "strings-ext.glon"];

const isBrowser = !isNode && typeof window !== "undefined" && typeof fetch === "function";
async function readFile(p) { return isBrowser ? new Uint8Array(await (await fetch(isBrowser&&window.glonVer?window.glonVer(p):p)).arrayBuffer()) : fs.readFileSync(p); }
async function readText(p) { return isBrowser ? await (await fetch(isBrowser&&window.glonVer?window.glonVer(p):p)).text() : fs.readFileSync(p, "utf8"); }

async function init(wasmPath, libDir, schedPath) {
  const wasmBytes = await readFile(wasmPath);
  const mod = new WebAssembly.Module(wasmBytes);
  const view = () => new Uint8Array(ex.memory.buffer);
  const inst = new WebAssembly.Instance(mod, { env: {
    host_print() {}, host_set_text() {}, host_set_html() {}, host_canvas_script() {}, host_call() {} } });
  ex = inst.exports; mem = new DataView(ex.memory.buffer);
  if (ex.glon_init() !== 0) throw new Error("glon_init");
  const put = (s) => { const b = new TextEncoder().encode(s); const p = ex.glon_alloc(b.length); view().set(b, p); return [p, b.length]; };
  const libPath = (l) => isBrowser ? libDir.replace(/\/$/, "") + "/" + l : path.join(libDir, l);
  for (const l of LIBS) { const [p, n] = put(await readText(libPath(l))); const rc = ex.glon_load(p, n); if (rc !== 0) throw new Error("load " + l + " " + rc); }
  const [p, n] = put(await readText(schedPath));
  const rc = ex.glon_load(p, n);
  if (rc !== 0) throw new Error("load scheduler " + rc);
  ready = true;
}

// state = [interval ease100 reps due]; rating 0..3; now = day number.
// returns [interval ease100 reps due].
function schedule(state, rating, now) {
  if (!ready) throw new Error("scheduler not initialised");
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
  return nums;
}

const Scheduler = { init, schedule };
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
// SRS8: minimal reproduction of the standalone glon_run scheduler limit.
// This test does not use learner.js, cloud.js or the application.  It drives
// glon_run directly, exactly as the old scheduler.js did, and records the first
// call that cannot produce a valid result.
const fs = require("fs");
const path = require("path");
const ROOT = process.env.S8_WEB || "/var/tmp/glon-card-accounts-stage/web";
const LIBS = ["prelude.glon", "strings.glon", "strings-ext.glon"];

const wasm = new WebAssembly.Module(fs.readFileSync(path.join(ROOT, "glon.wasm")));
const inst = new WebAssembly.Instance(wasm, { env: {
  host_print() {}, host_set_text() {}, host_set_html() {}, host_canvas_script() {}, host_call() {} } });
const ex = inst.exports;
const view = () => new Uint8Array(ex.memory.buffer);
const put = (s) => { const b = new TextEncoder().encode(s); const p = ex.glon_alloc(b.length); view().set(b, p); return [p, b.length]; };
if (ex.glon_init() !== 0) throw new Error("glon_init");
for (const l of LIBS) { const [p, n] = put(fs.readFileSync(path.join(ROOT, "libs", l), "utf8")); if (ex.glon_load(p, n) !== 0) throw new Error("load " + l); }
const [sp, sn] = put(fs.readFileSync(path.join(ROOT, "student", "scheduler.glon"), "utf8"));
if (ex.glon_load(sp, sn) !== 0) throw new Error("load scheduler");

let failedAt = null, last = null;
for (let i = 0; i < 5000; i++) {
  const src = `sm2 reduce [0 250 0 0] 2 ${100 + i}`;
  const b = new TextEncoder().encode(src);
  const p = ex.glon_alloc(b.length);
  view().set(b, p);
  ex.glon_run(p, b.length);
  const out = new TextDecoder().decode(view().subarray(ex.glon_result_ptr(), ex.glon_result_ptr() + ex.glon_result_len())).trim();
  last = out;
  const nums = out.replace(/[\[\]]/g, "").trim().split(/\s+/).map(Number);
  if (nums.length !== 4 || nums.some((n) => !Number.isFinite(n))) { failedAt = i + 1; break; }
}
console.log(JSON.stringify({ callsAttempted: failedAt || 5000, failedAt, lastResult: last, memoryBytes: ex.memory.buffer.byteLength }, null, 1));
process.exit(failedAt ? 0 : 2);

// SRS8: 100,000 sustained scheduler invocations through the production
// scheduler.js wrapper (which recycles the pure WASM instance before the
// runtime's persistent-parse heap is exhausted).
const path = require("path");
const ROOT = process.env.S8_WEB || "/var/tmp/glon-card-accounts-stage/web";
const S = require(path.join(ROOT, "student", "scheduler.js"));

(async () => {
  await S.init(path.join(ROOT, "glon.wasm"), path.join(ROOT, "libs"), path.join(ROOT, "student", "scheduler.glon"));
  let state = [0, 250, 0, 0];
  const t0 = Date.now();
  for (let i = 0; i < 100000; i++) {
    state = S.schedule(state, i % 4, 100 + Math.floor(i / 10));
    if (!state.every(Number.isFinite)) throw new Error("bad state at " + i);
  }
  console.log(JSON.stringify({
    calls: 100000,
    milliseconds: Date.now() - t0,
    scheduler: S.stats(),
    state,
    rss: process.memoryUsage().rss,
    heapUsed: process.memoryUsage().heapUsed,
  }, null, 1));
})().catch((e) => { console.error(e); process.exit(1); });

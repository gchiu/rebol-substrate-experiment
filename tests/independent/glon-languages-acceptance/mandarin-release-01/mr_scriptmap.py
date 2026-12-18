import json, sys, tempfile, time
from playwright.sync_api import sync_playwright
EDGE, CREDS, OUT = int(sys.argv[1]), sys.argv[2], sys.argv[3]
u = "mrA"; pw = json.load(open(CREDS))[u]
errs, smap = [], []
def resp(r):
    p = r.url.split("?")[0]
    if p.endswith("script-map.json"): smap.append((r.status, p.split(str(EDGE))[-1]))
    if r.status >= 400 and "/api/" not in p: errs.append("%d %s" % (r.status, p.split(str(EDGE))[-1]))
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(ignore_https_errors=True, service_workers="block")
    pg = ctx.new_page(); pg.on("response", resp)
    pg.on("console", lambda m: errs.append("console " + m.text[:160]) if m.type == "error" else None)
    pg.goto("https://127.0.0.1:%d/courses/mandarin/student/" % EDGE, wait_until="load")
    pg.locator('#cloud-slot input[autocomplete="username"]').wait_for(timeout=20000)
    pg.fill('#cloud-slot input[autocomplete="username"]', u); pg.fill('#cloud-slot input[type="password"]', pw)
    pg.locator("#cloud-slot form button").first.click(); pg.wait_for_timeout(8000); pg.wait_for_load_state("load")
    for lid in ("mandarin-01-day-01", "mandarin-intermediate-25-day-01", "mandarin-intermediate-30-day-07"):
        mu = pg.locator("[data-main-unit]")
        mu.first.wait_for(timeout=20000); pg.wait_for_timeout(1500)
        if mu.count(): mu.nth(0 if lid.startswith("mandarin-0") else mu.count() - 1).click(); pg.wait_for_timeout(600)
        pg.evaluate("[...document.querySelectorAll('.chapter-lessons.hidden')].forEach(x => x.classList.remove('hidden'))")
        loc = pg.locator('[data-lesson-id="%s"]' % lid)
        if not loc.count():
            res[lid] = "no such lesson in the list"; continue
        loc.first.evaluate("e => e.click()"); ok = False; t0 = time.time()
        while time.time() - t0 < 20 and not ok:
            fr = next((f for f in pg.frames if "preview.html" in f.url and lid in f.url), None)
            ok = bool(fr and (fr.locator("#goals-start:visible").count() or fr.locator("#glon-root .progress").count()))
            pg.wait_for_timeout(400)
        pg.wait_for_timeout(2500); res[lid] = "opened" if ok else "did not open"
        pg.goto("https://127.0.0.1:%d/courses/mandarin/student/" % EDGE, wait_until="load"); pg.wait_for_timeout(2500)
    ctx.close(); b.close()
r = {"lessons": res, "script_map_responses": smap, "non_api_errors": errs}
open(OUT, "w").write(json.dumps(r, indent=1, ensure_ascii=False))
print(json.dumps(r, indent=1, ensure_ascii=False))
print("SCRIPT_MAP_404", "ABSENT" if smap and all(s == 200 for s, _ in smap) and not any("script-map" in e for e in errs) else "PRESENT-OR-NOT-REQUESTED")

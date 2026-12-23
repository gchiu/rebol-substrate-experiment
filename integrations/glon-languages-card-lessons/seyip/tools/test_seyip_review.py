import os, sys, re
from pathlib import Path
from playwright.sync_api import sync_playwright
U = "https://preview.canto.tungjung.nz/experimental/vocabulary-01/seyip-recorder/review/"
pw = Path(os.environ["PWF"]).read_text().strip()
reqs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch()
    for vp in ({"width": 1280, "height": 900}, {"width": 390, "height": 844}):
        ctx = b.new_context(http_credentials={"username": "quin", "password": pw}, viewport=vp)
        ctx.on("request", lambda r: reqs.append((r.method, r.url.split("?")[0][:110])))
        ctx.on("response", lambda r: r.status >= 400 and bad.append((r.status, r.url.split("?")[0])))
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(U, wait_until="networkidle"); pg.wait_for_timeout(1500)
        cards = pg.locator(".card").count()
        summ = pg.locator("#summary").inner_text()
        res = pg.evaluate("""async () => {
          const out = {quin: 0, quinOk: 0, quinBytes: 0, dli: 0, dliOk: 0, dur: []};
          for (const a of document.querySelectorAll("audio")) {
            const isDli = a.src.startsWith("data:");
            const r = await fetch(a.src, {cache: "no-store"}); const buf = await r.arrayBuffer();
            const ok = r.ok && buf.byteLength > 1000 && new TextDecoder().decode(buf.slice(0, 4)) === "RIFF";
            if (isDli) { out.dli++; out.dliOk += ok; } else { out.quin++; out.quinOk += ok; out.quinBytes += buf.byteLength; }
          }
          const first = document.querySelector("audio"); first.muted = true;
          try { await first.play(); await new Promise(r => setTimeout(r, 1200)); out.played = first.currentTime > 0.3; first.pause(); } catch (e) { out.played = String(e); }
          return out; }""")
        pg.locator("#all").check(); pg.wait_for_timeout(300); allc = pg.locator(".card").count()
        sample = pg.locator(".card").first.inner_text().replace("\n", " | ")[:200]
        pg.screenshot(path=f"review-{vp['width']}.png", full_page=False)
        print(vp["width"], "cards", cards, "| all", allc, "|", summ, "|", res, "| errors", errs)
        print("  first card:", sample)
        ctx.close()
    b.close()
writes = [r for r in reqs if r[0] != "GET"]
print("non-GET requests:", writes, "| responses >=400:", bad)
print("REVIEW_OK" if not writes and not bad else "REVIEW_FAILED")

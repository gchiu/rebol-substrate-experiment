"""Reproduce browser login prompts on the Seyip review page with Chrome's own auth handling.

No Playwright credentials: Chrome's network stack and auth cache behave as in a real
browser. Fetch.authRequired fires where a real browser would show a login box; the
script answers it (as the user typing the login) and counts it. Network events record
every request with its status, realm, resource type and whether Authorization was sent.
Prints no credential.   diag_auth.py USER PASSWORD_FILE [PATH]
"""
import sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
user, pw = sys.argv[1], Path(sys.argv[2]).read_text().strip()
path = sys.argv[3] if len(sys.argv) > 3 else "seyip-recorder/review/"
U = "https://preview.canto.tungjung.nz/experimental/vocabulary-01/" + path
prompts, reqs, extra, resp = [], {}, {}, {}
short = lambda u: u.split("?")[0].replace("https://preview.canto.tungjung.nz", "")[:95] if not u.startswith("data:") else "data:"
with sync_playwright() as p:
    import os
    full = os.environ.get("FULL") == "1"   # full browser in new-headless mode: fetches favicons like a desktop browser
    b = p.chromium.launch(headless=not full, args=["--autoplay-policy=no-user-gesture-required"] + (["--headless=new"] if full else []))
    ctx = b.new_context()
    pg = ctx.new_page()
    cdp = ctx.new_cdp_session(pg)
    cdp.send("Network.enable")
    cdp.send("Fetch.enable", {"handleAuthRequests": True, "patterns": [{"urlPattern": "*"}]})
    def paused(e):
        cdp.send("Fetch.continueRequest", {"requestId": e["requestId"]})
    def auth(e):
        r = e["request"]; ch = e["authChallenge"]
        prompts.append((time.strftime("%H:%M:%S"), e.get("resourceType"), short(r["url"]), ch.get("scheme"), ch.get("realm"), ch.get("source")))
        again = sum(1 for x in prompts if x[2] == short(r["url"])) > 2   # the user gives up after re-typing twice
        cdp.send("Fetch.continueWithAuth", {"requestId": e["requestId"], "authChallengeResponse": {"response": "CancelAuth"} if again else {"response": "ProvideCredentials", "username": user, "password": pw}})
    cdp.on("Fetch.requestPaused", paused)
    cdp.on("Fetch.authRequired", auth)
    cdp.on("Network.requestWillBeSent", lambda e: reqs.setdefault(e["requestId"], (e.get("type"), short(e["request"]["url"]))))
    cdp.on("Network.requestWillBeSentExtraInfo", lambda e: extra.setdefault(e["requestId"], []).append(any(k.lower() == "authorization" for k in e.get("headers", {}))))
    cdp.on("Network.responseReceivedExtraInfo", lambda e: resp.setdefault(e["requestId"], []).append((e.get("statusCode"), next((v for k, v in e.get("headers", {}).items() if k.lower() == "www-authenticate"), ""))))
    pg.goto(U, wait_until="networkidle"); pg.wait_for_timeout(4000)
    n_audio = pg.evaluate("document.querySelectorAll('audio').length")
    # play like a person: first three Quin takes and first two DLI clips, one at a time
    played = pg.evaluate("""async () => {
      const q = [...document.querySelectorAll('audio')].filter(a => !a.src.startsWith('data:')).slice(0, 3);
      const d = [...document.querySelectorAll('audio')].filter(a => a.src.startsWith('data:')).slice(0, 2);
      const out = [];
      for (const a of [...q, ...d]) { a.muted = true;
        try { await a.play(); await new Promise(r => setTimeout(r, 1500)); out.push([a.src.startsWith('data:') ? 'dli' : 'quin', +a.currentTime.toFixed(2), a.error ? a.error.code : 0]); a.pause(); }
        catch (e) { out.push(['err', String(e)]); } }
      return out; }""")
    pg.wait_for_timeout(1500)
    pg.reload(wait_until="networkidle"); pg.wait_for_timeout(1500)
    b.close()
print(f"mode {'full browser' if full else 'headless shell'} | user {user} | page {path} | audio elements {n_audio} | played {played}")
print(f"LOGIN PROMPTS (Fetch.authRequired): {len(prompts)}")
for x in prompts: print("  PROMPT", *x)
rows = []
for rid, (typ, url) in reqs.items():
    for i, (st, realm) in enumerate(resp.get(rid, [])):
        sent = extra.get(rid, [])
        rows.append((st, typ, url, "auth-sent" if (sent[i] if i < len(sent) else (sent[-1] if sent else False)) else "no-auth", realm))
print("responses:", len(rows))
for r in rows:
    if r[0] >= 400 or "favicon" in r[2]: print("  ", *r)
from collections import Counter
print("summary by (status,type,auth):", dict(Counter((r[0], r[1], r[3]) for r in rows)))

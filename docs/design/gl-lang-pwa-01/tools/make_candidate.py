#!/usr/bin/env python3
"""GL-LANG-PWA-01: build the candidate web files from live copies.

  make_candidate.py LIVE_DIR ICON_DIR OUT_DIR

Every edit asserts that its anchor occurs exactly once, so a changed live file
fails loudly instead of being patched in the wrong place.
"""
import json, os, shutil, sys
LIVE, ICONS, OUT = sys.argv[1:4]
OLD = "20261216-srs9-pilot-12"
V = "20261224-pwa-01"

def read(p): return open(os.path.join(LIVE, p), encoding="utf-8").read()
def write(p, s):
    d = os.path.join(OUT, p); os.makedirs(os.path.dirname(d), exist_ok=True)
    open(d, "w", encoding="utf-8").write(s)
def once(s, a, b, where):
    n = s.count(a)
    if n != 1: raise SystemExit(f"{where}: anchor found {n} times: {a[:70]!r}")
    return s.replace(a, b)

# Shared head block for pages outside /student/ (absolute URLs, all public on learn.tungjung.nz).
def head_block(manifest=True):
    lines = []
    if manifest:
        lines.append(f'<link rel="manifest" href="/student/manifest.webmanifest?v={V}">')
    lines += [
        f'<link rel="icon" type="image/png" sizes="32x32" href="/student/icons/favicon-32.png?v={V}">',
        f'<link rel="icon" type="image/png" sizes="16x16" href="/student/icons/favicon-16.png?v={V}">',
        f'<link rel="apple-touch-icon" sizes="180x180" href="/student/icons/apple-touch-icon.png?v={V}">',
    ]
    if manifest:
        lines += ['<meta name="apple-mobile-web-app-capable" content="yes">',
                  '<meta name="mobile-web-app-capable" content="yes">',
                  '<meta name="apple-mobile-web-app-title" content="Glon Languages">']
    return "\n".join(lines)

# 1. Manifest: one Glon Languages identity. The id stays /student/ so existing installs keep
#    their identity; the scope widens to the whole site so the Mandarin edition and the
#    teacher classroom open inside the installed app.
m = json.loads(read("student/manifest.webmanifest"))
assert m["id"] == "/student/" and m["start_url"] == "/student/"
m.update(name="Glon Languages", short_name="Glon Languages",
         description="Glon Languages: Cantonese and other Chinese languages for students and teachers.",
         scope="/")
for ic in m["icons"]:
    ic["src"] = ic["src"].replace("?v=" + OLD, "?v=" + V)
m["shortcuts"] = [{"name": "Teacher classroom", "short_name": "Classroom", "url": "/classroom/",
                   "icons": [{"src": f"/student/icons/icon-192.png?v={V}", "sizes": "192x192", "type": "image/png"}]}]
write("student/manifest.webmanifest", json.dumps(m, ensure_ascii=False, indent=2) + "\n")

# 2. Student page: new asset versions (the icons changed) and the app title.
s = read("student/index.html")
for a in ("manifest.webmanifest", "icons/favicon-32.png", "icons/favicon-16.png", "icons/favicon.ico", "icons/apple-touch-icon.png"):
    s = once(s, f'{a}?v={OLD}', f'{a}?v={V}', "student/index.html")
s = once(s, '<meta name="apple-mobile-web-app-title" content="Glon Cantonese">',
         '<meta name="apple-mobile-web-app-title" content="Glon Languages">', "student/index.html")
write("student/index.html", s)

# 3. Mandarin edition, teacher classroom and authoring: same identity and icons.
for p, manifest in [("courses/mandarin/student/index.html", True), ("classroom/index.html", True),
                    ("author/index.html", True), ("classroom/progress.html", False),
                    ("classroom/review.html", False), ("classroom/substitution.html", False),
                    ("classroom/teacher.html", False)]:
    s = read(p)
    if 'rel="icon"' in s or 'rel="manifest"' in s: raise SystemExit(p + " already declares icons")
    vp = '<meta name="viewport" content="width=device-width, initial-scale=1">'
    s = once(s, vp, vp + "\n" + head_block(manifest), p)
    if manifest and '<meta name="theme-color"' not in s:
        s = once(s, vp, vp + '\n<meta name="theme-color" content="#182235">', p)
    write(p, s)

# 4. Tutorial install section.
s = read("student/tutorial.html")
old_start = s.index('  <section class="step" id="install">'); old_end = s.index("</section>", old_start) + len("</section>")
new = f'''  <section class="step" id="install">
    <div class="copy">
      <p class="kicker">14 · Install</p>
      <h2>Install Glon Languages as an app</h2>
      <p>Install Glon Languages on your own phone, tablet or computer. It opens in its own window. Sign in once inside the app; your class and your progress are the same as in the browser.</p>
      <h3>Android — Chrome</h3>
      <p>Open <strong>learn.tungjung.nz/student/</strong>, tap the <strong>⋮</strong> menu and choose <strong>Install app</strong> (or <strong>Add to Home screen</strong>). Launch it from the gold 文 icon.</p>
      <h3>iPhone or iPad</h3>
      <p>Open the site in Safari, tap <strong>Share</strong>, choose <strong>Add to Home Screen</strong>, then <strong>Add</strong>. Launch it from the 文 icon. (On iOS 16.4 or later, Chrome and Edge can also add it from their Share menu.)</p>
      <h3>Desktop — Chrome or Edge</h3>
      <p>Use the install icon in the address bar, or open the browser menu and choose <strong>Install Glon Languages</strong>.</p>
      <p><strong>Other courses:</strong> the app opens your student page. If your class uses another edition, such as the course for Mandarin speakers, open it from the link shown after you sign in; it stays inside the app.</p>
      <p><strong>Teachers:</strong> open <strong>CLASSROOM</strong> in the app, or the <strong>Teacher classroom</strong> shortcut (press and hold the app icon on Android, right-click it on a desktop). The classroom asks for the teacher login as before.</p>
      <p><strong>Shared devices:</strong> sign out from the cloud panel when you finish, and do not install on a shared computer unless everyone uses their own student account.</p>
    </div>
    <div class="gallery">
      <figure class="narrow"><img src="icons/icon-192.png?v={V}" width="192" height="192" loading="lazy" alt="The gold 文 application icon on a dark navy background."><figcaption>The installed app icon.</figcaption></figure>
    </div>
  </section>'''
s = s[:old_start] + new + s[old_end:]
s = once(s, '<a href="#install">Install as an app</a>', '<a href="#install">Install as an app</a>', "tutorial toc")
write("student/tutorial.html", s)

# 5. Icons (new 文 artwork, same file names and sizes) and root-level copies, so that
#    automatically fetched /favicon.ico and /apple-touch-icon*.png get 200 rather than 404.
for n in os.listdir(ICONS):
    os.makedirs(os.path.join(OUT, "student/icons"), exist_ok=True)
    shutil.copyfile(os.path.join(ICONS, n), os.path.join(OUT, "student/icons", n))
shutil.copyfile(os.path.join(ICONS, "favicon.ico"), os.path.join(OUT, "favicon.ico"))
for n in ("apple-touch-icon.png", "apple-touch-icon-precomposed.png"):
    shutil.copyfile(os.path.join(ICONS, "apple-touch-icon.png"), os.path.join(OUT, n))

# 6. Installed app: a student whose class uses another edition is taken there on launch.
#    Only in the installed app (no address bar there); browser behaviour is unchanged.
HOOK = """      if (editionMismatch()) {
        const list = authorisedCourses();
        const e = primaryEnrolment() || list[0];
"""
JUMP = """        // GL-LANG-PWA-01: the installed app has no address bar, so open the class edition.
        if (e && e.editionPath && installedApp() && location.pathname.indexOf(e.editionPath) !== 0) {
          location.replace(e.editionPath);
          return;
        }
"""
FN = """  // GL-LANG-PWA-01: true when running as the installed Glon Languages app.
  function installedApp() {
    try {
      return window.navigator.standalone === true ||
        ["standalone", "minimal-ui", "fullscreen"].some((m) => window.matchMedia("(display-mode: " + m + ")").matches);
    } catch (_) { return false; }
  }
"""
for p, oldv in (("student/cloud.js", OLD), ("courses/mandarin/student/cloud.js", "20261218-mandarin-release-01")):
    s = read(p)
    s = once(s, HOOK, HOOK + JUMP, p)
    s = once(s, "  function editionMismatch()", FN + "  function editionMismatch()", p)
    write(p, s)
    page = p.replace("cloud.js", "index.html")
    h = open(os.path.join(OUT, page), encoding="utf-8").read()
    h = once(h, "cloud.js?v=" + oldv, "cloud.js?v=" + V, page)
    write(page, h)

# 7. Service worker: leave the teacher-login paths to the browser. A worker cannot show a
#    login box, so a 401 inside its fetch() fails the page (ERR_INVALID_AUTH_CREDENTIALS).
s = read("sw.js")
s = once(s, 'const VERSION = "' + OLD + '";', 'const VERSION = "' + V + '";', "sw.js")
API = '  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) return;\n'
s = once(s, API, API + """  // GL-LANG-PWA-01: teacher pages sit behind the teacher login (HTTP basic auth). A service
  // worker cannot show a login box, so a challenge inside its fetch() would fail the page.
  // Leave them to the browser, which asks for the login as usual.
  if (url.pathname.startsWith("/classroom/") || url.pathname.startsWith("/author/")) return;
""", "sw.js")
write("sw.js", s)
print("candidate written to", OUT)

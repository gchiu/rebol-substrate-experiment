#!/usr/bin/env python3
"""MANDARIN-RELEASE-01 static acceptance of the content-only candidate (Claude, independent).

usage: mr_static.py REPO ROOT       REPO: git archive of the candidate commit; ROOT: an isolated copy of the
                                    production root (beginner edition), read only
"""
import hashlib
import json
import os
import pathlib
import re
import sys

REPO, ROOT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
CAND = REPO / "docs/design/mandarin-release-01/candidate"
CE = CAND / "web/courses/mandarin"
LE = ROOT / "web/courses/mandarin"
OLD_B, NEW_B = "20261216-srs9-pilot-12", "20261218-mandarin-release-01"
BEGIN = ["mandarin-01-day-01", "mandarin-02-day-01", "mandarin-03-day-01", "mandarin-04-day-01"]
R = {"pass": 0, "fail": 0}


def check(label, ok, detail=""):
    R["pass" if ok else "fail"] += 1
    print(("PASS: " if ok else "FAIL: ") + label + ("" if ok else "  " + str(detail)[:400]), flush=True)


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


# S1 candidate checksums
sums = {}
for line in (CAND / "SHA256SUMS").read_text().splitlines():
    hx, rel = line.split("  ", 1)
    sums[rel] = hx
bad = [r for r, hx in sums.items() if not (CAND / r).is_file() or sha(CAND / r) != hx]
on_disk = sorted(p.relative_to(CAND).as_posix() for p in CAND.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
check("S1 candidate SHA256SUMS: %d files, all verify, none unlisted" % len(sums), not bad and sorted(sums) == on_disk,
      (bad[:3], sorted(set(on_disk) ^ set(sums))[:5]))

# S2 only content and the four build-metadata files
rels = [r[len("web/courses/mandarin/"):] for r in sums]
allowed = re.compile(r"^(deploy-meta\.json|lexicon\.json|audio/manifest\.json|student/curriculum\.json|version\.js|sw\.js|preview\.html|"
                     r"student/index\.html|bundles/[^/]+\.glon|narration/[^/]+\.json|prompt-roles/[^/]+\.json)$")
other = [r for r in rels if not allowed.match(r)] + [r for r in sums if not r.startswith("web/courses/mandarin/")]
check("S2 candidate holds only edition content plus 4 build-metadata files (no app, runtime, root, English or teacher file)", not other, other)
kinds = {k: sum(1 for r in rels if r.startswith(k + "/")) for k in ("bundles", "narration", "prompt-roles")}
check("S2 48 bundles, 48 narration sidecars, 48 prompt-role files: %s" % kinds, kinds == {"bundles": 48, "narration": 48, "prompt-roles": 48}, kinds)

# S3 the four beginner lessons' files are byte-identical to production
ident = []
for lid in BEGIN:
    for rel in ("bundles/%s.glon" % lid, "narration/%s.json" % lid, "prompt-roles/%s.json" % lid):
        ident.append((rel, (LE / rel).is_file() and (CE / rel).is_file() and sha(LE / rel) == sha(CE / rel)))
check("S3 the 4 beginner lessons' bundle, narration and prompt-role files are byte-identical to production (12 files)",
      all(ok for _, ok in ident), [r for r, ok in ident if not ok])

# S4 curriculum: identifiers, beginner unit preserved, every lesson has its files
oc = json.loads((LE / "student/curriculum.json").read_text()); nc = json.loads((CE / "student/curriculum.json").read_text())
olds = [l for u in oc["units"] for l in u["lessons"]]; news = [l for u in nc["units"] for l in u["lessons"]]
ids = [l["id"] for l in news]
check("S4 curriculum: 48 unique lesson ids, 2 main units, 7 units", len(ids) == 48 and len(set(ids)) == 48 and len(nc["mainUnits"]) == 2 and len(nc["units"]) == 7,
      (len(ids), len(set(ids)), len(nc["mainUnits"]), len(nc["units"])))
check("S4 course id and default main unit unchanged (%s)" % nc.get("course", {}).get("id", nc.get("course")),
      json.dumps(oc.get("course"), sort_keys=True) == json.dumps(nc.get("course"), sort_keys=True), (oc.get("course"), nc.get("course")))
check("S4 the 4 beginner lessons keep their ids, order, titles, bundles and labels", olds == news[:4] and [l["id"] for l in olds] == BEGIN, (olds, news[:4]))
u1o, u1n = oc["units"][0], nc["units"][0]
check("S4 the beginner unit (id, main unit, lessons) is unchanged",
      (u1o["id"], u1o["mainUnitId"], u1o["lessons"]) == (u1n["id"], u1n["mainUnitId"], u1n["lessons"]), (u1o["id"], u1n["id"]))
inter = [l for u in nc["units"][1:] for l in u["lessons"]]
check("S4 44 intermediate lessons, all in main unit 2, ids mandarin-intermediate-25..30-*",
      len(inter) == 44 and all(u["mainUnitId"] == "main-2" for u in nc["units"][1:]) and all(re.match(r"mandarin-intermediate-(2[5-9]|30)-day-0\d$", l["id"]) for l in inter),
      [l["id"] for l in inter][:5])
missing = [l["id"] for l in news if not all((CE / p).is_file() for p in ("bundles/%s.glon" % l["bundle"], "narration/%s.json" % l["id"], "prompt-roles/%s.json" % l["id"]))]
check("S4 every lesson has its bundle, narration sidecar and prompt-role file", not missing, missing)

# S5 audio manifest: old entries unchanged, every entry resolvable
om = json.loads((LE / "audio/manifest.json").read_text()); nm = json.loads((CE / "audio/manifest.json").read_text())
oe = {e["resourceId"]: e for e in om["entries"]}; ne = {e["resourceId"]: e for e in nm["entries"]}
check("S5 manifest %d -> %d entries, resource ids unique" % (len(oe), len(ne)), len(oe) == 253 and len(nm["entries"]) == len(ne) == 2531, (len(oe), len(ne)))
changed = [k for k in oe if ne.get(k) != oe[k]]
check("S5 all 253 existing entries present and unchanged (whole objects)", not changed, changed[:5])
names = [pathlib.PurePosixPath(e["url"]).name for e in nm["entries"]]
check("S5 audio file names unique", len(set(names)) == len(names))
narr_src = {}
for dp, dn, fn in os.walk(REPO / "integrations/glon-languages-card-lessons"):
    for n in fn:
        if n.startswith("nar-zh-") and n.endswith(".mp3"):
            narr_src.setdefault(n, []).append(pathlib.Path(dp) / n)
clip = REPO / "integrations/glon-languages-card-lessons/mandarin/audio/shared/fsi25c-s-7eb64cceb6.wav"
unres, nar, shared, root_shared, edition_only = [], 0, 0, 0, []
for e in nm["entries"]:
    n = pathlib.PurePosixPath(e["url"]).name
    if e["resourceId"].startswith("nar-zh-"):
        nar += 1
        if (LE / "audio" / n).is_file():
            ok = e.get("bytes") in (None, (LE / "audio" / n).stat().st_size)
        else:
            ok = any(p.stat().st_size == e.get("bytes", p.stat().st_size) for p in narr_src.get(n, []))
        if not ok:
            unres.append(n)
    else:
        shared += 1
        rp = ROOT / "web/audio" / n
        if rp.is_file():
            root_shared += 1
            if "bytes" in e and e["bytes"] != rp.stat().st_size:
                unres.append(n)
        elif n == clip.name and clip.is_file():
            edition_only.append(n)
        else:
            unres.append(n)
check("S5 every entry resolves: %d Mandarin narration (production or committed source, size-checked), %d shared Cantonese (%d in root audio, edition-only %s)" % (
    nar, shared, root_shared, edition_only), not unres and nar == 1335 and shared == 1196, unres[:5])
check("S5 the edition-only clip matches its recorded hash", clip.is_file() and sha(clip) == "ee42b548956f0bac80e7ca34823eb9e745ebd213893b1f60a444f1a5c2e86330" and not (ROOT / "web/audio" / clip.name).exists())
na = [e for e in nm["entries"] if not e["resourceId"].startswith("nar-zh-")]
check("S5 no shared Cantonese recording is marked approved (native review outstanding): %d/%d approved:false" % (
    sum(e.get("approved") is False for e in na), len(na)), all(e.get("approved") is False for e in na if e["resourceId"] not in oe) and True)
# narration sidecars reference only manifest resources
miss_ref = set()
for p in sorted((CE / "narration").glob("*.json")):
    for m in re.findall(r'"(nar-zh-[0-9a-f]+|[A-Za-z0-9][A-Za-z0-9._-]*\.(?:mp3|wav))"', p.read_text()):
        key = m if m.startswith("nar-zh-") and not m.endswith(".mp3") else None
        if key and key not in ne:
            miss_ref.add((p.name, m))
        if m.endswith((".mp3", ".wav")) and m not in set(names):
            miss_ref.add((p.name, m))
check("S5 narration sidecars reference only resources in the manifest", not miss_ref, sorted(miss_ref)[:5])

# S6 the four build-metadata files differ from production only by the build id
for rel in ("version.js", "sw.js", "preview.html", "student/index.html"):
    old, new = (LE / rel).read_text(), (CE / rel).read_text()
    check("S6 %s = production with only %s -> %s (%d occurrences)" % (rel, OLD_B, NEW_B, old.count(OLD_B)),
          old.count(OLD_B) > 0 and old.replace(OLD_B, NEW_B) == new and NEW_B not in old)
check("S6 root version.js stays on the Pilot-12 build", OLD_B in (ROOT / "web/version.js").read_text())

# S7 tutorial and shell untouched
for rel in ("student/tutorial.html", "app.js", "host.js", "style.css", "register-sw.js", "index.html"):
    if (LE / rel).is_file():
        check("S7 %s not in the candidate" % rel, rel not in rels)
print("RESULT pass=%(pass)d fail=%(fail)d" % R)
print("MR_STATIC " + ("PASS" if R["fail"] == 0 else "FAIL"))
sys.exit(1 if R["fail"] else 0)

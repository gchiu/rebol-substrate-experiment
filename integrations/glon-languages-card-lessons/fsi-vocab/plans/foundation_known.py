"""Words the learner has already met before FSI 5.

The foundation units (FSI 1-4 adapted, fsi-0N-day-MM) are taught before FSI 5.
FSI 16 Session 1 (fsi-original-16-day-01) comes after FSI 15 in the course, so its
words count as known only from chapter 16 on (known(base, upto=16)). A word counts as known when it is a card
target in one of those lessons (introduce, recall, listen, build tiles,
character), segmented against the shared lexicon by longest match, or when a
foundation lesson's token alignment uses it.

Anything else is introduced (introduce + recall) before a sentence uses it.
"""
import re

FOUNDATION = re.compile(r"^fsi-0[1-4]-day-\d\d$")
FSI16 = re.compile(r"^(fsi-0[1-4]-day-\d\d|fsi-original-16-day-01)$")
CARD = re.compile(r'^\s*(introduce|recall|listen|build|character)\s+(.*)$')
STR = re.compile(r'"((?:[^"\\]|\\.)*)"')
HAN = re.compile(r"[\u3400-\u9fff]+")


def known(base, upto: int = 5) -> dict:
    LESSON = FSI16 if upto >= 16 else FOUNDATION
    surfaces = {w["traditional"] for w in base.lex["words"] if w.get("pos") != "sentence"}
    out = {}
    for lid, e in base.lex.get("lessons", {}).items():
        if LESSON.match(lid):
            for ph in e.get("phrases", {}).values():
                for t in ph.get("tokens", []):
                    if t.get("lexId") and HAN.search(t.get("surface", "")):
                        out.setdefault(t["surface"], lid)
    for f in sorted((base.web / "bundles").glob("*.glon")):
        if not LESSON.match(f.stem):
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            m = CARD.match(line)
            if not m:
                continue
            kind, rest = m.groups()
            strs = STR.findall(rest)
            if kind == "recall":
                texts = strs[1:2]
            elif kind == "build":
                texts = strs  # tiles and target
            else:
                texts = strs[:1]
            for t in texts:
                for run in HAN.findall(t):
                    i = 0
                    while i < len(run):
                        for n in range(min(5, len(run) - i), 0, -1):
                            if run[i:i + n] in surfaces or n == 1:
                                if run[i:i + n] in surfaces:
                                    out.setdefault(run[i:i + n], f.stem)
                                i += n
                                break
    return out

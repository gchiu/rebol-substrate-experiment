#!/usr/bin/env python3
"""Generate structured prompt roles for the Glon Languages preview player.

The player must not guess roles from English text at runtime.  This build-time
step assigns every recall/build prompt an instruction, an optional sentence to
translate and an optional encouragement.  The JSON sidecars are what the player
reads, so a future instructional language only needs an equivalent sidecar.
"""
import json
import re
import sys
from pathlib import Path

if len(sys.argv) <= 1:
    raise SystemExit("usage: generate-prompt-roles.py WEB_ROOT (a writable retained web root; historical /var/tmp/glon-player-ux/web was retired in GLON-VPS-CLEANUP-02)")
ROOT = Path(sys.argv[1])
ENCOURAGEMENT = "Take your time."
REPLAY = "Replay the narration if you need it."


def unesc(s):
    return s.replace('\\"', '"').replace("\\\\", "\\")


def split_encouragement(prompt):
    p = prompt.strip()
    m = re.search(r"\s*(Take your time(?:[;,.\u2014-]\s*[^.]*)?)\.?\s*$", p, re.I)
    if not m:
        return p, ""
    raw = m.group(1).strip()
    p = p[: m.start()].strip()
    rest = raw[len("Take your time"):].lstrip(" ;,.\u2014-").strip()
    encouragement = ENCOURAGEMENT
    if rest:
        encouragement += " " + rest[0].upper() + rest[1:]
        if encouragement[-1] not in ".!?":
            encouragement += "."
    return p, encouragement


def split_sentences(text):
    # Deliberately simple: prompts are short and use plain sentence punctuation.
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p]


DIRECTIVE = re.compile(
    r"^(Say|Answer|Ask|Reply|Tell|Respond|Reassure|Apologise|Apologize|Introduce|"
    r"Greet|End|Imagine|Correct|Listen|Change|Combine|Expand|Alter|Substitute|"
    r"Transform|Complete|Choose|Use|Make|Repeat|Give|Politely)\b"
)
META = re.compile(r"^(Personal response|Role-play)\b", re.I)
COMPREHENSION = re.compile(r"^([^.!?]*\?)\s*Answer in Cantonese\.?$", re.I)
HOW_DO_YOU_SAY = re.compile(r"^How do you say\b", re.I)


def say_instruction(verb):
    return {
        "Say": "Say in Cantonese",
        "Answer": "Answer in Cantonese",
        "Ask": "Ask in Cantonese",
        "Reply": "Reply in Cantonese",
    }.get(verb, verb + " in Cantonese")


SITUATION_START = re.compile(r"^(You|Your|The class|Someone|The speaker)\b", re.I)
SITUATION_ACTION = re.compile(
    r"[.!?]\s+(Greet|Respond|Say|Tell|Ask|Politely|Correct|Apologise|Apologize|"
    r"Reassure|Introduce|End)\b",
    re.I,
)
MENTAL_STATE = re.compile(r"\b(understand|know|remember|think|realise|realize|feel)\b", re.I)


def is_situational(text):
    """A scenario plus a social action, e.g. 'You meet someone. Greet them.'"""
    if not SITUATION_START.match(text) or not SITUATION_ACTION.search(text):
        return False
    first = re.split(r"[.!?]", text, maxsplit=1)[0]
    return not MENTAL_STATE.search(first)


def roles_for(kind, prompt, english, target):
    if kind == "build":
        # The authoring format has no encouragement field.  Do not invent one.
        return {
            "instruction": "Build the sentence in Cantonese",
            "sentence": english.strip() or None,
            "encouragement": None,
        }

    p, encouragement = split_encouragement(prompt)
    out = {"instruction": None, "sentence": None, "encouragement": encouragement or None}

    # 1. Explicit cue markers: Say: / Answer: / Ask: / Reply: / Expand: ...
    m = re.match(r"^(Say|Answer|Ask|Reply|Expand|Alter)\s*:\s*(.+)$", p, re.I | re.S)
    if m:
        verb = m.group(1).capitalize()
        body = m.group(2).strip()
        out["instruction"] = say_instruction(verb) if verb in ("Say", "Answer", "Ask", "Reply") else verb
        out["sentence"] = body or None
        if out["instruction"] == "Expand":
            out["instruction"] = "Expand the sentence in Cantonese"
        if out["instruction"] == "Alter":
            out["instruction"] = "Alter the sentence in Cantonese"
        return out

    # 2. Role-play <role>: <line>
    m = re.match(r"^Role-play\s+([^:]+):\s*(.+)$", p, re.I | re.S)
    if m:
        role = m.group(1).strip()
        line = m.group(2).strip()
        if re.fullmatch(r"[A-Za-z0-9]+", role):
            out["instruction"] = "Role-play " + role + ": " + line
        else:
            out["instruction"] = "Role-play: " + role
            out["sentence"] = line or None
        return out

    # 3a. Listening prompt with an embedded question.
    m = re.match(r"^Listen[^:]*?Question:\s*(.+?)\s*Answer in Cantonese\.?$", p, re.I | re.S)
    if m:
        out["instruction"] = "Listen, then answer in Cantonese"
        out["sentence"] = m.group(1).strip()
        return out

    # 3. A comprehension question followed by "Answer in Cantonese."
    m = COMPREHENSION.match(p)
    if m:
        out["instruction"] = "Answer in Cantonese"
        out["sentence"] = m.group(1).strip()
        return out

    # 4. "Change to X: <source>" — instruction keeps the target form.
    m = re.match(r"^(Change to [^:]+):\s*(.+)$", p, re.I | re.S)
    if m:
        out["instruction"] = m.group(1).strip()
        out["sentence"] = m.group(2).strip()
        return out

    # 5. "Combine these two statements ... . <statement 1> <statement 2>"
    m = re.match(r"^(Combine these two statements[^.]*\.)\s*(.+)$", p, re.I | re.S)
    if m:
        out["instruction"] = "Combine the statements in Cantonese"
        out["sentence"] = m.group(2).strip()
        return out

    # 6. "Change the sentence ... . Source: <sentence> ..."
    m = re.match(r"^(Change the sentence[^.]*\.)\s*(?:Source:\s*)?(.+)$", p, re.I | re.S)
    if m:
        out["instruction"] = "Change the sentence in Cantonese"
        body = m.group(2).strip()
        body = re.sub(r"\s*New word:.*$", "", body, flags=re.I | re.S).strip()
        out["sentence"] = body or None
        return out

    # 7. Situational response exercise: a short scenario followed by a social
    # action, not an English sentence to translate.  Mental-state cues such as
    # "You now understand." are intentionally not treated as situations.
    if is_situational(p):
        out["kind"] = "situational"
        out["instruction"] = "Respond in Cantonese"
        out["situation"] = p
        return out

    # 8. Meta prompts stay instructions; there is no single English sentence.
    if META.match(p) or HOW_DO_YOU_SAY.match(p):
        out["instruction"] = p
        return out

    # 8. Plain imperative instruction (including "Say goodbye.").
    if DIRECTIVE.match(p):
        # "Listen. Substitute the cued drink." keeps the whole directive.
        out["instruction"] = p
        return out

    # 9. Default: a bare English sentence to say in Cantonese.
    out["instruction"] = "Say in Cantonese"
    out["sentence"] = p
    return out


def main():
    curriculum = json.loads((ROOT / "student" / "curriculum.json").read_text(encoding="utf-8"))
    lessons = [l for u in curriculum["units"] for l in u["lessons"]]
    outdir = ROOT / "prompt-roles"
    outdir.mkdir(exist_ok=True)
    total = 0
    stats = {"both": 0, "instruction": 0, "sentence": 0}
    for lesson in lessons:
        bundle = (ROOT / "bundles" / f"{lesson['bundle']}.glon").read_text(encoding="utf-8")
        cards = []
        slide = 0
        for line in bundle.splitlines():
            m = re.match(r"^  (recall|build|explain|listen|introduce|character|review)\b", line)
            if not m:
                continue
            slide += 1
            kind = m.group(1)
            if kind == "recall":
                mm = re.match(
                    r'^  recall "((?:[^"\\\\]|\\\\.)*)" "((?:[^"\\\\]|\\\\.)*)" "((?:[^"\\\\]|\\\\.)*)"',
                    line,
                )
                if mm:
                    prompt, target, english = map(unesc, mm.groups())
                    cards.append({"slide": slide, "roles": roles_for("recall", prompt, english, target)})
                    total += 1
            elif kind == "build":
                mm = re.match(
                    r'^  build \[([^\]]*)\] "((?:[^"\\\\]|\\\\.)*)" "((?:[^"\\\\]|\\\\.)*)"',
                    line,
                )
                if mm:
                    target, english = map(unesc, mm.groups()[1:])
                    cards.append({"slide": slide, "roles": roles_for("build", "", english, target)})
                    total += 1
        for card in cards:
            r = card["roles"]
            if r.get("sentence"):
                stats["both" if r.get("instruction") else "sentence"] += 1
            else:
                stats["instruction"] += 1
        (outdir / f"{lesson['id']}.json").write_text(
            json.dumps(
                {"schema": "glon-prompt-roles", "version": 1, "lessonId": lesson["id"], "cards": cards},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    print("lessons", len(lessons), "cards", total, stats)


if __name__ == "__main__":
    main()

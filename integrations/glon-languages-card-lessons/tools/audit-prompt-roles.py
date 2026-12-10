#!/usr/bin/env python3
"""Audit generated prompt-role sidecars against the lesson bundles.

Usage: audit-prompt-roles.py WEB_ROOT

Fails when a lesson is missing a sidecar, a card has no valid role shape, a
situational card is rendered as a sentence, or an encouragement is not present
in the source prompt.  This is the guard for future curriculum conversions.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
errors = []
warnings = []


def unesc(s):
    return s.replace('\\"', '"').replace("\\\\", "\\")


curriculum = json.loads((ROOT / "student" / "curriculum.json").read_text(encoding="utf-8"))
lessons = [l for u in curriculum["units"] for l in u["lessons"]]
by_lesson = {}
for lesson in lessons:
    lid = lesson["id"]
    bundle = (ROOT / "bundles" / f"{lesson['bundle']}.glon").read_text(encoding="utf-8")
    slide = 0
    prompts = {}
    for line in bundle.splitlines():
        m = re.match(r"^  (recall|build|explain|listen|introduce|character|review)\b", line)
        if not m:
            continue
        slide += 1
        if m.group(1) == "recall":
            mm = re.match(r'^  recall "((?:[^"\\\\]|\\\\.)*)"', line)
            if mm:
                prompts[slide] = unesc(mm.group(1))
        elif m.group(1) == "build":
            mm = re.match(r'^  build \[[^\]]*\] "((?:[^"\\\\]|\\\\.)*)" "((?:[^"\\\\]|\\\\.)*)"', line)
            if mm:
                prompts[slide] = unesc(mm.group(2))
    by_lesson[lid] = prompts

cards = situational = encouragement = 0
for lesson in lessons:
    lid = lesson["id"]
    path = ROOT / "prompt-roles" / f"{lid}.json"
    if not path.exists():
        errors.append(f"{lid}: missing sidecar")
        continue
    plan = json.loads(path.read_text(encoding="utf-8"))
    if plan.get("lessonId") != lid:
        errors.append(f"{lid}: lessonId mismatch")
    for card in plan.get("cards", []):
        cards += 1
        roles = card.get("roles") or {}
        source = by_lesson[lid].get(card.get("slide"))
        if not source:
            errors.append(f"{lid} slide {card.get('slide')}: no source prompt")
            continue
        instruction = roles.get("instruction")
        sentence = roles.get("sentence")
        situation = roles.get("situation")
        enc = roles.get("encouragement")
        if not instruction:
            errors.append(f"{lid} slide {card.get('slide')}: missing instruction")
        if sentence and situation:
            errors.append(f"{lid} slide {card.get('slide')}: both sentence and situation")
        if roles.get("kind") == "situational":
            situational += 1
            if instruction != "Respond in Cantonese":
                errors.append(f"{lid} slide {card.get('slide')}: situational instruction is {instruction!r}")
            if not situation or sentence:
                errors.append(f"{lid} slide {card.get('slide')}: situational role shape invalid")
            if situation != source:
                errors.append(f"{lid} slide {card.get('slide')}: situation differs from source prompt")
        if enc:
            encouragement += 1
            if "Take your time" not in source:
                errors.append(f"{lid} slide {card.get('slide')}: encouragement not in source prompt")
            if instruction == "Build the sentence in Cantonese":
                errors.append(f"{lid} slide {card.get('slide')}: build card invents encouragement")

print(json.dumps({
    "lessons": len(lessons),
    "cards": cards,
    "situational": situational,
    "encouragement": encouragement,
    "errors": errors[:50],
    "warnings": warnings[:50],
    "pass": not errors,
}, indent=2))
sys.exit(1 if errors else 0)

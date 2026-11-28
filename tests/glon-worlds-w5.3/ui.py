#!/usr/bin/env python3
"""GLON-WORLDS-W5.3: compact browser UI source acceptance."""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = ROOT / "examples" / "glon-worlds-g3b" / "web" / "index.html"


def fail(msg):
    print("FAIL:", msg)
    raise SystemExit(1)


def ok(msg):
    print("PASS:", msg)


def main():
    source = HTML.read_text()
    for marker in (
        'height: 100dvh',
        '#messages {',
        'overflow-y: auto',
        'grid-template-columns: 3.1rem',
        'row.className = "message"',
        'row.dataset.id',
        'date-sep',
        'function dayKey',
        'function dayLabel',
        'toLocaleTimeString',
        'toLocaleDateString',
        'isAtBottom',
        'scrollToBottom',
        'appendMessages(sorted().slice(before))',
        'render({ bottom: true })',
        'render({ anchor: true })',
        'POLL_MS = 2000',
        'setTimeout(poll',
        'visibilitychange',
        'fetchLatest',
        'Load older',
        'Refresh',
        'Message',
    ):
        if marker not in source:
            fail(f"missing compact-UI marker {marker!r}")
    ok("compact layout, date separators, scrolling and polling markers present")

    for marker in (
        'appendTextWithLinks',
        'document.createElement("a")',
        'link.href = url',
        'link.textContent = url',
        'link.target = "_blank"',
        'link.rel = "noopener noreferrer"',
        'https?:\\/\\/',
    ):
        if marker not in source:
            fail(f"missing safe-link marker {marker!r}")
    if re.search(r"\.(?:innerHTML|outerHTML)\s*=|insertAdjacentHTML\s*\(",
                 source):
        fail("browser source must use DOM construction, not innerHTML")
    if '"#" + String(m.id)' in source:
        fail("message IDs are still prominently rendered")
    ok("URLs use text nodes and safe anchors; IDs stay internal")

    for marker in (
        'appendMarkdown(body, String(m.text ?? ""))',
        'white-space: pre-wrap',
        'overflow-wrap: anywhere',
        'function timestampText',
        'time.dateTime = when.toISOString()',
        'time.title = when.toLocaleString()',
    ):
        if marker not in source:
            fail(f"missing message-rendering marker {marker!r}")
    ok("multiline text, local time and internal metadata markers present")

    print("W5.3_UI PASS")


if __name__ == "__main__":
    main()

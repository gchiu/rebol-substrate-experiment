#!/usr/bin/env python3
"""GL-ANDROID-SIZE: packaging takes comments out of Glon source and nothing else.

    strip_test.py          the rules, on awkward sources; no device
    strip_test.py DIR      also writes every .glon file of the repository to DIR, as N.a, and
                           as packaged, N.b, for view/tests/strip_same.c: Glon's own reader
"""
import random
import subprocess
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE / 'kit'))
sys.dont_write_bytecode = True
from glonapk import tokens, without_comments
bad = 0


def check(what, got, want):
    global bad
    ok = got == want
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + what + ('' if ok else f'\n       got  {got!r}\n       want {want!r}'))


for what, src, want in [
    ('comments, indents and empty lines go', b';; head\n[\n    a: 1   ;; one\n\n\n    b\n]\n', b'[\na: 1\nb\n]\n'),
    ('one ; is a letter, not a comment', b'[ a; b ; c ]', b'[ a; b ; c ]\n'),
    ('three are a comment', b'[ a ;;; b\n]', b'[ a\n]\n'),
    ('spaces, tabs and lines in a string stay', b'[ "a  \t b\n   c"   d ]', b'[ "a  \t b\n   c" d ]\n'),
    ('one ; in a string stays', b'[ "x; y ; z" ] ;; "', b'[ "x; y ; z" ]\n'),
    ('a quotation mark in a comment is a comment', b"[ a ;; don't \" stop\n b ]", b'[ a\nb ]\n'),
    ('a bracket in a comment, in a string', b'[ "]" ;; ]\n ]', b'[ "]"\n]\n'),
    ('Chinese and an emoji', '[ "你好  😀" ;; 注释\n 名: 1 ]'.encode(), '[ "你好  😀"\n名: 1 ]\n'.encode()),
    ('Windows line ends', b'[ a ;; b\r\n  c ]\r\n', b'[ a\nc ]\n'),
    ('no space is made or lost beside a bracket', b'f[a]"b"[ ]', b'f[a]"b"[ ]\n'),
    ('a comment right after a word', b'[ a;; b\nc ]', b'[ a\nc ]\n'),
]: check(what, without_comments(src), want)
for what, src in [
    ('left alone: ;; in a string, which Glon cuts too', b'[ "a ;; b" ]   ;; c\n'),
    ('left alone: a string that is not closed', b'[ "a ]  ;; c\n'),
    ('left alone: a quotation mark in a word', b'[ a"b  ;; c" ]\n'),
    ('left alone: nothing but comments', b';; a\n'),
    ('left alone: a zero byte', b'[ a\0 ] ;; b\n'),
]: check(what, without_comments(src), src)

r, odd = random.Random(7), 0
for _ in range(20000):
    s = bytes(r.choice(b'[]";; \n\tab1') for _ in range(r.randrange(1, 30)))
    a = tokens(s)
    small = without_comments(s)
    if a and ([t for t, _ in tokens(small)] != [t for t, _ in a] or without_comments(small) != small or len(small) > len(s) + 1): odd += 1
check('20,000 random sources: the same tokens, and nothing more to take', odd, 0)

files = [ROOT / f for f in subprocess.run(['git', 'ls-files', '-z', '*.glon'], cwd=ROOT, capture_output=True, text=True).stdout.split('\0') if f]
before = [f.read_bytes() for f in files]
after = [without_comments(b) for b in before]
print(f'{len(files)} sources of the repository: {sum(map(len, before)):,} bytes, packaged {sum(map(len, after)):,}; '
      f'left alone: {[f.name for f, a, b in zip(files, before, after) if tokens(a) is None]}')
if sys.argv[1:]:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for n, (a, b) in enumerate(zip(before, after)):
        (out / f'{n}.a').write_bytes(a)
        (out / f'{n}.b').write_bytes(b)
sys.exit(f'{bad} failed' if bad else None)

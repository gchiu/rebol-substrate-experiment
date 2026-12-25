#!/usr/bin/env python3
"""check.py intact FILE...                                 is each file as it was made?  Needs nothing but the file.
check.py current FILE.h EVALUATOR [NAME=IMAGE ...]      is it what these code images give now?
check.py current FILE.glon SOURCE.glon                  is it what this source gives now?
check.py current --recipe RECIPE OUT [--suffix .exe]    is OUT, made by aot.py or a translator in Glon, what the sources give now?

FILE is a translation (blocks.h) or a file made by glon-to-masm.  Two questions, never mixed:
  INTACT   the hash that the file carries fits its text.  It says nothing about the sources.
  CURRENT  making the file again gives the same text.  The hash is left out of that comparison.
A file can be either without the other.  A translation named by translate.py carries a hash of translate.py and the images, not of
its own text, so alone it is neither intact nor damaged: UNCONFIRMED.  Making it again settles it.

Exits 0 if every answer is yes, 1 if one is no, 3 if none is no but one is unconfirmed, 2 if it could not ask."""
import hashlib, importlib.util, os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); A = H + '/../s1-aot'
NAME = re.compile(rb'(?m)^(#define S1_AOT_ID ")([0-9a-f]{16})(")$'); CONTENT = re.compile(rb'(?m)^;; content ([0-9a-f]{64})\n')
SOURCE = re.compile(rb'(?m)^;; source ([0-9a-f]{64})$')
YES, NO, UNCONFIRMED = 0, 1, 3


class Cannot(Exception): pass


class File:
    """A made file: its text, the hash it carries, the text that hash is about, and what that text's hash is"""
    def __init__(self, text, name):
        self.name = name; self.overlay = bool(CONTENT.search(text)); marks = (CONTENT if self.overlay else NAME).findall(text)
        if len(marks) != 1: raise Cannot(name + ' is neither a translation nor made by glon-to-masm')
        self.body = CONTENT.sub(b'', text) if self.overlay else NAME.sub(rb'\1\3', text)
        self.has = (marks[0] if self.overlay else marks[0][1]).decode(); self.should = hashlib.sha256(self.body).hexdigest()[:len(self.has)]

    def intact(self):
        if self.has == self.should: return YES, 'INTACT       %s: %s is the hash of its text' % (self.name, self.has[:16])
        if self.overlay: return NO, 'NOT INTACT   %s: it carries %s, its text gives %s' % (self.name, self.has[:16], self.should[:16])
        return UNCONFIRMED, 'UNCONFIRMED  %s: %s is not the hash of its text: it was changed, or named by translate.py' % (self.name, self.has)


def load(name):
    try: return File(open(name, 'rb').read(), name)
    except OSError as e: raise Cannot(str(e))


def python(*cmd):
    p = subprocess.run([sys.executable, *cmd], capture_output=True, text=True)
    if p.returncode: raise Cannot('%s\n%s' % (' '.join(cmd), (p.stdout + p.stderr)[-1500:]))


def compare(old, new):
    """The answers about `old`; `new` is what the sources give now, made by a translator in Python"""
    if old.overlay != new.overlay: raise Cannot(old.name + ' is of the other kind')
    how, said = old.intact(); same = old.body == new.body
    if how == UNCONFIRMED and same:
        if old.has == new.has: how, said = YES, 'INTACT       %s: the same as made now; %s is the name translate.py gives' % (old.name, old.has)
        else: said = 'UNCONFIRMED  %s: its text is as made now, but %s is neither its hash nor the name translate.py gives now' % (old.name, old.has)
    print(said)
    if same: print('CURRENT      %s: made again, its text is the same' % old.name); return [how, YES]
    why = 'made again, its text is different'
    if old.overlay and how == YES: why += ': the source has changed' if SOURCE.findall(old.body) != SOURCE.findall(new.body) else ': the source is the same, the compiler is not'
    print('STALE        %s: %s' % (old.name, why) if how == YES else 'NOT CURRENT  %s: %s' % (old.name, why)); return [how, NO]


def make(aot, *what):
    """aot.py ends the process when it cannot go on; that is not an answer"""
    try: return aot.translation(*what) if len(what) > 1 else aot.recipe(*what)
    except SystemExit as e: raise Cannot(e.code)


def recipe(name, out, suffix):
    """As `aot.py check`, but for the question about the name"""
    spec = importlib.util.spec_from_file_location('aot', A + '/aot.py'); aot = importlib.util.module_from_spec(spec); spec.loader.exec_module(aot)
    r = make(aot, name); old = load(out + '/blocks.h'); program = '%s/%s%s' % (out, r['program'][0], suffix)
    with tempfile.TemporaryDirectory() as work: make(aot, r, work); answers = compare(old, File(open(work + '/blocks.h', 'rb').read(), 'now'))
    if not os.path.exists(program): raise Cannot('there is no ' + program)
    has = aot.id_in(program); same = has == old.has
    print('%s %s: it says it was built from %s; %s has %s' % ('BUILT FROM IT' if same else 'NOT FROM IT ', program, has or 'no translation', old.name, old.has)); return answers + [NO if not same else YES]


def main():
    a = sys.argv[1:]; answers = []
    if len(a) > 1 and a[0] == 'intact':
        for f in a[1:]: how, said = load(f).intact(); print(said); answers.append(how)
    elif a[:2] == ['current', '--recipe'] and (len(a) == 4 or len(a) == 6 and a[4] == '--suffix'): answers = recipe(a[2], os.path.abspath(a[3]), a[5] if a[5:] else '')
    elif len(a) > 2 and a[0] == 'current':
        old = load(a[1])
        with tempfile.TemporaryDirectory() as work:
            if old.overlay:
                if len(a) != 3: sys.exit(__doc__)
                python(H + '/../glon-to-masm/reference.py', a[2], work + '/now', '--partial')
            else: python(A + '/translate.py', work + '/now', '--evaluator', *a[2:])
            answers = compare(old, File(open(work + '/now', 'rb').read(), 'now'))
    else: print(__doc__, file=sys.stderr); return 2
    return NO if NO in answers else max(answers)


if __name__ == '__main__':
    try: sys.exit(main())
    except Cannot as e: print('cannot tell: %s' % e, file=sys.stderr); sys.exit(2)

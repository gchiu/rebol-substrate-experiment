#!/usr/bin/env python3
"""reference.py OUT.h (as for ../s1-aot/translate.py)   translate.py's file, once it is seen to be whole
reference.py --check FILE.h ...                       is each file whole, with the name its content gives?

Both translators name a translation by its content: the first 16 digits of the SHA-256 of the file without those
16 digits.  A file is whole if that fits, if it ends as it should, and if it has as many blocks as it says."""
import hashlib, os, re, subprocess, sys
A = os.path.dirname(os.path.abspath(__file__)) + '/../s1-aot'
NAME = re.compile(rb'(?m)^(#define S1_AOT_ID ")([0-9a-f]{16})(")$')


def named(text):
    """The file with the name its content gives, and the name"""
    if len(NAME.findall(text)) != 1: sys.exit('not a translation')
    name = hashlib.sha256(NAME.sub(rb'\1\3', text)).hexdigest()[:16]
    return NAME.sub(rb'\g<1>' + name.encode() + rb'\3', text), name


def fault(text, may_be_empty=False):
    """What is wrong with a translation, by itself; '' if nothing is.  Only random cells may give no block at all"""
    if not text: return 'an empty file'
    if not text.startswith(b'/* made by translate.py; do not edit */\n#ifdef S1_AOT_TABLES\n#define S1_AOT_ID "') or not text.endswith(b'\n#endif\n'): return 'not a whole translation'
    if len(NAME.findall(text)) != 1 or named(text)[0] != text: return 'NOT the name of its content'
    blocks = int(re.search(rb'BLOCKS = (\d+)', text)[1])
    return '' if (blocks or may_be_empty) and [int(n) for n in re.findall(rb'(?m)^case (\d+): BEGIN', text)] == list(range(1, blocks + 1)) else 'blocks are missing'


def main():
    if sys.argv[1:2] == ['--check'] and sys.argv[2:]:
        bad = 0
        for f in sys.argv[2:]:
            text = open(f, 'rb').read(); why = fault(text); bad += bool(why)
            print('%s: %s' % (f, why or named(text)[1]))
        sys.exit(bad != 0)
    p = subprocess.run([sys.executable, A + '/translate.py', *sys.argv[1:]], stdout=subprocess.PIPE, text=True)
    if p.returncode: sys.exit(p.returncode)
    why = fault(open(sys.argv[1], 'rb').read(), True)
    if why: sys.exit('%s: %s' % (sys.argv[1], why))
    print(p.stdout, end='')


if __name__ == '__main__': main()

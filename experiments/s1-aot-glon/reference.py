#!/usr/bin/env python3
"""reference.py OUT.h (as for ../s1-aot/translate.py)   what translate.py makes, unchanged but for the translation's name
reference.py --check FILE.h ...                       does each file have the name its content gives?

translate.py names a translation by a hash of the images and of its own text.  The translator in Glon cannot do
that without reading translate.py, so it names one by its content: the first 16 digits of the SHA-256 of the file
without those 16 digits.  Everything else in the file is translate.py's own."""
import hashlib, os, re, subprocess, sys
A = os.path.dirname(os.path.abspath(__file__)) + '/../s1-aot'
NAME = re.compile(rb'(?m)^(#define S1_AOT_ID ")([0-9a-f]{16})(")$')


def named(text):
    """The file with the name its content gives, and the name"""
    if len(NAME.findall(text)) != 1: sys.exit('not a translation')
    name = hashlib.sha256(NAME.sub(rb'\1\3', text)).hexdigest()[:16]
    return NAME.sub(rb'\g<1>' + name.encode() + rb'\3', text), name


def main():
    if sys.argv[1:2] == ['--check'] and sys.argv[2:]:
        bad = 0
        for f in sys.argv[2:]:
            text = open(f, 'rb').read(); right, name = named(text); bad += right != text
            print('%s: %s' % (f, name if right == text else 'NOT the name of its content, ' + name))
        sys.exit(bad != 0)
    p = subprocess.run([sys.executable, A + '/translate.py', *sys.argv[1:]], stdout=subprocess.PIPE, text=True)
    if p.returncode: sys.exit(p.returncode)
    text, name = named(open(sys.argv[1], 'rb').read())
    with open(sys.argv[1], 'wb') as f: f.write(text)
    print(name + p.stdout[16:], end='')


if __name__ == '__main__': main()

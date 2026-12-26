#!/usr/bin/env python3
"""check-templates.py < TEXT -- compares the code that is proved right, as ShowTemplates.lean prints it, with the code that reference.py
writes for the same source, and with the words of support.glon.  Labels are numbered in the order in which they are met."""
import os, re, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
import reference as r


def numbered(code, keep=()):
    """The same text for the same code, whatever the labels are called"""
    names = {}; out = []; w = code.split(); told = {'deep', 'raise', 'leave', 'over', 'integers', 'integer', 'add', 'subtract', 'multiply', 'divide', 'equal', 'block-at', 'block-len', 'hold', 'run'} | set(keep)
    for i, t in enumerate(w):
        l = t[:-1] if t[-1] == ':' else t if i and w[i - 1] in ('ZBRANCH', 'BRANCH', 'JSR') else ''
        if l and l not in told: names.setdefault(l, '<%d>' % len(names)); t = names[l] + t[len(l):]
        out.append(t)
    return ' '.join(out)


def compiled(source):
    """The function f, or the first of a file: that as it is written, others before what does nothing is left out"""
    short = source[0] != '['; u = r.Unit(open(H + '/' + source).read() if short else source, False); assert not u.why, u.why
    f = u.fns['f'] if 'f' in u.fns else next(iter(u.fns.values())); code = f.out
    if short: code = ' '.join(a + ':' if b is None else (a + ' ' + b).strip() for a, b in r.shorter(r.operations(code))).split()
    code = ' '.join(w for w in code if w[:5] != 'SITE:').replace('{v:%s:' % f.name, '{v:f:').replace('{masm:put!}', '88888'); return numbered(re.sub(r'(ZBRANCH|BRANCH|JSR) \{([\w-]+)\}', r'\1 \2', code))


def support():
    """The words of support.glon, in pieces: from the start, and from each label"""
    text = re.sub(r';;[^\n]*', '', open(H + '/support.glon').read()); out = {}
    for name in ['add', 'subtract', 'multiply', 'divide', 'integers', 'integer', 'equal', 'over', 'block-at', 'block-len', 'hold', 'run']:
        code = re.search(r'g2m/' + name + r': masm 0 \[(.*?)\]', text, re.S)[1].replace('LIT REG_IP !', 'GO').replace('BRANCH 0', 'BRANCH ' + {'subtract': 'ad-both', 'hold': 'leave'}.get(name, 'raise'))
        pieces = {name: []}; at = name
        for t in code.split():
            if t[-1] == ':': at = t[:-1]; pieces[at] = []
            else: pieces[at].append(t)
        names = list(pieces)
        for l, after in reversed(list(zip(names, names[1:]))):  # what does not end goes on in the next
            if pieces[l][-1:] != ['GO'] and pieces[l][-2:-1] != ['BRANCH']: pieces[l] = pieces[l] + pieces[after]
        for l, p in pieces.items(): out[l] = ' '.join(p)
    return out


def main():
    words = support(); bad = n = 0; used = set()
    for line in sys.stdin:
        name, proved = line.rstrip('\n').split(' | ', 1); n += 1
        if name in words: found = words[name]; used.add(name)
        else: found = compiled(name); proved = numbered(proved)
        if found != proved: bad += 1; print('%s differs\n  proved  %s\n  written %s' % (name, proved, found))
    for w in set(words) - used: bad += 1; print('%s in support.glon is not proved' % w)
    print('%d pieces of code compared, %d differ' % (n, bad)); sys.exit(bad > 0 or n < 100)


main()

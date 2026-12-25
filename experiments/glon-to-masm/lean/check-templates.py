#!/usr/bin/env python3
"""check-templates.py < TEXT -- compares the code that Templates.lean proves right, as ShowTemplates.lean prints it, with the code that
reference.py writes for the same operation, and with the words in support.glon.  A label is known by where it leads."""
import os, re, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
import reference
LEADS = {0: 'type', 1: 'type', 2: 'over', 3: 'zero'}          # an error's code is 32 * this + the operation


def labels(code, names):
    return ' '.join(names.get(t, t) for t in code.split())


def compiled(source, name='f', start=r'LIT SCRATCH_A ! '):
    """What is between the operands' way into the scratch cells and the end of the function"""
    u = reference.Unit(source, False); assert not u.why, u.why
    code = ' '.join(u.fns[name].out); names = {l: LEADS[c // 32] for c, l in u.errors.items()}
    code = re.search(start + r'(.*) L\d+: LIT REG_RP @', code)[1]
    m = re.fullmatch(r'(.*) BRANCH (L\d+) (L\d+): CALL \{\w+\} \2:', code)          # the slow path is support.glon's word
    if m: code = m[1]; names[m[3]] = 'slow'
    return labels(code, names)


def support():
    """The words of support.glon, in pieces: from the start, and from each label"""
    text = re.sub(r';;[^\n]*', '', open(H + '/support.glon').read()); out = {}
    for name in ['g2m/multiply', 'g2m/divide', 'g2m/equal']:
        code = re.search(re.escape(name) + r': masm 0 \[(.*?)\]', text, re.S)[1].split(); pieces = {name: []}; at = name; ends = {}
        for t in code:
            if t[-1] == ':': at = t[:-1]; pieces[at] = []
            else: pieces[at].append(t)
        for l, p in pieces.items():                            # what raises an error is known by its code
            m = re.fullmatch(r'LIT (\d+) LIT SCRATCH_D ! BRANCH 0', ' '.join(p))
            if m: ends[l] = 'mu-over' if l == 'mu-over' and m[1] == '64' else LEADS[int(m[1]) // 32]
        names = list(pieces)
        for l, after in reversed(list(zip(names, names[1:]))):  # what does not end goes on in the next
            if pieces[l][-1:] != ['EXIT'] and pieces[l][-2:-1] != ['BRANCH']: pieces[l] = pieces[l] + pieces[after]
        for l, p in pieces.items():
            if l not in ends: out[l] = labels(' '.join(p), ends)
    return out


def main():
    words = support(); bad = n = 0; used = set()
    for line in sys.stdin:
        name, proved = line.rstrip('\n').split(': ', 1); p = name.split(); n += 1
        if name in words: found = words[name]; used.add(name)
        elif name == '= n b': found = compiled('[f: func [a b] [= a b]]')
        elif name in ('integer A', 'integer B'):
            a = '0 none' if name[-1] == 'B' else 'none 0'
            found = compiled('[f: func [a b] [+ a b] g: func [] [f %s]]' % a); proved += ' ' + compiled('[f: func [a b] [+ a b]]')
        elif name == 'truth':
            found = compiled('[f: func [a] [either a [1] [2]] g: func [] [f none]]', start='LIT REG_RP @ LIT 0 ADD @ ').split(' ZBRANCH')[0]
        elif p[2] == 'b': found = compiled('[f: func [a b] [%s a b]]' % p[0])
        else: found = compiled('[f: func [a] [%s a %s]]' % (p[0], p[2]))
        if found != proved: bad += 1; print('%s differs\n  proved  %s\n  written %s' % (name, proved, found))
    for w in set(words) - used: bad += 1; print('%s in support.glon is not proved' % w)
    print('%d pieces of code compared, %d differ' % (n, bad)); sys.exit(bad > 0 or n < 100)


main()

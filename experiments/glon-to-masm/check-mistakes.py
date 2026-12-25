#!/usr/bin/env python3
"""check-mistakes.py GLON WORK [N] -- does fuzz.py notice?  Puts one mistake at a time in a copy of reference.py or
support.glon and runs N random programs (300).
Given more numbers, only those mistakes, from 0."""
import os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
R = 'reference.py'
MISTAKES = [                                                    # what, in which file, and the change
    ('an overflow of + is let through', 'support.glon', "DUP LIT 576460752303423487 LE ZBRANCH ad-over", "DUP LIT 1152921504606846975 LE ZBRANCH ad-over"),
    ('+ k overflows one too late', R, "(HIGH - k if k >= 0", "(HIGH - k + (k > 0) if k >= 0"),
    ('-2^59 * -1 does not overflow', 'support.glon', "LIT SCRATCH_A @ LIT 16 DIV EQ ZBRANCH mu-over", "LIT 16 MUL LIT SCRATCH_A @ EQ ZBRANCH mu-over"),
    ('/ 0 stops the machine', 'support.glon', "DUP ZBRANCH di-zero", "LIT 1 ZBRANCH di-zero"),
    ('overflow says the wrong argument', 'support.glon', "g2m/over: masm 0 [ LIT SCRATCH_A !", "g2m/over: masm 0 [ LIT SCRATCH_B !"),
    ('< and <= are taken for each other', R, "'<': 'LT'", "'<': 'LE'"),
    ('the type of the second argument is not checked', R, "if one[0] or two and two[0]:", "if one[0]:"),
    ('0 is true', R, "self.say('LIT 2 DIV') ", "self.say('NONE NE') "),
    ('none is true', R, "self.say('LIT 2 DIV') ", "self.say('LIT 0 NE') "),
    ('words are compared by their cells', R, "if k is None and 0 not in self.kinds: self.routine('equal', k)", "if False: pass"),
    ('a value from a branch is trusted after it', R, "self.sure &= sure; self.whole &= whole", "self.sure &= sure; self.whole |= whole"),
    ('a variable set in one branch counts as set', R, "self.sure &= sure; self.whole &= whole", "self.sure |= sure; self.whole &= whole"),
    ('what is known outlives an assignment', R, "        if self.binds != binds: one = one[0], None ", "        if False: one = one[0], None "),
    ('return leaves values on the stack', R, "self.say('DROPS:%d:%s' % (self.d - 1, ','.join(self.under)))", "self.say('DROPS:0:%s' % ','.join(self.under))"),
    ('return forgets what calls keep under it', R, "self.say('DROPS:%d:%s' % (self.d - 1, ','.join(self.under)))", "self.say('DROPS:%d:' % (self.d - 1))"),
    ('return does not go astray where the evaluator\'s does', R, "if self.touched: self.say(", "if False: self.say("),
    ('the index of four names is forgotten', R, "self.say('LIT %d LIT %d !' % (HASHED, SITE))\n                if unsure", "self.say('')\n                if unsure"),
    ('a loop trusts what its body changes', R, "self.may(body); self.whole -= set(self.assigned(body)); sure, whole", "self.may(body); sure, whole"),
    ('loop/range runs once too often', R, "'@ LT ZBRANCH %s' % out", "'@ LE ZBRANCH %s' % out"),
    ('no result is not none', R, "l = self.label(); self.say('DUP LIT -1 EQ ZBRANCH %s DROP NONE %s:' % (l, l)); self.k = 1", "self.k = 1"),
    ('a call back does not keep a variable', R, "wanted[k] = x; x = frozenset()", "wanted[k] = x - {'0'}; x = frozenset()"),
    ('a loop\'s jump back is not followed', R, "if x != live[i]: live[i] = x; again = True", "live[i] = x"),
    ('only calls of itself are calls back', R, "{g for g in self.calls.get(n, ()) if n in self.reach([g])}", "{g for g in self.calls.get(n, ()) if n == g}"),
    ('an argument that changes a variable is not noticed', R, "        if self.binds != binds:                                          # an", "        if False:                                          # an"),
    ('values are given back in the wrong order', R, "for v in reversed(x): self.at", "for v in x: self.at"),
    ('no check that there is room', R, "if recursive: self.say('LIT REG_SP @ LIT SCRATCH_F", "if False: self.say('LIT REG_SP @ LIT SCRATCH_F"),
    ('a value under another is left out', R, "out[-3:] = [('DUP', ''), v, put]; continue", "out[-3:] = [v, put]; continue"),
    ('redefined words are not noticed', R, "' '.join(sorted(u.guards) + ['create-sin', 'raise'] + names)", "'create-sin raise'"),
    ('globals that hold a function are not noticed', R, "' '.join(sorted(u.plains))", "''"),
    ('an argument is taken for an integer', 'support.glon', "LIT 16 MOD ZBRANCH en-go\n", "LIT 16 MOD LIT 0 MUL ZBRANCH en-go\n"),
]


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    glon, work, n = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else '300'; which = [int(x) for x in sys.argv[4:]] or range(len(MISTAKES)); missed = 0

    def one(k):
        what, name, old, new = MISTAKES[k]; d = '%s/%d' % (work, k); shutil.rmtree(d, True); shutil.copytree(H, d, ignore=shutil.ignore_patterns('lean', 'results', '__pycache__')); text = open('%s/%s' % (d, name)).read()
        if text.count(old) != 1: sys.exit('%d times in %s: %s' % (text.count(old), name, old))
        open('%s/%s' % (d, name), 'w').write(text.replace(old, new))
        p = subprocess.run([sys.executable, d + '/fuzz.py', glon, d + '/work', n, '1'], capture_output=True, text=True)
        m = re.search(r'DIFFERENT (\d+)', p.stdout.split('\n')[-2]) if p.stdout else None; shutil.rmtree(d); return what, m, p.stderr[-200:]
    with ThreadPoolExecutor(2) as pool:
        for what, m, error in pool.map(one, which): missed += not m; print('%-55s %s' % (what, '%s programs differ' % m[1] if m else 'NOT NOTICED ' + error), flush=True)
    sys.exit(missed > 0)


if __name__ == '__main__': main()

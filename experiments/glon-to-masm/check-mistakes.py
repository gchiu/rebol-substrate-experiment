#!/usr/bin/env python3
"""check-mistakes.py GLON WORK [N] -- does fuzz.py notice?  Puts one mistake at a time in reference.py and runs N random programs (300).
Given more numbers, only those mistakes, from 0."""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
MISTAKES = [
    ('an overflow of + is let through', "self.say('DUP LIT %d LE ZBRANCH %s DUP LIT %d GE ZBRANCH %s LIT 16 MUL' % (HIGH, over, -HIGH - 1, over))", "self.say('LIT 16 MUL')"),
    ('+ k overflows one too late', "(HIGH - k, 'LE', over)", "(HIGH - k + 1, 'LE', over) if k else (HIGH, 'LE', over)"),
    ('* k is not checked when k is large', "if k is None or abs(k) >= 2 ** 29:", "if k is None:"),
    ('/ 0 goes to the fast path', "'LIT SCRATCH_B @ LIT 16 DIV LIT 1 ADD LIT 2 DIV ZBRANCH %s' % slow", "'LIT 1 ZBRANCH %s' % slow"),
    ('< and <= are taken for each other', "'<': 'LT'", "'<': 'LE'"),
    ('the type of the second argument is not checked', "; self.check('SCRATCH_B', 1, op, two)", ""),
    ('the second argument is checked first', "self.check('SCRATCH_A', 0, op, one); self.check('SCRATCH_B', 1, op, two)", "self.check('SCRATCH_B', 1, op, two); self.check('SCRATCH_A', 0, op, one)"),
    ('0 is true', "LIT SCRATCH_A @ LIT 0 NE LIT SCRATCH_A @ NONE NE MUL", "LIT SCRATCH_A @ NONE NE"),
    ('none is true', "LIT SCRATCH_A @ LIT 0 NE LIT SCRATCH_A @ NONE NE MUL", "LIT SCRATCH_A @ LIT 0 NE"),
    ('words are compared by their cells', "else: self.say('CALL {equal}')", "else: self.say('LIT SCRATCH_A @ LIT SCRATCH_B @ EQ')"),
    ('a value from a branch is trusted after it', "self.sure &= sure; self.whole &= whole", "self.sure &= sure; self.whole |= whole"),
    ('a variable set in one branch counts as set', "self.sure &= sure; self.whole &= whole", "self.sure |= sure; self.whole &= whole"),
    ('what is known outlives an assignment', "        if self.binds != binds: one = one[0], None ", "        if False: one = one[0], None "),
    ('return leaves values on the stack', "if self.d > 1: self.say('LIT SCRATCH_A ! LIT", "if False: self.say('LIT SCRATCH_A ! LIT"),
    ('return does not go astray where the evaluator's does', "if self.touched: self.say(", "if False: self.say("),
    ('the index of four names is forgotten', "self.say('LIT %d LIT %d !' % (HASHED, SITE))\n                if unsure", "self.say('')\n                if unsure"),
    ('a loop trusts what its body changes', "self.may(body); self.whole -= set(self.assigned(body)); sure, whole", "self.may(body); sure, whole"),
    ('loop/range runs once too often', "'@ LT ZBRANCH %s' % out", "'@ LE ZBRANCH %s' % out"),
    ('no result is not none', "l = self.label(); self.say('DUP LIT -1 EQ ZBRANCH %s DROP NONE %s:' % (l, l)); self.k = 1", "self.k = 1"),
    ('redefined words are not noticed', "' '.join(sorted(u.guards) + ['create-sin', 'raise'] + names)", "'create-sin raise'"),
    ('globals that hold a function are not noticed', "' '.join(sorted(u.plains))", "''"),
    ('an argument is taken for an integer', "words += 'LIT 16 MOD LIT 0 EQ ZBRANCH no'.split() if self.u.kind.get((n, p), 0) == 0 else", "words += 'DROP'.split() if self.u.kind.get((n, p), 0) == 0 else"),
]


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    glon, work, n = sys.argv[1], os.path.abspath(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else '300'; which = [int(x) for x in sys.argv[4:]] or range(len(MISTAKES))
    text = open(H + '/reference.py').read(); missed = 0; os.makedirs(work, exist_ok=True)

    def one(k):
        what, old, new = MISTAKES[k]
        if text.count(old) < 1: sys.exit('not in reference.py: ' + old)
        f = '%s/mistake%d.py' % (work, k); open(f, 'w').write(text.replace(old, new))
        p = subprocess.run([sys.executable, H + '/fuzz.py', glon, '%s/%d' % (work, k), n, '1', '--compiler', '%s %s' % (sys.executable, f)], capture_output=True, text=True)
        m = re.search(r'DIFFERENT (\d+)', p.stdout.split('\n')[-2]) if p.stdout else None; subprocess.run(['rm', '-rf', '%s/%d' % (work, k)]); return what, m, p.stderr[-200:]
    with ThreadPoolExecutor(2) as pool:
        for what, m, error in pool.map(one, which): missed += not m; print('%-55s %s' % (what, '%s programs differ' % m[1] if m else 'NOT NOTICED ' + error), flush=True)
    sys.exit(missed > 0)


if __name__ == '__main__': main()

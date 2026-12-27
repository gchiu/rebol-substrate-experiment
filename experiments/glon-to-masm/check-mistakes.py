#!/usr/bin/env python3
"""check-mistakes.py GLON WORK [N] -- does fuzz.py, or the test it names, notice?  Puts one mistake at a time in a copy of reference.py or
support.glon and runs N random programs (300).
Given more numbers, only those mistakes, from 0."""
import os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); os.environ.setdefault('CELLS', os.path.abspath(H + '/../s1-aot-glon/cells.glon'))      # compare.py looks at it from a copy of this directory
R = 'reference.py'
U = 'modules/unpack.glon'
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
    ('a loop trusts what its body changes', R, "self.may(body); self.whole -= set(self.assigned(body)); sure, whole", "self.may(body); sure, whole"),
    ('loop/range runs once too often', R, "'@ LT ZBRANCH %s' % out", "'@ LE ZBRANCH %s' % out"),
    ('no result is not none', R, "l = self.label(); self.say('DUP LIT -1 EQ ZBRANCH %s DROP NONE %s:' % (l, l)); self.k -= 2", "self.k -= 2"),
    ('a call back does not keep a variable', R, "wanted[k] = x; x = frozenset()", "wanted[k] = x - {'0'}; x = frozenset()"),
    ('a loop\'s jump back is not followed', R, "if x != live[i]: live[i] = x; again = True", "live[i] = x"),
    ('only calls of itself are calls back', R, "{g for g in self.calls.get(n, ()) if n in self.reach([g])}", "{g for g in self.calls.get(n, ()) if n == g}"),
    ('an argument that changes a variable is not noticed', R, "        if self.binds != binds:                                          # an", "        if False:                                          # an"),
    ('values are given back in the wrong order', R, "for v in reversed(x): self.at", "for v in x: self.at"),
    ('no check that there is room', R, "if recursive: self.say('LIT REG_SP @ LIT {floor}", "if False: self.say('LIT REG_SP @ LIT {floor}"),
    ('a value under another is left out', R, "out[-3:] = [('DUP', ''), v, put]; continue", "out[-3:] = [v, put]; continue"),
    ('redefined words are not noticed', R, "' '.join(sorted(u.guards) + ['create-sin', 'raise'] + names)", "'create-sin raise'"),
    ('globals that hold a function are not noticed', R, "' '.join(sorted(u.plains))", "''"),
    ('an argument is taken for an integer', 'support.glon', "LIT 16 MOD ZBRANCH en-go\n", "LIT 16 MOD LIT 0 MUL ZBRANCH en-go\n"),
    ('block-at reads one past the end', 'support.glon', "SUB @ LT ZBRANCH ba-range", "SUB @ LE ZBRANCH ba-range"),
    ('block-at takes -1', 'support.glon', "LIT 0 GE ZBRANCH ba-range", "LIT -16 GE ZBRANCH ba-range"),
    ('block-at takes any index', 'support.glon', "LIT 16 MOD LIT 0 EQ ZBRANCH ba-index", "LIT 0 EQ LIT 2 LT ZBRANCH ba-index"),
    ('block-at takes any value for a block', 'support.glon', "LIT 16 MOD LIT 6 EQ ZBRANCH ba-block", "LIT 6 EQ LIT 2 LT ZBRANCH ba-block"),
    ('block-len is one too many', 'support.glon', "LIT 6 SUB @ LIT 16 MUL LIT SCRATCH_C", "LIT 6 SUB @ LIT 1 ADD LIT 16 MUL LIT SCRATCH_C"),
    ('a function from a block goes into a variable', R, "if self.k & 4: self.say('JSR {hold}'); self.site(b, i, self.d - 1, None); self.k = 1", "if self.k & 4: self.k = 1"),
    ('left code: what a call kept is given back in the wrong order', R, "for v in saved), call[1]", "for v in reversed(saved)), call[1]"),
    ('left code: what a call kept is not given back', 'link.glon', "            g2m/put-back g2m-n g2m-q g2m-c\n", ""),
    ('left code: values under a call are not counted', R, "cells, depth + f.counted(under),", "cells, depth,"),
    ('left code: a function with nothing left to do is not passed over', 'link.glon', "g2m-r: g2m/goes-back g2m-n g2m-q g2m-c\n            g2m-q:", "g2m-r: g2m/goes-back g2m-n g2m-p g2m-c\n            g2m-q:"),
    ('a block of a call goes into a variable', 'support.glon', "LIT 5 SUB @ LIT 0 LT ZBRANCH ho-yes", "LIT 5 SUB @ LIT -99999 LT ZBRANCH ho-yes"),
    ('a block of a call is a plain argument', 'support.glon', "LIT 5 SUB @ LIT 0 LT ZBRANCH en-go", "LIT 5 SUB @ LIT -99999 LT ZBRANCH en-go"),
    ('a value from a block is trusted to be an integer', R, "self.say('JSR {block-at}'); self.got(5)", "self.say('JSR {block-at}'); self.got(0)"),
    ('what a masm word answers is trusted to be an integer', R, "self.got(5 if how[1] else 3)", "self.got(0 if how[1] else 3)"),
    ('a masm word without a result answers none', R, "if not how[1]: self.say('LIT -1')", "if not how[1]: self.say('NONE')"),
    ('a masm word with a new meaning is not noticed', R, "self.u.guard(w); self.push(); self.push(); self.say('LIT {masm:", "self.push(); self.push(); self.say('LIT {masm:"),
    ('the arguments of a masm word change places', R, "how[0]):\n            self.to = w, j; i = self.value(b, i); self.old()\n", "how[0]):\n            self.to = w, j; i = self.value(b, i); self.old()\n            if j == 2: self.say('LIT SCRATCH_A ! LIT SCRATCH_B ! LIT SCRATCH_A @ LIT SCRATCH_B @')\n"),
    ('the support code overwrites a global of the program', 'link.glon', """    g2m-p: + g2m-a 8
    g2m-i: 0""", """    p: 0
    g2m-p: + g2m-a 8
    g2m-i: 0"""),
    ('in a task, the room of the main stack is taken', 'support.glon', "BRANCH re-floor\n  re-task:\n    LIT 24631 @ LIT 64 ADD LIT SCRATCH_C !", "BRANCH re-floor\n  re-task:", 'tasks.py'),
    ('where the stack ends is not looked up again in each task', 'support.glon', "LIT SCRATCH_C @ LIT 1 SUB LIT 0 !", "LIT 0 @ ZBRANCH re-first BRANCH re-kept re-first: LIT SCRATCH_C @ LIT 1 SUB LIT 0 ! re-kept:", 'tasks.py'),
    ('functions that may be given back their bodies are left to the collector', 'link.glon', "    g2m/set-item g2m/units 2 reduce [ g2m/w.block-at g2m/units 2 :f :copy ]\n", "", 'modules/test.py'),
    ('an older unit with the same names goes on', 'link.glon', "    g2m/close-older functions\n", "", 'modules/test.py'),
    ('room is used again while a task has still to come back to it', 'modules/modules.glon', "g2m/w.either g2m/leaving [ none ] [ g2m/modules ]", "g2m/modules", 'modules/test.py'),
    ('a module that is taken out keeps its functions', 'modules/modules.glon', "g2m/w.block-at g2m-m 4 [ none ] [ g2m/close g2m/w.block-at g2m-m 4 ]\n        g2m/set-item", "g2m/w.block-at g2m-m 4 [ none ] [ none ]\n        g2m/set-item", 'modules/replace.py'),
    ('a module is put over the one before it', 'modules/modules.glon', "[ g2m-at: g2m-to ]", "[ none ]", 'modules/test.py'),
    ('a unit is closed a second time', 'link.glon', "    g2m-b: none\n    g2m-u: g2m/units\n", "    g2m/pick table none\n    g2m-b: none\n    g2m-u: g2m/units\n", 'modules/replace.py'),
    ('calls that an error went past are waited for', 'modules/unpack.glon', "    set 'g2m/leaving g2m/w.either g2m/leaving [ g2m/waiting ] [ 0 ]\n", '', 'modules/replace.py'),
    ('no call of another task is waited for', 'modules/unpack.glon', '[ n ] [ g2m/w.+ n g2m/calls-in g2m/number-at g2m/w.+ record 7 body ]', '[ n ] [ n ]', 'modules/replace.py'),
    ('the main program is not waited for in a task', 'modules/unpack.glon', '[ g2m/calls-in g2m/number-at 25019 body ]', '[ 0 ]', 'modules/replace.py'),
    ('the last call to leave does not tidy up', 'modules/modules.glon', "[ none ] [ g2m/sweep ]\n]", "[ none ] [ none ]\n]", 'modules/replace.py'),
    ('slots: it is not looked at what running functions hold', U, "g2m/number-at g2m/w.+ saved 2 g2m/place 0 low size", "g2m/place 0 g2m/place 0 low size", 'modules/replace.py'),
    ('slots: objects are not looked at', U, "LIT SCRATCH_D @ LIT REG_HP @ LT ZBRANCH po-done", "BRANCH po-done", 'modules/replace.py'),
    ('slots: the other slots are not looked at', U, "[ g2m/pointers at g2m/w.+ at g2m/used other low size ]", "[ 0 ]", 'modules/replace.py'),
    ('slots: tasks are not looked at', U, '    g2m/w.loop/while [ g2m/w.< task 3 ] [\n        record: g2m/w.+ g2m/place 4 g2m/w.* 16 task\n        stacks: g2m/w.+ g2m/place 3 g2m/w.* g2m/place 7 task', '    g2m/w.loop/while [ 0 ] [\n        record: g2m/w.+ g2m/place 4 g2m/w.* 16 task\n        stacks: g2m/w.+ g2m/place 3 g2m/w.* g2m/place 7 task', 'modules/replace.py'),
    ('slots: a task does not look at the main stacks', U, "g2m/w.either here [ 25012 ] [ 0 ]", "0", 'modules/replace.py'),
    ('slots: addresses stay where functions are compared', U, "    g2m/wipe-to g2m/pairs g2m/w.+ g2m/rules 15\n", "", 'modules/replace.py'),
    ('a damaged text is taken', U, "g2m/w.= g2m-s g2m/number-at g2m-h [ none ]", "1 [ none ]", 'modules/replace.py'),
    ('a number from a damaged text is looked up', U, "    g2m/read-header 0\n", "    g2m/read-header 1\n", 'modules/replace.py'),
    ('a program sees the new values between two steps', U, "    g2m/cross\n    set 'g2m/next-statement", "    set 'g2m/next-statement", 'modules/replace.py'),
    ('a statement fails and the new values stay', U, "    g2m/w.either g2m/across [ g2m/cross ] [ none ]\n", "", 'modules/replace.py'),
    ('every string is shared', R, "            if not self.may_share(to): raise No('a string that %s may keep or change' % to[0])\n", ""),
    ('a parameter that is kept is not noticed', R, "if v in self.params and (self.name, v) not in self.u.keeps:", "if False:"),
    ('a masm word that writes in a string is not noticed', R, "if a == ARG or x == ARG and a not in SCRATCH: return False", "pass"),
    ('a masm word that answers its string is not noticed', R, "if ARG in stack: return False", "pass"),
    ('a block of a call is taken for a fixed one', R, "            if not self.fixed(x): raise No('a block as a value that belongs to a call')\n", ""),
    ('left code: a fixed block is copied', R, "(self.u.fixed_block(x, '.copy') if id(x) in self.u.fixed else [filled(x)]", "([filled(x)]"),
    ('the way to a fixed block takes a string for one place', R, "sum(1 + (kind(y) == 'string') - ", "sum(1 - "),
    ('a module that was given up leaves its places', U, "        g2m/forget g2m/w.block-at g2m-m 2", "        none none g2m/w.block-at g2m-m 2", 'modules/replace.py'),
    ('the old version is not closed', U, "[ g2m/close-older g2m/w.block-at g2m-n 3 ", "[", 'modules/replace.py'),
    ('the old version keeps its room when both do not fit', U, "[ g2m/unload g2m-n ]", "[ none ]", 'modules/replace.py'),
    ('two slots share places in the table of functions', U, "g2m/w.* g2m/slot-now g2m/packed-funcs", "0", 'modules/packed.py'),
    ('the function around a function is not written down', U, "g2m/w.either g2m-k [ g2m/w.- g2m/w.+ g2m-s g2m-k 1 ] [ 0 ]", "0", 'modules/packed.py'),
    ('a function is not told its place', U, "    g2m/put-number g2m/w.+ 3 g2m/at :g2m-f place\n", "", 'modules/packed.py'),
    ('slots: what ends where a slot begins holds it', U, "g2m/w.+ 16 g2m/permanent g2m/w.+ 16", "g2m/permanent g2m/w.+ 16", 'modules/replace.py'),
    ('slots: the cell after a string holds a slot', U, "    LIT SCRATCH_E @ LIT 6 SUB ZBRANCH po-free\n", "", 'modules/replace.py'),
    ('it is not looked at how full the stacks are', U, "g2m/stacks-ok: func [] [\n", "g2m/stacks-ok: func [] [\n    return 0\n", 'modules/replace.py'),
    ('it is not looked at how full the memory is', U, "[ g2m/fail 'memory-too-full cells ]", "[ none ]", 'modules/replace.py'),
    ('it is not looked at how many names there are', U, "[ g2m/fail 'too-many-names n ]", "[ none ]", 'modules/replace.py'),
    ('a word of a library counts, also if the source has its own', R, "            if n not in self.functions and n not in self.data: self.data.append(n);", "            if 1: self.functions.pop(n, None); self.data.append(n);"),
    ('a string may go into a cell of the visual buffer', R, "if a == ARG or x == ARG and a not in SCRATCH: return False", "if a == ARG or x == ARG and a not in SCRATCH and a not in VISUAL: return False"),
    ('a masm word may set the return stack', R, "back == 'pointer' and w == '!'", "0"),
    ('raise loses one argument', 'support.glon', "LIT SCRATCH_A @ LIT SCRATCH_B @ LIT SCRATCH_C @\n    LIT SCRATCH_D @ ZBRANCH th", "LIT SCRATCH_A @ LIT SCRATCH_A @ LIT SCRATCH_C @\n    LIT SCRATCH_D @ ZBRANCH th"),
    ('raise leaves what was on the stack', 'support.glon', "LIT SCRATCH_A ! LIT 0 @ LIT SCRATCH_F ! LIT 0 LIT SCRATCH_E ! BRANCH 0\n", "LIT SCRATCH_A ! LIT 0 @ LIT SCRATCH_F ! LIT 0 LIT SCRATCH_E ! LIT 0 LIT 0 DROP DROP\n"),
    ('raise of any value makes a SIN!', R, "LIT %d BRANCH {throw}' % made", "LIT %d BRANCH {throw}' % 1"),
    ('raise as a needless jump', R, "if back(n) == ('BRANCH', w): del out[-n]", "if back(n) == ('BRANCH', w) or back(n) == ('BRANCH', '{throw}') and w == 'L16': del out[-n]"),
    # sealed units, and what the compiler does to have room for itself
    ('raw numbers lie on the stack while an error is made', 'support.glon', "    LIT 0 BRANCH ba-next\n", "    LIT SCRATCH_F @ LIT REG_SP ! BRANCH ba-next\n", 'fuzz.py'),
    ('a value of the caller is taken for one of compiled code', 'support.glon', "LIT 1 ADD @ ADD LIT REG_SP !\n  ba-next", "LIT 1 ADD @ ADD LIT 1 ADD LIT REG_SP !\n  ba-next", 'fuzz.py'),
    ('sealed: leaving compiled code reads a table that is not there', 'link.glon', "    g2m/put-number + g2m-a 2 + 1 g2m/at g2m/no-keeps\n", "", 'sealed.py'),
    ('sealed: a function that cannot go on gives none', 'link.glon', "g2m/w.= g2m-s none [ g2m/fail 'sealed 0 ] [ none ]", "g2m/w.= g2m-s none [ return none ] [ none ]", 'sealed.py'),
    ('sealed: what was refused gives none', 'link.glon', "g2m/sealed-block: [ g2m/sealed ]", "g2m/sealed-block: [ none ]", 'sealed.py'),
    ('sealed: the functions have the numbers of others', 'link.glon', "g2m/number-at + + 1 j g2m/at g2m/records-table ]", "g2m/number-at + + 1 / j 2 g2m/at g2m/records-table ]", 'sealed.py'),
    ('packed output: one character is lost', 'write.glon', "    LIT 7 LIT SCRATCH_C !\n  pk-byte:", "    LIT 6 LIT SCRATCH_C !\n  pk-byte:", 'compare.py'),
    ('packed output: what does not fill a cell is lost', 'write.glon', "    b/length! c/line rest\n", "    b/length! c/line 0\n", 'compare.py'),
    ('the stack need of a call does not count what that calls', R, "return max(need.values())", "return max(own.values())", 'sealed.py'),
    ('a word of base.glon is not the one of cells.glon', 'base.glon', "    LIT SCRATCH_A @ LIT 16 MUL ARITY 1 EXIT\n", "    LIT SCRATCH_A @ LIT 16 MUL LIT 0 ADD ARITY 1 EXIT\n", 'compare.py'),
]


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    glon, work, n = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else '300'; which = [int(x) for x in sys.argv[4:]] or range(len(MISTAKES)); missed = 0

    for what, name, old, _, *_ in MISTAKES:                      # a mistake that cannot be made any more shows nothing: said before the long work
        if open(H + '/' + name).read().count(old) != 1: sys.exit('%s: not once in %s: %s' % (what, name, old))

    def one(k):
        what, name, old, new = MISTAKES[k][:4]; test = (MISTAKES[k][4:] or ('fuzz.py',))[0]; d = '%s/%d' % (work, k); shutil.rmtree(d, True); shutil.copytree(H, d, ignore=shutil.ignore_patterns('lean', 'results', '__pycache__')); text = open('%s/%s' % (d, name)).read()
        if text.count(old) != 1: sys.exit('%d times in %s: %s' % (text.count(old), name, old))
        open('%s/%s' % (d, name), 'w').write(text.replace(old, new))
        p = subprocess.run([sys.executable, d + '/' + test] + ([os.path.dirname(os.path.dirname(glon)), d + '/work', '30', '0'] if test == 'modules/replace.py' else [os.path.dirname(os.path.dirname(glon)) + '/glon', d + '/work', '20', '1'] if test == 'compare.py' else [glon, d + '/work', {'modules/test.py': '3', 'modules/packed.py': '6'}.get(test, n), '1']), capture_output=True, text=True, env=dict(os.environ, GLON_TASK=os.path.abspath(H + '/../../modules/task.glon')))
        m = re.search(r'DIFFERENT (\d+)', p.stdout) or (re.search(r'(\d+) differ', p.stdout) if test in ('modules/test.py', 'modules/packed.py') and p.returncode else None) or (re.search(r'([1-9]\d*)', str(p.stdout.count(' WRONG '))) if test == 'modules/replace.py' else re.search(r'(WRONG|BROKEN)', p.stdout) if test in ('compare.py', 'sealed.py') and p.returncode else None); shutil.rmtree(d); return what, m, p.stderr[-200:]
    with ThreadPoolExecutor(2) as pool:
        for what, m, error in pool.map(one, which): missed += not m; print('%-55s %s' % (what, '%s programs differ' % m[1] if m else 'NOT NOTICED ' + error), flush=True)
    sys.exit(missed > 0)


if __name__ == '__main__': main()

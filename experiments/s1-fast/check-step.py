#!/usr/bin/env python3
"""check-step.py S1_C S1_FAST_C -- the frozen loop's body and step_frozen are the same text."""
import re, sys
def body(path, name):
    s = open(path).read()
    s = s[s.index(name):]
    s = s[s.index('cell op = M[IP++];'):s.index('\n}\n')]
    s = s[:s.rindex('default:')] + re.search(r'default:.*?;', s[s.rindex('default:'):], re.S).group(0)
    return re.sub(r'\s+', ' ', s)
a = body(sys.argv[1], 'void s1_run(cell start) {')
b = body(sys.argv[2], 'static int step_frozen(void) {')
b = b.replace('case OP_HALT: return 0;', 'case OP_HALT: return;')
if a != b:
    sys.exit('check-step: step_frozen differs from the frozen s1_run')
print('check-step: step_frozen is the frozen text (%d characters)' % len(a))

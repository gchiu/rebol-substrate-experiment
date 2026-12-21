HOW TO READ THE CONTRACTS (contract condition)

Each contract is a theorem proved in Lean about the machine's formal model. It states what a
word does, without its code.
  s.rd a          the value of memory cell a in state s; s.rd 0 is IP, s.rd 1 is SP (the top of
                  the data stack is s.rd sp), s.rd 2 is RP (the top of the return stack)
  c.fits v        v fits in a signed 64-bit cell: -9223372036854775808 <= v <= 9223372036854775807
                  (arithmetic that does not fit faults)
  After n s P     running n steps from state s completes without fault, and the resulting
                  state s' satisfies P
  Frame s s' fp   every cell outside the set fp is unchanged
  ...Lib s        the code of this word and of every word it calls is in memory
Hypotheses (h...) before the colon are preconditions; the part after the colon is the result.
A word is entered by CALL (IP = its address, return address on top of the return stack) and
ends by returning to that address (s'.rd 0 = ret). Inline words (not called) start at their
first address p and continue at the address after their code (for example s'.rd 0 = p + 114).
  FaultsExactlyAt n s ip f   running n steps from s completes silently with IP = ip, and the
                  next step faults with f (f = .overflow is an arithmetic overflow)
Layout hypotheses (hE, hsr, hrN, hp, ...) only
say that the stacks are placed away from the code; they always hold in the questions below.

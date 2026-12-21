INSTRUCTION SEMANTICS (source condition)

Memory is an array of 64-bit signed cells M[0..65535]. Registers live in memory:
M[0] = IP (instruction pointer), M[1] = SP (data stack pointer), M[2] = RP (return stack
pointer), M[3] = HP. M[8] and M[9] are scratch cells. Both stacks grow downward:
push v means SP := SP - 1; M[SP] := v.  pop means v := M[SP]; SP := SP + 1.  The top of the
data stack is M[SP].

Each step reads op = M[IP] and advances IP past it, then:
  LIT n        push the next cell n (IP advances past n)
  DUP          push a copy of the top
  DROP         SP := SP + 1
  @            pop address a; push M[a]
  !            pop address a; pop value v; M[a] := v
  0BRANCH t    pop f; if f = 0 then IP := t (t is the next cell)
  HOST op      pop b, pop a, push (a op b) for ADD SUB MUL DIV MOD and the comparisons
               EQ NE LT GT LE GE (which push 1 or 0); NEG pops v and pushes -v
  HALT         stop

Arithmetic whose result does not fit in a signed 64-bit cell
(-9223372036854775808 .. 9223372036854775807) is a FAULT: execution stops with an error.

Named sequences used in listings (each is a fixed instruction sequence):
  >R           pop x; RP := RP - 1; M[RP] := x
  R>           x := M[RP]; RP := RP + 1; push x
  SWAP         exchange the top two data-stack cells (uses scratch M[8], M[9])
  BRANCH t     IP := t
  CALL w       push the address after this CALL onto the return stack (>R); IP := address of w
  EXIT         pop the return stack into IP (return to the caller)
These sequences never change the data stack except as stated.

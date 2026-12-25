/- ShowTemplates.lean - the code that Templates.lean proves right, as text: a name, then the code.  check-templates.py compares it. -/
import Templates
open Glon
def ks : List Int := [0, 1, 5, -1, -5, 536870911, 536870912, -536870911, -536870912, 1099511627775, -1099511627775]
def far : List Int := [1099511627776, -1099511627776, 576460752303423487, -576460752303423488]
def main : IO Unit := do
  let say (name : String) (l : List I) : IO Unit := IO.println s!"{name}: {text l}"
  say "+ a b" add; say "- a b" sub; say "* a b" mul; say "/ a b" div
  for k in ks do say s!"+ a {k}" (addK k); say s!"- a {k}" (addK (-k)); say s!"* a {k}" (if -536870912 < k ∧ k < 536870912 then mulK k else mulBig k)
  for k in far do say s!"+ a {k}" (addBig 0 k); say s!"- a {k}" (addBig 1 k); say s!"* a {k}" (mulBig k)
  for k in ks ++ far do if k ≠ 0 ∧ k ≠ -1 then say s!"/ a {k}" (divK k)
  for (n, id) in [("<", 8), (">", 9), ("<=", 10), (">=", 11)] do
    say s!"{n} a b" (compare id)
    for k in ks ++ far do say s!"{n} a {k}" (compareK id k)
  say "= n b" equalInt
  say "integer A" (isInt .A); say "integer B" (isInt .B); say "truth" isTrue
  say "g2m/multiply" multiply; say "mu-zero" [.lit 0, .exit]
  say "g2m/divide" divide
  say "g2m/equal" equal; say "eq-words" eqWords; say "eq-no" eqNo; say "eq-not" eqNot

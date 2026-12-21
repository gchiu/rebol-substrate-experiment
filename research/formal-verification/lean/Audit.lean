/- Prints the axioms of EVERY theorem declared in the S1 library, in module and line
order. The list is taken from the Lean environment, not written by hand, so the audited
set is exactly the declared set (GL-FV2-R, review finding F12). A theorem counts as
declared when it has a source position in an `S1.*` module; compiler-generated
auxiliary lemmas (`_proof_n`, equation lemmas) and private lemmas are internal names and
are checked through the theorems that use them; the proof fields of structures (`Cfg.hN`,
`Mem.size_eq`) are not theorems that anyone proved and are left out. This is the same set
as review/extract_statements.py extracts (STATEMENTS.md). Expected: only propext, Classical.choice, Quot.sound; never
sorryAx. The last line gives the count. -/
import Lean
import S1
open Lean Elab Command

/-- The S1 module that declares `n`, if any. -/
def s1Module? (env : Environment) (n : Name) : Option Name := do
  let idx ← env.getModuleIdxFor? n
  let m := env.header.moduleNames[idx]!
  if (`S1).isPrefixOf m then some m else none

/-- Every user-written theorem of the S1 modules, in module then line order. -/
def s1Theorems : CommandElabM (Array (Name × Name × Nat)) := do
  let env ← getEnv
  let mut out : Array (Name × Name × Nat) := #[]
  for (n, ci) in env.constants.toList do
    if let .thmInfo _ := ci then
      if n.isInternal then continue
      if env.isProjectionFn n then continue   -- structure proof fields (Cfg.hN, Mem.size_eq)
      if let some m := s1Module? env n then
        if let some r ← findDeclarationRanges? n then
          out := out.push (m, n, r.range.pos.line)
  let order := env.header.moduleNames
  let idx (m : Name) : Nat := (order.findIdx? (· == m)).getD 0
  return out.qsort fun a b => idx a.1 < idx b.1 || (idx a.1 == idx b.1 && a.2.2 < b.2.2)

elab "#audit_all" : command => do
  let ths ← s1Theorems
  for (_, n, _) in ths do
    elabCommand (← `(#print axioms $(mkIdent n)))
  logInfo m!"audited {ths.size} theorems"

#audit_all

/- GL-FV2-R (review findings F4 and F12): witness coverage, computed from proof terms.

For every user-written theorem of the S1 library it prints one line:
  <module> <theorem> <mark>
  W  a witness theorem itself (modules Witness, Witness2, Witness3);
  D  applied DIRECTLY to a concrete c64 state by a witness: its hypotheses are proved to hold
     together in that state (non-vacuity, kernel-checked);
  T  not applied directly, but used in the proof of a theorem that a witness applies. This is
     indicative only: instantiating that proof at the witness state yields states satisfying
     this theorem's hypotheses, unless the use is in a branch that the witness never takes;
  -  neither.
Then the counts. Usage (in lean/): LEAN_PATH=.lake/build/lib/lean lean Coverage.lean -/
import Lean
import S1
open Lean Elab Command

-- the same theorem list as Audit.lean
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


/-- The proof (or definition body) of a constant. -/
def bodyOf (env : Environment) (n : Name) : Option Expr :=
  match env.find? n with
  | some (.thmInfo t) => some t.value
  | some (.defnInfo d) => some d.value
  | _ => none

def witnessMods : List Name := [`S1.Witness, `S1.Witness2, `S1.Witness3]

elab "#coverage" : command => do
  let env ← getEnv
  let ths ← s1Theorems
  let userSet : NameSet := ths.foldl (fun s t => s.insert t.2.1) {}
  let isWit (m : Name) := witnessMods.contains m
  let wits := ths.filter (fun t => isWit t.1)
  -- direct: constants named in the witness proofs themselves
  let mut direct : NameSet := {}
  for (_, w, _) in wits do
    if let some v := bodyOf env w then
      for k in v.getUsedConstants do
        if userSet.contains k then direct := direct.insert k
  -- transitive: everything reachable from the directly applied theorems' proofs, through
  -- any S1 constant (auxiliary lemmas included)
  let mut seen : NameSet := {}
  let mut stack : Array Name := direct.toArray
  while h : stack.size > 0 do
    let n := stack.back
    stack := stack.pop
    if seen.contains n then continue
    seen := seen.insert n
    if let some v := bodyOf env n then
      for k in v.getUsedConstants do
        if (s1Module? env k).isSome && !seen.contains k then stack := stack.push k
  let mut cW := 0; let mut cD := 0; let mut cT := 0; let mut cN := 0
  let mut lines : Array String := #[]
  for (m, n, _) in ths do
    let mark :=
      if isWit m then "W" else if direct.contains n then "D"
      else if seen.contains n then "T" else "-"
    match mark with
    | "W" => cW := cW + 1 | "D" => cD := cD + 1 | "T" => cT := cT + 1 | _ => cN := cN + 1
    lines := lines.push s!"{m} {n} {mark}"
  logInfo (String.intercalate "\n" lines.toList ++
    s!"\ntheorems {ths.size}: witness {cW}, direct {cD}, transitive {cT}, none {cN}")

#coverage

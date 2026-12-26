import Modules
/- RunModules.lean - runs the model of Modules.lean: a line of numbers in for each sequence, the state after each step out.  check-modules.py -/
open Glon.Modules
def ops : List Nat → List Op2
  | 0 :: n :: c :: r => .old (.load n c) :: ops r | 1 :: n :: c :: r => .old (.part n c) :: ops r | 2 :: n :: _ :: r => .old (.unload n) :: ops r
  | 3 :: _ :: _ :: r => .old .sweep :: ops r | 4 :: n :: _ :: r => .old (.fail n) :: ops r | 5 :: _ :: _ :: r => .old (.leave []) :: ops r
  | 6 :: _ :: _ :: r => .old (.came 0) :: ops r | 7 :: n :: c :: r => .make n c :: ops r | 8 :: _ :: _ :: r => .change :: ops r | 9 :: _ :: _ :: r => .undo :: ops r
  | 10 :: _ :: _ :: r => .old (.lost 0) :: ops r | 11 :: _ :: _ :: r => .old .recount :: ops r
  | _ => []
def told (t : Two) : String := " ".intercalate (((t.new.toList ++ t.w.mods).flatMap (fun m => [m.lo, m.size])) ++ [t.w.units.length, t.w.closed.length] |>.map toString)
partial def main (args : List String) : IO Unit := do
  let l ← (← IO.getStdin).getLine
  if l.trimAscii.isEmpty then return
  let mut t : Two := ⟨start, none⟩
  for o in ops ((l.trimAscii.toString.splitOn " ").map String.toNat!) do t := step2 0 args.head!.toNat! t o; IO.println (told t)
  IO.println "."
  main args

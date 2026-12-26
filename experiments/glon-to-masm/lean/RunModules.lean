import Modules
/- RunModules.lean - runs the model of Modules.lean: a line of numbers in for each sequence, the state after each step out.  check-modules.py -/
open Glon.Modules
def ops : List Nat → List Op
  | 0 :: n :: c :: r => .load n c :: ops r | 1 :: n :: c :: r => .part n c :: ops r | 2 :: n :: _ :: r => .unload n :: ops r | 3 :: _ :: _ :: r => .sweep :: ops r
  | 4 :: n :: _ :: r => .fail n :: ops r | 5 :: _ :: _ :: r => .leave [] :: ops r | 6 :: _ :: _ :: r => .came :: ops r | _ => []
def told (w : World) : String := " ".intercalate ((w.mods.flatMap (fun m => [m.lo, m.size])) ++ [w.units.length, w.closed.length] |>.map toString)
partial def main : IO Unit := do
  let l ← (← IO.getStdin).getLine
  if l.trimAscii.isEmpty then return
  let mut w := start
  for o in ops ((l.trimAscii.toString.splitOn " ").map String.toNat!) do w := step 0 2380 w o; IO.println (told w)
  IO.println "."
  main

import Search
/- RunSearch.lean - runs `looked` of Search.lean: a line with the world, then a line for each cell: its address, the object it is in, and four cells of that.  Out: 1 if the
model looks at the cell.  check-search.py -/
open Glon.Search
def numbers (l : String) : List Nat := ((l.trimAscii.toString.splitOn " ").filter (· ≠ "")).map String.toNat!
partial def cells (w : World) (k : Nat) : IO Unit := do
  let l ← (← IO.getStdin).getLine
  if l.trimAscii.isEmpty then return
  match numbers l with
  | [a, o, size, flags, c, d] =>
    let M : Glon.Modules.Mem := fun b => if b = o then size else if b = o + 1 then flags else if b = o + 16 then c else if b = o + 17 then d else 0
    IO.println (if looked { w with M := M } k o a then "1" else "0")
  | _ => IO.println "?"
  cells w k
def main : IO Unit := do
  match numbers (← (← IO.getStdin).getLine) with
  | k :: sp :: rp :: hp :: lhp :: slots :: count :: size :: u0 :: u1 :: u2 :: l0 :: l1 :: l2 :: s0 :: r0 :: s1 :: r1 :: s2 :: r2 :: _ =>
    cells { M := fun _ => 0, sp, rp, hp, lhp, slots, count, size, used := fun j => [u0, u1, u2].getD j 0, live := fun t => [l0, l1, l2].getD t 1 == 0,
            tsp := fun t => [s0, s1, s2].getD t 0, trp := fun t => [r0, r1, r2].getD t 0 } k
  | _ => IO.println "no world"

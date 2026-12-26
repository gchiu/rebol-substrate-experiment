/- ShowCompose.lean - the code that the compiler of Compose.lean makes, as text, for check-compose.py.  Each line has a program: how many functions; for
each what it reaches by its calls (how many, and which); then for each its number of parameters and its body, in the order of `E`, the word first. -/
import Fib
import Compose
open Glon

abbrev Read := StateM (List String)
def word : Read String := modifyGet fun | [] => ("", []) | w :: c => (w, c)
def int : Read Int := return (← word).toInt!
def nat : Read Nat := return (← word).toNat!
def ops' : List (String × Op) := [("+", .add), ("-", .sub), ("*", .mul), ("/", .div), ("<", .lt), (">", .gt), ("<=", .le), (">=", .ge), ("=", .eq)]
instance : Inhabited E := ⟨.nil⟩
partial def expr : Read E := do
  match ← word with
  | "num" => return .num (← int)
  | "var" => return .var (← nat)
  | "set" => return .set (← nat) (← expr)
  | "either" => return .ite (← expr) (← expr) (← expr)
  | "seq" => return .seq (← expr) (← expr)
  | "loop" => return .loop (← expr) (← expr)
  | "return" => return .ret (← expr)
  | "call" => return .call (← nat) (← expr)
  | "nil" => return .nil
  | "arg" => return .arg (← expr) (← expr)
  | w => return .op ((ops'.lookup w).getD .add) (← expr) (← expr)
def many {α} (n : Nat) (one : Read α) : Read (List α) := (List.range n).mapM fun _ => one

def callsBack (u : Nat → Nat → Bool) (f : Nat) : E → Bool
  | .set _ e | .ret e => callsBack u f e
  | .op _ a b | .seq a b | .arg a b | .loop a b => callsBack u f a || callsBack u f b
  | .ite c a b => callsBack u f c || callsBack u f a || callsBack u f b
  | .call g as => u g f || callsBack u f as
  | _ => false
def program : Read Source := do
  let n ← nat; let r ← many n (do many (← nat) nat); let fs ← many n (do return (← nat, ← expr))
  let u : Source := ⟨r, []⟩; let mut first := 0; let mut out := []
  for (h, a, b) in (List.range fs.length).zip fs do out := out ++ [(first, callsBack u.reaches h b, a, b)]; first := first + labels b
  return ⟨r, out⟩
def show' (c : List J) : String := " ".intercalate (c.map fun | .i x => x.show | .mark l => l ++ ":")
/-- What the evaluator's rules say of a call with these arguments; ? if nothing, or not within 400 steps down. -/
def said (u : Source) (h : Nat) (cs : List Int) : String := match u.fns[h]? with
  | some (_, _, _, body) => match eval u.program 400 body (fun i => cs[i]?) with
    | some (.vals [c], _) | some (.ret c, _) => toString (c / 16)
    | some (.err n a, _) => s!"error {n} {a / 16}"
    | _ => "?"
  | none => "?"
/-- After a program there may be calls: how many; for each the function, how many arguments, and which.  Then what they come to is shown, not the code. -/
partial def main : IO Unit := do
  let l ← (← IO.getStdin).getLine
  if l ≠ "" then
    let (u, rest) := program.run (l.trimAscii.toString.splitOn " ")
    if rest = [] then IO.println s!"{if u.check then "good" else "NOT GOOD"} | {" | ".intercalate ((List.range u.fns.length).map fun h => show' (u.fn h))}"
    else
      let (cs, _) := (do many (← nat) (do return (← nat, ← many (← nat) int)) : Read _).run rest
      IO.println (" | ".intercalate (cs.map fun (h, a) => said u h (a.map (16 * ·))))
    main

/-
TraceRuntime.lean CELLS WIDTH HEADER < IMAGES - Runtime.lean's `turn` on memory images (P id start / address value / E), one
after another with the same tables, as s1_run is called.  It says where s1_run is at every turn, for
runtime_diff.py, which has s1_aot.c say the same:

  E ip sp tables     at `enter`                 G n ip sp   GO(n, ip)
  J ip sp            at `jump`                  N ip sp     NEXT in the interpreter
  X ip sp tables M   s1_run has returned; hashes of native[] with covered[], and of all of M
-/
import Header
open S1 Aot

def mix (h : UInt64) (v : Int) : UInt64 := h * 1099511628211 + UInt64.ofNat (v.emod (2 ^ 64)).toNat

/-- The same tables, in arrays. -/
def settle (ce : Nat) (t : Tab) : Tab × UInt64 := Id.run do
  let a := Array.ofFn (n := ce) fun i => t.native i
  let b := Array.ofFn (n := ce) fun i => t.covered i
  let s := Array.ofFn (n := ce) fun i => t.seen i
  let mut h : UInt64 := 0
  for i in [0:ce] do h := mix (mix h (a.getD i 0)) (b.getD i 0)
  let inside (x : Int) := 0 ≤ x ∧ x < ce
  return (⟨fun x => if inside x then a.getD x.toNat 0 else 0, fun x => if inside x then b.getD x.toNat 0 else 0,
    fun x => if inside x then s.getD x.toNat 0 else 0⟩, h)

partial def go {c : Cfg} (h : Header) (out : IO.FS.Stream) (r0 : RS c) : IO Tab := do
  let mut r := r0
  match r.mode with
  | .enter =>
    let (t, k) := settle h.ce r.t
    r := { r with t }
    out.putStrLn s!"E {r.ip} {r.sp} {k}"
  | .jump => out.putStrLn s!"J {r.ip} {r.sp}"
  | .go n => out.putStrLn s!"G {n} {r.ip} {r.sp}"
  | .next => out.putStrLn s!"N {r.ip} {r.sp}"
  match turn h.blocks h.ce h.link r with
  | .go next _ => go h out next
  | .stop o t =>
    let (t, k) := settle h.ce t
    match after o with
    | some s =>
      let mut m : UInt64 := 0
      for i in [0:c.N] do m := mix m (s.rd i)
      out.putStrLn s!"X {s.rd 0} {s.rd 1} {k} {m}"
    | none => out.putStrLn "X without a meaning"
    return t

def runAll (c : Cfg) (h : Header) : IO Unit := do
  let stdin ← IO.getStdin
  let out ← IO.getStdout
  let empty : Mem c := ⟨Array.replicate c.N 0, by simp⟩
  let mut start : Int := 0
  let mut m := empty
  let mut t : Option Tab := none
  let int (s : String) : Int := s.toInt?.getD 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    match (line.trimAscii.toString.splitOn " ").filter (· ≠ "") with
    | ["P", id, s] => out.putStrLn s!"P {id}"; start := int s; m := empty
    | ["E"] => t := some (← go h out (begin h.blocks h.ce start m (t.getD (look h.blocks (m.wr 0 start).rd))))
    | [a, v] => m := m.wr (int a) (int v)
    | _ => pure ()
  out.flush

def main (args : List String) : IO UInt32 := do
  let [N, w, file] := args | return 2
  let (N, w) := (N.toNat!, w.toNat!)
  match check (← IO.FS.readFile file) with
  | .error e => IO.eprintln e; return 1
  | .ok h =>
    if k : 1 ≤ w ∧ (N : Int) < 2 ^ (w - 1) ∧ 10 ≤ N then runAll ⟨N, w, k.1, k.2.1, k.2.2⟩ h; return 0
    else return 1

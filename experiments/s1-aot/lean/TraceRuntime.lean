/-
TraceRuntime.lean CELLS WIDTH LONG HEADER < INPUT - Runtime.lean's `turn` run beside s1_aot.c, for runtime_diff.py and
runtime_apps.py.  LONG: the bits of C's long, to which HOST PRINT converts.  It says where s1_run is at every turn:

  E ip sp tables     at `enter`                 G n ip sp   GO(n, ip)
  J ip sp            at `jump`                  N ip sp     NEXT in the interpreter
  X ip sp tables M   s1_run has returned; hashes of native[] with covered[], and of M from cell 2
  Z ip sp tables M   the same where it was told to stop
  O and D            what was printed since the start, in hexadecimal: standard output, and HOST DUMP's

INPUT is memory images, P id start / address value / E, one after another with the same tables, as s1_run is
called.  Or states inside a run: W id kind n ip sp turns / t n address value (native[], covered[], seen[]) /
address value / E.  `kind` is one of the letters above, or B: s1_run is called with `ip`.
-/
import Header
open S1 Aot

def mix (h : UInt64) (v : Int) : UInt64 := h * 1099511628211 + UInt64.ofNat (v.emod (2 ^ 64)).toNat

/-- Tables in arrays. -/
def arrays (ce : Nat) (a b : Array Nat) (s : Array Int) : Tab :=
  let inside (x : Int) := 0 ≤ x ∧ x < ce
  ⟨fun x => if inside x then a.getD x.toNat 0 else 0, fun x => if inside x then b.getD x.toNat 0 else 0,
    fun x => if inside x then s.getD x.toNat 0 else 0⟩

/-- The same tables, in arrays, and their hash. -/
def settle (ce : Nat) (t : Tab) : Tab × UInt64 := Id.run do
  let a := Array.ofFn (n := ce) fun i => t.native i
  let b := Array.ofFn (n := ce) fun i => t.covered i
  let s := Array.ofFn (n := ce) fun i => t.seen i
  let mut h : UInt64 := 0
  for i in [0:ce] do h := mix (mix h (a.getD i 0)) (b.getD i 0)
  return (arrays ce a b s, h)

def memory {c : Cfg} (m : Mem c) : UInt64 := Id.run do
  let mut h : UInt64 := 0
  for i in [2:c.N] do h := mix h (m.rd i)
  return h

def hexOf (bs : ByteArray) : String :=
  let digits := "0123456789abcdef".toList.toArray
  bs.foldl (init := "") fun acc b => acc.push digits[(b.toNat / 16)]! |>.push digits[(b.toNat % 16)]!

structure Said where
  out : ByteArray := .empty
  dumps : ByteArray := .empty

def Said.add (s : Said) (long : Nat) : Event → Said
  | .putchar v => { s with out := s.out.push (UInt8.ofNat (Int.emod v 256).toNat) }
  | .print v => { s with out := s.out ++ s!"{Int.bmod v (2 ^ long)}\n".toUTF8 }
  | .dump ip sp rp hp top =>
    let l (v : Int) := Int.bmod v (2 ^ long)
    { s with dumps := s.dumps ++ s!"[dump] IP={l ip} SP={l sp} RP={l rp} HP={l hp} top={l top}\n".toUTF8 }

/-- `left` turns, or to the end if there is no limit. -/
partial def go {c : Cfg} (h : Header) (long : Nat) (out : IO.FS.Stream) (left : Option Nat) (r : RS c) (s : Said) : IO Tab := do
  let finish : IO Unit := do out.putStrLn s!"O {hexOf s.out}"; out.putStrLn s!"D {hexOf s.dumps}"
  if left = some 0 then
    let (t, k) := settle h.ce r.t
    out.putStrLn s!"Z {r.ip} {r.sp} {k} {memory r.m}"; finish
    return t
  let left := left.map (· - 1)
  let ⟨mode, ip, sp, m, t⟩ := r
  let t ← match mode with
  | .enter =>
    let (t, k) := settle h.ce t
    out.putStrLn s!"E {ip} {sp} {k}"
    pure t
  | .jump => out.putStrLn s!"J {ip} {sp}"; pure t
  | .go n => out.putStrLn s!"G {n} {ip} {sp}"; pure t
  | .next => out.putStrLn s!"N {ip} {sp}"; pure t
  match turn h.blocks h.ce h.link ⟨mode, ip, sp, m, t⟩ with
  | .go next e => go h long out left next (match e with | some e => s.add long e | none => s)
  | .stop o t =>
    let (t, k) := settle h.ce t
    match after o with
    | some s => out.putStrLn s!"X {s.rd 0} {s.rd 1} {k} {memory s}"
    | none => out.putStrLn "X without a meaning"
    finish
    return t

def runAll (c : Cfg) (h : Header) (long : Nat) : IO Unit := do
  let stdin ← IO.getStdin
  let out ← IO.getStdout
  let empty (_ : Unit) : Mem c := ⟨Array.replicate c.N 0, by simp⟩
  let int (s : String) : Int := s.toInt?.getD 0
  let nat (s : String) : Nat := s.toNat?.getD 0
  let mut what : List String := []
  let mut m := empty ()
  let mut t : Option Tab := none
  let mut a : Array Nat := #[]
  let mut b : Array Nat := #[]
  let mut s : Array Int := #[]
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    match (line.trimAscii.toString.splitOn " ").filter (· ≠ "") with
    | "P" :: r => what := "P" :: r; m := empty ()
    | "W" :: r => what := "W" :: r; m := empty (); a := Array.replicate h.ce 0; b := a; s := Array.replicate h.ce 0
    | ["n", i, v] => a := a.set! (nat i) (nat v)
    | ["c", i, v] => b := b.set! (nat i) (nat v)
    | ["s", i, v] => s := s.set! (nat i) (int v)
    | ["E"] =>
      let m1 := m
      m := ⟨Array.replicate c.N 0, by simp⟩
      match what with
      | ["P", id, start] =>
        out.putStrLn s!"P {id}"
        let t0 := t.getD (look h.blocks (m1.wr 0 (int start)).rd)                  -- the first call: `first_begin`
        t := some (← go h long out none (begin h.blocks h.ce (int start) m1 t0) {})
      | ["W", id, kind, n, ip, sp, turns] =>
        out.putStrLn s!"P {id}"
        let t0 := arrays h.ce a b s
        let (ip, sp) := (int ip, int sp)
        let r : RS c := if kind = "B" then begin h.blocks h.ce ip m1 t0
          else ⟨if kind = "E" then .enter else if kind = "J" then .jump else if kind = "G" then .go (nat n) else .next, ip, sp, m1, t0⟩
        let _ ← go h long out (some (nat turns)) r {}
      | _ => throw (IO.userError "neither P nor W")
    | [i, v] => m := m.wr (int i) (int v)
    | _ => pure ()
  out.flush

def main (args : List String) : IO UInt32 := do
  let [N, w, long, file] := args | return 2
  let (N, w) := (N.toNat!, w.toNat!)
  match check (← IO.FS.readFile file) with
  | .error e => IO.eprintln e; return 1
  | .ok h =>
    if h.wide ∧ w < 64 then IO.eprintln "these numbers need cells of 64 bits"; return 1
    if k : 1 ≤ w ∧ (N : Int) < 2 ^ (w - 1) ∧ 10 ≤ N ∧ h.ce ≤ N then runAll ⟨N, w, k.1, k.2.1, k.2.2.1⟩ h long.toNat!; return 0
    else return 1

/-
ExtRunner.lean [CELLS WIDTH LONG FUEL [pinned]] - runs memory images on the pinned model of frozen S1.
CELLS is MEM_CELLS, WIDTH the bits of a cell, LONG those of C's long (HOST PRINT and the messages
convert to it).  The model is used as it is (`pinned`), or with a meaning for two of the
faults at which it stops, so that programs that meet them can be compared as well:

* `overflow` of + - * NEG and ALLOC: undefined in ISO C, but defined by the flag -fwrapv, with
  which Glon and every backend here are built.  `Aot.wstep` (lean/Wrap.lean), the same
  definition that BlocksProof.lean is about.
* `badHost`: C defines it (s1.c prints a message and goes on).  The model stops on purpose.

Not given a meaning, because neither C nor a flag does: `oob`, `unsequenced`, `divZero`, and
the smallest cell divided by -1.  Input and output are those of the model's Runner.lean.
-/
import Wrap
open S1 Aot

def hexOf (bs : ByteArray) : String :=
  let digits := "0123456789abcdef".toList.toArray
  bs.foldl (init := "") fun acc b => acc.push digits[(b.toNat / 16)]! |>.push digits[(b.toNat % 16)]!

def app (bs : ByteArray) (s : String) : ByteArray := bs ++ s.toUTF8

def render (long : Int → Int) (out err : ByteArray) : Event → ByteArray × ByteArray
  | .putchar v => (out.push (UInt8.ofNat (Int.emod v 256).toNat), err)
  | .print v => (app out s!"{long v}\n", err)
  | .dump ip sp rp hp top => (out, app err s!"[dump] IP={long ip} SP={long sp} RP={long rp} HP={long hp} top={long top}\n")

def faultName : Fault → String
  | .oob _ => "oob" | .overflow => "overflow" | .divZero => "divzero"
  | .unsequenced => "unsequenced" | .badOpcode _ => "badop" | .badHost _ => "badhost"

structure Res (c : Cfg) where
  status : String
  steps : Nat
  out : ByteArray
  err : ByteArray
  final : Option (Mem c)
instance {c : Cfg} : Inhabited (Res c) := ⟨{ status := "", steps := 0, out := .empty, err := .empty, final := none }⟩

partial def runLoop {c : Cfg} (long : Int → Int) (pinned : Bool) (fuel : Nat) (s : Mem c) (n : Nat) (out err : ByteArray) : Res c :=
  if n ≥ fuel then { status := "fuel", steps := n, out, err, final := none } else
  match (if pinned then step s else wstep s) with
  | .next s' none => runLoop long pinned fuel s' (n + 1) out err
  | .next s' (some e) => let (o, x) := render long out err e; runLoop long pinned fuel s' (n + 1) o x
  | .halt s' => { status := "halt", steps := n + 1, out, err, final := some s' }
  | .fault (.badOpcode op) (some s0) =>
      { status := "badop", steps := n + 1, out, err := app err s!"s1: bad opcode {long op} at {long (s0.rd 0 - 1)}\n", final := some s0 }
  | .fault f _ =>
      match f, pinned with
      | .badHost id, false => runLoop long pinned fuel (s.wr 0 (s.rd 0 + 2)) (n + 1) out (app err s!"s1: bad host id {long id}\n")
      | f, _ => { status := "fault:" ++ faultName f, steps := n + 1, out, err, final := none }

def int! (s : String) : Int := s.toInt?.getD 0

def loop (c : Cfg) (long : Nat) (fuel : Nat) (pinned : Bool) : IO Unit := do
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  let emptyMem : Mem c := ⟨Array.replicate c.N 0, by simp⟩
  let mut cur : Option (String × Int) := none
  let mut m := emptyMem
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    match (line.trimAscii.toString.splitOn " ").filter (· ≠ "") with
    | ["P", id, start] => cur := some (id, int! start); m := emptyMem
    | ["E"] =>
        if let some (id, start) := cur then
          let s0 := m.wr 0 start
          m := emptyMem
          let r := runLoop (fun v => Int.bmod v (2 ^ long)) pinned fuel s0 0 .empty .empty
          stdout.putStrLn s!"R {id} {r.status} {r.steps}"
          stdout.putStrLn s!"O {hexOf r.out}"
          stdout.putStrLn s!"X {hexOf r.err}"
          if let some f := r.final then
            for i in [0:c.N] do
              let v := f.rd i
              if v ≠ 0 then stdout.putStrLn s!"{i} {v}"
          stdout.putStrLn "E"
        cur := none
    | [a, v] => m := m.wr (int! a) (int! v)
    | _ => pure ()
  stdout.flush

def main (args : List String) : IO UInt32 := do
  let nat (i d : Nat) : Nat := (args[i]?.bind String.toNat?).getD d
  let N := nat 0 65536
  let w := nat 1 64
  if h : 1 ≤ w ∧ (N : Int) < 2 ^ (w - 1) ∧ 10 ≤ N then
    loop ⟨N, w, h.1, h.2.1, h.2.2⟩ (nat 2 64) (nat 3 100000000) (args[4]? = some "pinned"); return 0
  else IO.eprintln "no such machine"; return 1

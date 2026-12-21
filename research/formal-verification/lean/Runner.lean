/-
Differential-test runner: executes the MODEL (`S1.step`, the definition the
proofs are about) on memory images and prints results in the same format as
the C harness (diff/). This file is test infrastructure, not part of the model.

Input (stdin): blocks
  P <id> <start>
  <addr> <value>        -- every nonzero cell of M before s1_run(start)
  E
Output (stdout): blocks
  R <id> <status> <steps>
  O <hex of stdout bytes>
  X <hex of stderr bytes>
  <addr> <value>        -- every nonzero cell of the final M (status halt/badop only)
  E
status: halt | badop | fault:<kind> | fuel
-/
import S1.Model
open S1

def hexOf (bs : ByteArray) : String :=
  let digits := "0123456789abcdef".toList.toArray
  bs.foldl (init := "") fun acc b =>
    acc.push digits[(b.toNat / 16)]! |>.push digits[(b.toNat % 16)]!

def appendStr (bs : ByteArray) (s : String) : ByteArray := bs ++ s.toUTF8

/-- Render one event as the bytes C writes, to (stdout, stderr). -/
def render (out err : ByteArray) : Event → ByteArray × ByteArray
  | .putchar v => (out.push (UInt8.ofNat (Int.emod v 256).toNat), err)
  | .print v => (appendStr out s!"{v}\n", err)
  | .dump ip sp rp hp top =>
      (out, appendStr err s!"[dump] IP={ip} SP={sp} RP={rp} HP={hp} top={top}\n")

def faultName : Fault → String
  | .oob _ => "oob" | .overflow => "overflow" | .divZero => "divzero"
  | .unsequenced => "unsequenced" | .badOpcode _ => "badop" | .badHost _ => "badhost"

structure Res where
  status : String
  steps : Nat
  out : ByteArray
  err : ByteArray
  final : Option (Mem c64)

instance : Inhabited Res := ⟨{ status := "", steps := 0, out := .empty, err := .empty, final := none }⟩

/-- Run the model's `step` until halt, fault or `fuel` steps. -/
partial def runLoop (fuel : Nat) (s : Mem c64) (n : Nat) (out err : ByteArray) : Res :=
  if n ≥ fuel then { status := "fuel", steps := n, out, err, final := none } else
  match step s with
  | .next s' none => runLoop fuel s' (n + 1) out err
  | .next s' (some e) =>
      let (o, x) := render out err e
      runLoop fuel s' (n + 1) o x
  | .halt s' => { status := "halt", steps := n + 1, out, err, final := some s' }
  | .fault (.badOpcode op) (some s0) =>
      -- The model's kept state is already C's final state (IP past the opcode; GL-FV2-R F1).
      -- Only the diagnostic text is rendered here, with C's own expression `IP - 1`.
      let err := appendStr err s!"s1: bad opcode {op} at {s0.rd 0 - 1}\n"
      { status := "badop", steps := n + 1, out, err, final := some s0 }
  | .fault f _ => { status := "fault:" ++ faultName f, steps := n + 1, out, err, final := none }

def emptyMem : Mem c64 := ⟨Array.replicate 65536 0, by simp [c64]⟩

def parseInt! (s : String) : Int := s.toInt?.getD 0

def main (args : List String) : IO Unit := do
  let fuel := match args with
    | f :: _ => f.toNat?.getD 100000000
    | [] => 100000000
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  let mut cur : Option (String × Int) := none
  let mut m := emptyMem
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let ws := (line.trimAscii.toString.splitOn " ").filter (· ≠ "")
    match ws with
    | ["P", id, start] =>
        cur := some (id, parseInt! start)
        m := emptyMem
    | ["E"] =>
        match cur with
        | some (id, start) =>
            let s0 := m.wr 0 start          -- s1_run: IP = start
            m := emptyMem
            let r := runLoop fuel s0 0 ByteArray.empty ByteArray.empty
            stdout.putStrLn s!"R {id} {r.status} {r.steps}"
            stdout.putStrLn s!"O {hexOf r.out}"
            stdout.putStrLn s!"X {hexOf r.err}"
            if let some f := r.final then
              for i in [0:65536] do
                let v := f.rd i
                if v ≠ 0 then stdout.putStrLn s!"{i} {v}"
            stdout.putStrLn "E"
        | none => pure ()
        cur := none
    | [a, v] => m := m.wr (parseInt! a) (parseInt! v)
    | _ => pure ()
  stdout.flush

/-
Wrap.lean - the pinned model of frozen S1 with the one thing that -fwrapv adds to C: + - * NEG,
ALLOC and the SP++ of DROP wrap round where the result does not fit a cell.  Glon and every backend are built with that
flag.  The model stops there with `overflow`.  Everywhere else `wstep` is the model's `step`.
-/
import S1.Model
open S1
namespace Aot
variable {c : Cfg}

/-- Two's complement, `w` bits. -/
def wrap (c : Cfg) (v : Int) : Int := Int.bmod v (2 ^ c.w)

/-- The instruction at IP, with results that wrap.  The smallest cell divided by -1 still
has no meaning: the processor traps.  (Another quotient fits if its operands do.) -/
def wrapStep (s : Mem c) : Outcome c :=
  let ip := s.rd 0
  let s1 := (s.wr 0 (ip + 1)).wr 0 (ip + 2)
  let two (f : Int → Int → Except Fault Int) : Except Fault (Outcome c) := (fun s => .next s none) <$> binop s1 f
  let id := s.rd (ip + 1)
  let r : Except Fault (Outcome c) :=
    if s.rd ip ≠ 6 then .error .overflow
    else if id = 0 then two fun a b => .ok (wrap c (a + b))
    else if id = 1 then two fun a b => .ok (wrap c (a - b))
    else if id = 2 then two fun a b => .ok (wrap c (a * b))
    else if id = 3 then two fun a b => if b = -1 then .error .overflow else .ok (a.tdiv b)
    else if id = 5 then do
      let (v, s) ← pop s1
      let s ← push s (wrap c (-v))
      return .next s none
    else if id = 12 then do
      let (n, s) ← pop s1
      let a := s.rd 3
      let s ← push (s.wr 3 (wrap c (a + n))) a
      return .next s none
    else .error .overflow
  if s.rd ip = 2 then .next ((s.wr 0 (ip + 1)).wr 1 (wrap c (s.rd 1 + 1))) none
  else match r with
  | .ok o => o
  | .error f => .fault f none

def wstep (s : Mem c) : Outcome c :=
  match step s with
  | .fault .overflow _ => wrapStep s
  | o => o

/-- As the model's `exec`, with `wstep`. -/
def wexec : Nat → Mem c → Result c
  | 0, s => .running s []
  | n + 1, s =>
    match wstep s with
    | .next s' e => (wexec n s').cons e.toList
    | .halt s' => .halted s' []
    | .fault f _ => .faulted f []

theorem wstep_next {s s' : Mem c} {e : Option Event} (h : step s = .next s' e) : wstep s = .next s' e := by unfold wstep; rw [h]
theorem wstep_halt {s s' : Mem c} (h : step s = .halt s') : wstep s = .halt s' := by unfold wstep; rw [h]
theorem wstep_over {s : Mem c} {x : Option (Mem c)} (h : step s = .fault .overflow x) : wstep s = wrapStep s := by unfold wstep; rw [h]

/-- Where the model itself gives a run a meaning, this is the same meaning. -/
theorem wexec_eq (n : Nat) (s : Mem c) : wexec n s = exec n s ∨ ∃ tr, exec n s = .faulted .overflow tr := by
  induction n generalizing s with
  | zero => exact .inl rfl
  | succ n ih =>
    unfold wexec exec
    cases h : step s with
    | next s' e =>
      rw [wstep_next h]
      rcases ih s' with h' | ⟨tr, h'⟩
      · left; simp only [h']
      · right; exact ⟨e.toList ++ tr, by simp only [h', Result.cons]⟩
    | halt s' => rw [wstep_halt h]; exact .inl rfl
    | fault f x =>
      by_cases hf : f = .overflow
      · subst hf; right; exact ⟨[], rfl⟩
      · left; have : wstep s = .fault f x := by unfold wstep; rw [h]; cases f <;> simp_all
        rw [this]

end Aot

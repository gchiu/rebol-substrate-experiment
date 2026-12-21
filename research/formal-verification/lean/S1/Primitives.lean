/-
GL-FV2 Phase 0: an individual contract for every S1 primitive (the 8 opcodes,
including the harness HALT) and every HOST operation (ids 0..15).

Forms:
* `After 1 s Q`: one silent step, no fault, no output. These compose with `After.seq`.
* `StepOut s e Q`: one step that produces exactly the output event `e`
  (PUTCHAR, PRINT, DUMP).
* `HaltsNow s Q`: the step halts.
* For the main fault cases, the exact fault (`step s = .fault …`).

Layout hypotheses follow GL-FV1: code from cell 10 upwards, below the data stack;
the stack cells used are in memory. They are SUFFICIENT conditions, chosen to be
uniform across contracts, not the weakest possible ones.

Every theorem is about the model, not about the C.
-/
import S1.Exec

namespace S1
variable {c : Cfg}

/-- One step that emits exactly the event option `e` and reaches a state satisfying `Q`. -/
def StepOut (s : Mem c) (e : Option Event) (Q : Mem c → Prop) : Prop :=
  match step s with
  | .next s' e' => e' = e ∧ Q s'
  | _ => False

/-- The step halts, in a state satisfying `Q`. -/
def HaltsNow (s : Mem c) (Q : Mem c → Prop) : Prop :=
  match step s with
  | .halt s' => Q s'
  | _ => False

/-- A silent single step is the same as a one-step `After`. -/
theorem After.one_of_stepOut {s : Mem c} {Q : Mem c → Prop} (h : StepOut s none Q) : After 1 s Q := by
  unfold StepOut at h
  apply After.succ
  split at h
  · rename_i s' e' he
    rw [he]
    obtain ⟨rfl, hq⟩ := h
    exact hq
  · exact h.elim

/-! ## The opcodes -/

/-- DUP ( x -- x x ) -/
theorem dup_spec (s : Mem c) (p sp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [1]) (hx : s.rd sp = x)
    (hp : 10 ≤ p) (hps : p + 1 ≤ sp - 1) (hsN : sp + 1 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 1 ∧ s'.rd 1 = sp - 1 ∧ s'.rd (sp - 1) = x ∧ s'.rd sp = x ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp - 1) := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- DROP ( x -- ) -/
theorem drop_spec (s : Mem c) (p sp : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [2])
    (hp : 10 ≤ p) (hps : p + 1 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 1 ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (fun y => y = 0 ∨ y = 1) := by
  have hN := c.hN
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- @ ( a -- M[a] ), for an address `a` with `2 ≤ a < N`. This excludes only IP (0) and SP (1);
RP (2), HP (3) and the scratch cells 4..9 are allowed and read as ordinary cells. (GL-FV2-R,
F7: previously described as "outside the registers", which the hypothesis does not say.) -/
theorem fetch_spec (s : Mem c) (p sp a : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [3]) (ha : s.rd sp = a)
    (ha2 : 2 ≤ a) (haN : a < c.N)
    (hp : 10 ≤ p) (hps : p + 1 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 1 ∧ s'.rd 1 = sp ∧ s'.rd sp = s.rd a ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp) := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- ! ( v a -- ), M[a] := v, for an address `a` with `2 ≤ a < N`. This excludes only IP (0) and
SP (1); a store to RP (2) or HP (3) is covered and changes
that register (the frame names `a`). (GL-FV2-R, F7.) -/
theorem store_spec (s : Mem c) (p sp a v : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [4])
    (ha : s.rd sp = a) (hv : s.rd (sp + 1) = v)
    (ha2 : 2 ≤ a) (haN : a < c.N)
    (hp : 10 ≤ p) (hps : p + 1 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 1 ∧ s'.rd 1 = sp + 2 ∧ s'.rd a = v ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = a) := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- 0BRANCH t, flag zero: jump. -/
theorem zbranch_taken_spec (s : Mem c) (p sp t : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [5, t]) (hf : s.rd sp = 0)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = t ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (fun y => y = 0 ∨ y = 1) := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- 0BRANCH t, flag non-zero: fall through. -/
theorem zbranch_not_taken_spec (s : Mem c) (p sp t f : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [5, t]) (hf : s.rd sp = f)
    (hf0 : f ≠ 0)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (fun y => y = 0 ∨ y = 1) := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- HALT (the harness opcode): the machine stops with IP past the HALT. -/
theorem halt_spec (s : Mem c) (p : Int)
    (hip : s.rd 0 = p) (hcode : CodeAt s p 0 [7]) (hp : 10 ≤ p) (hpN : p + 1 ≤ c.N) :
    HaltsNow s fun s' => s'.rd 0 = p + 1 ∧ Frame s s' (fun y => y = 0) := by
  simp only [CodeAt] at hcode
  s1_norm
  unfold HaltsNow
  s1_step
  try simp only [and_assoc]
  repeat' apply And.intro
  all_goals s1_post

/-- An opcode outside 0..7 stops with `badOpcode`. The kept state is the one in which C's
`s1_run` returns: IP has been advanced past the opcode (`M[IP++]`), and nothing else has
changed. (GL-FV2-R, F1: previously stated with the pre-increment state.) -/
theorem badOpcode_spec (s : Mem c) (p op : Int)
    (hip : s.rd 0 = p) (hcode : s.rd p = op) (hop : ¬ (0 ≤ op ∧ op ≤ 7))
    (hp : 10 ≤ p) (hpN : p + 1 ≤ c.N) :
    step s = .fault (.badOpcode op) (some (s.wr 0 (p + 1))) := by
  have hin : c.inMem p := ⟨by omega, by omega⟩
  simp only [step, hip, hcode, if_neg (show p ≠ 0 by omega), if_neg (show ¬¬ c.inMem p from
    fun h => h hin), if_neg hop]

/-! ## HOST operations with two operands: one generic contract -/

/-- Any HOST operation that is a binary operator `f`, for operands where `f`
succeeds with result `r`: ( a b -- r ), b on top. -/
theorem hostBin_spec (s : Mem c) (p sp a b r id : Int) (f : Int → Int → Except Fault Int)
    (hhost : ∀ t : Mem c, host id t = (fun s => .next s none) <$> binop t f)
    (hf : f a b = .ok r)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, id])
    (hb : s.rd sp = b) (ha : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp + 1 ∧ s'.rd (sp + 1) = r ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp + 1) := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

section binops
variable (s : Mem c) (p sp a b : Int)
  (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hb : s.rd sp = b) (ha : s.rd (sp + 1) = a)
  (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N)
include hip hsp hb ha hp hps hsN

/-- The common postcondition of the two-operand HOST contracts. -/
abbrev BinPost (s : Mem c) (p sp r : Int) (s' : Mem c) : Prop :=
  s'.rd 0 = p + 2 ∧ s'.rd 1 = sp + 1 ∧ s'.rd (sp + 1) = r ∧
  Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp + 1)

theorem hostAdd_spec (hcode : CodeAt s p 0 [6, 0]) (hfit : c.fits (a + b)) :
    After 1 s (BinPost s p sp (a + b)) :=
  hostBin_spec s p sp a b _ 0 _ host_add (checkFit_ok (Cfg.fitsB_iff.mpr hfit))
    hip hsp hcode hb ha hp hps hsN
theorem hostSub_spec (hcode : CodeAt s p 0 [6, 1]) (hfit : c.fits (a - b)) :
    After 1 s (BinPost s p sp (a - b)) :=
  hostBin_spec s p sp a b _ 1 _ host_sub (checkFit_ok (Cfg.fitsB_iff.mpr hfit))
    hip hsp hcode hb ha hp hps hsN
theorem hostMul_spec (hcode : CodeAt s p 0 [6, 2]) (hfit : c.fits (a * b)) :
    After 1 s (BinPost s p sp (a * b)) :=
  hostBin_spec s p sp a b _ 2 _ host_mul (checkFit_ok (Cfg.fitsB_iff.mpr hfit))
    hip hsp hcode hb ha hp hps hsN
/-- DIV is C's truncating division (`Int.tdiv`). -/
theorem hostDiv_spec (hcode : CodeAt s p 0 [6, 3]) (hb0 : b ≠ 0) (hfit : c.fits (a.tdiv b)) :
    After 1 s (BinPost s p sp (a.tdiv b)) :=
  hostBin_spec s p sp a b _ 3 _ host_div
    (by simp only [if_neg hb0]; exact checkFit_ok (Cfg.fitsB_iff.mpr hfit))
    hip hsp hcode hb ha hp hps hsN
/-- MOD is C's remainder (`Int.tmod`, the sign of the dividend). -/
theorem hostMod_spec (hcode : CodeAt s p 0 [6, 4]) (hb0 : b ≠ 0) (hmin : ¬ (a = c.minC ∧ b = -1)) :
    After 1 s (BinPost s p sp (a.tmod b)) :=
  hostBin_spec s p sp a b _ 4 _ host_mod (by simp only [if_neg hb0, if_neg hmin])
    hip hsp hcode hb ha hp hps hsN
theorem hostEq_spec (hcode : CodeAt s p 0 [6, 6]) :
    After 1 s (BinPost s p sp (if a = b then 1 else 0)) :=
  hostBin_spec s p sp a b _ 6 _ host_eq (by simp [flag]) hip hsp hcode hb ha hp hps hsN
theorem hostNe_spec (hcode : CodeAt s p 0 [6, 7]) :
    After 1 s (BinPost s p sp (if a = b then 0 else 1)) :=
  hostBin_spec s p sp a b _ 7 _ host_ne (by by_cases h : a = b <;> simp [flag, h])
    hip hsp hcode hb ha hp hps hsN
theorem hostLt_spec (hcode : CodeAt s p 0 [6, 8]) :
    After 1 s (BinPost s p sp (if a < b then 1 else 0)) :=
  hostBin_spec s p sp a b _ 8 _ host_lt (by simp [flag]) hip hsp hcode hb ha hp hps hsN
theorem hostGt_spec (hcode : CodeAt s p 0 [6, 9]) :
    After 1 s (BinPost s p sp (if a > b then 1 else 0)) :=
  hostBin_spec s p sp a b _ 9 _ host_gt (by simp [flag]) hip hsp hcode hb ha hp hps hsN
theorem hostLe_spec (hcode : CodeAt s p 0 [6, 10]) :
    After 1 s (BinPost s p sp (if a ≤ b then 1 else 0)) :=
  hostBin_spec s p sp a b _ 10 _ host_le (by simp [flag]) hip hsp hcode hb ha hp hps hsN
theorem hostGe_spec (hcode : CodeAt s p 0 [6, 11]) :
    After 1 s (BinPost s p sp (if a ≥ b then 1 else 0)) :=
  hostBin_spec s p sp a b _ 11 _ host_ge (by simp [flag]) hip hsp hcode hb ha hp hps hsN

end binops

/-! ## The other HOST operations -/

/-- NEG ( v -- -v ) -/
theorem hostNeg_spec (s : Mem c) (p sp v : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 5]) (hv : s.rd sp = v)
    (hfit : c.fits (-v)) (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp ∧ s'.rd sp = -v ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = sp) := by
  have hfitB := Cfg.fitsB_iff.mpr hfit
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- ALLOC ( n -- a ): returns the old heap pointer `a = HP` and sets HP := a + n.
As in s1.c, there is no check against the memory size. -/
theorem hostAlloc_spec (s : Mem c) (p sp n hp : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 12])
    (hn : s.rd sp = n) (hhp : s.rd 3 = hp) (hfit : c.fits (hp + n))
    (hp10 : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    After 1 s fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp ∧ s'.rd sp = hp ∧ s'.rd 3 = hp + n ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 3 ∨ y = sp) := by
  have hfitB := Cfg.fitsB_iff.mpr hfit
  simp only [CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-- PUTCHAR ( v -- ), emitting `putchar v`. -/
theorem hostPutchar_spec (s : Mem c) (p sp v : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 13]) (hv : s.rd sp = v)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    StepOut s (some (.putchar v)) fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (fun y => y = 0 ∨ y = 1) := by
  simp only [CodeAt] at hcode
  s1_norm
  unfold StepOut
  s1_step
  try simp only [and_assoc]
  repeat' apply And.intro
  all_goals s1_post

/-- PRINT ( v -- ), emitting `print v`. -/
theorem hostPrint_spec (s : Mem c) (p sp v : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 14]) (hv : s.rd sp = v)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    StepOut s (some (.print v)) fun s' =>
      s'.rd 0 = p + 2 ∧ s'.rd 1 = sp + 1 ∧ Frame s s' (fun y => y = 0 ∨ y = 1) := by
  simp only [CodeAt] at hcode
  s1_norm
  unfold StepOut
  s1_step
  try simp only [and_assoc]
  repeat' apply And.intro
  all_goals s1_post

/-- DUMP ( -- ): emits the registers and the top cell; the stack is unchanged. -/
theorem hostDump_spec (s : Mem c) (p sp : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 15])
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    StepOut s (some (.dump (p + 2) sp (s.rd 2) (s.rd 3) (s.rd sp))) fun s' =>
      s'.rd 0 = p + 2 ∧ Frame s s' (fun y => y = 0) := by
  simp only [CodeAt] at hcode
  s1_norm
  unfold StepOut
  s1_step
  try simp only [and_assoc]
  repeat' apply And.intro
  all_goals s1_post

/-! ## Fault contracts: the main invalid cases, stated exactly -/

/-- DIV or MOD by zero faults (C: undefined; SIGFPE on x86-64). -/
theorem hostDiv_zero (s : Mem c) (p sp a : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 3])
    (hb : s.rd sp = 0) (ha : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .divZero none := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

theorem hostMod_zero (s : Mem c) (p sp a : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 4])
    (hb : s.rd sp = 0) (ha : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .divZero none := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

/-- ADD whose result does not fit faults (C: signed overflow, undefined). -/
theorem hostAdd_overflow (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 0])
    (hb : s.rd sp = b) (ha : s.rd (sp + 1) = a) (hnfit : ¬ c.fits (a + b))
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .overflow none := by
  have hB : c.fitsB (a + b) = false := by
    cases h : c.fitsB (a + b)
    · rfl
    · exact absurd (Cfg.fitsB_iff.mp h) hnfit
  have hcf : checkFit (c := c) (a + b) = .error .overflow := by simp [checkFit, hB]
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

/-- An unknown host id faults with `badHost` (C prints a message and continues). -/
theorem hostBad_spec (s : Mem c) (p sp id : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, id])
    (hid : ¬ (0 ≤ id ∧ id ≤ 15))
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp ≤ c.N) :
    step s = .fault (.badHost id) none := by
  simp only [CodeAt] at hcode
  s1_norm
  simp (disch := s1_disch) only [step, exec1, operand_ok, Mem.rd_wr_same, Mem.rd_wr_ne,
    ite_of_pos, ite_of_neg, ↓reduceIte, Except.ok_bind', n_add_assoc, Int.reduceAdd,
    Int.reduceEq, Int.reduceLE, not_true_eq_false, not_false_eq_true, and_true, true_and, *]
  rw [host_bad _ _ hid]

end S1

/-
Reasoning infrastructure over the model: silent runs of a fixed number of
steps, their composition, and the rewrite set used for symbolic execution.
-/
import S1.Model

namespace S1
variable {c : Cfg}

/-- After exactly `n` steps from `s` the machine is still running, has produced
no output, and is in a state satisfying `Q`. Because `step` is a function, this
is a statement about THE execution from `s`, not about some execution. -/
def After (n : Nat) (s : Mem c) (Q : Mem c → Prop) : Prop :=
  match exec n s with
  | .running s' [] => Q s'
  | _ => False

theorem Result.cons_nil (r : Result c) : r.cons [] = r := by
  cases r <;> rfl

theorem exec_add (n m : Nat) (s : Mem c) :
    exec (n + m) s =
      match exec n s with
      | .running s' tr => (exec m s').cons tr
      | r => r := by
  induction n generalizing s with
  | zero => simp [exec, Result.cons_nil]
  | succ n ih =>
    rw [Nat.succ_add]
    simp only [exec]
    cases step s with
    | next s' e =>
      simp only [ih]
      cases exec n s' with
      | running s'' tr =>
        simp only [Result.cons]
        cases exec m s'' <;> simp [Result.cons, List.append_assoc]
      | halted _ _ => rfl
      | faulted _ _ => rfl
    | halt _ => rfl
    | fault _ _ => rfl

/-- Sequential composition of silent runs: the basis of every contract proof. -/
theorem After.seq {n m : Nat} {s : Mem c} {Q R : Mem c → Prop}
    (h1 : After n s Q) (h2 : ∀ s', Q s' → After m s' R) : After (n + m) s R := by
  unfold After at *
  rw [exec_add]
  cases hx : exec n s with
  | running s' tr =>
    rw [hx] at h1
    cases tr with
    | nil =>
      have h := h2 s' h1
      cases hy : exec m s' with
      | running s'' tr' =>
        rw [hy] at h
        cases tr' with
        | nil => simp only [Result.cons, hy, List.append_nil]; exact h
        | cons _ _ => exact h.elim
      | halted _ _ => rw [hy] at h; exact h.elim
      | faulted _ _ => rw [hy] at h; exact h.elim
    | cons _ _ => exact h1.elim
  | halted _ _ => rw [hx] at h1; exact h1.elim
  | faulted _ _ => rw [hx] at h1; exact h1.elim

theorem After.mono {n : Nat} {s : Mem c} {Q R : Mem c → Prop}
    (h : After n s Q) (hQR : ∀ s', Q s' → R s') : After n s R := by
  unfold After at *
  split at h
  · simp_all
  · exact absurd h id

theorem After.zero {s : Mem c} {Q : Mem c → Prop} (h : Q s) : After 0 s Q := h

/-- Code placement: `CodeAt s p i xs` says `xs` occupies `M[p+i] ..`, so that
`CodeAt s p 0 code` places `code` at `p`. The offset is an integer so that the
addresses it produces (`p + 3`) are already in normal form. -/
def CodeAt (s : Mem c) (p : Int) : Int → List Int → Prop
  | _, [] => True
  | i, x :: xs => s.rd (p + i) = x ∧ CodeAt s p (i + 1) xs

/-- Two states agree outside the footprint `fp`. -/
def Frame (s s' : Mem c) (fp : Int → Prop) : Prop := ∀ x, ¬ fp x → s'.rd x = s.rd x

theorem Frame.trans {s1 s2 s3 : Mem c} {f g : Int → Prop}
    (h1 : Frame s1 s2 f) (h2 : Frame s2 s3 g) : Frame s1 s3 (fun x => f x ∨ g x) := by
  intro x hx
  simp only [not_or] at hx
  rw [h2 x hx.2, h1 x hx.1]

theorem Frame.mono {s1 s2 : Mem c} {f g : Int → Prop}
    (h : Frame s1 s2 f) (hfg : ∀ x, f x → g x) : Frame s1 s2 g :=
  fun x hx => h x (fun hf => hx (hfg x hf))

/-- Code survives any run whose footprint avoids it. -/
theorem CodeAt.frame {s s' : Mem c} {fp : Int → Prop} {p i : Int} {xs : List Int}
    (hf : Frame s s' fp) (hc : CodeAt s p i xs)
    (hd : ∀ k, i ≤ k → k < i + xs.length → ¬ fp (p + k)) : CodeAt s' p i xs := by
  induction xs generalizing i with
  | nil => trivial
  | cons x xs ih =>
    obtain ⟨h0, hrest⟩ := hc
    refine ⟨?_, ih hrest ?_⟩
    · rw [hf _ (hd i (Int.le_refl i) (by simp; omega)), h0]
    · intro k hk1 hk2
      exact hd k (by omega) (by simp at hk2 ⊢; omega)

theorem CodeAt.append {s : Mem c} {p i : Int} {xs ys : List Int} :
    CodeAt s p i (xs ++ ys) ↔ CodeAt s p i xs ∧ CodeAt s p (i + xs.length) ys := by
  induction xs generalizing i with
  | nil => simp [CodeAt]
  | cons x xs ih =>
    simp only [List.cons_append, CodeAt, ih, List.length_cons, and_assoc]
    have : i + 1 + (xs.length : Int) = i + ((xs.length + 1 : Nat) : Int) := by omega
    rw [this]

/-! ## Symbolic execution support

`if` conditions and memory aliasing are decided by `omega` from the
hypotheses in context (`simp (disch := omega)`). A goal left stuck means a
side condition is missing from the statement. -/

theorem ite_of_pos {α} {p : Prop} [Decidable p] {a b : α} (h : p) :
    (if p then a else b) = a := if_pos h
theorem ite_of_neg {α} {p : Prop} [Decidable p] {a b : α} (h : ¬ p) :
    (if p then a else b) = b := if_neg h
theorem dite_of_pos {α} {p : Prop} [Decidable p] {a : p → α} {b : ¬ p → α} (h : p) :
    dite p a b = a h := dif_pos h
theorem dite_of_neg {α} {p : Prop} [Decidable p] {a : p → α} {b : ¬ p → α} (h : ¬ p) :
    dite p a b = b h := dif_neg h

theorem Except.ok_bind' {ε α β} (a : α) (f : α → Except ε β) :
    (Except.ok a >>= f) = f a := rfl
theorem Except.error_bind' {ε α β} (e : ε) (f : α → Except ε β) :
    (Except.error e >>= f) = Except.error e := rfl
theorem Except.map_ok' {ε α β} (a : α) (f : α → β) :
    (f <$> (Except.ok a : Except ε α)) = Except.ok (f a) := rfl
theorem Except.pure' {ε α} (a : α) : (pure a : Except ε α) = Except.ok a := rfl
theorem Except.map_error' {ε α β} (e : ε) (f : α → β) :
    (f <$> (Except.error e : Except ε α)) = Except.error e := rfl

theorem Mem.rd_wr_same (m : Mem c) (a v : Int) (h : c.inMem a) : (m.wr a v).rd a = v :=
  Mem.rd_wr_eq m v rfl h

/-- Peel one silent step off a run. -/
theorem After.succ {n : Nat} {s : Mem c} {Q : Mem c → Prop}
    (h : match step s with | .next s' none => After n s' Q | _ => False) : After (n + 1) s Q := by
  unfold After exec
  cases hs : step s with
  | next s' e =>
    rw [hs] at h
    cases e with
    | none => simp only [Option.toList, Result.cons_nil]; exact h
    | some _ => exact h.elim
  | halt _ => rw [hs] at h; exact h.elim
  | fault _ _ => rw [hs] at h; exact h.elim

/-! Address normalisation: `p + 1 + 1` becomes `p + 2`, `sp - 1 + 1` becomes `sp`,
so that most address comparisons are syntactic and `omega` is needed only for
genuine aliasing questions. -/
theorem n_add_assoc (a b d : Int) : a + b + d = a + (b + d) := Int.add_assoc a b d
theorem n_sub_add (a b d : Int) : a - b + d = a - (b - d) := by omega
theorem n_add_sub (a b d : Int) : a + b - d = a + (b - d) := by omega
theorem n_sub_sub (a b d : Int) : a - b - d = a - (b + d) := by omega
theorem n_sub_neg (a b : Int) : a - -b = a + b := by omega
theorem n_add_neg (a b : Int) : a + -b = a - b := by omega

/-! The stack and operand accesses of the model, as rewrite rules that apply only
when the access is valid. Symbolic execution uses these instead of unfolding
`pop`/`push`, so it never generates the fault branches. -/
theorem pop_ok (s : Mem c) (h1 : s.rd 1 ≠ 1) (h2 : c.inMem (s.rd 1)) :
    pop s = .ok (s.rd (s.rd 1), s.wr 1 (s.rd 1 + 1)) := by
  unfold pop; rw [if_neg h1, if_pos h2]
theorem push_ok (s : Mem c) (v : Int) (h1 : s.rd 1 - 1 ≠ 1) (h2 : c.inMem (s.rd 1 - 1)) :
    push s v = .ok ((s.wr 1 (s.rd 1 - 1)).wr (s.rd 1 - 1) v) := by
  unfold push; rw [if_neg h1, if_pos h2]
theorem operand_ok (s : Mem c) (h : c.inMem (s.rd 0)) :
    operand s = .ok (s.rd (s.rd 0), s.wr 0 (s.rd 0 + 1)) := by
  unfold operand; rw [if_pos h]
theorem checkFit_ok {v : Int} (h : c.fitsB v = true) : checkFit (c := c) v = .ok v := by
  simp only [checkFit, h, ite_true]

/-! `host` for a known id. Symbolic execution uses these instead of unfolding
`host`, which (under a binder, with the id still symbolic) would expand all
sixteen host operations. -/
theorem host_add (s : Mem c) :
    host 0 s = (fun s => .next s none) <$> binop s (fun a b => checkFit (c := c) (a + b)) := rfl
theorem host_sub (s : Mem c) :
    host 1 s = (fun s => .next s none) <$> binop s (fun a b => checkFit (c := c) (a - b)) := rfl
theorem host_mul (s : Mem c) :
    host 2 s = (fun s => .next s none) <$> binop s (fun a b => checkFit (c := c) (a * b)) := rfl
theorem host_eq (s : Mem c) :
    host 6 s = (fun s => .next s none) <$> binop s (fun a b => .ok (flag (a == b))) := rfl
theorem host_lt (s : Mem c) :
    host 8 s = (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a < b)))) := rfl
theorem host_div (s : Mem c) :
    host 3 s = (fun s => .next s none) <$> binop s (fun a b =>
      if b = 0 then .error .divZero else checkFit (c := c) (a.tdiv b)) := rfl
theorem host_mod (s : Mem c) :
    host 4 s = (fun s => .next s none) <$> binop s (fun a b =>
      if b = 0 then .error .divZero
      else if a = c.minC ∧ b = -1 then .error .overflow
      else .ok (a.tmod b)) := rfl
theorem host_neg (s : Mem c) :
    host 5 s = (do
      let (v, s) ← pop s
      let r ← checkFit (c := c) (-v)
      let s ← push s r
      return .next s none) := rfl
theorem host_ne (s : Mem c) :
    host 7 s = (fun s => .next s none) <$> binop s (fun a b => .ok (flag (a != b))) := rfl
theorem host_gt (s : Mem c) :
    host 9 s = (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a > b)))) := rfl
theorem host_le (s : Mem c) :
    host 10 s = (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a ≤ b)))) := rfl
theorem host_ge (s : Mem c) :
    host 11 s = (fun s => .next s none) <$> binop s (fun a b => .ok (flag (decide (a ≥ b)))) := rfl
theorem host_alloc (s : Mem c) :
    host 12 s = (do
      let (n, s) ← pop s
      let a := s.rd 3
      let hp ← checkFit (c := c) (a + n)
      let s ← push (s.wr 3 hp) a
      return .next s none) := rfl
theorem host_putchar (s : Mem c) :
    host 13 s = (do
      let (v, s) ← pop s
      return .next s (some (.putchar v))) := rfl
theorem host_print (s : Mem c) :
    host 14 s = (do
      let (v, s) ← pop s
      return .next s (some (.print v))) := rfl
theorem host_dump (s : Mem c) :
    host 15 s = (let sp := s.rd 1
      if c.inMem sp then
        .ok (.next s (some (.dump (s.rd 0) sp (s.rd 2) (s.rd 3) (s.rd sp))))
      else .error (.oob sp)) := rfl
/-- Any id outside 0..15 is an unknown host operation. -/
theorem host_bad (s : Mem c) (id : Int) (h : ¬ (0 ≤ id ∧ id ≤ 15)) :
    host id s = .error (.badHost id) := by
  unfold host
  repeat rw [if_neg (by omega)]

/-- Side conditions: first resolve memory reads, then aliasing and ranges by
omega; cell-range (`fits`) goals after unfolding the bounds (needs `c.hN`). -/
macro "s1_rd" : tactic => `(tactic|
  simp (disch := omega) only [Mem.rd_wr_same, Mem.rd_wr_ne, Cfg.fitsB_iff, Cfg.fits,
    Cfg.minC, Cfg.maxC, Cfg.inMem, not_and, Decidable.not_not, ne_eq,
    n_add_assoc, n_sub_add, n_add_sub, n_sub_sub, n_sub_neg, n_add_neg,
    Int.reduceAdd, Int.reduceSub, Int.reduceNeg, Int.add_zero, Int.sub_zero, *])

macro "s1_disch" : tactic => `(tactic| first
  | omega
  | (rw [Cfg.fitsB_iff]; assumption)
  | (s1_rd; done)
  | (s1_rd; omega))

macro "s1_norm" : tactic => `(tactic| try
  simp only [n_add_assoc, n_sub_add, n_add_sub, n_sub_sub, n_sub_neg, n_add_neg,
    Int.reduceAdd, Int.reduceSub, Int.reduceNeg, Int.add_zero, Int.sub_zero] at *)

/-- Execute one instruction of the model symbolically. -/
macro "s1_step" : tactic => `(tactic|
  simp (disch := s1_disch) only [step, exec1, host_add, host_sub, host_mul, host_eq, host_lt,
    host_div, host_mod, host_neg, host_ne, host_gt, host_le, host_ge, host_alloc,
    host_putchar, host_print, host_dump,
    binop, flag,
    pop_ok, push_ok, operand_ok, checkFit_ok,
    Mem.rd_wr_same, Mem.rd_wr_ne, ite_of_pos, ite_of_neg, ite_true, ite_false,
    ↓reduceIte, Except.ok_bind', Except.error_bind', Except.map_ok', Except.map_error', Except.pure',
    n_add_assoc, n_sub_add, n_add_sub, n_sub_sub, n_sub_neg, n_add_neg,
    Int.reduceAdd, Int.reduceSub, Int.reduceNeg, Int.reduceMul, Int.add_zero, Int.sub_zero,
    Int.reduceEq, Int.reduceNe, Int.reduceLT, Int.reduceLE, Int.reduceGT, Int.reduceGE,
    not_true_eq_false, not_false_eq_true, and_true, true_and, and_false, false_and, *])

/-- Run `n` instructions symbolically, then split the postcondition. -/
macro "s1_run" : tactic => `(tactic| (
  repeat (apply After.succ; s1_step)
  apply After.zero
  try simp only [and_assoc]
  repeat' apply And.intro))

/-- Close a postcondition goal: a register/cell value, or a frame. -/
macro "s1_post" : tactic => `(tactic| first
  | (simp (disch := s1_disch) only [Mem.rd_wr_same, Mem.rd_wr_ne, n_add_assoc, n_sub_add,
      n_add_sub, n_sub_sub, Int.reduceAdd, Int.reduceSub, Int.add_zero, Int.sub_zero, *]; done)
  | (simp (disch := s1_disch) only [Mem.rd_wr_same, Mem.rd_wr_ne, n_add_assoc, n_sub_add,
      n_add_sub, n_sub_sub, Int.reduceAdd, Int.reduceSub, Int.add_zero, Int.sub_zero, *]; omega)
  | (intro x hx
     simp only [not_or] at hx
     simp (disch := s1_disch) only [Mem.rd_wr_ne]
     done))

end S1

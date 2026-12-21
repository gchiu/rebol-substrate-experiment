/-
GL-FV2 Phase 1–2: composing runs that end in a fault, the remaining overflow
faults of single operations, and the ABS boundary case.

`FaultsAt n s f`: the run from `s` has faulted with `f` WITHIN n steps (at some step k ≤ n),
with no output before it. It is monotone in n (`FaultsAt.mono`, FaultsExact.lean): it bounds
when the fault happens, and does not state the exact step. The exact step is stated by
`FaultsExactlyAt` (FaultsExact.lean, GL-FV2-R, review finding F3). `After.then_faults` composes a silent run with a faulting one, so a
word's fault behaviour can be proved from contracts like its normal behaviour.
-/
import S1.Cond

namespace S1
variable {c : Cfg}

/-- Faulted with `f` within `n` steps (not: exactly at step `n`; see `FaultsExactlyAt`). -/
def FaultsAt (n : Nat) (s : Mem c) (f : Fault) : Prop := exec n s = .faulted f []

theorem FaultsAt.of_step {s : Mem c} {f : Fault} {e : Option (Mem c)} (h : step s = .fault f e) :
    FaultsAt 1 s f := by
  unfold FaultsAt; simp [exec, h]

theorem After.then_faults {n m : Nat} {s : Mem c} {Q : Mem c → Prop} {f : Fault}
    (h1 : After n s Q) (h2 : ∀ s', Q s' → FaultsAt m s' f) : FaultsAt (n + m) s f := by
  unfold FaultsAt
  unfold After at h1
  rw [exec_add]
  cases hx : exec n s with
  | running s' tr =>
    rw [hx] at h1
    cases tr with
    | nil =>
      have h := h2 s' h1
      unfold FaultsAt at h
      simp only [h, Result.cons, List.nil_append]
    | cons _ _ => exact h1.elim
  | halted _ _ => rw [hx] at h1; exact h1.elim
  | faulted _ _ => rw [hx] at h1; exact h1.elim

/-- A silent run reaches one particular state. -/
theorem After.state {n : Nat} {s : Mem c} {Q : Mem c → Prop} (h : After n s Q) :
    ∃ s', Q s' ∧ After n s (fun t => t = s') := by
  unfold After at h
  cases hx : exec n s with
  | running s' tr =>
    rw [hx] at h
    cases tr with
    | nil => exact ⟨s', h, by unfold After; rw [hx]⟩
    | cons _ _ => exact h.elim
  | halted _ _ => rw [hx] at h; exact h.elim
  | faulted _ _ => rw [hx] at h; exact h.elim

/-- A silent run followed by a run that eventually faults, eventually faults. -/
theorem After.then_faults_ex {n : Nat} {s : Mem c} {Q : Mem c → Prop} {f : Fault}
    (h1 : After n s Q) (h2 : ∀ s', Q s' → ∃ m, FaultsAt m s' f) : ∃ m, FaultsAt m s f := by
  obtain ⟨s', hq, hs⟩ := h1.state
  obtain ⟨m, hm⟩ := h2 s' hq
  exact ⟨n + m, After.then_faults hs (by rintro t rfl; exact hm)⟩

theorem Cfg.fits_zero (c : Cfg) : c.fits 0 := by
  have := c.hN; simp only [Cfg.fits, Cfg.minC, Cfg.maxC]; omega

/-- A two-cell instruction in place, from its two cells. -/
theorem CodeAt.two {s : Mem c} {p a b : Int} (h1 : s.rd p = a) (h2 : s.rd (p + 1) = b) :
    CodeAt s p 0 [a, b] := by
  simp only [CodeAt, Int.add_zero, Int.zero_add]; exact ⟨h1, h2, trivial⟩

/-- Frames with the same footprint compose without growing. -/
theorem Frame.trans_same {s1 s2 s3 : Mem c} {f : Int → Prop}
    (h1 : Frame s1 s2 f) (h2 : Frame s2 s3 f) : Frame s1 s3 f :=
  (h1.trans h2).mono (by intro y hy; rcases hy with hy | hy <;> exact hy)

/-- The most negative cell value is negative. -/
theorem Cfg.minC_neg (c : Cfg) : c.minC < 0 := by
  have := c.hN; simp only [Cfg.minC]; omega

theorem Cfg.fits_of_between {v w : Int} (h0 : 0 ≤ v) (h1 : v ≤ w) (hw : c.fits w) : c.fits v := by
  have := c.minC_neg; simp only [Cfg.fits] at *; omega

/-! ## Overflow faults of SUB, MUL and NEG (ADD is in Primitives) -/

private theorem fitsB_false {v : Int} (h : ¬ c.fits v) : c.fitsB v = false := by
  cases hb : c.fitsB v
  · rfl
  · exact absurd (Cfg.fitsB_iff.mp hb) h

theorem hostSub_overflow (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 1])
    (hb : s.rd sp = b) (ha : s.rd (sp + 1) = a) (hnfit : ¬ c.fits (a - b))
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .overflow none := by
  have hcf : checkFit (c := c) (a - b) = .error .overflow := by
    simp [checkFit, fitsB_false hnfit]
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

theorem hostMul_overflow (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 2])
    (hb : s.rd sp = b) (ha : s.rd (sp + 1) = a) (hnfit : ¬ c.fits (a * b))
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .overflow none := by
  have hcf : checkFit (c := c) (a * b) = .error .overflow := by
    simp [checkFit, fitsB_false hnfit]
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

theorem hostNeg_overflow (s : Mem c) (p sp v : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 5]) (hv : s.rd sp = v)
    (hnfit : ¬ c.fits (-v)) (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    step s = .fault .overflow none := by
  have hcf : checkFit (c := c) (-v) = .error .overflow := by
    simp [checkFit, fitsB_false hnfit]
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

/-! ## DIV, MOD and ALLOC overflow (GL-FV2-R, review Q6 and Q17) -/

/-- DIV faults with `overflow` when the truncated quotient is not representable (C: UB). The
only such case for representable operands is `MIN / -1` (`hostDiv_minNeg1`). -/
theorem hostDiv_overflow (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 3])
    (hb : s.rd sp = b) (ha : s.rd (sp + 1) = a) (hb0 : b ≠ 0) (hnfit : ¬ c.fits (a.tdiv b))
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .overflow none := by
  have hcf : checkFit (c := c) (a.tdiv b) = .error .overflow := by
    simp [checkFit, fitsB_false hnfit]
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

theorem hostDiv_minNeg1 (s : Mem c) (p sp : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 3])
    (hb : s.rd sp = -1) (ha : s.rd (sp + 1) = c.minC)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .overflow none := by
  apply hostDiv_overflow s p sp c.minC (-1) hip hsp hcode hb ha (by decide) _ hp hps hsN
  rw [Int.tdiv_neg, Int.tdiv_one]
  intro h
  simp only [Cfg.fits, Cfg.minC, Cfg.maxC] at h; omega

/-- MOD faults with `overflow` for `MIN % -1` (C: UB, since `MIN / -1` is not representable). -/
theorem hostMod_minNeg1 (s : Mem c) (p sp : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 4])
    (hb : s.rd sp = -1) (ha : s.rd (sp + 1) = c.minC)
    (hp : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 2 ≤ c.N) :
    step s = .fault .overflow none := by
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

/-- ALLOC faults with `overflow` when the new heap pointer `HP + n` is not representable. -/
theorem hostAlloc_overflow (s : Mem c) (p sp n hp : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 [6, 12])
    (hn : s.rd sp = n) (hhp : s.rd 3 = hp) (hnfit : ¬ c.fits (hp + n))
    (hp10 : 10 ≤ p) (hps : p + 2 ≤ sp) (hsN : sp + 1 ≤ c.N) :
    step s = .fault .overflow none := by
  have hcf : checkFit (c := c) (hp + n) = .error .overflow := by
    simp [checkFit, fitsB_false hnfit]
  simp only [CodeAt] at hcode
  s1_norm
  s1_step

/-! ## ABS at the boundary -/

/-- ABS of the most negative cell value: its negation is not representable,
so the fifth step (NEG) faults with overflow. (C: signed overflow, undefined.)
For every other representable `x`, `abs_spec` applies. -/
theorem abs_overflow (s : Mem c) (p sp : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (absCode p))
    (hx : s.rd sp = c.minC)
    (hp : 10 ≤ p) (hps : p + 9 ≤ sp - 2) (hsN : sp + 2 ≤ c.N) :
    FaultsAt (4 + 1) s .overflow := by
  have hN := c.hN
  have hneg := c.minC_neg
  have hnf : ¬ c.fits (-c.minC) := by simp only [Cfg.fits, Cfg.minC, Cfg.maxC]; omega
  have hlt : decide (c.minC < 0) = true := by simp [hneg]
  refine After.then_faults (Q := fun t => t.rd 0 = p + 7 ∧ t.rd 1 = sp ∧ t.rd sp = c.minC ∧
    t.rd (p + 7) = 6 ∧ t.rd (p + 8) = 5) ?_ ?_
  · simp only [absCode, CodeAt] at hcode
    s1_norm
    have hdt : (if decide True = true then (1 : Int) else 0) = 1 := rfl
    s1_run
    all_goals s1_post
  · rintro t ⟨h1, h2, h3, h4, h5⟩
    exact FaultsAt.of_step (hostNeg_overflow t (p + 7) sp _ h1 h2
      (CodeAt.two h4 (by rw [show p + 7 + 1 = p + 8 by omega]; exact h5)) h3 hnf (by omega) (by omega) (by omega))

/-- The boundary exactly: for representable `x`, `-x` is representable unless
`x` is the most negative value. -/
theorem fits_neg_iff {x : Int} (hx : c.fits x) : c.fits (-x) ↔ x ≠ c.minC := by
  simp only [Cfg.fits, Cfg.minC, Cfg.maxC] at *; omega

end S1

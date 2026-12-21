/-
GL-FV2-R: fault theorems with an exact step, a cause and a bound
(DeepSeek review findings F2 and F3, questions 17 and 10).

`FaultsAt n s f` (Faults.lean) is monotone in `n`: it says the run has faulted with `f`
within at most `n` steps, with no output. It does not pin the step (`FaultsAt.mono`).
This file adds `FaultsExactlyAt n s ip f`: the run is silent and still going after exactly
`n` steps, its IP is at `ip` (the faulting instruction, which names the cause), and the next
step, step `n + 1`, faults with `f`. Nothing faults earlier (`FaultsExactlyAt.not_before`).

Results:
* SUM (Loop.lean): for n ≥ 0 whose total does not fit, the fault is the ADD of the first
  iteration whose partial sum does not fit, at an exact step, j < n. For n < 0, the fault is
  the ADD or the SUB of the first iteration that cannot complete, at an exact step, with an
  explicit bound on the iteration.
* SUMSQS (LoopSq.lean): the same with three possible causes: the MUL inside the called SQ, the
  ADD, or the SUB. For n ≥ 0 whose total does not fit, the cause is the MUL or the ADD; for
  n < 0, any of the three, with a bound.

All statements are about the model.
-/
import S1.LoopSq
import S1.Faults

namespace S1
variable {c : Cfg}

/-! ## Exact faults -/

/-- The run is silent and still going after exactly `n` steps, at the instruction at `ip`,
and the next step (step `n + 1`) faults with `f`. -/
def FaultsExactlyAt (n : Nat) (s : Mem c) (ip : Int) (f : Fault) : Prop :=
  After n s fun s' => s'.rd 0 = ip ∧ ∃ e, step s' = .fault f e

theorem FaultsExactlyAt.congr {n m : Nat} {s : Mem c} {ip : Int} {f : Fault}
    (h : FaultsExactlyAt n s ip f) (e : n = m) : FaultsExactlyAt m s ip f := e ▸ h

/-- `FaultsAt` is monotone: it means "faulted within `n` steps". -/
theorem FaultsAt.mono {n m : Nat} {s : Mem c} {f : Fault} (h : FaultsAt n s f) (hnm : n ≤ m) :
    FaultsAt m s f := by
  unfold FaultsAt at *
  obtain ⟨k, rfl⟩ := Nat.exists_eq_add_of_le hnm
  rw [exec_add, h]

/-- An exact fault at step `n + 1` is a fault within `n + 1` steps... -/
theorem FaultsExactlyAt.faultsAt {n : Nat} {s : Mem c} {ip : Int} {f : Fault}
    (h : FaultsExactlyAt n s ip f) : FaultsAt (n + 1) s f :=
  After.then_faults h (fun _ ⟨_, _, he⟩ => FaultsAt.of_step he)

/-- ... and no fault of any kind happens within the first `n` steps. -/
theorem FaultsExactlyAt.not_before {n k : Nat} {s : Mem c} {ip : Int} {f f' : Fault}
    (h : FaultsExactlyAt n s ip f) (hk : k ≤ n) : ¬ FaultsAt k s f' := by
  intro hf
  have h2 := hf.mono hk
  unfold FaultsAt at h2
  unfold FaultsExactlyAt After at h
  rw [h2] at h
  exact h

/-- The first index at which a property fails. -/
theorem exists_first (P : Nat → Prop) (k : Nat) (hk : ¬ P k) :
    ∃ j, j ≤ k ∧ (∀ i, i < j → P i) ∧ ¬ P j := by
  have key : ∀ k m : Nat, m ≤ k → ¬ P m → ∃ j, j ≤ m ∧ (∀ i, i < j → P i) ∧ ¬ P j := by
    intro k
    induction k with
    | zero =>
      intro m hm hpm
      have : m = 0 := by omega
      subst this
      exact ⟨0, Nat.le_refl 0, fun i hi => absurd hi (Nat.not_lt_zero i), hpm⟩
    | succ k ih =>
      intro m hm hpm
      by_cases hall : ∀ i, i < m → P i
      · exact ⟨m, Nat.le_refl m, hall, hpm⟩
      · have : ∃ i, i < m ∧ ¬ P i :=
          Classical.byContradiction fun hn =>
            hall fun i hi => Classical.byContradiction fun hp => hn ⟨i, hi, hp⟩
        obtain ⟨i, hi, hpi⟩ := this
        obtain ⟨j, hj, hj1, hj2⟩ := ih i (by omega) hpi
        exact ⟨j, by omega, hj1, hj2⟩
  exact key k k (Nat.le_refl k) hk

/-! ## The shared loop tail: ADD and SUB faults -/

/-- At the tail's ADD with a sum that does not fit: the very next step faults. -/
theorem tail_add_fault (s : Mem c) (t h lsp rp acc v : Int) (hL : TailLayout c t lsp rp)
    (hip : s.rd 0 = t) (hsp : s.rd 1 = lsp) (hv : s.rd lsp = v) (hacc : s.rd (lsp + 1) = acc)
    (hcode : CodeAt s t 0 (tailCode h)) (hnf : ¬ c.fits (acc + v)) :
    FaultsExactlyAt 0 s t .overflow := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  obtain ⟨c7, -⟩ := tailCode_parts hcode
  exact After.zero ⟨hip, none, hostAdd_overflow s t lsp acc v hip hsp c7 hv hacc hnf
    (by omega) (by omega) (by omega)⟩

/-- The tail's ADD fits but the counter's SUB does not: the SUB faults, 11 steps later. -/
theorem tail_sub_fault (s : Mem c) (t h lsp rp acc v n : Int) (hL : TailLayout c t lsp rp)
    (hip : s.rd 0 = t) (hsp : s.rd 1 = lsp) (hrp : s.rd 2 = rp - 1)
    (hr : s.rd (rp - 1) = n) (hv : s.rd lsp = v) (hacc : s.rd (lsp + 1) = acc)
    (hcode : CodeAt s t 0 (tailCode h)) (hfit : c.fits (acc + v)) (hnf : ¬ c.fits (n - 1)) :
    FaultsExactlyAt (1 + (9 + 1)) s (t + 18) .overflow := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  refine After.mono (tail_mid s t h lsp rp acc v n hL hip hsp hrp hr hv hacc hcode hfit) ?_
  intro s1 ⟨b1, b2, _, b4, b5, _, b7, _⟩
  obtain ⟨-, -, -, c10, -⟩ := tailCode_parts b7
  exact ⟨b1, none, hostSub_overflow s1 (t + 18) (lsp - 1) n 1 b1 b2 c10 b4
    (by rw [show lsp - 1 + 1 = lsp by omega]; exact b5) hnf (by omega) (by omega) (by omega)⟩

/-! ## SUM -/

/-- SUM's accumulator after `j` iterations from accumulator `a` and counter `n`. -/
def sumAcc (a n : Int) : Nat → Int
  | 0 => a
  | j + 1 => sumAcc a n j + (n - j)

theorem sumAcc_shift (a n : Int) (j : Nat) : sumAcc (a + n) (n - 1) j = sumAcc a n (j + 1) := by
  induction j with
  | zero => simp [sumAcc]
  | succ j ih =>
    simp only [sumAcc] at *
    rw [ih]
    push_cast
    omega

theorem sumAcc_closed (a n : Int) (j : Nat) : 2 * sumAcc a n j = 2 * a + j * (2 * n - j + 1) := by
  induction j with
  | zero => simp [sumAcc]
  | succ j ih =>
    simp only [sumAcc]
    push_cast
    grind

theorem sumAcc_tri (n : Nat) : sumAcc 0 n n = tri n := by
  have h1 := sumAcc_closed 0 n n
  have h2 := tri_closed n
  have : 2 * sumAcc 0 (n : Int) n = 2 * tri n := by
    rw [h1, h2]
    grind
  omega

/-- With a negative counter every iteration lowers the accumulator by at least 1. -/
theorem sumAcc_neg (a n : Int) (hn : n < 0) (j : Nat) : sumAcc a n j ≤ a - j := by
  induction j with
  | zero => simp [sumAcc]
  | succ j ih => simp only [sumAcc]; push_cast; omega

/-- Iteration `i` (counted from 0) of SUM's loop, from accumulator `a` and counter `n`,
completes: its counter is not 0, and its ADD and SUB results fit. -/
def SumIterOk (c : Cfg) (a n : Int) (i : Nat) : Prop :=
  n - i ≠ 0 ∧ c.fits (sumAcc a n (i + 1)) ∧ c.fits (n - i - 1)

/-- One iteration whose ADD overflows: the ADD at p+32 faults at step 13. -/
theorem sum_add_fault (s : Mem c) (p lsp rp acc n : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc n) (hn : n ≠ 0) (hnf : ¬ c.fits (acc + n)) :
    FaultsExactlyAt ((1 + (1 + (1 + 9))) + 0) s (p + 32) .overflow := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  have hT : TailLayout c (p + 32) lsp rp := ⟨by omega, by omega, hsr, hrN⟩
  refine After.seq (sum_pre s p lsp rp acc n hL hh hn) ?_
  intro s1 ⟨a1, a2, _, _, a5, a6, a7, _⟩
  obtain ⟨-, -, -, -, -, -, ct, -⟩ := sumCode_parts a7
  exact tail_add_fault s1 (p + 32) (p + 14) lsp rp acc n hT a1 a2 a5 a6 ct hnf

/-- One iteration whose ADD fits but whose SUB does not: the SUB at p+50 faults at step 24. -/
theorem sum_sub_fault (s : Mem c) (p lsp rp acc n : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc n) (hn : n ≠ 0) (hfa : c.fits (acc + n))
    (hnf : ¬ c.fits (n - 1)) :
    FaultsExactlyAt ((1 + (1 + (1 + 9))) + (1 + (9 + 1))) s (p + 50) .overflow := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  have hT : TailLayout c (p + 32) lsp rp := ⟨by omega, by omega, hsr, hrN⟩
  refine After.seq (sum_pre s p lsp rp acc n hL hh hn) ?_
  intro s1 ⟨a1, a2, a3, a4, a5, a6, a7, _⟩
  obtain ⟨-, -, -, -, -, -, ct, -⟩ := sumCode_parts a7
  have h := tail_sub_fault s1 (p + 32) (p + 14) lsp rp acc n n hT a1 a2 a3 a4 a5 a6 ct hfa hnf
  rwa [show p + 32 + 18 = p + 50 by omega] at h

/-- **SUM's loop, exact fault.** If iterations 0 .. j-1 complete and iteration j runs
(counter ≠ 0), then iteration j's ADD faults at step 27j + 13 when its sum does not fit,
and otherwise its SUB faults at step 27j + 24 when the new counter does not fit. -/
theorem sum_loop_fault (p lsp rp : Int) (hL : SumLayout c p lsp rp) (j : Nat) :
    ∀ (s : Mem c) (a n : Int), SumHead p lsp rp s a n →
      (∀ i, i < j → SumIterOk c a n i) → n - j ≠ 0 →
      (¬ c.fits (sumAcc a n (j + 1)) → FaultsExactlyAt (27 * j + 12) s (p + 32) .overflow) ∧
      (c.fits (sumAcc a n (j + 1)) → ¬ c.fits (n - j - 1) →
        FaultsExactlyAt (27 * j + 23) s (p + 50) .overflow) := by
  induction j with
  | zero =>
    intro s a n hh _ hn0
    have hn : n ≠ 0 := by simpa using hn0
    refine ⟨fun hnf => ?_, fun hfa hnf => ?_⟩
    · exact (sum_add_fault s p lsp rp a n hL hh hn (by simpa [sumAcc] using hnf)).congr
        (by omega)
    · exact (sum_sub_fault s p lsp rp a n hL hh hn (by simpa [sumAcc] using hfa)
        (by simpa using hnf)).congr (by omega)
  | succ j ih =>
    intro s a n hh hok hn0
    obtain ⟨h0, h1, h2⟩ := hok 0 (by omega)
    have hb := sum_body s p lsp rp a n hL hh (by simpa using h0) (by simpa [sumAcc] using h1)
      (by simpa using h2)
    have hok' : ∀ i, i < j → SumIterOk c (a + n) (n - 1) i := by
      intro i hi
      obtain ⟨k0, k1, k2⟩ := hok (i + 1) (by omega)
      refine ⟨by push_cast at k0; omega, by rw [sumAcc_shift]; exact k1, ?_⟩
      rwa [show n - 1 - (i : Int) - 1 = n - ((i + 1 : Nat) : Int) - 1 by push_cast; omega]
    have hn0' : n - 1 - (j : Int) ≠ 0 := by push_cast at hn0; omega
    refine ⟨fun hnf => ?_, fun hfa hnf => ?_⟩
    · exact FaultsExactlyAt.congr (n := 27 + (27 * j + 12)) (After.seq hb fun s1 ⟨hh1, _⟩ =>
        (ih s1 (a + n) (n - 1) hh1 hok' hn0').1 (by rwa [sumAcc_shift])) (by omega)
    · have hnf' : ¬ c.fits (n - 1 - (j : Int) - 1) := by
        rwa [show n - 1 - (j : Int) - 1 = n - ((j + 1 : Nat) : Int) - 1 by push_cast; omega]
      exact FaultsExactlyAt.congr (n := 27 + (27 * j + 23)) (After.seq hb fun s1 ⟨hh1, _⟩ =>
        (ih s1 (a + n) (n - 1) hh1 hok' hn0').2 (by rwa [sumAcc_shift]) hnf') (by omega)

/-- **SUM, n ≥ 0, total not representable: exact cause and step.** The fault is the ADD
(at p+32) of iteration j, the first iteration whose partial sum 1·n + … does not fit: all
partial sums up to the j-th fit, the (j+1)-th does not. It happens at step 9 + 27j + 13,
with j < n, and nothing faults before it. -/
theorem sum_overflow_exact (s : Mem c) (p sp rp : Int) (n : Nat)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumCode p)) (hn : s.rd sp = n) (hnf : ¬ c.fits (tri n))
    (hp : 10 ≤ p) (hps : p + 58 ≤ sp - 4) (hsr : sp + 2 ≤ rp) (hrN : rp ≤ c.N) :
    ∃ j : Nat, j < n ∧ (∀ i, i ≤ j → c.fits (sumAcc 0 n i)) ∧ ¬ c.fits (sumAcc 0 n (j + 1)) ∧
      FaultsExactlyAt ((1 + 8) + (27 * j + 12)) s (p + 32) .overflow := by
  have hL : SumLayout c p (sp - 1) rp := ⟨hp, by omega, by omega, hrN⟩
  have hn1 : 1 ≤ n := by
    rcases Nat.eq_zero_or_pos n with h | h
    · subst h; exact absurd c.fits_zero (by simpa [tri] using hnf)
    · exact h
  -- the last iteration cannot complete, since its partial sum is the total
  have hlast : ¬ SumIterOk c 0 n (n - 1) := by
    intro ⟨_, h1, _⟩
    rw [show n - 1 + 1 = n by omega, sumAcc_tri] at h1
    exact hnf h1
  obtain ⟨j, hjk, hok, hnok⟩ := exists_first (SumIterOk c 0 n) (n - 1) hlast
  have hjn : j < n := by omega
  -- the counter stays non-negative, so the SUB always fits: the cause is the ADD
  have hadd : ¬ c.fits (sumAcc 0 n (j + 1)) := by
    intro hfa
    have hfn : c.fits (n : Int) := by
      rcases Nat.eq_zero_or_pos j with h | h
      · subst h; simpa [sumAcc] using hfa
      · obtain ⟨_, h1, _⟩ := hok 0 h; simpa [sumAcc] using h1
    exact hnok ⟨by omega, hfa, Cfg.fits_of_between (by omega) (by omega) hfn⟩
  have hfits : ∀ i, i ≤ j → c.fits (sumAcc 0 n i) := by
    intro i hi
    rcases Nat.eq_zero_or_pos i with h | h
    · subst h; simpa [sumAcc] using c.fits_zero
    · obtain ⟨_, h1, _⟩ := hok (i - 1) (by omega)
      rwa [show i - 1 + 1 = i by omega] at h1
  refine ⟨j, hjn, hfits, hadd, ?_⟩
  exact After.seq (sum_init s p sp rp n hip hsp hrp hcode hn hL) fun s1 ⟨hh1, _⟩ =>
    (sum_loop_fault p (sp - 1) rp hL j s1 0 n hh1 hok (by omega)).1 hadd

/-- **SUM, n < 0: exact cause, step and bound.** Iteration j is the first that cannot
complete. Either its ADD (at p+32) overflows, at step 9 + 27j + 13, or its ADD fits and its
SUB (at p+50) overflows, at step 9 + 27j + 24. Each iteration lowers the accumulator by at
least 1, so j ≤ −minC: the fault happens within 9 + 27·(−minC) + 24 steps. -/
theorem sum_neg_exact (s : Mem c) (p sp rp n : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumCode p)) (hn : s.rd sp = n) (hneg : n < 0)
    (hp : 10 ≤ p) (hps : p + 58 ≤ sp - 4) (hsr : sp + 2 ≤ rp) (hrN : rp ≤ c.N) :
    ∃ j : Nat, (j : Int) ≤ -c.minC ∧ (∀ i, i < j → SumIterOk c 0 n i) ∧
      ((¬ c.fits (sumAcc 0 n (j + 1)) ∧
          FaultsExactlyAt ((1 + 8) + (27 * j + 12)) s (p + 32) .overflow) ∨
       (c.fits (sumAcc 0 n (j + 1)) ∧ ¬ c.fits (n - j - 1) ∧
          FaultsExactlyAt ((1 + 8) + (27 * j + 23)) s (p + 50) .overflow)) := by
  have hL : SumLayout c p (sp - 1) rp := ⟨hp, by omega, by omega, hrN⟩
  have hm := c.minC_neg
  have ht := Int.toNat_of_nonneg (show 0 ≤ -c.minC by omega)
  have hK : ¬ SumIterOk c 0 n (-c.minC).toNat := by
    intro h
    obtain ⟨_, h1, _⟩ := h
    have := sumAcc_neg 0 n hneg ((-c.minC).toNat + 1)
    simp only [Cfg.fits] at h1
    push_cast at this
    omega
  obtain ⟨j, hjk, hok, hnok⟩ := exists_first (SumIterOk c 0 n) _ hK
  have hjb : (j : Int) ≤ -c.minC := by omega
  have hn0 : n - (j : Int) ≠ 0 := by omega
  refine ⟨j, hjb, hok, ?_⟩
  by_cases hfa : c.fits (sumAcc 0 n (j + 1))
  · have hsub : ¬ c.fits (n - j - 1) := fun hf => hnok ⟨hn0, hfa, hf⟩
    exact Or.inr ⟨hfa, hsub, After.seq (sum_init s p sp rp n hip hsp hrp hcode hn hL)
      fun s1 ⟨hh1, _⟩ => (sum_loop_fault p (sp - 1) rp hL j s1 0 n hh1 hok hn0).2 hfa hsub⟩
  · exact Or.inl ⟨hfa, After.seq (sum_init s p sp rp n hip hsp hrp hcode hn hL)
      fun s1 ⟨hh1, _⟩ => (sum_loop_fault p (sp - 1) rp hL j s1 0 n hh1 hok hn0).1 hfa⟩

/-! ## SUMSQS: the loop that calls SQ -/

/-- SUMSQS's accumulator after `j` iterations from accumulator `a` and counter `n`. -/
def sqAcc (a n : Int) : Nat → Int
  | 0 => a
  | j + 1 => sqAcc a n j + (n - j) * (n - j)

theorem sqAcc_shift (a n : Int) (j : Nat) :
    sqAcc (a + n * n) (n - 1) j = sqAcc a n (j + 1) := by
  induction j with
  | zero => simp [sqAcc]
  | succ j ih =>
    simp only [sqAcc] at *
    rw [ih]
    push_cast
    rw [show n - 1 - (j : Int) = n - ((j : Int) + 1) by omega]

theorem sqAcc_add (a n : Int) (j : Nat) : sqAcc a n j = a + sqAcc 0 n j := by
  induction j with
  | zero => simp [sqAcc]
  | succ j ih => simp only [sqAcc]; rw [ih, Int.add_assoc]

theorem sqAcc_sqsum (n : Nat) : sqAcc 0 n n = sqsum n := by
  induction n with
  | zero => rfl
  | succ k ih =>
    have h := sqAcc_shift 0 ((k : Int) + 1) k
    rw [show ((k : Int) + 1) - 1 = k by omega, sqAcc_add, ih, Int.zero_add] at h
    push_cast
    rw [← h]
    simp only [sqsum]

theorem one_le_mul_self_of_neg {x : Int} (hx : x ≤ -1) : 1 ≤ x * x := by
  have h1 : (1 : Int) ≤ -x := by omega
  have h := Int.mul_le_mul h1 h1 (by omega) (by omega)
  rw [Int.neg_mul_neg] at h
  simpa using h

/-- With a negative counter every iteration raises the accumulator by at least 1. -/
theorem sqAcc_neg (a n : Int) (hn : n < 0) (j : Nat) : a + j ≤ sqAcc a n j := by
  induction j with
  | zero => simp [sqAcc]
  | succ j ih =>
    simp only [sqAcc]
    have := one_le_mul_self_of_neg (x := n - j) (by omega)
    push_cast
    omega

/-- Iteration `i` of SUMSQS's loop, from accumulator `a` and counter `n`, completes: its
counter is not 0, and the MUL (inside SQ), the ADD and the SUB results all fit. -/
def SqIterOk (c : Cfg) (a n : Int) (i : Nat) : Prop :=
  n - i ≠ 0 ∧ c.fits ((n - i) * (n - i)) ∧ c.fits (sqAcc a n (i + 1)) ∧ c.fits (n - i - 1)

/-- One iteration whose square does not fit: DUP, 0BRANCH, DUP, CALL, then SQ's DUP; the MUL
at q+1, inside SQ, faults at step 18. -/
theorem sq_mul_fault (s : Mem c) (p q lsp rp acc n : Int) (hL : SqLayout c p q lsp rp)
    (hh : SqHead p q lsp rp s acc n) (hn : n ≠ 0) (hnf : ¬ c.fits (n * n)) :
    FaultsExactlyAt (1 + (1 + (1 + ((1 + (9 + 3)) + (1 + 0))))) s (q + 1) .overflow := by
  have hL' := hL
  obtain ⟨hp, hpq, hqs, hsr, hrN⟩ := hL'
  obtain ⟨hip, hsp, hrp, hn', hacc, hcode, hsq⟩ := hh
  obtain ⟨-, -, c3, c4, c5, c6, -, -, -, -⟩ := sqLoopCode_parts hcode
  have hsql : (sqCode.length : Int) = 20 := rfl
  refine After.seq (dup_spec s (p + 14) lsp n hip hsp c3 hn' (by omega) (by omega)
    (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1n, e1n', f1⟩
  have g1 : Frame s s1 (sqBodyFp lsp rp) := f1.mono (by intro y hy; simp only [sqBodyFp]; omega)
  refine After.seq (zbranch_not_taken_spec s1 (p + 15) (lsp - 1) (p + 90) n
    (by rw [e1ip]; omega) e1sp (sq_keep hL g1 c4 (by omega) (by simp; omega)) e1n hn
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := sqBodyFp_gl g1 f2 (by intro y hy; simp only [sqBodyFp]; omega)
  refine After.seq (dup_spec s2 (p + 17) lsp n (by rw [e2ip]; omega) (by rw [e2sp]; omega)
    (sq_keep hL g2 c5 (by omega) (by simp; omega))
    (by rw [f2 _ (by omega)]; exact e1n') (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, e3n, _, f3⟩
  have g3 := sqBodyFp_gl g2 f3 (by intro y hy; simp only [sqBodyFp]; omega)
  -- CALL SQ: control reaches q with n on top of the data stack
  refine After.seq (call_spec s3 (p + 18) (lsp - 1) rp q (by rw [e3ip]; omega) e3sp
    (by rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hrp)
    (sq_keep hL g3 c6 (by omega) (by rw [callCode_length]; omega))
    (by omega) (by omega) (by omega) hrN) ?_
  intro s4 ⟨e4ip, e4sp, _, _, f4⟩
  have hsq4 : CodeAt s4 q 0 sqCode :=
    CodeAt.keep f4 (sq_keep hL g3 hsq (by omega) (by rw [hsql]; omega))
      (by intro k _ hk; rw [hsql] at hk; omega)
  have e4n : s4.rd (lsp - 1) = n := by rw [f4 _ (by omega)]; exact e3n
  have hc : CodeAt s4 q 0 ([1] ++ [6, 2] ++ exitCode) := hsq4
  simp only [CodeAt.append, List.length_cons, List.length_nil, Nat.reduceAdd,
    Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨⟨hd, hm⟩, -⟩ := hc
  -- SQ's DUP, then its MUL faults
  refine After.seq (dup_spec s4 q (lsp - 1) n e4ip e4sp hd e4n (by omega) (by omega)
    (by omega)) ?_
  intro s5 ⟨e5ip, e5sp, e5n, e5n', f5⟩
  refine After.zero ⟨e5ip, none, hostMul_overflow s5 (q + 1) (lsp - 2) n n e5ip
    (by rw [e5sp]; omega)
    (CodeAt.keep f5 hm.rebase (by intro k _ hk; simp at hk; omega))
    (by rw [show lsp - 2 = lsp - 1 - 1 by omega]; exact e5n)
    (by rw [show lsp - 2 + 1 = lsp - 1 by omega]; exact e5n') hnf
    (by omega) (by omega) (by omega)⟩

/-- One iteration whose square fits but whose ADD does not: the ADD at p+65 faults at step 47. -/
theorem sq_add_fault (s : Mem c) (p q lsp rp acc n : Int) (hL : SqLayout c p q lsp rp)
    (hh : SqHead p q lsp rp s acc n) (hn : n ≠ 0) (hfit : c.fits (n * n))
    (hnf : ¬ c.fits (acc + n * n)) :
    FaultsExactlyAt ((1 + (1 + (1 + ((13 + 13) + (8 + 9))))) + 0) s (p + 65) .overflow := by
  have hL' := hL
  obtain ⟨hp, hpq, hqs, hsr, hrN⟩ := hL'
  have hT : TailLayout c (p + 65) lsp rp := ⟨by omega, by omega, hsr, hrN⟩
  refine After.seq (sq_pre s p q lsp rp acc n hL hh hn hfit) ?_
  intro s1 ⟨a1, a2, _, _, a5, a6, a7, _, _⟩
  obtain ⟨-, -, -, -, -, -, -, -, ct, -⟩ := sqLoopCode_parts a7
  exact tail_add_fault s1 (p + 65) (p + 14) lsp rp acc (n * n) hT a1 a2 a5 a6 ct hnf

/-- One iteration whose MUL and ADD fit but whose SUB does not: the SUB at p+83 faults at
step 58. -/
theorem sq_sub_fault (s : Mem c) (p q lsp rp acc n : Int) (hL : SqLayout c p q lsp rp)
    (hh : SqHead p q lsp rp s acc n) (hn : n ≠ 0) (hfit : c.fits (n * n))
    (hfa : c.fits (acc + n * n)) (hnf : ¬ c.fits (n - 1)) :
    FaultsExactlyAt ((1 + (1 + (1 + ((13 + 13) + (8 + 9))))) + (1 + (9 + 1))) s (p + 83)
      .overflow := by
  have hL' := hL
  obtain ⟨hp, hpq, hqs, hsr, hrN⟩ := hL'
  have hT : TailLayout c (p + 65) lsp rp := ⟨by omega, by omega, hsr, hrN⟩
  refine After.seq (sq_pre s p q lsp rp acc n hL hh hn hfit) ?_
  intro s1 ⟨a1, a2, a3, a4, a5, a6, a7, _, _⟩
  obtain ⟨-, -, -, -, -, -, -, -, ct, -⟩ := sqLoopCode_parts a7
  have h := tail_sub_fault s1 (p + 65) (p + 14) lsp rp acc (n * n) n hT a1 a2 a3 a4 a5 a6 ct
    hfa hnf
  rwa [show p + 65 + 18 = p + 83 by omega] at h

/-- **SUMSQS's loop, exact fault.** If iterations 0 .. j-1 complete and iteration j runs,
then iteration j faults at the first operation that does not fit: the MUL inside SQ (step
61j + 18), the ADD (step 61j + 47) or the SUB (step 61j + 58). -/
theorem sq_loop_fault (p q lsp rp : Int) (hL : SqLayout c p q lsp rp) (j : Nat) :
    ∀ (s : Mem c) (a n : Int), SqHead p q lsp rp s a n →
      (∀ i, i < j → SqIterOk c a n i) → n - j ≠ 0 →
      (¬ c.fits ((n - j) * (n - j)) → FaultsExactlyAt (61 * j + 17) s (q + 1) .overflow) ∧
      (c.fits ((n - j) * (n - j)) → ¬ c.fits (sqAcc a n (j + 1)) →
        FaultsExactlyAt (61 * j + 46) s (p + 65) .overflow) ∧
      (c.fits ((n - j) * (n - j)) → c.fits (sqAcc a n (j + 1)) → ¬ c.fits (n - j - 1) →
        FaultsExactlyAt (61 * j + 57) s (p + 83) .overflow) := by
  induction j with
  | zero =>
    intro s a n hh _ hn0
    have hn : n ≠ 0 := by simpa using hn0
    refine ⟨fun hnf => ?_, fun hfit hnf => ?_, fun hfit hfa hnf => ?_⟩
    · exact (sq_mul_fault s p q lsp rp a n hL hh hn (by simpa using hnf)).congr (by omega)
    · exact (sq_add_fault s p q lsp rp a n hL hh hn (by simpa using hfit)
        (by simpa [sqAcc] using hnf)).congr (by omega)
    · exact (sq_sub_fault s p q lsp rp a n hL hh hn (by simpa using hfit)
        (by simpa [sqAcc] using hfa) (by simpa using hnf)).congr (by omega)
  | succ j ih =>
    intro s a n hh hok hn0
    obtain ⟨h0, hm, h1, h2⟩ := hok 0 (by omega)
    have hb := sq_body s p q lsp rp a n hL hh (by simpa using h0) (by simpa using hm)
      (by simpa [sqAcc] using h1) (by simpa using h2)
    have e1 : n - 1 - (j : Int) = n - ((j + 1 : Nat) : Int) := by push_cast; omega
    have hok' : ∀ i, i < j → SqIterOk c (a + n * n) (n - 1) i := by
      intro i hi
      obtain ⟨k0, km, k1, k2⟩ := hok (i + 1) (by omega)
      have ei : n - 1 - (i : Int) = n - ((i + 1 : Nat) : Int) := by push_cast; omega
      refine ⟨by rw [ei]; exact k0, by rw [ei]; exact km, by rw [sqAcc_shift]; exact k1, ?_⟩
      rw [ei]; exact k2
    have hn0' : n - 1 - (j : Int) ≠ 0 := by rw [e1]; exact hn0
    have IH := fun s1 (hh1 : SqHead p q lsp rp s1 (a + n * n) (n - 1)) =>
      ih s1 (a + n * n) (n - 1) hh1 hok' hn0'
    refine ⟨fun hnf => ?_, fun hfit hnf => ?_, fun hfit hfa hnf => ?_⟩
    · exact FaultsExactlyAt.congr (n := 61 + (61 * j + 17)) (After.seq hb fun s1 ⟨hh1, _⟩ =>
        (IH s1 hh1).1 (by rw [e1]; exact hnf)) (by omega)
    · exact FaultsExactlyAt.congr (n := 61 + (61 * j + 46)) (After.seq hb fun s1 ⟨hh1, _⟩ =>
        (IH s1 hh1).2.1 (by rw [e1]; exact hfit) (by rwa [sqAcc_shift])) (by omega)
    · exact FaultsExactlyAt.congr (n := 61 + (61 * j + 57)) (After.seq hb fun s1 ⟨hh1, _⟩ =>
        (IH s1 hh1).2.2 (by rw [e1]; exact hfit) (by rwa [sqAcc_shift])
          (by rw [e1]; exact hnf)) (by omega)

/-- SUMSQS's LIT 0, SWAP: from the word's entry to the loop head with acc = 0. -/
theorem sqs_init (s : Mem c) (p q sp rp n : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sqLoopCode p q)) (hsq : CodeAt s q 0 sqCode) (hn : s.rd sp = n)
    (hp : 10 ≤ p) (hpq : p + 91 ≤ q) (hqs : q + 20 ≤ sp - 5) (hsr : sp + 2 ≤ rp)
    (hrN : rp ≤ c.N) :
    After (1 + 8) s fun s' => SqHead p q (sp - 1) rp s' 0 n := by
  have hsql : (sqCode.length : Int) = 20 := rfl
  obtain ⟨c1, c2, -⟩ := sqLoopCode_parts hcode
  refine After.seq (lit_spec s p sp 0 hip hsp c1 hp (by omega) (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1z, f1⟩
  have k1 : ∀ {r : Int} {xs : List Int}, CodeAt s r 0 xs → 10 ≤ r → r + xs.length ≤ sp - 5 →
      CodeAt s1 r 0 xs := fun hc h1 h2 => CodeAt.keep f1 hc (by intro k _ _; omega)
  refine After.mono (swap_spec s1 (p + 2) (sp - 1) n 0 e1ip e1sp
    (k1 c2 (by omega) (by rw [swapCode_length]; omega)) e1z
    (by rw [show sp - 1 + 1 = sp by omega, f1 _ (by omega)]; exact hn)
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, e2n, e2z, f2⟩
  exact ⟨by rw [e2ip]; omega, e2sp, by rw [f2 _ (by omega), f1 _ (by omega)]; exact hrp, e2n,
    by rw [show sp - 1 + 1 = sp by omega] at e2z ⊢; exact e2z,
    CodeAt.keep f2 (k1 hcode hp (by rw [sqLoopCode_length]; omega))
      (by intro k _ hk; rw [sqLoopCode_length] at hk; omega),
    CodeAt.keep f2 (k1 hsq (by omega) (by rw [hsql]; omega))
      (by intro k _ hk; rw [hsql] at hk; omega)⟩

/-- **SUMSQS, n ≥ 0, total not representable: exact cause and step.** Iteration j < n is the
first that cannot complete; its MUL (inside SQ, at q+1) or its ADD (at p+65) overflows, at
step 9 + 61j + 18 or 9 + 61j + 47. The counter stays non-negative, so the SUB never does. -/
theorem sumsqs_overflow_exact (s : Mem c) (p q sp rp : Int) (n : Nat)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sqLoopCode p q)) (hsq : CodeAt s q 0 sqCode)
    (hn : s.rd sp = n) (hnf : ¬ c.fits (sqsum n))
    (hp : 10 ≤ p) (hpq : p + 91 ≤ q) (hqs : q + 20 ≤ sp - 5) (hsr : sp + 2 ≤ rp)
    (hrN : rp ≤ c.N) :
    ∃ j : Nat, j < n ∧ (∀ i, i < j → SqIterOk c 0 n i) ∧
      ((¬ c.fits ((n - j) * (n - j)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 17)) s (q + 1) .overflow) ∨
       (c.fits ((n - j) * (n - j)) ∧ ¬ c.fits (sqAcc 0 n (j + 1)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 46)) s (p + 65) .overflow)) := by
  have hL : SqLayout c p q (sp - 1) rp := ⟨hp, hpq, by omega, by omega, hrN⟩
  have hn1 : 1 ≤ n := by
    rcases Nat.eq_zero_or_pos n with h | h
    · subst h; exact absurd c.fits_zero (by simpa [sqsum] using hnf)
    · exact h
  have hlast : ¬ SqIterOk c 0 n (n - 1) := by
    intro h
    obtain ⟨_, _, h1, _⟩ := h
    rw [show n - 1 + 1 = n by omega, sqAcc_sqsum] at h1
    exact hnf h1
  obtain ⟨j, hjk, hok, hnok⟩ := exists_first (SqIterOk c 0 n) (n - 1) hlast
  have hjn : j < n := by omega
  have hn0 : (n : Int) - j ≠ 0 := by omega
  have hloop := fun s1 (hh1 : SqHead p q (sp - 1) rp s1 0 n) =>
    sq_loop_fault p q (sp - 1) rp hL j s1 0 n hh1 hok hn0
  refine ⟨j, hjn, hok, ?_⟩
  by_cases hm : c.fits (((n : Int) - j) * ((n : Int) - j))
  · -- the SUB cannot be the cause: the counter stays within 0 .. n, and n fits
    have hadd : ¬ c.fits (sqAcc 0 n (j + 1)) := by
      intro hfa
      have hfn : c.fits ((n : Int) * n) := by
        rcases Nat.eq_zero_or_pos j with h | h
        · subst h; simpa using hm
        · obtain ⟨_, h1, _, _⟩ := hok 0 h; simpa using h1
      have hnn : (n : Int) * 1 ≤ n * n :=
        Int.mul_le_mul_of_nonneg_left (by omega) (by omega)
      exact hnok ⟨hn0, hm, hfa, Cfg.fits_of_between (by omega) (by omega) hfn⟩
    exact Or.inr ⟨hm, hadd, After.seq (sqs_init s p q sp rp n hip hsp hrp hcode hsq hn hp hpq
      hqs hsr hrN) fun s1 hh1 => (hloop s1 hh1).2.1 hm hadd⟩
  · exact Or.inl ⟨hm, After.seq (sqs_init s p q sp rp n hip hsp hrp hcode hsq hn hp hpq hqs
      hsr hrN) fun s1 hh1 => (hloop s1 hh1).1 hm⟩

/-- **SUMSQS, n < 0: exact cause, step and bound.** Iteration j is the first that cannot
complete. Its MUL (inside SQ, at q+1), ADD (at p+65) or SUB (at p+83) overflows, at step
9 + 61j + 18, 9 + 61j + 47 or 9 + 61j + 58. Each iteration raises the accumulator by at least
1, so j ≤ maxC. -/
theorem sumsqs_neg_exact (s : Mem c) (p q sp rp n : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sqLoopCode p q)) (hsq : CodeAt s q 0 sqCode)
    (hn : s.rd sp = n) (hneg : n < 0)
    (hp : 10 ≤ p) (hpq : p + 91 ≤ q) (hqs : q + 20 ≤ sp - 5) (hsr : sp + 2 ≤ rp)
    (hrN : rp ≤ c.N) :
    ∃ j : Nat, (j : Int) ≤ c.maxC ∧ (∀ i, i < j → SqIterOk c 0 n i) ∧
      ((¬ c.fits ((n - j) * (n - j)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 17)) s (q + 1) .overflow) ∨
       (c.fits ((n - j) * (n - j)) ∧ ¬ c.fits (sqAcc 0 n (j + 1)) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 46)) s (p + 65) .overflow) ∨
       (c.fits ((n - j) * (n - j)) ∧ c.fits (sqAcc 0 n (j + 1)) ∧ ¬ c.fits (n - j - 1) ∧
          FaultsExactlyAt ((1 + 8) + (61 * j + 57)) s (p + 83) .overflow)) := by
  have hL : SqLayout c p q (sp - 1) rp := ⟨hp, hpq, by omega, by omega, hrN⟩
  have hmx : 0 ≤ c.maxC := by
    have := c.minC_neg
    simp only [Cfg.maxC, Cfg.minC] at *
    omega
  have ht := Int.toNat_of_nonneg hmx
  have hK : ¬ SqIterOk c 0 n c.maxC.toNat := by
    intro h
    obtain ⟨_, _, h1, _⟩ := h
    have := sqAcc_neg 0 n hneg (c.maxC.toNat + 1)
    simp only [Cfg.fits] at h1
    push_cast at this
    omega
  obtain ⟨j, hjk, hok, hnok⟩ := exists_first (SqIterOk c 0 n) _ hK
  have hjb : (j : Int) ≤ c.maxC := by omega
  have hn0 : n - (j : Int) ≠ 0 := by omega
  have init := sqs_init s p q sp rp n hip hsp hrp hcode hsq hn hp hpq hqs hsr hrN
  have hloop := fun s1 (hh1 : SqHead p q (sp - 1) rp s1 0 n) =>
    sq_loop_fault p q (sp - 1) rp hL j s1 0 n hh1 hok hn0
  refine ⟨j, hjb, hok, ?_⟩
  by_cases hm : c.fits ((n - j) * (n - j))
  · by_cases hfa : c.fits (sqAcc 0 n (j + 1))
    · have hsub : ¬ c.fits (n - j - 1) := fun hf => hnok ⟨hn0, hm, hfa, hf⟩
      exact Or.inr (Or.inr ⟨hm, hfa, hsub,
        After.seq init fun s1 hh1 => (hloop s1 hh1).2.2 hm hfa hsub⟩)
    · exact Or.inr (Or.inl ⟨hm, hfa, After.seq init fun s1 hh1 => (hloop s1 hh1).2.1 hm hfa⟩)
  · exact Or.inl ⟨hm, After.seq init fun s1 hh1 => (hloop s1 hh1).1 hm⟩

end S1

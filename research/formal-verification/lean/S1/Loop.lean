/-
GL-FV2 Phase 2: a loop. SUM ( n -- 1 + 2 + ... + n ).

  p+0   LIT 0  SWAP                 ( 0 n )           acc under n
  p+14  L: DUP 0BRANCH E            exit when n = 0
  p+17  DUP >R ADD R>               ( acc+n n )
  p+48  LIT 1 SUB                   ( acc+n n-1 )
  p+52  BRANCH L
  p+57  E: DROP                     ( acc )

Proof structure, all from contracts:
  * the loop body is split at its two arithmetic operations: `sum_pre` (to
    ADD), `sum_mid` (ADD, R>, LIT 1), `sum_post` (SUB, BRANCH). Each phase is
    a composition of word contracts. The split lets the fault theorems reuse
    the same phases.
  * `sum_body`: one iteration, 27 steps, ( acc n ) to ( acc+n n-1 ).
  * `sum_loop`: induction on n: from the loop head, 27n + 3 steps.
  * `sum_spec`: the whole word.

Behaviour for every representable n is then characterised:
  * n ≥ 0 and the total fits: halts with the total (`sum_spec`), which is
    n(n+1)/2 (`tri_closed`);
  * n ≥ 0 and the total does not fit: faults with overflow (`sum_overflow`);
  * n < 0: the loop never reaches 0, and faults with overflow (`sum_neg`).

All statements are about the model.
-/
import S1.Faults

namespace S1
variable {c : Cfg}

theorem branchCode_length (t : Int) : (branchCode t).length = 5 := rfl

/-- The loop tail shared by both loops: ADD R> LIT 1 SUB BRANCH h. With
( acc v ) on the data stack and n on the return stack it leaves
( acc+v n-1 ) and jumps to the head h. -/
def tailCode (h : Int) : List Int := [6, 0] ++ fromRCode ++ [0, 1] ++ [6, 1] ++ branchCode h

theorem tailCode_length (h : Int) : (tailCode h).length = 25 := rfl

def sumCode (p : Int) : List Int :=
  [0, 0] ++ swapCode ++ [1] ++ [5, p + 57] ++ [1] ++ toRCode ++ tailCode (p + 14) ++ [2]

theorem sumCode_length (p : Int) : (sumCode p).length = 58 := rfl

/-- The triangular numbers, defined by recursion. -/
def tri : Nat → Int
  | 0 => 0
  | k + 1 => ((k : Int) + 1) + tri k

theorem tri_closed (n : Nat) : 2 * tri n = n * (n + 1) := by
  induction n with
  | zero => rfl
  | succ k ih =>
    simp only [tri, Int.mul_add, ih]
    push_cast
    simp only [Int.add_mul, Int.mul_add, Int.mul_one, Int.one_mul]
    omega

theorem tri_nonneg (n : Nat) : 0 ≤ tri n := by
  induction n with
  | zero => exact Int.le_refl 0
  | succ k ih => simp only [tri]; omega

/-! ## The code, piece by piece -/

theorem tailCode_parts {s : Mem c} {t h : Int} (hc : CodeAt s t 0 (tailCode h)) :
    CodeAt s t 0 [6, 0] ∧ CodeAt s (t + 2) 0 fromRCode ∧ CodeAt s (t + 16) 0 [0, 1] ∧
    CodeAt s (t + 18) 0 [6, 1] ∧ CodeAt s (t + 20) 0 (branchCode h) := by
  simp only [tailCode, CodeAt.append, List.length_append, fromRCode_length, List.length_cons,
    List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩ := hc
  exact ⟨h1, h2.rebase, h3.rebase, h4.rebase, h5.rebase⟩

theorem sumCode_parts {s : Mem c} {p : Int} (h : CodeAt s p 0 (sumCode p)) :
    CodeAt s p 0 [0, 0] ∧ CodeAt s (p + 2) 0 swapCode ∧ CodeAt s (p + 14) 0 [1] ∧
    CodeAt s (p + 15) 0 [5, p + 57] ∧ CodeAt s (p + 17) 0 [1] ∧
    CodeAt s (p + 18) 0 toRCode ∧ CodeAt s (p + 32) 0 (tailCode (p + 14)) ∧
    CodeAt s (p + 57) 0 [2] := by
  simp only [sumCode, CodeAt.append, List.length_append, swapCode_length, toRCode_length,
    tailCode_length, List.length_cons, List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int,
    Int.zero_add] at h
  obtain ⟨⟨⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, h6⟩, h7⟩, h8⟩ := h
  exact ⟨h1, h2.rebase, h3.rebase, h4.rebase, h5.rebase, h6.rebase, h7.rebase, h8.rebase⟩

/-! ## Layout, the loop head and the body's footprint -/

/-- Code below the data stack; the data stack (loop SP `lsp`) below the
return stack, with one free return-stack cell; everything in memory. -/
def SumLayout (c : Cfg) (p lsp rp : Int) : Prop :=
  10 ≤ p ∧ p + 58 ≤ lsp - 3 ∧ lsp + 3 ≤ rp ∧ rp ≤ c.N

/-- At the loop head: acc under n, code intact. -/
def SumHead (p lsp rp : Int) (s : Mem c) (acc n : Int) : Prop :=
  s.rd 0 = p + 14 ∧ s.rd 1 = lsp ∧ s.rd 2 = rp ∧ s.rd lsp = n ∧ s.rd (lsp + 1) = acc ∧
  CodeAt s p 0 (sumCode p)

/-- The cells one iteration may write. -/
def bodyFp (lsp rp : Int) (y : Int) : Prop :=
  y = 0 ∨ y = 1 ∨ y = 2 ∨ (lsp - 3 ≤ y ∧ y ≤ lsp + 1) ∨ y = rp - 1

theorem sum_keep {s s' : Mem c} {p lsp rp : Int} (hL : SumLayout c p lsp rp)
    (hf : Frame s s' (bodyFp lsp rp)) {q : Int} {xs : List Int} (hc : CodeAt s q 0 xs)
    (h1 : 10 ≤ q) (h2 : q + xs.length ≤ lsp - 3) : CodeAt s' q 0 xs :=
  CodeAt.keep hf hc (by intro k _ _; simp only [bodyFp, SumLayout] at *; omega)

theorem bodyFp_gl {s s1 s2 : Mem c} {lsp rp : Int} {fp : Int → Prop}
    (g : Frame s s1 (bodyFp lsp rp)) (f : Frame s1 s2 fp) (h : ∀ y, fp y → bodyFp lsp rp y) :
    Frame s s2 (bodyFp lsp rp) :=
  (g.trans f).mono (by intro y hy; rcases hy with hy | hy; exact hy; exact h y hy)

/-! ## The body in three phases -/

/-- DUP, 0BRANCH (not taken), DUP, >R. -/
theorem sum_pre (s : Mem c) (p lsp rp acc n : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc n) (hn : n ≠ 0) :
    After (1 + (1 + (1 + 9))) s fun s' =>
      s'.rd 0 = p + 32 ∧ s'.rd 1 = lsp ∧ s'.rd 2 = rp - 1 ∧ s'.rd (rp - 1) = n ∧
      s'.rd lsp = n ∧ s'.rd (lsp + 1) = acc ∧ CodeAt s' p 0 (sumCode p) ∧
      Frame s s' (bodyFp lsp rp) := by
  -- [layout]
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  obtain ⟨hip, hsp, hrp, hn', hacc, hcode⟩ := hh
  obtain ⟨-, -, c3, c4, c5, c6, -, -⟩ := sumCode_parts hcode
  -- [algo] DUP; 0BRANCH falls through since n ≠ 0
  refine After.seq (dup_spec s (p + 14) lsp n hip hsp c3 hn' (by omega) (by omega)
    (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1n, e1n', f1⟩
  have g1 : Frame s s1 (bodyFp lsp rp) := f1.mono (by intro y hy; simp only [bodyFp]; omega)
  refine After.seq (zbranch_not_taken_spec s1 (p + 15) (lsp - 1) (p + 57) n
    (by rw [e1ip]; omega) e1sp (sum_keep hL g1 c4 (by omega) (by simp; omega)) e1n hn
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := bodyFp_gl g1 f2 (by intro y hy; simp only [bodyFp]; omega)
  -- [algo] DUP; >R
  refine After.seq (dup_spec s2 (p + 17) lsp n (by rw [e2ip]; omega) (by rw [e2sp]; omega)
    (sum_keep hL g2 c5 (by omega) (by simp; omega))
    (by rw [f2 _ (by omega)]; exact e1n') (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, e3n, e3n', f3⟩
  have g3 := bodyFp_gl g2 f3 (by intro y hy; simp only [bodyFp]; omega)
  refine After.mono (toR_spec s3 (p + 18) (lsp - 1) rp n (by rw [e3ip]; omega) e3sp
    (by rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hrp)
    (sum_keep hL g3 c6 (by omega) (by rw [toRCode_length]; omega)) e3n
    (by omega) (by omega) (by omega) hrN) ?_
  intro s4 ⟨e4ip, e4sp, e4rp, e4r, f4⟩
  have g4 := bodyFp_gl g3 f4 (by intro y hy; simp only [bodyFp]; omega)
  -- [layout]
  refine ⟨by rw [e4ip]; omega, by rw [e4sp]; omega, e4rp, e4r, ?_, ?_,
    sum_keep hL g4 hcode (by omega) (by rw [sumCode_length]; omega), g4⟩
  · rw [f4 _ (by omega)]; exact e3n'
  · rw [f4 _ (by omega), f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hacc

/-- Layout for the tail at t: below the data stack, which is below the
return stack. -/
def TailLayout (c : Cfg) (t lsp rp : Int) : Prop :=
  10 ≤ t ∧ t + 25 ≤ lsp - 3 ∧ lsp + 3 ≤ rp ∧ rp ≤ c.N

theorem tail_keep {s s' : Mem c} {t lsp rp : Int} (hL : TailLayout c t lsp rp)
    (hf : Frame s s' (bodyFp lsp rp)) {q : Int} {xs : List Int} (hc : CodeAt s q 0 xs)
    (h1 : 10 ≤ q) (h2 : q + xs.length ≤ lsp - 3) : CodeAt s' q 0 xs :=
  CodeAt.keep hf hc (by intro k _ _; simp only [bodyFp, TailLayout] at *; omega)

/-- The tail, first half: ADD, R>, LIT 1. -/
theorem tail_mid (s : Mem c) (t h lsp rp acc v n : Int) (hL : TailLayout c t lsp rp)
    (hip : s.rd 0 = t) (hsp : s.rd 1 = lsp) (hrp : s.rd 2 = rp - 1)
    (hr : s.rd (rp - 1) = n) (hv : s.rd lsp = v) (hacc : s.rd (lsp + 1) = acc)
    (hcode : CodeAt s t 0 (tailCode h)) (hfit : c.fits (acc + v)) :
    After (1 + (9 + 1)) s fun s' =>
      s'.rd 0 = t + 18 ∧ s'.rd 1 = lsp - 1 ∧ s'.rd 2 = rp ∧ s'.rd (lsp - 1) = 1 ∧
      s'.rd lsp = n ∧ s'.rd (lsp + 1) = acc + v ∧ CodeAt s' t 0 (tailCode h) ∧
      Frame s s' (bodyFp lsp rp) := by
  -- [layout]
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  obtain ⟨c7, c8, c9, -, -⟩ := tailCode_parts hcode
  -- [algo] ADD
  refine After.seq (hostAdd_spec s t lsp acc v hip hsp hv hacc (by omega) (by omega)
    (by omega) c7 hfit) ?_
  intro s1 ⟨e1ip, e1sp, e1v, f1⟩
  have g1 : Frame s s1 (bodyFp lsp rp) := f1.mono (by intro y hy; simp only [bodyFp]; omega)
  -- [algo] R>
  refine After.seq (fromR_spec s1 (t + 2) (lsp + 1) (rp - 1) n e1ip e1sp
    (by rw [f1 _ (by omega)]; exact hrp) (tail_keep hL g1 c8 (by omega)
      (by rw [fromRCode_length]; omega))
    (by rw [f1 _ (by omega)]; exact hr) (by omega) (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, e2rp, e2n, f2⟩
  have g2 := bodyFp_gl g1 f2 (by intro y hy; simp only [bodyFp]; omega)
  -- [algo] LIT 1
  refine After.mono (lit_spec s2 (t + 16) lsp 1 (by rw [e2ip]; omega) (by rw [e2sp]; omega)
    (tail_keep hL g2 c9 (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, e3one, f3⟩
  have g3 := bodyFp_gl g2 f3 (by intro y hy; simp only [bodyFp]; omega)
  -- [layout]
  refine ⟨by rw [e3ip]; omega, e3sp, ?_, e3one, ?_, ?_,
    tail_keep hL g3 hcode (by omega) (by rw [tailCode_length]; omega), g3⟩
  · rw [f3 _ (by omega), e2rp]; omega
  · rw [f3 _ (by omega)]; rw [show lsp = lsp + 1 - 1 by omega]; exact e2n
  · rw [f3 _ (by omega), f2 _ (by omega)]; exact e1v

/-- The tail, second half: SUB, BRANCH h. -/
theorem tail_post (s : Mem c) (t h lsp rp acc n : Int) (hL : TailLayout c t lsp rp)
    (hip : s.rd 0 = t + 18) (hsp : s.rd 1 = lsp - 1) (hrp : s.rd 2 = rp)
    (hone : s.rd (lsp - 1) = 1) (hn : s.rd lsp = n) (hacc : s.rd (lsp + 1) = acc)
    (hcode : CodeAt s t 0 (tailCode h)) (hfit : c.fits (n - 1)) :
    After (1 + 3) s fun s' =>
      s'.rd 0 = h ∧ s'.rd 1 = lsp ∧ s'.rd 2 = rp ∧ s'.rd lsp = n - 1 ∧ s'.rd (lsp + 1) = acc ∧
      Frame s s' (bodyFp lsp rp) := by
  -- [layout]
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  obtain ⟨-, -, -, c10, c11⟩ := tailCode_parts hcode
  -- [algo] SUB
  refine After.seq (hostSub_spec s (t + 18) (lsp - 1) n 1 hip hsp hone
    (by rw [show lsp - 1 + 1 = lsp by omega]; exact hn) (by omega) (by omega) (by omega)
    c10 hfit) ?_
  intro s1 ⟨e1ip, e1sp, e1v, f1⟩
  have g1 : Frame s s1 (bodyFp lsp rp) := f1.mono (by intro y hy; simp only [bodyFp]; omega)
  -- [algo] BRANCH
  refine After.mono (branch_spec s1 (t + 20) lsp h (by rw [e1ip]; omega)
    (by rw [e1sp]; omega) (tail_keep hL g1 c11 (by omega) (by rw [branchCode_length]; omega))
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := bodyFp_gl g1 f2 (by intro y hy; simp only [bodyFp]; omega)
  -- [layout]
  refine ⟨e2ip, e2sp, ?_, ?_, ?_, g2⟩
  · rw [f2 _ (by omega), f1 _ (by omega)]; exact hrp
  · rw [f2 _ (by omega), show lsp = lsp - 1 + 1 by omega]; exact e1v
  · rw [f2 _ (by omega), f1 _ (by omega)]; exact hacc

/-! ## One iteration, the exit, and the loop -/

theorem sum_body (s : Mem c) (p lsp rp acc n : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc n) (hn : n ≠ 0)
    (hfa : c.fits (acc + n)) (hfn : c.fits (n - 1)) :
    After 27 s fun s' => SumHead p lsp rp s' (acc + n) (n - 1) ∧ Frame s s' (bodyFp lsp rp) := by
  show After ((1 + (1 + (1 + 9))) + ((1 + (9 + 1)) + (1 + 3))) s _
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  have hT : TailLayout c (p + 32) lsp rp := ⟨by omega, by omega, hsr, hrN⟩
  refine After.seq (sum_pre s p lsp rp acc n hL hh hn) ?_
  intro s1 ⟨a1, a2, a3, a4, a5, a6, a7, g1⟩
  obtain ⟨-, -, -, -, -, -, ct, -⟩ := sumCode_parts a7
  refine After.seq (tail_mid s1 (p + 32) (p + 14) lsp rp acc n n hT a1 a2 a3 a4 a5 a6 ct hfa) ?_
  intro s2 ⟨b1, b2, b3, b4, b5, b6, b7, g2⟩
  refine After.mono (tail_post s2 (p + 32) (p + 14) lsp rp (acc + n) n hT b1 b2 b3 b4 b5 b6 b7
    hfn) ?_
  intro s3 ⟨d1, d2, d3, d4, d5, g3⟩
  exact ⟨⟨d1, d2, d3, d4, d5,
    sum_keep hL (g2.trans_same g3) a7 (by omega) (by rw [sumCode_length]; omega)⟩,
    (g1.trans_same g2).trans_same g3⟩

/-- DUP, 0BRANCH (taken, n = 0), DROP. -/
theorem sum_exit (s : Mem c) (p lsp rp acc : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc 0) :
    After (1 + (1 + 1)) s fun s' =>
      s'.rd 0 = p + 58 ∧ s'.rd 1 = lsp + 1 ∧ s'.rd 2 = rp ∧ s'.rd (lsp + 1) = acc ∧
      Frame s s' (bodyFp lsp rp) := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  obtain ⟨hip, hsp, hrp, hn', hacc, hcode⟩ := hh
  obtain ⟨-, -, c3, c4, -, -, -, c12⟩ := sumCode_parts hcode
  refine After.seq (dup_spec s (p + 14) lsp 0 hip hsp c3 hn' (by omega) (by omega)
    (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1n, _, f1⟩
  have g1 : Frame s s1 (bodyFp lsp rp) := f1.mono (by intro y hy; simp only [bodyFp]; omega)
  refine After.seq (zbranch_taken_spec s1 (p + 15) (lsp - 1) (p + 57)
    (by rw [e1ip]; omega) e1sp (sum_keep hL g1 c4 (by omega) (by simp; omega)) e1n
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := bodyFp_gl g1 f2 (by intro y hy; simp only [bodyFp]; omega)
  refine After.mono (drop_spec s2 (p + 57) lsp e2ip (by rw [e2sp]; omega)
    (sum_keep hL g2 c12 (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, f3⟩
  have g3 := bodyFp_gl g2 f3 (by intro y hy; simp only [bodyFp]; omega)
  refine ⟨by rw [e3ip]; omega, e3sp, ?_, ?_, g3⟩
  · rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hrp
  · rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hacc

/-- **The loop.** From the head with ( acc k ), k ≥ 0 a natural number:
27k + 3 steps, ending with acc + (1 + ... + k). The only arithmetic
precondition is that the final total fits (with acc ≥ 0, every partial sum is
then between 0 and the total). -/
theorem sum_loop (p lsp rp : Int) (hL : SumLayout c p lsp rp) (k : Nat) :
    ∀ (s : Mem c) (acc : Int), SumHead p lsp rp s acc k → 0 ≤ acc → c.fits (acc + tri k) →
      After (27 * k + 3) s fun s' =>
        s'.rd 0 = p + 58 ∧ s'.rd 1 = lsp + 1 ∧ s'.rd 2 = rp ∧ s'.rd (lsp + 1) = acc + tri k ∧
        Frame s s' (bodyFp lsp rp) := by
  induction k with
  | zero =>
    intro s acc hh _ _
    have := sum_exit s p lsp rp acc hL (by simpa using hh)
    simpa [tri] using this
  | succ k ih =>
    intro s acc hh hacc hfit
    have htk := tri_nonneg k
    -- [algo] the partial sums fit because they lie between 0 and the total
    have hfa : c.fits (acc + ((k : Int) + 1)) :=
      Cfg.fits_of_between (by omega) (by simp only [tri] at hfit ⊢; omega) hfit
    have hfn : c.fits ((k : Int) + 1 - 1) :=
      Cfg.fits_of_between (by omega) (by omega) hfa
    rw [show 27 * (k + 1) + 3 = 27 + (27 * k + 3) by omega]
    refine After.seq (sum_body s p lsp rp acc ((k : Int) + 1) hL (by simpa using hh) (by omega)
      hfa hfn) ?_
    intro s1 ⟨hh1, g1⟩
    refine After.mono (ih s1 (acc + ((k : Int) + 1)) (by simpa using hh1) (by omega)
      (by simp only [tri] at hfit; rw [show acc + ((k : Int) + 1) + tri k = acc + ((k + 1) + tri k)
        by omega]; exact hfit)) ?_
    intro s2 ⟨h1, h2, h3, h4, g2⟩
    refine ⟨h1, h2, h3, ?_, g1.trans_same g2⟩
    rw [h4]; simp only [tri]; omega

/-! ## The whole word -/

/-- Cells SUM may write: registers, scratch, five stack cells, one
return-stack cell. -/
def sumFp (sp rp : Int) (y : Int) : Prop :=
  y = 0 ∨ y = 1 ∨ y = 2 ∨ y = 8 ∨ y = 9 ∨ (sp - 4 ≤ y ∧ y ≤ sp) ∨ y = rp - 1

/-- LIT 0, SWAP: from the word's entry to the loop head with acc = 0. -/
theorem sum_init (s : Mem c) (p sp rp n : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumCode p)) (hn : s.rd sp = n) (hL : SumLayout c p (sp - 1) rp) :
    After (1 + 8) s fun s' => SumHead p (sp - 1) rp s' 0 n ∧ Frame s s' (sumFp sp rp) := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  obtain ⟨c1, c2, -⟩ := sumCode_parts hcode
  refine After.seq (lit_spec s p sp 0 hip hsp c1 hp (by omega) (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1z, f1⟩
  refine After.mono (swap_spec s1 (p + 2) (sp - 1) n 0 e1ip e1sp
    (CodeAt.keep f1 c2 (by intro k _ hk; rw [swapCode_length] at hk; omega)) e1z
    (by rw [show sp - 1 + 1 = sp by omega, f1 _ (by omega)]; exact hn)
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, e2n, e2z, f2⟩
  refine ⟨⟨by rw [e2ip]; omega, e2sp, ?_, e2n, by rw [show sp - 1 + 1 = sp by omega] at e2z ⊢; exact e2z,
    CodeAt.keep (f1.trans f2) hcode (by intro k _ hk; rw [sumCode_length] at hk; omega)⟩, ?_⟩
  · rw [f2 _ (by omega), f1 _ (by omega)]; exact hrp
  · exact (f1.trans f2).mono (by intro y hy; simp only [sumFp]; omega)

/-- **SUM ( n -- 1 + ... + n )**, for n ≥ 0 whose total fits: halts after
9 + 27n + 3 steps with the total. -/
theorem sum_spec (s : Mem c) (p sp rp : Int) (n : Nat)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumCode p)) (hn : s.rd sp = n) (hfit : c.fits (tri n))
    (hp : 10 ≤ p) (hps : p + 58 ≤ sp - 4) (hsr : sp + 2 ≤ rp) (hrN : rp ≤ c.N) :
    After ((1 + 8) + (27 * n + 3)) s fun s' =>
      s'.rd 0 = p + 58 ∧ s'.rd 1 = sp ∧ s'.rd 2 = rp ∧ s'.rd sp = tri n ∧
      Frame s s' (sumFp sp rp) := by
  have hL : SumLayout c p (sp - 1) rp := ⟨hp, by omega, by omega, hrN⟩
  refine After.seq (sum_init s p sp rp n hip hsp hrp hcode hn hL) ?_
  intro s1 ⟨hh1, g1⟩
  refine After.mono (sum_loop p (sp - 1) rp hL n s1 0 hh1 (Int.le_refl 0)
    (by rw [Int.zero_add]; exact hfit)) ?_
  intro s2 ⟨h1, h2, h3, h4, g2⟩
  refine ⟨h1, by rw [h2]; omega, h3, by rw [show sp = sp - 1 + 1 by omega, h4]; omega, ?_⟩
  exact (g1.trans g2).mono (by intro y hy; simp only [sumFp, bodyFp] at *; omega)

/-! ## Overflow: n ≥ 0 with a total that does not fit -/

/-- The first iteration whose ADD does not fit faults at that ADD. -/
theorem sum_add_overflow (s : Mem c) (p lsp rp acc n : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc n) (hn : n ≠ 0) (hnf : ¬ c.fits (acc + n)) :
    FaultsAt ((1 + (1 + (1 + 9))) + 1) s .overflow := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  refine After.then_faults (sum_pre s p lsp rp acc n hL hh hn) ?_
  intro s1 ⟨a1, a2, _, _, a5, a6, a7, _⟩
  obtain ⟨-, -, -, -, -, -, ct, -⟩ := sumCode_parts a7
  obtain ⟨c7, -⟩ := tailCode_parts ct
  exact FaultsAt.of_step (hostAdd_overflow s1 (p + 32) lsp acc n a1 a2 c7 a5 a6 hnf
    (by omega) (by omega) (by omega))

theorem sum_loop_overflow (p lsp rp : Int) (hL : SumLayout c p lsp rp) (k : Nat) :
    ∀ (s : Mem c) (acc : Int), SumHead p lsp rp s acc k → 0 ≤ acc → c.fits acc →
      ¬ c.fits (acc + tri k) → ∃ m, FaultsAt m s .overflow := by
  induction k with
  | zero => intro s acc _ _ hfa hnf; simp only [tri, Int.add_zero] at hnf; exact absurd hfa hnf
  | succ k ih =>
    intro s acc hh hacc _ hnf
    have htk := tri_nonneg k
    by_cases hfa : c.fits (acc + ((k : Int) + 1))
    · -- [algo] this iteration completes; the overflow comes later
      have hfn : c.fits ((k : Int) + 1 - 1) := Cfg.fits_of_between (by omega) (by omega) hfa
      refine After.then_faults_ex (sum_body s p lsp rp acc ((k : Int) + 1) hL (by simpa using hh)
        (by omega) hfa hfn) ?_
      rintro s1 ⟨hh1, -⟩
      refine ih s1 _ (by simpa using hh1) (by omega) hfa ?_
      simp only [tri] at hnf
      rwa [show acc + ((k : Int) + 1) + tri k = acc + ((k + 1) + tri k) by omega]
    · -- [algo] this iteration's ADD overflows
      exact ⟨_, sum_add_overflow s p lsp rp acc ((k : Int) + 1) hL (by simpa using hh) (by omega)
        hfa⟩

/-- **SUM, n ≥ 0, total not representable: faults with overflow.** -/
theorem sum_overflow (s : Mem c) (p sp rp : Int) (n : Nat)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumCode p)) (hn : s.rd sp = n) (hnf : ¬ c.fits (tri n))
    (hp : 10 ≤ p) (hps : p + 58 ≤ sp - 4) (hsr : sp + 2 ≤ rp) (hrN : rp ≤ c.N) :
    ∃ m, FaultsAt m s .overflow := by
  have hL : SumLayout c p (sp - 1) rp := ⟨hp, by omega, by omega, hrN⟩
  refine After.then_faults_ex (sum_init s p sp rp n hip hsp hrp hcode hn hL) ?_
  rintro s1 ⟨hh1, -⟩
  exact sum_loop_overflow p (sp - 1) rp hL n s1 0 hh1 (Int.le_refl 0) c.fits_zero
    (by rwa [Int.zero_add])

/-! ## Overflow: n < 0 -/

/-- An iteration whose ADD fits but whose SUB does not faults at that SUB. -/
theorem sum_sub_overflow (s : Mem c) (p lsp rp acc n : Int) (hL : SumLayout c p lsp rp)
    (hh : SumHead p lsp rp s acc n) (hn : n ≠ 0) (hfa : c.fits (acc + n))
    (hnf : ¬ c.fits (n - 1)) :
    FaultsAt (((1 + (1 + (1 + 9))) + (1 + (9 + 1))) + 1) s .overflow := by
  have hL' := hL
  obtain ⟨hp, hps, hsr, hrN⟩ := hL'
  have hT : TailLayout c (p + 32) lsp rp := ⟨by omega, by omega, hsr, hrN⟩
  have hm : After ((1 + (1 + (1 + 9))) + (1 + (9 + 1))) s (fun s' => s'.rd 0 = p + 32 + 18 ∧
      s'.rd 1 = lsp - 1 ∧ s'.rd (lsp - 1) = 1 ∧ s'.rd lsp = n ∧
      CodeAt s' (p + 32) 0 (tailCode (p + 14))) :=
    After.seq (sum_pre s p lsp rp acc n hL hh hn) (fun s1 h =>
      (tail_mid s1 (p + 32) (p + 14) lsp rp acc n n hT h.1 h.2.1 h.2.2.1 h.2.2.2.1 h.2.2.2.2.1
        h.2.2.2.2.2.1 (sumCode_parts h.2.2.2.2.2.2.1).2.2.2.2.2.2.1 hfa).mono
        (fun _ h => ⟨h.1, h.2.1, h.2.2.2.1, h.2.2.2.2.1, h.2.2.2.2.2.2.1⟩))
  refine After.then_faults hm ?_
  intro s2 ⟨b1, b2, b4, b5, b7⟩
  obtain ⟨-, -, -, c10, -⟩ := tailCode_parts b7
  exact FaultsAt.of_step (hostSub_overflow s2 (p + 32 + 18) (lsp - 1) n 1 b1 b2 c10 b4
    (by rw [show lsp - 1 + 1 = lsp by omega]; exact b5) hnf (by omega) (by omega) (by omega))

/-- With n < 0 the counter never reaches 0. Each completed iteration lowers
acc by at least 1, and acc cannot fall below the most negative value, so some
ADD (or, if n is itself the most negative value, the SUB) overflows. The proof
is by induction on a bound `d` for acc - minC. -/
theorem sum_loop_neg (p lsp rp : Int) (hL : SumLayout c p lsp rp) (d : Nat) :
    ∀ (s : Mem c) (acc n : Int), acc - c.minC ≤ d → SumHead p lsp rp s acc n → n < 0 →
      c.fits acc → ∃ m, FaultsAt m s .overflow := by
  induction d with
  | zero =>
    intro s acc n hd hh hn hfacc
    by_cases hfa : c.fits (acc + n)
    · exfalso; simp only [Cfg.fits] at hfa; omega
    · exact ⟨_, sum_add_overflow s p lsp rp acc n hL hh (by omega) hfa⟩
  | succ d ih =>
    intro s acc n hd hh hn hfacc
    by_cases hfa : c.fits (acc + n)
    · by_cases hfn : c.fits (n - 1)
      · refine After.then_faults_ex (sum_body s p lsp rp acc n hL hh (by omega) hfa hfn) ?_
        rintro s1 ⟨hh1, -⟩
        exact ih s1 (acc + n) (n - 1) (by simp only [Cfg.fits] at hfa; push_cast at hd; omega)
          hh1 (by omega) hfa
      · exact ⟨_, sum_sub_overflow s p lsp rp acc n hL hh (by omega) hfa hfn⟩
    · exact ⟨_, sum_add_overflow s p lsp rp acc n hL hh (by omega) hfa⟩

/-- **SUM, n < 0: faults with overflow.** -/
theorem sum_neg (s : Mem c) (p sp rp n : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sumCode p)) (hn : s.rd sp = n) (hneg : n < 0)
    (hp : 10 ≤ p) (hps : p + 58 ≤ sp - 4) (hsr : sp + 2 ≤ rp) (hrN : rp ≤ c.N) :
    ∃ m, FaultsAt m s .overflow := by
  have hL : SumLayout c p (sp - 1) rp := ⟨hp, by omega, by omega, hrN⟩
  refine After.then_faults_ex (sum_init s p sp rp n hip hsp hrp hcode hn hL) ?_
  rintro s1 ⟨hh1, -⟩
  exact sum_loop_neg p (sp - 1) rp hL (-c.minC).toNat s1 0 n
    (by have := Int.self_le_toNat (-c.minC); omega) hh1 hneg c.fits_zero

end S1

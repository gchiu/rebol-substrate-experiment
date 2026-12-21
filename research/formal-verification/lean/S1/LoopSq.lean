/-
GL-FV2 Phase 2: a loop that calls a word. SUMSQS ( n -- 1² + 2² + ... + n² ).

  p+0   LIT 0  SWAP                 ( 0 n )
  p+14  L: DUP 0BRANCH E
  p+17  DUP  CALL SQ                ( acc n n² )      SQ at q, GL-FV1's word
  p+39  SWAP >R                     ( acc n² )  R: n
  p+65  ADD R> LIT 1 SUB BRANCH L   the shared loop tail (`tailCode`)
  p+90  E: DROP

The body is proved from `call_sq_spec` (CALL composed with SQ's contract,
Phase 0), `swap_spec`, `toR_spec` and the tail contracts `tail_mid` and
`tail_post`, which the SUM loop also uses. Nothing is re-expanded.

All statements are about the model.
-/
import S1.Loop

namespace S1
variable {c : Cfg}

def sqLoopCode (p q : Int) : List Int :=
  [0, 0] ++ swapCode ++ [1] ++ [5, p + 90] ++ [1] ++ callCode (p + 18) q ++ swapCode ++
    toRCode ++ tailCode (p + 14) ++ [2]

theorem sqLoopCode_length (p q : Int) : (sqLoopCode p q).length = 91 := rfl

/-- 1² + 2² + ... + n², by recursion. -/
def sqsum : Nat → Int
  | 0 => 0
  | k + 1 => ((k : Int) + 1) * ((k : Int) + 1) + sqsum k

theorem sqsum_closed (n : Nat) : 6 * sqsum n = n * (n + 1) * (2 * n + 1) := by
  induction n with
  | zero => rfl
  | succ k ih =>
    simp only [sqsum]
    push_cast
    grind

theorem sqsum_nonneg (n : Nat) : 0 ≤ sqsum n := by
  induction n with
  | zero => exact Int.le_refl 0
  | succ k ih =>
    simp only [sqsum]
    have := Int.mul_nonneg (show (0 : Int) ≤ k + 1 by omega) (show (0 : Int) ≤ k + 1 by omega)
    omega

theorem sqLoopCode_parts {s : Mem c} {p q : Int} (h : CodeAt s p 0 (sqLoopCode p q)) :
    CodeAt s p 0 [0, 0] ∧ CodeAt s (p + 2) 0 swapCode ∧ CodeAt s (p + 14) 0 [1] ∧
    CodeAt s (p + 15) 0 [5, p + 90] ∧ CodeAt s (p + 17) 0 [1] ∧
    CodeAt s (p + 18) 0 (callCode (p + 18) q) ∧ CodeAt s (p + 39) 0 swapCode ∧
    CodeAt s (p + 51) 0 toRCode ∧ CodeAt s (p + 65) 0 (tailCode (p + 14)) ∧
    CodeAt s (p + 90) 0 [2] := by
  simp only [sqLoopCode, CodeAt.append, List.length_append, swapCode_length, toRCode_length,
    callCode_length, tailCode_length, List.length_cons, List.length_nil, Nat.reduceAdd,
    Int.cast_ofNat_Int, Int.zero_add] at h
  obtain ⟨⟨⟨⟨⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, h6⟩, h7⟩, h8⟩, h9⟩, h10⟩ := h
  exact ⟨h1, h2.rebase, h3.rebase, h4.rebase, h5.rebase, h6.rebase, h7.rebase, h8.rebase,
    h9.rebase, h10.rebase⟩

/-- Loop code below SQ's code, both below the data stack, which is below the
return stack. -/
def SqLayout (c : Cfg) (p q lsp rp : Int) : Prop :=
  10 ≤ p ∧ p + 91 ≤ q ∧ q + 20 ≤ lsp - 4 ∧ lsp + 3 ≤ rp ∧ rp ≤ c.N

def SqHead (p q lsp rp : Int) (s : Mem c) (acc n : Int) : Prop :=
  s.rd 0 = p + 14 ∧ s.rd 1 = lsp ∧ s.rd 2 = rp ∧ s.rd lsp = n ∧ s.rd (lsp + 1) = acc ∧
  CodeAt s p 0 (sqLoopCode p q) ∧ CodeAt s q 0 sqCode

/-- The cells one iteration may write: also the scratch cells (SWAP) and one
more stack cell (inside the call to SQ). -/
def sqBodyFp (lsp rp : Int) (y : Int) : Prop :=
  y = 0 ∨ y = 1 ∨ y = 2 ∨ y = 8 ∨ y = 9 ∨ (lsp - 4 ≤ y ∧ y ≤ lsp + 1) ∨ y = rp - 1

theorem sq_keep {s s' : Mem c} {p q lsp rp : Int} (hL : SqLayout c p q lsp rp)
    (hf : Frame s s' (sqBodyFp lsp rp)) {r : Int} {xs : List Int} (hc : CodeAt s r 0 xs)
    (h1 : 10 ≤ r) (h2 : r + xs.length ≤ lsp - 4) : CodeAt s' r 0 xs :=
  CodeAt.keep hf hc (by intro k _ _; simp only [sqBodyFp, SqLayout] at *; omega)

theorem sqBodyFp_gl {s s1 s2 : Mem c} {lsp rp : Int} {fp : Int → Prop}
    (g : Frame s s1 (sqBodyFp lsp rp)) (f : Frame s1 s2 fp) (h : ∀ y, fp y → sqBodyFp lsp rp y) :
    Frame s s2 (sqBodyFp lsp rp) :=
  (g.trans f).mono (by intro y hy; rcases hy with hy | hy; exact hy; exact h y hy)

set_option maxHeartbeats 1000000 in
/-- DUP, 0BRANCH (not taken), DUP, CALL SQ, SWAP, >R. -/
theorem sq_pre (s : Mem c) (p q lsp rp acc n : Int) (hL : SqLayout c p q lsp rp)
    (hh : SqHead p q lsp rp s acc n) (hn : n ≠ 0) (hfit : c.fits (n * n)) :
    After (1 + (1 + (1 + ((13 + 13) + (8 + 9))))) s fun s' =>
      s'.rd 0 = p + 65 ∧ s'.rd 1 = lsp ∧ s'.rd 2 = rp - 1 ∧ s'.rd (rp - 1) = n ∧
      s'.rd lsp = n * n ∧ s'.rd (lsp + 1) = acc ∧ CodeAt s' p 0 (sqLoopCode p q) ∧
      CodeAt s' q 0 sqCode ∧ Frame s s' (sqBodyFp lsp rp) := by
  -- [layout]
  have hL' := hL
  obtain ⟨hp, hpq, hqs, hsr, hrN⟩ := hL'
  obtain ⟨hip, hsp, hrp, hn', hacc, hcode, hsq⟩ := hh
  obtain ⟨-, -, c3, c4, c5, c6, c7, c8, -, -⟩ := sqLoopCode_parts hcode
  have hsql : (sqCode.length : Int) = 20 := rfl
  -- [algo] DUP; 0BRANCH falls through
  refine After.seq (dup_spec s (p + 14) lsp n hip hsp c3 hn' (by omega) (by omega)
    (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1n, e1n', f1⟩
  have g1 : Frame s s1 (sqBodyFp lsp rp) := f1.mono (by intro y hy; simp only [sqBodyFp]; omega)
  refine After.seq (zbranch_not_taken_spec s1 (p + 15) (lsp - 1) (p + 90) n
    (by rw [e1ip]; omega) e1sp (sq_keep hL g1 c4 (by omega) (by simp; omega)) e1n hn
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := sqBodyFp_gl g1 f2 (by intro y hy; simp only [sqBodyFp]; omega)
  -- [algo] DUP; CALL SQ
  refine After.seq (dup_spec s2 (p + 17) lsp n (by rw [e2ip]; omega) (by rw [e2sp]; omega)
    (sq_keep hL g2 c5 (by omega) (by simp; omega))
    (by rw [f2 _ (by omega)]; exact e1n') (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, e3n, e3n', f3⟩
  have g3 := sqBodyFp_gl g2 f3 (by intro y hy; simp only [sqBodyFp]; omega)
  refine After.seq (call_sq_spec s3 (p + 18) q (lsp - 1) rp n (by rw [e3ip]; omega) e3sp
    (by rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hrp)
    (sq_keep hL g3 c6 (by omega) (by rw [callCode_length]; omega))
    (sq_keep hL g3 hsq (by omega) (by rw [hsql]; omega)) e3n hfit
    (by omega) (by omega) (by omega) (by omega) hrN) ?_
  intro s4 ⟨e4ip, e4rp, ⟨e4sp, e4v⟩, f4⟩
  have g4 := sqBodyFp_gl g3 f4 (by intro y hy; simp only [callFp, sqBodyFp] at *; omega)
  -- [algo] SWAP: ( acc n² n ); >R n
  refine After.seq (swap_spec s4 (p + 39) (lsp - 1) n (n * n) (by rw [e4ip]; omega) e4sp
    (sq_keep hL g4 c7 (by omega) (by rw [swapCode_length]; omega)) e4v
    (by rw [show lsp - 1 + 1 = lsp by omega, f4 _ (by simp only [callFp]; omega)]; exact e3n')
    (by omega) (by omega) (by omega)) ?_
  intro s5 ⟨e5ip, e5sp, e5n, e5nn, f5⟩
  have g5 := sqBodyFp_gl g4 f5 (by intro y hy; simp only [sqBodyFp]; omega)
  refine After.mono (toR_spec s5 (p + 51) (lsp - 1) rp n (by rw [e5ip]; omega) e5sp
    (by rw [f5 _ (by omega)]; exact e4rp)
    (sq_keep hL g5 c8 (by omega) (by rw [toRCode_length]; omega)) e5n
    (by omega) (by omega) (by omega) hrN) ?_
  intro s6 ⟨e6ip, e6sp, e6rp, e6r, f6⟩
  have g6 := sqBodyFp_gl g5 f6 (by intro y hy; simp only [sqBodyFp]; omega)
  -- [layout]
  refine ⟨by rw [e6ip]; omega, by rw [e6sp]; omega, e6rp, e6r, ?_, ?_,
    sq_keep hL g6 hcode (by omega) (by rw [sqLoopCode_length]; omega),
    sq_keep hL g6 hsq (by omega) (by rw [hsql]; omega), g6⟩
  · rw [f6 _ (by omega), show lsp = lsp - 1 + 1 by omega]; exact e5nn
  · rw [f6 _ (by omega), f5 _ (by omega), f4 _ (by simp only [callFp]; omega),
      f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hacc

/-- One iteration: ( acc n ) to ( acc+n² n-1 ), 61 steps. -/
theorem sq_body (s : Mem c) (p q lsp rp acc n : Int) (hL : SqLayout c p q lsp rp)
    (hh : SqHead p q lsp rp s acc n) (hn : n ≠ 0) (hfit : c.fits (n * n))
    (hfa : c.fits (acc + n * n)) (hfn : c.fits (n - 1)) :
    After 61 s fun s' => SqHead p q lsp rp s' (acc + n * n) (n - 1) ∧
      Frame s s' (sqBodyFp lsp rp) := by
  show After ((1 + (1 + (1 + ((13 + 13) + (8 + 9))))) + ((1 + (9 + 1)) + (1 + 3))) s _
  have hL' := hL
  obtain ⟨hp, hpq, hqs, hsr, hrN⟩ := hL'
  have hT : TailLayout c (p + 65) lsp rp := ⟨by omega, by omega, hsr, hrN⟩
  have hsql : (sqCode.length : Int) = 20 := rfl
  have sub : ∀ y, bodyFp lsp rp y → sqBodyFp lsp rp y := by
    intro y hy; simp only [bodyFp, sqBodyFp] at *; omega
  refine After.seq (sq_pre s p q lsp rp acc n hL hh hn hfit) ?_
  intro s1 ⟨a1, a2, a3, a4, a5, a6, a7, a8, g1⟩
  obtain ⟨-, -, -, -, -, -, -, -, ct, -⟩ := sqLoopCode_parts a7
  refine After.seq (tail_mid s1 (p + 65) (p + 14) lsp rp acc (n * n) n hT a1 a2 a3 a4 a5 a6 ct
    hfa) ?_
  intro s2 ⟨b1, b2, b3, b4, b5, b6, b7, g2⟩
  refine After.mono (tail_post s2 (p + 65) (p + 14) lsp rp (acc + n * n) n hT b1 b2 b3 b4 b5 b6 b7
    hfn) ?_
  intro s3 ⟨d1, d2, d3, d4, d5, g3⟩
  have g23 : Frame s1 s3 (sqBodyFp lsp rp) := (g2.trans_same g3).mono sub
  exact ⟨⟨d1, d2, d3, d4, d5,
    sq_keep hL g23 a7 (by omega) (by rw [sqLoopCode_length]; omega),
    sq_keep hL g23 a8 (by omega) (by rw [hsql]; omega)⟩, g1.trans_same g23⟩

/-- DUP, 0BRANCH (taken), DROP. -/
theorem sq_exit (s : Mem c) (p q lsp rp acc : Int) (hL : SqLayout c p q lsp rp)
    (hh : SqHead p q lsp rp s acc 0) :
    After (1 + (1 + 1)) s fun s' =>
      s'.rd 0 = p + 91 ∧ s'.rd 1 = lsp + 1 ∧ s'.rd 2 = rp ∧ s'.rd (lsp + 1) = acc ∧
      Frame s s' (sqBodyFp lsp rp) := by
  have hL' := hL
  obtain ⟨hp, hpq, hqs, hsr, hrN⟩ := hL'
  obtain ⟨hip, hsp, hrp, hn', hacc, hcode, -⟩ := hh
  obtain ⟨-, -, c3, c4, -, -, -, -, -, c10⟩ := sqLoopCode_parts hcode
  refine After.seq (dup_spec s (p + 14) lsp 0 hip hsp c3 hn' (by omega) (by omega)
    (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1n, _, f1⟩
  have g1 : Frame s s1 (sqBodyFp lsp rp) := f1.mono (by intro y hy; simp only [sqBodyFp]; omega)
  refine After.seq (zbranch_taken_spec s1 (p + 15) (lsp - 1) (p + 90)
    (by rw [e1ip]; omega) e1sp (sq_keep hL g1 c4 (by omega) (by simp; omega)) e1n
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, f2⟩
  have g2 := sqBodyFp_gl g1 f2 (by intro y hy; simp only [sqBodyFp]; omega)
  refine After.mono (drop_spec s2 (p + 90) lsp e2ip (by rw [e2sp]; omega)
    (sq_keep hL g2 c10 (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, f3⟩
  refine ⟨by rw [e3ip]; omega, e3sp, ?_, ?_,
    sqBodyFp_gl g2 f3 (by intro y hy; simp only [sqBodyFp]; omega)⟩
  · rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hrp
  · rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hacc

/-- **The loop that calls SQ.** 61k + 3 steps from the head with ( acc k ). -/
theorem sq_loop (p q lsp rp : Int) (hL : SqLayout c p q lsp rp) (k : Nat) :
    ∀ (s : Mem c) (acc : Int), SqHead p q lsp rp s acc k → 0 ≤ acc →
      c.fits (acc + sqsum k) →
      After (61 * k + 3) s fun s' =>
        s'.rd 0 = p + 91 ∧ s'.rd 1 = lsp + 1 ∧ s'.rd 2 = rp ∧
        s'.rd (lsp + 1) = acc + sqsum k ∧ Frame s s' (sqBodyFp lsp rp) := by
  induction k with
  | zero =>
    intro s acc hh _ _
    have := sq_exit s p q lsp rp acc hL (by simpa using hh)
    simpa [sqsum] using this
  | succ k ih =>
    intro s acc hh hacc hfit
    have hsk := sqsum_nonneg k
    have hsq0 := Int.mul_nonneg (show (0 : Int) ≤ k + 1 by omega) (show (0 : Int) ≤ k + 1 by omega)
    -- [algo] every intermediate value lies between 0 and the total
    have hfa : c.fits (acc + ((k : Int) + 1) * ((k : Int) + 1)) :=
      Cfg.fits_of_between (by omega) (by simp only [sqsum] at hfit ⊢; omega) hfit
    have hfsq : c.fits (((k : Int) + 1) * ((k : Int) + 1)) :=
      Cfg.fits_of_between hsq0 (by omega) hfa
    have hfn : c.fits ((k : Int) + 1 - 1) := by
      have e : ((k : Int) + 1) * ((k : Int) + 1) = ((k : Int) + 1) * (k : Int) + ((k : Int) + 1) := by
        rw [Int.mul_add, Int.mul_one]
      have := Int.mul_nonneg (show (0 : Int) ≤ k + 1 by omega) (show (0 : Int) ≤ k by omega)
      exact Cfg.fits_of_between (by omega) (by omega) hfsq
    rw [show 61 * (k + 1) + 3 = 61 + (61 * k + 3) by omega]
    refine After.seq (sq_body s p q lsp rp acc ((k : Int) + 1) hL (by simpa using hh) (by omega)
      hfsq hfa hfn) ?_
    intro s1 ⟨hh1, g1⟩
    refine After.mono (ih s1 _ (by simpa using hh1) (by omega)
      (by simp only [sqsum] at hfit
          rw [show acc + ((k : Int) + 1) * ((k : Int) + 1) + sqsum k =
            acc + (((k : Int) + 1) * ((k : Int) + 1) + sqsum k) by omega]; exact hfit)) ?_
    intro s2 ⟨h1, h2, h3, h4, g2⟩
    refine ⟨h1, h2, h3, ?_, g1.trans_same g2⟩
    rw [h4]; simp only [sqsum]; omega

/-! ## The whole word -/

def sqsFp (sp rp : Int) (y : Int) : Prop :=
  y = 0 ∨ y = 1 ∨ y = 2 ∨ y = 8 ∨ y = 9 ∨ (sp - 5 ≤ y ∧ y ≤ sp) ∨ y = rp - 1

/-- **SUMSQS ( n -- 1² + ... + n² )**, for n ≥ 0 whose total fits:
9 + 61n + 3 steps. -/
theorem sumsqs_spec (s : Mem c) (p q sp rp : Int) (n : Nat)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (sqLoopCode p q)) (hsq : CodeAt s q 0 sqCode)
    (hn : s.rd sp = n) (hfit : c.fits (sqsum n))
    (hp : 10 ≤ p) (hpq : p + 91 ≤ q) (hqs : q + 20 ≤ sp - 5) (hsr : sp + 2 ≤ rp)
    (hrN : rp ≤ c.N) :
    After ((1 + 8) + (61 * n + 3)) s fun s' =>
      s'.rd 0 = p + 91 ∧ s'.rd 1 = sp ∧ s'.rd 2 = rp ∧ s'.rd sp = sqsum n ∧
      Frame s s' (sqsFp sp rp) := by
  have hL : SqLayout c p q (sp - 1) rp := ⟨hp, hpq, by omega, by omega, hrN⟩
  have hsql : (sqCode.length : Int) = 20 := rfl
  obtain ⟨c1, c2, -⟩ := sqLoopCode_parts hcode
  rw [show (1 + 8) + (61 * n + 3) = 1 + (8 + (61 * n + 3)) by omega]
  -- [algo] LIT 0, SWAP: to the head with acc = 0
  refine After.seq (lit_spec s p sp 0 hip hsp c1 hp (by omega) (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1z, f1⟩
  have k1 : ∀ {r : Int} {xs : List Int}, CodeAt s r 0 xs → 10 ≤ r → r + xs.length ≤ sp - 5 →
      CodeAt s1 r 0 xs := fun hc h1 h2 => CodeAt.keep f1 hc (by intro k _ _; omega)
  refine After.seq (swap_spec s1 (p + 2) (sp - 1) n 0 e1ip e1sp
    (k1 c2 (by omega) (by rw [swapCode_length]; omega)) e1z
    (by rw [show sp - 1 + 1 = sp by omega, f1 _ (by omega)]; exact hn)
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, e2n, e2z, f2⟩
  have hh : SqHead p q (sp - 1) rp s2 0 n :=
    ⟨by rw [e2ip]; omega, e2sp, by rw [f2 _ (by omega), f1 _ (by omega)]; exact hrp, e2n,
      by rw [show sp - 1 + 1 = sp by omega] at e2z ⊢; exact e2z,
      CodeAt.keep f2 (k1 hcode hp (by rw [sqLoopCode_length]; omega))
        (by intro k _ hk; rw [sqLoopCode_length] at hk; omega),
      CodeAt.keep f2 (k1 hsq (by omega) (by rw [hsql]; omega))
        (by intro k _ hk; rw [hsql] at hk; omega)⟩
  -- [algo] the loop
  refine After.mono (sq_loop p q (sp - 1) rp hL n s2 0 hh (Int.le_refl 0)
    (by rw [Int.zero_add]; exact hfit)) ?_
  intro s3 ⟨h1, h2, h3, h4, g3⟩
  refine ⟨h1, by rw [h2]; omega, h3, by rw [show sp = sp - 1 + 1 by omega, h4]; omega, ?_⟩
  exact ((f1.trans f2).trans g3).mono (by intro y hy; simp only [sqsFp, sqBodyFp] at *; omega)

end S1

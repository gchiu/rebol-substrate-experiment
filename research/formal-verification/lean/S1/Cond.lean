/-
GL-FV2 Phase 1: conditional words.

  OVER  ( a b -- a b a )     LIT 9 ! DUP LIT 8 ! LIT 9 @ LIT 8 @     (scratch cells 8, 9)
  SEL   ( a b -- a | b )     OVER OVER HOST id 0BRANCH L SWAP L: DROP
        keeps a when the comparison gives 0, otherwise b. One generic theorem.
  MAX   = SEL with LT;  MIN = SEL with GT        ( a b -- max | min )
  ABS   ( x -- |x| )         DUP LIT 0 LT 0BRANCH L NEG L:
  CLAMP ( x lo hi -- y )     >R MAX R> MIN

OVER is proved by symbolic execution, like SWAP in GL-FV1. Every other word is
proved FROM CONTRACTS ONLY: the contracts of OVER, SWAP, >R, R>, the HOST
comparisons, 0BRANCH, DROP, DUP, LIT and NEG. No proof re-expands their code.

Branching words take a number of steps that depends on the data. The count is
stated exactly, as an `if` on the same condition the word tests.

Proof lines carry a comment tag: [layout] for lines that only split code,
carry facts across footprints or discharge address bounds; [algo] for lines
that carry the word's meaning. The Phase 1–2 report counts them.

All statements are about the model.
-/
import S1.Laws
import S1.Primitives

namespace S1
variable {c : Cfg}

/-! ## OVER, by symbolic execution -/

def overCode : List Int := [0, 9, 4, 1, 0, 8, 4, 0, 9, 3, 0, 8, 3]

theorem overCode_length : overCode.length = 13 := rfl

/-- OVER ( a b -- a b a ), b on top. It clobbers the scratch cells 8 and 9,
as SWAP does. -/
theorem over_spec (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 overCode)
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 13 ≤ sp - 1) (hsN : sp + 2 ≤ c.N) :
    After 9 s fun s' =>
      s'.rd 0 = p + 13 ∧ s'.rd 1 = sp - 1 ∧ s'.rd (sp - 1) = a ∧ s'.rd sp = b ∧
      s'.rd (sp + 1) = a ∧
      Frame s s' (fun y => y = 0 ∨ y = 1 ∨ y = 8 ∨ y = 9 ∨ y = sp - 1 ∨ y = sp) := by
  have hN := c.hN
  simp only [overCode, CodeAt] at hcode
  s1_norm
  s1_run
  all_goals s1_post

/-! ## SEL: the generic two-way selection -/

/-- SEL at `p`, testing with HOST `id`. The branch target is absolute. -/
def selCode (p id : Int) : List Int :=
  overCode ++ overCode ++ [6, id] ++ [5, p + 42] ++ swapCode ++ [2]

theorem selCode_length (p id : Int) : (selCode p id).length = 43 := rfl

/-- Every cell SEL may write: IP, SP, the scratch cells and four stack cells.
The return stack (and RP) are untouched. -/
def selFp (sp : Int) (y : Int) : Prop :=
  y = 0 ∨ y = 1 ∨ y = 8 ∨ y = 9 ∨ (sp - 2 ≤ y ∧ y ≤ sp + 1)

/-- SEL ( a b -- a | b ): for any HOST operation `id` that behaves as a binary
operator `f` with `f a b = r`, the result is `a` if `r = 0`, otherwise `b`. -/
theorem sel_spec (s : Mem c) (p sp a b r id : Int) (f : Int → Int → Except Fault Int)
    (hhost : ∀ t : Mem c, host id t = (fun s => .next s none) <$> binop t f)
    (hf : f a b = .ok r)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (selCode p id))
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 43 ≤ sp - 2) (hsN : sp + 2 ≤ c.N) :
    After (if r = 0 then 21 else 29) s fun s' =>
      s'.rd 0 = p + 43 ∧ s'.rd 1 = sp + 1 ∧ s'.rd (sp + 1) = (if r = 0 then a else b) ∧
      Frame s s' (selFp sp) := by
  -- [layout] the six pieces of the code, and keeping them intact
  have hc := hcode
  simp only [selCode, CodeAt.append, List.length_append, overCode_length, swapCode_length,
    List.length_cons, List.length_nil, Nat.reduceAdd, Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, h6⟩ := hc
  have keep : ∀ {s' : Mem c} {q : Int} {xs : List Int}, Frame s s' (selFp sp) →
      CodeAt s q 0 xs → 10 ≤ q → q + xs.length ≤ sp - 2 → CodeAt s' q 0 xs := by
    intro s' q xs hfr hcq h1 h2
    exact CodeAt.keep hfr hcq (by intro k hk1 hk2; simp only [selFp]; omega)
  have gl : ∀ {s1 s2 : Mem c} {fp : Int → Prop}, Frame s s1 (selFp sp) → Frame s1 s2 fp →
      (∀ y, fp y → selFp sp y) → Frame s s2 (selFp sp) := fun g f hfp =>
    (g.trans f).mono (by intro y hy; rcases hy with hy | hy; exact hy; exact hfp y hy)
  rw [show (if r = 0 then 21 else 29 : Nat) = 9 + (9 + (1 + (if r = 0 then 2 else 10))) by
    split <;> rfl]
  -- [algo] OVER: a b a
  refine After.seq (over_spec s p sp a b hip hsp h1 htop hsec hp (by omega) (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1a, e1b, e1a', f1⟩
  have g1 : Frame s s1 (selFp sp) := f1.mono (by intro y hy; simp only [selFp]; omega)
  -- [algo] OVER: a b a b
  refine After.seq (over_spec s1 (p + 13) (sp - 1) b a e1ip e1sp
    (keep g1 h2.rebase (by omega) (by rw [overCode_length]; omega)) e1a
    (by rw [show sp - 1 + 1 = sp by omega]; exact e1b) (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, e2b, e2a, _, f2⟩
  have g2 := gl g1 f2 (by intro y hy; simp only [selFp]; omega)
  -- [algo] the comparison: a b r
  refine After.seq (hostBin_spec s2 (p + 26) (sp - 1 - 1) a b r id f hhost hf
    (by rw [e2ip]; omega) e2sp
    (keep g2 h3.rebase (by omega) (by simp; omega)) e2b
    (by rw [show sp - 1 - 1 + 1 = sp - 1 by omega]; exact e2a) (by omega) (by omega)
    (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, e3r, f3⟩
  have g3 := gl g2 f3 (by intro y hy; simp only [selFp]; omega)
  -- [layout] cells the remaining words need, carried across the frames so far
  have e3b : s3.rd sp = b := by
    rw [f3 _ (by omega), f2 _ (by omega)]; exact e1b
  have e3a : s3.rd (sp + 1) = a := by
    rw [f3 _ (by omega), f2 _ (by omega), f1 _ (by omega)]; exact hsec
  have e3ip' : s3.rd 0 = p + 28 := by rw [e3ip]; omega
  have e3sp' : s3.rd 1 = sp - 1 := by rw [e3sp]; omega
  have e3r' : s3.rd (sp - 1) = r := by rw [show sp - 1 = sp - 1 - 1 + 1 by omega]; exact e3r
  by_cases hr : r = 0
  · -- [algo] r = 0: 0BRANCH jumps to the DROP; a remains
    rw [if_pos hr, if_pos hr]
    show After (1 + 1) s3 _
    refine After.seq (zbranch_taken_spec s3 (p + 28) (sp - 1) (p + 42) e3ip' e3sp'
      (keep g3 h4.rebase (by omega) (by simp; omega)) (by rw [e3r', hr]) (by omega) (by omega)
      (by omega)) ?_
    intro s4 ⟨e4ip, e4sp, f4⟩
    have g4 := gl g3 f4 (by intro y hy; simp only [selFp]; omega)
    refine After.mono (drop_spec s4 (p + 42) sp e4ip (by rw [e4sp]; omega)
      (keep g4 h6.rebase (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
    intro s5 ⟨e5ip, e5sp, f5⟩
    refine ⟨by rw [e5ip]; omega, e5sp, ?_, gl g4 f5 (by intro y hy; simp only [selFp]; omega)⟩
    rw [f5 _ (by omega), f4 _ (by omega)]; exact e3a
  · -- [algo] r ≠ 0: fall through to SWAP; b remains
    rw [if_neg hr, if_neg hr]
    show After (1 + (8 + 1)) s3 _
    refine After.seq (zbranch_not_taken_spec s3 (p + 28) (sp - 1) (p + 42) r e3ip' e3sp'
      (keep g3 h4.rebase (by omega) (by simp; omega)) e3r' hr (by omega) (by omega)
      (by omega)) ?_
    intro s4 ⟨e4ip, e4sp, f4⟩
    have g4 := gl g3 f4 (by intro y hy; simp only [selFp]; omega)
    refine After.seq (swap_spec s4 (p + 30) sp a b (by rw [e4ip]; omega)
      (by rw [e4sp]; omega) (keep g4 h5.rebase (by omega) (by rw [swapCode_length]; omega))
      (by rw [f4 _ (by omega)]; exact e3b) (by rw [f4 _ (by omega)]; exact e3a)
      (by omega) (by omega) (by omega)) ?_
    intro s5 ⟨e5ip, e5sp, e5a, e5b, f5⟩
    have g5 := gl g4 f5 (by intro y hy; simp only [selFp]; omega)
    refine After.mono (drop_spec s5 (p + 42) sp (by rw [e5ip]; omega) e5sp
      (keep g5 h6.rebase (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
    intro s6 ⟨e6ip, e6sp, f6⟩
    refine ⟨by rw [e6ip]; omega, e6sp, ?_, gl g5 f6 (by intro y hy; simp only [selFp]; omega)⟩
    rw [f6 _ (by omega)]; exact e5b

/-! ## MAX and MIN: instances of SEL -/

def maxCode (p : Int) : List Int := selCode p 8
def minCode (p : Int) : List Int := selCode p 9

/-- MAX ( a b -- max a b ). 21 steps if a ≥ b, 29 if a < b. -/
theorem max_spec (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (maxCode p))
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 43 ≤ sp - 2) (hsN : sp + 2 ≤ c.N) :
    After (if a < b then 29 else 21) s fun s' =>
      s'.rd 0 = p + 43 ∧ s'.rd 1 = sp + 1 ∧ s'.rd (sp + 1) = max a b ∧ Frame s s' (selFp sp) := by
  have h := sel_spec s p sp a b (flag (decide (a < b))) 8 _ host_lt rfl hip hsp hcode htop hsec
    hp hps hsN
  by_cases hab : a < b <;> simp only [flag, hab, decide_true, decide_false,
    Bool.false_eq_true, ↓reduceIte, Int.reduceEq] at h ⊢ <;> refine After.mono h ?_ <;> intro s' ⟨h1, h2, h3, h4⟩ <;>
    refine ⟨h1, h2, ?_, h4⟩ <;> rw [h3] <;> omega

/-- MIN ( a b -- min a b ). 21 steps if a ≤ b, 29 if a > b. -/
theorem min_spec (s : Mem c) (p sp a b : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (minCode p))
    (htop : s.rd sp = b) (hsec : s.rd (sp + 1) = a)
    (hp : 10 ≤ p) (hps : p + 43 ≤ sp - 2) (hsN : sp + 2 ≤ c.N) :
    After (if a > b then 29 else 21) s fun s' =>
      s'.rd 0 = p + 43 ∧ s'.rd 1 = sp + 1 ∧ s'.rd (sp + 1) = min a b ∧ Frame s s' (selFp sp) := by
  have h := sel_spec s p sp a b (flag (decide (a > b))) 9 _ host_gt rfl hip hsp hcode htop hsec
    hp hps hsN
  by_cases hab : a > b <;> simp only [flag, hab, decide_true, decide_false,
    Bool.false_eq_true, ↓reduceIte, Int.reduceEq] at h ⊢ <;> refine After.mono h ?_ <;> intro s' ⟨h1, h2, h3, h4⟩ <;>
    refine ⟨h1, h2, ?_, h4⟩ <;> rw [h3] <;> omega

/-! ## ABS -/

def absCode (p : Int) : List Int := [1, 0, 0, 6, 8, 5, p + 9, 6, 5]

def absFp (sp : Int) (y : Int) : Prop := y = 0 ∨ y = 1 ∨ (sp - 2 ≤ y ∧ y ≤ sp)

/-- ABS ( x -- |x| ). 4 steps if x ≥ 0, 5 if x < 0. Needs `-x` to be
representable, which fails only for the most negative cell value (see
`abs_overflow`). -/
theorem abs_spec (s : Mem c) (p sp x : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hcode : CodeAt s p 0 (absCode p))
    (hx : s.rd sp = x) (hfit : c.fits (-x))
    (hp : 10 ≤ p) (hps : p + 9 ≤ sp - 2) (hsN : sp + 2 ≤ c.N) :
    After (if x < 0 then 5 else 4) s fun s' =>
      s'.rd 0 = p + 9 ∧ s'.rd 1 = sp ∧ s'.rd sp = (x.natAbs : Int) ∧ Frame s s' (absFp sp) := by
  -- [layout] the pieces of the code, and keeping them intact
  have hc : CodeAt s p 0 ([1] ++ [0, 0] ++ [6, 8] ++ [5, p + 9] ++ [6, 5]) := hcode
  simp only [CodeAt.append, List.length_append, List.length_cons, List.length_nil,
    Nat.reduceAdd, Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩ := hc
  have keep : ∀ {s' : Mem c} {q : Int} {xs : List Int}, Frame s s' (absFp sp) →
      CodeAt s q 0 xs → 10 ≤ q → q + xs.length ≤ sp - 2 → CodeAt s' q 0 xs := by
    intro s' q xs hfr hcq h1 h2
    exact CodeAt.keep hfr hcq (by intro k hk1 hk2; simp only [absFp]; omega)
  have gl : ∀ {s1 s2 : Mem c} {fp : Int → Prop}, Frame s s1 (absFp sp) → Frame s1 s2 fp →
      (∀ y, fp y → absFp sp y) → Frame s s2 (absFp sp) := fun g f hfp =>
    (g.trans f).mono (by intro y hy; rcases hy with hy | hy; exact hy; exact hfp y hy)
  rw [show (if x < 0 then 5 else 4 : Nat) = 1 + (1 + (1 + (if x < 0 then 2 else 1))) by
    split <;> rfl]
  -- [algo] DUP, LIT 0, LT
  refine After.seq (dup_spec s p sp x hip hsp h1 hx hp (by omega) (by omega)) ?_
  intro s1 ⟨e1ip, e1sp, e1x, e1x', f1⟩
  have g1 : Frame s s1 (absFp sp) := f1.mono (by intro y hy; simp only [absFp]; omega)
  refine After.seq (lit_spec s1 (p + 1) (sp - 1) 0 e1ip e1sp
    (keep g1 h2.rebase (by omega) (by simp; omega)) (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, e2z, f2⟩
  have g2 := gl g1 f2 (by intro y hy; simp only [absFp]; omega)
  refine After.seq (hostLt_spec s2 (p + 3) (sp - 1 - 1) x 0 (by rw [e2ip]; omega) e2sp e2z
    (by rw [show sp - 1 - 1 + 1 = sp - 1 by omega, f2 _ (by omega)]; exact e1x)
    (by omega) (by omega) (by omega) (keep g2 h3.rebase (by omega) (by simp; omega))) ?_
  intro s3 ⟨e3ip, e3sp, e3f, f3⟩
  have g3 := gl g2 f3 (by intro y hy; simp only [absFp]; omega)
  -- [layout] facts carried to the branch
  have e3x : s3.rd sp = x := by rw [f3 _ (by omega), f2 _ (by omega)]; exact e1x'
  have e3r : s3.rd (sp - 1) = (if x < 0 then 1 else 0) := by
    rw [show sp - 1 = sp - 1 - 1 + 1 by omega]; exact e3f
  by_cases hneg : x < 0
  · -- [algo] x < 0: fall through to NEG
    rw [if_pos hneg]
    show After (1 + 1) s3 _
    refine After.seq (zbranch_not_taken_spec s3 (p + 5) (sp - 1) (p + 9) 1
      (by rw [e3ip]; omega) (by rw [e3sp]; omega) (keep g3 h4.rebase (by omega) (by simp; omega))
      (by rw [e3r, if_pos hneg]) (by decide) (by omega) (by omega) (by omega)) ?_
    intro s4 ⟨e4ip, e4sp, f4⟩
    have g4 := gl g3 f4 (by intro y hy; simp only [absFp]; omega)
    refine After.mono (hostNeg_spec s4 (p + 7) sp x (by rw [e4ip]; omega)
      (by rw [e4sp]; omega) (keep g4 h5.rebase (by omega) (by simp; omega))
      (by rw [f4 _ (by omega)]; exact e3x) hfit (by omega) (by omega) (by omega)) ?_
    intro s5 ⟨e5ip, e5sp, e5v, f5⟩
    refine ⟨by rw [e5ip]; omega, e5sp, by rw [e5v]; omega,
      gl g4 f5 (by intro y hy; simp only [absFp]; omega)⟩
  · -- [algo] x ≥ 0: 0BRANCH jumps past NEG
    rw [if_neg hneg]
    refine After.mono (zbranch_taken_spec s3 (p + 5) (sp - 1) (p + 9)
      (by rw [e3ip]; omega) (by rw [e3sp]; omega) (keep g3 h4.rebase (by omega) (by simp; omega))
      (by rw [e3r, if_neg hneg]) (by omega) (by omega) (by omega)) ?_
    intro s4 ⟨e4ip, e4sp, f4⟩
    refine ⟨e4ip, by rw [e4sp]; omega, by rw [f4 _ (by omega), e3x]; omega,
      gl g3 f4 (by intro y hy; simp only [absFp]; omega)⟩

/-! ## CLAMP -/

def clampCode (p : Int) : List Int :=
  toRCode ++ maxCode (p + 14) ++ fromRCode ++ minCode (p + 71)

theorem toRCode_length : toRCode.length = 14 := rfl
theorem fromRCode_length : fromRCode.length = 14 := rfl

theorem clampCode_length (p : Int) : (clampCode p).length = 114 := rfl

def clampFp (sp rp : Int) (y : Int) : Prop := y ≤ 9 ∨ (sp - 2 ≤ y ∧ y ≤ sp + 2) ∨ y = rp - 1

/-- CLAMP ( x lo hi -- min (max x lo) hi ), hi on top. The step count is the
sum of its parts.

CLAMP is total: there is no precondition relating lo and hi. When lo > hi the result is hi
for every x (max x lo ≥ lo > hi). The conventional interval guarantee, lo ≤ result ≤ hi, holds
only when lo ≤ hi (`clamp_meaning`). (GL-FV2-R, review finding F5: kept as decided.) -/
theorem clamp_spec (s : Mem c) (p sp rp x lo hi : Int)
    (hip : s.rd 0 = p) (hsp : s.rd 1 = sp) (hrp : s.rd 2 = rp)
    (hcode : CodeAt s p 0 (clampCode p))
    (hhi : s.rd sp = hi) (hlo : s.rd (sp + 1) = lo) (hx : s.rd (sp + 2) = x)
    (hp : 10 ≤ p) (hps : p + 114 ≤ sp - 2) (hsr : sp + 4 ≤ rp) (hrN : rp ≤ c.N) :
    After (9 + ((if x < lo then 29 else 21) + (9 + (if max x lo > hi then 29 else 21)))) s
      fun s' =>
      s'.rd 0 = p + 114 ∧ s'.rd 1 = sp + 2 ∧ s'.rd 2 = rp ∧
      s'.rd (sp + 2) = min (max x lo) hi ∧ Frame s s' (clampFp sp rp) := by
  -- [layout]
  have hc := hcode
  simp only [clampCode, CodeAt.append, List.length_append, selCode_length, maxCode, minCode,
    toRCode_length, fromRCode_length, Nat.reduceAdd, Int.cast_ofNat_Int, Int.zero_add] at hc
  obtain ⟨⟨⟨h1, h2⟩, h3⟩, h4⟩ := hc
  have keep : ∀ {s' : Mem c} {q : Int} {xs : List Int}, Frame s s' (clampFp sp rp) →
      CodeAt s q 0 xs → 10 ≤ q → q + xs.length ≤ sp - 2 → CodeAt s' q 0 xs := by
    intro s' q xs hfr hcq h1 h2
    exact CodeAt.keep hfr hcq (by intro k hk1 hk2; simp only [clampFp]; omega)
  have gl : ∀ {s1 s2 : Mem c} {fp : Int → Prop}, Frame s s1 (clampFp sp rp) → Frame s1 s2 fp →
      (∀ y, fp y → clampFp sp rp y) → Frame s s2 (clampFp sp rp) := fun g f hfp =>
    (g.trans f).mono (by intro y hy; rcases hy with hy | hy; exact hy; exact hfp y hy)
  -- [algo] >R hi
  refine After.seq (toR_spec s p sp rp hi hip hsp hrp h1 hhi hp
    (by omega) (by omega) hrN) ?_
  intro s1 ⟨e1ip, e1sp, e1rp, e1hi, f1⟩
  have g1 : Frame s s1 (clampFp sp rp) := f1.mono (by intro y hy; simp only [clampFp]; omega)
  -- [algo] MAX x lo
  refine After.seq (max_spec s1 (p + 14) (sp + 1) x lo e1ip e1sp
    (keep g1 h2.rebase (by omega) (by rw [maxCode, selCode_length]; omega))
    (by rw [f1 _ (by omega)]; exact hlo)
    (by rw [show sp + 1 + 1 = sp + 2 by omega, f1 _ (by omega)]; exact hx)
    (by omega) (by omega) (by omega)) ?_
  intro s2 ⟨e2ip, e2sp, e2m, f2⟩
  have g2 := gl g1 f2 (by intro y hy; simp only [selFp] at hy; simp only [clampFp]; omega)
  -- [algo] R> hi
  refine After.seq (fromR_spec s2 (p + 57) (sp + 1 + 1) (rp - 1) hi (by rw [e2ip]; omega) e2sp
    (by rw [f2 _ (by simp only [selFp]; omega)]; exact e1rp)
    (keep g2 h3.rebase (by omega) (by rw [fromRCode_length]; omega))
    (by rw [f2 _ (by simp only [selFp]; omega)]; exact e1hi)
    (by omega) (by omega) (by omega) (by omega)) ?_
  intro s3 ⟨e3ip, e3sp, e3rp, e3hi, f3⟩
  have g3 := gl g2 f3 (by intro y hy; simp only [clampFp]; omega)
  -- [algo] MIN (max x lo) hi
  refine After.mono (min_spec s3 (p + 71) (sp + 1) (max x lo) hi (by rw [e3ip]; omega)
    (by rw [e3sp]; omega) (keep g3 h4.rebase (by omega) (by rw [minCode, selCode_length]; omega))
    (by rw [show sp + 1 = sp + 1 + 1 - 1 by omega]; exact e3hi)
    (by rw [show sp + 1 + 1 = sp + 2 by omega, f3 _ (by omega)]
        rw [show sp + 2 = sp + 1 + 1 by omega]; exact e2m)
    (by omega) (by omega) (by omega)) ?_
  intro s4 ⟨e4ip, e4sp, e4m, f4⟩
  refine ⟨by rw [e4ip]; omega, by rw [e4sp]; omega, ?_, ?_, ?_⟩
  · rw [f4 2 (by simp only [selFp]; omega), e3rp]; omega
  · rw [show sp + 2 = sp + 1 + 1 by omega]; exact e4m
  · exact gl g3 f4 (by intro y hy; simp only [selFp] at hy; simp only [clampFp]; omega)

/-- What CLAMP means, when lo ≤ hi: the result lies in [lo, hi], equals x when x does, and
CLAMP is idempotent. Without lo ≤ hi none of this holds (the result is then hi). -/
theorem clamp_meaning (x lo hi : Int) (h : lo ≤ hi) :
    lo ≤ min (max x lo) hi ∧ min (max x lo) hi ≤ hi ∧
    (lo ≤ x → x ≤ hi → min (max x lo) hi = x) := by
  omega

end S1

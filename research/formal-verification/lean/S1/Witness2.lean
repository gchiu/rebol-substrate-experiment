/-
GL-FV2 Phases 1–2: non-vacuity. Each application-level contract is applied to
a concrete memory image of the frozen 64-bit build (`c64`), so its hypotheses
are shown to hold together in at least one real state. The fault theorem for
ABS is applied to the most negative value.

The same images are run by the executable model and the frozen C in
diff/witness_fv2.sh (empirical, separate from these proofs).

All code at 256 (SQ at 400 for SUMSQS); data stack near 16383; RP 24576.
-/
import S1.Out
import S1.LoopSq
import S1.Witness

namespace S1

/-- Register and stack cells of an image, before code is loaded. -/
macro "wrd" : tactic => `(tactic| simp (disch := decide) [Mem.rd_wr_ne, Mem.rd_wr_eq])

/-- Side goals: layout inequalities and representability on c64. -/
macro "wside" : tactic => `(tactic| first
  | omega
  | (simp only [Cfg.fits, Cfg.minC, Cfg.maxC, c64]; omega)
  | (rw [show (c64.N : Int) = 65536 from rfl]; omega)
  | decide)

/-! ## MAX: a = 3, b = 7 -/

def maxBase : Mem c64 := (((emptyMem64.wr 0 256).wr 1 16382).wr 16382 7).wr 16383 3
@[irreducible] def maxWitness : Mem c64 := maxBase.load 256 (maxCode 256)

theorem maxWitness_applies :
    After (if (3 : Int) < 7 then 29 else 21) maxWitness fun s' =>
      s'.rd 0 = 256 + 43 ∧ s'.rd 1 = 16382 + 1 ∧ s'.rd (16382 + 1) = max 3 7 ∧
      Frame maxWitness s' (selFp 16382) := by
  have hlen : ((maxCode 256).length : Int) = 43 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 256 + 43 ≤ x) → maxWitness.rd x = maxBase.rd x := by
    intro x hx; unfold maxWitness; rw [Mem.rd_load_out _ _ _ _ (by rw [hlen]; omega)]
  apply max_spec maxWitness 256 16382 3 7
  · rw [rd_out 0 (by omega)]; unfold maxBase; wrd
  · rw [rd_out 1 (by omega)]; unfold maxBase; wrd
  · unfold maxWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen]; wside)
  · rw [rd_out 16382 (by omega)]; unfold maxBase; wrd
  · rw [rd_out (16382 + 1) (by omega)]; unfold maxBase; wrd
  all_goals wside

/-! ## ABS: x = -5, and the boundary x = minC -/

def absBase (x : Int) : Mem c64 := ((emptyMem64.wr 0 256).wr 1 16382).wr 16382 x
@[irreducible] def absWitness (x : Int) : Mem c64 := (absBase x).load 256 (absCode 256)

theorem absWitness_rd (x : Int) (y : Int) (hy : y < 256 ∨ 256 + 9 ≤ y) :
    (absWitness x).rd y = (absBase x).rd y := by
  unfold absWitness; rw [Mem.rd_load_out _ _ _ _ (by simp [absCode]; omega)]

theorem absWitness_code (x : Int) : CodeAt (absWitness x) 256 0 (absCode 256) := by
  unfold absWitness; exact Mem.codeAt_load _ _ _ (by omega) (by simp [absCode]; wside)

theorem absWitness_applies :
    After (if (-5 : Int) < 0 then 5 else 4) (absWitness (-5)) fun s' =>
      s'.rd 0 = 256 + 9 ∧ s'.rd 1 = 16382 ∧ s'.rd 16382 = ((-5 : Int).natAbs : Int) ∧
      Frame (absWitness (-5)) s' (absFp 16382) := by
  apply abs_spec (absWitness (-5)) 256 16382 (-5)
  · rw [absWitness_rd _ 0 (by omega)]; unfold absBase; wrd
  · rw [absWitness_rd _ 1 (by omega)]; unfold absBase; wrd
  · exact absWitness_code _
  · rw [absWitness_rd _ 16382 (by omega)]; unfold absBase; wrd
  all_goals wside

theorem absWitness_overflow : FaultsAt (4 + 1) (absWitness c64.minC) .overflow := by
  apply abs_overflow (absWitness c64.minC) 256 16382
  · rw [absWitness_rd _ 0 (by omega)]; unfold absBase; wrd
  · rw [absWitness_rd _ 1 (by omega)]; unfold absBase; wrd
  · exact absWitness_code _
  · rw [absWitness_rd _ 16382 (by omega)]; unfold absBase; wrd
  all_goals wside

/-! ## CLAMP: x = 15, lo = 0, hi = 10 -/

def clampBase : Mem c64 :=
  (((((emptyMem64.wr 0 256).wr 1 16381).wr 2 24576).wr 16381 10).wr 16382 0).wr 16383 15
@[irreducible] def clampWitness : Mem c64 := clampBase.load 256 (clampCode 256)

theorem clampWitness_applies :
    After (9 + ((if (15 : Int) < 0 then 29 else 21) +
      (9 + (if max (15 : Int) 0 > 10 then 29 else 21)))) clampWitness fun s' =>
      s'.rd 0 = 256 + 114 ∧ s'.rd 1 = 16381 + 2 ∧ s'.rd 2 = 24576 ∧
      s'.rd (16381 + 2) = min (max 15 0) 10 ∧ Frame clampWitness s' (clampFp 16381 24576) := by
  have hlen : ((clampCode 256).length : Int) = 114 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 256 + 114 ≤ x) → clampWitness.rd x = clampBase.rd x := by
    intro x hx; unfold clampWitness; rw [Mem.rd_load_out _ _ _ _ (by rw [hlen]; omega)]
  apply clamp_spec clampWitness 256 16381 24576 15 0 10
  · rw [rd_out 0 (by omega)]; unfold clampBase; wrd
  · rw [rd_out 1 (by omega)]; unfold clampBase; wrd
  · rw [rd_out 2 (by omega)]; unfold clampBase; wrd
  · unfold clampWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen]; wside)
  · rw [rd_out 16381 (by omega)]; unfold clampBase; wrd
  · rw [rd_out (16381 + 1) (by omega)]; unfold clampBase; wrd
  · rw [rd_out (16381 + 2) (by omega)]; unfold clampBase; wrd
  all_goals wside

/-! ## SUM: n = 4 -/

def sumBase : Mem c64 := (((emptyMem64.wr 0 256).wr 1 16383).wr 2 24576).wr 16383 4
@[irreducible] def sumWitness : Mem c64 := sumBase.load 256 (sumCode 256)

theorem sumWitness_applies :
    After ((1 + 8) + (27 * 4 + 3)) sumWitness fun s' =>
      s'.rd 0 = 256 + 58 ∧ s'.rd 1 = 16383 ∧ s'.rd 2 = 24576 ∧ s'.rd 16383 = tri 4 ∧
      Frame sumWitness s' (sumFp 16383 24576) := by
  have hlen : ((sumCode 256).length : Int) = 58 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 256 + 58 ≤ x) → sumWitness.rd x = sumBase.rd x := by
    intro x hx; unfold sumWitness; rw [Mem.rd_load_out _ _ _ _ (by rw [hlen]; omega)]
  apply sum_spec sumWitness 256 16383 24576 4
  · rw [rd_out 0 (by omega)]; unfold sumBase; wrd
  · rw [rd_out 1 (by omega)]; unfold sumBase; wrd
  · rw [rd_out 2 (by omega)]; unfold sumBase; wrd
  · unfold sumWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen]; wside)
  · rw [rd_out 16383 (by omega)]; unfold sumBase; wrd
  · rw [show tri 4 = 10 from rfl]; wside
  all_goals wside

/-! ## SUMSQS: n = 3, SQ at 400 -/

def sqsBase : Mem c64 := (((emptyMem64.wr 0 256).wr 1 16383).wr 2 24576).wr 16383 3
@[irreducible] def sqsWitness : Mem c64 := (sqsBase.load 256 (sqLoopCode 256 400)).load 400 sqCode

theorem sqsWitness_applies :
    After ((1 + 8) + (61 * 3 + 3)) sqsWitness fun s' =>
      s'.rd 0 = 256 + 91 ∧ s'.rd 1 = 16383 ∧ s'.rd 2 = 24576 ∧ s'.rd 16383 = sqsum 3 ∧
      Frame sqsWitness s' (sqsFp 16383 24576) := by
  have hlen1 : ((sqLoopCode 256 400).length : Int) = 91 := rfl
  have hlen2 : (sqCode.length : Int) = 20 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 400 + 20 ≤ x) → sqsWitness.rd x = sqsBase.rd x := by
    intro x hx; unfold sqsWitness
    rw [Mem.rd_load_out _ _ _ _ (by rw [hlen2]; omega),
      Mem.rd_load_out _ _ _ _ (by rw [hlen1]; omega)]
  apply sumsqs_spec sqsWitness 256 400 16383 24576 3
  · rw [rd_out 0 (by omega)]; unfold sqsBase; wrd
  · rw [rd_out 1 (by omega)]; unfold sqsBase; wrd
  · rw [rd_out 2 (by omega)]; unfold sqsBase; wrd
  · unfold sqsWitness
    exact CodeAt.frame (fp := fun y => 400 ≤ y ∧ y < 420)
      (fun x hx => Mem.rd_load_out _ _ _ _ (by rw [hlen2]; simp only [not_and] at hx; omega))
      (Mem.codeAt_load _ _ _ (by omega) (by rw [hlen1]; wside))
      (by intro k hk1 hk2; rw [hlen1] at hk2; omega)
  · unfold sqsWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen2]; wside)
  · rw [rd_out 16383 (by omega)]; unfold sqsBase; wrd
  · rw [show sqsum 3 = 14 from rfl]; wside
  all_goals wside

/-! ## COUNTDOWN: n = 3 prints 3, 2, 1 -/

def cdBase : Mem c64 := ((emptyMem64.wr 0 256).wr 1 16383).wr 16383 3
@[irreducible] def cdWitness : Mem c64 := cdBase.load 256 (cdCode 256)

theorem cdWitness_applies :
    Runs (9 * 3 + 3) cdWitness (downFrom 3) fun s' =>
      s'.rd 0 = 256 + 16 ∧ s'.rd 1 = 16383 + 1 ∧ Frame cdWitness s' (cdFp 16383) := by
  have hlen : ((cdCode 256).length : Int) = 16 := rfl
  have rd_out : ∀ x, (x < 256 ∨ 256 + 16 ≤ x) → cdWitness.rd x = cdBase.rd x := by
    intro x hx; unfold cdWitness; rw [Mem.rd_load_out _ _ _ _ (by rw [hlen]; omega)]
  refine countdown_spec 256 16383 ⟨by omega, by omega, by wside⟩ 3 cdWitness ⟨?_, ?_, ?_, ?_⟩
    (by wside)
  · rw [rd_out 0 (by omega)]; unfold cdBase; wrd
  · rw [rd_out 1 (by omega)]; unfold cdBase; wrd
  · rw [rd_out 16383 (by omega)]; unfold cdBase; wrd
  · unfold cdWitness; exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen]; wside)

/-- The trace, spelled out. -/
theorem cdWitness_trace : downFrom 3 = [.print 3, .print 2, .print 1] := by
  simp [downFrom]

end S1

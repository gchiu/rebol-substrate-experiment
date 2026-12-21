/-
GL-FV2 Phase 0: non-vacuity. A contract whose hypotheses cannot all hold at once
would be true but say nothing. This file builds a concrete memory image for the
frozen 64-bit build (`c64`) that satisfies every hypothesis of `sumsq_spec`. It
then applies the theorem to that image, so the theorem is shown to apply to at
least one real state.

The same image (SUMSQ at 256 calling SQ at 400, a = 3, b = 4, SP = 16382,
RP = 24576) is run by the executable model and by the frozen C in
diff/witness_sumsq.sh. That run is empirical and separate from the proof.

`Mem.load` and its two lemmas are general, so later phases can reuse them to
place code.
-/
import S1.Compose

namespace S1
variable {c : Cfg}

/-- Write `xs` into consecutive cells starting at `a`. -/
def Mem.load (m : Mem c) (a : Int) : List Int → Mem c
  | [] => m
  | x :: xs => (m.wr a x).load (a + 1) xs

/-- Loading leaves every cell outside the loaded range unchanged. -/
theorem Mem.rd_load_out (m : Mem c) (a : Int) (xs : List Int) (x : Int)
    (h : x < a ∨ a + xs.length ≤ x) : (m.load a xs).rd x = m.rd x := by
  induction xs generalizing m a with
  | nil => rfl
  | cons y ys ih =>
    simp only [Mem.load]
    rw [ih (m.wr a y) (a + 1) (by simp only [List.length_cons] at h; omega)]
    exact Mem.rd_wr_ne m y (by simp only [List.length_cons] at h; omega)

/-- Loaded code is in place. -/
theorem Mem.codeAt_load_gen (m : Mem c) (a i : Int) (xs : List Int)
    (h0 : 0 ≤ a + i) (hN : a + i + xs.length ≤ c.N) : CodeAt (m.load (a + i) xs) a i xs := by
  induction xs generalizing m i with
  | nil => trivial
  | cons y ys ih =>
    simp only [List.length_cons] at hN
    refine ⟨?_, ?_⟩
    · simp only [Mem.load]
      rw [Mem.rd_load_out _ _ _ _ (Or.inl (by omega))]
      exact Mem.rd_wr_eq m y rfl ⟨by omega, by omega⟩
    · simp only [Mem.load]
      have := ih (m.wr (a + i) y) (i + 1) (by omega) (by omega)
      rwa [show a + (i + 1) = a + i + 1 by omega] at this

theorem Mem.codeAt_load (m : Mem c) (a : Int) (xs : List Int)
    (h0 : 0 ≤ a) (hN : a + xs.length ≤ c.N) : CodeAt (m.load a xs) a 0 xs := by
  have := Mem.codeAt_load_gen m a 0 xs (by omega) (by omega)
  simpa using this

/-! ## The SUMSQ witness on the 64-bit build -/

@[irreducible] def emptyMem64 : Mem c64 := ⟨Array.replicate 65536 0, by simp [c64]⟩

/-- SUMSQ at 256 calling SQ at 400; registers; a = 3 and b = 4 on the stack, b on top. -/
@[irreducible] def sumsqWitness : Mem c64 :=
  ((((((emptyMem64.wr 0 256).wr 1 16382).wr 2 24576).wr 16382 4).wr 16383 3).load 256
    (sumsqCode 256 400)).load 400 sqCode

theorem sumsqWitness_applies :
    After (13 + (13 + (8 + (13 + (13 + 1))))) sumsqWitness fun s' =>
      s'.rd 0 = 256 + 56 ∧ s'.rd 1 = 16382 + 1 ∧ s'.rd 2 = 24576 ∧
      s'.rd (16382 + 1) = 3 * 3 + 4 * 4 ∧ Frame sumsqWitness s' (sumsqFp 16382 24576) := by
  have hlen1 : ((sumsqCode 256 400).length : Int) = 56 := rfl
  have hlen2 : (sqCode.length : Int) = 20 := rfl
  have hN : (c64.N : Int) = 65536 := rfl
  -- reads outside both loaded ranges go to the registers and stack writes
  have rd_out : ∀ x, (x < 256 ∨ 400 + 20 ≤ x) →
      sumsqWitness.rd x =
        (((((emptyMem64.wr 0 256).wr 1 16382).wr 2 24576).wr 16382 4).wr 16383 3).rd x := by
    intro x hx
    unfold sumsqWitness
    rw [Mem.rd_load_out _ _ _ _ (by rw [hlen2]; omega),
      Mem.rd_load_out _ _ _ _ (by rw [hlen1]; omega)]
  apply sumsq_spec sumsqWitness 256 400 16382 24576 3 4
  · rw [rd_out 0 (by omega)]; simp (disch := decide) [Mem.rd_wr_ne, Mem.rd_wr_eq]
  · rw [rd_out 1 (by omega)]; simp (disch := decide) [Mem.rd_wr_ne, Mem.rd_wr_eq]
  · rw [rd_out 2 (by omega)]; simp (disch := decide) [Mem.rd_wr_ne, Mem.rd_wr_eq]
  · -- SUMSQ's code survives the later load of SQ's code, which lies above it
    unfold sumsqWitness
    exact CodeAt.frame (fp := fun y => 400 ≤ y ∧ y < 420)
      (fun x hx => Mem.rd_load_out _ _ _ _ (by rw [hlen2]; simp only [not_and] at hx; omega))
      (Mem.codeAt_load _ _ _ (by omega) (by rw [hlen1, hN]; omega))
      (by intro k hk1 hk2; rw [hlen1] at hk2; omega)
  · unfold sumsqWitness
    exact Mem.codeAt_load _ _ _ (by omega) (by rw [hlen2, hN]; omega)
  · rw [rd_out 16382 (by omega)]; simp (disch := decide) [Mem.rd_wr_ne, Mem.rd_wr_eq]
  · rw [rd_out (16382 + 1) (by omega)]; simp (disch := decide) [Mem.rd_wr_ne, Mem.rd_wr_eq]
  all_goals first
    | (simp only [Cfg.fits, Cfg.minC, Cfg.maxC, c64]; omega)
    | (rw [hN]; omega)
    | omega

end S1

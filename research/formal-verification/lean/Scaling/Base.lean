/-
GL-FV2 Phase 3: shared, one-time infrastructure for the scaling family.

Every generated word W(k,d) has the same contract shape: ( x -- x + F ), entered
by CALL with the return address on top of the return stack, returning to it.
Its footprint is the registers, four data-stack cells and the d return-stack
cells used by the nested calls below it.
-/
import S1

namespace S1
variable {c : Cfg}

/-- Footprint of a depth-d word: registers (and anything below them), the data
stack cells sp-3 .. sp, and the return-stack cells rp-d .. rp-1. -/
def scFp (sp rp d : Int) (y : Int) : Prop :=
  y ≤ 2 ∨ (sp - 3 ≤ y ∧ y ≤ sp) ∨ (rp - d ≤ y ∧ y ≤ rp - 1)

/-- Code that lies in [10, E) survives any run whose footprint avoids [10, E). -/
theorem CodeAt.keepRegion {s s' : Mem c} {fp : Int → Prop} {r E : Int} {xs : List Int}
    (hf : Frame s s' fp) (hfp : ∀ y, fp y → y < 10 ∨ E ≤ y) (hc : CodeAt s r 0 xs)
    (h1 : 10 ≤ r) (h2 : r + xs.length ≤ E) : CodeAt s' r 0 xs :=
  CodeAt.keep hf hc (by intro k hk1 hk2 hk; have := hfp _ hk; omega)

/-- Glue: a step inside the word's footprint keeps the accumulated frame. -/
theorem Frame.glue {s s1 s2 : Mem c} {F fp : Int → Prop} (g : Frame s s1 F)
    (f : Frame s1 s2 fp) (h : ∀ y, fp y → F y) : Frame s s2 F :=
  (g.trans f).mono (by intro y hy; rcases hy with hy | hy; exact hy; exact h y hy)

end S1
